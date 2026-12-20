"""
H.A.P.P.Y. -- RAPPORTS DE MISSION ADAPTATIFS
=============================================
Trois familles de missions :
    « pc »      : acheter ou comparer des PC gamer -> modèle détaillé, construit par le code ;
    « achat »   : autre achat ou prix             -> structure choisie par l'IA, prix contrôlés ;
    « general » : tout le reste                   -> structure choisie par l'IA.

Un prix n'est retenu que s'il vient d'une page réellement ouverte par la mission :
    « vérifié »      : prix déclaré dans les données produit de la page ;
    « à confirmer »  : montant lu dans le texte de la page (peut être un prix barré,
                       une mensualité, un accessoire...) ;
    « prix non vérifié » sinon. Un extrait de moteur de recherche ne compte jamais.

Aucun appel réseau ni IA ici : tout est testable hors ligne.
"""
import json
import re
import time
import unicodedata
import urllib.parse

ABSENT = "prix non vérifié"

# ------------------------------------------------------------------ comprendre la demande
_PC_GAMER = re.compile(
    r"\b(?:pc|ordinateur|ordi|tour|unit[ée]\s+centrale|config(?:uration)?|desktop|tower)"
    r"[\s\w/-]{0,40}\b(?:gam(?:er|ing)|de jeux?|pour jouer)\b"
    r"|\b(?:gam(?:er|ing))\b[\s\w/-]{0,30}\b(?:pc|ordinateur|ordi|tour|desktop|tower)\b"
    r"|\btours?\b.{0,120}\b(?:fiche|prix|budget|€|euros?)\b", re.I)
_INTENTION_PC = re.compile(
    r"compar|ach[eè]t|\bbuy\b|\bpurchase\b|budget|€|\beuros?\b|\bprix\b|\bprice\b|"
    r"meilleur|\bbest\b|quel|trouv|cherch|recommand|conseil|choisi|propos|monte", re.I)
_LOGICIEL_POUR_PC = re.compile(
    r"\b(?:logiciel|application|programme)\b.{0,50}\b(?:pour|sur)\b.{0,20}"
    r"\b(?:mon|un|le|ce)?\s*(?:pc|ordinateur|ordi)\b.{0,20}"
    r"\b(?:gam(?:er|ing)|de jeux?|pour jouer)\b", re.I)
_PC_PORTABLE = re.compile(r"\b(?:portable|portables|laptop|notebook)\b", re.I)
_ACHAT = re.compile(
    r"ach[eè]t|\bbuy\b|\bpurchase\b|\bprix\b|\bprice\b|tarif|budget|co[uû]t|\bcost\b|€|"
    r"\beuros?\b|abonnement|devis|moins cher", re.I)

CATEGORIES = (
    ("processeur", "Processeur"), ("carte_graphique", "Carte graphique"), ("memoire", "Mémoire"),
    ("stockage", "Stockage"), ("carte_mere", "Carte mère"), ("alimentation", "Alimentation"),
    ("boitier", "Boîtier"), ("refroidissement", "Refroidissement"),
)
BOUTIQUES_RECONNUES = (
    "ldlc.com", "materiel.net", "topachat.com", "cybertek.fr", "grosbill.com", "fnac.com", "darty.com",
    "boulanger.com", "amazon.fr", "cdiscount.com", "rueducommerce.fr", "pccomponentes.fr", "alternate.fr",
    "infomaxparis.com", "1foteam.com", "config-gamer.fr", "dell.com", "hp.com", "lenovo.com",
)


def type_mission(objectif: str) -> str:
    o = objectif or ""
    # Les accessoires exclus (« tour seule, sans écran ni clavier ») ne doivent pas
    # faire basculer une demande de PC vers le rapport d'achat générique.
    if (_PC_GAMER.search(o) and _INTENTION_PC.search(o)
            and not _LOGICIEL_POUR_PC.search(o) and not _PC_PORTABLE.search(o)):
        return "pc"
    return "achat" if _ACHAT.search(o) else "general"


def verification_pc_seule(objectif: str) -> bool:
    """La demande veut seulement confirmer des offres puis s'arrêter si le compte est insuffisant."""
    return bool(re.search(r"\b(?:si|if)\b.{0,140}\b(?:arr[eê]te|stop)\b", str(objectif or ""), re.I))


# ------------------------------------------------------------------ montants
_MONTANT = re.compile(
    r"(?<![\w.,])(?P<e>\d{1,3}(?:[ .\u00a0\u202f]\d{3})+|\d+)"
    r"(?:(?P<d>[,.]\d{1,2})?[ \u00a0\u202f]?(?:€(?P<c>\d{2})?(?!\d)|EUR\b|euros?\b))", re.I)


def _valeur(m) -> float:
    entier = re.sub(r"\D", "", m.group("e"))
    decimales = (m.group("d") or "")[1:] or (m.group("c") or "")
    return round(float(entier + ("." + decimales if decimales else "")), 2)


