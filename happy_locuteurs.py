"""
H.A.P.P.Y. -- RECONNAÎTRE QUI PARLE (empreinte vocale, calculée sur le PC)
===========================================================================
« Happy, apprends ma voix » : tu dis ensuite 3 phrases normales ; HAPPY en tire une empreinte
vocale (une liste de 192 nombres, pas l'enregistrement) pour le profil actif (Réglages › Profils).
« Apprends la voix de Léa » : idem pour le profil « Léa ».

Ensuite, à chaque phrase dite au micro du PC, HAPPY reconnaît la personne et passe tout seul sur
SON profil (sa mémoire, son prénom). Une voix inconnue garde le profil en cours ; en option
(« mode invité »), elle n'a alors droit qu'aux actions permises depuis le téléphone.

    * modèle TitaNet small (NVIDIA NeMo, licence CC BY 4.0, 40 Mo, téléchargé une fois) via sherpa-onnx ;
    * tout reste sur le PC (~/.happy/voix_profils.json, chiffré par ton compte Windows) ; « oublie ma voix » efface
      l'empreinte, et supprimer un profil efface la sienne ;
    * mesuré sur de vraies voix : la bonne personne obtient 0,72 à 0,84, les autres 0,34 au plus ;
      décision : score ≥ 0,5 ET au moins 0,15 d'avance sur la deuxième personne, sinon « inconnu ».
    * ce n'est PAS une serrure : une voix enregistrée ou imitée peut tromper ce genre de système.
"""
import os
import re
import threading
import time
import unicodedata

import happy_coffre
import happy_telecharge

_core = None
MODELE = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/nemo_en_titanet_small.onnx",
          "ad4a1802485d8b34c722d2a9d04249662f2ece5d28a7a039063ca22f515a789e", 40_257_283)    # adresse, SHA-256, taille
SEUIL, AVANCE = 0.5, 0.15
PHRASES_INSCRIPTION = 3
DUREE_MIN_S = 1.2               # en dessous, la phrase est trop courte pour juger
INCONNU_VALIDITE_S = 20         # « voix inconnue » vaut pour les 20 secondes qui suivent
_verrou = threading.Lock()
_etat = {"extracteur": None, "erreur": "", "inscription": None, "dernier": {"profil": "", "score": 0.0, "t": 0.0, "inconnu": False},
         "telechargement": False, "phrase": {"t": 0.0, "statut": "", "profil": ""}}
PROFIL_PROPRIETAIRE = "principal"   # seule cette voix peut confirmer une action à la voix


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "voix_profils.json")


def _lire() -> dict:
    try:
        d = happy_coffre.lire_json(_chemin())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d: dict):
    if d:
        happy_coffre.ecrire_json(_chemin(), d)
    elif os.path.exists(_chemin()):                     # plus aucune voix : plus de fichier
        os.remove(_chemin())


def connus() -> list:
    """Les profils qui ont une voix enregistrée."""
    return list(_lire())


def effacer(ident: str) -> bool:
    """Efface l'empreinte vocale de ce profil. Faux s'il n'y en avait pas."""
    d = _lire()
    if d.pop(ident or "", None) is None:
        return False
    _ecrire(d)
    if _etat["dernier"].get("profil") == ident:
        _etat["dernier"] = {"profil": "", "score": 0.0, "t": 0.0, "inconnu": False}
    return True


def bibliotheque() -> bool:
    try:
        import sherpa_onnx  # noqa: F401
        return True
    except ImportError:
        return False


def _modele() -> str:
    try:
        return happy_telecharge.obtenir(os.path.join(_core.DOSSIER_DONNEES, "modeles", "titanet_small.onnx"), *MODELE,
                                     avant=lambda: _etat.update(telechargement=True))
    finally:
        _etat["telechargement"] = False


def _extracteur():
    with _verrou:
        if _etat["extracteur"] is None:
            import sherpa_onnx
            cfg = sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=_modele(), num_threads=2)
            _etat["extracteur"] = sherpa_onnx.SpeakerEmbeddingExtractor(cfg)
        return _etat["extracteur"]


