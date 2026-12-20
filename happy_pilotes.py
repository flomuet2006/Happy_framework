"""
HAPPY 6.13 -- PILOTES : chercher soi-même, ailleurs que chez Windows Update, et préparer l'installation.

Deux sources officielles en plus de Windows Update (géré par happy_docteur) :
  - le CATALOGUE MICROSOFT (catalog.update.microsoft.com) : recherche par l'identifiant matériel exact de chaque carte
    (PCI\\VEN_10EC&DEV_C822...). On y trouve des pilotes que Windows Update ne propose pas d'office. Fichiers .cab
    signés par Microsoft ;
  - le CATALOGUE HP (hpia.hpcloud.hp.com, celui de HP Image Assistant) : les SoftPaq du modèle exact (carte mère),
    avec leur empreinte SHA-256, signés « HP Inc. ». Seulement sur un PC HP.

Garde-fous (appliqués par le code, pas par un prompt) :
  - lecture seule ici : rien n'est installé par ce module ; il cherche, télécharge et VÉRIFIE ;
  - téléchargements seulement en HTTPS et seulement depuis les serveurs de Microsoft ou de HP (liste fixe) ;
  - un pilote n'est retenu que s'il vise un appareil PRÉSENT dans le PC et qu'il est PLUS RÉCENT que celui installé ;
  - fichier vérifié : empreinte SHA-256 (HP), signature Authenticode valide et signataire attendu (Microsoft / HP Inc.),
    et pour le catalogue Microsoft, le fichier .inf du pilote doit nommer l'identifiant matériel de la carte ;
  - l'installation est faite par happy_docteur (commande admin écrite à l'avance, ton « oui », la fenêtre de Windows,
    un point de restauration) et cette commande REVÉRIFIE empreinte et signature sur une copie que seul l'admin peut
    modifier.
"""
import html
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request

WINDOWS = os.name == "nt"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) HAPPY-pilotes"
TAILLE_MAX = 900 * 1024 * 1024
MAX_APPAREILS = 14                                    # recherches au catalogue Microsoft par passage

CATALOGUE = "https://www.catalog.update.microsoft.com/"
REF_HP = "https://hpia.hpcloud.hp.com/ref/"
SIGNATAIRES = {"catalogue": "O=Microsoft Corporation", "hp": "HP Inc."}
_HOTES_OK = {
    "catalogue": re.compile(r"^https://(?:catalog\.s\.download\.windowsupdate\.com|download\.windowsupdate\.com|"
                            r"dl\.delivery\.mp\.microsoft\.com)/[\w./%-]+\.cab$", re.I),
    "hp": re.compile(r"^https://ftp\.hp\.com/pub/softpaq/sp\d+-\d+/sp\d{5,7}\.exe$", re.I),
    "ref_hp": re.compile(r"^https://hpia\.hpcloud\.hp\.com/ref/[0-9a-f]{4}/[0-9a-f]{4}_64_[\w.]+\.cab$", re.I),
}
_RE_GUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_RE_SP = re.compile(r"^sp\d{5,7}$", re.I)
_RE_SHA = re.compile(r"^[0-9a-fA-F]{64}$")
CLASSES_UTILES = ("net", "bluetooth", "display", "media", "camera", "image", "biometric", "hdc", "scsiadapter", "system")

SCRIPT_INVENTAIRE = r"""
$ErrorActionPreference = 'SilentlyContinue'
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$bb = Get-CimInstance Win32_BaseBoard
$cs = Get-CimInstance Win32_ComputerSystem
$app = @(Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceID -match '^(PCI|USB|HDAUDIO|BTH|ACPI)\\' -and $_.HardWareID } | ForEach-Object {
  @{ nom = "$($_.DeviceName)"; materiel = "$($_.HardWareID)"; instance = "$($_.DeviceID)"; classe = "$($_.DeviceClass)";
     version = "$($_.DriverVersion)"; date = $(if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } else { '' }); fournisseur = "$($_.DriverProviderName)" } })
@{ ok = $true; build = "$($cv.CurrentBuildNumber)"; version_windows = "$($cv.DisplayVersion)"; arch = "$env:PROCESSOR_ARCHITECTURE";
   carte_mere = "$($bb.Product)"; fabricant = "$($cs.Manufacturer)"; modele = "$($cs.Model)"; appareils = $app } | ConvertTo-Json -Depth 4 -Compress
"""

