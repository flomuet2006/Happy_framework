"""
SERVEUR LOCAL DE HAPPY (cerveau Python <-> interface web)
============================================================
Ce module fait tourner le « cerveau » (happy.py et ses modules) SANS aucune
interface Qt, et l'expose à une interface web par un petit serveur HTTP local :

    * GET  /                 -> la page web (dossier web/)
    * GET  /events           -> flux d'événements en temps réel (Server-Sent Events)
    * GET  /api/etat         -> photo complète de l'état (au chargement de la page)
    * POST /api/...          -> commandes (envoyer un message, écouter, mode vocal…)
    * /api/code/, /api/projet/, /api/chat/ -> assistant de codage (pages Atelier,
      Projets et Chat IA) ; les fichiers du projet ne sont lisibles QUE sous le
      dossier de projet choisi (aucune sortie par « .. » ni lien symbolique).

Sécurité (important : un serveur local est joignable par n'importe quel site
ouvert dans le navigateur) :
    * écoute uniquement sur 127.0.0.1, port aléatoire ;
    * chaque appel doit porter un JETON secret généré au lancement
      (en-tête X-Jarvis-Token, ou paramètre ?t= pour le flux d'événements) ;
    * l'en-tête Host doit être 127.0.0.1 / localhost (parade au « DNS rebinding ») ;
    * la clé API Groq n'est JAMAIS renvoyée à la page.
"""

import base64
import hashlib
import json
import math
import mimetypes
import os
import queue
import re
import secrets
import sys
import threading
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import happy as core
import happy_disque
import happy_film
import happy_musique
import happy_os
import happy_reacteur
import happy_timbre

try:
    import psutil
except ImportError:           # pragma: no cover
    psutil = None

try:
    import happy_systeme as systeme       # raccourci global, barre des tâches, démarrage Windows
except Exception:                          # pragma: no cover
    systeme = None

try:
    import happy_diagnostic as diag       # page Diagnostic : état de santé et rapport à envoyer
except Exception:                          # pragma: no cover
    diag = None

try:
    import happy_mobile as mobile         # accès depuis le téléphone (page web installable)
except Exception:                          # pragma: no cover
    mobile = None

try:
    import happy_profils as profils       # profils par personne : mémoire et prénom séparés
except Exception:                          # pragma: no cover
    profils = None

try:
    import happy_sauvegarde as sauv       # sauvegarde / restauration des données
except Exception:                          # pragma: no cover
    sauv = None

try:
    import happy_auto as auto             # automatisations : lancer un mode à heure fixe / à l'arrivée du téléphone
except Exception:                          # pragma: no cover
    auto = None

MSG_ACCORD_VOIX = "Ta voix reste sur ton PC tant que tu n'as pas accepté qu'elle parte chez Google ou Groq."
MSG_MAJ_STORE = "Le Microsoft Store met HAPPY à jour tout seul."
core.PREFIXE_INSTALLEUR = "Happy-Setup"   # mises à jour : l'installeur à choisir dans la Release (Happy-Setup.exe)

try:
    import happy_code as codeur          # assistant de codage (Atelier / Projets / Chat IA)
except Exception:                          # pragma: no cover
    codeur = None


def _dossier_web() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidat = os.path.join(sys._MEIPASS, "web")
        if os.path.isdir(candidat):
            return candidat
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


DOSSIER_WEB = _dossier_web()
SUGGESTIONS = ["Quelle heure est-il ?", "Regarde mon écran", "Que sais-tu sur moi ?",
               "Fais le bilan de ma journée"]


# ============================================================
# CONTRÔLEUR (l'équivalent de JarvisHUD, sans fenêtre)
# ============================================================
_MODULES_CONNEXION = {"/api/google": "_google", "/api/telegram": "_telegram", "/api/mcp": "_mcp", "/api/serveur_mcp": "_serveur_mcp",
                      "/api/semantique": "_semantique", "/api/evolution": "_evolution",
                      "/api/modele": "_modele", "/api/accueil": "_accueil", "/api/personnalite": "_proactif",
                      "/api/connaissances": "_connaissances", "/api/hud_reglages": "_hud", "/api/gestes": "_gestes",
                      "/api/social": "_social", "/api/notes": "_notes",
                      "/api/securite": "_securite", "/api/veille": "_veille",
                      "/api/navigateur": "_navigateur", "/api/hologramme": "_hologramme",
                      "/api/locuteurs": "_locuteurs", "/api/temps_reel": "_temps_reel",
                      "/api/allumage": "_allumage", "/api/reseau": "_reseau", "/api/visage": "_visage", "/api/emploi": "_emploi", "/api/secours": "_secours", "/api/passerelle": "_passerelle",
                      "/api/consignes": "_consignes", "/api/bilan": "_bilan", "/api/agent": "_agent",
                      "/api/docteur": "_docteur", "/api/competences": "_competences",
                      "/api/archives": "_archives", "/api/vigie": "_vigie",
                      "/api/revision": "_revision", "/api/conseil": "_conseil", "/api/applis": "_applis",
                      "/api/explication": "_explication", "/api/portfolio": "_portfolio",
                      "/api/github": "_github", "/api/journal": "_journal", "/api/retours": "_retours", "/api/projets": "_projets", "/api/dev": "_dev", "/api/copilote": "_copilote", "/api/point": "_point", "/api/courrier": "_courrier"}


def _etat_connexion(chemin: str) -> dict:
    m = getattr(core, _MODULES_CONNEXION[chemin], None)
    if m is None:
        return {"dispo": False}
    try:
        return {"dispo": True, **m.etat()}
    except Exception as e:
        core.logger.exception("État de %s indisponible", chemin)
        return {"dispo": True, "message": f"Erreur : {str(e)[:120]}"}


def _regler_connexion(chemin: str, c: dict) -> dict:
    """Réglages des connexions (Google, Telegram, MCP) et de la mémoire par le sens."""
    m = getattr(core, _MODULES_CONNEXION[chemin], None)
    if m is None:
        return {"dispo": False, "ok": False, "message": "Module absent de cette version."}
    action, r = str(c.get("action", "")), {}
    try:
        if chemin == "/api/google":
            if action == "client":
                r = m.definir_client(str(c.get("id", "")), str(c.get("secret", "")))
            elif action == "connecter":
                r = m.connecter()
            elif action == "tester":
                r = m.tester()
            elif action == "deconnecter":
                r = m.deconnecter()
            elif action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
        elif chemin == "/api/telegram":
            if action == "auto":
                r = m.auto_demarrer()
            elif action == "jeton":
                r = m.definir_jeton(str(c.get("jeton", "")))
            elif action == "code":
                r = m.generer_code()
            elif action == "retirer":
                m.retirer(str(c.get("id", "")))
            elif action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
        elif chemin == "/api/mcp":
            if "config" in c:
                r = m.enregistrer_config(str(c.get("config", "")))
            elif action == "ajouter":
                r = m.ajouter(str(c.get("source", "")), str(c.get("nom", "")), str(c.get("valeur", "")))
            elif action == "regler":
                r = m.regler_serveur(str(c.get("nom", "")), str(c.get("cle", "")), c.get("valeur"))
            elif action == "retirer":
                r = m.retirer(str(c.get("nom", "")))
            elif action == "confiance":
                r = m.regler_confiance(str(c.get("nom", "")), str(c.get("outil", "")), bool(c.get("valeur")))
            elif action in ("confirmer", "toujours", "annuler"):
                # bouton de l'interface (page locale protégée par jeton) : équivaut à ta réponse tapée
                texte = m.annuler() if action == "annuler" else m.confirmer(toujours=action == "toujours")
                r = {"ok": True, "message": texte, **m.etat()}
        elif chemin == "/api/semantique":
            if action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
        elif chemin == "/api/gestes":
            if action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
        elif chemin == "/api/hud_reglages":
            if action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
        elif chemin in ("/api/consignes", "/api/bilan", "/api/agent", "/api/docteur", "/api/competences", "/api/archives", "/api/vigie", "/api/revision", "/api/conseil", "/api/applis", "/api/explication", "/api/portfolio"):
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin in ("/api/secours", "/api/passerelle"):
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin in ("/api/allumage", "/api/reseau", "/api/visage", "/api/emploi", "/api/serveur_mcp", "/api/github", "/api/journal", "/api/retours", "/api/projets", "/api/dev", "/api/copilote", "/api/point", "/api/courrier"):
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/temps_reel":
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/locuteurs":
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/hologramme":
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/navigateur":
            if action == "naviguer":
                mission = str(c.get("mission", ""))[:500]
                if m.etat().get("actif"):
                    r = {**m.etat(), "ok": False, "message": m.naviguer(mission)}
                else:
                    message = m.naviguer(mission)
                    r = {**m.etat(), "ok": bool(m.etat().get("actif")), "message": message}
            elif action == "diagnostic":
                r = m.diagnostic()
            elif action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/veille":
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/securite":
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/notes":
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/social":
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/connaissances":
            if action == "regler":
                r = m.regler(str(c.get("cle", "")), c.get("valeur")) or {}
        elif chemin == "/api/personnalite":
            if action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
        elif chemin == "/api/accueil":
            if action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
        elif chemin == "/api/modele":
            if action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
            elif action in ("installer", "entrainer", "arreter", "revenir", "synthetiser", "entrainer_agent", "simuler_agent"):
                r = getattr(m, action)(**({"force": True} if action == "entrainer" else {}))
        elif chemin == "/api/evolution":
            if action == "regler":
                m.regler(str(c.get("cle", "")), c.get("valeur"))
            elif action == "reflechir":
                m.reflechir_en_fond()
            elif action == "decider":
                r = m.decider(int(c.get("id", 0)), bool(c.get("accepter")))
            elif action == "desactiver":
                r = m.desactiver_lecon(int(c.get("id", 0)))
            elif action == "annuler":
                r = m.annuler(int(c.get("index", -1)))
    except Exception as e:
        core.logger.exception("Réglage %s en échec", chemin)
        r = {"ok": False, "message": f"Erreur : {str(e)[:160]}"}
    etat = _etat_connexion(chemin)
    if r.get("message"):
        etat["message"] = r["message"]
    return {**etat, **{k: v for k, v in r.items() if k not in etat or k in ("ok",)}}




