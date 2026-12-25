"""
H.A.P.P.Y. -- MÉMOIRE PAR LE SENS (embeddings locaux)
=======================================================
Jusqu'ici, HAPPY retrouvait un souvenir ou un document par ses MOTS : « qu'est-ce
que je bois le matin ? » ne retrouvait pas « Il préfère le thé ». Maintenant chaque
souvenir, document personnel et conversation archivée est aussi représenté par
un vecteur de sens (embedding) calculé sur TON PC par Ollama : la recherche
compare les idées, pas seulement les mots. Les sources conservent leurs données
séparées, mais partagent le même modèle, la même base de vecteurs et le même
cache de question.

    * recherche HYBRIDE : mots-clés (comme avant) + sens, fusionnés par rangs (RRF) ;
      un résultat bon dans les deux classements passe devant ;
    * modèle conseillé : embeddinggemma (~620 Mo, multilingue, très bon en français),
      calculé par défaut sur le PROCESSEUR pour ne pas déloger de la carte graphique
      le modèle de discussion (quelques dizaines de millisecondes par question) ;
    * sans Ollama ou sans ce modèle : tout marche comme avant (mots-clés seuls).

Rien ne sort du PC. Base : ~/.happy/semantique.db (SQLite, vecteurs en float16).

Idée reprise d'OpenJarvis (Stanford, Apache 2.0) : connectors/hybrid_search.py
(fusion BM25 + vecteurs par Reciprocal Rank Fusion), connectors/chunker.py
(découpage en passages avec chevauchement). Réécrit pour HAPPY.
"""
import hashlib
import os
import sqlite3
import threading
import time

_core = None
_verrou = threading.RLock()
_np = None

MODELES_CONNUS = ("embeddinggemma", "qwen3-embedding:0.6b", "bge-m3", "paraphrase-multilingual",
                  "nomic-embed-text", "mxbai-embed-large", "all-minilm")
MODELE_CONSEILLE = "embeddinggemma"
RRF_K = 60                        # constante classique de la fusion par rangs
TAILLE_PASSAGE = 900              # caractères par passage de document
CHEVAUCHEMENT = 150
PASSAGES_PAR_DOC = 24
PASSAGES_MAX = 30000              # tous documents confondus (≈ 45 Mo de vecteurs)
LOT = 16                          # textes envoyés à Ollama par appel
DELAI_QUESTION = 3.0              # au-delà, on renonce au sens pour cette question
SIMILARITE_MIN = 0.35             # en dessous : sans rapport

_etat = {"modele": "", "dimension": 0, "erreur": "", "en_cours": False, "faits": 0, "t_question_ms": 0}
_cache = {}                       # source -> (version, clés, matrice normalisée)
_version = {"souvenirs": 0, "fichiers": 0, "connaissances": 0, "conversations": 0}
_question = {"texte": "", "vecteur": None}


def numpy():
    global _np
    if _np is None:
        import numpy as np
        _np = np
    return _np


# ============================================================
# OLLAMA
# ============================================================
def _loc():
    return getattr(_core, "_local", None)


def modele() -> str:
    """Modèle d'embeddings choisi (réglage), sinon le premier connu déjà téléchargé."""
    loc = _loc()
    if loc is None:
        return ""
    voulu = str(_core.CONFIG.get("modele_embeddings", "auto") or "auto").strip()
    try:
        e = loc.etat()
    except Exception:
        return ""
    if not e.get("ok"):
        return ""
    installes = list(e.get("modeles") or [])

    def present(nom):
        for m in installes:
            if m in (nom, nom + ":latest") or (":" not in nom and m.split(":")[0] == nom):
                return m
        return ""
    if voulu != "auto":
        return present(voulu)
    for nom in MODELES_CONNUS:
        trouve = present(nom)
        if trouve:
            return trouve
    return ""


def actif() -> bool:
    return bool(_core.CONFIG.get("memoire_semantique", True)) and bool(modele())


def vecteurs(textes: list, delai: float = 60.0):
    """Matrice (n, d) float32 normalisée, ou lève une exception."""
    loc, nom = _loc(), modele()
    if not nom:
        raise RuntimeError("aucun modèle d'embeddings dans Ollama")
    options = {} if _core.CONFIG.get("embeddings_gpu", False) else {"num_gpu": 0}
    r = loc._http.post(loc.url() + "/api/embed", json={"model": nom, "input": textes, "truncate": True,
                                                       "options": options, "keep_alive": "30m"}, timeout=delai)
    r.raise_for_status()
    np = numpy()
    m = np.asarray(r.json().get("embeddings") or [], dtype=np.float32)
    if m.ndim != 2 or len(m) != len(textes):
        raise RuntimeError("réponse d'embeddings inattendue")
    m /= np.linalg.norm(m, axis=1, keepdims=True) + 1e-9
    _etat.update(modele=nom, dimension=int(m.shape[1]), erreur="")
    return m


