"""
H.A.P.P.Y. -- LES CLÉS DES RÉGLAGES, HORS DE config.json
====================================================================================
Avant, config.json gardait en clair la clé Groq, le mot de passe des mails, les jetons Telegram, Discord,
Instagram, Home Assistant… Maintenant ils sont dans le coffre (happy_coffre), chiffré par ton compte Windows.

    * rien ne change pour les modules : ils lisent et écrivent toujours CONFIG["telegram_jeton"]. Seul le passage
      sur le disque change : `pour_le_disque` range les secrets au coffre et vide leur place dans config.json,
      `reunir` les remet en mémoire au démarrage ;
    * au premier lancement, les clés déjà enregistrées sont déplacées toutes seules : rien à ressaisir ;
    * une clé n'est retirée de config.json qu'après avoir été RELUE dans le coffre. Si le coffre refuse, elle reste où
      elle était, et le journal le dit (sans jamais écrire la clé) ;
    * une clé écrite à la main dans config.json marche toujours : elle est rangée au prochain enregistrement ;
    * une clé vidée dans les réglages (« Déconnecter ») est effacée du coffre.
"""
import json
import re
import threading
import urllib.parse

import happy_coffre

PREFIXE = "config."
CLES = ("cle_api_groq", "secours_cle", "applis_openrouter_cle",                       # IA
        "tavily_api_cle", "brave_api_cle",                                            # recherche web
        "mail_mot_de_passe", "telegram_jeton", "discord_jeton", "instagram_jeton",    # messages
        "ha_jeton", "google_client_secret", "porcupine_cle",                          # maison, Google, mot de réveil
        "emploi_ical", "agenda_perso_ical")                                           # liens privés : qui a le lien lit l'agenda
# Un réglage ajouté plus tard et nommé comme un secret est protégé d'office, même si on oublie la liste ci-dessus.
_RE_SECRET = re.compile(r"(?:^|_)(?:cle|jeton|token|secret|mdp|mot_de_passe|password|ical)$|^cle_api_")
_RE_NOM = re.compile(r"[a-z0-9_]{1,33}")               # ce que le coffre accepte comme nom, préfixe compris

_verrou = threading.RLock()
_ranges = {}                                           # ce que le coffre contient, tel que lu ou écrit la dernière fois
_restes = []                                           # réglages dont la clé était en clair dans le config.json lu


def est_secret(cle) -> bool:
    cle = str(cle)
    return bool(_RE_NOM.fullmatch(cle)) and (cle in CLES or bool(_RE_SECRET.search(cle)))


def en_clair(config: dict) -> list:
    """Les secrets écrits en clair dans ce contenu de config.json."""
    return sorted(k for k, v in config.items() if est_secret(k) and isinstance(v, str) and v)


def reunir(config: dict) -> dict:
    """Remet dans `config` (lu sur le disque) les secrets du coffre. Un secret encore écrit dans config.json l'emporte :
    il vient d'une version d'avant, d'une vieille sauvegarde ou de ta main, et sera rangé au prochain enregistrement."""
    with _verrou:
        _restes[:] = en_clair(config)
        _ranges.clear()
        for nom, valeur in happy_coffre.lire_plusieurs(PREFIXE).items():
            cle = nom[len(PREFIXE):]
            _ranges[cle] = valeur
            if not config.get(cle):
                config[cle] = valeur
    return config


def restes() -> list:
    """Les réglages dont la clé était encore écrite en clair dans le dernier config.json lu."""
    return list(_restes)


def _ranger(changes: dict) -> set:
    """Range ces réglages au coffre. Renvoie ceux dont la valeur n'y est pas : leur clé doit rester où elle était."""
    rates = {n[len(PREFIXE):] for n in happy_coffre.ranger({PREFIXE + k: v for k, v in changes.items()})}
    for k, v in changes.items():
        if k not in rates:
            if v:
                _ranges[k] = v
            else:
                _ranges.pop(k, None)
    return rates


def pour_le_disque(config: dict) -> dict:
    """Copie de `config` à écrire dans config.json : les secrets sont au coffre, leur place est vide."""
    copie = dict(config)
    with _verrou:
        voulus = {k: v for k, v in copie.items() if est_secret(k) and isinstance(v, str)}
        changes = {k: v for k, v in voulus.items() if v != _ranges.get(k, "")}
        changes.update({k: "" for k in _ranges if k not in voulus})        # réglage supprimé : le secret part aussi
        rates = _ranger(changes) if changes else set()
    for k in voulus:
        if k not in rates:
            copie[k] = ""
    return copie


