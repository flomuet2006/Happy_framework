"""
H.A.P.P.Y. -- automatisations : lancer un MODE (routine) tout seul.

  - à heure fixe (tous les jours, en semaine, le week-end...) : « mode travail à 8 h 30 en semaine » ;
  - quand ton téléphone ARRIVE à la maison ou la QUITTE : « mode maison quand j'arrive » ;
  - une DEMANDE À L'IA à heure fixe : « chaque matin à 7 h, résume-moi l'actualité tech » ; la réponse arrive en
    notification (PC, téléphone, Telegram). Elle est traitée comme une demande du téléphone : sans ouvrir
    d'application, sans éteindre ni envoyer de mail, puisque personne n'est forcément devant l'écran.

Présence : le téléphone est « à la maison » quand Tailscale le joint en direct sur le réseau local (adresse
privée) ; sinon il est « absent » (4G, autre Wi-Fi, Tailscale coupé). C'est une détection de meilleure
volonté : elle exige 2 contrôles concordants pour l'arrivée et 5 pour le départ, pour éviter les fausses alertes.

Les modes ne contiennent que des actions de la liste blanche des routines ; rien d'autre n'est exécuté ici.
"""
import ipaddress
import json
import os
import re
import threading
import time
import uuid

_core = None
_verrou = threading.RLock()
TYPES = ("heure", "arrivee", "depart")
_RE_HEURE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
FENETRE_RATTRAPAGE = 10 * 60      # un PC qui se réveille à 8 h 33 lance quand même le mode de 8 h 30
DELAI_ENTRE_PRESENCES = 10 * 60   # une règle d'arrivée/départ ne se redéclenche pas dans les 10 min
MAX_REGLES = 30


def _chemin() -> str:
    return os.path.join(getattr(_core, "DOSSIER_DONNEES", __import__("happy_chemins").dossier_donnees()), "automatisations.json")


def _lire() -> dict:
    try:
        with open(_chemin(), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d: dict):
    os.makedirs(os.path.dirname(_chemin()), exist_ok=True)
    tmp = _chemin() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, _chemin())


def _modes() -> list:
    mod = getattr(_core, "_routines", None)
    return [m["nom"] for m in mod.liste_pour_interface()] if mod else []


# ---------------------------------------------------------------- règles
def regles() -> list:
    return list(_lire().get("regles") or [])


def creer_regle(mode: str, type_: str, heure: str = "", jours=None, rappel: str = "", unique: bool = False,
                demande: str = "", dire: bool = False) -> tuple:
    """(ok, message). `rappel` : au lieu de lancer un mode, HAPPY dit ce message (arrivée / départ seulement).
    `demande` : à heure fixe, une question posée à l'IA, dont la réponse est envoyée en notification."""
    rappel = re.sub(r"\s+", " ", str(rappel or "")).strip()[:200]
    demande = re.sub(r"\s+", " ", str(demande or "")).strip()[:500]
    if type_ not in TYPES:
        return False, "Type d'automatisation inconnu."
    if demande:
        if type_ != "heure":
            return False, "Une demande programmée se fait à heure fixe."
        mode = ""
    elif rappel:
        if type_ == "heure":
            return False, "Pour un rappel à heure fixe, utilise l'agenda (« rappelle-moi demain à 8 h »)."
        mode = ""
    elif mode not in _modes():
        return False, "Cette routine n'existe pas."
    regle = {"id": uuid.uuid4().hex[:8], "mode": mode, "type": type_, "actif": True}
    if demande:
        regle.update(demande=demande, dire=bool(dire))
    if rappel:
        regle.update(rappel=rappel, unique=bool(unique))
    if type_ == "heure":
        if not _RE_HEURE.match(str(heure)):
            return False, "Heure invalide (format 08:30)."
        j = sorted({int(x) for x in (range(7) if jours is None else jours) if str(x).isdigit() and 0 <= int(x) <= 6})
        if not j:
            return False, "Choisis au moins un jour."
        regle.update(heure=str(heure), jours=j)
    with _verrou:
        d = _lire()
        liste = d.get("regles") or []
        if len(liste) >= MAX_REGLES:
            return False, f"Limite de {MAX_REGLES} automatisations atteinte."
        liste.append(regle)
        d["regles"] = liste
        _ecrire(d)
    return True, "Automatisation enregistrée."


def supprimer_regle(ident: str) -> bool:
    with _verrou:
        d = _lire()
        avant = d.get("regles") or []
        d["regles"] = [r for r in avant if r.get("id") != ident]
        _ecrire(d)
        return len(d["regles"]) != len(avant)