def vecteur_question(texte: str):
    """Vecteur d'une question (mis en cache : contexte souvenirs + documents la réutilisent)."""
    texte = (texte or "").strip()[:1000]
    if not texte:
        return None
    if _question["texte"] == texte and _question["vecteur"] is not None:
        return _question["vecteur"]
    debut = time.time()
    try:
        # « task: search result | query: » : préfixe conseillé pour embeddinggemma (ignoré par les autres)
        prefixe = "task: search result | query: " if "embeddinggemma" in modele() else ""
        v = vecteurs([prefixe + texte], DELAI_QUESTION)[0]
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
        return None
    _etat["t_question_ms"] = int((time.time() - debut) * 1000)
    _question.update(texte=texte, vecteur=v)
    return v


# ============================================================
# BASE DE VECTEURS
# ============================================================
def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "semantique.db")


def _connexion():
    c = sqlite3.connect(_chemin(), timeout=10)
    c.execute("CREATE TABLE IF NOT EXISTS v (source TEXT, cle TEXT, morceau INTEGER, empreinte TEXT, modele TEXT, "
              "texte TEXT, vecteur BLOB, PRIMARY KEY (source, cle, morceau))")
    return c


def _empreinte(texte: str) -> str:
    return hashlib.sha1(texte.encode("utf-8", "ignore")).hexdigest()[:16]


def _document(texte: str) -> str:
    return ("title: none | text: " + texte) if "embeddinggemma" in modele() else texte


def _matrice(source: str):
    """(clés [(cle, morceau, texte)], matrice float32) pour une source, en cache mémoire."""
    nom = modele()
    cache = _cache.get(source)
    if cache and cache[0] == (_version[source], nom):
        return cache[1], cache[2]
    np = numpy()
    with _verrou:
        c = _connexion()
        try:
            lignes = c.execute("SELECT cle, morceau, texte, vecteur FROM v WHERE source = ? AND modele = ? ORDER BY cle, morceau",
                               (source, nom)).fetchall()
        finally:
            c.close()
    cles = [(l[0], l[1], l[2]) for l in lignes]
    matrice = np.stack([np.frombuffer(l[3], dtype=np.float16) for l in lignes]).astype(np.float32) if lignes else None
    _cache[source] = ((_version[source], nom), cles, matrice)
    return cles, matrice


def _enregistrer(source: str, elements: list):
    """elements : [(cle, morceau, texte)] -> calcule les vecteurs manquants (par lots)."""
    nom = modele()
    if not elements or not nom:
        return 0
    with _verrou:
        c = _connexion()
        try:
            connus = {(k, m): e for k, m, e in c.execute(
                "SELECT cle, morceau, empreinte FROM v WHERE source = ? AND modele = ?", (source, nom))}
        finally:
            c.close()
    a_faire = [(k, m, t) for k, m, t in elements if connus.get((k, m)) != _empreinte(t)]
    faits = 0
    for i in range(0, len(a_faire), LOT):
        lot = a_faire[i:i + LOT]
        m = vecteurs([_document(t) for _, _, t in lot])
        with _verrou:
            c = _connexion()
            try:
                c.executemany("INSERT OR REPLACE INTO v VALUES (?, ?, ?, ?, ?, ?, ?)",
                              [(source, k, n, _empreinte(t), nom, t[:TAILLE_PASSAGE], m[j].astype("float16").tobytes())
                               for j, (k, n, t) in enumerate(lot)])
                c.commit()
            finally:
                c.close()
        faits += len(lot)
        _version[source] += 1
    return faits


def _supprimer_absents(source: str, cles_valides: set):
    with _verrou:
        c = _connexion()
        try:
            absentes = [k for (k,) in c.execute("SELECT DISTINCT cle FROM v WHERE source = ?", (source,))
                        if k not in cles_valides]
            for k in absentes:
                c.execute("DELETE FROM v WHERE source = ? AND cle = ?", (source, k))
            c.commit()
        finally:
            c.close()
    if absentes:
        _version[source] += 1


