"""
H.A.P.P.Y. -- DIRE UNE PANNE SIMPLEMENT
=======================================
    raison(e)  -> "pas d'accès à Internet", "le site met trop de temps à répondre"... à glisser dans une phrase

Le texte technique (en anglais, avec l'adresse et le nom de la bibliothèque) va dans le journal, jamais à l'écran.
Une phrase écrite par HAPPY (« ce lien ne renvoie pas un calendrier iCal ») est rendue telle quelle.
"""
import logging
import re
import socket
import sys

_RESEAU = re.compile(r"getaddrinfo|name resolution|nameresolution|name or service|max retries|newconnectionerror|connection (?:refused|reset|aborted|error)"
                     r"|network is unreachable|failed to establish|no route to host|winerror 100(?:50|51|53|54|60|61|65)|proxyerror|remotedisconnected", re.I)
_ATTENTE = re.compile(r"timed? ?out|timeout", re.I)
_ILLISIBLE = re.compile(r"expecting (?:value|property|')|no element found|not well-formed|mismatched tag|invalid literal|syntax error|codec can't", re.I)
_TECHNIQUE = re.compile(r"https?connection|object at 0x|\berrno\b|winerror|traceback|exception|for url:|\b(?:error|failed|invalid|cannot|not found|unexpected)\b", re.I)


def raison(e, local: bool = False, maxi: int = 160) -> str:
    """La panne en quelques mots simples. Le détail complet part dans le journal. `local` : un appareil de la maison, pas un site."""
    logger = getattr(sys.modules.get("happy") or sys.modules.get("__main__"), "logger", None) or logging.getLogger("happy")
    brut = str(e)
    logger.warning("Détail de la panne : %s : %s", type(e).__name__, brut[:600])
    rep = getattr(e, "response", None)
    code = getattr(rep, "status_code", None) or getattr(e, "code", None)
    if isinstance(code, int) and code >= 400 and _TECHNIQUE.search(brut):
        if code >= 500:
            return "le site est en panne"
        return {401: "le site refuse l'accès", 403: "le site refuse l'accès", 404: "la page n'existe plus",
                429: "trop de demandes d'affilée"}.get(code, f"le site a refusé la demande, code {code}")
    if isinstance(e, (TimeoutError, socket.timeout)) or _ATTENTE.search(type(e).__name__) or _ATTENTE.search(brut):
        return "délai dépassé" if local else "le site met trop de temps à répondre"
    if isinstance(e, (ConnectionError, socket.gaierror)) or type(e).__name__ in ("ConnectionError", "SSLError", "ProxyError", "URLError") or _RESEAU.search(brut):
        return "aucune réponse sur le réseau" if local else "pas d'accès à Internet, ou site en panne"
    if type(e).__name__ in ("JSONDecodeError", "ParseError", "UnicodeDecodeError") or _ILLISIBLE.search(brut):
        return "réponse illisible"
    maison = type(e).__module__.startswith("happy") or type(e) in (RuntimeError, ValueError, LookupError, PermissionError, Exception)
    if maison and brut.strip() and not _TECHNIQUE.search(brut):
        return brut.strip()[:maxi]
    return "erreur inattendue, le détail est dans le journal"