def empreinte(audio, taux: int = 16000):
    """audio : tableau float32 (-1..1) mono. Renvoie l'empreinte normalisée (numpy) ou None si trop court."""
    import numpy as np
    audio = np.asarray(audio, dtype=np.float32)
    if len(audio) < DUREE_MIN_S * taux:
        return None
    ex = _extracteur()
    with _verrou:
        flux = ex.create_stream()
        flux.accept_waveform(taux, audio)
        flux.input_finished()
        v = np.array(ex.compute(flux), dtype=np.float32)
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else None


def identifier(e) -> dict:
    """{"profil", "score", "avance", "inconnu"} pour une empreinte."""
    import numpy as np
    scores = sorted(((float(np.dot(e, np.asarray(p["emb"], dtype=np.float32))), ident)
                     for ident, p in _lire().items() if p.get("emb")), reverse=True)
    if not scores:
        return {"profil": "", "score": 0.0, "avance": 0.0, "inconnu": True}
    meilleur, ident = scores[0]
    avance = meilleur - (scores[1][0] if len(scores) > 1 else 0.0)
    connu = meilleur >= SEUIL and (len(scores) == 1 or avance >= AVANCE)
    return {"profil": ident if connu else "", "score": round(meilleur, 3), "avance": round(avance, 3), "inconnu": not connu}


# ------------------------------------------------------------ appelé pour chaque phrase dite au micro du PC
def observer(audio, taux: int = 16000):
    """Inscription en cours -> on garde la phrase ; sinon -> on reconnaît et on change de profil si besoin."""
    # Chaque phrase laisse une trace, même trop courte ou en échec : une confirmation ne doit
    # jamais s'appuyer sur l'identification d'une phrase PRÉCÉDENTE (voir confirmation_vocale).
    _etat["phrase"] = {"t": time.time(), "statut": "non analysée", "profil": ""}
    if not bibliotheque() or not (_etat["inscription"] or (_core.CONFIG.get("locuteurs_actif", True) and _lire())):
        return
    try:
        e = empreinte(audio, taux)
    except Exception as ex:
        _etat["erreur"] = str(ex)[:160]
        _etat["phrase"]["statut"] = "erreur"
        _core.logger.warning("Reconnaissance de la voix indisponible : %s", ex)
        return
    if e is None:
        _etat["phrase"]["statut"] = "trop courte"
        return
    ins = _etat["inscription"]
    if ins:
        ins["empreintes"].append(e)
        reste = PHRASES_INSCRIPTION - len(ins["empreintes"])
        # cette phrase servait à l'inscription : elle ne doit pas partir à l'IA (voir traiter_reflexe)
        _etat["consommer"] = (_terminer_inscription() if reste <= 0 else
                              f"Phrase {len(ins['empreintes'])} sur {PHRASES_INSCRIPTION} retenue. Encore {reste}.")
        return
    r = identifier(e)
    _etat["dernier"] = {**r, "t": time.time()}
    _etat["phrase"].update(statut="inconnue" if r["inconnu"] else "reconnue", profil=r["profil"])
    profils = getattr(_core, "_profils", None)
    if r["profil"] and profils is not None and profils.actif_id() != r["profil"]:
        ok, _msg = profils.activer(r["profil"])
        if ok:
            p = profils.trouver(r["profil"]) or {}
            _core.notifier(f"Voix reconnue : profil « {p.get('nom', r['profil'])} ».", "info")


def _terminer_inscription():
    import numpy as np
    ins, _etat["inscription"] = _etat["inscription"], None
    m = np.mean(np.stack(ins["empreintes"]), axis=0)
    m = m / float(np.linalg.norm(m))
    d = _lire()
    d[ins["profil"]] = {"emb": [round(float(x), 6) for x in m], "n": len(ins["empreintes"]), "t": time.time()}
    _ecrire(d)
    nom = ins.get("nom") or ins["profil"]
    _core.notifier(f"Empreinte vocale enregistrée pour « {nom} ».", "info")
    return "C'est bon, je reconnaîtrai ta voix." if nom == "toi" else f"C'est bon, je reconnaîtrai la voix de {nom}."


