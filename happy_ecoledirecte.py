"""
H.A.P.P.Y. -- EMPLOI DU TEMPS ECOLEDIRECTE
===========================================
Pour les lycées sur EcoleDirecte, qui ne donnent pas de lien iCal aux élèves : HAPPY se connecte avec TON compte,
lit tes cours des cinq prochaines semaines et les passe à happy_emploi (frise, préavis avant chaque cours,
« pour info, ton cours de … a été déplacé / annulé »), puis tes devoirs et tes notes pour happy_devoirs.

* Identifiant et mot de passe : tapés dans HAPPY, envoyés seulement à api.ecoledirecte.com.
  Le mot de passe et la preuve de la question de sécurité sont chiffrés par Windows (DPAPI) dans
  ecoledirecte.json : seul ton compte Windows, sur CE PC, peut les relire. Sans DPAPI : gardés en mémoire.
* Question de sécurité (« nouvel appareil ») : posée une fois dans HAPPY, c'est toi qui réponds ; HAPPY ne
  devine jamais la réponse. La preuve renvoyée par EcoleDirecte est réutilisée ensuite.
* C'est l'API du site EcoleDirecte (non documentée officiellement) : si EcoleDirecte la change, HAPPY dit
  ce qui a échoué au lieu d'inventer un emploi du temps. Lecture seulement, toutes les 30 minutes au plus.
"""
import base64
import datetime
import json
import os
import threading
import time

API = "https://api.ecoledirecte.com/v3"
VERSION = "4.96.3"
NAVIGATEUR = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Safari/537.36")
FICHIER = "ecoledirecte.json"
DUREE_SESSION_S = 20 * 60

_core = None
_verrou = threading.RLock()
_etat = {"session": None, "token": "", "deuxfa": "", "t": 0.0, "compte": None, "attente": None, "message": ""}
_secret = {"mdp": None, "fa": None}


class ErreurED(Exception):
    pass


# ================================================================== secrets (DPAPI, comme la box)
def _dpapi(donnees: bytes, chiffrer: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    tampon = ctypes.create_string_buffer(donnees, len(donnees))
    entree = BLOB(len(donnees), ctypes.cast(tampon, ctypes.POINTER(ctypes.c_char)))
    sortie = BLOB()
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    fonction = crypt32.CryptProtectData if chiffrer else crypt32.CryptUnprotectData
    if not fonction(ctypes.byref(entree), None, None, None, None, 0x01, ctypes.byref(sortie)):
        raise OSError("DPAPI a refusé l'opération.")
    try:
        return ctypes.string_at(sortie.pbData, sortie.cbData)
    finally:
        kernel32.LocalFree(sortie.pbData)


def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, FICHIER)


def _charger_secret():
    if _secret["mdp"] is not None:
        return
    _secret.update(mdp="", fa=None)
    try:
        with open(_chemin(), encoding="utf-8") as f:
            brut = json.load(f)
        d = json.loads(_dpapi(base64.b64decode(brut["dpapi"]), False).decode("utf-8"))
        _secret.update(mdp=str(d.get("mdp") or ""), fa=d.get("fa"))
    except Exception:
        pass


def _garder_secret(mdp: str, fa):
    _secret.update(mdp=mdp, fa=fa)
    if os.name != "nt":
        return
    try:
        texte = json.dumps({"mdp": mdp, "fa": fa}).encode("utf-8")
        contenu = {"dpapi": base64.b64encode(_dpapi(texte, True)).decode("ascii")}
        with open(_chemin() + ".tmp", "w", encoding="utf-8") as f:
            json.dump(contenu, f)
        os.replace(_chemin() + ".tmp", _chemin())
    except Exception:
        _core.logger.warning("Chiffrement DPAPI indisponible : connexion EcoleDirecte gardée en mémoire seulement.")


def identifiant() -> str:
    return str(_core.CONFIG.get("ed_identifiant", "") or "")


def relie() -> bool:
    _charger_secret()
    return bool(identifiant() and _secret["mdp"])


# ================================================================== échanges avec EcoleDirecte
def _session():
    import requests
    s = requests.Session()
    s.headers.update({"User-Agent": NAVIGATEUR, "Accept": "application/json, text/plain, */*"})
    return s


