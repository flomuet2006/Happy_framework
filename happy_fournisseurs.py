"""
H.A.P.P.Y. 6.0 -- LE CERVEAU DE SECOURS (un 2e fournisseur d'IA en ligne)
============================================================================
Groq est rapide et gratuit, mais il lui arrive d'être saturé, en panne, ou de retirer un modèle.
HAPPY essaie le moteur principal et les fournisseurs de secours configurés selon leur état :

    moteur principal -> autres fournisseurs disponibles

Fournisseurs proposés (tous ont une offre gratuite et une API « compatible OpenAI ») :
    * Mistral (France)      -- console.mistral.ai          -- modèles « -latest » : ne disparaissent pas
    * Google Gemini         -- aistudio.google.com/apikey  -- « gemini-flash-latest »
    * OpenRouter            -- openrouter.ai/keys          -- des dizaines de modèles « :free »
   
Aucune dépendance en plus : un petit client HTTP (requests) qui parle le format OpenAI et renvoie des objets
qui se lisent exactement comme ceux du SDK Groq (choices[0].message.content, tool_calls, flux delta...).
Le modèle de secours s'écrit « secours:<modèle> » partout dans HAPPY (traces, tableau de santé).
Sécurité : la clé reste au coffre de ce PC ; rien n'est appelé tant que tu n'as pas mis de clé ; le contenu
des réponses est traité exactement comme celui de Groq (mêmes outils, mêmes contrôles).
"""
import json
import re
import threading
import time
from collections import deque
from types import SimpleNamespace as NS

import requests

import happy_compteur

PREFIXE = "secours:"
GRATUIT = (":free", "/free")            # fin du nom d'un modèle gratuit (OpenRouter, Kilo...)
DELAI_S = 30

