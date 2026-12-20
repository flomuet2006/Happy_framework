"""
H.A.P.P.Y. -- OUTIL DE RECHERCHE MAISON (sans clé, sans Tavily ni Brave)
HAPPY interroge lui-même la recherche publique de sites qui l'autorisent aux programmes (API MediaWiki),
tous en même temps, puis mélange leurs résultats. Pas de page de moteur, donc pas de CAPTCHA à ce stade.
Limite : encyclopédies et cours seulement (ni actualité, ni boutiques).
Pour ajouter un site qui tourne avec MediaWiki : une ligne dans SITES.
"""
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SITES = (  # nom, adresse de l'API, début de l'adresse d'un article
    ("Wikipédia", "https://fr.wikipedia.org/w/api.php", "https://fr.wikipedia.org/wiki/"),
    ("Vikidia", "https://fr.vikidia.org/w/api.php", "https://fr.vikidia.org/wiki/"),
    ("Wikiversité", "https://fr.wikiversity.org/w/api.php", "https://fr.wikiversity.org/wiki/"),
    ("Wikilivres", "https://fr.wikibooks.org/w/api.php", "https://fr.wikibooks.org/wiki/"),
)
DELAI = 8
dernier_bilan = {}        # site -> nombre de résultats (None : pas de réponse)


def _telecharger(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "HAPPY/8 (assistant personnel)",
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=DELAI) as rep:
        return json.loads(rep.read(1_000_000).decode("utf-8", "replace"))


def _interroger(site: tuple, requete: str, nombre: int):
    """Liste de {titre, url}, ou None si le site n'a pas répondu."""
    _, api, base = site
    params = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": requete[:250],
                                     "srlimit": nombre, "srnamespace": 0, "format": "json"})
    try:
        pages = _telecharger(api + "?" + params)["query"]["search"]
        return [{"titre": p["title"], "url": base + urllib.parse.quote(p["title"].replace(" ", "_"))}
                for p in pages]
    except Exception:
        return None


def chercher(requete: str, nombre: int = 3) -> list:
    """Le 1er résultat de chaque site, puis les 2e, etc. Lève RuntimeError si aucun site ne répond."""
    with ThreadPoolExecutor(len(SITES)) as pool:
        listes = list(pool.map(lambda s: _interroger(s, requete, nombre), SITES))
    if all(x is None for x in listes):
        raise RuntimeError("Aucun site n'a répondu (site inaccessible).")
    dernier_bilan.clear()
    dernier_bilan.update({s[0]: None if x is None else len(x) for s, x in zip(SITES, listes)})
    return [x[i] for i in range(nombre) for x in listes if x and i < len(x)]
