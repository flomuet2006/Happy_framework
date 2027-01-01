import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Recherche sur plusieurs sites : VRAI navigateur, VRAI cerveau local, sites SIMULÉS (aucun accès Internet).
# Le moteur bloque dès qu'on recharge ses résultats ; certains sites refusent HAPPY ou sont illisibles.
import sys, os, time, json, re
os.environ["HOME"] = os.path.abspath("home_src_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
os.environ["JARVIS_TEST"] = "1"      # jamais la vraie mémoire, même lancé sans tests/lancer.py
sys.path.insert(0, RACINE)
import happy as j
j.parler = lambda *a, **k: None
j._prononcer = lambda *a: None
j.notifier = lambda *a, **k: None
import happy_navigateur as NA
import ipaddress
NA._adresses_hote = lambda hote, port: (ipaddress.ip_address("93.184.215.14"),) if not hote.startswith(("127.", "localhost")) else (ipaddress.ip_address("127.0.0.1"),)   # sites simulés : aucune vraie demande DNS
import happy_cerveau_agent as C
C._chercher_par_api = lambda mission: None       # l'outil maison interroge de vrais sites : ici, seulement les moteurs simulés

if os.path.exists("/opt/pw-browsers/chromium"):
    os.environ["JARVIS_NAVIGATEUR_EXE"] = "/opt/pw-browsers/chromium"
j.CONFIG["navigateur_invisible"] = True


def page(titre, corps):
    return f"<!doctype html><meta charset=utf-8><title>{titre}</title><body><main><h1>{titre}</h1>{corps}</main></body>"


def article(qui):
    return page(f"Volcans d'Islande - {qui}",
                f"<p>Les volcans d'Islande sont suivis de près par les scientifiques, d'après {qui}, à cause de leur activité.</p>" * 6)


def resultats(classe, liens):
    return page("Résultats", "".join(f'<div class="result__title"><a class="{classe}" href="{u}">{t}</a></div>' for u, t in liens))


CAPTCHA = page("Vérification", "<p>Please verify you are a human. Captcha.</p>")
DEMANDES = []
LIENS_DDG = [("https://premier-site.fr/volcans-islande", "Volcans d'Islande : le premier site"),
             ("https://site-ferme.fr/volcans-islande", "Volcans d'Islande : site qui refuse"),
             ("https://site-vide.fr/volcans-islande", "Volcans d'Islande : page illisible"),
             ("https://site-mort.fr/volcans-islande", "Volcans d'Islande : adresse morte"),
             ("https://deuxieme-site.org/volcans-islande", "Volcans d'Islande : le deuxième site")]


def servir(route):
    url = route.request.url
    if route.request.resource_type != "document":
        return route.fulfill(status=204, body="")
    DEMANDES.append(url)
    statut, corps = 200, page("Rien", "")
    if "duckduckgo.com" in url:                      # bloque au 2e chargement
        corps = resultats("result__a", LIENS_DDG) if sum("duckduckgo.com" in u for u in DEMANDES) == 1 else CAPTCHA
    elif "bing.com" in url:
        corps = CAPTCHA
    elif "google.com" in url:
        statut, corps = 429, page("Sorry", "<p>unusual traffic</p>")
    elif "wikipedia.org" in url and "search=" in url:
        corps = page("Résultats de recherche", '<div class="mw-search-result-heading"><a href="/wiki/Volcans_d_Islande">Volcans d\'Islande</a></div>')
    elif "wikipedia.org" in url:
        corps = article("Wikipédia")
    elif "premier-site.fr" in url:
        corps = article("le premier site")
    elif "deuxieme-site.org" in url:
        corps = article("le deuxième site")
    elif "site-ferme.fr" in url:                     # 403 avec un texte qui « ressemble » à une bonne page
        statut, corps = 403, article("un site qui refuse")
    elif "site-vide.fr" in url:
        corps = page("Volcans d'Islande", "<p>...</p>")
    elif "site-mort.fr" in url:
        return route.abort("namenotresolved")
    route.fulfill(status=statut, content_type="text/html; charset=utf-8", body=corps)


_ouvrir = NA._ouvrir_navigateur


def _ouvrir_simule(p):
    ctx = _ouvrir(p)
    ctx.route("**/*", servir)
    return ctx


NA._ouvrir_navigateur = _ouvrir_simule
print("=== recherche sur plusieurs sites (sites simulés)")
j.OUTILS_DISPONIBLES["naviguer"](mission="Cherche sur trois sites différents des informations sur les volcans d'Islande")
for _ in range(900):
    if not NA._etat["actif"]:
        break
    time.sleep(0.1)
print("  journal :")
for ligne in NA._etat["journal"]:
    print("    " + re.sub(r"\((\d)/(\d)\)", r"(\1 sur \2)", ligne))
print("  rapport :")
print("\n".join("    " + l for l in NA._etat["resultat"].splitlines() if l.strip()))
e = C.etat()
print("  sources retenues :", [p["url"] for p in e["preuves"]])
print("  chargements de DuckDuckGo :", sum("duckduckgo.com" in u for u in DEMANDES))
dossier = C._dossier()


def lire(nom):
    try:
        with open(os.path.join(dossier, nom), encoding="utf-8") as f:
            return [json.loads(l) for l in f]
    except OSError:
        return []


appris = lire("experiences.jsonl")
print("  exemples appris :", [x["hote"] for x in appris])
print("  échecs mémorisés :", [(x["type"], x.get("moteur") or x.get("action"), x["cause"]) for x in lire("retours.jsonl") if not x["ok"]])
print("  modèle appris déclaré prêt :", e["modele"]["pret"])