def basculer_regle(ident: str) -> bool:
    with _verrou:
        d = _lire()
        for r in d.get("regles") or []:
            if r.get("id") == ident:
                r["actif"] = not r.get("actif", True)
                _ecrire(d)
                return True
    return False


def definir_telephone(nom: str):
    with _verrou:
        d = _lire()
        d["telephone"] = (nom or "").strip()[:80]
        _ecrire(d)


def telephone() -> str:
    return str(_lire().get("telephone") or "")


def _quand(r: dict) -> str:
    j = r.get("jours") or []
    qui = "tous les jours" if len(j) == 7 else "en semaine" if j == [0, 1, 2, 3, 4] else "le week-end" if j == [5, 6] else \
        ", ".join(["lun", "mar", "mer", "jeu", "ven", "sam", "dim"][x] for x in j)
    return f"{qui} à {r.get('heure')}"


def decrire(r: dict) -> str:
    if r.get("demande"):
        return f"demande « {r['demande'][:70]}{'…' if len(r['demande']) > 70 else ''} » {_quand(r)}"
    if r.get("rappel"):
        return ("« " + r["rappel"] + " » " + ("quand j'arrive à la maison" if r.get("type") == "arrivee" else "quand je quitte la maison")
                + (" (une seule fois)" if r.get("unique") else ""))
    if r.get("type") == "heure":
        j = r.get("jours") or []
        qui = "tous les jours" if len(j) == 7 else "en semaine" if j == [0, 1, 2, 3, 4] else "le week-end" if j == [5, 6] else \
            ", ".join(["lun", "mar", "mer", "jeu", "ven", "sam", "dim"][x] for x in j)
        return f"{qui} à {r.get('heure')}"
    return "quand j'arrive à la maison" if r.get("type") == "arrivee" else "quand je quitte la maison"


# ---------------------------------------------------------------- présence (Tailscale)
def _ts(args, delai=15):
    from happy_mobile import _executer_tailscale
    return _executer_tailscale(args, delai)


def pairs() -> list:
    """Appareils Tailscale du compte (hors ce PC) : [{nom, os, ip, en_ligne}]."""
    code, sortie = _ts(["status", "--json"], 8)
    if code != 0:
        return []
    try:
        pairs_ = (json.loads(sortie).get("Peer") or {}).values()
    except Exception:
        return []
    res = []
    for p in pairs_:
        ips = [i for i in (p.get("TailscaleIPs") or []) if ":" not in str(i)]
        res.append({"nom": str(p.get("HostName") or ""), "os": str(p.get("OS") or ""), "ip": ips[0] if ips else "",
                    "en_ligne": bool(p.get("Online"))})
    res.sort(key=lambda x: (x["os"].lower() not in ("ios", "android"), x["nom"].lower()))
    return [r for r in res if r["nom"]]


def _prive(adresse: str) -> bool:
    try:
        return ipaddress.ip_address(adresse.strip("[]")).is_private
    except ValueError:
        return False


def presence(ip: str):
    """"maison" (joint en direct sur le réseau local), "absent", ou None (Tailscale indisponible)."""
    if not ip:
        return None
    code, sortie = _ts(["ping", "--c", "3", "--timeout", "3s", ip], 20)
    if code == 127:
        return None
    for adresse in re.findall(r"\bvia\s+(\S+)", sortie):
        if adresse.upper().startswith("DERP"):
            continue
        if _prive(adresse.rsplit(":", 1)[0]):
            return "maison"
    return "absent"


