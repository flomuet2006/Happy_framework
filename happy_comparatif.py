"""
H.A.P.P.Y. -- COMPARATIF DE PRODUITS POUR L'AGENT WEB LOCAL
============================================================
« Compare-moi des PC gamer avec les prix et les références » : ce module dit à l'agent
quelles pages sont de vraies fiches produit, et construit le tableau final.

Aucun appel réseau ni IA. Un prix n'est retenu que s'il est déclaré dans les données
produit de la fiche ouverte (même règle que les missions : happy_rapports). Une donnée
absente reste « non lue » : rien n'est deviné.
"""
from __future__ import annotations

import datetime
import json
import re
import types
import unicodedata
from urllib.parse import quote_plus, urlsplit

import happy_rapports as rapports
import happy_recherche as recherche

NON_LU = "non lu"
MAX_PAR_BOUTIQUE = 2
_GPU = re.compile(r"\b(?:(?:geforce\s*)?(?:rtx|gtx)\s*\d{4}(?:\s*(?:ti|super)\b)*|(?:radeon\s*)?rx\s*\d{4}(?:\s*(?:xtx|xt|gre)\b)?|arc\s*[ab]\d{3})", re.I)
_CPU = re.compile(r"\b(?:(?:amd\s*)?ryzen\s*(?:ai\s*)?[3579]\s*(?:pro\s*)?\d{3,4}[a-z0-9]{0,4}|(?:intel\s*)?core\s*ultra\s*[3579][\s-]*\d{3}[a-z]{0,2}|(?:intel\s*)?(?:core\s*)?i[3579][\s-]*\d{4,5}[a-z]{0,2})", re.I)
_RAM = re.compile(r"\b(\d{1,3})\s*(?:go|gb)\s*(?:de\s*)?(?:ddr[345]|ram\b|m[ée]moire)", re.I)
_SSD = re.compile(r"\b(?:ssd\s*(?:nvme\s*)?(?:de\s*)?(\d+(?:[.,]\d)?)\s*(to|tb|go|gb)|(\d+(?:[.,]\d)?)\s*(to|tb|go|gb)\s*(?:de\s*)?(?:ssd|nvme))", re.I)
_PC = re.compile(r"\b(?:pc|ordinateur|ordi|tour|unit[ée] centrale|config(?:uration)?|desktop)\b", re.I)
_PORTABLE = re.compile(r"\b(?:portable|laptop|notebook)\b", re.I)
# Mots de la demande qui ne décrivent pas le produit voulu.
_CONSIGNES = set("""compare comparer comparez comparaison comparatif moi me nous des de du d la le les un une avec et ou
prix tarif tarifs reference references ref refs trouve trouver cherche chercher recherche donne donner fais faire
rapport liens lien direct directs fiche fiches produit produits offre offres vendu vendus vendue vendues vente france
moins cher pas plus budget euros euro maximum max environ sous jusqu releve releves indique sur en pour a au aux
acheter achat meilleur meilleurs meilleure meilleures quel quels quelle quelles sont est je veux voudrais peux tu
leurs leur les-prix differents differentes sites site boutiques boutique modeles modele deux trois quatre cinq six""".split())


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def est_comparatif(mission: str) -> bool:
    """Une demande qui parle d'acheter ou de comparer des produits avec leur prix."""
    m = _norm(mission)
    argent = re.search(r"\bprix\b(?! nobel)|\btarifs?\b|moins cher|\bbudget\b|€|\beuros?\b|\bacheter\b", m)
    action = re.search(r"compar|trouv|cherch|recherch|meilleur|quel|propos|recommand|conseil|achet|releve|donne", m)
    return bool(argent and action and not re.search(r"https?://", mission))


def objet(mission: str) -> list:
    """Les mots qui décrivent le produit : « pc gamer », « ecran 27 pouces »..."""
    m = _norm(mission)
    m = re.sub(r"(?:moins de|budget(?: de)?|maximum|max|jusqu a|jusqu'a|sous|environ)?\s*\d[\d ]{1,6}\s*(?:€|euros?)", " ", m)
    m = re.sub(r"budget\D{0,10}\d[\d ]{1,6}", " ", m)
    mots = [x for x in re.findall(r"[a-z0-9]+", m) if x not in _CONSIGNES and (len(x) > 1 or x.isdigit())
            and not re.fullmatch(r"[1-6]", x)]
    return list(dict.fromkeys("gamer" if x in ("gamers", "gaming") else x for x in mots))[:8]


