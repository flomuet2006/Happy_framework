"""
H.A.P.P.Y. -- DOCTEUR PC, SANTÉ PROFONDE : trouver la VRAIE cause des pannes
==============================================================================
Le Docteur PC mesurait la place, la mémoire, le réseau. Ce module lit ce que Windows a VU se passer
(30 derniers jours, lecture seule, sans droits admin) et en tire un diagnostic :

    * écrans bleus (code d'arrêt traduit en cause probable), arrêts brutaux sans écran bleu,
      erreurs matérielles signalées par le processeur (WHEA), pilote graphique qui plante et redémarre ;
    * applis qui plantent ou se figent, avec le module fautif (pilote graphique, overlay Discord/Steam…) ;
    * disque : erreurs de lecture, système de fichiers abîmé, état de santé et usure du SSD ;
    * batterie : usure réelle (capacité d'origine contre capacité actuelle), nombre de cycles ;
    * processeur bridé par la chaleur ou l'alimentation ;
    * Windows Update (dernière mise à jour, échecs, redémarrage en attente) et antivirus.

Il RELIE les indices entre eux : « les écrans bleus ont commencé 1 jour après l'installation du pilote X ».
Ce lien est présenté comme une piste à vérifier en premier, jamais comme une certitude.

Tout vient des journaux et des compteurs de Windows : rien n'est inventé. Sans données, il le dit.
La partie « veille » (`instantane_veille` / `nouveautes`) relit seulement ce qui est arrivé depuis la dernière fois.
"""
import datetime
import re

# ====================================================================== 1. LECTURE (PowerShell, lecture seule)
_EV = r"""
function Ev($f, $max) {
  $f.StartTime = $debut
  @(Get-WinEvent -FilterHashtable $f -MaxEvents $max -ErrorAction SilentlyContinue | ForEach-Object {
    $m = ("$($_.Message)" -replace '\s+', ' '); if ($m.Length -gt 450) { $m = $m.Substring(0, 450) }
    @{ t = $_.TimeCreated.ToString('s'); id = [int]$_.Id; src = "$($_.ProviderName)"; msg = $m
       p = @($_.Properties | Select-Object -First 12 | ForEach-Object { "$($_.Value)" }) } })
}
"""

_EVENEMENTS = r"""
$r.ecrans_bleus = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-WER-SystemErrorReporting'; Id = 1001 } 40
$r.arrets_brutaux = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-Power'; Id = 41 } 40
$r.whea = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-WHEA-Logger' } 60
$r.graphique = Ev @{ LogName = 'System'; ProviderName = 'Display'; Id = 4101 } 60
$r.disque_err = @(foreach ($pv in @('disk', 'Ntfs', 'stornvme', 'storahci')) { Ev @{ LogName = 'System'; ProviderName = $pv; Level = @(1, 2, 3) } 30 })
$r.bridage = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-Processor-Power'; Id = 37 } 80
$r.services = Ev @{ LogName = 'System'; ProviderName = 'Service Control Manager'; Id = @(7031, 7034) } 60
$r.pilotes_installes = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-UserPnp'; Id = 20001 } 60
$r.mises_a_jour = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-WindowsUpdateClient'; Id = @(19, 20) } 60
$r.applis_plantees = Ev @{ LogName = 'Application'; ProviderName = 'Application Error'; Id = 1000 } 200
$r.applis_figees = Ev @{ LogName = 'Application'; ProviderName = 'Application Hang'; Id = 1002 } 100
"""

SCRIPT_SANTE = r"""
$ErrorActionPreference = 'SilentlyContinue'
$debut = (Get-Date).AddDays(-30)
$r = @{}
""" + _EV + _EVENEMENTS + r"""
$r.disques_sante = @(Get-PhysicalDisk | ForEach-Object {
  $c = $_ | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue
  @{ nom = "$($_.FriendlyName)"; type = "$($_.MediaType)"; bus = "$($_.BusType)"; sante = "$($_.HealthStatus)"
     etat = "$($_.OperationalStatus)"; taille = [int64]$_.Size
     usure = $c.Wear; temperature = $c.Temperature; temperature_max = $c.TemperatureMax
     erreurs_lecture = $c.ReadErrorsUncorrected; heures = $c.PowerOnHours } })
$xml = Join-Path $env:TEMP 'happy_batterie.xml'
Remove-Item -LiteralPath $xml -Force -ErrorAction SilentlyContinue
powercfg /batteryreport /xml /output "$xml" | Out-Null
if (Test-Path -LiteralPath $xml) {
  [xml]$b = Get-Content -LiteralPath $xml -Raw
  $r.batteries = @($b.BatteryReport.Batteries.Battery | ForEach-Object {
    @{ nom = "$($_.Id)"; fabricant = "$($_.Manufacturer)"; origine = [int64]$_.DesignCapacity; actuelle = [int64]$_.FullChargeCapacity; cycles = [int]$_.CycleCount } })
  Remove-Item -LiteralPath $xml -Force -ErrorAction SilentlyContinue
}
$hf = Get-HotFix | Where-Object { $_.InstalledOn } | Sort-Object InstalledOn -Descending | Select-Object -First 1
if ($hf) { $r.derniere_maj = $hf.InstalledOn.ToString('s'); $r.derniere_maj_kb = "$($hf.HotFixID)" }
$r.redemarrage_attendu = (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired') -or `
                         (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending')
$mp = Get-MpComputerStatus
if ($mp) { $r.defender = @{ actif = [bool]$mp.AntivirusEnabled; temps_reel = [bool]$mp.RealTimeProtectionEnabled
                            age_signatures = [int]$mp.AntivirusSignatureAge; age_analyse = [int]$mp.QuickScanAge } }
$r.antivirus = @(Get-CimInstance -Namespace 'root/SecurityCenter2' -ClassName AntiVirusProduct | ForEach-Object { @{ nom = "$($_.displayName)"; etat = [int]$_.productState } })
$r.menaces = @(Get-MpThreatDetection | Where-Object { $_.InitialDetectionTime -gt $debut }).Count
$st = Get-CimInstance Win32_ReliabilityStabilityMetrics | Sort-Object TimeGenerated -Descending | Select-Object -First 1
if ($st) { $r.stabilite = [double]$st.SystemStabilityIndex }
$r | ConvertTo-Json -Depth 6 -Compress
"""