FOURNISSEURS = {
    "mistral": {
        "nom": "Mistral", "url": "https://api.mistral.ai/v1", "cle_url": "https://console.mistral.ai/api-keys",
        "aide": "Français. Compte gratuit (offre « Experiment »), vérification par téléphone.",
        "preferes": [r"^mistral-medium-latest$", r"^mistral-small-latest$", r"^mistral-large-latest$", r"^mistral-medium", r"^mistral-small"],
        "exclus": ("embed", "moderation", "ocr", "codestral", "pixtral", "voxtral", "saba"),
        "ids_courts": True,          # Mistral exige des identifiants d'appel d'outil de 9 caractères [a-zA-Z0-9]
    },
    "gemini": {
        "nom": "Google Gemini", "url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "cle_url": "https://aistudio.google.com/apikey",
        "aide": "Avec ton compte Google. Gratuit, avec des limites par minute et par jour.",
        "preferes": [r"gemini-flash-latest$", r"gemini-[\d.]+-flash$", r"gemini-flash-lite-latest$", r"gemini-[\d.]+-flash"],
        "exclus": ("embedding", "aqa", "imagen", "tts", "image", "live", "native-audio", "learnlm", "gemma"),
    },
    "openrouter": {
        "nom": "OpenRouter", "url": "https://openrouter.ai/api/v1", "cle_url": "https://openrouter.ai/keys",
        "aide": "Compte gratuit, un clic sur « Authorize » suffit. Limite par jour.",
        "preferes": [r":free$"], "exclus": (), "gratuits_seulement": True,
        "entetes": {"X-Title": "HAPPY"},
    },
    # ---- 7.2 : plus de services gratuits (vérifiés sur la doc de chaque service en décembre 2026 ; le test de connexion
    #      de HAPPY (appel AVEC outil) reste le juge final : un service qui ne passe pas n'est simplement pas connecté).
    "nvidia": {
        "nom": "NVIDIA", "url": "https://integrate.api.nvidia.com/v1", "cle_url": "https://build.nvidia.com/settings/api-keys",
        "aide": "Compte gratuit (vérification par SMS). Crédits limités. Serveurs aux États-Unis.",
        # Le catalogue change tous les mois et des modèles listés ne répondent plus : des familles, pas des numéros, essayées ensemble.
        "preferes": [r"nemotron-[\d.]+-lightning", r"gpt-oss", r"nemotron-[\d.]+-super", r"qwen", r"glm-.*flash", r"deepseek.*flash",
                     r"minimax", r"nemotron-[\d.]+-ultra", r"kimi", r"gemma-\d+-(?:2|3)\d?b", r"glm", r"step"],
        "essais_ensemble": True,
        "exclus": ("starcoder", "gliner", "detector", "calibration", "cosmos", "topic", "decision", "decider", "voicechat", "diffusion",
                   "embed", "rerank", "guard", "safety", "vision", "-vl", "clip", "parse", "retriever", "reward", "riva", "tts", "asr",
                   "stable", "flux", "sdxl", "segment", "translate", "nemoguard", "paligemma", "neva", "kosmos", "fuyu", "bge"),
    },
    "cloudflare": {
        "nom": "Cloudflare Workers AI", "url": "https://api.cloudflare.com/client/v4/accounts/{compte}/ai/v1",
        "cle_url": "https://dash.cloudflare.com/profile/api-tokens",
        "aide": "Compte Cloudflare gratuit (sans carte). Colle ton « Account ID », puis deux-points, puis ton token (permission « Workers AI »), "
                "comme ceci : 1a2b3c4d:le_token. Environ 10 000 « neurons » gratuits par jour.",
        "cle_composee": True, "modeles_fixes": ["@cf/openai/gpt-oss-120b", "@cf/moonshotai/kimi-k2.6",
                                                "@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/mistralai/mistral-small-3.1-24b-instruct"],
        "preferes": [], "exclus": (),
    },
    "cohere": {
        "nom": "Cohere", "url": "https://api.cohere.ai/compatibility/v1", "cle_url": "https://dashboard.cohere.com/api-keys",
        "aide": "Compte gratuit, sans carte. 1 000 demandes par mois, usage non commercial : un dépannage.",
        "modeles_fixes": ["command-a-03-2025", "command-r-plus-08-2024", "command-r7b-12-2024"], "modeles_liste": True,
        "preferes": [r"command-a-plus|command-a\+", r"command-a", r"command-r-plus", r"command-r"],
        "exclus": ("embed", "rerank", "vision", "translate", "audio", "arabic", "light", "nightly"),
    },
    "zai": {
        "nom": "Z.ai (GLM)", "url": "https://api.z.ai/api/paas/v4", "cle_url": "https://z.ai/manage-apikey/apikey-list",
        "aide": "Compte gratuit. Seuls les modèles « Flash » sont gratuits. Serveurs hors d'Europe (Chine).",
        "seulement": r"flash", "preferes": [r"glm-4\.\d+-flash$", r"glm-.*flash$", r"flash"],
        "exclus": ("embed", "cogview", "cogvideo", "glm-4v", "4.5v", "ocr", "asr", "tts", "image", "video", "air"),
        "modeles_fixes": ["glm-4.7-flash", "glm-4.5-flash"], "modeles_liste": True,
    },
    "ollamacloud": {
        "nom": "Ollama Cloud", "url": "https://ollama.com/v1", "cle_url": "https://ollama.com/settings/keys",
        "aide": "Compte gratuit. Forfait léger : un seul modèle à la fois, calculé sur leurs serveurs.",
        "preferes": [r"gpt-oss:120b", r"gpt-oss", r"deepseek", r"kimi", r"glm", r"gemma", r"ministral|mistral"],
        "exclus": ("embed", "-vl", "vision", "ocr", "coder"),
        "modeles_fixes": ["gpt-oss:120b", "gpt-oss:20b"], "modeles_liste": True,
    },
    "deepseek": {
        "nom": "DeepSeek", "url": "https://api.deepseek.com/v1", "cle_url": "https://platform.deepseek.com/api_keys",
        "aide": "Compte gratuit, jetons offerts à l'inscription, ensuite payant. Serveurs hors d'Europe (Chine).",
        "preferes": [r"^deepseek-chat$", r"flash", r"^deepseek-v\d", r"^deepseek"], "exclus": ("embed",),
        "modeles_fixes": ["deepseek-chat"], "modeles_liste": True,
    },
    # ---- 10.3 : services ajoutés (offres vérifiées en décembre 2026). `sans_cle` : ni compte ni clé, un clic suffit.
    "vaaya": {
        "nom": "Vaaya", "url": "https://vaaya.ai/api/llm/v1", "cle_url": "https://vaaya.ai/free-llm-api/key",
        "aide": "200 000 jetons gratuits par jour, sans carte. Il faut un compte GitHub qui a plus de 90 jours. Serveurs hors d'Europe.",
        "connexion": "À toi : connecte-toi dans la fenêtre avec GitHub, pas avec Google. Il faut un compte GitHub de plus de 90 jours. Je fais la suite.",
        "gratuits_seulement": True, "preferes": [r"gpt-oss-120b", r"deepseek", r"gemma"], "exclus": ("embed",),
        "modeles_fixes": ["openai/gpt-oss-120b:free", "deepseek/deepseek-v4.1-flash:free"], "modeles_liste": True,
    },
    "runcrate": {
        "nom": "Runcrate", "url": "https://api.runcrate.ai/v1", "cle_url": "https://www.runcrate.ai/dashboard/api-keys",
        "aide": "Gratuit chaque semaine, sans carte si tu te connectes avec GitHub (compte de plus de 30 jours). Serveurs aux États-Unis.",
        "connexion": "À toi : connecte-toi dans la fenêtre avec GitHub, pas avec Google (il demanderait une carte). Il faut un compte GitHub de plus de 30 jours. Je fais la suite.",
        "modeles_fixes": ["openai/gpt-oss-120b", "Qwen/Qwen3.8-Flash"], "preferes": [], "exclus": (),
    },
    "clod": {
        "nom": "CLōD", "url": "https://api.clod.io/v1", "cle_url": "https://app.clod.io",
        "aide": "50 demandes gratuites par jour, sans carte : un dépannage. Serveurs hors d'Europe.",
        "modeles_fixes": ["clod/gemma-4-31b-it", "clod/qwen3p5-9b", "clod/trinity-mini"], "preferes": [], "exclus": (),
    },
    "apisfree": {
        "nom": "APIsFreeLLM", "url": "https://api.apisfreellm.com/v1", "cle_url": "https://apisfreellm.com/",
        "aide": "Ni compte ni clé, 10 000 demandes par jour. Le service note l'heure et l'adresse IP de chaque demande : n'y mets rien de confidentiel.",
        "modeles_fixes": ["free-ai"], "preferes": [], "exclus": (), "sans_cle": True, "cle_facultative": True, "pause_quota_s": 60,
    },
    "vireonix": {
        "nom": "Vireonix", "url": "https://vireonix.ai/v1", "cle_url": "https://vireonix.ai/",
        "aide": "Ni compte ni clé, avec une limite par heure. Tes demandes passent par d'autres services : n'y mets rien de confidentiel.",
        "modeles_fixes": ["auto"], "preferes": [], "exclus": (), "sans_cle": True, "cle_facultative": True, "pause_quota_s": 900,
    },
    "kilo": {
        "nom": "Kilo", "url": "https://ai-gateway.kilo.ai/api/v1", "cle_url": "https://kilo.ai/docs/gateway/authentication",
        "aide": "Ni compte ni clé, environ 200 demandes par heure. Attention : tes demandes peuvent être enregistrées par le service qui répond.",
        "gratuits_seulement": True, "preferes": [r"^kilo-auto/free$", r"nemotron.*super", r"nemotron"],
        "exclus": ("embed", "safety", "guard", "image", "audio"),
        "modeles_fixes": ["kilo-auto/free"], "modeles_liste": True,
        "sans_cle": True, "cle_facultative": True, "pause_quota_s": 900,
    },
    # 7.1 : routeur local 9router (github.com/decolua/9router, MIT) si l'utilisateur en a déjà un sur son PC.
    # Réservé à la passerelle (happy_passerelle.py) : absent de la liste du « cerveau de secours » historique.
    "9router": {
        "nom": "9router (sur ce PC)", "url": "http://127.0.0.1:20128/v1", "cle_url": "http://127.0.0.1:20128",
        "aide": "9router est déjà lancé sur ce PC : HAPPY lui envoie les demandes, c'est lui qui choisit le service.",
        "preferes": [], "exclus": (), "passerelle_seulement": True, "cle_facultative": True,
    },
}
# Paramètres compris par tous ces fournisseurs (les options propres à Groq sont retirées).
_PARAMS_OK = {"tools", "tool_choice", "max_tokens", "temperature", "top_p", "stop", "stream", "response_format", "seed"}

