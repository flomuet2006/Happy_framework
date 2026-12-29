"""
H.A.P.P.Y. 10.3 -- HAPPY CHERCHE LUI-MÊME DE NOUVELLES IA GRATUITES
====================================================================
Même idée que les modèles 3D : un clic, et HAPPY fouille Internet à la place de l'utilisateur.

    1) il lit des listes publiques d'IA gratuites, tenues à jour par leurs auteurs (LISTES), puis cherche sur GitHub d'autres
       listes récentes et relève les adresses qu'elles citent ;
    2) il écarte ce qu'il connaît déjà, ce qui demande une carte, une pièce d'identité, un téléphone ou un achat, et les
       simples essais ;
    3) il ESSAIE chaque service sans compte, avec une question neutre (la météo à Lyon) et un outil : seul un service qui se
       sert vraiment de l'outil est proposé. Pour un service avec compte, il vérifie que l'adresse répond ;
    4) l'utilisateur ajoute ce qu'il veut. Rien n'est utilisé avant ce clic.

Garde-fous : ces listes sont écrites par des inconnus.
    * rien n'est exécuté ni enregistré tel quel : on ne garde qu'un nom, des adresses et des noms de modèles, vérifiés et bornés ;
    * adresses HTTPS publiques seulement, jamais une adresse du réseau de la maison, et aucune redirection n'est suivie ;
    * une adresse trouvée au hasard des pages GitHub n'est essayée que si deux auteurs différents la citent ;
    * les dépôts qui distribuent des clés ou détournent un service sont ignorés ; HAPPY ne ramasse jamais de clé ;
    * pendant la recherche, rien de ce que l'utilisateur a écrit ne part ; un service ajouté passe après tous les autres.
"""
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import requests

import happy_fournisseurs as _four

PREFIXE = "web_"
LISTES = ("https://raw.githubusercontent.com/KhairallahA/awesome-free-ai/main/data/providers.json",
          "https://raw.githubusercontent.com/mnfst/awesome-free-llm-apis/main/data.json")
GITHUB = "https://api.github.com/search/repositories"
GITHUB_BRUT = "https://raw.githubusercontent.com"
RECHERCHES = ("free llm api in:name,description", "awesome free ai api in:name,description")
DEPOTS_MAX = 12
TAILLE_MAX = 3_000_000
SANS_CLE_MAX = 40                     # services essayés au plus par recherche
COMPTES_MAX = 40
MODELES_ESSAYES = 6
DELAI_ESSAI_S = 25                    # par modèle
DELAI_SERVICE_S = 60                  # par service, tous modèles compris
CONTEXTE_MIN = 16000                  # en dessous, les consignes et les outils de HAPPY ne rentrent pas
REPONSE_MIN = 1000                    # en dessous, les réponses sont coupées
ATTENTE_OCCUPE_S = 8                  # « trop de monde » : HAPPY réessaie une fois
EN_MEME_TEMPS = 8

# Déjà examinés et écartés : carte ou pièce d'identité demandée, plus d'offre gratuite, ou service fermé.
ECARTES = {"cerebras.ai", "sambanova.ai", "huggingface.co", "github.com", "github.ai", "githubusercontent.com", "siliconflow.cn",
           "siliconflow.com", "modelscope.cn", "axforge.ai", "aionlabs.ai", "openai.com", "anthropic.com",
           "inpherio.co.uk",                                     # demandes de 4 000 jetons au plus : trop court pour HAPPY
           "vaaya.ai",                                           # retiré de HAPPY : sa clé est refusée à chaque essai
           "ovh.net", "ovhcloud.com"}                            # sans clé : 1 000 caractères au plus, ou une seule demande par an
MEMES = {"bigmodel.cn": "z.ai", "x.ai": "x.ai"}          # deux adresses pour le même service

_RE_SANS_CLE = re.compile(r"\b(no|without( an?| any)?) (api[ -]?)?(key|account|sign-?up)\b|\banonymous(ly)?\b|\bkeyless\b", re.I)
_RE_BARRIERE = re.compile(r"payment (card|method)|card (check|on file|required|is verified)|requires? (a |verifying a )?(credit |payment )?card|"
                          r"phone|sms|real-name|identity verif|top[- ]?up required|after a .{0,20}top-up|need purchase|purchase of|positive account balance|"
                          r"not permitted|limited[- ]time|free until", re.I)