# Veille : seulement les événements graves depuis `$debut` (date passée par HAPPY), en quelques secondes.
SCRIPT_VEILLE = r"""
$ErrorActionPreference = 'SilentlyContinue'
$debut = [datetime]::Parse('{debut}')
$r = @{}
""" + _EV + r"""
$r.ecrans_bleus = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-WER-SystemErrorReporting'; Id = 1001 } 10
$r.arrets_brutaux = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-Power'; Id = 41 } 10
$r.whea = Ev @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-WHEA-Logger' } 20
$r.graphique = Ev @{ LogName = 'System'; ProviderName = 'Display'; Id = 4101 } 20
$r.disque_err = @(foreach ($pv in @('disk', 'Ntfs')) { Ev @{ LogName = 'System'; ProviderName = $pv; Level = @(1, 2, 3) } 10 })
$r.applis_plantees = Ev @{ LogName = 'Application'; ProviderName = 'Application Error'; Id = 1000 } 30
$r.disques_sante = @(Get-PhysicalDisk | ForEach-Object { @{ nom = "$($_.FriendlyName)"; sante = "$($_.HealthStatus)" } })
$mp = Get-MpComputerStatus
if ($mp) { $r.defender = @{ actif = [bool]$mp.AntivirusEnabled; temps_reel = [bool]$mp.RealTimeProtectionEnabled } }
$r.antivirus = @(Get-CimInstance -Namespace 'root/SecurityCenter2' -ClassName AntiVirusProduct | ForEach-Object { @{ nom = "$($_.displayName)"; etat = [int]$_.productState } })
$r | ConvertTo-Json -Depth 6 -Compress
"""


def script_veille(depuis: datetime.datetime) -> str:
    return SCRIPT_VEILLE.replace("{debut}", depuis.strftime("%Y-%m-%dT%H:%M:%S"))


# ====================================================================== 2. CONNAISSANCES
# Codes d'arrêt (écran bleu) les plus courants -> (nom Windows, famille, cause probable en clair)
CODES_ARRET = {
    0x0A: ("IRQL_NOT_LESS_OR_EQUAL", "pilote", "un pilote a lu une zone de mémoire interdite (pilote défectueux, plus rarement la RAM)"),
    0x19: ("BAD_POOL_HEADER", "pilote", "la mémoire du système a été abîmée, en général par un pilote"),
    0x1A: ("MEMORY_MANAGEMENT", "memoire", "erreur dans la gestion de la mémoire : barrette de RAM fragile, ou overclocking de la mémoire"),
    0x1E: ("KMODE_EXCEPTION_NOT_HANDLED", "pilote", "un pilote a planté au cœur de Windows"),
    0x24: ("NTFS_FILE_SYSTEM", "disque", "le système de fichiers du disque est abîmé"),
    0x3B: ("SYSTEM_SERVICE_EXCEPTION", "pilote", "un pilote (souvent graphique ou antivirus) ou un fichier de Windows abîmé"),
    0x50: ("PAGE_FAULT_IN_NONPAGED_AREA", "memoire", "accès à une mémoire qui n'existe pas : RAM, pilote ou antivirus"),
    0x7A: ("KERNEL_DATA_INPAGE_ERROR", "disque", "Windows n'a pas pu relire une donnée sur le disque (disque fatigué ou câble)"),
    0x7E: ("SYSTEM_THREAD_EXCEPTION_NOT_HANDLED", "pilote", "un pilote a planté"),
    0x7F: ("UNEXPECTED_KERNEL_MODE_TRAP", "materiel", "erreur du processeur : matériel, surchauffe ou overclocking"),
    0x9F: ("DRIVER_POWER_STATE_FAILURE", "veille", "un pilote ne s'est pas réveillé de la veille (souvent Wi-Fi, carte graphique ou USB)"),
    0xA0: ("INTERNAL_POWER_ERROR", "veille", "erreur de gestion de l'alimentation et de la veille"),
    0xC2: ("BAD_POOL_CALLER", "pilote", "un pilote a mal utilisé la mémoire du système"),
    0xD1: ("DRIVER_IRQL_NOT_LESS_OR_EQUAL", "pilote", "un pilote a lu une zone de mémoire interdite (très souvent le pilote réseau / Wi-Fi)"),
    0xEF: ("CRITICAL_PROCESS_DIED", "systeme", "un processus vital de Windows s'est arrêté : fichiers de Windows abîmés ou disque"),
    0xF4: ("CRITICAL_OBJECT_TERMINATION", "disque", "un processus vital s'est arrêté, souvent à cause du disque"),
    0xFC: ("ATTEMPTED_EXECUTE_OF_NOEXECUTE_MEMORY", "pilote", "un pilote a exécuté une zone de mémoire interdite"),
    0x101: ("CLOCK_WATCHDOG_TIMEOUT", "materiel", "un cœur du processeur ne répond plus : overclocking, BIOS ou processeur"),
    0x10D: ("WDF_VIOLATION", "pilote", "un pilote d'appareil (souvent USB ou lecteur d'empreinte) a fait une erreur"),
    0x116: ("VIDEO_TDR_FAILURE", "graphique", "le pilote de la carte graphique n'a pas pu redémarrer"),
    0x117: ("VIDEO_TDR_TIMEOUT_DETECTED", "graphique", "la carte graphique ne répondait plus"),
    0x119: ("VIDEO_SCHEDULER_INTERNAL_ERROR", "graphique", "erreur du pilote graphique"),
    0x124: ("WHEA_UNCORRECTABLE_ERROR", "materiel", "le matériel a signalé une erreur grave : surchauffe, overclocking, processeur, RAM ou alimentation"),
    0x133: ("DPC_WATCHDOG_VIOLATION", "pilote", "un pilote a bloqué le système trop longtemps (souvent le pilote ou le firmware du SSD)"),
    0x139: ("KERNEL_SECURITY_CHECK_FAILURE", "pilote", "une structure du système a été abîmée : pilote incompatible ou RAM"),
    0x13A: ("KERNEL_MODE_HEAP_CORRUPTION", "pilote", "un pilote a abîmé la mémoire du système (souvent graphique)"),
    0x154: ("UNEXPECTED_STORE_EXCEPTION", "disque", "erreur de lecture du disque (disque fatigué, ou antivirus)"),
    0xC000021A: ("STATUS_SYSTEM_PROCESS_TERMINATED", "systeme", "un processus vital de Windows s'est arrêté : fichiers de Windows abîmés"),
}
FAMILLES = {
    "pilote": "Pilote défectueux", "graphique": "Pilote graphique", "memoire": "Mémoire vive (RAM)", "disque": "Disque",
    "materiel": "Matériel (processeur, chaleur, alimentation)", "veille": "Pilote et mise en veille", "systeme": "Fichiers de Windows",
}

_GPU_PILOTES = {"nvlddmkm": "NVIDIA", "amdkmdag": "AMD", "atikmdag": "AMD", "amdwddmg": "AMD", "igdkmd64": "Intel", "igdkmdn64": "Intel",
                "igdkmdnd64": "Intel", "igfx": "Intel"}
