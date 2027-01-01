"""
H.A.P.P.Y. -- sauvegarde et restauration de tes données (mémoire, profils, modes, agenda, réglages…).

  - Une sauvegarde = un .zip dans ~/.happy/sauvegardes/ ; automatique une fois par semaine (on garde les 8 dernières
    automatiques), ou à la demande (Réglages › Système › Sauvegarde).
  - Restaurer : remet les fichiers du .zip ; une sauvegarde « avant-restauration » est faite juste avant, pour pouvoir
    revenir en arrière. HAPPY doit ensuite être relancé.
  - Pour restaurer sur un autre PC : copie le .zip dans le dossier de sauvegardes (bouton « Ouvrir le dossier »).

10.1 -- AUCUNE CLÉ LISIBLE DANS UNE SAUVEGARDE :
  - config.json et mcp.json y sont copiés sans leurs clés ; le coffre, les fichiers de connexion et les empreintes de
    visage et de voix partent dans UN bloc que seul ton compte Windows sait ouvrir (« connexions.scelle ») ;
  - ailleurs (autre PC, autre compte), tout le reste se restaure et les connexions déjà en place sont gardées : il
    suffit de reconnecter ce qui manque ;
  - là où le système ne chiffre pas (macOS, Linux), ces fichiers-là ne sont pas copiés du tout ;
  - restaurer ne fait jamais perdre une clé d'aujourd'hui ;
  - les sauvegardes d'avant gardent leurs clés en clair tant que tu ne cliques pas sur « Nettoyer » (`nettoyer`).
Tes souvenirs, ton agenda et tes discussions y restent lisibles : ne partage pas une sauvegarde.
10.5 -- LES CONVERSATIONS, TOUJOURS, ET ENTIÈRES :
  - conversations.db est copiée quelle que soit sa taille (au-delà de 25 Mo, elle était oubliée sans un mot) ;
  - les bases SQLite sont copiées et remises par SQLite lui-même (`_copier_base`), même pendant que HAPPY écrit : une simple
    copie du fichier peut être incohérente, et Windows refuse de remplacer une base ouverte ;
  - tout autre fichier trop gros est nommé dans le message.
Exclus (inutiles, volumineux ou liés à ce PC) : voix Piper, mises à jour téléchargées, fichiers audio temporaires,
journal, sites connectés dans le navigateur de HAPPY.
"""
import base64
import datetime
import json
import os
import re
import shutil
import sqlite3
import threading
import time
import zipfile

import happy_coffre
import happy_disque
import happy_secrets

_core = None
_verrou = threading.Lock()
GARDER_AUTO = 8
INTERVALLE_AUTO = 7 * 86400
TAILLE_MAX_FICHIER = 25 * 1024 * 1024
_DOSSIERS_EXCLUS = {"sauvegardes", "voix", "maj", "pj_tmp", "__pycache__", "cache", "navigateur_profil", "connexions_profil"}
_EXT_EXCLUES = (".wav", ".mp3", ".onnx", ".log", ".tmp", ".exe", ".lock", ".db-wal", ".db-shm", ".db-journal")
_SANS_LIMITE = {"conversations.db"}                     # ce qui ne se refait pas : copié quelle que soit sa taille
_REFAITS = {"index_fichiers.db", "semantique.db"}       # HAPPY les recalcule : trop gros, ils sont laissés sans rien dire
_DOSSIERS_REFAITS = ("whisper", "parakeet", "modeles")  # modèles téléchargés : ils se retéléchargent
_RE_NOM = re.compile(r"^jarvis-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{4}(?:-[a-z]+)*\.zip$")

