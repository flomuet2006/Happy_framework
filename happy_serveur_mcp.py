"""
H.A.P.P.Y. -- HAPPY COMME SERVEUR MCP (lecture seule)
======================================================
happy_mcp.py branche HAPPY sur les serveurs MCP des autres. Ce module fait l'inverse : il ouvre HAPPY aux
autres IA (Claude Desktop, Claude Code, ChatGPT, Cursor…) par le Model Context Protocol, pour qu'elles puissent
LIRE ton agenda, tes devoirs et notes EcoleDirecte, tes tâches et l'état du PC. Exemple, dans Claude :
« Regarde dans HAPPY ce que j'ai demain et aide-moi à organiser mes révisions. »

* COUPÉ PAR DÉFAUT. Réglages › Outils MCP › « HAPPY comme serveur » (ou "serveur_mcp_actif": true).
* LECTURE SEULE : aucun outil n'écrit, n'ouvre, ne ferme ni n'envoie quoi que ce soit. Ajouter un événement,
  cocher une tâche ou piloter le PC reste réservé à HAPPY lui-même, avec ton « oui » (règle 6.14).
* Écoute seulement sur 127.0.0.1 (port 8767 par défaut, "serveur_mcp_port") : rien n'est joignable depuis le
  réseau. Chaque appel doit porter le JETON secret (en-tête « Authorization: Bearer … », ou adresse
  /mcp/<jeton> pour les clients qui ne savent pas ajouter d'en-tête). « Nouveau jeton » invalide l'ancien.
* En-tête Host limité à 127.0.0.1 / localhost (parade au « DNS rebinding ») et Origin refusée si elle vient
  d'un site web : une page ouverte dans ton navigateur ne peut pas lire HAPPY.
* Chaque lecture est notée (heure, client, outil) et visible dans Réglages : tu sais qui a lu quoi.
* Tu peux couper un outil précis (par exemple les notes) sans couper le serveur.

Transports :
  * « Streamable HTTP » sur http://127.0.0.1:8767/mcp (Claude Code, Cursor, clients HTTP) ;
  * entrée/sortie standard grâce à happy_mcp_pont.py (Claude Desktop), qui relaie vers HAPPY lancé.
Versions du protocole acceptées : de 2024-11-05 à 2026-07-28 (sans session : chaque requête se suffit).
"""
import datetime
import hmac
import json
import os
import platform
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_core = None
NOM = "happy"
PORT_DEFAUT = 8767
FICHIER = "serveur_mcp.json"           # jeton, port et liste des outils (lus par happy_mcp_pont.py)
VERSIONS = ("2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
TAILLE_MAX = 1_000_000                 # octets par requête
APPELS_PAR_MINUTE = 120
JOURNAL_MAX = 30
_verrou = threading.RLock()
_etat = {"serveur": None, "thread": None, "port": 0, "erreur": "", "depuis": 0.0}
_journal = []                          # [{"t", "client", "outil", "ok"}], le plus récent à la fin
_cadence = []                          # horodatages des derniers appels (limite par minute)

_LECTURE = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

OUTILS = [
    {"name": "agenda",
     "title": "Agenda de HAPPY",
     "description": ("Lit l'agenda de l'utilisateur tel que HAPPY le connaît : ses événements, les cours de son "
                     "emploi du temps (Pronote, EcoleDirecte, lien iCal), les devoirs à rendre et Google Agenda s'il "
                     "est relié. Renvoie une liste datée en français. Lecture seule."),
     "inputSchema": {"type": "object", "properties": {
         "periode": {"type": "string",
                     "description": ("« aujourd'hui » (défaut), « demain », « semaine » (7 jours), « mois », "
                                     "« à venir », un jour (« lundi », « 24 décembre ») ou un mois (« en janvier »).")}},
         "additionalProperties": False},
     "annotations": {**_LECTURE, "title": "Agenda de HAPPY"}},
    {"name": "ecole",
     "title": "Devoirs et notes (EcoleDirecte)",
     "description": ("Lit le cahier de texte et les notes EcoleDirecte de l'utilisateur, tels qu'EcoleDirecte les "
                     "publie (rien n'est inventé ni recalculé). sujet : devoirs, interros, notes ou moyennes. "
                     "Si EcoleDirecte n'est pas relié dans HAPPY, la réponse le dit. Lecture seule."),
     "inputSchema": {"type": "object", "properties": {
         "sujet": {"type": "string", "enum": ["devoirs", "interros", "notes", "moyennes"],
                   "description": "devoirs (défaut), interros (contrôles annoncés), notes (dernières), moyennes."},
         "quand": {"type": "string", "description": "Pour les devoirs : « demain », « lundi »… ; vide = tout ce qui vient."},
         "matiere": {"type": "string", "description": "« maths », « anglais »… ; vide = toutes."}},
         "additionalProperties": False},
     "annotations": {**_LECTURE, "title": "Devoirs et notes (EcoleDirecte)"}},
    {"name": "taches",
     "title": "Tâches de HAPPY",
     "description": "Liste les tâches à faire de l'utilisateur (et, sur demande, les dernières terminées). Lecture seule.",
     "inputSchema": {"type": "object", "properties": {
         "inclure_terminees": {"type": "boolean", "description": "true pour ajouter les 10 dernières tâches terminées."}},
         "additionalProperties": False},
     "annotations": {**_LECTURE, "title": "Tâches de HAPPY"}},
    {"name": "etat_pc",
     "title": "État du PC",
     "description": ("État du PC où tourne HAPPY : processeur, mémoire, disque, batterie, depuis quand il est allumé, "
                     "version de HAPPY et si son IA répond. Ne lit ni l'écran, ni les fenêtres, ni les fichiers. Lecture seule."),
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
     "annotations": {**_LECTURE, "title": "État du PC"}},
]
_NOMS = [o["name"] for o in OUTILS]


# ------------------------------------------------------------------ réglages et jeton
def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, FICHIER)


