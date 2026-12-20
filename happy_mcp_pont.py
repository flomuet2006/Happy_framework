"""
H.A.P.P.Y. -- PONT MCP POUR CLAUDE DESKTOP (entrée/sortie standard -> HAPPY lancé)
====================================================================================
Claude Desktop lance ses serveurs MCP comme des programmes qui parlent JSON-RPC sur leur entrée/sortie.
Ce petit programme fait le lien : il lit chaque message, le transmet à HAPPY (http://127.0.0.1:<port>/mcp,
avec le jeton de ~/.happy/serveur_mcp.json) et renvoie la réponse.

* Ne dépend que de Python : pas besoin de Node ni de bibliothèque.
* HAPPY fermé ou serveur coupé : la liste des outils reste connue (dernière copie gardée par HAPPY) et chaque
  lecture répond « HAPPY n'est pas lancé » au lieu de faire planter Claude Desktop.
* N'écrit RIEN d'autre que les réponses JSON-RPC sur la sortie standard (les messages vont sur stderr).

Configuration de Claude Desktop (claude_desktop_config.json) : la page Réglages › Outils MCP de HAPPY donne
l'extrait exact à copier, du genre :
    {"mcpServers": {"happy": {"command": "C:\\...\\HAPPY\\.venv\\Scripts\\python.exe",
                              "args": ["C:\\...\\HAPPY\\happy_mcp_pont.py"]}}}
"""
import json
import os
import sys
import urllib.error
import urllib.request

DELAI_S = 60
_client = {"nom": ""}                # nom donné par Claude Desktop à l'initialisation (journal de HAPPY)


def _dossier() -> str:
    if os.environ.get("HAPPY_DOSSIER_DONNEES"):          # autre dossier de données (tests, installation portable)
        return os.environ["HAPPY_DOSSIER_DONNEES"]
    maison = os.path.expanduser("~")
    for nom in (".happy", ".jarvis"):
        d = os.path.join(maison, nom)
        if os.path.isdir(d):
            return d
    return os.path.join(maison, ".happy")


def _reglages() -> dict:
    try:
        with open(os.path.join(_dossier(), "serveur_mcp.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _envoyer(message: dict, r: dict):
    """Réponse de HAPPY (dict, liste ou None pour une notification). OSError si HAPPY ne répond pas."""
    corps = json.dumps(message, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{int(r.get('port') or 8767)}/mcp", data=corps, method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                 "Authorization": f"Bearer {r.get('jeton', '')}",
                 "User-Agent": f"{_client['nom']} (pont)" if _client["nom"] else "happy-mcp-pont"})
    # Pas de proxy : HAPPY est sur ce PC.
    ouvreur = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with ouvreur.open(req, timeout=DELAI_S) as rep:
            texte = rep.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise OSError("le jeton ne correspond plus (relance HAPPY, puis Claude Desktop)")
        raise OSError(f"HAPPY a répondu {e.code}")
    return json.loads(texte) if texte.strip() else None


def _hors_ligne(message: dict, r: dict, raison: str):
    """HAPPY ne répond pas : on répond quand même, pour que le client garde la liste des outils."""
    if "id" not in message:
        return None
    methode, ident = message.get("method"), message.get("id")
    info = {"name": "happy", "title": "HAPPY", "version": str(r.get("version") or "0")}
    if methode == "initialize":
        demandee = (message.get("params") or {}).get("protocolVersion")
        versions = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
        resultat = {"protocolVersion": demandee if demandee in versions else versions[0],
                    "capabilities": {"tools": {"listChanged": False}}, "serverInfo": info}
    elif methode == "server/discover":
        resultat = {"supportedVersions": ["2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"],
                    "capabilities": {"tools": {}}, "serverInfo": info}
    elif methode == "ping":
        resultat = {}
    elif methode == "tools/list":
        resultat = {"tools": r.get("outils") or [], "ttlMs": 10_000, "cacheScope": "private"}
    elif methode == "tools/call":
        resultat = {"isError": True, "content": [{"type": "text", "text": (
            f"HAPPY n'est pas joignable sur ce PC ({raison}). Lance HAPPY et vérifie que « HAPPY comme serveur » "
            "est activé dans Réglages › Outils MCP, puis réessaie.")}]}
    elif methode in ("resources/list", "prompts/list"):
        resultat = {methode.split("/")[0]: []}
    else:
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"Méthode non prise en charge : {methode}"}}
    return {"jsonrpc": "2.0", "id": ident, "result": {"resultType": "complete", **resultat}}


def traiter(ligne: str):
    try:
        message = json.loads(ligne)
    except Exception:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON illisible."}}
    if isinstance(message, dict) and message.get("method") == "initialize":
        info = (message.get("params") or {}).get("clientInfo") or {}
        if isinstance(info, dict) and info.get("name"):
            _client["nom"] = "".join(c for c in str(info["name"])[:40] if c.isprintable())
    r = _reglages()
    try:
        if not r.get("jeton"):
            raise OSError("HAPPY n'a encore jamais ouvert son serveur MCP")
        return _envoyer(message, r)
    except (OSError, ValueError) as e:
        print(f"[happy-mcp-pont] {e}", file=sys.stderr, flush=True)
        if isinstance(message, list):
            rep = [x for x in (_hors_ligne(m, r, str(e)) for m in message if isinstance(m, dict)) if x]
            return rep or None
        return _hors_ligne(message, r, str(e)) if isinstance(message, dict) else None


def main():
    entree = open(sys.stdin.fileno(), encoding="utf-8", errors="replace", closefd=False)
    sortie = open(sys.stdout.fileno(), "w", encoding="utf-8", newline="\n", closefd=False)
    for ligne in entree:
        if not ligne.strip():
            continue
        reponse = traiter(ligne)
        if reponse is not None:
            sortie.write(json.dumps(reponse, ensure_ascii=False) + "\n")
            sortie.flush()


if __name__ == "__main__":
    main()
