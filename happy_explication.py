"""
H.A.P.P.Y. 6.6 -- VIDÉOS EXPLICATIVES ANIMÉES (format TikTok / Reels / Shorts, 1080×1920)

Une vidéo « motion design » comme les comptes de vulgarisation : pas une capture d'écran, mais des scènes
dessinées et animées image par image, très fluides (30 images/s, tout bouge en permanence) :

    * une ILLUSTRATION animée par scène (console qui écrit, plan qui se coche, jauge qui monte, compteur
      qui défile, téléphone qui reçoit une notification, globe qui tourne, ondes de la voix, bouclier,
      cartes de révision qui se retournent, liste de réflexes…) ;
    * « ● Étape 2 », un TITRE dont les mots-clés se soulignent, un sous-titre en police machine ;
    * des SOUS-TITRES 3 mots par 3 mots, le mot prononcé surligné, calés sur la voix ;
    * la VOIX de HAPPY (Piper ou Kokoro, sur le PC), une musique générée (libre de droits) qui s'efface
      sous la voix, un « whoosh » et un balayage lumineux à chaque changement de scène.

Le texte vient d'un scénario : celui de la présentation de HAPPY (fourni), ou un scénario écrit par l'IA
sur le sujet que tu donnes (« fais une vidéo explicative sur le Docteur PC »), VÉRIFIÉ avant le rendu :
seuls les visuels connus, des textes courts, aucun prénom. Rien n'est publié : le fichier reste sur le PC.
"""
import json
import math
import os
import re
import subprocess
import threading
import time

import numpy as np

import happy_montage as montage
import happy_video as V

IPS, TA = 30, 48000
_core = None
_etat = {"en_cours": False, "progression": 0.0, "message": "", "dernier": "", "t": 0.0, "rapport": None}
_apercu = {}                               # scénario en attente de ton « oui » : rien n'est exporté avant
_verrou = threading.Lock()

# ---------------------------------------------------------------- couleurs, polices, courbes
C = dict(V.STYLES["hologramme"])           # la palette du style choisi (V.contexte la change le temps d'un rendu)
ACCENTS = ("bleu", "rouge", "vert", "ambre", "cyan")
_polices = {}


def _fichier_police(genre: str) -> list:
    if V.CTX["langue"] == "ja":
        return V.police_japonaise(genre)
    win = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    if genre == "titre":
        return [(os.path.join(win, "bahnschrift.ttf"), "Bold Condensed"), (os.path.join(win, "segoeuib.ttf"), None),
                ("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", None), ("DejaVuSans-Bold.ttf", None)]
    if genre == "mono":
        return [(os.path.join(win, "consola.ttf"), None), ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", None),
                ("DejaVuSansMono.ttf", None)]
    return [(os.path.join(win, "bahnschrift.ttf"), "SemiBold"), (os.path.join(win, "segoeuisb.ttf"), None),
            ("/usr/share/fonts/opentype/inter/Inter-SemiBold.otf", None), ("DejaVuSans.ttf", None)]


def police(taille: int, genre: str = "titre"):
    from PIL import ImageFont
    cle = (int(taille), genre)
    if cle not in _polices:
        f = None
        for chemin, variante in _fichier_police(genre):
            try:
                f = ImageFont.truetype(chemin, int(taille))
                if variante:
                    try:
                        f.set_variation_by_name(variante)
                    except Exception:
                        pass
                break
            except OSError:
                continue
        _polices[cle] = f or ImageFont.load_default()
    return _polices[cle]