def _lire_fichier() -> dict:
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _ecrire_fichier(d: dict):
    chemin = _chemin()
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, chemin)


def jeton() -> str:
    with _verrou:
        d = _lire_fichier()
        if not isinstance(d.get("jeton"), str) or len(d["jeton"]) < 32:
            d["jeton"] = secrets.token_urlsafe(32)
            _ecrire_fichier(d)
        return d["jeton"]


def _publier_fichier():
    """Pour happy_mcp_pont.py : jeton, port, et la liste des outils (répondue même quand HAPPY est fermé)."""
    with _verrou:
        d = _lire_fichier()
        d.update({"jeton": jeton(), "port": port(), "outils": outils_actifs(), "version": _version()})
        _ecrire_fichier(d)


def port() -> int:
    try:
        p = int(_core.CONFIG.get("serveur_mcp_port", PORT_DEFAUT))
        return p if 1024 <= p <= 65535 else PORT_DEFAUT
    except (TypeError, ValueError):
        return PORT_DEFAUT


def _version() -> str:
    return str(getattr(_core, "VERSION_JARVIS", "") or "")


def outils_actifs() -> list:
    coupes = set(_core.CONFIG.get("serveur_mcp_outils_coupes") or [])
    return [o for o in OUTILS if o["name"] not in coupes]


# ------------------------------------------------------------------ les outils (lecture seule)
def _outils_happy():
    m = getattr(_core, "_extras", None)
    if m is None:
        raise RuntimeError("Les outils d'agenda et de tâches de HAPPY ne sont pas chargés.")
    return m


def _texte(v, n=200) -> str:
    return str(v if v is not None else "")[:n]


def _agenda(a: dict) -> str:
    return _outils_happy().consulter_agenda(_texte(a.get("periode") or "aujourd'hui", 80))


def _ecole(a: dict) -> str:
    try:
        import happy_devoirs
    except Exception:
        return "Le module des devoirs EcoleDirecte n'est pas disponible dans cette version de HAPPY."
    if happy_devoirs._core is None:
        return "Le module des devoirs EcoleDirecte n'est pas chargé dans HAPPY."
    sujet = _texte(a.get("sujet") or "devoirs", 20)
    if sujet not in ("devoirs", "interros", "notes", "moyennes"):
        sujet = "devoirs"
    return happy_devoirs.consulter_ecole(sujet, _texte(a.get("quand"), 60), _texte(a.get("matiere"), 60))


