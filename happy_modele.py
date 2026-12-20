"""
H.A.P.P.Y. -- L'IA MAISON (créée de zéro sur ton PC)
L'IA de HAPPY, 100 % à toi, entraînée chaque nuit sur ton PC
==========================================================================
Un petit modèle d'IA créé DE ZÉRO : architecture (transformer), vocabulaire et poids sont
les tiens. Aucun modèle d'entreprise n'est utilisé ; les API ne servent que de « professeurs ».

    1. LE CARNET : chaque échange répondu par une API (Groq) est gardé ENTIER dans
       ~/.happy/modele/carnet.jsonl (question, outils appelés, réponse), sans tes données
       sensibles (mails, mots de passe, numéros...). Tu le gardes, même si tu changes de PC :
       c'est lui qui entraînera un modèle plus grand plus tard.
    2. L'ENTRAÎNEMENT DE NUIT (modele_entrainement.py, dans son propre environnement PyTorch) :
       v1 apprend à COMPRENDRE TES COMMANDES : « mets un minuteur de 10 min pour les pâtes »
       -> minuteur {"duree": 600, "libelle": "pâtes"}, ou « aucun » quand ce n'est pas une
       commande. Il repart de zéro sur tout le carnet, quelques minutes, sous limites.
    3. L'EXAMEN : 20 % des questions ne servent jamais à l'apprentissage. Un nouveau modèle
       ne remplace l'ancien que s'il fait au moins aussi bien sur cet examen.
    4. OBSERVATION puis ACTION : en observation (par défaut), il devine en silence ce que
       l'API va faire, et HAPPY compte ses bonnes réponses. En mode actif, il exécute LUI-MÊME
       une commande seulement si : il est sûr de lui (seuil), sa précision observée est d'au
       moins 90 % sur 20 cas sûrs, l'outil est inoffensif et répond par une phrase, et HAPPY
       ne vient pas de te poser une question. Sinon : l'API, comme avant.

Il ne peut ni modifier ses permissions, ni appeler un outil interdit depuis le téléphone
(même contrôle que pour l'IA), ni toucher aux outils sensibles (mails, extinction,
suppression...), ni apprendre de ses propres réponses (seules celles des API vont au carnet).
L'inférence est en numpy pur : l'exe de HAPPY n'embarque pas PyTorch.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

_core = None
_verrou = threading.RLock()
_np = None

VOCAB = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
         "àâäçéèêëîïôöùûüÿœæÀÂÇÉÈÊËÎÏÔÖÙÛÜŒ'’-.,:;!?\"{}[]_/()%+*=<>@#&€$°\\|~^`")
PAD, SEP, FIN, INC = 0, 1, 2, 3
CONTEXTE = 256
QUESTION_MAX = 200                     # au-delà, ce n'est plus une commande (v1)
PART_EXAMEN = 2                        # sur 10 : questions réservées à l'examen
MIN_EXEMPLES = 20
OBS_MIN_SURS, OBS_PRECISION_MIN = 20, 0.90
VERSIONS_GARDEES = 5

# Outils que MON MODÈLE n'exécute JAMAIS lui-même (l'API garde ses confirmations) ; ces
# échanges ne vont même pas au carnet quand ils touchent à des données personnelles.
_JAMAIS = re.compile(r"mail|whatsapp|mot_?de_?passe|coffre|eteindre|[ée]teins|redemarr|veille_pc|supprim|effac|vider|"
                     r"envoyer|payer|achat|acheter|telegram|valider_amelioration|oublier|executer|commande_systeme|"
                     r"script|fichier_ecrire|ecrire_fichier|deplacer|renommer|installer|desinstaller", re.I)
_PRIVE = re.compile(r"mail|whatsapp|mot_?de_?passe|coffre|contact", re.I)
_SENSIBLE_TEXTE = re.compile(r"mot de passe|password|mdp\b|code (?:pin|secret|de carte)|carte bancaire|iban|"
                             r"num[ée]ro de s[ée]cu|cryptogramme", re.I)
_CORRECTION = re.compile(r"^(non|mais non|pas du tout|c'est faux|faux|n'importe quoi|tu te trompes|ce n'est pas|"
                         r"c'est pas|pas [çc]a|annule|arr[êe]te|stop|je voulais|t'as mal|tu as mal)\b", re.I)

_etat = {"en_cours": False, "message": "", "installation": False, "processus": None}
_dernier_acte = {}                     # dernière commande exécutée par l'IA maison (pour détecter une correction)
_modele_charge = {"version": None, "m": None}
_evenements = []                       # outils exécutés (pour reconstituer chaque échange)


# ============================================================
# CHEMINS ET ÉTAT
# ============================================================
def dossier() -> str:
    d = os.path.join(__import__("happy_chemins").dossier_donnees(), "modele")
    os.makedirs(d, exist_ok=True)
    return d


def _chemin(*p) -> str:
    return os.path.join(dossier(), *p)


def _lire_etat() -> dict:
    try:
        with open(_chemin("etat.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("observation", [])        # [[sûr (0/1), juste (0/1), outil], ...] : 300 derniers
    d.setdefault("actions", {"n": 0, "erreurs": 0})
    d.setdefault("historique", [])
    d.setdefault("actuel", "")
    return d


def _ecrire_etat(d: dict):
    with _verrou:
        tmp = _chemin(f"etat.{threading.get_ident()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        for i in range(5):
            try:
                os.replace(tmp, _chemin("etat.json"))
                return
            except PermissionError:          # Windows : fichier lu au même instant
                time.sleep(0.1 * (i + 1))


def _cfg(cle, defaut):
    return (_core.CONFIG.get(cle, defaut) if _core is not None else defaut)


def mode() -> str:
    m = str(_cfg("modele_mode", "observation"))
    return m if m in ("off", "observation", "actif") else "observation"


# ============================================================
# 1. LE CARNET
# ============================================================
def masquer(texte: str) -> str:
    """Retire ce qui identifie quelqu'un : adresses, numéros, liens avec paramètres."""
    t = str(texte or "")
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<mail>", t)
    t = re.sub(r"https?://\S+", lambda m: m.group(0).split("?")[0], t)
    t = re.sub(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)", "<téléphone>", t)
    t = re.sub(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?\b", "<iban>", t)
    t = re.sub(r"\d{7,}", "<nombre>", t)
    return t


def noter_outil(nom, arguments, resultat, ok, duree_ms):
    with _verrou:
        _evenements.append({"t": time.time(), "n": str(nom), "a": arguments if isinstance(arguments, dict) else {},
                            "ok": bool(ok), "r": str(resultat or "")[:300]})
        del _evenements[:-40]


def _local(modele: str) -> bool:
    """Réponse d'un modèle du PC (Ollama : « nom:étiquette ») : ce n'est pas un professeur."""
    if str(modele or "").startswith("secours:"):
        return False                       # service en ligne de secours (Gemini, Mistral...) : un professeur
    if ":" in str(modele or ""):
        return True
    loc = _core._module_local() if hasattr(_core, "_module_local") else None
    try:
        return bool(loc is not None and loc.est_local(modele))
    except Exception:
        return False


def noter_echange(question: str, reponse: str):
    """Après chaque réponse d'une IA : l'échange va au carnet si c'est une API qui a répondu."""
    if mode() == "off" or _core is None:
        return
    lect = _core._local_lecteur
    debut = getattr(lect, "debut_echange", None) or (time.time() - 60)
    with _verrou:
        outils = [dict(e) for e in _evenements if e["t"] >= debut - 0.5]
        _evenements[:] = [e for e in _evenements if e["t"] < debut - 0.5]     # consommés par CET échange
    prof = str(getattr(lect, "modele_reel", None) or getattr(lect, "modele_tour", "") or "")
    _comparer_observation(question, outils, prof)
    if not prof or _local(prof) or getattr(lect, "par_modele", False):
        return                                        # seules les réponses des API servent de modèle
    if _SENSIBLE_TEXTE.search(question or "") or any(_PRIVE.search(o["n"]) for o in outils):
        return
    entree = {"id": f"{time.time_ns():x}", "t": round(time.time(), 1), "q": masquer(question)[:1000],
              "outils": [{"n": o["n"], "a": json.loads(masquer(json.dumps(o["a"], ensure_ascii=False))),
                          "ok": o["ok"], "r": masquer(o["r"])} for o in outils],
              "reponse": masquer(reponse)[:4000], "prof": prof[:60],
              "distant": bool(getattr(lect, "distant", False))}
    service = str(getattr(lect, "service_reel", "") or "")
    if service:
        entree["service"] = service[:60]
    contexte = _contexte_conversation(lect, question, reponse)
    if contexte:
        entree["contexte"] = contexte
    _ajouter_carnet(entree)
    _deja_notes.append((question, reponse))
    del _deja_notes[:-50]


# Échanges acceptés au carnet depuis le démarrage : eux seuls peuvent servir de contexte. Un échange écarté
# (mails, mots de passe, réponse locale) ne revient donc jamais par l'historique.
_deja_notes = []
CONTEXTE_ECHANGES = 3


def _contexte_conversation(lect, question: str, reponse: str) -> list:
    """Les échanges qui précèdent celui-ci, masqués comme le reste ([] au moindre doute)."""
    hist = getattr(lect, "historique", None)
    if hist is None:
        hist = getattr(_core, "historique_conversation", None) or []
    h = [(m.get("role"), m.get("content")) for m in hist]
    if h[-2:] != [("user", question), ("assistant", reponse)]:
        return []
    paires, i = [], len(h) - 4
    while i >= 0 and len(paires) < CONTEXTE_ECHANGES:
        q, rep = h[i], h[i + 1]
        if q[0] != "user" or rep[0] != "assistant" or (q[1], rep[1]) not in _deja_notes:
            break
        paires.insert(0, {"q": masquer(q[1])[:600], "reponse": masquer(rep[1])[:1200]})
        i -= 2
    return paires


def _ajouter_carnet(entree: dict):
    with _verrou:
        precedent = _dernier_carnet.get("id")
        if precedent and time.time() - _dernier_carnet.get("t", 0) < 180 and _CORRECTION.search(normaliser(entree.get("q"))):
            with open(_chemin("carnet.jsonl"), "a", encoding="utf-8") as f:   # l'échange précédent était faux
                f.write(json.dumps({"rejet": precedent}) + "\n")
        with open(_chemin("carnet.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(entree, ensure_ascii=False) + "\n")
        _dernier_carnet.update(id=entree["id"], t=time.time())


_dernier_carnet = {}


_cache_carnet = {"cle": None, "val": [], "derives": {}}


def _cle_carnet():
    """Empreinte du fichier du carnet (chemin, date, taille) : change dès qu'on y écrit."""
    chemin = _chemin("carnet.jsonl")
    try:
        st = os.stat(chemin)
        return (chemin, st.st_mtime_ns, st.st_size)
    except OSError:
        return (chemin, None, None)


def carnet() -> list:
    """Échanges du carnet, sans ceux que tu as corrigés juste après.
    Relu seulement quand le fichier a changé (avant : relu en entier à CHAQUE question)."""
    cle = _cle_carnet()
    with _verrou:
        if _cache_carnet["cle"] == cle:
            return list(_cache_carnet["val"])
    entrees, rejets = [], set()
    try:
        with open(_chemin("carnet.jsonl"), encoding="utf-8") as f:
            for l in f:
                try:
                    e = json.loads(l)
                except ValueError:
                    continue
                if "rejet" in e:
                    rejets.add(e["rejet"])
                elif "q" in e:
                    entrees.append(e)
    except OSError:
        pass
    val = [e for e in entrees if e.get("id") not in rejets]
    with _verrou:
        _cache_carnet.update(cle=cle, val=val, derives={})
    return list(val)


def _derive(nom: str, calcul):
    """Résultat d'un calcul sur tout le carnet, gardé tant que le carnet n'a pas changé."""
    cle = _cle_carnet()
    with _verrou:
        if _cache_carnet["cle"] == cle and nom in _cache_carnet["derives"]:
            return _cache_carnet["derives"][nom]
    val = calcul()
    with _verrou:
        if _cache_carnet["cle"] == _cle_carnet():
            _cache_carnet["derives"][nom] = val
    return val


_regex_appel = {"noms": None, "re": None}


def _motif_appel():
    """Les noms qu'on peut dire avant/après une commande : ceux de HAPPY, et celui que TU as donné à ton assistant."""
    noms = {"jarvis", "kairo", "happy"}
    try:
        perso = str(_core.mot_appel() or "") if _core is not None and hasattr(_core, "mot_appel") else ""
    except Exception:
        perso = ""
    if 2 <= len(perso) <= 20:
        noms.add(perso)
    cle = tuple(sorted(noms))
    if _regex_appel["noms"] != cle:
        alt = "|".join(re.escape(n) for n in sorted(noms, key=len, reverse=True))
        _regex_appel.update(noms=cle, re=re.compile(rf"^(?:hey |dis |ok )?(?:{alt})[,\s]+|[,\s]+(?:{alt})$"))
    return _regex_appel["re"]


def normaliser(question: str) -> str:
    t = re.sub(r"\s+", " ", str(question or "")).strip().lower()
    t = _motif_appel().sub("", re.sub(r"[\s.!…]+$", "", t)).strip()
    return re.sub(r"[\s.!…]+$", "", t)


def _format_args(a: dict) -> str:
    return json.dumps(a or {}, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def cible(entree: dict, question: str = "") -> str:
    """Ce que le modèle doit apprendre à produire pour cette question ("" = exemple inutilisable).
    Une valeur recopiée de la question y est écrite TELLE QU'ELLE (« nice », pas « Nice ») :
    le modèle apprend à recopier, pas à mémoriser une liste de villes."""
    outils = entree.get("outils") or []
    if not outils:
        return "aucun"
    if len(outils) != 1 or not outils[0].get("ok"):
        return ""                                      # v1 : une seule action, réussie
    o, q = outils[0], normaliser(question)
    a = {k: (v.lower() if isinstance(v, str) and q and v.lower() in q else v) for k, v in (o.get("a") or {}).items()}
    return f"{o['n']} {_format_args(a)}"


def _a_l_examen(x: str) -> bool:
    return int(hashlib.sha1(x.encode("utf-8")).hexdigest(), 16) % 10 < PART_EXAMEN


def exemples() -> list:
    vus, sortie = set(), []
    for e in carnet():
        x, y = normaliser(e["q"]), cible(e, e["q"])
        if not y or not x or len(x) > QUESTION_MAX or len(y) > CONTEXTE - QUESTION_MAX // 2 - 4 or _CORRECTION.search(x):
            continue
        if (x, y) in vus:
            continue
        vus.add((x, y))
        sortie.append({"x": x, "y": y, "examen": _a_l_examen(x)})
    return sortie


_SYLLABES = ["ba", "ko", "ri", "mu", "ten", "sa", "lo", "vi", "pa", "dre", "nu", "fo", "zi", "gal", "mé", "tor"]


def augmenter(ex: list, fois: int = 4, graine: int = 7) -> list:
    """Variantes des exemples d'APPRENTISSAGE où les valeurs recopiées changent (autres libellés, villes,
    nombres, et mots inventés) : le modèle apprend à recopier ce qu'on lui dit au lieu de mémoriser.
    Les questions d'examen ne sont jamais modifiées ni reprises."""
    import random
    hasard = random.Random(graine)
    vus = {}
    for e in ex:
        nom, _, a = e["y"].partition(" ")
        try:
            args = json.loads(a) if a else {}
        except ValueError:
            continue
        for k, v in args.items():
            if isinstance(v, str) and v in e["x"]:
                vus.setdefault((nom, k), set()).add(v)
    sortie = []
    for e in ex:
        if e["examen"] or e["y"] == "aucun":
            continue
        nom, _, a = e["y"].partition(" ")
        try:
            args = json.loads(a) if a else {}
        except ValueError:
            continue
        for _ in range(fois):
            x, nouveaux, ok = e["x"], dict(args), False
            for k, v in args.items():
                if isinstance(v, bool):
                    continue
                if isinstance(v, int) and re.search(rf"(?<!\d){v}(?!\d)", x):
                    w = hasard.randint(1, max(60, 2 * v))
                    x, n = re.subn(rf"(?<!\d){v}(?!\d)", str(w), x, count=1)
                elif isinstance(v, str) and v and x.count(v) == 1:
                    choix = sorted(vus.get((nom, k), set()) - {v})
                    w = hasard.choice(choix) if choix and hasard.random() < 0.6 else \
                        "".join(hasard.choice(_SYLLABES) for _ in range(hasard.randint(1, 3)))
                    if w in x:
                        continue
                    x, n = x.replace(v, w, 1), 1
                else:
                    continue
                if n:
                    nouveaux[k], ok = w, True
            if ok and len(x) <= QUESTION_MAX:
                sortie.append({"x": x, "y": f"{nom} {_format_args(nouveaux)}", "examen": False, "aug": True})
    return sortie


# Tournures qu'on dit à voix haute (ou que Whisper transcrit) autour d'une même commande.
_AVANT = ["s'il te plaît ", "stp ", "peux-tu ", "tu peux ", "est-ce que tu peux ", "dis, ", "euh ", "écoute, ", "alors ", "ok "]
_APRES = [" s'il te plaît", " stp", " merci", " maintenant", " tout de suite", " please"]


def augmenter_formulations(ex: list, fois: int = 2, graine: int = 11) -> list:
    """Variantes des exemples d'APPRENTISSAGE avec une tournure de politesse ou d'hésitation en plus
    (« peux-tu … », « … s'il te plaît ») : la cible ne change pas. Le modèle apprend à ignorer ces mots
    au lieu de perdre confiance dès que tu ne parles pas « comme dans le carnet ».
    Les questions d'examen ne sont jamais modifiées ni reprises."""
    import random
    hasard = random.Random(graine)
    exam = {e["x"] for e in ex if e["examen"]}
    sortie, vus = [], set()
    for e in ex:
        if e["examen"] or len(e["x"]) > QUESTION_MAX - 24:
            continue
        for _ in range(fois):
            x = e["x"]
            if hasard.random() < 0.6:
                x = hasard.choice(_AVANT) + x
            if hasard.random() < 0.5 or x == e["x"]:
                x = x + hasard.choice(_APRES)
            if x != e["x"] and x not in exam and (x, e["y"]) not in vus and len(x) <= QUESTION_MAX:
                vus.add((x, e["y"]))
                sortie.append({"x": x, "y": e["y"], "examen": False, "aug": True})
    return sortie


# ============================================================
# EXEMPLES SYNTHÉTIQUES : l'API (le « professeur ») invente des commandes pour chaque outil
# ============================================================
# Le carnet ne grossit qu'avec ce que tu dis vraiment : avec 24 exemples, l'examen reste bloqué. Ici, une API
# écrit des tournures variées pour chaque outil SANS DANGER, d'après son seul schéma (aucune de tes données n'est
# envoyée). Chaque exemple est vérifié par le code (outil connu, paramètres conformes, valeurs recopiées de la
# phrase). Ils ne servent QU'À l'apprentissage : l'examen reste fait de tes vraies questions.
SYNTH_PAR_OUTIL = 14
SYNTH_NEGATIFS = 60

_SYSTEME_SYNTH = ("Tu fabriques des exemples d'entraînement pour un petit modèle qui comprend les commandes vocales "
                  "d'un assistant personnel français. Réponds par UN SEUL objet JSON, sans texte autour.")


def _synth_chemin() -> str:
    return _chemin("synthetique.jsonl")


def outils_faibles() -> set:
    """Outils que l'IA maison devine mal (ou que tu as corrigés) : ils reçoivent plus d'exemples, en premier."""
    d = _lire_etat()
    noms = {o[2] for o in d["observation"][-300:] if len(o) > 2 and o[2]}
    faibles = set()
    for n in noms:
        f = fiabilite_outil(n, d)
        if f["surs"] >= OBS_OUTIL_MIN and f["precision_surs"] < OBS_PRECISION_MIN:
            faibles.add(n)
    return faibles


def synthetiques() -> list:
    """[{x, y, outil}] déjà générés (lus une fois, relus seulement si le fichier change)."""
    chemin = _synth_chemin()
    try:
        st = os.stat(chemin)
        cle = (chemin, st.st_mtime_ns, st.st_size)
    except OSError:
        return []
    with _verrou:
        if _cache_synth.get("cle") == cle:
            return list(_cache_synth["val"])
    sortie = []
    try:
        with open(chemin, encoding="utf-8") as f:
            for l in f:
                try:
                    e = json.loads(l)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("x") and e.get("y"):
                    sortie.append(e)
    except OSError:
        return []
    with _verrou:
        _cache_synth.update(cle=cle, val=sortie)
    return list(sortie)


_cache_synth = {}


def outils_synthetisables() -> list:
    """Outils pour lesquels on fabrique des exemples : ceux que MON modèle pourrait un jour exécuter seul,
    jamais les outils sensibles (mails, extinction, suppression...). [(nom, description, schéma des paramètres)]"""
    sortie = []
    for t in getattr(_core, "TOOLS", []) or []:
        f = t.get("function", {}) if isinstance(t, dict) else {}
        nom = f.get("name", "")
        if not nom or _JAMAIS.search(nom) or _PRIVE.search(nom) or nom not in getattr(_core, "OUTILS_DISPONIBLES", {}):
            continue
        props = (f.get("parameters") or {}).get("properties") or {}
        if any(not isinstance(v, dict) or v.get("type") not in ("string", "integer", "number", "boolean") for v in props.values()):
            continue                                      # objets / listes : trop compliqué pour la v1
        sortie.append((nom, str(f.get("description", ""))[:200], f.get("parameters") or {}))
    return sortie


def _json_de(texte: str):
    t = re.sub(r"^```(?:json)?|```$", "", str(texte or "").strip(), flags=re.M).strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        return json.loads(t[i:j + 1])
    except ValueError:
        return None


def _type_ok(v, type_: str) -> bool:
    if type_ == "string":
        return isinstance(v, str) and bool(v.strip())
    if type_ == "boolean":
        return isinstance(v, bool)
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def valider_synthetique(item, outils: dict):
    """{x, y, outil} si l'exemple inventé par l'API est utilisable, sinon None."""
    if not isinstance(item, dict):
        return None
    outil, q, args = item.get("outil"), item.get("q"), item.get("args") or {}
    if outil not in outils or not isinstance(q, str) or not isinstance(args, dict):
        return None
    x = normaliser(q)
    if not x or len(x) > QUESTION_MAX - 24 or _SENSIBLE_TEXTE.search(x) or _CORRECTION.search(x):
        return None
    props = (outils[outil].get("properties") or {})
    if _valide(outil, args) or any(not _type_ok(v, (props.get(k) or {}).get("type", "")) for k, v in args.items()):
        return None
    for k, v in args.items():                             # une valeur doit être RECOPIÉE de la phrase
        if isinstance(v, str) and v.lower() not in x:
            return None
        if isinstance(v, (int, float)) and not isinstance(v, bool) and not _present(v, x):
            return None
    y = cible({"outils": [{"n": outil, "a": args, "ok": True}]}, x)
    return {"x": x, "y": y, "outil": outil} if y and len(y) <= CONTEXTE - QUESTION_MAX // 2 - 4 else None


def _demander(consigne: str) -> str:
    modele = _core.modele_arriere_plan() if hasattr(_core, "modele_arriere_plan") else _core.MODELE_IA
    rep, _ = _core.creer_completion(modele, [{"role": "system", "content": _SYSTEME_SYNTH},
                                              {"role": "user", "content": consigne}],
                                    max_tokens=2500, temperature=0.9, description="IA maison : exemples synthétiques")
    return rep.choices[0].message.content or ""


def generer_synthetique(max_appels: int = 3) -> dict:
    """Fabrique des exemples pour les outils qui en manquent (au plus `max_appels` demandes à l'API par appel).
    Renvoie {"ajoutes", "rejetes", "appels"}."""
    if _core is None or not getattr(_core, "ia_disponible", lambda: False)():
        return {"ajoutes": 0, "rejetes": 0, "appels": 0}
    existants = synthetiques()
    vus = {(e["x"]) for e in existants} | {normaliser(e["q"]) for e in carnet()}
    compte = {}
    for e in existants:
        compte[e.get("outil", "")] = compte.get(e.get("outil", ""), 0) + 1
    outils = {nom: params for nom, _, params in outils_synthetisables()}
    faibles = outils_faibles()
    manquants = [(n, d, p) for n, d, p in outils_synthetisables()
                 if compte.get(n, 0) < (SYNTH_PAR_OUTIL * 2 if n in faibles else SYNTH_PAR_OUTIL // 2)]
    manquants.sort(key=lambda t: (t[0] not in faibles, compte.get(t[0], 0)))      # les outils ratés d'abord
    ajoutes, rejetes, appels = [], 0, 0
    lots = [manquants[i:i + 4] for i in range(0, len(manquants), 4)][:max_appels]
    if compte.get("aucun", 0) < SYNTH_NEGATIFS // 2 and len(lots) < max_appels:
        lots.append(None)
    for lot in lots:
        appels += 1
        try:
            if lot is None:
                brut = _demander(
                    f"Écris {SYNTH_NEGATIFS} phrases en français qu'on peut dire à un assistant vocal SANS lui demander "
                    "d'agir : questions de culture générale, explications, discussion, blagues, opinions, aides à "
                    "l'écriture. Évite tout ordre (minuteur, météo, volume, musique, rappel, ouvrir une appli...). "
                    'Format : {"exemples":[{"q":"..."}]}')
                items = [{"outil": "aucun", "q": i.get("q"), "args": {}} for i in (_json_de(brut) or {}).get("exemples", [])
                         if isinstance(i, dict)]
            else:
                difficiles = [n for n, _, _ in lot if n in faibles]
                decrit = "\n".join(f"- {n} : {d} ; paramètres : {json.dumps((p.get('properties') or {}), ensure_ascii=False)[:300]}"
                                    for n, d, p in lot)
                brut = _demander(
                    f"Pour CHACUN de ces outils, écris {SYNTH_PAR_OUTIL} façons différentes (tutoiement, vouvoiement, courtes, "
                    "familières, avec hésitation) de demander à voix haute cette action à un assistant. Les valeurs des "
                    "paramètres (ville, durée, nom...) doivent apparaître TELLES QUELLES dans la phrase (un nombre en "
                    "chiffres). N'invente aucun paramètre qui n'est pas listé.\n" +
                    (f"Pour {', '.join(difficiles)}, insiste sur des tournures ambiguës, indirectes ou proches d'autres outils.\n"
                     if difficiles else "") + decrit +
                    '\nFormat : {"exemples":[{"outil":"nom","q":"phrase","args":{"param":"valeur"}}]}')
                items = [i for i in (_json_de(brut) or {}).get("exemples", []) if isinstance(i, dict)]
        except Exception:
            _core.logger.info("IA maison : exemples synthétiques indisponibles pour l'instant.")
            break
        for it in items:
            if it.get("outil") == "aucun":
                x = normaliser(it.get("q") or "")
                ok = ({"x": x, "y": "aucun", "outil": "aucun"} if x and len(x) <= QUESTION_MAX - 24
                      and not _SENSIBLE_TEXTE.search(x) and not _CORRECTION.search(x) else None)
            else:
                ok = valider_synthetique(it, outils)
            if ok and ok["x"] not in vus:
                vus.add(ok["x"])
                ajoutes.append({**ok, "t": round(time.time(), 1)})
            else:
                rejetes += 1
    if ajoutes:
        with _verrou:
            with open(_synth_chemin(), "a", encoding="utf-8") as f:
                for e in ajoutes:
                    f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return {"ajoutes": len(ajoutes), "rejetes": rejetes, "appels": appels}


def exemples_synthetiques(ex: list) -> list:
    """Les exemples synthétiques, en retirant tout ce qui ressemble à une vraie question d'examen."""
    exam = {e["x"] for e in ex if e["examen"]}
    return [{"x": e["x"], "y": e["y"], "examen": False, "synth": True} for e in synthetiques()
            if e["x"] not in exam]


def preparer_reprise(version: str, outils: list, ctx: int, destination: str, racine: str = "") -> str:
    """Pour ne pas repartir de zéro chaque nuit : copie les poids de la version en service vers `destination`
    (poids.npz), réordonnés selon la liste d'outils d'AUJOURD'HUI. Les lignes qui n'existaient pas (nouvel outil,
    positions en plus) valent NaN : le script d'entraînement les initialise lui-même. Renvoie le chemin, ou ""
    si on ne peut pas reprendre (aucune version, vocabulaire différent...) : l'entraînement repart alors de zéro."""
    try:
        if not version:
            return ""
        np = _numpy()
        dossier_v = os.path.join(racine, "versions", version) if racine else _chemin("versions", version)
        with open(os.path.join(dossier_v, "modele.json"), encoding="utf-8") as f:
            meta = json.load(f)
        if meta.get("vocab") != VOCAB:
            return ""
        with np.load(os.path.join(dossier_v, "poids.npz")) as z:
            p = {k: z[k].astype(np.float32) for k in z.files}
        anciens = list(meta.get("outils") or [])
        base = 4 + len(VOCAB)
        tok = np.full((base + len(outils), p["tok.weight"].shape[1]), np.nan, dtype=np.float32)
        tok[:base] = p["tok.weight"][:base]
        for i, nom in enumerate(outils):
            if nom in anciens:
                tok[base + i] = p["tok.weight"][base + anciens.index(nom)]
        pos = np.full((ctx, p["pos.weight"].shape[1]), np.nan, dtype=np.float32)
        n = min(ctx, p["pos.weight"].shape[0])
        pos[:n] = p["pos.weight"][:n]
        p["tok.weight"], p["pos.weight"] = tok, pos
        np.savez(destination, **p)
        return destination
    except Exception:
        return ""


def outils_autonomes() -> set:
    """Outils dont le résultat est déjà une phrase prête à dire (l'API se contente de la répéter)."""
    return set(_derive("autonomes", _calculer_outils_autonomes))


def _calculer_outils_autonomes() -> set:
    stats = {}
    for e in carnet():
        o = e.get("outils") or []
        if len(o) == 1 and o[0].get("ok"):
            r = (o[0].get("r") or "").strip()
            phrase = 3 < len(r) <= 300 and not r.startswith(("{", "[", "Erreur")) and "\n" not in r.strip()
            n, p = stats.get(o[0]["n"], (0, 0))
            stats[o[0]["n"]] = (n + 1, p + phrase)
    return {nom for nom, (n, p) in stats.items() if n >= 3 and p / n >= 0.8 and not _JAMAIS.search(nom)}


# ============================================================
# 2. LE MODÈLE (inférence en numpy, avec cache des clés/valeurs)
# ============================================================
def _numpy():
    global _np
    if _np is None:
        import numpy
        _np = numpy
    return _np


class Modele:
    def __init__(self, dossier_version: str):
        np = _numpy()
        with open(os.path.join(dossier_version, "modele.json"), encoding="utf-8") as f:
            self.meta = json.load(f)
        with np.load(os.path.join(dossier_version, "poids.npz")) as z:
            self.p = {k: z[k].astype(np.float32) for k in z.files}
        self.vocab = self.meta["vocab"]
        self.outils = list(self.meta.get("outils") or [])
        self.index = {c: i + 4 for i, c in enumerate(self.vocab)}
        self.ctx, self.L, self.H = int(self.meta["contexte"]), int(self.meta["couches"]), int(self.meta["tetes"])

    def coder(self, texte: str) -> list:
        return [self.index.get(c, INC) for c in texte]

    @staticmethod
    def _ln(x, w, b):
        np = _numpy()
        m = x.mean(-1, keepdims=True)
        v = ((x - m) ** 2).mean(-1, keepdims=True)
        return (x - m) / np.sqrt(v + 1e-5) * w + b

    def _pas(self, ids, debut, cache):
        """Calcule les jetons `ids` (positions debut..), en complétant le cache ; renvoie les logits du dernier."""
        np, p = _numpy(), self.p
        x = p["tok.weight"][ids] + p["pos.weight"][debut:debut + len(ids)]
        T = len(ids)
        for i in range(self.L):
            b = f"blocs.{i}."
            h = self._ln(x, p[b + "ln1.weight"], p[b + "ln1.bias"])
            q, k, v = np.split(h @ p[b + "qkv.weight"].T + p[b + "qkv.bias"], 3, axis=-1)
            if cache[i] is not None:
                k, v = np.concatenate([cache[i][0], k]), np.concatenate([cache[i][1], v])
            cache[i] = (k, v)
            d = q.shape[-1] // self.H
            qh = q.reshape(T, self.H, d).transpose(1, 0, 2)
            kh = k.reshape(-1, self.H, d).transpose(1, 0, 2)
            vh = v.reshape(-1, self.H, d).transpose(1, 0, 2)
            att = qh @ kh.transpose(0, 2, 1) / np.sqrt(d)
            S = kh.shape[1]
            masque = np.triu(np.ones((T, S), dtype=bool), k=S - T + 1)
            att = np.where(masque, -1e9, att)
            att = np.exp(att - att.max(-1, keepdims=True))
            att /= att.sum(-1, keepdims=True)
            y = (att @ vh).transpose(1, 0, 2).reshape(T, -1)
            x = x + y @ p[b + "proj.weight"].T + p[b + "proj.bias"]
            h = self._ln(x, p[b + "ln2.weight"], p[b + "ln2.bias"])
            h = h @ p[b + "fc1.weight"].T + p[b + "fc1.bias"]
            h = 0.5 * h * (1 + np.tanh(0.7978845608 * (h + 0.044715 * h ** 3)))
            x = x + h @ p[b + "fc2.weight"].T + p[b + "fc2.bias"]
        x = self._ln(x[-1:], p["ln.weight"], p["ln.bias"])
        return (x @ p["tok.weight"].T)[0]

    def generer(self, texte: str, max_jetons: int = 160):
        """(sortie, confiance) : confiance = probabilité du jeton le moins sûr de la réponse."""
        np = _numpy()
        ids = self.coder(texte)[-(self.ctx // 2):] + [SEP]
        cache = [None] * self.L
        logits = self._pas(ids, 0, cache)
        pos, sortie, conf = len(ids), [], 1.0
        for _ in range(max_jetons):
            e = np.exp(logits - logits.max())
            pr = e / e.sum()
            t = int(pr.argmax())
            conf = min(conf, float(pr[t]))
            if t == FIN or pos >= self.ctx:
                break
            sortie.append(self.vocab[t - 4] if 4 <= t < 4 + len(self.vocab)
                          else self.outils[t - 4 - len(self.vocab)] if t >= 4 + len(self.vocab) else "")
            logits = self._pas([t], pos, cache)
            pos += 1
        return "".join(sortie), conf


def charger(version: str = None):
    """Modèle actuel (ou une version précise), mis en cache. None s'il n'y en a pas encore."""
    version = version or _lire_etat().get("actuel") or ""
    if not version:
        return None
    if version == _modele_charge["version"] and _modele_charge["m"] is not None:
        return _modele_charge["m"]
    chemin = _chemin("versions", version)
    if not os.path.isfile(os.path.join(chemin, "poids.npz")):
        return None
    m = Modele(chemin)
    if version == (_lire_etat().get("actuel") or ""):
        _modele_charge.update(version=version, m=m)
    return m


def predire(question: str, modele=None):
    """{"sortie", "confiance", "outil", "arguments"} ou None. outil == "" -> pas une commande."""
    m = modele or charger()
    x = normaliser(question)
    if m is None or not x or len(x) > QUESTION_MAX:
        return None
    sortie, conf = m.generer(x)
    r = {"sortie": sortie, "confiance": round(conf, 4), "outil": "", "arguments": {}}
    if sortie != "aucun":
        nom, _, args = sortie.partition(" ")
        try:
            a = json.loads(args or "{}")
        except ValueError:
            return {**r, "invalide": "arguments illisibles"}
        if not isinstance(a, dict):
            return {**r, "invalide": "arguments illisibles"}
        r.update(outil=nom, arguments=a)
    return r


def _texte_valeur(v) -> str:
    return str(v).lower() if not isinstance(v, float) or not v.is_integer() else str(int(v))


def _present(v, q: str) -> bool:
    """La valeur figure dans la question (un nombre : en entier, « 1 » n'est pas dans « 17 »)."""
    t = _texte_valeur(v)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return re.search(rf"(?<!\d)(?<!\d[,.]){re.escape(t)}(?!\d)(?![,.]\d)", q) is not None
    return t in q


def arguments_recopies() -> dict:
    """{outil: {paramètre}} : paramètres dont la valeur vient presque toujours de la question elle-même
    (libellé, ville, nombre...). Appris sur le carnet."""
    return {k: set(v) for k, v in _derive("recopies", _calculer_arguments_recopies).items()}


def _calculer_arguments_recopies() -> dict:
    stats = {}
    for e in carnet():
        o = e.get("outils") or []
        if len(o) != 1 or not o[0].get("ok"):
            continue
        q = normaliser(e["q"])
        for k, v in (o[0].get("a") or {}).items():
            if isinstance(v, (str, int, float)) and not isinstance(v, bool):
                n, c = stats.get((o[0]["n"], k), (0, 0))
                stats[(o[0]["n"], k)] = (n + 1, c + _present(v, q))
    sortie = {}
    for (outil, k), (n, c) in stats.items():
        if n >= 3 and c / n >= 0.8:
            sortie.setdefault(outil, set()).add(k)
    return sortie


def recopie_fidele(question: str, outil: str, arguments: dict, recopies: dict = None) -> bool:
    """Les valeurs qui doivent venir de la question y figurent vraiment (contre les « hallucinations »)."""
    q = normaliser(question)
    for k in (recopies if recopies is not None else arguments_recopies()).get(outil, ()):
        if k in arguments and not _present(arguments[k], q):
            return False
    return True


def sur(question: str, pred: dict, recopies: dict = None) -> bool:
    """l'IA maison est « sûr de lui » : confiance au-dessus du seuil, appel conforme, valeurs recopiées fidèlement."""
    if not pred or pred.get("invalide") or pred["confiance"] < _seuil():
        return False
    if not pred["outil"]:
        return True
    return not _valide(pred["outil"], pred["arguments"]) and recopie_fidele(question, pred["outil"], pred["arguments"], recopies)


def _valide(outil: str, arguments: dict) -> str:
    """"" si l'appel est conforme au schéma de l'outil, sinon la raison."""
    if outil not in getattr(_core, "OUTILS_DISPONIBLES", {}):
        return "outil inconnu"
    schema = next((t["function"] for t in _core.TOOLS if t.get("function", {}).get("name") == outil), None)
    if schema is None:
        return "outil sans schéma"
    params = schema.get("parameters") or {}
    props = params.get("properties") or {}
    if any(k not in props for k in arguments):
        return "paramètre inventé"
    if any(k not in arguments for k in params.get("required") or []):
        return "paramètre manquant"
    return ""


# ============================================================
# 3. OBSERVATION ET ACTION
# ============================================================
def fiabilite(d: dict = None) -> dict:
    d = d or _lire_etat()
    obs = d["observation"][-300:]
    surs = [o[1] for o in obs if o[0]]
    return {"n": len(obs), "justes": sum(o[1] for o in obs), "surs": len(surs), "surs_justes": sum(surs),
            "precision_surs": round(sum(surs) / len(surs), 3) if surs else None,
            "precision": round(sum(o[1] for o in obs) / len(obs), 3) if obs else None}


OBS_OUTIL_MIN = 3                      # cas sûrs observés pour juger UN outil


def fiabilite_outil(outil: str, d: dict = None) -> dict:
    """Comme fiabilite(), mais pour un seul outil (les anciennes observations, sans nom d'outil, n'y comptent pas)."""
    d = d or _lire_etat()
    surs = [o[1] for o in d["observation"][-300:] if o[0] and len(o) > 2 and o[2] == outil]
    return {"surs": len(surs), "surs_justes": sum(surs),
            "precision_surs": round(sum(surs) / len(surs), 3) if surs else None}


def pret_pour_agir(d: dict = None, outil: str = "") -> str:
    """"" si l'IA maison a le droit d'agir, sinon pourquoi pas encore.
    Avec `outil` : un outil qu'elle rate (ou que tu as corrigé) reste à l'API, même si sa moyenne générale est bonne."""
    f = fiabilite(d)
    if f["surs"] < OBS_MIN_SURS:
        return f"elle doit d'abord être observée sur {OBS_MIN_SURS} cas où elle est sûre d'elle ({f['surs']} pour l'instant)"
    if f["precision_surs"] < OBS_PRECISION_MIN:
        return (f"sa précision quand elle est sûre d'elle est de {int(f['precision_surs'] * 100)} % "
                f"(il faut {int(OBS_PRECISION_MIN * 100)} %)")
    if outil:
        fo = fiabilite_outil(outil, d)
        if fo["surs"] >= OBS_OUTIL_MIN and fo["precision_surs"] < OBS_PRECISION_MIN:
            return (f"pour « {outil} », sa précision est de {int(fo['precision_surs'] * 100)} % "
                    f"sur {fo['surs']} cas : cet outil reste à l'API")
    return ""


def _comparer_observation(question: str, outils: list, prof: str):
    """La prédiction faite AVANT l'appel à l'API est comparée à ce que l'API a vraiment fait."""
    lect = _core._local_lecteur
    pred = getattr(lect, "prediction_modele", None)
    lect.prediction_modele = None
    if not pred or pred.get("q") != question or not prof or _local(prof):
        return
    attendu = cible({"outils": outils}, question)
    if not attendu:
        return
    juste = pred["sortie"] == attendu
    d = _lire_etat()
    d["observation"] = (d["observation"] + [[int(sur(question, pred)), int(juste), pred.get("outil") or ""]])[-300:]
    _ecrire_etat(d)


def _seuil() -> float:
    try:
        return max(0.5, min(0.99, float(_cfg("modele_seuil", 0.85))))
    except (TypeError, ValueError):
        return 0.85


def _vient_de_demander() -> bool:
    """HAPPY vient de poser une question (« lequel faut-il annuler ? ») : la réponse dépend du contexte."""
    hist = getattr(_core._local_lecteur, "historique", None)
    hist = hist if hist is not None else getattr(_core, "historique_conversation", [])
    dernier = next((m for m in reversed(hist or []) if m.get("role") == "assistant"), None)
    return bool(dernier and str(dernier.get("content", "")).rstrip().endswith("?"))


OBJECTIF_CARNET = 500
_DEMANDE_CARNET = re.compile(r"(?:o[uù] en est|combien .*(?:dans|sur)) (?:le |ton |mon )?carnet")


def avancement_carnet() -> str:
    return f"Mon carnet : {len(carnet())} / {OBJECTIF_CARNET} échanges."


def intercepter(question: str):
    """Appelé AVANT l'IA. Renvoie la réponse si l'IA maison a traité la commande lui-même, sinon None."""
    lect = _core._local_lecteur
    lect.par_modele = False
    lect.prediction_modele = None
    if _DEMANDE_CARNET.search(normaliser(question)):
        return avancement_carnet()
    if mode() == "off":
        return None
    _verifier_correction(question)
    try:
        pred = predire(question)
    except Exception:
        _core.logger.exception("IA maison : prédiction impossible.")
        return None
    if not pred:
        return None
    lect.prediction_modele = {**pred, "q": question}
    if mode() != "actif" or not pred["outil"] or not sur(question, pred):
        return None
    outil, args = pred["outil"], pred["arguments"]
    if _JAMAIS.search(outil) or outil not in outils_autonomes() or _vient_de_demander():
        return None
    d = _lire_etat()
    if pret_pour_agir(d, outil):
        return None
    appel = SimpleNamespace(function=SimpleNamespace(name=outil, arguments=json.dumps(args, ensure_ascii=False)))
    resultat = str(_core._executer_appel_outil(appel) or "")
    if not resultat or resultat.startswith(("Erreur", "Action indisponible", "Impossible", "Échec")):
        return None                                    # l'API reprend la main
    lect.par_modele = True
    lect.prediction_modele = None
    d["actions"]["n"] += 1
    _ecrire_etat(d)
    _dernier_acte.update(t=time.time(), q=question, sortie=pred["sortie"], outil=outil)
    _core.logger.info("IA maison a traité « %s » : %s (confiance %.2f)", question[:80], pred["sortie"][:120], pred["confiance"])
    return resultat


def _verifier_correction(question: str):
    """Tu corriges juste après une action de l'IA maison : c'est une erreur, comptée contre lui."""
    if _dernier_acte.get("t") and time.time() - _dernier_acte["t"] < 180 and _CORRECTION.search(normaliser(question)):
        d = _lire_etat()
        d["actions"]["erreurs"] += 1
        d["observation"] = (d["observation"] + [[1, 0, _dernier_acte.get("outil", "")]] * 3)[-300:]     # une erreur en action pèse lourd
        _ecrire_etat(d)
        _core.logger.warning("IA maison : action corrigée par l'utilisateur (%s).", _dernier_acte.get("sortie", "")[:80])
    _dernier_acte.clear()


# ============================================================
# 4. ENTRAÎNEMENT (processus séparé, limité) ET EXAMEN
# ============================================================
def _script() -> str:
    for base in (os.path.dirname(os.path.abspath(__file__)), getattr(sys, "_MEIPASS", ""),
                 os.path.dirname(sys.executable)):
        c = os.path.join(base, "modele_entrainement.py")
        if base and os.path.isfile(c):
            return c
    return ""


def python_entrainement() -> str:
    perso = str(_cfg("modele_python", "") or "")
    if perso and os.path.isfile(perso):
        return perso
    env = _chemin("env", "Scripts", "python.exe") if os.name == "nt" else _chemin("env", "bin", "python")
    # prêt seulement quand l'installation est allée jusqu'au bout (PyTorch compris)
    return env if os.path.isfile(env) and os.path.isfile(_chemin("env", "pret.txt")) else ""


def _options_processus() -> dict:
    if os.name == "nt":
        return {"creationflags": 0x00004000 | 0x08000000}      # priorité basse, sans fenêtre
    return {"preexec_fn": lambda: os.nice(10)}


def installer() -> dict:
    """Crée ~/.happy/modele/env et y installe PyTorch (avec la carte graphique NVIDIA si possible)."""
    if _etat["installation"]:
        return {"ok": False, "message": "Installation déjà en cours."}
    threading.Thread(target=_installer, daemon=True, name="jarvis-modele-installation").start()
    return {"ok": True, "message": "Installation lancée (environ 3 Go à télécharger, 5 à 20 minutes)."}


def _installer():
    _etat.update(installation=True, message="Préparation de l'environnement d'entraînement…")
    try:
        if not getattr(sys, "frozen", False):
            base = [sys.executable]
        elif shutil.which("py"):
            base = [shutil.which("py"), "-3"]
        elif shutil.which("python"):
            base = [shutil.which("python")]
        else:
            _etat["message"] = "Python est introuvable sur ce PC : installe-le depuis python.org (coche « Add to PATH »)."
            return
        env = _chemin("env")
        opts = {"capture_output": True, "text": True, "timeout": 2400,
                "env": {**os.environ, "PIP_NO_CACHE_DIR": "1", "PYTHONUTF8": "1"}}
        if os.name == "nt":
            opts["creationflags"] = 0x08000000
        r = subprocess.run(base + ["-m", "venv", env], **opts)
        py = _chemin("env", "Scripts", "python.exe") if os.name == "nt" else _chemin("env", "bin", "python")
        if r.returncode or not os.path.isfile(py):
            _etat["message"] = "Création de l'environnement impossible : " + (r.stderr or r.stdout)[-200:]
            return
        _etat["message"] = "Installation de numpy…"
        subprocess.run([py, "-m", "pip", "install", "-q", "--upgrade", "pip", "numpy"], **opts)
        _etat["message"] = "Installation de PyTorch (≈ 3 Go)…"
        r = subprocess.run([py, "-m", "pip", "install", "-q", "torch", "--index-url",
                            "https://download.pytorch.org/whl/cu126"], **opts) if os.name == "nt" else None
        if r is None or r.returncode:
            r = subprocess.run([py, "-m", "pip", "install", "-q", "torch"], **opts)
        if r.returncode:
            _etat["message"] = "Installation de PyTorch impossible : " + (r.stderr or r.stdout)[-200:]
            return
        r = subprocess.run([py, "-c", "import torch;print('carte graphique' if torch.cuda.is_available() else 'processeur')"],
                           **opts)
        if r.returncode:
            _etat["message"] = "PyTorch est installé mais ne démarre pas : " + (r.stderr or r.stdout)[-200:]
            return
        with open(_chemin("env", "pret.txt"), "w", encoding="utf-8") as f:
            f.write((r.stdout or "").strip())
        _etat["message"] = f"Entraînement prêt (calcul sur : {(r.stdout or '?').strip()})."
    except Exception as e:
        _core.logger.exception("IA maison : installation en échec.")
        _etat["message"] = f"Installation en échec : {str(e)[:160]}"
    finally:
        _etat["installation"] = False


def examen(modele, ex: list) -> tuple:
    """(justes, total) sur les questions réservées à l'examen, avec le code qu'utilise HAPPY."""
    total = [e for e in ex if e["examen"]]
    if modele is None:
        return 0, len(total)
    return sum(1 for e in total if modele.generer(e["x"])[0] == e["y"]), len(total)


def entrainer(force: bool = False) -> dict:
    if _etat["en_cours"]:
        return {"ok": False, "message": "Un entraînement est déjà en cours."}
    if not python_entrainement():
        return {"ok": False, "message": "Installe d'abord l'entraînement (bouton « Installer l'entraînement »)."}
    if not _script():
        return {"ok": False, "message": "modele_entrainement.py est introuvable à côté de HAPPY."}
    ex = exemples()
    appr = len([e for e in ex if not e["examen"]])
    if appr < (10 if force else MIN_EXEMPLES):          # même « maintenant », il faut de quoi apprendre
        return {"ok": False, "message": f"Pas encore assez d'exemples dans le carnet : {len(ex)} pour l'instant, il en faut "
                                        f"environ {(13 if force else MIN_EXEMPLES + 5)}. Utilise HAPPY normalement "
                                        "(minuteurs, volume, météo, applis…) : chaque commande traitée par Groq s'y ajoute."}
    _etat.update(en_cours=True, message="Entraînement en cours…")
    threading.Thread(target=_entrainer, args=(ex,), daemon=True, name="jarvis-modele-entrainement").start()
    return {"ok": True, "message": "Entraînement lancé."}


def _entrainer(ex: list):
    version = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    sortie = _chemin("versions", version)
    battement = _chemin("battement")
    fini = threading.Event()

    def battre():
        while not fini.is_set():
            with open(battement, "w") as f:
                f.write(str(time.time()))
            fini.wait(30)
    threading.Thread(target=battre, daemon=True).start()
    d = _lire_etat()
    promue = None
    try:
        donnees = _chemin("donnees.json")
        if _cfg("modele_synthetique", True):
            try:
                r_synth = generer_synthetique()
                if r_synth["ajoutes"]:
                    _core.logger.info("IA maison : %s exemples synthétiques ajoutés (%s écartés).", r_synth["ajoutes"], r_synth["rejetes"])
            except Exception:
                _core.logger.exception("IA maison : exemples synthétiques en échec (l'entraînement continue sans).")
        synth = exemples_synthetiques(ex) if _cfg("modele_synthetique", True) else []
        with open(donnees, "w", encoding="utf-8") as f:
            outils = sorted({e["y"].split(" ")[0] for e in ex + synth})
            base = ex + synth
            json.dump({"vocab": VOCAB, "outils": outils, "contexte": CONTEXTE,
                       "exemples": base + augmenter(base) + augmenter_formulations(base)}, f, ensure_ascii=False)
        reprise = preparer_reprise(d.get("actuel") or "", outils, CONTEXTE, _chemin("reprise.npz"))
        duree = max(2, min(120, float(_cfg("modele_duree_min", 15))))
        cmd = [python_entrainement(), "-X", "utf8", _script(), "--donnees", donnees, "--sortie", sortie,
               "--duree-min", str(duree), "--taille", str(_cfg("modele_taille", "auto")), "--battement", battement]
        if reprise:
            cmd += ["--reprise", reprise]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                errors="replace", **_options_processus())
        _etat["processus"] = proc
        try:
            out, err = proc.communicate(timeout=duree * 60 + 600)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
        lignes = [l for l in (out or "").splitlines() if l.strip().startswith("{")]
        r = json.loads(lignes[-1]) if lignes else {"ok": False, "message": (err or "sans réponse")[-300:]}
        if not r.get("ok"):
            _etat["message"] = "Entraînement en échec : " + str(r.get("message", ""))[:300]
            d["historique"].append({"date": version, "ok": False, "message": _etat["message"]})
            return
        # examen avec le code de HAPPY (vérifie aussi que l'export des poids est fidèle)
        nouveau = Modele(sortie)
        justes, total = examen(nouveau, ex)
        actuel = charger()
        a_justes, _ = examen(actuel, ex)
        promu = actuel is None or justes >= a_justes
        entree = {"date": version, "ok": True, "exemples": len(ex), "examen": f"{justes}/{total}",
                  "ancien": f"{a_justes}/{total}" if actuel is not None else "", "promu": promu,
                  "parametres": r.get("parametres"), "taille": r.get("taille"), "appareil": r.get("appareil"),
                  "duree_s": r.get("duree_s"), "perte": r.get("perte")}
        d["historique"].append(entree)
        d["derniere"] = datetime.date.today().isoformat()
        if promu:
            d["actuel"] = version
            promue = version
            _modele_charge.update(version=None, m=None)
            _etat["message"] = f"Nouvelle version de l'IA maison en service : {justes}/{total} à l'examen" + (
                f" (l'ancien : {a_justes}/{total})." if actuel is not None else ".")
        else:
            _etat["message"] = f"La nouvelle version fait moins bien ({justes}/{total} contre {a_justes}/{total})  : l'ancienne reste en service."
            shutil.rmtree(sortie, ignore_errors=True)
        _nettoyer_versions(d)
    except Exception as e:
        _core.logger.exception("IA maison : entraînement en échec.")
        _etat["message"] = f"Entraînement en échec : {str(e)[:200]}"
    finally:
        fini.set()
        # L'état a pu changer pendant ces minutes d'entraînement (observations, actions, corrections) :
        # on le relit et on n'y reporte que ce que l'entraînement a changé, au lieu de tout écraser.
        frais = _lire_etat()
        frais["historique"] = d["historique"][-30:]
        if d.get("derniere"):
            frais["derniere"] = d["derniere"]
        if promue:
            frais["actuel"] = promue
        _ecrire_etat(frais)
        _etat.update(en_cours=False, processus=None)


def _nettoyer_versions(d: dict):
    racine = _chemin("versions")
    try:
        toutes = sorted(os.listdir(racine))
    except OSError:
        return
    garder = set(toutes[-VERSIONS_GARDEES:]) | {d.get("actuel")}
    for v in toutes:
        if v not in garder:
            shutil.rmtree(os.path.join(racine, v), ignore_errors=True)


def synthetiser() -> dict:
    """Bouton « Fabriquer des exemples maintenant » : lance la génération en fond (quelques appels à l'IA professeur)."""
    if _etat.get("synthese"):
        return {"ok": False, "message": "Fabrication d'exemples déjà en cours."}
    if not getattr(_core, "ia_disponible", lambda: False)():
        _etat["message"] = "Aucune IA en ligne ne répond pour l'instant : impossible de fabriquer des exemples."
        return {"ok": False, "message": _etat["message"]}
    def _fond():
        _etat.update(synthese=True, message="Fabrication d'exemples en cours…")
        try:
            r = generer_synthetique(max_appels=6)
            _etat["message"] = f"{r['ajoutes']} exemple(s) ajouté(s) ({r['rejetes']} écarté(s) par les vérifications)."
        except Exception as e:
            _etat["message"] = f"Fabrication d'exemples en échec : {str(e)[:120]}"
        finally:
            _etat["synthese"] = False
    threading.Thread(target=_fond, daemon=True, name="jarvis-modele-synthese").start()
    return {"ok": True, "message": "Fabrication d'exemples lancée."}


def _agent():
    try:
        import happy_cerveau_agent
        return happy_cerveau_agent
    except Exception:
        return None


def entrainer_agent() -> dict:
    """Bouton « Entraîner le modèle de l'agent » (navigateur) : même entraînement local que l'IA maison."""
    ag = _agent()
    if ag is None:
        r = {"ok": False, "message": "Le modèle de l'agent est indisponible dans cette version."}
    else:
        r = ag.entrainer()
    _etat["message"] = r.get("message", "")
    return r


def simuler_agent() -> dict:
    """Fabrique des variantes d'apprentissage à partir de transitions web réellement réussies."""
    ag = _agent()
    if ag is None:
        r = {"ok": False, "message": "Le modèle de l'agent est indisponible dans cette version."}
    else:
        r = ag.simuler_apprentissage()
    _etat["message"] = r.get("message", "")
    return r


def arreter() -> dict:
    p = _etat.get("processus")
    if p is not None and p.poll() is None:
        p.kill()
        return {"ok": True, "message": "Entraînement arrêté."}
    return {"ok": False, "message": "Aucun entraînement en cours."}


def revenir() -> dict:
    """Remet en service la version précédente du modèle."""
    d = _lire_etat()
    try:
        versions = sorted(v for v in os.listdir(_chemin("versions")) if v < (d.get("actuel") or "~"))
    except OSError:
        versions = []
    if not versions:
        return {"ok": False, "message": "Pas de version précédente."}
    d["actuel"] = versions[-1]
    _ecrire_etat(d)
    _modele_charge.update(version=None, m=None)
    return {"ok": True, "message": f"Version {versions[-1]} de l'IA maison remise en service."}


# ============================================================
# RÉGLAGES, BOUCLE DE NUIT, BRANCHEMENT
# ============================================================
def _calcul() -> str:
    try:
        with open(_chemin("env", "pret.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _etat_agent() -> dict:
    ag = _agent()
    if ag is None:
        return {"dispo": False}
    try:
        et = ag.etat()
        m = et.get("modele", {})
        return {"dispo": True, "exemples": m.get("exemples", 0),
                "experiences_locales": et.get("experiences_locales", 0),
                "exemples_synthetiques": et.get("exemples_synthetiques", 0),
                "transitions_reussies": et.get("transitions_reussies", 0),
                "abstentions_apprises": et.get("abstentions_apprises", 0),
                "echecs_moteurs": et.get("echecs_moteurs", 0),
                "echecs_actions": et.get("echecs_actions", 0),
                "moteurs_ignores_appris": et.get("moteurs_ignores_appris", []),
                "simulation": et.get("simulation", {}), "pret": bool(m.get("pret")), "version": m.get("version", ""),
                "examen": m.get("examen", ""), "en_cours": bool(m.get("en_cours")), "erreur": m.get("erreur", "")}
    except Exception:
        return {"dispo": False}


def _etat_ollama() -> dict:
    try:
        loc = _core._module_local() if hasattr(_core, "_module_local") else None
        if loc is None:
            return {"ok": False}
        e = loc.etat()
        return {"ok": bool(e["ok"]), "modele": loc.modele_local(), "present": bool(e["modele_present"])}
    except Exception:
        return {"ok": False}


def etat() -> dict:
    d = _lire_etat()
    c = carnet()
    ex = exemples()
    compte = {}
    for e in ex:
        n = e["y"].split(" ")[0]
        compte[n] = compte.get(n, 0) + 1
    m = None
    try:
        m = charger()
    except Exception as e:
        _etat["message"] = f"IA maison illisible : {str(e)[:120]}"
    dernier = next((h for h in reversed(d["historique"]) if h.get("ok") and h.get("promu")), None)
    return {"mode": mode(), "seuil": _seuil(), "heure": int(_cfg("modele_heure", 2)),
            "duree_min": float(_cfg("modele_duree_min", 15)), "taille": str(_cfg("modele_taille", "auto")),
            "carnet": len(c), "exemples": len(ex), "examen": sum(1 for e in ex if e["examen"]),
            "repartition": sorted(compte.items(), key=lambda x: -x[1])[:8],
            "modele": ({"version": d.get("actuel"), "parametres": m.meta.get("parametres"), "taille": m.meta.get("taille"),
                        "appareil": m.meta.get("appareil"), "examen": dernier.get("examen") if dernier else "",
                        "exemples": m.meta.get("exemples")} if m else None),
            "fiabilite": fiabilite(d), "pret": pret_pour_agir(d), "actions": d["actions"],
            "autonomes": sorted(outils_autonomes()),
            "synthetiques": len(synthetiques()), "faibles": sorted(outils_faibles()),
            "agent": _etat_agent(), "ollama": _etat_ollama(), "installation": {"prete": bool(python_entrainement()), "en_cours": _etat["installation"], "calcul": _calcul()},
            "en_cours": _etat["en_cours"], "message": _etat["message"], "derniere": d.get("derniere", ""),
            "historique": d["historique"][-7:][::-1]}


def regler(cle: str, valeur) -> dict:
    if cle == "mode" and str(valeur) in ("off", "observation", "actif"):
        _core.CONFIG["modele_mode"] = str(valeur)
    elif cle == "heure":
        _core.CONFIG["modele_heure"] = max(0, min(23, int(valeur or 2)))
    elif cle == "seuil":
        _core.CONFIG["modele_seuil"] = max(0.5, min(0.99, float(valeur or 0.85)))
    elif cle == "duree_min":
        _core.CONFIG["modele_duree_min"] = max(2, min(120, float(valeur or 15)))
    elif cle == "taille" and str(valeur) in ("auto", "petit", "moyen", "grand"):
        _core.CONFIG["modele_taille"] = str(valeur)
    _core.sauvegarder_config()
    return etat()


def _boucle():
    time.sleep(180)
    while True:
        try:
            d = _lire_etat()
            maintenant = datetime.datetime.now()
            calme = time.time() - max((e["t"] for e in _evenements), default=0) > 15 * 60
            if (mode() != "off" and python_entrainement() and d.get("derniere") != maintenant.date().isoformat()
                    and maintenant.hour >= int(_cfg("modele_heure", 2)) and calme and not _etat["en_cours"]):
                r = entrainer()
                if not r["ok"]:
                    d["derniere"] = maintenant.date().isoformat()        # une tentative par jour
                    _ecrire_etat(d)
        except Exception:
            _core.logger.exception("IA maison : boucle de nuit en échec.")
        time.sleep(600)


def _reconnaitre_installation():
    """Installation faite par une version précédente (sans le marqueur « prêt ») : on vérifie PyTorch une fois."""
    env = _chemin("env", "Scripts", "python.exe") if os.name == "nt" else _chemin("env", "bin", "python")
    if not os.path.isfile(env) or os.path.isfile(_chemin("env", "pret.txt")) or _etat["installation"]:
        return
    try:
        r = subprocess.run([env, "-c", "import torch;print('carte graphique' if torch.cuda.is_available() else 'processeur')"],
                           capture_output=True, text=True, timeout=120,
                           **({"creationflags": 0x08000000} if os.name == "nt" else {}))
        if r.returncode == 0:
            with open(_chemin("env", "pret.txt"), "w", encoding="utf-8") as f:
                f.write(r.stdout.strip())
    except Exception:
        pass


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("modele_mode", "observation")
    for liste, f in (("HOOKS_OUTIL", noter_outil), ("HOOKS_APRES_ECHANGE", noter_echange),
                     ("INTERCEPTEURS_QUESTION", intercepter)):
        if isinstance(getattr(core, liste, None), list):
            getattr(core, liste).append(f)
    if not os.environ.get("JARVIS_SANS_MODELE") and not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle, daemon=True, name="jarvis-modele-boucle").start()
        threading.Thread(target=_reconnaitre_installation, daemon=True, name="jarvis-modele-verif").start()
