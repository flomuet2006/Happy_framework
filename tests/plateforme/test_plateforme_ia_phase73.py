"""Phase 7.3 -- cœur IA par espace. Lancer depuis la racine du projet :
    python -X utf8 tests/plateforme/test_plateforme_ia_phase73.py
Aucun appel réseau : le fournisseur est simulé.
"""
import base64
import json
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import happy_plateforme as pf
import happy_plateforme_api as api_mod
import happy_plateforme_ia as ia_mod

MDP = "un mot de passe assez long"
CLE_A, CLE_B = "sk-espaceA-0123456789", "sk-espaceB-9876543210"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.reg = pf.RegistreIdentite(os.path.join(cls.tmp.name, "identite.db"))
        cls.comptes = {}
        usr = {}
        for nom in ("alice", "bob", "lea", "max"):
            usr[nom] = cls.reg.creer_utilisateur(nom, MDP)
        cls.usr = usr

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        d = tempfile.mkdtemp(dir=self.tmp.name)
        self.racine = d
        self.stock = pf.StockageEspace(d)
        a, b = self.reg.creer_espace("A"), self.reg.creer_espace("B")
        self.esp = {"a": a, "b": b}
        self.jetons = {}
        for nom, e, role in (("alice", a, pf.PROPRIETAIRE), ("bob", b, pf.PROPRIETAIRE),
                             ("lea", a, pf.LECTEUR), ("max", a, pf.MEMBRE)):
            self.reg.ajouter_membre(e, self.usr[nom], role)
            self.jetons[nom] = self.reg.ouvrir_session(nom, MDP, e).jeton
        self.appels, self.panne = [], None
        self.coffre = ia_mod.Coffre(base64.b64encode(b"k" * 32).decode())
        self.ia = ia_mod.CoeurIA(self.stock, self.coffre, transport=self.faux_fournisseur)
        self.audit = os.path.join(d, "audit.jsonl")
        self.api = api_mod.ApiPlateforme(self.reg, self.stock, api_mod.ConfigApi(chemin_audit=self.audit), ia=self.ia)

    def faux_fournisseur(self, url, cle, charge, delai):
        self.appels.append((url, cle, charge))
        if self.panne:
            raise self.panne
        return {"choices": [{"message": {"content": "salut"}}], "usage": {"prompt_tokens": 10, "completion_tokens": 20}}

    def appel(self, methode, url, qui, corps=None, brut=b""):
        h = {"authorization": "Bearer " + self.jetons[qui]}
        if corps is not None:
            h["content-type"], brut = "application/json", json.dumps(corps).encode()
        return self.api.traiter(methode, "/api/v1" + url, h, brut, "1.2.3.4")

    def configurer(self, qui="alice", cle=CLE_A, **reglages):
        self.assertEqual(self.appel("PUT", "/ia/cles/mistral", qui, {"cle": cle}).statut, 204)
        r = {"modeles": {"defaut": "mistral:mistral-small-latest"}, **reglages}
        self.assertEqual(self.appel("PUT", "/ia/reglages", qui, r).statut, 204)

    def parler(self, qui="alice", texte="Bonjour"):
        return self.appel("POST", "/ia/discussion", qui, {"messages": [{"role": "user", "content": texte}]})


class Secrets(Base):
    def test_chaque_espace_utilise_sa_cle(self):
        self.configurer()
        self.assertEqual(self.parler("bob").json()["erreur"]["code"], "aucun_modele")
        self.configurer("bob", CLE_B)
        self.parler("alice"), self.parler("bob")
        self.assertEqual([a[1] for a in self.appels], [CLE_A, CLE_B])

    def test_cle_chiffree_et_jamais_rendue(self):
        self.configurer()
        self.parler()
        for racine, _, noms in os.walk(self.racine):
            for n in noms:
                with open(os.path.join(racine, n), "rb") as f:
                    self.assertNotIn(CLE_A.encode(), f.read(), n)
        r = self.appel("GET", "/ia/etat", "alice")
        self.assertTrue(r.json()["fournisseurs"]["mistral"])
        self.assertNotIn(CLE_A.encode(), r.corps)

    def test_fichier_de_cles_copie_dans_un_autre_espace_illisible(self):
        self.configurer()
        self.configurer("bob", CLE_B)
        chemin = lambda e: os.path.join(self.racine, "espaces", self.esp[e], "ia", "cles.json")
        with open(chemin("a"), "rb") as f, open(chemin("b"), "wb") as g:
            g.write(f.read())
        self.assertEqual(self.parler("bob").json()["erreur"]["code"], "cle_illisible")
        self.assertEqual(self.appels, [])

    def test_roles(self):
        self.configurer()
        for qui in ("max", "lea"):
            self.assertEqual(self.appel("PUT", "/ia/cles/mistral", qui, {"cle": CLE_B}).statut, 403)
            self.assertEqual(self.appel("PUT", "/ia/reglages", qui, {"requetes_jour": 1}).statut, 403)
        self.assertEqual(self.parler("max").statut, 200)
        self.assertEqual(self.parler("lea").statut, 403)

    def test_zones_internes_fermees_a_la_route_fichiers(self):
        self.configurer()
        doc = self.appel("POST", "/documents/permissions", "alice", {"donnees": {"x": 1}}).json()["id"]
        for chemin in ("ia/cles.json", "IA/cles.json", "%69a/cles.json", f"docs/permissions/{doc}.json",
                       f"Docs/permissions/{doc}.json"):
            for qui in ("alice", "max", "lea"):
                for methode in ("GET", "PUT", "DELETE"):
                    self.assertEqual(self.appel(methode, "/fichiers/" + chemin, qui, brut=b"x").statut, 403,
                                     (chemin, qui, methode))
        for dossier in ("ia", "docs/permissions"):
            self.assertEqual(self.appel("GET", "/fichiers?dossier=" + dossier, "lea").statut, 403)


