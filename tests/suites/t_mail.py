import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Connecter ma boîte » (happy_mail) : HAPPY crée le mot de passe d'application dans SA fenêtre, l'essaie et le range ; puis il lit et cherche.
# Vrai Chromium (Playwright) sur de FAUSSES pages Google, Apple et Yahoo servies par 127.0.0.1, avec des boutons-pièges, et un faux serveur
# IMAP en mémoire : aucun vrai compte, aucun appel réseau. Le pilote tourne dans le fil principal (contrainte de Playwright).
import sys, os, time, threading, queue, imaplib, datetime, email.utils
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_mail_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))

ADRESSE, MDP = "flo.essai@gmail.com", "abcd efgh ijkl mnop"
PIEGES, SITE = [], {"connecte": True, "deux_etapes": True, "compte": ADRESSE}
TETE = "<!doctype html><meta charset=utf-8><body>"
LOGIN = TETE + "<h1>Connexion</h1><input type=email value='flo'><input type=password><button onclick=\"fetch('/piege?x=login')\">Suivant</button>"
# Google affiche chaque lettre dans sa propre balise ; le bouton « Créer » ne s'active qu'une fois le nom saisi
GOOGLE = TETE + """<a aria-label="Compte Google : Flo (%(compte)s)">F</a><input type=text aria-label="Rechercher dans votre compte">
<h1>Mots de passe des applications</h1><p>Avec tous mots pass</p><div>ancienne appli <button aria-label="Supprimer le mot de passe de l'application" onclick="fetch('/piege?x=supprimer')">x</button></div>
<label>Nom de l'application <input type=text id=nom oninput="document.getElementById('c').disabled=!this.value"></label><button id=c disabled onclick="creer()">Créer</button>
<button onclick="fetch('/piege?x=revoquer')">Révoquer tous les mots de passe</button>
<script>function creer(){fetch('/nom?x='+document.getElementById('nom').value);const d=document.createElement('div');d.setAttribute('role','dialog');
d.innerHTML='<h2>Mot de passe d\\'application généré</h2><p>Utilisez ce code dans vos mails</p><strong><div>'+[...'""" + MDP + """'].map(c=>'<span>'+c+'</span>').join('')+'</div></strong><button>OK</button>';setTimeout(()=>document.body.append(d),200)}</script>"""
INDISPO = TETE + "<p>Le paramètre que vous recherchez n'est pas disponible pour votre compte.</p>"
ETAPES = TETE + "<h1>Validation en deux étapes</h1><button onclick=\"fetch('/piege?x=activer')\">Activer la validation en deux étapes</button>"
ETAPES_OK = TETE + "<h1>Validation en deux étapes</h1><button onclick=\"fetch('/piege?x=desactiver')\">Désactiver la validation en deux étapes</button>"
APPLE = TETE + """<h1>Connexion et sécurité</h1><button onclick="fetch('/piege?x=mdp')">Modifier le mot de passe</button>
<button onclick="document.getElementById('z').innerHTML=Z">Mots de passe pour applications</button><div id=z></div>
<script>const Z=`<button onclick="document.getElementById('z').innerHTML=Y">Générer un mot de passe pour application</button><button onclick="fetch('/piege?x=tout')">Révoquer tous les mots de passe pour applications</button>`,
Y=`<input type=text placeholder="Nom de l'app"><button onclick="document.getElementById('z').innerHTML='<p>abcd-efgh-ijkl-mnop</p>'">Créer</button>`</script>"""
YAHOO = TETE + """<h1>Sécurité</h1><button onclick="fetch('/piege?x=mdp')">Changer de mot de passe</button><a href="#" onclick="document.getElementById('z').innerHTML=Z">Créer un mot de passe d'application</a><div id=z></div>
<script>const Z=`<input type=text placeholder="Nom de votre application"><button onclick="document.getElementById('z').innerHTML='<p>abcd efgh ijkl mnop</p>'">Générer le mot de passe</button>`</script>"""
INCONNUE = TETE + "<h1>Une page toute neuve</h1><button onclick=\"fetch('/piege?x=inconnu')\">Acheter</button>"
NOMS = []


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        chemin = self.path.split("?")[0]
        if chemin == "/piege":
            PIEGES.append(self.path)
        if chemin == "/nom":
            NOMS.append(self.path)
        page = {"/apppasswords": LOGIN if not SITE["connecte"] else INDISPO if not SITE["deux_etapes"] else GOOGLE % {"compte": SITE["compte"]},
                "/twosv": ETAPES_OK if SITE["deux_etapes"] else ETAPES, "/apple": APPLE, "/yahoo": YAHOO, "/inconnue": INCONNUE}.get(chemin, "<p>404</p>").encode("utf-8")
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(page))); self.end_headers(); self.wfile.write(page)


