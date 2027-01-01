import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Comparatif de PC gamer : VRAI navigateur, VRAI cerveau local, boutiques SIMULÉES (aucun accès Internet).
# Puis le filtre de sujet : une page sur les volcans qui cite l'Islande en passant est écartée.
import sys, os, time, json, re
os.environ["HOME"] = os.path.abspath("home_cmp_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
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


def page(titre, corps, tete=""):
    return f"<!doctype html><meta charset=utf-8><title>{titre}</title>{tete}<body><main><h1>{titre}</h1>{corps}</main></body>"


def fiche(nom, prix, ref, description, etat="NewCondition"):
    ld = {"@context": "https://schema.org", "@type": "Product", "name": nom, "mpn": ref, "description": description,
          "offers": {"@type": "Offer", "price": prix, "priceCurrency": "EUR", "itemCondition": "https://schema.org/" + etat}}
    return page(nom, f"<p>{description}</p><p>{prix} €</p><button>Ajouter au panier</button>" + "<p>Garantie deux ans.</p>" * 30,
                f'<script type="application/ld+json">{json.dumps(ld)}</script>')


FICHES = {
    "/pc/alpha": fiche("PC Gamer Alpha", 1199.90, "ALP-4060", "AMD Ryzen 5 7600, GeForce RTX 4060, 16 Go DDR5, SSD 1 To"),
    "/pc/beta": fiche("PC Gamer Beta", 1449, "BET-4070", "Intel Core i5-14400F, RTX 4070 SUPER, 32 Go DDR5, 1 To SSD"),
    "/pc/cher": fiche("PC Gamer Titan", 2999, "TIT-4090", "Ryzen 9 7950X, RTX 4090, 64 Go DDR5, SSD 2 To"),
    "/pc/ancien": fiche("PC Gamer Ancien", 700, "ANC-1", "Ryzen 5 3600, RTX 2060, 16 Go DDR4, SSD 500 Go", "UsedCondition"),
    "/pc/gamma": fiche("PC Gamer Gamma", 999, "GAM-7600", "Ryzen 5 5600, Radeon RX 7600, 16 Go DDR4, SSD 500 Go"),
}


def liste(liens):
    return "".join(f'<div><a href="{u}">{t}</a><p>{p} €</p></div>' for u, t, p in liens)


def resultats(liens):
    return page("Résultats", "".join(f'<div class="result__title"><a class="result__a" href="{u}">{t}</a></div>' for u, t in liens))


MODE = {"resultats": []}
CLICS = []


def servir(route):
    url = route.request.url
    if route.request.resource_type != "document":
        return route.fulfill(status=204, body="")
    statut, corps = 200, page("Rien", "")
    chemin = re.sub(r"^https?://[^/]+", "", url).split("?")[0]
    if "duckduckgo.com" in url:
        corps = resultats(MODE["resultats"])
    elif any(x in url for x in ("bing.com", "google.com", "wikipedia.org")):
        corps = page("Vérification", "<p>Please verify you are a human. Captcha.</p>")
    elif "boutique-bloquee.fr" in url:
        statut, corps = 403, page("Refusé", "<p>Interdit.</p>")
    elif chemin == "/pc-gamer":
        corps = page("Tous nos PC Gamer", liste([("/panier", "Voir mon panier gamer", 10), ("/pc/cher", "PC Gamer Titan RTX 4090", 2999),
                                                  ("/pc/alpha", "PC Gamer Alpha RTX 4060", "1199,90"), ("/pc/ancien", "PC Gamer Ancien RTX 2060", 700),
                                                  ("/pc/beta", "PC Gamer Beta RTX 4070", 1449)]) + "<p>Notre sélection.</p>" * 30)
    elif chemin in FICHES:
        corps = FICHES[chemin]
    elif "island-passant" in url:
        corps = page("Volcans actifs du monde", "<p>Les volcans actifs sont nombreux sur Terre et surveillés par des instituts.</p>" * 8
                     + "<p>Pays cités dans cette liste : Italie, Japon, Islande.</p>")
    elif "island-complet" in url:
        corps = page("Géologie du nord", "<p>Les volcans d'Islande entrent régulièrement en éruption à cause de la dorsale océanique.</p>" * 8)
    route.fulfill(status=statut, content_type="text/html; charset=utf-8", body=corps)


_ouvrir = NA._ouvrir_navigateur


def _ouvrir_simule(p):
    ctx = _ouvrir(p)
    ctx.route("**/*", servir)
    return ctx


NA._ouvrir_navigateur = _ouvrir_simule


def lancer(mission, resultats_moteur):
    MODE["resultats"] = resultats_moteur
    j.OUTILS_DISPONIBLES["naviguer"](mission=mission)
    for _ in range(900):
        if not NA._etat["actif"]:
            break
        time.sleep(0.1)
    print("  journal :")
    for ligne in NA._etat["journal"]:
        print("    " + re.sub(r"\((\d)/(\d)\)", r"(\1 sur \2)", ligne))
    print("  rapport :")
    print("\n".join("    " + l for l in NA._etat["resultat"].splitlines() if l.strip()))


print("=== comparatif de PC gamer (boutiques simulées)")
lancer("Compare-moi des PC gamers à moins de 1500 euros avec les prix et les références",
       [("https://boutique-bloquee.fr/pc", "Achat PC Gamer pas cher"),
        ("https://boutique-une.fr/pc-gamer", "Acheter un PC Gamer au meilleur prix"),
        ("https://boutique-deux.fr/pc/gamma", "PC Gamer Gamma")])
print("=== sujet complet exigé")
lancer("Cherche une source sur les volcans d'Islande",
       [("https://island-passant.org/volcans", "Volcans d'Islande et du monde"), ("https://island-complet.org/volcans", "Volcans d'Islande : géologie")])
