"""Phase 7.4 -- mémoire et missions. Lancer depuis la racine du projet :
    python -X utf8 tests/plateforme/test_plateforme_memoire_phase74.py
Aucun appel réseau : le fournisseur est simulé.
"""
import base64
import json
import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import happy_plateforme as pf
import happy_plateforme_api as api_mod
import happy_plateforme_ia as ia_mod
import happy_plateforme_memoire as mem_mod

MDP = "un mot de passe assez long"
COFFRE = base64.b64encode(b"k" * 32).decode()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.reg = pf.RegistreIdentite(os.path.join(d, "identite.db"))
        a, b = self.reg.creer_espace("A"), self.reg.creer_espace("B")
        self.esp, self.usr, self.jetons = {"a": a, "b": b}, {}, {}
        for nom, e, role in (("alice", a, pf.PROPRIETAIRE), ("max", a, pf.MEMBRE), ("lea", a, pf.LECTEUR),
                             ("bob", b, pf.PROPRIETAIRE)):
            self.usr[nom] = self.reg.creer_utilisateur(nom, MDP)
            self.reg.ajouter_membre(e, self.usr[nom], role)
            self.jetons[nom] = self.reg.ouvrir_session(nom, MDP, e).jeton
        self.appels, self.pannes = [], []
        self.demarrer_serveur()
        for qui in ("alice", "bob"):
            self.assertEqual(self.appel("PUT", "/ia/cles/mistral", qui, {"cle": "sk-test-" + qui * 3}).statut, 204)
            self.appel("PUT", "/ia/reglages", qui, {"modeles": {"defaut": "mistral:petit"}})

    def demarrer_serveur(self):
        """Reconstruit tous les objets à partir du disque, comme après un redémarrage."""
        d = self.tmp.name
        self.stock = pf.StockageEspace(os.path.join(d, "espaces"))
        coeur = ia_mod.CoeurIA(self.stock, ia_mod.Coffre(COFFRE), transport=self.faux)
        self.mem = mem_mod.Memoire(self.stock, coeur)
        self.missions = mem_mod.Missions(self.mem, self.reg, os.path.join(d, "missions.db"))
        self.api = api_mod.ApiPlateforme(self.reg, self.stock, ia=coeur, memoire=self.mem, missions=self.missions)

    def faux(self, url, cle, charge, delai):
        self.appels.append(charge["messages"])
        if self.pannes:
            p = self.pannes.pop(0)
            if callable(p):
                p()
            else:
                raise p
        return {"choices": [{"message": {"content": f"réponse {len(self.appels)}"}}]}

    def appel(self, methode, url, qui="alice", corps=None, brut=b""):
        h = {"authorization": "Bearer " + self.jetons[qui]}
        if corps is not None:
            h["content-type"], brut = "application/json", json.dumps(corps).encode()
        return self.api.traiter(methode, "/api/v1" + url, h, brut, "1.2.3.4")

    def creer(self, url, corps=None, qui="alice", brut=b""):
        r = self.appel("POST", url, qui, corps, brut)
        self.assertEqual(r.statut, 201, r.json())
        return r.json()["id"]

    def envoyer(self, conv, texte="Bonjour", qui="alice", **kw):
        return self.appel("POST", f"/conversations/{conv}/messages", qui, {"texte": texte, **kw})

    def mission(self, etapes=("un", "deux"), qui="alice"):
        return self.creer("/missions", {"titre": "t", "etapes": list(etapes)}, qui)

    def etat(self, mid):
        return self.appel("GET", f"/missions/{mid}").json()

    def tout_traiter(self):
        while self.missions.traiter_une():
            pass


class Conversations(Base):
    def test_historique_conserve_apres_redemarrage(self):
        c = self.creer("/conversations", {})
        self.envoyer(c, "première")
        self.demarrer_serveur()
        self.envoyer(c, "seconde")
        self.assertEqual([m["content"] for m in self.appels[-1]], ["première", "réponse 1", "seconde"])
        self.assertEqual(len(self.appel("GET", f"/conversations/{c}").json()["messages"]), 4)

    def test_echec_ia_rien_enregistre(self):
        c = self.creer("/conversations", {})
        self.pannes = [ia_mod.ErreurIA(502, "fournisseur_erreur", "x")]
        self.assertEqual(self.envoyer(c).statut, 502)
        self.assertEqual(self.appel("GET", f"/conversations/{c}").json()["messages"], [])

    def test_souvenirs_seulement_dans_leur_espace(self):
        self.creer("/souvenirs", {"texte": "le chat s'appelle Pixel"})
        self.envoyer(self.creer("/conversations", {}, "bob"), qui="bob")
        self.assertNotIn("Pixel", json.dumps(self.appels[-1]))
        self.envoyer(self.creer("/conversations", {}))
        self.assertIn("Pixel", self.appels[-1][0]["content"])

    def test_pieces_jointes(self):
        p = self.creer("/pieces-jointes?nom=notes.txt", brut=b"code secret 42")
        c = self.creer("/conversations", {})
        self.assertEqual(self.envoyer(c, "lis", pieces_jointes=[p]).statut, 200)
        self.assertIn("code secret 42", self.appels[-1][-2]["content"])
        image = self.creer("/pieces-jointes?nom=a.png", brut=b"\x89PNG")
        self.assertEqual(self.envoyer(c, pieces_jointes=[image]).json()["erreur"]["code"], "piece_non_lisible")
        self.assertEqual(self.appel("GET", f"/fichiers/pj/{p}").statut, 403)
        for nom in ("../x.txt", "a/b.txt", ""):
            self.assertEqual(self.appel("POST", "/pieces-jointes?nom=" + nom, brut=b"x").statut, 422, nom)

    def test_isolation_avec_identifiants_connus(self):
        c, s = self.creer("/conversations", {}), self.creer("/souvenirs", {"texte": "privé"})
        p = self.creer("/pieces-jointes?nom=n.txt", brut="privé".encode())
        m = self.mission()
        for methode, url in (("GET", f"/conversations/{c}"), ("DELETE", f"/conversations/{c}"),
                             ("DELETE", f"/souvenirs/{s}"), ("GET", f"/pieces-jointes/{p}"),
                             ("DELETE", f"/pieces-jointes/{p}"), ("GET", f"/missions/{m}"),
                             ("DELETE", f"/missions/{m}"), ("POST", f"/missions/{m}/annuler")):
            self.assertEqual(self.appel(methode, url, "bob").statut, 404, (methode, url))
        self.assertEqual(self.envoyer(c, qui="bob").statut, 404)
        bobc = self.creer("/conversations", {}, "bob")
        self.assertEqual(self.envoyer(bobc, qui="bob", pieces_jointes=[p]).statut, 404)
        for url in ("/conversations", "/souvenirs", "/pieces-jointes", "/missions"):
            attendu = 1 if url == "/conversations" else 0
            self.assertEqual(len(self.appel("GET", url, "bob").json()["elements"]), attendu, url)

    def test_lecteur(self):
        c = self.creer("/conversations", {})
        self.assertEqual(self.appel("GET", f"/conversations/{c}", "lea").statut, 200)
        self.assertEqual(self.envoyer(c, qui="lea").statut, 403)
        self.assertEqual(self.appel("POST", "/souvenirs", "lea", {"texte": "x"}).statut, 403)
        self.assertEqual(self.appel("POST", "/missions", "lea", {"titre": "t", "etapes": ["a"]}).statut, 403)