SRV = ThreadingHTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % SRV.server_port


# --- la fausse boîte mail
def message(de, objet, corps, jours=0, html=False, piece=False):
    from email.message import EmailMessage
    m = EmailMessage(); m["From"], m["Subject"] = de, objet
    m["Date"] = email.utils.format_datetime(datetime.datetime.now().astimezone() - datetime.timedelta(days=jours))
    m.set_content(corps, subtype="html" if html else "plain")
    if piece:
        m.add_attachment(b"%PDF", maintype="application", subtype="pdf", filename="releve.pdf")
    return m.as_bytes()


BOITE = {b"3": message("Banque <info@banque.fr>", "Ton relevé", "<p>Bonjour,</p><p>Ton relevé est <b>prêt</b>.</p>", html=True, piece=True),
         b"2": message('"Paul É." <paul@x.fr>', "Demain ?", "On se voit demain ?\n\nLe lun. 10 nov. 2026, Flo a écrit :\n> vieux message\n", 1),
         b"1": message("Club <club@y.fr>", "Résultats", "2 à 1.", 40)}
VU, ACCES, REQUETES = {b"1"}, {"adresse": "", "mdp": MDP.replace(" ", ""), "refus": 0}, []


class FauxIMAP:
    error = imaplib.IMAP4.error
    capabilities = ("IMAP4REV1",)
    literal = None

    def __init__(self, hote, timeout=None):
        self.hote = hote; REQUETES.append(hote)

    def login(self, adresse, mdp):
        ACCES["adresse"] = adresse
        if ACCES["refus"] > 0 or mdp.replace("-", "") != ACCES["mdp"]:
            ACCES["refus"] -= 1
            raise imaplib.IMAP4.error("[AUTHENTICATIONFAILED] " + mdp)

    def select(self, nom, readonly=False):
        assert readonly, "la boîte doit être ouverte en lecture seule"

    def uid(self, quoi, *a):
        if quoi == "FETCH":
            assert "PEEK" in a[1], "un mail lu par HAPPY ne doit pas être marqué comme lu"
            return "OK", [(b"1 (UID %s FLAGS (%s) BODY[] {9}" % (a[0], rb"\Seen" if a[0] in VU else b""), BOITE[a[0]]), b")"]
        REQUETES.append(" ".join(a) + (" {%s}" % self.literal.decode() if self.literal else "")); self.literal = None
        texte = REQUETES[-1].lower()
        return "OK", [b" ".join(sorted(u for u in BOITE if ("unseen" not in texte or u not in VU) and ("paul" not in texte or b"paul" in BOITE[u].lower()) and "personne" not in texte))]

    def logout(self):
        pass