SCELLE = "connexions.scelle"                            # le bloc illisible hors de ton compte Windows
_FICHIERS_EXCLUS = {"instance.json", SCELLE, "config.derniere.json"}     # instance.json : jeton de la fenêtre ouverte, vaut une session
_MIS_DE_COTE = ".abime-"                                # fichier abîmé gardé par happy_disque : on ne sait pas ce qu'il contient
# Ces fichiers donnent accès à un service ou décrivent une personne : jamais lisibles dans un .zip.
_SENSIBLES = {"coffre.json", "coffre.dat", "google.json", "ecoledirecte.json", "bbox.json", "spotify.json", "groupe.json",
              "serveur_mcp.json", "push_vapid.pem", "visages.json", "voix_profils.json"}
# Ceux-ci sont utiles sans leurs clés : le .zip en garde une copie vidée de ses secrets.
_VIDEURS = {"config.json": happy_secrets.vider, "mcp.json": happy_secrets.vider_mcp}
_vus = {}                                               # {nom: (taille, date, contient une clé lisible)}


def _donnees() -> str:
    return _core.DOSSIER_DONNEES


def dossier() -> str:
    d = os.path.join(_donnees(), "sauvegardes")
    os.makedirs(d, exist_ok=True)
    return d


def _exclu(rel: str) -> bool:
    """Vrai pour un fichier qui n'a rien à faire dans une sauvegarde (chemin relatif, avec des « / »)."""
    dossiers, nom = rel.lower().split("/")[:-1], rel.lower().split("/")[-1]
    return any(d in _DOSSIERS_EXCLUS for d in dossiers) or nom in _FICHIERS_EXCLUS \
        or nom.endswith(_EXT_EXCLUES) or _MIS_DE_COTE in nom


def _trop_gros(rel: str, taille: int) -> bool:
    return taille > TAILLE_MAX_FICHIER and rel.lower() not in _SANS_LIMITE


def _copier_base(source: str, cible: str):
    """Copie une base SQLite, entière et cohérente, même si HAPPY l'a ouverte. Lève sqlite3.Error si `source` est abîmée."""
    de = sqlite3.connect(source, timeout=15)
    try:
        vers = sqlite3.connect(cible, timeout=15)
        try:
            de.backup(vers)
        finally:
            vers.close()
    finally:
        de.close()


def _fichiers(oublies: list = None):
    """(chemin, chemin relatif) de ce qui se sauvegarde. `oublies` reçoit les fichiers trop gros que rien ne peut refaire."""
    racine = _donnees()
    for chemin, sous, noms in os.walk(racine):
        sous[:] = [d for d in sous if d.lower() not in _DOSSIERS_EXCLUS]
        for nom in noms:
            complet = os.path.join(chemin, nom)
            rel = os.path.relpath(complet, racine).replace("\\", "/")
            if _exclu(rel):
                continue
            try:
                if _trop_gros(rel, os.path.getsize(complet)):
                    if oublies is not None and rel.lower() not in _REFAITS and not rel.lower().startswith(_DOSSIERS_REFAITS):
                        oublies.append(rel)
                    continue
            except OSError:
                continue
            yield complet, rel


# ------------------------------------------------------------------ ce qui est lisible, ce qui ne l'est pas
def _trier(rel: str, contenu: bytes) -> tuple:
    """(partie lisible ou None, partie à sceller ou None) d'un fichier."""
    nom = rel.lower().split("/")[-1]
    if nom in _SENSIBLES:
        return None, contenu
    if nom in _VIDEURS:
        try:
            propre, secrets = _VIDEURS[nom](contenu)
        except ValueError:                              # abîmé : on ne sait pas ce qu'il contient
            return None, contenu
        return propre, contenu if secrets else None
    return contenu, None


def _sceller(z: zipfile.ZipFile, secrets: dict) -> bool:
    """Ajoute au zip le bloc des fichiers sensibles. Faux si ce système ne chiffre pas : ils ne sont alors pas copiés."""
    if not secrets:
        return False
    bloc = json.dumps({"v": 1, "fichiers": {rel: base64.b64encode(c).decode("ascii") for rel, c in secrets.items()}})
    try:
        z.writestr(SCELLE, happy_coffre.sceller(bloc.encode("utf-8")))
        return True
    except OSError:
        return False


