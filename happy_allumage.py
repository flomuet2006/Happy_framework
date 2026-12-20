"""
H.A.P.P.Y. -- RÉVEIL À DISTANCE (5.12)
========================================
Réveiller le PC depuis le téléphone, et que HAPPY soit tout de suite disponible.

Comment ça marche (et ses limites, honnêtement) :
    * un PC ÉTEINT ou EN VEILLE ne peut pas recevoir de message de l'appli : c'est un autre appareil
      toujours allumé (la box) qui envoie à sa carte réseau un « paquet magique » (Wake-on-LAN) ;
    * un navigateur de téléphone ne sait pas envoyer ce paquet : sur iPhone, l'appli HAPPY lance un
      RACCOURCI (app Raccourcis) qui utilise une app de Wake-on-LAN ; la Bbox (« Proxy WOL ») le relaie
      jusqu'au PC, aussi depuis l'extérieur (sauf si la ligne a une adresse IP partagée) ;
    * la VEILLE PROLONGÉE (hibernation) coupe la carte réseau : en Wi-Fi, plus rien ne peut réveiller le PC
      (Windows ne réveille par le Wi-Fi que depuis la veille). La préparation coupe donc la veille prolongée
      AUTOMATIQUE sur secteur (sur batterie, elle reste là pour protéger la batterie) ;
    * sur un PORTABLE, le réveil marche surtout depuis la VEILLE, en CÂBLE Ethernet et sur secteur. Depuis
      l'état éteint, il faut une option « Wake on LAN » dans le BIOS, absente de beaucoup de portables
      grand public (HP Pavilion notamment). D'où le conseil : la veille plutôt que l'extinction ;
    * depuis la veille, la session Windows et HAPPY sont déjà ouverts : au réveil, HAPPY prévient le
      téléphone (« PC réveillé, HAPPY en ligne ») et l'appli se reconnecte toute seule.

Ce module :
    * DIAGNOSTIQUE le PC (lecture seule) : carte réseau câble / Wi-Fi, adresse MAC, réveil par paquet
      magique activé, carte autorisée à réveiller le PC, type de veille, démarrage rapide ;
    * PRÉPARE le PC en un clic, seulement depuis l'écran du PC et après la fenêtre d'autorisation de
      Windows (UAC) : réveil par paquet magique activé sur la carte câble, carte autorisée à réveiller ;
    * DÉTECTE le réveil et prévient le téléphone ;
    * met le PC EN VEILLE à la demande du téléphone appairé (réversible : on le réveille ensuite).
"""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time

_core = None
_etat = {"diagnostic": None, "message": "", "derniere_reprise": 0.0, "fil": None, "preparation": ""}

SCRIPT_DIAGNOSTIC = r"""
$ErrorActionPreference = 'SilentlyContinue'
$cs = Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model
$ad = @(Get-NetAdapter -Physical | Select-Object Name, InterfaceDescription, MacAddress, Status, MediaType, PhysicalMediaType, LinkSpeed)
$pm = @(Get-NetAdapterPowerManagement -Name * | Select-Object Name, @{n='WakeOnMagicPacket';e={"$($_.WakeOnMagicPacket)"}})
$adv = @(Get-NetAdapterAdvancedProperty -Name * | Where-Object { $_.DisplayName -match 'Wake|WOL|Shutdown' } | Select-Object Name, DisplayName, DisplayValue)
$hb = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power').HiberbootEnabled
$armes = @(powercfg /devicequery wake_armed)
$etats = (powercfg /a) -join "`n"
$hib = (powercfg /q scheme_current sub_sleep HIBERNATEIDLE) -join "`n"
$ip = @(Get-NetIPAddress -AddressFamily IPv4 | Select-Object InterfaceAlias, IPAddress, PrefixLength)
[pscustomobject]@{ pc = $cs; cartes = $ad; gestion = $pm; avance = $adv; demarrage_rapide = $hb; armes = $armes; veille = $etats; prolongee = $hib; ip = $ip } | ConvertTo-Json -Depth 4
"""


