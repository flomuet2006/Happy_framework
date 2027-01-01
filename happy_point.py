"""H.A.P.P.Y. 10.2 -- LE POINT MIS EN SCÈNE

    « Happy, fais-moi un point »      le noyau se transforme selon ce que HAPPY dit : ta journée, tes devoirs, la météo sur le
                                      globe, l'état du PC, ton GitHub. Le panneau concerné s'allume, relié au noyau.
    S'il y a un souci                 tout passe à l'orange, et HAPPY propose de le régler. Rien n'est fait sans ta réponse.

Ce module rassemble les données et dit les phrases ; web/point.js dessine. Seulement du vrai : une source qui ne répond pas
n'a pas de panneau, un chiffre qu'on n'a pas n'est pas affiché. Page fermée ou trop petite : happy_matin fait le point sans la scène.
"""
import datetime
import os
import queue
import re
import shutil
import sys
import threading
import time
import wave

import happy_scene

_core = None
_page = {}                                            # ce que la page a répondu : {"id", "prete": True ou False}
_joue = {"en_cours": False, "stop": threading.Event(), "dite": ""}
_attente = {}                                         # la question posée à la fin : {"actions", "t"}
ATTENTE_S = 180                                       # au-delà, ta phrase n'est plus une réponse
PAGE_S = 2.5                                          # au plus pour que la page réponde ; sinon, le point sans la scène
SOURCES_S = 14.0                                      # au plus pour rassembler les données ; une source plus lente est passée
SILENCE_S = 2.5                                       # HAPPY n'a plus rien à dire : il n'attend pas une source lente plus que ça
ACCUEIL_S, SUJET_S = 1.2, 2.4                         # le temps que l'image se montre, même si la phrase est plus courte
SOUFFLE_S = 0.12                                      # entre deux sujets
LECTURE = 18.0                                        # voix coupée : lettres lues par seconde
GO = 1024 ** 3


def _s(n) -> str:
    return "s" if n > 1 else ""


def _h(d: datetime.datetime) -> str:
    return f"{d.hour}h{d.minute:02d}".replace("h00", "h")


def _nombre(x: float) -> str:
    return f"{x:.0f}" if x >= 10 else f"{x:.1f}".replace(".0", "").replace(".", ",")


# ============================================================
# LES SUJETS : {"cle", "titre", "chiffre", "unite", "sous", "lignes": [[gauche, droite]], "forme": données du dessin, "dit",
#               "alerte": None ou {"etat", "dit", "question", "gravite", "actions": [{"nom", "phrase", "faire"}]}}
# ============================================================
def _journee(now):
    E = sys.modules.get("happy_emploi")
    d = E.journee(now.date(), now) if E else None
    if not d or not (d.get("lien") or d["elements"]):
        return None
    tous = [e for e in d["elements"] if not e["annule"]]
    horaires = [dict(e, a=datetime.datetime.fromisoformat(e["debut"]), b=datetime.datetime.fromisoformat(e["fin"] or e["debut"]))
                for e in tous if not e["journee"]]
    cours = [e for e in horaires if e["genre"] == "cours"]
    reste = [e for e in horaires if e["b"] > now]
    cours_restants = [e for e in reste if e["genre"] == "cours"]
    phrases = []
    if cours_restants and len(cours_restants) == len(cours) and cours[0]["a"] > now:
        phrases.append(f"{len(cours)} cours aujourd'hui : tu commences à {_h(cours[0]['a'])}, {cours[0]['titre']}, et tu finis à {_h(max(e['b'] for e in cours))}.")
    elif cours_restants:
        phrases.append(f"Il te reste {len(cours_restants)} cours, et tu finis à {_h(max(e['b'] for e in cours_restants))}.")
    elif cours:
        phrases.append("Tes cours sont finis pour aujourd'hui.")
    elif d.get("vacances"):
        phrases.append(f"Pas de cours : vacances jusqu'au {d['vacances']['reprise'].split(' · ')[0]}.")
    elif d.get("lien"):
        phrases.append("Pas de cours aujourd'hui.")
    rdv = [e for e in reste if e["genre"] == "agenda"]
    connus = {(e["titre"][:160], q) for q, e in _rappels_a_venir(now)}
    autres = [e for e in rdv if (e["titre"], e["a"]) not in connus]      # un rappel est dit dans « Tes rappels », pas deux fois
    if autres:
        phrases.append(f"À l'agenda : {autres[0]['titre']} à {_h(autres[0]['a'])}.")
    elif not phrases and not rdv:
        phrases.append("Rien d'autre à l'agenda aujourd'hui.")
    annules = [e["titre"] for e in d["elements"] if e["annule"]]
    if annules:
        phrases.append(f"Annulé : {', '.join(annules[:3])}.")
    if cours:
        chiffre, unite = str(len(cours_restants or cours)), "cours"
        sous = "restants" if cours_restants and len(cours_restants) < len(cours) else "aujourd'hui"
    elif horaires:
        chiffre, unite, sous = str(len(horaires)), "rendez-vous", "aujourd'hui"
    else:
        chiffre, unite, sous = "Libre", "", "Vacances" if d.get("vacances") else "aujourd'hui"
    minutes = lambda t: t.hour * 60 + t.minute + (1440 if t.date() > now.date() else 0)
    lignes = [[_h(e["a"]), e["titre"] + (f" · {e['lieu']}" if e.get("lieu") else "")] for e in (reste or horaires)[:5]]
    lignes += [["Journée", e["titre"]] for e in tous if e["journee"]][:max(0, 5 - len(lignes))]
    if not lignes and d.get("prochain_cours"):
        lignes = [[d["prochain_cours"]["quand"], d["prochain_cours"]["titre"]]]
    return {"cle": "journee", "titre": "Ta journée", "chiffre": chiffre, "unite": unite, "sous": sous, "lignes": lignes, "dit": " ".join(phrases),
            "forme": {"debut": d["debut_h"] * 60, "fin": d["fin_h"] * 60, "maintenant": minutes(now),
                      "blocs": [[minutes(e["a"]), minutes(e["b"]), e["genre"]] for e in horaires]}}


