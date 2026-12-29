"""
H.A.P.P.Y. -- LA MAISON (Home Assistant)
===========================================
Lumières, prises, chauffage, volets, scènes, médias, capteurs : tout ce que ton
Home Assistant connaît devient pilotable à la voix, depuis le téléphone et dans
les « modes » (ex : mode cinéma = baisser les lumières + lancer la télé).

Réglage : Réglages › Connexions › Maison connectée › « Connecter ma maison » (happy_maison),
ou à la main : adresse de Home Assistant + « jeton d'accès longue durée » (Home
Assistant › ton profil › Sécurité › Jetons d'accès longue durée). Le jeton reste
au coffre de ce PC et n'est jamais renvoyé à la page.

Sécurité : HAPPY peut VERROUILLER une serrure ou ARMER une alarme, jamais
déverrouiller ni désarmer (à faire depuis Home Assistant, avec ton code).
"""
import re
import threading
import time
import unicodedata

import requests

import happy_appareils
import happy_maison
import happy_pannes

_core = None
_cache = {"t": 0.0, "etats": []}
_verrou = threading.Lock()
DUREE_CACHE_S = 8
DELAI = 8

DOMAINES_PILOTABLES = {"light", "switch", "fan", "climate", "cover", "scene", "script", "media_player",
                       "lock", "alarm_control_panel", "vacuum", "input_boolean", "humidifier", "water_heater"}
DOMAINES_LECTURE = DOMAINES_PILOTABLES | {"sensor", "binary_sensor", "weather", "person", "device_tracker"}
NOMS_DOMAINES = {"light": "lumière", "switch": "prise/interrupteur", "fan": "ventilateur", "climate": "chauffage/clim",
                 "cover": "volet/store", "scene": "scène", "script": "script", "media_player": "média",
                 "lock": "serrure", "alarm_control_panel": "alarme", "vacuum": "aspirateur",
                 "input_boolean": "interrupteur virtuel", "sensor": "capteur", "binary_sensor": "détecteur",
                 "humidifier": "humidificateur", "water_heater": "chauffe-eau", "weather": "météo",
                 "person": "personne", "device_tracker": "appareil suivi"}
COULEURS = {"rouge": [255, 0, 0], "vert": [0, 255, 0], "verte": [0, 255, 0], "bleu": [0, 0, 255], "bleue": [0, 0, 255],
            "jaune": [255, 220, 0], "orange": [255, 140, 0], "violet": [150, 0, 255], "violette": [150, 0, 255],
            "rose": [255, 105, 180], "blanc": [255, 255, 255], "blanche": [255, 255, 255], "cyan": [0, 255, 255]}
# mots qui désignent un TYPE d'appareil (« les lumières du salon ») -> domaine
TYPES = {"lumiere": "light", "lumieres": "light", "lampe": "light", "lampes": "light", "eclairage": "light",
         "plafonnier": "light", "prise": "switch", "prises": "switch", "chauffage": "climate", "radiateur": "climate",
         "thermostat": "climate", "clim": "climate", "climatisation": "climate", "volet": "cover", "volets": "cover",
         "store": "cover", "stores": "cover", "portail": "cover", "garage": "cover", "ventilateur": "fan",
         "scene": "scene", "tele": "media_player", "television": "media_player", "enceinte": "media_player",
         "aspirateur": "vacuum", "serrure": "lock", "alarme": "alarm_control_panel"}
# Ces mots désignent aussi un appareil PRÉCIS : ils doivent figurer dans son nom
# (sinon « ouvre le garage » ouvrirait n'importe quel volet de la maison).
TYPES_NOMMES = {"garage", "portail", "tele", "television", "enceinte", "plafonnier", "radiateur"}
_RE_PLURIEL = re.compile(r"\b(toutes|tous|les|des)\b|\b(lumieres|lampes|volets|stores|prises|radiateurs|enceintes)\b")


