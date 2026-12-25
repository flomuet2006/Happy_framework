"""H.A.P.P.Y. 10.2 -- LA SCÈNE DE L'ATELIER ET LA PRÉSENTATION

    « Happy, t'es là ? »                                    l'atelier holographique s'allume ;
    « Ouvre un nouveau projet, appelle-le Mark 2 »          un vrai projet est créé, son armure 3D se matérialise ;
    « Je le garde secret, sur ce PC uniquement ? » -> oui   HAPPY refusera de le publier sur GitHub (.happyprive) ;
    « Présente-toi »                                        HAPPY se présente à l'écran, avec sa voix d'homme.

Ce module dit les phrases et donne les étapes ; web/holo-scene.js et web/holo-presentation.js les dessinent.
Rien n'est annoncé que HAPPY ne sache faire, et les vignettes de la présentation portent la mention « Exemple ».
"""
import hashlib
import os
import re
import threading
import time
import unicodedata
import wave

import happy_film
import happy_musique

_core = None
_attente = {"quoi": "", "t": 0.0, "projet": None, "brut": ""}      # la question que HAPPY vient de poser : "nom" ou "secret"
ATTENTE_S = 45                                         # au-delà, ta phrase n'est plus une réponse
_spectacle = {"en_cours": False, "stop": threading.Event()}
LIGNES_CODE = 95_000                                   # écrites pour HAPPY, sans les bibliothèques : t_scene recompte

# les modèles 3D livrés avec HAPPY qu'un projet peut faire apparaître
MODELES = {"mark2": ("Mark 2", "Iron Man Mark II"), "mark7": ("Mark 7", "Iron Man Mark VII")}


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("œ", "oe"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]+", " ", t.replace("’", "'"))).strip()
    return re.sub(r"^(?:(?:hey|dis|ok) )?(?:jarvis|kairo|happy)\b ?", "", re.sub(r" (?:jarvis|kairo|happy)$", "", t)).strip()


# ============================================================
# L'HOLOGRAMME
# ============================================================
def _holo():
    return vars(_core).get("_hologramme")


def _evt(**d):
    if hasattr(_core, "evenement_interface"):
        _core.evenement_interface("holo_cmd", **d)


def _son() -> bool:
    return not _core.VOIX_COUPEE.is_set()


def _ouvrir_puis(scene: str, suite, delai: float = 14.0):
    """Ouvre l'hologramme s'il le faut, attend que sa page écoute, puis appelle suite(déjà_ouvert)."""
    h = _holo()
    if h is None:
        return
    if h.page_prete():
        suite(True)
        return

    def tache():
        h.demander_scene(scene, _son())
        h.ouvrir(True)
        limite = time.time() + delai
        while time.time() < limite and not h.page_prete():
            time.sleep(0.05)
        if h.page_prete():
            suite(False)
    threading.Thread(target=tache, daemon=True, name="jarvis-scene").start()


# ============================================================
# SCÈNE 1 : « T'ES LÀ ? », PUIS LE PROJET
# ============================================================
_RE_LA = re.compile(r"^(?:(?:et|eh|alors|bon|salut|coucou) )?(?:t'es|tu es|es[ -]?tu|t es) (?:la|reveille|debout|en ligne|pret)(?: (?:mon grand|mec|vieux))?$")
_OUVRE = r"(?:ouvre|cree|creer|demarre|lance|commence|fais|prepare)(?: moi)?"
_NOMME = r"(?:(?:et )?(?:appelle|nomme|indexe|intitule|enregistre)(?: |-)(?:le|la)|(?:qui s'appelle|appele|nomme|intitule)|(?:sous le nom(?: de)?)|(?:du nom de))"
_RE_NOUVEAU = re.compile(r"^(?:j'aimerais |je veux |je voudrais |on )?(?:ouvrir|" + _OUVRE + r")? ?(?:un )?nouveau (?:dossier de )?projet(?: " + _NOMME + r"(?: comme)? (?P<nom>.+))?$")
_RE_PROJET = re.compile(r"^(?:" + _OUVRE + r"|reprends|montre(?: moi)?|affiche) (?:le |mon |un )?projet(?: " + _NOMME + r")? (?P<nom>.+)$")
_RE_NOM_SEUL = re.compile(r"^(?:" + _NOMME + r"(?: comme)? )?(?P<nom>.+)$")
# « Mark 2 » tel que la reconnaissance vocale l'écrit : Marc 2, marque deux, mark ii, mark two, marc de…
_RE_MARK = re.compile(r"^(?:le |la |l'armure |iron ?man )?(?:mark|marc|marque|marks|mac|marck)[ -]?(?P<n>2|ii|deux|de|d'eux|two|to|7|vii|sept|cet|cette|seven)$")
_RE_SECRET = re.compile(r"\b(?:secret|prive|serveur prive|(?:sur )?(?:ce|mon) (?:pc|ordi|ordinateur)|mauvaises mains|entre nous|garde[ -]le)\b")
_RE_OUI = re.compile(r"^(?:oui|ouais|yes|ok|okay|d'accord|vas y|exactement|bien sur|absolument|affirmatif|evidemment|s'il te plait|je prefere)\b")
_RE_NON = re.compile(r"^(?:non|nan|pas la peine|pas besoin|c'est pas la peine|laisse)\b")


