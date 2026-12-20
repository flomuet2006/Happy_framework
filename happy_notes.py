"""
H.A.P.P.Y. -- NOTES DE COURS, RÉSUMÉS DE VIDÉOS YOUTUBE
=========================================================
    * « Happy, prends des notes du cours de réseaux » : HAPPY enregistre le micro du PC, transcrit
      au fur et à mesure (Whisper SUR LE PC si installé, sinon en ligne chez Groq), et à
      « arrête les notes » il écrit une FICHE DE RÉVISION (notions, définitions, exemples, questions)
      dans Documents › HAPPY › Notes de cours. La fiche est aussi copiée dans « À retenir » : ensuite,
      « c'était quoi la définition de l'encapsulation du cours de mardi ? » marche.
    * « Résume cette vidéo https://youtu.be/… » : HAPPY lit les sous-titres de la vidéo (sans la
      télécharger) et en fait un résumé, ou une fiche.

Vie privée : enregistre seulement avec l'accord du professeur (et des autres personnes enregistrées).
L'audio est effacé une fois transcrit (réglable), seul le texte est gardé.
"""
import datetime
import os
import re
import threading
import time
import unicodedata
import wave

_core = None
SEGMENT_S = 180                  # l'audio est transcrit par morceaux de 3 minutes
DUREE_MAX_S = 4 * 3600           # sécurité : 4 h d'enregistrement au plus
_session = {}                    # séance en cours
_verrou = threading.Lock()
_RE_YOUTUBE = re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})")


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def dossier() -> str:
    d = os.path.join(__import__("happy_chemins").dossier_documents(), "Notes de cours")
    os.makedirs(d, exist_ok=True)
    return d


def _nom_fichier(texte: str) -> str:
    t = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", str(texte or "")).strip()
    return re.sub(r"\s+", " ", t)[:60] or "cours"


# ============================================================
# ENREGISTREMENT + TRANSCRIPTION
# ============================================================
def _transcrire_fichier(chemin: str) -> str:
    ec = getattr(_core, "_ecoute", None)
    if ec is not None and ec.active():
        try:
            return ec.transcrire(chemin)
        except Exception as e:
            _core.logger.warning("Notes : Whisper local en échec (%s), transcription en ligne.", str(e)[:120])
    with open(chemin, "rb") as f:
        return _core.transcrire_audio(f.read(), "audio/wav")


def _transcripteur(s: dict):
    """Transcrit les morceaux d'audio au fur et à mesure qu'ils sont prêts."""
    while True:
        try:
            chemin = s["file"].pop(0)
        except IndexError:
            if s["fini"].is_set():
                break
            time.sleep(1)
            continue
        try:
            texte = (_transcrire_fichier(chemin) or "").strip()
        except Exception as e:
            texte = ""
            s["erreurs"] += 1
            _core.logger.warning("Notes : morceau non transcrit (%s).", str(e)[:120])
        if texte:
            minute = int(s["morceaux_faits"] * SEGMENT_S / 60)
            with open(s["texte"], "a", encoding="utf-8") as f:
                f.write(f"[{minute:02d} min] {texte}\n\n")
        s["morceaux_faits"] += 1
        if not _core.CONFIG.get("notes_garder_audio", False):
            try:
                os.remove(chemin)
            except OSError:
                pass
    s["transcrit"].set()


def _enregistreur(s: dict):
    import numpy as np
    debut = time.time()
    tampon, n = [], 0

    def vider():
        nonlocal tampon, n
        if not tampon:
            return
        chemin = os.path.join(s["audio"], f"morceau-{n:03d}.wav")
        with wave.open(chemin, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"".join(tampon))
        s["file"].append(chemin)
        tampon, n = [], n + 1

    try:
        with _core._ouvrir_micro(sample_rate=16000, chunk_size=1600) as source:
            while not s["arret"].is_set() and time.time() - debut < DUREE_MAX_S:
                bloc = source.stream.read(1600)
                tampon.append(bloc)
                s["niveau"] = float(np.abs(np.frombuffer(bloc, dtype=np.int16)).mean())
                if len(tampon) * 0.1 >= SEGMENT_S:
                    vider()
    except Exception as e:
        s["message"] = f"Micro indisponible : {str(e)[:100]}"
        _core.logger.exception("Notes de cours : enregistrement interrompu.")
    vider()
    s["fini"].set()