_GPU_MODULES = (r"^(?:nvwgf2umx?|nvoglv(?:32|64)|nvd3dumx?|nvldumdx|nvgpucomp(?:32|64)|nvcuda|nvlddmkm)\.dll$", "NVIDIA"), \
               (r"^(?:atidxx(?:32|64)|amdxx(?:32|64)|atio6axx|amdvlk(?:32|64)|aticfx(?:32|64)|amdihk64)\.dll$", "AMD"), \
               (r"^(?:igd10iumd(?:32|64)|igdumdim(?:32|64)|ig\w*icd(?:32|64)|igxelpicd64|igc(?:32|64)|igd12umd64)\.dll$", "Intel")
_OVERLAYS = {"discordhook64.dll": "l'overlay de Discord", "discordhook.dll": "l'overlay de Discord",
             "gameoverlayrenderer64.dll": "l'overlay de Steam", "gameoverlayrenderer.dll": "l'overlay de Steam",
             "rtsshooks64.dll": "RivaTuner / MSI Afterburner", "rtsshooks.dll": "RivaTuner / MSI Afterburner",
             "nvspcap64.dll": "l'overlay NVIDIA (GeForce Experience / NVIDIA App)", "graphics-hook64.dll": "la capture d'OBS",
             "owclient.dll": "Overwolf", "medal-hook64.dll": "Medal"}
_RE_DEFENDER = re.compile(r"(?:windows|microsoft) defender", re.I)
_SYSTEME_DLL = {"ntdll.dll", "kernelbase.dll", "ucrtbase.dll", "msvcrt.dll", "vcruntime140.dll", "msvcp140.dll", "combase.dll",
                "kernel32.dll", "user32.dll", "unknown", "coreclr.dll", "clr.dll"}
VENDEURS = {"10DE": "NVIDIA", "1002": "AMD", "1022": "AMD", "8086": "Intel", "10EC": "Realtek", "14E4": "Broadcom",
            "168C": "Qualcomm Atheros", "17CB": "Qualcomm", "1B21": "ASMedia", "144D": "Samsung", "1C5C": "SK hynix",
            "15B7": "Sandisk / WD", "1987": "Phison", "126F": "Silicon Motion", "8087": "Intel (Bluetooth)", "0BDA": "Realtek"}
_WHEA_CORRIGEES = {17: "liaison PCI Express (carte graphique, SSD ou Wi-Fi)", 19: "processeur", 47: "mémoire vive", 16: "matériel"}
_DISQUE_GRAVE = {("disk", 7): "secteurs illisibles", ("disk", 51): "erreur pendant une écriture", ("disk", 11): "erreur du contrôleur",
                 ("disk", 153): "lecture réessayée", ("ntfs", 55): "système de fichiers abîmé", ("ntfs", 98): "volume à réparer",
                 ("storahci", 129): "contrôleur réinitialisé", ("stornvme", 11): "erreur du contrôleur du SSD",
                 ("stornvme", 129): "contrôleur du SSD réinitialisé"}


# ====================================================================== 3. LECTURE DES ÉVÉNEMENTS (pur)
def _liste(v) -> list:
    if v is None:
        return []
    return [v] if isinstance(v, dict) else [x for x in v if isinstance(x, dict)]


def _date(t):
    try:
        return datetime.datetime.fromisoformat(str(t)[:19])
    except (TypeError, ValueError):
        return None


def _wh(mwh) -> str:
    return f"{mwh / 1000:.1f}".replace(".", ",")


def _jour(d) -> str:
    return d.strftime("%d/%m") if d else "?"


def _p(ev, i, defaut=""):
    p = ev.get("p") or []
    p = [p] if isinstance(p, str) else p
    return str(p[i]) if len(p) > i else defaut


def code_arret(ev) -> int:
    """Code d'arrêt d'un écran bleu (événement 1001 : « 0x0000009f (0x…, …) »)."""
    for txt in [_p(ev, 0), str(ev.get("msg", ""))]:
        m = re.search(r"0x([0-9a-fA-F]{2,16})\b", txt)
        if m:
            return int(m.group(1), 16)
    return 0


def nom_code(code: int) -> str:
    c = CODES_ARRET.get(code)
    return f"0x{code:X} {c[0]}" if c else f"0x{code:X}"


def pilote_installe(ev) -> dict:
    """Nom du pilote et fabricant d'un événement UserPnp 20001 (le message est traduit : on cherche des motifs)."""
    texte = " ".join([str(ev.get("msg", ""))] + [_p(ev, i) for i in range(12)])
    inf = re.search(r"([\w\-]+\.inf)", texte, re.I)
    ven = re.search(r"(?:VEN|VID)_([0-9A-Fa-f]{4})", texte)
    ok = not re.search(r"0x(?!0+\b)[0-9a-f]+\s*\.?\s*$", str(ev.get("msg", "")).strip(), re.I)
    return {"inf": inf.group(1).lower() if inf else "", "fabricant": VENDEURS.get(ven.group(1).upper(), "") if ven else "", "ok": ok}


def libelle_pilote(pi: dict) -> str:
    if pi["inf"] and pi["fabricant"]:
        return f"du pilote {pi['inf']} ({pi['fabricant']})"
    if pi["inf"]:
        return f"du pilote {pi['inf']}"
    return f"d'un pilote {pi['fabricant']}" if pi["fabricant"] else "d'un pilote"


def titre_maj(ev) -> str:
    """Titre de la mise à jour : la première propriété qui n'est ni un code d'erreur, ni un GUID, ni un numéro."""
    for i in range(6):
        v = _p(ev, i).strip()
        if len(v) >= 6 and re.search(r"[A-Za-z]{3,}", v) and not re.fullmatch(r"\{?[0-9a-fA-F\-]+\}?|0x[0-9a-fA-F]+", v):
            return v[:110]
    m = re.search(r"(?:suivante|following update)\s*:\s*(.+)$", str(ev.get("msg", "")))
    return (m.group(1) if m else str(ev.get("msg", "")))[:110]


# Mises à jour quotidiennes sans intérêt pour un diagnostic : applis du Microsoft Store, définitions de Defender
_RE_MAJ_BRUIT = re.compile(r"(?:^|\s|:\s*)9[A-Z0-9]{11}-|Defender Antivirus|KB2267602|\b2267602\b|Security Intelligence|"
                           r"Microsoft\.(?!Windows\b)[A-Za-z]+\.", re.I)


def maj_bruit(ev) -> bool:
    return bool(_RE_MAJ_BRUIT.search(titre_maj(ev) + " " + str(ev.get("msg", ""))))


def module_fautif(ev) -> tuple:
    """(appli, module) d'un plantage « Application Error » 1000."""
    return (_p(ev, 0) or "?").strip(), (_p(ev, 3) or "?").strip()