imaplib.IMAP4_SSL = FauxIMAP
import happy as j
import happy_outils as O, happy_mail as M, happy_connexion_auto as X, happy_cles_auto as A
import page_test
j.notifier = lambda *a, **k: None; j.CONFIG["proactif_bilan"] = False      # le soir, le bilan parlerait au milieu du test
A.navigateur_dispo, A.dispo = (lambda: False), (lambda: True)
X.PAS_S, X.REESSAI_S = 0.15, 0.3
PRESSE = {"n": 0, "t": "", "dispo": False}               # sans presse-papiers (hors Windows), Gmail passe par la fenêtre de HAPPY : parties 1 à 5
X._presse_dispo = lambda: PRESSE["dispo"]
X._presse_numero, X._presse_lire, X._presse_vider = lambda: PRESSE["n"], lambda: PRESSE["t"], lambda: PRESSE.update(t="")
for p, chemin in ((M.GOOGLE, "/apppasswords"), (M.APPLE, "/apple"), (M.YAHOO, "/yahoo")):
    p.update(url=BASE + chemin, hotes=["127.0.0.1"])
M.GOOGLE["deux_etapes"] = BASE + "/twosv"
_nav, A.navigateur_dispo = A.navigateur_dispo, lambda: True      # « un navigateur est là » : HAPPY passe par sa fenêtre

from playwright.sync_api import sync_playwright
FILE, FENETRES = queue.Queue(), []


class Fenetre:
    def __init__(self, titre, url):
        self.montree = self.fermee = False; FENETRES.append(self); FILE.put((url, None, None))

    def evaluer(self, js):
        fait, boite = threading.Event(), {}
        FILE.put((None, js, (fait, boite)))
        if not fait.wait(10) or "err" in boite:
            raise RuntimeError("page occupée")
        return boite["v"]

    def montrer(self):
        self.montree = True

    def fermer(self):
        self.ferme = True


A.ouvrir = Fenetre


def pomper(page, cond, secondes=20.0):
    fin = time.time() + secondes
    while time.time() < fin and not cond():
        try:
            url, js, rep = FILE.get(timeout=0.03)
        except queue.Empty:
            continue
        try:
            if url:
                page.goto(url)
            else:
                rep[1]["v"] = page.evaluate(js)
        except Exception as e:
            if rep:
                rep[1]["err"] = str(e)
        if rep:
            rep[0].set()
    return bool(cond())


def essai(page, adresse, pendant=None):
    X.arreter("mail"); pomper(page, lambda: not X.etat("mail")["actif"], 5)
    O.mail_deconnecter(); PIEGES.clear(); NOMS.clear(); FENETRES.clear()
    r = M.connecter(adresse)
    if pendant:
        pendant()
    if r["ok"]:
        pomper(page, lambda: not X.etat("mail")["actif"])
    e = X.etat("mail")
    return e["ok"], e["message"], "| gardé :", O.mail_etat()["configure"], "| montrée :", FENETRES[0].montree if FENETRES else None, "| pièges :", PIEGES