def apprendre(profil: str = "") -> str:
    if not bibliotheque():
        return "Il manque la bibliothèque sherpa-onnx : relance build_exe.bat."
    profils = getattr(_core, "_profils", None)
    if profil and profils is not None:
        p = profils.trouver_par_nom(profil)
        if not p:
            return f"Je ne connais pas de profil « {profil} ». Crée-le d'abord dans Réglages › Profils."
    else:
        p = profils.trouver(profils.actif_id()) if profils is not None else {"id": "principal", "nom": "toi"}
    qui = p.get("prenom") or ("toi" if p["id"] == "principal" else p.get("nom"))
    _etat["inscription"] = {"profil": p["id"], "nom": qui, "empreintes": [], "debut": time.time()}
    threading.Thread(target=_extracteur, daemon=True).start()          # modèle prêt (téléchargé si besoin) pendant que tu parles
    return ("D'accord. Dis-moi maintenant trois phrases, normalement, l'une après l'autre "
            "(par exemple ce que tu as fait aujourd'hui). " + ("Je retiens ta voix." if qui == "toi" else f"Je retiens la voix de {qui}."))


def oublier(profil: str = "") -> str:
    profils = getattr(_core, "_profils", None)
    ident = (profils.trouver_par_nom(profil) or {}).get("id") if (profil and profils) else (profils.actif_id() if profils else "principal")
    return "Empreinte vocale effacée." if effacer(ident) else "Je n'avais pas d'empreinte vocale pour ce profil."


def voix_inconnue_recente() -> bool:
    """Vrai si la dernière phrase dite au micro (il y a moins de 20 s) venait d'une voix inconnue,
    alors que des voix sont enregistrées et que le « mode invité » est activé."""
    d = _etat["dernier"]
    return bool(_core.CONFIG.get("locuteurs_invite", False) and d.get("inconnu") and _lire()
                and time.time() - d.get("t", 0) < INCONNU_VALIDITE_S)


def protection_active() -> bool:
    """La confirmation à la voix est vérifiée dès qu'une voix est enregistrée et que la reconnaissance est active."""
    return bool(_core.CONFIG.get("locuteurs_actif", True) and _lire())


def phrase_etrangere() -> bool:
    """Vrai si la phrase qu'on vient d'entendre vient d'une voix INCONNUE, alors que des voix sont enregistrées
    et que « n'écouter que les voix connues » est actif. En veille et en conversation continue, HAPPY l'ignore
    (un prof, la télé, les gens autour). Phrase trop courte, non analysée ou voix d'un autre profil : on garde."""
    if not (_core.CONFIG.get("ecoute_voix_connues", True) and protection_active()):
        return False
    p = _etat["phrase"]
    return time.time() - p.get("t", 0) < 5 and p.get("statut") == "inconnue"


def confirmation_vocale() -> str:
    """Appelé pour un « oui » DIT AU MICRO. Renvoie "" si la phrase vient bien de la voix du propriétaire,
    sinon la raison du refus. Sans voix enregistrée, rien ne peut être vérifié : on laisse passer."""
    if not protection_active():
        return ""
    p = _etat["phrase"]
    if time.time() - p.get("t", 0) > 5:
        return ("Je n'ai pas pu vérifier ta voix sur cette phrase (reconnaissance indisponible). "
                "Confirme au clavier ou avec le bouton de l'interface.")
    statut = p.get("statut")
    if statut == "reconnue" and p.get("profil") == PROFIL_PROPRIETAIRE:
        return ""
    if statut == "trop courte":
        return ("Ta réponse était trop courte pour que je reconnaisse ta voix. "
                "Redis-la en une phrase, par exemple « oui, c'est bon, tu peux y aller ».")
    if statut == "reconnue":
        return "Seule la voix du propriétaire peut confirmer une action. Rien n'a été lancé."
    if statut == "inconnue":
        return ("Je ne reconnais pas cette voix : je ne prends ni « oui », ni « lance », ni « envoie » d'une voix inconnue. "
                "Rien n'a été lancé.")
    return ("Je n'ai pas pu vérifier ta voix sur cette phrase. "
            "Confirme au clavier ou avec le bouton de l'interface.")