def verdict_module(appli: str, module: str) -> tuple:
    """(cause, famille) d'un plantage d'appli selon le module fautif."""
    mod = module.lower()
    if mod in _OVERLAYS:
        return f"le plantage vient de {_OVERLAYS[mod]}, qui s'injecte dans l'appli : désactive-le pour cette appli", "overlay"
    for motif, marque in _GPU_MODULES:
        if re.match(motif, mod):
            return f"le plantage vient du pilote graphique {marque} ({module})", "graphique"
    if mod == appli.lower():
        return "le plantage vient de l'appli elle-même : mets-la à jour (ou réinstalle-la)", "appli"
    if mod in _SYSTEME_DLL:
        return f"le plantage est interne à l'appli ({module}, bibliothèque de Windows qui ne fait que constater l'erreur) : mets-la à jour ou réinstalle-la", "appli"
    return f"le module fautif est {module}", "module"


# ====================================================================== 4. DIAGNOSTIC (pur, testable)
def _reco(ident, titre, pourquoi, gain="", risque="aucun", admin=False, annulable=False, coche=False, **extra):
    return {"id": ident, "titre": titre, "pourquoi": pourquoi, "gain": gain, "gain_octets": 0, "risque": risque,
            "admin": admin, "annulable": annulable, "coche": coche, **extra}


def _changements_avant(debut, changements) -> list:
    """Pilotes installés dans les 7 jours, mises à jour dans les 3 jours AVANT `debut` (pistes à vérifier en premier)."""
    if not debut:
        return []
    return [c for c in changements if c["t"] and debut - datetime.timedelta(days=7 if c["genre"] == "pilote" else 3) <= c["t"] <= debut]


def _piste(debut, changements, tous_evts) -> str:
    """« Ça a commencé le 12/12, 1 jour après l'installation de… » si un changement précède le premier incident."""
    avant = _changements_avant(debut, changements)
    if not avant:
        return ""
    # un pilote passe avant une mise à jour ; un pilote installé par HAPPY passe en premier (on en connaît le détail)
    c = max(avant, key=lambda x: (x["genre"] == "pilote", bool(x.get("happy")), x["t"]))
    ecart = (debut.date() - c["t"].date()).days
    quand = "le jour même de" if ecart == 0 else f"{ecart} jour{'s' if ecart > 1 else ''} après"
    if c.get("happy"):
        return (f"Le premier incident date du {_jour(debut)}, {quand} l'installation par HAPPY {c['libelle']} (le {_jour(c['t'])}) : "
                f"c'est la piste à vérifier en premier (coïncidence possible).")
    return (f"Le premier incident date du {_jour(debut)}, {quand} l'installation {c['libelle']} : "
            f"c'est la piste à vérifier en premier (coïncidence possible).")


def suspect(debut, changements):
    """Le pilote installé par HAPPY juste avant `debut`, s'il y en a un (pour proposer d'y revenir)."""
    avant = [c for c in _changements_avant(debut, changements) if c.get("happy") and c["genre"] == "pilote"]
    return max(avant, key=lambda x: x["t"]) if avant else None