def _norm(t) -> str:
    s = unicodedata.normalize("NFD", str(t or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _reglages():
    cfg = _core.CONFIG
    return str(cfg.get("ha_url") or "").strip().rstrip("/"), str(cfg.get("ha_jeton") or "").strip()


def configure() -> bool:
    url, jeton = _reglages()
    return bool(url and (jeton or happy_maison.connecte()))


def _requete(methode: str, chemin: str, json_=None):
    url, jeton = _reglages()
    par_connexion = happy_maison.connecte()
    if not (url and (jeton or par_connexion)):
        raise RuntimeError("Home Assistant n'est pas configuré (Réglages › Connexions › Maison connectée).")

    def envoyer(acces):
        return requests.request(methode, url + chemin, json=json_, timeout=DELAI,
                                headers={"Authorization": f"Bearer {acces}", "Content-Type": "application/json"})
    r = envoyer(happy_maison.jeton(url) if par_connexion else jeton)
    if r.status_code == 401 and par_connexion:             # accès périmé avant l'heure (Home Assistant redémarré, horloge changée)
        r = envoyer(happy_maison.jeton(url, frais=True))
    if r.status_code == 401:
        if par_connexion:
            raise RuntimeError(happy_maison.RECONNECTER)
        raise RuntimeError("Home Assistant refuse le jeton : recrée un jeton d'accès longue durée.")
    if r.status_code >= 400:
        raise RuntimeError(f"Home Assistant a répondu {r.status_code} : {r.text[:120]}")
    return r.json() if r.content else None


def vider_cache():
    with _verrou:
        _cache["t"] = 0.0


def _etats(frais=False) -> list:
    with _verrou:
        if not frais and time.time() - _cache["t"] < DUREE_CACHE_S:
            return _cache["etats"]
    etats = [e for e in (_requete("GET", "/api/states") or [])
             if isinstance(e, dict) and str(e.get("entity_id", "")).split(".")[0] in DOMAINES_LECTURE]
    with _verrou:
        _cache.update(t=time.time(), etats=etats)
    return etats


def _nom(e) -> str:
    return str((e.get("attributes") or {}).get("friendly_name") or e["entity_id"])


def _trouver(cible: str, domaines=None, tous=False) -> list:
    """Entités correspondant à « lampe du salon », « toutes les lumières de la cuisine », « light.salon »..."""
    etats = _etats()
    if cible and "." in cible and " " not in cible.strip():
        return [e for e in etats if e["entity_id"] == cible.strip()]
    q = _norm(cible)
    mots = [m for m in q.split() if m not in {"le", "la", "les", "de", "du", "des", "d", "l", "dans", "tout", "toute",
                                              "toutes", "tous", "a", "au", "aux", "en", "mon", "ma", "mes"}]
    types = {TYPES[m] for m in mots if m in TYPES}
    mots_lieu = [m for m in mots if m not in TYPES or m in TYPES_NOMMES]
    candidats = [e for e in etats if not domaines or e["entity_id"].split(".")[0] in domaines]
    if types:
        candidats = [e for e in candidats if e["entity_id"].split(".")[0] in types] or candidats
    notes = []
    for e in candidats:
        texte = _norm(_nom(e) + " " + e["entity_id"].replace("_", " "))
        if q and q == _norm(_nom(e)):
            notes.append((3, e))
        elif mots_lieu and all(m in texte for m in mots_lieu):
            notes.append((2, e))
        elif not mots_lieu and types:
            notes.append((1, e))
        elif mots_lieu and sum(m in texte for m in mots_lieu) >= max(1, len(mots_lieu) - 1) and len(mots_lieu) > 1:
            notes.append((1, e))
    if not notes:
        return []
    meilleur = max(n for n, _ in notes)
    return [e for n, e in notes if n == meilleur]


def _pluriel(cible: str) -> bool:
    return bool(_RE_PLURIEL.search(_norm(cible)))


def _decrire(e) -> str:
    dom = e["entity_id"].split(".")[0]
    a = e.get("attributes") or {}
    etat = str(e.get("state", ""))
    trad = {"on": "allumé", "off": "éteint", "open": "ouvert", "closed": "fermé", "opening": "en ouverture",
            "closing": "en fermeture", "locked": "verrouillé", "unlocked": "déverrouillé", "playing": "en lecture",
            "paused": "en pause", "idle": "inactif", "unavailable": "indisponible", "heat": "chauffe",
            "cool": "refroidit", "armed_away": "armée (absent)", "armed_home": "armée (présent)", "disarmed": "désarmée",
            "home": "à la maison", "not_home": "absent", "docked": "sur sa base", "cleaning": "en nettoyage"}
    texte = trad.get(etat, etat)
    if dom == "binary_sensor":
        texte = {"on": "détecté / ouvert", "off": "rien / fermé"}.get(etat, etat)
    if dom == "sensor" and a.get("unit_of_measurement"):
        texte = f"{etat} {a['unit_of_measurement']}"
    extra = []
    if dom == "light" and etat == "on" and a.get("brightness") is not None:
        extra.append(f"{round(int(a['brightness']) / 2.55)} %")
    if dom == "climate":
        if a.get("current_temperature") is not None:
            extra.append(f"actuel {a['current_temperature']} °C")
        if a.get("temperature") is not None:
            extra.append(f"consigne {a['temperature']} °C")
    if dom == "cover" and a.get("current_position") is not None:
        extra.append(f"position {a['current_position']} %")
    if dom == "media_player" and a.get("media_title"):
        extra.append(str(a["media_title"])[:60])
    return f"{_nom(e)} ({NOMS_DOMAINES.get(dom, dom)}) : {texte}" + (f", {', '.join(extra)}" if extra else "")


# ------------------------------------------------------------------ outils
def maison_etat(recherche: str = "") -> str:
    """État des appareils de la maison (tous, ou ceux qui correspondent à `recherche`)."""
    if not configure() and happy_appareils.presents():
        return happy_appareils.piloter_tele("état")
    try:
        if recherche:
            liste = _trouver(recherche, tous=True)
        else:
            liste = [e for e in _etats(frais=True) if e["entity_id"].split(".")[0] in
                     {"light", "climate", "cover", "lock", "alarm_control_panel", "media_player", "switch"}]
    except Exception as e:
        return f"Maison indisponible : {happy_pannes.raison(e, local=True)}"
    if not liste:
        return f"Aucun appareil ne correspond à « {recherche} »." if recherche else "Aucun appareil trouvé."
    lignes = [_decrire(e) for e in liste[:30]]
    return "État de la maison :\n- " + "\n- ".join(lignes) + (f"\n(+{len(liste) - 30} autres)" if len(liste) > 30 else "")


def _nombre(valeur):
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(valeur or ""))
    return float(m.group(0).replace(",", ".")) if m else None


def maison_action(cible: str, action: str, valeur: str = "", tous: bool = False) -> str:
    """Pilote un ou plusieurs appareils de la maison."""
    act = _norm(action)
    if not configure() and happy_appareils.presents() and re.search(r"\b(tele|television|tv)\b", _norm(cible)):
        return happy_appareils.piloter_tele(action, valeur)
    try:
        entites = _trouver(cible, DOMAINES_PILOTABLES, tous)
    except Exception as e:
        return f"Maison indisponible : {happy_pannes.raison(e, local=True)}"
    if not entites:
        return f"Je ne trouve aucun appareil nommé « {cible} » dans Home Assistant."
    if len(entites) > 1 and not tous and not _pluriel(cible):
        # « la lumière » au singulier alors qu'il y en a plusieurs : on demande, on n'allume pas tout
        return ("Plusieurs appareils correspondent, précise lequel (ou dis « toutes ») : "
                + ", ".join(_nom(e) for e in entites[:8]) + ".")
    faits, refus = [], []
    for e in entites[:20]:
        dom, ent = e["entity_id"].split(".")[0], e["entity_id"]
        service, donnees = None, {"entity_id": ent}
        v = _nombre(valeur)
        if dom == "lock":
            if re.search(r"deverrouill|ouvr|unlock", act):
                refus.append(f"{_nom(e)} : je ne déverrouille jamais une serrure (sécurité), fais-le depuis Home Assistant")
                continue
            service = "lock" if re.search(r"verrouill|ferm|lock", act) else None
        elif dom == "alarm_control_panel":
            if re.search(r"desarm|coupe|etein|desactiv", act):
                refus.append(f"{_nom(e)} : je ne désarme jamais l'alarme (sécurité)")
                continue
            service = "alarm_arm_home" if re.search(r"present|maison|nuit", _norm(valeur) + " " + act) else \
                ("alarm_arm_away" if re.search(r"arm|activ|allume", act) else None)
        elif dom in ("scene", "script"):
            service = "turn_on"
        elif dom == "cover":
            if v is not None and re.search(r"position|regl|mets|ouvr", act):
                service, donnees["position"] = "set_cover_position", max(0, min(100, int(v)))
            elif re.search(r"ouvr|monte|leve", act):
                service = "open_cover"
            elif re.search(r"ferm|baisse|descend", act):
                service = "close_cover"
            elif re.search(r"stop|arret", act):
                service = "stop_cover"
        elif dom == "climate":
            if v is not None:
                service, donnees["temperature"] = "set_temperature", max(5, min(30, v))
            elif re.search(r"etein|coupe|arret|off", act):
                service = "turn_off"
            elif re.search(r"allum|\bon\b|activ|demarr", act):
                service = "turn_on"
        elif dom == "media_player":
            table = {"pause": "media_pause", "lecture": "media_play", "joue": "media_play", "reprend": "media_play",
                     "suivant": "media_next_track", "precedent": "media_previous_track", "stop": "media_stop",
                     "etein": "turn_off", "allum": "turn_on"}
            service = next((s for k, s in table.items() if k in act), None)
            if v is not None and "volume" in act:
                service, donnees["volume_level"] = "volume_set", max(0, min(100, v)) / 100
        elif dom == "vacuum":
            service = "return_to_base" if re.search(r"base|rentre|retour|arret|stop", act) else \
                ("start" if re.search(r"lance|demarre|nettoie|aspire|allume", act) else None)
        else:   # light, switch, fan, input_boolean, humidifier, water_heater
            if re.search(r"bascul|inverse", act):
                service = "toggle"
            elif re.search(r"etein|coupe|arret|\boff\b|desactiv", act):
                service = "turn_off"
            elif re.search(r"allume|allumer|on\b|active|mets|regl|lumino|couleur|tamise|baisse|monte", act) or v is not None:
                service = "turn_on"
                if dom == "light":
                    if v is not None:
                        donnees["brightness_pct"] = max(1, min(100, int(v)))
                    elif re.search(r"tamise|baisse", act):
                        donnees["brightness_pct"] = 30
                    couleur = next((c for k, c in COULEURS.items() if k in _norm(valeur + " " + action).split()), None)
                    if couleur:
                        donnees["rgb_color"] = couleur
        if not service:
            refus.append(f"{_nom(e)} : action « {action} » non comprise")
            continue
        try:
            _requete("POST", f"/api/services/{dom}/{service}", donnees)
            faits.append(_nom(e))
        except Exception as ex:
            refus.append(f"{_nom(e)} : {ex}")
    with _verrou:
        _cache["t"] = 0.0                                  # prochain état relu en direct
    texte = ""
    if faits:
        texte = f"Fait ({action}) : {', '.join(faits[:10])}" + (f" et {len(faits) - 10} autres" if len(faits) > 10 else "") + "."
    if refus:
        texte += (" " if texte else "") + "Non fait : " + " ; ".join(refus[:6]) + "."
    return texte


def tester() -> dict:
    """Pour Réglages : vérifie l'adresse et le jeton."""
    try:
        info = _requete("GET", "/api/config") or {}
        n = len(_etats(frais=True))
        return {"ok": True, "message": f"Connecté à « {info.get('location_name', 'Home Assistant')} » : {n} appareils et capteurs."}
    except requests.exceptions.RequestException:
        return {"ok": False, "message": "Home Assistant ne répond pas à cette adresse (même réseau ? port 8123 ?)."}
    except Exception as e:
        return {"ok": False, "message": str(e)}


def definir(url: str, jeton: str = None) -> dict:
    url = str(url or "").strip().rstrip("/")
    if url and not re.fullmatch(r"https?://[A-Za-z0-9.\-\[\]:]+(/[A-Za-z0-9._~\-/]*)?", url):
        return {"ok": False, "message": "Adresse invalide (ex : http://homeassistant.local:8123)."}
    if jeton or url != _reglages()[0]:                     # l'accès de « Connecter ma maison » n'est valable que pour sa maison
        _core.CONFIG.update(ha_connexion_jeton="", ha_client="")
        happy_maison.oublier_acces()
    _core.CONFIG["ha_url"] = url
    if jeton is not None:
        jeton = str(jeton).strip()
        if jeton and not re.fullmatch(r"[A-Za-z0-9._\-]{20,1000}", jeton):
            return {"ok": False, "message": "Jeton invalide : copie le jeton d'accès longue durée en entier."}
        _core.CONFIG["ha_jeton"] = jeton
    _core.sauvegarder_config()
    with _verrou:
        _cache["t"] = 0.0
    if not url:
        return {"ok": True, "message": "Maison déconnectée."}
    return tester() if configure() else {"ok": True, "message": "Adresse enregistrée : ajoute le jeton."}


def etat_reglages() -> dict:
    url, jeton = _reglages()
    return {"url": url, "jeton": bool(jeton), "connecte": configure(), "auto": happy_maison.etat()}


# Ce que la page montre une fois connectée : les appareils qu'un bouton peut allumer ou éteindre sans risque (ni volet, ni serrure, ni alarme).
BOUTONS = ("light", "switch", "fan", "input_boolean")
APERCU_MAX = 12


def apercu() -> dict:
    """Le vrai contenu de la maison : combien d'appareils, lesquels, et des phrases qui marcheront chez elle."""
    r = tester()
    if not r["ok"]:
        return r
    etats = [e for e in _etats() if e.get("state") not in ("unavailable", "unknown") or e["entity_id"].startswith(("scene.", "script."))]
    par = {}
    for e in etats:
        par.setdefault(e["entity_id"].split(".")[0], []).append(e)
    noms = {d: _nom(l[0]) for d, l in par.items()}
    phrases = [{"type": d, "nom": noms[d]} for d in ("light", "climate", "cover", "switch", "scene") if d in noms][:3]
    boutons = [e for d in BOUTONS for e in sorted(par.get(d, []), key=lambda e: _norm(_nom(e)))]
    return {**r, "phrases": phrases, "reste": max(0, len(boutons) - APERCU_MAX),
            "appareils": [{"id": e["entity_id"], "nom": _nom(e), "allume": e.get("state") == "on"} for e in boutons[:APERCU_MAX]]}


def basculer(entite: str) -> dict:
    """Le bouton d'un appareil dans la page."""
    if str(entite).split(".")[0] not in BOUTONS or not re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", str(entite)):
        return {"ok": False, "message": "Cet appareil ne se commande pas d'ici."}
    texte = maison_action(entite, "basculer")
    return {"ok": texte.startswith("Fait"), "message": texte}


def contexte() -> str:
    return (" Maison (Home Assistant) : maison_etat pour lire, maison_action pour agir (lumières, chauffage, "
            "volets, scènes) ; jamais maison_action pour éteindre l'ORDINATEUR."
            if configure() else "")


_S, _B = "string", "boolean"
_DEFINITIONS = [
    (maison_etat,
     "État de la maison (Home Assistant) : lumières, chauffage, volets, portes, températures, alarme... "
     "Sans paramètre : vue d'ensemble.",
     {"recherche": {"type": _S, "description": "Pièce ou appareil, ex : 'salon', 'température chambre', 'portes'."}}, []),
    (maison_action,
     "Pilote la maison (Home Assistant) : allumer/éteindre, luminosité, couleur, température du chauffage, "
     "ouvrir/fermer les volets, lancer une scène, pause/lecture d'un média, verrouiller, armer l'alarme. "
     "Jamais pour éteindre l'ordinateur.",
     {"cible": {"type": _S, "description": "Appareil ou groupe, ex : 'lampe du salon', 'lumières de la cuisine', 'chauffage', 'scène cinéma'."},
      "action": {"type": _S, "description": "allumer, éteindre, basculer, luminosité, couleur, température, ouvrir, fermer, stop, activer, pause, lecture, verrouiller, armer..."},
      "valeur": {"type": _S, "description": "Valeur éventuelle : '40' (%), '21' (°C), 'bleu', '50' (position)."},
      "tous": {"type": _B, "description": "True pour agir sur tous les appareils correspondants."}},
     ["cible", "action"]),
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
    global _core
    _core = core
    core.CONFIG.setdefault("ha_url", "")
    core.CONFIG.setdefault("ha_jeton", "")
    import sys
    happy_maison.enregistrer(sys.modules[__name__])
    happy_appareils.enregistrer(core, sys.modules[__name__])        # la télé et la PS5, sans Home Assistant
    deja = {t["function"]["name"] for t in core.TOOLS}
    for fonction, description, props, requis in _DEFINITIONS:
        core.OUTILS_DISPONIBLES[fonction.__name__] = _tolerant(fonction)
        if fonction.__name__ not in deja:
            core.TOOLS.append(_schema(fonction.__name__, description, props, requis))
    groupes = getattr(core, "GROUPES_OUTILS_MODULES", None)
    if groupes is not None:
        groupes.append((r"lumi[eè]re|lampe|allume|[ée]tein|chauffage|radiateur|thermostat|volet|store|prise|maison|"
                        r"salon|chambre|cuisine|garage|portail|porte|fen[êe]tre|temp[ée]rature|clim|ventilateur|"
                        r"aspirateur|alarme|serrure|verrouill|sc[èe]ne|domotique|t[ée]l[ée]|enceinte|tamise",
                        {"maison_etat", "maison_action"}))
    contextes = getattr(core, "CONTEXTES_VOIX", None)
    if contextes is not None:
        contextes.append(lambda question="": contexte())