def _desceller(z: zipfile.ZipFile):
    """{chemin: contenu} du bloc scellé ; None s'il vient d'un autre PC ou d'un autre compte ; {} s'il n'y en a pas."""
    if SCELLE not in z.namelist():
        return {}
    try:
        fichiers = json.loads(happy_coffre.desceller(z.read(SCELLE)).decode("utf-8"))["fichiers"]
        return {str(rel): base64.b64decode(c) for rel, c in fichiers.items()}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return None


def _ajouter_base(z: zipfile.ZipFile, complet: str, rel: str, copie: str):
    """Une base dans le .zip. Illisible par SQLite, elle part telle quelle : c'est mieux que rien."""
    try:
        _copier_base(complet, copie)
        z.write(copie, rel)
    except sqlite3.Error as e:
        _core.logger.warning("Base copiée telle quelle dans la sauvegarde : %s (%s)", rel, type(e).__name__)
        z.write(complet, rel)
    finally:
        if os.path.exists(copie):
            os.remove(copie)


def creer(etiquette: str = "") -> dict:
    """Crée une sauvegarde. étiquette : "", "auto" ou "avant-restauration"."""
    with _verrou:
        base = "jarvis-" + datetime.datetime.now().strftime("%Y-%m-%d_%H%M") + (f"-{etiquette}" if etiquette else "")
        chemin = os.path.join(dossier(), base + ".zip")
        while os.path.exists(chemin):                      # deux sauvegardes dans la même minute
            base += "-b"
            chemin = os.path.join(dossier(), base + ".zip")
        n, secrets, oublies = 0, {}, []
        tmp = chemin + ".tmp"
        try:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for complet, rel in _fichiers(oublies):
                    try:
                        if rel.lower().split("/")[-1] in (*_SENSIBLES, *_VIDEURS):
                            with open(complet, "rb") as f:
                                lisible, secret = _trier(rel, f.read())
                            if lisible is not None:
                                z.writestr(rel, lisible)
                            if secret is not None:
                                secrets[rel] = secret
                        elif rel.lower().endswith(".db"):
                            _ajouter_base(z, complet, rel, tmp + ".base")
                        else:
                            z.write(complet, rel)
                        n += 1
                    except OSError as e:
                        _core.logger.warning("Fichier absent de la sauvegarde : %s (%s)", rel, type(e).__name__)
                        continue
                scelle = _sceller(z, secrets)
            os.replace(tmp, chemin)
        except Exception as e:
            try:
                os.remove(tmp)
            except OSError:
                pass
            return {"ok": False, "message": f"Sauvegarde impossible : {e}"}
    if etiquette == "auto":
        _purger_auto()
    if scelle:
        cles = " Tes clés y sont chiffrées pour ton compte Windows."
    elif secrets:
        n -= sum(1 for rel in secrets if rel.lower().split("/")[-1] in _SENSIBLES)
        cles = " Tes clés n'y sont pas : ce système ne sait pas les chiffrer."
    else:
        cles = ""
    manque = f" Trop gros pour être copiés : {', '.join(oublies[:3])}{'…' if len(oublies) > 3 else ''}." if oublies else ""
    return {"ok": True, "nom": os.path.basename(chemin), "fichiers": n, "oublies": oublies,
            "message": f"Sauvegarde créée ({n} fichiers).{cles}{manque}"}


def lister() -> list:
    res = []
    for nom in sorted(os.listdir(dossier()), reverse=True):
        if not _RE_NOM.match(nom):
            continue
        p = os.path.join(dossier(), nom)
        try:
            res.append({"nom": nom, "taille": os.path.getsize(p), "date": os.path.getmtime(p),
                        "type": "auto" if "-auto" in nom else "avant" if "-avant" in nom else "manuelle"})
        except OSError:
            pass
    return res