def _rappels_a_venir(now) -> list:
    """[(quand, rappel)] des sept prochains jours, le plus proche d'abord. Lecture seule."""
    O = sys.modules.get("happy_outils")
    trouves = []
    for e in (O._lire("agenda.json", []) if O else []):
        try:
            quand = datetime.datetime.fromisoformat(e["quand"])
        except (KeyError, ValueError, TypeError):
            continue
        if now <= quand <= now + datetime.timedelta(days=7) and e.get("titre"):
            trouves.append((quand, e))
    return sorted(trouves, key=lambda x: x[0])


def phrase_rappels(now, liste=None) -> str:
    liste = _rappels_a_venir(now) if liste is None else liste
    if not liste:
        return "Aucun rappel dans les sept jours."
    quand, e = liste[0]
    return f"{len(liste)} rappel{_s(len(liste))} dans les sept jours. Le prochain : {e['titre']}, {sys.modules['happy_outils']._quand_fr(quand, now)}."


def _rappels(now):
    if "happy_outils" not in sys.modules:
        return None
    O, liste = sys.modules["happy_outils"], _rappels_a_venir(now)
    return {"cle": "rappels", "titre": "Tes rappels", "chiffre": str(len(liste)), "unite": f"rappel{_s(len(liste))}", "sous": "dans les sept jours",
            "lignes": [[O._quand_fr(q, now), e["titre"]] for q, e in liste[:5]], "dit": phrase_rappels(now, liste), "forme": {"nombre": len(liste)}}