_core = None
_verrou = threading.Lock()
SANTE = {"appels": 0, "erreurs": 0, "derniere_ms": 0, "ms": deque(maxlen=30), "dernier_ok": 0.0,
         "derniere_erreur": "", "derniere_erreur_t": 0.0}


class ErreurSecours(Exception):
    """Erreur HTTP du fournisseur : status_code et message lisibles par classer_erreur_ia()."""
    def __init__(self, message, status_code=0, motif=""):
        super().__init__(message)
        self.status_code = status_code
        self.motif = motif                 # code donné par le service (« human_check_required »), quand il y en a un


# ------------------------------------------------------------------ réglages
def _cfg(cle, defaut=None):
    return _core.CONFIG.get(cle, defaut) if _core else defaut


def fournisseur() -> str:
    f = str(_cfg("secours_fournisseur", "") or "")
    return f if f in FOURNISSEURS else ""


PASSERELLE = None            # 7.1 : module happy_passerelle (branché par happy_passerelle.enregistrer)


def libelle() -> str:
    if PASSERELLE is not None and PASSERELLE.pret():
        return PASSERELLE.nom_actif()
    f = fournisseur()
    return FOURNISSEURS[f]["nom"] if f else "aucun"


def _pret_ancien() -> bool:
    """Un fournisseur, une clé et un modèle, et le secours est activé (réglage historique)."""
    return bool(fournisseur() and _cfg("secours_cle") and _cfg("secours_modele") and _cfg("secours_actif", True))


def pret() -> bool:
    """Un secours répond : le réglage historique OU au moins un service connecté dans la passerelle."""
    return _pret_ancien() or bool(PASSERELLE is not None and PASSERELLE.pret())