class MissionsTests(Base):
    def test_mission_complete(self):
        m = self.mission()
        self.tout_traiter()
        e = self.etat(m)
        self.assertEqual(e["statut"], "terminee")
        self.assertEqual([x["resultat"] for x in e["etapes"]], ["réponse 1", "réponse 2"])
        self.assertIn("réponse 1", self.appels[1][0]["content"])

    def test_reprise_apres_arret_brutal(self):
        m = self.mission()
        self.missions.traiter_une()

        def coupure():
            raise KeyboardInterrupt  # le processus s'arrête au milieu de l'étape 2

        self.pannes = [coupure]
        with self.assertRaises(KeyboardInterrupt):
            self.missions.traiter_une()
        self.demarrer_serveur()
        self.assertEqual(self.etat(m)["statut"], "en_cours")
        self.assertEqual(self.missions.reprendre(), 1)
        self.tout_traiter()
        self.assertEqual(self.etat(m)["statut"], "terminee")
        self.assertEqual(self.etat(m)["etapes"][0]["resultat"], "réponse 1")  # étape 1 pas rejouée
        self.assertEqual(len(self.appels), 3)

    def test_droits_retires_la_mission_s_arrete(self):
        m = self.mission(qui="max")
        self.reg.retirer_membre(self.esp["a"], self.usr["max"])
        self.tout_traiter()
        self.assertEqual((self.etat(m)["statut"], self.etat(m)["erreur"]), ("echec", "droits_retires"))
        self.assertEqual(self.appels, [])

    def test_droits_retires_pendant_l_appel(self):
        m = self.mission(qui="max")
        self.pannes = [lambda: self.reg.retirer_membre(self.esp["a"], self.usr["max"])]
        self.tout_traiter()
        self.assertEqual(self.etat(m)["erreur"], "droits_retires")
        self.assertIsNone(self.etat(m)["etapes"][0]["resultat"])

    def test_deconnexion_ne_stoppe_pas(self):
        m = self.mission()
        jeton = self.jetons["alice"]
        self.appel("DELETE", "/session")
        self.tout_traiter()
        self.jetons["alice"] = self.reg.ouvrir_session("alice", MDP, self.esp["a"]).jeton
        self.assertNotEqual(jeton, self.jetons["alice"])
        self.assertEqual(self.etat(m)["statut"], "terminee")

    def test_annulation_pendant_une_etape(self):
        m = self.mission()
        self.pannes = [lambda: self.appel("POST", f"/missions/{m}/annuler")]
        self.tout_traiter()
        self.assertEqual(self.etat(m)["statut"], "annulee")
        self.assertEqual(len(self.appels), 1)

    def test_panne_passagere_puis_echec_et_relance(self):
        m = self.mission(["un"])
        self.pannes = [ia_mod.ErreurIA(502, "fournisseur_sature", "x") for _ in range(3)]
        with patch.object(mem_mod, "DELAI_REPRISE_S", 0):
            self.tout_traiter()
        self.assertEqual((self.etat(m)["statut"], len(self.appels)), ("echec", 3))
        self.assertEqual(self.appel("POST", f"/missions/{m}/relancer").statut, 204)
        self.tout_traiter()
        self.assertEqual(self.etat(m)["statut"], "terminee")

    def test_limite_du_jour(self):
        self.appel("PUT", "/ia/reglages", "alice", {"requetes_jour": 1})
        m = self.mission()
        self.tout_traiter()
        self.assertEqual((self.etat(m)["statut"], self.etat(m)["erreur"]), ("echec", "limite_jour"))
        self.assertTrue(self.etat(m)["etapes"][0]["resultat"])

    def test_fil_d_execution(self):
        m = self.mission(["un"])
        self.missions.demarrer(pause_s=0.05)
        self.addCleanup(self.missions.arreter)
        for _ in range(100):
            if self.etat(m)["statut"] == "terminee":
                break
            time.sleep(0.05)
        self.assertEqual(self.etat(m)["statut"], "terminee")


if __name__ == "__main__":
    unittest.main()
