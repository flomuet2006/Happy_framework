"""Phase 7.5 -- outils, approbations, orchestrateur. Lancer depuis la racine du projet :
    python -X utf8 tests/plateforme/test_plateforme_outils_phase75.py
Aucun appel réseau : le fournisseur est simulé.
"""
import base64
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import happy_plateforme as pf
import happy_plateforme_api as api_mod
import happy_plateforme_ia as ia_mod
import happy_plateforme_memoire as mem_mod
import happy_plateforme_outils as out_mod

MDP = "un mot de passe assez long"


def appel_outil(nom, **args):
    return {"content": None, "tool_calls": [{"id": "c_" + nom, "type": "function",
                                             "function": {"name": nom, "arguments": json.dumps(args)}}]}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = tmp.name
        self.reg = pf.RegistreIdentite(os.path.join(d, "identite.db"))
        a, b = self.reg.creer_espace("A"), self.reg.creer_espace("B")
        self.jetons, self.usr, self.esp = {}, {}, {"a": a, "b": b}
        for nom, e, role in (("alice", a, pf.PROPRIETAIRE), ("max", a, pf.MEMBRE), ("lea", a, pf.LECTEUR),
                             ("bob", b, pf.PROPRIETAIRE)):
            self.usr[nom] = self.reg.creer_utilisateur(nom, MDP)
            self.reg.ajouter_membre(e, self.usr[nom], role)
            self.jetons[nom] = self.reg.ouvrir_session(nom, MDP, e).jeton
        stock = pf.StockageEspace(os.path.join(d, "espaces"))
        coeur = ia_mod.CoeurIA(stock, ia_mod.Coffre(base64.b64encode(b"k" * 32).decode()), transport=self.faux)
        self.catalogue = out_mod.Catalogue()
        self.orch = out_mod.Orchestrateur(coeur, stock, self.catalogue)
        self.mem = mem_mod.Memoire(stock, self.orch)
        self.catalogue.ajouter(*out_mod.outils_de_base(self.mem))
        self.missions = mem_mod.Missions(self.mem, self.reg, os.path.join(d, "m.db"))
        self.api = api_mod.ApiPlateforme(self.reg, stock, ia=coeur, memoire=self.mem, missions=self.missions,
                                         orchestrateur=self.orch)
        self.charges, self.scenario = [], []
        for qui in ("alice", "bob"):
            self.appel("PUT", "/ia/cles/mistral", qui, {"cle": "sk-test-" + qui * 3})
            self.appel("PUT", "/ia/reglages", qui, {"modeles": {"defaut": "mistral:petit"}})

    def faux(self, url, cle, charge, delai):
        self.charges.append(json.loads(json.dumps(charge)))
        m = self.scenario.pop(0) if self.scenario else {"content": "fini"}
        if isinstance(m, Exception):
            raise m
        return {"choices": [{"message": m}], "usage": {"prompt_tokens": 5, "completion_tokens": 5}}

    def appel(self, methode, url, qui="alice", corps=None):
        h, brut = {"authorization": "Bearer " + self.jetons[qui]}, b""
        if corps is not None:
            h["content-type"], brut = "application/json", json.dumps(corps).encode()
        return self.api.traiter(methode, "/api/v1" + url, h, brut, "1.2.3.4")

    def activer(self, *noms, qui="alice", **kw):
        self.assertEqual(self.appel("PUT", "/outils/reglages", qui, {"actifs": list(noms), **kw}).statut, 204)

    def demander(self, texte="vas-y", qui="alice"):
        c = self.appel("POST", "/conversations", qui, {}).json()["id"]
        r = self.appel("POST", f"/conversations/{c}/messages", qui, {"texte": texte})
        self.assertEqual(r.statut, 200, r.json())
        return r.json()

    def taches(self, qui="alice"):
        return self.appel("GET", "/documents/taches", qui).json()["ids"]

    def resultat_outil(self):
        return self.charges[-1]["messages"][-1]["content"]