_RE_APPRENDRE = re.compile(r"\b(?:apprends|enregistre|memorise|retiens)(?: bien)? (?:ma voix|la voix de ([a-z' -]{2,30}))\b")
_RE_OUBLIER = re.compile(r"\b(?:oublie|efface|supprime) (?:ma voix|la voix de ([a-z' -]{2,30}))\b")
_RE_QUI = re.compile(r"\b(?:qui (?:suis[- ]je|est en train de (?:te )?parler|parle)|tu (?:me )?reconnais)\b")


def traiter_reflexe(t: str, original: str = ""):
    consomme = _etat.pop("consommer", None)
    if consomme:                         # phrase d'inscription : on ne la traite pas comme une demande
        return consomme
    n = _norm(original or t)
    m = _RE_APPRENDRE.search(n)
    if m:
        return apprendre((m.group(1) or "").strip())
    m = _RE_OUBLIER.search(n)
    if m:
        return oublier((m.group(1) or "").strip())
    if _RE_QUI.search(n):
        d, profils = _etat["dernier"], getattr(_core, "_profils", None)
        if not _lire():
            return "Je n'ai encore aucune voix enregistrée. Dis « apprends ma voix »."
        if time.time() - d.get("t", 0) > 60:
            return "Parle-moi au micro du PC, et je te dirai si je te reconnais."
        if d.get("inconnu"):
            return f"Je ne reconnais pas cette voix (ressemblance {d.get('score', 0):.2f})."
        p = (profils.trouver(d["profil"]) if profils else None) or {}
        return f"Tu es {p.get('prenom') or p.get('nom') or d['profil']} (ressemblance {d.get('score', 0):.2f})."
    return None


def etat() -> dict:
    profils = getattr(_core, "_profils", None)
    d = _lire()
    noms = {p["id"]: p.get("nom") for p in (profils.tous() if profils else [])}
    ins = _etat["inscription"]
    return {"bibliotheque": bibliotheque(), "actif": bool(_core.CONFIG.get("locuteurs_actif", True)),
            "invite": bool(_core.CONFIG.get("locuteurs_invite", False)),
            "voix_connues": bool(_core.CONFIG.get("ecoute_voix_connues", True)),
            "voix": [{"id": k, "nom": noms.get(k, k), "phrases": v.get("n", 0)} for k, v in d.items()],
            "inscription": {"nom": ins.get("nom"), "phrases": len(ins["empreintes"])} if ins else None,
            "dernier": {k: _etat["dernier"].get(k) for k in ("profil", "score", "inconnu", "t")},
            "protection_confirmations": protection_active(),
            "telechargement": _etat["telechargement"], "erreur": _etat["erreur"]}


def regler(cle: str, valeur=None) -> dict:
    if cle in ("actif", "invite"):
        _core.CONFIG["locuteurs_" + cle] = bool(valeur)
        _core.sauvegarder_config()
    elif cle == "voix_connues":
        _core.CONFIG["ecoute_voix_connues"] = bool(valeur)
        _core.sauvegarder_config()
    elif cle == "apprendre":
        apprendre(str(valeur or ""))
    elif cle == "oublier":
        effacer(str(valeur or ""))
    elif cle == "annuler":
        _etat["inscription"] = None
    return etat()


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.CONFIG.setdefault("locuteurs_actif", True)
    core.CONFIG.setdefault("locuteurs_invite", False)
    happy_coffre.proteger(_chemin())                    # empreintes d'avant la 10.1, encore en clair
    if getattr(core, "_profils", None) is not None:
        core._profils.oublier_disparus(sys.modules[__name__])
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
