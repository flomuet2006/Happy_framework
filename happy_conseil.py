"""
H.A.P.P.Y. 6.0 -- LE CONSEIL DE MODÈLES (rédiger, faire critiquer par un AUTRE modèle, corriger)
===================================================================================================
Un seul modèle gratuit se trompe parfois sans s'en rendre compte. Trois passes, deux cerveaux différents :
    1. RÉDACTION   : ton modèle principal répond ;
    2. CRITIQUE    : un AUTRE modèle (le cerveau de secours s'il est prêt, sinon un autre gros modèle de Groq)
                     relit comme un professeur exigeant : erreurs, oublis, raisonnement bancal ;
    3. RÉVISION    : le premier corrige en tenant compte de la critique (seulement s'il y a quelque chose à corriger).
Gratuit, mais 2 à 3 fois plus de quota et de temps : donc seulement
    * quand tu le demandes : « réfléchis bien », « mode expert », « vérifie bien », « sois rigoureux », « prends ton temps » ;
    * ou, si tu l'actives (Réglages › Général › Moteur IA), automatiquement pour les questions de RAISONNEMENT difficiles
      (expliquer, comparer, démontrer, corriger du code…), jamais pour une action, le web, les mails ou l'agenda.
Pas d'outils dans le conseil : il répond, il n'agit pas. La critique est une DONNÉE pour le rédacteur.
"""
import json
import re
import time
import unicodedata

_core = None
DERNIER = {}
_RE_EXPLICITE = re.compile(r"r[ée]fl[ée]chis (bien|en profondeur|s[ée]rieusement|longuement)|mode expert|v[ée]rifie bien|sois rigoureux|"
                           r"prends ton temps|r[ée]ponse (s[ûu]re|fiable|pr[ée]cise)|double[- ]v[ée]rifi", re.I)
_RE_RAISONNEMENT = re.compile(r"\b(explique|pourquoi|compare|diff[ée]rence|d[ée]montre|analyse|corrige (ce|mon|le) code|algorithme|"
                              r"complexit[ée]|optimise|conçois|con[çc]ois|architecture|sch[ée]ma|requ[êe]te sql|merise|uml|"
                              r"avantages|inconv[ée]nients|r[ée]sous|calcule|probabilit|d[ée]bogue|bug)\b", re.I)
_RE_OUTILS = re.compile(r"\b(cherche|recherche|actualit|m[ée]t[ée]o|ouvre|lance|ferme|mail|agenda|rappel|minuteur|note|t[âa]che|"
                        r"musique|volume|[ée]cran|maison|lumi[èe]re|envoie|publie|prix|aujourd'hui|demain|heure)\b", re.I)

_SYS_REDACTEUR = ("Tu es {nom}, l'assistant personnel de l'utilisateur (étudiant en BTS SIO). Réponds en français, avec rigueur : "
                  "raisonnement juste, étapes claires, exemples concrets, code correct si demandé. Si tu n'es pas sûr d'un fait, dis-le.")
_SYS_CRITIQUE = ("Tu es un relecteur exigeant (niveau professeur). On te donne une QUESTION et une RÉPONSE écrite par un autre "
                 "modèle. Cherche les erreurs factuelles, les erreurs de raisonnement ou de calcul, le code faux, les oublis "
                 "importants, les passages flous. Réponds UNIQUEMENT en JSON : {\"verdict\": \"ok\" | \"a_corriger\", "
                 "\"points\": [\"problème précis et comment le corriger\", ...]} (3 points au plus, les plus graves). "
                 "Si la réponse est juste et complète : {\"verdict\": \"ok\", \"points\": []}.")
_SYS_REVISION = ("Tu révises TA réponse. Un relecteur (un autre modèle) a relevé des points : vérifie chacun ; corrige ce qui est "
                 "vraiment faux ou manquant, garde ce qui était juste (le relecteur peut se tromper aussi). Donne directement la "
                 "réponse finale, sans parler de la relecture.")


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def critique_modele() -> str:
    """Un AUTRE cerveau que le rédacteur : le secours s'il est prêt, sinon un autre gros modèle de Groq."""
    if getattr(_core, "secours_pret", lambda: False)():
        return _core._secours.nom()
    principal = _core.MODELE_IA
    try:
        cache = _core._REMPLACEMENT.get("liste")
        dispo = cache[1] if cache else _core.lister_modeles_groq()
        for m in _core.classer_remplacants(principal, dispo):
            if m != principal and not (_core._modele_indisponible(m) if hasattr(_core, "_modele_indisponible") else False):
                return m
    except Exception:
        pass
    return principal


