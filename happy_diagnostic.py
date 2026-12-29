"""
H.A.P.P.Y. -- diagnostic de santé et rapport à envoyer en cas de souci.

`controles()` passe en revue tout ce qui peut empêcher HAPPY de bien marcher
(clé IA, réseau, micro, voix, modules, fichiers de données, erreurs récentes...)
et dit en français quoi faire. `creer_rapport()` fabrique un .zip prêt à envoyer :
journaux + état, SANS tes souvenirs, notes, agenda, mails ni clés (voir `nettoyer`).
Le zip reste sur ton PC dans ~/.happy/diagnostics : tu choisis à qui l'envoyer.
"""
import datetime
import glob
import json
import os
import platform
import re
import shutil
import sys
import zipfile

OK, ATTENTION, PROBLEME = "ok", "attention", "probleme"

# ------------------------------------------------------------
# Confidentialité : tout ce qui sort dans le rapport passe par ici
# ------------------------------------------------------------
_RE_SECRETS = [
    # 5.7 : identifiants dans une adresse (caméra rtsp://utilisateur:motdepasse@…), jetons Telegram et Discord
    (re.compile(r"(\b[a-z][a-z0-9+.\-]*://)[^/\s:@]+:[^/\s@]+@", re.I), r"\1<identifiants>@"),
    (re.compile(r"\b\d{6,12}:[A-Za-z0-9_\-]{30,}\b"), "<jeton-telegram>"),
    (re.compile(r"\b[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{20,}\b"), "<jeton-discord>"),
    (re.compile(r"\bIG[A-Za-z0-9_\-]{20,}"), "<jeton-instagram>"),
    (re.compile(r"\bGOCSPX-[A-Za-z0-9_\-]+"), "<secret-google>"),
    (re.compile(r"\b\d{17,20}\b"), "<identifiant>"),                      # identifiants Discord / Telegram
    (re.compile(r"gsk_[A-Za-z0-9]+"), "<clé-groq>"),
    (re.compile(r"tvly-[A-Za-z0-9_\-]+"), "<clé-tavily>"),
    (re.compile(r"\bBSA[A-Za-z0-9_\-]{10,}"), "<clé-brave>"),
    (re.compile(r"(?i)\b(bearer|token|authorization)(\s*[:=]?\s*)[A-Za-z0-9._\-]{8,}"), r"\1\2<secret>"),
    (re.compile(r"([?&](?:t|token|key|api_key|apikey)=)[^&\s\"']+", re.I), r"\1<secret>"),
    (re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+"), "<email>"),
    (re.compile(r"\b[A-Fa-f0-9]{32,}\b"), "<hash>"),
    (re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"), "<secret>"),
]
_RE_CLE_SENSIBLE = re.compile(r"cle|key|token|jeton|secret|pass|mdp|ical|smtp|imap|mail|adresse|email|contact|identifiant|login|user|"
                              r"prenom|proprietaire|autorise|camera|telephone|numero|whatsapp|ville|position|lieu|"
                              r"domicile|appareil", re.I)


def nettoyer(texte: str) -> str:
    """Retire clés, jetons, adresses mail et noms d'utilisateur Windows d'un texte."""
    t = str(texte)
    for brut in {os.path.expanduser("~"), os.path.expanduser("~").replace("\\", "/")}:
        if brut and len(brut) > 3:
            t = t.replace(brut, "~")
    t = re.sub(r"(?i)([A-Z]:[\\/]+Users[\\/]+)[^\\/\s\"']+", r"\1<utilisateur>", t)
    for motif, remplacement in _RE_SECRETS:
        t = motif.sub(remplacement, t)
    return t


def config_masquee(cfg: dict) -> dict:
    """La configuration, avec tout ce qui ressemble à un secret ou à un contact remplacé par « *** »."""
    sortie = {}
    for cle, valeur in sorted(cfg.items()):
        if _RE_CLE_SENSIBLE.search(str(cle)) and valeur not in (None, "", False, 0):
            sortie[cle] = "***"
        else:
            sortie[cle] = valeur if isinstance(valeur, (int, float, bool, type(None))) else nettoyer(valeur)
    return sortie


# ------------------------------------------------------------
# Contrôles
# ------------------------------------------------------------
def _c(id_, libelle, statut, detail="", aide=""):
    return {"id": id_, "libelle": libelle, "statut": statut, "detail": detail, "aide": aide}


def _dossier(core) -> str:
    return getattr(core, "DOSSIER_DONNEES", __import__("happy_chemins").dossier_donnees())


def _erreurs_recentes(core, heures=24):
    """(nombre d'erreurs, dernière ligne d'erreur nettoyée) dans le journal, sur les `heures` dernières heures."""
    chemin = os.path.join(_dossier(core), "happy.log")
    limite = datetime.datetime.now() - datetime.timedelta(hours=heures)
    n, derniere = 0, ""
    try:
        with open(chemin, "r", encoding="utf-8", errors="replace") as f:
            for ligne in f.readlines()[-4000:]:
                m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)[,.\d]* \[(ERROR|CRITICAL)\] (.*)", ligne)
                if not m:
                    continue
                try:
                    if datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S") < limite:
                        continue
                except ValueError:
                    continue
                n += 1
                derniere = m.group(3).strip()
    except OSError:
        pass
    return n, nettoyer(derniere)[:160]


def controles(core, ctrl=None, systeme=None, reseau=True) -> list:
    res = []
    cfg = getattr(core, "CONFIG", {})
    # --- IA ---
    try:                                                   # l'IA qui répond vraiment (« Mes IA »)
        actif = core._passerelle.etat()["actif"]
    except Exception:
        actif = ""
    if actif and actif != "Groq":
        res.append(_c("ia_cle", "Moteur IA", OK, f"En ligne · IA active : {actif}"))
    elif not getattr(core, "CLE_API", None):
        res.append(_c("ia_cle", "Moteur IA", PROBLEME, "Aucune clé API Groq.", "Mes IA : colle ta clé Groq (gratuite sur console.groq.com)."))
    elif getattr(core, "client_ia", None) is None:
        res.append(_c("ia_cle", "Moteur IA", PROBLEME, "Clé enregistrée mais le moteur IA est hors ligne.",
                      "Vérifie la clé et ta connexion ; si le problème persiste, crée une nouvelle clé."))
    else:
        res.append(_c("ia_cle", "Moteur IA", OK, f"En ligne · modèle {getattr(core, 'MODELE_IA', '?')}"))
    # --- réseau ---
    if reseau:
        try:
            import requests
            requests.head("https://api.groq.com", timeout=3)
            res.append(_c("reseau", "Connexion à Internet", OK, "api.groq.com joignable."))
        except Exception:
            res.append(_c("reseau", "Connexion à Internet", PROBLEME, "api.groq.com injoignable.",
                          "Vérifie ta connexion, ton pare-feu ou ton VPN."))
    # --- micro / reconnaissance vocale ---
    if getattr(core, "SAFE_MODE_ACTIF", False):
        res.append({**_c("safe", "Mode sans échec", ATTENTION, "Actif : l'IA et la reconnaissance vocale sont coupées après plusieurs plantages.",
                         "Clique sur « Réactiver » pour les remettre en marche. Si HAPPY plante encore, envoie le rapport."), "action": "reactiver", "bouton": "Réactiver"})
    if getattr(core, "AUTRE_VERSION", ""):
        res.append(_c("autre_version", "Deux HAPPY sur ce PC", ATTENTION, core.AUTRE_VERSION, "Ouvre toujours le même HAPPY : deux versions sur les mêmes données peuvent en perdre."))
    if not getattr(core, "VOIX_DISPONIBLE", False):
        res.append(_c("micro", "Reconnaissance vocale", PROBLEME, "Le module du micro manque.",
                      "Réinstalle HAPPY avec son installateur : tes données et tes réglages restent."))
    else:
        try:
            micros = core.lister_micros()
        except Exception:
            micros = []
        if micros:
            res.append(_c("micro", "Micro", OK, f"{len(micros)} entrée(s) audio détectée(s)."))
        else:
            res.append(_c("micro", "Micro", PROBLEME, "Aucun micro détecté.", "Branche un micro, puis choisis-le dans Réglages > Audio."))
    # --- voix ---
    if getattr(core, "_piper_utilisable", None) and core._piper_utilisable():
        st = getattr(core, "_pocket", None)
        res.append(_c("voix", "Voix de synthèse", OK, "Voix naturelle (hors-ligne) prête." if st is not None and st.actif() else "Piper (hors-ligne) prête."))
    elif getattr(core, "moteur_voix", None):
        res.append(_c("voix", "Voix de synthèse", ATTENTION, "Piper indisponible : voix Windows de base utilisée.",
                      "Réglages > Audio > Voix de HAPPY : télécharge la voix naturelle."))
    else:
        res.append(_c("voix", "Voix de synthèse", PROBLEME, "Aucune voix disponible.", "Réinstalle HAPPY avec son installateur : tes données et tes réglages restent."))
    # --- modules ---
    modules = {"_extras": "Agenda, notes, mails", "_pc": "Contrôle du PC", "_memoire": "Mémoire longue",
               "_vision": "Vision de l'écran", "_proactif": "Proactivité", "_recherche": "Recherche web",
               "_routines": "Routines"}
    manquants = [nom for attr, nom in modules.items() if getattr(core, attr, None) is None]
    if manquants:
        res.append(_c("modules", "Modules", ATTENTION, "Non chargés : " + ", ".join(manquants) + ".",
                      "Regarde le journal : le module en cause y est signalé. HAPPY marche sans."))
    else:
        res.append(_c("modules", "Modules", OK, f"{len(modules)} modules chargés."))
    # --- recherche web ---
    rech = getattr(core, "_recherche", None)
    if rech is not None:
        if rech.cle_definie():
            res.append(_c("recherche", "Recherche web", OK, "Clé configurée."))
        else:
            res.append(_c("recherche", "Recherche web", ATTENTION, "Pas de clé : « cherche… » ouvre seulement Google.",
                          "Réglages > Recherche web : colle une clé Tavily (gratuite)."))
    # --- barre des tâches / raccourci (Windows) ---
    if systeme is not None:
        try:
            e = systeme.etat()
            if e.get("windows"):
                if e.get("raccourci") and not e.get("raccourci_actif"):
                    res.append(_c("raccourci", "Raccourci global", ATTENTION, e.get("raccourci_erreur") or "Non enregistré.",
                                  "Une autre application utilise peut-être cette combinaison : change-la dans Réglages."))
                if not e.get("barre_disponible"):
                    res.append(_c("barre", "Icône de la barre des tâches", ATTENTION, "Le module de l'icône manque : la croix quitte vraiment HAPPY.",
                                  "Réinstalle HAPPY avec son installateur : tes données et tes réglages restent."))
        except Exception:
            pass
    # --- fichiers de données ---
    dossier = _dossier(core)
    abimes = []
    for nom in ("config.json", "memoire.json", "souvenirs.json", "agenda.json", "taches.json", "notes.json", "routines.json"):
        chemin = os.path.join(dossier, nom)
        if os.path.exists(chemin):
            try:
                with open(chemin, "r", encoding="utf-8") as f:
                    json.load(f)
            except Exception:
                abimes.append(nom)
    if abimes:
        res.append(_c("donnees", "Fichiers de données", PROBLEME, "Illisibles : " + ", ".join(abimes) + ".",
                      "Renomme le fichier concerné (dans ~/.happy) : HAPPY en recréera un propre."))
    else:
        res.append(_c("donnees", "Fichiers de données", OK, "Tous lisibles."))
    # --- clés et connexions (10.1) ---
    try:
        import happy_coffre
        nombre, perdues = len(happy_coffre.noms()), len(happy_coffre.illisibles())
        if perdues:
            res.append(_c("coffre", "Coffre des clés", ATTENTION, f"Clés chiffrées sur un autre PC ou un autre compte Windows : {perdues}.",
                          "HAPPY ne peut pas les lire ici : reconnecte les services concernés dans Réglages › Connexions."))
        elif nombre:
            res.append(_c("coffre", "Coffre des clés", OK, ("Chiffré pour ton compte Windows" if happy_coffre.chiffre()
                                                            else "Fichier lisible par toi seul") + f" · secrets gardés : {nombre}."))
    except Exception as e:
        res.append(_c("coffre", "Coffre des clés", ATTENTION, f"Illisible ({type(e).__name__}).",
                      "Ferme les programmes qui surveillent ~/.happy (antivirus, synchronisation), puis relance HAPPY."))
    # --- disque ---
    try:
        libre = shutil.disk_usage(dossier).free / 1e9
        res.append(_c("disque", "Espace disque", OK if libre >= 1 else (ATTENTION if libre >= 0.2 else PROBLEME),
                      f"{libre:.1f} Go libres.", "" if libre >= 1 else "Libère de la place : HAPPY écrit son journal et ses réponses vocales sur ce disque."))
    except OSError:
        pass
    # --- erreurs récentes ---
    n, derniere = _erreurs_recentes(core)
    if n == 0:
        res.append(_c("erreurs", "Erreurs des dernières 24 h", OK, "Aucune."))
    else:
        res.append(_c("erreurs", "Erreurs des dernières 24 h", ATTENTION if n < 10 else PROBLEME,
                      f"{n} erreur(s). Dernière : {derniere}" if derniere else f"{n} erreur(s).",
                      "Crée le rapport de diagnostic ci-dessous et envoie-le pour qu'on regarde."))
    # --- mises à jour ---
    if (cfg.get("url_verification_maj") or "").strip():
        res.append(_c("maj", "Mises à jour", OK, f"Version {core.VERSION_AFFICHEE} · source configurée."))
    else:
        res.append(_c("maj", "Mises à jour", ATTENTION, "Aucune source de mise à jour configurée."))
    return res


def resume(res: list) -> dict:
    return {"ok": sum(1 for c in res if c["statut"] == OK),
            "attention": sum(1 for c in res if c["statut"] == ATTENTION),
            "probleme": sum(1 for c in res if c["statut"] == PROBLEME)}


# ------------------------------------------------------------
# Rapport
# ------------------------------------------------------------
_LIBELLE = {OK: "OK       ", ATTENTION: "ATTENTION", PROBLEME: "PROBLÈME "}


def texte_rapport(core, res: list) -> str:
    cfg = getattr(core, "CONFIG", {})
    l = ["RAPPORT DE DIAGNOSTIC H.A.P.P.Y.", "=" * 40,
         f"Date        : {datetime.datetime.now():%Y-%m-%d %H:%M}",
         f"Version     : {core.VERSION_AFFICHEE} ({core.VERSION_JARVIS}), livraison {core.LIVRAISON}",
         f"Système     : {platform.platform()}",
         f"Python      : {platform.python_version()} ({'exe' if getattr(sys, 'frozen', False) else 'script'})",
         f"Modèle IA   : {getattr(core, 'MODELE_IA', '?')}", "", "CONTRÔLES", "-" * 40]
    for c in res:
        l.append(f"[{_LIBELLE[c['statut']]}] {c['libelle']} : {c['detail']}")
    l += ["", "ÉTAT DES MODULES (pour régler les seuils ; noms et secrets masqués)", "-" * 40]
    for nom, attr in (("Accueil / claquements", "_accueil"), ("Conversation en temps réel", "_temps_reel"),
                      ("Reconnaissance de la voix", "_locuteurs"), ("Hologramme", "_hologramme"), ("Gestes", "_gestes")):
        m = getattr(core, attr, None)
        if m is None or not hasattr(m, "etat"):
            continue
        try:
            e = m.etat()
            if attr == "_locuteurs":                   # combien de voix, pas lesquelles
                e = {**e, "voix": len(e.get("voix") or [])}
            l.append(f"{nom} : {json.dumps(config_masquee(e) if isinstance(e, dict) else str(e), ensure_ascii=False)[:1500]}")
        except Exception as ex:
            l.append(f"{nom} : état illisible ({type(ex).__name__})")
    l += ["", "CONFIGURATION (secrets et contacts masqués)", "-" * 40]
    l += [f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in config_masquee(cfg).items()]
    l += ["", "Non inclus dans ce rapport : souvenirs, notes, agenda, tâches, mails, historique des conversations, clés."]
    return "\n".join(l)


def _lire_fin(chemin: str, octets: int = 400_000) -> str:
    try:
        with open(chemin, "rb") as f:
            f.seek(0, os.SEEK_END)
            taille = f.tell()
            f.seek(max(0, taille - octets))
            return f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def creer_rapport(core, res: list, details_demarrage: str = "") -> str:
    """Écrit ~/.happy/diagnostics/jarvis-diagnostic-AAAAMMJJ-HHMMSS.zip et renvoie son chemin."""
    dossier = os.path.join(_dossier(core), "diagnostics")
    os.makedirs(dossier, exist_ok=True)
    # ne garde que les 5 derniers rapports
    anciens = sorted(glob.glob(os.path.join(dossier, "jarvis-diagnostic-*.zip")))
    for vieux in anciens[:-4]:
        try:
            os.remove(vieux)
        except OSError:
            pass
    chemin = os.path.join(dossier, f"jarvis-diagnostic-{datetime.datetime.now():%Y%m%d-%H%M%S}.zip")
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("rapport.txt", nettoyer(texte_rapport(core, res)))
        if details_demarrage:
            z.writestr("erreur_interface.txt", nettoyer(str(details_demarrage)[:4000]))
        for nom in ("happy.log", "happy.log.1", "lancement_erreur.log"):
            brut = _lire_fin(os.path.join(_dossier(core), nom))
            if brut:
                z.writestr(nom, nettoyer(brut))
    return chemin


def ouvrir(chemin: str) -> bool:
    """Ouvre un fichier ou dossier avec l'application par défaut (Windows ; xdg-open ailleurs)."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(chemin)                       # noqa: S606 -- chemins fixes choisis par le programme
        else:
            import subprocess
            subprocess.Popen(["xdg-open", chemin])
        return True
    except Exception:
        return False