class Controleur:
    def __init__(self):
        self._abonnes = set()
        self._verrou = threading.Lock()
        self.historique = []                  # derniers messages (rejoués à l'ouverture)
        self.etat = "veille"                  # veille / ecoute / reflexion / parle
        self.traitement_en_cours = False
        self.veille_active = False
        self.micro_coupe = False                     # bouton Micro : micro coupé
        self.voix_coupee = False                      # bouton Mute : voix de HAPPY coupée
        self._veille_avant_micro = False       # la veille tournait-elle avant la coupure du micro ? (relancée à la réactivation)
        self._gen_stop = 0                    # +1 à chaque Stop : une écoute en cours depuis avant est jetée
        self.mode_vocal = False
        self._ecoute_en_cours = False
        self.arret_veille = threading.Event()
        self.arret_conversation = threading.Event()
        self.arret_surveillance = threading.Event()
        self._fermeture = threading.Event()
        self._verrou_maj = threading.Lock()
        self._maj = {"etat": "inconnu", "message": "", "version": "", "notes": "", "progression": 0, "installable": False, "erreur": ""}
        self._maj_info = None
        self.sur_fermeture = None             # rappel appelé quand l'assistant demande à quitter
        self.fonction_montrer = None          # ramène la fenêtre au premier plan (posée par happy_web)
        self.demarrage_reduit = False         # lancé par Windows : pas de fenêtre, pas de salutation
        self._fenetre_montree = True
        self._annonce_en_attente = False
        self.notifs = []                         # dernières notifications (affichées aussi sur le téléphone)
        self._geste = float("-inf")              # ta dernière action (texte, voix, bouton) : voir _notification
        self._pret = threading.Event()           # posé quand la page a fini son démarrage et que le salut est dit
        self._demarre = False

    # -- démarrage -------------------------------------------------
    def demarrer(self):
        if self._demarre:
            return
        self._demarre = True
        core.sortie_callback = self._sortie
        core.toast_callback = self._notification
        core.interface_connectee = lambda: bool(self._abonnes)   # happy_visage attend l'écran avant le scan d'ouverture
        core.demander_ecoute = self.ecouter                 # geste « V » (happy_gestes)
        core.montrer_jarvis = self.montrer                  # geste « index levé »
        core.leviers_modes = {"voix": (lambda: not self.voix_coupee, lambda v: self.definir_voix_coupee(not v))}   # happy_modes
        if getattr(core, "_modes", None) is not None:       # remet le mode de vie choisi la dernière fois
            try:
                core._modes.reappliquer()
            except Exception:
                core.logger.exception("Reprise du mode de vie impossible.")
        if isinstance(getattr(core, "HOOKS_INTERFACE", None), list):     # animations demandées par les modules
            core.HOOKS_INTERFACE.append(lambda type_, donnees: self.publier(type_, **donnees))
        threading.Thread(target=self._surveillance_differee, daemon=True, name="jarvis-surveillance").start()
        threading.Thread(target=self._boucle_niveaux, daemon=True, name="jarvis-niveaux").start()
        threading.Thread(target=self._boucle_stats, daemon=True, name="jarvis-stats").start()
        self._sortie(f"{core.NOM_ASSISTANT} > Systèmes en ligne.")

    def _surveillance_differee(self):
        """La surveillance (batterie, CPU...) parle dès sa 1re passe : on attend la fin de l'écran de
        chargement ET du salut de démarrage, sinon HAPPY parle pendant l'animation. Filet : 45 s au plus."""
        self._pret.wait(timeout=45)
        if self._pret.is_set():
            time.sleep(4)                    # laisse respirer après le salut
        self.reprendre_veille()
        if not self.arret_surveillance.is_set():
            core.demarrer_surveillance(self.arret_surveillance)

    def annoncer(self):
        """Briefing / salut vocal (appelé par la page à la fin de la séquence de démarrage)."""
        if self.demarrage_reduit and not self._fenetre_montree:
            self._annonce_en_attente = True          # démarrage discret : on salue à la 1re ouverture
            return
        def travail():
            try:
                core.annonce_demarrage()
            except Exception:
                core.logger.exception("Annonce de démarrage impossible")
            finally:
                self._pret.set()
                happy_disque.brancher(lambda texte: core.notifier(texte, "urgent"))     # fichiers abîmés ou refusés
        threading.Thread(target=travail, daemon=True, name="jarvis-annonce").start()

    def montrer(self):
        """Affiche HAPPY (raccourci global, icône de la barre, 2e lancement)."""
        self._fenetre_montree = True
        if self.fonction_montrer:
            try:
                self.fonction_montrer()
            except Exception:
                core.logger.exception("Impossible d'afficher la fenêtre.")
        if self._annonce_en_attente:
            self._annonce_en_attente = False
            self.annoncer()
        self.publier("montre")

    def raccourci_appele(self):
        """Raccourci global : on affiche HAPPY, on coupe sa voix s'il parlait, puis on l'écoute."""
        self.montrer()
        if self.traitement_en_cours:
            if hasattr(core, "arreter_parole"):
                core.arreter_parole()
            for _ in range(30):                       # laisse le temps à la réponse de se terminer
                if not self.traitement_en_cours:
                    break
                time.sleep(0.1)
        if not self._ecoute_en_cours:
            self.ecouter()

    def arreter(self):
        if "TEL" in globals() and TEL is not None:
            TEL.arreter()
        if "SYS" in globals() and SYS is not None:
            SYS.arreter()
        self.arret_surveillance.set()
        self.arret_veille.set()
        self.arret_conversation.set()
        self._fermeture.set()
        reseau = getattr(core, "_reseau", None)
        if reseau is not None:
            reseau.arreter()                               # avant la fermeture : plus aucune question aux appareils
        try:
            if hasattr(core, "arreter_parole"):
                core.arreter_parole()
            core.marquer_session_terminee()
        except Exception:
            pass

    # -- événements ------------------------------------------------
    def s_abonner(self):
        q = queue.Queue(maxsize=400)
        with self._verrou:
            self._abonnes.add(q)
        return q

    def se_desabonner(self, q):
        with self._verrou:
            self._abonnes.discard(q)

    def publier(self, type_, **donnees):
        happy_reacteur.suivre(type_, donnees)
        paquet = json.dumps({"type": type_, **donnees}, ensure_ascii=False)
        with self._verrou:
            abonnes = list(self._abonnes)
        for q in abonnes:
            try:
                q.put_nowait(paquet)
            except queue.Full:                 # client trop lent : on le laisse rattraper
                try:
                    q.get_nowait()
                    q.put_nowait(paquet)
                except Exception:
                    pass

    def _sortie(self, message: str):
        """Reçoit tout ce que le cœur « dit » (callback appelé depuis n'importe quel thread)."""
        if not message:
            return
        prefixe = f"{core.NOM_ASSISTANT} >"
        if message.startswith(prefixe):
            role, texte = "jarvis", message[len(prefixe):].strip()
        elif message.startswith("Toi >"):
            role, texte = "toi", message[len("Toi >"):].strip()
        else:
            role, texte = "systeme", message
        affiche = texte if role == "toi" else core._dans_ma_langue(texte)       # les tests ci-dessous portent sur le français
        entree = {"role": role, "texte": affiche, "heure": time.strftime("%H:%M")}
        with self._verrou:
            self.historique.append(entree)
            del self.historique[:-150]
        self.publier("message", **entree)
        if role == "jarvis":
            t = texte
            if t.startswith("Attention"):
                self._notification(affiche, "alerte")
            elif "Nouveau fichier détecté" in t:
                self._notification(affiche, "info")
            elif t.startswith("⏰"):
                self._notification(affiche, "minuteur")
            elif t.startswith("Erreur"):
                self._notification(affiche, "erreur")
        elif role == "systeme" and texte.startswith("Erreur"):
            self._notification(affiche, "erreur")

    def _toast(self, message: str, type_: str = "info", de_cote: bool = False, urgent: bool = False):
        """Affiche une notification, ou la range seulement dans la liste (`de_cote`). `urgent` : elle sonne dans tous les modes de vie."""
        self.notifs.append({"texte": str(message)[:300], "genre": type_, "heure": time.strftime("%H:%M"), "t": time.time()})
        del self.notifs[:-40]
        self.publier("notification" if de_cote else "toast", texte=message, genre=type_, urgent=urgent)

    def _notification(self, message: str, type_: str = "info"):
        """Notification venue de HAPPY lui-même : le mode de vie peut la mettre de côté (happy_modes). Jamais une urgence, ni
        ce qui répond à ce que tu viens de faire."""
        libre = type_ in ("urgent", "mode") or self.traitement_en_cours or time.monotonic() - self._geste < 20
        genre = {"urgent": "alerte", "mode": "info"}.get(type_, type_)
        modes = getattr(core, "_modes", None)
        self._toast(message, genre, urgent=type_ == "urgent",
                    de_cote=not libre and modes is not None and modes.mettre_de_cote(genre))

    def definir_etat(self, etat: str):
        self.etat = etat
        self.publier("etat", etat=etat)

    # -- niveaux audio / statistiques ------------------------------
    def _boucle_niveaux(self):
        precedent = None
        while not self._fermeture.is_set():
            niveau = None
            try:
                if self.etat == "ecoute" and hasattr(core, "niveau_micro"):
                    niveau = core.niveau_micro()
                elif hasattr(core, "niveau_parole"):          # voix de HAPPY (None si inconnue)
                    niveau = core.niveau_parole()
            except Exception:
                niveau = None
            if niveau is not None or precedent is not None:
                self.publier("niveau", v=None if niveau is None else round(float(niveau), 3))
            precedent = niveau
            if core.CONFIG.get("effets_reduits", False):      # mode Économie : 10 relevés/s (3/s au repos) au lieu de 25
                time.sleep(0.1 if (niveau is not None or precedent is not None) else 0.3)
            else:
                time.sleep(0.04)

    def stats(self) -> dict:
        cfg = core.CONFIG
        memoire = getattr(core, "_memoire", None)
        proactif = getattr(core, "_proactif", None)
        s = {"cpu": None, "ram": None, "disque": None, "batterie": None,
             "ram_happy_mb": None, "ram_disponible_mb": None,
             "souvenirs": None, "activite": "Désactivée", "discretion": "—",
             "ia": bool(core.ia_disponible()) if hasattr(core, "ia_disponible") else bool(getattr(core, "client_ia", None)),
             "modele": str(core.MODELE_IA), "livraison": core.LIVRAISON, "dossier": os.path.dirname(os.path.abspath(core.__file__)),
             "alertes": bool(core.alertes_actives), "veille": self.veille_active,
             "safe": bool(core.SAFE_MODE_ACTIF), "voix": bool(core.TTS_DISPONIBLE),
             "micro": bool(core.VOIX_DISPONIBLE and not core.SAFE_MODE_ACTIF),
             "puces": {}}
        try:
            import happy_ressources
            mesure = happy_ressources.instantane_ressources().get("system", {})
            s["cpu"] = round(mesure["cpu_pct"]) if mesure.get("cpu_pct") is not None else None
            s["ram"] = round(mesure["ram_pct"]) if mesure.get("ram_pct") is not None else None
            s["ram_happy_mb"] = mesure.get("process_ram_mb")
            s["ram_disponible_mb"] = mesure.get("ram_disponible_mb")
            s["ressources_age_s"] = mesure.get("age_s")
        except Exception:
            pass
        if psutil is not None:
            try:
                s["disque"] = round(psutil.disk_usage(os.path.abspath(os.sep)).percent)
                b = psutil.sensors_battery()
                if b is not None:
                    s["batterie"] = {"pct": round(b.percent), "secteur": bool(b.power_plugged)}
            except Exception:
                pass
        if memoire is not None:
            try:
                s["souvenirs"] = len(memoire._charger())
            except Exception:
                pass
        if proactif is not None and cfg.get("proactif_actif", True):
            try:
                cat = proactif._etat.get("cat", "autre")
                s["activite"] = proactif.NOMS_CATEGORIES.get(cat, cat).capitalize()
                s["discretion"] = {"normal": "Normale", "discret": "Discrète",
                                   "silence": "Silence"}.get(proactif.niveau(), "—")
            except Exception:
                pass
        for cle in ("memoire_auto", "vision_ecran_active", "conversation_continue", "proactif_actif"):
            s["puces"][cle] = bool(cfg.get(cle, True))
        s["puces"]["_silence"] = bool(proactif and getattr(proactif, "_silence_jusqua", 0) > time.time())
        try:
            s["minuteurs"] = core.minuteurs_actifs() if hasattr(core, "minuteurs_actifs") else []
        except Exception:
            s["minuteurs"] = []
        try:
            mi = getattr(core, "_missions", None)
            s["missions"] = mi.missions_pour_interface() if mi else []
        except Exception:
            s["missions"] = []
        try:
            tf = getattr(core, "_taches_fond", None)
            s["taches_fond"] = tf.pour_interface() if tf else []
        except Exception:
            s["taches_fond"] = []
        try:
            gh = getattr(core, "_github", None)
            s["envoi"] = gh.envoi_pour_interface() if gh else None
        except Exception:
            s["envoi"] = None
        # dernier moteur utilisé par le routeur (affiché sous le nom du modèle)
        r = getattr(core, "DERNIER_ROUTAGE", None) or {}
        loc = getattr(core, "_local", None)
        if r.get("modele") and loc is not None:
            local = loc.est_local(r["modele"])
            s["routage"] = {"moteur": "local" if local else "groq", "raison": r.get("raison", ""),
                            "modele": r["modele"].split(":", 1)[1] if local else r["modele"]}
        return s

    def _boucle_stats(self):
        while not self._fermeture.is_set():
            try:
                self.publier("stats", **self.stats())
            except Exception:
                core.logger.exception("Statistiques indisponibles")
            self._fermeture.wait(6.0 if core.CONFIG.get("effets_reduits", False) else 2.0)   # mode Économie : stats moins souvent

    # -- 6.0 : assistant de première installation / « Quoi de neuf » -----------------
    NOUVEAUTES = "6.0"

    def bienvenue_etat(self) -> dict:
        """« installation » (nouvel utilisateur : rien de configuré), « nouveautes » (mise à jour : une fois), ou rien."""
        cfg = core.CONFIG
        if "bienvenue_faite" not in cfg:            # migration : quelqu'un qui avait déjà une clé n'est pas « nouveau »
            cfg["bienvenue_faite"] = bool(cfg.get("cle_api_groq") or os.environ.get("GROQ_API_KEY"))
            if not cfg["bienvenue_faite"]:
                cfg["nouveautes_vues"] = self.NOUVEAUTES
            core.sauvegarder_config()
        mode = "installation" if not cfg.get("bienvenue_faite") else \
               "nouveautes" if cfg.get("nouveautes_vues") != self.NOUVEAUTES else ""
        return {"mode": mode, "cle": bool(core.client_ia), "prenom": core.prenom_utilisateur(),
                "secours": bool(getattr(core, "secours_pret", lambda: False)()),
                "visage": bool(getattr(core, "_visage", None) is not None and core._visage.permise())}

    def bienvenue_action(self, c: dict) -> dict:
        action = str(c.get("action", ""))
        if action == "prenom":
            prenom = re.sub(r"[^\w \-'’]", "", str(c.get("valeur", "")))[:40].strip()
            try:
                import happy_profils as JP
                JP.lier(core)
                ok = JP.modifier_prenom(JP.actif_id(), prenom)
            except Exception:
                core.CONFIG["prenom_utilisateur"] = prenom
                ok = True
            core.sauvegarder_config()
            return {"ok": bool(ok), "prenom": core.prenom_utilisateur()}
        if action in ("terminer", "passer"):
            core.CONFIG.update(bienvenue_faite=True, nouveautes_vues=self.NOUVEAUTES)
            core.sauvegarder_config()
            return {"ok": True}
        if action == "revoir":                        # Réglages › Système : relancer l'assistant
            core.CONFIG.update(bienvenue_faite=False)
            core.sauvegarder_config()
            return {"ok": True}
        return {"ok": False}

    def photo(self) -> dict:
        with self._verrou:
            hist = list(self.historique)
        cfg = core.CONFIG
        return {
            "nom": core.NOM_ASSISTANT, "nom_perso": core.NOM_ASSISTANT != getattr(core, "NOM_PRODUIT", "HAPPY"),
            "version": core.VERSION_AFFICHEE,
            "etat": self.etat, "traitement": self.traitement_en_cours,
            "veille": self.veille_active, "vocal": self.mode_vocal, "micro_coupe": self.micro_coupe, "muet": self.voix_coupee,
            "historique": hist, "suggestions": SUGGESTIONS, "stats": self.stats(),
            "theme_couleur": cfg.get("theme_couleur", "stark"),
            "theme_mode": cfg.get("theme_mode", "sombre"),
            "contraste_fort": bool(cfg.get("contraste_fort", False)),
            "themes_perso": self._themes_perso(),
            "mode_vie": core._modes.etat() if getattr(core, "_modes", None) is not None else None,
            "langue": core._langue.etat() if getattr(core, "_langue", None) is not None else {"langue": "fr", "choix": "fr", "disponibles": []},
            "ia_en_cours": CODE.etat_taches() if "CODE" in globals() else {},
            "orchestration": (core._orchestrateur.instantane()
                              if getattr(core, "_orchestrateur", None) else {"taches": [], "actives": 0, "total": 0}),
            "sequence_demarrage": bool(cfg.get("sequence_demarrage", True)),
            "bienvenue": self.bienvenue_etat(),
            "effets_reduits": bool(cfg.get("effets_reduits", False)),
            "cle_api": bool(cfg.get("cle_api_groq")), "mot_reveil": core.MOT_REVEIL,
            "ville": cfg.get("ville_par_defaut", ""),
        }

    # -- actions ---------------------------------------------------
    def envoyer_texte(self, texte: str) -> bool:
        texte = (texte or "").strip()
        if self.traitement_en_cours and core.est_un_stop(texte):       # il travaille ou parle encore : le même effet que le bouton Stop
            self._sortie(f"Toi > {texte}")
            self.stop()
            return True
        if not texte or self.traitement_en_cours:
            return False
        self._sortie(f"Toi > {texte}")
        self._debuter_traitement()
        threading.Thread(target=self._traiter, args=(texte,), daemon=True).start()
        return True

    def _debuter_traitement(self):
        self.traitement_en_cours = True
        self._geste = time.monotonic()
        self.publier("traitement", actif=True)
        self.definir_etat("reflexion")

    def _terminer_traitement(self):
        self.traitement_en_cours = False
        self._geste = time.monotonic()
        self.publier("traitement", actif=False)

    def _traiter(self, texte: str, vocal: bool = False) -> bool:
        self.definir_etat("reflexion")
        core.ARRET_TOUR.clear()
        continuer = True
        try:
            continuer = core.traiter_commande(texte, vocal=vocal)
        except Exception:
            core.logger.exception("Erreur pendant le traitement de la commande.")
        finally:
            core.ARRET_TOUR.clear()
            self.definir_etat("veille")
            self._terminer_traitement()
        if not continuer:
            self.publier("fin_programme")
            if self.sur_fermeture:
                threading.Timer(1.2, self.sur_fermeture).start()
        return continuer

    def ecouter(self) -> bool:
        if self.traitement_en_cours or self._ecoute_en_cours:
            return False
        if self.micro_coupe:
            self._toast("Le micro est coupé : réactive-le (bouton Micro) pour parler à la voix.", "info")
            return False
        if not core.VOIX_DISPONIBLE or core.SAFE_MODE_ACTIF:
            self._toast("Le micro n'est pas disponible.", "alerte")
            return False
        self._ecoute_en_cours = True
        threading.Thread(target=self._ecouter_thread, daemon=True).start()
        return True

    def _ecouter_thread(self):
        if hasattr(core, "arreter_parole"):
            core.arreter_parole()             # on ne parle pas par-dessus l'utilisateur
        self.definir_etat("ecoute")
        gen = self._gen_stop
        try:
            texte = core.ecouter_micro()
            if gen != self._gen_stop or self.micro_coupe:      # Stop ou Mute appuyé pendant l'écoute : on jette ce qui a été capté
                texte = ""
            if texte:
                self._debuter_traitement()
                self._traiter(texte, vocal=True)
                self._suite_conversation(self.arret_conversation)
        except Exception:
            core.logger.exception("Écoute micro impossible")
        finally:
            self._ecoute_en_cours = False
            self.definir_etat("veille")

    def _suite_conversation(self, arret):
        """Conversation continue : HAPPY reste à l'écoute quelques secondes après sa réponse,
        pour `conversation_tours_max` échanges au plus (0 = sans limite) ; ensuite il faut le rappeler."""
        tours, max_tours = 0, max(0, int(core.CONFIG.get("conversation_tours_max", 5) or 0))
        while (core.conversation_continue_active() and not arret.is_set()
               and not self.arret_conversation.is_set() and not self.micro_coupe):
            if self.traitement_en_cours:
                return
            if max_tours and tours >= max_tours:
                core.logger.info("Conversation continue : %d échanges, je repasse en veille.", tours)
                break
            tours += 1
            self.definir_etat("ecoute")
            texte = core.ecouter_suite()
            if not texte or arret.is_set() or self.arret_conversation.is_set():
                break
            if core.est_fin_conversation(texte):
                core.parler(core.replique("fin_conversation"))
                break
            self._debuter_traitement()
            if not self._traiter(texte, vocal=True):
                break
        self.definir_etat("veille")

    def basculer_veille(self, retenir: bool = True) -> bool:
        """L'écoute du mot de réveil, en marche ou non. Ton choix est retenu : allumée une fois, elle revient à chaque ouverture de HAPPY."""
        if self.veille_active:
            self.arret_veille.set()
            self.veille_active = False
            self._sortie(f"{core.NOM_ASSISTANT} > Mode veille désactivé.")
        else:
            if self.micro_coupe:
                self._toast("Le micro est coupé : réactive-le (bouton Micro) avant de lancer la veille.", "info")
                return False
            if not core.VOIX_DISPONIBLE or core.SAFE_MODE_ACTIF:
                self._toast("Le micro n'est pas disponible : la veille ne peut pas démarrer.", "alerte")
                return False
            self.arret_veille = threading.Event()
            self.veille_active = True
            self._sortie(f"{core.NOM_ASSISTANT} > Mode veille activé, dis '{core.MOT_REVEIL}' pour m'activer.")
            threading.Thread(target=self._boucle_veille, daemon=True).start()
            ecoute = vars(core).get("_ecoute")
            if ecoute is not None and ecoute.active() and not os.environ.get("JARVIS_TEST"):      # prêt avant le premier « Happy », qui attendrait sinon son chargement
                threading.Thread(target=self._preparer_ecoute, args=(ecoute,), daemon=True, name="happy-prepare-ecoute").start()
        core.logger.info("Écoute du mot de réveil : %s.", "en marche" if self.veille_active else "arrêtée")
        if retenir and bool(core.CONFIG.get("veille_au_demarrage")) != self.veille_active:
            core.CONFIG["veille_au_demarrage"] = self.veille_active
            core.sauvegarder_config()
        self.publier("veille", actif=self.veille_active)
        return self.veille_active

    @staticmethod
    def _preparer_ecoute(ecoute):
        try:
            ecoute.charger()
            if ecoute.moteur() == "parakeet" and ecoute.whisper_installe():
                ecoute.charger_whisper()                       # il relit « Happy » dit seul
        except Exception:
            core.logger.warning("Écoute : le moteur de transcription n'a pas pu être préparé.", exc_info=True)

    def reprendre_veille(self):
        """À l'ouverture : l'écoute du mot de réveil revient si elle était allumée la dernière fois."""
        if core.CONFIG.get("veille_au_demarrage") and not self.veille_active and not self.micro_coupe:
            self.basculer_veille(retenir=False)

    def definir_micro_coupe(self, actif=None) -> bool:
        """Bouton MICRO : coupe (ou rend) le micro. Contrairement à la veille, qui attend le mot de réveil,
        le mute libère le micro : plus de mot de réveil, plus de conversation, plus de « stop » à la voix.
        La voix de HAPPY n'est pas touchée (boutons Mute et Stop). Au retour du micro, la veille
        est relancée si elle tournait avant."""
        actif = (not self.micro_coupe) if actif is None else bool(actif)
        if actif == self.micro_coupe:
            return self.micro_coupe
        self.micro_coupe = actif
        if actif:
            core.MICRO_COUPE.set()
            self._veille_avant_micro = self.veille_active
            if self.veille_active:                       # libère le micro
                self.arret_veille.set()
                self.veille_active = False
                self.publier("veille", actif=False)
            self.arret_conversation.set()                # plus d'écoute de la suite
            self.arret_conversation = threading.Event()
            if self.mode_vocal:
                self.mode_vocal = False
                self.publier("vocal", actif=False)
            self._sortie(f"{core.NOM_ASSISTANT} > Micro coupé.")
        else:
            core.MICRO_COUPE.clear()
            self._sortie(f"{core.NOM_ASSISTANT} > Micro réactivé.")
            if self._veille_avant_micro:
                self._veille_avant_micro = False
                self.basculer_veille(retenir=False)
        self.publier("micro", actif=self.micro_coupe)
        if self.etat == "ecoute" and actif:
            self.definir_etat("veille")
        return self.micro_coupe

    def definir_voix_coupee(self, actif=None) -> bool:
        """Bouton MUTE : HAPPY ne prononce plus rien (il répond par écrit). Le micro n'est pas touché :
        tu peux continuer à lui parler. Couper la voix coupe aussi celle qui est en cours."""
        actif = (not self.voix_coupee) if actif is None else bool(actif)
        if actif == self.voix_coupee:
            return self.voix_coupee
        self.voix_coupee = actif
        if actif:
            core.VOIX_COUPEE.set()
            if hasattr(core, "arreter_parole"):
                core.arreter_parole()
            self._sortie(f"{core.NOM_ASSISTANT} > Voix coupée : je réponds par écrit.")
        else:
            core.VOIX_COUPEE.clear()
            self._sortie(f"{core.NOM_ASSISTANT} > Voix rétablie.")
        self.publier("muet", actif=self.voix_coupee)
        return self.voix_coupee

    def stop(self) -> dict:
        """Bouton STOP : arrête ce que HAPPY est en train de faire (il reste ouvert, la veille et le micro
        gardent leur état) : voix coupée, écoute et conversation en cours abandonnées, plan en plusieurs
        étapes arrêté. Une réponse déjà en cours de calcul peut encore s'afficher, mais elle n'est plus lue."""
        self._gen_stop += 1
        if self.traitement_en_cours:
            core.ARRET_TOUR.set()
        if hasattr(core, "arreter_parole"):
            core.arreter_parole()
        self.arret_conversation.set()
        self.arret_conversation = threading.Event()
        message = ""
        agent = getattr(core, "_agent", None)
        if agent is not None and hasattr(agent, "annuler"):
            try:
                message = agent.annuler() or ""
            except Exception:
                core.logger.exception("Stop : impossible d'annuler le plan en cours.")
        copilote = getattr(core, "_copilote", None)
        if copilote is not None and copilote.etat()["en_cours"]:
            message = copilote.arreter()
        if self.etat in ("ecoute", "parle"):
            self.definir_etat("veille")
        self.publier("stop")
        return {"ok": True, "message": "" if message.startswith("Aucun plan") else message}

    ESSAIS_MICRO, PAUSE_MICRO = 10, 1.0

    def _boucle_veille(self):
        arret, pannes = self.arret_veille, 0
        while not arret.is_set():
            self.definir_etat("veille")
            debut = time.monotonic()
            suite = core.attendre_mot_reveil(arret)
            if arret.is_set():
                break
            if suite is None:                                  # micro débranché, ou perdu à la sortie de veille du PC : on réessaie quelques minutes
                pannes = 1 if time.monotonic() - debut > 60 else pannes + 1
                if pannes > self.ESSAIS_MICRO or not core.VOIX_DISPONIBLE or core.SAFE_MODE_ACTIF or arret.wait(min(30, 5 * pannes) * self.PAUSE_MICRO):
                    break
                continue
            self.definir_etat("ecoute")
            if self.traitement_en_cours:
                continue
            if suite:
                self._debuter_traitement()
                self._traiter(suite, vocal=True)
                self._suite_conversation(arret)
            else:
                core.parler("Oui ?")
                texte = core.ecouter_micro(voix_connues=True)
                if texte:
                    self._debuter_traitement()
                    self._traiter(texte, vocal=True)
                    self._suite_conversation(arret)
        self.definir_etat("veille")
        if self.veille_active and not arret.is_set():          # arrêt involontaire (micro débranché)
            self.veille_active = False
            self.publier("veille", actif=False)
            self._toast("Mode veille arrêté : micro indisponible.", "alerte")

    def definir_mode_vocal(self, actif: bool) -> bool:
        if actif:
            if self.micro_coupe:
                self._toast("Le micro est coupé : réactive-le (bouton Micro) pour utiliser le mode vocal.", "info")
                return False
            if not core.VOIX_DISPONIBLE or core.SAFE_MODE_ACTIF:
                self._toast("Le micro n'est pas disponible : le mode vocal ne peut pas démarrer.", "alerte")
                return False
            self.mode_vocal = True
            self.ecouter()
        else:
            self.mode_vocal = False
            if hasattr(core, "arreter_parole"):
                core.arreter_parole()
            self.arret_conversation.set()
            self.arret_conversation = threading.Event()
        self.publier("vocal", actif=self.mode_vocal)
        return self.mode_vocal

    def basculer_alertes(self) -> bool:
        core.alertes_actives = not core.alertes_actives
        core.CONFIG["alertes_actives"] = core.alertes_actives
        core.sauvegarder_config()
        etat = "activées" if core.alertes_actives else "désactivées"
        self._sortie(f"{core.NOM_ASSISTANT} > Alertes proactives {etat}.")
        return core.alertes_actives

    def regler_puce(self, cle: str, valeur: bool):
        if cle == "_silence":
            proactif = getattr(core, "_proactif", None)
            if proactif is not None:
                proactif.mode_silencieux(60 if valeur else 0)
            return
        if cle in ("memoire_auto", "vision_ecran_active", "conversation_continue", "proactif_actif"):
            core.CONFIG[cle] = bool(valeur)
            core.sauvegarder_config()

    THEMES_PRETS = ("stark", "mark3", "vert", "violet", "or", "rouge", "orange", "rose", "magenta", "bleu",
                    "turquoise", "emeraude", "citron", "arctique", "sable", "nuit", "bbr")
    MAX_THEMES_PERSO = 12

    @staticmethod
    def _themes_perso() -> list:
        liste = core.CONFIG.get("themes_perso")
        return [t for t in liste if isinstance(t, dict)] if isinstance(liste, list) else []

    def definir_theme_couleur(self, nom: str, mode: str = "", contraste=None):
        perso_ids = {"perso:" + str(t.get("id")) for t in self._themes_perso()}
        if nom in self.THEMES_PRETS or nom in perso_ids:
            core.CONFIG["theme_couleur"] = nom
        if mode in ("sombre", "clair"):
            core.CONFIG["theme_mode"] = mode
        if isinstance(contraste, bool):
            core.CONFIG["contraste_fort"] = contraste
        core.sauvegarder_config()

    def definir_economie(self, actif: bool) -> bool:
        """Mode Économie choisi par l'utilisateur : un seul réglage pour les animations, l'hologramme, la caméra et les
        gestes. Ce choix passe avant le profil automatique du Docteur PC (happy_docteur.adapter_happy)."""
        core.CONFIG["effets_reduits"] = core.CONFIG["effets_reduits_choisi"] = bool(actif)
        core.sauvegarder_config()
        self.publier("economie", actif=bool(actif))
        return bool(actif)

    def ajouter_theme_perso(self, d: dict) -> dict:
        """Thème personnel = un nom + 3 couleurs #rrggbb (le reste est calculé par web/palette.js)."""
        import re as _re
        couleurs = {k: str((d or {}).get(k, "")).strip().lower() for k in ("accent", "second", "fond")}
        if not all(_re.fullmatch(r"#[0-9a-f]{6}", v) for v in couleurs.values()):
            return {"ok": False, "erreur": "Couleurs invalides (format #rrggbb attendu)."}
        nom = _re.sub(r"[<>\"&\x00-\x1f]", "", str((d or {}).get("nom", "")).strip())[:30] or "Mon thème"
        liste = self._themes_perso()
        if len(liste) >= self.MAX_THEMES_PERSO:
            return {"ok": False, "erreur": f"{self.MAX_THEMES_PERSO} thèmes personnels au maximum : supprimes-en un."}
        ident = core.nouvel_id()
        liste.append({"id": ident, "nom": nom, **couleurs})
        core.CONFIG["themes_perso"] = liste
        core.CONFIG["theme_couleur"] = "perso:" + ident
        core.sauvegarder_config()
        return {"ok": True, "nom": "perso:" + ident, "themes_perso": liste}

    def supprimer_theme_perso(self, ident: str) -> dict:
        liste = [t for t in self._themes_perso() if str(t.get("id")) != str(ident)]
        core.CONFIG["themes_perso"] = liste
        if core.CONFIG.get("theme_couleur") == "perso:" + str(ident):
            core.CONFIG["theme_couleur"] = "stark"
        core.sauvegarder_config()
        return {"ok": True, "themes_perso": liste}

    # -- mémoire ---------------------------------------------------
    def souvenirs(self) -> list:
        m = getattr(core, "_memoire", None)
        if m is None:
            return []
        liste = m._charger()
        liste.sort(key=lambda s: s.get("date", ""), reverse=True)
        vus = m.derniers_usages() if hasattr(m, "derniers_usages") else {}
        for s in liste:
            s["vu"] = vus.get(str(s.get("id", s.get("texte", ""))), 0)
        return liste

    def propositions_souvenirs(self) -> list:
        m = getattr(core, "_memoire", None)
        return m.propositions_auto() if m is not None and hasattr(m, "propositions_auto") else []

    def catalogue_outils_permissions(self) -> dict:
        import happy_permissions as permissions
        outils = {}
        for schema in getattr(core, "TOOLS", []):
            fonction = schema.get("function") if isinstance(schema, dict) else None
            if not isinstance(fonction, dict):
                continue
            nom = str(fonction.get("name", ""))
            if not nom or nom not in getattr(core, "OUTILS_DISPONIBLES", {}):
                continue
            # La première phrase dit ce que fait l'outil ; la suite est une consigne pour l'IA.
            quoi = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý«]|mode=|action =)", str(fonction.get("description", "")).strip())[0]
            outils[nom] = {"nom": nom, "description": quoi,
                           "risque": permissions.classify_tool(nom)}
        return {"outils": sorted(outils.values(), key=lambda o: o["nom"].casefold()),
                "permissions": permissions.lister_permissions()}

    def modifier_permission_outil(self, c: dict) -> dict:
        import happy_permissions as permissions
        role, outil, action = str(c.get("role", "")), str(c.get("outil", "")), str(c.get("action", ""))
        if outil not in getattr(core, "OUTILS_DISPONIBLES", {}):
            return {"ok": False, "message": "Cet outil n'est plus disponible."}
        if action == "refuser":
            ok = permissions.configurer_permission(role, outil, "deny", actor_role=permissions.ROLE_OWNER,
                                                   owner_confirmed=True)
            message = "Accès refusé pour ce profil." if ok else "Ce profil ne peut pas recevoir cette règle."
        elif action == "retablir":
            ok = permissions.revoquer_permission(role, outil, actor_role=permissions.ROLE_OWNER,
                                                  owner_confirmed=True)
            message = "Règle supprimée ; la politique par défaut s'applique désormais."
        else:
            return {"ok": False, "message": "Action de permission inconnue."}
        return {"ok": bool(ok), "message": message, **self.catalogue_outils_permissions()}

    def statistiques_contexte_memoire(self) -> dict:
        m = getattr(core, "_memoire", None)
        return m.statistiques_contexte() if m is not None and hasattr(m, "statistiques_contexte") else {}

    def traiter_proposition_souvenir(self, identifiant, action: str) -> dict:
        m = getattr(core, "_memoire", None)
        if m is None:
            return {"ok": False, "message": "La mémoire longue n'est pas chargée."}
        if action == "confirmer":
            return m.confirmer_proposition(identifiant)
        if action == "refuser":
            return m.refuser_proposition(identifiant)
        return {"ok": False, "message": "Action inconnue."}

    def epingler_souvenir(self, identifiant, epingle: bool) -> dict:
        """Un souvenir épinglé est TOUJOURS donné à l'IA (en premier), quelle que soit la question."""
        m = getattr(core, "_memoire", None)
        if m is None:
            return {"ok": False, "message": "La mémoire longue n'est pas chargée."}
        with m._verrou:
            liste = m._charger()
            cible = next((x for x in liste if x.get("id") == identifiant), None)
            if cible is None:
                return {"ok": False, "message": "Ce souvenir n'existe plus."}
            if epingle and sum(1 for x in liste if x.get("epingle")) >= 10:
                return {"ok": False, "message": "10 souvenirs épinglés au maximum."}
            cible["epingle"] = bool(epingle)
            cible["source"] = "utilisateur"
            m._sauver(liste)
        return {"ok": True, "message": "Souvenir épinglé : HAPPY s'en servira toujours." if epingle else "Souvenir désépinglé."}

    def ajouter_souvenir(self, texte: str) -> str:
        m = getattr(core, "_memoire", None)
        if m is None:
            return "La mémoire longue n'est pas chargée."
        return m.retenir(texte, "fait", source="utilisateur")

    def supprimer_souvenir(self, identifiant) -> bool:
        m = getattr(core, "_memoire", None)
        if m is None:
            return False
        with m._verrou:
            reste = [s for s in m._charger() if s.get("id") != identifiant]
            m._sauver(reste)
        return True

    def modifier_souvenir(self, identifiant, texte: str, categorie: str = "") -> dict:
        """Corrige un souvenir (texte et/ou catégorie). Il devient « demandé par toi » : plus jamais purgé en premier."""
        m = getattr(core, "_memoire", None)
        if m is None:
            return {"ok": False, "message": "La mémoire longue n'est pas chargée."}
        ok, propre = m._nettoyer_fait(texte)
        if not ok:
            return {"ok": False, "message": propre}
        with m._verrou:
            liste = m._charger()
            cible = next((x for x in liste if x.get("id") == identifiant), None)
            if cible is None:
                return {"ok": False, "message": "Ce souvenir n'existe plus."}
            for autre in liste:
                if autre is not cible and m._similaire(autre["texte"], propre):
                    return {"ok": False, "message": "Un souvenir identique existe déjà."}
            cible["texte"] = propre
            if categorie:
                cible["categorie"] = m._categorie_valide(categorie)
            cible["source"] = "utilisateur"
            m._sauver(liste)
        return {"ok": True, "message": "Souvenir corrigé."}

    def effacer_souvenirs(self) -> bool:
        m = getattr(core, "_memoire", None)
        if m is None:
            return False
        with m._verrou:
            m._sauver([])
            if hasattr(m, "effacer_propositions_auto"):
                m.effacer_propositions_auto()
        return True

    # -- panneaux du mode vocal -------------------------------------
    def taches(self) -> dict:
        proactif = getattr(core, "_proactif", None)
        faites, restantes = [], []
        try:
            if proactif is not None:
                faites, restantes = proactif._taches()
        except Exception:
            pass
        return {"faites": len(faites), "restantes": [t.get("texte", "")[:80] for t in restantes[:6]]}

    def meteo(self) -> dict:
        try:
            brut = core.meteo_texte(format_wttr="%C|%t|%h|%w")
            if brut:
                m = [x.strip() for x in str(brut).split("|")]
                if len(m) >= 4:
                    return {"cond": m[0], "temp": m[1].replace("+", ""),
                            "detail": f"Humidité {m[2]} · vent {m[3]}",
                            "ville": (core.CONFIG.get("ville_par_defaut") or "").strip()}
        except Exception:
            pass
        return {"cond": "", "temp": "—", "detail": "", "ville": ""}

    # -- réglages ----------------------------------------------------
    def definir_cle(self, cle: str) -> bool:
        ok = core.definir_cle_api(cle)
        return bool(ok)

    def modeles(self) -> dict:
        try:
            r = {"liste": list(core.lister_modeles_groq()), "actuel": str(core.MODELE_IA), "erreur": ""}
        except Exception as e:
            r = {"liste": [], "actuel": str(core.MODELE_IA), "erreur": str(e)[:200]}
        r["ia_principale"] = core.ia_principale() or "groq"
        r["ia_choix"] = core.choix_ia_principale()
        r["maj_auto"] = core.maj_auto_active()
        r["epingle"] = str(core.CONFIG.get("modele_epingle") or "")
        r["precedent"] = str(core.CONFIG.get("modele_precedent") or "")
        return r

    def sante_ia(self) -> dict:
        """Tableau de santé du cerveau (6.0) : chaque moteur, sa vitesse, ses erreurs, le quota, les bascules."""
        loc = getattr(core, "_local", None)
        sec = getattr(core, "_secours", None)
        try:
            stats = loc.statistiques(1) if loc is not None else {}
        except Exception:
            stats = {}
        try:
            quota = loc.economie_quota() if loc is not None else {}
        except Exception:
            quota = {}
        g = dict(core.SANTE_IA.get("groq", {}))
        groq = {"cle": bool(core.client_ia), "modele": str(core.MODELE_IA), "dernier": g,
                "stats": stats.get("groq", {}), "quota": quota,
                "sature_jusqua": float(getattr(core, "_GROQ_SATURE_JUSQUA", 0) or 0)}
        secours = {"dispo": sec is not None, "stats": stats.get("secours", {}),
                   "dernier": dict(core.SANTE_IA.get("secours", {}))}
        if sec is not None:
            e = sec.etat()
            secours.update(pret=e["pret"], nom=e["nom"], modele=e["modele"], actif=e["actif"], sante=e["sante"])
        local = {"dispo": loc is not None, "stats": stats.get("local", {}), "part": stats.get("part_locale", 0)}
        if loc is not None:
            try:
                el = loc.etat()
                local.update(pret=bool(el.get("ok") and el.get("modele_present")), modele=str(core.CONFIG.get("modele_local", "")),
                             mode=loc.mode())
            except Exception:
                local.update(pret=False)
        try:                                   # les IA connectées dans « Mes IA », et celle qui répond
            p = core._passerelle.etat()
            actif = p["actif"]
            services = [{"nom": l["nom"], "etat": l["etat"]} for l in p["fournisseurs"] if l["etat"] != "absent"]
        except Exception:
            actif, services = "", []
        routeur = getattr(core, "_ai_router", None)
        try:
            comparaison = routeur.comparer(30) if routeur and hasattr(routeur, "comparer") else {"jours": 30, "lignes": []}
            couts = routeur.resume_couts(1) if routeur and hasattr(routeur, "resume_couts") else {}
        except Exception:
            core.logger.exception("Comparaison des performances IA indisponible.")
            comparaison = {"jours": 30, "lignes": []}
            couts = {}
        return {"groq": groq, "secours": secours, "local": local, "actif": actif, "services": services,
                "bascules": list(core.SANTE_IA.get("bascules", []))[:8], "comparaison": comparaison,
                "couts": {**couts, "budget_journalier_usd": float(core.CONFIG.get("budget_ia_journalier_usd", 0) or 0)},
                "maintenant": time.time()}

    def compteur_ia(self, params=None) -> dict:
        """Réglages › Coûts et qualité : jetons par jour et par service, quota Groq, qualité des réponses."""
        try:
            import happy_compteur
            jours = (params or {}).get("jours", 7)
            jours = jours[0] if isinstance(jours, list) else jours
            return {"ok": True, **happy_compteur.resume(int(jours or 7))}
        except Exception:
            core.logger.exception("Compteur de coûts IA indisponible.")
            return {"ok": False, "message": "Compteur indisponible : voir le journal."}

    def definir_modele(self, nom: str):
        core.choisir_modele_manuel(nom)

    # -- diagnostic et mises à jour ------------------------------------
    def diagnostic(self) -> dict:
        res = diag.controles(core, self, globals().get("SYS")) if diag else []
        return {"dispo": diag is not None, "controles": res, "resume": diag.resume(res) if diag else {},
                "version": core.VERSION_AFFICHEE, "maj": self.maj_etat()}

    def diagnostic_action(self, action: str, details_demarrage: str = "") -> dict:
        if diag is None:
            return {"ok": False, "message": "Module de diagnostic absent."}
        if action == "rapport":
            try:
                chemin = diag.creer_rapport(
                    core, diag.controles(core, self, globals().get("SYS"), reseau=False),
                    details_demarrage=details_demarrage)
            except Exception:
                core.logger.exception("Création du rapport impossible")
                return {"ok": False, "message": "Impossible de créer le rapport (voir le journal)."}
            ouvert = diag.ouvrir(os.path.dirname(chemin))
            return {"ok": True, "chemin": chemin, "nom": os.path.basename(chemin), "dossier_ouvert": ouvert,
                    "message": "Rapport créé" + (" : le dossier s'ouvre." if ouvert else ".")}
        if action == "journal_lire":
            chemin = os.path.join(core.DOSSIER_DONNEES, "happy.log")
            try:
                with open(chemin, "r", encoding="utf-8", errors="replace") as f:
                    lignes = f.read().splitlines()[-500:]
                return {"ok": True, "texte": "\n".join(lignes), "lignes": len(lignes)}
            except FileNotFoundError:
                return {"ok": True, "texte": "", "lignes": 0}
            except OSError:
                core.logger.exception("Lecture du journal impossible")
                return {"ok": False, "message": "Impossible de lire le journal HAPPY."}
        if action == "journal":
            chemin = os.path.join(core.DOSSIER_DONNEES, "happy.log")
            if not os.path.exists(chemin):
                return {"ok": False, "message": "Aucun journal pour l'instant."}
            return {"ok": diag.ouvrir(chemin), "message": "Journal ouvert."}
        if action == "reactiver":                          # quitter le mode sans échec
            core.quitter_mode_sans_echec()
            return {"ok": True, "message": "L'IA et la voix sont réactivées."}
        return {"ok": False, "message": "Action inconnue."}

    def maj_etat(self) -> dict:
        with self._verrou_maj:
            return dict(self._maj)

    def _maj_publier(self, **champs):
        with self._verrou_maj:
            self._maj.update(champs)
            etat = dict(self._maj)
        self.publier("maj", **etat)

    def maj_verifier(self, silencieux: bool = False) -> bool:
        """Vérifie en arrière-plan. `silencieux` : au démarrage, pas de message si rien de neuf ou si ça échoue."""
        if happy_os.paquet_store():
            self._maj_publier(etat="a_jour", version="", notes="", installable=False, erreur="", message=MSG_MAJ_STORE)
            return True
        with self._verrou_maj:
            if self._maj["etat"] in ("verification", "telechargement", "installation"):
                return False
            self._maj.update(etat="verification", message="Recherche de mises à jour…", erreur="")
        self._maj_publier()

        def travail():
            try:
                r = core.verifier_mise_a_jour()
            except Exception as e:
                r = {"disponible": False, "erreur": str(e)[:200]}
            self._maj_info = r if r.get("disponible") else None
            if r.get("erreur"):
                self._maj_publier(etat="erreur", message="" if silencieux else "Vérification impossible : " + str(r["erreur"])[:160],
                                  erreur=str(r["erreur"])[:160], version="", notes="", installable=False)
            elif r.get("disponible"):
                self._maj_publier(etat="disponible", version=str(r.get("version", "")), notes=str(r.get("notes", ""))[:300],
                                  installable=bool(core.maj_installable(r.get("url", "")) and (r.get("sha256") or not core.CONFIG.get("maj_exiger_sha256", True))),
                                  message=f"La version {core.version_lisible(r.get('version'))} est disponible (tu as la {core.VERSION_AFFICHEE}).", erreur="")
                if silencieux:
                    self._toast(f"Nouvelle version {core.version_lisible(r.get('version'))} disponible : Entretien › Diagnostic.", "alerte")
            else:
                self._maj_publier(etat="a_jour", version="", notes="", installable=False, erreur="",
                                  message=f"HAPPY est à jour (version {core.VERSION_AFFICHEE}).")
        threading.Thread(target=travail, daemon=True, name="jarvis-maj-verif").start()
        return True

    def maj_installer(self) -> dict:
        """Télécharge l'installeur de la dernière vérification (jamais une adresse venue de la page), vérifie la signature
        du créateur et l'empreinte SHA-256, le lance puis ferme HAPPY : l'installeur le relance."""
        if happy_os.paquet_store():
            return {"ok": False, "message": MSG_MAJ_STORE}
        info = self._maj_info
        if not info or not info.get("disponible"):
            return {"ok": False, "message": "Vérifie d'abord les mises à jour."}
        url = str(info.get("url", ""))
        with self._verrou_maj:
            if self._maj["etat"] in ("telechargement", "installation"):
                return {"ok": False, "message": "Une installation est déjà en cours."}
        if not core.maj_installable(url):
            if url.startswith("https://"):
                import webbrowser
                webbrowser.open(url)
                return {"ok": True, "message": "Installation automatique impossible ici : page de téléchargement ouverte."}
            return {"ok": False, "message": "Pas de lien de téléchargement valide."}
        self._maj_publier(etat="telechargement", progression=0, message="Téléchargement…")

        def travail():
            try:
                chemin = core.telecharger_mise_a_jour(url, core.empreinte_de_confiance(info),
                                                      lambda p: self._maj_publier(progression=int(p), message=f"Téléchargement… {int(p)} %"))
                self._maj_publier(etat="installation", progression=100, message="Installation en cours : HAPPY va redémarrer…")
                core.lancer_installation(chemin)
            except Exception as e:
                core.logger.exception("Échec de la mise à jour.")
                self._maj_publier(etat="erreur", message="Échec de la mise à jour : " + str(e)[:160], erreur=str(e)[:160])
                return
            time.sleep(1.0)
            self.arreter()
            if self.sur_fermeture:
                self.sur_fermeture()
        threading.Thread(target=travail, daemon=True, name="jarvis-maj-install").start()
        return {"ok": True, "message": "Téléchargement lancé."}

    # -- audio : voix, micro, mot de réveil ---------------------------
    def _moteur_voix(self) -> str:
        cfg = core.CONFIG
        st = getattr(core, "_pocket", None)
        if st is not None and cfg.get("voix_moteur") in st.VOIX:
            return cfg["voix_moteur"]
        if cfg.get("voix_moteur") == "kokoro":
            return "kokoro"
        if cfg.get("utiliser_piper", True) or cfg.get("voix_moteur") == "piper":
            return "auto"
        return "windows"

    def audio_etat(self) -> dict:
        cfg = core.CONFIG
        idx = cfg.get("micro_index")
        ecoute = core._ecoute.etat() if getattr(core, "_ecoute", None) else {"installe": False}
        ecoute["accord_requis"] = happy_os.paquet_store() and core.CONFIG.get("audio_en_ligne_accord") is not True
        ecoute["locale_obligatoire"] = bool(getattr(core, "transcription_locale_obligatoire", lambda: False)())
        return {
            "micros": [{"i": i, "nom": n[:70]} for i, n in core.lister_micros()],
            "micro_index": idx if isinstance(idx, int) and not isinstance(idx, bool) else None,
            "micro_sensibilite": int(cfg.get("micro_sensibilite", 50)),
            "mot_reveil": core.MOT_REVEIL,
            "nom_assistant": core.CONFIG.get("nom_assistant", ""), "nom_produit": getattr(core, "NOM_PRODUIT", "HAPPY"),
            "moteur_voix": self._moteur_voix(),
            "piper": bool(getattr(core, "PIPER_DISPONIBLE", False)),
            "piper_voix": os.path.basename(core.voix_piper_presente()) if hasattr(core, "voix_piper_presente") else "",
            "piper_telechargement": dict(getattr(core, "_telechargement_piper", {})),
            "voix_vitesse": float(cfg.get("voix_vitesse", 1.0)), "voix_effet": cfg.get("voix_effet", "aucun"),
            "kokoro": core._kokoro.etat() if getattr(core, "_kokoro", None) else None,
            "musique": happy_musique.etat(),
            "film": happy_film.etat(),
            "homme": core._pocket.etat() if getattr(core, "_pocket", None) else None,
            "voix_ok": bool(core.VOIX_DISPONIBLE),
            "ecoute": ecoute,
            "reveil_local": bool(cfg.get("reveil_local", False)),
            "reveil_porcupine": bool(cfg.get("reveil_porcupine", False)),
            "porcupine_cle_ok": bool(str(cfg.get("porcupine_cle") or "").strip()),
            "porcupine_modele": os.path.basename(str(cfg.get("porcupine_modele") or "")),
            "porcupine_langue": os.path.basename(str(cfg.get("porcupine_langue_pv") or "")),
            "reveil_local_seuil": float(cfg.get("reveil_local_seuil", 0.5)),
        }

    def audio_regler(self, c: dict) -> dict:
        cle, valeur, cfg, msg, ok = str(c.get("cle", "")), c.get("valeur"), core.CONFIG, "", True
        try:
            if cle == "micro_index":
                if valeur in (None, "", "defaut"):
                    cfg["micro_index"] = None
                else:
                    v = int(valeur)
                    if v not in [i for i, _ in core.lister_micros()]:
                        return {"ok": False, "message": "Micro inconnu.", **self.audio_etat()}
                    cfg["micro_index"] = v
                msg = "Micro enregistré (pris en compte à la prochaine écoute)."
            elif cle == "micro_sensibilite":
                cfg["micro_sensibilite"] = max(0, min(100, int(valeur)))
                msg = "Sensibilité enregistrée (prise en compte à la prochaine écoute)."
            elif cle == "nom_assistant":                 # 6.2 : comment l'utilisateur appelle SON assistant
                v = valeur if isinstance(valeur, dict) else {"nom": valeur}
                ok, msg = core.definir_nom_assistant(str(v.get("nom", ""))[:40], bool(v.get("reveil")))
            elif cle == "mot_reveil":
                ok = core.definir_mot_reveil(str(valeur))
                msg = f"Mot de réveil : « {core.MOT_REVEIL} »." if ok else \
                      "Mot invalide : 3 à 20 lettres, sans chiffres ni symboles."
            elif cle == "reveil_moteur":
                # « texte » (Happy transcrit), « jarvis » (modèle local Hey Jarvis), « porcupine » (Happy, Porcupine)
                cfg["reveil_local"], cfg["reveil_porcupine"] = valeur == "jarvis", valeur == "porcupine"
                msg = {"texte": "Réveil par la voix transcrite : dis « Happy ».",
                       "jarvis": "Réveil local activé : dis « Hey Jarvis ». Le premier usage télécharge les modèles (3,6 Mo).",
                       "porcupine": "Réveil Porcupine activé : dis « Happy »."}.get(str(valeur), "")
                if valeur == "porcupine" and not (str(cfg.get("porcupine_cle") or "").strip() and cfg.get("porcupine_modele")):
                    msg = "Colle ta clé Picovoice et choisis le fichier .ppn de « Happy » pour finir la mise en place."
                if self.veille_active:
                    msg += " Coupe puis relance la veille pour l'appliquer."
            elif cle == "porcupine_reglages":
                v = valeur if isinstance(valeur, dict) else {}
                for k_cfg, k_in in (("porcupine_cle", "cle"), ("porcupine_modele", "modele"), ("porcupine_langue_pv", "langue")):
                    if str(v.get(k_in, "")).strip():
                        cfg[k_cfg] = str(v[k_in]).strip().strip('"')
                msg = "Réglages Porcupine enregistrés."
            elif cle == "porcupine_test":
                if self.veille_active or self._ecoute_en_cours:
                    return {"ok": False, "message": "Coupe d'abord la veille ou l'écoute : le micro est occupé.", **self.audio_etat()}
                return {**self.audio_etat(), **core.tester_reveil_porcupine(6.0)}
            elif cle == "reveil_local":
                cfg["reveil_local"] = bool(valeur)
                msg = ("Réveil local activé : dis « Hey Jarvis ». Le premier usage télécharge les modèles (3,6 Mo)."
                       if valeur else "Réveil local désactivé : retour à la détection en ligne du mot de réveil.")
                if self.veille_active:
                    msg += " Coupe puis relance la veille pour l'appliquer."
            elif cle == "audio_en_ligne":                       # l'accord, donné dans la fenêtre qui dit ce qui part
                cfg["audio_en_ligne_accord"], cfg["transcription_locale"] = True, "non"
                msg = "Transcription en ligne (Google) rétablie."
            elif cle == "transcription_locale" and not valeur and happy_os.paquet_store() and cfg.get("audio_en_ligne_accord") is not True:
                return {"ok": False, "message": MSG_ACCORD_VOIX, **self.audio_etat()}
            elif cle == "transcription_locale":
                cfg["audio_en_ligne_accord"] = None if valeur else cfg.get("audio_en_ligne_accord")     # revenir sur le PC retire l'accord
                cfg["transcription_locale"] = "oui" if valeur else "non"
                msg = ("Transcription locale obligatoire : si Whisper échoue, l'audio n'est pas envoyé en ligne." if valeur
                       else "Transcription en ligne (Google) rétablie.")
                if valeur and getattr(core, "_ecoute", None):
                    threading.Thread(target=core._ecoute.charger, daemon=True).start()
            elif cle == "moteur_voix":
                if str(valeur) not in ("auto", "parakeet", "whisper"):
                    return {"ok": False, "message": "Moteur inconnu.", **self.audio_etat()}
                cfg["moteur_voix"] = str(valeur)
                msg = ("Moteur enregistré : chargement en cours (Parakeet télécharge ≈ 670 Mo la première fois)."
                       if str(valeur) != "whisper" else "Moteur enregistré : Whisper.")
                if getattr(core, "_ecoute", None):
                    threading.Thread(target=core._ecoute.charger, kwargs={"force": True}, daemon=True).start()
            elif cle == "whisper_modele":
                if str(valeur) not in ("auto", "tiny", "base", "small", "medium", "large-v3-turbo"):
                    return {"ok": False, "message": "Modèle Whisper inconnu.", **self.audio_etat()}
                cfg["whisper_modele"] = str(valeur)
                msg = "Modèle Whisper enregistré : chargement en cours (le premier peut télécharger plusieurs centaines de Mo)."
                if getattr(core, "_ecoute", None):
                    threading.Thread(target=core._ecoute.charger, kwargs={"force": True}, daemon=True).start()
            elif cle == "kokoro_telecharger":
                r = core._kokoro.telecharger() if getattr(core, "_kokoro", None) else {"message": "Module Kokoro absent."}
                return {"ok": True, "message": r.get("message", ""), **self.audio_etat()}
            elif cle == "piper_telecharger":
                core.telecharger_voix_piper()
                time.sleep(0.2)
                return {"ok": True, "message": "Téléchargement de la voix Piper…", **self.audio_etat()}
            elif cle == "whisper_charger":
                if getattr(core, "_ecoute", None):
                    threading.Thread(target=core._ecoute.charger, kwargs={"force": True}, daemon=True).start()
                return {"ok": True, "message": "Chargement du moteur de transcription… (la première fois, téléchargement du modèle)", **self.audio_etat()}
            elif cle == "reveil_local_seuil":
                cfg["reveil_local_seuil"] = round(max(0.1, min(0.95, float(valeur))), 2)
                msg = "Seuil enregistré."
            elif cle == "reveil_local_test":
                if self.veille_active or self._ecoute_en_cours:
                    return {"ok": False, "message": "Coupe d'abord la veille ou l'écoute : le micro est occupé.", **self.audio_etat()}
                r = core.tester_reveil_local(6.0)
                return {**self.audio_etat(), **r}
            elif cle == "voix_effet":
                if valeur not in happy_timbre.CHOIX:
                    return {"ok": False, "message": "Réglage inconnu.", **self.audio_etat()}
                cfg["voix_effet"], msg = valeur, "Présence de la voix enregistrée. Clique sur « Écouter un exemple » pour l'entendre."
            elif cle == "presentation_musique":
                if valeur not in happy_musique.CHOIX:
                    return {"ok": False, "message": "Réglage inconnu.", **self.audio_etat()}
                cfg["presentation_musique"], msg = valeur, "Musique de la présentation enregistrée."
            elif cle in ("film_lancer", "film_lancer_courte", "film_annuler", "film_montrer"):          # la vidéo de la présentation
                r = getattr(happy_film, cle.split("_", 1)[1])()
                return {**self.audio_etat(), **r}
            elif cle == "homme_telecharger":
                r = core._pocket.telecharger() if getattr(core, "_pocket", None) else {"ok": False, "message": "Voix indisponible."}
                return {**self.audio_etat(), **r}
            elif cle == "moteur_voix":
                st = getattr(core, "_pocket", None)
                if st is not None and valeur in st.VOIX:
                    cfg["voix_moteur"] = valeur                                     # la voix d'avant reste le repli
                    if not st.modele_present():
                        st.telecharger()
                        core.sauvegarder_config()
                        return {"ok": True, "message": "Voix naturelle choisie : téléchargement (≈ 220 Mo, 130 une fois installée) ; Piper parle en attendant.", **self.audio_etat()}
                    threading.Thread(target=st._charger, daemon=True, name="jarvis-voix-homme").start()
                elif valeur == "auto":
                    cfg["utiliser_piper"], cfg["voix_moteur"] = True, "piper"
                elif valeur == "windows":
                    cfg["utiliser_piper"], cfg["voix_moteur"] = False, "windows"
                elif valeur == "kokoro":
                    cfg["utiliser_piper"], cfg["voix_moteur"] = True, "kokoro"       # Piper reste le repli
                    kok = getattr(core, "_kokoro", None)
                    if kok is not None and not kok.modele_present():
                        kok.telecharger()
                        msg = "Voix Kokoro choisie : téléchargement du modèle (≈ 120 Mo) ; Piper parle en attendant."
                        core.sauvegarder_config()
                        return {"ok": True, "message": msg, **self.audio_etat()}
                else:
                    return {"ok": False, "message": "Moteur inconnu.", **self.audio_etat()}
                msg = "Moteur de voix enregistré."
            elif cle == "voix_vitesse":
                v = max(0.7, min(1.5, float(valeur)))
                cfg["voix_vitesse"] = round(v, 2)
                cfg["voix_piper_longueur"] = round(1.20 / v, 3)
                cfg["vitesse_voix"] = int(175 * v)
                moteur = getattr(core, "moteur_voix", None)
                if moteur is not None:
                    if core.verrou_voix.acquire(timeout=0.3):        # ne bloque pas si HAPPY est en train de parler
                        try:
                            moteur.setProperty("rate", cfg["vitesse_voix"])
                        except Exception:
                            pass
                        finally:
                            core.verrou_voix.release()
                msg = "Vitesse enregistrée."
            else:
                return {"ok": False, "message": "Réglage inconnu.", **self.audio_etat()}
        except (TypeError, ValueError):
            return {"ok": False, "message": "Valeur invalide.", **self.audio_etat()}
        if ok:
            core.sauvegarder_config()
        return {"ok": ok, "message": msg, **self.audio_etat()}

    def voix_test(self) -> bool:
        def dire():
            try:
                core.parler("Bonjour, je suis HAPPY. Voici ma voix avec ces réglages.")
            except Exception:
                core.logger.exception("Test de la voix en échec")
        threading.Thread(target=dire, daemon=True, name="jarvis-test-voix").start()
        return True

    def media_en_cours(self) -> dict:
        """Morceau/vidéo en lecture, deviné d'après les titres de fenêtres (Spotify, YouTube). Windows seulement."""
        pc = getattr(core, "_pc", None)
        if pc is None or not getattr(pc, "WINDOWS", False):
            return {"titre": "", "source": ""}
        try:
            for _h, titre, _pid, proc in pc._fenetres_utilisateur():
                nom = (proc or "").lower()
                if nom.startswith("spotify") and " - " in titre and titre.lower() != "spotify":
                    return {"titre": titre[:120], "source": "Spotify"}
                if titre.endswith(" - YouTube") or " - YouTube - " in titre:
                    return {"titre": titre.split(" - YouTube")[0][:120], "source": "YouTube"}
        except Exception:
            pass
        return {"titre": "", "source": ""}

    # -- agenda, tâches, notes (page Agenda) -------------------------
    def agenda_donnees(self) -> dict:
        ex = getattr(core, "_extras", None)
        if ex is None:
            return {"dispo": False, "agenda": [], "taches": [], "notes": []}
        import datetime
        maintenant = datetime.datetime.now()
        agenda = []
        for e in sorted(ex._lire("agenda.json", []), key=lambda e: str(e.get("quand", ""))):
            try:
                dt = datetime.datetime.fromisoformat(e["quand"])
            except Exception:
                continue
            agenda.append({"id": e.get("id"), "titre": str(e.get("titre", ""))[:200], "quand": e["quand"],
                           "quand_fr": ex._quand_fr(dt, maintenant), "avant": int(e.get("avant") or 0),
                           "repete": e.get("repete", "aucune"), "passe": dt < maintenant and e.get("repete", "aucune") == "aucune"})
        aujourdhui = maintenant.date().isoformat()
        taches = [{"i": i, "id": t.get("id"), "texte": str(t.get("texte", ""))[:300], "fait": bool(t.get("fait")),
                   "echeance": t.get("echeance", ""), "priorite": t.get("priorite", "normale"),
                   "en_retard": bool(t.get("echeance")) and not t.get("fait") and t["echeance"] < aujourdhui}
                  for i, t in enumerate(ex.assurer_ids_taches())]
        notes = [{"i": i, "texte": str(n.get("texte", ""))[:500], "date": n.get("date", "")}
                 for i, n in enumerate(ex._lire("notes.json", []))]
        cours = []                                   # emploi du temps du lycée (happy_emploi) : les prochaines 24 h
        emploi = getattr(core, "_emploi", None)
        if emploi is not None:
            try:
                for c in emploi.cours():
                    dt = datetime.datetime.fromisoformat(c["debut"])
                    if not c["annule"] and not c["journee"] and maintenant <= dt <= maintenant + datetime.timedelta(hours=24):
                        cours.append({"titre": c["titre"] + (f" · {c['lieu']}" if c.get("lieu") else ""), "quand": c["debut"],
                                      "quand_fr": ex._quand_fr(dt, maintenant)})
            except Exception:
                core.logger.exception("Emploi du temps illisible pour le widget.")
        modes = getattr(core, "_modes", None)        # tâches que l'écran d'accueil met en avant dans ce mode de vie
        return {"dispo": True, "agenda": agenda, "taches": taches, "notes": notes, "cours": cours[:6],
                "en_avant": modes.en_avant(taches) if modes is not None else {"max": 0, "ids": []}}

    def agenda_action(self, c: dict) -> dict:
        ex = getattr(core, "_extras", None)
        if ex is None:
            return {"ok": False, "message": "Module agenda absent.", **self.agenda_donnees()}
        action, msg, ok = str(c.get("action", "")), "", True
        texte = str(c.get("texte", "")).strip()[:300]
        try:
            i = int(c.get("i")) if c.get("i") is not None else None
        except (TypeError, ValueError):
            i = None
        with ex._verrou:
            if action == "evenement":
                msg = ex.ajouter_evenement(str(c.get("titre", "")).strip()[:200], str(c.get("quand", ""))[:80],
                                           int(c.get("avant") or 0) if str(c.get("avant") or 0).isdigit() else 0,
                                           str(c.get("repete", "aucune")))
                ok = msg.startswith("C'est noté")
            elif action == "evenement_supprimer":
                liste = ex._lire("agenda.json", [])
                reste = [e for e in liste if e.get("id") != c.get("id")]
                ok = len(reste) != len(liste)
                if ok:
                    ex._ecrire("agenda.json", reste)
                msg = "Rappel supprimé." if ok else "Ce rappel n'existe plus."
            elif action == "tache":
                msg = ex.ajouter_tache(texte, c.get("echeance"), c.get("priorite")); ok = msg.startswith("Tâche ajoutée")
            elif action == "tache_modifier":
                liste = ex._lire("taches.json", [])
                tid = str(c.get("id") or "")
                t = next((x for x in liste if x.get("id") == tid), None)
                ech = ex.norm_echeance(c.get("echeance")) if "echeance" in c else None
                if t is None:
                    ok, msg = False, "Cette tâche n'existe plus."
                elif "echeance" in c and ech is None:
                    ok, msg = False, "Date invalide (format attendu : AAAA-MM-JJ)."
                else:
                    if texte:
                        t["texte"] = texte
                    if "echeance" in c:
                        if ech:
                            t["echeance"] = ech
                        else:
                            t.pop("echeance", None)
                    if "priorite" in c:
                        p = str(c.get("priorite")).lower()
                        if p in ex.PRIORITES and p != "normale":
                            t["priorite"] = p
                        else:
                            t.pop("priorite", None)
                    ex._ecrire("taches.json", liste)
            elif action == "taches_vider":
                liste = ex._lire("taches.json", [])
                reste = [t for t in liste if not t.get("fait")]
                n = len(liste) - len(reste)
                if n:
                    ex._ecrire("taches.json", reste)
                msg = f"{n} tâche(s) terminée(s) retirée(s)." if n else "Aucune tâche terminée à retirer."
            elif action in ("tache_basculer", "tache_supprimer"):
                liste = ex._lire("taches.json", [])
                tid = str(c.get("id") or "")
                if tid:  # l'identifiant prime sur la position : la liste a pu changer entre-temps
                    i = next((n for n, t in enumerate(liste) if t.get("id") == tid), None)
                ok = i is not None and 0 <= i < len(liste)
                if ok:
                    if action == "tache_supprimer":
                        liste.pop(i)
                    else:
                        t = liste[i]
                        t["fait"] = not t.get("fait")
                        if t["fait"]:
                            import datetime
                            t["fini"] = datetime.datetime.now().isoformat(timespec="minutes")
                        else:
                            t.pop("fini", None)
                    ex._ecrire("taches.json", liste)
                msg = "" if ok else "Cette tâche n'existe plus."
            elif action == "note":
                msg = ex.ajouter_note(texte); ok = msg.startswith("Note enregistrée")
            elif action == "note_supprimer":
                liste = ex._lire("notes.json", [])
                ok = i is not None and 0 <= i < len(liste)
                if ok:
                    liste.pop(i)
                    ex._ecrire("notes.json", liste)
                msg = "" if ok else "Cette note n'existe plus."
            else:
                ok, msg = False, "Action inconnue."
        return {"ok": ok, "message": msg, **self.agenda_donnees()}

    # -- recherche web (Brave) et routines ---------------------------
    def recherche_etat(self) -> dict:
        mod = getattr(core, "_recherche", None)
        import happy_connexion_auto
        return {"dispo": bool(mod), "cle": bool(mod and mod.cle_definie()), "auto": happy_connexion_auto.etat()}

    def recherche_auto(self) -> dict:
        mod = getattr(core, "_recherche", None)
        if not mod:
            return {"ok": False, "message": "Module de recherche absent."}
        import happy_connexion_auto
        return happy_connexion_auto.demarrer(mod)

    def recherche_definir(self, cle: str) -> dict:
        mod = getattr(core, "_recherche", None)
        if not mod:
            return {"ok": False, "dispo": False, "cle": False, "message": "Module de recherche absent."}
        if not mod.definir_cle(cle):
            return {"ok": False, **self.recherche_etat(), "message": "Clé invalide (lettres, chiffres, - et _)."}
        if not cle.strip():
            return {"ok": True, **self.recherche_etat(), "message": "Clé retirée."}
        try:
            n = len(mod.chercher("jarvis", 1))
            return {"ok": True, **self.recherche_etat(), "message": "Clé valide, recherche opérationnelle." if n else "Clé enregistrée."}
        except RuntimeError as e:
            return {"ok": False, **self.recherche_etat(), "message": str(e)}

    def spotify(self, c: dict = None) -> dict:
        try:
            import happy_spotify as sp
        except Exception:
            return {"ok": False, "dispo": False, "message": "Module Spotify absent."}
        sp.enregistrer(core)
        action = str((c or {}).get("action", ""))
        if action == "connecter":
            return {"dispo": True, **sp.connecter(str(c.get("client_id", ""))[:60])}
        if action == "deconnecter":
            return {"ok": True, "dispo": True, **sp.deconnecter()}
        return {"ok": True, "dispo": True, **sp.etat()}

    def routines(self) -> list:
        mod = getattr(core, "_routines", None)
        return mod.liste_pour_interface() if mod else []

    def routine_action(self, action: str, nom: str, etapes=None) -> dict:
        mod = getattr(core, "_routines", None)
        if not mod:
            return {"ok": False, "routines": []}
        if action == "annuler":
            return {"ok": True, "message": mod.annuler_extinction(), "routines": mod.liste_pour_interface()}
        if action == "creer":
            msg = mod.creer_routine(nom, etapes)
            return {"ok": msg.startswith("Routine «"), "message": msg, "routines": mod.liste_pour_interface()}
        if action == "supprimer":
            msg = mod.supprimer_routine(nom)
        elif action == "lancer":
            def tache():
                try:
                    self._toast(mod.lancer_routine(nom), "info")
                except Exception:
                    core.logger.exception("Routine en échec")
            threading.Thread(target=tache, daemon=True, name="jarvis-routine").start()
            return {"ok": True, "routines": mod.liste_pour_interface()}
        else:
            return {"ok": False, "routines": mod.liste_pour_interface()}
        return {"ok": True, "message": msg, "routines": mod.liste_pour_interface()}

    # ---- sauvegarde
    def sauvegarde(self, c=None) -> dict:
        if sauv is None:
            return {"ok": False, "dispo": False, "message": "Module de sauvegarde absent."}
        sauv.enregistrer(core)
        c = c or {}
        a = str(c.get("action", ""))
        r = {"ok": True}
        if a == "creer":
            r = sauv.creer("")
        elif a == "restaurer":
            if self.traitement_en_cours:
                r = {"ok": False, "message": "HAPPY est occupé : réessaie dans un instant."}
            else:
                r = sauv.restaurer(str(c.get("nom", "")))
                if r.get("ok"):                       # recharge en mémoire : sinon un enregistrement ultérieur écraserait la restauration
                    try:
                        core.recharger_config()
                        core.historique_conversation[:] = core.charger_memoire()
                        core.oublier_fil()
                    except Exception:
                        core.logger.exception("Rechargement après restauration incomplet")
        elif a == "supprimer":
            r = sauv.supprimer(str(c.get("nom", "")))
        elif a == "auto":
            core.CONFIG["sauvegarde_auto"] = bool(c.get("valeur"))
            core.sauvegarder_config()
        elif a == "nettoyer":                         # 10.1 : retire les clés des sauvegardes d'avant, seulement sur ton clic
            r = sauv.nettoyer()
        elif a in ("dossier", "ancien_dossier"):
            chemin = sauv.dossier() if a == "dossier" else sauv.ancien_dossier()
            try:
                import happy_os
                if chemin:
                    happy_os.ouvrir(chemin)
            except Exception:
                r = {"ok": False, "message": "Impossible d'ouvrir le dossier : " + chemin}
        return {**sauv.etat(), **{k: v for k, v in r.items()}}

    # ---- mail
    def mail(self, c=None) -> dict:
        ex = getattr(core, "_extras", None)
        if ex is None:
            return {"ok": False, "dispo": False, "message": "Module mail absent."}
        c = c or {}
        a = str(c.get("action", ""))
        if a == "connecter":
            port = c.get("port")
            return {"dispo": True, **ex.mail_connecter(str(c.get("adresse", ""))[:120], str(c.get("mdp", ""))[:120],
                                                       str(c.get("imap", ""))[:80], str(c.get("smtp", ""))[:80], port if isinstance(port, int) else 0)}
        import happy_connexion_auto
        if a == "auto":                                  # « Connecter ma boîte » : HAPPY crée le mot de passe d'application
            import happy_mail
            return {**ex.mail_etat(), "dispo": True, **happy_mail.connecter(str(c.get("adresse", ""))[:120])}
        if a == "annuler":
            happy_connexion_auto.arreter("mail")
        if a == "deconnecter":
            return {"dispo": True, **ex.mail_deconnecter()}
        return {"ok": True, "dispo": True, **ex.mail_etat(), "auto": happy_connexion_auto.etat("mail")}

    # ---- profils
    def profils_action(self, c=None) -> dict:
        if profils is None:
            return {"ok": False, "dispo": False}
        profils.lier(core)
        c = c or {}
        a = str(c.get("action", ""))
        ok, msg = True, ""
        if a == "creer":
            ok, msg = profils.creer(str(c.get("nom", "")), str(c.get("prenom", "")))
        elif a == "activer":
            if self.traitement_en_cours:
                ok, msg = False, "HAPPY est occupé : réessaie dans un instant."
            else:
                ok, msg = profils.activer(str(c.get("id", "")))
                if ok:
                    self.historique.clear()
                    self.publier("profil", id=str(c.get("id", "")))
        elif a == "supprimer":
            ok, msg = profils.supprimer(str(c.get("id", "")))
        elif a == "prenom":
            ok = profils.modifier_prenom(str(c.get("id", "")), str(c.get("prenom", "")))
        elif a == "appareil":
            ok = profils.lier_appareil(str(c.get("appareil", ""))[:64], str(c.get("id", "")))
        return {"ok": ok, "dispo": True, "message": msg, **profils.etat()}

    # ---- automatisations
    def cerveau(self, c=None) -> dict:
        """Réglages › Cerveau : moteur local (Ollama), routeur, statistiques."""
        loc = getattr(core, "_local", None)
        message, ok = "", True
        if c:
            action, valeur = str(c.get("action", "")), c.get("valeur")
            if action == "activation":
                if not isinstance(valeur, bool):
                    return {**self.cerveau(), "dispo": True, "ok": False,
                            "message": "Valeur d'activation invalide."}
                precedent = bool(core.CONFIG.get("routeur_ia_actif", False))
                core.CONFIG["routeur_ia_actif"] = valeur
                if precedent == valeur:
                    message = "Réglage déjà appliqué."
                elif valeur:
                    message = "Activation enregistrée : redémarre Happy pour charger Ollama."
                elif loc is not None or precedent:
                    message = "Désactivation enregistrée : redémarre Happy pour appliquer le changement."
                else:
                    message = "Désactivation enregistrée."
            elif action == "tarifs":
                modele = str(c.get("modele", "") or "").strip()
                if not re.fullmatch(r"[A-Za-z0-9._:/-]{1,120}", modele):
                    return {**self.cerveau(), "ok": False, "message": "Nom de modèle invalide."}
                try:
                    entree = float(c.get("entree_usd_million"))
                    sortie = float(c.get("sortie_usd_million"))
                    budget = float(c.get("budget_journalier_usd", 0) or 0)
                    if not all(math.isfinite(x) and 0 <= x <= 100_000 for x in (entree, sortie, budget)):
                        raise ValueError()
                except (TypeError, ValueError):
                    return {**self.cerveau(), "ok": False,
                            "message": "Tarifs et budget doivent être des montants valides et positifs."}
                tarifs = core.CONFIG.get("tarifs_ia", {})
                if not isinstance(tarifs, dict):
                    tarifs = {}
                tarifs[modele] = {"entree_usd_million": entree, "sortie_usd_million": sortie}
                core.CONFIG["tarifs_ia"] = tarifs
                core.CONFIG["budget_ia_journalier_usd"] = budget
                message = f"Tarifs enregistrés pour {modele}. Le budget est informatif et ne bloque pas les appels."
            elif loc is None:
                return {**self.cerveau(), "dispo": True, "ok": False,
                        "message": "Active le cerveau Ollama puis redémarre Happy pour accéder à ces réglages.",
                        }
            elif action == "mode" and valeur in ("auto", "groq", "local"):
                core.CONFIG["moteur_ia"] = valeur
                message = {"auto": "Mode automatique : le routeur choisit à chaque demande.",
                           "groq": "Toujours en ligne (Groq).", "local": "Toujours sur le PC (modèle local)."}[valeur]
            elif action == "modele":
                v = str(valeur or "").strip()
                if not re.fullmatch(r"[A-Za-z0-9._\-/]+(:[A-Za-z0-9._\-]+)?", v):
                    return {**self.cerveau(), "ok": False,
                            "message": "Nom de modèle invalide (ex : qwen3:4b)."}
                core.CONFIG["modele_local"] = v
                e2 = loc.etat(frais=True)
                message = f"Modèle local : {v}."
                if e2["ok"] and e2["modele_present"]:
                    threading.Thread(target=loc.sonder, args=(v,), daemon=True).start()
                    message += " Chargement en mémoire…"
                elif e2["ok"]:
                    message += " Pas encore téléchargé : clique sur Télécharger."
            elif action == "modele_vision":
                v = str(valeur or "").strip()
                if not re.fullmatch(r"[A-Za-z0-9._\-/]+(:[A-Za-z0-9._\-]+)?", v):
                    return {**self.cerveau(), "ok": False,
                            "message": "Nom de modèle invalide (ex : qwen2.5vl:3b)."}
                core.CONFIG["modele_vision_local"] = v
                message = f"Modèle de vision local : {v}."
            elif action == "oublier_apprentissage":
                loc.oublier_apprentissage()
                message = "Le routeur a oublié ce qu'il avait appris."
            elif action == "seuil":
                core.CONFIG["routeur_seuil"] = round(max(0.0, min(1.0, float(valeur))), 2)
                message = "Seuil du routeur enregistré."
            elif action == "telecharger":
                r = loc.telecharger_modele(str(valeur or ""))
                ok, message = r["ok"], r["message"]
            elif action == "tester":
                if not loc.disponible():
                    return {**self.cerveau(), "ok": False,
                            "message": "Le modèle local n'est pas prêt."}
                gpu = loc.part_gpu()
                debut = time.time()
                try:
                    perso = (f"Tu es {core.NOM_ASSISTANT}, l'assistant personnel de l'utilisateur, façon majordome "
                             "numérique : poli, flegmatique, en français.")
                    rep, _ = core.creer_completion(loc.nom(), [{"role": "system", "content": perso},
                                                               {"role": "user", "content": "Présente-toi en une phrase."}],
                                                   secours=False, description="Test du cerveau local", max_tokens=300)
                    duree = time.time() - debut
                    jetons = getattr(getattr(rep, "usage", None), "completion_tokens", 0) or 0
                    texte = (rep.choices[0].message.content or "").strip()
                    message = (f"« {texte[:160] or '(réponse vide : le modèle a réfléchi sans conclure)'} » — {duree:.1f} s"
                               + (f", {jetons / max(0.1, duree):.0f} jetons/s" if jetons else "")
                               + (" (premier appel : chargement du modèle compris)" if gpu < 0 else ""))
                    loc._profils.setdefault(loc.modele_local(), {})["gpu_pct"] = loc.part_gpu()
                except Exception as e:
                    ok, message = False, f"Échec du test : {e}"
            else:
                return {"ok": False, "message": "Action inconnue.", **self.cerveau()}
            core.sauvegarder_config()
            if action == "tarifs":
                return {**self.cerveau(), "ok": True, "message": message,
                        "couts": {"modele": modele, "tarif": tarifs[modele],
                                  "budget_journalier_usd": budget}}
        budget = float(core.CONFIG.get("budget_ia_journalier_usd", 0) or 0)
        tarifs = core.CONFIG.get("tarifs_ia", {})
        modele_principal = str(core.MODELE_IA)
        tarif_actuel = tarifs.get(modele_principal, {}) if isinstance(tarifs, dict) else {}
        if loc is None:
            actif = bool(core.CONFIG.get("routeur_ia_actif", False))
            return {"dispo": True, "ok": ok, "message": message or
                    ("Activation enregistrée : redémarre Happy pour charger Ollama."
                     if actif else "Ollama est désactivé et n'est pas interrogé."),
                    "actif": actif, "session_active": False, "redemarrage_requis": actif,
                    "mode": str(core.CONFIG.get("moteur_ia", "auto")),
                    "modele_local": str(core.CONFIG.get("modele_local", "qwen2.5:3b")),
                    "conseille": "qwen2.5:3b", "ollama": {"ok": None, "erreur": "État non vérifié tant qu'Ollama est désactivé.",
                                                                 "modeles": [], "modele_present": False},
                    "telechargement": {"en_cours": False, "pourcent": 0, "message": "", "modele": ""},
                    "stats": {}, "couts": {"modele": modele_principal, "tarif": tarif_actuel,
                                           "budget_journalier_usd": budget}}
        e = loc.etat(frais=bool(c))
        actif = bool(core.CONFIG.get("routeur_ia_actif", False))
        return {"dispo": True, "ok": ok, "message": message, "actif": actif, "session_active": True,
                "redemarrage_requis": not actif, "mode": loc.mode(), "modele_local": loc.modele_local(),
                "conseille": loc.MODELE_CONSEILLE, "seuil": float(core.CONFIG.get("routeur_seuil", 0.3)),
                "threads": loc._threads_cpu(),
                "ollama": {"ok": e["ok"], "erreur": e["erreur"], "version": e["version"],
                           "modeles": e["modeles"][:20], "modele_present": e["modele_present"]},
                "groq": bool(getattr(core, "client_ia", None)), "telechargement": loc.etat_telechargement(),
                "profil": loc.profil() if e["ok"] and e["modele_present"] else {},
                "quota": loc.economie_quota(), "appris": loc.apprentissage(),
                "modele_vision": loc.modele_vision(), "vision_present": loc.vision_disponible(),
                "vision_conseille": loc.MODELE_VISION_CONSEILLE,
                "stats": loc.statistiques(7),
                "couts": {"modele": modele_principal, "tarif": tarif_actuel,
                          "budget_journalier_usd": budget}}

    def auto_action(self, c=None) -> dict:
        if AUTO is None:
            return {"ok": False, "dispo": False}
        c = c or {}
        a = str(c.get("action", ""))
        msg = ""
        ok = True
        if a == "creer":
            ok, msg = auto.creer_regle(str(c.get("mode", "")), str(c.get("type", "")), str(c.get("heure", "")), c.get("jours"),
                                       demande=str(c.get("demande", "")), dire=bool(c.get("dire")))
        elif a == "supprimer":
            ok = auto.supprimer_regle(str(c.get("id", "")))
        elif a == "basculer":
            ok = auto.basculer_regle(str(c.get("id", "")))
        elif a == "telephone":
            auto.definir_telephone(str(c.get("nom", "")))
            AUTO.presence = None
        elif a == "appareils":
            return {"ok": True, "dispo": True, "appareils": auto.pairs(), **AUTO.etat()}
        return {"ok": ok, "dispo": True, "message": msg, **AUTO.etat()}


