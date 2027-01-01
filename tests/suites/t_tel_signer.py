import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Signer l'installeur avec Face ID : préparer une fois sur le PC, puis signer depuis l'appli. Et tout ce qui ne doit pas signer.
# Le téléphone est un vrai navigateur avec un capteur simulé (WebAuthn, extension PRF). Rien ne part sur GitHub.
import sys, os, time, json, socket, threading, base64, builtins
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_tel_signer_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import requests, urllib3.util.connection
urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET
import happy as j
import happy_mobile as M, happy_github as G, happy_publication as U, happy_push as PP, happy_taches_fond as TF, happy_createur as C, happy_signature as S
import publier_github as P, publier_tout as F, cle_createur as K
j.notifier = lambda *a, **k: None; j.parler = lambda *a, **k: None
j.client_ia = object(); j.repondre_a_distance = lambda texte, contexte=None: "(réponse de l'IA)"
TF._dire = lambda t, **k: None
POUSSES, FENETRES, JOURNAL = [], [], []
PP.envoyer = lambda titre, corps, appareils=None, attendre=False, extra=None: POUSSES.append((corps, extra or {})) or 1
PP._lire = lambda: {"tel": {}}
j.HOOKS_PUSH[:] = [PP.pousser_alerte]
import logging
ecoute = logging.Handler(); ecoute.emit = lambda r: JOURNAL.append(r.getMessage()); j.logger.addHandler(ecoute)

PHRASE = "une phrase bien longue"
privee = Ed25519PrivateKey.generate()
GRAINE = privee.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
PUB = privee.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
K.PRIVEE = os.path.join(C.dossier_createur(), "cle_privee.pem"); os.makedirs(C.dossier_createur(), exist_ok=True)
open(K.PRIVEE, "wb").write(privee.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(PHRASE.encode())))
C.cle_programme = lambda dossier=None: PUB
P.INSTALLEUR = os.path.abspath("Happy-Setup.exe"); open(P.INSTALLEUR, "wb").write(b"MZ un")
U.etat = lambda: {"version": "10.5.0", "etape": "fabrication", "installeur": P.sha256(P.INSTALLEUR)}
S.subprocess = NS(Popen=lambda cmd, **k: FENETRES.append(cmd[-2:]))


class Ctrl:
    def __init__(self): self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 1, "ram": 2, "disque": 3, "batterie": None, "minuteurs": []}
    def agenda_donnees(self): return {"agenda": [], "taches": []}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _toast(self, *a): pass
    def _terminer_traitement(self): self.traitement_en_cours = False


sk = socket.socket(); sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]; sk.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(Ctrl()); T.demarrer()
B = f"http://localhost:{port}"
jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
poste = lambda chemin, **k: requests.post(B + "/api/" + chemin, headers={"Authorization": "Bearer " + jeton, "Origin": B}, json=k)
dire = lambda phrase: poste("discuter", texte=phrase).json()["reponse"]


def attendre(vrai, delai=10):
    fin = time.time() + delai
    while time.time() < fin:
        try:
            if vrai():
                return True
        except Exception:
            pass
        time.sleep(.05)
    return False


def fenetre(*phrases):
    """La fenêtre du PC où la phrase de passe est tapée."""
    reste = list(phrases); K.getpass = NS(getpass=lambda q="": reste.pop(0)); builtins.input = lambda q="": ""
    try:
        K.telephone(None)
    except SystemExit as e:
        print("   ", e)


print("=== 1) sans réglage, rien ne change")
print("   prête :", S.prete(), "| la fenêtre demande la phrase, comme avant :", F.signature_du_telephone("10.5.0"), S.pour_la_fenetre({"version": "10.5.0"}))
fenetre(PHRASE)