_RE_GARDE = re.compile(r"\blog(s|ged|ging)?\b|\btrain(ing|ed)?\b|retain|usage data collected|may be (kept|used)|ad-funded|used to improve|volunteer|community-run|independent hosts", re.I)
_RE_NIE_GARDE = re.compile(r"not (stored|logged|used)|never (stored|logged|used)|zero data retention", re.I)
_RE_DEPOT_LOUCHE = re.compile(r"gpt4free|reverse|leak|crack|unlimited|bypass|jailbreak|api[-_ ]?keys?\b", re.I)
_RE_ADRESSE = re.compile(r"https://[A-Za-z0-9.\-]{4,80}(?:/[A-Za-z0-9._\-]{1,30}){0,4}?/(?:v[0-9]{1,2}(?:/openai)?|openai)(?![A-Za-z0-9])")
_RE_PAS_CHAT = re.compile(r"embed|rerank|moderation|guard|safety|whisper|tts|speech|audio|image|video|ocr|transcri|diffusion|vision-only|uncensored|"
                          r"heretic|abliterated|roleplay|\brp|lumimaid", re.I)
_PREFERES = [r"gpt-oss-120b", r"deepseek", r"glm", r"qwen", r"nemotron", r"minimax", r"mistral", r"gemma"]

OUTIL = [{"type": "function", "function": {"name": "meteo", "description": "Donne la météo d'une ville.",
          "parameters": {"type": "object", "properties": {"ville": {"type": "string"}}, "required": ["ville"]}}}]
QUESTION = [{"role": "user", "content": "Quel temps fait-il à Lyon ? Sers-toi de l'outil meteo."}]

_core = None
_verrou = threading.RLock()
_etat = {"actif": False, "jeton": 0, "phase": "", "listes": 0, "essayes": 0, "total": 0, "trouves": [], "fini": False, "message": ""}


# ------------------------------------------------------------------ outils
def adresse_sure(url: str) -> bool:                # remplaçable dans les tests
    """HTTPS, port normal, et toutes les adresses du nom sont publiques (jamais la box, le PC ou le réseau local)."""
    try:
        p = urlsplit(url)
        if p.scheme != "https" or p.port not in (None, 443) or p.query or p.fragment or len(url) > 200:
            return False
    except ValueError:
        return False
    import happy_navigateur
    return happy_navigateur._url_autorisee(url)


def domaine(url: str) -> str:
    """« https://api.exemple.co.uk/v1 » -> « exemple.co.uk » : sert à reconnaître un service déjà connu."""
    try:
        h = (urlsplit(url).hostname or "").lower().strip(".")
    except ValueError:
        return ""
    m = h.split(".")
    n = 3 if len(m) > 2 and len(m[-1]) == 2 and m[-2] in ("co", "com", "org", "net", "ac", "gov") else 2
    d = ".".join(m[-n:])
    return MEMES.get(d, d)


def _connus() -> set:
    return ECARTES | {"groq.com"} | {domaine(i[k]) for i in list(_four.FOURNISSEURS.values()) if not i.get("decouvert") for k in ("url", "cle_url")}


def _lire(url: str, params=None) -> bytes:
    """Lecture bornée, sans suivre de redirection."""
    with requests.get(url, params=params, headers={"User-Agent": "HAPPY"}, timeout=15, stream=True, allow_redirects=False) as r:
        if r.status_code != 200:
            raise OSError(f"HTTP {r.status_code}")
        corps = b""
        for bout in r.iter_content(65536):
            corps += bout
            if len(corps) > TAILLE_MAX:
                raise OSError("trop gros")
        return corps


def _texte(x, n: int) -> str:
    return re.sub(r"[\x00-\x1f\x7f<>]", " ", str(x or "")).strip()[:n]