def montants(texte: str) -> set:
    return {_valeur(m) for m in _MONTANT.finditer(str(texte or ""))}


def euros(v: float) -> str:
    texte = f"{v:,.2f}".replace(",", " ").replace(".", ",")
    return (texte[:-3] if texte.endswith(",00") else texte) + " €"


def budget(objectif: str):
    """Plafond demandé : le plus grand montant cité dans l'objectif, sinon « budget de 1500 »."""
    trouves = montants(objectif)
    if trouves:
        return max(trouves)
    m = re.search(r"budget\D{0,15}?(\d[\d \u00a0\u202f]{2,6})", objectif or "", re.I)
    return float(re.sub(r"\D", "", m.group(1))) if m else None


def _nombre(x):
    """Nombre positif ou nul venant d'un JSON de l'IA (nombre ou texte), sinon None."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return round(float(x), 2) if x >= 0 else None
    t = re.sub(r"[^\d,.]", "", str(x)).replace(",", ".")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


# ------------------------------------------------------------------ preuves (pages ouvertes)
def _cle_url(url) -> str:
    return str(url or "").split("#")[0].rstrip("/")


class Releve:
    """Ce que les pages réellement ouvertes par une mission ont affiché."""

    def __init__(self):
        self.pages = {}

    def ajouter(self, url: str, contenu: str):
        contenu = str(contenu or "")
        if not str(url).startswith(("http://", "https://")) or not contenu.startswith("Contenu de "):
            return                                   # erreur 403, page illisible... : aucune preuve
        entete = contenu.split("\n--- texte ---\n")[0] if "\n--- texte ---\n" in contenu else ""
        structure = None
        m = re.search(r"^PRIX_STRUCTURE \| ([\d.]+) \| (\w+) \| (.*)$", entete, re.M)
        if m:
            structure = {"prix": round(float(m.group(1)), 2), "etat": m.group(2), "nom": m.group(3).strip()}
        self.pages[_cle_url(url)] = {"url": url, "structure": structure, "texte": contenu,
                                     "montants": montants(contenu)}

    def page(self, url):
        return self.pages.get(_cle_url(url))

    def prix(self, url, propose=None):
        """(valeur ou None, niveau) pour une fiche produit."""
        p = self.page(url)
        if p and p["structure"]:
            return p["structure"]["prix"], "vérifié"       # la page fait foi, pas la recopie de l'IA
        v = _nombre(propose)
        if p and v and any(abs(v - x) < 0.01 for x in p["montants"]):
            return v, "à confirmer"
        return None, ""

    def tous_les_montants(self) -> set:
        s = set()
        for p in self.pages.values():
            s |= p["montants"]
            if p["structure"]:
                s.add(p["structure"]["prix"])
        return s

    def resume(self, limite: int = 6000) -> str:
        """Liste compacte donnée à l'IA au moment de rédiger (survit à la coupe des résultats)."""
        lignes = []
        for p in self.pages.values():
            s = p["structure"]
            if s:
                lignes.append(f"- {p['url']} | {s['nom'][:90]} | {s['prix']} EUR (données produit) | {s['etat']}")
            else:
                vus = ", ".join(str(x) for x in sorted(p["montants"])[:6]) or "aucun"
                titre = p["texte"].split("\n")[0][20:110]
                lignes.append(f"- {p['url']} | {titre} | montants lus : {vus}")
        return "\n".join(lignes)[:limite] or "Aucune page n'a pu être ouverte."


# ------------------------------------------------------------------ consignes données à l'IA
def consignes(objectif: str) -> str:
    t = type_mission(objectif)
    if t == "pc":
        if verification_pc_seule(objectif):
            return (
                "Ne fais que vérifier les tours demandées. Effectue les recherches, puis ouvre jusqu'au nombre "
                "de fiches autorisé avec l'outil lire_page. Les résultats de recherche seuls ne suffisent pas : "
                "n'envoie pas le JSON final avant d'avoir tenté d'ouvrir au moins une fiche directe, sauf si aucune "
                "URL marchande exploitable n'a été trouvée. Pour chaque candidat, vérifie le nom exact, le prix sur la fiche directe et "
                "les caractéristiques visibles sur cette même fiche. Ne prépare pas de configuration à monter, "
                "ne cherche pas les pièces séparées et n'ajoute pas de comparaison hors demande. Si moins de trois "
                "offres passent les contrôles, arrête-toi et indique le nombre confirmé. N'invente aucune donnée."
            )
        return (
            "Méthode obligatoire : trouve 3 PC gamer assemblés neufs, puis les 8 pièces d'une configuration à monter "
            "(processeur, carte graphique, mémoire, stockage, carte mère, alimentation, boîtier, refroidissement). "
            "OUVRE avec lire_page la fiche produit directe de chacun (pas une catégorie, une recherche ni un "
            "comparateur) : un extrait de recherche ne prouve aucun prix. Boutiques reconnues qui livrent en France "
            "(LDLC, Materiel.net, TopAchat, Cybertek, Grosbill, Fnac, Darty, Boulanger, Amazon.fr...). Pas d'occasion "
            "ni de reconditionné. Respecte le budget. Relève aussi frais de livraison et présence de Windows. "
            "Dans le JSON final, copie le nom exact du produit depuis la fiche ouverte, indique son URL exacte, et ne "
            "renseigne le processeur et la carte graphique que s'ils figurent sur cette même fiche. Laisse null ou "
            "vide toute donnée absente. Si une page refuse l'accès, essaie une autre boutique. Respecte les limites de recherche et de pages "
            "de la mission : priorise les fiches des tours complètes, n'ouvre pas les composants si cela empêche de "
            "vérifier les offres demandées, et indique simplement les prix de montage manquants. N'invente aucun prix.")
    commun = ("Choisis la structure du rapport d'après le sujet et le but : des sections et des critères propres à "
              "CE sujet (n'emploie pas une liste de composants PC si la demande n'en parle pas). Sépare ce qui est "
              "vérifié de ce qui manque, n'invente rien.")
    if t == "achat":
        commun += (" Pour chaque prix, ouvre la page directe de l'offre avec lire_page et mets son lien sur la même "
                   f"ligne que le prix. Sans page ouverte, écris « {ABSENT} ».")
    return commun


