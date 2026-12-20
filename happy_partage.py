"""
MÊMES DONNÉES SUR TOUS TES PC (s'appuie sur le groupe de PC : happy_groupe)
============================================================================
Quand deux PC sont reliés (Réglages › Téléphone › Plusieurs PC), ils échangent aussi :

    souvenirs        ce que HAPPY sait de toi (souvenirs.json), et ceux de chaque profil
    profils          la liste des profils (pas le profil actif : chaque PC garde le sien)
    tâches, agenda, notes rapides, liste de courses

Ajouté, modifié ou effacé sur un PC -> fait aussi sur l'autre à leur prochain échange (toutes les minutes
quand les deux sont allumés, et dès que l'un se rallume). Rien ne passe par un serveur extérieur : les PC se
parlent directement par Tailscale, en HTTPS, chaque échange signé avec le secret du groupe (happy_groupe).

Comment la fusion évite les pertes :
    * chaque élément a une identité stable (son « id » texte, sinon un « uid » ajouté une fois) ;
    * ce module retient, pour chaque élément, quand il a changé pour la dernière fois sur CE PC
      (~/.happy/partage.json) ; un élément disparu devient une « suppression » datée ;
    * à l'échange, pour chaque élément, la version la plus récente gagne ; une suppression ne gagne
      que sur une version plus ancienne qu'elle (un élément modifié après coup sur l'autre PC revient) ;
    * les numéros (« id » entiers de l'agenda et des souvenirs) restent propres à chaque PC : en cas de
      doublon, l'élément reçu prend le numéro libre suivant.

Restent propres à chaque PC : réglages et clés (config.json), conversation en cours, visages, voix,
routines (elles ouvrent des programmes de CE PC), index des fichiers, journal.
Désactivable : "groupe_partage_donnees": false.
"""
import contextlib
import hashlib
import json
import os
import re
import sys
import threading
import time
import uuid

_core = None
_verrou = threading.RLock()
ETAT = "partage.json"
FICHIERS = ("souvenirs.json", "taches.json", "agenda.json", "notes.json", "courses.json", "profils.json")
_RE_PROFIL = re.compile(r"^profils/([a-z0-9_-]{1,40})/souvenirs\.json$")
DUREE_SUPPRESSIONS_S = 180 * 86400
TAILLE_ELEMENT_MAX = 20_000            # octets JSON par élément reçu
ELEMENTS_MAX = 5000                    # par fichier


# ------------------------------------------------------------------ outils
def _racine() -> str:
    return _core.DOSSIER_DONNEES


def _autorise(rel: str) -> bool:
    return rel in FICHIERS or bool(_RE_PROFIL.match(rel))


def _chemin(rel: str) -> str:
    return os.path.join(_racine(), *rel.split("/"))


def _verrou_module(rel: str):
    """Le verrou du module qui écrit ce fichier, pour ne pas croiser son écriture."""
    nom = ("happy_memoire" if rel.endswith("souvenirs.json") else "happy_profils" if rel == "profils.json"
           else "happy_quotidien" if rel == "courses.json" else "happy_outils")
    v = getattr(sys.modules.get(nom), "_verrou", None)
    return v if v is not None else contextlib.nullcontext()


