"""Phase 7.1 -- identité et isolation. Lancer depuis la racine du projet :
    python -X utf8 -m unittest tests.plateforme.test_plateforme_phase71 -v     (ou : python tests/plateforme/test_plateforme_phase71.py)
"""
import copy
import dataclasses
import os
import pickle
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import happy_plateforme as pf

MDP = "un mot de passe assez long"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = pf.RegistreIdentite(os.path.join(self.tmp.name, "id", "identite.db"))
        self.stock = pf.StockageEspace(os.path.join(self.tmp.name, "donnees"))
        self.docs = pf.MagasinDocuments(self.stock)
        self.esp_a, self.esp_b = self.reg.creer_espace("A"), self.reg.creer_espace("B")
        self.ctx_a = self.contexte("alice", self.esp_a, pf.PROPRIETAIRE)
        self.ctx_b = self.contexte("bob", self.esp_b, pf.PROPRIETAIRE)

    def tearDown(self):
        self.tmp.cleanup()

    def contexte(self, nom, espace, role):
        usr = self.reg.creer_utilisateur(nom, MDP)
        self.reg.ajouter_membre(espace, usr, role)
        return self.reg.contexte_pour(self.reg.ouvrir_session(nom, MDP, espace).jeton)


class IdentifiantsEtContexte(Base):
    def test_identifiants_stricts(self):
        for g in pf.PREFIXES:
            ident = pf.nouvel_id(g)
            self.assertEqual(pf.valider_id(g, ident), ident)
            self.assertTrue(ident.startswith(pf.PREFIXES[g]) and len(ident) == len(pf.PREFIXES[g]) + 32)
        bons = pf.nouvel_id("espace")
        for mauvais in (None, 5, "", "esp_", bons + "\n", bons.upper(), bons[:-1], "usr_" + bons[4:], bons + "0", "../" + bons):
            with self.assertRaises(pf.IdentifiantInvalide):
                pf.valider_id("espace", mauvais)

    def test_contexte_non_fabricable(self):
        with self.assertRaises(pf.ContexteManquant):
            pf.ContexteRequete(utilisateur_id=pf.nouvel_id("utilisateur"), espace_id=self.esp_b,
                               session_id=pf.nouvel_id("session"), role=pf.PROPRIETAIRE, expire_a=2e9)
        with self.assertRaises(TypeError):
            class Faux(pf.ContexteRequete):
                pass

    def test_contexte_immuable_non_copiable_non_serialisable(self):
        with self.assertRaises(AttributeError):
            self.ctx_a.espace_id = self.esp_b
        with self.assertRaises(AttributeError):
            del self.ctx_a.role
        with self.assertRaises(TypeError):
            dataclasses.replace(self.ctx_a, espace_id=self.esp_b)
        with self.assertRaises(TypeError):
            pickle.dumps(self.ctx_a)
        self.assertIs(copy.copy(self.ctx_a), self.ctx_a)
        self.assertIs(copy.deepcopy(self.ctx_a), self.ctx_a)

    def test_refus_par_defaut_sans_contexte(self):
        faux = (None, "", {}, {"espace_id": self.esp_a}, self.esp_a, object(), 0)
        for ctx in faux:
            with self.assertRaises(pf.ContexteManquant):
                self.stock.lire_octets(ctx, "x.txt")
            with self.assertRaises(pf.ContexteManquant):
                self.stock.ecrire_octets(ctx, "x.txt", b"x")
            with self.assertRaises(pf.ContexteManquant):
                self.docs.lister(ctx, "conversations")
            with self.assertRaises(pf.ContexteManquant):
                pf.autoriser(ctx, "lire")

    def test_contexte_expire(self):
        self.stock.ecrire_octets(self.ctx_a, "x.txt", b"1")
        with patch.object(pf, "_maintenant", return_value=self.ctx_a.expire_a + 1):
            with self.assertRaises(pf.ContexteManquant):
                self.stock.lire_octets(self.ctx_a, "x.txt")