CONSIGNE_JSON_PC = """Réponds UNIQUEMENT par un objet JSON valide (pas de Markdown). null pour toute donnée non lue ; n'invente rien.
{"pcs":[{"nom":"","boutique":"","url":"fiche ouverte","prix":0,"livraison":null,"windows":null,"processeur":"","carte_graphique":"","memoire":"","stockage":"","carte_mere":"","alimentation":"","boitier":"","refroidissement":""}],
"recommande":0,"pourquoi":"2 ou 3 phrases",
"pieces":[{"categorie":"processeur|carte_graphique|memoire|stockage|carte_mere|alimentation|boitier|refroidissement","nom":"","boutique":"","url":"","prix":0,"specs":{}}],
"livraisons_montage":[{"boutique":"","frais":null,"url":"page ouverte"}],
"windows_montage":{"nom":"","url":"","prix":null},
"comparaison":"monté contre montage : avantages, garantie, temps","limites":"ce qui reste à vérifier"}
3 entrées dans "pcs" (le recommandé et 2 autres), une par catégorie dans "pieces".
"windows" : "oui", "non" ou null.
specs utiles : processeur {"socket"} ; carte_mere {"socket","ram","format"} ; memoire {"ram"} ; carte_graphique {"watts_recommandes","longueur_mm"} ; alimentation {"watts"} ; boitier {"formats","longueur_max_mm","hauteur_max_mm"} ; refroidissement {"sockets","hauteur_mm"}."""

CONSIGNE_JSON_PC_SIMPLE = """Réponds UNIQUEMENT par un objet JSON valide, sans Markdown ni texte autour. Recopie uniquement les constats des fiches ouvertes ; utilise une chaîne vide ou null si une donnée manque. Ne cherche pas de pièces séparées.
{"pcs":[{"nom":"nom exact de la fiche","boutique":"vendeur","url":"URL directe de la fiche ouverte","prix":null,"processeur":"","carte_graphique":""}]}
Mets jusqu'à trois candidats réellement examinés dans pcs. N'inclus pas les liens de recherche ou de catégorie comme fiches produit."""


# ------------------------------------------------------------------ construction du rapport PC
def extraire_json(texte: str):
    texte = re.sub(r"<think>.*?</think>", "", str(texte or ""), flags=re.S)
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut < 0 or fin <= debut:
        return None
    try:
        d = json.loads(texte[debut:fin + 1])
    except ValueError:
        return None
    return d if isinstance(d, dict) and isinstance(d.get("pcs"), list) else None


def _cel(x, defaut="non vérifié") -> str:
    t = " ".join(str(x if x not in (None, "") else defaut).split()).replace("|", "/")
    return re.sub(r"https?://\S+", "", t).replace("[", "(").replace("]", ")")[:400] or defaut


def _sans_prix(x) -> str:
    """Texte libre de l'IA : aucun montant n'y est accepté (les prix viennent des tableaux)."""
    return _MONTANT.sub("(montant : voir les tableaux)", _cel(x, "Non renseigné."))


def _lien(url, texte="fiche") -> str:
    url = str(url or "").strip()
    if not url.startswith(("http://", "https://")) or re.search(r"[\s<>\"|]", url):
        return "lien manquant"
    return f"[{texte}]({url.replace('(', '%28').replace(')', '%29')})"


def _lien_source(url: str) -> str:
    """Affiche une adresse distinctive, pas seulement le nom répété de la boutique."""
    url = str(url or "").strip()
    return _lien(url, url[:180] + ("…" if len(url) > 180 else ""))