# ------------------------------------------------------------------ 1) lire les listes
def candidats_liste(d) -> list:
    """Les services d'une liste, quel que soit son format parmi les deux connus. Une ligne mal formée est ignorée."""
    sortie = []
    lignes = d if isinstance(d, list) else (d.get("providers") if isinstance(d, dict) else None)
    for x in lignes or []:
        if not isinstance(x, dict):
            continue
        if x.get("cat", "llm") != "llm" or x.get("openai_compatible") is False or x.get("tier", "permanent") not in ("permanent", "renewable"):
            continue
        texte = " ".join(_texte(x.get(k), 600) for k in ("free", "limits", "description"))
        if x.get("card") is True or _RE_BARRIERE.search(texte):
            continue
        base, page = str(x.get("base_url") or x.get("baseUrl") or "").strip().rstrip("/"), str(x.get("url") or "").strip()
        nom = re.sub(r"\s*\(.*?\)", "", _texte(x.get("name"), 60)).strip()[:40]
        if not nom or not base.startswith("https://") or "{" in base or not page.startswith("https://"):
            continue
        sans_carte = x.get("card") is False or bool(re.search(r"no (credit )?card", texte, re.I))
        sortie.append({"nom": nom, "url": base, "page": page, "sans_cle": bool(_RE_SANS_CLE.search(texte)), "sans_carte": sans_carte,
                       "garde": bool(_RE_GARDE.search(texte)) and not _RE_NIE_GARDE.search(texte)})
    return sortie


def _depots() -> list:
    """Les listes récentes que GitHub connaît, une par auteur."""
    vus, sortie = set(), []
    recent = time.strftime(" pushed:>%Y-%m-%d", time.gmtime(time.time() - 60 * 86400))      # une liste oubliée ne sert à rien
    for q in RECHERCHES:
        try:
            d = json.loads(_lire(GITHUB, {"q": q + recent, "sort": "stars", "order": "desc", "per_page": 30}))
        except (OSError, ValueError, requests.RequestException):
            continue
        for r in d.get("items") or []:
            nom, auteur = str(r.get("full_name") or ""), str(r.get("full_name") or "").split("/")[0].lower()
            if (auteur in vus or r.get("fork") or r.get("archived") or not re.fullmatch(r"[\w.\-]+/[\w.\-]+", nom)
                    or int(r.get("stargazers_count") or 0) < 5 or _RE_DEPOT_LOUCHE.search(nom + " " + str(r.get("description") or ""))):
                continue
            vus.add(auteur)
            sortie.append((nom, int(r.get("stargazers_count") or 0)))
    return [n for n, _ in sorted(sortie, key=lambda x: -x[1])[:DEPOTS_MAX]]


def adresses_texte(texte: str) -> dict:
    """Les adresses d'API citées dans une page : {domaine: adresse}."""
    sortie = {}
    for url in _RE_ADRESSE.findall(texte[:TAILLE_MAX]):
        sortie.setdefault(domaine(url), url.rstrip("/"))
    return sortie


def _rassembler() -> tuple:
    """(services des listes, adresses seulement citées par au moins deux auteurs, nombre de listes lues)."""
    connus, services, auteurs, lues = _connus(), {}, {}, 0

    def lire_ou_rien(url):
        try:
            return _lire(url)
        except (OSError, requests.RequestException):
            return b""

    with ThreadPoolExecutor(EN_MEME_TEMPS) as ex:
        listes = list(ex.map(lire_ou_rien, LISTES))
        depots = [d for d in _depots() if not any(f"/{d}/" in u for u in LISTES)]
        pages = list(ex.map(lire_ou_rien, [f"{GITHUB_BRUT}/{d}/HEAD/README.md" for d in depots]))
    for url, brut in zip(LISTES, listes):
        try:
            lignes = candidats_liste(json.loads(brut)) if brut else []
        except (ValueError, AttributeError, TypeError):
            lignes = []
        lues += bool(lignes)
        for c in lignes:
            d = domaine(c["url"])
            auteurs.setdefault(d, {})[url] = c["url"]
            if d and d not in connus:
                deja = services.setdefault(d, c)
                deja["garde"] = deja["garde"] or c["garde"]               # le doute d'une seule liste suffit
        # un service écarté par une liste (carte, téléphone...) ne revient pas par une autre page
        try:
            bruts = json.loads(brut) if brut else []
            bruts = bruts if isinstance(bruts, list) else bruts.get("providers") or []
            gardes = {domaine(c["url"]) for c in lignes}
            connus |= {domaine(str(x.get("base_url") or x.get("baseUrl") or "")) for x in bruts if isinstance(x, dict)} - gardes
        except (ValueError, AttributeError):
            pass
    for depot, brut in zip(depots, pages):
        lues += bool(brut)
        for d, url in adresses_texte(brut.decode("utf-8", "replace")).items():
            auteurs.setdefault(d, {})[depot] = url
    services = {d: c for d, c in services.items() if d not in connus}
    cites = [{"nom": d, "url": next(iter(v.values())), "page": "https://" + d, "sans_cle": True, "sans_carte": True, "garde": True}
             for d, v in auteurs.items() if len(v) >= 2 and d and d not in connus and d not in services]
    return list(services.values()), cites, lues