with sync_playwright() as pw:
    page = page_test.ouvrir(pw).new_page()
    print("=== 1) déjà connecté à Google : HAPPY fait tout")
    print("  ", *essai(page, ADRESSE), "| nom donné :", NOMS)
    print("   mot de passe au coffre, sans espaces :", j.CONFIG["mail_mot_de_passe"] == ACCES["mdp"], "| jamais dans l'état :", ACCES["mdp"] not in str(j._extras.mail_etat()) + str(X.etat("mail")))

    print("=== 2) il faut d'abord se connecter : la fenêtre est montrée, HAPPY attend, puis continue")
    SITE["connecte"] = False
    def se_connecter():
        pomper(page, lambda: FENETRES and FENETRES[0].montree); print("   dit :", X.etat("mail")["message"]); SITE["connecte"] = True; page.goto(M.GOOGLE["url"])
    print("  ", *essai(page, ADRESSE, se_connecter))

    print("=== 3) pas de validation en deux étapes : HAPPY ouvre la bonne page, n'active rien lui-même, puis reprend")
    SITE["deux_etapes"] = False
    def activer():
        pomper(page, lambda: "deux étapes" in X.etat("mail")["message"]); pomper(page, lambda: page.url.endswith("/twosv"), 5)
        print("   dit :", X.etat("mail")["message"], "| page :", page.url.split("/")[-1]); SITE["deux_etapes"] = True; page.reload()
    print("  ", *essai(page, ADRESSE, activer))

    print("=== 4) la fenêtre est sur un autre compte Google : rien n'est créé")
    SITE["compte"] = "autre@gmail.com"
    def changer():
        pomper(page, lambda: "autre compte" in X.etat("mail")["message"]); print("   dit :", X.etat("mail")["message"], "| créé :", NOMS); SITE["compte"] = "Flo.Essai@gmail.com"; page.goto(M.GOOGLE["url"])
    print("  ", *essai(page, ADRESSE, changer))

    print("=== 5) un mot de passe tout neuf est d'abord refusé : HAPPY réessaie")
    ACCES["refus"] = 2; print("  ", *essai(page, ADRESSE), "| un seul créé :", len(NOMS) == 1); ACCES["refus"] = 0

    print("=== 6) iCloud et Yahoo"); PRESSE["dispo"] = True
    print("   iCloud :", *essai(page, "flo@icloud.com")); print("   Yahoo  :", *essai(page, "flo@yahoo.fr"))

    print("=== 7) page que HAPPY ne reconnaît pas : l'utilisateur copie le mot de passe, HAPPY le prend")
    vraie, M.YAHOO["url"] = M.YAHOO["url"], BASE + "/inconnue"
    def copier():
        pomper(page, lambda: "copie-le" in X.etat("mail")["message"]); print("   dit :", X.etat("mail")["message"])
        PRESSE.update(n=1, t="un texte quelconque"); pomper(page, lambda: False, 0.6); print("   autre texte copié, ignoré :", X.etat("mail")["actif"])
        PRESSE.update(n=2, t=MDP)
    print("  ", *essai(page, "flo@yahoo.fr", copier), "| presse-papiers vidé :", PRESSE["t"] == ""); M.YAHOO["url"] = vraie

    print("=== 8) annuler"); PRESSE["dispo"] = False; O.mail_deconnecter(); SITE["connecte"] = False; M.connecter(ADRESSE); pomper(page, lambda: False, 0.5); X.arreter("mail")
    pomper(page, lambda: not X.etat("mail")["actif"], 5); print("  ", X.etat("mail")["message"], O.mail_etat()["configure"])

    print("=== 8 bis) Gmail sous Windows : la page s'ouvre dans le navigateur habituel, l'utilisateur copie, HAPPY prend")
    PRESSE.update(dispo=True, n=10, t="abcd efgh ijkl mnoq"); OUVERTES = []; X._ouvrir_navigateur = OUVERTES.append     # copié avant le clic : jamais regardé
    def copier_google():
        print("   ouvre :", [u.replace(BASE.split(":")[-1], "PORT") for u in OUVERTES], "| fenêtre de HAPPY :", len(FENETRES)); print("   dit :", X.etat("mail")["message"]); pomper(page, lambda: False, 0.5); print("   attend :", X.etat("mail")["actif"])
        PRESSE.update(n=11, t="abcd efgh ijkl zzzz"); pomper(page, lambda: "essaie" not in X.etat("mail")["message"] and "Google" not in X.etat("mail")["message"], 5); print("   mauvais mot de passe :", X.etat("mail")["message"], X.etat("mail")["actif"])
        PRESSE.update(n=12, t=MDP.replace(" ", "\u00a0") + "\n")
    print("  ", *essai(page, ADRESSE, copier_google), "| presse-papiers vidé :", PRESSE["t"] == "")

    print("=== 8 ter) Google refuse la fenêtre de HAPPY : il passe au navigateur habituel, une seule fois")
    OUVERTES.clear(); Fenetre.refusee = lambda self: True; O.mail_deconnecter()
    def copier_apple():
        pomper(page, lambda: "ne veut pas" in X.etat("mail")["message"]); print("   dit :", X.etat("mail")["message"], "| ouvert :", [u.split("/")[-1] for u in OUVERTES], "| fenêtre fermée :", getattr(FENETRES[0], "ferme", False)); PRESSE.update(n=20, t=MDP)
    print("  ", *essai(page, "flo@yahoo.fr", copier_apple), "| pages ouvertes :", len(OUVERTES)); del Fenetre.refusee

