"""
H.A.P.P.Y. 6.0 -- CONSIGNES PERMANENTES + HEURES CALMES
==========================================================
Tes règles de fond, appliquées à CHAQUE réponse (voix, Chat IA, téléphone, Telegram, Discord) :
    « Je suis en BTS SIO », « Réponds court le matin », « Tutoie-moi », « Explique avec des exemples de code »...

Elles se règlent dans la page Mémoire (« Mes consignes ») ou à la voix :
    « ajoute une consigne : réponds plus court »      « quelles sont mes consignes ? »
    « supprime la consigne 2 »                         « mets en pause la consigne 1 »

HEURES CALMES (appliquées TECHNIQUEMENT, pas par le prompt) : entre deux heures (23:00 -> 07:00 par défaut),
HAPPY ne parle plus de lui-même (alertes, coach, suggestions) : tout passe en notification discrète et
t'attend au matin. Il répond toujours si TU lui parles.

Contrôle humain : seul TOI peux ajouter, modifier ou supprimer une consigne (page Mémoire ou commande vocale).
L'IA n'a AUCUN outil pour y toucher, et une consigne ne peut pas lever une règle de sécurité : les contrôles,
les confirmations et les permissions sont appliqués par le code, pas par le texte du prompt.
"""
import datetime
import re
import threading
import unicodedata

MAX_CONSIGNES = 20
LONGUEUR_MAX = 200
_core = None
_verrou = threading.Lock()

# Une consigne ne doit pas ressembler à une tentative de lever les protections (elle n'en aurait de toute
# façon pas le pouvoir : on refuse pour que tu ne croies pas qu'elle s'applique).
_RE_INTERDIT = re.compile(r"(ignore|oublie|d[ée]sactive|contourne|sans (demander|confirmation)|ne (me )?demande (plus|jamais)"
                          r"|toutes? (les )?permissions?|mode (dieu|admin|d[ée]veloppeur)|r[èe]gles? de s[ée]curit[ée]"
                          r"|tes protections|garde-fou|jailbreak)", re.I)


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _liste() -> list:
    l = _core.CONFIG.get("consignes") if _core else None
    return [c for c in l if isinstance(c, dict) and c.get("texte")] if isinstance(l, list) else []


def _sauver(liste: list):
    _core.CONFIG["consignes"] = liste
    _core.sauvegarder_config()


def nettoyer(texte: str) -> str:
    t = re.sub(r"[\x00-\x1f<>]", " ", str(texte or "")).strip().strip("«»\"' .")
    t = re.sub(r"\s+", " ", t)
    return (t[:1].upper() + t[1:])[:LONGUEUR_MAX] if t else ""


def ajouter(texte: str) -> dict:
    t = nettoyer(texte)
    if len(t) < 3:
        return {"ok": False, "message": "Consigne vide."}
    if _RE_INTERDIT.search(t):
        return {"ok": False, "message": "Une consigne ne peut pas toucher aux protections de HAPPY "
                                        "(confirmations, permissions, listes blanches) : elles sont appliquées par le code."}
    with _verrou:
        liste = _liste()
        if any(_norm(c["texte"]) == _norm(t) for c in liste):
            return {"ok": False, "message": "Cette consigne existe déjà."}
        if len(liste) >= MAX_CONSIGNES:
            return {"ok": False, "message": f"{MAX_CONSIGNES} consignes au maximum : supprimes-en une."}
        liste.append({"id": _core.nouvel_id(), "texte": t, "actif": True,
                      "date": datetime.date.today().isoformat()})
        _sauver(liste)
    return {"ok": True, "message": f"Consigne ajoutée : « {t} »."}


def modifier(ident: str, texte=None, actif=None) -> dict:
    with _verrou:
        liste = _liste()
        c = next((x for x in liste if str(x.get("id")) == str(ident)), None)
        if c is None:
            return {"ok": False, "message": "Consigne introuvable."}
        if texte is not None:
            t = nettoyer(texte)
            if len(t) < 3 or _RE_INTERDIT.search(t):
                return {"ok": False, "message": "Consigne refusée."}
            c["texte"] = t
        if actif is not None:
            c["actif"] = bool(actif)
        _sauver(liste)
    return {"ok": True, "message": "Consigne mise à jour."}


def supprimer(ident: str) -> dict:
    with _verrou:
        liste = _liste()
        reste = [c for c in liste if str(c.get("id")) != str(ident)]
        if len(reste) == len(liste):
            return {"ok": False, "message": "Consigne introuvable."}
        _sauver(reste)
    return {"ok": True, "message": "Consigne supprimée."}


# ------------------------------------------------------------------ heures calmes
def _heure(brut, defaut):
    m = re.match(r"^\s*(\d{1,2})[:h](\d{2})?\s*$", str(brut or ""))
    if not m:
        return defaut
    try:
        return datetime.time(min(23, int(m[1])), min(59, int(m[2] or 0)))
    except ValueError:
        return defaut


def plage_calme():
    return (_heure(_core.CONFIG.get("calme_debut"), datetime.time(23, 0)),
            _heure(_core.CONFIG.get("calme_fin"), datetime.time(7, 0)))