def demarrer(sujet: str = "") -> str:
    with _verrou:
        if _session.get("actif"):
            return f"Je prends déjà des notes ({_session['sujet']}) depuis {int((time.time() - _session['debut']) / 60)} minutes."
        if not getattr(_core, "VOIX_DISPONIBLE", False):
            return "Le micro n'est pas disponible sur ce PC."
        sujet = re.sub(r"\s+", " ", str(sujet or "")).strip(" .")[:60] or "cours"
        rep = os.path.join(dossier(), f"{datetime.datetime.now():%Y-%m-%d %Hh%M} - {_nom_fichier(sujet)}")
        os.makedirs(os.path.join(rep, "audio"), exist_ok=True)
        _session.clear()
        _session.update(actif=True, sujet=sujet, debut=time.time(), dossier=rep, audio=os.path.join(rep, "audio"),
                        texte=os.path.join(rep, "transcription.txt"), file=[], morceaux_faits=0, erreurs=0,
                        arret=threading.Event(), fini=threading.Event(), transcrit=threading.Event(), niveau=0.0, message="")
        open(_session["texte"], "w", encoding="utf-8").write(f"Cours : {sujet} — {datetime.datetime.now():%d/%m/%Y %H:%M}\n\n")
        threading.Thread(target=_enregistreur, args=(_session,), daemon=True, name="jarvis-notes-micro").start()
        threading.Thread(target=_transcripteur, args=(_session,), daemon=True, name="jarvis-notes-texte").start()
    local = getattr(_core, "_ecoute", None) is not None and _core._ecoute.active()
    return (f"C'est parti, je prends des notes{'' if sujet == 'cours' else ' sur ' + sujet}. "
            + ("La transcription se fait sur ce PC. " if local else "La transcription passe par Groq (Whisper en ligne). ")
            + "Dis « arrête les notes » à la fin du cours.")


def arreter() -> str:
    with _verrou:
        s = dict(_session) if _session.get("actif") else None
        if s:
            _session["actif"] = False
    if not s:
        return "Je ne suis pas en train de prendre des notes."
    s["arret"].set()
    duree = int((time.time() - s["debut"]) / 60)
    threading.Thread(target=_finaliser, args=(s,), daemon=True, name="jarvis-notes-fiche").start()
    return f"Enregistrement arrêté après {duree} minute(s). Je termine la transcription et je prépare la fiche : je te préviens quand c'est prêt."


def _finaliser(s: dict):
    s["fini"].wait(30)
    s["transcrit"].wait(3600)
    try:
        transcription = open(s["texte"], encoding="utf-8").read()
    except OSError:
        transcription = ""
    if len(transcription.split()) < 40:
        _signaler(f"Notes de cours : presque rien n'a été entendu ({s['sujet']}). Le micro était-il assez près ?")
        return
    fiche = faire_fiche(transcription, s["sujet"], "transcription d'un cours enregistré (erreurs de reconnaissance possibles)")
    chemin = os.path.join(s["dossier"], f"Fiche - {_nom_fichier(s['sujet'])}.md")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(fiche)
    _vers_a_retenir(chemin, s["sujet"])
    if not _core.CONFIG.get("notes_garder_audio", False):
        try:
            os.rmdir(s["audio"])
        except OSError:
            pass
    _signaler(f"Ta fiche « {s['sujet']} » est prête : Documents › HAPPY › Notes de cours.")