def _poster(s, chemin: str, data: dict, params=None, entetes=None) -> dict:
    h = {"Content-Type": "application/x-www-form-urlencoded"}
    if _etat["token"]:
        h["X-Token"] = _etat["token"]
    if _etat["deuxfa"]:
        h["2FA-Token"] = _etat["deuxfa"]
    h.update(entetes or {})
    r = s.post(f"{API}/{chemin}", params={**(params or {}), "v": VERSION}, data={"data": json.dumps(data)},
               headers=h, timeout=20)
    if r.headers.get("X-Token"):
        _etat["token"] = r.headers["X-Token"]
    if r.headers.get("2FA-Token"):
        _etat["deuxfa"] = r.headers["2FA-Token"]
    try:
        j = r.json()
    except ValueError:
        raise ErreurED(f"réponse illisible d'EcoleDirecte (HTTP {r.status_code})")
    if not isinstance(j, dict):
        raise ErreurED("réponse inattendue d'EcoleDirecte")
    if j.get("token"):
        _etat["token"] = j["token"]
    return j


def _login(s, ident: str, mdp: str, fa=None) -> dict:
    _etat.update(token="", deuxfa="")
    s.get(f"{API}/login.awp", params={"gtk": 1, "v": VERSION}, timeout=20)      # cookie GTK, demandé depuis 2025
    gtk = s.cookies.get("GTK") or ""
    corps = {"identifiant": ident, "motdepasse": mdp, "isReLogin": False, "uuid": ""}
    if fa:
        corps["fa"] = [fa]
    return _poster(s, "login.awp", corps, entetes={"X-Gtk": gtk} if gtk else None)


def _compte(j: dict):
    """Le compte élève (typeCompte E) ; pour un compte parent, le premier enfant."""
    comptes = ((j.get("data") or {}).get("accounts") or [])
    for c in comptes:
        if c.get("typeCompte") == "E" and c.get("id"):
            return {"id": int(c["id"]), "nom": str(c.get("prenom") or ""), "etab": str(c.get("nomEtablissement") or "")}
    for c in comptes:
        for e in ((c.get("profile") or {}).get("eleves") or []):
            if e.get("id"):
                return {"id": int(e["id"]), "nom": str(e.get("prenom") or ""), "etab": str(e.get("nomEtablissement") or c.get("nomEtablissement") or "")}
    return None


def _code_message(j: dict) -> str:
    code = j.get("code")
    if code == 505:
        return "EcoleDirecte refuse l'identifiant ou le mot de passe."
    if code in (516, 535):
        return "EcoleDirecte indique que le compte ou l'établissement n'est pas disponible pour l'instant."
    if code == 517:
        return "EcoleDirecte a changé de version : HAPPY doit être mis à jour pour s'y connecter."
    return f"EcoleDirecte a répondu « {str(j.get('message') or code)[:120]} »."


def _b64(t) -> str:
    try:
        return base64.b64decode(str(t)).decode("utf-8", "replace")
    except Exception:
        return str(t)


def connecter(ident: str, mdp: str) -> dict:
    """1re connexion. Renvoie {"etat": "ok" | "question" | "erreur", "message", "question"?, "propositions"?}."""
    ident, mdp = str(ident or "").strip(), str(mdp or "")
    if not ident or not mdp or len(ident) > 120 or len(mdp) > 200:
        return {"etat": "erreur", "message": "Identifiant ou mot de passe manquant."}
    with _verrou:
        try:
            s = _session()
            j = _login(s, ident, mdp)
            if j.get("code") == 200:
                return _reussi(s, j, ident, mdp, None)
            if j.get("code") == 250:
                if (j.get("data") or {}).get("totp"):
                    return {"etat": "erreur", "message": "Ton compte demande un code d'application (double authentification) : HAPPY ne sait pas encore le gérer."}
                q = _poster(s, "connexion/doubleauth.awp", {}, {"verbe": "get"})
                d = q.get("data") or {}
                if q.get("code") != 200 or not d.get("propositions"):
                    return {"etat": "erreur", "message": "EcoleDirecte demande une vérification, mais sa question n'a pas pu être lue. " + _code_message(q)}
                _etat["attente"] = {"s": s, "ident": ident, "mdp": mdp, "choix": list(d["propositions"]), "t": time.time()}
                return {"etat": "question", "question": _b64(d.get("question", "")),
                        "propositions": [_b64(p) for p in d["propositions"]],
                        "message": "EcoleDirecte vérifie que c'est bien toi (nouvel appareil). Choisis la bonne réponse."}
            return {"etat": "erreur", "message": _code_message(j) + " Rien n'a été enregistré."}
        except ErreurED as e:
            return {"etat": "erreur", "message": f"Connexion à EcoleDirecte impossible : {e}."}
        except Exception as e:
            return {"etat": "erreur", "message": f"EcoleDirecte injoignable ({type(e).__name__})."}