def _liste(x):
    return x if isinstance(x, list) else ([x] if x else [])


def _prolongee(d: dict):
    """Délai de la veille prolongée automatique (secondes) : (secteur, batterie), ou None si inconnu.
    powercfg /q affiche les valeurs possibles puis, en dernier, l'index secteur et l'index batterie (hexa),
    quelle que soit la langue de Windows. Hibernation absente du PC -> (0, 0)."""
    veille = str(d.get("veille") or "")
    dispo = veille.split("\n\n")[0]
    if veille and not re.search(r"hibern|veille prolong", dispo, re.I):
        return 0, 0
    valeurs = re.findall(r"0x([0-9a-f]{8})", str(d.get("prolongee") or ""), re.I)
    if len(valeurs) < 2:
        return None
    return int(valeurs[-2], 16), int(valeurs[-1], 16)


def _duree(s: int) -> str:
    return f"{s // 3600} h" + (f" {s % 3600 // 60:02d}" if s % 3600 else "") if s >= 3600 else f"{max(1, s // 60)} min"


def analyser(d: dict) -> dict:
    """Résultat brut du diagnostic -> les deux façons de réveiller ce PC (fonction pure, testée) :
    le MODE REPOS (toujours possible sous Windows) et la VEILLE réveillée par le réseau (câble ou Wi-Fi)."""
    cartes = _liste(d.get("cartes"))
    est_wifi = lambda c: bool(re.search(r"802\.11|wi-?fi|wireless|wlan", f"{c.get('PhysicalMediaType', '')} {c.get('MediaType', '')} {c.get('InterfaceDescription', '')}", re.I))
    filaire = [c for c in cartes if not est_wifi(c) and re.search(r"802\.3|ethernet", f"{c.get('PhysicalMediaType', '')} {c.get('MediaType', '')}", re.I)]
    wifis = [c for c in cartes if est_wifi(c)]
    en_ligne = lambda c: bool(c) and str(c.get("Status", "")).lower() == "up"
    cable = filaire[0] if filaire else None
    wifi = wifis[0] if wifis else None
    # la carte qui servira au réveil : le câble s'il est branché, sinon le Wi-Fi
    carte = cable if en_ligne(cable) else (wifi or cable)
    par_wifi = carte is wifi and wifi is not None
    gestion = {g.get("Name"): str(g.get("WakeOnMagicPacket", "")) for g in _liste(d.get("gestion"))}
    avance = [a for a in _liste(d.get("avance")) if carte and a.get("Name") == carte.get("Name")]
    armes = [str(a).strip() for a in _liste(d.get("armes")) if str(a).strip() and "NONE" not in str(a).upper()]
    veille_txt = str(d.get("veille") or "")
    dispo = veille_txt.split("\n\n")[0] if veille_txt else ""
    moderne = re.search(r"S0.*(Low Power Idle|faible consommation)[^\n]*", dispo, re.I)
    connectee = bool(moderne and re.search(r"(Network Connected|R[ée]seau connect[ée])", moderne.group(0), re.I))
    if moderne:
        veille = "moderne, Wi-Fi connecté" if connectee else "moderne (S0)"
    elif re.search(r"\bS3\b", dispo):
        veille = "classique (S3)"
    else:
        veille = "inconnue"
    ip = next((i.get("IPAddress") for i in _liste(d.get("ip")) if carte and i.get("InterfaceAlias") == carte.get("Name")), "")
    magique = bool(carte) and gestion.get(carte.get("Name"), "").lower() == "enabled"
    autorise = bool(carte) and any(carte.get("InterfaceDescription", "") and carte["InterfaceDescription"].lower() in a.lower() for a in armes)
    nom_carte = "Wi-Fi" if par_wifi else "câble (Ethernet)"
    etapes = [
        {"id": "repos", "ok": True, "titre": "Mode repos (écran éteint, PC joignable)",
         "detail": "Toujours possible : réveil instantané depuis l'appli, même hors de chez toi."},
        {"id": "carte", "ok": bool(carte) and en_ligne(carte), "titre": f"Carte réseau pour la veille : {nom_carte}",
         "detail": (carte.get("InterfaceDescription", "") if carte else "Aucune carte réseau.") + ("" if en_ligne(carte) else " (non connectée)")},
        {"id": "magique", "ok": magique, "titre": "Réveil par paquet magique activé",
         "detail": "Activé." if magique else "À activer : bouton « Préparer le PC »."},
        {"id": "autorise", "ok": autorise, "titre": "Carte autorisée à réveiller le PC",
         "detail": "Autorisée." if autorise else "À autoriser : bouton « Préparer le PC »."},
    ]
    if par_wifi:
        etapes.append({"id": "connectee", "ok": connectee, "titre": "Le Wi-Fi reste connecté pendant la veille",
                       "detail": "Oui (veille moderne, réseau connecté)." if connectee else
                       ("À activer : bouton « Préparer le PC »." if moderne else "Pas avec la veille classique (S3) : utilise le mode repos.")})
    prolongee = _prolongee(d)
    if prolongee is not None:
        secteur, batterie = prolongee
        etapes.append({"id": "prolongee", "ok": secteur == 0, "titre": "Pas de veille prolongée automatique sur secteur",
                       "detail": ("Aucune sur secteur." + (f" Sur batterie : après {_duree(batterie)} (là, le réveil à distance "
                                                          "ne marche plus)." if batterie else "") if secteur == 0 else
                                  f"Le PC passe en veille prolongée après {_duree(secteur)} : la carte réseau s'éteint et plus "
                                  "rien ne peut le réveiller. À couper : bouton « Préparer la veille Wi-Fi ».")})
    veille_ok = all(e["ok"] for e in etapes[1:])
    if not carte:
        conclusion = "Pas de carte réseau : seul le mode repos est possible."
    elif veille_ok and par_wifi:
        conclusion = ("Mode repos : prêt. Veille réveillée par le Wi-Fi : configurée, à TESTER (toutes les cartes Wi-Fi ne "
                      "se réveillent pas, et surtout depuis la maison). Si le test échoue, garde le mode repos.")
    elif veille_ok:
        conclusion = "Mode repos : prêt. Veille réveillée par le câble : prête (sur secteur)."
    else:
        conclusion = "Mode repos : prêt. Pour la vraie veille, il reste des étapes : le bouton « Préparer le PC » s'en occupe."
    pc = d.get("pc") or {}
    return {"pc": f"{pc.get('Manufacturer', '')} {pc.get('Model', '')}".strip(), "carte": carte.get("Name", "") if carte else "",
            "carte_desc": carte.get("InterfaceDescription", "") if carte else "", "par_wifi": par_wifi,
            "mac": (carte.get("MacAddress", "") if carte else "").replace("-", ":").upper(), "ip": ip or "",
            "veille": veille, "veille_moderne": bool(moderne), "demarrage_rapide": d.get("demarrage_rapide") == 1,
            "prolongee": list(prolongee) if prolongee else None, "etapes": etapes, "pret": veille_ok, "conclusion": conclusion,
            "reglages_carte": [f"{a.get('DisplayName')} : {a.get('DisplayValue')}" for a in avance][:6]}


