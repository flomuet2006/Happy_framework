import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les pages du PC sur le téléphone : le serveur (actions fixes, confirmations, rien de privé), la vraie page (agenda, notes, maison, tâches
# de fond, mini-appli), puis le service worker : PC éteint, la page s'ouvre et les pages gardées restent lisibles ; une notification ouvre la bonne page.
import sys, os, time, json, socket, threading, datetime
os.environ["HOME"] = os.path.abspath("home_fonctions_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import requests
import happy as j, happy_appareils as MA, happy_applis as AP, happy_push, happy_serveur, happy_taches_fond as TF
import happy_mobile as M
C = happy_serveur.Controleur
j.notifier = lambda *a, **k: None; j.evenement_interface = lambda *a, **k: None
j.previsions_brutes = lambda ville: {"weather": [{"date": "2026-01-05", "mintempC": "3", "maxtempC": "8", "hourly": [{"time": "1200", "chanceofrain": "60", "lang_fr": [{"value": "Averses"}]}]}]}
MAISON = [{"id": "light.salon", "type": "light", "nom": "Lampe", "piece": "Salon", "allume": False, "lu": True, "ip": "192.168.1.9"},
          {"id": "lock.porte", "type": "lock", "nom": "Porte", "piece": "Salon", "allume": True, "lu": True}]
ORDRES, LANCEES = [], []


def agir(ident, quoi, valeur=""):
    ORDRES.append((ident, quoi, valeur, getattr(j._local_lecteur, "distant", False)))
    MAISON[0]["allume"] = quoi == "allumer"
    return {"ok": True, "message": ""}


MA.vue = lambda: {"appareils": [dict(a) for a in MAISON], "pieces": [{"nom": "Salon"}]}
MA.agir = agir
TF.confier_tache_fond = lambda objectif, domaine="": (LANCEES.append(objectif), "C'est parti.")[1]
AP.creer_appli = lambda d: (time.sleep(.3), f"Appli « {d} » créée.")[1]


class Ctrl:
    agenda_donnees, agenda_action, souvenirs, ajouter_souvenir = C.agenda_donnees, C.agenda_action, C.souvenirs, C.ajouter_souvenir
    supprimer_souvenir, epingler_souvenir, modifier_souvenir, compteur_ia = C.supprimer_souvenir, C.epingler_souvenir, C.modifier_souvenir, C.compteur_ia
    def __init__(self): self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 1, "ram": 2, "disque": 3, "batterie": None, "minuteurs": []}
    def meteo(self): return {"cond": "Couvert", "temp": "7°C", "detail": "", "ville": "Lille"}
    def media_en_cours(self): return {"titre": "Voyager", "source": "Spotify"}
    def diagnostic(self): return {"controles": [{"libelle": "Moteur IA", "statut": "ok", "detail": "En ligne", "aide": ""}]}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _toast(self, *a): pass
    def _terminer_traitement(self): self.traitement_en_cours = False


ident = "abcdef1234"
with open(AP._chemin(ident), "w", encoding="utf-8") as f:
    f.write("<!doctype html><html><head><title>Compteur</title></head><body><h1>Verres</h1><button id=b>+1</button><p id=n>?</p><script>let n=0;const m=()=>document.getElementById('n').textContent=n;"
            "jarvis.lire('n').then(v=>{n=v||0;m()});document.getElementById('b').onclick=async()=>{n++;await jarvis.sauver('n',n);m()}</script></body></html>")
AP._sauver_liste([{"id": ident, "titre": "Verres d'eau", "description": "Compter", "cree": time.time(), "modifie": time.time()}])
TF._taches[7] = {"id": 7, "objectif": "Comparer des casques", "titre": "Casques", "etat": "terminee", "debut": time.time(), "fin": time.time(), "resume": "Trois modèles.", "resultat": "Le **premier**.",
                 "plan": [], "nb_actions": 1, "journal": [], "domaine": ""}
sk = socket.socket(); sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]; sk.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(Ctrl()); T.demarrer()
B = f"http://127.0.0.1:{port}"
jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
H = {"Authorization": "Bearer " + jeton}
lire = lambda p, **k: requests.get(B + "/api/f/" + p, headers=H, params=k)
faire = lambda p, **k: requests.post(B + "/api/f/" + p, headers=H, json=k)
bref = lambda r: (r.status_code, r.json().get("message"))
demain = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()

