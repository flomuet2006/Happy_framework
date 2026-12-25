import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Recherche de lieux à grande échelle (« trouve-moi les salles Neoness autour de moi ») affichée sur le globe.
# Faux réseau : géocodage, Overpass et Nominatim simulés, aucun appel réel.
import sys, os, time, json
os.environ["HOME"] = os.path.abspath("home_hololieux_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import requests
import happy as j
import happy_hologramme as H

H._position_windows = lambda: None                    # jamais la vraie position du PC qui lance les tests
DEMANDES, EVTS = [], []
VILLES = {"paris": {"name": "Paris", "latitude": 48.8566, "longitude": 2.3522, "feature_code": "PPLC", "country_code": "FR"},
          "lyon": {"name": "Lyon", "latitude": 45.764, "longitude": 4.8357, "feature_code": "PPLA", "country_code": "FR"},
          "france": {"name": "France", "latitude": 46.0, "longitude": 2.0, "feature_code": "PCLI", "country_code": "FR"}}


class Rep:
    def __init__(self, code=200, js=None):
        self.status_code, self._js = code, js

    def json(self):
        return self._js


def faux_get(url, params=None, timeout=None):
    nom = H._norm((params or {}).get("name", ""))
    return Rep(js={"results": [VILLES[nom]]} if nom in VILLES else {})


NEONESS = [
    {"type": "node", "lat": 48.8606, "lon": 2.3470, "tags": {"name": "Neoness Châtelet", "brand": "Neoness", "addr:housenumber": "12",
                                                            "addr:street": "Rue de Rivoli", "addr:postcode": "75004", "addr:city": "Paris",
                                                            "opening_hours": "Mo-Su sunrise-sunset"}},
    {"type": "way", "center": {"lat": 48.8790, "lon": 2.3550}, "tags": {"name": "Neoness Gare du Nord", "brand": "Neoness"}},
    {"type": "node", "lat": 48.8606, "lon": 2.3470, "tags": {"name": "Neoness Châtelet"}},          # doublon (name + brand)
    {"type": "node", "lat": 48.9300, "lon": 2.3600, "tags": {"brand": "Neoness"}},                 # sans nom : l'enseigne
    {"type": "relation", "tags": {"name": "sans position"}},
]
ETAT = {"overpass": "ok"}


class FausseSession:
    headers = {}

    def post(self, url, data=None, timeout=None):
        DEMANDES.append(("overpass", url, data["data"]))
        if ETAT["overpass"] == "panne":
            return Rep(504)
        q = data["data"]
        if "n[eéèêë][oôö]n[eéèêë]ss" in q.lower():
            # rien à 10 km autour de Lyon : le rayon doit s'élargir
            if "45.76400" in q:
                return Rep(js={"elements": [] if "around:10000" in q else
                               [{"type": "node", "lat": 45.7485, "lon": 4.8467, "tags": {"name": "Neoness Lyon Jean Macé"}}]})
            return Rep(js={"elements": NEONESS})
        if '"amenity"="pharmacy"' in q:
            return Rep(js={"elements": [{"type": "node", "lat": 48.857, "lon": 2.351, "tags": {"name": "Pharmacie de l'Hôtel de Ville"}}]})
        return Rep(js={"elements": []})

    def get(self, url, params=None, timeout=None):
        if "ipwho.is" in url:
            DEMANDES.append(("ip", url, {}))
            return Rep(js={"success": ETAT.get("ip", True), "latitude": 45.5866, "longitude": 5.2736, "city": "Bourgoin-Jallieu"})
        DEMANDES.append(("nominatim", url, dict(params or {})))
        return Rep(js=[{"lat": "48.8606", "lon": "2.347", "name": "Neoness Châtelet",
                        "address": {"house_number": "12", "road": "Rue de Rivoli", "postcode": "75004", "city": "Paris"}}])


requests.get = faux_get
H._session_http["s"] = FausseSession()
j.CONFIG["ville_par_defaut"] = "Paris"
j.CONFIG.pop("ma_position", None)
j.CONFIG["localisation_auto"] = False                # parties 1 à 10 : ville par défaut (voir 11 pour la position auto)
_avant_evt = getattr(j, "evenement_interface", None)
j.evenement_interface = lambda type_, **d: EVTS.append((type_, d))
H._etat["vivant"] = time.time()                      # hologramme déjà ouvert

print("=== 1) ce qui est cherché : une enseigne nommée, sinon une catégorie OpenStreetMap")
for q in ["salles Neoness", "les salles Neoness", "pharmacies", "salles de sport", "les hôpitaux", "boulangerie Paul",
          "des magasins Lidl", "Crédit Agricole", "arrêts de bus"]:
    print(f"   {q!r:24} ->", H.analyser_demande(q))

print("\n=== 2) d'où on cherche : lieu dit, position réglée, ville par défaut")
print("   (rien)                :", H.ma_position(""))
print("   « autour de moi »     :", H.ma_position("moi")["nom"])
print("   « Lyon »              :", H.ma_position("Lyon"))
print("   « France » (un pays)  :", H.ma_position("France"))
j.CONFIG["ma_position"] = "48.84, 2.37"
print("   ma_position réglée    :", H.ma_position(""))
j.CONFIG["ma_position"] = {"lat": 48.85, "lon": 2.30, "nom": "Maison"}
print("   ma_position (dict)    :", H.ma_position(""))
j.CONFIG.pop("ma_position")
_v = j.CONFIG.pop("ville_par_defaut")
try:
    H.ma_position("")
except LookupError as e:
    print("   aucune position       :", e)
j.CONFIG["ville_par_defaut"] = _v

print("\n=== 3) requêtes Overpass : pas les rues qui portent le nom, un pays entier par son code")
print("  ", H._requete_overpass(None, "Neoness", {"lat": 48.8566, "lon": 2.3522, "zone": ""}, 10))
print("  ", H._requete_overpass(['["amenity"="pharmacy"]'], "", {"lat": 46.0, "lon": 2.0, "zone": "pays", "code_pays": "FR"}, 0))
print("   guillemets retirés :", H._regex_overpass('Neo"ness\\'))

print("\n=== 4) « trouve-moi les salles Neoness autour de moi » (Paris)")
DEMANDES.clear(); EVTS.clear()
r = H.chercher_lieux("les salles Neoness")
print("   rayon :", r["rayon_km"], "km | appels Overpass :", len(DEMANDES), "| source :", r["source"])
for l in r["lieux"]:
    print("  ", l)
print("   distances triées :", [l["distance_km"] for l in r["lieux"]] == sorted(l["distance_km"] for l in r["lieux"]))

print("\n=== 5) rien à 10 km autour de Lyon : le rayon s'élargit tout seul")
DEMANDES.clear()
r = H.chercher_lieux("Neoness", "Lyon")
print("   rayons essayés :", [d[2].split("around:")[1].split(",")[0] for d in DEMANDES], "| retenu :", r["rayon_km"], "km |",
      len(r["lieux"]), "lieux, le plus proche à", r["lieux"][0]["distance_km"], "km")

print("\n=== 6) dans tout un pays : distances depuis toi (Paris), pas depuis le milieu de la France")
DEMANDES.clear()
r = H.chercher_lieux("Neoness", "France")
print("   zone :", r["zone"], "| centre :", r["centre"]["nom"], "| depuis :", r["depuis"]["nom"], "| plus proche :",
      r["lieux"][0]["nom"], r["lieux"][0]["distance_km"], "km | requête par pays :", 'ISO3166-1"="FR"' in DEMANDES[0][2])

print("\n=== 7) Overpass en panne : Nominatim prend le relais")
ETAT["overpass"] = "panne"; DEMANDES.clear()
r = H.chercher_lieux("Neoness", rayon_km=5)
print("   source :", r["source"], "| appels :", [d[0] for d in DEMANDES], "| bornée :", DEMANDES[-1][2].get("bounded"),
      "|", r["lieux"][0]["nom"], "·", r["lieux"][0]["adresse"])
ETAT["overpass"] = "ok"

print("\n=== 8) outil de l'IA : texte pour la réponse + résultats envoyés au globe")
EVTS.clear()
outil = j.OUTILS_DISPONIBLES["chercher_lieux"]
print(outil(quoi="salles Neoness"))
print("   événement :", [(t, d["cmd"], len(d["lieux"]), d["centre"]["nom"]) for t, d in EVTS])
print("   repris à l'ouverture de la page :", (H.etat()["lieux"] or {}).get("requete"))
EVTS.clear()
print(outil(quoi="Neoness", autour="Atlantide"))
print("   rien envoyé au globe :", EVTS == [])
ancien = H._overpass
H._overpass = lambda q: []
print(outil(quoi="pharmacies"))
H._overpass = ancien
print(outil(quoi="   "))

print("\n=== 9) outil proposé au bon moment, en lecture seule")
import happy_registre as R
for q in ["trouve-moi où sont les salles Neoness en fonction de ma position", "les pharmacies les plus proches",
          "y a une boulangerie près de chez moi ?", "salles de sport autour de Lyon", "quelle heure est-il ?", "raconte une blague"]:
    noms = [t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": q}])]
    print(f"   {q[:60]!r:62} -> proposé :", "chercher_lieux" in noms)
print("   niveau :", R.OUTILS["chercher_lieux"][0])

print("\n=== 10) route de la page : /api/holo/lieux")
class FauxHandler:
    def _repondre(self, code, contenu, type_="", extra=None): self.r = (code, type_, len(contenu))
    def _json(self, d, code=200): self.r = (code, d)
h = FauxHandler(); H.http_get(h, "/api/holo/lieux", {"q": ["pharmacies"]})
print("   pharmacies :", h.r[0], [l["nom"] for l in h.r[1]["lieux"]])
H._overpass = lambda q: []
h = FauxHandler(); H.http_get(h, "/api/holo/lieux", {"q": ["Neoness"], "autour": ["Lyon"]})
print("   rien :", h.r)
H._overpass = ancien
h = FauxHandler(); H.http_get(h, "/api/holo/lieux", {"q": ["Neoness"], "autour": ["Atlantide"]})
print("   lieu inconnu :", h.r)

print("\n=== 11) ta position sans te la demander : localisation Windows, sinon d'après la connexion Internet")
j.CONFIG["localisation_auto"] = True
H._position.update(t=0, pos=None)
DEMANDES.clear()
pos = H.ma_position("")
print("   position :", pos, "| demandée :", [d[0] for d in DEMANDES])
DEMANDES.clear(); H.ma_position("")
print("   gardée 10 min (pas de nouvelle demande) :", DEMANDES == [])
H._position.update(t=0, pos=None); ETAT["ip"] = False
print("   rien d'automatique -> ville par défaut :", H.ma_position("")["nom"])
ETAT["ip"] = True; H._position.update(t=0, pos=None)
j.CONFIG["ma_position"] = "Lyon"
print("   ma_position réglée passe avant :", H.ma_position("")["nom"])
j.CONFIG.pop("ma_position")
j.CONFIG["localisation_auto"] = False; H._position.update(t=0, pos=None)
print("   localisation_auto coupée -> ville par défaut :", H.ma_position("")["nom"])
j.CONFIG["localisation_auto"] = True

print("\n=== 12) la phrase de Flo part directement sur le globe (sans demander la ville ni chercher sur le web)")
for q in ["trouve moi ou sont les salles du groupe neoness en fonction de ma position", "trouve-moi où sont les salles Neoness autour de moi",
          "où est la pharmacie la plus proche ?", "Happy, il y a une boulangerie près de chez moi ?", "montre-moi Lyon", "où sont mes clés"]:
    print(f"   {q[:62]!r:64} ->", H.demande_lieux(q))
EVTS.clear(); H._position.update(t=0, pos=None)
print("  ", H.traiter_reflexe("", "trouve moi ou sont les salles du groupe neoness en fonction de ma position"))
print("   globe :", [(d["cmd"], d["depuis"]["nom"], d["depuis"]["source"]) for t, d in EVTS if d.get("cmd") == "lieux"])
if _avant_evt is not None:
    j.evenement_interface = _avant_evt