class Sessions(Base):
    def test_echecs_identiques(self):
        cas = [("alice", "mauvais mot de passe!", self.esp_a),   # mauvais mot de passe
               ("inconnu", MDP, self.esp_a),                      # utilisateur inconnu
               ("alice", MDP, self.esp_b),                        # pas membre de cet espace
               ("alice", MDP, pf.nouvel_id("espace")),            # espace inexistant
               ("alice", MDP, "n'importe quoi"),                  # identifiant d'espace mal formé
               ("al", MDP, self.esp_a), ("alice", None, self.esp_a)]
        messages = set()
        for ident, mdp, esp in cas:
            with self.assertRaises(pf.AuthentificationRefusee) as e:
                self.reg.ouvrir_session(ident, mdp, esp)
            messages.add(str(e.exception))
        self.assertEqual(len(messages), 1)

    def test_jeton_invalide(self):
        for j in (None, "", "hps_", "hps_" + "a" * 40, "x" * 50, 42, "hps_" + "a" * 500):
            with self.assertRaises(pf.SessionInvalide):
                self.reg.contexte_pour(j)

    def test_session_liee_a_son_espace(self):
        self.assertEqual(self.ctx_a.espace_id, self.esp_a)
        self.assertEqual(self.ctx_b.espace_id, self.esp_b)

    def test_expiration(self):
        s = self.reg.ouvrir_session("alice", MDP, self.esp_a, duree_s=3600)
        self.reg.contexte_pour(s.jeton)
        with patch.object(pf, "_maintenant", return_value=s.expire_a + 1):
            with self.assertRaises(pf.SessionInvalide):
                self.reg.contexte_pour(s.jeton)

    def test_duree_bornee(self):
        s = self.reg.ouvrir_session("alice", MDP, self.esp_a, duree_s=10 ** 12)
        self.assertLessEqual(s.expire_a - pf._maintenant(), pf.SESSION_DUREE_MAX_S + 5)

    def test_revocation(self):
        s = self.reg.ouvrir_session("alice", MDP, self.esp_a)
        self.reg.revoquer_session(s.session_id)
        with self.assertRaises(pf.SessionInvalide):
            self.reg.contexte_pour(s.jeton)

    def test_retrait_membre_revoque_et_effet_immediat(self):
        usr = self.reg.creer_utilisateur("carol", MDP)
        self.reg.ajouter_membre(self.esp_a, usr, pf.MEMBRE)
        s = self.reg.ouvrir_session("carol", MDP, self.esp_a)
        self.reg.contexte_pour(s.jeton)
        self.reg.retirer_membre(self.esp_a, usr)
        with self.assertRaises(pf.SessionInvalide):
            self.reg.contexte_pour(s.jeton)

    def test_changement_de_role_immediat(self):
        usr = self.reg.creer_utilisateur("dave", MDP)
        self.reg.ajouter_membre(self.esp_a, usr, pf.MEMBRE)
        s = self.reg.ouvrir_session("dave", MDP, self.esp_a)
        self.assertEqual(self.reg.contexte_pour(s.jeton).role, pf.MEMBRE)
        self.reg.ajouter_membre(self.esp_a, usr, pf.LECTEUR)
        self.assertEqual(self.reg.contexte_pour(s.jeton).role, pf.LECTEUR)

    def test_desactivation_utilisateur_et_espace(self):
        usr = self.reg.creer_utilisateur("erin", MDP)
        self.reg.ajouter_membre(self.esp_a, usr, pf.MEMBRE)
        s = self.reg.ouvrir_session("erin", MDP, self.esp_a)
        self.reg.desactiver_utilisateur(usr)
        with self.assertRaises(pf.SessionInvalide):
            self.reg.contexte_pour(s.jeton)
        with self.assertRaises(pf.AuthentificationRefusee):
            self.reg.ouvrir_session("erin", MDP, self.esp_a)
        s_b = self.reg.ouvrir_session("bob", MDP, self.esp_b)
        self.reg.desactiver_espace(self.esp_b)
        with self.assertRaises(pf.SessionInvalide):
            self.reg.contexte_pour(s_b.jeton)

    def test_mots_de_passe_et_jetons_jamais_en_clair(self):
        s = self.reg.ouvrir_session("alice", MDP, self.esp_a)
        with open(os.path.join(self.tmp.name, "id", "identite.db"), "rb") as f:
            brut = f.read()
        self.assertNotIn(MDP.encode(), brut)
        self.assertNotIn(s.jeton.encode(), brut)
        self.assertNotIn(s.jeton, repr(s))
        with self.reg._cx() as cx:
            h = cx.execute("SELECT mdp FROM utilisateurs WHERE identifiant='alice'").fetchone()[0]
        self.assertTrue(h.startswith("scrypt$32768$8$3$"))

    def test_mdp_et_identifiants_valides(self):
        with self.assertRaises(pf.DonneesInvalides):
            self.reg.creer_utilisateur("zoe", "court")
        with self.assertRaises(pf.DonneesInvalides):
            self.reg.creer_utilisateur("z o e", MDP)
        with self.assertRaises(pf.ConflitIdentite):
            self.reg.creer_utilisateur("  ALICE ", MDP)

    def test_chaque_session_a_son_propre_jeton(self):
        a = self.reg.ouvrir_session("alice", MDP, self.esp_a)
        b = self.reg.ouvrir_session("alice", MDP, self.esp_a)
        self.assertNotEqual(a.jeton, b.jeton)
        self.reg.revoquer_session(a.session_id)
        self.reg.contexte_pour(b.jeton)