def _taches(a: dict) -> str:
    return _outils_happy().lister_taches(bool(a.get("inclure_terminees") is True))


def _etat_pc(a: dict):
    d = {"happy": {"version": _version(), "ia_disponible": None},
         "systeme": f"{platform.system()} {platform.release()}".strip()}
    try:
        d["happy"]["ia_disponible"] = bool(_core.ia_disponible()) if hasattr(_core, "ia_disponible") else None
    except Exception:
        pass
    try:
        import psutil
    except ImportError:
        psutil = None
    lignes = []
    if psutil is not None:
        try:
            cpu = psutil.cpu_percent(interval=0.3)
            ram = psutil.virtual_memory()
            disque = psutil.disk_usage(os.path.abspath(os.sep))
            demarre = datetime.datetime.fromtimestamp(psutil.boot_time())
            d.update({"processeur_pct": round(cpu), "memoire_pct": round(ram.percent),
                      "memoire_go": {"utilisee": round(ram.used / 2**30, 1), "totale": round(ram.total / 2**30, 1)},
                      "disque_pct": round(disque.percent), "disque_libre_go": round(disque.free / 2**30),
                      "allume_depuis": demarre.isoformat(timespec="minutes")})
            lignes.append(f"Processeur à {d['processeur_pct']} %, mémoire à {d['memoire_pct']} % "
                          f"({str(d['memoire_go']['utilisee']).replace('.', ',')} Go sur {str(d['memoire_go']['totale']).replace('.', ',')}), "
                          f"disque à {d['disque_pct']} % ({d['disque_libre_go']} Go libres).")
            heures = (datetime.datetime.now() - demarre).total_seconds() / 3600
            lignes.append(f"Allumé depuis {int(heures)} h {int(heures % 1 * 60):02d}.")
            b = psutil.sensors_battery()
            if b is not None:
                d["batterie"] = {"pct": round(b.percent), "secteur": bool(b.power_plugged)}
                lignes.append(f"Batterie à {round(b.percent)} %{', sur secteur' if b.power_plugged else ''}.")
        except Exception as e:
            lignes.append(f"Mesures du PC indisponibles ({type(e).__name__}).")
    else:
        lignes.append("Le module psutil n'est pas installé : pas de mesures du PC.")
    ia = d["happy"]["ia_disponible"]
    lignes.append(f"HAPPY {d['happy']['version']} ({d['systeme']})" +
                  ("" if ia is None else (", IA disponible." if ia else ", IA indisponible pour l'instant.")))
    return " ".join(lignes), d


_FONCTIONS = {"agenda": _agenda, "ecole": _ecole, "taches": _taches, "etat_pc": _etat_pc}


def appeler(nom: str, arguments: dict, client: str = "") -> dict:
    """Résultat MCP de tools/call (jamais d'exception : une erreur d'outil revient avec isError)."""
    actifs = {o["name"] for o in outils_actifs()}
    if nom not in _FONCTIONS or nom not in actifs:
        raise _ErreurRPC(-32602, f"Outil inconnu ou coupé dans HAPPY : {nom}")
    ok = True
    try:
        r = _FONCTIONS[nom](arguments if isinstance(arguments, dict) else {})
        texte, structure = r if isinstance(r, tuple) else (str(r), None)
    except Exception as e:
        _core.logger.exception("Serveur MCP : l'outil %s a échoué.", nom)
        texte, structure, ok = f"HAPPY n'a pas pu lire ça ({type(e).__name__}).", None, False
    _noter(client, nom, ok)
    res = {"content": [{"type": "text", "text": texte}], "isError": not ok}
    if structure is not None:
        res["structuredContent"] = structure
    return res


def _noter(client: str, outil: str, ok: bool):
    with _verrou:
        _journal.append({"t": time.time(), "client": _texte(client or "client inconnu", 60), "outil": outil, "ok": ok})
        del _journal[:-JOURNAL_MAX]
    _core.logger.info("Serveur MCP : %s a lu « %s »%s.", client or "un client", outil, "" if ok else " (échec)")


