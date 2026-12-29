"""Politique de permissions centrale de HAPPY REBIRTH (phase 1.4).

La politique est déterministe et indépendante des modèles. Les règles persistées
ne peuvent qu'être modifiées par une action explicitement confirmée par le
propriétaire. Les refus ont priorité sur les autorisations temporaires.
"""
from dataclasses import dataclass
import copy
import json
import os
import tempfile
import threading
import time
from typing import FrozenSet

import happy_disque

ROLE_OWNER = "owner"
ROLE_GUEST = "guest"
ROLE_REMOTE = "remote"
ROLE_AGENT = "agent"
ROLE_SYSTEM = "system"
ROLES = frozenset({ROLE_OWNER, ROLE_GUEST, ROLE_REMOTE, ROLE_AGENT, ROLE_SYSTEM})

READ_ONLY_TOOLS: FrozenSet[str] = frozenset({
    "donner_heure", "donner_date", "obtenir_meteo", "prevision_meteo", "convertir_devise",
    "calculer", "rechercher_web", "lire_page", "lire_actualites", "consulter_agenda",
    "lire_notes", "lister_taches", "lister_souvenirs", "infos_systeme", "diagnostic_systeme",
    "activite_du_jour", "chercher_connaissances", "chercher_fichiers", "lire_document",
    "lire_mails", "chercher_mails", "lire_mail", "lire_youtube", "resumer_video",
    "lister_veilles", "maison_etat", "etat_missions", "lire_rapport_mission", "etat_batterie",
    "lister_minuteurs", "lister_routines", "lire_discord", "lire_instagram", "docteur_pc",
    "chercher_conversations", "lister_travail", "lire_fichier_travail", "etat_pomodoro",
})
CONFIRMATION_TOOLS: FrozenSet[str] = frozenset({
    "envoyer_mail_brouillon", "demander_alimentation", "annuler_alimentation",
    "supprimer_note", "supprimer_evenement", "supprimer_routine", "oublier_souvenir",
    "regler_personnalite", "regler_proactivite", "valider_amelioration", "proteger_pc",
    "envoyer_message", "publier", "executer_commande", "installer_paquet",
})
OWNER_ONLY_PREFIXES = ("supprimer_", "oublier_", "regler_", "installer_", "executer_commande")

@dataclass(frozen=True)
class Decision:
    allowed: bool
    role: str
    risk: str
    requires_confirmation: bool
    reason: str

_lock = threading.RLock()
_KNOWN_TOOLS = frozenset()


def enregistrer_outils_connus(names):
    """Enregistre le registre réel du dispatcher ; aucune permission n'invente un outil."""
    global _KNOWN_TOOLS
    _KNOWN_TOOLS = frozenset(str(n) for n in names if str(n))


def classify_tool(name: str) -> str:
    name = str(name or "")
    try:
        import happy_registre
        declare = happy_registre.risque(name)
        if declare:
            return declare                     # le registre unique fait foi
    except ImportError:
        pass
    if name in READ_ONLY_TOOLS or name.startswith(("lire_", "lister_", "chercher_", "consulter_", "etat_")):
        return "read"
    if name in CONFIRMATION_TOOLS or name.startswith(OWNER_ONLY_PREFIXES):
        return "critical"
    if name.startswith(("ouvrir_", "lancer_", "regler_", "controle_", "maison_action", "piloter_")):
        return "action"
    if name:
        return "write"
    return "unknown"


def _store_path():
    try:
        import happy_chemins
        root = happy_chemins.dossier_donnees()
    except Exception:
        root = os.path.join(os.path.expanduser("~"), ".happy")
    return os.path.join(root, "permissions.json")


_derniere = {}                      # dernières règles lues : un refus reste un refus pendant que le fichier est indisponible


