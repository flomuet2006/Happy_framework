import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Fais-moi le point », « mon emploi du temps », « le diagnostic » sur le téléphone : reconnus sans l'IA, montrés et dits ;
# et la voix : celle du PC, jouée comme une vidéo, micro fermé pendant qu'elle parle.
import socketserver, sys as _s
_err = socketserver.BaseServer.handle_error
socketserver.BaseServer.handle_error = lambda self, *a: None if isinstance(_s.exc_info()[1], ConnectionError) else _err(self, *a)      # le navigateur qui se ferme coupe ses connexions
import sys, os, time, json, socket, threading
os.environ["HOME"] = os.path.abspath("home_scene_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
import page_test
from page_test import ouvrir
page_test.ARGS = [*page_test.ARGS, "--autoplay-policy=user-gesture-required"]
import requests
import happy as j
import happy_mobile as M
import datetime, io, struct, wave, happy_emploi as E, happy_point as P
j.notifier = lambda *a, **k: None
DEMANDES = []
j.client_ia = object(); j.repondre_a_distance = lambda texte, contexte=None: (DEMANDES.append(texte), "C'est **noté**.")[1]
MINUTEURS = [{"id": 1, "libelle": "pâtes", "reste_s": 400, "duree_s": 600}]
TACHES = [{"id": "a", "texte": "Exposé", "priorite": "haute"}, {"id": "b", "texte": "Facture", "en_retard": True, "echeance": "2020-01-02"}]


class Ctrl:
    def __init__(self): self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 1, "ram": 2, "disque": 3, "batterie": None, "minuteurs": MINUTEURS}
    def agenda_donnees(self): return {"agenda": [], "taches": TACHES}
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
app = T.appareils.verifier(jeton, "127.0.0.1")["id"]
hier = time.time() - 3 * 86400
T.chats._d[app] = [{"id": "c1", "titre": "Voyage", "cree": hier, "maj": hier, "messages": [m for k in range(12) for m in (
    {"role": "toi", "texte": f"Question {k}", "t": hier}, {"role": "jarvis", "texte": f"**Réponse** {k}, " + "assez longue pour remplir l'écran. " * 4, "t": hier})]}]