# ============================================================
# SERVEUR HTTP
# ============================================================
CTRL = Controleur()
AUTO = None
if auto is not None:
    try:
        auto.enregistrer(core)
        AUTO = auto.Automatisations(CTRL)
    except Exception:                      # pragma: no cover
        AUTO = None

# ============================================================
# ASSISTANT DE CODAGE (pages Atelier, Projets, Chat IA)
# ============================================================
class TacheIA:
    """Un appel IA en streaming soumis au pool borné de HAPPY. Les morceaux de
    réponse partent par le flux d'événements (au plus toutes les 80 ms)."""
    INTERVALLE = 0.08

    def __init__(self, ctrl, genre: str):
        self.ctrl, self.genre = ctrl, genre
        self.en_cours = False
        self._arret = None
        self.erreur_lancement = ""
        self._verrou = threading.Lock()

    def lancer(self, fonction) -> bool:
        """`fonction(on_morceau, arret)` -> texte final. Faux si une tâche tourne déjà."""
        with self._verrou:
            if self.en_cours:
                return False
            self.en_cours = True
            self.erreur_lancement = ""
        self._arret = arret = threading.Event()
        self.ctrl.publier("ia", k=self.genre, phase="debut")
        dernier = [0.0]

        def on_morceau(texte):
            maintenant = time.monotonic()
            if maintenant - dernier[0] >= self.INTERVALLE:
                dernier[0] = maintenant
                self.ctrl.publier("ia", k=self.genre, phase="morceau", texte=texte)

        def executer():
            try:
                resultat = fonction(on_morceau, arret)
            except Exception as e:
                core.logger.exception("Tâche IA (%s) échouée", self.genre)
                resultat = f"Erreur inattendue : {e}"
            finally:
                with self._verrou:
                    self.en_cours = False
                self.ctrl.publier("ia", k=self.genre, phase="fin", texte=resultat or "(réponse vide)")

        try:
            import happy_ressources
            happy_ressources.soumettre(executer, nom="ia-" + self.genre)
        except Exception as e:
            with self._verrou:
                self.en_cours = False
                self.erreur_lancement = ("HAPPY est très sollicité ; cette demande n'a pas été lancée. "
                                         "Réessaie dans un instant.")
            core.logger.warning("Admission de la tâche IA (%s) refusée : %s", self.genre, e)
            self.ctrl.publier("ia", k=self.genre, phase="fin", texte=self.erreur_lancement)
            return False
        return True

    def arreter(self):
        if self._arret is not None:
            self._arret.set()