def diagnostiquer() -> dict:
    if os.name != "nt":
        _etat["diagnostic"] = {"erreur": "Le réveil à distance se prépare sous Windows."}
        return _etat["diagnostic"]
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT_DIAGNOSTIC],
                           capture_output=True, text=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        _etat["diagnostic"] = analyser(json.loads(r.stdout or "{}"))
    except Exception as e:
        _core.logger.exception("Réveil à distance : diagnostic impossible.")
        _etat["diagnostic"] = {"erreur": f"Diagnostic impossible ({str(e)[:120]})."}
    return _etat["diagnostic"]


def script_preparation(carte: str, description: str, wifi: bool = False) -> str:
    """Le script exécuté AVEC la fenêtre d'autorisation de Windows. Il ne touche qu'à la carte choisie (et, en Wi-Fi,
    au réglage « rester connecté au réseau pendant la veille ») et coupe la veille prolongée AUTOMATIQUE sur secteur,
    qui éteint la carte réseau (rien n'est changé sur batterie)."""
    nom = carte.replace("'", "''")
    desc = description.replace('"', "")
    return "\n".join([
        "$ErrorActionPreference = 'Continue'",
        f"Set-NetAdapterPowerManagement -Name '{nom}' -WakeOnMagicPacket Enabled",
        *([f"Set-NetAdapterPowerManagement -Name '{nom}' -WakeOnPattern Enabled",
           "powercfg /setacvalueindex scheme_current sub_none CONNECTIVITYINSTANDBY 1",
           "powercfg /setactive scheme_current"] if wifi else []),
        f"Get-NetAdapterAdvancedProperty -Name '{nom}' | Where-Object {{ $_.DisplayName -match 'Magic|Shutdown Wake|WOL' }} | "
        f"ForEach-Object {{ $v = $_.ValidDisplayValues | Where-Object {{ $_ -match 'Enable|Activ|On' }} | Select-Object -First 1; "
        f"if ($v) {{ Set-NetAdapterAdvancedProperty -Name '{nom}' -DisplayName $_.DisplayName -DisplayValue $v }} }}",
        f'powercfg /deviceenablewake "{desc}"',
        "powercfg /setacvalueindex scheme_current sub_sleep HIBERNATEIDLE 0",
        "powercfg /setactive scheme_current",
    ])


