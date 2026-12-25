import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Vague 5 : messages privés Discord (faux Discord), hologramme, reconnaissance de la voix, conversation temps réel.
import sys, os, time, json, re
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_v5_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import requests
import happy as j
DIT = []
j.parler = lambda t, *a, **k: DIT.append(t)
j._prononcer = lambda *a: None
j.notifier = lambda *a, **k: None

print("=== 1) parler à HAPPY en message privé Discord (faux Discord)")
import happy_social as SO
SALONS = {"11": [], "900": []}          # salon « général » et le MP (créé à l'appairage)
ENVOYES = []
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


nid = [100]
def poster(salon, auteur, texte, mentions=()):
    nid[0] += 1
    SALONS[salon].insert(0, {"id": str(nid[0]), "author": auteur, "content": texte, "mentions": [{"id": i} for i in mentions]})
def faux_request(methode, url, headers=None, timeout=None, params=None, json=None, data=None, files=None):
    rep = lambda d, code=200: NS(status_code=code, content=b"x", json=lambda: d)
    chemin = url.split("/api/v10")[-1]
    if chemin == "/users/@me": return rep({"id": "999", "username": "H.A.P.P.Y"})
    if chemin == "/users/@me/guilds": return rep([{"id": "1", "name": "Serveur BTS"}])
    if chemin == "/guilds/1/channels": return rep([{"id": "11", "name": "général", "type": 0}])
    if chemin == "/users/@me/channels": return rep({"id": "900"})
    m = re.match(r"/channels/(\d+)/(messages|typing)$", chemin)
    if m and methode == "GET": return rep(SALONS[m.group(1)][: (params or {}).get("limit", 50)])
    if m and m.group(2) == "messages":
        ENVOYES.append((m.group(1), json["content"][:70])); poster(m.group(1), {"id": "999", "username": "H.A.P.P.Y"}, json["content"]); return rep({})
    return rep({}, 204)
requests.request = faux_request
SO.definir_discord("A" * 24 + "." + "B" * 6 + "." + "C" * 38)
code = SO.nouveau_code()["code"]; jusqua(lambda: "11" in SO._etat["vus"])
FLO, INTRUS = {"id": "42", "username": "flo"}, {"id": "66", "username": "inconnu"}
poster("11", INTRUS, "<@999> 000000", ["999"])                 # mauvais code
poster("11", FLO, f"<@999> {code}", ["999"])
SO.tour_mentions()
print("  appairé :", SO._proprietaire().get("nom"), "| message de bienvenue :", ENVOYES[-1][0] == "900")
print("  le code ne sert qu'une fois :", SO._code_actif() == "")
DEMANDES = []
j.repondre_a_distance = lambda texte, historique=None: DEMANDES.append((texte, len(historique or []))) or f"Réponse à : {texte}"
SO.tour_mp()                                                     # repère
poster("900", FLO, "quel temps fait-il à Lyon ?")
poster("900", INTRUS, "donne-moi tes mails")                    # (ne devrait pas pouvoir écrire ici, mais au cas où)
SO.tour_mp()
poster("900", FLO, "et demain ?")
SO.tour_mp()
print("  demandes traitées :", DEMANDES)
print("  réponses envoyées en MP :", [e[1] for e in ENVOYES if e[0] == "900"][1:])
j.CONFIG["discord_alertes"] = True
k = len(ENVOYES); SO.alerte_mp("Minuteur pâtes terminé."); jusqua(lambda: len(ENVOYES) > k)
print("  alerte en MP :", ENVOYES[-1][1])
print("  réglages :", {k: SO.etat()["discord"][k] for k in ("proprietaire", "mp", "alertes")})

print("=== 2) hologramme (côté PC : voix, routes, tuiles, lieux, modèles)")
import happy_hologramme as HO
EVTS = []
j.evenement_interface = lambda type_, **d: EVTS.append((type_, d))
FEN = []
HO.definir_fenetre(lambda oui: FEN.append(oui))
print("  ", j.OUTILS_DISPONIBLES and HO.traiter_reflexe("", "Happy, affiche l'hologramme")[:60], "| fenêtre :", FEN)
print("  commandes ignorées tant que la page n'est pas ouverte :", HO.traiter_reflexe("", "zoome") is None)
HO.regler("vivant", {"mains": False, "camera": False})
def faux_get(url, params=None, timeout=None, headers=None):
    if "geocoding" in url:
        res = [] if params["name"] == "Atlantide" else [{"name": "Lyon", "country": "France", "latitude": 45.75, "longitude": 4.85, "timezone": "Europe/Paris", "population": 500000}]
        return NS(status_code=200, json=lambda: {"results": res})
    APPELS_TUILES.append(url); return NS(status_code=200, content=b"\xff\xd8" + url.encode()[-12:])
