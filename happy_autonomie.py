"""
H.A.P.P.Y. -- DOCTEUR PC, AUTONOMIE : pilote automatique et mode Boost
========================================================================
Une règle : HAPPY fait SEUL uniquement ce qui s'annule, il vérifie, et il te prévient après.
Les pilotes, le BIOS, la restauration du système et tout ce qui demande l'autorisation de Windows restent ton « oui ».

PILOTE AUTOMATIQUE (une fois par jour, quand tu ne te sers pas du PC depuis 5 min, jamais en plein écran) :
    analyse -> applique les réparations CONSEILLÉES qui sont sans droits admin, sans risque et annulables ou sans effet
    sur tes fichiers (caches, temporaires, rapports de plantage, cache DNS, programmes inutiles au démarrage, profil de
    HAPPY) -> re-mesure -> si la note BAISSE, il annule lui-même ce qui s'annule -> il te dit ce qu'il a fait.
    Ce qui demande l'autorisation de Windows (DNS, carte réseau…) est seulement PROPOSÉ : tu réponds « oui ».

MODE BOOST (à la demande, ou tout seul quand un jeu passe au premier plan) :
    l'appli au premier plan passe en priorité « supérieure à la normale », les programmes de fond qui prennent du
    processeur passent en priorité basse (jamais Windows, l'antivirus, l'anti-triche, ni ta voix : Discord, TeamSpeak,
    OBS, Spotify…), mode d'alimentation « performances maximales » sur secteur, et HAPPY met en pause ses propres
    travaux de fond. Tout revient comme avant à la fin, programme par programme.
    Ce qu'il ne fait PAS : suspendre Windows Update ou l'indexation (il faudrait les droits admin à chaque fois).
"""
import os
import re
import subprocess
import threading
import time

try:
    import psutil
except ImportError:                       # pragma: no cover
    psutil = None

WINDOWS = os.name == "nt"
_core = None
_DR = None                               # happy_docteur (branché par enregistrer)
_verrou = threading.RLock()

# ====================================================================== 1. PILOTE AUTOMATIQUE
AUTO_PERMIS = ("vider_temp", "vider_dumps", "vider_miniatures", "vider_cache_edge", "vider_cache_chrome", "vider_dns",
               "demarrage:", "adapter_happy:")
PERIODE_AUTO = 20 * 3600
INACTIF_S = 300


def choisir_auto(analyse: dict) -> tuple:
    """(à faire seul, à proposer) depuis une analyse du Docteur PC (pur, testable)."""
    seul, proposer = [], []
    for c in (analyse or {}).get("categories", {}).values():
        for r in c.get("recos", []):
            if not r.get("coche"):
                continue
            permis = any(r["id"] == p or (p.endswith(":") and r["id"].startswith(p)) for p in AUTO_PERMIS)
            if permis and not r.get("admin") and r.get("risque") == "aucun":
                seul.append(r)
            elif r.get("risque") in ("aucun", "faible") and not r["id"].startswith(("pilote", "restaur", "verifier", "test_")):
                proposer.append(r)
    return seul, proposer


def peut_tourner(maintenant: float, derniere: float, inactif_s: float, plein_ecran: bool, secteur: bool, batterie_pct, occupe: bool) -> str:
    """'' si le pilote automatique peut passer maintenant, sinon la raison (pur, testable)."""
    if occupe:
        return "Docteur PC déjà occupé"
    if maintenant - (derniere or 0) < PERIODE_AUTO:
        return "déjà passé aujourd'hui"
    if plein_ecran:
        return "plein écran (jeu, vidéo)"
    if inactif_s < INACTIF_S:
        return "tu utilises le PC"
    if not secteur and (batterie_pct or 0) < 50:
        return "sur batterie faible"
    if _boost.etat["actif"]:
        return "Boost actif"
    return ""