class Code:
    """Tout ce que font les pages Atelier / Projets / Chat IA, côté Python."""
    MAX_PIECES = 8
    MAX_OCTETS_PIECE = 25_000_000           # un cours en PDF avec des images pèse vite 10 à 20 Mo

    def __init__(self, ctrl):
        self.ctrl = ctrl
        self.taches = {k: TacheIA(ctrl, k) for k in ("atelier", "projets", "chat")}
        self.pieces = []                         # pièces jointes du prochain message du Chat
        self._n_piece = 0
        self._verrou = threading.Lock()

    # -- disponibilité ----------------------------------------------
    def dispo(self) -> bool:
        return codeur is not None

    def ia_prete(self):
        if codeur is None:
            return False, "Le module de codage (happy_code.py) est introuvable."
        if codeur.ia_prete():
            return True, ""
        return False, codeur.message_indisponible()

    def etat_taches(self) -> dict:
        return {k: t.en_cours for k, t in self.taches.items()}

    def meta(self) -> dict:
        if codeur is None:
            return {"dispo": False}
        pret, msg = self.ia_prete()
        return {"dispo": True, "ia_prete": pret, "indispo": msg,
                "actions": [{"cle": c, "libelle": a["libelle"], "infobulle": a["infobulle"]}
                            for c, a in codeur.ACTIONS.items()],
                "langages": list(codeur.LANGAGES_ATELIER),
                "budget": codeur.budget_contexte(),
                "dossier": codeur.dossier_projet(),
                "sys_chat": len(codeur.SYSTEME_CHAT)}

    def lancer(self, genre: str, fonction):
        pret, msg = self.ia_prete()
        if not pret:
            return {"ok": False, "erreur": msg}
        tache = self.taches[genre]
        if not tache.en_cours and tache.lancer(fonction):
            return {"ok": True}
        return {"ok": False, "erreur": tache.erreur_lancement or "Une réponse est déjà en cours."}

    def arreter(self, genre: str):
        t = self.taches.get(genre)
        if t:
            t.arreter()

    # -- Atelier ----------------------------------------------------
    def atelier(self, code: str, action: str, langage: str, consigne: str) -> dict:
        code = str(code or "")
        consigne = str(consigne or "").strip()
        langage = str(langage or "auto")
        if codeur is not None and langage not in codeur.LANGAGES_ATELIER:
            langage = "auto"
        pf = getattr(core, "_portfolio", None)
        r = pf.reponse_en_attente(consigne) if consigne and pf is not None else None   # « oui » à sa question
        if r is not None or (consigne and pf is not None and pf.est_demande(consigne)):
            # « fais-moi un portfolio pour mon BTS SIO SLAM » : l'Atelier construit le site complet.
            r = r if r is not None else pf.lancer(None, consigne)
            return {"ok": r.get("ok", False), "portfolio": True, "message": r.get("message", ""),
                    **({} if r.get("ok") else {"erreur": r.get("message", "")})}
        if consigne:
            action = ""
        elif not code.strip():
            return {"ok": False, "erreur": "Rien à analyser : colle du code dans l'éditeur."}
        elif action not in (codeur.ACTIONS if codeur else {}):
            action = "expliquer"
        return self.lancer("atelier", lambda om, ar: codeur.analyser_code(
            code, action, langage, consigne_libre=consigne, on_morceau=om, arret=ar))

    # -- Projets : accès aux fichiers (confiné au dossier du projet) --
    def racine(self) -> str:
        if codeur is None:
            return ""
        r = codeur.dossier_projet()
        return os.path.realpath(r) if r and os.path.isdir(r) else ""

    def resoudre(self, rel):
        """Chemin absolu d'un fichier du projet, ou None s'il sort du dossier."""
        racine = self.racine()
        if not racine:
            return None
        morceaux = [m for m in str(rel or "").replace("\\", "/").split("/") if m not in ("", ".")]
        cible = os.path.realpath(os.path.join(racine, *morceaux))
        try:
            if os.path.commonpath([racine, cible]) != racine:
                return None
        except ValueError:                       # autre lecteur (Windows)
            return None
        return cible

    def definir_dossier(self, chemin: str) -> dict:
        chemin = str(chemin or "").strip().strip('"')
        if not chemin or not os.path.isdir(chemin):
            return {"ok": False, "erreur": "Ce dossier n'existe pas."}
        projets = getattr(core, "_projets", None)
        if projets is not None:                      # le dossier entre aussi dans la liste des projets
            r = projets.ajouter(chemin)
            return {"ok": True, "dossier": r["dossier"]} if r["ok"] else {"ok": False, "erreur": r["message"]}
        codeur.definir_dossier_projet(os.path.abspath(chemin))
        codeur.reinitialiser_discussion()
        return {"ok": True, "dossier": os.path.abspath(chemin)}

    def arbre(self, sous: str) -> list:
        base = self.resoudre(sous)
        if not base or not os.path.isdir(base):
            return []
        racine = self.racine()
        try:
            entrees = sorted(os.scandir(base), key=lambda e: (not e.is_dir(), e.name.lower()))
        except OSError:
            return []
        res = []
        for e in entrees:
            try:
                est_dossier = e.is_dir()
            except OSError:
                continue
            if e.name.startswith("."):
                continue
            if est_dossier:
                if e.name in codeur.DOSSIERS_IGNORES:
                    continue
            elif not codeur.est_fichier_lisible(e.name) or codeur.est_fichier_sensible(e.path):
                continue
            rel = os.path.relpath(e.path, racine).replace("\\", "/")
            res.append({"nom": e.name, "dir": est_dossier, "rel": rel})
            if len(res) >= 1500:
                break
        return res

    def lire(self, rel: str) -> dict:
        chemin = self.resoudre(rel)
        if not chemin or not os.path.isfile(chemin):
            return {"ok": False, "erreur": "Fichier introuvable."}
        nom = os.path.basename(chemin)
        if codeur.est_fichier_sensible(chemin):
            return {"ok": False, "erreur": "Fichier potentiellement confidentiel : non affiché."}
        if codeur.est_image(chemin):
            return {"ok": False, "erreur": "Image : ouvre-la dans le Chat IA pour que HAPPY la regarde."}
        if not codeur.est_fichier_lisible(nom):
            return {"ok": False, "erreur": "Ce type de fichier n'est pas lisible comme du texte."}
        try:
            taille = os.path.getsize(chemin)
        except OSError as e:
            return {"ok": False, "erreur": str(e)}
        return {"ok": True, "nom": nom, "rel": rel, "langage": codeur.detecter_langage(chemin),
                "contenu": codeur.lire_fichier(chemin), "taille": taille,
                "tronque": taille > codeur.TAILLE_MAX_FICHIER}

    def chercher(self, motif: str) -> list:
        racine = self.racine()
        motif = str(motif or "").strip()
        if not racine or not motif:
            return []
        res = []
        for chemin, ligne, texte in codeur.chercher_texte(racine, motif, 300):
            res.append({"rel": os.path.relpath(chemin, racine).replace("\\", "/"),
                        "ligne": ligne, "texte": texte.strip()})
        return res

    def enregistrer(self, rel: str, contenu: str) -> dict:
        chemin = self.resoudre(rel)
        if not chemin:
            return {"ok": False, "message": "Fichier hors du projet : enregistrement refusé."}
        ok, message = codeur.enregistrer_fichier(chemin, str(contenu or ""))
        return {"ok": bool(ok), "message": message}

    def contexte_chars(self, rels, question: str = "") -> int:
        chemins = [c for c in (self.resoudre(r) for r in (rels or [])[:60]) if c]
        return len(codeur.construire_contexte(chemins, self.racine())) + len(question or "")

    def question_projet(self, question: str, rels) -> dict:
        question = str(question or "").strip()
        if not question:
            return {"ok": False, "erreur": "Écris une question."}
        racine = self.racine()
        chemins = [c for c in (self.resoudre(r) for r in (rels or [])[:60]) if c]
        return self.lancer("projets", lambda om, ar: codeur.discuter(
            question, codeur.construire_contexte(chemins, racine), on_morceau=om, arret=ar))

    # -- Chat IA ----------------------------------------------------
    def _dossier_pj(self) -> str:
        d = os.path.join(core.DOSSIER_DONNEES, "pj_tmp")
        os.makedirs(d, exist_ok=True)
        return d

    def _purger_pj(self):
        with self._verrou:
            pieces, self.pieces = self.pieces, []
        for p in pieces:
            try:
                os.remove(p["chemin"])
            except OSError:
                pass

    def piece_ajouter(self, nom: str, b64: str) -> dict:
        nom = os.path.basename(str(nom or "").replace("\\", "/"))[:120] or "fichier"
        if codeur.est_fichier_sensible(nom):
            return {"ok": False, "erreur": f"« {nom} » peut contenir des secrets : il n'a pas été joint."}
        if len(self.pieces) >= self.MAX_PIECES:
            return {"ok": False, "erreur": f"{self.MAX_PIECES} fichiers au maximum par message."}
        try:
            donnees = base64.b64decode(str(b64 or ""), validate=False)
        except Exception:
            return {"ok": False, "erreur": "Fichier illisible."}
        if len(donnees) > self.MAX_OCTETS_PIECE:
            return {"ok": False, "erreur": "Fichier trop gros (25 Mo maximum)."}
        with self._verrou:
            self._n_piece += 1
            ident = self._n_piece
        sur = re.sub(r"[^\w.\- ]", "_", nom)
        chemin = os.path.join(self._dossier_pj(), f"{ident}_{sur}")
        with open(chemin, "wb") as f:
            f.write(donnees)
        if codeur.est_image(nom):
            piece = {"nom": nom, "chemin": chemin, "contenu": "", "langage": "", "type": "image"}
        else:
            doc = codeur.document_depuis_fichier(chemin, nom)       # lu tout de suite : PDF scanné signalé
            piece = {"nom": nom, "chemin": chemin, "contenu": doc.get("texte", ""), "document": doc,
                     "langage": codeur.detecter_langage(nom), "type": "texte",
                     "avertissement": doc.get("avertissement", ""), "pages": doc.get("pages", 0)}
        piece["id"] = ident
        with self._verrou:
            self.pieces.append(piece)
        return {"ok": True, "pieces": self.pieces_publiques(), "base": self.base_jauge()}

    def piece_retirer(self, ident) -> dict:
        with self._verrou:
            gardees = [p for p in self.pieces if p["id"] != ident]
            retirees = [p for p in self.pieces if p["id"] == ident]
            self.pieces = gardees
        for p in retirees:
            try:
                os.remove(p["chemin"])
            except OSError:
                pass
        return {"ok": True, "pieces": self.pieces_publiques(), "base": self.base_jauge()}

    def pieces_publiques(self) -> list:
        return [{"id": p["id"], "nom": p["nom"], "type": p["type"], "avertissement": p.get("avertissement", ""),
                 "pages": p.get("pages", 0)} for p in self.pieces]

    def base_jauge(self) -> int:
        """Caractères déjà « dans le contexte » hors texte en cours de frappe."""
        total = len(codeur.SYSTEME_CHAT) + codeur.taille_historique_chat()
        docs = sum(len(d.get("texte") or "") for d in codeur.documents_chat)
        docs += sum(len(p.get("contenu") or "") for p in self.pieces)
        total += min(docs, codeur.budget_documents())            # au-delà, seuls des extraits partent
        total += sum(5000 for p in self.pieces if p["type"] == "image")
        return total

    def chat_etat(self) -> dict:
        return {"fil": list(codeur.fil_chat), "id": codeur.discussion_id,
                "pieces": self.pieces_publiques(), "base": self.base_jauge(),
                "documents": codeur.documents_publics(),
                "budget": codeur.budget_contexte(), "nom": core.NOM_ASSISTANT}

    def chat_envoyer(self, message: str) -> dict:
        message = str(message or "").strip()
        with self._verrou:
            pieces = list(self.pieces)
        if not message and not pieces:
            return {"ok": False, "erreur": "Écris un message ou joins un fichier."}
        if self.taches["chat"].en_cours:
            return {"ok": False, "erreur": "Une réponse est déjà en cours."}

        def travail(om, ar):
            try:
                pf = getattr(core, "_portfolio", None)
                if pf is not None and not pieces:
                    r = pf.reponse_en_attente(message)
                    if r is not None:
                        return r["message"]
                    if pf.est_demande(message):
                        return pf.lancer(None, message)["message"]   # le site complet, comme dans l'Atelier
                return codeur.discuter_chat(message, pieces, on_morceau=om, arret=ar)
            finally:                                # les fichiers temporaires ne servent qu'une fois
                for p in pieces:
                    try:
                        os.remove(p["chemin"])
                    except OSError:
                        pass

        res = self.lancer("chat", travail)
        if res.get("ok"):
            with self._verrou:
                self.pieces = [p for p in self.pieces if p not in pieces]
        return res

    def document_retirer(self, ident) -> dict:
        if self.taches["chat"].en_cours:
            return {"ok": False, "erreur": "Attends la fin de la réponse."}
        codeur.retirer_document(ident)
        return {"ok": True, **self.chat_etat()}

    def diagramme_enregistrer(self, svg: str, nom: str) -> dict:
        """Enregistre un diagramme dessiné dans le chat (SVG : s'ouvre dans le navigateur, s'insère dans Word)."""
        svg = str(svg or "")
        if not svg.lstrip().startswith("<svg") or len(svg) > 5_000_000 or re.search(r"<script|javascript:|\son\w+\s*=", svg, re.I):
            return {"ok": False, "erreur": "Diagramme invalide."}
        base = re.sub(r"[^\w\- ']", "", str(nom or "")).replace("'", " ")[:50].strip() or "Diagramme"
        dossier = os.path.join(__import__("happy_chemins").dossier_documents(), "Diagrammes")
        os.makedirs(dossier, exist_ok=True)
        chemin = os.path.join(dossier, f"{base} {time.strftime('%Y-%m-%d %H-%M-%S')}.svg")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n' + svg)
        if os.name == "nt":
            try:
                subprocess.Popen(["explorer", "/select,", chemin])
            except Exception:
                pass
        return {"ok": True, "chemin": chemin}

    def chat_nouvelle(self) -> dict:
        if self.taches["chat"].en_cours:
            return {"ok": False, "erreur": "Attends la fin de la réponse."}
        self._purger_pj()
        codeur.reinitialiser_chat()
        return {"ok": True, **self.chat_etat()}

    def discussions(self) -> list:
        return codeur.lister_discussions()

    def discussion_ouvrir(self, ident: str) -> dict:
        if self.taches["chat"].en_cours:
            return {"ok": False, "erreur": "Attends la fin de la réponse."}
        try:
            codeur.ouvrir_discussion(str(ident))
        except Exception as e:
            return {"ok": False, "erreur": f"Discussion illisible : {e}"}
        self._purger_pj()
        return {"ok": True, **self.chat_etat()}

    def discussion_renommer(self, ident: str, titre: str) -> dict:
        try:
            codeur.renommer_discussion(str(ident), str(titre))
        except Exception as e:
            return {"ok": False, "erreur": str(e)}
        return {"ok": True}

    def discussion_supprimer(self, ident: str) -> dict:
        try:
            codeur.supprimer_discussion(str(ident))
        except Exception as e:
            return {"ok": False, "erreur": str(e)}
        return {"ok": True, **self.chat_etat()}

    def discussion_export(self, ident: str) -> dict:
        try:
            d = codeur._lire_discussion(str(ident))
            nom = re.sub(r"[^\w\- ]", "", d.get("titre") or "discussion")[:50].strip() or "discussion"
            return {"ok": True, "nom": nom + ".md", "markdown": codeur.discussion_en_markdown(str(ident))}
        except Exception as e:
            return {"ok": False, "erreur": str(e)}