class IsolationDonnees(Base):
    def test_deux_espaces_ne_voient_pas_les_fichiers_l_un_de_l_autre(self):
        self.stock.ecrire_octets(self.ctx_a, "notes/secret.txt", b"A")
        with self.assertRaises(pf.RessourceIntrouvable):
            self.stock.lire_octets(self.ctx_b, "notes/secret.txt")
        self.assertFalse(self.stock.existe(self.ctx_b, "notes/secret.txt"))
        self.assertEqual(self.stock.lister(self.ctx_b, "notes"), [])
        with self.assertRaises(pf.RessourceIntrouvable):
            self.stock.supprimer(self.ctx_b, "notes/secret.txt")
        self.stock.ecrire_octets(self.ctx_b, "notes/secret.txt", b"B")
        self.assertEqual(self.stock.lire_octets(self.ctx_a, "notes/secret.txt"), b"A")
        self.assertEqual(self.stock.lire_octets(self.ctx_b, "notes/secret.txt"), b"B")

    def test_identifiant_de_document_devine_ou_connu(self):
        doc = self.docs.creer(self.ctx_a, "conversations", {"titre": "privé"})
        self.assertEqual(self.docs.lire(self.ctx_a, "conversations", doc), {"titre": "privé"})
        for operation in (lambda: self.docs.lire(self.ctx_b, "conversations", doc),
                          lambda: self.docs.mettre_a_jour(self.ctx_b, "conversations", doc, {"x": 1}),
                          lambda: self.docs.supprimer(self.ctx_b, "conversations", doc)):
            with self.assertRaises(pf.RessourceIntrouvable):
                operation()
        self.assertEqual(self.docs.lister(self.ctx_b, "conversations"), [])
        self.assertEqual(self.docs.lire(self.ctx_a, "conversations", doc), {"titre": "privé"})
        # même message que pour un identifiant qui n'existe nulle part
        with self.assertRaises(pf.RessourceIntrouvable) as e1:
            self.docs.lire(self.ctx_b, "conversations", doc)
        with self.assertRaises(pf.RessourceIntrouvable) as e2:
            self.docs.lire(self.ctx_b, "conversations", pf.nouvel_id("document"))
        self.assertEqual(str(e1.exception), str(e2.exception))

    def test_document_copie_dans_un_autre_espace_est_refuse(self):
        doc = self.docs.creer(self.ctx_a, "souvenirs", {"a": 1})
        src = os.path.join(self.tmp.name, "donnees", "espaces", self.esp_a, "docs", "souvenirs", doc + ".json")
        dst_dir = os.path.join(self.tmp.name, "donnees", "espaces", self.esp_b, "docs", "souvenirs")
        os.makedirs(dst_dir)
        with open(src, "rb") as f, open(os.path.join(dst_dir, doc + ".json"), "wb") as g:
            g.write(f.read())
        with self.assertRaises(pf.RessourceIntrouvable):
            self.docs.lire(self.ctx_b, "souvenirs", doc)

    def test_ressource_d_un_autre_espace_refusee(self):
        r = pf.Ressource("document", pf.nouvel_id("document"), self.esp_b)
        with self.assertRaises(pf.AccesRefuse):
            pf.autoriser(self.ctx_a, "lire", r)
        pf.autoriser(self.ctx_b, "lire", r)

    def test_roles(self):
        lecteur = self.contexte("lea", self.esp_a, pf.LECTEUR)
        membre = self.contexte("max", self.esp_a, pf.MEMBRE)
        doc = self.docs.creer(self.ctx_a, "taches", {"t": 1})
        self.assertEqual(self.docs.lire(lecteur, "taches", doc), {"t": 1})
        with self.assertRaises(pf.AccesRefuse):
            self.docs.creer(lecteur, "taches", {})
        with self.assertRaises(pf.AccesRefuse):
            self.stock.ecrire_octets(lecteur, "f.txt", b"x")
        with self.assertRaises(pf.AccesRefuse):
            self.docs.supprimer(lecteur, "taches", doc)
        self.docs.creer(membre, "taches", {"t": 2})
        # collections sensibles : propriétaire seulement, y compris en lecture
        cle = self.docs.creer(self.ctx_a, "cles_api", {"fournisseur": "x"})
        for ctx in (membre, lecteur):
            with self.assertRaises(pf.AccesRefuse):
                self.docs.lire(ctx, "cles_api", cle)
            with self.assertRaises(pf.AccesRefuse):
                self.docs.creer(ctx, "permissions", {})
        with self.assertRaises(pf.AccesRefuse):
            pf.autoriser(membre, "administrer")

    def test_collection_et_donnees_invalides(self):
        with self.assertRaises(pf.DonneesInvalides):
            self.docs.creer(self.ctx_a, "../autre", {})
        with self.assertRaises(pf.DonneesInvalides):
            self.docs.creer(self.ctx_a, "conversations", {"x": object()})
        with self.assertRaises(pf.DonneesInvalides):
            self.docs.creer(self.ctx_a, "conversations", {"x": "a" * (pf.MAX_DOCUMENT_OCTETS + 1)})
        with self.assertRaises(pf.IdentifiantInvalide):
            self.docs.lire(self.ctx_a, "conversations", "../../x")

    def test_mise_a_jour_et_suppression(self):
        doc = self.docs.creer(self.ctx_a, "missions", {"v": 1})
        self.docs.mettre_a_jour(self.ctx_a, "missions", doc, {"v": 2})
        self.assertEqual(self.docs.lire(self.ctx_a, "missions", doc), {"v": 2})
        self.assertEqual(self.docs.lister(self.ctx_a, "missions"), [doc])
        self.docs.supprimer(self.ctx_a, "missions", doc)
        self.assertEqual(self.docs.lister(self.ctx_a, "missions"), [])