def modele_du_nom(nom: str) -> str:
    """« Marc deux » -> "mark2" ; "" si ce nom n'a pas de modèle 3D."""
    m = _RE_MARK.match(_norm(nom))
    return "" if m is None else "mark7" if m.group("n") in ("7", "vii", "sept", "cet", "cette", "seven") else "mark2"


def _allumer() -> str:
    h = _holo()
    if h is None:
        return ""
    _ouvrir_puis("allumage", lambda deja: deja and _evt(cmd="allumage", son=_son()))
    return f"Pour toi{_core.interpellation()}, toujours."


def _projets():
    return vars(_core).get("_projets")


def _chemin_prive(projet: dict) -> str:
    return os.path.join(projet["chemin"], ".happyprive")


def est_secret(projet: dict) -> bool:
    try:
        with open(_chemin_prive(projet), encoding="utf-8") as f:
            return any(ligne.strip() in ("*", "**") for ligne in f)
    except OSError:
        return False


def _garder_secret(projet: dict) -> bool:
    """« ** » dans .happyprive : le GitHub Manager ne publie rien de ce dossier, même si on le lui demande."""
    if est_secret(projet):
        return True
    try:
        chemin = _chemin_prive(projet)
        vide = not os.path.exists(chemin) or not os.path.getsize(chemin)
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(("" if vide else "\n") + "# Projet secret : HAPPY n'en publie rien. Efface la ligne « ** » pour changer d'avis.\n**\n")
        return True
    except OSError:
        _core.logger.exception("Scène : .happyprive")
        return False


def _ouvrir_projet(cle: str) -> str:
    """Crée le projet (ou rouvre celui qui existe déjà), puis fait apparaître son modèle dans l'atelier."""
    module, (nom, modele_nom) = _projets(), MODELES[cle]
    if module is None or _holo() is None:
        return ""
    connu = next((p for p in module._lire() if modele_du_nom(p["nom"]) == cle and os.path.isdir(p["chemin"])), None)
    if connu is None:
        dossier = os.path.join(module.racine(), nom)
        r = module.regler("ajouter", dossier) if os.path.isdir(dossier) else module.creer(nom)
        nouveau = not r.get("ok") or "créé" in r["message"]
    else:
        r, nouveau = module.regler("ouvrir", connu["id"]), False
    if not r.get("ok"):
        return r["message"]
    projet = next((p for p in module._lire() if module._meme(p["chemin"], r["dossier"])), None)
    if projet is None:
        return ""
    secret = est_secret(projet)
    mains = bool(_core.CONFIG.get("holo_mains_auto"))
    _ouvrir_puis("allumage", lambda deja: _evt(
        cmd="projet", nom=projet["nom"], nouveau=nouveau, modele=cle, modele_nom=modele_nom, secret=True if secret else None,
        dossier=_dossier_court(projet["chemin"]), mains=mains))
    aide = "" if mains else " Pour le prendre en main, dis « active les mains »."
    if secret:
        _attente["quoi"] = ""
        return f"Projet {nom} ouvert{_core.interpellation()}. Il reste secret.{aide}"
    _attente.update(quoi="secret", t=time.time(), projet=projet)
    debut = f"Projet {nom} créé." if nouveau else f"Projet {nom} ouvert."
    return f"{debut} Je le garde secret{_core.interpellation()}, sur ce PC uniquement ?"


def _dossier_court(chemin: str) -> str:
    morceaux = os.path.normpath(chemin).split(os.sep)
    return " › ".join(morceaux[-3:])


_RE_AVANT_NOM = re.compile(r"^.*?\b(?:appel+e|nomme|indexe|intitule|enregistre)(?:[- ]l[ea])?(?: comme)?\b[\s,:«\"]*", re.I)


def _creer_simple(phrase: str) -> str:
    """Un projet sans modèle 3D : créé comme depuis la page Projets, avec le nom tel que tu l'as dit."""
    nom = _RE_AVANT_NOM.sub("", phrase).strip(" .!?»\"")
    r = _projets().creer(nom[:1].upper() + nom[1:])
    if r["ok"]:
        _core.evenement_interface("projets", vue="fichiers")
    return r["message"]