def _titre_page(page: dict) -> str:
    structure = page.get("structure") or {}
    if structure.get("nom"):
        return _cel(structure["nom"], "titre non relevé")
    m = re.search(r"Contenu de la page «\s*(.*?)\s*»", str(page.get("texte", "")), re.I)
    return _cel(m.group(1), "titre non relevé") if m else "titre non relevé"


def _reconnue(url) -> bool:
    hote = (urllib.parse.urlparse(str(url or "")).hostname or "").lower()
    return any(hote == d or hote.endswith("." + d) for d in BOUTIQUES_RECONNUES)


def _affiche(v, niveau) -> str:
    if v is None:
        return ABSENT
    return euros(v) + (" (à confirmer)" if niveau == "à confirmer" else "")


def _livraison(releve, url, frais):
    """(valeur ou None, texte). Le montant doit figurer sur la page ouverte."""
    p, v = releve.page(url), _nombre(frais)
    if p and v == 0 and re.search(r"livraison\s+(?:gratuite|offerte)", p["texte"], re.I):
        return 0.0, "annoncée offerte (à confirmer)"
    if p and v and any(abs(v - x) < 0.01 for x in p["montants"]):
        return v, euros(v) + " (à confirmer)"
    return None, "non vérifiés"


def _offre(releve, o, plafond):
    o = o if isinstance(o, dict) else {}
    url = o.get("url")
    v, niveau = releve.prix(url, o.get("prix"))
    p = releve.page(url)
    s = (p or {}).get("structure") or {}
    nom_concorde = bool(s.get("nom") and _modele_correspond(o.get("nom"), s.get("nom")))
    specs_concordent = bool(p and _specs_correspondent(o, p))
    occasion = s.get("etat") == "occasion" or bool(
        re.search(r"reconditionn|d.occasion|seconde main", f"{o.get('nom')} {s.get('nom', '')}", re.I))
    windows = str(o.get("windows") or "").strip().lower()
    if windows not in ("oui", "non") or not (p and "windows" in p["texte"].lower()):
        windows = "non vérifié"
    frais, frais_txt = _livraison(releve, url, o.get("livraison"))
    alertes = []
    if occasion:
        alertes.append("occasion ou reconditionné : écarté")
    if v is not None and plafond and v + (frais or 0) > plafond:
        alertes.append(f"hors budget de {euros(v + (frais or 0) - plafond)}")
    if not p:
        alertes.append("fiche non ouverte")
    if not s:
        alertes.append("fiche directe sans prix produit vérifiable")
    if not nom_concorde:
        alertes.append("nom exact du modèle non confirmé par le titre produit")
    if not specs_concordent:
        alertes.append("processeur et carte graphique non recoupés sur la même fiche")
    if niveau != "vérifié":
        alertes.append("prix non confirmé par les données produit de cette fiche")
    if not _reconnue(url):
        alertes.append("boutique non reconnue")
    return {"o": o, "url": url, "v": v, "niveau": niveau, "frais": frais, "frais_txt": frais_txt,
            "windows": windows, "alertes": alertes,
            "valide": bool(p and s and nom_concorde and specs_concordent and v is not None and niveau == "vérifié"
                           and not occasion and _reconnue(url)
                           and not (plafond and v + (frais or 0) > plafond))}


def _norme(x) -> str:
    return re.sub(r"[^a-z0-9]", "", str(x or "").lower())


def _jetons_modele(x) -> list:
    texte = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode("ascii").lower()
    generiques = {"pc", "ordinateur", "ordi", "tour", "desktop", "tower", "computer", "gaming",
                  "gamer", "fixe", "bureau", "de", "la", "le", "les", "avec", "pour"}
    return [x for x in re.findall(r"[a-z0-9]+", texte) if x not in generiques]


def _modele_correspond(propose, titre_page) -> bool:
    """Exige que l'identifiant de modèle proposé soit réellement présent dans le nom produit ouvert."""
    propose, titre = _jetons_modele(propose), _jetons_modele(titre_page)
    if not propose or not titre:
        return False
    if len(propose) == 1 and not re.search(r"\d", propose[0]):
        return False  # une marque seule ne suffit pas à identifier un modèle
    return all(j in titre for j in propose)


def _specs_correspondent(offre, page) -> bool:
    """Les codes CPU et GPU annoncés doivent apparaître sur la même page produit ouverte."""
    page_tokens = set(_jetons_modele(page.get("texte", "")))
    for cle in ("processeur", "carte_graphique"):
        jetons = _jetons_modele(offre.get(cle))
        identifiants = [x for x in jetons if len(x) >= 2 and re.search(r"\d", x)]
        if not identifiants or not all(x in page_tokens for x in identifiants):
            return False
    return True


def _cle_offre(o) -> tuple:
    produit = o.get("o") if isinstance(o.get("o"), dict) else {}
    host = (urllib.parse.urlparse(str(o.get("url") or "")).hostname or "").lower()
    return (tuple(_jetons_modele(produit.get("nom"))), host, o.get("v"))