def _lire_json(chemin: str, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def _liste(rel: str, brut):
    """Les éléments partagés du fichier (profils.json : sa « liste »)."""
    if rel == "profils.json":
        brut = brut.get("liste") if isinstance(brut, dict) else []
    return [x for x in (brut if isinstance(brut, list) else []) if isinstance(x, dict)]


def _ecrire(rel: str, brut, elements: list):
    if rel == "profils.json":
        brut = brut if isinstance(brut, dict) else {}
        brut["liste"] = elements
        for p in elements:                               # dossier du profil reçu
            if isinstance(p.get("id"), str) and re.match(r"^[a-z0-9_-]{1,40}$", p["id"]):
                os.makedirs(_chemin(f"profils/{p['id']}"), exist_ok=True)
    else:
        brut = elements
    chemin = _chemin(rel)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    _core._ecrire_json_atomique(chemin, brut)


def cle(element: dict) -> str:
    """Identité stable d'un élément : son id texte, sinon son uid."""
    i = element.get("id")
    if isinstance(i, str) and len(i) >= 6:
        return "id:" + i
    u = element.get("uid")
    return "uid:" + u if isinstance(u, str) and u else ""


def empreinte(element: dict) -> str:
    """Empreinte du contenu. Un « id » entier est un numéro local : il n'en fait pas partie."""
    d = {k: v for k, v in element.items() if not (k == "id" and isinstance(v, int))}
    return hashlib.sha1(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _etat() -> dict:
    d = _lire_json(os.path.join(_racine(), ETAT), {})
    return d if isinstance(d, dict) else {}


def _sauver_etat(d: dict):
    _core._ecrire_json_atomique(os.path.join(_racine(), ETAT), d)


def actif() -> bool:
    return bool(_core.CONFIG.get("groupe_partage_donnees", True))


def fichiers() -> list:
    """Fichiers partagés de CE PC : les fichiers fixes + les souvenirs de chaque profil."""
    profils = _liste("profils.json", _lire_json(_chemin("profils.json"), {}))
    ids = [p["id"] for p in profils if isinstance(p.get("id"), str) and re.match(r"^[a-z0-9_-]{1,40}$", p["id"])]
    return list(FICHIERS) + [f"profils/{i}/souvenirs.json" for i in ids]


# ------------------------------------------------------------------ relevé des changements locaux
def _relever(rel: str, meta: dict):
    """Compare le fichier à ce qu'on en savait : nouveautés et modifications datées de maintenant,
    disparitions notées comme suppressions. Donne un uid aux éléments qui n'ont pas d'identité.
    Renvoie (brut, éléments). À appeler sous les verrous."""
    brut = _lire_json(_chemin(rel), {} if rel == "profils.json" else [])
    elements = _liste(rel, brut)
    premier = rel not in meta                             # 1er relevé : l'existant est « ancien » (t = 1)
    m = meta.setdefault(rel, {"vus": {}, "suppr": {}})
    # Un changement date de la dernière écriture du fichier (pas du relevé, qui peut venir bien plus tard)
    try:
        maintenant = min(time.time(), os.path.getmtime(_chemin(rel)))
    except OSError:
        maintenant = time.time()
    ajoute_uid = False
    pris = {cle(e) for e in elements}
    for e in elements:
        if not cle(e):
            # uid tiré du contenu : le même élément déjà présent sur les deux PC reste un seul élément
            u = hashlib.sha1(json.dumps(e, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
            while "uid:" + u in pris:                     # deux éléments identiques dans le même fichier
                u = uuid.uuid4().hex[:12]
            e["uid"] = u
            pris.add("uid:" + u)
            ajoute_uid = True
    presents = {}
    for e in elements:
        k = cle(e)
        h = empreinte(e)
        presents[k] = True
        vu = m["vus"].get(k)
        if vu is None:
            m["vus"][k] = [1.0 if premier else maintenant, h]
            m["suppr"].pop(k, None)
        elif vu[1] != h:
            m["vus"][k] = [maintenant, h]
    for k in [k for k in m["vus"] if k not in presents]:
        del m["vus"][k]
        m["suppr"][k] = maintenant
    limite = time.time() - DUREE_SUPPRESSIONS_S
    m["suppr"] = {k: t for k, t in m["suppr"].items() if t >= limite}
    if ajoute_uid:
        _ecrire(rel, brut, elements)
    return brut, elements


# ------------------------------------------------------------------ échange (happy_groupe)
def exporter() -> dict:
    if not actif():
        return {}
    sortie = {}
    with _verrou:
        meta = _etat()
        for rel in fichiers():
            with _verrou_module(rel):
                _brut, elements = _relever(rel, meta)
            m = meta[rel]
            sortie[rel] = {"elements": [[cle(e), m["vus"][cle(e)][0], e] for e in elements],
                           "suppr": dict(m["suppr"])}
        _sauver_etat(meta)
    return {"fichiers": sortie}


def _numero_libre(element: dict, elements: list):
    """Agenda, souvenirs : « id » entier propre à chaque PC. S'il est déjà pris ici, on prend le suivant."""
    i = element.get("id")
    if not isinstance(i, int):
        return
    autres = [x.get("id") for x in elements if x is not element and isinstance(x.get("id"), int)]
    if i in autres:
        element["id"] = max(autres + [0]) + 1


def _fusionner_fichier(rel: str, recu: dict, meta: dict) -> int:
    """Applique ce que l'autre PC a envoyé pour un fichier. Renvoie le nombre de changements faits ici."""
    brut, elements = _relever(rel, meta)
    m = meta[rel]
    index = {cle(e): n for n, e in enumerate(elements)}
    changements = 0
    for entree in (recu.get("elements") or [])[:ELEMENTS_MAX]:
        try:
            k, t, e = str(entree[0]), float(entree[1]), entree[2]
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if not isinstance(e, dict) or cle(e) != k or len(json.dumps(e, ensure_ascii=False)) > TAILLE_ELEMENT_MAX:
            continue
        if m["suppr"].get(k, 0) >= t:                     # effacé ici après cette version
            continue
        vu = m["vus"].get(k)
        if vu is not None and vu[0] >= t:                 # notre version est aussi récente
            continue
        e = dict(e)
        if k in index:
            ancien = elements[index[k]]
            if isinstance(ancien.get("id"), int):
                e["id"] = ancien["id"]                    # on garde le numéro local
            elements[index[k]] = e
        else:
            elements.append(e)
            index[k] = len(elements) - 1
            _numero_libre(e, elements)
        m["vus"][k] = [t, empreinte(e)]
        m["suppr"].pop(k, None)
        changements += 1
    suppr = recu.get("suppr") if isinstance(recu.get("suppr"), dict) else {}
    a_retirer = set()
    for k, t in list(suppr.items())[:ELEMENTS_MAX * 2]:
        try:
            t = float(t)
        except (TypeError, ValueError):
            continue
        vu = m["vus"].get(k)
        if vu is not None and vu[0] > t:                  # modifié ici après sa suppression là-bas : on garde
            continue
        if k in index:
            a_retirer.add(k)
            m["vus"].pop(k, None)
        m["suppr"][k] = max(t, m["suppr"].get(k, 0))
    if a_retirer:
        elements = [e for e in elements if cle(e) not in a_retirer]
        changements += len(a_retirer)
    if changements:
        _ecrire(rel, brut, elements)
    return changements


def fusionner(donnees: dict):
    if not actif() or not isinstance(donnees, dict):
        return 0
    recus = donnees.get("fichiers") if isinstance(donnees.get("fichiers"), dict) else {}
    total, agenda = 0, False
    with _verrou:
        meta = _etat()
        # profils.json d'abord : les souvenirs d'un profil reçu ont alors leur dossier
        for rel in sorted(recus, key=lambda r: r != "profils.json"):
            if not _autorise(rel) or not isinstance(recus[rel], dict):
                continue
            try:
                with _verrou_module(rel):
                    n = _fusionner_fichier(rel, recus[rel], meta)
            except Exception:
                _core.logger.exception("Partage entre PC : fusion de %s impossible.", rel)
                continue
            total += n
            agenda = agenda or (rel == "agenda.json" and n > 0)
        _sauver_etat(meta)
    if agenda:                                            # un rappel reçu doit sonner ici aussi
        demarrer = getattr(sys.modules.get("happy_outils"), "_demarrer_thread_rappels", None)
        if demarrer:
            try:
                demarrer()
            except Exception:
                pass
    if total:
        _core.logger.info("Partage entre PC : %d changement(s) reçu(s).", total)
    return total


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("groupe_partage_donnees", True)
    partages = getattr(core, "PARTAGES_GROUPE", None)
    if partages is not None:
        partages["donnees"] = (exporter, fusionner)