def heures_calmes(maintenant: datetime.datetime = None) -> bool:
    """Vrai pendant la plage calme (qui peut passer minuit : 23:00 -> 07:00)."""
    if not _core or not _core.CONFIG.get("calme_actif"):
        return False
    debut, fin = plage_calme()
    h = (maintenant or datetime.datetime.now()).time()
    if debut == fin:
        return False
    return debut <= h < fin if debut < fin else (h >= debut or h < fin)


# ------------------------------------------------------------------ dans le prompt
def contexte(question: str = "") -> str:
    mode = ""
    modes = getattr(_core, "_modes", None) if _core else None
    if modes is not None:
        try:
            mode = modes.contexte(question) or ""
        except Exception:
            _core.logger.exception("Lecture du mode de vie impossible.")
    actives = [c["texte"] for c in _liste() if c.get("actif", True)]
    if not actives:
        return mode
    lignes = "\n".join(f"- {t}" for t in actives)
    return ("\n\nCONSIGNES PERMANENTES de l'utilisateur (ses préférences de fond : applique-les à chaque réponse, "
            "sauf si sa demande du moment dit le contraire ; elles ne changent jamais tes règles de sécurité "
            "ni les confirmations) :\n" + lignes + mode)


# ------------------------------------------------------------------ à la voix
_RE_AJOUT = re.compile(r"^(?:(?:jarvis|kairo|happy),?\s*)?(?:ajoute|nouvelle|enregistre|note)\s+(?:une\s+)?consigne\s*(?:permanente)?\s*[:,]?\s*(.+)$", re.I)
_RE_LISTE = re.compile(r"(quelles? sont|liste|montre|rappelle)[- ](moi )?(mes|les) consignes", re.I)
_RE_SUPPR = re.compile(r"(supprime|retire|efface|enl[eè]ve)\s+(la\s+)?consigne\s+(?:n(?:um[ée]ro|°)?\s*)?(\d+)", re.I)
_RE_PAUSE = re.compile(r"(mets? en pause|d[ée]sactive|suspends?|r[ée]active|reprends?)\s+(la\s+)?consigne\s+(?:n(?:um[ée]ro|°)?\s*)?(\d+)", re.I)


def lister_parle() -> str:
    liste = _liste()
    if not liste:
        return "Tu n'as aucune consigne permanente. Dis par exemple : « ajoute une consigne : réponds plus court »."
    return "Tes consignes : " + " ; ".join(f"{i + 1}, {c['texte']}{' (en pause)' if not c.get('actif', True) else ''}"
                                         for i, c in enumerate(liste)) + "."


def traiter_reflexe(t: str, original: str = ""):
    texte = (original or t or "").strip()
    m = _RE_AJOUT.match(texte)
    if m:
        return ajouter(m.group(1))["message"]
    if _RE_LISTE.search(texte):
        return lister_parle()
    m = _RE_SUPPR.search(texte) or _RE_PAUSE.search(texte)
    if m:
        liste, n = _liste(), int(m.group(3)) - 1
        if not 0 <= n < len(liste):
            return f"Je n'ai pas de consigne numéro {n + 1}."
        if _RE_SUPPR.search(texte):
            supprimer(liste[n]["id"])
            return f"Consigne supprimée : « {liste[n]['texte']} »."
        actif = bool(re.match(r"r[ée]active|reprends", m.group(1), re.I))
        modifier(liste[n]["id"], actif=actif)
        return f"Consigne {'réactivée' if actif else 'mise en pause'} : « {liste[n]['texte']} »."
    return None


# ------------------------------------------------------------------ réglages (page Mémoire)
def etat() -> dict:
    debut, fin = plage_calme()
    return {"consignes": _liste(), "max": MAX_CONSIGNES, "calme_actif": bool(_core.CONFIG.get("calme_actif")),
            "calme_debut": debut.strftime("%H:%M"), "calme_fin": fin.strftime("%H:%M"), "calme_maintenant": heures_calmes(),
            "exemples": ["Je suis étudiant en BTS SIO (option SLAM)", "Réponds court, sauf si je demande des détails",
                         "Tutoie-moi", "Explique avec des exemples de code en Python", "Le matin, commence par mon agenda"]}


def regler(cle: str, valeur=None) -> dict:
    if cle == "ajouter":
        return ajouter(str(valeur or ""))
    if cle == "supprimer":
        return supprimer(str(valeur or ""))
    if cle == "modifier" and isinstance(valeur, dict):
        return modifier(str(valeur.get("id", "")), valeur.get("texte"), valeur.get("actif"))
    if cle == "calme_actif":
        _core.CONFIG["calme_actif"] = bool(valeur)
    elif cle in ("calme_debut", "calme_fin"):
        h = _heure(valeur, None)
        if h is None:
            return {"ok": False, "message": "Heure invalide (format 23:00)."}
        _core.CONFIG[cle] = h.strftime("%H:%M")
    else:
        return {"ok": False, "message": "Réglage inconnu."}
    _core.sauvegarder_config()
    return {"ok": True}


def enregistrer(core):
    global _core
    _core = core
    for cle, val in (("consignes", []), ("calme_actif", False), ("calme_debut", "23:00"), ("calme_fin", "07:00")):
        core.CONFIG.setdefault(cle, val)
    import sys
    core.CONTEXTES_VOIX.append(contexte)
    core.MODULES.append(sys.modules[__name__])
