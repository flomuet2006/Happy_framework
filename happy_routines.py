"""
H.A.P.P.Y. -- routines : des enchaînements d'actions nommés (« mode travail »).

« Crée une routine mode travail : ouvre VS Code et Spotify, volume à 30 » --
puis plus tard « lance le mode travail » exécute tout d'un coup, à la voix, au
clavier ou depuis Réglages.

Sécurité : une routine ne peut contenir QUE des actions d'une liste blanche
(ouvrir/fermer un programme, un site, un fichier, volume, luminosité, médias,
fenêtres, pause, phrase à dire). Jamais d'extinction, d'envoi de mail ni de
commande système. Les routines sont créées seulement quand l'utilisateur le
demande : le contenu d'un mail, d'une page ou d'un fichier n'en crée aucune.
"""
import json
import os
import re
import threading
import time
import unicodedata

import happy_disque

try:
    import happy_spotify as _spotify
except Exception:      # module absent : les playlists s'ouvrent seulement
    _spotify = None

_core = None
_verrou = threading.RLock()
MAX_ETAPES = 12
MAX_ATTENTE = 10          # secondes pour une étape « attendre »
MAX_DUREE_TOTALE = 45     # secondes pour toute la routine

# outil -> {argument: type}. Tout le reste est refusé.
ACTIONS = {
    "lancer_application": {"nom": str},
    "fermer_programme": {"nom": str},
    "ouvrir_site": {"site": str},
    "ouvrir_fichier": {"nom": str, "dossier": str},
    "ouvrir_projet": {"dossier": str},
    "lancer_playlist": {"lien": str},
    "eteindre_pc": {"delai": int},
    "regler_volume": {"action": str, "niveau": int},
    "regler_luminosite": {"niveau": int, "relatif": int},
    "controle_media": {"action": str},
    "gerer_fenetre": {"action": str, "cible": str},
    "attendre": {"secondes": int},
    "dire": {"texte": str},
    "briefing": {},
    "maison_action": {"cible": str, "action": str, "valeur": str},      # Home Assistant (mode cinéma...)
    "piloter_tele": {"action": str, "valeur": str},                     # la télé LG (mode cinéma sans Home Assistant)
}
OBLIGATOIRES = {"lancer_application": ["nom"], "fermer_programme": ["nom"], "ouvrir_site": ["site"],
                "ouvrir_fichier": ["nom"], "ouvrir_projet": ["dossier"], "lancer_playlist": ["lien"], "controle_media": ["action"], "gerer_fenetre": ["action"],
                "attendre": ["secondes"], "dire": ["texte"], "maison_action": ["cible", "action"], "piloter_tele": ["action"]}