def est_secours(modele: str) -> bool:
    return isinstance(modele, str) and modele.startswith(PREFIXE)


def nom(modele: str = "") -> str:
    return PREFIXE + (modele or str(_cfg("secours_modele", "") or ""))


# ------------------------------------------------------------------ conversion des réponses
def _objet(x):
    """dict JSON -> objets à attributs (comme le SDK), récursivement."""
    if isinstance(x, dict):
        return NS(**{k: _objet(v) for k, v in x.items()})
    if isinstance(x, list):
        return [_objet(v) for v in x]
    return x


def _arguments_en_texte(d):
    """Certains fournisseurs renvoient les arguments d'un outil en objet JSON au lieu d'une chaîne :
    on les remet en chaîne AVANT la conversion en objets (comme le SDK, que HAPPY lit avec json.loads)."""
    for c in (d.get("choices") or []) if isinstance(d, dict) else []:
        m = c.get("message") or c.get("delta") or {}
        for t in m.get("tool_calls") or []:
            f = t.get("function") if isinstance(t, dict) else None
            if isinstance(f, dict) and isinstance(f.get("arguments"), (dict, list)):
                f["arguments"] = json.dumps(f["arguments"], ensure_ascii=False)
    return d


def _completer_reponse(r):
    """Garantit les attributs que HAPPY lit, même si le fournisseur les omet."""
    for c in getattr(r, "choices", None) or []:
        m = getattr(c, "message", None) or getattr(c, "delta", None)
        if m is None:
            continue
        for a in ("content", "tool_calls", "role"):
            if not hasattr(m, a):
                setattr(m, a, None)
        for i, t in enumerate(getattr(m, "tool_calls", None) or []):
            if not hasattr(t, "index"):
                t.index = i
            if not hasattr(t, "id"):
                t.id = None
            if not hasattr(t, "type"):
                t.type = "function"
            f = getattr(t, "function", None)
            if f is not None:
                for a in ("name", "arguments"):
                    if not hasattr(f, a):
                        setattr(f, a, None)
        if not hasattr(c, "finish_reason"):
            c.finish_reason = None
    if not hasattr(r, "usage"):
        r.usage = None
    return r


# ------------------------------------------------------------------ préparation des messages
def _vers_dict(m):
    if isinstance(m, dict):
        return dict(m)
    for meth in ("model_dump", "dict"):
        f = getattr(m, meth, None)
        if callable(f):
            try:
                return f(exclude_none=True)
            except TypeError:
                return f()
    if isinstance(m, NS):
        return json.loads(json.dumps(m, default=lambda o: vars(o)))
    return {"role": getattr(m, "role", "user"), "content": getattr(m, "content", "")}


def _id_court(ident: str, table: dict) -> str:
    """Même identifiant d'origine -> même identifiant court (l'appel et sa réponse restent liés)."""
    if ident not in table:
        table[ident] = "c%08d" % (len(table) + 1)          # 9 caractères alphanumériques, uniques
    return table[ident]


def preparer_messages(messages, ids_courts=False) -> list:
    """Messages au format OpenAI strict : champs inconnus retirés, contenus None -> "", identifiants d'outils
    compatibles (Mistral). Les objets du SDK Groq dans l'historique sont convertis."""
    sortie, table = [], {}
    for brut in messages or []:
        m = _vers_dict(brut)
        role = m.get("role") or "user"
        propre = {"role": role}
        contenu = m.get("content")
        propre["content"] = contenu if contenu is not None else ""
        if role == "assistant" and m.get("tool_calls"):
            appels = []
            for t in m["tool_calls"]:
                t = _vers_dict(t)
                f = _vers_dict(t.get("function") or {})
                ident = str(t.get("id") or "")
                appels.append({"id": _id_court(ident, table) if ids_courts else ident, "type": "function",
                               "function": {"name": f.get("name", ""), "arguments": f.get("arguments") or "{}"}})
            propre["tool_calls"] = appels
        if role == "tool":
            ident = str(m.get("tool_call_id") or "")
            propre["tool_call_id"] = _id_court(ident, table) if ids_courts else ident
            if m.get("name"):
                propre["name"] = m["name"]
        sortie.append(propre)
    return sortie


# ------------------------------------------------------------------ appels HTTP
def _compte_jeton(f: str, cle: str):
    """Cloudflare : la clé collée est « identifiant_du_compte:jeton ». Pour les autres services : (« », clé)."""
    if FOURNISSEURS.get(f, {}).get("cle_composee") and ":" in (cle or ""):
        compte, jeton = cle.split(":", 1)
        return compte.strip(), jeton.strip()
    return "", (cle or "").strip()


