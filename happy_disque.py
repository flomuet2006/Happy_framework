"""
H.A.P.P.Y. -- LIRE ET ÉCRIRE UN FICHIER DE DONNÉES SANS JAMAIS PERDRE CE QU'IL CONTIENT
====================================================================================
Avant la 10.4, un fichier que Windows refusait d'ouvrir (antivirus, synchronisation) passait pour vide : au prochain
ajout, HAPPY l'écrasait. Trois cas sont maintenant distincts, et un seul endroit les traite :

    * ABSENT    : première utilisation. `lire_json` rend la valeur par défaut ;
    * ILLISIBLE : le fichier existe, mais le système refuse. HAPPY réessaie une demi-seconde. Pour afficher, il rend la
                  valeur par défaut ; pour écrire, il lève `Illisible`. Tant qu'il n'a pas été relu, `ecrire_json` refuse
                  de le remplacer ;
    * ABÎMÉ     : le contenu n'a pas de sens (coupure pendant une écriture). Le fichier est renommé
                  « nom.json.abime-date », jamais effacé.

Utilisation :
    d = happy_disque.lire_json(chemin, {}, dict)                       # pour afficher
    d = happy_disque.lire_json(chemin, [], list, pour_ecrire=True)     # avant une modification : peut lever Illisible
    happy_disque.ecrire_json(chemin, d)                                # en une fois, jamais à moitié

`effacer(chemin)` remplace le « os.remove » dont on ignorait l'échec : le journal dit quand un fichier est resté.

Un module qui garde ses données en mémoire lit avec `en_memoire=True`, et appelle `reprendre` avant d'enregistrer : si la
lecture du démarrage avait échoué, le fichier est relu et réuni avec ce qui a été fait depuis.

Le texte de `Illisible` est fait pour être montré. `brancher` donne la façon de prévenir ; ce qui est arrivé avant que
l'interface soit prête attend dans `EN_ATTENTE`.
"""
import copy
import json
import logging
import os
import threading
import time

logger = logging.getLogger("jarvis")
ESSAIS, PAUSE_S = 5, 0.1                 # un antivirus tient un fichier quelques dixièmes de seconde
_AUTRE_FIL_S = 5.0                       # une lecture réussie dans un autre fil ne lève pas un refus aussi récent
_verrou = threading.RLock()
_refus = {}                              # chemin -> {fil ou "memoire": instant} des lectures refusées, pas encore refaites
_dits = {}                               # message -> instant : le même avis n'est pas répété en boucle
avertir = None                           # f(texte) : montre l'avis à l'utilisateur
EN_ATTENTE = []                          # avis nés avant que l'affichage soit prêt

# Les fichiers qui sont à toi : un souci sur l'un d'eux t'est dit. Pour les autres (caches, mesures), le journal suffit.
NOMS = {"souvenirs.json": "tes souvenirs", "taches.json": "tes tâches", "notes.json": "tes notes", "agenda.json": "ton agenda",
        "courses.json": "ta liste de courses", "profils.json": "tes profils", "routines.json": "tes routines",
        "memoire.json": "ta conversation", "config.json": "tes réglages", "automatisations.json": "tes automatisations",
        "projets.json": "tes projets", "contacts_whatsapp.json": "tes contacts WhatsApp", "veilles.json": "tes veilles",
        "chats_telephone.json": "les discussions du téléphone", "appareils.json": "tes téléphones reliés",
        "missions.json": "tes missions", "taches_fond.json": "tes tâches de fond", "equipe.json": "les projets de l'équipe",
        "revision.json": "tes révisions", "applis.json": "tes applis", "groupe.json": "ton groupe de PC",
        "permissions.json": "tes permissions", "portfolio.json": "ton portfolio", "competences.json": "tes compétences",
        "collection.json": "ta collection 3D", "mcp.json": "tes serveurs MCP"}


class Illisible(OSError):
    """Le fichier existe mais n'a pas pu être lu : rien n'a été écrit. Son texte se montre tel quel."""


def effacer(chemin: str) -> bool:
    """Efface un fichier. Déjà absent : rien à dire. Si le système refuse, le fichier est encore là : c'est écrit dans le journal."""
    try:
        os.remove(chemin)
    except FileNotFoundError:
        pass
    except OSError as e:
        logger.warning("Fichier pas effacé : %s (%s)", os.path.basename(chemin), type(e).__name__)
        return False
    return True


def _mien(chemin: str) -> bool:
    return os.path.basename(chemin) in NOMS


def nom_humain(chemin: str) -> str:
    base = os.path.basename(chemin)
    return NOMS.get(base) or base


def _prevenir(texte: str, repit_s: float = 60.0):
    with _verrou:
        if time.time() - _dits.get(texte, 0) < repit_s:
            return
        _dits[texte] = time.time()
    logger.warning("%s", texte)
    if avertir is None:
        EN_ATTENTE.append(texte)
        return
    try:
        avertir(texte)
    except Exception:
        logger.exception("Avis non affiché.")


def _illisible(chemin: str, cause=None) -> Illisible:
    texte = (f"Je n'arrive pas à ouvrir {nom_humain(chemin)} : un autre programme utilise le fichier. "
             "Je n'ai rien enregistré, pour ne rien effacer. Réessaie dans un instant.")
    logger.warning("Fichier illisible, écriture refusée : %s (%s)", os.path.basename(chemin), cause or "lecture refusée")
    if _mien(chemin):
        _prevenir(texte)
    return Illisible(texte)


def _cle(chemin: str) -> str:
    return os.path.normcase(os.path.abspath(chemin))


def a_relire(chemin: str) -> bool:
    """Vrai si la dernière lecture a été refusée : ce qu'on a en mémoire ne vient pas du fichier."""
    with _verrou:
        return bool(_refus.get(_cle(chemin)))