def repondre_question(index) -> dict:
    a = _etat["attente"]
    if not a or time.time() - a["t"] > 10 * 60:
        _etat["attente"] = None
        return {"etat": "erreur", "message": "La question a expiré : reconnecte-toi."}
    try:
        choix = a["choix"][int(index)]
    except (ValueError, TypeError, IndexError):
        return {"etat": "erreur", "message": "Choisis une des réponses proposées."}
    with _verrou:
        try:
            j = _poster(a["s"], "connexion/doubleauth.awp", {"choix": choix}, {"verbe": "post"})
            d = j.get("data") or {}
            if j.get("code") != 200 or not d.get("cn"):
                _etat["attente"] = None
                return {"etat": "erreur", "message": "EcoleDirecte n'a pas accepté cette réponse. Attention : plusieurs erreurs peuvent bloquer le compte un moment."}
            fa = {"cn": d["cn"], "cv": d["cv"]}
            j = _login(a["s"], a["ident"], a["mdp"], fa)
            _etat["attente"] = None
            if j.get("code") == 200:
                return _reussi(a["s"], j, a["ident"], a["mdp"], fa)
            return {"etat": "erreur", "message": _code_message(j)}
        except ErreurED as e:
            return {"etat": "erreur", "message": f"Connexion à EcoleDirecte impossible : {e}."}
        except Exception as e:
            return {"etat": "erreur", "message": f"EcoleDirecte injoignable ({type(e).__name__})."}


def _reussi(s, j, ident, mdp, fa) -> dict:
    compte = _compte(j)
    if not compte:
        return {"etat": "erreur", "message": "Connecté, mais aucun compte élève trouvé sur ce compte EcoleDirecte."}
    _etat.update(session=s, t=time.time(), compte=compte, message="")
    _core.CONFIG["ed_identifiant"] = ident
    _core.CONFIG["ed_compte"] = compte
    _core.sauvegarder_config()
    _garder_secret(mdp, fa)
    nom = f" ({compte['nom']}{', ' + compte['etab'] if compte['etab'] else ''})" if compte["nom"] else ""
    return {"etat": "ok", "message": f"EcoleDirecte relié{nom}."}


def _assurer_session():
    if _etat["session"] is not None and _etat["token"] and time.time() - _etat["t"] < DUREE_SESSION_S:
        return _etat["session"]
    _charger_secret()
    if not relie():
        raise ErreurED("EcoleDirecte n'est pas relié")
    s = _session()
    j = _login(s, identifiant(), _secret["mdp"], _secret["fa"])
    if j.get("code") == 250:
        _etat["session"] = None
        raise ErreurED("EcoleDirecte redemande la question de sécurité : reconnecte-toi depuis le briefing ou Réglages › Agenda")
    if j.get("code") != 200:
        _etat["session"] = None
        raise ErreurED(_code_message(j))
    _etat.update(session=s, t=time.time(), compte=_compte(j) or _core.CONFIG.get("ed_compte"))
    return s


def _demander(chemin: str, corps: dict, verbe: str = "get") -> dict:
    """Requête lue avec le compte élève ({id} remplacé) ; jeton expiré : une seule reconnexion."""
    s = _assurer_session()
    compte = _etat["compte"] or _core.CONFIG.get("ed_compte") or {}
    if not compte.get("id"):
        raise ErreurED("compte élève inconnu")
    chemin = chemin.format(id=int(compte["id"]))
    j = _poster(s, chemin, corps, {"verbe": verbe})
    if j.get("code") in (520, 521, 525):
        _etat["session"] = None
        s = _assurer_session()
        j = _poster(s, chemin, corps, {"verbe": verbe})
    if j.get("code") != 200:
        raise ErreurED(_code_message(j))
    return j