def preparer() -> dict:
    """Lancé depuis l'écran du PC : Windows demande l'autorisation (UAC) avant toute modification."""
    d = _etat.get("diagnostic") or diagnostiquer()
    if os.name != "nt" or not d or d.get("erreur") or not d.get("carte"):
        return {"ok": False, "message": "Aucune carte réseau trouvée : rien à préparer (le mode repos marche quand même)."}
    chemin = os.path.join(tempfile.gettempdir(), "jarvis_preparer_reveil.ps1")
    with open(chemin, "w", encoding="utf-8-sig") as f:
        f.write(script_preparation(d["carte"], d["carte_desc"], bool(d.get("par_wifi"))))
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "
                        f"'-NoProfile','-ExecutionPolicy','Bypass','-File','{chemin}'"],
                       timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        return {"ok": False, "message": f"Préparation interrompue ({str(e)[:100]})."}
    d = diagnostiquer()
    ok = bool(d.get("pret"))
    _etat["preparation"] = "Prêt." if ok else "Pas tout à fait : vérifie la liste (et le câble)."
    return {"ok": ok, "message": _etat["preparation"]}


def paquet_magique(mac: str) -> bytes:
    """6 × FF puis 16 fois l'adresse MAC (format standard du Wake-on-LAN)."""
    octets = bytes.fromhex(re.sub(r"[^0-9A-Fa-f]", "", mac))
    if len(octets) != 6:
        raise ValueError("adresse MAC invalide")
    return b"\xff" * 6 + octets * 16