_core = None


def _log(niveau: str, msg: str, *a):
    if _core is not None:
        getattr(_core.logger, niveau)(msg, *a)


# ---------------------------------------------------------------- versions et identifiants
def version(v) -> tuple:
    """« 2024.10.231.0 » -> (2024, 10, 231, 0) ; vide si ce n'est pas une version."""
    m = re.search(r"\d+(?:\.\d+){1,3}", str(v or ""))
    return tuple(int(x) for x in m.group(0).split(".")) if m else ()


def plus_recente(nouvelle, actuelle) -> bool:
    a, b = version(nouvelle), version(actuelle)
    if not a:
        return False
    if not b:
        return True
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def materiel_court(hwid: str) -> str:
    """« PCI\\VEN_10EC&DEV_C822&SUBSYS_85F7103C&REV_00 » -> « VEN_10EC&DEV_C822 » (USB : VID_xxxx&PID_xxxx)."""
    m = re.search(r"(VEN_[0-9A-F]{4}&DEV_[0-9A-F]{4}|VID_[0-9A-F]{4}&PID_[0-9A-F]{4})", str(hwid or "").upper())
    return m.group(1) if m else ""


def requetes_catalogue(hwid: str) -> list:
    """Ce qu'on tape dans le catalogue : d'abord la carte exacte du fabricant du PC (SUBSYS), puis la puce seule."""
    h = str(hwid or "").upper()
    court = materiel_court(h)
    if not court:
        return []
    sub = re.search(r"&(SUBSYS_[0-9A-F]{8})", h)
    return ([f"{court}&{sub.group(1)}"] if sub else []) + [court]


def appareils_utiles(inv: dict) -> list:
    """Les appareils dont on cherche le pilote : réseau d'abord, une seule fois par puce, au plus MAX_APPAREILS."""
    vus, res = set(), []
    for a in inv.get("appareils") or []:
        if not isinstance(a, dict):
            continue
        classe = str(a.get("classe", "")).lower()
        court = materiel_court(a.get("materiel", ""))
        if not court or classe not in CLASSES_UTILES or court in vus:
            continue
        vus.add(court)
        res.append(a)
    res.sort(key=lambda a: (str(a.get("classe", "")).lower() not in ("net", "bluetooth"), str(a.get("classe", "")).lower()))
    return res[:MAX_APPAREILS]