CODE = Code(CTRL)
SYS = systeme.Systeme(CTRL) if systeme is not None else None
TEL = mobile.Telephone(CTRL) if mobile is not None else None


# ------------------------------------------------------------
# Ce que les pages du PC ont le droit de charger (Content-Security-Policy)
# ------------------------------------------------------------
# Un texte venu d'un mail ou d'une page web qui réussirait à poser du code dans la page ne s'exécuterait pas, et rien ne
# pourrait partir vers un site : les pages ne parlent qu'à HAPPY.
#   * scripts : les fichiers de HAPPY, et les scripts écrits dans la page reconnus à leur empreinte. 'unsafe-eval' reste
#     nécessaire : pywebview passe par eval() pour parler à la page, et le suivi des mains (MediaPipe) est en WebAssembly ;
#   * images : celles de HAPPY, et les jaquettes de jeux que Sony héberge (happy_ps5._image n'accepte que ces adresses) ;
#   * cadres : les mini-applis et les diagrammes, servis avec leurs propres règles, plus strictes.
_CSP = ("default-src 'self'; script-src 'self' 'unsafe-eval' blob:{empreintes}; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https://*.playstation.com https://*.playstation.net; media-src 'self' data: blob:; "
        "font-src 'self' data:; connect-src 'self' data: blob:; worker-src 'self' blob:; frame-src 'self'; object-src 'none'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
# Le cadre des diagrammes : aucune origine (il ne voit ni la page ni le jeton) et aucun réseau.
CSP_DIAGRAMME = ("sandbox allow-scripts; default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src data:; "
                 "base-uri 'none'; form-action 'none'; frame-ancestors 'self'")
_RE_SCRIPT_ECRIT = re.compile(rb"<script>(.*?)</script>", re.S)


def csp_page(html: bytes) -> str:
    """Les règles d'une page, avec l'empreinte de ses scripts écrits dedans, calculée sur ce qui est vraiment envoyé."""
    empreintes = "".join(" 'sha256-" + base64.b64encode(hashlib.sha256(s.replace(b"\r\n", b"\n")).digest()).decode() + "'"
                         for s in _RE_SCRIPT_ECRIT.findall(html))
    return _CSP.replace("{empreintes}", empreintes)


def csp_dev(html: bytes) -> str:
    """HAPPY-DEV est aussi affiché dans la fenêtre de HAPPY : la seule page du PC que HAPPY, et lui seul, peut encadrer."""
    return csp_page(html).removesuffix("'none'") + "'self'"


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "Happy"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):               # silence : pas de console
        pass

    # -- sécurité ---------------------------------------------------
    def _autorise(self, parametres) -> bool:
        hote = (self.headers.get("Host") or "").split(":")[0].lower()
        if hote not in ("127.0.0.1", "localhost"):
            return False
        jeton = self.headers.get("X-Jarvis-Token") or (parametres.get("t") or [""])[0]
        return secrets.compare_digest(jeton or "", self.server.jeton)

    def _repondre(self, *a, **k):
        try:
            self._ecrire_reponse(*a, **k)
        except ConnectionError:                        # page fermée ou rechargée avant la fin : rien d'anormal
            self.close_connection = True

    def _ecrire_reponse(self, code, contenu, type_="application/json; charset=utf-8", extra=None):
        self._repondu = True
        octets = contenu if isinstance(contenu, bytes) else contenu.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(octets)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.close_connection:                # corps refusé sans être lu : la page doit ouvrir une nouvelle connexion
            self.send_header("Connection", "close")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(octets)

    def _json(self, donnees, code=200):
        demande, self._demande = getattr(self, "_demande", None), None
        journal = getattr(core, "_journal", None)
        if demande and journal is not None:
            journal.noter_api(*demande, donnees)
        self._repondre(code, json.dumps(donnees, ensure_ascii=False))

    def _vider_corps(self, maxi: int):
        """Lit et oublie le corps d'une requête refusée (au plus `maxi` octets), pour que la page reçoive la réponse au
        lieu d'une coupure. Rien n'est gardé, et un envoi qui n'arrive pas ne bloque pas plus de 2 secondes."""
        try:
            reste = int(self.headers.get("Content-Length") or 0)
            if not 0 < reste <= maxi:
                return
            self.connection.settimeout(2)
            while reste > 0:
                bloc = self.rfile.read(min(reste, 65536))
                if not bloc:
                    return
                reste -= len(bloc)
        except (ValueError, OSError):
            pass

    # -- GET --------------------------------------------------------
    def do_GET(self):
        self._repondu = False
        try:
            self._lire_page()
        except ConnectionError:
            self.close_connection = True
        except Exception as e:                         # la page reçoit toujours une réponse
            if not isinstance(e, happy_disque.Illisible):
                core.logger.exception("Lecture impossible : %s", urlparse(self.path).path)
            if self._repondu:                          # une réponse était déjà en route : la couper ici, sans la mélanger à une autre
                self.close_connection = True
            elif isinstance(e, happy_disque.Illisible):
                self._json({"ok": False, "erreur": str(e), "message": str(e)}, 409)
            else:
                self._json({"erreur": "erreur interne"}, 500)

    def _lire_page(self):
        url = urlparse(self.path)
        params = parse_qs(url.query)
        if url.path == "/events":
            if not self._autorise(params):
                return self._json({"erreur": "interdit"}, 403)
            return self._flux_evenements()
        if url.path.startswith("/api/"):
            if not self._autorise(params):
                return self._json({"erreur": "interdit"}, 403)
            return self._api_get(url.path, params)
        return self._fichier_statique(url.path)

    def _fichier_statique(self, chemin):
        hote = (self.headers.get("Host") or "").split(":")[0].lower()
        if hote not in ("127.0.0.1", "localhost"):
            return self._json({"erreur": "interdit"}, 403)
        if chemin.startswith("/appli/"):                 # 6.0 : mini-appli, servie avec une CSP « sandbox » stricte
            ap = getattr(core, "_applis", None)
            try:
                octets, entetes = ap.page(chemin.rsplit("/", 1)[-1])
            except Exception:
                return self._json({"erreur": "introuvable"}, 404)
            return self._repondre(200, octets, "text/html; charset=utf-8", entetes)
        if chemin in ("", "/"):
            chemin = "/index.html"
        relatif = os.path.normpath(chemin.lstrip("/"))
        complet = os.path.abspath(os.path.join(DOSSIER_WEB, relatif))
        if not complet.startswith(os.path.abspath(DOSSIER_WEB) + os.sep) or not os.path.isfile(complet):
            return self._json({"erreur": "introuvable"}, 404)
        type_ = mimetypes.guess_type(complet)[0] or "application/octet-stream"
        if complet.endswith((".js", ".mjs")):
            type_ = "text/javascript; charset=utf-8"
        elif complet.endswith(".css"):  # le registre Windows peut mal déclarer .css ; nosniff le rejetterait
            type_ = "text/css; charset=utf-8"
        elif complet.lower().endswith(".glb"):
            type_ = "model/gltf-binary"
        elif complet.lower().endswith(".wasm"):
            type_ = "application/wasm"
        elif type_.startswith("text/"):
            type_ += "; charset=utf-8"
        with open(complet, "rb") as f:
            donnees = f.read()
        extra = None
        if relatif == "diagramme.html":
            extra = {"Content-Security-Policy": CSP_DIAGRAMME}
        elif relatif in ("index.html", "hud.html", "bulle.html", "hologramme.html", "dev.html"):  # le jeton est injecté dans la page (jamais dans l'URL)
            donnees = donnees.replace(b"__JETON__", self.server.jeton.encode())
            modes = getattr(core, "_modes", None)
            if relatif == "index.html" and str(core.CONFIG.get("theme_mode")) == "clair" \
                    and (modes is None or modes.actuel() != "nuit"):           # l'écran de démarrage est clair dès la première image
                donnees = donnees.replace(b'<html lang="fr">', b'<html lang="fr" data-mode="clair">', 1)
            if getattr(core, "_langue", None) is not None:
                donnees = core._langue.page(donnees)
            extra = {"Content-Security-Policy": (csp_dev if relatif == "dev.html" else csp_page)(donnees)}
        self._repondre(200, donnees, type_, extra)

    def _flux_evenements(self):
        q = CTRL.s_abonner()
        self._repondu = True
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(b": ok\n\n")
            self.wfile.flush()
            while not CTRL._fermeture.is_set():
                try:
                    paquet = q.get(timeout=15)
                    self.wfile.write(f"data: {paquet}\n\n".encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")           # garde la connexion vivante
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            CTRL.se_desabonner(q)
        self.close_connection = True

    def _api_get(self, chemin, params):
        if chemin == "/api/outils":
            return self._json(CTRL.catalogue_outils_permissions())
        if chemin == "/api/orchestrateur":
            orch = getattr(core, "_orchestrateur", None)
            return self._json(orch.instantane() if orch else {"taches": [], "actives": 0, "total": 0})
        if chemin == "/api/etat":
            return self._json(CTRL.photo())
        if chemin == "/api/souvenirs":
            return self._json(CTRL.souvenirs())
        if chemin == "/api/souvenirs/proposees":
            return self._json(CTRL.propositions_souvenirs())
        if chemin == "/api/souvenirs/constellation":
            import happy_constellation
            return self._json(happy_constellation.calculer(core))
        if chemin == "/api/souvenirs/statistiques-contexte":
            return self._json(CTRL.statistiques_contexte_memoire())
        if chemin == "/api/taches":
            return self._json(CTRL.taches())
        if chemin == "/api/meteo":
            return self._json(CTRL.meteo())
        if chemin == "/api/modes":
            m = getattr(core, "_modes", None)
            return self._json(m.etat() if m else {"actuel": "perso", "modes": []})
        if chemin == "/api/langue":
            return self._json(core._langue.etat() if getattr(core, "_langue", None) else {"langue": "fr", "choix": "fr", "disponibles": []})
        if chemin == "/api/modeles":
            return self._json(CTRL.modeles())
        if chemin == "/api/sante_ia":
            return self._json(CTRL.sante_ia())
        if chemin == "/api/compteur_ia":
            return self._json(CTRL.compteur_ia(params))
        if chemin == "/api/lenteurs":
            import happy_lenteurs
            return self._json(happy_lenteurs.etat())
        if chemin == "/api/systeme":
            return self._json(SYS.etat() if SYS else {"windows": False})
        if chemin == "/api/agenda":
            return self._json(CTRL.agenda_donnees())
        if chemin == "/api/diagnostic":
            return self._json(CTRL.diagnostic())
        if chemin == "/api/maj":
            return self._json(CTRL.maj_etat())
        if chemin == "/api/audio":
            return self._json(CTRL.audio_etat())
        if chemin == "/api/media":
            return self._json(CTRL.media_en_cours())
        if chemin == "/api/recherche":
            return self._json(CTRL.recherche_etat())
        if chemin == "/api/telephone":
            return self._json(TEL.etat_reglages((params.get("ts") or ["1"])[0] != "0") if TEL else {"dispo": False})
        if chemin == "/api/routines":
            return self._json(CTRL.routines())
        if chemin == "/api/spotify":
            return self._json(CTRL.spotify())
        if chemin == "/api/auto":
            return self._json(CTRL.auto_action() if AUTO else {"ok": False, "dispo": False})
        if chemin == "/api/profils":
            return self._json(CTRL.profils_action())
        if chemin == "/api/mail":
            return self._json(CTRL.mail())
        if chemin == "/api/sauvegarde":
            return self._json(CTRL.sauvegarde())
        if chemin == "/api/equipe":
            eq = getattr(core, "_equipe", None)
            return self._json({"dispo": True, **eq.etat()} if eq else {"dispo": False})
        if chemin == "/api/taches_fond":
            tf = getattr(core, "_taches_fond", None)
            return self._json({"dispo": bool(tf), "taches": tf.toutes() if tf else []})
        if chemin == "/api/tache_fond":
            tf = getattr(core, "_taches_fond", None)
            return self._json(tf.detail((params.get("id") or [""])[0]) if tf else {})
        if chemin == "/api/missions":
            mi = getattr(core, "_missions", None)
            return self._json({"dispo": bool(mi), "missions": mi.toutes() if mi else []})
        if chemin == "/api/mission":
            mi = getattr(core, "_missions", None)
            return self._json(mi.detail((params.get("id") or [""])[0]) if mi else {})
        if chemin == "/api/domotique":
            ap = getattr(getattr(core, "_domotique", None), "happy_appareils", None)
            return self._json(ap.vue() if ap else {"dispo": False})
        if chemin == "/api/maison":
            dm = getattr(core, "_domotique", None)
            return self._json({"dispo": bool(dm), **(dm.etat_reglages() if dm else {})})
        if chemin == "/api/cerveau":
            return self._json(CTRL.cerveau())
        if chemin in _MODULES_CONNEXION:
            return self._json(_etat_connexion(chemin))
        if chemin.startswith("/api/holo/"):                      # hologramme : tuiles, lieux, caméras, modèles 3D
            holo = getattr(core, "_hologramme", None)
            return holo.http_get(self, chemin, params) if holo else self._json({"erreur": "introuvable"}, 404)
        if chemin.startswith("/api/images/"):                    # images générées (happy_images)
            gen = getattr(core, "_images", None)
            fichier = gen.chemin_image(chemin[len("/api/images/"):]) if gen else ""
            if not fichier:
                return self._json({"erreur": "introuvable"}, 404)
            with open(fichier, "rb") as f:
                donnees = f.read()
            return self._repondre(200, donnees, mimetypes.guess_type(fichier)[0] or "image/jpeg")
        if chemin == "/api/hud":                                  # données du HUD holographique
            hud = getattr(core, "_hud", None)
            return self._json(hud.donnees() if hud else {})
        if chemin == "/api/fichiers":
            fi = getattr(core, "_fichiers", None)
            return self._json({"dispo": bool(fi), **(fi.etat() if fi else {})})
        if chemin.startswith(("/api/code/", "/api/projet/", "/api/chat/")):
            if not CODE.dispo():
                return self._json({"erreur": "module de codage absent"}, 503)
            p1 = lambda k: (params.get(k) or [""])[0]
            if chemin == "/api/code/meta":
                return self._json(CODE.meta())
            if chemin == "/api/projet/arbre":
                return self._json(CODE.arbre(p1("sous")))
            if chemin == "/api/projet/fichier":
                return self._json(CODE.lire(p1("rel")))
            if chemin == "/api/chat/etat":
                return self._json(CODE.chat_etat())
            if chemin == "/api/chat/discussions":
                return self._json(CODE.discussions())
            if chemin == "/api/chat/export":
                return self._json(CODE.discussion_export(p1("id")))
        return self._json({"erreur": "inconnu"}, 404)

    # -- POST -------------------------------------------------------
    def do_POST(self):
        url = urlparse(self.path)
        params = parse_qs(url.query)
        # Tant que le corps n'est pas lu, une réponse ferme la connexion : ses octets seraient pris pour la requête
        # suivante (« 501 », page blanche ou sans style après Ctrl+R).
        fermer, self.close_connection = self.close_connection, True
        if not self._autorise(params):
            self._vider_corps(200_000)
            return self._json({"erreur": "interdit"}, 403)
        try:
            taille = int(self.headers.get("Content-Length") or 0)
            if taille > ({"/api/chat/piece": 36_000_000, "/api/audio/musique": 36_000_000, "/api/dev": 36_000_000, "/api/chat/diagramme": 6_000_000, "/api/hologramme": 1_800_000}.get(url.path, 200_000)):
                self._vider_corps(80_000_000)
                return self._json({"erreur": "trop gros"}, 413)
            brut = self.rfile.read(taille) if taille else b""
            self.close_connection = fermer
            corps = json.loads(brut or b"{}")
            if not isinstance(corps, dict):
                raise ValueError("corps invalide")
        except Exception:
            return self._json({"erreur": "requête invalide"}, 400)
        self._demande = (url.path, corps)            # lue par _json : le journal des actions note l'issue
        try:
            self._api_post(url.path, corps)
        except happy_disque.Illisible as e:          # rien n'a été écrit : la page affiche pourquoi
            self._json({"ok": False, "erreur": str(e), "message": str(e)}, 409)
        except Exception:
            core.logger.exception("Erreur API %s", url.path)
            self._json({"erreur": "erreur interne"}, 500)
        finally:
            self._demande = None

    def _api_post(self, chemin, c):
        if chemin not in ("/api/annonce", "/api/lenteurs"):              # le reste vient d'un clic ou d'une touche
            CTRL._geste = time.monotonic()
        if chemin == "/api/lenteurs":
            import happy_lenteurs
            if c.get("action") == "arreter":
                happy_lenteurs.arreter_profil()
                return self._json({"ok": True, **happy_lenteurs.etat()})
            return self._json({**happy_lenteurs.demarrer_profil(c.get("secondes", 60)), **happy_lenteurs.etat()})
        if chemin == "/api/permissions/outils":
            return self._json(CTRL.modifier_permission_outil(c))
        if chemin == "/api/modes":
            m = getattr(core, "_modes", None)
            if m is None:
                return self._json({"ok": False, "message": "Modes indisponibles."})
            try:
                minutes = max(0.0, min(720.0, float(c.get("minutes") or 0)))
            except (TypeError, ValueError):
                minutes = 0.0
            return self._json(m.action(c, minutes))
        if chemin == "/api/audio/musique":                # la musique de la présentation, choisie dans Réglages › Audio
            r = happy_musique.garder(str(c.get("nom", "")), base64.b64decode(str(c.get("donnees", "")).split(",")[-1]))
            return self._json({**CTRL.audio_etat(), **r})
        if chemin == "/api/envoyer":
            return self._json({"ok": CTRL.envoyer_texte(str(c.get("texte", "")))})
        if chemin == "/api/ecouter":
            return self._json({"ok": CTRL.ecouter()})
        if chemin in ("/api/stop", "/api/annuler"):      # « annuler » : ancien nom, encore envoyé par le bouton « Couper la voix » et Échap
            return self._json(CTRL.stop())
        if chemin == "/api/micro":
            actif = c.get("actif")
            return self._json({"actif": CTRL.definir_micro_coupe(None if actif is None else bool(actif))})
        if chemin == "/api/muet":
            actif = c.get("actif")
            return self._json({"actif": CTRL.definir_voix_coupee(None if actif is None else bool(actif))})
        if chemin == "/api/veille":
            actif = c.get("actif")
            return self._json({"actif": CTRL.veille_active if actif is not None and bool(actif) == CTRL.veille_active else CTRL.basculer_veille()})
        if chemin == "/api/vocal":
            return self._json({"actif": CTRL.definir_mode_vocal(bool(c.get("actif")))})
        if chemin == "/api/alertes":
            return self._json({"actif": CTRL.basculer_alertes()})
        if chemin == "/api/puce":
            CTRL.regler_puce(str(c.get("cle", "")), bool(c.get("valeur")))
            return self._json({"ok": True})
        if chemin == "/api/theme":
            if isinstance(c.get("perso"), dict):
                return self._json(CTRL.ajouter_theme_perso(c["perso"]))
            if c.get("supprimer"):
                return self._json(CTRL.supprimer_theme_perso(str(c.get("supprimer"))))
            CTRL.definir_theme_couleur(str(c.get("nom", "")), str(c.get("mode", "")), c.get("contraste"))
            return self._json({"ok": True})
        if chemin == "/api/economie":
            return self._json({"ok": True, "actif": CTRL.definir_economie(c.get("actif") is True)})
        if chemin == "/api/langue":
            if getattr(core, "_langue", None) is None:
                return self._json({"ok": False, "message": "Langues indisponibles."})
            return self._json(core._langue.choisir(str(c.get("langue", ""))))       # la page est prévenue par l'événement « langue »
        if chemin == "/api/annonce":
            CTRL.annoncer()
            return self._json({"ok": True})
        if chemin == "/api/souvenir":
            return self._json({"resultat": CTRL.ajouter_souvenir(str(c.get("texte", "")))})
        if chemin in ("/api/souvenir/proposition/confirmer", "/api/souvenir/proposition/refuser"):
            action = "confirmer" if chemin.endswith("confirmer") else "refuser"
            return self._json(CTRL.traiter_proposition_souvenir(c.get("id"), action))
        if chemin == "/api/souvenir/epingler":
            return self._json(CTRL.epingler_souvenir(c.get("id"), bool(c.get("epingle"))))
        if chemin == "/api/souvenir/modifier":
            return self._json(CTRL.modifier_souvenir(c.get("id"), str(c.get("texte", "")), str(c.get("categorie", ""))))
        if chemin == "/api/agenda":
            return self._json(CTRL.agenda_action(c))
        if chemin == "/api/diagnostic":
            return self._json(CTRL.diagnostic_action(
                str(c.get("action", "")), str(c.get("details_demarrage", ""))[:4000]))
        if chemin == "/api/maj":
            action = str(c.get("action", ""))
            if action == "verifier":
                return self._json({"ok": CTRL.maj_verifier(), **CTRL.maj_etat()})
            if action == "installer":
                return self._json(CTRL.maj_installer())
            return self._json({"ok": False})
        if chemin == "/api/audio":
            return self._json(CTRL.audio_regler(c))
        if chemin == "/api/bienvenue":
            return self._json(CTRL.bienvenue_action(c))
        if chemin == "/api/voix/test":
            return self._json({"ok": CTRL.voix_test()})
        if chemin == "/api/equipe":
            eq = getattr(core, "_equipe", None)
            return self._json(eq.regler(str(c.get("action", "")), c.get("valeur")) if eq else {"ok": False, "message": "Module absent."})
        if chemin.startswith("/api/tache_fond/"):
            tf = getattr(core, "_taches_fond", None)
            if not tf:
                return self._json({"ok": False, "message": "Module des tâches de fond absent."})
            action = chemin.rsplit("/", 1)[1]
            if action == "lancer":
                message = tf.confier_tache_fond(str(c.get("objectif", ""))[:600])
                ok = message.startswith("C'est parti")
            elif action == "repondre":
                message = tf.repondre(c.get("id"), bool(c.get("oui")))
                ok = message.startswith("D'accord")
            elif action == "annuler":
                message = tf.annuler_tache_fond(c.get("id") or 0)
                ok = message.startswith("J'arrête")
            elif action == "relancer":
                message = tf.relancer(c.get("id"))
                ok = message.startswith("C'est parti")
            elif action == "supprimer":
                n = tf.supprimer(None if c.get("tout") else c.get("id"))
                ok, message = n > 0, (f"{n} tâche(s) supprimée(s)." if n else "Rien à supprimer (une tâche en cours ne se supprime pas).")
            else:
                return self._json({"ok": False, "message": "Action inconnue."})
            self._diffuser_stats()
            return self._json({"ok": ok, "message": message})
        if chemin == "/api/mission/annuler":
            mi = getattr(core, "_missions", None)
            ok = bool(mi and mi.annuler_depuis_interface(c.get("id")))
            if ok:
                self._diffuser_stats()
            return self._json({"ok": ok, "message": "Mission arrêtée." if ok else "Cette mission n'est plus en cours."})
        if chemin == "/api/mission/reprendre":
            mi = getattr(core, "_missions", None)
            if not mi:
                return self._json({"ok": False, "message": "Module des missions absent."})
            message = mi.reprendre_mission(c.get("id"))
            ok = message.startswith("Mission n°")
            if ok:
                self._diffuser_stats()
            return self._json({"ok": ok, "message": message})
        if chemin == "/api/mission/supprimer":
            mi = getattr(core, "_missions", None)
            if not mi:
                return self._json({"ok": False, "message": "Module des missions absent."})
            n = mi.supprimer_depuis_interface(None if c.get("tout") else c.get("id"))
            if n:
                self._diffuser_stats()
            return self._json({"ok": n > 0, "message": f"{n} mission(s) supprimée(s)." if n else "Rien à supprimer (une mission en cours ne se supprime pas)."})
        if chemin == "/api/mission/lancer":
            mi = getattr(core, "_missions", None)
            if not mi:
                return self._json({"ok": False, "message": "Module des missions absent."})
            message = mi.lancer_mission(str(c.get("objectif", ""))[:600], equipe=bool(c.get("equipe", False)))
            self._diffuser_stats()
            return self._json({"ok": message.startswith("Mission n°"), "message": message})
        if chemin == "/api/cerveau":
            return self._json(CTRL.cerveau(c))
        if chemin in _MODULES_CONNEXION:
            return self._json(_regler_connexion(chemin, c))
        if chemin == "/api/domotique":
            ap = getattr(getattr(core, "_domotique", None), "happy_appareils", None)
            return self._json(ap.http(c) if ap else {"ok": False, "dispo": False, "message": "Module absent de cette version."})
        if chemin == "/api/maison":
            dm = getattr(core, "_domotique", None)
            if not dm:
                return self._json({"ok": False, "message": "Module domotique absent."})
            if c.get("action") == "tester":
                return self._json({**dm.tester(), **dm.etat_reglages()})
            if c.get("action") == "apercu":
                return self._json({**dm.apercu(), **dm.etat_reglages()})
            if c.get("action") == "basculer":
                return self._json(dm.basculer(str(c.get("entite", ""))))
            if c.get("action") in ("auto", "annuler", "deconnecter"):
                r = {"auto": lambda: dm.happy_maison.connecter(str(c.get("url", ""))), "annuler": dm.happy_maison.annuler,
                     "deconnecter": dm.happy_maison.deconnecter}[c["action"]]()
                return self._json({**r, **dm.etat_reglages()})
            jeton = c.get("jeton")
            r = dm.definir(str(c.get("url", "")), None if jeton in (None, "") else str(jeton))
            return self._json({**r, **dm.etat_reglages()})
        if chemin == "/api/fichiers":
            fi = getattr(core, "_fichiers", None)
            if not fi:
                return self._json({"ok": False, "message": "Module d'index absent."})
            action = str(c.get("action", ""))
            if action == "activer":
                core.CONFIG["index_fichiers_actif"] = bool(c.get("valeur"))
                core.sauvegarder_config()
            elif action == "reindexer":
                threading.Thread(target=fi.indexer, kwargs={"pause": 0.002}, daemon=True).start()
                time.sleep(0.2)
            return self._json({"ok": True, **fi.etat()})
        if chemin == "/api/minuteur/annuler":
            ok = hasattr(core, "annuler_minuteur_id") and core.annuler_minuteur_id(c.get("id"))
            if ok:
                self._diffuser_stats()
            return self._json({"ok": bool(ok)})
        if chemin == "/api/souvenir/supprimer":
            return self._json({"ok": CTRL.supprimer_souvenir(c.get("id"))})
        if chemin == "/api/souvenirs/effacer":
            return self._json({"ok": CTRL.effacer_souvenirs()})
        if chemin == "/api/cle":
            return self._json({"ok": CTRL.definir_cle(str(c.get("cle", "")).strip())})
        if chemin == "/api/modele_ia":      # (« /api/modele » est pris par happy_modele : l'ancien choix ne passait jamais ici)
            if "maj_auto" in c:
                core.regler_maj_auto(bool(c.get("maj_auto")))
            if "ia_principale" in c:
                return self._json(core.definir_ia_principale(str(c.get("ia_principale") or ""), str(c.get("cle") or "")))
            if c.get("nom"):
                CTRL.definir_modele(str(c.get("nom", "")))
            return self._json({"ok": True})
        if chemin.startswith(("/api/code/", "/api/projet/", "/api/chat/", "/api/ia/")):
            if not CODE.dispo():
                return self._json({"erreur": "module de codage absent"}, 503)
            return self._json(self._code_post(chemin, c))
        if chemin == "/api/systeme":
            return self._json(SYS.regler(str(c.get("cle", "")), bool(c.get("valeur"))) if SYS else {"ok": False})
        if chemin == "/api/telephone":
            return self._json(TEL.action(c) if TEL else {"ok": False, "dispo": False})
        if chemin == "/api/recherche":
            return self._json(CTRL.recherche_auto() if c.get("auto") is True else CTRL.recherche_definir(str(c.get("cle", ""))))
        if chemin == "/api/spotify":
            return self._json(CTRL.spotify(c))
        if chemin == "/api/auto":
            return self._json(CTRL.auto_action(c))
        if chemin == "/api/profils":
            return self._json(CTRL.profils_action(c))
        if chemin == "/api/mail":
            return self._json(CTRL.mail(c))
        if chemin == "/api/sauvegarde":
            return self._json(CTRL.sauvegarde(c))
        if chemin == "/api/routines":
            return self._json(CTRL.routine_action(str(c.get("action", "")), str(c.get("nom", ""))[:80], c.get("etapes")))
        if chemin == "/api/raccourci":
            return self._json(SYS.definir_raccourci(str(c.get("combo", ""))) if SYS else {"ok": False})
        if chemin == "/api/montrer":
            threading.Thread(target=CTRL.montrer, daemon=True).start()
            return self._json({"ok": True})
        if chemin == "/api/lien":
            url = str(c.get("url", ""))
            if url.lower().startswith(("http://", "https://")):         # jamais file:// ni autre schéma
                import webbrowser
                webbrowser.open(url)
            return self._json({"ok": True})
        if chemin == "/api/signature":                  # la fenêtre de publier_tout.py demande au téléphone de signer l'installeur
            m = sys.modules.get("happy_signature")
            return self._json(m.pour_la_fenetre(c) if m else {"etat": "non"})
        if chemin == "/api/quitter":
            CTRL.arreter()
            if CTRL.sur_fermeture:
                threading.Timer(0.3, CTRL.sur_fermeture).start()
            return self._json({"ok": True})
        return self._json({"erreur": "inconnu"}, 404)


    @staticmethod
    def _diffuser_stats():
        try:
            CTRL.publier("stats", **CTRL.stats())
        except Exception:
            core.logger.exception("Statistiques indisponibles")

    @staticmethod
    def _code_post(chemin, c):
        if chemin == "/api/ia/arreter":
            CODE.arreter(str(c.get("k", "")))
            return {"ok": True}
        if chemin == "/api/code/analyser":
            return CODE.atelier(c.get("code"), str(c.get("action", "")), c.get("langage"), c.get("consigne"))
        if chemin == "/api/code/enregistrer":
            return CODE.enregistrer(str(c.get("rel", "")), c.get("contenu"))
        if chemin == "/api/projet/dossier":
            return CODE.definir_dossier(str(c.get("chemin", "")))
        if chemin == "/api/projet/chercher":
            return {"resultats": CODE.chercher(str(c.get("motif", "")))}
        if chemin == "/api/projet/contexte":
            fichiers = c.get("fichiers") if isinstance(c.get("fichiers"), list) else []
            return {"caracteres": CODE.contexte_chars([str(f) for f in fichiers], str(c.get("question", "")))}
        if chemin == "/api/projet/question":
            fichiers = c.get("fichiers") if isinstance(c.get("fichiers"), list) else []
            return CODE.question_projet(c.get("question"), [str(f) for f in fichiers])
        if chemin == "/api/projet/reinit":
            codeur.reinitialiser_discussion()
            return {"ok": True}
        if chemin == "/api/chat/envoyer":
            return CODE.chat_envoyer(c.get("message"))
        if chemin == "/api/chat/piece":
            return CODE.piece_ajouter(c.get("nom"), c.get("donnees"))
        if chemin == "/api/chat/document/retirer":
            return CODE.document_retirer(c.get("id"))
        if chemin == "/api/chat/diagramme":
            return CODE.diagramme_enregistrer(c.get("svg"), c.get("nom"))
        if chemin == "/api/chat/piece/retirer":
            return CODE.piece_retirer(c.get("id"))
        if chemin == "/api/chat/nouvelle":
            return CODE.chat_nouvelle()
        if chemin == "/api/chat/ouvrir":
            return CODE.discussion_ouvrir(c.get("id"))
        if chemin == "/api/chat/renommer":
            return CODE.discussion_renommer(c.get("id"), c.get("titre"))
        if chemin == "/api/chat/supprimer":
            return CODE.discussion_supprimer(c.get("id"))
        return {"erreur": "inconnu"}


class ServeurJarvis(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):       # page rechargée pendant une réponse : rien d'anormal
            super().handle_error(request, client_address)


def lancer_serveur():
    """Démarre le cerveau + le serveur. Renvoie (serveur, url_de_la_page)."""
    CTRL.demarrer()
    serveur = ServeurJarvis(("127.0.0.1", 0), Gestionnaire)
    serveur.jeton = secrets.token_urlsafe(24)
    happy_film.adresse = f"http://127.0.0.1:{serveur.server_address[1]}"
    threading.Thread(target=serveur.serve_forever, daemon=True, name="jarvis-http").start()
    if SYS is not None:
        SYS.demarrer()
        if hasattr(systeme, "surveiller_fin_de_session"):
            systeme.surveiller_fin_de_session(core.marquer_session_terminee)   # extinction de Windows != plantage
        systeme.enregistrer_instance(serveur.server_address[1], serveur.jeton)
        if hasattr(systeme, "migrer_demarrage"):
            threading.Thread(target=systeme.migrer_demarrage, daemon=True, name="jarvis-migration-demarrage").start()   # 6.5
    if TEL is not None and core.CONFIG.get("telephone_actif"):
        TEL.demarrer()
    if AUTO is not None:
        AUTO.demarrer()
    if sauv is not None:
        sauv.enregistrer(core)
        t2 = threading.Timer(90.0, sauv.verifier_auto)      # une sauvegarde par semaine, sans gêner le démarrage
        t2.daemon = True
        t2.start()
    if core.CONFIG.get("maj_verifier_au_demarrage", True) and (core.CONFIG.get("url_verification_maj") or "").strip():
        t = threading.Timer(25.0, lambda: CTRL.maj_verifier(silencieux=True))
        t.daemon = True
        t.start()
    return serveur, f"http://127.0.0.1:{serveur.server_address[1]}/"