def _base(f: str, cle: str = "") -> str:
    """Adresse de base du service (celle de Cloudflare contient l'identifiant du compte)."""
    url = FOURNISSEURS[f]["url"]
    return url.replace("{compte}", _compte_jeton(f, cle)[0]) if "{compte}" in url else url


def verifier_cle(f: str, cle: str) -> str:
    """Phrase d'aide si la clé collée n'a visiblement pas le bon format (sinon « »)."""
    if FOURNISSEURS.get(f, {}).get("cle_composee") and not all(_compte_jeton(f, cle)):
        return "Colle ton Account ID, puis deux-points, puis ton token : 1a2b3c4d:le_token (les deux se trouvent sur ton tableau de bord Cloudflare)."
    return ""


def _entetes(f: str, cle: str) -> dict:
    h = {"Content-Type": "application/json"}
    jeton = _compte_jeton(f, cle)[1]
    if jeton:
        h["Authorization"] = "Bearer " + jeton
    h.update(FOURNISSEURS[f].get("entetes", {}))
    return h


def _erreur_http(r, f: str = "") -> ErreurSecours:
    motif = ""
    try:
        d = r.json()
        err = d[0] if isinstance(d, list) and d else d
        err = err.get("error", err) if isinstance(err, dict) else err
        msg = (err.get("message") or err.get("detail") or err.get("title")) if isinstance(err, dict) else str(err)
        motif = str(err.get("code") or "")[:60] if isinstance(err, dict) else ""
    except ValueError:
        msg = r.text[:300]
    msg = str(msg or r.reason or "erreur")[:400]
    attente = r.headers.get("retry-after")
    if r.status_code == 429 and attente and "try again in" not in msg:
        msg += f" (try again in {attente}s)"
    if r.status_code == 404 and "model" not in msg.lower():
        msg = "model not found: " + msg
    return ErreurSecours(f"{FOURNISSEURS.get(f or fournisseur(), {}).get('nom', 'Secours')} : {msg}", r.status_code, motif)


class _Flux:
    """Flux SSE « data: {...} » -> paquets avec choices[0].delta (comme le SDK Groq)."""

    def __init__(self, reponse):
        self._r = reponse
        self.usage = None

    def __iter__(self):
        try:
            # Octets bruts décodés en UTF-8 : avec decode_unicode=True, `requests` suppose du latin-1 pour un
            # « text/event-stream » sans charset (Gemini…) et « é » devenait « Ã© » dans les réponses.
            for brut in self._r.iter_lines():
                ligne = brut.decode("utf-8", "replace") if isinstance(brut, bytes) else brut
                if not ligne or not ligne.startswith("data:"):
                    continue
                donnee = ligne[5:].strip()
                if donnee == "[DONE]":
                    break
                try:
                    paquet = _completer_reponse(_objet(_arguments_en_texte(json.loads(donnee))))
                except ValueError:
                    continue
                if getattr(paquet, "usage", None):
                    self.usage = paquet.usage
                if not getattr(paquet, "choices", None):
                    continue
                yield paquet
        finally:
            self.close()

    def close(self):
        try:
            self._r.close()
        except Exception:
            pass


def _noter(ok: bool, debut: float, erreur: str = ""):
    ms = int((time.time() - debut) * 1000)
    with _verrou:
        SANTE["appels"] += 1
        SANTE["derniere_ms"] = ms
        if ok:
            SANTE["ms"].append(ms)
            SANTE["dernier_ok"] = time.time()
        else:
            SANTE["erreurs"] += 1
            SANTE["derniere_erreur"], SANTE["derniere_erreur_t"] = erreur[:200], time.time()


def completion_vers(f: str, cle: str, modele: str, messages, delai: float = 0, **params):
    """Appel de chat (stream ou non) chez le fournisseur `f` avec la clé `cle` (7.1 : sert aussi la passerelle)."""
    if f not in FOURNISSEURS or (not cle and not FOURNISSEURS[f].get("cle_facultative")):
        raise ErreurSecours("Aucun fournisseur de secours configuré.", 0)
    modele = modele[len(PREFIXE):] if est_secours(modele) else modele
    corps = {"model": modele, "messages": preparer_messages(messages, FOURNISSEURS[f].get("ids_courts", False))}
    for k, v in params.items():
        if k in _PARAMS_OK and v is not None:
            corps[k] = v
    if not corps.get("tools"):
        corps.pop("tools", None)
        corps.pop("tool_choice", None)
    debut = time.time()
    decouvert = FOURNISSEURS[f].get("decouvert")
    if decouvert:                                      # service trouvé sur Internet : son adresse doit rester publique
        import happy_ia_decouverte
        if not happy_ia_decouverte.adresse_sure(_base(f, cle)):
            raise ErreurSecours(f"Connexion impossible à {FOURNISSEURS[f]['nom']} (connection error)", 0)
    try:
        r = requests.post(_base(f, cle) + "/chat/completions", headers=_entetes(f, cle), json=corps,
                          timeout=delai or DELAI_S, stream=bool(corps.get("stream")),
                          **({"allow_redirects": False} if decouvert else {}))
    except requests.RequestException as e:
        _noter(False, debut, str(e))
        erreur = ErreurSecours(f"Connexion impossible à {FOURNISSEURS[f]['nom']} (connection error) : {type(e).__name__}", 0)
        happy_compteur.echec(f, modele, debut, erreur)
        raise erreur from e
    if r.status_code >= (300 if decouvert else 400):
        e = _erreur_http(r, f)
        _noter(False, debut, str(e))
        happy_compteur.echec(f, modele, debut, e)
        raise e
    _noter(True, debut)
    if corps.get("stream"):
        return happy_compteur.reussite(f, modele, debut, _Flux(r), corps["messages"], corps.get("tools"), flux=True)
    return happy_compteur.reussite(f, modele, debut, _completer_reponse(_objet(_arguments_en_texte(r.json()))),
                                   corps["messages"], corps.get("tools"))