def _cl(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def sortie_douce(x):                       # ease-out cubique
    x = _cl(x)
    return 1 - (1 - x) ** 3


def douce(x):                              # ease-in-out
    x = _cl(x)
    return x * x * (3 - 2 * x)


def _rvb(c, a=1.0):
    c = C.get(c, c) if isinstance(c, str) else c
    return (int(c[0]), int(c[1]), int(c[2]), int(255 * _cl(a)))


def _melange(c1, c2, k):
    c1, c2 = (C.get(c1, c1) if isinstance(c1, str) else c1), (C.get(c2, c2) if isinstance(c2, str) else c2)
    return tuple(int(c1[i] + (c2[i] - c1[i]) * _cl(k)) for i in range(3))


# ---------------------------------------------------------------- scénario
MAX_SCENES = 40                            # vidéo longue : ≈ 3 min
DUREES = {"courte": "≈ 40 s, 5 à 7 scènes", "moyenne": "≈ 1 min 30, 4 chapitres", "longue": "≈ 3 min, 6 chapitres"}

VISUELS = {
    "chapitre": "carte de chapitre entre deux parties (params : numero, total, titre)",
    "accroche": "GROS TEXTE qui claque mot par mot, pour arrêter le pouce (params : texte = 3 à 6 mots)",
    "titre": "logo animé (params : texte, ligne)",
    "avant_apres": "deux colonnes AVANT (problèmes) / APRÈS (solutions) qui se révèlent (params : avant = 2 ou 3 textes, apres = 2 ou 3 textes)",
    "barres": "graphique en barres qui poussent (params : barres = [[label, nombre], ...] 2 à 5, unite)",
    "chat": "conversation sur téléphone, bulles qui arrivent (params : messages = [[\"toi\"|\"happy\", texte], ...] 2 à 4)",
    "chronologie": "frise horizontale qui avance d'étape en étape (params : etapes = 3 à 5 textes très courts)",
    "console": "fenêtre de HAPPY où l'on discute (params : echanges = [[\"toi\"|\"happy\", texte], ...] 1 à 3 échanges courts)",
    "plan": "plan d'actions qui se coche étape par étape (params : titre, etapes = 3 à 5 textes courts)",
    "jauge": "jauge circulaire qui monte + barres (params : valeur 0-100, label, barres = [[label, 0-100], ...] 0 à 4)",
    "compteur": "grand nombre qui défile (params : valeur entier, suffixe, label)",
    "telephone": "téléphone qui reçoit une notification à boutons (params : titre, texte, boutons = 2 textes)",
    "globe": "globe filaire qui tourne avec des points reliés (params : lieux = 2 à 4 noms courts)",
    "voix": "ondes et micro, une phrase dite à voix haute (params : phrase)",
    "bouclier": "bouclier de sécurité + interrupteurs qui s'allument (params : lignes = 2 à 4 textes courts)",
    "cartes": "carte de révision qui se retourne + boîtes de répétition (params : question, reponse)",
    "liste": "liste de points qui se cochent (params : titre, items = 3 à 5 textes courts)",
    "schema": "schéma : une idée au centre reliée à ses parties (params : centre = 1 à 3 mots, branches = 2 à 5 textes de 1 à 4 mots)",
}

PRESENTATION = [
    {"etape": "", "titre": "Ton PC peut avoir un majordome", "cles": ["majordome"], "couleur": "cyan", "visuel": "accroche",
     "sous_titre": "Gratuit, libre, et il tourne chez toi", "params": {"texte": "Ton PC a un majordome"},
     "voix": "Et si ton PC avait son propre majordome ?"},
    {"etape": "Avant / après", "titre": "Fini les dix onglets ouverts", "cles": ["onglets"], "couleur": "rouge", "visuel": "avant_apres",
     "sous_titre": "Une phrase suffit", "params": {"avant": ["Chercher, copier, coller", "Dix onglets ouverts", "Tout faire à la main"],
                                                    "apres": ["Tu demandes à voix haute", "Il fait les étapes", "Tu valides"]},
     "voix": "Fini de chercher, copier et coller. Tu demandes à voix haute, il s'occupe des étapes."},
    {"etape": "Étape 1", "titre": "Tu lui parles, il répond", "cles": ["parles", "répond"], "couleur": "bleu", "visuel": "voix",
     "sous_titre": "Mot de réveil, voix naturelle, transcription sur le PC", "params": {"phrase": "Happy, quel temps demain ?"},
     "voix": "Tu dis son nom, tu poses ta question. Il te répond à voix haute."},
    {"etape": "Étape 2", "titre": "Un plan, que tu valides", "cles": ["plan", "valides"], "couleur": "ambre", "visuel": "plan",
     "sous_titre": "Rien ne part sans ton accord", "params": {"titre": "Fiche OSI sur le téléphone",
                                                            "etapes": ["Chercher le modèle OSI", "Rédiger la fiche", "L'enregistrer", "L'envoyer au téléphone"]},
     "voix": "Pour une vraie tâche, il te propose un plan. Tu valides, il exécute, étape par étape."},
    {"etape": "Étape 3", "titre": "Il soigne ton PC", "cles": ["soigne"], "couleur": "vert", "visuel": "jauge",
     "sous_titre": "Mesuré, réparé, prouvé", "params": {
         "valeur": 86, "label": "SANTÉ", "barres": [["Disque", 72], ["Mémoire", 58], ["Démarrage", 90], ["Wi-Fi", 81]]},
     "voix": "Le Docteur PC trouve ce qui ralentit ton ordinateur, le répare, et te montre le gain."},
    {"etape": "Étape 4", "titre": "Ton téléphone valide tout", "cles": ["téléphone"], "couleur": "bleu", "visuel": "chat",
     "sous_titre": "Notifications à boutons, réponses en un geste", "params": {"messages": [
         ["happy", "Ta fiche OSI est prête. Je l'envoie ?"], ["toi", "Oui !"], ["happy", "C'est fait, elle est sur ton téléphone."]]},
     "voix": "Même loin de ton PC, il te demande, tu réponds d'un geste."},
    {"etape": "Étape 5", "titre": "Sous ton contrôle, toujours", "cles": ["contrôle"], "couleur": "rouge", "visuel": "bouclier",
     "sous_titre": "Les protections sont dans le code", "params": {
         "lignes": ["Rien d'irréversible sans ton oui", "Plans figés et vérifiés", "Tes clés restent sur ton PC"]},
     "voix": "Et il ne peut rien faire d'irréversible sans ton oui. C'est écrit dans son code."},
    {"etape": "En résumé", "titre": "HAPPY, en quatre réflexes", "cles": ["réflexes"], "couleur": "vert", "visuel": "liste",
     "sous_titre": "Gratuit et libre, sur ton PC", "params": {"titre": "HAPPY", "items": ["Il t'écoute", "Il te propose", "Tu valides", "Il agit"]},
     "voix": "Il t'écoute, il propose, tu valides, il agit. Ça, c'est HAPPY."},
]


def lignes_titre(titre: str) -> int:
    """Nombre de lignes que prend le titre à l'écran (police et largeur réelles)."""
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    x0, _y, droite, taille, _pas = V.mise()["texte"]
    f, x, n = police(taille, "titre"), x0, 1
    for mot in V.mots(titre):
        w = d.textlength(mot + V.espace(), font=f)
        if x + w > droite and x > x0:
            n, x = n + 1, x0
        x += w
    return n


def _ch(n, titre, coul, voix):
    return {"etape": "", "titre": titre, "cles": [], "couleur": coul, "visuel": "chapitre", "sous_titre": "",
            "params": {"numero": n, "total": 6, "titre": titre}, "voix": voix}


PRESENTATION_LONGUE = [
    {"etape": "", "titre": "Ton PC peut avoir un majordome", "cles": ["majordome"], "couleur": "cyan", "visuel": "accroche",
     "sous_titre": "Le tour complet en six chapitres", "params": {"texte": "Ton PC a un majordome"},
     "voix": "Et si ton PC avait son propre majordome ? Voici HAPPY, en six chapitres."},
    {"etape": "Le problème", "titre": "Tout faire à la main, c'est fini", "cles": ["main"], "couleur": "rouge", "visuel": "avant_apres",
     "sous_titre": "Une phrase suffit", "params": {"avant": ["Dix onglets ouverts", "Copier, coller, recommencer", "Oublier ses révisions"],
                                                    "apres": ["Tu demandes à voix haute", "Il fait les étapes", "Il te rappelle tes cartes"]},
     "voix": "Chercher, copier, coller, oublier. Avec HAPPY, tu demandes, et il s'occupe des étapes."},
    _ch(1, "Lui parler", "bleu", "Chapitre un : lui parler."),
    {"etape": "Chapitre 1", "titre": "Tu dis son nom", "cles": ["nom"], "couleur": "bleu", "visuel": "voix",
     "sous_titre": "Mot de réveil, transcription sur le PC", "params": {"phrase": "Happy, quel temps demain ?"},
     "voix": "Tu dis son nom, tu poses ta question. Ta voix peut être transcrite directement sur ton PC."},
    {"etape": "Chapitre 1", "titre": "Une vraie conversation", "cles": ["conversation"], "couleur": "cyan", "visuel": "console",
     "sous_titre": "Il se souvient du contexte", "params": {"echanges": [["toi", "Rappelle-moi de réviser le SQL à 18 h"],
                                                                           ["happy", "C'est noté, je te le rappelle à 18 heures."]]},
     "voix": "Il répond avec une voix naturelle, et il se souvient de ce que vous venez de dire."},
    _ch(2, "Il agit pour toi", "ambre", "Chapitre deux : il agit pour toi."),
    {"etape": "Chapitre 2", "titre": "Un plan, que tu valides", "cles": ["plan", "valides"], "couleur": "ambre", "visuel": "plan",
     "sous_titre": "Rien ne part sans ton accord", "params": {"titre": "Fiche OSI sur le téléphone",
                                                            "etapes": ["Chercher le modèle OSI", "Rédiger la fiche", "L'enregistrer", "L'envoyer au téléphone"]},
     "voix": "Pour une tâche en plusieurs étapes, il te propose un plan. Tu valides, il exécute."},
    {"etape": "Chapitre 2", "titre": "Un deuxième avis, toujours", "cles": ["avis"], "couleur": "vert", "visuel": "chronologie",
     "sous_titre": "Un modèle rédige, un autre critique", "params": {"etapes": ["Il agit", "Il regarde", "Il se corrige", "Un autre vérifie"]},
     "voix": "En mode travail, il agit, regarde le résultat, se corrige. Et un deuxième modèle vérifie."},
    {"etape": "Chapitre 2", "titre": "Il retient ce qui marche", "cles": ["retient"], "couleur": "cyan", "visuel": "liste",
     "sous_titre": "Un plan réussi devient une compétence", "params": {"titre": "Compétences", "items": ["Fiche de révision", "Résumé de vidéo", "Rangement du bureau"]},
     "voix": "Un plan qui a réussi devient une compétence. La prochaine fois, c'est encore plus rapide."},
    _ch(3, "Ton PC en forme", "vert", "Chapitre trois : ton PC en forme."),
    {"etape": "Chapitre 3", "titre": "Le Docteur PC mesure tout", "cles": ["mesure"], "couleur": "vert", "visuel": "jauge",
     "sous_titre": "Disque, mémoire, démarrage, Wi-Fi", "params": {
         "valeur": 86, "label": "SANTÉ", "barres": [["Disque", 72], ["Mémoire", 58], ["Démarrage", 90], ["Wi-Fi", 81]]},
     "voix": "Le Docteur PC mesure le disque, la mémoire, le démarrage et le Wi-Fi."},
    {"etape": "Chapitre 3", "titre": "Des réparations vérifiées", "cles": ["vérifiées"], "couleur": "ambre", "visuel": "plan",
     "sous_titre": "Point de restauration, puis avant / après", "params": {"titre": "Réparations choisies",
                                                                          "etapes": ["Point de restauration", "Vider les temporaires", "Alléger le démarrage", "Mesurer le gain"]},
     "voix": "Il propose des réparations vérifiées, crée un point de restauration, puis te montre le gain."},
    {"etape": "Chapitre 3", "titre": "Pose-lui tes questions", "cles": ["questions"], "couleur": "bleu", "visuel": "chat",
     "sous_titre": "Il répond à partir des mesures", "params": {"messages": [["toi", "Pourquoi mon PC est lent ?"],
                                                                            ["happy", "Ton navigateur prend beaucoup de mémoire, et six programmes se lancent au démarrage."]]},
     "voix": "Et tu peux lui demander pourquoi ton PC rame. Il répond à partir des vraies mesures."},
    _ch(4, "Tes études", "ambre", "Chapitre quatre : tes études."),
    {"etape": "Chapitre 4", "titre": "Des quiz tirés de tes cours", "cles": ["quiz"], "couleur": "ambre", "visuel": "cartes",
     "sous_titre": "Répétition espacée", "params": {"question": "Combien de couches dans le modèle OSI ?", "reponse": "7 couches"},
     "voix": "Il crée des quiz et des cartes à partir de tes cours. Les cartes ratées reviennent plus vite."},
    {"etape": "Chapitre 4", "titre": "Il retrouve vos échanges", "cles": ["retrouve"], "couleur": "cyan", "visuel": "console",
     "sous_titre": "« De quoi on a parlé mardi ? »", "params": {"echanges": [["toi", "De quoi on a parlé mardi ?"],
                                                                              ["happy", "Du modèle OSI et de ton TP SQL."]]},
     "voix": "Et il retrouve vos conversations passées, il suffit de demander."},
    _ch(5, "Partout avec toi", "bleu", "Chapitre cinq : partout avec toi."),
    {"etape": "Chapitre 5", "titre": "Ton téléphone, la télécommande", "cles": ["téléphone"], "couleur": "bleu", "visuel": "telephone",
     "sous_titre": "Notifications à boutons", "params": {"titre": "HAPPY", "texte": "Ta fiche est prête. Je l'envoie ?", "boutons": ["Oui", "Plus tard"]},
     "voix": "Sur ton téléphone, tu discutes avec lui, et tu valides ses propositions d'un simple bouton."},
    {"etape": "Chapitre 5", "titre": "Il veille pour toi", "cles": ["veille"], "couleur": "rouge", "visuel": "compteur",
     "sous_titre": "« Si mon disque passe sous 20 Go »", "params": {"valeur": 20, "suffixe": "Go", "label": "seuil surveillé"},
     "voix": "Tu peux lui confier une surveillance. Par exemple : si mon disque passe sous 20 Go, préviens-moi."},
    _ch(6, "Sous ton contrôle", "rouge", "Chapitre six : sous ton contrôle."),
    {"etape": "Chapitre 6", "titre": "Rien sans ton oui", "cles": ["oui"], "couleur": "rouge", "visuel": "bouclier",
     "sous_titre": "Les protections sont dans le code", "params": {
         "lignes": ["Rien d'irréversible sans ton oui", "Plans figés et vérifiés", "Tes clés restent sur ton PC"]},
     "voix": "Il ne peut rien faire d'irréversible sans ton oui. Et ces protections sont écrites dans son code."},
    {"etape": "Chapitre 6", "titre": "Gratuit et libre", "cles": ["libre"], "couleur": "vert", "visuel": "titre",
     "sous_titre": "Licence GNU AGPL v3", "params": {"texte": "H.A.P.P.Y.", "ligne": "gratuit · libre · sur ton PC"},
     "voix": "HAPPY est gratuit et libre, et il tourne chez toi."},
    {"etape": "En résumé", "titre": "HAPPY, en quatre réflexes", "cles": ["réflexes"], "couleur": "vert", "visuel": "liste",
     "sous_titre": "À toi de l'essayer", "params": {"titre": "HAPPY", "items": ["Il t'écoute", "Il te propose", "Tu valides", "Il agit"]},
     "voix": "Il t'écoute, il te propose, tu valides, il agit. Ça, c'est HAPPY. À toi de l'essayer."},
]


def _texte(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def valider(scenes) -> list:
    """Scénario propre et sûr (textes courts, visuels connus, paramètres bornés) ; lève ValueError sinon."""
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= MAX_SCENES:
        raise ValueError(f"il faut entre 1 et {MAX_SCENES} scènes")
    propres = []
    for s in scenes:
        if not isinstance(s, dict):
            raise ValueError("scène illisible")
        vis = str(s.get("visuel", "")).strip()
        if vis not in VISUELS:
            raise ValueError(f"visuel inconnu : {vis[:20]}")
        p = s.get("params") if isinstance(s.get("params"), dict) else {}
        q = {}
        if vis == "chapitre":
            try:
                num, tot = int(p.get("numero", 1)), int(p.get("total", 1))
            except (TypeError, ValueError):
                num, tot = 1, 1
            tot = max(1, min(12, tot))
            q = {"numero": max(1, min(tot, num)), "total": tot, "titre": _texte(p.get("titre") or s.get("titre"), 40)}
        elif vis == "accroche":
            q = {"texte": _texte(p.get("texte") or s.get("titre"), 48)}
        elif vis == "avant_apres":
            q = {"avant": [_texte(x, 34) for x in (p.get("avant") or []) if _texte(x, 34)][:3] or ["Avant"],
                 "apres": [_texte(x, 34) for x in (p.get("apres") or []) if _texte(x, 34)][:3] or ["Après"]}
        elif vis == "barres":
            bb = []
            for b in (p.get("barres") or [])[:5]:
                if isinstance(b, (list, tuple)) and len(b) == 2:
                    try:
                        bb.append([_texte(b[0], 16), max(0.0, min(1e9, float(b[1])))])
                    except (TypeError, ValueError):
                        pass
            q = {"barres": bb or [["A", 1.0], ["B", 2.0]], "unite": _texte(p.get("unite"), 8)}
        elif vis == "chat":
            ech = [e for e in (p.get("messages") or []) if isinstance(e, (list, tuple)) and len(e) == 2][:4]
            q = {"messages": [["toi" if str(a).lower() in ("toi", "user", "moi") else "happy", _texte(b, 70)] for a, b in ech]
                 or [["toi", "Tu peux m'aider ?"], ["happy", "Bien sûr."]]}
        elif vis == "chronologie":
            q = {"etapes": [_texte(x, 18) for x in (p.get("etapes") or []) if _texte(x, 18)][:5] or ["Début", "Fin"]}
        elif vis == "titre":
            q = {"texte": _texte(p.get("texte") or "H.A.P.P.Y.", 16), "ligne": _texte(p.get("ligne"), 50)}
        elif vis == "console":
            ech = [e for e in (p.get("echanges") or []) if isinstance(e, (list, tuple)) and len(e) == 2][:3]
            q = {"echanges": [["toi" if str(a).lower() in ("toi", "user", "moi") else "happy", _texte(b, 90)] for a, b in ech]
                 or [["toi", "Salut !"], ["happy", "Bonjour. Je t'écoute."]]}
        elif vis in ("plan", "liste"):
            cle = "etapes" if vis == "plan" else "items"
            q = {"titre": _texte(p.get("titre"), 40), cle: [_texte(x, 40) for x in (p.get(cle) or []) if _texte(x, 40)][:5] or ["…"]}
        elif vis == "jauge":
            q = {"valeur": int(_cl(float(p.get("valeur", 80) or 0), 0, 100)), "label": _texte(p.get("label") or "SCORE", 14),
                 "barres": [[_texte(b[0], 14), int(_cl(float(b[1] or 0), 0, 100))] for b in (p.get("barres") or [])
                            if isinstance(b, (list, tuple)) and len(b) == 2][:4]}
        elif vis == "compteur":
            try:
                v = int(float(p.get("valeur", 0)))
            except (TypeError, ValueError):
                v = 0
            q = {"valeur": max(-10 ** 12, min(10 ** 12, v)), "suffixe": _texte(p.get("suffixe"), 6), "label": _texte(p.get("label"), 40)}
        elif vis == "telephone":
            b = [_texte(x, 14) for x in (p.get("boutons") or [])][:2]
            q = {"titre": _texte(p.get("titre") or "HAPPY", 20), "texte": _texte(p.get("texte"), 80), "boutons": b if len(b) == 2 else ["Oui", "Non"]}
        elif vis == "globe":
            q = {"lieux": [_texte(x, 16) for x in (p.get("lieux") or []) if _texte(x, 16)][:4] or ["Paris", "Tokyo"]}
        elif vis == "voix":
            q = {"phrase": _texte(p.get("phrase"), 60)}
        elif vis == "bouclier":
            q = {"lignes": [_texte(x, 36) for x in (p.get("lignes") or []) if _texte(x, 36)][:4] or ["Sous ton contrôle"]}
        elif vis == "schema":
            q = {"centre": _texte(p.get("centre") or s.get("titre"), 24), "branches": [_texte(x, 30) for x in (p.get("branches") or []) if _texte(x, 30)][:5] or ["…"]}
        elif vis == "cartes":
            q = {"question": _texte(p.get("question"), 70), "reponse": _texte(p.get("reponse"), 40)}
        titre = _texte(s.get("titre"), 60)
        if not titre:
            raise ValueError("titre manquant")
        cles = [_texte(c, 20) for c in (s.get("cles") or []) if _texte(c, 20) and _texte(c, 20).lower() in titre.lower()][:3]
        coul = s.get("couleur") if s.get("couleur") in ACCENTS else "bleu"
        propres.append({"etape": _texte(s.get("etape"), 24), "titre": titre, "cles": cles, "couleur": coul,
                        "sous_titre": _texte(s.get("sous_titre"), 110), "visuel": vis, "params": q,
                        "voix": _texte(s.get("voix") or titre, 260)})
    return propres


_CONSIGNE_IA = (
    "Tu écris le scénario d'une vidéo explicative verticale de 30 à 60 secondes (style vulgarisation TikTok, en français), "
    "présentée par HAPPY, un assistant personnel sur PC. Sujet : {sujet}\n"
    "Réponds UNIQUEMENT par un tableau JSON de 4 à 8 scènes. Chaque scène : {{\"etape\": \"Étape 1\" (ou un mot court), "
    "\"titre\": 3 à 7 mots percutants, \"cles\": 1 ou 2 mots EXACTS du titre à souligner, \"sous_titre\": une phrase courte, "
    "\"couleur\": bleu|rouge|vert|ambre|cyan, \"visuel\": un de la liste, \"params\": selon le visuel, "
    "\"voix\": ce que HAPPY dit (1 ou 2 phrases simples, 12 à 30 mots)}}.\n"
    "Visuels possibles :\n{visuels}\n"
    "Première scène : visuel « titre ». Dernière scène : visuel « liste » (le résumé). Aucun prénom, aucune donnée personnelle, "
    "aucun chiffre inventé présenté comme un fait."
)


def scenario_ia(sujet: str) -> list:
    """Scénario écrit par l'IA sur un sujet, puis VÉRIFIÉ (valider). Lève une exception si inutilisable."""
    sujet = _texte(sujet, 200)
    msg = [{"role": "system", "content": _CONSIGNE_IA.format(sujet=sujet, visuels="\n".join(f"- {k} : {v}" for k, v in VISUELS.items()))},
           {"role": "user", "content": f"Sujet de la vidéo : {sujet}"}]
    rep, _m = _core.creer_completion(_core.MODELE_IA, msg, max_tokens=2500, temperature=0.6, description="Vidéo explicative : scénario")
    brut = (rep.choices[0].message.content or "").strip()
    m = re.search(r"\[.*\]", brut, re.S)
    if not m:
        raise ValueError("scénario illisible")
    scenes = valider(json.loads(m.group(0)))
    prenom = (getattr(_core, "prenom_utilisateur", lambda: "")() or "").strip().lower()
    if prenom and prenom in json.dumps(scenes, ensure_ascii=False).lower():
        raise ValueError("le scénario contient ton prénom")
    return scenes


# ---------------------------------------------------------------- dessin
SS = 2                                     # sur-échantillonnage des illustrations (bords lisses)


class Toile:
    """Dessin en coordonnées « carte » (920×680), rendu ×2 puis réduit : traits nets et lisses."""

    def __init__(self, w, h):
        from PIL import Image, ImageDraw
        self.img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self.w, self.h = w, h

    def rect(self, x, y, w, h, contour=None, fond=None, ep=2, r=10):
        self.d.rounded_rectangle([x * SS, y * SS, (x + w) * SS, (y + h) * SS], radius=r * SS, fill=fond, outline=contour, width=max(1, int(ep * SS)))

    def ligne(self, pts, coul, ep=2):
        self.d.line([(px * SS, py * SS) for px, py in pts], fill=coul, width=max(1, int(ep * SS)), joint="curve")

    def cercle(self, cx, cy, r, contour=None, fond=None, ep=2):
        self.d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=fond, outline=contour, width=max(1, int(ep * SS)))

    def arc(self, cx, cy, r, a0, a1, coul, ep=4):
        if a1 > a0:
            self.d.arc([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], a0, a1, fill=coul, width=max(1, int(ep * SS)))

    def texte(self, x, y, s, taille, coul, genre="titre", ancre="la"):
        self.d.text((x * SS, y * SS), s, font=police(taille * SS, genre), fill=coul, anchor=ancre)

    def largeur(self, s, taille, genre="titre"):
        return self.d.textlength(s, font=police(taille * SS, genre)) / SS

    def rendu(self):
        return self.img.reduce(SS)


def _couper(toile, texte, taille, largeur_max, genre="corps"):
    lignes, cour = [], ""
    for mot in V.mots(texte):
        essai = (cour + V.espace() + mot).strip()
        if toile.largeur(essai, taille, genre) <= largeur_max or not cour:
            cour = essai
        else:
            lignes.append(cour)
            cour = mot
    return lignes + ([cour] if cour else [])


def _cadre(t: Toile, acc, titre_haut="", droite=""):
    """Cadre « interface » commun : fenêtre, barre de titre, trois points, coin lumineux."""
    t.rect(10, 10, t.w - 20, t.h - 20, contour=_rvb("ligne"), fond=_rvb("carte", 0.92), ep=2, r=14)
    for i, c in enumerate(("rouge", "ambre", "vert")):
        t.cercle(36 + i * 20, 34, 5, fond=_rvb(c, 0.85))
    if titre_haut:
        t.texte(110, 26, titre_haut.upper(), 15, _rvb("gris"), "mono")
    if droite:
        t.texte(t.w - 34, 26, droite, 15, _rvb(acc), "mono", "ra")
    t.ligne([(24, 56), (t.w - 24, 56)], _rvb("ligne", 0.8), 1)


def v_titre(t, u, d, p, acc):
    cx, cy = t.w / 2, t.h / 2 - 20
    for i, (r, v, a0) in enumerate(((250, 40, 0), (215, -28, 120), (180, 55, 240))):
        a = a0 + u * v
        t.arc(cx, cy, r, a, a + 70 + 30 * math.sin(u + i), _rvb(acc, 0.55 - i * 0.12), 3)
        t.arc(cx, cy, r, a + 180, a + 215, _rvb(acc, 0.35), 2)
    s = p.get("texte") or "H.A.P.P.Y."
    taille = 110 if len(s) <= 10 else 80
    total = t.largeur(s, taille)
    x = cx - total / 2
    for i, ch in enumerate(s):
        k = sortie_douce((u - 0.15 - i * 0.07) / 0.45)
        if k > 0:
            t.texte(x, cy - 5 + (1 - k) * 30, ch, taille, _rvb("texte" if ch != "." else acc, k), "titre", "lm")
        x += t.largeur(ch, taille)
    ligne = p.get("ligne", "")
    n = int(len(ligne) * _cl((u - 0.9) / 1.2))
    if n:
        t.texte(cx, cy + 95, ligne[:n] + ("▌" if n < len(ligne) and int(u * 4) % 2 else ""), 22, _rvb("gris"), "mono", "mm")


def v_console(t, u, d, p, acc):
    _cadre(t, acc, "HAPPY · console", ("● " if int(u * 2) % 2 or u < 0.5 else "○ ") + V.dit("EN LIGNE"))
    y, debut = 90, 0.25
    for i, (qui, txt) in enumerate(p["echanges"]):
        moi = qui == "toi"
        t0 = debut + i * 1.5
        k = sortie_douce((u - t0) / 0.35)
        if k <= 0:
            break
        lignes = _couper(t, txt, 24, 520)
        hb = 30 + 34 * len(lignes)
        if moi:
            x = t.w - 60 - max(t.largeur(l, 24, "corps") for l in lignes) - 40
            t.rect(x, y + (1 - k) * 20, t.w - 60 - x, hb, contour=_rvb(acc, 0.7 * k), fond=_rvb(acc, 0.12 * k), ep=2, r=12)
            for j, l in enumerate(lignes):
                t.texte(x + 20, y + 16 + j * 34 + (1 - k) * 20, l, 24, _rvb("texte", k), "corps")
        else:
            t.texte(60, y - 6, "HAPPY", 14, _rvb(acc, k), "mono")
            t.ligne([(60, y + 16), (60, y + hb)], _rvb(acc, k), 3)
            ecrit = _cl((u - t0 - 0.45) / max(0.6, len(txt) / 38))
            if u - t0 < 0.45:
                for j in range(3):
                    a = 0.3 + 0.7 * (0.5 + 0.5 * math.sin(u * 9 - j))
                    t.cercle(84 + j * 18, y + 32, 5, fond=_rvb("gris", a))
            else:
                reste = int(len(txt) * ecrit)
                for j, l in enumerate(lignes):
                    deb = sum(len(x) + 1 for x in lignes[:j])
                    vis = l[:max(0, reste - deb)]
                    if vis:
                        t.texte(80, y + 16 + j * 34, vis, 24, _rvb("texte"), "corps")
        y += hb + 34


def v_plan(t, u, d, p, acc):
    _cadre(t, acc, V.dit("plan à valider") if V.CTX["happy"] else V.dit("étapes"), V.dit(f"{len(p['etapes'])} étapes"))
    t.texte(44, 84, p.get("titre") or "Plan", 32, _rvb("texte"), "titre")
    etapes = p["etapes"]
    pas = min(96, 420 / max(1, len(etapes)))
    for i, e in enumerate(etapes):
        y = 150 + i * pas
        k = sortie_douce((u - 0.3 - i * 0.22) / 0.4)
        if k <= 0:
            continue
        fait = _cl((u - 1.5 - i * 0.45) / 0.35)
        coul = _melange(C[acc], C["vert"], fait)
        x0 = 44 + (1 - k) * 40
        t.rect(x0, y, t.w - 88, pas - 18, contour=_rvb(coul, 0.6 * k), fond=_rvb("carte2", 0.9 * k), ep=2, r=10)
        t.cercle(x0 + 38, y + (pas - 18) / 2, 17, contour=_rvb(coul, k), fond=_rvb(coul, 0.25 * fait), ep=2)
        if fait > 0:
            a, b, c = (x0 + 29, y + (pas - 18) / 2), (x0 + 36, y + (pas - 18) / 2 + 8), (x0 + 49, y + (pas - 18) / 2 - 8)
            pts = [a, (a[0] + (b[0] - a[0]) * min(1, fait * 2), a[1] + (b[1] - a[1]) * min(1, fait * 2))]
            if fait > 0.5:
                pts += [(b[0] + (c[0] - b[0]) * (fait - 0.5) * 2, b[1] + (c[1] - b[1]) * (fait - 0.5) * 2)]
            t.ligne(pts, _rvb("vert"), 4)
        else:
            t.texte(x0 + 38, y + (pas - 18) / 2, str(i + 1), 20, _rvb(coul, k), "mono", "mm")
        t.texte(x0 + 74, y + (pas - 18) / 2, e, 26, _rvb("texte", k), "corps", "lm")
    if not V.CTX["happy"]:                                  # le bouton « Valider » n'a de sens que pour montrer HAPPY
        return
    fin = _cl((u - 1.5 - len(etapes) * 0.45) / 0.3)
    bx, by = t.w - 270, t.h - 92
    pulse = 0.5 + 0.5 * math.sin(u * 5)
    coul = _melange(C[acc], C["vert"], fin)
    t.rect(bx, by, 226, 54, contour=_rvb(coul), fond=_rvb(coul, 0.18 + 0.12 * pulse * (1 - fin)), ep=2, r=10)
    t.texte(bx + 113, by + 27, V.dit("VALIDÉ") + " ✓" if fin > 0.5 else V.dit("VALIDER"), 22, _rvb(coul), "mono", "mm")


def v_jauge(t, u, d, p, acc):
    _cadre(t, acc, V.dit("docteur pc") if V.CTX["happy"] else "", V.dit("ANALYSE") + "." * (1 + int(u * 3) % 3) if V.CTX["happy"] else "")
    cx, cy, r = 220, 350, 150
    k = sortie_douce((u - 0.2) / 1.6)
    v = p["valeur"] * k
    t.arc(cx, cy, r, 135, 405, _rvb("ligne"), 16)
    coul = _melange(C["rouge"], C[acc], v / 100)
    t.arc(cx, cy, r, 135, 135 + 270 * v / 100, _rvb(coul), 16)
    for i in range(28):
        a = math.radians(135 + i * 10)
        t.ligne([(cx + (r - 30) * math.cos(a), cy + (r - 30) * math.sin(a)), (cx + (r - 38) * math.cos(a), cy + (r - 38) * math.sin(a))], _rvb("gris2"), 2)
    t.texte(cx, cy - 6, f"{int(round(v))}", 88, _rvb("texte"), "titre", "mm")
    t.texte(cx, cy + 62, p.get("label", ""), 18, _rvb("gris"), "mono", "mm")
    for i, (lab, val) in enumerate(p.get("barres") or []):
        y = 170 + i * 105
        kk = sortie_douce((u - 0.5 - i * 0.25) / 1.1)
        t.texte(450, y, lab.upper(), 17, _rvb("gris", min(1, kk * 2)), "mono")
        t.texte(t.w - 50, y, f"{int(val * kk)} %", 17, _rvb("texte", min(1, kk * 2)), "mono", "ra")
        t.rect(450, y + 32, t.w - 500, 14, fond=_rvb("carte2"), r=7, ep=1)
        if kk > 0:
            t.rect(450, y + 32, max(14, (t.w - 500) * val / 100 * kk), 14, fond=_rvb(_melange(C["rouge"], C[acc], val / 100)), r=7, ep=1)


def v_compteur(t, u, d, p, acc):
    _cadre(t, acc, V.dit("compteur") if V.CTX["happy"] else "", "● LIVE" if V.CTX["happy"] else "")
    k = sortie_douce((u - 0.2) / 1.8)
    v = int(round(p["valeur"] * k))
    s = f"{v:,}".replace(",", " ") + (" " + p["suffixe"] if p.get("suffixe") else "")
    taille = 120 if len(s) <= 8 else 92 if len(s) <= 12 else 70
    for i in range(16):
        hh = (40 + 140 * abs(math.sin(i * 1.7))) * sortie_douce((u - 0.1 - i * 0.04) / 0.8)
        t.rect(60 + i * 51, t.h - 60 - hh, 34, hh, fond=_rvb(acc, 0.12), r=4, ep=1)
    t.texte(t.w / 2, 290, s, taille, _rvb("texte"), "titre", "mm")
    w = t.largeur(s, taille)
    t.ligne([(t.w / 2 - w / 2, 370), (t.w / 2 - w / 2 + w * k, 370)], _rvb(acc), 5)
    t.texte(t.w / 2, 420, p.get("label", "").upper(), 22, _rvb("gris"), "mono", "mm")


def v_telephone(t, u, d, p, acc):
    px, py, pw, ph = t.w / 2 - 150, 24, 300, 630
    t.rect(px, py, pw, ph, contour=_rvb("gris2"), fond=_rvb("carte"), ep=4, r=42)
    t.rect(px + 110, py + 16, 80, 20, fond=_rvb("fond_bas"), r=10, ep=1)
    t.texte(px + 34, py + 22, time.strftime("%H:%M") if False else "21:30", 16, _rvb("texte"), "mono")
    k = sortie_douce((u - 0.35) / 0.55)
    ny = py + 70 - (1 - k) * 120
    if k > 0:
        t.rect(px + 16, ny, pw - 32, 230, contour=_rvb(acc, 0.7 * k), fond=_rvb("carte2", k), ep=2, r=18)
        t.rect(px + 34, ny + 20, 38, 38, fond=_rvb(acc, k), r=10, ep=1)
        t.texte(px + 53, ny + 39, "H", 22, _rvb("fond_bas", k), "titre", "mm")
        t.texte(px + 86, ny + 26, p.get("titre", "HAPPY"), 20, _rvb("texte", k), "titre")
        t.texte(pw + px - 34, ny + 28, V.dit("maintenant"), 13, _rvb("gris", k), "mono", "ra")
        for j, l in enumerate(_couper(t, p.get("texte", ""), 19, pw - 70)[:3]):
            t.texte(px + 34, ny + 76 + j * 26, l, 19, _rvb("texte", k), "corps")
        tap = _cl((u - 1.9) / 0.5)
        for j, b in enumerate(p["boutons"]):
            bx = px + 30 + j * (pw - 60) / 2
            ok = j == 0 and tap > 0.4
            coul = "vert" if ok else acc
            t.rect(bx + 4, ny + 166, (pw - 60) / 2 - 8, 44, contour=_rvb(coul, k), fond=_rvb(coul, (0.35 if ok else 0.1) * k), ep=2, r=10)
            t.texte(bx + (pw - 60) / 4, ny + 188, ("✓ " if ok else "") + b, 18, _rvb("texte", k), "corps", "mm")
        if 0 < tap < 1:
            t.cercle(px + 30 + (pw - 60) / 4, ny + 188, 10 + 60 * tap, contour=_rvb("texte", 1 - tap), ep=3)
    for j in range(4):
        y = py + 340 + j * 62
        kk = sortie_douce((u - 0.1 - j * 0.12) / 0.5)
        t.rect(px + 24, y, pw - 48, 46, fond=_rvb("carte2", 0.7 * kk), r=10, ep=1)
        t.rect(px + 40, y + 14, (pw - 120) * (0.4 + 0.15 * j), 8, fond=_rvb("gris2", kk), r=4, ep=1)


def v_globe(t, u, d, p, acc):
    cx, cy, r = t.w / 2, t.h / 2, 260
    t.cercle(cx, cy, r, contour=_rvb(acc, 0.8), fond=_rvb(acc, 0.05), ep=2)
    for lat in (-60, -30, 0, 30, 60):
        ry = r * math.cos(math.radians(lat))
        yy = cy - r * math.sin(math.radians(lat))
        t.d.ellipse([(cx - ry) * SS, (yy - ry * 0.18) * SS, (cx + ry) * SS, (yy + ry * 0.18) * SS], outline=_rvb(acc, 0.25), width=SS)
    rot = u * 22
    for lon in range(0, 180, 30):
        a = math.radians(lon + rot)
        rx = abs(r * math.cos(a))
        t.d.ellipse([(cx - rx) * SS, (cy - r) * SS, (cx + rx) * SS, (cy + r) * SS], outline=_rvb(acc, 0.3), width=SS)
    pts = []
    for i, nom in enumerate(p["lieux"]):
        ang = math.radians(rot * 1.0 + 70 + i * 67)
        x = cx + r * 0.78 * math.cos(ang) * (0.6 + 0.4 * (i % 2))
        y = cy + (-0.45 + 0.32 * i) * r
        pts.append((x, y, nom))
    for i in range(len(pts) - 1):
        k = _cl((u - 0.6 - i * 0.6) / 0.6)
        if k <= 0:
            continue
        (x0, y0, _), (x1, y1, _) = pts[i], pts[i + 1]
        mx, my = (x0 + x1) / 2, min(y0, y1) - 90
        courbe = []
        for j in range(int(30 * k) + 1):
            s = j / 30
            courbe.append(((1 - s) ** 2 * x0 + 2 * (1 - s) * s * mx + s * s * x1, (1 - s) ** 2 * y0 + 2 * (1 - s) * s * my + s * s * y1))
        if len(courbe) > 1:
            t.ligne(courbe, _rvb("ambre", 0.9), 3)
    for i, (x, y, nom) in enumerate(pts):
        k = sortie_douce((u - 0.2 - i * 0.6) / 0.4)
        if k <= 0:
            continue
        ph = (u * 0.8 + i * 0.3) % 1
        t.cercle(x, y, 8 + 30 * ph, contour=_rvb("ambre", (1 - ph) * k), ep=2)
        t.cercle(x, y, 7, fond=_rvb("ambre", k))
        t.rect(x + 16, y - 20, t.largeur(nom.upper(), 16, "mono") + 20, 32, contour=_rvb("ambre", 0.6 * k), fond=_rvb("carte", 0.9 * k), ep=1, r=6)
        t.texte(x + 26, y - 4, nom.upper(), 16, _rvb("texte", k), "mono", "lm")


def v_voix(t, u, d, p, acc):
    cx, cy = t.w / 2, 250
    for i in range(3):
        ph = (u * 0.7 + i / 3) % 1
        t.cercle(cx, cy, 70 + ph * 160, contour=_rvb(acc, (1 - ph) * 0.8), ep=3)
    t.cercle(cx, cy, 66, fond=_rvb(acc, 0.18), contour=_rvb(acc), ep=3)
    t.rect(cx - 16, cy - 36, 32, 52, fond=_rvb(acc), r=16, ep=1)
    t.arc(cx, cy - 4, 30, 20, 160, _rvb(acc), 4)
    t.ligne([(cx, cy + 26), (cx, cy + 40)], _rvb(acc), 4)
    n = 46
    for i in range(n):
        x = 80 + i * (t.w - 160) / (n - 1)
        a = abs(math.sin(i * 0.55 + u * 7) * math.sin(i * 0.21 - u * 3.1)) * 70 * (0.4 + 0.6 * abs(math.sin(u * 2.3)))
        t.ligne([(x, 480 - a), (x, 480 + a)], _rvb(acc, 0.55 + 0.45 * (a / 70)), 4)
    phrase = p.get("phrase", "")
    nn = int(len(phrase) * _cl((u - 0.5) / max(0.8, len(phrase) / 22)))
    if phrase:
        w = t.largeur(phrase, 28, "corps") + 60
        t.rect(t.w / 2 - w / 2, 580, w, 62, contour=_rvb("ligne"), fond=_rvb("carte2", 0.95), ep=2, r=12)
        t.texte(t.w / 2 - w / 2 + 30, 611, "« " + phrase[:nn] + (" »" if nn >= len(phrase) else ""), 28, _rvb("texte"), "corps", "lm")


def v_bouclier(t, u, d, p, acc):
    cx, cy = 210, 330
    pts = [(cx, cy - 190), (cx + 150, cy - 130), (cx + 140, cy + 40), (cx, cy + 190), (cx - 140, cy + 40), (cx - 150, cy - 130), (cx, cy - 190)]
    k = douce((u - 0.1) / 1.2)
    longueurs = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    reste, trace = sum(longueurs) * k, [pts[0]]
    for i, lg in enumerate(longueurs):
        if reste <= 0:
            break
        s = min(1, reste / lg)
        trace.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * s, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * s))
        reste -= lg
    if k >= 1:
        t.d.polygon([(x * SS, y * SS) for x, y in pts], fill=_rvb(acc, 0.1 + 0.05 * math.sin(u * 3)))
    t.ligne(trace, _rvb(acc), 5)
    c = _cl((u - 1.2) / 0.5)
    if c > 0:
        a, b, e = (cx - 50, cy + 5), (cx - 12, cy + 45), (cx + 60, cy - 50)
        ch = [a, (a[0] + (b[0] - a[0]) * min(1, c * 2), a[1] + (b[1] - a[1]) * min(1, c * 2))]
        if c > 0.5:
            ch.append((b[0] + (e[0] - b[0]) * (c - 0.5) * 2, b[1] + (e[1] - b[1]) * (c - 0.5) * 2))
        t.ligne(ch, _rvb("vert"), 9)
    for i, lg in enumerate(p["lignes"]):
        y = 160 + i * 120
        kk = sortie_douce((u - 0.6 - i * 0.35) / 0.4)
        on = _cl((u - 1.4 - i * 0.4) / 0.25)
        if kk <= 0:
            continue
        x0 = 420 + (1 - kk) * 30
        t.rect(x0, y, t.w - x0 - 40, 86, contour=_rvb("ligne", kk), fond=_rvb("carte2", 0.9 * kk), ep=2, r=12)
        for j, l in enumerate(_couper(t, lg, 22, 300)[:2]):
            t.texte(x0 + 22, y + 30 + j * 28 - (14 if len(_couper(t, lg, 22, 300)) == 1 else 0) + (14 if len(_couper(t, lg, 22, 300)) == 1 else 0), l, 22, _rvb("texte", kk), "corps", "lm")
        sx, sy = t.w - 130, y + 25
        coul = _melange(C["gris2"], C["vert"], on)
        t.rect(sx, sy, 70, 36, fond=_rvb(coul, kk), r=18, ep=1)
        t.cercle(sx + 18 + 34 * on, sy + 18, 13, fond=_rvb("texte", kk))