def analyser_sante(s: dict, maintenant: datetime.datetime = None, installes_par_happy: list = None) -> dict:
    """Lecture des journaux de Windows -> constats, réparations et DIAGNOSTICS (cause + preuves + conseil).
    `installes_par_happy` : pilotes installés par le Docteur PC (son journal), [{"t": datetime, "libelle", "appareil"}]."""
    maintenant = maintenant or datetime.datetime.now()
    s = s or {}
    constats, recos, diags, chrono = [], [], [], []

    def ev(cle):
        return sorted(_liste(s.get(cle)), key=lambda e: str(e.get("t", "")))

    # -- ce qui a changé sur le PC (pistes)
    changements = []
    for e in ev("pilotes_installes"):
        pi = pilote_installe(e)
        if pi["ok"]:
            changements.append({"t": _date(e.get("t")), "libelle": libelle_pilote(pi), "genre": "pilote", "fabricant": pi["fabricant"]})
    for c in installes_par_happy or []:
        if c.get("t"):
            changements.append({"t": c["t"], "libelle": c["libelle"], "genre": "pilote", "happy": True, "appareil": c.get("appareil", "")})
    maj_ok, maj_ko = [], []
    for e in ev("mises_a_jour"):
        if maj_bruit(e):
            continue
        (maj_ok if int(e.get("id") or 0) == 19 else maj_ko).append(e)
    for e in maj_ok:
        changements.append({"t": _date(e.get("t")), "libelle": f"de la mise à jour « {titre_maj(e)} »", "genre": "maj"})
    for c in changements:
        chrono.append({"t": c["t"], "texte": ("Installation par HAPPY " if c.get("happy") else "Installation ") + c["libelle"],
                       "niveau": "alerte" if c.get("happy") else "info"})

    # -- écrans bleus
    bleus = ev("ecrans_bleus")
    suspects = []
    gpu_marque = ""
    familles_vues = set()
    if bleus:
        par_code = {}
        for e in bleus:
            par_code.setdefault(code_arret(e), []).append(e)
            chrono.append({"t": _date(e.get("t")), "texte": f"Écran bleu {nom_code(code_arret(e))}", "niveau": "ko"})
        for code, evs in sorted(par_code.items(), key=lambda x: -len(x[1])):
            nom, famille, cause = CODES_ARRET.get(code, ("", "", "code peu courant : la cause exacte demande l'analyse du fichier de vidage"))
            familles_vues.add(famille)
            debut = _date(evs[0].get("t"))
            n = len(evs)
            preuves = [f"{n} écran{'s' if n > 1 else ''} bleu{'s' if n > 1 else ''} avec le code {nom_code(code)} "
                       f"(du {_jour(debut)} au {_jour(_date(evs[-1].get('t')))})"]
            piste = _piste(debut, changements, bleus)
            if piste:
                preuves.append(piste)
            sus = suspect(debut, changements)
            if sus:
                suspects.append(sus)
            conseil = {
                "pilote": "Mets à jour les pilotes (bouton « Chercher des pilotes ») ; si ça a commencé après un pilote précis, reviens au précédent.",
                "graphique": "Mets à jour le pilote graphique (« Chercher des pilotes ») ; si tu overclockes la carte, remets-la d'origine.",
                "veille": "Mets à jour les pilotes Wi-Fi, graphique et USB ; en attendant, préfère « Arrêter » à « Mettre en veille ».",
                "memoire": "Lance le test de la mémoire de Windows (réparation proposée) ; si tu as activé un profil XMP/EXPO, essaie sans.",
                "disque": "Sauvegarde tes fichiers importants maintenant, puis lance la vérification du disque (réparation proposée).",
                "materiel": "Vérifie la chaleur (ventilateurs, poussière, surface dure) et retire tout overclocking ; si ça continue, c'est le matériel.",
                "systeme": "Lance la vérification des fichiers de Windows (réparation proposée).",
            }.get(famille, "Note le code et cherche si d'autres indices (pilote récent, disque) vont dans le même sens.")
            if sus:
                conseil = (f"Reviens d'abord au pilote d'avant pour « {sus.get('appareil') or sus['libelle']} » (réparation proposée : "
                           "« Restaurer le pilote précédent »). Si les écrans bleus s'arrêtent, c'était lui. Sinon, lance « Opérer » "
                           "(fichiers de Windows, disque, mémoire).")
            diags.append({"id": f"bsod:{code:x}", "gravite": "ko", "famille": famille or "inconnu",
                          "titre": f"{n} écran{'s' if n > 1 else ''} bleu{'s' if n > 1 else ''} en 30 jours",
                          "cause": cause[0].upper() + cause[1:] + ".", "preuves": preuves, "conseil": conseil,
                          "action": "pilotes" if famille in ("pilote", "graphique", "veille") and not sus else ""})
        constats.append({"texte": f"{len(bleus)} écran{'s' if len(bleus) > 1 else ''} bleu{'s' if len(bleus) > 1 else ''} en 30 jours", "niveau": "ko"})

    # -- pilote graphique qui plante et redémarre (sans forcément d'écran bleu)
    gpu = ev("graphique")
    if gpu:
        pil = _p(gpu[-1], 0).lower()
        gpu_marque = next((m for k, m in _GPU_PILOTES.items() if k in pil), "")
        for e in gpu:
            chrono.append({"t": _date(e.get("t")), "texte": "Pilote graphique planté puis relancé", "niveau": "alerte"})
        debut = _date(gpu[0].get("t"))
        preuves = [f"{len(gpu)} fois l'écran noir ou figé quelques secondes : le pilote graphique{(' ' + gpu_marque) if gpu_marque else ''}"
                   f"{(' (' + pil + ')') if pil else ''} a cessé de répondre puis a été relancé par Windows"]
        piste = _piste(debut, changements, gpu)
        if piste:
            preuves.append(piste)
        diags.append({"id": "gpu_tdr", "gravite": "alerte" if len(gpu) < 5 else "ko", "famille": "graphique",
                      "titre": f"Carte graphique qui décroche ({len(gpu)} fois)",
                      "cause": "Pilote graphique instable, carte trop chaude ou overclockée, ou alimentation juste en pleine charge.",
                      "preuves": preuves, "conseil": "Mets à jour le pilote graphique (« Chercher des pilotes » ou le site du fabricant) ; "
                                                     "surveille la chaleur en jeu ; retire tout overclocking.",
                      "action": "pilotes"})
        constats.append({"texte": f"Pilote graphique planté puis relancé {len(gpu)} fois", "niveau": "alerte"})

    # -- arrêts brutaux sans écran bleu
    brutaux = [e for e in ev("arrets_brutaux") if _p(e, 0, "0") in ("0", "")]
    for e in brutaux:
        chrono.append({"t": _date(e.get("t")), "texte": "Arrêt brutal (sans écran bleu)", "niveau": "ko"})
    bridages = ev("bridage")
    if brutaux:
        chaud = len(bridages) >= 5
        preuves = [f"{len(brutaux)} redémarrage{'s' if len(brutaux) > 1 else ''} sans arrêt propre ni écran bleu (dernier le {_jour(_date(brutaux[-1].get('t')))})"]
        if chaud:
            preuves.append(f"Le processeur a été bridé {len(bridages)} fois sur la même période : la chaleur ou l'alimentation est en cause")
        diags.append({"id": "arrets_brutaux", "gravite": "ko" if len(brutaux) >= 3 else "alerte", "famille": "materiel",
                      "titre": f"{len(brutaux)} arrêt{'s' if len(brutaux) > 1 else ''} brutal{'aux' if len(brutaux) > 1 else ''}",
                      "cause": ("Surchauffe ou alimentation qui lâche en charge." if chaud else
                                "Coupure de courant, bouton maintenu, PC complètement figé, ou alimentation / surchauffe."),
                      "preuves": preuves,
                      "conseil": "Si ce n'était ni une coupure ni toi : vérifie les ventilateurs et la poussière, branche le chargeur d'origine, "
                                 "et note ce que tu faisais (jeu, veille…) la prochaine fois.", "action": ""})
        constats.append({"texte": f"{len(brutaux)} arrêt{'s' if len(brutaux) > 1 else ''} brutal{'aux' if len(brutaux) > 1 else ''} sans écran bleu", "niveau": "ko" if len(brutaux) >= 3 else "alerte"})
    if len(bridages) >= 5:
        constats.append({"texte": f"Processeur bridé par la chaleur ou l'alimentation {len(bridages)} fois en 30 jours", "niveau": "alerte"})
        if not brutaux:
            diags.append({"id": "bridage", "gravite": "alerte", "famille": "materiel", "titre": "Processeur bridé (chaleur ou alimentation)",
                          "cause": "Le processeur a été ralenti par le BIOS : trop chaud, ou chargeur trop faible / débranché.",
                          "preuves": [f"{len(bridages)} bridages notés par Windows, dernier le {_jour(_date(bridages[-1].get('t')))}"],
                          "conseil": "Pose le portable sur une surface dure, dépoussière les grilles, utilise le chargeur d'origine. "
                                     "Ça explique des ralentissements soudains.", "action": ""})

    # -- erreurs matérielles (WHEA)
    whea = ev("whea")
    if whea:
        graves = [e for e in whea if int(e.get("id") or 0) not in _WHEA_CORRIGEES]
        corr = [e for e in whea if int(e.get("id") or 0) in _WHEA_CORRIGEES]
        if graves:
            diags.append({"id": "whea_grave", "gravite": "ko", "famille": "materiel", "titre": "Erreur matérielle grave",
                          "cause": "Le matériel lui-même a signalé une erreur qu'il n'a pas pu corriger.",
                          "preuves": [f"{len(graves)} erreur{'s' if len(graves) > 1 else ''} matérielle{'s' if len(graves) > 1 else ''} grave{'s' if len(graves) > 1 else ''}, dernière le {_jour(_date(graves[-1].get('t')))}"],
                          "conseil": "Retire tout overclocking, vérifie la chaleur, puis teste la mémoire. Si ça continue : SAV ou réparateur.",
                          "action": ""})
        if len(corr) >= 10:
            quoi = _WHEA_CORRIGEES.get(int(corr[-1].get("id") or 0), "matériel")
            constats.append({"texte": f"{len(corr)} erreurs matérielles corrigées au vol ({quoi}) : sans danger tant qu'il n'y a pas de plantage, "
                                      "mais signe d'une liaison fatiguée ou d'une économie d'énergie trop agressive", "niveau": "alerte"})

    # -- disque
    dis = ev("disque_err")
    graves_d = {}
    for e in dis:
        cle = (str(e.get("src", "")).lower(), int(e.get("id") or 0))
        if cle in _DISQUE_GRAVE:
            sys_ = "harddisk0" in " ".join(str(x).lower() for x in (e.get("p") or [])) or "harddisk" not in str(e).lower()
            graves_d.setdefault((_DISQUE_GRAVE[cle], sys_), []).append(e)
    sante = _liste(s.get("disques_sante"))
    malades = [d for d in sante if str(d.get("sante", "")).lower() not in ("", "healthy", "0", "sain")]
    for (quoi, sys_), evs in graves_d.items():
        chrono.append({"t": _date(evs[-1].get("t")), "texte": f"Disque : {quoi}", "niveau": "ko" if sys_ else "alerte"})
    if malades or any(sys_ for (_q, sys_) in graves_d):
        preuves = [f"Windows juge le disque « {d.get('nom')} » : {d.get('sante')} ({d.get('etat') or '?'})" for d in malades]
        preuves += [f"{len(evs)} × {quoi} (dernier le {_jour(_date(evs[-1].get('t')))})" for (quoi, sys_), evs in graves_d.items() if sys_]
        diags.append({"id": "disque", "gravite": "ko", "famille": "disque", "titre": "Disque en danger",
                      "cause": "Le disque a du mal à lire ou écrire certaines zones : il peut lâcher.",
                      "preuves": preuves, "conseil": "SAUVEGARDE tes fichiers importants maintenant (clé, disque externe, OneDrive), "
                                                     "puis lance la vérification du disque. Prévois de le remplacer.", "action": ""})
        recos.append(_reco("verifier_disque", "Vérifier le disque système (sans redémarrer)",
                           "Windows parcourt le système de fichiers et dit s'il est abîmé. Rien n'est effacé. Quelques minutes.",
                           "disque vérifié", "aucun", True, coche=True))
    for (quoi, sys_), evs in graves_d.items():
        if not sys_:
            constats.append({"texte": f"Disque secondaire ou clé USB : {len(evs)} × {quoi} (si c'est une clé, change-la)", "niveau": "alerte"})
    for d in sante:
        usure = d.get("usure")
        if isinstance(usure, (int, float)) and usure > 0:
            constats.append({"texte": f"SSD « {d.get('nom')} » : {usure:.0f} % de sa durée de vie utilisée"
                                      + (f", {d.get('heures')} h allumé" if d.get("heures") else ""),
                             "niveau": "ko" if usure >= 90 else "alerte" if usure >= 70 else "ok"})
        temp = d.get("temperature")
        if isinstance(temp, (int, float)) and temp > 0:
            constats.append({"texte": f"Température du disque « {d.get('nom')} » : {temp:.0f} °C"
                                      + (f" (maxi vu {d['temperature_max']:.0f} °C)" if isinstance(d.get("temperature_max"), (int, float)) and d["temperature_max"] else ""),
                             "niveau": "alerte" if temp >= 65 else "ok"})
    if sante and not malades and not graves_d:
        constats.append({"texte": "Disques jugés en bonne santé par Windows, aucune erreur de lecture en 30 jours", "niveau": "ok"})

    # -- applis qui plantent / se figent
    plantees = ev("applis_plantees")
    par_appli = {}
    for e in plantees:
        a, mod = module_fautif(e)
        par_appli.setdefault(a.lower(), {"nom": a, "evs": [], "modules": {}})
        par_appli[a.lower()]["evs"].append(e)
        par_appli[a.lower()]["modules"][mod] = par_appli[a.lower()]["modules"].get(mod, 0) + 1
    for cle, x in sorted(par_appli.items(), key=lambda kv: -len(kv[1]["evs"]))[:6]:
        n = len(x["evs"])
        mod = max(x["modules"].items(), key=lambda kv: kv[1])[0]
        cause, fam = verdict_module(x["nom"], mod)
        for e in x["evs"][-3:]:
            chrono.append({"t": _date(e.get("t")), "texte": f"« {x['nom']} » a planté", "niveau": "alerte"})
        if n >= 3 or fam in ("graphique", "overlay"):
            diags.append({"id": "appli:" + cle, "gravite": "alerte", "famille": fam,
                          "titre": f"« {x['nom']} » a planté {n} fois",
                          "cause": cause[0].upper() + cause[1:] + ".",
                          "preuves": [f"Module fautif : {mod} ({x['modules'][mod]} fois sur {n})",
                                      f"Dernier plantage le {_jour(_date(x['evs'][-1].get('t')))}"],
                          "conseil": {"graphique": "Mets à jour le pilote graphique (« Chercher des pilotes »).",
                                      "overlay": "Désactive cet overlay pour cette appli (réglages de Discord, Steam ou de l'outil), puis relance.",
                                      }.get(fam, "Mets l'appli à jour ; si ça continue, désinstalle-la et réinstalle-la."),
                          "action": "pilotes" if fam == "graphique" else ""})
    if plantees:
        constats.append({"texte": f"{len(plantees)} plantage{'s' if len(plantees) > 1 else ''} d'applis en 30 jours"
                                  + (" : " + ", ".join(f"{x['nom']} ({len(x['evs'])})" for x in sorted(par_appli.values(), key=lambda v: -len(v["evs"]))[:4])),
                         "niveau": "alerte" if len(plantees) >= 10 else "info"})
    figees = ev("applis_figees")
    if figees:
        noms = {}
        for e in figees:
            noms[_p(e, 0) or "?"] = noms.get(_p(e, 0) or "?", 0) + 1
        constats.append({"texte": f"{len(figees)} appli{'s' if len(figees) > 1 else ''} figée{'s' if len(figees) > 1 else ''} (« ne répond pas ») : "
                                  + ", ".join(f"{n} ({c})" for n, c in sorted(noms.items(), key=lambda kv: -kv[1])[:4]), "niveau": "info"})

    # -- services qui plantent
    svc = {}
    for e in ev("services"):
        svc[_p(e, 0) or "?"] = svc.get(_p(e, 0) or "?", 0) + 1
    for nom, n in sorted(svc.items(), key=lambda kv: -kv[1])[:3]:
        if n >= 3:
            constats.append({"texte": f"Le service « {nom} » s'est arrêté brutalement {n} fois", "niveau": "alerte"})

    # -- recos selon les familles
    for sus in {id(x): x for x in suspects}.values():
        app = sus.get("appareil") or sus["libelle"]
        recos.append(_reco("restaurer_pilote:" + re.sub(r"[^\w]+", "_", app)[:40], f"Restaurer le pilote précédent de « {app[:60]} »",
                           f"Installé par HAPPY le {_jour(sus['t'])}, juste avant les écrans bleus. HAPPY ouvre le Gestionnaire de périphériques : "
                           f"double-clique sur « {app[:60]} » › onglet Pilote › « Restaurer le pilote ». Windows remet la version d'avant, "
                           "proprement (HAPPY ne retire pas lui-même un pilote de stockage : le PC pourrait ne plus démarrer).",
                           "piste confirmée ou écartée", coche=True, appareil=app))
    if suspects:
        recos.append(_reco("restauration_systeme", "Restauration du système (revenir avant l'installation)",
                           "Ouvre l'outil de Windows : choisis un point de restauration daté d'AVANT l'installation du pilote "
                           "(par exemple « HAPPY Docteur PC »). Tes documents ne sont pas touchés ; les programmes installés depuis peuvent l'être.",
                           "retour en arrière complet", "faible", coche=False))
    graves = sum(1 for e in bleus)
    if graves >= 3:
        familles_vues.add("systeme_soin")
    if familles_vues & {"memoire"} or any(d["id"] == "whea_grave" for d in diags) or \
            sum(1 for e in bleus if code_arret(e) in (0x139, 0x13A, 0x50, 0x1A, 0x19, 0xC2, 0x0A)) >= 2:
        recos.append(_reco("test_memoire", "Tester la mémoire vive (outil de Windows)",
                           "Windows redémarre et teste la RAM (10 à 20 minutes) ; il te donne le résultat à l'ouverture de session. "
                           "Tu choisis dans sa fenêtre : redémarrer maintenant ou au prochain démarrage.", "cause confirmée ou écartée", coche=True))
    if familles_vues & {"systeme", "disque", "pilote", "systeme_soin"} or len(plantees) >= 15:
        recos.append(_reco("verifier_fichiers_windows", "Vérifier et réparer les fichiers de Windows",
                           "Compare chaque fichier de Windows à l'original et remplace ceux qui sont abîmés (outils DISM et SFC de Microsoft). "
                           "Long : 10 à 30 minutes, le PC reste utilisable.", "Windows réparé", "aucun", True,
                           coche=bool(familles_vues & {"systeme", "systeme_soin"})))
    if graves >= 3 and not any(r["id"] == "verifier_disque" for r in recos):
        recos.append(_reco("verifier_disque", "Vérifier le disque système (sans redémarrer)",
                           "Windows parcourt le système de fichiers et dit s'il est abîmé. Rien n'est effacé. Quelques minutes.",
                           "disque vérifié", "aucun", True, coche=True))

    # -- batterie
    for b in _liste(s.get("batteries")):
        o, a = int(b.get("origine") or 0), int(b.get("actuelle") or 0)
        if o > 0 and a > 0:
            usure = max(0, 100 - 100 * a / o)
            cyc = int(b.get("cycles") or 0)
            constats.append({"texte": f"Batterie : {usure:.0f} % d'usure ({_wh(a)} Wh sur {_wh(o)} Wh d'origine)"
                                      + (f", {cyc} cycles" if cyc else ""),
                             "niveau": "ko" if usure >= 50 else "alerte" if usure >= 30 else "ok"})
            if usure >= 30:
                diags.append({"id": "batterie", "gravite": "ko" if usure >= 50 else "alerte", "famille": "batterie",
                              "titre": f"Batterie usée à {usure:.0f} %",
                              "cause": "Une batterie perd de la capacité avec les cycles et la chaleur ; ce n'est pas réparable par logiciel.",
                              "preuves": [f"Capacité actuelle {_wh(a)} Wh contre {_wh(o)} Wh neuve" + (f", {cyc} cycles" if cyc else "")],
                              "conseil": "Évite de la laisser à 100 % branchée en permanence (active la limite de charge du fabricant si ton PC "
                                         "la propose) ; au-delà de 50 %, un remplacement redonne l'autonomie d'origine.", "action": ""})

    # -- Windows Update
    for e in maj_ko[-3:]:
        chrono.append({"t": _date(e.get("t")), "texte": f"Mise à jour échouée : {titre_maj(e)}", "niveau": "alerte"})
    if maj_ko:
        titres = list(dict.fromkeys(titre_maj(e) for e in maj_ko))
        constats.append({"texte": f"{len(maj_ko)} mise{'s' if len(maj_ko) > 1 else ''} à jour échouée{'s' if len(maj_ko) > 1 else ''} : " + " ; ".join(titres[:2]), "niveau": "alerte"})
        recos.append(_reco("ouvrir_windows_update", "Ouvrir Windows Update", "Pour relancer les mises à jour qui ont échoué.", coche=False))
    dm = _date(s.get("derniere_maj"))
    if dm:
        j = (maintenant - dm).days
        constats.append({"texte": f"Dernière mise à jour de Windows installée il y a {j} jour{'s' if j > 1 else ''}"
                                  + (f" ({s.get('derniere_maj_kb')})" if s.get("derniere_maj_kb") else ""),
                         "niveau": "alerte" if j > 45 else "ok"})
        if j > 45 and not maj_ko:
            recos.append(_reco("ouvrir_windows_update", "Ouvrir Windows Update", "Plus d'un mois et demi sans mise à jour : "
                               "les failles corrigées depuis restent ouvertes.", coche=True))
    if s.get("redemarrage_attendu"):
        constats.append({"texte": "Une mise à jour attend un redémarrage pour se terminer", "niveau": "alerte"})

    # -- antivirus
    tiers = [a for a in _liste(s.get("antivirus")) if not _RE_DEFENDER.search(str(a.get("nom", "")))]
    tiers_actif = [a for a in tiers if (int(a.get("etat") or 0) >> 12) & 0xF == 1]
    dfd = s.get("defender") if isinstance(s.get("defender"), dict) else None
    if tiers_actif:
        constats.append({"texte": f"Antivirus actif : {tiers_actif[0].get('nom')}", "niveau": "ok"})
    elif dfd:
        if not dfd.get("temps_reel") or not dfd.get("actif"):
            constats.append({"texte": "Protection en temps réel de Microsoft Defender COUPÉE, et aucun autre antivirus actif", "niveau": "ko"})
            recos.append(_reco("ouvrir_securite", "Ouvrir Sécurité Windows", "Pour réactiver la protection en temps réel.", coche=True))
        else:
            age = int(dfd.get("age_signatures") or 0)
            constats.append({"texte": "Microsoft Defender actif (définitions de virus " + ("du jour)" if age == 0 else f"d'il y a {age} jour{'s' if age > 1 else ''})"),
                             "niveau": "alerte" if age > 7 else "ok"})
    if int(s.get("menaces") or 0) > 0:
        constats.append({"texte": f"{s['menaces']} menace{'s' if s['menaces'] > 1 else ''} détectée{'s' if s['menaces'] > 1 else ''} "
                                  "par Defender en 30 jours : regarde l'historique de protection", "niveau": "alerte"})
        if not any(r["id"] == "ouvrir_securite" for r in recos):
            recos.append(_reco("ouvrir_securite", "Ouvrir Sécurité Windows", "Pour voir ce qui a été détecté et ce qui a été fait.", coche=False))

    # -- indice de stabilité de Windows
    if isinstance(s.get("stabilite"), (int, float)):
        st = float(s["stabilite"])
        constats.insert(0, {"texte": f"Indice de stabilité mesuré par Windows : {st:.1f}/10".replace(".", ","),
                            "niveau": "ko" if st < 4 else "alerte" if st < 7 else "ok"})

    lus = any(k in s for k in ("ecrans_bleus", "applis_plantees", "disques_sante"))
    if lus and not bleus and not brutaux and not gpu and not whea and not graves_d and len(plantees) < 3:
        constats.insert(0, {"texte": "Aucun écran bleu, arrêt brutal, erreur matérielle ou erreur disque en 30 jours", "niveau": "ok"})
    ordre = {"ko": 0, "alerte": 1}
    diags.sort(key=lambda d: ordre.get(d["gravite"], 2))
    chrono = sorted((c for c in chrono if c["t"]), key=lambda c: c["t"], reverse=True)[:14]
    chrono = [{"quand": c["t"].strftime("%d/%m %H:%M"), "texte": c["texte"], "niveau": c["niveau"]} for c in chrono]
    vus, uniques = set(), []
    for r in recos:
        if r["id"] not in vus:
            vus.add(r["id"])
            uniques.append(r)
    return {"constats": constats, "recos": uniques, "diagnostics": diags, "chronologie": chrono}