def envoyer_reveil(mac: str, adresse: str = "255.255.255.255", port: int = 9) -> None:
    """Envoie le paquet magique (pour réveiller un AUTRE appareil depuis ce PC, ou pour un essai)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(paquet_magique(mac), (adresse, port))


# ------------------------------------------------------------------ mode repos (sans câble, toujours joignable)
# Le PC ne dort pas : écran éteint, session verrouillée, Windows empêché de s'endormir. HAPPY reste en ligne,
# donc l'appli (par Tailscale, de n'importe où) le « réveille » instantanément : l'écran se rallume.
ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002
_repos = {"actif": False, "debut": 0.0, "arret": None, "entree": None}
_RE_REPOS = re.compile(r"\b(?:mode repos|mets?[- ]toi (?:en|au) repos|passe en (?:mode )?repos|repose[- ]toi)\b")


def _windows():
    import ctypes
    return ctypes, ctypes.windll.user32, ctypes.windll.kernel32


def derniere_entree():
    """Instant (ms depuis le démarrage) de la dernière action au clavier ou à la souris (Windows)."""
    if os.name != "nt":
        return None
    ctypes, user32, _ = _windows()

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    return info.dwTime if user32.GetLastInputInfo(ctypes.byref(info)) else None


def ecran(allume: bool):
    if os.name != "nt":
        return
    ctypes, user32, kernel32 = _windows()
    if allume:
        kernel32.SetThreadExecutionState(ES_DISPLAY_REQUIRED)          # « l'écran est nécessaire » …
        user32.mouse_event(0x0001, 1, 0, 0, 0)                          # … et un micro-mouvement de souris
        user32.mouse_event(0x0001, -1, 0, 0, 0)
    else:
        user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)                   # WM_SYSCOMMAND, SC_MONITORPOWER, éteint


def _garder_eveille(arret: threading.Event):
    """Fil dédié : empêche la mise en veille automatique tant que le repos dure ; quitte le repos si
    quelqu'un touche au clavier ou à la souris."""
    windows = os.name == "nt"
    if windows:
        _, _, kernel32 = _windows()
        kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    try:
        while not arret.wait(1.0):
            e = derniere_entree()
            if e is not None and _repos["entree"] is not None and e != _repos["entree"] and time.time() - _repos["debut"] > 4:
                threading.Thread(target=quitter_repos, kwargs={"raison": "clavier ou souris"}, daemon=True).start()
                break
    finally:
        if windows:
            kernel32.SetThreadExecutionState(ES_CONTINUOUS)               # Windows peut de nouveau s'endormir


def entrer_repos(verrouiller=None, delai_s: float = 3.0) -> str:
    if os.name != "nt":
        return "Le mode repos fonctionne sous Windows."
    if _repos["actif"]:
        return "Je suis déjà en mode repos."
    verrouiller = _core.CONFIG.get("allumage_verrouiller", True) if verrouiller is None else verrouiller
    arret = threading.Event()
    _repos.update(actif=True, debut=time.time(), arret=arret, entree=None)

    def lancer():
        time.sleep(delai_s)                                             # le temps de dire la réponse
        if arret.is_set():
            return
        if verrouiller:
            _windows()[1].LockWorkStation()
            time.sleep(1.5)
        ecran(False)
        time.sleep(1.0)
        _repos["entree"] = derniere_entree()
        _garder_eveille(arret)
    threading.Thread(target=lancer, daemon=True, name="jarvis-repos").start()
    _signaler_repos()
    return ("Je passe en mode repos : écran éteint" + (", session verrouillée" if verrouiller else "") +
            ". Je reste en ligne : réveille-moi depuis ton téléphone.")


def quitter_repos(raison: str = "") -> str:
    if not _repos["actif"]:
        return "Je ne suis pas en mode repos."
    _repos["actif"] = False
    if _repos["arret"] is not None:
        _repos["arret"].set()
    _core.logger.info("Fin du mode repos (%s).", raison or "demande")
    _signaler_repos()
    return "Me revoilà."


def reveiller(raison: str = "téléphone") -> str:
    """Rallume l'écran (et quitte le mode repos). Si la session est verrouillée, Windows affiche l'écran de connexion."""
    ecran(True)
    message = quitter_repos(raison) if _repos["actif"] else "Écran rallumé."
    return "PC réveillé." if message == "Me revoilà." else message


def _signaler_repos():
    try:
        _core.evenement_interface("allumage", repos=_repos["actif"])
    except Exception:
        pass


# ------------------------------------------------------------------ veille et réveil
def mettre_en_veille(delai_s: float = 4.0) -> str:
    """Met le PC en veille après `delai_s` (le temps que la réponse parte vers le téléphone)."""
    if os.name != "nt":
        return "La mise en veille se fait sous Windows."

    def plus_tard():
        time.sleep(delai_s)
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", "Add-Type -AssemblyName System.Windows.Forms; "
                            "[System.Windows.Forms.Application]::SetSuspendState('Suspend', $false, $false)"],
                           timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            _core.logger.exception("Mise en veille impossible.")
    threading.Thread(target=plus_tard, daemon=True, name="jarvis-veille-pc").start()
    return "Mise en veille dans quelques secondes. Pour le réveiller, appuie sur une touche du PC (le mode repos, lui, se réveille depuis le téléphone)."