class Chemins(Base):
    def test_chemins_interdits(self):
        mauvais = ["../x", "a/../../x", "..", ".", "a/./b", "/etc/passwd", "C:\\x", "C:/x", "a\\b", "", None, 5,
                   "a//b", "a/", "x\x00y", "a\nb", "CON", "dossier/nul.txt", "COM1", "fin.", "espace ", ".tmp_x",
                   "．．/x", "a／．．／b", "a" * 300, "a/" + "b" * 200, "x:stream", "a*b", "a|b"]
        for chemin in mauvais:
            with self.assertRaises(pf.CheminInterdit, msg=repr(chemin)):
                self.stock.ecrire_octets(self.ctx_a, chemin, b"x")
            with self.assertRaises(pf.CheminInterdit, msg=repr(chemin)):
                self.stock.lire_octets(self.ctx_a, chemin)
        racine = os.path.join(self.tmp.name, "donnees")
        trouves = [n for _, _, fs in os.walk(racine) for n in fs]
        self.assertEqual(trouves, [])

    def test_pourcentages_non_decodes(self):
        self.stock.ecrire_octets(self.ctx_a, "%2e%2e/x", b"1")  # nom littéral, pas une remontée
        self.assertEqual(self.stock.lire_octets(self.ctx_a, "%2e%2e/x"), b"1")

    @unittest.skipIf(not hasattr(os, "symlink"), "liens symboliques indisponibles")
    def test_lien_symbolique_qui_sort_de_l_espace(self):
        dehors = os.path.join(self.tmp.name, "dehors")
        os.makedirs(dehors)
        with open(os.path.join(dehors, "secret.txt"), "wb") as f:
            f.write(b"hors espace")
        self.stock.ecrire_octets(self.ctx_a, "ok.txt", b"1")
        base_a = os.path.join(self.tmp.name, "donnees", "espaces", self.esp_a)
        try:
            os.symlink(dehors, os.path.join(base_a, "lien"))
            os.symlink(os.path.join(self.tmp.name, "donnees", "espaces", self.esp_b),
                       os.path.join(base_a, "lien_b"))
        except OSError:
            self.skipTest("création de lien symbolique refusée")
        for chemin in ("lien/secret.txt", "lien_b/x.txt"):
            with self.assertRaises(pf.CheminInterdit):
                self.stock.lire_octets(self.ctx_a, chemin)
            with self.assertRaises(pf.CheminInterdit):
                self.stock.ecrire_octets(self.ctx_a, chemin, b"x")
        self.assertNotIn("lien", self.stock.lister(self.ctx_a))

    def test_taille_maximale(self):
        with self.assertRaises(pf.DonneesInvalides):
            self.stock.ecrire_octets(self.ctx_a, "gros.bin", "texte")
        with patch.object(pf, "MAX_FICHIER_OCTETS", 4):
            with self.assertRaises(pf.DonneesInvalides):
                self.stock.ecrire_octets(self.ctx_a, "gros.bin", b"12345")

    def test_ecriture_atomique_sans_residu(self):
        self.stock.ecrire_octets(self.ctx_a, "d/f.txt", b"1")
        self.stock.ecrire_octets(self.ctx_a, "d/f.txt", b"2")
        self.assertEqual(self.stock.lister(self.ctx_a, "d"), ["f.txt"])
        self.assertEqual(self.stock.lire_octets(self.ctx_a, "d/f.txt"), b"2")

    def test_racine_obligatoire(self):
        with self.assertRaises(ValueError):
            pf.StockageEspace("")