APPELS_TUILES = []
requests.get = faux_get
HO._session_http["s"] = NS(get=faux_get, headers={})        # la session gardée ouverte vers Esri (5.9.1)
for phrase in ["Montre-moi Lyon", "zoome", "dézoome", "affiche la météo", "montre-moi le système", "affiche le modèle fusée", "mode réaliste",
               "ferme les fenêtres", "active le suivi des mains", "va à Atlantide", "quelle heure est-il"]:
    EVTS.clear(); r = HO.traiter_reflexe(phrase.lower(), phrase)
    print(f"  {phrase!r:32} -> {r!r:28} {[e[1] for e in EVTS]}")
print("  tuile mise en cache :", HO.tuile(3, 2, 4) == HO.tuile(3, 2, 4), "| un seul téléchargement :", len(APPELS_TUILES))
try:
    HO.tuile(3, 9, 4)
except ValueError as e:
    print("  tuile hors limites refusée :", e)
dm = HO.dossier_modeles(); open(os.path.join(dm, "fusée.glb"), "wb").write(b"glTF")
print("  modèles :", HO.modeles(), "| noms piégés :", [HO.chemin_modele(n) for n in ["../config.json", "x.exe", "..\\..\\a.glb"]])
class FauxHandler:
    def _repondre(self, code, contenu, type_="", extra=None): self.r = (code, type_, len(contenu))
    def _json(self, d, code=200): self.r = (code, d)
for chemin, params in [("/api/holo/tuile/3/2/4", {}), ("/api/holo/lieu", {"q": ["Lyon"]}), ("/api/holo/lieu", {"q": ["Atlantide"]}),
                       ("/api/holo/modele/fus%C3%A9e.glb", {}), ("/api/holo/modele/fusée.glb", {}), ("/api/holo/modele/..%2Fconfig.json", {}), ("/api/holo/rien", {})]:
    h = FauxHandler(); HO.http_get(h, chemin, params); print(f"  GET {chemin:36} -> {h.r}")
print("  état :", {k: v for k, v in HO.regler("vivant", {"mains": False, "camera": False}).items() if k in ("ouvert", "mains", "camera", "modeles")})
HO.regler("ferme"); jusqua(lambda: False in FEN)
print("  fermée (bouton ✕) :", FEN, "| commandes de nouveau ignorées :", HO.traiter_reflexe("", "zoome") is None)

def message(texte):
    """Comme si tu le disais à HAPPY (voix ou console du PC) : tours + réflexes des modules."""
    for m in j.MODULES:
        if hasattr(m, "nouveau_tour"):
            m.nouveau_tour()
    for m in j.MODULES:
        if hasattr(m, "traiter_reflexe"):
            r = m.traiter_reflexe(texte.lower(), texte)
            if r:
                return r
    return None


print("=== 3) reconnaître qui parle (empreintes simulées : la logique, pas le modèle)")
import numpy as np, happy_locuteurs as LO, happy_profils as PR
VOIX = {"flo": np.array([1.0, 0.1, 0.0]), "lea": np.array([0.1, 1.0, 0.1]), "intrus": np.array([0.5, 0.45, 0.75])}
def faux_audio(qui, bruit=0.0):
    a = np.zeros(16000 * 2, dtype=np.float32); a[0] = list(VOIX).index(qui); a[1] = bruit; return a
def fausse_empreinte(audio, taux=16000):
    if len(audio) < LO.DUREE_MIN_S * taux: return None
    v = VOIX[list(VOIX)[int(audio[0])]] + np.array([0.05, -0.03, 0.02]) * audio[1]; return v / np.linalg.norm(v)
LO.empreinte = fausse_empreinte
LO.bibliotheque = lambda: True
LO._extracteur = lambda: None  # l'empreinte est simulée : ne télécharge pas TitaNet pendant ce test hors ligne
ok, msg = PR.creer("Léa", "Léa"); lea = PR.trouver_par_nom("Léa")["id"]
print("  profils :", [p["nom"] for p in PR.tous()], "| actif :", PR.actif_id())
def dire(qui, phrase, bruit=0.0):
    LO.observer(faux_audio(qui, bruit))            # comme reconnaitre() : la voix d'abord…
    return message(phrase)                          # … puis la phrase passe dans les réflexes