def completion(modele: str, messages, **params):
    """Appel de chat chez le « secours ». 7.1 : si la passerelle a des services connectés, c'est elle qui répond
    (bascule de l'un à l'autre) ; s'ils sont tous en pause, on retombe sur le secours historique s'il existe."""
    pg = PASSERELLE
    prem = str(_cfg("ia_principale", "") or "")
    if prem and prem == fournisseur() and _pret_ancien() and not (pg is not None and pg.connecte(prem)):
        return completion_vers(prem, str(_cfg("secours_cle", "") or ""), modele, messages, **params)
    if pg is not None and pg.pret():
        try:
            return pg.completion(messages, premier=prem, **params)
        except pg.ToutEnPause:
            if not _pret_ancien():
                raise
    return completion_vers(fournisseur(), str(_cfg("secours_cle", "") or ""), modele, messages, **params)


# ------------------------------------------------------------------ modèles
def lister_modeles(f: str = "", cle: str = "") -> list:
    f = f or fournisseur()
    cle = cle or str(_cfg("secours_cle", "") or "")
    info = FOURNISSEURS[f]
    fixes = list(info.get("modeles_fixes") or [])
    if fixes and not info.get("modeles_liste"):
        return fixes                                   # ce service ne donne pas sa liste : on connaît ses modèles
    try:
        r = requests.get(_base(f, cle) + "/models", headers=_entetes(f, cle), timeout=15,
                         **({"allow_redirects": False} if info.get("decouvert") else {}))
        if r.status_code >= (300 if info.get("decouvert") else 400):
            raise _erreur_http(r, f)
        donnees = r.json()
    except Exception:
        if fixes:
            return fixes                               # liste indisponible : on essaie les modèles connus (le test dira lesquels marchent)
        raise
    if info.get("filtre_modeles"):
        return info["filtre_modeles"](donnees) or fixes
    donnees = donnees.get("data", donnees.get("models", [])) if isinstance(donnees, dict) else donnees
    ids = []
    for m in donnees or []:
        ident = str(m.get("id") or m.get("name") or "") if isinstance(m, dict) else str(m)
        ident = ident[len("models/"):] if ident.startswith("models/") else ident
        if not ident or any(x in ident.lower() for x in info.get("exclus", ())):
            continue
        if info.get("gratuits_seulement") and not ident.endswith(GRATUIT):
            continue
        if info.get("seulement") and not re.search(info["seulement"], ident):
            continue                                   # ex. Z.ai : seuls les modèles « flash » sont gratuits
        params = m.get("supported_parameters") if isinstance(m, dict) else None
        if params is not None and "tools" not in params:           # (OpenRouter dit lesquels gèrent les outils)
            continue
        ids.append(ident)
    return ids or fixes


def classer(f: str, ids: list) -> list:
    """Les modèles du meilleur au moins bon pour HAPPY (alias « -latest » d'abord : ils ne sont jamais retirés)."""
    ordre = []
    for motif in FOURNISSEURS[f].get("preferes", []):
        ordre += sorted([m for m in ids if re.search(motif, m) and m not in ordre], key=lambda m: (len(m), m))
    return ordre + [m for m in ids if m not in ordre]


# Un essai de la taille d'une vraie demande de HAPPY (consignes + outils). Une phrase courte ne prouve rien : OVHcloud sans clé
# répond à « Dis ok. » et refuse tout ce qui dépasse 1 000 caractères.
CONSIGNES_ESSAI = "Tu es un assistant. Réponds en français, simplement.\n" + "\n".join(
    f"Règle {i} : reste bref, n'invente rien, et sers-toi d'un outil quand il y en a un pour la demande." for i in range(1, 101))


