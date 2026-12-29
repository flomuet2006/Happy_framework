"""
H.A.P.P.Y. -- Commandes du PC, météo, devises, minuteurs
=======================================================
Extrait de happy.py (9.6, découpage). Le code lit et modifie l'état de HAPPY par « _core » (le module
happy) : un réglage, un remplacement fait par un autre module ou par un test vaut donc ici aussi.
happy.py réimporte chaque fonction : « happy.nom » et « core.nom » restent valables.
"""
import sys
import ctypes
import datetime
import os
import re
import requests
import subprocess
import threading
import time
import webbrowser
from urllib.parse import quote_plus

_core = sys.modules.get("happy") or sys.modules["__main__"]


def ouvrir_application(nom: str) -> str:
    nom = nom.lower().strip()
    for cle, executable in _core.APPLICATIONS.items():
        if cle in nom:
            try:
                if _core.WINDOWS:
                    os.startfile(executable)
                else:                                # macOS / Linux : l'équivalent (Calculatrice, TextEdit…)
                    import happy_os
                    if not happy_os.lancer_app_courante(cle):
                        raise OSError(f"pas d'équivalent de {cle} sous {happy_os.nom_systeme()}")
                _core.parler(f"J'ouvre {cle}.")
                return f"{cle} ouvert avec succès."
            except Exception:
                _core.logger.exception("Échec ouverture application '%s'", cle)
                _core.parler(f"Je n'ai pas réussi à ouvrir {cle}.")
                return f"Échec de l'ouverture de {cle}."
    return f"Application inconnue : '{nom}'. Applications disponibles : {', '.join(_core.APPLICATIONS)}."


def rechercher_web(requete: str) -> str:
    # quote_plus : sans cela, un "&", un "#" ou un "+" dans la requête
    # tronquait ou détournait la recherche.
    url = f"https://www.google.com/search?q={quote_plus(requete)}"
    webbrowser.open(url)
    _core.parler(f"Voici ce que j'ai trouvé pour : {requete}.")
    return f"Recherche '{requete}' ouverte dans le navigateur."


def fermer_application(nom: str) -> str:
    """Ferme une application déjà ouverte via son nom de processus."""
    nom = nom.lower().strip()
    for cle, executable in _core.APPLICATIONS.items():
        if cle in nom:
            if executable.lower() in _core._PROCESSUS_PROTEGES:
                _core.parler(f"Je préfère ne pas fermer {cle} : c'est le bureau Windows.")
                return f"Fermeture de {cle} refusée (processus système)."
            if not _core.WINDOWS:                    # macOS / Linux : fermeture polie par happy_pc
                pc = getattr(_core, "_pc", None) or sys.modules.get("happy_pc")
                rep = pc.fermer_programme(cle) if pc else "Fermeture indisponible."
                _core.parler(rep)
                return rep
            try:
                resultat = subprocess.run(["taskkill", "/IM", executable, "/F"],
                                          capture_output=True)
                if resultat.returncode != 0:
                    _core.parler(f"{cle} ne semble pas être ouvert.")
                    return f"{cle} n'était pas en cours d'exécution."
                _core.parler(f"Je ferme {cle}.")
                return f"{cle} fermé."
            except Exception:
                _core.logger.exception("Échec fermeture application '%s'", cle)
                _core.parler(f"Je n'ai pas réussi à fermer {cle}.")
                return f"Échec de la fermeture de {cle}."
    return f"Application inconnue : '{nom}'."


def ouvrir_dossier(nom: str) -> str:
    """Ouvre un dossier utilisateur courant (Bureau, Documents, etc.)."""
    nom = nom.lower().strip()
    for cle, sous_dossier in _core.DOSSIERS.items():
        if cle in nom:
            import happy_os
            chemin = happy_os.dossier_utilisateur(sous_dossier)
            try:
                happy_os.ouvrir(chemin)
                _core.parler(f"J'ouvre le dossier {cle}.")
                return f"Dossier {cle} ouvert."
            except Exception:
                _core.logger.exception("Échec ouverture dossier '%s'", cle)
                _core.parler(f"Je n'ai pas réussi à ouvrir le dossier {cle}.")
                return f"Échec de l'ouverture du dossier {cle}."
    return f"Dossier inconnu : '{nom}'. Dossiers disponibles : {', '.join(_core.DOSSIERS)}."