def cours(debut: datetime.date, fin: datetime.date) -> list:
    """Cours au format de happy_emploi : {"uid", "debut", "fin", "titre", "lieu", "annule", "journee", "modifie", "prof"}."""
    with _verrou:
        corps = {"dateDebut": debut.isoformat(), "dateFin": fin.isoformat(), "avecTrous": False}
        j = _demander("E/{id}/emploidutemps.awp", corps)
        sortie = []
        for c in j.get("data") or []:
            try:
                d = datetime.datetime.strptime(str(c["start_date"])[:16], "%Y-%m-%d %H:%M")
                f = datetime.datetime.strptime(str(c["end_date"])[:16], "%Y-%m-%d %H:%M")
            except (KeyError, ValueError):
                continue
            titre = str(c.get("text") or c.get("matiere") or "").strip() or "(sans titre)"
            sortie.append({"uid": f"ed-{c.get('id')}-{d:%Y%m%d}", "debut": d.isoformat(timespec="minutes"),
                           "fin": f.isoformat(timespec="minutes"), "titre": titre[:160],
                           "lieu": str(c.get("salle") or "").strip()[:80], "annule": bool(c.get("isAnnule")),
                           "journee": False, "modifie": bool(c.get("isModifie")), "prof": str(c.get("prof") or "")[:80]})
        _etat["message"] = ""
        return sortie


# ================================================================== devoirs et notes (lecture seule)
_ACCENTS = {"mathematiques": "mathématiques", "francais": "français", "generale": "générale", "general": "général",
            "economie": "économie", "economique": "économique", "geographie": "géographie", "education": "éducation",
            "sciences": "sciences", "numerique": "numérique", "theorie": "théorie", "methodes": "méthodes"}
_PETITS = {"et", "de", "du", "des", "la", "le", "les", "en", "a", "au", "aux", "d'", "l'"}


def _joli(matiere) -> str:
    """« ANGLAIS LV1 » -> « Anglais LV1 », « MATHEMATIQUES » -> « Mathématiques » ; les sigles (SLAM, CEJM, EPS) restent.
    Un nom déjà écrit en minuscules par l'école reste tel quel."""
    m = " ".join(str(matiere or "").split())
    if not m.isupper():
        return m
    mots = []
    for i, w in enumerate(m.lower().split(" ")):
        if w in _PETITS and i:
            mots.append(w)
        elif len(w.strip(".")) <= 4 and not w in _ACCENTS:
            mots.append(w.upper())
        else:
            w = _ACCENTS.get(w, w)
            mots.append(w if i else w[:1].upper() + w[1:])
    return " ".join(mots)


def texte_html(html: str) -> str:
    """Contenu d'un devoir (HTML en base64 chez EcoleDirecte) -> texte simple sur une ligne."""
    import html as _html
    import re
    t = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</div>", " ", str(html or ""))
    t = _html.unescape(re.sub(r"<[^>]+>", "", t))
    return " ".join(t.split())


def devoirs(jours_detail: int = 21, maintenant=None) -> list:
    """Travail à faire à partir d'aujourd'hui (onglet « à faire » d'EcoleDirecte), avec le détail des
    jours proches : [{"id", "date", "matiere", "donne_le", "fait", "interro", "en_ligne", "contenu", "prof", "docs"}]."""
    with _verrou:
        j = _demander("Eleves/{id}/cahierdetexte.awp", {})
        data = j.get("data") or {}
        sortie = []
        for date, liste in (data.items() if isinstance(data, dict) else []):
            try:
                datetime.date.fromisoformat(str(date)[:10])
            except ValueError:
                continue
            for d in liste or []:
                if not isinstance(d, dict) or not d.get("idDevoir"):
                    continue
                sortie.append({"id": int(d["idDevoir"]), "date": str(date)[:10], "matiere": _joli(d.get("matiere"))[:80],
                               "donne_le": str(d.get("donneLe") or "")[:10], "fait": bool(d.get("effectue")),
                               "interro": bool(d.get("interrogation")), "en_ligne": bool(d.get("rendreEnLigne")),
                               "contenu": "", "prof": "", "docs": 0})
        aujourd = (maintenant or datetime.datetime.now()).date()
        proches = sorted({d["date"] for d in sortie
                          if (datetime.date.fromisoformat(d["date"]) - aujourd).days <= jours_detail})[:10]
        par_id = {d["id"]: d for d in sortie}
        for date in proches:                     # détail (énoncé) : une requête par jour, 10 au plus
            try:
                jd = _demander(f"Eleves/{{id}}/cahierdetexte/{date}.awp", {})
            except ErreurED:
                continue
            for m in ((jd.get("data") or {}).get("matieres") or []):
                af = m.get("aFaire") or {}
                d = par_id.get(int(af.get("idDevoir") or m.get("id") or 0))
                if d is None:
                    continue
                d["contenu"] = texte_html(_b64(af.get("contenu") or ""))[:400]
                d["prof"] = str(m.get("nomProf") or "").strip()[:80]
                d["docs"] = len(af.get("documents") or [])
        _etat["message"] = ""
        return sorted(sortie, key=lambda d: (d["date"], d["matiere"]))