def chercher(source: str, question: str, n: int = 20) -> list:
    """[(cle, morceau, texte, similarité)] les plus proches par le sens."""
    v = vecteur_question(question)
    if v is None:
        return []
    cles, matrice = _matrice(source)
    if matrice is None or matrice.shape[1] != v.shape[0]:
        return []
    np = numpy()
    sims = matrice @ v
    ordre = np.argsort(-np.round(sims, 5), kind="stable")[:n]      # à égalité, le même ordre sur tous les processeurs
    return [(cles[i][0], cles[i][1], cles[i][2], float(sims[i])) for i in ordre if sims[i] >= SIMILARITE_MIN]


def fusion_rrf(*classements, k: int = RRF_K) -> dict:
    """Reciprocal Rank Fusion : {cle: score} à partir de listes de clés classées."""
    scores = {}
    for classement in classements:
        for rang, cle in enumerate(classement):
            scores[cle] = scores.get(cle, 0.0) + 1.0 / (k + rang + 1)
    return scores


# ============================================================
# SOUVENIRS (happy_memoire)
# ============================================================
_maj_souvenirs = threading.Event()


def _mettre_a_jour_souvenirs(textes: set):
    try:
        _enregistrer("souvenirs", [(_empreinte(t), 0, t) for t in textes])
        _supprimer_absents("souvenirs", {_empreinte(t) for t in textes})
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
    finally:
        _maj_souvenirs.clear()


def classer_souvenirs(question: str, souvenirs: list) -> dict:
    """Pour happy_memoire.contexte : {texte du souvenir: similarité} (vide si indisponible)."""
    if not actif() or not souvenirs or not (question or "").strip():
        return {}
    try:
        textes = {s["texte"] for s in souvenirs if s.get("texte")}
        # vecteurs des souvenirs nouveaux : en arrière-plan (la question en cours n'attend pas)
        if not _maj_souvenirs.is_set():
            _maj_souvenirs.set()
            threading.Thread(target=_mettre_a_jour_souvenirs, args=(textes,), daemon=True).start()
        return {texte: sim for _, _, texte, sim in chercher("souvenirs", question, 40) if texte in textes}
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
        return {}