def _load(pour_ecrire=False):
    path = _store_path()
    vide = {"version": 1, "denied": [], "grants": [], "temporary": []}
    data = happy_disque.lire_json(path, None, dict, pour_ecrire=pour_ecrire)
    if happy_disque.a_relire(path):
        return copy.deepcopy(_derniere.get(path, vide))
    if data is None:
        return vide
    try:
        if data.get("version") != 1 or not all(isinstance(data.get(k, []), list) for k in ("denied", "grants", "temporary")):
            if pour_ecrire:
                happy_disque.mettre_de_cote(path)       # format inconnu : jamais écrasé
            return vide
        for key in ("denied", "grants", "temporary"):
            data[key] = [item for item in data.get(key, []) if isinstance(item, dict)
                         and isinstance(item.get("role"), str) and item.get("role") in ROLES
                         and isinstance(item.get("tool"), str) and bool(item.get("tool"))]
        data["temporary"] = [item for item in data["temporary"]
                             if isinstance(item.get("expires"), (int, float))]
        data["grants"] = [item for item in data["grants"]
                          if item.get("access") in {"read", "write", "action"}]
        _derniere[path] = copy.deepcopy(data)
        return data
    except (ValueError, TypeError):
        return vide


def _save(data):
    path = _store_path()
    happy_disque.verifier(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".permissions-", suffix=".tmp", dir=os.path.dirname(path))
    try:
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        return True
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def configurer_permission(role: str, tool: str, access: str, *, actor_role: str,
                          owner_confirmed: bool = False) -> bool:
    """Ajoute une permission précise après confirmation explicite du propriétaire.

    access vaut 'deny', 'read', 'write' ou 'action'. Les rôles distants/invités
    ne peuvent jamais recevoir d'accès d'écriture/action par cette API.
    """
    if actor_role != ROLE_OWNER or not owner_confirmed:
        return False
    if role not in ROLES or not tool or tool not in _KNOWN_TOOLS or classify_tool(tool) == "unknown":
        return False
    if access not in {"deny", "read", "write", "action"}:
        return False
    if role in {ROLE_GUEST, ROLE_REMOTE} and access in {"write", "action"}:
        return False
    if classify_tool(tool) == "critical" and role != ROLE_OWNER and access != "deny":
        return False
    with _lock:
        data = _load(pour_ecrire=True)
        rules = data["denied"] if access == "deny" else data["grants"]
        rules[:] = [r for r in rules if not (r.get("role") == role and r.get("tool") == tool)]
        if access == "deny":
            rules.append({"role": role, "tool": tool})
        else:
            rules.append({"role": role, "tool": tool, "access": access})
        _save(data)
    return True


def accorder_temporaire(role: str, tool: str, duree_secondes: int, *,
                        actor_role: str, owner_confirmed: bool = False) -> bool:
    """Accorde un accès temporaire, borné à 24 h et toujours révocable."""
    if actor_role != ROLE_OWNER or not owner_confirmed or role not in ROLES:
        return False
    risk = classify_tool(tool)
    if risk == "unknown" or risk == "critical" or role in {ROLE_GUEST, ROLE_REMOTE} or tool not in _KNOWN_TOOLS:
        return False
    try:
        ttl = int(duree_secondes)
    except (TypeError, ValueError):
        return False
    if ttl < 1 or ttl > 86400:
        return False
    with _lock:
        data = _load(pour_ecrire=True)
        data["temporary"] = [g for g in data["temporary"] if g.get("expires", 0) > time.time()]
        data["temporary"].append({"role": role, "tool": tool, "expires": time.time() + ttl})
        _save(data)
    return True


def revoquer_permission(role: str, tool: str, *, actor_role: str,
                        owner_confirmed: bool = False) -> bool:
    """Révoque immédiatement les règles positives et négatives du couple rôle/outil."""
    if actor_role != ROLE_OWNER or not owner_confirmed or role not in ROLES or not tool:
        return False
    with _lock:
        data = _load(pour_ecrire=True)
        before = (len(data["grants"]), len(data["temporary"]), len(data["denied"]))
        data["grants"] = [r for r in data["grants"] if not (r.get("role") == role and r.get("tool") == tool)]
        data["temporary"] = [r for r in data["temporary"] if not (r.get("role") == role and r.get("tool") == tool)]
        data["denied"] = [r for r in data["denied"] if not (r.get("role") == role and r.get("tool") == tool)]
        _save(data)
        after = (len(data["grants"]), len(data["temporary"]), len(data["denied"]))
    return before != after