# ------------------------------------------------------------------ JSON-RPC
class _ErreurRPC(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def _info_serveur() -> dict:
    return {"name": NOM, "title": "HAPPY", "version": _version() or "0"}


def _version_choisie(demandee) -> str:
    return demandee if demandee in VERSIONS else VERSIONS[1]


def _limite_atteinte() -> bool:
    maintenant = time.time()
    with _verrou:
        _cadence[:] = [t for t in _cadence if maintenant - t < 60]
        if len(_cadence) >= APPELS_PAR_MINUTE:
            return True
        _cadence.append(maintenant)
        return False


def traiter_message(msg, client: str = ""):
    """Un message JSON-RPC (ou un lot) -> la réponse, ou None pour une notification."""
    if isinstance(msg, list):
        reponses = [r for r in (traiter_message(m, client) for m in msg[:20]) if r is not None]
        return reponses or None
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return {"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None,
                "error": {"code": -32600, "message": "Requête JSON-RPC invalide."}}
    methode, ident = msg["method"], msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
    infos_client = params.get("clientInfo") or meta.get("io.modelcontextprotocol/clientInfo") or {}
    if isinstance(infos_client, dict) and infos_client.get("name"):
        client = _texte(infos_client.get("name"), 60)
    if "id" not in msg:                          # notification : rien à répondre
        return None
    try:
        resultat = _methode(methode, params, meta, client)
    except _ErreurRPC as e:
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": e.code, "message": str(e)}}
    except Exception:
        _core.logger.exception("Serveur MCP : erreur sur %s.", methode)
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32603, "message": "Erreur interne de HAPPY."}}
    resultat.setdefault("resultType", "complete")
    resultat.setdefault("_meta", {})["io.modelcontextprotocol/serverInfo"] = _info_serveur()
    return {"jsonrpc": "2.0", "id": ident, "result": resultat}


def _methode(methode: str, params: dict, meta: dict, client: str) -> dict:
    version = meta.get("io.modelcontextprotocol/protocolVersion")
    if version is not None and version not in VERSIONS:
        raise _ErreurRPC(-32022, f"Version du protocole non prise en charge : {version}. Versions : {', '.join(VERSIONS)}")
    if methode == "initialize":
        return {"protocolVersion": _version_choisie(params.get("protocolVersion")),
                "capabilities": {"tools": {"listChanged": False}}, "serverInfo": _info_serveur(),
                "instructions": ("HAPPY est l'assistant personnel de l'utilisateur, sur son PC. Ces outils lisent ses "
                                 "données réelles (agenda, cours, devoirs, notes, tâches, état du PC) en lecture seule. "
                                 "N'invente rien qui n'est pas dans leurs réponses.")}
    if methode == "server/discover":
        return {"supportedVersions": list(VERSIONS), "capabilities": {"tools": {}}, "serverInfo": _info_serveur()}
    if methode == "ping":
        return {}
    if methode == "tools/list":
        return {"tools": outils_actifs(), "ttlMs": 60_000, "cacheScope": "private"}
    if methode in ("resources/list", "prompts/list", "resources/templates/list"):
        cle = {"resources/list": "resources", "prompts/list": "prompts", "resources/templates/list": "resourceTemplates"}[methode]
        return {cle: [], "ttlMs": 60_000, "cacheScope": "private"}
    if methode == "tools/call":
        if _limite_atteinte():
            raise _ErreurRPC(-32000, "Trop de lectures en une minute : réessaie dans un instant.")
        return appeler(str(params.get("name", "")), params.get("arguments") or {}, client)
    raise _ErreurRPC(-32601, f"Méthode non prise en charge : {methode}")


# ------------------------------------------------------------------ transport HTTP (127.0.0.1 seulement)
_HOTES = ("127.0.0.1", "localhost", "[::1]")


def _hote_local(valeur: str) -> bool:
    hote = (valeur or "").strip().lower()
    if hote.startswith("["):
        hote = hote.split("]")[0] + "]"
    else:
        hote = hote.split(":")[0]
    return hote in _HOTES