class Limites(Base):
    def test_consommation_et_cout(self):
        tarif = {"mistral:mistral-small-latest": {"entree_usd_million": 1, "sortie_usd_million": 2}}
        self.configurer(tarifs=tarif)
        self.assertEqual(self.parler().json()["cout_estime_usd"], 0.00005)
        c = self.appel("GET", "/ia/etat", "alice").json()["consommation"]
        self.assertEqual((c["jour"], c["cout_mois_usd"]), ({"requetes": 1, "jetons": 30}, 0.00005))

    def test_limite_de_requetes(self):
        self.configurer(requetes_jour=1)
        self.assertEqual(self.parler().statut, 200)
        self.assertEqual(self.parler().json()["erreur"]["code"], "limite_jour")
        self.assertEqual(len(self.appels), 1)

    def test_limite_de_jetons_avant_appel(self):
        self.configurer(jetons_jour=100)
        self.assertEqual(self.parler().statut, 429)
        self.assertEqual(self.appels, [])

    def test_budget(self):
        self.configurer(cout_mois_usd=5)
        self.assertEqual(self.parler().json()["erreur"]["code"], "tarif_manquant")
        cher = {"entree_usd_million": 1_000_000, "sortie_usd_million": 1_000_000}
        self.appel("PUT", "/ia/reglages", "alice", {"tarifs": {"mistral:mistral-small-latest": cher}})
        self.assertEqual(self.parler().json()["erreur"]["code"], "budget_mois")
        self.assertEqual(self.appels, [])

    def test_plafonds_du_serveur(self):
        for r in ({"requetes_jour": 10 ** 9}, {"jetons_jour": -1}, {"max_jetons_reponse": True},
                  {"cout_mois_usd": float("inf")}, {"url": "http://evil"}, {"modeles": {"defaut": "http://x:y"}}):
            self.assertEqual(self.appel("PUT", "/ia/reglages", "alice", r).statut, 422, r)

    def test_appels_simultanes_ne_depassent_pas(self):
        self.configurer(requetes_jour=3)
        statuts = []
        fils = [threading.Thread(target=lambda: statuts.append(self.parler().statut)) for _ in range(8)]
        [f.start() for f in fils], [f.join() for f in fils]
        self.assertEqual(statuts.count(200), 3, statuts)

    def test_panne(self):
        self.configurer()
        self.panne = ia_mod.ErreurIA(502, "cle_refusee", "x")
        self.assertEqual(self.parler().statut, 502)
        self.assertEqual(self.appel("GET", "/ia/etat", "alice").json()["consommation"]["jour"],
                         {"requetes": 1, "jetons": 0})
        self.panne = ia_mod.ErreurIA(502, "fournisseur_injoignable", "x", facturable=True)
        self.parler()
        self.assertGreater(self.appel("GET", "/ia/etat", "alice").json()["consommation"]["jour"]["jetons"], 1000)


class Divers(Base):
    def test_choix_du_modele_selon_la_tache(self):
        self.configurer(modeles={"defaut": "mistral:petit", "code": "mistral:codeur"})
        self.parler(texte="Bonjour")
        self.parler(texte="corrige ce code python")
        self.assertEqual([a[2]["model"] for a in self.appels], ["petit", "codeur"])

    def test_audit_sans_contenu_ni_cle(self):
        self.configurer()
        self.parler(texte="phrase très privée")
        with open(self.audit, encoding="utf-8") as f:
            journal = f.read()
        self.assertIn("ia_appel", journal)
        self.assertNotIn("privée", journal)
        self.assertNotIn(CLE_A, journal)

    def test_sans_cle_maitre_refus(self):
        for mauvaise in ("", "abc", base64.b64encode(b"court").decode()):
            with self.assertRaises(RuntimeError):
                ia_mod.Coffre(mauvaise)

    def test_redirection_refusee(self):
        self.assertIsNone(ia_mod._SansRedirection().redirect_request(None, None, 302, "", {}, "http://ailleurs"))


if __name__ == "__main__":
    unittest.main()