def tester(modele: str = ""):
    """Appel minimal AVEC outil (HAPPY en dépend). Relève une exception si le modèle ne convient pas."""
    outil = [{"type": "function", "function": {"name": "test", "description": "test",
                                                "parameters": {"type": "object", "properties": {}}}}]
    return completion_vers(fournisseur(), str(_cfg("secours_cle", "") or ""), modele or str(_cfg("secours_modele", "") or ""),
                           [{"role": "user", "content": "Dis ok."}], max_tokens=32, tools=outil, tool_choice="auto")


def configurer(f: str, cle: str = "", modele: str = "") -> dict:
    """Enregistre le fournisseur et la clé, choisit le meilleur modèle qui passe le test, l'adopte."""
    if f not in FOURNISSEURS:
        return {"ok": False, "message": "Fournisseur inconnu."}
    cle = (cle or "").strip() or (str(_cfg("secours_cle", "") or "") if f == fournisseur() else "")
    if not cle:
        return {"ok": False, "message": f"Colle ta clé {FOURNISSEURS[f]['nom']} (lien : {FOURNISSEURS[f]['cle_url']})."}
    ancien = {k: _cfg(k) for k in ("secours_fournisseur", "secours_cle", "secours_modele")}
    _core.CONFIG.update(secours_fournisseur=f, secours_cle=cle)
    try:
        candidats = [modele] if modele else classer(f, lister_modeles(f, cle))[:5]
    except Exception as e:
        _core.CONFIG.update(ancien)
        return {"ok": False, "message": _explication(e)}
    raisons = []
    for m in candidats:
        try:
            tester(m)
        except Exception as e:
            raisons.append(f"{m} : {str(e)[:90]}")
            if getattr(e, "status_code", 0) in (401, 403):
                break
            continue
        _core.CONFIG.update(secours_modele=m, secours_actif=True)
        _core.sauvegarder_config()
        return {"ok": True, "modele": m, "message": f"Secours prêt : {FOURNISSEURS[f]['nom']} · {m} (testé, outils compris)."}
    _core.CONFIG.update(ancien)
    return {"ok": False, "message": "Aucun modèle n'a passé le test. " + " | ".join(raisons[:3])}


# ------------------------------------------------------------------ messages clairs pour l'utilisateur
_MOTS_ABONNEMENT = ("subscription", "billing", "payment", "credit card", "carte de cr", "paid plan", "upgrade your plan")
_ABONNEMENT = {
    "ollamacloud": "Ollama Cloud : ce modèle demande un forfait payant. Le forfait gratuit ne couvre que certains modèles légers : "
                   "HAPPY essaie les autres, et si aucun ne passe, il faudra un forfait Ollama.",
    "mistral": "Mistral demande d'activer son offre gratuite « Experiment » avant d'accepter ta clé : sur console.mistral.ai, "
               "ouvre « Abonnement » (Subscription) et choisis le plan gratuit (vérification par téléphone, sans carte bancaire). "
               "Ta clé marchera ensuite, sans rien changer dans HAPPY.",
}


def est_delai(e) -> bool:
    """Vrai si l'erreur est un simple délai dépassé (le service a été joint mais n'a pas répondu à temps)."""
    c, vus = e, 0
    while c is not None and vus < 5:
        if isinstance(c, requests.Timeout):
            return True
        c, vus = getattr(c, "__cause__", None), vus + 1
    return False


def est_abonnement(e) -> bool:
    """Vrai si le service réclame un abonnement ou un paiement pour cette clé (ce n'est pas une clé fausse)."""
    m = str(e).lower()
    return any(x in m for x in _MOTS_ABONNEMENT)


def compte_a_finir(f: str, e) -> tuple:
    """(phrase, à réessayer) quand la clé est bonne mais que le service attend quelque chose du compte ; sinon ("", False)."""
    code, m, motif = int(getattr(e, "status_code", 0) or 0), str(e).lower(), str(getattr(e, "motif", "") or "")
    if f == "vaaya" and "github" in m and motif != "invalid_api_key":              # « Free models need a one-time GitHub check »
        return "Ta clé est bonne, mais Vaaya veut un compte GitHub de plus de 90 jours : relie-le sur vaaya.ai/free-llm-api/key. Je réessaie tout seul.", True
    if f == "runcrate" and (code == 402 or "github" in m):
        return ("Ta clé est bonne, mais Runcrate n'est gratuit qu'avec un compte GitHub de plus de 30 jours. Avec Google, il demande une carte. "
                "Recommence en te connectant avec GitHub."), False
    if f == "clod" and motif == "human_check_required":
        return "Ta clé est bonne, mais CLōD veut vérifier une fois que tu es humain : fais-le sur app.clod.io. Je réessaie tout seul.", True
    if f == "clod" and code == 402:
        return "Ta clé est bonne, mais CLōD demande un achat pour ce compte en ce moment. Passe ce service.", False
    return "", False