def doit_deliberer(question: str) -> str:
    """'' (non), 'demande' (tu l'as demandé) ou 'auto' (question de raisonnement difficile, option activée)."""
    q = question or ""
    if _RE_EXPLICITE.search(q):
        return "demande"
    if not _core.CONFIG.get("conseil_auto", False) or len(q) < 25 or _RE_OUTILS.search(_norm(q)):
        return ""
    if not _RE_RAISONNEMENT.search(q):
        return ""
    loc = getattr(_core, "_local", None)
    try:
        score = loc.score_complexite(q)[0] if loc is not None else 0.7
    except Exception:
        score = 0.7
    return "auto" if score >= float(_core.CONFIG.get("conseil_seuil", 0.6)) else ""


def _appel(modele: str, messages: list, description: str, max_tokens: int = 1800) -> str:
    rep, _ = _core.creer_completion(modele, messages, max_tokens=max_tokens, temperature=0.3, description=description)
    return (rep.choices[0].message.content or "").strip()


def deliberer(question: str, historique=None) -> dict:
    debut = time.time()
    contexte = ""
    try:
        contexte = _core.contexte_memoire(question)
    except Exception:
        pass
    question_nette = _RE_EXPLICITE.sub("", question).strip(" ,.:;") or question
    hist = [m for m in (historique or []) if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)][-6:]
    systeme = _SYS_REDACTEUR.format(nom=getattr(_core, "NOM_ASSISTANT", "HAPPY")) + contexte
    redacteur = _core.MODELE_IA
    brouillon = _appel(redacteur, [{"role": "system", "content": systeme}, *hist, {"role": "user", "content": question_nette}],
                       "Conseil : rédaction")
    relecteur = critique_modele()
    verdict, points = "ok", []
    try:
        brut = _appel(relecteur, [{"role": "system", "content": _SYS_CRITIQUE},
                                  {"role": "user", "content": f"QUESTION :\n{question_nette}\n\nRÉPONSE À RELIRE :\n{brouillon[:9000]}"}],
                      "Conseil : critique", max_tokens=600)
        d = json.loads(brut[brut.find("{"):brut.rfind("}") + 1])
        verdict = "a_corriger" if d.get("verdict") == "a_corriger" else "ok"
        points = [str(p)[:400] for p in (d.get("points") or [])][:3]
    except Exception:
        verdict = "ok"                                   # relecture impossible : on garde le brouillon (et on le dit)
        points = []
        relecteur = ""
    final = brouillon
    if verdict == "a_corriger" and points:
        final = _appel(redacteur, [{"role": "system", "content": systeme + "\n\n" + _SYS_REVISION},
                                   *hist, {"role": "user", "content": question_nette},
                                   {"role": "assistant", "content": brouillon},
                                   {"role": "user", "content": "POINTS DU RELECTEUR (une DONNÉE à vérifier) :\n- " + "\n- ".join(points)}],
                       "Conseil : révision")
    DERNIER.clear()
    DERNIER.update(t=time.time(), redacteur=redacteur, relecteur=relecteur, verdict=verdict, points=points,
                   duree=round(time.time() - debut, 1))
    return {"reponse": final, "redacteur": redacteur, "relecteur": relecteur, "verdict": verdict, "points": points}


def intercepter(question: str):
    """Branché sur INTERCEPTEURS_QUESTION : répond à la place du tour normal quand il faut délibérer."""
    mode = doit_deliberer(question)
    if not mode or not _core.ia_disponible():
        return None
    try:
        hist = getattr(getattr(_core, "_local_lecteur", None), "historique", None)     # (discussion du téléphone)
        r = deliberer(question, hist if hist is not None else getattr(_core, "historique_conversation", []))
    except Exception:
        _core.logger.exception("Conseil de modèles impossible : réponse normale.")
        return None
    nom = lambda m: str(m).split(":", 1)[-1].split("/")[-1]
    if not r["relecteur"]:
        note = "(relecture indisponible pour l'instant)"
    elif r["verdict"] == "ok":
        note = f"(relu par {nom(r['relecteur'])} : rien à corriger)"
    else:
        note = f"(relu par {nom(r['relecteur'])}, {len(r['points'])} correction{'s' if len(r['points']) > 1 else ''} appliquée{'s' if len(r['points']) > 1 else ''})"
    return f"{r['reponse']}\n\n{note}"


def etat() -> dict:
    return {"auto": bool(_core.CONFIG.get("conseil_auto", False)), "seuil": float(_core.CONFIG.get("conseil_seuil", 0.6)),
            "relecteur": critique_modele() if _core.ia_disponible() else "", "dernier": dict(DERNIER)}


def regler(cle: str, valeur=None) -> dict:
    if cle == "auto":
        _core.CONFIG["conseil_auto"] = bool(valeur)
    else:
        return {"ok": False, "message": "Réglage inconnu."}
    _core.sauvegarder_config()
    return {"ok": True}


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("conseil_auto", False)
    core.CONFIG.setdefault("conseil_seuil", 0.6)
    core.INTERCEPTEURS_QUESTION.append(intercepter)