def lister_permissions():
    """Retourne les règles sans données sensibles ; purge les autorisations expirées."""
    with _lock:
        data = _load()
        now = time.time()
        active = [g for g in data["temporary"] if isinstance(g, dict) and g.get("expires", 0) > now]
        if len(active) != len(data["temporary"]) and not happy_disque.a_relire(_store_path()):
            data["temporary"] = active
            _save(data)
        return {"denied": list(data["denied"]), "grants": list(data["grants"]),
                "temporary": list(active)}


def evaluate_tool(name: str, *, remote: bool = False, guest: bool = False,
                  remote_allowlist=(), known: bool = True, role: str = None,
                  task_scope=None) -> Decision:
    role = ROLE_GUEST if guest else (role or (ROLE_REMOTE if remote else ROLE_OWNER))
    if role not in ROLES:
        role = ROLE_GUEST
    scope = task_scope if isinstance(task_scope, dict) else None
    scope_read = bool(scope is not None and name in set(scope.get("lecture_seule", ())))
    risk = ("read" if scope_read else classify_tool(name)) if known else "unknown"
    if not known or risk == "unknown":
        return Decision(False, role, risk, True, "outil inconnu : refus par défaut")
    if remote and name not in set(remote_allowlist or ()):
        return Decision(False, role, risk, True, "outil non autorisé depuis une session distante")
    with _lock:
        data = _load()
        now = time.time()
        data["temporary"] = [g for g in data["temporary"] if g.get("expires", 0) > now]
        denied = any(r.get("role") == role and r.get("tool") == name for r in data["denied"])
        grant = next((g for g in reversed(data["grants"]) if g.get("role") == role and g.get("tool") == name), None)
        temp = any(g.get("role") == role and g.get("tool") == name and g.get("expires", 0) > now for g in data["temporary"])
    if denied:
        return Decision(False, role, risk, True, "permission révoquée ou refusée par la politique")
    if role == ROLE_GUEST and risk != "read":
        return Decision(False, role, risk, True, "une voix invitée ne peut effectuer que des lectures")
    if role == ROLE_REMOTE:
        # Compatibilité : les outils distants restent strictement bornés par
        # OUTILS_DISTANT, dont certains (notes/tâches) ont historiquement un effet d'écriture.
        if risk == "critical":
            return Decision(True, role, risk, True, "confirmation métier obligatoire avant exécution")
        return Decision(True, role, risk, risk in {"write", "action"}, "outil présent dans la liste distante autorisée")
    if role == ROLE_AGENT:
        outils_scope = set(scope.get("outils", ())) if scope else set()
        lecture_scope = set(scope.get("lecture_seule", ())) if scope else set()
        if scope is not None and name not in outils_scope:
            return Decision(False, role, risk, True, "outil hors du périmètre de la tâche agent")
        if risk == "critical":
            return Decision(False, role, risk, True, "outil critique réservé au propriétaire")
        if scope is not None and name in lecture_scope:
            return Decision(True, role, "read", False, "outil de lecture autorisé dans le périmètre de la tâche")
        if scope is not None and scope.get("confirme") and name in outils_scope:
            return Decision(True, role, risk, risk == "action",
                            "outil autorisé pour cette tâche validée par l'utilisateur")
        if risk != "read" and not (grant or temp):
            return Decision(False, role, risk, True, "agent non autorisé pour cet outil")
    if risk == "critical":
        return Decision(role == ROLE_OWNER, role, risk, True,
                        "confirmation métier obligatoire avant exécution" if role == ROLE_OWNER else "outil critique réservé au propriétaire")
    if grant:
        access = grant.get("access")
        if access == "read" and risk != "read":
            return Decision(False, role, risk, True, "permission limitée à la lecture")
        if access in {"write", "action"}:
            return Decision(True, role, risk, risk == "action", "permission explicite du propriétaire")
    if temp:
        return Decision(True, role, risk, risk in {"write", "action"}, "autorisation temporaire du propriétaire")
    if role == ROLE_AGENT:
        return Decision(risk == "read", role, risk, True, "agent limité à la lecture par défaut")
    if risk in ("write", "action"):
        return Decision(role == ROLE_OWNER, role, risk, risk == "action", "opération soumise aux garde-fous du module métier")
    return Decision(True, role, risk, False, "lecture autorisée")