# ====================================================================== 5. VEILLE (pur, testable)
def nouveautes(v: dict, precedent: dict = None) -> list:
    """Événements graves trouvés par SCRIPT_VEILLE -> phrases d'alerte (une par sujet)."""
    v, precedent = v or {}, precedent or {}
    alertes = []
    bleus = _liste(v.get("ecrans_bleus"))
    if bleus:
        code = code_arret(bleus[-1])
        c = CODES_ARRET.get(code)
        alertes.append(("ecran_bleu", f"Le PC a fait un écran bleu ({nom_code(code)})" + (f" : {c[2]}." if c else ".")
                        + " J'ai ajouté le diagnostic dans le Docteur PC."))
    brutaux = [e for e in _liste(v.get("arrets_brutaux")) if _p(e, 0, "0") in ("0", "")]
    if brutaux and not bleus:
        alertes.append(("arret_brutal", "Le PC s'est éteint brutalement, sans écran bleu. Si ce n'était pas une coupure de courant, "
                                        "c'est souvent la chaleur ou l'alimentation : regarde le Docteur PC."))
    graves = [e for e in _liste(v.get("whea")) if int(e.get("id") or 0) not in _WHEA_CORRIGEES]
    if graves:
        alertes.append(("whea", "Le matériel a signalé une erreur grave. Regarde le Docteur PC."))
    gpu = _liste(v.get("graphique"))
    if len(gpu) >= 2:
        alertes.append(("gpu", f"Le pilote graphique a planté {len(gpu)} fois depuis tout à l'heure. Une mise à jour du pilote aide souvent."))
    disque = [e for e in _liste(v.get("disque_err")) if (str(e.get("src", "")).lower(), int(e.get("id") or 0)) in _DISQUE_GRAVE
              and "harddisk0" in " ".join(str(x).lower() for x in (e.get("p") or []))]
    if disque:
        alertes.append(("disque", "Le disque système a eu des erreurs de lecture. Sauvegarde tes fichiers importants, puis vérifie-le dans le Docteur PC."))
    avant = {str(d.get("nom")): str(d.get("sante", "")).lower() for d in _liste(precedent.get("disques_sante"))}
    for d in _liste(v.get("disques_sante")):
        nom, sante = str(d.get("nom")), str(d.get("sante", "")).lower()
        if sante and sante != "healthy" and avant.get(nom, "healthy") == "healthy":
            alertes.append(("disque_sante:" + nom, f"Windows juge maintenant le disque « {nom} » : {d.get('sante')}. Sauvegarde tes fichiers maintenant."))
    plantees = {}
    for e in _liste(v.get("applis_plantees")):
        a, mod = module_fautif(e)
        plantees.setdefault(a, []).append(mod)
    for a, mods in plantees.items():
        if len(mods) >= 2:
            cause, _f = verdict_module(a, max(set(mods), key=mods.count))
            alertes.append(("appli:" + a.lower(), f"« {a} » a planté {len(mods)} fois : {cause}."))
    def protege(x):
        tiers = [a for a in _liste(x.get("antivirus")) if not _RE_DEFENDER.search(str(a.get("nom", "")))
                 and (int(a.get("etat") or 0) >> 12) & 0xF == 1]
        d = x.get("defender") if isinstance(x.get("defender"), dict) else None
        return True if tiers else (bool(d.get("temps_reel")) if d else None)
    if protege(v) is False and protege(precedent) is not False:
        alertes.append(("antivirus", "La protection antivirus en temps réel vient d'être coupée et aucun autre antivirus n'est actif."))
    return alertes


def prevision_disque(historique: list, maintenant: float, total: float = 0) -> dict:
    """Historique [(t, octets_libres), …] -> vitesse de remplissage (octets/jour) et date de saturation si elle approche.
    Régression linéaire sur les 7 derniers jours ; rien tant qu'il y a moins de 2 jours de mesures."""
    pts = [(float(t), float(l)) for t, l in historique if maintenant - float(t) <= 7 * 86400]
    if len(pts) < 4 or pts[-1][0] - pts[0][0] < 2 * 86400:
        return {}
    n = len(pts)
    mx = sum(t for t, _l in pts) / n
    my = sum(l for _t, l in pts) / n
    var = sum((t - mx) ** 2 for t, _l in pts)
    if var <= 0:
        return {}
    pente = sum((t - mx) * (l - my) for t, l in pts) / var        # octets par seconde (négatif = se remplit)
    par_jour = -pente * 86400
    libre = pts[-1][1]
    r = {"par_jour": par_jour, "libre": libre}
    if par_jour > 0:
        reste = libre - (0.02 * total if total else 0)          # Windows devient inutilisable un peu avant 0
        r["jours"] = max(0.0, reste / par_jour)
    return r