def _devoirs(now):
    D = sys.modules.get("happy_devoirs")
    if not D or not (D.relie() or D._cache().get("maj")):
        return None
    jour = now.date()
    limite = (jour + datetime.timedelta(days=7)).isoformat()
    # ceux d'aujourd'hui comptent tant que la journée de cours n'est pas finie
    liste = sorted((x for x in D.devoirs() if not x["fait"] and jour.isoformat() <= x["date"] <= limite
                    and (x["date"] > jour.isoformat() or now.hour < 17)), key=lambda x: x["date"])
    quand = lambda x: D._jour_fr(datetime.date.fromisoformat(x["date"]), now)
    if liste:
        phrases = [f"{len(liste)} devoir{_s(len(liste))} à rendre dans les sept jours. Le prochain : {liste[0]['matiere']}, pour {quand(liste[0])}."]
    else:
        phrases = ["Aucun devoir à rendre cette semaine."]
    hier = (jour - datetime.timedelta(days=1)).isoformat()
    neuves = sorted((x for x in D.notes() if x.get("saisie") and x["saisie"] >= hier), key=lambda x: x["saisie"], reverse=True)
    if neuves:
        phrases.append(f"Nouvelle note : {neuves[0]['matiere']} {D._note_txt(neuves[0])}.")
    alerte = None
    proches = [x for x in liste if x["date"] <= (jour + datetime.timedelta(days=1)).isoformat()]
    if proches and now.hour >= 17:
        matieres = ", ".join(dict.fromkeys(x["matiere"] for x in proches[:3]))
        alerte = {"etat": "À rendre demain", "gravite": 1, "dit": f"Mais tu as encore {len(proches)} devoir{_s(len(proches))} à rendre demain : {matieres}.",
                  "question": "Je te le rappelle dans une heure ?",
                  "actions": [{"nom": "Rappelle-moi dans une heure", "phrase": "Rappelle-moi mes devoirs dans une heure", "faire": lambda: _rappeler(matieres)}]}
    return {"cle": "devoirs", "titre": "Tes devoirs", "chiffre": str(len(liste)), "unite": f"devoir{_s(len(liste))}", "sous": "dans les sept jours",
            "lignes": [[quand(x), x["matiere"] + (" · interro" if x["interro"] else "")] for x in liste[:5]], "dit": " ".join(phrases), "alerte": alerte,
            "forme": {"feuilles": [bool(x["interro"]) for x in liste[:9]]}}


def _rappeler(matieres: str) -> str:
    O = sys.modules.get("happy_outils")
    return O.ajouter_evenement(f"Devoirs pour demain : {matieres}", "dans 1 heure") if O else "Je n'ai pas pu créer le rappel."