def _purger_auto():
    autos = [s for s in lister() if s["type"] == "auto"]
    for s in autos[GARDER_AUTO:]:
        happy_disque.effacer(os.path.join(dossier(), s["nom"]))


def supprimer(nom: str) -> dict:
    if not _RE_NOM.match(nom or ""):
        return {"ok": False, "message": "Nom de sauvegarde invalide."}
    try:
        os.remove(os.path.join(dossier(), nom))
        return {"ok": True, "message": "Sauvegarde supprimée."}
    except OSError:
        return {"ok": False, "message": "Sauvegarde introuvable."}


# ------------------------------------------------------------------ les sauvegardes d'avant
def _cle_lisible(chemin: str) -> bool:
    """Vrai si ce zip laisse lire une clé, une connexion ou une empreinte."""
    with zipfile.ZipFile(chemin) as z:
        for info in z.infolist():
            rel = info.filename
            if info.is_dir() or rel == SCELLE:
                continue
            if _exclu(rel):
                if rel.lower().startswith(("navigateur_profil/", "connexions_profil/")) or rel.lower() == "instance.json":
                    return True                         # sites connectés
                continue
            if rel.lower().split("/")[-1] in (*_SENSIBLES, *_VIDEURS) and _trier(rel, z.read(info))[1] is not None:
                return True
    return False


def a_nettoyer() -> list:
    """Les sauvegardes où une clé se lit encore (celles d'avant la 10.1)."""
    noms = []
    for s in lister():
        signature = (s["taille"], s["date"])
        if _vus.get(s["nom"], (None,))[:2] != signature:
            try:
                lisible = _cle_lisible(os.path.join(dossier(), s["nom"]))
            except (OSError, zipfile.BadZipFile, ValueError):
                lisible = False                         # abîmée : rien à en tirer, « Restaurer » le dira
            _vus[s["nom"]] = (*signature, lisible)
        if _vus[s["nom"]][2]:
            noms.append(s["nom"])
    return noms


def _refaire(chemin: str):
    """Le même zip, sans clé lisible : refait à côté, vérifié, puis mis à la place de l'ancien. Sa date ne change pas."""
    date, tmp, secrets, attendus = os.path.getmtime(chemin), chemin + ".tmp", {}, 0
    try:
        with zipfile.ZipFile(chemin) as z, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as neuf:
            if SCELLE in z.namelist():
                raise ValueError("sauvegarde déjà scellée")
            for info in z.infolist():
                if info.is_dir() or _exclu(info.filename):
                    continue
                lisible, secret = _trier(info.filename, z.read(info))
                if secret is not None:
                    secrets[info.filename] = secret
                if lisible is not None:
                    entree = zipfile.ZipInfo(info.filename, info.date_time)
                    entree.compress_type, entree.external_attr = zipfile.ZIP_DEFLATED, info.external_attr
                    neuf.writestr(entree, lisible)
                    attendus += 1
            scelle = _sceller(neuf, secrets)
            if secrets and not scelle and happy_coffre.chiffre():
                raise OSError("chiffrement refusé par Windows")          # réessayer plus tard plutôt que jeter les clés
            attendus += scelle
        with zipfile.ZipFile(tmp) as neuf:
            if neuf.testzip() is not None or len(neuf.namelist()) != attendus:
                raise OSError("copie incomplète")
        if _cle_lisible(tmp):
            raise OSError("une clé reste lisible")
        os.utime(tmp, (date, date))
        os.replace(tmp, chemin)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def nettoyer() -> dict:
    """Retire les clés lisibles des sauvegardes d'avant (bouton des Réglages, jamais tout seul)."""
    faites, ratees = 0, []
    with _verrou:
        for nom in a_nettoyer():
            try:
                _refaire(os.path.join(dossier(), nom))
                _vus.pop(nom, None)
                faites += 1
            except Exception as e:
                ratees.append(nom)
                _core.logger.warning("Sauvegarde %s non nettoyée : %s", nom, e)
    if ratees:
        return {"ok": False, "message": "Certaines sauvegardes n'ont pas pu être nettoyées (ouvertes ailleurs ?) : "
                                        f"{', '.join(ratees)}. Elles n'ont pas changé : réessaie, ou supprime-les."}
    if not faites:
        return {"ok": True, "message": "Rien à nettoyer : aucune clé ne se lit dans tes sauvegardes."}
    return {"ok": True, "message": ("Une sauvegarde nettoyée" if faites == 1 else f"{faites} sauvegardes nettoyées")
            + " : aucune clé ne s'y lit plus."}