def verifier(chemin: str):
    """Lève `Illisible` si ce fichier n'a pas pu être lu : à appeler avant de toucher à autre chose (le coffre, par exemple)."""
    if a_relire(chemin):
        raise _illisible(chemin)


def brancher(f):
    """L'affichage est prêt : `f(texte)` montre les avis, à commencer par ceux du démarrage."""
    global avertir
    avertir = f
    while EN_ATTENTE:
        f(EN_ATTENTE.pop(0))


def reprendre(chemin: str, table: dict, charger):
    """Avant d'enregistrer une `table` {numéro: élément} gardée en mémoire : si le fichier n'avait pas pu être lu au
    démarrage, `charger()` la remplit de nouveau et ce qui a été ajouté depuis prend des numéros libres."""
    if not a_relire(chemin):
        return
    ajouts = dict(table)
    table.clear()
    charger()
    if a_relire(chemin):                               # toujours refusé : l'écriture qui suit le sera aussi
        table.clear()
        table.update(ajouts)
        return
    for numero, element in ajouts.items():
        if numero in table:
            numero = element["id"] = max(table) + 1
        table[numero] = element


def _noter_lecture(chemin: str, reussie: bool, en_memoire: bool = False):
    cle, fil = _cle(chemin), threading.get_ident()
    with _verrou:
        if not reussie:
            marques = _refus.setdefault(cle, {})
            marques[fil] = time.time()
            if en_memoire:
                marques["memoire"] = time.time()       # seule une relecture par le même module peut l'enlever
        elif cle in _refus:
            limite = time.time() - _AUTRE_FIL_S
            reste = {f: t for f, t in _refus[cle].items()
                     if (not en_memoire if f == "memoire" else f != fil and t > limite)}
            if reste:
                _refus[cle] = reste
            else:
                del _refus[cle]


def mettre_de_cote(chemin: str) -> str:
    """Renomme un fichier abîmé, sans jamais remplacer un fichier déjà mis de côté. Renvoie son nouveau chemin."""
    base = f"{chemin}.abime-{time.strftime('%Y%m%d-%H%M%S')}"
    cible, n = base, 1
    while os.path.exists(cible):
        n += 1
        cible = f"{base}-{n}"
    _remplacer(chemin, cible)
    return cible


def mis_de_cote(chemin: str) -> bool:
    """Vrai si ce fichier a déjà été abîmé : ce qu'il contenait de plus n'est peut-être pas perdu."""
    dossier, base = os.path.split(os.path.abspath(chemin))
    try:
        return any(n.startswith(base + ".abime-") for n in os.listdir(dossier))
    except OSError:
        return False


def _remplacer(source: str, cible: str):
    for essai in range(ESSAIS):
        try:
            os.replace(source, cible)
            return
        except PermissionError:                        # Windows : l'ancien fichier est tenu un instant
            if essai == ESSAIS - 1:
                raise
            time.sleep(PAUSE_S)


def lire_json(chemin: str, defaut=None, type_=None, pour_ecrire: bool = False, en_memoire: bool = False):
    """Le contenu du fichier, ou une copie de `defaut`. `type_` : ce qu'on attend (dict, list). Voir l'en-tête."""
    cause, abime = None, False
    with _verrou:                                      # refusé à l'instant : on ne fait pas attendre une seconde fois
        vient_d_etre_refuse = time.time() - max(_refus.get(_cle(chemin), {}).values(), default=0) < 2
    for essai in range(2 if vient_d_etre_refuse else ESSAIS):
        if essai:
            time.sleep(PAUSE_S)
        try:
            with open(chemin, "r", encoding="utf-8") as f:
                donnees = json.load(f)
            if type_ is not None and not isinstance(donnees, type_):
                raise ValueError("contenu inattendu")
            _noter_lecture(chemin, True, en_memoire)
            return donnees
        except FileNotFoundError:
            _noter_lecture(chemin, True, en_memoire)
            return copy.deepcopy(defaut)
        except ValueError as e:                        # JSON coupé, octets illisibles : réessayer une fois suffit
            cause, abime = e, True
            if essai:
                break
        except OSError as e:
            cause, abime = e, False
    if abime:
        try:
            garde = mettre_de_cote(chemin)
            _noter_lecture(chemin, True, en_memoire)
            if _mien(chemin):
                _prevenir(f"Le fichier qui garde {nom_humain(chemin)} était abîmé. Je l'ai mis de côté sans l'effacer : {os.path.basename(garde)}")
            else:
                logger.warning("Fichier abîmé mis de côté : %s", os.path.basename(garde))
            return copy.deepcopy(defaut)
        except OSError as e:                           # impossible de le mettre à l'abri : on n'y touche pas
            cause = e
    _noter_lecture(chemin, False, en_memoire)
    if pour_ecrire:
        raise _illisible(chemin, cause)
    logger.warning("Lecture de %s refusée : %s", os.path.basename(chemin), cause)
    return copy.deepcopy(defaut)


def ecrire_json(chemin: str, donnees, prive: bool = False, indent=2):
    """Écrit dans un fichier temporaire puis le renomme : une coupure ne laisse jamais un fichier tronqué.
    Lève `Illisible` si la dernière lecture de ce fichier a été refusée. `prive` : lisible par toi seul."""
    verifier(chemin)
    # Nom temporaire propre à ce fil : deux enregistrements simultanés ne se marchent pas dessus.
    temporaire = f"{chemin}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
        with os.fdopen(os.open(temporaire, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if prive else 0o666), "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False, indent=indent)
            f.flush()
            os.fsync(f.fileno())
        _remplacer(temporaire, chemin)
    finally:
        if os.path.exists(temporaire):
            try:
                os.remove(temporaire)
            except OSError:
                pass