def _meteo(now):
    ville = str(_core.CONFIG.get("ville_par_defaut") or "").strip()
    d = _core.previsions_brutes(ville) if ville else None
    if not d or not d.get("weather"):
        return None
    j, ici = d["weather"][0], (d.get("current_condition") or [{}])[0]
    heures = j.get("hourly") or []
    a_venir = [h for h in heures if int(h.get("time") or 0) // 100 + 3 > now.hour] or heures[-1:]
    pluie = max((int(h.get("chanceofrain") or 0) for h in a_venir), default=0)
    ciel = _core._valeur_wttr(ici.get("lang_fr")) or _core._valeur_wttr(ici.get("weatherDesc")) or ""
    temp = str(ici.get("temp_C") or "").strip()
    if not re.fullmatch(r"-?\d+", temp):
        return None
    mini, maxi = j.get("mintempC", "?"), j.get("maxtempC", "?")
    phrases = [f"Il fait {temp} degrés à {ville}."] + ([ciel + "."] if ciel else []) + [f"Aujourd'hui, de {mini} à {maxi} degrés."]
    if pluie >= 60:
        phrases.append("Prends un parapluie, la pluie est probable.")
    forme = {}
    try:
        zone = d["nearest_area"][0]
        forme = {"lat": float(zone["latitude"]), "lon": float(zone["longitude"])}
    except (KeyError, IndexError, TypeError, ValueError):
        pass                                          # pas de coordonnées : le globe tourne sans repère
    return {"cle": "meteo", "titre": "Météo", "chiffre": temp, "unite": "°C", "sous": ville, "dit": " ".join(phrases), "forme": forme,
            "lignes": [["Ciel", ciel or "—"], ["Mini / maxi", f"{mini} / {maxi} °C"], ["Risque de pluie", f"{pluie} %"]]
            + ([["Vent", f"{ici['windspeedKmph']} km/h"]] if ici.get("windspeedKmph") else [])}


def _mails(now):
    C = vars(_core).get("_courrier")
    return C.source(now) if C is not None else None


def _pc(now):
    import psutil
    cpu, ram = psutil.cpu_percent(interval=0.6), psutil.virtual_memory().percent
    u = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\" if os.name == "nt" else "/")
    plein, libre = round(100 * (1 - u.free / u.total)), u.free / GO
    batterie = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    lignes = [["Processeur", f"{cpu:.0f} %"], ["Mémoire", f"{ram:.0f} %"], ["Disque", f"{plein} %"], ["Place libre", f"{_nombre(libre)} Go"]]
    if batterie is not None:
        lignes.append(["Batterie", f"{batterie.percent:.0f} %" + (" · secteur" if batterie.power_plugged else "")])
    analyser = {"nom": "Analyse mon PC", "phrase": "Oui, analyse mon PC", "faire": _analyser_pc}
    alerte = None
    if libre < 8 or plein >= 96:
        alerte = {"etat": "Disque presque plein", "gravite": 3, "dit": f"Mais ton disque est presque plein : il reste {_nombre(libre)} gigas.",
                  "question": "Je cherche ce que je peux libérer ?", "actions": [dict(analyser, nom="Cherche quoi libérer")]}
    elif ram >= 92:
        alerte = {"etat": "Mémoire saturée", "gravite": 2, "dit": f"Mais la mémoire de ton PC est saturée, à {ram:.0f} pour cent.",
                  "question": "J'analyse ce qui la remplit ?", "actions": [analyser]}
    elif batterie is not None and not batterie.power_plugged and batterie.percent <= 15:
        alerte = {"etat": "Batterie faible", "gravite": 2, "dit": f"Mais ta batterie est à {batterie.percent:.0f} pour cent. Pense à brancher ton PC.", "question": "", "actions": []}
    charge = "Ton PC est tranquille." if cpu < 60 else "Ton PC travaille beaucoup."
    return {"cle": "pc", "titre": "Ton PC", "chiffre": f"{cpu:.0f}", "unite": "%", "sous": "processeur", "lignes": lignes, "alerte": alerte,
            "dit": " ".join([charge, f"Processeur à {cpu:.0f} pour cent, {_nombre(libre)} gigas libres sur le disque."]),
            "forme": {"niveaux": [round(cpu), round(ram), plein]}}


def _analyser_pc() -> str:
    docteur = vars(_core).get("_docteur")
    if docteur is None:
        return "Le Docteur PC n'est pas disponible."
    threading.Thread(target=docteur.analyser_et_proposer, daemon=True, name="happy-point-docteur").start()
    return "J'analyse ton PC. Je te dis ce que je trouve dans une minute."


def _github(now):
    G = vars(_core).get("_github")
    p = G.pour_le_point() if G is not None else None
    if not p:
        return None
    n, jours = p["commits"], p["jours"]
    rates = [x for x in p["depots"] if x["tests"] == "echec"]
    dit = f"Sur GitHub, {n} modification{_s(n)} en sept jours." if n else "Sur GitHub, rien de nouveau cette semaine."
    if not rates and any(x["tests"] == "ok" for x in p["depots"]):
        dit += " Les derniers tests sont réussis."
    if p["demandes"]:
        dit += f" {p['demandes']} demande{_s(p['demandes'])} de fusion à relire."
    etats = {"ok": "tests réussis", "echec": "tests en échec", "en_cours": "tests en cours"}
    alerte = None
    if p["bloque"]:
        depot = p["bloque"]
        alerte = {"etat": "Envoi bloqué", "gravite": 4, "dit": f"Mais ton envoi de {depot.split('/')[-1]} est bloqué : des tests ont échoué.", "question": "Je corrige ?",
                  "actions": [{"nom": "Corrige", "phrase": "Oui, corrige les erreurs", "faire": lambda: G.corriger(depot)}]}
    elif rates:
        x = rates[0]
        voir = {"nom": "Montre l'erreur", "phrase": "Montre-moi l'erreur", "faire": lambda: _voir(x["lien"])}
        corrige = {"nom": "Corrige", "phrase": "Oui, corrige les erreurs", "faire": lambda: G.corriger(x["depot"])}
        alerte = {"etat": "Tests en échec", "gravite": 4, "dit": f"Mais des tests échouent sur {x['nom']}.",
                  "question": "Je corrige ?" if x["corrigeable"] else "Je te montre l'erreur ?", "actions": [corrige, voir] if x["corrigeable"] else [voir]}
    return {"cle": "github", "titre": "Ton GitHub", "chiffre": str(n), "unite": f"modification{_s(n)}", "sous": "en sept jours", "dit": dit, "alerte": alerte,
            "lignes": [[x["nom"], etats.get(x["tests"], f"{x['commits']} cette semaine")] for x in p["depots"]], "forme": {"jours": jours}}


def _voir(lien: str) -> str:
    if not lien.startswith("https://github.com/"):
        return "GitHub ne m'a pas donné l'adresse de cette erreur."
    import webbrowser
    webbrowser.open(lien)
    return "Voilà l'erreur, dans ton navigateur."


SOURCES = [("journee", _journee), ("rappels", _rappels), ("devoirs", _devoirs), ("mails", _mails), ("meteo", _meteo), ("pc", _pc), ("github", _github)]


def _lancer(now, arrivee=None, sources=None) -> tuple:
    """Interroge toutes les sources en même temps : (ce qu'elles ont trouvé, leurs fils). `arrivee(sujet)` est appelé dès qu'une répond."""
    trouve = {}

    def lire(cle, source):
        sujet = None
        try:
            sujet = source(now)
            if sujet and arrivee:
                arrivee(sujet)
        except Exception:
            _core.logger.warning("Point : source « %s » muette.", cle, exc_info=True)
        trouve[cle] = sujet
    fils = [threading.Thread(target=lire, args=s, daemon=True, name=f"happy-point-{s[0]}") for s in (SOURCES if sources is None else sources)]
    for f in fils:
        f.start()
    return trouve, fils


def _pire(liste: list):
    return max((s for s in liste if s.get("alerte")), key=lambda s: s["alerte"]["gravite"], default=None)


def rassembler(now=None, delai: float = SOURCES_S, sources=None) -> list:
    """Les sujets qui ont répondu à temps ; celui qui a un souci (le plus grave) passe en dernier."""
    limite = time.time() + delai
    sources = SOURCES if sources is None else sources
    trouve, fils = _lancer(now or datetime.datetime.now(), None, sources)
    for f in fils:
        f.join(max(0.0, limite - time.time()))
    liste = [trouve[cle] for cle, _source in sources if trouve.get(cle)]
    pire = _pire(liste)
    if pire is not None:
        liste.append(liste.pop(next(i for i, s in enumerate(liste) if s is pire)))
    return liste


# ============================================================
# LES SOUS-TITRES, MOT À MOT
# ============================================================
def _morceaux(texte: str) -> tuple:
    """Les mots, et ce qui les sépare. Le japonais n'a pas d'espaces : des petits groupes, sans rien entre eux."""
    mots = texte.split()
    if any(re.search(r"[\u3040-\u30ff\u4e00-\u9fff]{6}", m) for m in mots):
        return re.findall(r"[^\s、。！？]{1,4}[、。！？]*", texte), ""
    return mots, " "


def minuter(texte: str, chemin: str = "", duree: float = 0.0) -> list:
    """[[mot, seconde où il se dit]]. Les mots se partagent les moments où la voix s'entend, selon leur longueur :
    les silences du fichier son tombent ainsi entre les mots, au lieu de décaler toute la suite."""
    mots, _colle = _morceaux(texte)
    # un chiffre se dit bien plus long qu'il ne s'écrit
    poids = [max(1.0, len(re.findall(r"[^\W\d_]", m)) + 3.0 * len(re.findall(r"\d", m)) + (4.0 if re.search(r"[\u3040-\u9fff]", m) else 0)) for m in mots]
    total, pas, env = sum(poids) or 1.0, 0.03, None
    if chemin:
        try:
            env = _core._calculer_enveloppe_wav(chemin, pas)
        except Exception:
            env = None
    parole = [i * pas for i, v in enumerate(env or []) if v > 0.06] or [i * pas for i in range(max(1, int(duree / pas)))]
    sortie, vu = [], 0.0
    for m, p in zip(mots, poids):
        sortie.append([m, round(parole[min(len(parole) - 1, int(vu / total * len(parole)))], 2)])
        vu += p
    return sortie


# ============================================================
# LA SCÈNE
# ============================================================
def _evt(acte: str, **d):
    _core.evenement_interface("point", acte=acte, **d)


def regler(cle: str, valeur=None) -> dict:
    """Ce que dit la page : elle est prête, elle ne peut pas (trop petite, réduite), tu as répondu, ou tu as fermé le point."""
    if cle in ("prete", "impossible") and valeur == _page.get("id"):
        _page["prete"] = cle == "prete"
    elif cle == "repondre":                                       # un bouton pendant la question : HAPPY se tait, ta réponse suit
        arreter()
    elif cle == "fermer":
        _attente.clear()
        arreter()
    return etat()


def etat() -> dict:
    return {"en_cours": _joue["en_cours"]}


def en_cours() -> bool:
    return _joue["en_cours"]


def deja_dite(texte: str) -> bool:
    """Le texte rendu à la fin du point vient d'être dit en entier : parler() l'affiche seulement."""
    dite, _joue["dite"] = _joue["dite"], ""
    return bool(texte) and texte == dite


def arreter():
    _joue["stop"].set()
    if _joue["en_cours"]:
        _core.arreter_parole()


def _ouvrir_page(titre: str = "") -> bool:
    _page.clear()
    _page["id"] = int(time.time() * 1000)
    _evt("ouvrir", id=_page["id"], **({"titre": titre} if titre else {}))
    limite = time.time() + PAGE_S
    while "prete" not in _page and time.time() < limite:
        time.sleep(0.03)
    return bool(_page.get("prete"))


def _dossier_voix() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "voix", "point")