def vider(contenu: bytes) -> tuple:
    """(config.json sans ses secrets, {réglage: secret retiré}) : pour les sauvegardes. Lève ValueError si le contenu
    n'est pas un config.json lisible (on ne peut alors rien promettre sur ce qu'il contient)."""
    config = json.loads(contenu.decode("utf-8"))
    if not isinstance(config, dict):
        raise ValueError("config.json inattendu")
    secrets = {k: config[k] for k in en_clair(config)}
    if secrets:
        contenu = json.dumps({**config, **{k: "" for k in secrets}}, ensure_ascii=False, indent=2).encode("utf-8")
    return contenu, secrets


# ------------------------------------------------------------------ outils MCP (mcp.json)
RE_REPERE = re.compile(r"coffre:(mcp\.[0-9a-f]{24})")                     # écrit à la place d'une clé rangée au coffre
_OPTION = r"--?[\w-]*(?:key|token|secret|password|passwd|cle|jeton)"
_RE_OPTION, _RE_OPTION_COLLEE = re.compile(_OPTION, re.I), re.compile(f"({_OPTION}=)(.+)", re.I)
_RE_FORME_CLE = re.compile(r"(?:sk[-_]|rk_|gsk_|gh[a-z]_|github_pat_|glpat-|xox[a-z]-|ntn_|secret_|AIza|AQ\.|nvapi-|tvly-)\S{8,}")


def _adresse_personnelle(url: str) -> bool:
    """Vrai si l'adresse contient de quoi se connecter à ta place (lien Zapier, « ?key=… », identifiants)."""
    try:
        u = urllib.parse.urlparse(url)
        return bool(u.query or u.username or u.password
                    or any(len(p) >= 16 and re.search(r"\d|[a-z][A-Z]", p) for p in u.path.split("/")))
    except ValueError:
        return True


def _secrets_serveur(cfg: dict):
    """(conteneur, place, début à garder, secret) pour chaque clé dans les réglages d'un serveur MCP."""
    for bloc in (cfg.get("env"), cfg.get("headers")):
        for k, v in (list(bloc.items()) if isinstance(bloc, dict) else ()):
            if isinstance(v, str) and v:
                yield bloc, k, "", v
    if isinstance(cfg.get("url"), str) and (RE_REPERE.search(cfg["url"]) or _adresse_personnelle(cfg["url"])):
        yield cfg, "url", "", cfg["url"]
    args = [a if isinstance(a, str) else "" for a in cfg["args"]] if isinstance(cfg.get("args"), list) else []
    for i, a in enumerate(args):
        collee = _RE_OPTION_COLLEE.fullmatch(a)
        if collee:
            yield cfg["args"], i, collee[1], collee[2]
        elif (RE_REPERE.fullmatch(a) or _RE_FORME_CLE.fullmatch(a)
              or (a and a[0] != "-" and i and _RE_OPTION.fullmatch(args[i - 1]))):
            yield cfg["args"], i, "", a


def secrets_mcp(d: dict):
    """(serveur, (conteneur, place, début à garder, secret)) pour tout un mcp.json ; un repère du coffre compte aussi."""
    serveurs = d.get("mcpServers")
    for nom, cfg in (serveurs.items() if isinstance(serveurs, dict) else ()):
        if isinstance(cfg, dict):
            for s in _secrets_serveur(cfg):
                yield str(nom), s


def vider_mcp(contenu: bytes) -> tuple:
    """Comme `vider`, pour mcp.json : la liste des serveurs reste, leurs clés écrites en clair partent."""
    d = json.loads(contenu.decode("utf-8"))
    if not isinstance(d, dict):
        raise ValueError("mcp.json inattendu")
    secrets = {}
    for n, (nom, (conteneur, place, debut, valeur)) in enumerate(secrets_mcp(d)):
        if not RE_REPERE.search(valeur):
            secrets[f"{nom}.{n}"] = valeur
            conteneur[place] = debut
    if secrets:
        contenu = json.dumps(d, ensure_ascii=False, indent=2).encode("utf-8")
    return contenu, secrets


def reprendre(secrets: dict):
    """Range au coffre les clés retrouvées dans une sauvegarde restaurée."""
    with _verrou:
        _ranger({k: str(v) for k, v in secrets.items() if est_secret(k) and v})


def illisibles() -> list:
    """Les réglages dont la clé a été chiffrée ailleurs (dossier copié depuis un autre PC) : à reconnecter."""
    return [n[len(PREFIXE):] for n in happy_coffre.illisibles(PREFIXE)]