def _nombre(v):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def notes() -> dict:
    """Notes et moyennes telles que l'école les publie : {"notes": [...], "periodes": [...]}.
    Une note non chiffrée (Abs, Disp, NE…) garde son texte ; rien n'est recalculé ici."""
    with _verrou:
        j = _demander("eleves/{id}/notes.awp", {"anneeScolaire": ""})
        data = j.get("data") or {}
        liste = []
        for n in data.get("notes") or []:
            if not isinstance(n, dict) or n.get("id") is None:
                continue
            liste.append({"id": int(n["id"]), "devoir": " ".join(str(n.get("devoir") or "").split())[:120],
                          "matiere": _joli(n.get("libelleMatiere") or n.get("codeMatiere"))[:80],
                          "code": str(n.get("codeMatiere") or ""), "periode": str(n.get("codePeriode") or ""),
                          "valeur": str(n.get("valeur") or "").strip(), "sur": str(n.get("noteSur") or "20").strip(),
                          "coef": str(n.get("coef") or "1").strip(), "date": str(n.get("date") or "")[:10],
                          "saisie": str(n.get("dateSaisie") or n.get("date") or "")[:10],
                          "non_significatif": bool(n.get("nonSignificatif")), "type": str(n.get("typeDevoir") or ""),
                          "classe": str(n.get("moyenneClasse") or "").strip(), "min": str(n.get("minClasse") or "").strip(),
                          "max": str(n.get("maxClasse") or "").strip(), "commentaire": str(n.get("commentaire") or "")[:200]})
        periodes = []
        for p in data.get("periodes") or []:
            if not isinstance(p, dict):
                continue
            ens = p.get("ensembleMatieres") or {}
            periodes.append({"code": str(p.get("codePeriode") or p.get("idPeriode") or ""), "nom": str(p.get("periode") or ""),
                             "debut": str(p.get("dateDebut") or "")[:10], "fin": str(p.get("dateFin") or "")[:10],
                             "annuel": bool(p.get("annuel")), "cloture": bool(p.get("cloture")),
                             "moyenne": str(ens.get("moyenneGenerale") or "").strip(), "classe": str(ens.get("moyenneClasse") or "").strip(),
                             "matieres": [{"matiere": _joli(m.get("discipline"))[:80], "code": str(m.get("codeMatiere") or ""),
                                           "moyenne": str(m.get("moyenne") or "").strip(), "classe": str(m.get("moyenneClasse") or "").strip()}
                                          for m in (ens.get("disciplines") or []) if isinstance(m, dict) and not m.get("groupeMatiere")]})
        _etat["message"] = ""
        return {"notes": liste, "periodes": periodes}


def oublier() -> dict:
    _etat.update(session=None, token="", deuxfa="", compte=None, attente=None, message="")
    _secret.update(mdp="", fa=None)
    for cle in ("ed_identifiant", "ed_compte"):
        _core.CONFIG.pop(cle, None)
    _core.sauvegarder_config()
    try:
        os.remove(_chemin())
    except OSError:
        pass
    return {"etat": "ok", "message": "EcoleDirecte oublié : identifiant et mot de passe effacés de ce PC."}


def etat() -> dict:
    compte = _core.CONFIG.get("ed_compte") or {}
    return {"relie": relie(), "identifiant": identifiant(), "nom": compte.get("nom", ""), "etab": compte.get("etab", ""),
            "question": bool(_etat["attente"])}


def enregistrer(core):
    global _core
    _core = core
