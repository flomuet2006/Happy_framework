import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Audit n° 2, points 24 à 27 : des phrases simples sans Internet, les souvenirs sans leurs codes, des conseils utilisables, un second service météo.
import datetime, json, re
from audit2 import preparer, verifie, fin
preparer("affichage", RACINE)
import requests
import happy as j
import happy_diagnostic, happy_hologramme, happy_images, happy_memoire, happy_outils, happy_point
j.time.sleep = lambda s: None
j.parler = lambda t, *a, **k: None

TECHNIQUE = re.compile(r"HTTP|Max retries|urllib3|Connection|getaddrinfo|Errno|Error|Exception|object at|timed out|column|Expecting|pool", re.I)
PANNE = "HTTPSConnectionPool(host='exemple.fr', port=443): Max retries exceeded with url: / (Caused by NameResolutionError(\"<urllib3 object at 0x1>: getaddrinfo failed\"))"
vrai_get, vrai_post = requests.get, requests.post
journal = []


class Rep:
    def __init__(self, corps, statut=200):
        self.status_code, self.text, self.headers = statut, corps if isinstance(corps, str) else json.dumps(corps), {}
        self.content, self.ok = self.text.encode(), statut < 400

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Server Error: Bad Gateway for url: https://exemple.fr", response=self)


def sans_reseau(erreur):
    def tomber(*a, **k):
        raise erreur
    requests.get = requests.post = requests.request = requests.Session.request = tomber


print("=== n° 24) sans Internet : une phrase simple, et le détail dans le journal")
j.logger.addHandler(type("H", (__import__("logging").Handler,), {"emit": lambda s, r: journal.append(r.getMessage() + (str(r.exc_info[1]) if r.exc_info else ""))})())
for erreur, mot in ((requests.ConnectionError(PANNE), "Internet"), (requests.ReadTimeout("HTTPSConnectionPool: Read timed out. (read timeout=8)"), "trop de temps")):
    sans_reseau(erreur)
    for nom, f in (("actualités", lambda: happy_outils.lire_actualites(3)), ("lieux", lambda: happy_hologramme.montrer_lieux("boulangerie", "Rennes")),
                   ("image", lambda: happy_images.generer("un logo rond bleu")["message"])):
        journal.clear(); r = f()
        verifie(f"{nom} : {type(erreur).__name__}", mot in r and not TECHNIQUE.search(r), r)
        verifie(f"{nom} : le détail est dans le journal", any("HTTPSConnectionPool" in x for x in journal), journal)
requests.get = lambda *a, **k: Rep("<html>", 502)
r = happy_outils.lire_actualites(3); verifie("un site en panne (502)", not TECHNIQUE.search(r), r)
requests.get = lambda *a, **k: Rep("<html><p>pas un flux")
r = happy_outils.lire_actualites(3); verifie("une réponse illisible", not TECHNIQUE.search(r), r)
import happy_pannes
verifie("une phrase de HAPPY reste telle quelle", happy_pannes.raison(ValueError("ce lien ne renvoie pas un calendrier iCal")) == "ce lien ne renvoie pas un calendrier iCal")
r = happy_pannes.raison(KeyError("lat")); verifie("un bug interne ne montre pas son nom technique", r != "'lat'" and "journal" in r, r)

print("=== n° 25) « que sais-tu sur moi ? »")
happy_memoire.retenir("Je préfère le thé vert"); happy_memoire.retenir("Mon chat s'appelle Moka")
r = happy_memoire.traiter_reflexe("que sais-tu sur moi", "Que sais-tu sur moi ?")
verifie("les souvenirs, sans code", "thé vert" in r and "Moka" in r and not re.search(r"\bID\b|source|\[|utilisateur|confiance", r), r)
verifie("l'IA garde les numéros, il lui en faut pour corriger", "ID " in happy_memoire.lister_souvenirs())

print("=== n° 26) le Diagnostic ne donne plus de commande à taper")
for v, moteur in ((False, None), (True, object())):
    j.VOIX_DISPONIBLE, j.moteur_voix, j._piper_utilisable = v, moteur, lambda: False
    conseils = [c["detail"] + " " + c["aide"] for c in happy_diagnostic.controles(j, reseau=False)]
    verifie("aucun « pip install » ni nom de bibliothèque", not any(re.search(r"pip |pyttsx3|pyaudio|piper-tts|pystray", c, re.I) for c in conseils), conseils)

print("=== n° 27) un second service météo")
j.CONFIG["ville_par_defaut"] = "Rennes"
AUJ = datetime.date.today(); JOURS = [(AUJ + datetime.timedelta(days=i)).isoformat() for i in range(3)]
appels = []


def reseau(url, params=None, **k):
    appels.append(url)
    if "wttr" in url:
        if panne == "coupé": raise requests.ConnectionError(PANNE)
        return Rep(*panne)
    if "geocoding" in url:
        return Rep({"results": [{"name": "Rennes", "latitude": 48.11, "longitude": -1.67}]} if "Rennes" in str(params) else {})
    return Rep({"current": {"temperature_2m": 12.4, "relative_humidity_2m": 71, "weather_code": 61, "wind_speed_10m": 18.2},
                "hourly": {"time": [f"{d}T{h:02d}:00" for d in JOURS for h in range(24)], "precipitation_probability": [80] * 24 + [10] * 24 + [None] * 24,
                           "weather_code": [61] * 24 + [0] * 24 + [95] * 24, "wind_speed_10m": [18.0] * 72},
                "daily": {"time": JOURS, "temperature_2m_min": [7.6, 5.2, 3.0], "temperature_2m_max": [14.5, 16.1, 9.0]}})


def vider():
    j._CACHE_METEO.clear(); j._CACHE_PREVISIONS.clear(); appels.clear()


requests.get = reseau
for panne in ("coupé", ("panne", 503), ("Sorry, we are running out of queries to the weather service at the moment. " * 5, 200)):
    vider(); nom = panne if isinstance(panne, str) else f"{panne[1]} {panne[0][:5]}"
    r = j.meteo_texte(); verifie(f"wttr {nom} : la météo vient de l'autre service", r and "12" in r and "Rennes" in r and "pluie" in r.lower(), r)
    vider(); r = j.meteo_texte(format_wttr="%C|%t|%h|%w"); verifie(f"wttr {nom} : le format de l'écran vocal", str(r).split("|")[1:] == ["12°C", "71%", "18km/h"], r)
    vider(); r = j.prevision_meteo("Rennes", "demain"); verifie(f"wttr {nom} : demain", "de 5 à 16 °C" in r and "risque de pluie 10 %" in r and "ciel dégagé" in r, r)
vider(); r = happy_point._meteo(datetime.datetime.now()); verifie("le point du matin", r and r["chiffre"] == "12" and r["forme"] == {"lat": 48.11, "lon": -1.67} and "parapluie" in r["dit"], r)
vider(); r = happy_outils._meteo_texte(); verifie("le briefing", "12" in r, r)
vider(); r = j.prevision_meteo("Xyzville", "demain"); verifie("une ville inconnue", "ne répond pas" in r or "Pas de prévision" in r, r)
panne = ("Rennes: ⛅️  +9°C", 200); vider(); r = j.meteo_texte(); verifie("le premier service répond : le second n'est pas appelé", "+9" in r and len(appels) == 1, (r, appels))
fin()