# ------------------------------------------------------------------ 2) essayer
def _modeles(d) -> list:
    """Les modèles d'une réponse « /models » que HAPPY peut utiliser sans payer, les plus adaptés d'abord."""
    lignes = d.get("data", d.get("models", [])) if isinstance(d, dict) else d
    tous, libres = [], []
    for m in (lignes if isinstance(lignes, list) else [])[:2000]:
        m = m if isinstance(m, dict) else {"id": m}
        ident = _texte(m.get("id") or m.get("name"), 120)
        if not ident or _RE_PAS_CHAT.search(ident) or m.get("available") is False or m.get("is_ready") is False:
            continue
        caps = m.get("capabilities")
        if (isinstance(caps, dict) and caps.get("tools") is False) or "tools" not in (m.get("supported_parameters") or ["tools"]):
            continue
        ctx = m.get("context_length") or m.get("context_window")
        haut = m.get("top_provider") if isinstance(m.get("top_provider"), dict) else {}
        maxi = m.get("max_output") or m.get("max_output_tokens") or haut.get("max_completion_tokens")
        if any(isinstance(v, (int, float)) and 0 < v < mini for v, mini in ((ctx, CONTEXTE_MIN), (maxi, REPONSE_MIN))):
            continue
        prix = m.get("pricing") if isinstance(m.get("pricing"), dict) else {}
        try:
            entree, sortie = prix.get("input", prix.get("prompt")), prix.get("output", prix.get("completion"))
            gratuit = None if entree is None or sortie is None else float(entree) == 0 and float(sortie) == 0
        except (TypeError, ValueError):
            gratuit = None
        if gratuit is False:
            continue
        tous.append(ident)
        if gratuit or re.search(r"[:/\-]free\b", ident, re.I):
            libres.append(ident)

    def rang(i):
        return next((n for n, p in enumerate(_PREFERES) if re.search(p, i, re.I)), len(_PREFERES))
    return sorted(libres or tous, key=rang)


def se_sert_de_l_outil(reponse) -> bool:
    """La réponse appelle bien « meteo » avec une ville : HAPPY ne peut rien faire d'une IA qui ignore ses outils."""
    try:
        appel = reponse["choices"][0]["message"]["tool_calls"][0]["function"]
        args = appel["arguments"]
        args = json.loads(args) if isinstance(args, str) else args
        return appel["name"] == "meteo" and "lyon" in str(args["ville"]).lower()
    except (KeyError, IndexError, TypeError, ValueError):
        return False


def _messages() -> list:
    """La question neutre, précédée de consignes aussi longues que celles de HAPPY : une IA qui refuse les longues demandes est écartée."""
    return [{"role": "system", "content": _four.CONSIGNES_ESSAI}] + QUESTION