def tour_auto(force: bool = False) -> dict:
    """Un passage du pilote automatique ; renvoie ce qui a été fait (et le dit à l'utilisateur)."""
    if not force and not _core.CONFIG.get("docteur_autopilote", True):
        return {"ok": False, "message": "Pilote automatique désactivé."}
    _core.CONFIG["autopilote_dernier"] = time.time()
    _core.sauvegarder_config()
    r = _DR.analyser_maintenant()
    if not r.get("ok"):
        return r
    avant = r["score"]
    seul, proposer = choisir_auto(_DR._etat["analyse"])
    fait = {"ok": True, "faits": [], "annules": [], "proposes": [x["titre"] for x in proposer], "avant": avant}
    if seul:
        res = _DR.appliquer([x["id"] for x in seul])
        apres = (_DR._etat.get("analyse") or {}).get("score", avant)
        fait["apres"] = apres
        entrees = [e for e in res.get("entrees", []) if e.get("ok") and e["id"] != "restauration"]
        fait["faits"] = [f"{e['titre']} ({e['resultat']})" for e in entrees]
        fait["definitifs"] = [e["titre"] for e in entrees if not e.get("annulable") and e["id"].startswith(("vider_temp", "vider_dumps", "vider_mini", "vider_cache"))]
        if None not in (avant, apres) and apres < avant - 5:                         # pire qu'avant : on défait ce qui se défait
            for e in entrees:
                if e.get("annulable"):
                    a = _DR.annuler(e.get("seq", ""))
                    if a.get("ok"):
                        fait["annules"].append(e["titre"])
    if proposer:
        _DR._etat["attente"] = {"ids": [x["id"] for x in proposer], "t": time.time(), "tour": _DR._tour[0]}
    fait["message"] = phrase_auto(fait)
    if fait["faits"] or fait["proposes"]:
        _DR._annoncer({"ok": True, "message": fait["message"]})
    _core.logger.info("Pilote automatique : %s", fait["message"])
    return fait


def phrase_auto(f: dict) -> str:
    """Le compte rendu du pilote automatique (pur, testable)."""
    if not f.get("faits") and not f.get("proposes"):
        return "Pilote automatique : rien à faire, ton PC est propre."
    morceaux = []
    if f.get("faits"):
        morceaux.append("Pendant ta pause, j'ai fait seul : " + " ; ".join(f["faits"]) + ".")
        if f.get("apres") is not None and f.get("avant") is not None and f["apres"] != f["avant"]:
            morceaux.append(f"Note de santé : {f['avant']} → {f['apres']}.")
        if f.get("annules"):
            morceaux.append("La note avait baissé, donc j'ai annulé : " + " ; ".join(f["annules"]) + ".")
        elif f.get("definitifs"):
            morceaux.append("Les fichiers temporaires effacés ne reviennent pas ; "
                            + ("les autres changements s'annulent dans le Docteur PC (Historique)." if len(f["definitifs"]) < len(f["faits"]) else "aucun réglage n'a changé."))
        else:
            morceaux.append("Tout s'annule dans le Docteur PC (Historique).")
    if f.get("proposes"):
        morceaux.append("Il me faut ton accord pour : " + " ; ".join(f["proposes"][:4]) + ". Réponds « oui » si tu veux que je le fasse.")
    return " ".join(morceaux)


def _boucle_auto():
    time.sleep(600)
    while True:
        try:
            pc = getattr(_core, "_pc", None)
            inactif = pc.inactivite_secondes() if pc else 0
            plein = pc.fenetre_active_plein_ecran() if pc else False
            b = psutil.sensors_battery() if psutil else None
            raison = peut_tourner(time.time(), float(_core.CONFIG.get("autopilote_dernier") or 0), inactif, plein,
                                  bool(b.power_plugged) if b else True, b.percent if b else 100, bool(_DR._etat.get("en_cours")))
            if _core.CONFIG.get("docteur_autopilote", True) and not raison:
                tour_auto()
        except Exception:
            _core.logger.exception("Pilote automatique.")
        time.sleep(300)


# ====================================================================== 2. MODE BOOST
# Jamais en priorité basse : la voix, le stream, la musique et ce qui protège le PC.
GARDER = {"discord.exe", "teamspeak.exe", "ts3client_win64.exe", "mumble.exe", "obs64.exe", "obs32.exe", "streamlabs obs.exe",
          "spotify.exe", "nvcontainer.exe", "nvidia share.exe", "audiodg.exe", "msedgewebview2.exe", "steam.exe",
          "gamebar.exe", "gamebarftserver.exe", "xboxgamebarwidgets.exe", "medal.exe", "rtss.exe", "msiafterburner.exe"}