def _rapport_pc_partiel(offres, date, plafond, releve=None, sources=None, pages_echouees=None) -> str:
    confirmees, cles = [], set()
    for offre in offres:
        cle = _cle_offre(offre)
        if offre.get("valide") and cle not in cles:
            cles.add(cle)
            confirmees.append(offre)
    resume = (f"RÉSUMÉ : Rapport partiel : {len(confirmees)} offre(s) sur 3 confirmée(s). "
              "Aucun classement ni modèle recommandé n'est retenu.")
    lignes = [resume, "", "## Offres confirmées", "| Modèle | Boutique | Prix relevé | Fiche directe |",
              "|---|---|---:|---|"]
    if confirmees:
        for x in confirmees:
            o = x["o"]
            lignes.append(f"| {_cel(o.get('nom'))} | {_cel(o.get('boutique'))} | {_affiche(x['v'], x['niveau'])} | {_lien(x['url'])} |")
    else:
        lignes.append("| Aucune offre confirmée | — | prix non vérifié | — |")
    limite = f" dans la limite de {euros(plafond)}" if plafond else ""
    lignes += ["", "## Pourquoi le rapport s'arrête",
               f"- Il faut trois fiches produit directes confirmant le nom exact, le processeur, la carte graphique et le prix en euros{limite}.",
               f"- {len(confirmees)} offre(s) seulement passent les contrôles ; les pages de recherche, catégories et prix isolés ne comptent pas.",
               "- Aucun classement ni recommandation n'est établi avant d'avoir trois offres vérifiées.",
               f"- Vérification effectuée le {date}."]
    releve = releve or Releve()
    liens = list(dict.fromkeys(str(u) for u in (sources or [])
                               if str(u).startswith(("http://", "https://"))))
    lignes += ["", "## Liens trouvés pendant les recherches"]
    if liens:
        lignes.extend(f"- {_lien_source(u)}" for u in liens[:20])
        if len(liens) > 20:
            lignes.append(f"- {len(liens) - 20} autre(s) lien(s) reçu(s), non affiché(s).")
    else:
        lignes.append("Aucun lien n'a été reçu des recherches Web.")
    lignes += ["", "## Fiches produit effectivement ouvertes"]
    if releve.pages:
        for p in releve.pages.values():
            structure = p.get("structure") or {}
            prix = (f"prix structuré : {euros(structure['prix'])}"
                    if structure.get("prix") is not None else
                    "montants repérés, non validés comme prix : " +
                    (", ".join(euros(v) for v in sorted(p.get("montants", set()))[:5]) or "aucun"))
            lignes.append(f"- {_cel(_titre_page(p))} — {_lien_source(p['url'])} — {prix}.")
    else:
        lignes.append("Aucune fiche produit n'a été enregistrée comme ouverte.")
    echecs = list(pages_echouees or [])
    if echecs:
        lignes += ["", "## Fiches dont la lecture a échoué"]
        for x in echecs[:8]:
            lignes.append(f"- {_lien_source(x.get('url'))} — {_cel(x.get('raison'), 'lecture impossible')}.")
    ecartes = [x for x in offres if not x.get("valide")]
    if ecartes:
        lignes += ["", "## Pistes écartées ou non confirmées",
                   "Ces liens et motifs décrivent les vérifications tentées ; ils ne constituent pas des offres confirmées."]
        for x in ecartes:
            url = x.get("url")
            cible = _lien_source(url) if url else "lien absent"
            motifs = "; ".join(x.get("alertes") or ["critères non remplis"])
            lignes.append(f"- {cible} — {motifs}.")
    return "\n".join(lignes)