# ============================================================
# DOCUMENTS (happy_fichiers)
# ============================================================
def _passages(texte: str) -> list:
    """Découpe en passages de ~900 caractères qui se chevauchent, coupés sur une fin de phrase si possible."""
    texte = " ".join((texte or "").split())
    sortie, debut = [], 0
    while debut < len(texte) and len(sortie) < PASSAGES_PAR_DOC:
        fin = min(len(texte), debut + TAILLE_PASSAGE)
        if fin < len(texte):
            point = max(texte.rfind(". ", debut + TAILLE_PASSAGE // 2, fin), texte.rfind("\n", debut, fin))
            fin = point + 1 if point > debut else fin
        morceau = texte[debut:fin].strip()
        if len(morceau) > 40:
            sortie.append(morceau)
        if fin >= len(texte):
            break
        debut = max(fin - CHEVAUCHEMENT, debut + 1)
    return sortie


def vectoriser_documents(arret: threading.Event = None) -> int:
    """Calcule les vecteurs des passages des documents indexés (en arrière-plan, au calme)."""
    fi = getattr(_core, "_fichiers", None)
    if fi is None or not actif() or not os.path.exists(fi._chemin_base()):
        return 0
    with _verrou:
        if _etat["en_cours"]:
            return 0
        _etat["en_cours"] = True
    total = 0
    try:
        c = fi._connexion()
        try:
            docs = c.execute("SELECT d.chemin, d.nom, d.texte FROM docs d JOIN fichiers f ON f.chemin = d.chemin "
                             "ORDER BY f.mtime DESC").fetchall()
        finally:
            c.close()
        valides, places = set(), PASSAGES_MAX
        for chemin, nom, texte in docs:
            if arret is not None and arret.is_set():
                break
            if not (texte or "").strip() or places <= 0:
                continue
            passages = _passages(texte)[:places]
            places -= len(passages)
            valides.add(chemin)
            nom_court = os.path.basename(chemin)
            total += _enregistrer("fichiers", [(chemin, i, f"{nom_court} : {p}") for i, p in enumerate(passages)])
            _etat["faits"] = total
            while fi._charge_elevee() and not (arret is not None and arret.is_set()):
                time.sleep(5)
        if arret is None or not arret.is_set():
            _supprimer_absents("fichiers", valides)
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
        _core.logger.warning("Vecteurs des documents : %s", str(e)[:300])
    finally:
        _etat["en_cours"] = False
    return total


def chercher_documents(question: str, n: int = 30) -> list:
    """Pour happy_fichiers.rechercher : [(chemin, extrait, similarité)], un par document."""
    if not actif():
        return []
    vus, sortie = set(), []
    for chemin, _, texte, sim in chercher("fichiers", question, n * 3):
        if chemin in vus:
            continue
        vus.add(chemin)
        extrait = texte.split(" : ", 1)[-1]
        sortie.append((chemin, extrait[:200], sim))
        if len(sortie) >= n:
            break
    return sortie


_maj_connaissances = threading.Event()
MAX_PASSAGES_CONNAISSANCES = 10000


def _identifiant_connaissance(p):
    brut = "\0".join((str(p.get("fichier", "")), str(p.get("page", "")), str(p.get("texte", ""))))
    return _empreinte(brut)


def _mettre_a_jour_connaissances(passages):
    try:
        elements = []
        for p in passages[:MAX_PASSAGES_CONNAISSANCES]:
            texte = f"{os.path.basename(str(p.get('fichier', '')))} : {p.get('page', '')} {p.get('texte', '')}".strip()
            ident = _identifiant_connaissance(p)
            if texte.strip() and ident:
                elements.append((ident, 0, texte))
        _enregistrer("connaissances", elements)
        _supprimer_absents("connaissances", {cle for cle, _morceau, _texte in elements})
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
    finally:
        _maj_connaissances.clear()


def classer_connaissances(question: str, passages: list) -> dict:
    """Retourne les scores sémantiques des passages du dossier « À retenir »."""
    if not actif() or not passages or not question.strip():
        return {}
    try:
        synchroniser_connaissances(passages)
        ids = {_identifiant_connaissance(p) for p in passages}
        return {cle: sim for cle, _morceau, _texte, sim in chercher("connaissances", question, 80)
                if cle in ids}
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
        return {}


def synchroniser_connaissances(passages):
    """Planifie l'indexation des passages modifiés et la suppression des passages retirés."""
    if not actif() or _maj_connaissances.is_set():
        return False
    _maj_connaissances.set()
    try:
        threading.Thread(target=_mettre_a_jour_connaissances, args=(list(passages),),
                         daemon=True, name="jarvis-vecteurs-connaissances").start()
        return True
    except Exception:
        _maj_connaissances.clear()
        raise


def vectoriser_toutes_sources(arret: threading.Event = None) -> int:
    """Maintient les vecteurs de toutes les sources de mémoire et de documents."""
    total = vectoriser_documents(arret)
    connaissances = getattr(_core, "_connaissances", None)
    if connaissances is not None and actif() and not (arret is not None and arret.is_set()):
        if not _maj_connaissances.is_set():
            _maj_connaissances.set()
            _mettre_a_jour_connaissances(list(connaissances._index.get("passages", [])))
    archives = getattr(_core, "_archives", None)
    if archives is not None and archives.actif() and actif() and not (arret is not None and arret.is_set()):
        if not _maj_conversations.is_set():
            _maj_conversations.set()
            try:
                _mettre_a_jour_conversations(_lire_echanges(archives))
            except Exception as e:
                _etat["erreur"] = str(e)[:160]
                _maj_conversations.clear()
    return total


def _lire_echanges(archives):
    with archives._verrou:
        c = archives._connexion()
        return c.execute("SELECT id, t, jour, source, question, reponse FROM echanges "
                         "ORDER BY id DESC LIMIT 5000").fetchall()


_maj_conversations = threading.Event()
MAX_PASSAGES_CONVERSATIONS = 20000


def _mettre_a_jour_conversations(echanges):
    try:
        elements = []
        valides = set()
        for ident, _t, jour, source, question, reponse in echanges:
            cle = str(ident)
            valides.add(cle)
            texte = f"Utilisateur : {question}\nHAPPY : {reponse}".strip()
            for i, passage in enumerate(_passages(texte)):
                elements.append((cle, i, f"{jour} ({source}) : {passage}"))
                if len(elements) >= MAX_PASSAGES_CONVERSATIONS:
                    break
            if len(elements) >= MAX_PASSAGES_CONVERSATIONS:
                break
        _enregistrer("conversations", elements)
        _supprimer_absents("conversations", valides)
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
    finally:
        _maj_conversations.clear()


def classer_conversations(question: str, limite: int = 8) -> dict:
    """Retourne les scores des échanges archivés proches par le sens."""
    archives = getattr(_core, "_archives", None)
    if not actif() or archives is None or not archives.actif() or not question.strip():
        return {}
    try:
        if not _maj_conversations.is_set():
            _maj_conversations.set()
            def actualiser():
                try:
                    _mettre_a_jour_conversations(_lire_echanges(archives))
                except Exception as e:
                    _etat["erreur"] = str(e)[:160]
                    _maj_conversations.clear()
            try:
                threading.Thread(target=actualiser, daemon=True, name="jarvis-vecteurs-conversations").start()
            except Exception:
                _maj_conversations.clear()
                raise
        scores = {}
        for ident, _morceau, _texte, sim in chercher("conversations", question, max(20, limite * 5)):
            scores[ident] = max(scores.get(ident, 0.0), sim)
        return scores
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
        return {}


def supprimer_conversations(ids):
    """Efface sans délai les vecteurs liés aux échanges supprimés ou purgés."""
    ids = {str(i) for i in ids}
    if not ids or not os.path.exists(_chemin()):
        return
    with _verrou:
        c = _connexion()
        try:
            c.executemany("DELETE FROM v WHERE source = 'conversations' AND cle = ?",
                          [(ident,) for ident in ids])
            c.commit()
        finally:
            c.close()
    _version["conversations"] += 1
    _cache.pop("conversations", None)


# ============================================================
# RÉGLAGES ET BRANCHEMENT
# ============================================================
def etat() -> dict:
    nom = modele()
    compte = {}
    if os.path.exists(_chemin()):
        try:
            c = _connexion()
            compte = dict(c.execute("SELECT source, COUNT(*) FROM v WHERE modele = ? GROUP BY source", (nom,)))
            c.close()
        except sqlite3.Error:
            pass
    return {"actif": bool(_core.CONFIG.get("memoire_semantique", True)), "modele": nom,
            "conseille": MODELE_CONSEILLE, "pret": bool(nom), "souvenirs": compte.get("souvenirs", 0),
            "passages": compte.get("fichiers", 0), "connaissances": compte.get("connaissances", 0),
            "conversations": compte.get("conversations", 0),
            "en_cours": _etat["en_cours"], "erreur": _etat["erreur"],
            "t_question_ms": _etat["t_question_ms"], "gpu": bool(_core.CONFIG.get("embeddings_gpu", False))}


def regler(cle: str, valeur) -> dict:
    if cle == "actif":
        _core.CONFIG["memoire_semantique"] = bool(valeur)
    elif cle == "gpu":
        _core.CONFIG["embeddings_gpu"] = bool(valeur)
    elif cle == "modele":
        _core.CONFIG["modele_embeddings"] = str(valeur or "auto").strip() or "auto"
        _cache.clear()
    elif cle == "vectoriser":
        threading.Thread(target=vectoriser_toutes_sources, daemon=True, name="jarvis-vecteurs").start()
        time.sleep(0.2)
    _core.sauvegarder_config()
    return etat()


def _boucle():
    time.sleep(150)                               # après le démarrage et la 1re passe de l'index
    while True:
        try:
            if actif():
                vectoriser_toutes_sources(getattr(getattr(_core, "_fichiers", None), "_arret", None))
        except Exception:
            _core.logger.exception("Vecteurs des documents en échec.")
        time.sleep(1800)


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("memoire_semantique", True)
    core.CONFIG.setdefault("modele_embeddings", "auto")
    core.CONFIG.setdefault("embeddings_gpu", False)
    me = getattr(core, "_memoire", None)
    if me is not None and hasattr(me, "CLASSEMENT_SEMANTIQUE"):
        me.CLASSEMENT_SEMANTIQUE = classer_souvenirs
    fi = getattr(core, "_fichiers", None)
    if fi is not None and hasattr(fi, "RECHERCHE_SEMANTIQUE"):
        fi.RECHERCHE_SEMANTIQUE = chercher_documents
    kb = getattr(core, "_connaissances", None)
    if kb is not None and hasattr(kb, "RECHERCHE_SEMANTIQUE"):
        kb.RECHERCHE_SEMANTIQUE = classer_connaissances
    if kb is not None and hasattr(kb, "SYNCHRONISER_SEMANTIQUE"):
        kb.SYNCHRONISER_SEMANTIQUE = synchroniser_connaissances
    archives = getattr(core, "_archives", None)
    if archives is not None and hasattr(archives, "RECHERCHE_SEMANTIQUE"):
        archives.RECHERCHE_SEMANTIQUE = classer_conversations
    if archives is not None and hasattr(archives, "SUPPRIMER_SEMANTIQUE"):
        archives.SUPPRIMER_SEMANTIQUE = supprimer_conversations
    if not os.environ.get("JARVIS_SANS_VECTEURS"):
        threading.Thread(target=_boucle, daemon=True, name="jarvis-vecteurs-boucle").start()