HAUTE = getattr(psutil, "ABOVE_NORMAL_PRIORITY_CLASS", -5) if psutil else -5
BASSE = getattr(psutil, "BELOW_NORMAL_PRIORITY_CLASS", 10) if psutil else 10
NORMALE = getattr(psutil, "NORMAL_PRIORITY_CLASS", 0) if psutil else 0
GUID_PERF_MAX = "ded574b5-45a0-4f42-8737-46345c09c238"          # Windows 11 : mode d'alimentation « Performances optimales »


def a_calmer(procs: list, premier_plan: str, proteges, famille_happy: set) -> list:
    """Programmes de fond à passer en priorité basse (pur, testable) : ils prennent du processeur, ne sont ni au
    premier plan, ni protégés, ni la voix / le stream, ni HAPPY."""
    out = []
    for p in procs:
        nom = str(p.get("nom", "")).lower()
        if (nom == premier_plan.lower() or proteges(nom) or nom in GARDER or p.get("pid") in famille_happy
                or (p.get("cpu") or 0) < 2 or p.get("nice") not in (None, NORMALE)):
            continue
        out.append(p)
    return out


def est_jeu(pp, plein_ecran: bool, famille_happy: set, proteges, classer) -> bool:
    """La fenêtre au premier plan est-elle un jeu ? (pur, testable). HAPPY lui-même (sa fenêtre en plein écran, le
    scanner…) et les composants de Windows ne comptent jamais comme un jeu, même en plein écran."""
    if not pp:
        return False
    pid, nom, titre = pp
    if pid in famille_happy or proteges(nom) or nom.lower() in GARDER:
        return False
    return classer(os.path.splitext(nom)[0], titre, plein_ecran) == "jeu"


def _premier_plan():
    """(pid, nom, titre) de la fenêtre au premier plan."""
    if not WINDOWS:
        return None
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    h = u.GetForegroundWindow()
    if not h:
        return None
    pid = wintypes.DWORD(0)
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    n = u.GetWindowTextLengthW(h)
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(h, buf, n + 1)
    try:
        nom = psutil.Process(pid.value).name()
    except Exception:
        return None
    return pid.value, nom, buf.value


def _identite(p) -> dict:
    return {"pid": p.pid, "nom": p.name(), "creation": p.create_time()}


def _meme(i: dict):
    try:
        p = psutil.Process(i["pid"])
        if p.name().lower() == i["nom"].lower() and abs(p.create_time() - i["creation"]) < 0.05:
            return p
    except Exception:
        pass
    return None


def _overlay(guid: str = None):
    """Lit (guid=None) ou règle le mode d'alimentation de Windows 11 (« overlay »). None si indisponible."""
    import ctypes
    import uuid

    class GUID(ctypes.Structure):
        _fields_ = [("d", ctypes.c_byte * 16)]
    try:
        pp = ctypes.windll.powrprof
        if guid is None:
            g = GUID()
            if pp.PowerGetEffectiveOverlayScheme(ctypes.byref(g)) != 0:
                return None
            return str(uuid.UUID(bytes_le=bytes(bytearray(g.d))))
        g = GUID()
        ctypes.memmove(g.d, uuid.UUID(guid).bytes_le, 16)
        return pp.PowerSetActiveOverlayScheme(ctypes.byref(g)) == 0
    except Exception:
        return None