def _rogner(chemin: str):
    """Enlève le blanc au début et à la fin d'un fichier de voix : deux phrases s'enchaînent sans trou."""
    try:
        pas = 0.02
        env = _core._calculer_enveloppe_wav(chemin, pas) or []
        parle = [i for i, v in enumerate(env) if v > 0.05]
        if not parle:
            return
        a, b = max(0, parle[0] - 2), min(len(env), parle[-1] + 5)            # une fin de mot s'éteint doucement : 80 ms de marge
        if a + len(env) - b < 5:
            return
        with wave.open(chemin, "rb") as f:
            format_, taille = f.getparams(), int(f.getframerate() * pas)
            f.setpos(a * taille)
            son = f.readframes((b - a) * taille)
        with wave.open(chemin + ".part", "wb") as f:
            f.setparams(format_)
            f.writeframes(son)
        os.replace(chemin + ".part", chemin)
    except Exception:
        _core.logger.warning("Point : blanc de la voix non enlevé.", exc_info=True)


def _phrases(texte: str) -> list:
    """Une phrase à la fois : la première est prête bien avant tout le texte, et les sous-titres restent courts."""
    sortie = []
    for x in re.split(r"(?<=[.!?])\s+|(?<=[。！？])\s*", texte.strip()):
        if x and sortie and min(len(x), len(sortie[-1])) < 26:
            sortie[-1] += ("" if sortie[-1][-1] in "。！？" else " ") + x
        elif x:
            sortie.append(x)
    return sortie


