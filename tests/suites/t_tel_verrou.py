import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le verrou du téléphone (Face ID, visage ou empreinte Android) : poser, ouvrir, se retrouver enfermé dehors, refuser une réponse fausse ou rejouée,
# PC relancé, PC éteint, autre PC du groupe, retirer. Le téléphone est un vrai navigateur avec un capteur simulé (WebAuthn).
import sys, os, time, json, socket, threading
os.environ["HOME"] = os.path.abspath("home_verrou_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import requests, urllib3.util.connection
urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET      # sous Windows, « localhost » essaie d'abord IPv6 : 2 s perdues à chaque demande
import happy as j
import happy_mobile as M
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
V = T.verrou_visage
code = lambda r: r.status_code
def poste(chemin, origine=B, **k): return requests.post(B + "/api/" + chemin, headers={**H, "Origin": origine}, json=k)
AVANT = """(() => { const g = navigator.credentials.get.bind(navigator.credentials); window.VUES = [];
  const f = window.fetch; window.fetch = (u, o) => { if (String(u).endsWith("/api/verrou") && o?.body) window.VUES.push(JSON.parse(o.body)); return f(u, o); }; })()"""

with sync_playwright() as pw:
    nav = ouvrir(pw)
    ctx = nav.new_context(viewport={"width": 360, "height": 640}, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block",
                          user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
    page = ctx.new_page(); page.set_default_timeout(10_000); page.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0])); page.add_init_script(AVANT)
    cdp = ctx.new_cdp_session(page); cdp.send("WebAuthn.enable")
    capteur = cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {"protocol": "ctap2", "transport": "internal", "hasResidentKey": True, "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True}})["authenticatorId"]
    visage = lambda oui: cdp.send("WebAuthn.setUserVerified", {"authenticatorId": capteur, "isUserVerified": oui})
    page.goto(B); page.evaluate("j => localStorage.setItem('jarvis_jeton', j)", jeton)
    visible = lambda s: page.locator(s).is_visible()

    def attendre(vrai, delai=12):
        fin = time.time() + delai
        while time.time() < fin:
            try:
                if vrai():
                    return True
            except Exception:
                pass
            time.sleep(.1)
        return False

    def entrer(): page.goto(B); page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000)
    dedans = lambda: not visible("#hb-verrou") and "Facture" in page.inner_text("#page-accueil")
    entrer()
    print("=== 1) poser le verrou")
    print("  sans verrou, rien ne change :", attendre(dedans), code(requests.get(B + "/api/etat", headers=H)))
    page.tap("#hb-roue"); case = page.locator("#opt-verrou"); case.scroll_into_view_if_needed(); case.check(); print("  posé :", attendre(lambda: page.evaluate("HAPPY_VERROU.actif()")), "| encore ouvert :", code(requests.get(B + "/api/etat", headers=H)))
    fiche = next(a for a in T.appareils.exporter())["visage"]; print("  sur le PC, une clé publique et rien d'autre :", sorted(fiche), "| page du téléphone :", fiche["site"])
    # Pendant qu'on vérifie le PC tout seul, la page se tait : sinon elle redemande le visage, et le capteur simulé dit oui.
    muette = lambda oui: page.route("**/api/**", lambda r: r.abort()) if oui else page.unroute("**/api/**")
    print("=== 2) fermé, le jeton ne suffit plus")
    muette(True); V._ouverts.clear()
    print("  lire :", {code(requests.get(B + "/api/" + c, headers=H)) for c in ("etat", "chats", "chat?id=c1", "f/agenda", "f/modeles", "3d/fichier?nom=x", "courses", "reseau", "modes_vie", "revision", "push/cle", "images/x")})
    print("  agir :", {code(poste(c)) for c in ("discuter", "f/maison", "telecommande", "pc", "securite", "siri/jeton", "oublier", "chat/supprimer", "courses", "mode", "transcrire", "piece")}, "| discussions gardées :", len(T.chats.liste(app)))
    print("  sans jeton :", code(requests.post(B + "/api/verrou", json={"action": "defi"})))
    print("=== 3) ouvrir"); muette(False)
    page.evaluate("HAPPY_M.sonder()"); print("  appli restée fermée longtemps, elle s'ouvre sur le visage :", attendre(lambda: page.evaluate("VUES.some(v => v.action === 'ouvrir')")) and attendre(lambda: not visible("#hb-verrou")), code(requests.get(B + "/api/etat", headers=H)))
    visage(False); entrer(); print("  pas reconnu : écran fermé", attendre(lambda: visible(".vr-ouvrir")), "| rien derrière :", page.evaluate("document.querySelector('#vue-app').inert"), "Facture" not in page.inner_text("#page-accueil"), "| PC fermé :", code(requests.get(B + "/api/etat", headers=H)))
    visage(True); page.tap(".vr-ouvrir"); print("  reconnu :", attendre(dedans), code(requests.get(B + "/api/etat", headers=H)))
    print("=== 4) réponses fausses")
    bon = page.evaluate("VUES.filter(v => v.action === 'ouvrir').pop()"); muette(True); V._ouverts.clear()
    def essai(c, origine=B, defi=True):
        if defi: poste("verrou", action="defi")
        r = poste("verrou", origine, **c); return code(r)
    print("  rejouée :", essai(bon), "| sans défi :", essai(bon, defi=False))
    import base64, hashlib
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    b64 = lambda o: base64.urlsafe_b64encode(o).decode().rstrip("=")
    voleur = ec.generate_private_key(ec.SECP256R1())
    def forger(cle=voleur, drapeaux=5, site="localhost", origine=B, genre="webauthn.get"):
        d = poste("verrou", action="defi").json()["defi"]; client = json.dumps({"type": genre, "challenge": d, "origin": origine}).encode()
        fiche_ = hashlib.sha256(site.encode()).digest() + bytes([drapeaux]) + b"\0\0\0\0"
        return {"action": "ouvrir", "client": b64(client), "donnees": b64(fiche_), "signature": b64(cle.sign(fiche_ + hashlib.sha256(client).digest(), ec.ECDSA(hashes.SHA256())))}
    print("  autre clé :", essai(forger(), defi=False), "| le téléphone n'a pas vérifié la personne :", essai(forger(drapeaux=1), defi=False), "| autre page :", essai(forger(origine="https://pirate.ts.net"), defi=False), "| illisible :", essai({"action": "ouvrir", "client": "%%", "donnees": 3, "signature": None}))
    print("  poser une autre clé par-dessus :", essai({"action": "activer", "id": "AAAA", "cle": "AAAA"}), "| retirer sans se montrer :", essai({**bon, "action": "retirer"}), "| toujours fermé :", code(requests.get(B + "/api/etat", headers=H)))
    T.appareils.fusionner([{**T.appareils.exporter()[0], "maj": time.time() + 5, "visage": None}], {}); print("  un ancien PC du groupe ne l'efface pas :", bool(T.appareils.exporter()[0].get("visage")))
    print("=== 5) pannes")
    muette(False); T.verrou_visage = V = M.Verrou(T.appareils); entrer(); print("  HAPPY relancé sur le PC :", attendre(dedans))
    G = M.GestionnaireMobile; normal = G.do_POST, G.do_GET
    page.evaluate("Object.defineProperty(document, 'hidden', { get: () => window.CACHE, configurable: true }); CACHE = true; document.dispatchEvent(new Event('visibilitychange'))"); voile = visible("#hb-verrou")
    page.evaluate("CACHE = false; document.dispatchEvent(new Event('visibilitychange'))"); print("  aperçu du téléphone caché :", voile, "| retour rapide, rien à refaire :", not visible("#hb-verrou"))
    page.route("**/api/**", lambda r: r.abort()); page.evaluate("HAPPY_VERROU.demander()"); print("  PC éteint, le visage ouvre les pages gardées :", attendre(lambda: not visible("#hb-verrou"))); page.unroute("**/api/**")
    print("=== 6) retirer")
    entrer(); attendre(dedans); visage(False); page.tap("#hb-roue"); case = page.locator("#opt-verrou"); case.scroll_into_view_if_needed(); case.click(); time.sleep(1.5); print("  pas reconnu, il reste :", bool(T.appareils.exporter()[0].get("visage")), attendre(lambda: case.is_checked()))
    visage(True); case.click(); print("  reconnu, il part :", attendre(lambda: not T.appareils.exporter()[0].get("visage") and not page.evaluate("HAPPY_VERROU.actif()")), "| l'appli s'ouvre sans rien demander :", (entrer(), attendre(dedans))[1], page.evaluate("HAPPY_VERROU.actif()"), "| sans scan, pas de mot d'accueil :", not visible("#hb-mot"))
    print("  erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
