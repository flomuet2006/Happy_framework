import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Serveur du téléphone (happy_mobile.py) : vraies requêtes HTTP sur 127.0.0.1, IA simulée.
import sys, os, time, json, socket, threading
os.environ["HOME"] = os.path.abspath("home_tel_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import requests
import happy as j
import happy_code as JC
import happy_mobile as M
j.parler = lambda *a, **k: None
j._prononcer = lambda *a: None


class FauxCtrl:
    def __init__(self):
        self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self):
        return {"ia": True, "modele": "x", "cpu": 10, "ram": 20, "disque": 30, "batterie": None,
                "minuteurs": [{"id": 1, "libelle": "pâtes", "reste_s": 300, "duree_s": 600}]}
    def agenda_donnees(self): return {"agenda": [], "taches": []}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _terminer_traitement(self): self.traitement_en_cours = False
    def _toast(self, *a): pass


s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(FauxCtrl())
print("serveur démarré :", T.demarrer())
B = f"http://127.0.0.1:{port}"
code = T.nouveau_code()["brut"]
jeton = requests.post(B + "/api/appairer", json={"code": code, "nom": "Test"}).json()["jeton"]
H = {"Authorization": "Bearer " + jeton}

print("=== 1) fichiers de la page")
for chemin in ["/md.js", "/vendor/mermaid.min.js", "/m.js", "/sw.js", "/manifest.webmanifest"]:
    r = requests.get(B + chemin)
    print(f"  {chemin:24} {r.status_code} {r.headers.get('Content-Type', '').split(';')[0]}")
man = requests.get(B + "/manifest.webmanifest").json()
print("  partage :", man["share_target"]["action"], "| raccourcis :", [x["short_name"] for x in man["shortcuts"]])
print("  partage sans service worker -> retour à l'appli :", requests.post(B + "/partage", allow_redirects=False).status_code)

print("=== 2) documents et photos")
APPELS = []
def faux_appel(messages, jetons=0, modele=None, **k):
    dernier = messages[-1]["content"]
    texte = dernier if isinstance(dernier, str) else dernier[0]["text"]
    APPELS.append({"modele": modele, "images": 0 if isinstance(dernier, str) else len(dernier) - 1,
                   "cours": "Héritage" in texte, "systeme_tel": "téléphone" in messages[0]["content"]})
    return "Voici ta **fiche** :\n- point 1\n```mermaid\nclassDiagram\nA <|-- B\n```"
JC._appel_ia = faux_appel
j.client_ia = object()
j.repondre_a_distance = lambda texte, contexte=None: "réponse avec outils : " + texte

print("  sans jeton :", requests.post(B + "/api/piece", data=b"x", headers={"X-Nom": "a.txt"}).status_code)
cours = "Cours de POO\nL'Héritage permet à une classe B de reprendre les attributs de A.\n" * 20
r = requests.post(B + "/api/piece", data=cours.encode(), headers={**H, "X-Nom": "cours%20POO.txt", "Content-Type": "text/plain"}).json()
chat = r["chat"]["id"]
print("  document :", r["type"], "|", r["message"], "|", [d["nom"] for d in r["documents"]])
r2 = requests.post(B + "/api/discuter", json={"texte": "fais-moi une fiche sur l'héritage", "chat": chat}, headers=H).json()
print("  réponse avec le cours :", r2["ok"], APPELS[-1], "| note :", "Lu pour cette réponse" in r2["reponse"])
print("  documents gardés dans la discussion :", [d["nom"] for d in requests.get(B + "/api/chat?id=" + chat, headers=H).json()["documents"]])
from PIL import Image
import io
img = io.BytesIO(); Image.new("RGB", (40, 30), (200, 30, 30)).save(img, "JPEG")
p = requests.post(B + "/api/piece", data=img.getvalue(), headers={**H, "X-Nom": "exo.jpg", "X-Chat": chat, "Content-Type": "image/jpeg"}).json()
print("  photo :", p["type"], p["nom"])
r3 = requests.post(B + "/api/discuter", json={"texte": "", "chat": chat, "photos": [p["id"]]}, headers=H).json()
print("  photo envoyée au modèle de vision :", APPELS[-1]["images"], APPELS[-1]["modele"] == JC.MODELE_VISION)
print("  message gardé :", requests.get(B + "/api/chat?id=" + chat, headers=H).json()["messages"][-2]["texte"])
print("  photo d'un autre appareil ignorée :", T.pieces.photos("ffffffff", [p["id"]]) == [])
print("  rien dans la discussion du Chat IA du PC :", JC.discussion_chat == [] and JC.documents_chat == [])
ret = requests.post(B + "/api/piece/retirer", json={"chat": chat, "id": r["documents"][0]["id"]}, headers=H).json()
print("  document retiré :", ret["documents"])
r4 = requests.post(B + "/api/discuter", json={"texte": "quelle heure est-il", "chat": chat}, headers=H).json()
print("  sans document -> chemin habituel (outils) :", r4["reponse"])
print("  fichier refusé (secret) :", requests.post(B + "/api/piece", data=b"GROQ_API_KEY=x", headers={**H, "X-Nom": ".env", "X-Chat": chat}).json().get("message", ""))
print("  trop gros :", requests.post(B + "/api/piece", data=b"0" * (M.MAX_PIECE + 1), headers={**H, "X-Nom": "gros.pdf"}).status_code)