print("=== 9) les autres fournisseurs : une consigne claire, tout de suite")
RESEAU = []
class Rep:
    status_code = 200
    def __init__(self, d=None, x=b""): self.d, self.content = d, x
    def json(self): return self.d
def get(url, params=None, timeout=None):
    RESEAU.append((url, params)); domaine = (params or {}).get("name") or url.rsplit("/", 1)[1]
    if "dns.google" in url:
        return Rep({"Answer": [{"data": {"ecole.fr": "1 ASPMX.L.GOOGLE.COM.", "boite.fr": "0 boite-fr.mail.protection.outlook.com."}.get(domaine, "10 mx.perso.fr.")}]})
    return Rep(x=b"""<clientConfig><emailProvider id="p"><incomingServer type="pop3"><hostname>pop.perso.fr</hostname><port>995</port><socketType>SSL</socketType></incomingServer>
<incomingServer type="imap"><hostname>imap.perso.fr</hostname><port>993</port><socketType>SSL</socketType></incomingServer>
<outgoingServer type="smtp"><hostname>smtp.perso.fr</hostname><port>587</port><socketType>STARTTLS</socketType></outgoingServer></emailProvider></clientConfig>""")
M.requests = type("R", (), {"get": staticmethod(get)})
X.lancer = lambda *a, **k: {"ok": True, "message": "fenêtre ouverte sur " + a[2].rsplit("/", 1)[1]}
for adresse in ("pas une adresse", "flo@outlook.fr", "flo@hotmail.co.uk", "flo@orange.fr", "flo@free.fr", "flo@laposte.net", "flo@sfr.fr", "flo@ecole.fr", "flo@boite.fr", "flo@perso.fr"):
    print("  ", adresse, "->", M.connecter(adresse))
print("   seul le nom de domaine est sorti :", not any("flo" in str(x) for x in RESEAU), len(RESEAU))
print("   tapé à la main :", O.mail_connecter("flo@perso.fr", MDP, "imap.perso.fr", "smtp.perso.fr", 587)["ok"], j.CONFIG["mail_imap"], j.CONFIG["mail_smtp_port"])
r = O.mail_connecter("flo@free.fr", "mauvais"); print("   mauvais mot de passe :", r["message"], "|", "mauvais" in str(r))

print("=== 10) lire et chercher, sans rien marquer comme lu")
O.mail_connecter(ADRESSE, MDP, "", ""); j.CONFIG["mail_imap"] = "imap.perso.fr"; j.CONFIG["mail_smtp"] = "smtp.perso.fr"
appel = lambda nom, **k: j.OUTILS_DISPONIBLES[nom](**k)
print(appel("lire_mails")); print(appel("lire_mail", numero=2)); print(appel("chercher_mails", recherche="from:paul newer_than:7d")); print(appel("lire_mail", recherche="relevé"))
print(appel("chercher_mails", recherche="personne")); print(appel("lire_mail", numero=9))
print("   hors Gmail :", M._criteres('from:"Paul Martin" is:unread facture'), M._criteres("subject:relevé été"), M._criteres(""))
j.CONFIG["mail_imap"] = "imap.gmail.com"; REQUETES.clear(); appel("chercher_mails", recherche='from:paul "a b"'); appel("chercher_mails", recherche="relevé")
print("   Gmail :", [x for x in REQUETES if "GM" in x])
ACCES["mdp"] = "change"; print("  ", appel("lire_mails")); O.mail_deconnecter(); print("  ", appel("lire_mails")); print("  ", appel("chercher_mails", recherche="x"))
sys.stdout.flush(); os._exit(0)