def _compatibilite(releve, pieces: dict) -> tuple:
    """Contrôles croisés des caractéristiques relevées. Renvoie (lignes, verdict)."""
    def spec(cat, nom):
        piece = pieces.get(cat) or {}
        specs = piece.get("specs") if isinstance(piece.get("specs"), dict) else {}
        v = specs.get(nom)
        p = releve.page(piece.get("url"))
        valeurs = v if isinstance(v, list) else [v]
        vu = bool(p and v not in (None, "", []) and all(_norme(x) in _norme(p["texte"]) for x in valeurs))
        return v, vu

    controles = (
        ("Socket processeur / carte mère", ("processeur", "socket"), ("carte_mere", "socket"),
         lambda a, b: _norme(a) == _norme(b)),
        ("Type de mémoire / carte mère", ("memoire", "ram"), ("carte_mere", "ram"),
         lambda a, b: _norme(a) == _norme(b)),
        ("Puissance de l'alimentation", ("alimentation", "watts"), ("carte_graphique", "watts_recommandes"),
         lambda a, b: _nombre(a) >= _nombre(b)),
        ("Format carte mère / boîtier", ("carte_mere", "format"), ("boitier", "formats"),
         lambda a, b: _norme(a) in [_norme(x) for x in (b if isinstance(b, list) else re.split(r"[,/;]", str(b)))]),
        ("Longueur de la carte graphique", ("carte_graphique", "longueur_mm"), ("boitier", "longueur_max_mm"),
         lambda a, b: _nombre(a) <= _nombre(b)),
        ("Socket du refroidissement", ("processeur", "socket"), ("refroidissement", "sockets"),
         lambda a, b: _norme(a) in _norme(b)),
        ("Hauteur du refroidissement", ("refroidissement", "hauteur_mm"), ("boitier", "hauteur_max_mm"),
         lambda a, b: _nombre(a) <= _nombre(b)),
    )
    lignes, etats = [], []
    for titre, gauche, droite, test in controles:
        (a, vu_a), (b, vu_b) = spec(*gauche), spec(*droite)
        try:
            if a in (None, "", []) or b in (None, "", []):
                raise TypeError
            ok = test(a, b)
        except TypeError:
            etat, detail = "non vérifiable", "donnée manquante"
        else:
            detail = f"{_cel(a)} / {_cel(', '.join(map(str, b)) if isinstance(b, list) else b)}"
            etat = ("INCOMPATIBLE" if not ok else "cohérent" if vu_a and vu_b else "à confirmer")
        etats.append(etat)
        lignes.append(f"| {titre} | {detail} | {etat} |")
    if "INCOMPATIBLE" in etats:
        verdict = "INCOMPATIBILITÉ détectée : ne pas commander cette configuration."
    elif all(e == "cohérent" for e in etats):
        verdict = "Cohérente d'après les caractéristiques relevées sur les fiches."
    else:
        verdict = "Compatibilité NON confirmée : vérifie les lignes ci-dessus avant de commander."
    return lignes, verdict