def requete(mission: str, variante: int) -> str:
    plafond = rapports.budget(mission)
    q = " ".join(objet(mission) or ["produit"]) + (f" {int(plafond)} euros" if plafond else "") + " prix"
    q = quote_plus(q)
    if variante == 0:
        return "https://html.duckduckgo.com/html/?q=" + q
    if variante == 1:
        return "https://www.bing.com/search?q=" + q
    return "https://www.google.com/search?hl=fr&gl=fr&q=" + q


def _donnees_produit(obs: dict):
    return types.SimpleNamespace(json_ld=[str(x) for x in obs.get("ld") or []], meta=dict(obs.get("meta") or {}))


def _premier(motif, zone: str, page: str) -> str:
    """Valeur lue dans le nom/la description ; sinon dans la page, seulement si elle y est unique."""
    def propre(m):
        return re.sub(r"\s+", " ", m.group(0)).strip()
    m = motif.search(zone)
    if m:
        return propre(m)
    trouves = {re.sub(r"[^a-z0-9]", "", _norm(x.group(0))): propre(x) for x in motif.finditer(page)}
    return next(iter(trouves.values())) if len(trouves) == 1 else ""


def _taille(motif, zone: str, page: str) -> str:
    def valeur(m):
        g = [x for x in m.groups() if x]
        return f"{g[0]} {'To' if g[-1].lower() in ('to', 'tb') else 'Go'}" if len(g) > 1 else f"{g[0]} Go"
    m = motif.search(zone)
    if m:
        return valeur(m)
    trouves = {valeur(x) for x in motif.finditer(page)}
    return trouves.pop() if len(trouves) == 1 else ""


def verifier(mission: str, url: str, titre: str, obs: dict):
    """Renvoie (acceptée, raison, fiche). Seule une vraie fiche produit avec un prix passe."""
    page = str(obs.get("texte") or "")
    p = _donnees_produit(obs)
    prix = recherche._prix_structure(p, str(obs.get("h1") or titre))
    if not prix:
        return False, "pas une fiche produit avec un prix déclaré", None
    montant, etat, nom = prix
    produits = []
    for bloc in p.json_ld:
        try:
            produits.extend(recherche._produits(json.loads(bloc.strip(), strict=False)))
        except ValueError:
            continue
    produit = produits[0] if produits else {}
    nom = re.sub(r"\s+", " ", str(nom or titre)).strip()[:140]
    zone = " ".join([nom, str(obs.get("h1") or ""), str(produit.get("description") or ""), titre])
    entier = _norm(zone)
    demande = _norm(mission)
    plafond = rapports.budget(mission)
    if etat == "occasion" or re.search(r"reconditionn|d'occasion|seconde main", _norm(nom)):
        return False, "occasion ou reconditionné", None
    if plafond and montant > plafond:
        return False, f"hors budget ({rapports.euros(montant)})", None
    mots = objet(mission)
    fiche = {"nom": nom, "prix": montant, "boutique": (urlsplit(url).hostname or "").removeprefix("www."),
             "reference": str(produit.get("mpn") or produit.get("sku") or produit.get("gtin13") or produit.get("gtin") or "")[:60],
             "processeur": _premier(_CPU, zone, page), "carte": _premier(_GPU, zone, page),
             "ram": _taille(_RAM, zone, page), "stockage": _taille(_SSD, zone, page)}
    if "pc" in mots or "ordinateur" in mots:
        if not _PC.search(nom + " " + titre):
            return False, "ce n'est pas un PC", None
        if _PORTABLE.search(nom) and re.search(r"\b(fixe|tour|bureau)\b", demande):
            return False, "PC portable, tu as demandé un PC fixe", None
        if not _PORTABLE.search(nom) and re.search(r"\bportable\b", demande):
            return False, "PC fixe, tu as demandé un portable", None
        if "gamer" in mots and not (fiche["processeur"] and fiche["carte"]):
            return False, "processeur ou carte graphique non lus sur la fiche", None
    else:
        requis = [x for x in mots if len(x) > 2 and not x.isdigit()]
        if requis and not any(x.rstrip("s") in entier for x in requis):
            return False, "ce n'est pas le produit demandé", None
    return True, "fiche produit vérifiée", fiche