def faire_fiche(texte: str, sujet: str, nature: str) -> str:
    """Fiche de révision à partir d'un long texte (transcription de cours, sous-titres de vidéo)."""
    import happy_code as JC
    doc = {"id": "n1", "nom": f"{sujet}.txt", "texte": texte, "pages": 0, "format": "txt", "avertissement": ""}
    consigne = (f"Voici la {nature} « {sujet} ». Fais-en une FICHE DE RÉVISION en Markdown : un titre, "
                "un résumé en 3 phrases, les notions clés avec leurs définitions, les exemples donnés, "
                "un tableau ou un diagramme si c'est utile, puis 5 questions de révision avec leurs réponses. "
                "Corrige au passage les mots mal reconnus quand le sens est évident ; ne rajoute pas de notions absentes.")
    fiche = JC.repondre_documents(consigne, [], [doc])
    fiche = re.sub(r"\n\n---\n\*📄 Lu pour cette réponse.*$", "", fiche, flags=re.S)
    return f"{fiche}\n\n---\n*Fiche faite par HAPPY le {datetime.datetime.now():%d/%m/%Y à %H:%M}.*\n"


def _vers_a_retenir(chemin: str, sujet: str):
    """Copie la fiche dans « À retenir » : HAPPY la connaît ensuite pour toutes tes questions."""
    con = getattr(_core, "_connaissances", None)
    if con is None or not _core.CONFIG.get("notes_vers_a_retenir", True):
        return
    try:
        cible = os.path.join(con.dossier(), "Cours")
        os.makedirs(cible, exist_ok=True)
        with open(chemin, encoding="utf-8") as f, open(os.path.join(cible, os.path.basename(chemin)), "w", encoding="utf-8") as g:
            g.write(f.read())
        con.actualiser(force=True)
    except Exception:
        _core.logger.exception("Notes : copie dans « À retenir » impossible.")


def _signaler(texte: str):
    try:
        _core.notifier(texte, "info")
    except Exception:
        pass
    if hasattr(_core, "pousser_alerte"):
        _core.pousser_alerte(texte)


