"""Guardian central de HAPPY REBIRTH — contrôle déterministe et audit.

Le Guardian ne consulte jamais le modèle pour décider. Il applique la politique
happy_permissions, journalise les décisions sans enregistrer les valeurs des
arguments et refuse les outils inconnus / les accès distants non autorisés.
Les confirmations détaillées restent exécutées par les modules métier existants.
"""
import json
import os
import threading
from datetime import datetime, timezone

import happy_permissions as permissions

_lock = threading.RLock()
_core = None
MAX_LOG_BYTES = 1_000_000
MAX_LOG_EVENTS = 5000


def enregistrer(core):
    global _core
    _core = core


def _log_path():
    try:
        import happy_chemins
        root = happy_chemins.dossier_donnees()
    except Exception:
        root = os.path.join(os.path.expanduser("~"), ".happy")
    os.makedirs(root, exist_ok=True)
    return os.path.join(root, "guardian_audit.jsonl")


def journaliser(event: dict) -> bool:
    """Ajoute un événement borné au journal ; aucune valeur d'argument n'est écrite."""
    path = _log_path()
    ligne = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
    with _lock:
        try:
            if os.path.exists(path) and os.path.getsize(path) + len(ligne.encode("utf-8")) > MAX_LOG_BYTES:
                backup = path + ".1"
                try:
                    if os.path.exists(backup):
                        os.remove(backup)
                    os.replace(path, backup)
                except OSError:
                    # Journal plein : ne pas écraser le journal existant.
                    return False
            with open(path, "a", encoding="utf-8") as f:
                f.write(ligne)
            return True
        except OSError:
            return False


def controler_outil(name: str, *, remote=False, guest=False, remote_allowlist=(), known=True,
                    arguments=None, role=None, task_scope=None) -> dict:
    if guest:
        role = permissions.ROLE_GUEST
    decision = permissions.evaluate_tool(name, remote=remote, guest=guest,
                                          remote_allowlist=remote_allowlist, known=known, role=role,
                                          task_scope=task_scope)
    result = {
        "allowed": decision.allowed,
        "role": decision.role,
        "risk": decision.risk,
        "requires_confirmation": decision.requires_confirmation,
        "reason": decision.reason,
        "task_scoped": bool(task_scope),
    }
    journaliser({
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": "tool_decision", "tool": str(name)[:100], "role": decision.role,
        "risk": decision.risk, "allowed": decision.allowed,
        "task_scoped": bool(task_scope),
        "task_source": str(task_scope.get("source", ""))[:24] if isinstance(task_scope, dict) else "",
        "reason": decision.reason[:180],
        "argument_keys": sorted(str(k)[:60] for k in (arguments or {}).keys())[:40],
    })
    return result


def enregistrer_resultat(name: str, *, ok: bool, duration_ms: int, error_type="", verification=""):
    journaliser({
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": "tool_result", "tool": str(name)[:100], "ok": bool(ok),
        "verification": str(verification)[:32],
        "duration_ms": max(0, min(int(duration_ms), 86_400_000)),
        "error_type": str(error_type)[:100],
    })


def autoriser_mcp(name: str, *, approved=False, server="") -> bool:
    """Les appels MCP sensibles ne passent qu'après la confirmation explicite existante."""
    allowed = bool(approved)
    journaliser({
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": "mcp_sensitive_execution", "server": str(server)[:100],
        "tool": str(name)[:100], "approved": allowed, "allowed": allowed,
    })
    return allowed


def etat():
    path = _log_path()
    try:
        return {"actif": True, "journal": path, "taille_octets": os.path.getsize(path) if os.path.exists(path) else 0,
                "limite_octets": MAX_LOG_BYTES}
    except OSError:
        return {"actif": True, "journal": path, "taille_octets": 0, "limite_octets": MAX_LOG_BYTES}


def configurer_permission(role, tool, access, *, actor_role="owner", owner_confirmed=False):
    """Point d'entrée applicatif ; ne pas exposer directement comme outil IA."""
    ok = permissions.configurer_permission(role, tool, access, actor_role=actor_role,
                                           owner_confirmed=owner_confirmed)
    journaliser({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "event": "permission_configured", "role": str(role)[:30],
                 "tool": str(tool)[:100], "access": str(access)[:20], "ok": bool(ok)})
    return ok


def accorder_temporaire(role, tool, duree_secondes, *, actor_role="owner", owner_confirmed=False):
    ok = permissions.accorder_temporaire(role, tool, duree_secondes,
                                         actor_role=actor_role, owner_confirmed=owner_confirmed)
    try:
        duration = max(0, min(int(duree_secondes), 86400))
    except (TypeError, ValueError):
        duration = 0
    journaliser({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "event": "temporary_permission", "role": str(role)[:30],
                 "tool": str(tool)[:100], "duration_seconds": duration,
                 "ok": bool(ok)})
    return ok


def revoquer_permission(role, tool, *, actor_role="owner", owner_confirmed=False):
    ok = permissions.revoquer_permission(role, tool, actor_role=actor_role,
                                          owner_confirmed=owner_confirmed)
    journaliser({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "event": "permission_revoked", "role": str(role)[:30],
                 "tool": str(tool)[:100], "ok": bool(ok)})
    return ok


def lister_permissions():
    return permissions.lister_permissions()