def _preparer(texte: str, dossier: str) -> dict:
    """Une phrase prête à dire : son fichier, sa durée et ses mots minutés. Tout est calculé avant, rien au moment de parler."""
    chemin = ""
    try:
        if not _core.VOIX_COUPEE.is_set():
            chemin = happy_scene._fabriquer_voix(texte, dossier)
            if chemin:
                _rogner(chemin)
    except Exception:
        _core.logger.exception("Point : voix.")
        chemin = ""
    parle = happy_scene._duree_wav(chemin) if chemin else len(texte) / LECTURE + 0.5
    return {"texte": texte, "chemin": chemin, "duree": parle, "mots": minuter(texte, chemin, parle), "colle": _morceaux(texte)[1]}


def _encore(generation: int) -> bool:
    return not (_joue["stop"].is_set() or _core.ARRET_TOUR.is_set() or _core._GENERATION_PAROLE != generation)


def _patienter(limite: float, generation: int) -> bool:
    while time.time() < limite:
        if not _encore(generation):
            return False
        time.sleep(min(0.02, max(0.001, limite - time.time())))
    return _encore(generation)


def _dire(p: dict, generation: int, montrer) -> bool:
    """Montre et dit une phrase. False : tu as coupé la parole à HAPPY."""
    chemin = "" if _core.VOIX_COUPEE.is_set() else p["chemin"]
    if not _encore(generation):
        return False
    montrer({"duree": round(p["duree"], 2), "mots": p["mots"], "colle": p["colle"]})
    fin = time.time() + p["duree"]
    if chemin:
        _core._noter_parole(p["texte"])
        with _core.je_parle():
            if _core._jouer_fichier_audio(chemin):
                fin = 0.0                                            # la voix est finie : on enchaîne
    return _patienter(fin, generation)