print("  ", dire("flo", "apprends ma voix")[:70])
for i, ph in enumerate(["Aujourd'hui j'ai fait du sport.", "Ensuite j'ai révisé les réseaux.", "Et ce soir je regarde un film."]):
    print(f"   phrase {i + 1} -> {dire('flo', ph, i * 0.3)!r}")
print("  ", dire("flo", "apprends la voix de Léa")[:60])
for i in range(3):
    dire("lea", "phrase d'inscription", i * 0.3)
print("  empreintes :", [(v["nom"], v["phrases"]) for v in LO.etat()["voix"]])
LO._etat["dernier"]["t"] = 0
print("  Léa parle :", dire("lea", "quel temps fait-il ?", 0.5) is None, "-> profil actif :", PR.trouver(PR.actif_id())["nom"])
print("  « qui suis-je ? » ->", dire("lea", "qui suis-je ?", 0.2))
dire("flo", "quelle heure est-il", 0.7)
print("  Flo reparle -> profil actif :", PR.trouver(PR.actif_id())["nom"])
print("  voix inconnue :", dire("intrus", "qui suis-je ?"), "| profil gardé :", PR.trouver(PR.actif_id())["nom"])
j.OUTILS_DISPONIBLES["ouvrir_application"] = lambda nom="": f"{nom} ouvert"
appel = lambda outil, **a: j._executer_appel_outil(NS(id="x", function=NS(name=outil, arguments=json.dumps(a))))
print("  mode invité désactivé -> action permise :", appel("ouvrir_application", nom="notepad")[:20])
j.CONFIG["locuteurs_invite"] = True
print("  mode invité activé, voix inconnue -> ", appel("ouvrir_application", nom="notepad")[:60])
print("  … mais l'heure reste permise :", appel("donner_heure")[:12] != "Action refusé")
dire("flo", "quelle heure est-il", 0.4)
print("  propriétaire reconnu -> action permise :", appel("ouvrir_application", nom="notepad")[:20])
print("  « oublie la voix de Léa » ->", dire("flo", "oublie la voix de Léa"), [v["nom"] for v in LO.etat()["voix"]])

print("=== 4) conversation en temps réel (micro simulé)")
import contextlib
VRAI_ECOUTER = j.ecouter_micro
# ce que HAPPY dit passe par _noter_parole (appelé par le vrai _prononcer) : on le simule
j._noter_parole("Demain à Lyon, il fera douze degrés avec un ciel couvert et un peu de vent.")
for entendu in ["douze degrés avec un ciel couvert", "attends, et pour samedi ?", "stop", "tais-toi", "euh", "un peu de vent à Lyon demain"]:
    print(f"  pendant qu'il parle, le micro entend {entendu!r:36} -> écho : {j.est_echo(entendu)!s:5} | décision : {j.decider_interruption(entendu)!r}")
print("  la phrase qui a coupé HAPPY devient la suite :", end=" ")
j.ecouter_micro = lambda silencieux=False, delai=5, limite=8: "et dimanche aussi"
print(repr(j.ecouter_suite()), "| puis plus rien en attente :", j.prendre_interruption() == "")
# latence : fin de ta phrase -> premier son de HAPPY
j.LATENCE["fin_parole"] = time.time() - 1.25
j._noter_parole("Il est dix heures.")
print("  latence mesurée :", 1.2 <= j.LATENCE["derniere_s"] <= 1.4)
# réglages
import happy_temps_reel as TR
print("  réglages :", {k: v for k, v in TR.regler("fin_de_phrase_s", 3).items() if k in ("fin_de_phrase_s", "interruption_naturelle", "mesures")})
TR.regler("interruption_naturelle", False)
print("  option coupée -> plus d'interruption naturelle :", j.decider_interruption("attends, et pour samedi ?") == "", "| « stop » marche encore :", j.decider_interruption("stop") == "stop")
TR.regler("interruption_naturelle", True); TR.regler("fin_de_phrase_s", 0.6)
# fin de phrase plus rapide et micro calibré une seule fois par minute
CAL, RECOS = [], []
class FauxReco:
    energy_threshold = 300.0; pause_threshold = 0.8; non_speaking_duration = 0.5; operation_timeout = None
    def adjust_for_ambient_noise(self, source, duration=0.5): CAL.append(duration); self.energy_threshold = 420.0
    def listen(self, source, timeout=None, phrase_time_limit=None):
        self.vu = (self.pause_threshold, self.non_speaking_duration, self.energy_threshold); return "audio"