with sync_playwright() as pw:
    nav = ouvrir(pw); ctx = nav.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block",
                                            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
    page = ctx.new_page(); page.set_default_timeout(10_000); ERREURS = []; page.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0]))
    cdp = ctx.new_cdp_session(page); cdp.send("WebAuthn.enable")
    capteur = cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {"protocol": "ctap2", "ctap2Version": "ctap2_1", "transport": "internal", "hasResidentKey": True, "hasUserVerification": True,
                                                                         "hasPrf": True, "isUserVerified": True, "automaticPresenceSimulation": True}})["authenticatorId"]
    # Un vrai refus du capteur est essayé dans t_tel_publier ; avec PRF, le capteur simulé reste bloqué après un refus.
    page.add_init_script("""(() => { const g = navigator.credentials.get.bind(navigator.credentials);
      navigator.credentials.get = o => window.REFUS ? Promise.reject(new DOMException("non", "NotAllowedError")) : g(o); })()""")
    visage = lambda oui: page.evaluate("v => { window.REFUS = v; }", not oui)
    texte = lambda s: page.inner_text(s)
    CORPS = []; page.on("request", lambda r: CORPS.append(r.post_data or "") if r.url.endswith("/api/agent") else None)
    page.goto(B); page.evaluate("j => localStorage.setItem('jarvis_jeton', j)", jeton)
    page.goto(B); page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000)
    page.tap("#hb-roue"); case = page.locator("#opt-verrou"); case.scroll_into_view_if_needed(); case.check(); attendre(lambda: page.evaluate("HAPPY_VERROU.actif()"))

    def carte():
        page.goto(B + "/?plan=" + S._demande["id"]); attendre(lambda: page.locator("#hb-verrou").is_hidden()); page.locator("#carte-plan").wait_for(state="visible")
        return " | ".join(texte(s) for s in ("#plan-statut", "#plan-titre", "#plan-valider", "#plan-annuler"))

    print("=== 2) préparer, une fois")
    print("  ", dire("prépare la signature")); print("   la carte :", carte())
    visage(False); page.tap("#plan-valider"); print("   pas reconnu :", attendre(lambda: "Pas reconnu" in texte("#alerte")), FENETRES, S._lire())
    visage(True); page.tap("#plan-valider"); print("   reconnu, la fenêtre s'ouvre sur le PC :", attendre(lambda: FENETRES), FENETRES, "| pas encore prête :", not S.prete())
    fenetre("fausse", "encore fausse", "toujours fausse"); print("   trois phrases fausses :", not S.prete())
    fenetre("fausse", PHRASE); print("   la bonne :", S.prete())
    garde = open(S._chemin(), "rb").read(); print("   sur le PC, ni la clé ni la phrase :", sorted(S._lire()), not any(x in garde for x in (GRAINE, base64.b64encode(GRAINE), PHRASE.encode())))

    print("=== 3) signer")
    CORPS.clear(); POUSSES.clear(); r = S.pour_la_fenetre({"version": "10.5.0"}); I = r["id"]
    print("   la fenêtre attend :", r["etat"], S.pour_la_fenetre({"id": I}), "| redemandé, même carte :", S.pour_la_fenetre({"version": "10.5.0"})["id"] == I, "| autre version :", S.pour_la_fenetre({"version": "10.6.0"}))
    attendre(lambda: POUSSES); print("   notification :", POUSSES[0][0], "| sans bouton :", POUSSES[0][1]["actions"] == [])
    print("   la carte :", carte(), "| le fichier exact :", P.sha256(P.INSTALLEUR)[:12] in texte("#plan-message"))
    print("   bouton seul :", poste("agent", action="valider", id=I).status_code, "| une phrase :", dire("signe l'installateur"), S.pour_la_fenetre({"id": I}))
    visage(False); page.tap("#plan-valider"); print("   pas reconnu :", attendre(lambda: "Pas reconnu" in texte("#alerte")), S.pour_la_fenetre({"id": I})); visage(True)
    page.tap("#plan-valider"); attendre(lambda: I in S._reponses); r = S.pour_la_fenetre({"id": I})
    bonne = r["signature"]; print("   reconnu :", r["etat"], "| la signature est la bonne :", C.verifier_maj(bonne, "10.5.0", "Happy-Setup.exe", PUB) == P.sha256(P.INSTALLEUR), "| donnée une seule fois :", S.pour_la_fenetre({"id": I}))
    SECRET = next(json.loads(c)["secret"] for c in CORPS if "secret" in c)
    partout = "".join(JOURNAL) + "".join(open(os.path.join(d, f), encoding="utf-8", errors="replace").read() for d, _, fs in os.walk(os.environ["HOME"]) for f in fs if f.endswith((".json", ".log", ".txt")))
    print("   le secret n'est gardé nulle part :", SECRET not in partout and base64.b64encode(GRAINE).decode() not in partout)

    print("=== 4) ce qui ne signe pas")
    r = lambda: S.pour_la_fenetre({"version": "10.5.0"})["id"]
    I = r(); print("   sans le secret :", S.repondre_du_telephone(I, True)); print("   autre téléphone :", S.repondre_du_telephone(I, True, base64.urlsafe_b64encode(b"x" * 32).decode())); print("   la question reste :", S.pour_la_fenetre({"id": I}))
    vrai = P.sha256(P.INSTALLEUR); etat = U.etat; fige = etat(); U.etat = lambda: fige
    open(P.INSTALLEUR, "wb").write(b"MZ autre"); print("   installeur changé :", S.repondre_du_telephone(I, True, SECRET), S.pour_la_fenetre({"id": I})); open(P.INSTALLEUR, "wb").write(b"MZ un")
    I = r(); print("   « non » :", S.repondre_du_telephone(I, False), S.pour_la_fenetre({"id": I}))
    I = r(); S._demande["t"] -= 13 * 3600; print("   treize heures après :", S.repondre_du_telephone(I, True, SECRET))
    I = r(); S.pour_la_fenetre({"oublier": I}); print("   phrase tapée sur le PC à la place :", S.accord_telephone())
    d = S._lire(); d["boite"] = base64.b64encode(bytes(base64.b64decode(d["boite"])[:-1]) + b"x").decode(); S._ecrire(d); I = r(); print("   boîte abîmée :", S.repondre_du_telephone(I, True, SECRET)); S._demande.clear(); open(S._chemin(), "wb").write(garde)

    print("=== 5) la fenêtre de fabrication")
    F.rouvrir_happy = lambda: None; F.happy_ouvert = lambda: {"port": 1}; F.etat = U.etat; F.installeur_pret = lambda e: True; F.noter = lambda **k: None; F.time = NS(sleep=lambda s: time.sleep(.05), time=time.time)
    F._appel = lambda d, chemin, corps=None: json.dumps(S.pour_la_fenetre(corps)); ENVOIS = []
    import changer_version; changer_version.sauver_snapshot = lambda v: None
    P.main = lambda a=None, signature=None: ENVOIS.append((a, signature and C.verifier_maj(signature, "10.5.0", "Happy-Setup.exe", PUB) == vrai)) or 0
    def publier(reponse):
        fil = threading.Thread(target=lambda: (attendre(lambda: S._demande), reponse())); fil.start(); code = F.publier(); fil.join(); return code
    print("   ton visage :", publier(lambda: S.repondre_du_telephone(S._demande["id"], True, SECRET)), ENVOIS); ENVOIS.clear()
    print("   ton « non » :", publier(lambda: S.repondre_du_telephone(S._demande["id"], False)), ENVOIS)
    def relance(): S._demande.clear(); attendre(lambda: S._demande); S.repondre_du_telephone(S._demande["id"], True, SECRET)
    print("   HAPPY a redémarré entre-temps :", publier(relance), ENVOIS); ENVOIS.clear()

    print("=== 6) retirer")
    print("  ", dire("retire la signature du téléphone"), S.prete()); print("   la phrase de passe, comme avant :", F.publier(), ENVOIS, "|", dire("retire la signature"))
    print("   erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