# ---------------------------------------------------------------- moteur
class Automatisations:
    def __init__(self, ctrl):
        self.ctrl = ctrl
        self.presence = None             # "maison" | "absent" | None (inconnu)
        self._compte = {"maison": 0, "absent": 0}
        self._stop = threading.Event()
        self._thread = None
        self._dernier_presence = 0.0
        self._dernier_declenchement = {}
        self.maintenant = time.localtime     # remplaçable dans les tests

    def demarrer(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._boucle, daemon=True, name="jarvis-auto")
        self._thread.start()

    def arreter(self):
        self._stop.set()

    def _boucle(self):
        while not self._stop.wait(15):
            try:
                self.tick_heure()
                if time.time() - self._dernier_presence >= 30:
                    self._dernier_presence = time.time()
                    self.tick_presence()
            except Exception:
                _core.logger.exception("Automatisations : erreur")

    def lancer(self, mode: str, raison: str):
        def tache():
            try:
                accueil = getattr(_core, "_accueil", None)
                if accueil is not None and mode.strip().lower() == str(_core.CONFIG.get("accueil_mode", "accueil")).strip().lower():
                    accueil.accueillir(raison)              # séquence complète : animation, message, puis le mode
                    self.ctrl._toast(f"⚙ {raison} : séquence d'accueil", "info")
                    return
                bilan = _core._routines.lancer_routine(mode)
                self.ctrl._toast(f"⚙ {raison} : {bilan}", "info")
            except Exception:
                _core.logger.exception("Automatisation en échec")
        threading.Thread(target=tache, daemon=True, name="jarvis-auto-mode").start()

    def demander(self, r: dict):
        """Demande programmée : l'IA répond (outils du téléphone seulement), la réponse part en notification."""
        def tache():
            try:
                question = (f"[Demande programmée par l'utilisateur, lancée automatiquement {_quand(r)} ; "
                            f"réponds directement, de façon concise.] {r['demande']}")
                reponse = _core.repondre_a_distance(question)
                titre = r["demande"][:60]
                self.ctrl._toast(f"🗓 {titre} :\n{reponse[:600]}", "info")
                pousser = getattr(_core, "pousser_alerte", None)
                if pousser:
                    pousser(f"🗓 {titre}\n{reponse[:1500]}")
                if r.get("dire"):
                    _core.parler(reponse)
                with _verrou:
                    d = _lire()
                    for x in d.get("regles") or []:
                        if x.get("id") == r.get("id"):
                            x["resultat"] = {"t": time.strftime("%Y-%m-%d %H:%M"), "texte": reponse[:2000]}
                    _ecrire(d)
            except Exception:
                _core.logger.exception("Demande programmée en échec")
        threading.Thread(target=tache, daemon=True, name="jarvis-auto-demande").start()

    def rappeler(self, r: dict):
        """Rappel lié à la présence : dit le message sur le PC et l'affiche (téléphone compris)."""
        def tache():
            try:
                self.ctrl._toast("🔔 Rappel : " + r["rappel"], "alerte")
                pousser = getattr(_core, "pousser_alerte", None)
                if pousser:
                    pousser("Rappel : " + r["rappel"])
                _core.parler("Rappel : " + r["rappel"])
            except Exception:
                _core.logger.exception("Rappel de présence en échec")
        threading.Thread(target=tache, daemon=True, name="jarvis-auto-rappel").start()
        if r.get("unique"):
            supprimer_regle(r["id"])

    def tick_heure(self):
        t = self.maintenant()
        jour, minutes, date = t.tm_wday, t.tm_hour * 60 + t.tm_min, time.strftime("%Y-%m-%d", t)
        a_lancer, a_demander = [], []
        with _verrou:
            d = _lire()
            change = False
            for r in d.get("regles") or []:
                if r.get("type") != "heure" or r.get("rappel") or not r.get("actif", True) or jour not in (r.get("jours") or []):
                    continue
                h, m = map(int, r["heure"].split(":"))
                cible = h * 60 + m
                if cible <= minutes < cible + FENETRE_RATTRAPAGE // 60 and r.get("derniere") != date:
                    r["derniere"] = date
                    change = True
                    if r.get("demande"):
                        a_demander.append(dict(r))
                    else:
                        a_lancer.append((r["mode"], f"{r['mode']} ({decrire(r)})"))
            if change:
                # Réserver durablement les déclenchements avant les effets :
                # un échec d'écriture ne doit pas relancer l'action au tick suivant.
                _ecrire(d)
        for r in a_demander:
            self.demander(r)
        for mode, raison in a_lancer:
            self.lancer(mode, raison)

    def tick_presence(self, observation="__auto__"):
        """Un contrôle de présence (observation fournie par les tests, sinon mesurée via Tailscale)."""
        nom = telephone()
        if observation == "__auto__":
            if not nom:
                self.presence = None
                return
            ip = next((p["ip"] for p in pairs() if p["nom"] == nom), "")
            observation = presence(ip)
        if observation not in ("maison", "absent"):
            return
        if self.presence is None:                    # premier relevé : on s'en souvient sans rien déclencher
            self.presence = observation
            self._compte = {"maison": 0, "absent": 0}
            return
        if observation == self.presence:
            self._compte = {"maison": 0, "absent": 0}
            return
        self._compte[observation] += 1
        if self._compte[observation] >= (2 if observation == "maison" else 5):
            self.presence = observation
            self._compte = {"maison": 0, "absent": 0}
            type_ = "arrivee" if observation == "maison" else "depart"
            for r in regles():
                if r.get("type") == type_ and r.get("actif", True):
                    if time.time() - self._dernier_declenchement.get(r["id"], 0) < DELAI_ENTRE_PRESENCES:
                        continue
                    self._dernier_declenchement[r["id"]] = time.time()
                    if r.get("rappel"):
                        self.rappeler(r)
                    else:
                        self.lancer(r["mode"], f"{r['mode']} ({decrire(r)})")

    def etat(self) -> dict:
        return {"regles": [{**r, "texte": decrire(r)} for r in regles()], "modes": _modes(), "telephone": telephone(),
                "presence": self.presence}