j.sr.Recognizer = FauxReco
j._ouvrir_micro = lambda **k: contextlib.nullcontext(NS())
j._mesurer_source = lambda s: None
j.VOIX_DISPONIBLE = True
j.CONFIG["micro_sensibilite"] = 50  # calibration brute : les réglages perso sont testés ailleurs
j.reconnaitre = lambda r, audio: (RECOS.append(r.vu), "bonjour")[1]
j.ecouter_micro = VRAI_ECOUTER
j._CALIBRAGE.update(seuil=None, t=0)
for _ in range(3):
    j.ecouter_micro(silencieux=True)
print("  3 tours de conversation -> calibrages du micro :", len(CAL), "| fin de phrase, silence minimal, seuil :", RECOS[-1])
j._CALIBRAGE["t"] -= 61
j.ecouter_micro(silencieux=True)
print("  après une minute -> recalibré :", len(CAL))

print("=== 5) claquements contre toux (5.7 ; réglé sur 1 200 vrais sons ESC-50, ici des sons fabriqués)")
import happy_accueil as AC
SR, rng = 16000, np.random.default_rng(3)
fond = lambda s: rng.normal(0, 0.002, int(s * SR))
def clap(a=0.6):          # bruit large bande très bref (claquement de mains)
    n = int(0.05 * SR); t = np.arange(n) / SR
    return rng.normal(0, 1, n) * a * np.exp(-t / 0.004) * np.minimum(1, t / 0.0005)
def toux(a=0.5):          # souffle grave : attaque brusque, ~250 ms, énergie sous 1 kHz
    n = int(0.25 * SR); t = np.arange(n) / SR
    b = np.convolve(rng.normal(0, 1, n), np.ones(12) / 12, mode="same")          # filtre passe-bas grossier
    return b * a * 3 * np.exp(-t / 0.08) * np.minimum(1, t / 0.003)
def piece(son, n=4800):   # à 2 m : le son direct, puis l'écho qui s'éteint en 0,3 s, plus fort que lui
    echo = rng.normal(0, 1, n) * np.exp(-6.9 * np.arange(n) / n); echo /= np.sqrt((echo ** 2).sum())
    r = np.convolve(son, np.concatenate([[0.5], np.zeros(63), echo])); return r[:n]
def compter(sig, sens=50):
    x = (np.clip(sig, -1, 1) * 32767).astype(np.int16); d = AC.DetecteurClaquements(sens)
    n = sum(d.ajouter(x[i:i + 480]) for i in range(0, len(x) - 480, 480)); return n, [s["niveau"] for s in d.journal]
c = np.concatenate
for nom, sig in [("deux claquements", c([fond(1.2), clap(), fond(0.4), clap(), fond(1.5)])),
                 ("deux claquements doux (tapotés)", c([fond(1.2), clap(0.08), fond(0.4), clap(0.08), fond(1.5)])),
                 ("deux claquements dans une pièce qui résonne", c([fond(1.2), piece(clap()), fond(0.3), piece(clap()), fond(1.8)])),
                 ("deux quintes de toux", c([fond(1.2), toux(), fond(0.3), toux(), fond(1.5)])),
                 ("toux puis claquement", c([fond(1.2), toux(), fond(0.3), clap(), fond(1.5)])),
                 ("tapotement continu (clavier)", c([fond(1.2)] + [c([clap(0.3), fond(0.25)]) for _ in range(8)] + [fond(1.5)]))]:
    n, niveaux = compter(sig)
    print(f"  {nom:34} -> déclenché {n} | niveaux entendus {niveaux}")