def v_cartes(t, u, d, p, acc):
    cx, cy, w, h = t.w / 2, 230, 560, 300
    f = douce((u - 1.3) / 0.6)
    ech = abs(math.cos(math.pi * f))
    face = f < 0.5
    ww = max(6, w * ech)
    coul = acc if face else "vert"
    t.rect(cx - ww / 2, cy - h / 2 + 10, ww, h, contour=_rvb(coul), fond=_rvb("carte2"), ep=3, r=18)
    if ech > 0.35:
        a = _cl((ech - 0.35) / 0.4)
        t.texte(cx, cy - h / 2 + 46, V.dit("QUESTION" if face else "RÉPONSE"), 16, _rvb(coul, a), "mono", "mm")
        texte = p.get("question", "") if face else p.get("reponse", "")
        lignes = _couper(t, texte, 30 if face else 46, ww - 60)[:4]
        for j, l in enumerate(lignes):
            t.texte(cx, cy + 10 + (j - (len(lignes) - 1) / 2) * (38 if face else 52), l, 30 if face else 46, _rvb("texte", a), "titre", "mm")
    boites = ["J+0", "J+1", "J+3", "J+7", "J+16"]
    bw = (t.w - 120) / 5
    for i, b in enumerate(boites):
        x = 60 + i * bw
        t.rect(x + 8, 470, bw - 16, 150, contour=_rvb("ligne"), fond=_rvb("carte", 0.9), ep=2, r=10)
        t.texte(x + bw / 2, 600, b, 16, _rvb("gris"), "mono", "mm")
        for j in range(3 - i // 2):
            t.rect(x + 22, 492 + j * 22, bw - 44, 16, fond=_rvb(acc, 0.25), r=4, ep=1)
    m = douce((u - 2.2) / 0.7)
    if m > 0:
        x = 60 + bw * (0 + m) + 22
        y = 555 - math.sin(math.pi * m) * 70
        t.rect(x, y, bw - 44, 16, fond=_rvb("vert"), r=4, ep=1)


def v_liste(t, u, d, p, acc):
    _cadre(t, acc, p.get("titre") or V.dit("résumé"), "✓")
    items = p["items"]
    pas = min(110, 520 / max(1, len(items)))
    for i, it in enumerate(items):
        y = 96 + i * pas
        k = sortie_douce((u - 0.25 - i * 0.3) / 0.4)
        if k <= 0:
            continue
        c = _cl((u - 0.7 - i * 0.3) / 0.3)
        x0 = 50 - (1 - k) * 40
        t.rect(x0, y, 52, 52, contour=_rvb(_melange(C["gris2"], C["vert"], c), k), fond=_rvb("vert", 0.25 * c), ep=3, r=10)
        if c > 0:
            a, b, e = (x0 + 13, y + 27), (x0 + 23, y + 37), (x0 + 40, y + 16)
            ch = [a, (a[0] + (b[0] - a[0]) * min(1, c * 2), a[1] + (b[1] - a[1]) * min(1, c * 2))]
            if c > 0.5:
                ch.append((b[0] + (e[0] - b[0]) * (c - 0.5) * 2, b[1] + (e[1] - b[1]) * (c - 0.5) * 2))
            t.ligne(ch, _rvb("vert"), 5)
        t.texte(x0 + 80, y + 26, it, 34, _rvb("texte", k), "titre", "lm")


def v_chapitre(t, u, d, p, acc):
    cx, cy = t.w / 2, t.h / 2 - 40
    k = sortie_douce((u - 0.1) / 0.6)
    for i, (r, v) in enumerate(((210, 30), (180, -45))):
        a = u * v + i * 90
        t.arc(cx, cy, r, a, a + 300 * k, _rvb(acc, 0.5 - 0.15 * i), 3)
    t.texte(cx, cy - 92, V.dit("CHAPITRE"), 22, _rvb("gris", k), "mono", "mm")
    num = f"{p['numero']:02d}"
    taille = int(round((190 * (1 + 0.25 * (1 - k))) / 4) * 4)
    t.texte(cx, cy + 10, num, taille, _rvb("texte", k), "titre", "mm")
    kk = sortie_douce((u - 0.5) / 0.5)
    t.texte(cx, cy + 150 + (1 - kk) * 16, p.get("titre", "").upper(), 34, _rvb(acc, kk), "titre", "mm")
    tot = p["total"]
    larg = 26 * tot + 14 * (tot - 1)
    for i in range(tot):
        x = cx - larg / 2 + i * 40
        fait = i < p["numero"] - 1
        cour = i == p["numero"] - 1
        a = sortie_douce((u - 0.3 - i * 0.06) / 0.3)
        if cour:
            t.rect(x - 4, t.h - 84, 34, 14, fond=_rvb(acc, a), r=7, ep=1)
        else:
            t.rect(x, t.h - 82, 26, 10, fond=_rvb("vert" if fait else "gris2", a * (0.9 if fait else 0.6)), r=5, ep=1)


def v_accroche(t, u, d, p, acc):
    mots, esp = V.mots((p.get("texte") or "").upper()), V.espace()
    if not mots:
        return
    lignes, cour = [], []
    for m in mots:
        if len(cour) >= 2 or (cour and sum(len(x) for x in cour) + len(m) > 11):
            lignes.append(cour)
            cour = []
        cour.append(m)
    lignes.append(cour)
    base = 118 if len(lignes) <= 2 else 96
    h_ligne = base * 1.12
    y0 = t.h / 2 - h_ligne * (len(lignes) - 1) / 2
    flash = max([1 - _cl((u - (0.12 + n * 0.2) - 0.16) / 0.25) for n in range(len(mots)) if u > 0.12 + n * 0.2 + 0.12] + [0.0])
    if flash > 0:                                          # éclair d'impact, DESSOUS le texte
        t.rect(0, 0, t.w, t.h, fond=_rvb(acc, 0.10 * flash), r=14, ep=1)
    n = 0
    for i, ligne in enumerate(lignes):
        larg = sum(t.largeur(m + esp, base) for m in ligne)
        x = t.w / 2 - larg / 2
        for m in ligne:
            t0 = 0.12 + n * 0.2
            k = _cl((u - t0) / 0.16)
            if k > 0:
                taille = int(round(base * (1 + 0.55 * (1 - sortie_douce(k))) / 4) * 4)
                dernier = n == len(mots) - 1
                coul = acc if dernier else "texte"
                tremble = (math.sin(u * 90 + n) * 6 * (1 - k)) if k < 1 else 0
                w = t.largeur(m, base)
                t.texte(x + w / 2 + tremble, y0 + i * h_ligne, m, taille, _rvb(coul, min(1, k * 1.6)), "titre", "mm")
            x += t.largeur(m + esp, base)
            n += 1
    for j in range(3):                                     # éclats « glitch »
        ph = (u * 3.1 + j * 0.37) % 1
        if ph < 0.12:
            yy = (math.sin(j * 7.3 + int(u * 3.1)) * 0.5 + 0.5) * t.h
            t.rect(20, yy, t.w - 40, 4, fond=_rvb(acc, 0.35), r=1, ep=1)


def v_avant_apres(t, u, d, p, acc):
    mi = t.w / 2
    for cote, (titre, items, coul, signe, t0) in enumerate(((V.dit("AVANT"), p["avant"], "rouge", "×", 0.15), (V.dit("APRÈS"), p["apres"], "vert", "✓", 1.1))):
        x0 = 30 if cote == 0 else mi + 14
        k = sortie_douce((u - t0) / 0.45)
        if k <= 0:
            continue
        w = mi - 44
        t.rect(x0, 30 + (1 - k) * 30, w, t.h - 60, contour=_rvb(coul, 0.7 * k), fond=_rvb(coul, 0.06 * k), ep=2, r=14)
        t.texte(x0 + w / 2, 74 + (1 - k) * 30, titre, 34, _rvb(coul, k), "titre", "mm")
        for i, it in enumerate(items):
            kk = sortie_douce((u - t0 - 0.35 - i * 0.28) / 0.35)
            if kk <= 0:
                continue
            y = 150 + i * 150
            t.cercle(x0 + 44, y + 26, 20, contour=_rvb(coul, kk), fond=_rvb(coul, 0.2 * kk), ep=2)
            t.texte(x0 + 44, y + 26, signe, 22, _rvb(coul, kk), "corps", "mm")
            for j, l in enumerate(_couper(t, it, 24, w - 110)[:3]):
                t.texte(x0 + 82, y + 12 + j * 30, l, 24, _rvb("texte" if cote else "gris", kk), "corps")
            if cote == 0 and u > t0 + 0.9 + i * 0.28:          # les problèmes se barrent
                ll = min(t.largeur(_couper(t, it, 24, w - 110)[0], 24, "corps"), w - 110) * _cl((u - t0 - 0.9 - i * 0.28) / 0.3)
                t.ligne([(x0 + 82, y + 26), (x0 + 82 + ll, y + 26)], _rvb("rouge", 0.8), 3)
    if u > 1.0:                                                # flèche de bascule
        k = sortie_douce((u - 1.0) / 0.3)
        t.cercle(mi, t.h / 2, 26 * k, fond=_rvb(acc, k))
        t.texte(mi, t.h / 2, "→", 30, _rvb("fond_bas", k), "titre", "mm")


def v_barres(t, u, d, p, acc):
    _cadre(t, acc, V.dit("comparatif"), p.get("unite", "").upper())
    barres = p["barres"]
    vmax = max([b[1] for b in barres] + [1e-9])
    meilleur = max(range(len(barres)), key=lambda i: barres[i][1])
    pas = min(110, 540 / max(1, len(barres)))
    for i, (lab, val) in enumerate(barres):
        y = 90 + i * pas
        k = sortie_douce((u - 0.3 - i * 0.18) / 1.1)
        coul = acc if i == meilleur else "gris2"
        t.texte(44, y + 10, lab.upper(), 18, _rvb("gris", min(1, k * 3)), "mono")
        lmax = t.w - 260
        t.rect(44, y + 40, lmax, 30, fond=_rvb("carte2"), r=8, ep=1)
        if k > 0:
            t.rect(44, y + 40, max(16, lmax * val / vmax * k), 30, fond=_rvb(coul, 0.95), r=8, ep=1)
        v = val * k
        txt = (f"{v:,.0f}" if vmax >= 20 else f"{v:.1f}").replace(",", " ").replace(".", ",")
        t.texte(t.w - 44, y + 55, txt + (" " + p["unite"] if p.get("unite") else ""), 26, _rvb("texte" if i == meilleur else "gris", min(1, k * 2)), "titre", "rm")


def v_chat(t, u, d, p, acc):
    px, pw = t.w / 2 - 230, 460
    t.rect(px, 16, pw, t.h - 32, contour=_rvb("gris2"), fond=_rvb("carte"), ep=3, r=36)
    t.rect(px + 20, 40, pw - 40, 50, fond=_rvb("carte2"), r=12, ep=1)
    t.cercle(px + 50, 65, 15, fond=_rvb(acc))
    t.texte(px + 50, 65, "H", 16, _rvb("fond_bas"), "titre", "mm")
    t.texte(px + 76, 65, "HAPPY", 18, _rvb("texte"), "titre", "lm")
    t.texte(px + pw - 36, 65, V.dit("en ligne"), 13, _rvb("vert"), "mono", "rm")
    y = 116
    for i, (qui, txt) in enumerate(p["messages"]):
        t0 = 0.3 + i * 1.0
        k = sortie_douce((u - t0) / 0.3)
        if k <= 0:
            break
        lignes = _couper(t, txt, 20, pw - 150)[:3]
        lw = max(t.largeur(l, 20, "corps") for l in lignes) + 32
        hb = 18 + 27 * len(lignes)
        moi = qui == "toi"
        x = px + pw - 26 - lw if moi else px + 26
        if not moi and u - t0 < 0.4:
            t.rect(x, y, 80, 40, fond=_rvb("carte2", k), r=18, ep=1)
            for j in range(3):
                t.cercle(x + 22 + j * 18, y + 20, 4, fond=_rvb("gris", 0.4 + 0.6 * (0.5 + 0.5 * math.sin(u * 10 - j))))
        else:
            t.rect(x, y + (1 - k) * 16, lw, hb, fond=_rvb(acc, 0.9 * k) if moi else _rvb("carte2", k), r=16, ep=1)
            for j, l in enumerate(lignes):
                t.texte(x + 16, y + 10 + j * 27 + (1 - k) * 16, l, 20, _rvb("fond_bas" if moi else "texte", k), "corps")
        y += hb + 16


def v_chronologie(t, u, d, p, acc):
    etapes = p["etapes"]
    n = len(etapes)
    x0, x1, y = 130, t.w - 130, t.h / 2
    t.ligne([(x0, y), (x1, y)], _rvb("ligne"), 6)
    k = douce((u - 0.2) / (0.6 + 0.45 * n))
    t.ligne([(x0, y), (x0 + (x1 - x0) * k, y)], _rvb(acc), 6)
    for i, e in enumerate(etapes):
        x = x0 + (x1 - x0) * (i / max(1, n - 1))
        atteint = k * (n - 1) >= i - 0.01 if n > 1 else k > 0.5
        pop = sortie_douce((u - 0.2 - (0.6 + 0.45 * n) * (i / max(1, n - 1))) / 0.3) if atteint else 0
        t.cercle(x, y, 18 + 6 * pop, contour=_rvb(acc if atteint else "gris2"), fond=_rvb(acc if atteint else "carte2", 1 if atteint else 0.9), ep=3)
        t.texte(x, y, str(i + 1), 18, _rvb("fond_bas" if atteint else "gris"), "titre", "mm")
        haut = i % 2 == 0
        yy = y - 90 if haut else y + 90
        if pop > 0:
            lignes = _couper(t, e, 28, 190)[:2]
            for j, l in enumerate(lignes):
                xl = min(max(x, 20 + t.largeur(l, 28) / 2), t.w - 20 - t.largeur(l, 28) / 2)     # jamais coupé au bord
                t.texte(xl, yy + (j - (len(lignes) - 1) / 2) * 34 + (1 - pop) * (12 if haut else -12), l, 28, _rvb("texte", pop), "titre", "mm")
            t.ligne([(x, y + (-24 if haut else 24)), (x, yy + (32 if haut else -32))], _rvb(acc, 0.5 * pop), 2)
    ph = (u * 0.5) % 1
    t.cercle(x0 + (x1 - x0) * k, y, 10 + 24 * ph, contour=_rvb(acc, 1 - ph), ep=2)


def v_schema(t, u, d, p, acc):
    """Une idée au centre, ses parties autour : les liens se tracent, puis chaque partie apparaît."""
    branches, cx, cy = p["branches"], t.w / 2, t.h / 2
    n = len(branches)
    for i, b in enumerate(branches):
        a = math.radians(-90 + 360 * i / n + (45 if n == 4 else 90 if n == 2 else 0))
        k = sortie_douce((u - 0.6 - i * 0.3) / 0.5)
        if k <= 0:
            continue
        lignes = _couper(t, b, 26, 210)[:2]
        l, h = max(t.largeur(x, 26, "corps") for x in lignes) + 44, 26 + 36 * len(lignes)
        x = min(max(cx + math.cos(a) * 310, l / 2 + 16), t.w - l / 2 - 16)
        y = min(max(cy + math.sin(a) * 235, h / 2 + 16), t.h - h / 2 - 16)
        t.ligne([(cx, cy), (cx + (x - cx) * k, cy + (y - cy) * k)], _rvb(acc, 0.7), 4)
        ph = (u * 0.5 + i / n) % 1                                    # un point parcourt le lien
        t.cercle(cx + (x - cx) * ph, cy + (y - cy) * ph, 5, fond=_rvb(acc, k * (1 - ph)))
        kk = sortie_douce((u - 0.9 - i * 0.3) / 0.35)
        if kk > 0:
            t.rect(x - l / 2, y - h / 2, l, h, contour=_rvb(acc, 0.8 * kk), fond=(*C["carte"], int(255 * kk)), ep=2, r=14)
            for j, x_ in enumerate(lignes):
                t.texte(x, y + (j - (len(lignes) - 1) / 2) * 36, x_, 26, _rvb("texte", kk), "corps", "mm")
    k = sortie_douce((u - 0.1) / 0.5)
    lignes = _couper(t, p["centre"], 34, 250, "titre")[:3]
    l, h = max(t.largeur(x, 34) for x in lignes) + 60, 40 + 44 * len(lignes)
    if k > 0:
        t.rect(cx - l / 2 * k, cy - h / 2 * k, l * k, h * k, fond=(*C[acc], int(255 * k)), r=18, ep=1)
        for j, x_ in enumerate(lignes):
            t.texte(cx, cy + (j - (len(lignes) - 1) / 2) * 44, x_, 34, _rvb("fond_haut", _cl(k * 2 - 1)), "titre", "mm")


def besoin(sc) -> float:
    """Temps (s) dont l'illustration a besoin pour jouer toute son animation (elle est accélérée si la scène est plus courte)."""
    p, v = sc["params"], sc["visuel"]
    n = lambda k: len(p.get(k) or [])
    return {"chapitre": 1.2, "accroche": 0.45 + 0.2 * len((p.get("texte") or "").split()), "plan": 1.9 + 0.45 * n("etapes"),
            "liste": 1.0 + 0.3 * n("items"), "bouclier": 1.7 + 0.4 * n("lignes"), "chronologie": 1.1 + 0.45 * n("etapes"),
            "chat": 0.6 + 1.0 * n("messages"), "console": 1.3 + 1.5 * n("echanges"), "cartes": 2.9, "telephone": 2.4,
            "avant_apres": 2.6, "barres": 1.4 + 0.18 * n("barres"), "jauge": 1.8, "compteur": 2.0, "schema": 1.4 + 0.3 * n("branches")}.get(v, 1.5)


DESSINS = {"chapitre": v_chapitre, "accroche": v_accroche, "avant_apres": v_avant_apres, "barres": v_barres, "chat": v_chat, "chronologie": v_chronologie,
           "titre": v_titre, "console": v_console, "plan": v_plan, "jauge": v_jauge, "compteur": v_compteur,
           "telephone": v_telephone, "globe": v_globe, "voix": v_voix, "bouclier": v_bouclier, "cartes": v_cartes, "liste": v_liste, "schema": v_schema}


# ---------------------------------------------------------------- image complète
class Rendu:
    def __init__(self, scenes, temps, mots, duree, graine=5):
        from PIL import Image, ImageDraw
        self.Image, self.ImageDraw = Image, ImageDraw
        self.scenes, self.temps, self.mots, self.duree = scenes, temps, mots, duree
        self.m = m = V.mise()
        self.L, self.H, self.carte = m["L"], m["H"], m["carte"]
        L, H = self.L, self.H
        self.fond = self._fond()
        rng = np.random.default_rng(graine)
        self.particules = [(rng.uniform(0, L), rng.uniform(0, H), rng.uniform(6, 22), rng.uniform(1, 2.6), rng.uniform(0, 6.3)) for _ in range(46)]
        self.traits = [(rng.uniform(40, L - 40), rng.uniform(0, H), rng.uniform(60, 200), rng.uniform(20, 60)) for _ in range(7)]
        self.faisceau = self._faisceau()
        self.halos = {}
        self.chapitres = []                                # (index de scène, numéro, total, titre)
        for i, sc in enumerate(scenes):
            if sc["visuel"] == "chapitre":
                self.chapitres.append((i, sc["params"]["numero"], sc["params"]["total"], sc["params"]["titre"]))

    def _halo(self, acc):
        """Lueur douce de la couleur de la scène derrière l'illustration (préparée une fois par couleur)."""
        if acc not in self.halos:
            from PIL import ImageFilter
            m = 60
            a = self.Image.new("L", (self.carte[2] + 2 * m, self.carte[3] + 2 * m), 0)
            self.ImageDraw.Draw(a).rounded_rectangle([m, m, m + self.carte[2], m + self.carte[3]], radius=24, outline=90, width=26)
            a = a.filter(ImageFilter.GaussianBlur(26))
            img = self.Image.new("RGBA", a.size, (*C[acc], 0))
            img.putalpha(a)
            self.halos[acc] = img
        return self.halos[acc]

    def _faisceau(self):
        """Balayage lumineux des changements de scène : une bande douce et inclinée (préparée une fois)."""
        from PIL import ImageFilter
        w, h = 520, self.carte[3] + 160
        a = self.Image.new("L", (w, h), 0)
        dd = self.ImageDraw.Draw(a)
        dd.polygon([(300, 0), (360, 0), (160, h), (100, h)], fill=120)
        dd.polygon([(322, 0), (338, 0), (138, h), (122, h)], fill=255)
        a = a.filter(ImageFilter.GaussianBlur(14))
        img = self.Image.new("RGBA", (w, h), (225, 238, 255, 0))
        img.putalpha(a.point(lambda v: int(v * 0.55)))
        return img

    def _fond(self):
        L, H = self.L, self.H
        clair = sum(C["fond_haut"]) > 380                       # sur un fond clair, ni lueurs ni bords sombres
        y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        x = np.linspace(0, 1, L, dtype=np.float32)[None, :]
        haut, bas = np.array(C["fond_haut"], np.float32), np.array(C["fond_bas"], np.float32)
        img = haut[None, None, :] * (1 - y[..., None]) + bas[None, None, :] * y[..., None]
        rouge = np.exp(-(((x - 0.95) / 0.45) ** 2 + ((y - 0.82) / 0.3) ** 2))[..., None] * np.array([46, 8, 14], np.float32)
        bleu = np.exp(-(((x - 0.15) / 0.5) ** 2 + ((y - 0.2) / 0.35) ** 2))[..., None] * np.array([6, 22, 40], np.float32)
        vignette = (1 - 0.45 * ((x - 0.5) ** 2 * 2.2 + (y - 0.5) ** 2 * 1.6))[..., None]
        img = np.repeat(img, L, axis=1) if clair else (img + rouge + bleu) * vignette
        img[::96, :, :] += -5 if clair else 5
        img[:, ::96, :] += -5 if clair else 5
        return self.Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")

    def scene_a(self, tg):
        k = 0
        while k + 1 < len(self.temps) and tg >= self.temps[k + 1][0]:
            k += 1
        return k, tg - self.temps[k][0], self.temps[k][1]

    def image(self, tg):
        L, H, m = self.L, self.H, self.m
        img = self.fond.copy()
        d = self.ImageDraw.Draw(img, "RGBA")
        # --- vie du fond : particules, traits de lumière, barre de progression
        for x, y, v, r, ph in self.particules:
            yy = (y - tg * v) % H
            d.ellipse([x - r, yy - r, x + r, yy + r], fill=(150, 200, 240, int(40 + 50 * (0.5 + 0.5 * math.sin(tg * 1.3 + ph)))))
        for x, y, lg, v in self.traits:
            yy = (y + tg * v) % (H + lg) - lg
            d.line([(x, yy), (x, yy + lg)], fill=(120, 170, 220, 40), width=2)
        prog = _cl(tg / max(0.1, self.duree))
        b0, b1, by = m["barre"]
        bx = b0 + (b1 - b0) * prog
        d.line([(b0, by), (b1, by)], fill=(90, 110, 140, 110), width=2)
        d.line([(b0, by), (bx, by)], fill=(*C["rouge"], 230), width=3)
        d.ellipse([bx - 4, by - 4, bx + 4, by + 4], fill=(*C["texte"], 255))
        # --- scène
        k, u, dur = self.scene_a(tg)
        ch = [c for c in self.chapitres if c[0] <= k]
        if ch and k < len(self.scenes) - 1:
            _i, num, tot, titre = ch[-1]
            d.text(m["tete"], f"CH {num}/{tot} · {titre.upper()}"[:40], font=police(18, "mono"), fill=(*C["texte"], 210))
        sc = self.scenes[k]
        entree = sortie_douce(u / 0.55)
        sortie = 1 - douce((u - (dur - 0.3)) / 0.3) if k + 1 < len(self.scenes) else 1.0
        alpha = entree * sortie
        acc = sc["couleur"]
        toile = Toile(self.carte[2], self.carte[3])
        vitesse = max(1.0, besoin(sc) / max(0.8, dur - 0.5))      # l'animation finit toujours avant la fin de la scène
        DESSINS[sc["visuel"]](toile, u * vitesse, dur * vitesse, sc["params"], acc)
        carte = toile.rendu()
        z = 1.0 + 0.035 * douce(u / max(1.0, dur))                 # zoom lent : la « caméra » avance
        if z > 1.001:
            cw, ch = int(self.carte[2] * z), int(self.carte[3] * z)
            carte = carte.resize((cw, ch), self.Image.BILINEAR)
        else:
            cw, ch = self.carte[2], self.carte[3]
        halo = self._halo(acc)
        if alpha < 1:
            a = carte.getchannel("A").point(lambda v: int(v * alpha))
            carte.putalpha(a)
            halo = halo.copy()
            halo.putalpha(halo.getchannel("A").point(lambda v: int(v * alpha)))
        img.paste(halo, (self.carte[0] - 60, int(self.carte[1] - 60 + (1 - entree) * 50)), halo)
        img.paste(carte, (self.carte[0] - (cw - self.carte[2]) // 2, int(self.carte[1] - (ch - self.carte[3]) // 2 + (1 - entree) * 50)), carte)
        x0, y0, cw, ch = self.carte[0], int(self.carte[1] + (1 - entree) * 50), self.carte[2], self.carte[3]
        coul = (*C[acc], int(230 * alpha))
        for (cx, cy, sx, sy) in ((x0 - 12, y0 - 12, 1, 1), (x0 + cw + 12, y0 - 12, -1, 1), (x0 - 12, y0 + ch + 12, 1, -1), (x0 + cw + 12, y0 + ch + 12, -1, -1)):
            d.line([(cx, cy + sy * 34), (cx, cy), (cx + sx * 34, cy)], fill=coul, width=3)       # coins lumineux
        ys = y0 + 20 + ((tg * 0.33) % 1) * (ch - 40)                                              # ligne de balayage
        d.line([(x0 + 14, ys), (x0 + cw - 14, ys)], fill=(*C[acc], int(26 * alpha)), width=2)
        if u < 0.8 and k > 0:                               # balayage lumineux du changement de scène
            bx = int(-520 + (L + 520) * douce(u / 0.8))
            img.paste(self.faisceau, (bx, self.carte[1] - 80), self.faisceau)
        self._textes(d, sc, u, alpha)
        self._sous_titres(d, tg)
        mention, f = V.dit(V.MENTION), police(24, "corps")         # toujours visible, dans la langue de la vidéo
        x, y = m["mention"]
        d.rounded_rectangle([x, y - 19, x + d.textlength(mention, font=f) + 28, y + 19], radius=19, fill=(*C["carte"], 235), outline=(*C["gris"], 255), width=2)
        d.text((x + 14, y), mention, font=f, fill=(*C["texte"], 255), anchor="lm")
        d.text((L - 40, m["pied"]), "H.A.P.P.Y.", font=police(30, "titre"), fill=(*C["texte"], 230), anchor="ra")
        return img

    def _textes(self, d, sc, u, alpha):
        if sc["visuel"] == "chapitre":                     # la carte dit déjà tout
            return
        acc = C[sc["couleur"]]
        x0, y, droite, taille, pas = self.m["texte"]
        if sc["etape"]:
            a = int(255 * alpha * _cl(u / 0.4))
            d.ellipse([x0 - 16, y + 9, x0 - 4, y + 21], fill=(*acc, a))
            d.text((x0 + 8, y + 15), sc["etape"], font=police(26, "mono"), fill=(*acc, a), anchor="lm")
            d.line([(x0 - 20, y - 6), (x0 - 20, y + 200)], fill=(*acc, int(150 * alpha)), width=3)
        f = police(taille, "titre")
        x, ligne_y, lignes = x0, y + 48, [[]]
        for mot in V.mots(sc["titre"]):
            w = d.textlength(mot + V.espace(), font=f)
            if x + w > droite and lignes[-1]:
                lignes.append([])
                x = x0
            lignes[-1].append((mot, x, w))
            x += w
        cles = {c.lower() for c in sc["cles"]}
        n = 0
        for i, ligne in enumerate(lignes):
            for mot, x, w in ligne:
                kk = sortie_douce((u - 0.15 - n * 0.06) / 0.35) * alpha
                n += 1
                yy = ligne_y + i * pas + (1 - kk) * 14
                d.text((x, yy), mot, font=f, fill=(*C["texte"], int(255 * kk)))
                if mot.strip(".,!?:;«»").lower() in cles or any(c in mot.lower() for c in cles if len(c) > 3):
                    s = _cl((u - 0.7) / 0.5)
                    lw = d.textlength(mot, font=f)
                    d.line([(x, yy + taille + 12), (x + lw * s, yy + taille + 12)], fill=(*acc, int(255 * alpha)), width=5)
        sy = ligne_y + len(lignes) * pas + 22
        f2 = police(28, "mono")
        mots, cour, lg = V.mots(sc["sous_titre"]), "", []
        for m in mots:
            if d.textlength((cour + V.espace() + m).strip(), font=f2) > droite - x0 - 20 and cour:
                lg.append(cour)
                cour = m
            else:
                cour = (cour + V.espace() + m).strip()
        lg.append(cour)
        a = int(200 * alpha * _cl((u - 0.45) / 0.4))
        for i, l in enumerate(lg[:3]):
            d.text((x0, sy + i * 38), l, font=f2, fill=(*C["texte2"], a))

    def _sous_titres(self, d, tg):
        mots = self.mots
        cour = None
        for i, (t0, t1, mot, bloc) in enumerate(mots):
            if t0 <= tg < t1 + 0.25:
                cour = i
        if cour is None:
            return
        bloc = mots[cour][3]
        groupe = [(i, m) for i, m in enumerate(mots) if m[3] == bloc]
        f = police(60, "titre")
        larg = [d.textlength(m[2], font=f) + 36 for _, m in groupe]
        total = sum(larg) + 16 * (len(groupe) - 1)
        x = self.L / 2 - total / 2
        y = self.m["sous_titres"]
        for (i, m), w in zip(groupe, larg):
            visible = tg >= m[0] - 0.02
            if not visible:
                x += w + 16
                continue
            pop = sortie_douce((tg - m[0]) / 0.12)
            actif = i == cour and tg < m[1] + 0.25
            fond = (62, 120, 178, 240) if actif else (14, 20, 30, 215)
            dy = -6 * (1 - pop)
            d.rounded_rectangle([x, y - 44 + dy, x + w, y + 44 + dy], radius=8, fill=fond)
            d.text((x + w / 2, y + dy), m[2], font=f, fill=(255, 255, 255, 255), anchor="mm")
            x += w + 16


# ---------------------------------------------------------------- son
# Prononciation : ce que les voix françaises lisent mal (seulement pour la VOIX ; les sous-titres gardent l'écriture normale)
PRONONCIATION = [(r"\bPC\b", "pécé"), (r"\bIA\b", "i a"), (r"\bWi-?Fi\b", "wifi"), (r"\bBTS\b", "bétéèsse"), (r"\bSIO\b", "èss i o"),
                 (r"\bOSI\b", "o èss i"), (r"\bDNS\b", "dé ène èss"), (r"\bRAM\b", "rame"), (r"\bGitHub\b", "guite heub"),
                 (r"\bGroq\b", "grok"), (r"\bGPL\b", "gé pé èl"), (r"\bSHA-?256\b", "sha deux cent cinquante-six"),
                 (r"\bTikTok\b", "tic toc"), (r"\bReels\b", "rils"), (r"\bSiri\b", "siri"), (r"\bH\.A\.P\.P\.Y\.?", "Happy")]
VOIX_VIDEO = {"voix_vitesse": 1.12, "voix_piper_longueur": 0.96, "voix_piper_pause": 0.16}    # plus vif qu'en conversation


def texte_pour_voix(texte: str) -> str:
    for motif, dit in PRONONCIATION if V.CTX["langue"] == "fr" else ():
        texte = re.sub(motif, dit, texte)
    return getattr(_core, "_texte_pour_voix", lambda x: x)(texte) or texte


_verrou_voix = threading.Lock()


def _voix_scene(texte: str, dossier: str, i: int):
    """La réplique dite par HAPPY (voix d'homme naturelle si installée, sinon Kokoro ou Piper), un peu plus vive qu'en conversation -> 48 kHz, ou None."""
    chemin = os.path.join(dossier, f"voix_{i}.wav")
    cfg = _core.CONFIG
    with _verrou_voix:
        avant = {k: cfg.get(k) for k in VOIX_VIDEO}
        cfg.update(VOIX_VIDEO)
        try:
            import happy_langue
            with happy_langue.en_langue(V.CTX["langue"]):
                a_dire = texte_pour_voix(texte)
            if not V.synthese(_core, a_dire, chemin):
                return None
            a, taux = montage.lire_wav(chemin)
            return montage.reechantillonner(a, taux)
        except Exception:
            _core.logger.warning("Vidéo explicative : voix indisponible pour la scène %d.", i + 1)
            return None
        finally:
            for k, v in avant.items():
                if v is None:
                    cfg.pop(k, None)
                else:
                    cfg[k] = v


def _norm_mot(m: str) -> str:
    import unicodedata
    m = unicodedata.normalize("NFD", m.lower())
    return re.sub(r"[\W_]", "", "".join(c for c in m if unicodedata.category(c) != "Mn"))


def aligner(a, mots: list):
    """Moments où chaque mot du texte est VRAIMENT dit, d'après Whisper (si installé sur le PC) : [(début, fin)] ou None."""
    ec = getattr(_core, "_ecoute", None)
    if a is None or ec is None or not getattr(ec, "whisper_installe", getattr(ec, "installe", lambda: False))():
        return None
    try:
        import difflib
        m = getattr(ec, "charger_whisper", ec.charger)()          # Whisper : il donne l'instant de chaque mot
        if m is None:
            return None
        audio16 = np.asarray(a[::3], dtype=np.float32)
        segs, _info = m.transcribe(audio16, language=V.CTX["langue"], word_timestamps=True, beam_size=1, condition_on_previous_text=False)
        dits = [(w.start, w.end, _norm_mot(w.word)) for s in segs for w in (s.words or []) if _norm_mot(w.word)]
        if not dits:
            return None
        cibles = [_norm_mot(x) for x in mots]
        sm = difflib.SequenceMatcher(None, cibles, [d[2] for d in dits], autojunk=False)
        temps = [None] * len(mots)
        for bloc in sm.get_matching_blocks():
            for k in range(bloc.size):
                temps[bloc.a + k] = (dits[bloc.b + k][0], dits[bloc.b + k][1])
        connus = [i for i, x in enumerate(temps) if x]
        if len(connus) < max(2, len(mots) // 3):
            return None
        for i in range(len(mots)):                     # les mots non reconnus : entre leurs voisins
            if temps[i] is None:
                av = max([j for j in connus if j < i], default=None)
                ap = min([j for j in connus if j > i], default=None)
                t0 = temps[av][1] if av is not None else max(0.0, temps[ap][0] - 0.3)
                t1 = temps[ap][0] if ap is not None else temps[av][1] + 0.3
                temps[i] = (t0, max(t0 + 0.05, t1))
        return temps
    except Exception:
        _core.logger.warning("Vidéo explicative : alignement Whisper impossible, timing estimé.")
        return None


def _bornes_parole(a: np.ndarray):
    """Début et fin de la parole dans la réplique (en secondes), d'après l'énergie."""
    if a is None or not len(a):
        return 0.0, 0.0
    f = int(TA * 0.02)
    n = len(a) // f
    if n == 0:
        return 0.0, len(a) / TA
    e = np.sqrt((a[:n * f].reshape(n, f) ** 2).mean(axis=1))
    seuil = max(1e-4, e.max() * 0.08)
    ok = np.nonzero(e > seuil)[0]
    if not len(ok):
        return 0.0, len(a) / TA
    return ok[0] * f / TA, (ok[-1] + 1) * f / TA


def calculer(scenes, dossier: str, avec_voix: bool = True):
    """Durées des scènes, voix et mots datés (pour les sous-titres)."""
    temps, voix, mots, t = [], [], [], 0.0
    bloc = 0
    for i, sc in enumerate(scenes):
        a = _voix_scene(sc["voix"], dossier, i) if avec_voix else None
        debut_voix = 0.45 if i == 0 else 0.28                 # rythme réseau social : la voix arrive tout de suite
        liste = []
        for m in V.mots(sc["voix"]):                           # « majordome ? » : la ponctuation reste collée au mot
            if liste and re.fullmatch(r"[?!:;»…]+", m):
                liste[-1] += "\u202f" + m
            else:
                liste.append(m)
        if a is not None:
            d0, d1 = _bornes_parole(a)
            a = a[int(d0 * TA): int(min(len(a), (d1 + 0.12) * TA))]     # blancs de début et de fin coupés
            duree_parole = len(a) / TA
            duree = debut_voix + duree_parole + 0.32
            align = aligner(a, liste)
        else:
            duree_parole = max(1.2, len(sc["voix"]) / 7.5 if V.CTX["langue"] == "ja" else len(liste) / 2.9)
            duree = debut_voix + duree_parole + 0.4
            align = None
        duree = max(duree, {"accroche": 2.2, "titre": 2.8}.get(sc["visuel"], 2.6))
        temps.append((t, duree))
        voix.append((t + debut_voix, a))
        if align is None:
            poids = np.array([len(m) + 2 for m in liste], np.float32)
            bornes = np.concatenate([[0], np.cumsum(poids)]) / poids.sum() * duree_parole
            align = [(bornes[j], bornes[j + 1]) for j in range(len(liste))]
        n_bloc = 0
        for j, m in enumerate(liste):
            if n_bloc == 0 or n_bloc >= 3 or (j and re.search(r"[.,;:!?…]$", liste[j - 1])):
                bloc += 1
                n_bloc = 0
            n_bloc += 1
            mots.append((t + debut_voix + align[j][0], t + debut_voix + align[j][1], m.strip("«»\""), bloc))
        t += duree
    return temps, voix, mots, t


def bande_son(temps, voix, duree):
    n = int(duree * TA) + TA
    mix = np.zeros(n, np.float32)
    parole = np.zeros(n, np.float32)
    for t0, a in voix:
        if a is None:
            continue
        i = int(t0 * TA)
        a = a[: max(0, n - i)]
        mix[i:i + len(a)] += a * 0.95
        parole[i:i + len(a)] = np.maximum(parole[i:i + len(a)], 1.0)
    try:
        musique = montage.musique(duree + 1.0)[:n]
    except Exception:
        musique = np.zeros(n, np.float32)
    k = int(0.25 * TA)
    lisse = np.convolve(parole, np.ones(k, np.float32) / k, mode="same")
    mix[:len(musique)] += musique * (0.32 - 0.22 * np.clip(lisse[:len(musique)], 0, 1))
    try:
        w = montage.whoosh() * 0.5
        for t0, _d in temps[1:]:
            i = max(0, int((t0 - 0.15) * TA))
            mix[i:i + len(w)] += w[: max(0, n - i)]
    except Exception:
        pass
    env = np.ones(n, np.float32)
    env[-TA:] = np.linspace(1, 0, TA)
    mix *= env
    pic = float(np.max(np.abs(mix))) or 1.0
    return np.clip(mix / max(1.0, pic / 0.95), -1, 1)


# ---------------------------------------------------------------- fabrication
def fabriquer(scenes, sortie: str, progression=None, avec_voix: bool = True, limite_s: float = None, options: dict = None) -> dict:
    """La vidéo MP4, dans le format, le style, la langue et avec la voix choisis (`options`, voir happy_video)."""
    with V.contexte(V.options(options), C, _polices):
        return _fabriquer(scenes, sortie, progression, avec_voix, limite_s)


def apercus(scenes, options: dict, largeur: int = 0) -> list:
    """Une image JPEG par scène, animation finie : ce que la vidéo montrera, sans rien exporter."""
    import io
    with V.contexte(V.options(options), C, _polices):
        temps, _voix, mots, duree = calculer(scenes, "", avec_voix=False)
        rendu, r = Rendu(scenes, temps, mots, duree), []
        for t0, d in temps:
            img = rendu.image(t0 + max(d * 0.5, d - 0.7))
            l = largeur or (640 if img.width > img.height else 360)
            f = io.BytesIO()
            img.resize((l, round(img.height * l / img.width))).save(f, "JPEG", quality=82)
            r.append(f.getvalue())
    return r


def _fabriquer(scenes, sortie, progression, avec_voix, limite_s) -> dict:
    import tempfile
    import wave
    import shutil
    ffmpeg = montage.trouver_ffmpeg()
    if not ffmpeg:
        return {"ok": False, "message": "ffmpeg introuvable : installe le paquet « imageio-ffmpeg »."}
    prog = progression or (lambda x: None)
    scenes = valider(scenes)
    dossier = tempfile.mkdtemp(prefix="happy_explication_")
    try:
        temps, voix, mots, duree = calculer(scenes, dossier, avec_voix)
        if limite_s:
            duree = min(duree, limite_s)
        audio = bande_son(temps, voix, duree)
        chemin_audio = os.path.join(dossier, "son.wav")
        with wave.open(chemin_audio, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(TA)
            w.writeframes((audio * 32767).astype("<i2").tobytes())
        prog(0.05)
        rendu = Rendu(scenes, temps, mots, duree)
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{V.mise()['L']}x{V.mise()['H']}", "-r", str(IPS), "-i", "-",
               "-i", chemin_audio, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "160k", "-shortest", "-metadata", f"comment={V.dit(V.MENTION)} (HAPPY)", "-metadata", f"title={scenes[0]['titre']}", "-movflags", "+faststart", sortie]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, **montage.options_processus())
        nb = int(duree * IPS)
        couverture = None
        try:
            for f in range(nb):
                img = rendu.image(f / IPS)
                if couverture is None and len(temps) > 1 and f / IPS >= temps[1][0] + 2.2:
                    couverture = img.copy()
                proc.stdin.write(img.tobytes())
                if f % 15 == 0:
                    prog(0.05 + 0.95 * f / max(1, nb))
            proc.stdin.close()
            err = proc.stderr.read().decode("utf-8", "replace")
            code = proc.wait(timeout=120)
        except Exception as e:
            proc.kill()
            return {"ok": False, "message": f"Encodage interrompu : {e}"}
        if code != 0 or not os.path.isfile(sortie):
            return {"ok": False, "message": f"ffmpeg a échoué : {err.strip()[-300:]}"}
        r = {"ok": True, "chemin": sortie, "duree_s": round(duree, 1), "scenes": len(scenes),
             "voix": any(a is not None for _t, a in voix),
             "message": f"Vidéo explicative de {int(duree)} secondes prête : {sortie}"}
        if couverture is not None:
            couv = os.path.splitext(sortie)[0] + "_couverture.png"
            couverture.save(couv)
            r["couverture"] = couv
        return r
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


def _dossier_sortie() -> str:
    d = _core.CONFIG.get("demo_dossier") or os.path.join(__import__("happy_chemins").dossier_documents(), "Démos")
    os.makedirs(d, exist_ok=True)
    return d


def _dire(message: str):
    _etat["message"] = message
    _evenement()


def _ecrire(sujet: str, format_: str, duree: str, o: dict, source: str) -> dict:
    """{"scenes", "rapport"} : la présentation fournie, ou le studio. ValueError avec une phrase claire si l'IA ne donne rien d'utilisable."""
    toute_faite = PRESENTATION if duree == "courte" else PRESENTATION_LONGUE
    if not (sujet or source or format_ not in ("", "auto") or o["langue"] != "fr"):
        return {"scenes": toute_faite, "rapport": None}
    import happy_studio as ST
    if ST._core is None:
        ST.enregistrer(_core)
    try:
        with V.contexte(o, C, _polices):                        # la longueur des titres se mesure dans le bon format
            if duree == "courte":
                return ST.ecrire(sujet, format_, _dire, source)
            return ST.ecrire_long(sujet, format_, duree, _dire, source)
    except Exception as e:
        _core.logger.warning("Vidéo explicative : le studio n'a rien d'utilisable (%s).", e)
        if o["happy"] and o["langue"] == "fr":                  # un sujet sur HAPPY : la présentation écrite à la main convient
            _dire("Scénario inutilisable : je propose la présentation de HAPPY.")
            return {"scenes": toute_faite, "rapport": None}
        raise ValueError("L'IA n'a pas donné de scénario utilisable sur ce sujet. Réessaie, ou colle un extrait de cours.")


def lancer(sujet: str = "", format_: str = "auto", duree: str = "courte", options: dict = None, source: str = "") -> dict:
    """En arrière-plan : le scénario et un aperçu de chaque scène. La vidéo n'est fabriquée qu'après ton « oui » (exporter)."""
    import happy_studio as ST
    with _verrou:
        if _etat["en_cours"]:
            return {"ok": False, "message": "Une vidéo explicative est déjà en cours de fabrication."}
        _etat.update(en_cours=True, progression=0.0, message="Écriture du scénario…", t=time.time(), rapport=None)
        _apercu.clear()
    sujet, source = _texte(sujet, 200), str(source or "").strip()[:12000]
    duree = duree if duree in DUREES else "courte"
    o = V.options(dict(options or {}, happy=not source and ST.sur_happy(sujet)))
    _evenement()

    def tache():
        try:
            r = _ecrire(sujet, format_, duree, o, source)
            scenes = valider(r["scenes"])
            _dire("Dessin de l'aperçu…")
            images = apercus(scenes, o)
            _apercu.update(id=f"{time.time():.3f}", scenes=scenes, options=o, images=images, sujet=sujet, rapport=r["rapport"], t=time.time(), tours=0,
                           verifier=not o["happy"] and not source, voix=_voix_prevue(o))
            message, ok = f"Aperçu prêt : {len(scenes)} scènes. Regarde-le dans Réglages › Système, puis dis « oui » pour exporter la vidéo ou « non » pour l'abandonner.", True
        except ValueError as e:
            message, ok = str(e), False
        except Exception as e:
            _core.logger.exception("Vidéo explicative : aperçu impossible.")
            message, ok = f"Vidéo explicative impossible : {e}", False
        _etat.update(en_cours=False, progression=1.0, message=message, rapport=_apercu.get("rapport"))
        _evenement()
        _prevenir(message, ok)

    threading.Thread(target=tache, daemon=True, name="jarvis-explication").start()
    return {"ok": True, "message": "J'écris le scénario. Je te montre un aperçu avant de fabriquer la vidéo."}


def _voix_prevue(o: dict) -> str:
    """La voix qui parlera, ou "" si aucune voix de cette langue n'est installée (vidéo avec sous-titres seulement)."""
    if o["voix"] == "muette":
        return "muette"
    try:
        la = V.voix_possibles(_core, o["langue"])
    except Exception:
        _core.logger.exception("Vidéo explicative : voix illisibles.")
        la = []
    return o["voix"] if o["voix"] in la else (la[0] if la else "")


EXTRAIT = {"fr": "Bonjour. Je suis HAPPY. Voici ma voix pour tes vidéos.", "en": "Hello. I am HAPPY. This is my voice for your videos.",
           "es": "Hola. Soy HAPPY. Esta es mi voz para tus vídeos.", "de": "Hallo. Ich bin HAPPY. Das ist meine Stimme für deine Videos.",
           "ja": "こんにちは。HAPPYです。これが動画の声です。"}


def ecouter_voix(v: dict) -> dict:
    """Un court extrait de la voix choisie, joué par la page."""
    import base64
    import tempfile
    o = V.options({"langue": v.get("langue"), "voix": v.get("voix")})
    if o["voix"] == "muette":
        return {"ok": False, "message": "« Sans voix » : il n'y a rien à écouter."}
    if _etat["en_cours"]:
        return {"ok": False, "message": "Une vidéo est en préparation : écoute les voix juste après."}
    with tempfile.TemporaryDirectory() as d, _verrou_voix:
        chemin, avant = os.path.join(d, "extrait.wav"), dict(V.CTX)
        try:
            V.CTX.update(langue=o["langue"], voix=o["voix"])
            if not V.synthese(_core, EXTRAIT[o["langue"]], chemin):
                return {"ok": False, "message": "Aucune voix de cette langue n'est installée."}
            with open(chemin, "rb") as f:
                return {"ok": True, "son": "data:audio/wav;base64," + base64.b64encode(f.read()).decode("ascii")}
        finally:
            V.CTX.clear()
            V.CTX.update(avant)


def _prevenir(message: str, ok: bool):
    try:
        _core.notifier(("🎬 " if ok else "") + message, "info" if ok else "alerte")
    except Exception:
        pass


def _noter(libelle: str, detail: str, statut: str = "fait"):
    j = getattr(_core, "_journal", None)
    if j is not None:
        j.noter(libelle, detail, statut)


def apercu() -> dict:
    """Le scénario en attente, avec une image par scène, pour la page."""
    import base64
    if not _apercu:
        return {"ok": False, "message": "Aucun aperçu en attente."}
    return {"ok": True, "id": _apercu["id"], "options": _apercu["options"], "sujet": _apercu["sujet"], "verifier": _apercu["verifier"], "voix": _apercu["voix"],
            "problemes": (_apercu.get("rapport") or {}).get("problemes_restants") or [],
            "scenes": [{"titre": s["titre"], "sous_titre": s["sous_titre"], "voix": s["voix"], "image": "data:image/jpeg;base64," + base64.b64encode(i).decode("ascii")}
                       for s, i in zip(_apercu["scenes"], _apercu["images"])]}


def modifier(v: dict) -> dict:
    """Change le titre, le sous-titre ou la voix d'une scène de l'aperçu, ou la retire ; redessine son image."""
    if not _apercu or _etat["en_cours"]:
        return {"ok": False, "message": "Aucun aperçu en attente."}
    scenes = [dict(s) for s in _apercu["scenes"]]
    try:
        i = int(v.get("scene"))
        scenes[i]
    except (TypeError, ValueError, IndexError):
        return {"ok": False, "message": "Scène inconnue."}
    if v.get("retirer"):
        if len(scenes) < 2:
            return {"ok": False, "message": "Il faut garder au moins une scène."}
        scenes.pop(i)
        _apercu["images"].pop(i)
        _apercu["scenes"] = scenes
        return apercu()
    for cle in ("titre", "sous_titre", "voix"):
        if isinstance(v.get(cle), str) and (v[cle].strip() or cle == "sous_titre"):
            if cle == "titre" and scenes[i]["visuel"] in ("accroche", "chapitre"):     # le grand texte de l'image dit la même chose
                p = "texte" if scenes[i]["visuel"] == "accroche" else "titre"
                scenes[i]["params"] = dict(scenes[i]["params"], **{p: v[cle]})
            scenes[i][cle] = v[cle]
    scenes = valider(scenes)
    _apercu["images"][i] = apercus([scenes[i]], _apercu["options"])[0]
    _apercu["scenes"] = scenes
    return apercu()


def annuler() -> dict:
    if not _apercu:
        return {"ok": False, "message": "Aucun aperçu en attente."}
    _apercu.clear()
    _etat["message"] = ""
    _evenement()
    return {"ok": True, "message": "Vidéo abandonnée, rien n'a été exporté."}


def exporter(id_: str = "") -> dict:
    """Après ton « oui » : fabrique la vidéo de l'aperçu montré (celui-là, pas un autre)."""
    with _verrou:
        if not _apercu or (id_ and id_ != _apercu["id"]):
            return {"ok": False, "message": "Aucun aperçu en attente."}
        if _etat["en_cours"]:
            return {"ok": False, "message": "Une vidéo explicative est déjà en cours de fabrication."}
        a = dict(_apercu)
        _apercu.clear()
        _etat.update(en_cours=True, progression=0.0, message="Rendu image par image…", t=time.time())
    _evenement()

    def tache():
        try:
            nom = time.strftime("explication_%Y-%m-%d_%Hh%M")
            sortie, n = os.path.join(_dossier_sortie(), nom + ".mp4"), 2
            while os.path.exists(sortie):
                sortie, n = os.path.join(_dossier_sortie(), f"{nom}_{n}.mp4"), n + 1

            def prog(x):
                _etat["progression"] = round(float(x), 3)
                if int(x * 100) % 5 == 0:
                    _evenement()
            r = fabriquer(a["scenes"], sortie, prog, options=a["options"])
            if r.get("ok"):                                   # le scénario à côté de la vidéo (pour le relire ou le refaire)
                with open(os.path.splitext(sortie)[0] + "_scenario.json", "w", encoding="utf-8") as f:
                    json.dump({"scenes": a["scenes"], "options": a["options"], "genere_par_ia": True, "rapport": a["rapport"]}, f, ensure_ascii=False, indent=1)
                _noter("Vidéo explicative exportée", os.path.basename(sortie))
        except Exception as e:
            _core.logger.exception("Vidéo explicative impossible.")
            r = {"ok": False, "message": f"Vidéo explicative impossible : {e}"}
        if not r.get("ok"):
            _noter("Vidéo explicative exportée", r["message"], "echec")
            if not _apercu:
                _apercu.update(a)                              # rien n'est perdu : tu peux réessayer
        _etat.update(en_cours=False, progression=1.0, message=r["message"], dernier=r.get("chemin", _etat["dernier"]))
        _evenement()
        _prevenir(r["message"], bool(r.get("ok")))

    threading.Thread(target=tache, daemon=True, name="jarvis-explication").start()
    return {"ok": True, "message": "Je fabrique la vidéo (1 à 3 minutes). Je te préviens quand elle est prête. Rien n'est publié."}


def _evenement():
    try:
        _core.evenement_interface("explication", **etat())
    except Exception:
        pass


# ---------------------------------------------------------------- branchement
_RE_DEMANDE = re.compile(r"\b(?:fais|cr[ée]e|g[ée]n[èe]re|pr[ée]pare|monte)[- ]?(?:moi)?\s+(?:une\s+)?vid[ée]o\s+(?:(?:longue|moyenne|courte|compl[eè]te)\s+)?"
                         r"(?:(?:explicative|anim[ée]e|de pr[ée]sentation|fa[çc]on tiktok)(?:\s+(?:sur|de|pour|qui explique)\s+(.+))?|(?:sur|qui explique)\s+(.+))$", re.I)
_RE_LANGUE = re.compile(r"\s*,?\s*\ben (fran[çc]ais|anglais|espagnol|allemand|japonais)\s*$", re.I)
_RE_FORMAT = re.compile(r"\s*,?\s*(?:\b(?:en|au)\s+(?:format\s+)?(paysage|horizontale?|16[:/]9|vertical|portrait|9[:/]16)|\bpour (?:une|ma|la) (pr[ée]sentation))\s*$", re.I)
_RE_OUI = re.compile(r"^\W*(?:(?:happy)\W+)?(?:oui|ouais|ok|d'accord|vas[- ]y|go|valide|c'est bon|exporte)\b(?:\W+(?:exporte|valide|fais)?[- ]*(?:la|cette)?\s*(?:vid[ée]o)?)?\W*$", re.I)
_RE_NON = re.compile(r"^\W*(?:(?:happy)\W+)?(?:non|annule|abandonne|laisse tomber)\b(?:\W+(?:merci|(?:la|cette)\s+vid[ée]o))?\W*$", re.I)


def nouveau_tour():
    if _apercu:
        _apercu["tours"] = _apercu.get("tours", 0) + 1


def _reponse_apercu(t: str):
    """« oui » ou « non » à l'aperçu : juste après l'annonce, ou en nommant la vidéo."""
    if not _apercu:
        return None
    nommee = re.search(r"vid[ée]o", t, re.I)
    if not nommee and (_apercu.get("tours", 0) > 1 or time.time() - _apercu["t"] > 600):
        return None
    if _RE_OUI.match(t):
        return exporter()["message"]
    if _RE_NON.match(t):
        return annuler()["message"]
    return None


def traiter_reflexe(t: str, original: str = ""):
    phrase = (original or t or "").strip(" .!?")
    r = _reponse_apercu(phrase)
    if r:
        return r
    m = _RE_DEMANDE.search(phrase)
    if not m:
        return None
    sujet, o = (m.group(1) or m.group(2) or "").strip(), {}
    texte = (original or t or "").lower()
    duree = "longue" if re.search(r"\blongue\b|\bcompl[eè]te\b|\b[23] ?min", texte) else "moyenne" if re.search(r"\bmoyenne\b|\b1 ?min", texte) else "courte"
    for _ in range(3):                                         # les précisions de la fin, dans n'importe quel ordre
        sujet = re.sub(r"\s*,?\s*(?:en version\s+)?(?:longue|moyenne|courte|compl[eè]te|de [123] ?minutes?)\s*$", "", sujet, flags=re.I).strip()
        l, f = _RE_LANGUE.search(sujet), _RE_FORMAT.search(sujet)
        if l:
            o["langue"], sujet = next(c for c, n in V.LANGUES.items() if n[:3] == l.group(1).lower()[:3]), sujet[:l.start()].strip()
        elif f:
            o["format"], sujet = "vertical" if re.match(r"vert|port|9", (f.group(1) or "").lower()) else "paysage", sujet[:f.start()].strip()
    if re.fullmatch(r"(?:happy|toi|toi-m[êe]me|kairo|jarvis)", sujet, re.I):
        sujet = ""
    return lancer(sujet, "auto", duree, dict(_defauts(), **o))["message"]


def _defauts() -> dict:
    """Les derniers choix faits dans les réglages (format, style, voix) ; la langue est celle de HAPPY."""
    d = _core.CONFIG.get("video_options")
    l = getattr(_core, "_langue", None)
    return dict({k: d[k] for k in ("format", "style", "voix") if k in d} if isinstance(d, dict) else {}, langue=l.active() if l is not None else "fr")


def etat() -> dict:
    rap = _etat.get("rapport") or {}
    return {"en_cours": _etat["en_cours"], "progression": _etat["progression"], "message": _etat["message"],
            "dernier": os.path.basename(_etat["dernier"] or ""), "visuels": list(VISUELS), "apercu": _apercu.get("id", ""), "options": _defauts(),
            "rapport": {"format": rap.get("format"), "duree": rap.get("duree", "courte"), "chapitres": rap.get("chapitres"),
                        "note": rap.get("note"), "tours": len(rap.get("tours") or []),
                        "problemes_restants": rap.get("problemes_restants") or []} if rap else None}


def regler(cle: str, valeur=None) -> dict:
    v = valeur if isinstance(valeur, dict) else {}
    if cle == "lancer":
        if not v:
            v = {"sujet": valeur}
        o = V.options(dict(_defauts(), **{k: v[k2] for k, k2 in (("format", "cadre"), ("style", "style"), ("langue", "langue"), ("voix", "voix")) if v.get(k2)}))
        _core.CONFIG["video_options"] = {k: o[k] for k in ("format", "style", "voix")}
        _core.sauvegarder_config()
        return lancer(str(v.get("sujet") or ""), str(v.get("format") or "auto"), str(v.get("duree") or "courte"), o, str(v.get("source") or ""))
    if cle == "voix":
        o = V.options({"langue": valeur})
        st = getattr(_core, "_pocket", None)
        return {"ok": True, "voix": V.voix_possibles(_core, o["langue"]), "homme": st.etat(o["langue"]) if st is not None and o["langue"] in st.LANGUES else None}
    if cle == "voix_homme":
        st = getattr(_core, "_pocket", None)
        return st.telecharger(V.options({"langue": valeur})["langue"]) if st is not None else {"ok": False, "message": "Voix indisponible."}
    if cle == "ecouter":
        return ecouter_voix(v)
    if cle == "apercu":
        return apercu()
    if cle == "modifier":
        return modifier(v)
    if cle == "exporter":
        return exporter(str(valeur or ""))
    if cle == "annuler":
        return annuler()
    return {"ok": False, "message": "Action inconnue."}


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