def expliquer(f: str, e) -> str:
    """Phrase claire en français pour une erreur d'un service (clé, abonnement, quota, délai, réseau)."""
    nom = FOURNISSEURS.get(f, {}).get("nom", "Ce service")
    code = int(getattr(e, "status_code", 0) or 0)
    m = str(e).lower()
    if est_abonnement(e):
        return _ABONNEMENT.get(f, f"{nom} demande un abonnement ou un moyen de paiement pour utiliser cette clé : "
                                  "ouvre son site et active l'offre gratuite si elle existe.")
    if est_delai(e):
        return f"{nom} n'a pas répondu à temps (réseau lent ou service surchargé). Réessaie dans un instant : ta clé n'est pas en cause."
    if f == "nvidia" and code == 403:
        return ("NVIDIA refuse les demandes faites avec cette clé (erreur 403). Si ta clé est copiée en entier, c'est ton compte NVIDIA "
                "qui n'a pas encore accès aux modèles : beaucoup de comptes gratuits ont ce souci. Vérifie ton numéro de téléphone sur "
                "build.nvidia.com, sinon écris à help@build.nvidia.com. En attendant, connecte une autre IA.")
    if code in (401, 403) or any(x in m for x in ("invalid api key", "incorrect api key", "unauthorized")):
        return f"{nom} refuse cette clé : vérifie qu'elle est copiée en entier, sans espace."
    if code in (402, 429):
        return f"{nom} a atteint sa limite pour l'instant : réessaie plus tard."
    if code == 0:
        return f"Pas de connexion à {nom} : vérifie ta connexion internet."
    return f"{nom} ne répond pas : {str(e)[:140]}"


def _explication(e) -> str:
    code = getattr(e, "status_code", 0)
    if code in (401, 403):
        return "Clé refusée par le fournisseur : vérifie-la (copie complète, sans espace)."
    if code == 429:
        return "Le fournisseur limite les demandes pour l'instant : réessaie dans une minute."
    return f"Le fournisseur ne répond pas : {str(e)[:160]}"


def maj_modele():
    """Si le modèle de secours a disparu (retiré), HAPPY en reprend un qui passe le test."""
    if not _pret_ancien():
        return
    try:
        ids = lister_modeles()
    except Exception:
        return
    actuel = str(_cfg("secours_modele", ""))
    if actuel in ids:
        return
    r = configurer(fournisseur())
    if r.get("ok") and _core:
        _core.notifier(f"Le modèle de secours {actuel} n'existe plus : je suis passé sur {r['modele']}.", "info")


# ------------------------------------------------------------------ réglages (Mes IA) et santé
def etat() -> dict:
    f = fournisseur()
    ms = sorted(SANTE["ms"])
    return {
        "fournisseurs": [{"id": k, "nom": v["nom"], "cle_url": v["cle_url"], "aide": v["aide"]}
                         for k, v in FOURNISSEURS.items() if not v.get("passerelle_seulement") and not v.get("sans_cle")],
        "fournisseur": f, "nom": libelle(), "modele": str(_cfg("secours_modele", "") or ""),
        "cle": bool(_cfg("secours_cle")), "actif": bool(_cfg("secours_actif", True)), "pret": _pret_ancien(),
        "sante": {"appels": SANTE["appels"], "erreurs": SANTE["erreurs"], "ms": ms[len(ms) // 2] if ms else 0,
                  "dernier_ok": SANTE["dernier_ok"], "derniere_erreur": SANTE["derniere_erreur"],
                  "derniere_erreur_t": SANTE["derniere_erreur_t"]},
    }


def regler(cle: str, valeur=None) -> dict:
    if cle == "configurer":
        v = valeur if isinstance(valeur, dict) else {}
        return configurer(str(v.get("fournisseur", "")), str(v.get("cle", "")), str(v.get("modele", "")))
    if cle == "actif":
        _core.CONFIG["secours_actif"] = bool(valeur)
    elif cle == "retirer":
        _core.CONFIG.update(secours_fournisseur="", secours_cle="", secours_modele="")
    elif cle == "tester":
        debut = time.time()
        try:
            tester()
            return {"ok": True, "message": f"{libelle()} répond en {int((time.time() - debut) * 1000)} ms (outils compris)."}
        except Exception as e:
            return {"ok": False, "message": _explication(e)}
    elif cle == "modeles":
        try:
            return {"ok": True, "liste": classer(fournisseur(), lister_modeles())}
        except Exception as e:
            return {"ok": False, "message": _explication(e)}
    _core.sauvegarder_config()
    return {"ok": True}


def enregistrer(core):
    global _core
    _core = core
    for cle, val in (("secours_fournisseur", ""), ("secours_cle", ""), ("secours_modele", ""), ("secours_actif", True)):
        core.CONFIG.setdefault(cle, val)