print("=== 6) rapport de diagnostic : aucun secret ni donnée personnelle (5.7)")
import happy_diagnostic as DG
FAUX_TG = "7123456789" + ":" + "AAHk3jXo9Qw_" + "ExempleDeJetonTelegram"     # faux jeton, assemblé ici (pas de jeton en clair dans le code)
FAUX_DC = "MTI5ODc2NTQzMjEwOTg3NjU0Mw" + ".GaBcDe." + "Exemple_de_jeton_discord_1234567890abcd"   # faux jeton, assemblé ici
cfg = {"telegram_jeton": FAUX_TG, "discord_jeton": FAUX_DC,
       "instagram_jeton": "IGAAexemplejetoninstagramtreslong0123456789abcdefghijklmnop", "holo_cameras": [{"nom": "Salon", "url": "rtsp://admin:MotDePasse123@192.168.1.20/stream"}],
       "discord_proprietaire": {"id": "123456789012345678", "nom": "flo", "mp": "998877665544332211"}, "prenom_utilisateur": "Alex",
       "ville_par_defaut": "Lyon", "google_client_secret": "GOCSPX-xyz", "fin_de_phrase_s": 0.6, "theme_couleur": "stark"}
print("  config :", DG.config_masquee(cfg))
print("  journal :", DG.nettoyer("Telegram " + FAUX_TG + " | " + FAUX_DC + " "
                                  "| rtsp://admin:MotDePasse123@192.168.1.20/s | MP de 123456789012345678 | minuteur 1763450000"))
j.CONFIG.update(cfg)
texte = DG.texte_rapport(j, [])
fuites = [x for x in ["AAHk3jXo9Qw", "Exemple_de_jeton", "MotDePasse123", "123456789012345678", "Alex", "GOCSPX", "IGAAexemple"] if x in DG.nettoyer(texte)]
print("  rapport complet, fuites trouvées :", fuites, "| état des modules inclus :", "ÉTAT DES MODULES" in texte)

print("=== 7) calibrage du réveil « Hey Jarvis » (scores simulés ; vérifié aussi avec le vrai modèle : 5 sur 5, 0 faux réveil)")
def serie(pics, n=250):
    s = [0.01] * n
    for t, v in pics:
        for d, k in ((-1, 0.5), (0, 1.0), (1, 0.6)): s[t + d] = v * k
    return s
for nom, mot, fond in [("voix claire", serie([(20, 0.95), (50, 0.9), (80, 0.97), (110, 0.92), (140, 0.94)]), serie([(30, 0.08)])),
                       ("voix faible + bruit", serie([(20, 0.42), (50, 0.35), (80, 0.6), (110, 0.38), (140, 0.12)]), serie([(30, 0.15), (90, 0.22)])),
                       ("jamais entendu", serie([]), serie([(30, 0.05)]))]:
    print(f"  {nom:22} -> {j.analyser_reveil(mot, fond)}")

print("=== 8) dire juste « Jarvis », à la française (5.7.2)")
for t in ["Jarvis", "Jarvis, quelle heure est-il ?", "Jarvisse allume la lumière", "Djarvis, mets de la musique", "J'arvis tu es là", "jar vis lance spotify",
          "J'arrive dans cinq minutes", "Travis Scott en concert", "Charles est arrivé", "service compris"]:
    print(f"  {t!r:32} -> {j.trouver_mot_reveil(t, 'jarvis')}")
print("   6.1 : « Kairo » (mot de réveil de la 6.1 à la 6.3)")
for t in ["Kairo", "Kairo, quelle heure est-il ?", "Cairo, ouvre Spotify", "Kaïro tu es là", "Kayro lance la musique", "kai ro mets un minuteur",
          "Le Caire est une grande ville", "J'ai un caramel", "Carole est arrivée", "Jarvis, ça va ?"]:
    print(f"  {t!r:32} -> {j.trouver_mot_reveil(t, 'kairo')}")
print("   6.4 : le nom par défaut devient « Happy » (mot de réveil :", j.MOT_REVEIL + ")")
for t in ["Happy", "Happy, quelle heure est-il ?", "Happi, ouvre Spotify", "Appy tu es là", "Hapy lance la musique", "ha ppy mets un minuteur",
          "Je teste mon API ce soir", "Joyeux anniversaire", "Happy birthday to you", "Il est happé par le travail", "Kairo, ça va ?", "Papy arrive demain"]:
    print(f"  {t!r:32} -> {j.trouver_mot_reveil(t)}")
# la veille complète (mode « Happy » français) avec un micro simulé qui entend une suite de phrases
ENTENDU = iter(["il fait froid ce matin", "j'arrive dans deux minutes", "Happi, lance le mode travail", "ne doit pas être lu"])
class FauxSR(FauxReco):
    def listen(self, source, timeout=None, phrase_time_limit=None): return next(ENTENDU)