print("=== 3) images créées par HAPPY")
dossier = os.path.join(os.environ["HOME"], "Documents", "HAPPY", "Images"); os.makedirs(dossier, exist_ok=True)
open(os.path.join(dossier, "logo-1.png"), "wb").write(b"\x89PNG" + b"0" * 2000)
class FauxImages:
    @staticmethod
    def chemin_image(nom):
        c = os.path.join(dossier, nom); return c if nom == "logo-1.png" and os.path.isfile(c) else ""
    @staticmethod
    def demande_chat(m):
        return "![logo-1.png](/api/images/logo-1.png)" if m.lower().startswith("dessine") else None
j._images = FauxImages
print("  avec jeton :", requests.get(B + "/api/images/logo-1.png", headers=H).status_code,
      "| sans jeton :", requests.get(B + "/api/images/logo-1.png").status_code,
      "| chemin piégé :", requests.get(B + "/api/images/..%2Fconfig.json", headers=H).status_code)
print("  « dessine-moi » :", requests.post(B + "/api/discuter", json={"texte": "Dessine-moi un logo", "chat": chat}, headers=H).json()["reponse"])

print("=== 4) minuteurs et télécommande")
e = requests.get(B + "/api/etat", headers=H).json()
print("  minuteurs :", e["minuteurs"], "| télécommande proposée :", e["telecommande"] is True)        # multiplateforme : Windows, macOS et Linux
FAIT = []
j.OUTILS_DISPONIBLES["controle_media"] = lambda action="": FAIT.append(("média", action)) or "ok"
j.OUTILS_DISPONIBLES["regler_volume"] = lambda action="", niveau=None: FAIT.append(("volume", action)) or "ok"
j.OUTILS_DISPONIBLES["verrouiller_pc"] = lambda **_: FAIT.append(("verrou",)) or "Session verrouillée."
for a in ["lecture", "suivant", "volume+", "muet", "verrouiller"]:
    requests.post(B + "/api/telecommande", json={"action": a}, headers=H)
print("  actions :", FAIT)
print("  action inconnue :", requests.post(B + "/api/telecommande", json={"action": "eteindre"}, headers=H).status_code,
      "| sans jeton :", requests.post(B + "/api/telecommande", json={"action": "lecture"}).status_code)
print("  outils autorisés depuis le téléphone :", sorted({"lancer_minuteur", "demarrer_pomodoro", "chercher_connaissances",
      "controle_media", "regler_volume", "verrouiller_pc", "programmer_demande"} & j.OUTILS_DISTANT))
print("  toujours interdits :", sorted({"ouvrir_application", "regarder_ecran", "ouvrir_site", "generer_image",
      "demander_alimentation", "lire_document"} & j.OUTILS_DISTANT))

print("=== 4b) protocole sécurité depuis le téléphone")
SEC = []
j._securite = type("FauxSecurite", (), {"armer": staticmethod(lambda: SEC.append("armé") or "Protocole sécurité activé."),
                                       "desarmer": staticmethod(lambda raison="": SEC.append(raison) or "Protocole sécurité désactivé."),
                                       "etat": staticmethod(lambda: {"arme": SEC[-1:] == ["armé"]})})
print("  état montré :", requests.get(B + "/api/etat", headers=H).json()["securite"])
print("  ", requests.post(B + "/api/securite", json={"action": "activer"}, headers=H).json())
print("  ", requests.post(B + "/api/securite", json={"action": "desactiver"}, headers=H).json(), SEC)
print("  sans jeton :", requests.post(B + "/api/securite", json={"action": "desactiver"}).status_code)
print("=== 5) suppression")
requests.post(B + "/api/chat/supprimer", json={"id": chat}, headers=H)
print("  documents effacés avec la discussion :", T.pieces.documents(requests.get(B + "/api/etat", headers=H) and "x" or "", chat) == [] and
      not os.path.exists(os.path.join(M.DOSSIER_DOCS, jeton.split(".")[0], chat + ".json")))
T.arreter()
