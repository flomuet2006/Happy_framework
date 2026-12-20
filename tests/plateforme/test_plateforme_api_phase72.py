"""Phase 7.2 -- API plateforme. Lancer depuis la racine du projet :
    python -X utf8 tests/plateforme/test_plateforme_api_phase72.py
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import happy_plateforme as pf
import happy_plateforme_api as api_mod
from happy_plateforme_api import ApiPlateforme, ConfigApi

MDP = "un mot de passe assez long"
JSON = {"content-type": "application/json"}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.reg = pf.RegistreIdentite(os.path.join(cls.tmp.name, "id", "identite.db"))
        cls.stock = pf.StockageEspace(os.path.join(cls.tmp.name, "donnees"))
        cls.esp_a, cls.esp_b = cls.reg.creer_espace("A"), cls.reg.creer_espace("B")
        cls.jetons = {}
        for nom, espace, role in (("alice", cls.esp_a, pf.PROPRIETAIRE), ("bob", cls.esp_b, pf.PROPRIETAIRE),
                                  ("lea", cls.esp_a, pf.LECTEUR), ("max", cls.esp_a, pf.MEMBRE)):
            usr = cls.reg.creer_utilisateur(nom, MDP)
            cls.reg.ajouter_membre(espace, usr, role)
            cls.jetons[nom] = cls.reg.ouvrir_session(nom, MDP, espace).jeton

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.audit = os.path.join(self.tmp.name, "audit.jsonl")
        self.cfg = ConfigApi(chemin_audit=self.audit)
        self.api = ApiPlateforme(self.reg, self.stock, self.cfg)

    def nouvelle_api(self, **kw):
        self.api = ApiPlateforme(self.reg, self.stock, ConfigApi(chemin_audit=self.audit, **kw))

    def appel(self, methode, url, qui=None, corps=None, en_tetes=None, ip="1.2.3.4", brut=None):
        h = dict(en_tetes or {})
        if qui:
            h["authorization"] = "Bearer " + self.jetons[qui]
        if corps is not None:
            h.update(JSON)
            brut = json.dumps(corps).encode()
        return self.api.traiter(methode, api_mod.PREFIXE + url, h, brut or b"", ip)


class Authentification(Base):
    def test_sante_sans_authentification(self):
        r = self.appel("GET", "/sante")
        self.assertEqual((r.statut, r.json()), (200, {"ok": True}))

    def test_tout_le_reste_exige_un_jeton(self):
        for m, u in (("GET", "/moi"), ("GET", "/documents/taches"), ("GET", "/fichiers"),
                     ("DELETE", "/session"), ("GET", "/inconnu")):
            self.assertEqual(self.appel(m, u).statut, 401, (m, u))
        for h in ("Bearer", "Bearer x", "Basic abc", "bearer " + "a" * 30, "Bearer " + "a" * 30 + "\n"):
            r = self.appel("GET", "/moi", en_tetes={"authorization": h})
            self.assertEqual(r.statut, 401, h)
            self.assertEqual(r.en_tetes["WWW-Authenticate"], "Bearer")

    def test_connexion_moi_deconnexion(self):
        r = self.appel("POST", "/session", corps={"identifiant": "alice", "mot_de_passe": MDP, "espace_id": self.esp_a})
        self.assertEqual(r.statut, 201)
        jeton = r.json()["jeton"]
        moi = self.api.traiter("GET", api_mod.PREFIXE + "/moi", {"authorization": "Bearer " + jeton}, b"", "1.1.1.1")
        self.assertEqual(moi.json()["espace_id"], self.esp_a)
        self.assertEqual(moi.json()["role"], pf.PROPRIETAIRE)
        sortie = self.api.traiter("DELETE", api_mod.PREFIXE + "/session", {"authorization": "Bearer " + jeton}, b"", "1.1.1.1")
        self.assertEqual(sortie.statut, 204)
        apres = self.api.traiter("GET", api_mod.PREFIXE + "/moi", {"authorization": "Bearer " + jeton}, b"", "1.1.1.1")
        self.assertEqual(apres.statut, 401)

    def test_echecs_de_connexion_indistinguables(self):
        self.nouvelle_api()
        corps = [{"identifiant": "alice", "mot_de_passe": "mauvais mot de passe", "espace_id": self.esp_a},
                 {"identifiant": "inconnu", "mot_de_passe": MDP, "espace_id": self.esp_a},
                 {"identifiant": "alice", "mot_de_passe": MDP, "espace_id": self.esp_b},
                 {"identifiant": "alice", "mot_de_passe": MDP, "espace_id": "n'importe quoi"}]
        reponses = {self.appel("POST", "/session", corps=c, ip="9.9.9.9").corps for c in corps}
        self.assertEqual(len(reponses), 1)

    def test_limitation_par_identifiant_puis_par_adresse(self):
        self.nouvelle_api(echecs_connexion_identifiant=3, echecs_connexion_adresse=5)
        mauvais = {"identifiant": "cible", "mot_de_passe": "mauvais mot de passe", "espace_id": self.esp_a}
        statuts = [self.appel("POST", "/session", corps=mauvais, ip=f"5.5.5.{i}").statut for i in range(5)]
        self.assertEqual(statuts, [401, 401, 401, 429, 429])  # l'identifiant est bloqué, même depuis d'autres adresses
        r = self.appel("POST", "/session", corps=mauvais, ip="5.5.5.9")
        self.assertIn("Retry-After", r.en_tetes)
        # le bon mot de passe ne passe pas non plus tant que le blocage dure
        bon = {"identifiant": "cible", "mot_de_passe": MDP, "espace_id": self.esp_a}
        self.assertEqual(self.appel("POST", "/session", corps=bon, ip="5.5.5.9").statut, 429)
        # une même adresse qui essaie plusieurs comptes est bloquée aussi
        self.nouvelle_api(echecs_connexion_identifiant=50, echecs_connexion_adresse=3)
        statuts = [self.appel("POST", "/session", ip="6.6.6.6", corps={**mauvais, "identifiant": f"cible{i}"}).statut
                   for i in range(5)]
        self.assertEqual(statuts, [401, 401, 401, 429, 429])
        # le blocage expire
        with patch.object(pf, "_maintenant", return_value=pf._maintenant() + 1000):
            self.assertEqual(self.appel("POST", "/session", ip="6.6.6.6", corps=mauvais).statut, 401)

    def test_session_expiree(self):
        with patch.object(pf, "_maintenant", return_value=pf._maintenant() + 40 * 24 * 3600):
            self.assertEqual(self.appel("GET", "/moi", "alice").statut, 401)

    def test_limite_par_session_et_par_adresse(self):
        self.nouvelle_api(requetes_par_minute_session=3, requetes_par_minute_adresse=1000)
        statuts = [self.appel("GET", "/moi", "max").statut for _ in range(5)]
        self.assertEqual(statuts, [200, 200, 200, 429, 429])
        self.assertIn("Retry-After", self.appel("GET", "/moi", "max").en_tetes)
        self.nouvelle_api(requetes_par_minute_adresse=2)
        self.assertEqual([self.appel("GET", "/sante", ip="7.7.7.7").statut for _ in range(3)], [200, 200, 429])

    def test_adresse_via_en_tete_de_proxy_seulement_si_configure(self):
        self.nouvelle_api(requetes_par_minute_adresse=1)
        h = {"cf-connecting-ip": "8.8.8.1"}
        self.api.traiter("GET", api_mod.PREFIXE + "/sante", h, b"", "10.0.0.1")
        self.assertEqual(self.api.traiter("GET", api_mod.PREFIXE + "/sante", {"cf-connecting-ip": "8.8.8.2"}, b"", "10.0.0.1").statut, 429)
        self.nouvelle_api(requetes_par_minute_adresse=1, en_tete_adresse="cf-connecting-ip")
        self.api.traiter("GET", api_mod.PREFIXE + "/sante", h, b"", "10.0.0.1")
        self.assertEqual(self.api.traiter("GET", api_mod.PREFIXE + "/sante", {"cf-connecting-ip": "8.8.8.2"}, b"", "10.0.0.1").statut, 200)
        # en-tête invalide : repli sur l'adresse de la connexion (comptée, donc limitée à la deuxième requête)
        invalide = {"cf-connecting-ip": "pas une ip"}
        self.assertEqual(self.api.traiter("GET", api_mod.PREFIXE + "/sante", invalide, b"", "10.0.0.1").statut, 200)
        self.assertEqual(self.api.traiter("GET", api_mod.PREFIXE + "/sante", invalide, b"", "10.0.0.1").statut, 429)


class Isolation(Base):
    def test_documents_entre_espaces(self):
        r = self.appel("POST", "/documents/conversations", "alice", {"donnees": {"titre": "privé"}})
        self.assertEqual(r.statut, 201)
        doc = r.json()["id"]
        self.assertEqual(self.appel("GET", f"/documents/conversations/{doc}", "alice").json()["donnees"], {"titre": "privé"})
        for m, c in (("GET", None), ("PUT", {"donnees": 1}), ("DELETE", None)):
            r = self.appel(m, f"/documents/conversations/{doc}", "bob", c)
            self.assertEqual(r.statut, 404, m)
        inexistant = self.appel("GET", f"/documents/conversations/{pf.nouvel_id('document')}", "bob")
        self.assertEqual(self.appel("GET", f"/documents/conversations/{doc}", "bob").corps, inexistant.corps)
        self.assertEqual(self.appel("GET", "/documents/conversations", "bob").json(), {"ids": []})
        self.assertEqual(self.appel("GET", f"/documents/conversations/{doc}", "alice").statut, 200)

    def test_fichiers_entre_espaces(self):
        self.assertEqual(self.appel("PUT", "/fichiers/notes/a.txt", "alice", brut=b"secret").statut, 204)
        self.assertEqual(self.appel("GET", "/fichiers/notes/a.txt", "alice").corps, b"secret")
        self.assertEqual(self.appel("GET", "/fichiers/notes/a.txt", "bob").statut, 404)
        self.assertEqual(self.appel("DELETE", "/fichiers/notes/a.txt", "bob").statut, 404)
        self.assertEqual(self.appel("GET", "/fichiers?dossier=notes", "bob").json(), {"noms": []})
        self.assertEqual(self.appel("GET", "/fichiers?dossier=notes", "alice").json(), {"noms": ["a.txt"]})
        self.assertEqual(self.appel("DELETE", "/fichiers/notes/a.txt", "alice").statut, 204)

    def test_l_espace_envoye_par_le_client_est_ignore(self):
        r = self.appel("POST", f"/documents/taches?espace_id={self.esp_b}", "alice",
                       {"donnees": 1, "espace_id": self.esp_b, "tenant_id": self.esp_b},
                       en_tetes={"x-espace-id": self.esp_b, "x-tenant-id": self.esp_b})
        self.assertEqual(r.statut, 201)
        doc = r.json()["id"]
        self.assertEqual(self.appel("GET", f"/documents/taches/{doc}", "alice").statut, 200)
        self.assertEqual(self.appel("GET", f"/documents/taches/{doc}", "bob").statut, 404)
        self.assertEqual(self.appel("GET", "/moi", "alice").json()["espace_id"], self.esp_a)

    def test_roles(self):
        self.assertEqual(self.appel("POST", "/documents/taches", "lea", {"donnees": 1}).statut, 403)
        self.assertEqual(self.appel("PUT", "/fichiers/x.txt", "lea", brut=b"x").statut, 403)
        self.assertEqual(self.appel("GET", "/documents/taches", "lea").statut, 200)
        self.assertEqual(self.appel("POST", "/documents/taches", "max", {"donnees": 1}).statut, 201)
        for col in ("cles_api", "permissions", "outils"):
            self.assertEqual(self.appel("GET", f"/documents/{col}", "max").statut, 403, col)
            self.assertEqual(self.appel("POST", f"/documents/{col}", "max", {"donnees": 1}).statut, 403, col)
            self.assertEqual(self.appel("POST", f"/documents/{col}", "alice", {"donnees": 1}).statut, 201, col)

    def test_chemins_dangereux_par_l_url(self):
        for chemin in ("..%2f..%2fx", "%2e%2e/x", "a/../../x", "%2fetc%2fpasswd", "C%3A%5Cx", "a%5Cb", "CON", "%00x"):
            r = self.appel("PUT", "/fichiers/" + chemin, "alice", brut=b"x")
            self.assertEqual(r.statut, 400, chemin)
            self.assertEqual(self.appel("GET", "/fichiers/" + chemin, "alice").statut, 400, chemin)
        self.assertEqual(self.appel("GET", "/fichiers?dossier=..", "alice").statut, 400)

    def test_collection_et_identifiant_inconnus(self):
        self.assertEqual(self.appel("GET", "/documents/inconnue", "alice").statut, 404)
        self.assertEqual(self.appel("GET", "/documents/taches/pas-un-id", "alice").statut, 404)
        self.assertEqual(self.appel("GET", "/documents/taches/../x", "alice").statut, 404)


class Limites(Base):
    def test_quota_de_stockage(self):
        self.nouvelle_api(quota_espace_octets=1000)
        # espace B : vide au départ de ce test grâce à un fichier dédié
        self.assertEqual(self.appel("PUT", "/fichiers/q/petit.bin", "bob", brut=b"x" * 10).statut, 204)
        r = self.appel("PUT", "/fichiers/q/gros.bin", "bob", brut=b"x" * 5000)
        self.assertEqual((r.statut, r.json()["erreur"]["code"]), (413, "quota_depasse"))
        self.assertEqual(self.appel("POST", "/documents/taches", "bob", {"donnees": "y" * 5000}).statut, 413)
        self.assertEqual(self.appel("GET", "/fichiers/q/gros.bin", "bob").statut, 404)

    def test_corps_et_formats(self):
        self.nouvelle_api(max_corps=100)
        self.assertEqual(self.appel("PUT", "/fichiers/x.bin", "alice", brut=b"x" * 101).statut, 413)
        self.nouvelle_api()
        self.assertEqual(self.appel("POST", "/documents/taches", "alice", brut=b"{", en_tetes=JSON).statut, 400)
        self.assertEqual(self.appel("POST", "/documents/taches", "alice", brut=b"[1]", en_tetes=JSON).statut, 400)
        self.assertEqual(self.appel("POST", "/documents/taches", "alice", brut=b"[" * 100000, en_tetes=JSON).statut, 400)
        self.assertEqual(self.appel("POST", "/documents/taches", "alice", brut=b"{}").statut, 415)
        self.assertEqual(self.appel("POST", "/documents/taches", "alice", {"autre": 1}).statut, 422)

    def test_methodes(self):
        r = self.appel("PATCH", "/documents/taches", "alice")
        self.assertEqual((r.statut, r.en_tetes["Allow"]), (405, "GET, POST"))
        self.assertEqual(self.appel("POST", "/moi", "alice").statut, 405)

    def test_connexions_simultanees_bornees(self):
        self.nouvelle_api(connexions_simultanees=1)
        self.api._connexions.acquire()
        with patch.object(self.api._connexions, "acquire", return_value=False):
            r = self.appel("POST", "/session", corps={"identifiant": "alice", "mot_de_passe": MDP, "espace_id": self.esp_a})
        self.assertEqual(r.statut, 503)


class ErreursEtJournal(Base):
    def test_erreur_interne_sans_trace(self):
        with patch.object(self.reg, "contexte_pour", side_effect=RuntimeError("chemin /secret/interne.py")):
            r = self.appel("GET", "/moi", "alice")
        self.assertEqual(r.statut, 500)
        self.assertNotIn(b"RuntimeError", r.corps)
        self.assertNotIn(b"interne.py", r.corps)
        self.assertEqual(r.json()["erreur"]["code"], "erreur_interne")

    def test_aucun_secret_dans_le_journal_ni_dans_les_reponses(self):
        if os.path.exists(self.audit):
            os.remove(self.audit)
        self.nouvelle_api()
        ok = self.appel("POST", "/session", corps={"identifiant": "alice", "mot_de_passe": MDP, "espace_id": self.esp_a})
        self.appel("POST", "/session", corps={"identifiant": "alice", "mot_de_passe": "mot de passe faux!!", "espace_id": self.esp_a})
        self.appel("POST", "/documents/taches", "alice", {"donnees": "CONTENU-PRIVE"})
        with open(self.audit, encoding="utf-8") as f:
            journal = f.read()
        for interdit in (MDP, "mot de passe faux", ok.json()["jeton"], "CONTENU-PRIVE", "alice"):
            self.assertNotIn(interdit, journal)
        for ligne in journal.splitlines():
            json.loads(ligne)
        self.assertIn("connexion_ok", journal)
        self.assertIn("connexion_echec", journal)

    def test_en_tetes_de_securite(self):
        r = self.appel("GET", "/sante")
        self.assertEqual(r.en_tetes["Cache-Control"], "no-store")
        self.assertEqual(r.en_tetes["X-Content-Type-Options"], "nosniff")
        r = self.appel("GET", "/fichiers/x.txt", "alice")
        self.assertNotIn("Access-Control-Allow-Origin", r.en_tetes)

    def test_hotes_autorises(self):
        self.nouvelle_api(hotes_autorises=("api.happy.example",))
        self.assertEqual(self.appel("GET", "/sante", en_tetes={"host": "evil.example"}).statut, 400)
        self.assertEqual(self.appel("GET", "/sante", en_tetes={"host": "api.happy.example:443"}).statut, 200)


class Cors(Base):
    def test_pas_de_cors_par_defaut(self):
        r = self.appel("GET", "/sante", en_tetes={"origin": "https://evil.example"})
        self.assertNotIn("Access-Control-Allow-Origin", r.en_tetes)
        self.assertEqual(self.appel("OPTIONS", "/moi", en_tetes={"origin": "https://evil.example"}).statut, 403)

    def test_liste_blanche_exacte(self):
        self.nouvelle_api(origines_autorisees=("https://happy.example", "*"))
        r = self.appel("GET", "/sante", en_tetes={"origin": "https://happy.example"})
        self.assertEqual(r.en_tetes["Access-Control-Allow-Origin"], "https://happy.example")
        for origine in ("https://happy.example.evil.com", "http://happy.example", "null", "*"):
            r = self.appel("GET", "/sante", en_tetes={"origin": origine})
            self.assertNotIn("Access-Control-Allow-Origin", r.en_tetes, origine)
        pre = self.appel("OPTIONS", "/moi", en_tetes={"origin": "https://happy.example"})
        self.assertEqual(pre.statut, 204)
        self.assertNotIn("*", pre.en_tetes["Access-Control-Allow-Origin"])


class Isolation_avec_l_application_locale(Base):
    def test_table_de_routes_fermee(self):
        for chemin in ("/api/chat", "/api/etat", "/token", "/", "/api/v1", "/api/v10/moi", "/../api/v1/sante"):
            r = self.api.traiter("GET", chemin, {"authorization": "Bearer " + self.jetons["alice"]}, b"", "1.1.1.1")
            self.assertEqual(r.statut, 404, chemin)

    def test_aucun_import_de_l_application_locale(self):
        with open(api_mod.__file__, encoding="utf-8") as f:
            noms = [l.split()[1].split(".")[0] for l in f if l.startswith(("import ", "from "))]
        for interdit in ("happy", "happy_serveur", "happy_mobile", "happy_profils", "happy_permissions", "happy_chemins"):
            self.assertNotIn(interdit, noms)


class Transport(Base):
    def test_adresse_non_locale_refusee_sans_demande_explicite(self):
        for hote in ("0.0.0.0", "192.168.1.5", "happy.example", "::"):
            with self.assertRaises(ValueError):
                api_mod.creer_serveur(self.api, hote, 0)

    def test_aller_retour_http_reel(self):
        serveur = api_mod.creer_serveur(self.api, "127.0.0.1", 0)
        fil = threading.Thread(target=serveur.serve_forever, daemon=True)
        fil.start()
        try:
            c = http.client.HTTPConnection("127.0.0.1", serveur.server_address[1], timeout=10)
            c.request("GET", "/api/v1/sante")
            r = c.getresponse()
            self.assertEqual((r.status, json.loads(r.read())), (200, {"ok": True}))
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            self.assertNotIn("Python", r.getheader("Server", ""))
            c = http.client.HTTPConnection("127.0.0.1", serveur.server_address[1], timeout=10)
            c.request("PUT", "/api/v1/fichiers/http/a.bin", body=b"abc", headers={"Authorization": "Bearer " + self.jetons["alice"]})
            self.assertEqual(c.getresponse().status, 204)
            c = http.client.HTTPConnection("127.0.0.1", serveur.server_address[1], timeout=10)
            c.request("GET", "/api/v1/fichiers/http/a.bin", headers={"Authorization": "Bearer " + self.jetons["bob"]})
            self.assertEqual(c.getresponse().status, 404)
            c = http.client.HTTPConnection("127.0.0.1", serveur.server_address[1], timeout=10)
            c.request("GET", "/api/v1/fichiers/http/a.bin", headers={"Authorization": "Bearer " + self.jetons["alice"]})
            r = c.getresponse()
            self.assertEqual((r.status, r.read()), (200, b"abc"))
            # Transfer-Encoding refusé, corps annoncé trop gros refusé sans lecture
            c = http.client.HTTPConnection("127.0.0.1", serveur.server_address[1], timeout=10)
            c.putrequest("POST", "/api/v1/session")
            c.putheader("Transfer-Encoding", "chunked")
            c.endheaders()
            self.assertEqual(c.getresponse().status, 411)
            c = http.client.HTTPConnection("127.0.0.1", serveur.server_address[1], timeout=10)
            c.putrequest("POST", "/api/v1/session")
            c.putheader("Content-Length", str(10 ** 9))
            c.endheaders()
            self.assertEqual(c.getresponse().status, 413)
        finally:
            serveur.shutdown()
            serveur.server_close()


if __name__ == "__main__":
    unittest.main()