def rappeler_selon_presence(texte: str, moment: str = "arrivee") -> str:
    """Outil vocal : « rappelle-moi de sortir le linge quand j'arrive » (une seule fois)."""
    if not telephone():
        return ("Je ne sais pas quand tu arrives : choisis d'abord ton téléphone dans Réglages › Modes › "
                "Automatisations (« Téléphone suivi »).")
    moment = "depart" if re.search(r"d[ée]part|part|quitt|sor", str(moment or "").lower()) else "arrivee"
    ok, msg = creer_regle("", moment, rappel=texte, unique=True)
    if not ok:
        return msg
    return f"C'est noté : je te le rappellerai {'quand tu quitteras' if moment == 'depart' else 'quand tu arriveras à'} la maison."


_JOURS = {"lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6}


def _jours_depuis(texte: str) -> list:
    t = str(texte or "").lower()
    if not t or re.search(r"tous|chaque jour|quotidien", t):
        return list(range(7))
    if "semaine" in t and "week" not in t:
        return [0, 1, 2, 3, 4]
    if re.search(r"week.?end", t):
        return [5, 6]
    j = sorted({v for k, v in _JOURS.items() if k in t})
    return j or list(range(7))


def programmer_demande(demande: str, heure: str, jours: str = "tous les jours", dire: bool = False) -> str:
    """Outil vocal : « chaque matin à 7 h, résume-moi l'actualité tech »."""
    m = re.match(r"^\s*(\d{1,2})\s*[:h]\s*(\d{2})?\s*$", str(heure or ""))
    if not m or int(m.group(1)) > 23:
        return "À quelle heure ? (par exemple 07:00)"
    hh = f"{int(m.group(1)):02d}:{m.group(2) or '00'}"
    ok, msg = creer_regle("", "heure", hh, _jours_depuis(jours), demande=demande, dire=bool(dire))
    if not ok:
        return msg
    r = {"heure": hh, "jours": _jours_depuis(jours)}
    return (f"C'est programmé : {_quand(r)}, je m'occupe de « {demande[:80]} » et je t'envoie le résultat "
            "(notification, téléphone et Telegram s'ils sont reliés). Tu peux la modifier dans Réglages › Modes › Automatisations.")


def enregistrer(core):
    global _core
    _core = core
    core.OUTILS_DISPONIBLES["programmer_demande"] = lambda **kw: programmer_demande(
        **{k: v for k, v in kw.items() if k in ("demande", "heure", "jours", "dire")})
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"chaque (?:jour|matin|soir|semaine|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)|"
                                            r"tous les (?:jours|matins|soirs)|programme|automatiquement|planifi", {"programmer_demande"}))
    if "programmer_demande" not in {t["function"]["name"] for t in core.TOOLS}:
        core.TOOLS.append({"type": "function", "function": {
            "name": "programmer_demande",
            "description": ("Programme une demande à l'IA qui sera faite automatiquement à heure fixe (ex : « chaque matin à 7 h, "
                            "résume l'actualité tech », « chaque dimanche à 18 h, prépare ma semaine ») ; le résultat est envoyé "
                            "en notification. Uniquement sur demande explicite de l'utilisateur."),
            "parameters": {"type": "object", "properties": {
                "demande": {"type": "string", "description": "Ce qu'il faudra faire, formulé comme une demande à HAPPY."},
                "heure": {"type": "string", "description": "Heure au format HH:MM, ex : 07:00."},
                "jours": {"type": "string", "description": "« tous les jours », « en semaine », « le week-end », ou des jours (« lundi et jeudi »)."},
                "dire": {"type": "boolean", "description": "true = la dire aussi à voix haute sur le PC."}},
                "required": ["demande", "heure"]}}})
    core.OUTILS_DISPONIBLES["rappeler_selon_presence"] = rappeler_selon_presence
    if "rappeler_selon_presence" not in {t["function"]["name"] for t in core.TOOLS}:
        core.TOOLS.append({"type": "function", "function": {
            "name": "rappeler_selon_presence",
            "description": ("Crée un rappel déclenché par l'arrivée ou le départ de l'utilisateur de la maison (détecté via son "
                            "téléphone), ex : « rappelle-moi de sortir le linge quand j'arrive ». Une seule fois."),
            "parameters": {"type": "object", "properties": {
                "texte": {"type": "string", "description": "Ce qu'il faut rappeler, à la 2e personne ou à l'infinitif."},
                "moment": {"type": "string", "enum": ["arrivee", "depart"], "description": "arrivee = quand il rentre ; depart = quand il part."}},
                "required": ["texte"]}}})