def construire_pc(donnees: dict, releve: Releve, objectif: str, date: str = "", sources=None,
                  pages_echouees=None) -> str:
    """Rapport PC complet. Les prix, totaux, budget et verdicts sont calculés ici, pas par l'IA."""
    date = date or time.strftime("%d/%m/%Y")
    plafond = budget(objectif)
    offres = [_offre(releve, o, plafond) for o in donnees.get("pcs", [])[:3]]
    # Ne pas recommander un choix isolé : une comparaison exige trois offres prouvées.
    if len({_cle_offre(x) for x in offres if x.get("valide")}) < 3:
        return _rapport_pc_partiel(offres, date, plafond, releve, sources, pages_echouees)
    if verification_pc_seule(objectif):
        lignes = ["RÉSUMÉ : Trois offres répondent aux critères de vérification. Aucun classement n'est demandé.",
                  "", "## Offres confirmées", "| Modèle | Boutique | Prix relevé | Processeur | Carte graphique | Fiche directe |",
                  "|---|---|---:|---|---|---|"]
        for x in offres:
            o = x["o"]
            lignes.append(f"| {_cel(o.get('nom'))} | {_cel(o.get('boutique'))} | {_affiche(x['v'], x['niveau'])} | "
                          f"{_cel(o.get('processeur'))} | {_cel(o.get('carte_graphique'))} | {_lien(x['url'])} |")
        lignes += ["", f"Vérification effectuée le {date}."]
        return "\n".join(lignes)
    try:
        choix = int(donnees.get("recommande") or 0)
    except (TypeError, ValueError):
        choix = 0
    choix = choix if 0 <= choix < len(offres) else 0
    choix_ia = choix
    if not offres[choix]["valide"]:
        choix = next((i for i, x in enumerate(offres) if x["valide"]), choix)
    r = offres[choix]
    nom, boutique = _cel(r["o"].get("nom")), _cel(r["o"].get("boutique"))

    # --- montage soi-même
    pieces = {}
    for p in donnees.get("pieces") or []:
        if isinstance(p, dict) and p.get("categorie") in dict(CATEGORIES):
            pieces.setdefault(p["categorie"], p)
    lignes_pieces, total, manquantes, a_confirmer = [], 0.0, [], False
    for cle, titre in CATEGORIES:
        p = pieces.get(cle) or {}
        v, niveau = releve.prix(p.get("url"), p.get("prix"))
        if v is None:
            manquantes.append(titre.lower())
        else:
            total += v
            a_confirmer |= niveau != "vérifié"
        lignes_pieces.append(f"| {titre} | {_cel(p.get('nom'), 'non trouvé')} | {_cel(p.get('boutique'), '—')} | "
                             f"{_affiche(v, niveau)} | {_lien(p.get('url'))} |")
    win = donnees.get("windows_montage") if isinstance(donnees.get("windows_montage"), dict) else {}
    v_win, n_win = releve.prix(win.get("url"), win.get("prix"))
    if win.get("nom"):
        lignes_pieces.append(f"| Windows (à part) | {_cel(win.get('nom'))} | — | {_affiche(v_win, n_win)} | "
                             f"{_lien(win.get('url'))} |")
    frais_montage, lignes_frais, frais_inconnus = 0.0, [], False
    boutiques = {_norme(p.get("boutique")): p.get("boutique") for p in pieces.values() if p.get("boutique")}
    declares = {_norme(x.get("boutique")): x for x in donnees.get("livraisons_montage") or [] if isinstance(x, dict)}
    for cle, libelle in boutiques.items():
        x = declares.get(cle, {})
        v, texte = _livraison(releve, x.get("url"), x.get("frais"))
        frais_inconnus |= v is None
        frais_montage += v or 0
        lignes_frais.append(f"- {_cel(libelle)} : {texte}")
    lignes_compat, verdict = _compatibilite(releve, pieces)

    if manquantes:
        total_txt = f"total incomplet ({8 - len(manquantes)}/8 pièces chiffrées, sous-total {euros(total)})"
    else:
        total_txt = euros(total) + (" (à confirmer)" if a_confirmer else "") + " hors livraison"
    if not frais_inconnus and boutiques and not manquantes:
        total_txt += f", {euros(total + frais_montage)} livraison comprise"

    # --- les cinq lignes d'en-tête
    if not r["valide"]:
        l1 = f"**Acheter :** aucun achat confirmé pour l'instant (piste à vérifier : {nom})"
        l4 = "**Budget :** " + (f"{euros(plafond)} demandés — respect non confirmé" if plafond else "non précisé")
        resume = "Aucune offre ne passe les contrôles de prix et de budget. Je ne confirme donc aucun achat."
    else:
        l1 = f"**Acheter :** {nom}"
        if not plafond:
            l4 = "**Budget :** non précisé"
        elif r["frais"] is None:
            l4 = f"**Budget :** {euros(plafond)} — PC dans le budget, livraison à vérifier"
        else:
            l4 = f"**Budget :** {euros(plafond)} — respecté, livraison comprise"
        resume = f"Je recommande {nom} chez {boutique}, à {euros(r['v'])}" + (
            " (prix à confirmer)." if r["niveau"] != "vérifié" else ".")
    entete = [
        l1,
        f"**Où :** {boutique} — {_lien(r['url'], 'lien direct')}",
        f"**Prix :** {_affiche(r['v'], r['niveau'])}, livraison : {r['frais_txt']} (relevé le {date})",
        l4,
        f"**Montage soi-même :** {total_txt}",
    ]
    sortie = [f"RÉSUMÉ : {resume}", "", *entete, "", "## Le PC recommandé"]
    if choix != choix_ia:
        sortie.append("Le premier choix de l'IA n'a pas passé les contrôles : il a été remplacé, et le texte "
                      "d'explication écarté.")
    else:
        sortie.append(_sans_prix(donnees.get("pourquoi")))
    total_pc = (euros(r["v"] + r["frais"]) if r["v"] is not None and r["frais"] is not None
                else f"{_affiche(r['v'], r['niveau'])} + livraison non vérifiée" if r["v"] is not None else ABSENT)
    sortie += ["", f"**Prix total :** {total_pc} · **Windows inclus :** {r['windows']}", "",
               "| Élément | Détail |", "|---|---|"]
    sortie += [f"| {titre} | {_cel(r['o'].get(cle))} |" for cle, titre in CATEGORIES]
    sortie += ["", "Le processeur et la carte graphique ont été recoupés sur la fiche directe ; les autres caractéristiques restent à confirmer sur cette fiche."]
    if r["alertes"]:
        sortie += ["", "**Alertes :** " + " ; ".join(r["alertes"]) + "."]

    sortie += ["", "## Deux autres choix", "| PC | Boutique | Prix | Livraison | Windows | Processeur | Carte graphique "
               "| Mémoire | Stockage | Lien | Remarque |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    autres = [x for i, x in enumerate(offres) if i != choix]
    for x in autres:
        o = x["o"]
        sortie.append(f"| {_cel(o.get('nom'))} | {_cel(o.get('boutique'))} | {_affiche(x['v'], x['niveau'])} | "
                      f"{x['frais_txt']} | {x['windows']} | {_cel(o.get('processeur'))} | "
                      f"{_cel(o.get('carte_graphique'))} | {_cel(o.get('memoire'))} | {_cel(o.get('stockage'))} | "
                      f"{_lien(x['url'])} | {' ; '.join(x['alertes']) or '—'} |")
    if len(autres) < 2:
        sortie += ["", f"Il manque {2 - len(autres)} autre(s) choix : la recherche n'a pas abouti."]

    sortie += ["", "## Configuration à monter soi-même", "| Pièce | Modèle | Boutique | Prix | Lien |",
               "|---|---|---|---|---|", *lignes_pieces, "", f"**Total des pièces :** {total_txt}."]
    if plafond and total > plafond:
        sortie.append(f"**Hors budget** de {euros(total - plafond)} avant livraison.")
    if manquantes:
        sortie.append(f"Prix manquants : {', '.join(manquantes)}.")
    if lignes_frais:
        sortie += ["", "Frais de livraison du montage :", *lignes_frais]
    sortie += ["", "Windows n'est pas compris dans les pièces.",
               "", "### Compatibilité", "| Contrôle | Relevé | Résultat |", "|---|---|---|", *lignes_compat,
               "", verdict + " Version du BIOS et connecteurs d'alimentation : à vérifier sur les fiches."]

    sortie += ["", "## Acheter monté ou monter soi-même"]
    if r["v"] is not None and not manquantes:
        ecart = total - r["v"]
        sortie.append(f"Écart hors livraison : le montage coûte {euros(abs(ecart))} "
                      f"{'de plus' if ecart > 0 else 'de moins'} que le PC recommandé"
                      + (", avant Windows." if r["windows"] != "non" else "."))
    else:
        sortie.append("Écart de prix non calculable : il manque des prix.")
    sortie += [_sans_prix(donnees.get("comparaison")), "", "## Informations manquantes",
               _sans_prix(donnees.get("limites")), "",
               f"Relevé du {date}. « à confirmer » = montant lu dans le texte de la page, sans donnée produit ; "
               "prix et stocks peuvent changer."]
    return "\n".join(sortie)


def repli_pc(releve: Releve, date: str = "", sources=None, pages_echouees=None) -> str:
    """Repli sûr : aucune offre n'est confirmée sans données modèle-prix structurées."""
    date = date or time.strftime("%d/%m/%Y")
    sortie = ["RÉSUMÉ : Rapport partiel : 0 offre sur 3 confirmée(s). Aucun classement ni modèle recommandé n'est retenu.",
              "", f"## Vérification du {date}",
              ("Des pages ont été ouvertes, mais l'IA n'a pas fourni un relevé exploitable pour associer les offres "
               "à ces fiches."
               if releve.pages else
               "Des liens de recherche ont été reçus, mais aucune fiche produit n'a été enregistrée comme ouverte."
               if sources else
               "Aucun lien ou contenu de fiche produit n'a été reçu pour vérifier une offre."),
              "", "## Liens trouvés pendant les recherches"]
    liens = list(dict.fromkeys(str(u) for u in (sources or [])
                               if str(u).startswith(("http://", "https://"))))
    if liens:
        sortie.extend(f"- {_lien_source(u)}" for u in liens[:20])
    else:
        sortie.append("Aucun lien n'a été reçu des recherches Web.")
    sortie += ["", "## Fiches produit effectivement ouvertes"]
    if releve.pages:
        for p in releve.pages.values():
            structure = p.get("structure") or {}
            prix = (f"prix structuré : {euros(structure['prix'])}" if structure.get("prix") is not None else
                    "montants repérés, non validés comme prix : " +
                    (", ".join(euros(v) for v in sorted(p.get("montants", set()))[:5]) or "aucun"))
            sortie.append(f"- {_cel(_titre_page(p))} — {_lien_source(p['url'])} — {prix}.")
    else:
        sortie.append("Aucune fiche produit n'a été enregistrée comme ouverte.")
    echecs = list(pages_echouees or [])
    if echecs:
        sortie += ["", "## Fiches dont la lecture a échoué"]
        sortie.extend(f"- {_lien_source(x.get('url'))} — {_cel(x.get('raison'), 'lecture impossible')}."
                      for x in echecs[:8])
    return "\n".join(sortie)

# ------------------------------------------------------------------ contrôle des autres achats
def controler_prix(rapport: str, releve: Releve, objectif: str, date: str = "") -> str:
    """Remplace par « prix non vérifié » tout montant absent des pages ouvertes. Le reste du rapport est gardé."""
    date = date or time.strftime("%d/%m/%Y")
    tous, plafond, retires = releve.tous_les_montants(), budget(objectif), 0
    lignes = []
    for ligne in rapport.split("\n"):
        urls = [u.rstrip(".,;:!?)]}|") for u in re.findall(r"https?://[^\s)\]|]+", ligne)]
        permis = tous
        if urls:                                          # un prix à côté d'un lien doit venir de CE lien
            permis = set()
            for u in urls:
                p = releve.page(u)
                if p:
                    permis |= p["montants"]
                    if p["structure"]:
                        permis.add(p["structure"]["prix"])

        def remplacer(m):
            nonlocal retires
            v = _valeur(m)
            if any(abs(v - x) < 0.01 for x in permis) or (plafond and abs(v - plafond) < 0.01):
                return m.group(0)
            retires += 1
            return ABSENT
        lignes.append(_MONTANT.sub(remplacer, ligne))
    note = [f"## Relevé des prix du {date}"]
    if retires:
        note.append(f"- {retires} montant(s) absent(s) des pages ouvertes : remplacé(s) par « {ABSENT} ».")
    if not releve.pages:
        note.append("- Aucune page n'a pu être ouverte : aucun prix n'est confirmé.")
    note.append("- Un montant lu sur une page reste à confirmer avant achat.")
    return "\n".join(lignes).rstrip() + "\n\n" + "\n".join(note)