# ---------------------------------------------------------------- réseau
def _http(url: str, data: bytes = None, timeout: int = 30, limite: int = 8 * 1024 * 1024) -> bytes:
    """GET (ou POST si data) en HTTPS seulement. Remplacé dans les tests."""
    if not url.lower().startswith("https://"):
        raise ValueError("adresse non HTTPS refusée")
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **({"Content-Type": "application/x-www-form-urlencoded"} if data else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        corps = r.read(limite + 1)
    if len(corps) > limite:
        raise ValueError("réponse trop grosse")
    return corps


def _telecharger(url: str, chemin: str, source: str) -> str:
    """Télécharge un fichier de pilote depuis un serveur autorisé ; renvoie son SHA-256."""
    import hashlib
    if not _HOTES_OK[source].match(url):
        raise ValueError(f"adresse de téléchargement refusée : {url[:80]}")
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    h, n = hashlib.sha256(), 0
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r, open(chemin + ".part", "wb") as f:
        while True:
            bloc = r.read(1 << 20)
            if not bloc:
                break
            n += len(bloc)
            if n > TAILLE_MAX:
                raise ValueError("fichier trop gros")
            h.update(bloc)
            f.write(bloc)
    os.replace(chemin + ".part", chemin)
    return h.hexdigest()


def _sha256(chemin: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


# ---------------------------------------------------------------- catalogue Microsoft
def _texte(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


def lire_recherche_catalogue(page: str) -> list:
    """Lignes du tableau de résultats (Search.aspx) : guid, titre, produits, classement, date, version, taille."""
    res = []
    for m in re.finditer(r'<tr id="([0-9a-fA-F-]{36})_R\d+"[^>]*>(.*?)</tr>', page or "", re.S):
        guid, ligne = m.group(1), m.group(2)
        cellules = dict(re.findall(r'<td[^>]*id="[0-9a-fA-F-]{36}_C(\d)_R\d+"[^>]*>(.*?)</td>', ligne, re.S))
        if not _RE_GUID.match(guid) or len(cellules) < 7:
            continue
        taille = re.search(r'_originalSize">\s*(\d+)', cellules.get("6", ""))
        date = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", _texte(cellules.get("4", "")))
        res.append({"id": guid.lower(), "titre": _texte(cellules.get("1", ""))[:200], "produits": _texte(cellules.get("2", ""))[:200],
                    "classement": _texte(cellules.get("3", ""))[:80],
                    "date": f"{date.group(3)}-{int(date.group(1)):02d}-{int(date.group(2)):02d}" if date else "",
                    "version": _texte(cellules.get("5", ""))[:40], "taille": int(taille.group(1)) if taille else 0})
    return res


def liens_catalogue(page: str) -> list:
    """Adresses des fichiers dans la réponse de DownloadDialog.aspx (seulement les serveurs de Microsoft)."""
    page = (page or "").replace("www.download.windowsupdate", "download.windowsupdate")
    urls = re.findall(r"(https?://(?:dl\.delivery\.mp\.microsoft\.com|(?:catalog\.s\.)?download\.windowsupdate\.com)/[^'\"\s]+)", page)
    return [re.sub(r"^http://", "https://", u) for u in urls]


def _bon_produit(ligne: dict, windows11: bool, arm: bool) -> bool:
    texte = f"{ligne['titre']} {ligne['produits']}".lower()
    if "driver" not in ligne["classement"].lower() and "pilote" not in ligne["classement"].lower():
        return False
    if ("arm64" in texte) != arm:
        return False
    return ("windows 11" in texte) if windows11 else ("windows 10" in texte)


def chercher_catalogue(appareil: dict, windows11: bool = True, arm: bool = False) -> dict:
    """Le pilote le plus récent du catalogue Microsoft pour un appareil, s'il est plus récent que l'installé (sinon None)."""
    meilleur = None
    for q in requetes_catalogue(appareil.get("materiel", "")):
        try:
            page = _http(CATALOGUE + "Search.aspx?q=" + urllib.parse.quote(q)).decode("utf-8", "replace")
        except Exception as e:
            _log("info", "Pilotes : catalogue Microsoft injoignable pour %s (%s).", q, e)
            return {"erreur": "Catalogue Microsoft injoignable (pas d'Internet ?)."}
        for l in lire_recherche_catalogue(page):
            if not _bon_produit(l, windows11, arm):
                continue
            v = l["version"] if version(l["version"]) else (re.findall(r"\d+(?:\.\d+){2,3}", l["titre"]) or [""])[-1]
            if not plus_recente(v, appareil.get("version")):
                continue
            if meilleur is None or plus_recente(v, meilleur["version"]):
                meilleur = dict(l, version=v)
        if meilleur:
            break                                     # la carte exacte du PC a un pilote : on s'arrête là
    if not meilleur:
        return None
    return {"source": "catalogue", "id": meilleur["id"], "titre": meilleur["titre"], "date": meilleur["date"],
            "version": meilleur["version"], "taille": meilleur["taille"], "appareil": str(appareil.get("nom", ""))[:80],
            "classe": str(appareil.get("classe", "")), "materiel": materiel_court(appareil.get("materiel", "")),
            "version_actuelle": str(appareil.get("version", "")), "editeur": "Microsoft (catalogue officiel)"}


def url_catalogue(guid: str) -> str:
    if not _RE_GUID.match(guid):
        raise ValueError("identifiant invalide")
    corps = urllib.parse.urlencode({"updateIDs": json.dumps([{"size": 0, "languages": "", "uidInfo": guid, "updateID": guid}])}).encode()
    liens = [u for u in liens_catalogue(_http(CATALOGUE + "DownloadDialog.aspx", data=corps).decode("utf-8", "replace"))
             if _HOTES_OK["catalogue"].match(u)]
    if not liens:
        raise ValueError("le catalogue ne donne pas de fichier .cab pour ce pilote")
    return liens[0]


def lire_inf(texte: str) -> dict:
    """Version (DriverVer) et identifiants matériels nommés par un fichier .inf."""
    v = re.search(r"^\s*DriverVer\s*=\s*([\d/]+)\s*,\s*([\d.]+)", texte, re.M | re.I)
    return {"version": v.group(2) if v else "", "materiels": set(re.findall(r"(VEN_[0-9A-F]{4}&DEV_[0-9A-F]{4}|VID_[0-9A-F]{4}&PID_[0-9A-F]{4})",
                                                                             texte.upper()))}


def _lire_texte(chemin: str) -> str:
    brut = open(chemin, "rb").read(4 * 1024 * 1024)
    for enc in ("utf-16",) if brut[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8", "cp1252"):
        try:
            return brut.decode(enc)
        except UnicodeDecodeError:
            continue
    return brut.decode("latin-1")


def verifier_inf(dossier: str, materiel: str) -> dict:
    """Parmi les .inf dépliés : celui qui nomme la carte. Sans lui, le pilote n'est pas pour ce PC."""
    for racine, _d, fichiers in os.walk(dossier):
        for f in fichiers:
            if f.lower().endswith(".inf"):
                info = lire_inf(_lire_texte(os.path.join(racine, f)))
                if materiel in info["materiels"]:
                    return {"ok": True, "inf": f, "version": info["version"]}
    return {"ok": False}


# ---------------------------------------------------------------- catalogue HP
def references_hp(carte_mere: str, windows11: bool, version_windows: str = "") -> list:
    """Adresses à essayer pour le fichier de référence HP du modèle (la première qui existe est la bonne)."""
    pid = str(carte_mere or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{4}", pid):
        return []
    dv = str(version_windows or "").strip().lower()
    w10 = ["10.0.2009", "10.0.2004", "10.0.1909"]
    w11 = ([f"11.0.{dv}"] if re.fullmatch(r"\d\dh\d", dv) else []) + ["11.0"]
    return [f"{REF_HP}{pid}/{pid}_64_{r}.cab" for r in (w11 + w10 if windows11 else w10 + w11)]


def _balise(bloc: str, nom: str) -> str:
    m = re.search(rf"<{nom}>(.*?)</{nom}>", bloc, re.S)
    return html.unescape(m.group(1).strip()) if m else ""


def lire_reference_hp(xml: str, inv: dict) -> list:
    """Les SoftPaq de pilotes HP plus récents que l'installé, pour les appareils présents dans le PC."""
    windows11 = int(re.sub(r"\D", "", str(inv.get("build", "0"))) or 0) >= 22000
    softpaqs = {}
    for b in re.findall(r"<UpdateInfo(?:\s[^>]*)?>(.*?)</UpdateInfo>", xml or "", re.S):
        sp = _balise(b, "Id").lower()
        if not _RE_SP.match(sp):
            continue
        url = _balise(b, "Url")
        url = url if url.lower().startswith("http") else "https://" + url
        os_ = [x.strip().upper() for x in _balise(b, "SupportedOS").split(",")]
        silencieux = _balise(b, "SilentInstall").lower()
        softpaqs[sp] = {"id": sp, "nom": _balise(b, "Name")[:100], "categorie": _balise(b, "Category"), "version_sp": _balise(b, "Version"),
                        "url": re.sub(r"^http://", "https://", url), "sha256": _balise(b, "SHA256").lower(), "date": _balise(b, "DateReleased"),
                        "taille": int(_balise(b, "Size") or 0) if _balise(b, "Size").isdigit() else 0,
                        "os_ok": any((o.startswith("W11") and not o.startswith(("W11A", "W11IOT"))) if windows11 else o.startswith("WT64") for o in os_),
                        "silencieux": bool(silencieux) and not re.search(r"not support|^none$|^n/?a$", silencieux)}
    installes = [a for a in inv.get("appareils") or [] if isinstance(a, dict) and a.get("materiel")]
    choix = {}
    for d in re.findall(r"<Device>(.*?)</Device>", xml or "", re.S):
        ident = (_balise(d, "DeviceId") or _balise(d, "HardwareId")).upper()
        if "\\" not in ident:
            continue
        v_hp = _balise(d, "DriverVersion")
        for ref in re.findall(r'<UpdateInfo\s+IdRef="(sp\d+)"', d, re.I):
            s = softpaqs.get(ref.lower())
            if not s or not s["categorie"].lower().startswith("driver") or not s["os_ok"] or not s["silencieux"]:
                continue
            if not _RE_SHA.match(s["sha256"]) or not _HOTES_OK["hp"].match(s["url"]):
                continue
            for a in installes:
                hw = str(a["materiel"]).upper()
                if not (hw == ident or hw.startswith(ident + "&")):
                    continue
                if not plus_recente(v_hp, a.get("version")):
                    continue
                court = materiel_court(hw) or ident
                if court not in choix or plus_recente(v_hp, choix[court]["version"]):
                    choix[court] = {"source": "hp", "id": s["id"], "titre": s["nom"], "date": s["date"], "version": v_hp, "taille": s["taille"],
                                    "appareil": str(a.get("nom", ""))[:80], "classe": str(a.get("classe", "")), "materiel": court,
                                    "version_actuelle": str(a.get("version", "")), "editeur": "HP (catalogue officiel du modèle)",
                                    "url": s["url"], "sha256": s["sha256"]}
    # un même SoftPaq peut couvrir plusieurs appareils : une seule installation
    uniques = {}
    for c in choix.values():
        uniques.setdefault(c["id"], c)
    return list(uniques.values())


def _deplier(cab: str, dossier: str):
    """Déplie un .cab avec l'outil de Windows (sans droits admin)."""
    os.makedirs(dossier, exist_ok=True)
    subprocess.run(["expand.exe", "-F:*", cab, dossier], capture_output=True, timeout=300,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def chercher_hp(inv: dict, dossier: str) -> dict:
    if not re.search(r"\bhp\b|hewlett", str(inv.get("fabricant", "")).lower()):
        return {"pilotes": []}
    windows11 = int(re.sub(r"\D", "", str(inv.get("build", "0"))) or 0) >= 22000
    urls = references_hp(inv.get("carte_mere", ""), windows11, inv.get("version_windows", ""))
    if not urls:
        return {"pilotes": [], "erreur": "Modèle HP non reconnu (carte mère sans identifiant HP)."}
    for url in urls:
        try:
            brut = _http(url, timeout=30, limite=20 * 1024 * 1024)
        except Exception as e:
            if "404" in str(e):
                continue
            return {"pilotes": [], "erreur": "Catalogue HP injoignable (pas d'Internet ?)."}
        if brut.lstrip()[:5] == b"<?xml" or b"<ImagePal" in brut[:500]:
            xml = brut.decode("utf-8", "replace")
        else:
            cab = os.path.join(dossier, "reference_hp.cab")
            os.makedirs(dossier, exist_ok=True)
            open(cab, "wb").write(brut)
            sortie = os.path.join(dossier, "reference_hp")
            import shutil
            shutil.rmtree(sortie, ignore_errors=True)
            _deplier(cab, sortie)
            xmls = [os.path.join(sortie, f) for f in os.listdir(sortie) if f.lower().endswith(".xml")] if os.path.isdir(sortie) else []
            if not xmls:
                return {"pilotes": [], "erreur": "Référence HP illisible."}
            xml = _lire_texte(xmls[0])
        return {"pilotes": lire_reference_hp(xml, inv)}
    return {"pilotes": [], "erreur": "HP ne publie pas de catalogue pour ce modèle."}


# ---------------------------------------------------------------- vérification et préparation
def _signature(chemin: str) -> dict:
    """Signature Authenticode (PowerShell, sans droits admin)."""
    if not re.fullmatch(r"[^'\"`$\r\n;|&<>]{3,260}", chemin):
        return {"statut": "chemin refusé", "signataire": ""}
    script = (f"$s = Get-AuthenticodeSignature -LiteralPath '{chemin}'; "
              "@{ statut = \"$($s.Status)\"; signataire = \"$($s.SignerCertificate.Subject)\" } | ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], capture_output=True,
                           text=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return json.loads(r.stdout or "{}")
    except Exception as e:
        return {"statut": f"vérification impossible ({str(e)[:60]})", "signataire": ""}


def signature_ok(sig: dict, source: str) -> bool:
    return str(sig.get("statut", "")) == "Valid" and SIGNATAIRES[source].lower() in str(sig.get("signataire", "")).lower()


def preparer(c: dict, dossier: str) -> dict:
    """Télécharge et vérifie un pilote trouvé. Met c["pret"], c["fichier"], c["sha256"] ; c["refus"] sinon."""
    if c.get("pret") and os.path.isfile(c.get("fichier", "")) and _sha256(c["fichier"]) == c.get("sha256"):
        return c
    c.pop("refus", None)
    try:
        if c["source"] == "catalogue":
            if not _RE_GUID.match(c["id"]):
                raise ValueError("identifiant invalide")
            fichier = os.path.join(dossier, "catalogue", c["id"] + ".cab")
            c["sha256"] = _telecharger(url_catalogue(c["id"]), fichier, "catalogue")
        elif c["source"] == "hp":
            if not _RE_SP.match(c["id"]) or not _RE_SHA.match(c.get("sha256", "")):
                raise ValueError("SoftPaq invalide")
            fichier = os.path.join(dossier, "hp", c["id"].lower() + ".exe")
            if _telecharger(c["url"], fichier, "hp") != c["sha256"]:
                os.remove(fichier)
                raise ValueError("empreinte différente de celle publiée par HP : fichier supprimé")
        else:
            raise ValueError("source inconnue")
        sig = _signature(fichier)
        if not signature_ok(sig, c["source"]):
            os.remove(fichier)
            raise ValueError(f"signature refusée ({sig.get('statut')}, {str(sig.get('signataire'))[:60]}) : fichier supprimé")
        if c["source"] == "catalogue":
            deplie = tempfile.mkdtemp(prefix="happy_inf_")
            _deplier(fichier, deplie)
            v = verifier_inf(deplie, c["materiel"])
            if not v["ok"]:
                os.remove(fichier)
                raise ValueError("ce pilote ne nomme pas ta carte dans son .inf : fichier supprimé")
            if v["version"] and not plus_recente(v["version"], c.get("version_actuelle")):
                os.remove(fichier)
                raise ValueError(f"le .inf annonce la version {v['version']}, pas plus récente : fichier supprimé")
        c.update(pret=True, fichier=fichier, verifie=time.time())
    except Exception as e:
        c.update(pret=False, refus=str(e)[:160])
        _log("warning", "Pilotes : %s %s refusé (%s).", c.get("source"), c.get("id"), e)
    return c


# ---------------------------------------------------------------- tout chercher
def inventaire(powershell) -> dict:
    d = json.loads(powershell(SCRIPT_INVENTAIRE, timeout=180) or "{}")
    app = d.get("appareils") or []
    d["appareils"] = [app] if isinstance(app, dict) else app
    return d


def chercher(inv: dict, dossier: str, versions_wu: set = frozenset()) -> dict:
    """Catalogue Microsoft + HP. versions_wu : versions déjà proposées par Windows Update (pas de doublon)."""
    windows11 = int(re.sub(r"\D", "", str(inv.get("build", "0"))) or 0) >= 22000
    arm = "arm" in str(inv.get("arch", "")).lower()
    trouves, erreurs = [], []
    for a in appareils_utiles(inv):
        r = chercher_catalogue(a, windows11, arm)
        if r and r.get("erreur"):
            erreurs.append(r["erreur"])
            break
        if r:
            trouves.append(r)
    hp = chercher_hp(inv, dossier)
    if hp.get("erreur"):
        erreurs.append(hp["erreur"])
    # par appareil : la version la plus récente ; à égalité, HP (réglé pour le modèle) avant le catalogue
    par = {}
    for c in trouves + hp["pilotes"]:
        if c["version"] in versions_wu:
            continue
        k = c["materiel"]
        if k not in par or plus_recente(c["version"], par[k]["version"]) or (c["version"] == par[k]["version"] and c["source"] == "hp"):
            par[k] = c
    return {"ok": True, "pilotes": list(par.values()), "erreurs": list(dict.fromkeys(erreurs)), "appareils": len(appareils_utiles(inv))}


# ---------------------------------------------------------------- installation (commande ADMIN écrite à l'avance)
_RE_CHEMIN = re.compile(r"^(?:[A-Za-z]:\\|/)[^'\"`$\r\n;|&<>*?]{3,240}$")


def commande_admin(c: dict, dossier: str) -> str:
    """PowerShell admin d'installation. Seuls entrent : un chemin DANS le dossier de HAPPY, une empreinte, un identifiant.
    La commande copie le fichier dans un dossier de Windows (modifiable par l'admin seul), puis revérifie empreinte et
    signature SUR LA COPIE avant d'installer."""
    fichier, sha = str(c.get("fichier", "")), str(c.get("sha256", "")).upper()
    racine = os.path.normcase(os.path.realpath(dossier))
    if not _RE_CHEMIN.match(fichier) or not os.path.normcase(os.path.realpath(fichier)).startswith(racine + os.sep):
        raise ValueError("fichier de pilote hors du dossier de HAPPY")
    if not _RE_SHA.match(sha):
        raise ValueError("empreinte invalide")
    verif = ("$h = (Get-FileHash -LiteralPath $c -Algorithm SHA256).Hash; if ($h -ne '" + sha + "') { throw 'fichier modifié depuis la vérification' }; "
             "$s = Get-AuthenticodeSignature -LiteralPath $c; ")
    if c.get("source") == "catalogue":
        if not _RE_GUID.match(str(c.get("id", ""))):
            raise ValueError("identifiant invalide")
        d = f"$d = Join-Path $env:SystemRoot 'Temp\\HAPPY_pilote_{c['id']}'; "
        return (d + "Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Path $d | Out-Null; "
                f"$c = Join-Path $d 'pilote.cab'; Copy-Item -LiteralPath '{fichier}' -Destination $c; " + verif +
                "if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { throw 'signature Microsoft absente' }; "
                "expand.exe -F:* $c $d | Out-Null; pnputil /add-driver (Join-Path $d '*.inf') /subdirs /install | Out-Null; $e = $LASTEXITCODE; "
                "Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue; "
                "if ($e -ne 0 -and $e -ne 3010) { throw \"Windows a refusé le pilote (pnputil code $e)\" }")
    if c.get("source") == "hp":
        sp = str(c.get("id", "")).lower()
        if not _RE_SP.match(sp):
            raise ValueError("SoftPaq invalide")
        return (f"$d = Join-Path $env:SystemRoot 'Temp\\HAPPY_{sp}'; Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue; "
                f"New-Item -ItemType Directory -Path $d | Out-Null; $c = Join-Path $d '{sp}.exe'; Copy-Item -LiteralPath '{fichier}' -Destination $c; "
                + verif + "if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'HP Inc\\.') { throw 'signature HP absente' }; "
                "$p = Start-Process -FilePath $c -ArgumentList '/s', '/f', (Join-Path $d 'x') -Wait -PassThru; "
                "Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue; "
                "if (@(0, 3010, 1641) -notcontains $p.ExitCode) { throw \"installation HP refusée (code $($p.ExitCode))\" }")
    raise ValueError("source inconnue")