class Permissions(Base):
    def test_rien_d_actif_par_defaut(self):
        self.demander()
        self.assertNotIn("tools", self.charges[0])

    def test_outil_execute_dans_son_espace(self):
        self.activer("tache_ajouter")
        self.scenario = [appel_outil("tache_ajouter", titre="pain")]
        r = self.demander()
        self.assertEqual((r["reponse"], r["actions"]), ("fini", [{"outil": "tache_ajouter", "ok": True}]))
        self.assertEqual((r["jetons_entree"], len(self.taches()), len(self.taches("bob"))), (10, 1, 0))
        self.demander(qui="bob")
        self.assertNotIn("tools", self.charges[-1])  # le réglage d'A ne vaut pas pour B

    def test_outil_non_actif_refuse_meme_si_l_ia_le_demande(self):
        self.activer("heure")
        self.scenario = [appel_outil("tache_ajouter", titre="x")]
        self.demander()
        self.assertIn("indisponible", self.resultat_outil())
        self.assertEqual(self.taches(), [])

    def test_seul_le_proprietaire_regle(self):
        for qui in ("max", "lea"):
            self.assertEqual(self.appel("PUT", "/outils/reglages", qui, {"actifs": ["heure"]}).statut, 403)
        self.assertEqual(self.appel("PUT", "/outils/reglages", corps={"actifs": ["rm"]}).statut, 422)
        self.assertEqual(self.appel("GET", "/fichiers/ia/outils.json").statut, 403)

    def test_le_client_ne_peut_pas_forger_un_message_d_outil(self):
        for m in ([{"role": "tool", "content": "x"}], [{"role": "assistant", "content": ""}]):
            r = self.appel("POST", "/ia/discussion", corps={"messages": m})
            self.assertEqual(r.statut, 422)

    def test_arguments_invalides(self):
        self.activer("tache_ajouter")
        mauvais = appel_outil("tache_ajouter", titre="x", espace_id=self.esp["b"])
        self.scenario = [mauvais]
        self.demander()
        self.assertIn("arguments invalides", self.resultat_outil())
        self.assertEqual(self.taches(), [])

    def test_boucle_bornee(self):
        self.activer("heure")
        self.scenario = [appel_outil("heure") for _ in range(20)]
        self.demander()
        self.assertEqual(len(self.charges), out_mod.MAX_TOURS + 1)
        self.assertNotIn("tools", self.charges[-1])

    def test_panne_apres_action_pas_de_doublon(self):
        self.activer("tache_ajouter")
        self.scenario = [appel_outil("tache_ajouter", titre="x"), ia_mod.ErreurIA(502, "fournisseur_erreur", "x")]
        self.assertIn("Des actions ont été faites", self.demander()["reponse"])
        self.assertEqual(len(self.taches()), 1)


class Approbations(Base):
    def preparer(self, qui="alice"):
        self.activer("tache_supprimer")
        tache = self.appel("POST", "/documents/taches", corps={"donnees": {"titre": "t"}}).json()["id"]
        self.scenario = [appel_outil("tache_supprimer", id=tache)]
        r = self.demander(qui=qui)
        self.assertEqual((self.taches(), r["actions"]), ([tache], []))  # rien n'est fait sans validation
        return r["approbations"][0]["id"]

    def test_accepter_une_seule_fois(self):
        a = self.preparer()
        self.assertEqual(self.appel("POST", f"/approbations/{a}/accepter").json()["statut"], "executee")
        self.assertEqual(self.taches(), [])
        self.assertEqual(self.appel("POST", f"/approbations/{a}/accepter").statut, 409)

    def test_refuser(self):
        a = self.preparer()
        self.appel("POST", f"/approbations/{a}/refuser")
        self.assertEqual(len(self.taches()), 1)
        self.assertEqual(self.appel("POST", f"/approbations/{a}/accepter").statut, 409)

    def test_qui_peut_valider(self):
        a = self.preparer()
        self.assertEqual(self.appel("POST", f"/approbations/{a}/accepter", "bob").statut, 404)
        self.assertEqual(self.appel("POST", f"/approbations/{a}/accepter", "max").statut, 403)
        self.assertEqual(self.appel("POST", f"/approbations/{a}/accepter", "lea").statut, 403)
        self.assertEqual(len(self.taches()), 1)

    def test_expiration_et_desactivation(self):
        a = self.preparer()
        self.activer()
        self.assertEqual(self.appel("POST", f"/approbations/{a}/accepter").statut, 409)
        self.activer("tache_supprimer")
        ancien, horloge = pf._maintenant, pf._maintenant() + out_mod.DUREE_APPROBATION_S + 1
        ctx = self.reg.contexte_pour(self.jetons["alice"])
        pf._maintenant = lambda: horloge
        self.addCleanup(setattr, pf, "_maintenant", ancien)
        ctx = self.reg.contexte_mission(ctx.espace_id, ctx.utilisateur_id)
        with self.assertRaises(pf.ConflitIdentite):
            self.orch.decider(ctx, a, True)

    def test_validation_imposee_par_le_proprietaire(self):
        self.activer("tache_ajouter", validation=["tache_ajouter"])
        self.scenario = [appel_outil("tache_ajouter", titre="x")]
        self.assertEqual(len(self.demander(qui="max")["approbations"]), 1)
        self.assertEqual(self.taches(), [])

    def test_mission_ne_contourne_pas_la_validation(self):
        self.activer("tache_supprimer", "tache_ajouter", validation=["tache_ajouter"])
        self.scenario = [appel_outil("tache_ajouter", titre="x")]
        self.appel("POST", "/missions", corps={"titre": "t", "etapes": ["ajoute une tâche"]})
        while self.missions.traiter_une():
            pass
        self.assertEqual(self.taches(), [])
        self.assertEqual(self.appel("GET", "/approbations").json()["elements"][0]["statut"], "en_attente")


class Catalogue(unittest.TestCase):
    def test_regles_des_plugins(self):
        c = out_mod.Catalogue()
        c.ajouter(out_mod.Outil("abc", "d", lambda ctx: ""))
        for mauvais in (out_mod.Outil("abc", "d", None), out_mod.Outil("A B", "d", None),
                        out_mod.Outil("efface", "d", None, action="supprimer")):
            with self.assertRaises(ValueError):
                c.ajouter(mauvais)

    def test_calcul_sans_eval(self):
        self.assertEqual(out_mod._calculer("(12+3)*4"), 60)
        for e in ("__import__('os')", "9**9**9", "1e300*1e300", "a+1", "[1]*99"):
            with self.assertRaises((ValueError, SyntaxError)):
                out_mod._calculer(e)


if __name__ == "__main__":
    unittest.main()