def _appuyer_touche_volume(code: int):
    ctypes.windll.user32.keybd_event(code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(code, 0, _core._KEYEVENTF_KEYUP, 0)


def _volume_autre_os(action: str, pas=None) -> str:
    import happy_pc
    rep = happy_pc.regler_volume(action, pas)
    _core.parler(rep)
    return rep


def monter_volume(paliers: int = 5) -> str:
    if not _core.WINDOWS:
        return _volume_autre_os("monter", paliers * 2)
    for _ in range(paliers):
        _core._appuyer_touche_volume(_core._VK_VOLUME_UP)
    _core.parler("Volume augmenté.")
    return "Volume augmenté."


def baisser_volume(paliers: int = 5) -> str:
    if not _core.WINDOWS:
        return _volume_autre_os("baisser", paliers * 2)
    for _ in range(paliers):
        _core._appuyer_touche_volume(_core._VK_VOLUME_DOWN)
    _core.parler("Volume diminué.")
    return "Volume diminué."


def couper_son() -> str:
    if not _core.WINDOWS:
        return _volume_autre_os("couper")
    _core._appuyer_touche_volume(_core._VK_VOLUME_MUTE)
    _core.parler("Son coupé ou rétabli.")
    return "Mute basculé."


def verrouiller_session() -> str:
    if not _core.WINDOWS:
        import happy_os
        if not happy_os.verrouiller():
            _core.parler("Je n'ai pas réussi à verrouiller la session.")
            return "Verrouillage impossible."
        _core.parler("Session verrouillée.")
        return "Session verrouillée."
    ctypes.windll.user32.LockWorkStation()
    _core.parler("Session verrouillée.")
    return "Session verrouillée."


def capture_ecran() -> str:
    if not _core.CAPTURE_DISPONIBLE:
        _core.parler("La capture d'écran nécessite le module Pillow (pip install Pillow).")
        return "Pillow non installé."
    dossier = os.path.join(os.path.expanduser("~"), "Pictures", "JarvisCaptures")
    os.makedirs(dossier, exist_ok=True)
    nom_fichier = datetime.datetime.now().strftime("capture_%Y%m%d_%H%M%S.png")
    chemin = os.path.join(dossier, nom_fichier)
    try:
        _core.ImageGrab.grab().save(chemin)
        _core.parler(f"Capture d'écran enregistrée sous {nom_fichier}.")
        return f"Capture enregistrée : {chemin}"
    except Exception:
        _core.logger.exception("Échec capture d'écran")
        _core.parler("Je n'ai pas réussi à faire la capture d'écran.")
        return "Échec de la capture d'écran."


def _cache_externe(cache: dict, verrou: threading.Lock, cle, duree_s: float, charger):
    """Évite les appels réseau identiques rapprochés, y compris lancés en parallèle."""
    with verrou:
        entree = cache.get(cle)
        maintenant = time.monotonic()
        if entree and maintenant - entree[0] < duree_s:
            return entree[1]
        resultat = charger()
        if resultat is not None:
            cache[cle] = (time.monotonic(), resultat)
            while len(cache) > 32:
                cache.pop(next(iter(cache)))
        return resultat


# Le ciel d'Open-Meteo est un code (norme OMM) : les mêmes mots que ceux de wttr.in
_CIELS = {0: "Ciel dégagé", 1: "Plutôt dégagé", 2: "Partiellement nuageux", 3: "Couvert", 45: "Brouillard", 48: "Brouillard givrant",
          51: "Bruine légère", 53: "Bruine", 55: "Forte bruine", 56: "Bruine verglaçante", 57: "Bruine verglaçante",
          61: "Pluie légère", 63: "Pluie", 65: "Forte pluie", 66: "Pluie verglaçante", 67: "Pluie verglaçante",
          71: "Neige légère", 73: "Neige", 75: "Fortes chutes de neige", 77: "Neige en grains", 80: "Averses légères", 81: "Averses", 82: "Fortes averses",
          85: "Averses de neige", 86: "Fortes averses de neige", 95: "Orage", 96: "Orage avec grêle", 99: "Orage avec grêle"}


def _meteo_secours(ville: str):
    """Le second service (Open-Meteo, sans clé), rangé comme la réponse de wttr.in. None : ville inconnue."""
    rep = requests.get("https://geocoding-api.open-meteo.com/v1/search", timeout=6,
                       params={"name": ville.split(",")[0].strip(), "count": 1, "language": "fr"})
    rep.raise_for_status()
    lieux = rep.json().get("results") or []
    if not lieux:
        return None
    lat, lon = lieux[0]["latitude"], lieux[0]["longitude"]
    rep = requests.get("https://api.open-meteo.com/v1/forecast", timeout=8, params={
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 3,
        "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
        "hourly": "precipitation_probability,weather_code,wind_speed_10m", "daily": "temperature_2m_min,temperature_2m_max"})
    rep.raise_for_status()
    d = rep.json()
    ici, heures, jours = d["current"], d["hourly"], d["daily"]

    def entier(x) -> str:
        return str(round(float(x))) if x is not None else "?"

    def ciel(code) -> list:
        return [{"value": _CIELS.get(code, "")}]

    return {"nearest_area": [{"latitude": str(lat), "longitude": str(lon)}],
            "current_condition": [{"temp_C": entier(ici["temperature_2m"]), "humidity": entier(ici["relative_humidity_2m"]),
                                   "windspeedKmph": entier(ici["wind_speed_10m"]), "lang_fr": ciel(ici["weather_code"])}],
            "weather": [{"date": jour, "mintempC": entier(jours["temperature_2m_min"][i]), "maxtempC": entier(jours["temperature_2m_max"][i]),
                         "hourly": [{"time": str(h * 100), "chanceofrain": str(heures["precipitation_probability"][i * 24 + h] or 0),
                                     "windspeedKmph": str(round(heures["wind_speed_10m"][i * 24 + h] or 0)),
                                     "lang_fr": ciel(heures["weather_code"][i * 24 + h])} for h in range(0, 24, 3)]}
                        for i, jour in enumerate(jours["time"][:3])]}


def _ou_secours(premier, ville: str, suite=lambda d: d):
    """Ce que répond wttr.in ; s'il est en panne ou ne connaît pas la ville, ce que répond le second service."""
    try:
        r = premier()
        if r:
            return r
    except Exception as e:
        _core.logger.warning("Météo : wttr.in ne répond pas (%s), je passe au second service.", e)
    donnees = _meteo_secours(ville)
    return suite(donnees) if donnees else None


def meteo_texte(ville: str = None, format_wttr: str = "3"):
    """Météo brute, SANS la prononcer (sert au briefing) : wttr.in, puis Open-Meteo.
    Renvoie le texte, ou None si la ville est inconnue."""
    ville = (ville or _core.CONFIG["ville_par_defaut"]).strip() or _core.CONFIG["ville_par_defaut"]
    url = f"https://wttr.in/{quote_plus(ville)}?format={format_wttr}&lang=fr"
    cle = (ville.casefold(), str(format_wttr))

    def charger():
        reponse = _core._appel_avec_retries(
            lambda: requests.get(url, timeout=6),
            tentatives=2, delai_initial=1.0, description="Service météo",
        )
        texte = reponse.text.strip()
        if reponse.status_code == 200 and "unknown location" not in texte.lower() and len(texte) < 200:   # plus long : une page d'erreur
            return texte
        return None

    def ecrire(donnees) -> str:
        ici = donnees["current_condition"][0]
        ciel, temp = ici["lang_fr"][0]["value"], f"{ici['temp_C']}°C"
        if "%" not in format_wttr:
            return f"{ville} : {ciel.lower()}, {temp}" if ciel else f"{ville} : {temp}"
        return (format_wttr.replace("+", " ").replace("%C", ciel).replace("%t", temp)
                .replace("%h", ici["humidity"] + "%").replace("%w", ici["windspeedKmph"] + "km/h"))

    return _core._cache_externe(_core._CACHE_METEO, _core._VERROU_CACHE_METEO, cle, 600, lambda: _ou_secours(charger, ville, ecrire))


def obtenir_meteo(ville: str = None) -> str:
    """Dit la météo actuelle (aucune clé API requise)."""
    ville = (ville or _core.CONFIG["ville_par_defaut"]).strip() or _core.CONFIG["ville_par_defaut"]
    try:
        texte = _core.meteo_texte(ville)
        if texte:
            _core.parler(texte)
            return texte
        _core.parler(f"Je n'ai pas trouvé la météo pour {ville}{_core.interpellation()}.")
        return f"Météo introuvable pour {ville}."
    except Exception:
        _core.logger.exception("Service météo indisponible pour '%s'", ville)
        _core.parler("Le service météo ne répond pas pour le moment. Je réessaierai plus tard.")
        return "Service météo indisponible."


def _valeur_wttr(champ, defaut=""):
    try:
        return str(champ[0]["value"]).strip() or defaut
    except Exception:
        return defaut


def _index_jour(jour: str, dates: list) -> int:
    """« demain » -> 1 ; « samedi » -> rang de ce jour dans `dates` ; défaut 0."""
    j = (jour or "").lower().strip()
    if not j or j in ("aujourd'hui", "aujourdhui", "ce jour", "0"):
        return 0
    if "après-demain" in j or "apres-demain" in j or "apres demain" in j or "après demain" in j or j == "2":
        return 2
    if "demain" in j or j == "1":
        return 1
    for i, d in enumerate(dates):
        try:
            nom = _core._JOURS_SEMAINE[datetime.date.fromisoformat(d).weekday()]
        except ValueError:
            continue
        if nom in j:
            return i
    return -1


def previsions_brutes(ville: str):
    """Ce que répond le service météo (maintenant, trois jours heure par heure, coordonnées), gardé 30 min. None : pas de réponse."""
    def charger():
        rep = _core._appel_avec_retries(
            lambda: requests.get(f"https://wttr.in/{quote_plus(ville)}?format=j1&lang=fr", timeout=8),
            tentatives=2, delai_initial=1.0, description="Prévisions météo")
        donnees = rep.json() if rep.status_code == 200 else None
        return donnees if isinstance(donnees, dict) and donnees.get("weather") else None

    return _core._cache_externe(_core._CACHE_PREVISIONS, _core._VERROU_CACHE_PREVISIONS, ville.casefold(), 1800, lambda: _ou_secours(charger, ville))


def prevision_meteo(ville: str = None, jour: str = "") -> str:
    """Prévision d'un jour (aujourd'hui, demain, après-demain ou un jour de la
    semaine dans les 3 prochains jours) ; sans `jour` : résumé des 3 jours."""
    ville = (ville or _core.CONFIG["ville_par_defaut"]).strip() or _core.CONFIG["ville_par_defaut"]
    try:
        donnees = previsions_brutes(ville)
        if donnees is None:
            return "Le service de prévisions météo ne répond pas pour le moment."
        jours = donnees.get("weather") or []
    except Exception:
        _core.logger.exception("Prévisions météo indisponibles pour '%s'", ville)
        return "Le service de prévisions météo ne répond pas pour le moment."
    if not jours:
        return f"Pas de prévision trouvée pour {ville}."

    def _resume(j) -> str:
        heures = j.get("hourly") or []
        midi = heures[len(heures) // 2] if heures else {}
        ciel = _core._valeur_wttr(midi.get("lang_fr")) or _core._valeur_wttr(midi.get("weatherDesc"), "conditions inconnues")
        pluie = max((int(h.get("chanceofrain") or 0) for h in heures), default=0)
        vent = max((int(h.get("windspeedKmph") or 0) for h in heures), default=0)
        try:
            d = datetime.date.fromisoformat(j.get("date", ""))
            nom = _core._JOURS_SEMAINE[d.weekday()].capitalize() + f" {d.day}"
        except ValueError:
            nom = j.get("date", "")
        texte = (f"{nom} : {ciel.lower()}, de {j.get('mintempC', '?')} à {j.get('maxtempC', '?')} °C, "
                 f"risque de pluie {pluie} %")
        if vent >= 40:
            texte += f", vent jusqu'à {vent} km/h"
        return texte

    idx = _core._index_jour(jour, [j.get("date", "") for j in jours]) if jour else None
    if idx is not None and not (0 <= idx < len(jours)):
        return f"Je n'ai des prévisions que pour les {len(jours)} prochains jours à {ville}."
    if idx is None:
        return f"Prévisions à {ville}. " + ". ".join(_resume(j) for j in jours) + "."
    return f"Prévision à {ville}, {_resume(jours[idx])}."


def _nombre_fr(x: float, decimales: int = 2) -> str:
    """1234.5 -> « 1 234,50 » (espace pour les milliers)."""
    return f"{x:,.{decimales}f}".replace(",", " ").replace(".", ",")


def _code_devise(nom: str) -> str:
    n = (nom or "").strip().lower()
    if re.fullmatch(r"[a-z]{3}", n):
        return n.upper()
    return _core._DEVISES.get(n, "")


def convertir_devise(montant: float, de: str, vers: str = "EUR") -> str:
    """Convertit un montant entre deux devises au dernier taux de référence."""
    source, cible = _core._code_devise(de), _core._code_devise(vers or "EUR")
    if not source or not cible:
        return f"Devise inconnue : {de if not source else vers}. Utilise un code ISO (USD, GBP, JPY...)."
    try:
        montant = float(montant)
    except (TypeError, ValueError):
        return "Montant invalide."
    if source == cible:
        return f"{montant:g} {source} = {montant:g} {cible}."
    donnees, derniere = None, None
    for url in ("https://api.frankfurter.app/latest", "https://api.frankfurter.dev/v1/latest"):
        try:
            r = requests.get(url, params={"from": source, "to": cible}, timeout=8)
            if r.status_code == 200:
                donnees = r.json()
                break
            if r.status_code in (400, 404, 422):
                return f"Conversion {source} vers {cible} non prise en charge."
        except Exception as e:
            derniere = e
    if not donnees or cible not in (donnees.get("rates") or {}):
        if derniere:
            _core.logger.warning("Service de change indisponible : %s", derniere)
        return "Le service de taux de change ne répond pas pour le moment."
    taux = float(donnees["rates"][cible])
    resultat = montant * taux
    return (f"{_core._nombre_fr(montant)} {source} = {_core._nombre_fr(resultat)} {cible} "
            f"(taux {_core._nombre_fr(taux, 4)}, référence BCE du {donnees.get('date', '?')}).")


def duree_lisible_s(secondes: float) -> str:
    """125 -> « 2 minutes 5 secondes » ; 3600 -> « 1 heure »."""
    s = max(0, int(round(secondes)))
    h, reste = divmod(s, 3600)
    m, s = divmod(reste, 60)
    morceaux = []
    if h:
        morceaux.append(f"{h} heure{'s' if h > 1 else ''}")
    if m:
        morceaux.append(f"{m} minute{'s' if m > 1 else ''}")
    if s and not h:
        morceaux.append(f"{s} seconde{'s' if s > 1 else ''}")
    return " ".join(morceaux) or "0 seconde"


def _nombres_en_chiffres(t: str) -> str:
    """« dix minutes » -> « 10 minutes », « vingt-cinq » / « vingt et un » -> 25 / 21 (jusqu'à 69)."""
    dizaines = "vingt|trente|quarante|cinquante|soixante"
    def compose(m):
        d = _core._UNITES_FR[m.group(1)]
        u = m.group(2)
        return str(d + (1 if u in ("un", "une") else _core._UNITES_FR.get(u, 0)))
    t = re.sub(rf"\b({dizaines})(?:-et-|\s+et\s+|[- ])(une?|deux|trois|quatre|cinq|six|sept|huit|neuf)\b", compose, t)
    t = re.sub(r"\b(soixante)(?:-et-|\s+et\s+|[- ])(dix|onze|douze|treize|quatorze|quinze|seize)\b",
               lambda m: str(60 + _core._UNITES_FR[m.group(2)]), t)
    return re.sub(r"\b(" + "|".join(sorted(_core._UNITES_FR, key=len, reverse=True)) + r")\b", lambda m: str(_core._UNITES_FR[m.group(1)]), t)


def analyser_duree(texte: str):
    """« 1h30 », « 2 heures et quart », « 90 secondes », « 2,5 minutes »,
    « une demi-heure » -> secondes (float), ou None. Un nombre seul = minutes."""
    t = (texte or "").lower().replace(",", ".")
    t = _core._nombres_en_chiffres(t)
    t = re.sub(r"\bune?\b", "1", t)
    total, trouve = 0.0, False
    if re.search(r"\bdemi[- ]heure\b", t):
        total += 1800; trouve = True
    if re.search(r"\bquart d'?heure\b", t):
        total += 900; trouve = True
    m = re.search(r"(\d+)\s*h\s*(\d{1,2})\b", t)            # 1h30
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60
    # \b après l'unité : « 1 minuteur » n'est pas « 1 minute »
    for nombre, unite in re.findall(r"(\d+(?:\.\d+)?)\s*(heures?\b|h\b|minutes?\b|mins?\b|mn\b|secondes?\b|secs?\b|s\b)", t):
        v = float(nombre)
        total += v * (3600 if unite.startswith("h") else 1 if unite.startswith("s") else 60)
        trouve = True
    if trouve:
        if re.search(r"heures?\s+et\s+demi", t):
            total += 1800
        elif re.search(r"heures?\s+et\s+quart", t):
            total += 900
        # « 1 minute 30 », « 2 heures 15 » : le dernier nombre n'a pas d'unité
        reste = re.search(r"\b(heures?|minutes?)\s+(?:et\s+)?(\d{1,2})\b(?!\s*(?:[.\d]|h\b|heure|min|mn|s\b|sec))", t)
        if reste:
            total += int(reste.group(2)) * (60 if reste.group(1).startswith("h") else 1)
        return total
    m = re.search(r"(\d+(?:\.\d+)?)", t)
    return float(m.group(1)) * 60 if m else None


def _fin_minuteur(numero: int):
    with _core._verrou_minuteurs:
        infos = _core._MINUTEURS.pop(numero, None)
    if not infos:
        return
    libelle = infos["libelle"]
    # Le préfixe ⏰ déclenche le toast « minuteur » de l'interface (et la
    # notification du téléphone) ; il n'est pas prononcé.
    message = f"⏰ Minuteur terminé{' : ' + libelle if libelle else ''}{_core.interpellation()}."
    _core.pousser_alerte(message)
    _core.parler(message)


def lancer_minuteur(minutes: float = 0, libelle: str = "", secondes: float = 0) -> str:
    """Lance un minuteur en arrière-plan qui parle une fois le temps écoulé.
    `minutes` accepte les décimales ; `secondes` s'ajoute (minuteur de 30 s)."""
    try:
        duree = float(minutes or 0) * 60 + float(secondes or 0)
    except (TypeError, ValueError):
        return "Durée invalide pour le minuteur."
    if duree <= 0:
        return "Précise une durée positive pour le minuteur."
    if duree > _core.DUREE_MINUTEUR_MAX_S:                  # le raccourcir sans le dire ferait sonner trop tôt
        texte = "Un minuteur dure 24 heures au plus. Pour plus tard, demande-moi un rappel : « rappelle-moi dans 3 jours à 8h de… ». Je n'ai rien lancé."
        _core.parler(texte)
        return texte
    libelle = (libelle or "").strip()[:80]
    numero = next(_core._compteur_minuteurs)
    minuteur = threading.Timer(duree, _core._fin_minuteur, args=(numero,))
    minuteur.daemon = True
    with _core._verrou_minuteurs:
        _core._MINUTEURS[numero] = {"timer": minuteur, "fin": time.time() + duree,
                              "libelle": libelle, "duree_s": duree}
    minuteur.start()
    texte = f"Minuteur de {_core.duree_lisible_s(duree)} lancé{' : ' + libelle if libelle else ''}."
    _core.parler(texte)
    return texte


def minuteurs_actifs() -> list:
    """[{"id", "libelle", "reste_s", "duree_s"}] triés par échéance (pour l'interface)."""
    maintenant = time.time()
    with _core._verrou_minuteurs:
        liste = [{"id": n, "libelle": i["libelle"], "reste_s": max(0, round(i["fin"] - maintenant)),
                  "duree_s": round(i["duree_s"])} for n, i in _core._MINUTEURS.items()]
    return sorted(liste, key=lambda x: x["reste_s"])


def lister_minuteurs() -> str:
    liste = _core.minuteurs_actifs()
    if not liste:
        texte = "Aucun minuteur en cours."
    else:
        texte = " ".join(
            f"Minuteur {i}{' (' + m['libelle'] + ')' if m['libelle'] else ''} : "
            f"encore {_core.duree_lisible_s(m['reste_s'])}." for i, m in enumerate(liste, 1))
    _core.parler(texte)
    return texte


def annuler_minuteur(numero=None, libelle: str = "", tous: bool = False) -> str:
    """Annule un minuteur : par son rang dans la liste (1 = le plus proche),
    par son libellé, le seul en cours, ou tous."""
    liste = _core.minuteurs_actifs()
    if not liste:
        texte = "Aucun minuteur à annuler."
        _core.parler(texte)
        return texte
    cibles = []
    if tous:
        cibles = [m["id"] for m in liste]
    elif libelle:
        cle = libelle.lower().strip()
        cibles = [m["id"] for m in liste if cle and cle in m["libelle"].lower()][:1]
    elif numero not in (None, ""):
        try:
            rang = int(numero)
            if 1 <= rang <= len(liste):
                cibles = [liste[rang - 1]["id"]]
        except (TypeError, ValueError):
            pass
    elif len(liste) == 1:
        cibles = [liste[0]["id"]]
    else:
        texte = f"Il y a {len(liste)} minuteurs en cours : lequel faut-il annuler ?"
        _core.parler(texte)
        return texte
    if not cibles:
        texte = "Je ne trouve pas ce minuteur."
        _core.parler(texte)
        return texte
    with _core._verrou_minuteurs:
        for n in cibles:
            infos = _core._MINUTEURS.pop(n, None)
            if infos:
                infos["timer"].cancel()
    texte = "Tous les minuteurs sont annulés." if len(cibles) > 1 else "Minuteur annulé."
    _core.parler(texte)
    return texte


def annuler_minuteur_id(ident) -> bool:
    """Annulation depuis l'interface (bouton ✕ du minuteur)."""
    try:
        ident = int(ident)
    except (TypeError, ValueError):
        return False
    with _core._verrou_minuteurs:
        infos = _core._MINUTEURS.pop(ident, None)
    if infos:
        infos["timer"].cancel()
    return infos is not None


def etat_batterie() -> str:
    if not _core.BATTERIE_DISPONIBLE:
        _core.parler("Le module psutil n'est pas installé pour vérifier la batterie.")
        return "psutil non installé."
    batterie = _core.psutil.sensors_battery()
    if batterie is None:
        _core.parler("Aucune batterie détectée sur cet appareil.")
        return "Aucune batterie détectée."
    etat = "en charge" if batterie.power_plugged else "sur batterie"
    message = f"Niveau de batterie : {round(batterie.percent)} pourcent, {etat}."
    _core.parler(message)
    return message


def donner_heure() -> str:
    maintenant = datetime.datetime.now().strftime("%H:%M")
    message = f"Il est {maintenant}."
    _core.parler(message)
    return message


def donner_date() -> str:
    if _core._extras:
        aujourd_hui = _core._extras.date_complete_fr()
    else:
        aujourd_hui = datetime.datetime.now().strftime("%A %d %B %Y")
    message = f"Nous sommes le {aujourd_hui}."
    _core.parler(message)
    return message