# ============================================================
# VIDÉOS YOUTUBE (sous-titres)
# ============================================================
def sous_titres(url: str) -> tuple:
    """(titre ou identifiant, texte des sous-titres). Lève une exception claire en cas d'échec."""
    m = _RE_YOUTUBE.search(str(url or ""))
    if not m:
        raise ValueError("Ce n'est pas un lien YouTube.")
    ident = m.group(1)
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        raise RuntimeError("Il manque la bibliothèque youtube-transcript-api : relance build_exe.bat.")
    try:
        morceaux = YouTubeTranscriptApi().fetch(ident, languages=["fr", "fr-FR", "en", "en-US", "es", "de"])
    except Exception as e:
        nom = type(e).__name__
        if "Disabled" in nom or "NoTranscript" in nom:
            raise RuntimeError("Cette vidéo n'a pas de sous-titres : je ne peux pas la résumer.")
        if "Unavailable" in nom:
            raise RuntimeError("Vidéo introuvable ou privée.")
        raise RuntimeError(f"YouTube ne répond pas ({nom}).")
    lignes, minute = [], -1
    for p in morceaux:
        texte = (getattr(p, "text", None) or (p.get("text") if isinstance(p, dict) else "") or "").replace("\n", " ").strip()
        debut = getattr(p, "start", None) if not isinstance(p, dict) else p.get("start")
        if debut is not None and int(debut // 60) > minute:
            minute = int(debut // 60)
            lignes.append(f"\n[{minute:02d} min]")
        if texte and texte not in ("[Music]", "[Musique]"):
            lignes.append(texte)
    return ident, " ".join(lignes).strip()


def resumer_video(url: str, fiche: bool = False) -> str:
    """Outil : résumé (ou fiche de révision) d'une vidéo YouTube, d'après ses sous-titres."""
    try:
        ident, texte = sous_titres(url)
    except Exception as e:
        return str(e)
    if len(texte.split()) < 30:
        return "Les sous-titres de cette vidéo sont trop courts pour en faire un résumé."
    if fiche:
        contenu = faire_fiche(texte, f"vidéo {ident}", "transcription (sous-titres) d'une vidéo YouTube")
        chemin = os.path.join(dossier(), f"Fiche vidéo {ident}.md")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(contenu)
        _vers_a_retenir(chemin, ident)
        return contenu + "\n\n*Fiche enregistrée dans Documents › HAPPY › Notes de cours.*"
    import happy_code as JC
    doc = {"id": "v1", "nom": f"sous-titres {ident}.txt", "texte": texte, "pages": 0, "format": "txt", "avertissement": ""}
    reponse = JC.repondre_documents("Résume cette vidéo d'après ses sous-titres : l'idée générale en 2 phrases, puis les "
                                    "points importants (avec la minute entre crochets), puis ce qu'il faut en retenir.", [], [doc])
    return re.sub(r"\n\n---\n\*📄 Lu pour cette réponse.*$", "", reponse, flags=re.S)


# ============================================================
# VOIX, RÉGLAGES, BRANCHEMENT
# ============================================================
_RE_DEBUT = re.compile(r"\b(?:prends?|prendre|commence|lance|demarre)(?: les| des| mes)? notes(?: de cours| du cours)?(?: (?:sur|de|du|pour) (?:le |la |l'|les )?(.+))?$"
                       r"|\b(?:enregistre|commence a enregistrer)(?: le| mon| ce)? cours(?: (?:de|d'|sur|du) ?(.+))?$")
_RE_FIN = re.compile(r"\b(?:arrete|stoppe|termine|finis?|coupe)(?: les| la prise de)? (?:notes|l'enregistrement du cours|enregistrement)\b|\bfin du cours\b")


def traiter_reflexe(t: str, original: str = ""):
    n = _norm(original or t).strip(" .!?")
    if _RE_FIN.search(n):
        return arreter() if _session.get("actif") else None
    m = _RE_DEBUT.search(n)
    if m:
        brut = (original or t).strip(" .!?")
        sujet = m.group(1) or m.group(2) or ""
        if sujet:   # on reprend le sujet tel que tu l'as dit (avec accents)
            sujet = brut[-len(sujet):] if len(brut) >= len(sujet) else sujet
        return demarrer(sujet)
    return None


def etat() -> dict:
    s = _session
    return {"actif": bool(s.get("actif")), "sujet": s.get("sujet", ""),
            "minutes": int((time.time() - s["debut"]) / 60) if s.get("actif") else 0,
            "morceaux": s.get("morceaux_faits", 0), "message": s.get("message", ""),
            "garder_audio": bool(_core.CONFIG.get("notes_garder_audio", False)),
            "vers_a_retenir": bool(_core.CONFIG.get("notes_vers_a_retenir", True))}


def regler(cle: str, valeur) -> dict:
    if cle == "demarrer":
        demarrer(str(valeur or ""))
    elif cle == "arreter":
        arreter()
    elif cle in ("garder_audio", "vers_a_retenir"):
        _core.CONFIG["notes_" + cle] = bool(valeur)
        _core.sauvegarder_config()
    elif cle == "ouvrir":
        try:
            import happy_os
            happy_os.ouvrir(dossier())
        except OSError:
            pass
    return etat()


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.CONFIG.setdefault("notes_garder_audio", False)
    core.CONFIG.setdefault("notes_vers_a_retenir", True)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
    core.OUTILS_DISPONIBLES["resumer_video"] = lambda url="", fiche=False, **_: resumer_video(url, bool(fiche))
    if "resumer_video" not in {t["function"]["name"] for t in core.TOOLS}:
        core.TOOLS.append({"type": "function", "function": {
            "name": "resumer_video",
            "description": "Résume une vidéo YouTube d'après ses sous-titres (ou en fait une fiche de révision enregistrée).",
            "parameters": {"type": "object", "properties": {
                "url": {"type": "string", "description": "Lien de la vidéo YouTube."},
                "fiche": {"type": "boolean", "description": "true = fiche de révision complète enregistrée dans les notes."}},
                "required": ["url"]}}})
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"youtu\.?be|vid[ée]o", {"resumer_video"}))