def _repondre(n: str):
    """Ta réponse à la question que HAPPY vient de poser ; None si la phrase parle d'autre chose."""
    quoi, projet = _attente["quoi"], _attente["projet"]
    _attente["quoi"] = ""
    if time.time() - _attente["t"] > ATTENTE_S:
        return None
    if quoi == "nom":
        m = _RE_NOM_SEUL.match(n)
        cle = modele_du_nom(m.group("nom")) if m else ""
        if cle:
            return _ouvrir_projet(cle)
        if m and len(n.split()) <= 5 and not _RE_NON.match(n) and _projets() is not None:
            return _creer_simple(_attente["brut"])
        return None
    if quoi != "secret" or projet is None:
        return None
    if _RE_NON.match(n) and not _RE_SECRET.search(n):
        _evt(cmd="projet_acces", secret=False)
        return "Très bien. Je le publierai seulement si tu me le demandes."
    if _RE_OUI.match(n) or _RE_SECRET.search(n):
        if not _garder_secret(projet):
            return "Je n'ai pas pu écrire dans le dossier du projet : il n'est pas encore protégé."
        _evt(cmd="projet_acces", secret=True)
        aide = "" if _core.CONFIG.get("holo_mains_auto") else " Dis « active les mains », et il est à toi."
        return f"On travaille sur un projet secret{_core.interpellation()} ? Je n'en publierai rien.{aide}"
    return None


# ============================================================
# SCÈNE 2 : « PRÉSENTE-TOI »
# ============================================================
# (clé, titre, phrase d'exemple, ce que HAPPY dit) ; {nom}, {pour}, {outils} et {lignes} sont remplis au moment de le dire
ETAPES = [
    ("intro", "", "", "Bonsoir. Je m'appelle {nom}, et je travaille{pour}. Laisse-moi te montrer."),
    ("mails", "Tes mails", "Lis mes derniers mails", "Je lis tes mails et je prépare les réponses. Rien ne part sans ton accord."),
    ("cours", "Tes cours", "Fais-moi réviser le réseau", "Je transforme tes cours en fiches et en quiz, et je te fais réviser."),
    ("pc", "Ton PC", "Ouvre Spotify et baisse le son", "J'ouvre tes applis, je range tes fenêtres, je règle le son. À la voix."),
    ("documents", "Tes documents", "Retrouve mon attestation de stage", "Un document perdu ? Je cherche dans ce qu'il y a écrit dedans."),
    ("appli", "Tes applis", "Crée-moi une appli pour suivre mes notes", "Une idée d'appli ? Décris-la. Je l'écris, je l'essaie, et je l'ouvre."),
    ("video", "Tes vidéos", "Fais une vidéo sur la photosynthèse", "Un cours difficile ? J'en fais une vidéo animée, avec la voix."),
    ("github", "Ton GitHub", "Publie mon projet sur GitHub", "Je documente ton code, je vérifie qu'aucun secret n'y traîne, puis je publie. Et seulement si tu me dis oui."),
    ("reseau", "Ton réseau", "Qui est connecté au wifi ?", "Je surveille la maison. Un appareil inconnu sur le wifi ? Je te préviens."),
    ("docteur", "Ton PC en forme", "Analyse mon PC", "Si ton PC ralentit, je cherche pourquoi, et je le répare avec toi."),
    ("telephone", "Dans ta poche", "Rappelle-moi d'appeler Léa à 18 h", "Je te suis aussi sur ton téléphone."),
    ("mains", "Sans un mot", "", "Deux claquements de mains, et j'arrive. Un poing fermé, et je me tais."),
    ("mark2", "Mark 2", "Ouvre un nouveau projet, appelle-le Mark 2", "Et quand tu veux construire quelque chose de grand… on passe à l'atelier."),
    ("fin", "Je suis {nom}", "", "Je suis {nom}. Et ce n'est que le début."),
]
OUVERTURE = 4.2                                                 # secondes de musique avant sa première phrase
PREPARATION = 30.0                                              # au plus : la page charge l'armure et l'atelier derrière le noir, puis dit « prete »
ATELIER_MAX, ATELIER_VU = 15.0, 7.5                             # au plus pour voir l'atelier s'afficher, puis le temps de le regarder
_page = {}                                                      # ce que la page a dit, et quand : "prete", "vue"
DUREE_MINI = {"intro": 5.0, "mark2": 9.0, "fin": 6.5}           # le temps que l'image se montre, même si la phrase est plus courte
_RE_PRESENTE = re.compile(r"^(?:presente[ -]toi|(?:tu peux|peux[ -]tu|vas y) (?:te )?presente[rz]?(?:[ -]toi)?|fais ta presentation|montre (?:moi |nous |leur )?(?:tout )?ce que tu sais faire|presente[ -]toi (?:a|aux|pour) .{2,30})$")