# ------------------------------------------------------------------ restaurer
def _chiffre_ailleurs(contenu: bytes) -> bool:
    """Vrai pour un fichier de connexion chiffré par un autre PC ou un autre compte : inutile ici."""
    try:
        d = json.loads(contenu.decode("utf-8"))
        if isinstance(d, dict) and isinstance(d.get("dpapi"), str):
            happy_coffre.desceller(base64.b64decode(d["dpapi"]))
    except OSError:
        return True
    except ValueError:
        pass
    return False


def _remettre(rel: str, cible: str, contenu: bytes) -> bool:
    """Remet un fichier à sa place ; les clés vont au coffre, qui ne perd rien de ce qu'il contient. Faux si le fichier
    est abîmé ou chiffré ailleurs : celui d'aujourd'hui est gardé."""
    nom = rel.lower().split("/")[-1]
    try:
        if nom == "coffre.json":
            return bool(happy_coffre.reprendre(contenu))
        if nom == "coffre.dat":
            import happy_passerelle
            return bool(happy_passerelle.coffre_reprendre(contenu))
        if nom in _SENSIBLES and _chiffre_ailleurs(contenu):
            return False
        if nom == "config.json":
            contenu, secrets = happy_secrets.vider(contenu)
            happy_secrets.reprendre(secrets)
    except ValueError:
        _core.logger.warning("Restauration : %s est abîmé dans la sauvegarde, celui d'aujourd'hui est gardé.", rel)
        return False
    os.makedirs(os.path.dirname(cible), exist_ok=True)
    with open(cible + ".tmp", "wb") as f:
        f.write(contenu)
    os.replace(cible + ".tmp", cible)
    return True


def _remettre_base(z: zipfile.ZipFile, info: zipfile.ZipInfo, cible: str) -> bool:
    """Remet une base par SQLite : elle peut rester ouverte. Abîmée dans la sauvegarde, celle d'aujourd'hui est gardée."""
    copie = os.path.join(dossier(), "restauration.base.tmp")
    try:
        with z.open(info) as lu, open(copie, "wb") as f:
            shutil.copyfileobj(lu, f, 1 << 20)
        con = sqlite3.connect(copie)
        try:
            saine = con.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        except sqlite3.DatabaseError:
            saine = False
        finally:
            con.close()
        if not saine:
            _core.logger.warning("Restauration : %s est abîmé dans la sauvegarde, celui d'aujourd'hui est gardé.", info.filename)
            return False
        os.makedirs(os.path.dirname(cible), exist_ok=True)
        try:
            _copier_base(copie, cible)
        except sqlite3.OperationalError:                # occupée trop longtemps : rien n'est remplacé
            raise
        except sqlite3.DatabaseError:                   # celle d'aujourd'hui n'est plus une base
            for reste in ("-wal", "-shm", "-journal"):
                if os.path.exists(cible + reste):
                    os.remove(cible + reste)
            os.replace(copie, cible)
        return True
    finally:
        if os.path.exists(copie):
            os.remove(copie)