def jouer(now=None, quoi=None) -> str:
    """Le point mis en scène. "" : la page ne peut pas le montrer. Sinon tout ce qui a été dit, pour la conversation.
    `quoi` : une autre scène que le point (happy_absence.scene) : {"titre", "accueil", "sources", "fin", "rien", "silence"}."""
    if _joue["en_cours"]:                                         # redemandé pendant un point : il recommence
        arreter()
        limite = time.time() + 2.0
        while _joue["en_cours"] and time.time() < limite:
            time.sleep(0.03)
        if _joue["en_cours"]:
            return ""
    now, quoi = now or datetime.datetime.now(), quoi or {}
    sources, silence = quoi.get("sources", SOURCES), quoi.get("silence", SILENCE_S)
    stop = threading.Event()                                      # un par point : une source en retard ne dérange pas le suivant
    _joue.update(en_cours=True, dite="", stop=stop)
    _attente.clear()
    dits, fini = [], False
    try:
        if not _ouvrir_page(quoi.get("titre", "")):
            return ""
        _core.arreter_parole()
        generation = _core._GENERATION_PAROLE                     # elle change dès que tu coupes la parole à HAPPY
        shutil.rmtree(_dossier_voix(), ignore_errors=True)        # les phrases d'hier ne resserviront pas
        prenom = _core.prenom_utilisateur()
        salut = "Bonjour" if 5 <= now.hour < 18 else "Bonsoir"
        accueil = " ".join([f"{salut} {prenom}." if prenom else f"{salut}.", quoi.get("accueil", "Voici où tu en es.")])
        montres, verrou, prises, attend = [], threading.Lock(), queue.Queue(), {"depuis": 0.0}

        def arrivee(s):                                           # son panneau s'affiche tout de suite, même si HAPPY parle d'autre chose
            with verrou:
                montres.append(s)
                if not stop.is_set():
                    _evt("sujets", sujets=[dict({k: v for k, v in x.items() if k not in ("alerte", "dit")}, souci=(x.get("alerte") or {}).get("etat", "")) for x in montres])
        texte = _core._dans_ma_langue(accueil)
        # le bonjour est gardé d'un point à l'autre : il part aussitôt
        bonjour = _preparer(texte, _dossier_voix() if quoi else os.path.join(_core.DOSSIER_DONNEES, "voix", "bonjour"))
        trouve, _fils = _lancer(now, arrivee, sources)
        limite = time.time() + SOURCES_S

        def ajouter(sujet, acte, dit):
            n = montres.index(sujet) if sujet else -1
            for i, x in enumerate(_phrases(_core._dans_ma_langue(dit))):
                if stop.is_set():
                    return
                prises.put((n, acte if i == 0 else "dire", dit if i == 0 else "", sujet, _preparer(x, _dossier_voix())))

        def tout_preparer():
            """Le premier sujet qui a répondu passe le premier ; la suite se prépare pendant que HAPPY parle. Les soucis attendent la fin."""
            faits = set()
            try:
                while not stop.is_set():
                    pret = next((c for c, _source in sources if c not in faits and c in trouve), None)
                    if pret:
                        faits.add(pret)
                        if trouve[pret] and not trouve[pret].get("alerte"):
                            ajouter(trouve[pret], "sujet", trouve[pret]["dit"])
                    elif len(faits) == len(sources) or time.time() > limite or (attend["depuis"] and time.time() - attend["depuis"] > silence):
                        break
                    else:
                        time.sleep(0.03)
                soucis = [trouve[c] for c, _source in sources if c in faits and trouve[c] and trouve[c].get("alerte")]
                pire = _pire(soucis)
                for s in soucis:
                    if s is not pire:
                        ajouter(s, "sujet", s["dit"])
                if pire:
                    ajouter(pire, "alerte", f"{pire['alerte']['dit']} {pire['alerte']['question']}".strip())
                else:
                    ajouter(None, "calme", quoi.get("fin", "Tout va bien de mon côté.") if any(trouve.get(c) for c in faits) else quoi.get("rien", "Je n'ai rien à te montrer pour l'instant."))
            except Exception:
                _core.logger.exception("Point : préparation.")
            finally:
                prises.put(None)
        threading.Thread(target=tout_preparer, daemon=True, name="happy-point-voix").start()
        with _core.surveiller_interruption(bool(getattr(_core._local_lecteur, "vocal", False))):
            dits.append(accueil)
            debut, mini, dernier = time.time(), ACCUEIL_S, ""
            if not _dire(bonjour, generation, lambda d: _evt("dire", **d)):
                return _coupe(dits)
            while True:
                try:
                    prise = prises.get(timeout=0.03)
                except queue.Empty:
                    attend["depuis"] = attend["depuis"] or time.time()
                    if not _encore(generation):
                        return _coupe(dits, dernier == "alerte")
                    continue
                attend["depuis"] = 0.0
                if prise is None:
                    break
                n, acte, dit, sujet, p = prise
                boutons = []
                if dit:                                           # un nouveau sujet ; sinon, la suite du même
                    if not _patienter(max(debut + mini, time.time() + SOUFFLE_S), generation):
                        return _coupe(dits)
                    debut, mini, dernier = time.time(), SUJET_S, acte
                    dits.append(dit)
                    if acte == "alerte" and sujet["alerte"]["actions"]:
                        _attente.update(actions=sujet["alerte"]["actions"], t=time.time())      # tu peux répondre avant la fin de la phrase
                        boutons = [{"nom": x["nom"], "phrase": x["phrase"]} for x in sujet["alerte"]["actions"]]
                if not _dire(p, generation, lambda d, acte=acte, n=n, boutons=boutons: _evt(acte, **d, **({} if acte == "dire" else {"n": n, "boutons": boutons}))):
                    return _coupe(dits, dernier == "alerte")
            if _attente:
                _attente["t"] = time.time()
        fini = True
        _joue["dite"] = " ".join(dits)
        return _joue["dite"]
    finally:
        stop.set()                                       # une source en retard n'ajoute plus rien
        _joue["en_cours"] = False
        _evt("fin", fini=fini, question=bool(_attente))