def _essayer(c: dict) -> dict:
    """Le service complété de ce qui a marché, ou {} s'il ne convient pas."""
    base, fin = c["url"], time.time() + DELAI_SERVICE_S
    if not adresse_sure(base):
        return {}
    try:
        r = requests.get(base + "/models", headers={"User-Agent": "HAPPY"}, timeout=12, allow_redirects=False)
        json_ok = "json" in r.headers.get("Content-Type", "")
        modeles = _modeles(r.json()) if r.status_code == 200 and json_ok else []
        suite, repris = modeles[:MODELES_ESSAYES] if c["sans_cle"] else [], False
        occupes = []
        while suite and time.time() < fin:
            m = suite.pop(0)
            try:
                x = requests.post(base + "/chat/completions", headers={"User-Agent": "HAPPY"}, timeout=DELAI_ESSAI_S, allow_redirects=False,
                                  json={"model": m, "messages": _messages(), "tools": OUTIL, "tool_choice": "auto", "max_tokens": 500})
                if x.status_code == 200 and se_sert_de_l_outil(x.json()):
                    return dict(c, modele=m)
                if x.status_code == 401:
                    break                              # il faut une clé, quel que soit le modèle
                if x.status_code == 429:
                    occupes.append(m)
            except (requests.RequestException, ValueError):
                pass
            if not suite and occupes and not repris:
                repris, suite = True, occupes
                time.sleep(ATTENTE_OCCUPE_S)
        if c["sans_cle"]:
            return {}                                  # annoncé sans compte, mais ne répond pas sans clé : on ne le propose pas
    except (requests.RequestException, ValueError):
        return {}
    # avec compte : l'adresse doit être celle d'une vraie API (liste de modèles, ou « il faut une clé » en bonne forme)
    vivant = json_ok and (r.status_code in (401, 403) or (r.status_code == 200 and modeles))
    return dict(c) if vivant and c["sans_carte"] else {}


def _identifiant(c: dict) -> str:
    return PREFIXE + re.sub(r"[^a-z0-9]+", "_", domaine(c["url"]))[:40]


# ------------------------------------------------------------------ 3) la recherche, en arrière-plan
def chercher() -> dict:
    with _verrou:
        if _etat["actif"]:
            return {"ok": True}
        _etat.update(actif=True, jeton=_etat["jeton"] + 1, phase="lecture", listes=0, essayes=0, total=0, trouves=[], fini=False, message="")
        jeton = _etat["jeton"]
    threading.Thread(target=_boucle, args=(jeton,), daemon=True, name="chercher-ia").start()
    return {"ok": True}


def arreter() -> dict:
    with _verrou:
        _etat.update(actif=False, jeton=_etat["jeton"] + 1, phase="", fini=bool(_etat["trouves"]))
    return {"ok": True}


def _boucle(jeton: int):
    def noter(**k):
        with _verrou:
            if jeton != _etat["jeton"]:
                return False
            _etat.update(k)
            return True
    try:
        services, cites, lues = _rassembler()
        if not lues:
            noter(message="Je n'arrive pas à lire les listes : vérifie ta connexion internet, puis réessaie.")
            return
        libres = [c for c in services if c["sans_cle"]] + cites
        comptes = [c for c in services if not c["sans_cle"] and c["sans_carte"]]
        file = libres[:SANS_CLE_MAX] + comptes[:COMPTES_MAX]
        if not noter(phase="essai", listes=lues, total=len(file)):
            return

        def un(c):
            if jeton != _etat["jeton"]:
                return
            try:
                r = _essayer(c)
            except Exception:
                _core.logger.exception("Recherche d'IA : %s", domaine(c["url"]))
                r = {}
            with _verrou:
                if jeton != _etat["jeton"]:
                    return
                _etat["essayes"] += 1
                if r:
                    f = _identifiant(r)
                    if not (_core.CONFIG.get("passerelle_decouverts") or {}).get(f):
                        _inscrire(f, _fiche(r))
                    _etat["trouves"].append(f)
        with ThreadPoolExecutor(EN_MEME_TEMPS) as ex:
            list(ex.map(un, file))
    except Exception:
        _core.logger.exception("Recherche d'IA impossible")
        noter(message="La recherche n'a pas marché. Réessaie.")
    finally:
        noter(actif=False, phase="", fini=True)


# ------------------------------------------------------------------ 4) un service trouvé devient un service comme les autres
_AIDES = {
    (True, False): "Trouvée et essayée par HAPPY. Ni compte ni clé.",
    (True, True): "Trouvée et essayée par HAPPY. Ni compte ni clé. Attention : tes demandes peuvent être gardées.",
    (False, False): "Trouvée par HAPPY. Compte gratuit, sans carte.",
    (False, True): "Trouvée par HAPPY. Compte gratuit, sans carte. Attention : tes demandes peuvent être gardées.",
}