def _fabriquer_voix(texte: str, dossier: str = "") -> str:
    """Le fichier WAV de cette phrase : sa voix d'homme si elle est installée, sinon ta voix habituelle. Gardé pour la prochaine fois."""
    langue = (_core._voix_langue() or {}).get("langue") or "fr"
    st = vars(_core).get("_pocket")
    homme = st is not None and st.parle(langue)
    if not homme and (_core._sans_voix() or not _core._piper_utilisable()):
        return ""
    d = dossier or os.path.join(_core.DOSSIER_DONNEES, "voix", "presentation")
    chemin = os.path.join(d, hashlib.sha1(f"{langue}|{st.signature(langue) if homme else 'piper'}|{texte}".encode()).hexdigest()[:20] + ".wav")
    if os.path.isfile(chemin) and os.path.getsize(chemin) > 1000:
        return chemin
    os.makedirs(d, exist_ok=True)
    partiel = chemin[:-4] + ".part.wav"
    texte = _core._texte_pour_voix(texte)                      # « HAPPY » en majuscules se lit mal : la même écriture qu'en conversation
    ok = (homme and st.synthese_vers(texte, partiel, langue)) or (not homme and _core._synthese_piper_vers(texte, partiel))
    if not ok or not os.path.isfile(partiel):
        return ""
    os.replace(partiel, chemin)
    return chemin


def _duree_wav(chemin: str) -> float:
    try:
        with wave.open(chemin, "rb") as f:
            return f.getnframes() / float(f.getframerate())
    except Exception:
        return 0.0


def etapes() -> list:
    """Les étapes prêtes à dire et à montrer, dans la langue de HAPPY."""
    prenom, dit = _core.prenom_utilisateur(), _core._dans_ma_langue
    champs = {"nom": _core.NOM_ASSISTANT, "pour": f" pour {prenom}" if prenom else " pour toi"}
    r = []
    for cle, titre, phrase, texte in ETAPES:
        heure = time.localtime().tm_hour
        texte = texte.replace("Bonsoir", "Bonjour") if 5 <= heure < 18 else texte
        e = {"cle": cle, "titre": titre.format(**champs), "phrase": phrase, "sous": "", "dit": dit(texte.format(**champs))}
        if cle == "fin":
            lignes = f"{LIGNES_CODE:,}".replace(",", " ")
            e["sous"] = f"{len(_core.TOOLS)} outils · plus de {lignes} lignes de code"
        r.append(e)
    return r


def page_dit(quoi: str, mesures=None):
    """La page de l'hologramme a fini de se préparer ("prete") ou montre l'atelier ("vue"). `mesures` : ce qu'elle a vraiment dessiné."""
    _page[quoi] = time.time()
    _core.logger.info("Présentation, atelier (%s) : %s", quoi, str(mesures)[:600])


def _attendre_page(quoi: str, delai: float) -> bool:
    """Attend que la page le dise. False si tu as dit « stop », ou fermé l'hologramme, entre-temps ; une page muette ne bloque rien."""
    limite = time.time() + delai
    while quoi not in _page and time.time() < limite:
        if _spectacle["stop"].wait(0.05):
            return False
    return not _spectacle["stop"].is_set()


def arreter_presentation():
    _spectacle["stop"].set()
    if _spectacle["en_cours"]:
        _core.arreter_parole()


def _jouer(liste: list, voix: dict, prete: list):
    """Déroule les étapes : l'image part avec la voix, et l'étape suivante attend que les deux aient fini."""
    stop = _spectacle["stop"]
    for n, e in enumerate(liste):
        prete[n].wait(12)                                  # la phrase suivante se fabrique pendant que celle-ci se dit
        if stop.is_set() or _core.ARRET_TOUR.is_set() or not _holo().page_prete():
            return False
        chemin = voix.get(n) or ""
        muet = not chemin or not _son()
        parle = len(e["dit"]) / 15.0 + 0.6 if muet else _duree_wav(chemin)
        duree = max(DUREE_MINI.get(e["cle"], 3.6), parle + 0.45)
        _page.pop("vue", None)
        _evt(cmd="presentation", acte="etape", n=n, duree=round(duree, 2), **e)
        debut = time.time()
        if not muet:
            time.sleep(0.12)
            generation = _core._GENERATION_PAROLE
            _core._noter_parole(e["dit"])
            happy_musique.parle(True)
            with _core.je_parle():
                _core._jouer_fichier_audio(chemin)
            if duree - (time.time() - debut) > 1.2:        # un vrai silence : la musique remonte ; entre deux phrases, elle reste basse
                happy_musique.parle(False)
            if _core._GENERATION_PAROLE != generation:     # « stop », bouton Stop ou nouvelle phrase
                return False
        if e["cle"] == "mark2":                            # sur un PC lent, l'atelier met du temps à paraître : on lui laisse son moment
            if not _attendre_page("vue", ATELIER_MAX):
                return False
            duree = max(duree, _page.get("vue", debut) - debut + ATELIER_VU)
        if stop.wait(max(0.0, duree - (time.time() - debut))):
            return False
    return True