print("=== 1) le serveur")
print("  sans jeton :", requests.get(B + "/api/f/agenda").status_code, requests.post(B + "/api/f/maison", json={"action": "agir"}).status_code)
siri = requests.post(B + "/api/siri/jeton", headers=H, json={}).json()["jeton"]
print("  jeton de Siri :", requests.get(B + "/api/f/memoire", headers={"Authorization": "Bearer " + siri}).status_code)
print("  toutes les pages répondent :", all(lire(p).json().get("ok") for p in M.Fonctions.PAGES), "| inconnue :", lire("agir").status_code, lire("__init__").status_code)
print("  actions hors liste :", bref(faire("maison", action="plan")), bref(faire("ia", action="connecter")), bref(faire("entretien", action="appliquer")))
print("  adresse d'un appareil cachée :", "192.168" not in lire("maison").text, "| clés absentes de Mes IA :", not any(k in lire("ia").text for k in ("cle", "coffre", "gsk_")))
print("  serrure : ouvrir", bref(faire("maison", action="agir", id="lock.porte", quoi="déverrouiller")), "| appareil inventé :", bref(faire("maison", action="agir", id="light.x", quoi="allumer")))
print("  rappel :", faire("agenda", action="ajouter", titre="Dentiste", quand=demain + " 14:30", avant=10).json()["ok"], [(e["titre"], e["quand"][11:], e["avant"]) for e in lire("agenda").json()["rappels"]], [e["titre"] for e in lire("agenda", jour=demain).json()["journee"]])
faire("notes", action="ajouter", texte="Première"); faire("notes", action="ajouter", texte="Seconde"); n = lire("notes").json()["notes"]
print("  notes :", [x["texte"] for x in n], "| la liste a bougé :", bref(faire("notes", action="supprimer", i=n[0]["i"], date="autre")))
faire("memoire", action="ajouter", texte="J'aime le café sans sucre"); s = lire("memoire").json()["souvenirs"][0]
print("  mémoire :", s["texte"], "| effacer sans confirmer :", bref(faire("memoire", action="supprimer", id=s["id"])), "| épingler :", faire("memoire", action="epingler", id=s["id"], epingle=True).json()["ok"], lire("memoire").json()["souvenirs"][0]["epingle"])
print("    confirmé :", bref(faire("memoire", action="supprimer", id=s["id"], confirme=True)), lire("memoire").json()["total"])
u = faire("applis", action="ouvrir", id=ident).json()["url"]; r1, r2 = requests.get(B + u), requests.get(B + u)
print("  appli : page", r1.status_code, "isolée", r1.headers["Content-Security-Policy"].startswith("sandbox") and "allow-same-origin" not in r1.headers["Content-Security-Policy"], "| billet déjà servi", r2.status_code, "| sans billet", requests.get(B + "/appli/" + ident).status_code)
u = faire("applis", action="ouvrir", id=ident).json()["url"]; print("    billet d'une autre appli :", requests.get(B + u.replace(ident, "abcdef9999")).status_code)
r = faire("applis", action="creer", texte="un dé"); pendant = lire("applis").json()["en_cours"]; time.sleep(.6)
print("  création :", r.json()["message"], "|", pendant, "|", lire("applis").json()["resultat"])
T.fonctions._compte.clear(); print("  trop d'actions :", [faire("minuteurs", action="annuler", id=99).status_code for _ in range(42)][-3:]); T.fonctions._compte.clear()
print("  notifications :", [happy_push._ecran(t) for t in ("📶 Nouvel appareil sur ton réseau : TV", "Tâche de fond n°2 terminée", "⏰ Minuteur terminé : pâtes", "Bonjour")])
man = requests.get(B + "/manifest.webmanifest").json()
print("  manifeste :", man["id"], "| fichiers servis :", all(requests.get(B + x["src"]).status_code == 200 for x in man["icons"] + man["screenshots"]))

ERREURS = []
PETITS = """() => [...document.querySelectorAll("button, input:not([type=checkbox]), select, textarea")].filter(e => { const b = e.getBoundingClientRect(); return b.width && b.bottom > 0 && b.top < innerHeight && (b.height < 40 || b.width < 40); })
  .map(e => e.dataset.a || e.id || e.className)"""