def _fiche(c: dict) -> dict:
    return {"nom": c["nom"], "url": c["url"], "page": c["page"], "sans_cle": c["sans_cle"], "garde": c["garde"], "modele": c.get("modele", "")}


def _valide(f: str, x) -> bool:
    return (isinstance(x, dict) and bool(re.fullmatch(PREFIXE + r"[a-z0-9_]{2,40}", f)) and bool(_texte(x.get("nom"), 40))
            and all(re.fullmatch(r"https://[^\s\"'<>{}]{4,190}", str(x.get(k) or "")) for k in ("url", "page")))


def _inscrire(f: str, x: dict):
    if not _valide(f, x):
        return
    sans_cle, modele = bool(x.get("sans_cle")), _texte(x.get("modele"), 120)
    info = {"nom": _texte(x["nom"], 40), "url": x["url"].rstrip("/"), "cle_url": x["page"], "aide": _AIDES[(sans_cle, bool(x.get("garde")))],
            "preferes": ["^" + re.escape(modele) + "$"] if modele else [], "exclus": (), "decouvert": True, "passerelle_seulement": True,
            "domaine": domaine(x["url"]), "fiche": dict(x), "entetes": {"User-Agent": "HAPPY"}, "filtre_modeles": _modeles}
    if sans_cle:
        info.update(sans_cle=True, cle_facultative=True, pause_quota_s=120, modeles_fixes=[modele] if modele else [], modeles_liste=True)
    _four.FOURNISSEURS[f] = info


def garder(f: str, oui: bool):
    """Retient (ou oublie) un service trouvé, quand il est connecté (ou déconnecté)."""
    info = _four.FOURNISSEURS.get(f) or {}
    if not info.get("decouvert"):
        return
    d = dict(_core.CONFIG.get("passerelle_decouverts") or {})
    if oui:
        d[f] = info["fiche"]
    else:
        d.pop(f, None)
    _core.CONFIG["passerelle_decouverts"] = d


def etat() -> dict:
    with _verrou:
        e = dict(_etat, trouves=list(_etat["trouves"]))
    e.pop("jeton")
    pg = _four.PASSERELLE
    libres = [f for f in e.pop("trouves") if f in _four.FOURNISSEURS]
    e["nouveaux"] = [{"id": f, "nom": i["nom"], "domaine": i["domaine"], "garde": bool(i["fiche"].get("garde"))}
                     for f in libres for i in (_four.FOURNISSEURS[f],) if i.get("sans_cle") and not pg.connecte(f)]
    e["avec_compte"] = sum(1 for f in libres if not _four.FOURNISSEURS[f].get("sans_cle") and not pg.connecte(f))
    e["ajoutes"] = sum(1 for f in libres if pg.connecte(f))
    return e


def ajouter() -> dict:
    """L'utilisateur accepte les services sans compte qui viennent d'être trouvés : HAPPY les connecte tous."""
    pg = _four.PASSERELLE
    ids = [x["id"] for x in etat()["nouveaux"]]
    if not ids:
        return {"ok": False, "message": "Rien à ajouter pour l'instant."}
    with ThreadPoolExecutor(4) as ex:
        n = sum(bool(r.get("ok")) for r in ex.map(pg.connecter, ids))
    if not n:
        return {"ok": False, "message": "Ces services ne répondent plus. Relance une recherche dans quelques minutes."}
    return {"ok": True, "message": "C'est fait : HAPPY peut s'en servir dès maintenant."}


def enregistrer(core):
    """Au démarrage : les services trouvés et connectés lors d'une session précédente."""
    global _core
    _core = core
    d = core.CONFIG.setdefault("passerelle_decouverts", {})
    for f, x in (d.items() if isinstance(d, dict) else ()):
        if not (isinstance(x, dict) and domaine(str(x.get("url") or "")) in ECARTES):     # écarté depuis : HAPPY ne s'en sert plus
            _inscrire(str(f), x)