def _norm(texte) -> str:
    s = unicodedata.normalize("NFD", str(texte).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"['’`\-_]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _cle_nom(nom: str) -> str:
    """« Mode Travail », « la routine travail », « travail » -> « travail »."""
    n = _norm(nom)
    n = re.sub(r"^(?:la\s+|ma\s+|mon\s+|le\s+)?(?:routine|mode)\s+(?:de\s+|du\s+|d\s+)?", "", n)
    return n.strip()


def _chemin() -> str:
    return os.path.join(getattr(_core, "DOSSIER_DONNEES", __import__("happy_chemins").dossier_donnees()), "routines.json")


def _lire(pour_ecrire: bool = False) -> dict:
    return happy_disque.lire_json(_chemin(), {}, dict, pour_ecrire=pour_ecrire)


def _ecrire(d: dict):
    happy_disque.ecrire_json(_chemin(), d)


_CARACTERES_INTERDITS = re.compile(r'[&|<>^%"!`;\n\r]')


def _valider_etape(e):
    """(étape propre, None) ou (None, message d'erreur)."""
    if not isinstance(e, dict):
        return None, "étape invalide"
    outil = str(e.get("outil", "")).strip()
    if outil not in ACTIONS:
        return None, f"action non autorisée dans une routine : « {outil} »"
    brut = e.get("arguments") if isinstance(e.get("arguments"), dict) else {}
    args = {}
    for cle, type_ in ACTIONS[outil].items():
        if cle not in brut or brut[cle] in (None, ""):
            continue
        try:
            args[cle] = type_(brut[cle]) if type_ is int else str(brut[cle])[:300]
        except (TypeError, ValueError):
            return None, f"argument « {cle} » invalide pour {outil}"
    for cle in OBLIGATOIRES.get(outil, []):
        if cle not in args:
            return None, f"« {cle} » manquant pour {outil}"
    if outil == "attendre":
        args["secondes"] = max(1, min(args["secondes"], MAX_ATTENTE))
    if outil == "ouvrir_projet" and _CARACTERES_INTERDITS.search(args["dossier"]):
        return None, "chemin de projet invalide"
    if outil == "eteindre_pc":
        args["delai"] = max(15, min(int(args.get("delai", 60)), 300))        # compte à rebours annulable : 15 s à 5 min
    if outil == "lancer_playlist":
        uri = _uri_spotify(args["lien"])
        if not uri:
            return None, "lien Spotify invalide (colle le lien de la playlist, ex : https://open.spotify.com/playlist/…)"
        args["lien"] = uri
    return {"outil": outil, "arguments": args}, None


def _decrire(e: dict) -> str:
    a, o = e["arguments"], e["outil"]
    return {
        "lancer_application": lambda: f"ouvre {a.get('nom')}",
        "fermer_programme": lambda: f"ferme {a.get('nom')}",
        "ouvrir_site": lambda: f"ouvre le site {a.get('site')}",
        "ouvrir_fichier": lambda: f"ouvre le fichier {a.get('nom')}",
        "ouvrir_projet": lambda: f"ouvre le projet {a.get('dossier')} dans VS Code",
        "lancer_playlist": lambda: "lance la playlist Spotify",
        "eteindre_pc": lambda: f"éteint le PC dans {a.get('delai', 60)} s",
        "regler_volume": lambda: "volume " + (f"à {a['niveau']} %" if "niveau" in a and a.get("action", "regler") == "regler"
                                              else a.get("action", "")),
        "regler_luminosite": lambda: "luminosité " + (f"à {a['niveau']} %" if "niveau" in a else "ajustée"),
        "controle_media": lambda: f"média : {a.get('action')}",
        "gerer_fenetre": lambda: f"fenêtres : {a.get('action')}",
        "attendre": lambda: f"attend {a.get('secondes')} s",
        "dire": lambda: f"dit « {a.get('texte')} »",
        "briefing": lambda: "dit le briefing (météo, agenda, tâches, mails, actus)",
        "piloter_tele": lambda: f"télé : {a.get('action')}" + (f" {a['valeur']}" if a.get("valeur") else ""),
        "maison_action": lambda: f"maison : {a.get('action')} {a.get('cible')}" + (f" ({a['valeur']})" if a.get("valeur") else ""),
    }[o]()


# ============================================================
# OUTILS
# ============================================================
def creer_routine(nom: str, etapes) -> str:
    """Crée ou remplace une routine."""
    cle = _cle_nom(nom)
    if not cle or cle in ("mode", "routine") or len(cle) > 40:
        return "Donne un nom court à la routine (ex : « travail »)."
    if isinstance(etapes, str):
        try:
            etapes = json.loads(etapes)
        except ValueError:
            return "Étapes illisibles."
    if not isinstance(etapes, list) or not etapes:
        return "Une routine a besoin d'au moins une étape."
    if len(etapes) > MAX_ETAPES:
        return f"Une routine est limitée à {MAX_ETAPES} étapes."
    propres = []
    for e in etapes:
        ok, err = _valider_etape(e)
        if err:
            return f"Routine non enregistrée : {err}."
        propres.append(ok)
    if any(p["outil"] == "eteindre_pc" for p in propres[:-1]):
        return "Routine non enregistrée : l'extinction du PC doit être la DERNIÈRE étape."
    with _verrou:
        d = _lire(pour_ecrire=True)
        existait = cle in d
        d[cle] = {"etapes": propres, "creee": time.strftime("%Y-%m-%d %H:%M")}
        _ecrire(d)
    return (f"Routine « {cle} » {'mise à jour' if existait else 'enregistrée'} : "
            + ", ".join(_decrire(e) for e in propres) + ".")


def _trouver(nom: str):
    cle = _cle_nom(nom)
    d = _lire()
    if cle in d:
        return cle, d[cle]
    candidats = [k for k in d if cle and (cle in k or k in cle)]
    if len(candidats) == 1:
        return candidats[0], d[candidats[0]]
    return None, None


_RE_ECHEC = re.compile(r"(aucune application|je n ai pas reussi|precise|impossible|introuvable|inconnu|"
                       r"erreur|n existe pas|invalide|echec|pas disponible|indisponible|je ne trouve|non fait)")


def _windows() -> bool:
    import sys
    return sys.platform.startswith("win")


def eteindre_pc(delai=60) -> str:
    """Éteint le PC après un compte à rebours ANNULABLE (« annule l'extinction »)."""
    import subprocess
    delai = max(15, min(int(delai or 60), 300))
    if not _windows():                     # macOS / Linux : compte à rebours tenu par HAPPY, annulable pareil
        import happy_os
        ok, pourquoi = happy_os.alimentation("eteindre", delai)
        if not ok:
            return f"Je n'ai pas réussi à programmer l'extinction : {pourquoi}"
        if _core is not None:
            try:
                _core.parler(f"J'éteins l'ordinateur dans {delai} secondes. Dis annule l'extinction pour m'arrêter.")
            except Exception:
                pass
        return f"Extinction du PC dans {delai} secondes."
    try:
        subprocess.run(["shutdown", "/s", "/t", str(delai), "/c", "Extinction demandée par HAPPY (dis « annule l'extinction » pour l'arrêter)."],
                       check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=15)
    except Exception as e:
        return f"Je n'ai pas réussi à programmer l'extinction : {e}"
    if _core is not None:
        try:
            _core.parler(f"J'éteins l'ordinateur dans {delai} secondes. Dis annule l'extinction pour m'arrêter.")
        except Exception:
            pass
    return f"Extinction du PC dans {delai} secondes."


def annuler_extinction() -> str:
    """Annule une extinction programmée par HAPPY."""
    import subprocess
    if not _windows():
        import happy_os
        return "Extinction annulée." if happy_os.annuler_alimentation() else "Aucune extinction n'était programmée."
    try:
        r = subprocess.run(["shutdown", "/a"], capture_output=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        return f"Je n'ai pas réussi à annuler : {e}"
    return "Extinction annulée." if r.returncode == 0 else "Aucune extinction n'était programmée."


def lancer_routine(nom: str) -> str:
    cle, r = _trouver(nom)
    if not r:
        noms = ", ".join(_lire()) or "aucune"
        return f"Je ne trouve pas la routine « {nom} ». Routines connues : {noms}."
    debut, faites, echecs = time.time(), 0, []
    for e in r.get("etapes", []):
        if time.time() - debut > MAX_DUREE_TOTALE:
            echecs.append("durée maximale atteinte")
            break
        ok, err = _valider_etape(e)             # re-valide : le fichier a pu être modifié à la main
        if err:
            echecs.append(err)
            continue
        outil, args = ok["outil"], ok["arguments"]
        if outil == "eteindre_pc" and e is not r.get("etapes", [])[-1]:
            echecs.append("l'extinction doit être la dernière étape")
            continue
        if outil == "eteindre_pc" and getattr(getattr(_core, "_local_lecteur", None), "distant", False):
            echecs.append("extinction refusée depuis le téléphone (utilise le bouton dédié, qui demande confirmation)")
            continue
        try:
            if outil == "attendre":
                time.sleep(args["secondes"])
            elif outil == "dire":
                _core.parler(args["texte"])
            elif outil == "briefing":
                _core.parler(_core.OUTILS_DISPONIBLES["briefing_du_matin"]())
            else:
                retour = _core.OUTILS_DISPONIBLES[outil](**args)
                if isinstance(retour, str) and _RE_ECHEC.match(_norm(retour)):
                    echecs.append(f"{_decrire(ok)} : {retour[:90]}")        # l'outil signale un échec sans lever d'erreur
                    continue
            faites += 1
        except Exception as ex:
            echecs.append(f"{outil} : {str(ex)[:60]}")
    bilan = f"Routine « {cle} » lancée : {faites} action{'s' if faites > 1 else ''}."
    if echecs:
        bilan += f" Problèmes : {'; '.join(echecs[:3])}."
    return bilan


def lister_routines() -> str:
    d = _lire()
    if not d:
        return "Aucune routine enregistrée."
    return " ; ".join(f"{k} ({len(v.get('etapes', []))} étapes)" for k, v in d.items()) + "."


def supprimer_routine(nom: str) -> str:
    cle, r = _trouver(nom)
    if not r:
        return f"Je ne trouve pas la routine « {nom} »."
    with _verrou:
        d = _lire(pour_ecrire=True)
        d.pop(cle, None)
        _ecrire(d)
    return f"Routine « {cle} » supprimée."


def liste_pour_interface() -> list:
    sortie = []
    for k, v in sorted(_lire().items()):
        valides = [ok for ok in (_valider_etape(e)[0] for e in (v.get("etapes") or [])) if ok]
        sortie.append({"nom": k, "etapes": [_decrire(e) for e in valides], "brut": valides})
    return sortie



_RE_SPOTIFY_URI = re.compile(r"^spotify:(playlist|album|track|artist|show):([A-Za-z0-9]{22})(?::play)?$")
_RE_SPOTIFY_URL = re.compile(r"^https?://open\.spotify\.com/(?:intl-[a-z]{2}/)?(playlist|album|track|artist|show)/([A-Za-z0-9]{22})(?:[?#].*)?$")


def _uri_spotify(lien: str):
    """Lien Spotify (https://open.spotify.com/playlist/… ou spotify:playlist:…) -> « spotify:playlist:ID », sinon None."""
    lien = (lien or "").strip()
    m = _RE_SPOTIFY_URI.match(lien) or _RE_SPOTIFY_URL.match(lien)
    return f"spotify:{m.group(1)}:{m.group(2)}" if m else None


def lancer_playlist(lien: str) -> str:
    """Lance une playlist (ou un album, un titre…) dans Spotify. Avec Spotify connecté (Réglages › Spotify, Premium),
    la lecture démarre toute seule ; sinon la playlist est seulement ouverte dans l'appli."""
    uri = _uri_spotify(lien)
    if not uri:
        return "Lien Spotify invalide."
    if _spotify is not None and _spotify.connecte():
        return _spotify.lancer(uri)
    try:
        import happy_os
        happy_os.ouvrir(uri)
        return "Playlist ouverte dans Spotify (connecte Spotify dans Réglages › Spotify pour qu'elle démarre toute seule)."
    except Exception as e:
        return f"Je n'ai pas réussi à ouvrir la playlist : {e}"


def ouvrir_projet(dossier: str) -> str:
    """Ouvre un dossier de projet dans Visual Studio Code (ou dans l'Explorateur si VS Code est absent).
    Le chemin doit exister et ne contenir aucun caractère spécial de commande."""
    import shutil
    import subprocess
    brut = (dossier or "").strip().strip("'")
    if not brut or _CARACTERES_INTERDITS.search(brut):
        return "Chemin de projet invalide."
    chemin = os.path.abspath(os.path.expandvars(os.path.expanduser(brut)))
    if not os.path.isdir(chemin):
        return f"Le dossier « {brut} » n'existe pas."
    code = shutil.which("code")
    try:
        if code:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen([code, chemin], creationflags=flags)
            return f"Projet {os.path.basename(chemin) or chemin} ouvert dans VS Code."
        import happy_os
        happy_os.ouvrir(chemin)                               # repli : l'Explorateur / le Finder
        return f"VS Code introuvable : dossier {chemin} ouvert dans l'Explorateur."
    except Exception as e:
        return f"Je n'ai pas réussi à ouvrir le projet : {e}"


# ============================================================
# RÉFLEXE VOCAL : « lance le mode travail », « routine travail »
# ============================================================
_RE_LANCER = re.compile(
    r"^(?:(?:peux-tu|tu peux|(?:jarvis|kairo|happy))\s+)?(?:(?:lance|lancer|active|activer|d[ée]marre|ex[ée]cute|passe en|mets? en)\s+)?"
    r"(?:(?:la|ma)\s+routine|(?:le|mon)\s+mode|mode|routine)\s+(.+?)\s*[.!?]*$")


_RE_ANNULER = re.compile(r"^(?:(?:peux-tu|tu peux|(?:jarvis|kairo|happy))\s+)?(?:annule|annuler|stoppe|arr[eê]te|arr[eê]ter)\s+(?:l|la|cette)?\s*(?:'|’)?\s*(?:extinction|arr[eê]t)(?:\s+du\s+pc)?\s*[.!?]*$")


def traiter_reflexe(t: str, original: str = ""):
    if _RE_ANNULER.match(t.strip()):
        return annuler_extinction()
    if not _lire():
        return None
    m = _RE_LANCER.match(t.strip())
    if not m:
        return None
    cle, r = _trouver(m.group(1))
    if not r:
        return None
    # « mode travail » : le mode de vie et la routine du même nom, les deux ; « routine travail » : la routine seulement
    modes = None if re.search(r"\broutine\b", t) else getattr(_core, "_modes", None)
    mode = modes.traiter_reflexe(t, original) if modes is not None else None
    return f"{mode} {lancer_routine(cle)}" if mode else lancer_routine(cle)


# ============================================================
# BRANCHEMENT
# ============================================================
def contexte() -> str:
    d = _lire()
    noms = (" Routines existantes : " + ", ".join(d) + ".") if d else ""
    # Les actions possibles sont déjà listées dans le schéma de creer_routine (enum).
    return (" Routines : creer_routine (étapes {outil, arguments}) seulement quand l'utilisateur le demande, "
            "jamais de ta propre initiative ; "
            "lancer_routine pour l'exécuter." + noms)


_S, _N = "string", "integer"
_DEFINITIONS = [
    (creer_routine,
     "Crée (ou remplace) une routine : un enchaînement d'actions nommé que l'utilisateur lancera plus tard. "
     "Uniquement sur demande explicite de l'utilisateur.",
     {"nom": {"type": _S, "description": "Nom court, ex: 'travail', 'soirée film'."},
      "etapes": {"type": "array", "description": "Liste ordonnée d'étapes.",
                 "items": {"type": "object", "properties": {
                     "outil": {"type": _S, "enum": list(ACTIONS),
                               "description": "lancer_application{nom}, fermer_programme{nom}, ouvrir_site{site}, "
                                              "ouvrir_fichier{nom}, ouvrir_projet{dossier} (VS Code sur un dossier), lancer_playlist{lien} (playlist Spotify), eteindre_pc{delai} (DERNIÈRE étape seulement, compte à rebours annulable), regler_volume{action,niveau}, "
                                              "regler_luminosite{niveau}, controle_media{action}, "
                                              "gerer_fenetre{action,cible}, attendre{secondes}, dire{texte}, briefing{} (dit le briefing du matin), "
                                              "maison_action{cible,action,valeur} (Home Assistant : lumières, chauffage, volets, scènes), piloter_tele{action,valeur} (télé LG : allumer, éteindre, volume, lancer Netflix, source PS5)"},
                     "arguments": {"type": "object", "description": "Arguments de l'outil."}},
                     "required": ["outil"]}}}, ["nom", "etapes"]),
    (lancer_routine, "Exécute une routine enregistrée (ex : « lance le mode travail »).",
     {"nom": {"type": _S, "description": "Nom de la routine."}}, ["nom"]),
    (lister_routines, "Liste les routines enregistrées.", None, []),
    (annuler_extinction, "Annule l'extinction du PC programmée par une routine (« annule l'extinction »).", None, []),
    (supprimer_routine, "Supprime une routine enregistrée.",
     {"nom": {"type": _S, "description": "Nom de la routine."}}, ["nom"]),
]


def _schema(nom, description, props=None, requis=()):
    return {"type": "function", "function": {
        "name": nom, "description": description,
        "parameters": {"type": "object", "properties": props or {}, "required": list(requis)}}}


def _tolerant(fonction):
    import inspect
    acceptes = set(inspect.signature(fonction).parameters)

    def appel(*args, **kwargs):
        return fonction(*args, **{k: v for k, v in kwargs.items() if k in acceptes})
    return appel


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.OUTILS_DISPONIBLES["ouvrir_projet"] = _tolerant(ouvrir_projet)   # utilisables seulement dans une routine
    core.OUTILS_DISPONIBLES["lancer_playlist"] = _tolerant(lancer_playlist)
    core.OUTILS_DISPONIBLES["eteindre_pc"] = _tolerant(eteindre_pc)          # seulement dans une routine (jamais appelable seul par l'IA)
    if _spotify is not None:
        _spotify.enregistrer(core)
    deja = {t["function"]["name"] for t in core.TOOLS}
    for fonction, description, props, requis in _DEFINITIONS:
        core.OUTILS_DISPONIBLES[fonction.__name__] = _tolerant(fonction)
        if fonction.__name__ not in deja:
            core.TOOLS.append(_schema(fonction.__name__, description, props, requis))
    modules = getattr(core, "MODULES", None)
    if modules is not None:
        modules.append(sys.modules[__name__])
    contextes = getattr(core, "CONTEXTES_VOIX", None)
    if contextes is not None:
        contextes.append(lambda question="": contexte())