class Boost:
    def __init__(self):
        self.etat = {"actif": False, "auto": False, "appli": "", "raison": "", "depuis": 0.0, "calmes": [], "plan": ""}
        self._premier = None
        self._calmes = []
        self._plan_avant = None          # ("overlay", guid) ou ("plan", guid)
        self._hors_jeu = 0.0

    def activer(self, raison: str = "à ta demande", auto: bool = False) -> dict:
        if psutil is None:
            return {"ok": False, "message": "psutil absent : Boost impossible."}
        with _verrou:
            if self.etat["actif"]:
                return {"ok": True, "message": "Boost déjà actif" + (f" pour « {self.etat['appli']} »." if self.etat["appli"] else ".")}
            import happy_scanner as SC
            moi = SC._famille_happy()
            pp = _premier_plan()
            appli = ""
            if pp and not SC.est_protege(pp[1]) and pp[0] not in moi:
                try:
                    p = psutil.Process(pp[0])
                    if p.nice() == NORMALE:
                        p.nice(HAUTE)
                        self._premier = _identite(p)
                    appli = pp[1]
                except (psutil.Error, OSError):
                    pass
            # programmes de fond : deux lectures du processeur à 0,5 s d'écart
            vus = []
            for p in psutil.process_iter(["pid", "name"]):
                try:
                    p.cpu_percent(None)
                    vus.append(p)
                except psutil.Error:
                    pass
            time.sleep(0.5)
            procs = []
            for p in vus:
                try:
                    procs.append({"p": p, "pid": p.pid, "nom": p.info["name"] or "", "cpu": p.cpu_percent(None), "nice": p.nice()})
                except psutil.Error:
                    pass
            self._calmes = []
            for x in a_calmer(procs, appli, SC.est_protege, moi):
                try:
                    x["p"].nice(BASSE)
                    self._calmes.append(_identite(x["p"]))
                except (psutil.Error, OSError):
                    pass
            plan = self._performances()
            self.etat.update(actif=True, auto=auto, appli=appli, raison=raison, depuis=time.time(), plan=plan,
                             calmes=sorted({c["nom"] for c in self._calmes}))
            if _core:
                _core._boost_actif = True
        noms = self.etat["calmes"]
        msg = ("Boost activé" + (f" pour « {appli} »" if appli else "") + f" ({raison}). "
               + (f"{len(noms)} programme{'s' if len(noms) > 1 else ''} de fond calmé{'s' if len(noms) > 1 else ''}"
                  + (f" ({', '.join(noms[:4])}{'…' if len(noms) > 4 else ''})" if noms else "") + ". " if noms else "Aucun programme de fond à calmer. ")
               + (plan + ". " if plan else "") + "Tout revient comme avant à la fin.")
        return {"ok": True, "message": msg}

    def _performances(self) -> str:
        if not WINDOWS:
            return ""
        b = psutil.sensors_battery()
        if b and not b.power_plugged:
            return "sur batterie : mode d'alimentation inchangé"
        avant = _overlay()
        if avant and avant != GUID_PERF_MAX and _overlay(GUID_PERF_MAX):
            self._plan_avant = ("overlay", avant)
            return "mode d'alimentation « Performances optimales »"
        sortie = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True, text=True, timeout=15,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        m = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", sortie or "", re.I)
        if m and m.group().lower() != "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c":
            r = subprocess.run(["powercfg", "/setactive", "SCHEME_MIN"], capture_output=True, timeout=15,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0:
                self._plan_avant = ("plan", m.group())
                return "mode d'alimentation « Performances élevées »"
        return ""

    def desactiver(self, raison: str = "") -> dict:
        with _verrou:
            if not self.etat["actif"]:
                return {"ok": True, "message": "Le Boost n'est pas actif."}
            rendus = 0
            for i in ([self._premier] if self._premier else []) + self._calmes:
                p = _meme(i)
                if p:
                    try:
                        p.nice(NORMALE)
                        rendus += 1
                    except (psutil.Error, OSError):
                        pass
            if self._plan_avant:
                genre, guid = self._plan_avant
                if genre == "overlay":
                    _overlay(guid)
                else:
                    subprocess.run(["powercfg", "/setactive", guid], capture_output=True, timeout=15,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            duree = int((time.time() - self.etat["depuis"]) / 60)
            appli = self.etat["appli"]
            self.etat.update(actif=False, auto=False, appli="", raison="", calmes=[], plan="")
            self._premier, self._calmes, self._plan_avant = None, [], None
            if _core:
                _core._boost_actif = False
        return {"ok": True, "message": f"Boost terminé{(' (' + raison + ')') if raison else ''} après {duree} min"
                                       + (f" de « {appli} »" if appli else "") + f" : priorités et mode d'alimentation remis comme avant ({rendus} programme{'s' if rendus > 1 else ''})."}

    def surveiller_une_fois(self):
        """Boost automatique : un jeu au premier plan l'allume ; 60 s sans jeu l'éteint (s'il l'avait allumé seul)."""
        pp = _premier_plan()
        jeu = False
        if pp:
            try:
                import happy_proactif as PR
                import happy_scanner as SC
                plein = bool(getattr(_core, "_pc", None) and _core._pc.fenetre_active_plein_ecran())
                jeu = est_jeu(pp, plein, SC._famille_happy(), SC.est_protege, PR.classer)
            except Exception:
                jeu = False
        if jeu and not self.etat["actif"]:
            r = self.activer(f"jeu détecté : {pp[1]}", auto=True)
            _DR._annoncer(r)
            self._hors_jeu = 0.0
        elif self.etat["actif"] and self.etat["auto"]:
            if jeu:
                self._hors_jeu = 0.0
            else:
                self._hors_jeu = self._hors_jeu or time.time()
                if time.time() - self._hors_jeu > 60:
                    _DR._annoncer(self.desactiver("jeu fermé"))


_boost = Boost()


def _boucle_boost():
    time.sleep(30)
    while True:
        try:
            if _core.CONFIG.get("boost_auto", True):
                _boost.surveiller_une_fois()
        except Exception:
            _core.logger.exception("Boost automatique.")
        time.sleep(10)


# ====================================================================== 3. VOIX, INTERFACE
_RE_BOOST_ON = re.compile(r"\b(?:active|lance|mets|allume|passe en)\b.{0,12}\bboost\b|^\W*(?:mode\s+)?boost\W*$|\bboost(?:e|er)?\s+(?:le|mon)\s+pc\b", re.I)
_RE_BOOST_OFF = re.compile(r"\b(?:arr[eê]te|coupe|d[ée]sactive|stop|enl[eè]ve|fin\s+du)\b.{0,12}\bboost\b", re.I)
_RE_AUTO = re.compile(r"\b(?:entretiens?|r[ée]pare|soigne|nettoie|optimise)\b.{0,20}\b(?:pc|ordi|ordinateur)\b.{0,25}\b(?:tout seul|toi[- ]m[eê]me|seul)\b", re.I)


def traiter_reflexe(texte: str):
    t = (texte or "").strip()
    if _RE_BOOST_OFF.search(t):
        return _boost.desactiver("à ta demande")["message"]
    if _RE_BOOST_ON.search(t):
        return _boost.activer("à ta demande")["message"]
    if _RE_AUTO.search(t):
        threading.Thread(target=lambda: tour_auto(force=True), daemon=True, name="happy-autopilote").start()
        return ("Je m'en occupe : j'analyse, je fais seul ce qui s'annule, je vérifie la note avant et après, "
                "et je te demande pour le reste.")
    return None


def etat() -> dict:
    return {"autopilote": bool(_core.CONFIG.get("docteur_autopilote", True)), "autopilote_dernier": _core.CONFIG.get("autopilote_dernier"),
            "boost_auto": bool(_core.CONFIG.get("boost_auto", True)), "boost": dict(_boost.etat)}


def regler(cle: str, valeur=None) -> dict:
    if cle == "autopilote":
        _core.CONFIG["docteur_autopilote"] = bool(valeur)
        _core.sauvegarder_config()
        return {"ok": True}
    if cle == "boost_auto":
        _core.CONFIG["boost_auto"] = bool(valeur)
        _core.sauvegarder_config()
        return {"ok": True}
    if cle == "boost":
        return _boost.activer("à ta demande") if valeur else _boost.desactiver("à ta demande")
    if cle == "auto_maintenant":
        threading.Thread(target=lambda: tour_auto(force=True), daemon=True, name="happy-autopilote").start()
        return {"ok": True, "message": "Pilote automatique lancé : je te dis ce que j'ai fait dans une minute ou deux."}
    return {"ok": False, "message": "Action inconnue."}


def enregistrer(core, docteur):
    global _core, _DR
    _core, _DR = core, docteur
    core.CONFIG.setdefault("docteur_autopilote", True)
    core.CONFIG.setdefault("boost_auto", True)
    core._boost_actif = False
    if WINDOWS and not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle_auto, daemon=True, name="happy-autopilote").start()
        threading.Thread(target=_boucle_boost, daemon=True, name="happy-boost").start()