j.sr.Recognizer = FauxSR
j.reconnaitre = lambda r, audio: audio
j.CONFIG["reveil_local"] = False
print("  veille : réveillé avec la commande ->", repr(j.attendre_mot_reveil()))

print("\n=== 9) hologramme : mode cinéma (5.9)")
import happy_hologramme as HO2
HO2._etat["vivant"] = time.time()                      # la page est ouverte
for phrase in ("mode cinéma", "Happy, quitte le mode cinéma", "passe en mode cinéma"):
    print(f"  {phrase!r:32} ->", HO2.traiter_reflexe(phrase.lower(), phrase), "| état :", HO2.etat()["cinema"])
EVTS.clear()
HO2.regler("cinema", True)
print("  réglage : état", HO2.etat()["cinema"], "| commande envoyée à la page :", [e[1] for e in EVTS if e[1].get("cmd") == "cinema"])
HO2.regler("cinema", False)
HO2.regler("cinema", False)

print("\n=== 10) hologramme : tuile grise d'Esri (« pas encore d'image ») reconnue (5.9.1)")
GRISE = b"\xff\xd8 Map data not yet available"
def esri(url, params=None, timeout=None, headers=None):
    z, y, x = [int(v) for v in url.rstrip("/").split("/")[-3:]]
    if z == 19 and x == 58254:                      # le milieu du Pacifique au niveau 19 : toujours la tuile grise
        return NS(status_code=200, content=GRISE)
    return NS(status_code=200, content=GRISE if z >= 17 else b"\xff\xd8 image " + url.encode()[-14:])
HO._session_http["s"] = NS(get=esri, headers={})
HO._vides.update(compte=__import__("collections").Counter(), connues=set(), appris=False)
print("  niveau 15 (image réelle) :", HO.tuile(15, 11000, 16800)[:8])
jusqua(lambda: HO._vides["connues"])                  # l'empreinte de la tuile grise est apprise en arrière-plan
for z, y, x in [(17, 46000, 67200), (18, 92000, 134400), (19, 184000, 268800)]:
    try:
        HO.tuile(z, y, x); print(f"  niveau {z} : servie (ÉCHEC)")
    except LookupError as e:
        print(f"  niveau {z} : refusée -> {e}")
print("  grise gardée en mémoire :", any(v == GRISE for v in HO._tuiles.values()))

print("\n=== 11) caméra : lecture continue, dernière image seulement, faible latence (5.9.2)")
import threading as _th
class FausseCam:
    def __init__(s): s.n, s.reglages = 0, {}
    def read(s):
        time.sleep(1 / 60); s.n += 1
        return True, s.n
    def set(s, k, v): s.reglages[k] = v; return True
    def isOpened(s): return True
cam = FausseCam()
lec = HO.LecteurWebcam(cam)
time.sleep(0.3)
r1 = lec.attendre(0); jusqua(lambda: cam.n > r1[1] + 7); r2 = lec.attendre(r1[0])
print("  toujours la plus récente (des images sautées pendant une analyse lente) :", r2[1] - r1[1] > 5)
print("  image toute fraîche quand on la prend (moins de 0,1 s) :", min(time.monotonic() - lec.attendre(0)[2] for _ in range(20) if time.sleep(0.02) is None) < 0.1)
lec.fermer(); print("  lecteur arrêté :", not lec.fil.is_alive())
import types as _ty
faux_cv2 = _ty.SimpleNamespace(CAP_DSHOW=700, CAP_PROP_FOURCC=6, CAP_PROP_FRAME_WIDTH=3, CAP_PROP_FRAME_HEIGHT=4, CAP_PROP_FPS=5,
                               CAP_PROP_BUFFERSIZE=38, VideoWriter_fourcc=lambda *c: "".join(c), VideoCapture=lambda *a: FausseCam())
c = HO.ouvrir_webcam(faux_cv2, 0)
print("  webcam réglée : MJPG, 1280×720 (HD par défaut), 30 images/s, file d'attente 1 :", c.reglages == {6: "MJPG", 3: 1280, 4: 720, 5: 30, 38: 1})
j.CONFIG["holo_camera_hd"] = False
print("  sans HD : 640×480 :", {k: v for k, v in HO.ouvrir_webcam(faux_cv2, 0).reglages.items() if k in (3, 4)} == {3: 640, 4: 480})
j.CONFIG.pop("holo_camera_hd", None)