class Migration(Base):
    def setUp(self):
        super().setUp()
        self.src = os.path.join(self.tmp.name, "ancien_happy")
        os.makedirs(os.path.join(self.src, "notes"))
        for nom, contenu in {"souvenirs.json": b'{"a":1}', "notes/n1.txt": b"note", "cles_api.json": b"SECRET",
                             "permissions.json": b"{}", "profils.json": b"{}", "token_telegram.txt": b"T",
                             ".env": b"K=1"}.items():
            with open(os.path.join(self.src, nom), "wb") as f:
                f.write(contenu)

    def migrer(self, ctx, fichiers, **kw):
        return pf.migrer_donnees_locales(self.stock, ctx, self.src, fichiers, **kw)

    def test_rien_n_est_importe_par_defaut(self):
        r = self.migrer(self.ctx_a, ["souvenirs.json", "notes/n1.txt"])
        self.assertFalse(r["applique"])
        self.assertEqual(r["a_copier"], ["souvenirs.json", "notes/n1.txt"])
        self.assertEqual(self.stock.lister(self.ctx_a, "import_local"), [])
        r = self.migrer(self.ctx_a, ["souvenirs.json"], confirme="oui")  # seul True compte
        self.assertFalse(r["applique"])
        self.assertEqual(self.stock.lister(self.ctx_a, "import_local"), [])

    def test_migration_confirmee_copie_sans_toucher_la_source(self):
        r = self.migrer(self.ctx_a, ["souvenirs.json", "notes/n1.txt"], confirme=True)
        self.assertTrue(r["applique"])
        self.assertEqual(r["copies"], ["souvenirs.json", "notes/n1.txt"])
        self.assertEqual(self.stock.lire_octets(self.ctx_a, "import_local/notes/n1.txt"), b"note")
        self.assertTrue(os.path.exists(os.path.join(self.src, "souvenirs.json")))
        self.assertEqual(self.stock.lister(self.ctx_b, "import_local"), [])  # l'autre espace ne reçoit rien

    def test_secrets_jamais_importes(self):
        r = self.migrer(self.ctx_a, ["cles_api.json", "permissions.json", "profils.json", "token_telegram.txt", ".env"],
                        confirme=True)
        self.assertEqual(r["copies"], [])
        self.assertEqual(len(r["refuses"]), 5)
        self.assertEqual(self.stock.lister(self.ctx_a, "import_local"), [])

    def test_pas_d_ecrasement(self):
        self.migrer(self.ctx_a, ["souvenirs.json"], confirme=True)
        with open(os.path.join(self.src, "souvenirs.json"), "wb") as f:
            f.write(b"change")
        r = self.migrer(self.ctx_a, ["souvenirs.json"], confirme=True)
        self.assertEqual(r["deja_presents"], ["souvenirs.json"])
        self.assertEqual(self.stock.lire_octets(self.ctx_a, "import_local/souvenirs.json"), b'{"a":1}')

    def test_proprietaire_obligatoire_et_liste_explicite(self):
        membre = self.contexte("max", self.esp_a, pf.MEMBRE)
        with self.assertRaises(pf.AccesRefuse):
            self.migrer(membre, ["souvenirs.json"], confirme=True)
        with self.assertRaises(pf.ContexteManquant):
            self.migrer(None, ["souvenirs.json"], confirme=True)
        for liste in ([], "souvenirs.json", None):
            with self.assertRaises(pf.DonneesInvalides):
                self.migrer(self.ctx_a, liste, confirme=True)
        with self.assertRaises(pf.DonneesInvalides):
            pf.migrer_donnees_locales(self.stock, self.ctx_a, os.path.join(self.tmp.name, "absent"), ["x"])

    def test_traversee_et_liens_refuses(self):
        os.makedirs(os.path.join(self.tmp.name, "hors"))
        with open(os.path.join(self.tmp.name, "hors", "x.txt"), "wb") as f:
            f.write(b"x")
        a_tester = ["../hors/x.txt", "/etc/passwd", "absent.txt", "notes"]
        if hasattr(os, "symlink"):
            try:
                os.symlink(os.path.join(self.tmp.name, "hors", "x.txt"), os.path.join(self.src, "lien.txt"))
                a_tester.append("lien.txt")
            except OSError:
                pass
        r = self.migrer(self.ctx_a, a_tester, confirme=True)
        self.assertEqual(r["copies"], [])
        self.assertEqual(len(r["refuses"]), len(a_tester))


class SansReseau(unittest.TestCase):
    def test_le_module_n_ouvre_aucun_port_et_ne_touche_pas_a_l_application_locale(self):
        chemin = os.path.join(os.path.dirname(pf.__file__), "happy_plateforme.py")
        with open(chemin, encoding="utf-8") as f:
            lignes = [l.strip() for l in f if l.startswith(("import ", "from "))]
        interdits = ("socket", "http", "urllib", "asyncio", "ssl", "happy", "happy_serveur", "happy_mobile",
                     "happy_profils", "happy_permissions", "happy_chemins", "socketserver", "flask", "fastapi")
        for l in lignes:
            nom = l.split()[1].split(".")[0]
            self.assertNotIn(nom, interdits, l)


if __name__ == "__main__":
    unittest.main()