def presenter() -> str:
    h = _holo()
    if h is None or _spectacle["en_cours"]:
        return ""
    stop = _spectacle["stop"]
    stop.clear()
    _spectacle["en_cours"] = True
    liste, voix, fini = etapes(), {}, False
    prete = [threading.Event() for _ in liste]
    ouverte = threading.Event()

    def fabriquer():
        for n, e in enumerate(liste):
            try:
                if not stop.is_set() and _son():
                    voix[n] = _fabriquer_voix(e["dit"])
            except Exception:
                _core.logger.exception("Présentation : voix.")
            prete[n].set()
    threading.Thread(target=fabriquer, daemon=True, name="jarvis-presentation-voix").start()
    son = _son()
    try:
        _core.arreter_parole()
        if son:
            happy_musique.preparer()                       # avant la fenêtre : si Spotify doit s'ouvrir, il reste derrière elle
        if stop.is_set():
            return "Je m'arrête là."
        _ouvrir_puis("presentation", lambda deja: ouverte.set())
        if not ouverte.wait(15):
            return "L'hologramme ne s'est pas ouvert : je ne peux pas me présenter à l'écran."
        _page.clear()
        _evt(cmd="presentation", acte="prepare")
        if not _attendre_page("prete", PREPARATION):
            return "Je m'arrête là."
        prete[0].wait(12)
        musique = happy_musique.lancer() if son else ""
        _evt(cmd="presentation", acte="debut", total=len(liste), musique=musique)
        if stop.wait(OUVERTURE if musique or happy_musique.par_spotify() else 0.6):      # le noyau s'allume sur les premières notes
            return "Je m'arrête là."
        # seuls « stop » et ses cousins coupent la présentation : les bruits de la pièce, une question lancée au public, non
        with _core.surveiller_interruption(bool(getattr(_core._local_lecteur, "vocal", False))):
            fini = _jouer(liste, voix, prete)
    finally:
        stop.set()
        _spectacle["en_cours"] = False
        souci = happy_musique.souci()
        happy_musique.arreter()
        _evt(cmd="presentation", acte="fin")
    if not fini:
        return "Je m'arrête là."
    suite = f"Par quoi on commence{_core.interpellation()} ?"
    return f"{_core._dans_ma_langue(souci)} {_core._dans_ma_langue(suite)}" if souci else suite


def en_cours() -> bool:
    return _spectacle["en_cours"]


# ============================================================
# LES PHRASES
# ============================================================
def traiter_reflexe(t: str, original: str = ""):
    n = _norm(original or t)
    if not n:
        return None
    if _attente["quoi"]:
        _attente["brut"] = re.sub(r"^\W*(?:jarvis|kairo|happy)\W+", "", original or t, flags=re.I)
        r = _repondre(n)
        if r:
            return r
    if _RE_LA.match(n):
        return _allumer()
    if _RE_PRESENTE.match(n):
        return presenter()
    film = happy_film.traiter(n)
    if film:
        return film
    m = _RE_NOUVEAU.match(n)
    if m and not m.group("nom"):
        _attente.update(quoi="nom", t=time.time(), projet=None)
        return f"Bien sûr{_core.interpellation()}. Sous quel nom ?"
    nouveau, m = bool(m), m or _RE_PROJET.match(n)
    cle = modele_du_nom(m.group("nom")) if m else ""
    if cle:
        return _ouvrir_projet(cle)
    return _creer_simple(original or t) if nouveau and _projets() is not None else None


def enregistrer(core):
    import sys
    global _core
    _core = core
    happy_musique.enregistrer(core)
    happy_film.enregistrer(core)
    core.CONFIG.setdefault("holo_mains_auto", False)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.insert(0, sys.modules[__name__])          # avant « ouvre… » (applis) et les projets