def _coupe(dits: list, question: bool = False) -> str:
    if question and _attente:
        _attente["t"] = time.time() - ATTENTE_S + 20              # coupé par ta réponse à la question : elle arrive juste après
    else:
        _attente.clear()
    _joue["dite"] = " ".join(dits)                                # déjà entendu : affiché, pas redit
    return _joue["dite"]


# ============================================================
# LES PHRASES
# ============================================================
_RE_POINT = re.compile(r"^(?:(?:tu peux|peux[ -]tu|vas y|allez) )?(?:(?:me |nous )?(?:fais|fait|faire|donne|donner|fasse)(?:[ -](?:moi|nous))? |on fait )?"
                       r"(?:(?:le|un|mon|petit|un petit) )?(?:point(?: (?:du (?:matin|jour|soir)|complet|sur (?:ma|la) (?:journee|situation)))?|(?:une )?mise a jour|(?:mon |le |un )?briefing(?: du (?:matin|jour))?)"
                       r"(?: (?:stp|s'il te plait|maintenant))*$")
_RE_OU = re.compile(r"^(?:alors )?(?:quoi de neuf(?: aujourd'hui)?|ou (?:est ce qu'?)?on en est|ou en (?:est on|sommes nous|suis je))$")
_RE_NON = re.compile(r"^(?:non|nan|plus tard|pas maintenant|laisse(?: tomber)?|ignore)(?: merci)?$")


def _repondre(n: str):
    """Ta réponse à la question de la fin (un bouton envoie la même phrase) ; None si tu parles d'autre chose."""
    if not _attente:
        return None
    actions, t = _attente["actions"], _attente["t"]
    _attente.clear()
    if time.time() - t > ATTENTE_S:
        return None
    if _RE_NON.match(n):
        _evt("fermer")
        return "Très bien, on verra ça plus tard."
    choix = next((a for a in actions if n in (happy_scene._norm(a["phrase"]), happy_scene._norm(a["nom"]))), None)
    if choix is None and happy_scene._RE_OUI.match(n) and len(n.split()) <= 3:
        choix = actions[0]
    if choix is None:
        return None
    _evt("fermer")
    return choix["faire"]() if choix["faire"] else None           # sans « faire » : ta phrase continue vers le module qui attend ta réponse


def traiter_reflexe(t: str, original: str = ""):
    if getattr(_core._local_lecteur, "capture", None) is not None or getattr(_core._local_lecteur, "distant", False):
        return None                                               # demandé depuis le téléphone : happy_matin répond par écrit
    n = happy_scene._norm(original or t)
    r = _repondre(n)
    if r:
        return r
    return jouer() or None if _RE_POINT.match(n) or _RE_OU.match(n) else None


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.insert(0, sys.modules[__name__])                 # la réponse à sa question passe avant tout le reste