with sync_playwright() as pw:
    nav = ouvrir(pw)
    ctx = nav.new_context(viewport={"width": 360, "height": 640}, has_touch=True, is_mobile=True, locale="fr-FR", user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
    page = ctx.new_page(); page.set_default_timeout(10_000); page.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0])); page.on("dialog", lambda d: d.accept())
    page.goto(B); page.evaluate("j => localStorage.setItem('jarvis_jeton', j)", jeton); page.goto(B)
    visible = lambda s: page.locator(s).is_visible()

    def attendre(vrai, delai=10):
        fin = time.time() + delai
        while time.time() < fin:
            try:
                if vrai():
                    return True
            except Exception:
                pass
            time.sleep(.1)
        return False

    def aller(nom, repere="#hf-corps li, #hf-corps article, #hf-corps .hf-disque, #hf-corps .hf-modele"):
        page.evaluate("n => HAPPY_FONCTIONS.ouvrir(n)", nom); page.locator(repere).first.wait_for()

    page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000)
    print("=== 2) la page")
    page.tap("[data-nav=tout]"); print("  tout :", page.locator("#hf-corps [data-page]").all_inner_texts())
    mal = []
    for nom in (n for n in M.Fonctions.PAGES if n != "tablette"):      # les données du « Scanner » : t_tel_scanner
        aller(nom); time.sleep(.15)
        if page.evaluate(PETITS) or not page.evaluate("document.documentElement.scrollWidth <= innerWidth"):
            mal.append((nom, page.evaluate(PETITS)))
    print("  trop petit ou débordant :", mal)
    aller("agenda"); page.tap("[data-a=ajout]"); page.fill("[name=titre]", "Coiffeur"); page.fill("[name=jour]", demain); page.fill("[name=heure]", "16:00"); page.tap(".hf-form [type=submit]")
    print("  rendez-vous ajouté :", attendre(lambda: page.locator(".hf-journee b").all_inner_texts() == ["Dentiste", "Coiffeur"]), "jour choisi :", page.locator('.hf-jours [aria-pressed="true"]').get_attribute("data-jour") == demain)
    aller("notes"); page.fill("#hf-corps textarea", "<b>Acheter</b> du pain"); page.tap(".hf-saisie button"); print("  note :", attendre(lambda: "<b>Acheter</b> du pain" in page.locator("#hf-corps li b").all_inner_texts()))
    aller("maison"); page.tap(".hf-inter"); print("  lampe :", attendre(lambda: page.locator(".hf-inter").get_attribute("aria-checked") == "true" and len(ORDRES) == 1), ORDRES, "| porte :", page.locator('[data-quoi^="v"]').all_inner_texts())
    aller("taches_fond"); page.fill("#hf-corps textarea", "Compare trois sacs"); page.tap(".hf-saisie button"); print("  tâche de fond :", attendre(lambda: LANCEES == ["Compare trois sacs"]))
    page.tap("[data-a=fond_detail]"); page.locator("#hf-lecture strong").wait_for(); print("  résultat mis en forme :", page.inner_text("#hf-lecture strong")); page.tap("#hf-lecture [data-l=fermer]")
    aller("applis"); page.tap("[data-a=appli_ouvrir]"); cadre = page.frame_locator("#hf-appli iframe"); cadre.locator("#n", has_text="0").wait_for()
    cadre.locator("#b").tap(); cadre.locator("#n", has_text="1").wait_for(); print("  appli : enregistré sur le PC :", AP.donnees(ident)); page.tap("#hf-appli [data-l=fermer]")
    page.tap("[data-nav=tout]"); page.tap("#hf [data-page=notes]"); page.tap("#hf-retour"); print("  retour au sommaire :", page.locator(".hf-tuiles").count() == 3); page.tap("#hf .hb-croix")
    print("=== 3) le service worker")
    print("  installé :", page.evaluate("navigator.serviceWorker.ready.then(r => !!r.active)"), "| en réserve :", attendre(lambda: page.evaluate("caches.keys().then(async k => (await (await caches.open(k.find(x => x.startsWith('happy-m-')))).keys()).map(r => new URL(r.url).pathname)).then(l => ['/', '/m-fonctions.js', '/md.js', '/langues/en.json', '/polices/nunito.woff2'].every(x => l.includes(x)))")))
    print("  jamais en réserve :", page.evaluate("caches.keys().then(async ks => (await Promise.all(ks.map(async k => (await (await caches.open(k)).keys()).map(r => new URL(r.url).pathname)))).flat().filter(x => /^.(api|appli|modeles|vendor)/.test(x)))"))
    page.evaluate("navigator.serviceWorker.dispatchEvent(new MessageEvent('message', { data: { type: 'ouvrir', url: '/?action=notes' } }))"); print("  notification touchée, appli ouverte :", attendre(lambda: page.inner_text("#hf-titre").lower() == "notes" and visible("#hf")))
    page.goto(B + "/?action=agenda"); print("  raccourci de l'icône :", attendre(lambda: visible("#hf") and page.inner_text("#hf-titre").lower() == "agenda" and page.locator(".hf-journee").count() == 1), page.url == B + "/")
    G = M.GestionnaireMobile; normal = G.do_GET, G.do_POST
    G.do_GET = G.do_POST = lambda soi: soi._json({}, 502)                        # HAPPY fermé : le relais répond 502
    page.goto(B); print("  relais sans PC derrière, la page s'ouvre :", page.evaluate("!!window.HAPPY_FONCTIONS"))
    G.do_GET = G.do_POST = lambda soi: setattr(soi, "close_connection", True)    # PC éteint : plus rien ne répond
    t = time.time(); page.goto(B + "/?action=notes", wait_until="load"); print("  PC éteint, la page s'ouvre :", page.evaluate("!!window.HAPPY_FONCTIONS"), time.time() - t < 8)
    print("  notes gardées :", attendre(lambda: "Première" in page.locator("#hf-corps li b").all_inner_texts(), 30), "|", page.inner_text("#hf-info span").strip())
    print("  un fichier absent n'est pas remplacé par la page :", page.evaluate("fetch('/absent.js').then(r => r.status)"))
    G.do_GET, G.do_POST = normal; T.appareils.tout_revoquer(); print("  téléphone retiré, pages gardées effacées :", attendre(lambda: visible("#vue-appairage") and page.evaluate("!Object.keys(localStorage).some(k => k.startsWith('happy.f.'))"), 25))
    print("  erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
