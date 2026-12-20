import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Globe façon Google Earth : altitudes Terrarium relayées par HAPPY (route /api/holo/relief), en cache. Faux réseau.
import sys, os, time
os.environ["HOME"] = os.path.abspath("home_hologrelief_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_hologramme as H

DEMANDES = []


class Rep:
    def __init__(self, code=200, contenu=b""):
        self.status_code, self.content = code, contenu


class FausseSession:
    headers = {}

    def get(self, url, params=None, timeout=None):
        DEMANDES.append(url)
        if "/terrarium/14/" in url:
            return Rep(404)
        return Rep(200, b"PNG-RELIEF")


H._session_http["s"] = FausseSession()


class FauxHandler:
    def _repondre(self, code, contenu, type_="", extra=None): self.r = (code, type_, contenu, (extra or {}).get("Cache-Control"))
    def _json(self, d, code=200): self.r = (code, d)


print("=== 1) tuile d'altitudes : adresse z/x/y d'AWS (x avant y), puis cache mémoire")
h = FauxHandler(); H.http_get(h, "/api/holo/relief/10/362/532", {})
print("   réponse :", h.r, "| demandée à :", DEMANDES[-1].split("elevation-tiles-prod/")[1])
h = FauxHandler(); H.http_get(h, "/api/holo/relief/10/362/532", {})
print("   deuxième fois, sans réseau :", len(DEMANDES) == 1, "| séparée des images :", (10, 362, 532) not in H._tuiles)

print("\n=== 2) limites et absences")
for chemin in ["/api/holo/relief/16/0/0", "/api/holo/relief/3/9/0", "/api/holo/relief/14/1/1"]:
    h = FauxHandler(); H.http_get(h, chemin, {}); print(f"   {chemin:28} ->", h.r)

print("\n=== 3) source réglable (holo_relief)")
j.CONFIG["holo_relief"] = "https://exemple.invalid/{z}/{x}/{y}.png"
H.relief(5, 11, 16); print("   ", DEMANDES[-1])
j.CONFIG.pop("holo_relief")