def _surveiller_reprise(pas: float = 5.0, saut: float = 45.0):
    """Le PC sort de veille : l'horloge a « sauté ». On prévient le téléphone (une fois par réveil)."""
    avant = time.time()
    while True:
        time.sleep(pas)
        maintenant = time.time()
        if maintenant - avant > pas + saut:
            _etat["derniere_reprise"] = maintenant
            _core.logger.info("Réveil du PC détecté (veille de %d s).", int(maintenant - avant))
            if _core.CONFIG.get("allumage_notifier", True):
                threading.Thread(target=_annoncer_reprise, daemon=True).start()
        avant = maintenant


def _annoncer_reprise():
    time.sleep(8)                                      # le réseau revient quelques secondes après le réveil
    try:
        _core.pousser_alerte("💻 PC réveillé : HAPPY est en ligne.")
        _core.evenement_interface("allumage", reprise=_etat["derniere_reprise"])
    except Exception:
        _core.logger.exception("Réveil : notification impossible.")


# ------------------------------------------------------------------ interface du module
def infos_telephone() -> dict:
    """Ce que l'appli garde en mémoire pour réveiller le PC quand il ne répond plus."""
    d = _etat.get("diagnostic") or {}
    return {"actif": bool(_core.CONFIG.get("allumage_actif", True)),
            "raccourci": str(_core.CONFIG.get("allumage_raccourci", "Réveiller HAPPY") or "Réveiller HAPPY")[:60],
            "mac": d.get("mac", ""), "veille_possible": os.name == "nt", "repos_possible": os.name == "nt",
            "repos": bool(_repos["actif"])}


def etat() -> dict:
    return {"diagnostic": _etat.get("diagnostic"), "message": _etat["message"], "preparation": _etat["preparation"],
            "derniere_reprise": _etat["derniere_reprise"], **infos_telephone(),
            "notifier": bool(_core.CONFIG.get("allumage_notifier", True)),
            "verrouiller": bool(_core.CONFIG.get("allumage_verrouiller", True))}


def regler(cle: str, valeur=None) -> dict:
    if cle == "diagnostiquer":
        diagnostiquer()
    elif cle == "preparer":
        _etat["message"] = preparer()["message"]
    elif cle == "repos":
        _etat["message"] = entrer_repos() if valeur else reveiller("écran du PC")
    elif cle in ("notifier", "actif", "verrouiller"):
        _core.CONFIG["allumage_" + cle] = bool(valeur)
        _core.sauvegarder_config()
    elif cle == "raccourci":
        _core.CONFIG["allumage_raccourci"] = re.sub(r"[\r\n]", " ", str(valeur or "")).strip()[:60] or "Réveiller HAPPY"
        _core.sauvegarder_config()
    return etat()


def nouveau_tour():
    """Une commande arrive (voix, clavier, téléphone…) : si HAPPY était en repos, il se réveille."""
    local = getattr(getattr(_core, "_local_lecteur", None), "capture", None) is None   # pas une demande du téléphone / Telegram
    if _repos["actif"] and local:
        reveiller("commande")


def traiter_reflexe(t: str, original: str = ""):
    import unicodedata
    n = "".join(c for c in unicodedata.normalize("NFD", (original or t).lower()) if unicodedata.category(c) != "Mn")
    if _RE_REPOS.search(n):
        return entrer_repos()
    return None


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("allumage_notifier", True)
    core.CONFIG.setdefault("allumage_verrouiller", True)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
    core.CONFIG.setdefault("allumage_raccourci", "Réveiller HAPPY")
    if not os.environ.get("JARVIS_TEST") and _etat["fil"] is None:
        _etat["fil"] = threading.Thread(target=_surveiller_reprise, daemon=True, name="jarvis-reprise")
        _etat["fil"].start()