def _origine_ok(origine) -> bool:
    if not origine or origine == "null":
        return True                              # programmes (Claude Desktop, Claude Code…) : pas d'Origin
    try:
        from urllib.parse import urlparse
        return (urlparse(origine).hostname or "").lower() in ("127.0.0.1", "localhost", "::1")
    except Exception:
        return False


class _Gestionnaire(BaseHTTPRequestHandler):
    server_version = "HAPPY-MCP"
    sys_version = ""

    def log_message(self, *a):                   # pas de journal HTTP sur la console
        pass

    def _repondre(self, code: int, corps=None, entetes=None):
        donnees = b"" if corps is None else json.dumps(corps, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        if corps is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(donnees)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (entetes or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if donnees:
            self.wfile.write(donnees)

    def _autorise(self) -> bool:
        if not _hote_local(self.headers.get("Host", "")) or not _origine_ok(self.headers.get("Origin")):
            self._repondre(403, {"error": "Accès refusé."})
            return False
        chemin = self.path.split("?", 1)[0].rstrip("/")
        attendu = jeton()
        donne = ""
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            donne = auth[7:].strip()
        elif chemin.startswith("/mcp/"):
            donne = chemin[5:]
        if chemin not in ("/mcp", "/mcp/" + donne) or not chemin.startswith("/mcp"):
            self._repondre(404, {"error": "Adresse inconnue : utilise /mcp."})
            return False
        if not donne or not hmac.compare_digest(donne.encode(), attendu.encode()):
            self._repondre(401, {"error": "Jeton manquant ou faux."}, {"WWW-Authenticate": 'Bearer realm="HAPPY"'})
            return False
        return True

    def do_POST(self):
        if not self._autorise():
            return
        try:
            taille = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            taille = -1
        if not 0 < taille <= TAILLE_MAX:
            self._repondre(413 if taille > TAILLE_MAX else 400, {"error": "Corps de requête absent ou trop gros."})
            return
        try:
            msg = json.loads(self.rfile.read(taille).decode("utf-8"))
        except Exception:
            self._repondre(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON illisible."}})
            return
        client = _texte(self.headers.get("User-Agent", ""), 60)
        reponse = traiter_message(msg, client)
        if reponse is None:
            self._repondre(202)
        else:
            self._repondre(200, reponse)

    def do_GET(self):                            # pas de flux serveur -> client : rien à écouter
        if self._autorise():
            self._repondre(405, None, {"Allow": "POST"})

    def do_DELETE(self):                         # pas de session à fermer
        if self._autorise():
            self._repondre(405, None, {"Allow": "POST"})


def demarrer() -> dict:
    with _verrou:
        if _etat["serveur"] is not None:
            return etat()
        _etat["erreur"] = ""
        try:
            serveur = ThreadingHTTPServer(("127.0.0.1", port()), _Gestionnaire)
        except OSError as e:
            _etat["erreur"] = f"Port {port()} déjà pris ou refusé ({e.strerror or e}). Change-le dans les réglages."
            _core.logger.warning("Serveur MCP : %s", _etat["erreur"])
            return etat()
        serveur.daemon_threads = True
        _etat.update(serveur=serveur, port=serveur.server_address[1], depuis=time.time())
        _etat["thread"] = threading.Thread(target=serveur.serve_forever, kwargs={"poll_interval": 0.5},
                                           daemon=True, name="happy-serveur-mcp")
        _etat["thread"].start()
        _publier_fichier()
        _core.logger.info("Serveur MCP de HAPPY ouvert sur 127.0.0.1:%s (lecture seule).", _etat["port"])
        return etat()


def arreter() -> dict:
    with _verrou:
        serveur = _etat["serveur"]
        _etat.update(serveur=None, thread=None, port=0, depuis=0.0)
    if serveur is not None:
        serveur.shutdown()
        serveur.server_close()
        _core.logger.info("Serveur MCP de HAPPY fermé.")
    return etat()


# ------------------------------------------------------------------ réglages (page Outils MCP)
def _commande_pont() -> dict:
    """Ce que Claude Desktop doit lancer (entrée/sortie standard)."""
    ici = os.path.dirname(os.path.abspath(__file__))
    if getattr(sys, "frozen", False):
        return {}
    python = sys.executable
    if os.name == "nt" and python.lower().endswith("pythonw.exe"):
        python = python[:-len("pythonw.exe")] + "python.exe"
    return {"command": python, "args": [os.path.join(ici, "happy_mcp_pont.py")]}


def configurations() -> dict:
    """Extraits prêts à copier pour les clients courants."""
    adresse = f"http://127.0.0.1:{port()}/mcp"
    j = jeton()
    r = {"adresse": adresse,
         "claude_code": f'claude mcp add --transport http happy {adresse} --header "Authorization: Bearer {j}"',
         "http": {"mcpServers": {"happy": {"type": "http", "url": adresse,
                                           "headers": {"Authorization": f"Bearer {j}"}}}}}
    pont = _commande_pont()
    if pont:
        r["claude_desktop"] = {"mcpServers": {"happy": pont}}
    return r


def etat() -> dict:
    with _verrou:
        actif = _etat["serveur"] is not None
        journal = [{**e, "quand": datetime.datetime.fromtimestamp(e["t"]).strftime("%d/%m %H:%M")}
                   for e in reversed(_journal)]
    coupes = set(_core.CONFIG.get("serveur_mcp_outils_coupes") or [])
    return {"actif": actif, "voulu": bool(_core.CONFIG.get("serveur_mcp_actif", False)), "port": port(),
            "erreur": _etat["erreur"], "lecture_seule": True,
            "outils": [{"nom": o["name"], "titre": o["title"], "actif": o["name"] not in coupes} for o in OUTILS],
            "journal": journal[:10], "configurations": configurations() if actif else {}}


def regler(cle: str, valeur=None) -> dict:
    cfg = _core.CONFIG
    if cle == "actif":
        cfg["serveur_mcp_actif"] = bool(valeur)
        _core.sauvegarder_config()
        r = demarrer() if valeur else arreter()
        return {**r, "message": ("Serveur MCP ouvert : les IA que tu relies peuvent LIRE ton agenda, tes devoirs, tes tâches "
                                 "et l'état du PC." if r["actif"] else (r["erreur"] or "Serveur MCP fermé."))}
    if cle == "port":
        try:
            p = int(valeur)
        except (TypeError, ValueError):
            return {**etat(), "message": "Port invalide."}
        if not 1024 <= p <= 65535:
            return {**etat(), "message": "Choisis un port entre 1024 et 65535."}
        cfg["serveur_mcp_port"] = p
        _core.sauvegarder_config()
        if _etat["serveur"] is not None:
            arreter()
            demarrer()
        _publier_fichier()
        return {**etat(), "message": f"Port {p} enregistré. Mets à jour l'adresse dans tes clients."}
    if cle == "nouveau_jeton":
        with _verrou:
            d = _lire_fichier()
            d["jeton"] = secrets.token_urlsafe(32)
            _ecrire_fichier(d)
        _publier_fichier()
        return {**etat(), "message": "Nouveau jeton : l'ancien ne marche plus. Recopie la configuration dans tes clients."}
    if cle == "outil":
        v = valeur if isinstance(valeur, dict) else {}
        nom = str(v.get("nom", ""))
        if nom not in _NOMS:
            return {**etat(), "message": "Outil inconnu."}
        coupes = set(cfg.get("serveur_mcp_outils_coupes") or [])
        coupes.discard(nom) if v.get("actif") else coupes.add(nom)
        cfg["serveur_mcp_outils_coupes"] = sorted(coupes)
        _core.sauvegarder_config()
        _publier_fichier()
        return {**etat(), "message": f"Outil « {nom} » {'proposé' if v.get('actif') else 'coupé'}."}
    return {**etat(), "message": "Réglage inconnu."}


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
    core.CONFIG.setdefault("serveur_mcp_actif", False)
    core.CONFIG.setdefault("serveur_mcp_port", PORT_DEFAUT)
    core.CONFIG.setdefault("serveur_mcp_outils_coupes", [])
    if core.CONFIG.get("serveur_mcp_actif") and not os.environ.get("JARVIS_SANS_SERVEUR_MCP"):
        demarrer()