def restaurer(nom: str) -> dict:
    if not _RE_NOM.match(nom or ""):
        return {"ok": False, "message": "Nom de sauvegarde invalide."}
    chemin = os.path.join(dossier(), nom)
    if not os.path.isfile(chemin):
        return {"ok": False, "message": "Sauvegarde introuvable."}
    racine = os.path.realpath(_donnees())

    def suspect(rel: str) -> bool:
        cible = os.path.realpath(os.path.join(racine, rel))
        return not cible.startswith(racine + os.sep) or rel.startswith(("/", "\\")) or ".." in rel.split("/")

    try:
        with zipfile.ZipFile(chemin) as z:
            membres = {}
            for info in z.infolist():
                if info.is_dir():
                    continue
                if suspect(info.filename):
                    return {"ok": False, "message": "Sauvegarde refusée : chemin suspect dans l'archive."}
                if not _exclu(info.filename) and info.filename.lower() != "session.json" and not _trop_gros(info.filename, info.file_size):
                    membres[info.filename] = info
            scelles = _desceller(z)
            if scelles and any(suspect(rel) for rel in scelles):
                return {"ok": False, "message": "Sauvegarde refusée : chemin suspect dans l'archive."}
            if not membres and not scelles:
                return {"ok": False, "message": "Cette sauvegarde est vide."}
            sec = creer("avant-restauration")
            if not sec.get("ok"):
                return {"ok": False, "message": "Restauration annulée : impossible de faire la sauvegarde de sécurité."}
            contenus = {**membres, **(scelles or {})}          # la version scellée, complète, passe avant la version vidée
            n = 0
            for rel, c in contenus.items():
                cible = os.path.realpath(os.path.join(racine, rel))
                if isinstance(c, zipfile.ZipInfo) and rel.lower().endswith(".db"):
                    n += _remettre_base(z, c, cible)
                else:
                    n += _remettre(rel, cible, z.read(c) if isinstance(c, zipfile.ZipInfo) else c)
    except zipfile.BadZipFile:
        return {"ok": False, "message": "Fichier de sauvegarde corrompu."}
    except Exception as e:
        return {"ok": False, "message": f"Restauration impossible : {e}"}
    connexions = ("" if scelles is not None else " Tes connexions viennent d'un autre PC ou d'un autre compte Windows : elles ne "
                  "se lisent pas ici. Celles de ce PC sont gardées ; reconnecte les services qui manquent.")
    return {"ok": True, "relancer": True, "fichiers": n,
            "message": f"{n} fichiers restaurés. Ferme puis relance HAPPY pour tout recharger "
                       f"(sauvegarde de sécurité : {sec['nom']}).{connexions}"}


def verifier_auto():
    """Appelé au démarrage : une sauvegarde automatique si la dernière date de plus d'une semaine."""
    try:
        if not _core.CONFIG.get("sauvegarde_auto", True):
            return
        autos = [s for s in lister() if s["type"] == "auto"]
        if autos and time.time() - autos[0]["date"] < INTERVALLE_AUTO:
            return
        r = creer("auto")
        _core.logger.info("Sauvegarde automatique : %s", r.get("message"))
    except Exception:
        _core.logger.exception("Sauvegarde automatique en échec")


def ancien_dossier() -> str:
    """Le dossier d'une ancienne version (~/.jarvis) resté à côté du nouveau, s'il garde des clés en clair ; sinon ""."""
    ancien = os.path.join(os.path.dirname(os.path.realpath(_donnees())), ".jarvis")
    if os.path.normcase(os.path.realpath(_donnees())) == os.path.normcase(os.path.realpath(ancien)):
        return ""
    try:
        with open(os.path.join(ancien, "config.json"), "rb") as f:
            return ancien if happy_secrets.vider(f.read())[1] else ""
    except (OSError, ValueError):
        return ""


def etat() -> dict:
    return {"dispo": True, "sauvegardes": lister(), "auto": bool(_core.CONFIG.get("sauvegarde_auto", True)),
            "dossier": dossier(), "a_nettoyer": len(a_nettoyer()), "chiffre": happy_coffre.chiffre(),
            "ancien_dossier": ancien_dossier()}


def enregistrer(core):
    global _core
    _core = core