ERREURS = []
H = {"Authorization": "Bearer " + jeton}
def poste(chemin, **k): return requests.post(B + "/api/" + chemin, headers=H, json=k).json()
VOIX = []
def wav(texte):
    VOIX.append(texte); b = io.BytesIO(); w = wave.open(b, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(struct.pack("<h", 6000) * 4800); w.close(); return b.getvalue()
j.voix_wav, j.voix_piper_disponible = wav, lambda: True
AUJ = datetime.datetime.now().replace(minute=0, second=0, microsecond=0)
def cours(jours, h, titre, salle, duree=2):
    d = (AUJ + datetime.timedelta(days=jours)).replace(hour=h); return {"titre": titre, "lieu": salle, "debut": d.isoformat(timespec="minutes"), "fin": (d + datetime.timedelta(hours=duree)).isoformat(timespec="minutes"), "annule": False, "journee": False}
E.cours = lambda: [cours(0, 8, "Réseaux", "B204"), cours(1, 9, "Anglais", "C3", 1), cours(1, 10, "SQL", "B201")]
import happy_devoirs; happy_devoirs.rappel_veille = lambda *a, **k: None      # le rappel du soir part à son heure : pas pendant l'essai
E.source_ok = lambda: True; E.perso = lambda: []; E.vacances = lambda *a: None
RAPPELS = []
def sujets(now=None, delai=0, sources=None):
    return [{"cle": "meteo", "titre": "Météo", "chiffre": "4", "unite": "°C", "sous": "Lyon", "lignes": [["Ciel", "Couvert"]], "dit": "Il fait 4 degrés à Lyon.", "forme": {"lat": 45.76, "lon": 4.84}},
            {"cle": "pc", "titre": "Ton PC", "chiffre": "12", "unite": "%", "sous": "processeur", "lignes": [], "dit": "Ton PC est tranquille.", "forme": {"niveaux": [12, 40, 97]},
             "alerte": {"etat": "Disque presque plein", "gravite": 3, "dit": "Mais ton disque est presque plein.", "question": "Je cherche ?", "actions": [{"nom": "x", "phrase": "y", "faire": lambda: 1 / 0}]}}]
P.rassembler = sujets
P._pc = lambda now: {"cle": "pc", "titre": "Ton PC", "chiffre": "12", "unite": "%", "sous": "processeur", "lignes": [], "dit": "Ton PC est tranquille.", "forme": {"niveaux": [12, 40, 50]}}
P._devoirs = lambda now: {"alerte": {"actions": [{"faire": lambda: (RAPPELS.append(1), "Rappel ajouté.")[1]}]}}
class Docteur:
    e, demandes = {"en_cours": "", "analyse": None}, 0
    def etat(self): return self.e
    def regler(self, cle): Docteur.demandes += 1; self.e = {"en_cours": "analyse", "analyse": None}; return {"ok": True}
D = j._docteur = Docteur()
ANALYSE = {"t": time.time(), "score": 82, "categories": {"disque": {"constats": [{"texte": "Il reste peu de place.", "niveau": "alerte"}], "recos": [{"titre": "Vider le cache", "coche": True}]}}}
Ctrl.diagnostic = lambda self: {"controles": [{"libelle": "Moteur IA", "statut": "ok", "detail": ""}]}

print("=== 1) les phrases reconnues ; tout le reste va à l'IA, comme avant")
for t in ("fais moi le point dis moi mon emploi du temps et le diagnostic", "Happy, fais-moi le point.", "Mon emploi du temps de demain", "j'ai quoi demain ?", "Analyse mon PC", "Scanne mon iPhone", "diagnostic du téléphone et du PC", "fais le point sur mon projet", "ajoute un cours demain", "mon emploi du temps de la semaine", "planning de révision"):
    print(" ", M.Fonctions.demandes(t), "|", t)
r = poste("discuter", texte="mon emploi du temps de demain", chat=None)
print("  demain :", r["reponse"], "| gardé dans la discussion :", len(T.chats.lire(app, r["chat"]["id"])["messages"]), "| IA appelée :", len(DEMANDES))
print("  une question sur le même thème :", poste("discuter", texte="fais le point sur mon projet", chat=None).get("scene"), len(DEMANDES))
lancees = Docteur.demandes; print("=== 2) le diagnostic lance une vraie analyse, une seule fois")
r = poste("f/scene", action="jouer", noms=["diagnostic"]); print(" ", [s["cle"] for s in r["sujets"]], "| attend :", r["sujets"][-1]["attend"], "| fin :", repr(r["fin"]), Docteur.demandes - lancees)
poste("f/scene", action="jouer", noms=["diagnostic"]); print("  redemandé pendant l'analyse :", Docteur.demandes - lancees, "| suite :", poste("f/scene", action="jouer", suite=True))
D.e = {"en_cours": "", "analyse": ANALYSE}; print("  finie :", poste("f/scene", action="jouer", suite=True)["sujet"]["dit"])
print("  scène inconnue :", poste("f/scene", action="jouer", noms=["../x"]).get("message"), "| action inconnue :", poste("f/scene", action="reparer").get("message"), "| rappel :", poste("f/scene", action="rappeler")["message"], len(RAPPELS))
def casse(*a, **k): raise OSError("x")
P.rassembler = casse; r = poste("f/scene", action="jouer", noms=["point"]); print("  une source en panne :", r["sujets"][0]["dit"]); P.rassembler = sujets

PRET = """delete Navigator.prototype.getBattery; window.SESSIONS = []; window.FLUX = []; window.LUS = [];
  Object.defineProperty(navigator, 'audioSession', { value: { get type() { return SESSIONS.at(-1); }, set type(t) { SESSIONS.push(t); } }, configurable: true });
  const joue = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { LUS.push([navigator.audioSession.type, FLUX.some(f => f.getTracks().some(t => t.readyState === 'live'))]); return joue.call(this); };
  navigator.mediaDevices.getUserMedia = async () => {     // un faux micro : une phrase d'une seconde, puis du silence
    const x = new AudioContext(), o = x.createOscillator(), g = x.createGain(), d = x.createMediaStreamDestination(); g.gain.value = 0;
    for (let k = 0; k < 20; k++) { g.gain.setValueAtTime(.4, x.currentTime + .4 + k * 3); g.gain.setValueAtTime(0, x.currentTime + 1.4 + k * 3); }
    o.connect(g); g.connect(d); o.start(); FLUX.push(d.stream); return d.stream; };"""
with sync_playwright() as pw:
    nav = ouvrir(pw)
    ctx = nav.new_context(viewport={"width": 360, "height": 640}, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block",
                          user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
    page = ctx.new_page(); page.set_default_timeout(10_000); page.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0])); page.add_init_script(PRET)
    page.goto(B); page.evaluate("j => localStorage.setItem('jarvis_jeton', j)", jeton); page.goto(B); page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000)
    vue = lambda: page.evaluate("document.querySelector('#hb-scene')?.hidden === false ? document.querySelector('#hb-scene').dataset.vue : ''")
    texte = lambda s: page.inner_text(s).strip()
    def attendre(vrai, delai=12):
        fin = time.time() + delai
        while time.time() < fin:
            try:
                if vrai(): return True
            except Exception: pass
            time.sleep(.03)
        return False
    print("=== 3) sur le téléphone")
    VOIX.clear(); page.tap("#hb-trois [data-scene=point]"); print("  le point s'ouvre :", attendre(lambda: vue() == "sujet"), "| le souci passe en dernier, en orange :", attendre(lambda: page.get_attribute("#hb-scene", "data-etat") == "souci" and "Disque presque plein" in page.inner_text(".sc-grand b")))
    forme = lambda: page.evaluate("HAPPY_SCENE._trois()?.nom")
    print("  le noyau passe à l'alerte :", attendre(lambda: forme() == "alerte"), "| le grand mot :", texte(".sc-grand b"), "| les sujets en bas :", page.locator(".sc-puces .ici").inner_text().split("\n"))
    print("  fini, tout ensemble :", attendre(lambda: vue() == "tout"), page.locator(".sc-tout button").count(), page.locator(".sc-boutons button").all_inner_texts())
    print("  dit avec la voix du PC :", VOIX)
    print("  joué comme une vidéo :", page.evaluate("LUS.length > 2 && LUS.slice(1).every(x => x[0] === 'playback')"), "| rendu ensuite :", page.evaluate("SESSIONS.at(-1)"))
    page.tap(".sc-tout button >> nth=0"); print("  revoir un sujet :", attendre(lambda: vue() == "sujet"), texte(".sc-dit"), "| la Terre :", attendre(lambda: forme() == "meteo"), "| les mots s'allument tous :", attendre(lambda: page.locator(".sc-dit span:not(.dit)").count() == 0), "| le trait relie le panneau :", attendre(lambda: page.evaluate("document.querySelector('.sc-lien').classList.contains('trace') && !!document.querySelector('.sc-lien path').getAttribute('d')")))
    print("  le doigt fait tourner la Terre :", page.evaluate("""() => { const t = HAPPY_SCENE._trois(), c = t.toile, f = (n, x) => c.dispatchEvent(new PointerEvent(n, { clientX: x, clientY: 150, pointerId: 1, bubbles: true })); f('pointerdown', 100); f('pointermove', 180); const a = t.doigt; f('pointerup', 180); return a > .5; }"""), "| rien ne dépasse :", page.evaluate("document.documentElement.scrollWidth <= innerWidth && document.querySelector('.sc-passer').getBoundingClientRect().bottom <= innerHeight"))
    page.tap(".sc-passer"); print("  retour :", attendre(lambda: vue() == "tout"))
    D.e = {"en_cours": "", "analyse": {**ANALYSE, "t": 0}}; page.tap(".sc-boutons button >> nth=0"); print("  il enchaîne sur le diagnostic :", attendre(lambda: page.get_attribute("#hb-scene", "data-etat") == "attend" and "profondeur" in texte(".sc-dit")))
    D.e = {"en_cours": "", "analyse": ANALYSE}; print("  le résultat arrive tout seul :", attendre(lambda: "82 sur 100" in texte(".sc-dit"))); page.go_back(); print("  le geste retour ferme :", attendre(lambda: vue() == ""), "| la 3D est rendue :", page.evaluate("!HAPPY_SCENE._trois() && !document.querySelector('#hb-scene canvas')"))
    page.fill("#saisie", "mon emploi du temps"); page.evaluate("document.querySelector('#form-saisie').requestSubmit()"); print("  écrit dans la discussion :", attendre(lambda: vue() == "sujet")); page.tap(".sc-x")
    page.route("**/api/f/scene", lambda r: r.abort()); page.evaluate("() => { HAPPY_SCENE.demander('point'); }"); print("  PC éteint :", attendre(lambda: "ne répond pas" in texte(".sc-dit")), page.locator(".sc-boutons button").all_inner_texts()); page.tap(".sc-x"); page.unroute("**/api/f/scene")
    CTRL = "JSON.stringify(HAPPY_SANTE.derniere().controles.filter(c => c.nom === '%s').map(c => c.etat))"
    page.evaluate("() => { HAPPY_SCENE.demander('telephone'); }"); print("  le téléphone se mesure lui-même :", attendre(lambda: "contrôles réussis" in texte(".sc-sous"), 20), "| sa forme :", forme(), "| la liaison avec le PC :", page.evaluate(CTRL % "Liaison avec le PC"), "| rien sur une batterie invisible :", page.evaluate(CTRL % "Batterie"))
    page.tap(".sc-x"); page.route("**/api/**", lambda r: r.abort()); page.evaluate("() => { const f = window.requestAnimationFrame; window.requestAnimationFrame = g => f(() => f(g)); HAPPY_SCENE.demander('diagnostic'); }")      # un écran bridé, et un PC éteint
    print("  PC éteint, écran bridé : le téléphone s'examine quand même :", attendre(lambda: "contrôles réussis" in texte(".sc-sous"), 25), page.evaluate(CTRL % "Écran"), page.evaluate(CTRL % "Liaison avec le PC")); page.tap(".sc-x"); page.unroute("**/api/**"); page.reload(); page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000); attendre(lambda: page.is_visible("#hb-trois"))
    page.evaluate("() => { window._gc = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (t, ...a) { return /webgl/.test(t) ? null : _gc.call(this, t, ...a); }; HAPPY_SCENE.demander('point'); }")
    print("  sans 3D, l'anneau prend le relais :", attendre(lambda: vue() == "sujet" and page.is_visible(".sc-anneau") and page.locator(".sc-anneau path").count() > 0)); page.tap(".sc-x"); page.evaluate("() => { HTMLCanvasElement.prototype.getContext = _gc; }")
    print("=== 4) la voix")
    page.evaluate("HAPPY_M.allerPage('chat')"); VOIX.clear(); page.evaluate("() => { LUS.length = 0; HAPPY_M.lire('Bonjour Alex, tout va bien.'); }"); print("  une réponse lue :", attendre(lambda: page.evaluate("LUS.length") > 0 and VOIX), VOIX, page.evaluate("LUS.at(-1)"))
    print("  finie :", attendre(lambda: not page.evaluate("HAPPY_M.parle()")), "| lecture coupée dans les réglages :", page.evaluate("async () => { localStorage.setItem('jarvis_lecture', '0'); const r = await HAPPY_M.dire('Chut.'); localStorage.setItem('jarvis_lecture', '1'); return r; }"))
    page.evaluate("() => { window._p = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { return Promise.reject(new DOMException('x', 'NotSupportedError')); }; window._s = speechSynthesis.speak; window.SECOURS = []; speechSynthesis.speak = u => { SECOURS.push(u.text); setTimeout(() => u.onend && u.onend(), 30); }; }")
    print("  son du PC refusé : la voix du téléphone prend la suite :", page.evaluate("HAPPY_M.dire('Bonjour Alex.')"), page.evaluate("SECOURS")); page.evaluate("() => { HTMLMediaElement.prototype.play = _p; speechSynthesis.speak = _s; }")
    page.evaluate("HAPPY_M.sonder && HAPPY_M.sonder()"); print("  HAPPY à jour : pas d'avis :", page.is_hidden("#bandeau-relancer"))
    vrai = dict(M._CODE_CHARGE); M._CODE_CHARGE["happy_mobile.py"] = (1, 1); M._code_vu[0] = 0
    print("  code changé sous ses pieds : l'avis de relance s'affiche :", attendre(lambda: page.is_visible("#bandeau-relancer"), 30)); page.screenshot(path="/tmp/relancer.png") if os.environ.get("IMAGES") else None
    M._CODE_CHARGE.update(vrai); M._code_vu[0] = 0; print("  relancé : il disparaît :", attendre(lambda: page.is_hidden("#bandeau-relancer"), 30))
    DITS = iter(["fais-moi le point", "raconte une blague", "stop"])
    page.route("**/api/transcrire", lambda r: r.fulfill(json={"ok": True, "texte": next(DITS, "")}))
    page.evaluate("() => { LUS.length = 0; SESSIONS.length = 0; HAPPY_M.allerPage('accueil'); document.querySelector('#btn-conv').click(); }")
    print("  en conversation, le point se montre aussi :", attendre(lambda: vue() == "sujet", 20), attendre(lambda: vue() == "tout", 20))
    print("  puis elle continue et s'arrête quand on le dit :", attendre(lambda: page.evaluate("document.querySelector('#conv').hidden"), 30), vue() == "", len(DEMANDES))
    print("  micro fermé et son des vidéos à chaque phrase :", page.evaluate("LUS.length >= 4 && LUS.every(x => x[0] === 'playback' && !x[1])"), "| micro rouvert ensuite :", page.evaluate("FLUX.length >= 3"), "| tout est relâché à la fin :", page.evaluate("[SESSIONS.at(-1), FLUX.every(f => f.getTracks().every(t => t.readyState === 'ended'))]"))
    print("  erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
