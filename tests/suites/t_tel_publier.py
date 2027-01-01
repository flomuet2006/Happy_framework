import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Publier HAPPY depuis l'appli du téléphone : lancer, puis valider l'envoi, avec Face ID à chaque fois, vérifié par le PC. Et tout ce qui est refusé.
# Le téléphone est un vrai navigateur avec un capteur simulé (WebAuthn). Rien ne part : ni GitHub, ni fabrication.
import sys, os, time, json, socket, threading, base64, hashlib
os.environ["HOME"] = os.path.abspath("home_tel_publier_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
import requests
import happy as j
import happy_mobile as M, happy_github as G, happy_publication as U, happy_registre as R, happy_profils as PF, happy_push as PP, happy_taches_fond as TF
j.notifier = lambda *a, **k: None; j.parler = lambda *a, **k: None
j.client_ia = object(); j.repondre_a_distance = lambda texte, contexte=None: "(réponse de l'IA)"
TF._dire = lambda t, **k: None
POUSSES, AUTRES, FAITS = [], [], []
PP.envoyer = lambda titre, corps, appareils=None, attendre=False, extra=None: POUSSES.append((corps, extra or {})) or 1
PP._lire = lambda: {"tel": {}}
j.HOOKS_PUSH[:] = [PP.pousser_alerte, AUTRES.append]
U.empechement = lambda: ""; U._numeros = lambda: ("10.5.0", "10.4.0", "10.5.0"); U.depots = lambda: ("moi/happy_release", "moi/Happy_framework")
U.commencer = lambda v="": FAITS.append("départ " + v) or "Je lance d'abord les tests."
G._depot = lambda d: d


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


def relier(nom):
    jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": nom}).json()["jeton"]
    return jeton, T.appareils.verifier(jeton, "127.0.0.1")["id"]


jeton, app = relier("iPhone")
b64 = lambda o: base64.urlsafe_b64encode(o).decode().rstrip("=")


def poste(chemin, j_=None, origine=B, **k):
    return requests.post(B + "/api/" + chemin, headers={"Authorization": "Bearer " + (j_ or jeton), "Origin": origine}, json=k)


def dit(r): return r.status_code, r.json().get("message")
def plan(j_=None): return (requests.get(B + "/api/etat", headers={"Authorization": "Bearer " + (j_ or jeton)}).json().get("plan") or {})
def dire(phrase, j_=None): return poste("discuter", j_, texte=phrase).json()["reponse"]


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


def signer(cle, defi, drapeaux=5, origine=B, genre="webauthn.get", site="localhost"):
    client = json.dumps({"type": genre, "challenge": defi, "origin": origine}).encode()
    fiche = hashlib.sha256(site.encode()).digest() + bytes([drapeaux]) + b"\0\0\0\0"
    return {"client": b64(client), "donnees": b64(fiche), "signature": b64(cle.sign(fiche + hashlib.sha256(client).digest(), ec.ECDSA(hashes.SHA256())))}


def poser_question(contenu="print(1)\n"):
    """Les tests du PC viennent de réussir : HAPPY demande ton « oui », sur le PC et au téléphone."""
    p = {"moi/Happy_framework": {"fichiers": {"a.py": {"contenu": contenu, "depuis_pc": True, "sha_base": None}}}}
    G.preparation = lambda: p
    G._approbations["moi/Happy_framework"] = (G._empreinte("moi/Happy_framework", p["moi/Happy_framework"]), time.time())
    R._mettre_en_attente("github_publier", {"depot": "moi/Happy_framework", "titre": "HAPPY 10.5"}, "publier sur GitHub dans moi/Happy_framework : 1 fichier(s)")
    G.demander_au_telephone("moi/Happy_framework", "12 tests réussis, aucun échec")
    return p


R._executer = lambda p: FAITS.append(f"envoi {p['arguments']['depot']}") or "Publié."

print("=== 1) sans Face ID, rien")
print("   la phrase prépare une carte :", dire("publie l'installateur"))
a = plan(); print("   la carte :", a["mode"], a["titre"], a["message"])
print("   lancer :", dit(poste("agent", action="defi", id=a["id"])), dit(poste("agent", action="valider", id=a["id"])), FAITS)
print("   une phrase ne suffit pas :", dire("oui"), FAITS)
CLE = ec.generate_private_key(ec.SECP256R1()); voleur = ec.generate_private_key(ec.SECP256R1())
T.appareils.visage(app, {"id": "AAAA", "cle": base64.b64encode(CLE.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode(), "site": "localhost"})
T.verrou_visage._ouvrir(app)
def defi(ident): return poste("agent", action="defi", id=ident).json()["defi"]
def valider(ident, **k): return dit(poste("agent", action="valider", id=ident, **k))
I = a["id"]
print("   autre visage :", valider(I, **signer(voleur, defi(I))))
print("   personne non vérifiée :", valider(I, **signer(CLE, defi(I), drapeaux=1))[0], "| autre page :", valider(I, **signer(CLE, defi(I), origine="https://pirate.ts.net"))[0],
      "| défi inventé :", valider(I, **signer(CLE, b64(b"x" * 32)))[0], "| bouton seul, appli déjà ouverte :", valider(I)[0])
ouverture = poste("verrou", action="defi").json()["defi"]; print("   le visage qui ouvre l'appli ne lance rien :", valider(I, **signer(CLE, ouverture))[0], FAITS)

print("=== 2) lancer depuis le téléphone")
bon = signer(CLE, defi(I)); print("   ton visage :", valider(I, **bon), attendre(lambda: FAITS), FAITS)
print("   la même réponse une deuxième fois :", valider(I, **bon), len(FAITS))
FAITS.clear()
print("   avec un numéro :", dire("publie l'installateur en dix point sept"), "|", plan()["titre"])
U._depart["t"] -= 16 * 60; print("   un quart d'heure après :", plan() == {})
print("   où en est la publication :", dire("où en est la publication"), "| autre phrase :", dire("bonjour toi"))
j._local_lecteur.distant = True; print("   Telegram et Discord ne lancent rien :", U.traiter_reflexe("", "publie l'installateur"), plan() == {}); j._local_lecteur.distant = False

print("=== 3) valider l'envoi")
POUSSES.clear(); AUTRES.clear(); p = poser_question(); attendre(lambda: POUSSES and AUTRES); a = plan(); I = a["id"]
print("   notification :", POUSSES[0][0], "| sans bouton :", POUSSES[0][1]["actions"] == [], "| ouvre la question :", POUSSES[0][1]["url"] == "/?plan=" + I)
print("   Telegram :", AUTRES)
print("   la carte :", a["mode"], a["titre"], "|", a["message"])
p["moi/Happy_framework"]["fichiers"]["a.py"]["contenu"] = "print(2)\n"; print("   code changé depuis les tests :", valider(I, **signer(CLE, defi(I))), FAITS)
poser_question(); vieux = defi(plan()["id"]); poser_question("print(3)\n"); I = plan()["id"]; print("   ton visage pour la demande d'avant :", valider(I, **signer(CLE, vieux))[0], FAITS)
G._accord_telephone["t"] -= 11 * 3600; R._attente["t"] -= 31 * 60; R.en_attente()
print("   onze heures après, le PC n'attend plus, le téléphone si :", R.en_attente() == {}, valider(I, **signer(CLE, defi(I))), attendre(lambda: FAITS), FAITS)
print("   plus rien à valider, ni ici ni sur le PC :", plan() == {}, R.expiree() == {}); FAITS.clear()
poser_question(); G._accord_telephone["t"] -= 13 * 3600; print("   treize heures après :", plan() == {})
poser_question(); R.annuler(); print("   « non » sur le PC :", plan() == {})
poser_question(); I = plan()["id"]; print("   « Ne pas envoyer » :", dit(poste("agent", action="annuler", id=I)), R.en_attente() == {}, FAITS)

print("=== 4) le téléphone de quelqu'un d'autre")
lea, app_lea = relier("Léa"); PF.profil_appareil = lambda ident: "lea" if ident == app_lea else PF.PRINCIPAL
poser_question(); I = plan()["id"]
print("   ne voit rien :", plan(lea) == {}, "| ne valide rien :", dit(poste("agent", lea, action="defi", id=I)), "| ne lance rien :", dire("publie l'installateur", lea))

print("=== 5) dans l'appli, avec le capteur du téléphone")
T.appareils.visage(app, None); ERREURS = []
with sync_playwright() as pw:
    nav = ouvrir(pw); ctx = nav.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block",
                                            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
    page = ctx.new_page(); page.set_default_timeout(10_000); page.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0]))
    cdp = ctx.new_cdp_session(page); cdp.send("WebAuthn.enable")
    capteur = cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {"protocol": "ctap2", "transport": "internal", "hasResidentKey": True, "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True}})["authenticatorId"]
    page.goto(B); page.evaluate("j => localStorage.setItem('jarvis_jeton', j)", jeton)
    page.goto(B + "/?plan=" + I); page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000)
    texte = lambda s: page.inner_text(s)
    page.locator("#carte-plan").wait_for(state="visible")
    print("   la carte :", texte("#plan-statut"), "|", texte("#plan-titre"), "|", texte("#plan-valider"), "|", texte("#plan-annuler"))
    page.screenshot(path=os.path.join(os.environ["HOME"], "carte.png"))
    page.tap("#plan-valider"); print("   verrou pas encore posé :", attendre(lambda: "Réglages" in texte("#alerte")), FAITS)
    page.tap("#hb-roue"); case = page.locator("#opt-verrou"); case.scroll_into_view_if_needed(); case.check(); attendre(lambda: page.evaluate("HAPPY_VERROU.actif()"))
    page.goto(B + "/?plan=" + I); attendre(lambda: page.locator("#hb-verrou").is_hidden()); page.locator("#carte-plan").wait_for(state="visible")
    cdp.send("WebAuthn.setUserVerified", {"authenticatorId": capteur, "isUserVerified": False}); page.tap("#plan-valider")
    print("   pas reconnu :", attendre(lambda: "Pas reconnu" in texte("#alerte")), FAITS)
    cdp.send("WebAuthn.setUserVerified", {"authenticatorId": capteur, "isUserVerified": True}); page.tap("#plan-valider")
    print("   reconnu :", attendre(lambda: FAITS), FAITS, "| la carte part :", attendre(lambda: page.locator("#carte-plan").is_hidden()))

    print("=== 6) la barre de progression")
    D = "moi/Happy_framework"; ETAT = {}; U.etat = lambda: ETAT; G._accord_telephone.clear(); R._attente.clear(); G._envoi.clear()
    def montrer(**e):
        ETAT.clear(); ETAT.update(e); page.evaluate("HAPPY_M.sonder()"); p = U.progression()
        attendre(lambda: page.is_hidden("#carte-envoi") if p is None else texte("#envoi-texte") == p["texte"])
        if p is None: return "rien : " + str(page.is_hidden("#carte-envoi"))
        barres = page.evaluate("[...document.querySelectorAll('#envoi-etapes li')].map(l => l.lastChild.textContent + (l.className ? ' (' + l.className + ')' : '') + (l.querySelector('b').style.width ? ' ' + l.querySelector('b').style.width : ''))")
        return " | ".join([p["etat"], texte("#envoi-titre"), texte("#envoi-part"), ", ".join(barres), texte("#envoi-texte")] + ([texte("#envoi-tests")] if page.is_visible("#envoi-tests") else []))
    code = {"version": "10.5.0", "etape": "code"}
    print("   rien en cours :", montrer())
    G._suivre_envoi(D, "preparation"); print("  ", montrer(**code))
    G._suivre_envoi(D, "tests", fait=0, total=207, t_tests=time.time()); G._suivre_envoi(D, "tests", fait=96, t_tests=time.time() - 950); print("  ", montrer(**code))
    page.goto(B + "/"); page.locator("#envoi-etapes li").first.wait_for(state="visible"); page.screenshot(path=os.path.join(os.environ["HOME"], "barre.png"))
    G._suivre_envoi(D, "verification", tests=G.ligne_tests(["t_a", "t_b"], "t_b", 2, 2)); print("   second essai :", montrer(**code))
    poser_question(); G._suivre_envoi(D, "accord"); print("  ", montrer(**code))
    R._attente["t"] -= 31 * 60; print("   demi-heure passée, le téléphone peut encore répondre :", montrer(**code)); G._accord_telephone.clear(); R._attente.clear()
    G._suivre_envoi(D, "envoi"); print("  ", montrer(**code)); G._suivre_envoi(D, etat="echec", detail="3 test(s) en échec : rien n'est parti."); print("  ", montrer(**code))
    G._suivre_envoi(D, "github"); print("   HAPPY relancé :", montrer(version="10.5.0", etape="github")); U._veilleur = threading.current_thread(); print("  ", montrer(version="10.5.0", etape="github"))
    print("  ", montrer(version="10.5.0", etape="fabrication", debut=time.time() - 430)); print("  ", montrer(version="10.5.0", etape="fabrication", installeur="a" * 64))
    print("  ", montrer(version="10.5.0", etape="fini", t=time.time())); G._envoi.clear(); print("   dix minutes après :", montrer(version="10.5.0", etape="fini", t=time.time() - 660))
    G._suivre_envoi(D, "preparation"); G._suivre_envoi(D, "envoi"); print("   un dépôt seul :", montrer()); print("   sur un autre téléphone que le tien :", requests.get(B + "/api/etat", headers={"Authorization": "Bearer " + lea}).json()["publication"])
    print("   erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