def fiches_du_catalogue(mission: str, url: str, obs: dict, limite: int = 4) -> list:
    """Sur une page qui liste des produits : les liens vers les fiches de la même boutique."""
    hote = (urlsplit(url).hostname or "").removeprefix("www.")
    mots = [x for x in objet(mission) if len(x) > 2]
    plafond = rapports.budget(mission)
    notes, vus = [], {url.split("#")[0].split("?")[0]}
    for ordre, lien in enumerate(obs.get("produits") or []):
        href, texte = str(lien.get("href") or ""), str(lien.get("texte") or "")
        cle = href.split("#")[0].split("?")[0]
        if (urlsplit(href).hostname or "").removeprefix("www.") != hote or cle in vus:
            continue
        if re.search(r"panier|compte|login|connexion|avis|comparateur|livraison|occasion|reconditionn", _norm(href + " " + texte)):
            continue
        bloc = _norm(texte + " " + str(lien.get("bloc") or ""))
        score = sum(x in bloc for x in mots) + 3 * bool(_GPU.search(bloc)) + 2 * bool(_CPU.search(bloc))
        if not score:
            continue
        lus = rapports.montants(str(lien.get("bloc") or ""))
        if plafond and lus and min(lus) > plafond:
            continue
        vus.add(cle)
        notes.append((-score, ordre, href))
    return [h for _, _, h in sorted(notes)[:limite]]


def rapport(mission: str, fiches: list, cible: int) -> str:
    """fiches : [{nom, prix, boutique, reference, processeur, carte, ram, stockage, url}]"""
    date = datetime.date.today().strftime("%d/%m/%Y")
    plafond = rapports.budget(mission)
    if not fiches:
        return ("Comparatif impossible : je n'ai ouvert aucune fiche produit avec un prix vérifiable.\n\n"
                f"Aucun prix ni modèle n'est proposé. Recherche effectuée le {date}.")

    def case(x):
        return " ".join(str(x or NON_LU).split()).replace("|", "/").replace("[", "(").replace("]", ")")
    fiches = sorted(fiches, key=lambda f: f["prix"])
    pc = any(f["carte"] or f["processeur"] for f in fiches)
    lignes = [f"Comparatif — fiches ouvertes le {date}", "", f"Mission : {mission}", "",
              f"Offres vérifiées : {len(fiches)} sur {cible} visées" + (f", budget {rapports.euros(plafond)}." if plafond else "."), ""]
    if pc:
        lignes += ["| N° | Modèle | Prix | Processeur | Carte graphique | RAM | SSD | Référence | Boutique |",
                   "|---|---|---:|---|---|---|---|---|---|"]
        for i, f in enumerate(fiches, 1):
            lignes.append(f"| {i} | {case(f['nom'])} | {rapports.euros(f['prix'])} | {case(f['processeur'])} | "
                          f"{case(f['carte'])} | {case(f['ram'])} | {case(f['stockage'])} | {case(f['reference'])} | {case(f['boutique'])} |")
    else:
        lignes += ["| N° | Modèle | Prix | Référence | Boutique |", "|---|---|---:|---|---|"]
        for i, f in enumerate(fiches, 1):
            lignes.append(f"| {i} | {case(f['nom'])} | {rapports.euros(f['prix'])} | {case(f['reference'])} | {case(f['boutique'])} |")
    lignes += ["", "## Liens directs"]
    lignes += [f"- N° {i} : {f['url']}" for i, f in enumerate(fiches, 1)]
    if len(fiches) > 1:
        ecart = fiches[-1]["prix"] - fiches[0]["prix"]
        lignes += ["", f"La moins chère est la n° 1 ({rapports.euros(fiches[0]['prix'])}), "
                       f"{rapports.euros(ecart)} de moins que la plus chère. Le prix seul ne dit pas laquelle est la meilleure."]
    if len(fiches) < cible:
        lignes += ["", "## Limite", f"Seulement {len(fiches)} offre(s) sur {cible} ont pu être vérifiées."]
    lignes += ["", "Prix lus dans les données produit de chaque fiche au moment de la visite, hors frais de livraison. "
                   "Vérifie sur la page avant d'acheter."]
    return "\n".join(lignes)
