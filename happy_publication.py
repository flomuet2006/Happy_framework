"""
H.A.P.P.Y. -- PUBLIER UNE VERSION, D'UNE SEULE DEMANDE (outil du créateur)
==========================================================================
« Publie l'installateur » (ou « publie l'installateur en 10.4 »). HAPPY demande le numéro, puis enchaîne :

    1. NUMÉRO        changer_version.py met le numéro partout et écrit la description ;
    2. CODE          l'envoi habituel sur Happy_framework : tests ici, barre dorée, ton « oui » ;
    3. FUSION        HAPPY attend les tests de GitHub. Tous verts : il fusionne CETTE demande, et elle seule. Un seul rouge :
                     il ne fusionne rien et te dit lequel ;
    4. FABRICATION   une fenêtre « publier_tout.bat » s'ouvre. GitHub fabrique l'installeur (publier_windows.py) ; s'il n'y arrive
                     pas, elle ferme HAPPY et le fabrique ici (build_exe.bat refait son dossier .venv, ouvert tant que HAPPY
                     tourne), puis le rouvre à la fin. Elle te demande « o », puis ta phrase de passe, et publie sur happy_release.

« Reprends la publication » repart de l'étape où ça s'est arrêté, « où en est la publication » le dit, « arrête la publication »
abandonne (rien n'est effacé, ni ici ni sur GitHub).

Garde-fous appliqués PAR LE CODE :
    * seulement sur le PC du créateur : clé créateur valable ici, clé privée présente, dossier complet, compte GitHub propriétaire
      des deux dépôts. Le HAPPY de quelqu'un d'autre répond qu'il ne peut pas, et rien ne bouge ;
    * seulement par toi, au PC : ni l'IA (aucun outil), ni le téléphone, ni Telegram, ni une voix inconnue ;
    * la fusion est écrite dans la demande de « oui » : sans cette phrase, HAPPY ne fusionne pas ;
    * la phrase de passe n'est tapée que dans la fenêtre de fabrication (cle_createur.py). HAPPY ne la demande jamais, ne la voit
      pas et ne l'enregistre pas.
"""
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time

import happy_createur
import happy_github as G

_core = None
_verrou = threading.RLock()
_question = {}                      # {"t", "propose"} : HAPPY vient de demander le numéro
_veilleur = None                    # le fil qui attend GitHub
WINDOWS = os.name == "nt"
QUESTION_S = 600
ATTENTE_GITHUB_S = 3 * 3600
PAUSE_S = 30
RELANCES = 3                             # un essai que GitHub n'a pas pu démarrer (aucune machine libre) est relancé jusqu'à trois fois
FENETRE = "publier_tout.bat"
TESTS = "Tests"                     # le nom de .github/workflows/tests.yml : sans lui, « tout est vert » ne veut rien dire
REPRENDRE = "Quand c'est réglé, dis « reprends la publication »."
ETAPES = {"code": "l'envoi du code sur Happy_framework", "github": "l'attente des tests de GitHub",
          "fabrication": "la fabrication et la mise en ligne de l'installeur", "fini": "terminée"}


# ---------------------------------------------------------------- où en est la publication (lu aussi par publier_tout.py)
def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "github", "publication.json")


def etat() -> dict:
    with _verrou:
        return G._lire_json(_chemin(), {})


def _noter(**infos) -> dict:
    with _verrou:
        e = {**etat(), **infos, "t": time.time()}
        G._ecrire_json(_chemin(), e)
        return e


def en_cours() -> dict:
    e = etat()
    return e if e.get("etape") in ("code", "github", "fabrication") else {}


# ---------------------------------------------------------------- qui peut publier
def _script(*args, delai=180) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", *args], cwd=G._dossier_happy(), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", stdin=subprocess.DEVNULL, timeout=delai, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _gh_pret() -> bool:
    if not shutil.which("gh"):
        return False
    try:
        return subprocess.run(["gh", "auth", "status"], capture_output=True, stdin=subprocess.DEVNULL, timeout=20,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _outils():
    """publier_github et changer_version : les scripts du dossier de HAPPY, absents de l'appli installée."""
    import changer_version
    import publier_github
    return publier_github, changer_version


def depots() -> tuple:
    """(happy_release, Happy_framework) : les mêmes que publier_github.py."""
    release = _outils()[0].depot_par_defaut()
    return release, release.split("/")[0] + "/Happy_framework"


def empechement() -> str:
    """« » si ce HAPPY peut publier. Sinon pourquoi, en une phrase."""
    if not happy_createur.lire(_core.DOSSIER_DONNEES)[0] \
            or not os.path.isfile(os.path.join(happy_createur.dossier_createur(), "cle_privee.pem")):
        return "Seul le créateur de HAPPY peut publier une version, depuis son PC. Rien n'a changé."
    import happy_registre
    if happy_registre._voix_inconnue():
        return "Je ne reconnais pas cette voix : seul le créateur de HAPPY peut publier une version."
    if getattr(sys, "frozen", False):
        return "Je tourne depuis l'appli installée, sans mon code. Ferme-moi, ouvre Lancer_HAPPY_Web.pyw dans mon dossier, puis redemande."
    if not WINDOWS:
        return "L'installeur se fabrique seulement sous Windows."
    ici = G._dossier_happy()
    try:
        prives = _outils()[0].MODULES_PRIVES
    except ImportError as ex:
        return f"Il manque {ex.name}.py dans {ici}. Rien n'a changé."
    absents = [f for f in (FENETRE, "publier_tout.py", "publier_windows.py", "build_exe.bat", "cle_createur.py", *prives) if not os.path.isfile(os.path.join(ici, f))]
    if absents:
        return f"Il manque {', '.join(absents)} dans {ici}. Rien n'a changé."
    if not _gh_pret():
        return "GitHub CLI n'est pas prêt : ouvre un terminal, tape « gh auth login », puis redemande. Rien n'a changé."
    if not G.connecte():
        return "GitHub n'est pas connecté : Outils › GitHub Manager. Rien n'a changé."
    proprietaire = depots()[0].split("/")[0]
    if G._login().lower() != proprietaire.lower():
        return f"Le compte GitHub connecté n'est pas {proprietaire}, à qui sont les dépôts de HAPPY. Rien n'a changé."
    return ""


# ---------------------------------------------------------------- le numéro
_MOTS = {m: i for i, m in enumerate("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split())}
_MOTS.update({"dix-sept": 17, "dix-huit": 18, "dix-neuf": 19, "vingt": 20, "zero": 0})
_RE_MOTS = re.compile(r"\b(" + "|".join(sorted(_MOTS, key=len, reverse=True)) + r")\b", re.I)
_NUM = r"v?\s*(\d{1,3}(?:\s*(?:[.,]|\bpoints?\b|\bvirgule\b)\s*\d{1,3}){1,2})"
_RE_NUMERO = re.compile(r"^\W*(?:(?:euh|alors|ok|oui|donc|va pour|disons|mets?|prends|[çc]a sera|ce sera|c'est|la|le|en|version|num[ée]ro|happy)\W+)*"
                        + _NUM + r"\W*(?:stp|s'il te pla[iî]t|merci)?\W*$", re.I)
_RE_OUI = re.compile(r"^\W*(?:oui|ouais|ok|okay|d'accord|vas[- ]y|parfait|celle[- ]l[àa]|la suivante|(?:oui )?celle que tu proposes)\W*$", re.I)
_RE_NON = re.compile(r"^\W*(?:non|annule|laisse(?: tomber)?|stop|arr[êe]te|rien)\W*$", re.I)


def _en_chiffres(texte: str) -> str:
    return _RE_MOTS.sub(lambda m: str(_MOTS[m.group(1).lower()]), re.sub(r"\bdix[ -](sept|huit|neuf)\b", r"dix-\1", texte or "", flags=re.I))


def _version(brut: str) -> str:
    """« 10,4 », « 10 point 4 » -> « 10.4.0 »"""
    v = ".".join(re.findall(r"\d+", brut))
    return v if v.count(".") == 2 else v + ".0"


def _derniere_publiee(depot: str) -> str:
    """Le numéro de la dernière Release, « » s'il n'y en a pas. Une panne de GitHub remonte : on ne devine pas."""
    try:
        return str(G._api("GET", f"/repos/{depot}/releases/latest").get("tag_name") or "").lstrip("v")
    except G.ErreurGitHub as ex:
        if str(ex).startswith("introuvable"):
            return ""
        raise


def _proposer(ici: str, publiee: str, tuple_) -> str:
    """Le numéro du dossier s'il n'est pas encore en ligne, sinon le suivant."""
    if not publiee or tuple_(ici) > tuple_(publiee):
        return ici
    a, b = tuple_(publiee)[:2]
    return f"{a}.{b + 1}.0"


def _numeros() -> tuple:
    """(numéro de ce dossier, dernier en ligne, numéro proposé)"""
    P, C = _outils()
    ici, publiee = C.normaliser(P.version()), _derniere_publiee(depots()[0])
    return ici, publiee, _proposer(ici, publiee, C._tuple3)


# ---------------------------------------------------------------- 1. le numéro, 2. le code
def commencer(brut: str = "") -> str:
    _question.clear()
    non = empechement()
    if non:
        return non
    e = en_cours()
    if e and (not brut or _version(brut) == e["version"]):
        return reprendre()
    C = _outils()[1]
    ici, publiee, propose = _numeros()
    if not brut:
        _question.update(t=time.time(), propose=propose)
        return (f"Quel numéro de version ? {'HAPPY ' + publiee if publiee else 'Aucune version'} est en ligne, je propose {propose}. "
                "Donne un numéro, ou réponds « oui » pour celui-là.")
    v = _version(brut)
    if publiee and C._tuple3(v) <= C._tuple3(publiee):
        _question.update(t=time.time(), propose=propose)
        return f"La {publiee} est déjà en ligne : il faut un numéro plus grand. Je propose {propose}."
    if C._tuple3(v) < C._tuple3(ici):
        _question.update(t=time.time(), propose=propose)
        return f"Mon code est déjà en {ici} : il faut ce numéro ou un plus grand. Je propose {propose}."
    with _verrou:
        G._ecrire_json(_chemin(), {"version": v, "etape": "code", "t": time.time()})
    return _envoyer_le_code(v)


def _en_ligne(depot: str) -> dict:
    """{chemin: empreinte git} de la branche principale."""
    arbre = G._api("GET", f"/repos/{depot}/git/trees/{G._infos(depot).get('default_branch') or 'main'}", params={"recursive": "1"})
    return {x["path"]: x.get("sha") for x in arbre.get("tree", []) if x.get("type") == "blob"}


def _manque_en_ligne() -> str:
    """Une fois l'envoi fusionné, le code en ligne sera-t-il celui de l'installeur ? Sinon publier_github.py refuserait à la fin,
    après les tests et la fabrication : HAPPY le dit tout de suite. « » si tout y sera."""
    depot = G._depot(depots()[1])
    en_ligne = _en_ligne(depot)
    prepare = next((e for d, e in G.preparation().items() if d.lower() == depot.lower()), {})
    for chemin, f in (prepare.get("fichiers") or {}).items():
        en_ligne.pop(chemin, None)
        if not f.get("supprimer"):
            en_ligne[chemin] = G._sha_git(G._octets(f))
    c = _outils()[0].comparer(en_ligne)
    ecarts = c["differents"] + c["absents"] + c["en_trop"]
    if not ecarts:
        return ""
    return (f"Publication en pause, rien n'est parti : même après l'envoi, le code en ligne ne serait pas celui de ce dossier "
            f"({', '.join(ecarts[:6])}{' …' if len(ecarts) > 6 else ''}). Ces fichiers ont été changés sur GitHub, écartés de l'envoi par prudence, "
            f"ou n'existent plus ici. {REPRENDRE}")


def _envoyer_le_code(v: str) -> str:
    P, C = _outils()
    if C.normaliser(P.version()) != v or C.MARQUEUR in (C.section_ecrite(v) or C.MARQUEUR):
        r = _script("changer_version.py", v, "--oui", "--sans-build")
        if r.returncode != 0 or C.normaliser(P.version()) != v:
            return f"Je n'ai pas pu passer HAPPY en {v} : {(r.stderr or r.stdout).strip()[-300:]}\n{REPRENDRE}"
    # build_web.bat écrit la clé publique dans le code. Fait maintenant, le code envoyé est déjà celui de l'installeur.
    _script("cle_createur.py", "integrer")
    r = G._mettre_a_jour(depots()[1], G._dossier_happy(), controle=_manque_en_ligne)
    if r.startswith("Publication en pause"):
        return r
    if "déjà à jour" in r and not r.startswith("Préparé"):
        manque = _manque_en_ligne()
        if manque:
            return manque
        _noter(etape="fabrication")
        return f"HAPPY {v} : le code est déjà en ligne. " + fabriquer()
    return f"HAPPY passe en {v}. J'envoie d'abord le code sur Happy_framework, puis je m'occupe de l'installeur.\n\n{r}"


# ---------------------------------------------------------------- 3. GitHub : la fusion quand tout est vert
def suite_du_oui(depot: str) -> str:
    """Ajouté à la demande de « oui » de l'envoi (happy_github) : la fusion doit y être écrite pour avoir lieu."""
    e = en_cours()                      # « github » : le code a été corrigé et renvoyé après un essai raté
    if e.get("etape") not in ("code", "github") or depot.lower() != depots()[1].lower():
        return ""
    _noter(annonce=True)
    return (f" ; puis, seulement si tous les tests de GitHub réussissent : FUSIONNER cette demande dans la branche principale, "
            f"fabriquer l'installeur {e['version']} (par GitHub, dans un brouillon que toi seul vois ; sinon ici, et je me ferme pendant ce temps) "
            f"et te demander ton accord avant de le publier")


def apres_envoi(depot: str, entree: dict):
    try:
        _apres_envoi(depot, entree)
    except Exception as ex:
        _core.logger.exception("Publication : suite de l'envoi.")
        _dire(f"Le code est envoyé, mais je n'ai pas pu suivre la demande ({G.masquer(str(ex))[:150]}). Fusionne-la sur GitHub, puis dis « reprends la publication ».")


def _apres_envoi(depot: str, entree: dict):
    """L'envoi du code est parti (happy_github) : on attend GitHub."""
    e = en_cours()
    if e.get("etape") not in ("code", "github") or depot.lower() != depots()[1].lower():
        return
    if not (e.get("annonce") and entree.get("pr") and entree.get("branche")):
        _dire(f"Le code de HAPPY {e['version']} est envoyé. Fusionne la demande sur GitHub, puis dis « reprends la publication ».")
        return
    sha = G._api("GET", f"/repos/{depot}/git/ref/heads/{entree['branche']}")["object"]["sha"]
    _noter(etape="github", depot=depot, pr=entree["pr"], pr_url=entree.get("pr_url", ""), sha=sha, annonce=False)
    _veiller()


def _veiller():
    global _veilleur
    with _verrou:
        if _veilleur is not None and _veilleur.is_alive():
            return
        _veilleur = threading.Thread(target=_attendre_github, daemon=True, name="happy-publication")
        _veilleur.start()


OK_GITHUB = ("success", "skipped", "neutral")


def _sans_machine(depot: str, passage: dict) -> bool:
    """Un essai rouge seulement parce que GitHub n'avait pas de machine libre (souvent les Mac) : annulé sans avoir commencé."""
    rates = [x for x in G._api("GET", f"/repos/{depot}/actions/runs/{passage['id']}/jobs", params={"per_page": "100"}).get("jobs") or []
             if x.get("conclusion") not in OK_GITHUB]
    return bool(rates) and all(x.get("conclusion") == "cancelled" and not x.get("runner_name") and not x.get("steps") for x in rates)


def _relancer(e: dict, rouges: list) -> bool:
    """Relance les essais que GitHub n'a pas pu démarrer. True s'il faut continuer d'attendre."""
    faites = dict(e.get("relances") or {})
    for x in rouges:
        cle, passe = str(x["id"]), int(x.get("run_attempt") or 1)
        if faites.get(cle, 0) >= passe:
            continue                                                # déjà relancé : GitHub ne l'affiche pas encore
        if passe > RELANCES:
            return False
        G._api("POST", f"/repos/{e['depot']}/actions/runs/{cle}/rerun-failed-jobs")
        faites[cle] = passe
    _noter(relances=faites)
    G._suivre_envoi(e["depot"], detail="GitHub n'avait pas de machine libre pour un essai : je l'ai relancé, et j'attends.")
    return True


DEMANDE_CHANGEE = "la demande a changé sur GitHub depuis ton « oui » : relis-la et fusionne-la toi-même"


def _regarder(e: dict) -> tuple:
    """("attendre" | "fusionnee" | "verte" | "arret", ce qu'il faut dire)"""
    pr = G._api("GET", f"/repos/{e['depot']}/pulls/{e['pr']}")
    if pr.get("merged"):
        return "fusionnee", ""
    if pr.get("state") == "closed":
        return "arret", "la demande a été fermée sans être fusionnée"
    if (pr.get("head") or {}).get("sha") != e["sha"]:
        return "arret", DEMANDE_CHANGEE
    passages = G._api("GET", f"/repos/{e['depot']}/actions/runs", params={"head_sha": e["sha"], "per_page": "100"}).get("workflow_runs") or []
    rouges = [x for x in passages if x.get("status") == "completed" and x.get("conclusion") not in OK_GITHUB]
    vrais = [x for x in rouges if not _sans_machine(e["depot"], x)]
    rates = sorted({x["name"] for x in vrais or rouges})
    if rouges and not vrais:
        if _relancer(e, rouges):
            return "attendre", ""
        return "arret", (f"GitHub n'a toujours pas de machine libre pour {', '.join(rates)}. Ton code n'est pas en cause : réessaie plus tard, "
                         f"ou fusionne toi-même : {e.get('pr_url', '')}")
    if rates:
        return "arret", (f"un essai a échoué sur GitHub ({', '.join(rates)}). Corrige et renvoie le code, relance l'essai, ou fusionne toi-même "
                         f"si tu le juges sans gravité : {e.get('pr_url', '')}")
    if not any(x["name"] == TESTS for x in passages) or any(x.get("status") != "completed" for x in passages):
        return "attendre", ""
    return "verte", ""


def _attendre_github():
    debut, depot, coupe = time.time(), etat().get("depot", ""), False
    attente = "GitHub refait les tests. Je fusionne s'ils réussissent tous."
    try:
        G._suivre_envoi(depot, "github", detail=attente)
        while True:
            e = en_cours()
            if e.get("etape") != "github":                          # « arrête la publication »
                return
            try:
                quoi, detail = _regarder(e)
                if coupe:
                    coupe = False
                    G._suivre_envoi(depot, detail=attente)
                if quoi == "verte":
                    if en_cours().get("etape") != "github":
                        return
                    # « sha » : GitHub refuse si la demande a bougé entre la lecture et la fusion
                    G._api("PUT", f"/repos/{depot}/pulls/{e['pr']}/merge", json_={"sha": e["sha"], "merge_method": "merge"})
                    quoi = "fusionnee"
            except G.ErreurGitHub as ex:
                quoi, detail = ("attendre", "") if re.search(r"injoignable|en panne|quota", str(ex)) else ("arret", str(ex))
                if "injoignable" in str(ex) and not coupe:
                    coupe = True
                    G._suivre_envoi(depot, detail="Je n'arrive plus à joindre GitHub : ta connexion est peut-être coupée. J'attends qu'elle revienne.")
                if "branch was modified" in str(ex):                # changée juste entre la lecture et la fusion : GitHub a refusé
                    detail = DEMANDE_CHANGEE
            if quoi == "attendre" and time.time() - debut > ATTENTE_GITHUB_S:
                quoi, detail = "arret", "les tests de GitHub ne sont toujours pas finis"
            if quoi == "arret":
                return _arret(detail)
            if quoi == "fusionnee":
                G._oublier_cache(depot)
                _noter(etape="fabrication")
                G._suivre_envoi(depot, etat="fini", detail="Tests réussis et code fusionné.")
                return _dire(f"Le code de HAPPY {e['version']} est en ligne. " + fabriquer())
            time.sleep(PAUSE_S)
    except Exception as ex:
        _core.logger.exception("Publication : attente de GitHub.")
        _arret(G.masquer(str(ex))[:200])


def _arret(raison: str):
    G._suivre_envoi(etat().get("depot", ""), etat="echec", detail="Rien n'a été fusionné.")
    _dire(f"Publication en pause, rien n'a été fusionné : {raison}. {REPRENDRE}")


# ---------------------------------------------------------------- 4. la fenêtre qui fabrique et publie
def fabriquer() -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "JARVIS_SANS_VENV", "PYTHONHOME", "PYTHONPATH")}
    try:
        subprocess.Popen(["cmd", "/c", FENETRE], cwd=G._dossier_happy(), env=env, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    except OSError as ex:
        return f"Je n'ai pas pu ouvrir la fenêtre de fabrication ({ex}). Double-clique {FENETRE} dans mon dossier."
    import happy_signature
    if happy_signature.prete():
        return ("J'ouvre la fenêtre de fabrication. GitHub fabrique l'installeur et je reste ouvert ; s'il n'y arrive pas, ton PC le fait et je me "
                "ferme pendant ce temps. Au bout de plusieurs minutes, je te demande ton visage sur ton téléphone pour le signer.")
    return ("J'ouvre la fenêtre de fabrication. GitHub fabrique l'installeur et je reste ouvert ; s'il n'y arrive pas, ton PC le fait et je me "
            "ferme pendant ce temps. Au bout de plusieurs minutes, elle te demande ton accord et ta phrase de passe. Tape ta phrase dans cette fenêtre, jamais ici.")


# ---------------------------------------------------------------- reprendre, arrêter, savoir
def reprendre() -> str:
    non = empechement()
    if non:
        return non
    e = en_cours()
    if not e:
        return "Aucune publication n'est en cours. Dis « publie l'installateur » pour en commencer une."
    if e["etape"] == "github":
        try:
            quoi, detail = _regarder(e)
        except G.ErreurGitHub as ex:
            return f"GitHub : {ex}. {REPRENDRE}"
        if quoi != "arret":
            _veiller()
            return (f"Je reprends la publication de HAPPY {e['version']} : j'attends les tests de GitHub, puis je fusionne et je fabrique l'installeur."
                    if quoi != "fusionnee" else f"Le code de HAPPY {e['version']} est fusionné : je passe à l'installeur.")
        if "fermée" not in detail:
            return f"Toujours en pause : {detail}. Si tu as corrigé le code ici, dis « mets à jour le dépôt {e['depot'].split('/')[1]} »."
        e = _noter(etape="code", annonce=False)
    if e["etape"] == "code":
        return _envoyer_le_code(e["version"])
    return f"Je reprends la publication de HAPPY {e['version']} à l'installeur. " + fabriquer()


def arreter() -> str:
    e = en_cours()
    if not e:
        return ""
    _question.clear()
    _depart.clear()
    G.oublier_accord_telephone()
    _noter(etape="arretee")
    reste = f" La demande de fusion reste ouverte sur GitHub : {e['pr_url']}." if e["etape"] == "github" and e.get("pr_url") else ""
    return f"Publication de HAPPY {e['version']} arrêtée. Rien n'est effacé.{reste}"


def situation() -> str:
    e = etat()
    if not e:
        return "Aucune publication n'est en cours."
    if e.get("etape") == "fini":
        return f"HAPPY {e['version']} est en ligne."
    if e.get("etape") not in ETAPES:
        return "Aucune publication n'est en cours."
    return f"HAPPY {e['version']} : j'en suis à {ETAPES[e['etape']]}." + ("" if e["etape"] == "github" and _veilleur and _veilleur.is_alive() else " Dis « reprends la publication » pour continuer.")


def _dire(texte: str):
    """Dans la conversation, en notification et à voix haute, comme la fin des tests (happy_github)."""
    _core.historique_conversation.append({"role": "assistant", "content": texte})
    del _core.historique_conversation[:-_core.HISTORIQUE_MAX]
    try:
        _core.sauvegarder_memoire()
        if _core.sortie_callback:
            _core.sortie_callback(f"{_core.NOM_ASSISTANT} > {texte}")
    except Exception:
        _core.logger.exception("Publication : conversation.")
    import happy_taches_fond
    lecteur = _core._local_lecteur
    lecteur.deja_affiche = texte                     # la voix le dit, sans l'afficher une seconde fois
    try:
        happy_taches_fond._dire(texte)
    finally:
        lecteur.deja_affiche = None


# ---------------------------------------------------------------- depuis l'appli du téléphone (jamais Telegram ni Discord)
# La phrase ne lance rien : elle prépare une carte. Le départ demande Face ID, vérifié par le PC (happy_mobile) ; l'envoi le redemandera.
DEPART_S = 15 * 60
_depart = {}                       # {"id", "version", "reprise", "texte", "t"}


def demande_du_telephone(texte: str):
    """Ce que HAPPY répond à « publie l'installateur », dit dans l'appli du téléphone. None : la phrase n'est pas pour nous."""
    import happy_signature
    r = happy_signature.demande_du_telephone(texte)
    if r:
        return r
    texte = _en_chiffres(texte).replace("’", "'")
    m, reprend = _RE_PUBLIE.match(texte), _RE_REPRENDS.match(texte)
    if _RE_OU.match(texte):
        return situation()
    if not m and not reprend:
        return None
    try:
        non = empechement()
        if non:
            return non
        brut, e = (m.group(1) if m else "") or "", en_cours()
        if reprend and not e:
            return reprendre()                                 # « aucune publication n'est en cours »
        reprise = bool(e) and (not brut or _version(brut) == e["version"])
        v = e["version"] if reprise else _version(brut) if brut else _numeros()[2]
    except G.ErreurGitHub as ex:
        return f"GitHub : {ex}. Rien n'a été publié."
    dit = (f"Je reprends la publication de HAPPY {v} là où elle s'est arrêtée." if reprise else
           f"Je passe HAPPY en {v}, je lance les tests, puis je te redemande ton visage avant d'envoyer le code.")
    with _verrou:
        _depart.clear()
        _depart.update(id="publier-" + secrets.token_hex(8), version=v, reprise=reprise, texte=dit, t=time.time())
    return f"HAPPY {v} est prêt à partir. Touche « Lancer » sur la carte et montre ton visage." + (
        "" if brut or reprise else " Un autre numéro ? Dis par exemple « publie l'installateur en 10.7 ».")


def accord_telephone():
    """La carte à montrer dans l'appli du téléphone ; None s'il n'y en a pas."""
    with _verrou:
        if _depart and time.time() - _depart["t"] > DEPART_S:
            _depart.clear()
        return {**_depart, "mode": "publication", "nom": f"HAPPY {_depart['version']}", "objet": f"{_depart['id']}|{_depart['version']}"} if _depart else None


def repondre_du_telephone(ident: str, oui: bool) -> str:
    with _verrou:
        d = accord_telephone()
        if not d or d["id"] != str(ident):
            return "Cette demande n'est plus valable. Rien n'est parti."
        _depart.clear()
    if not oui:
        return "D'accord, je ne publie rien."
    _core.logger.info("Publication de HAPPY %s lancée depuis le téléphone.", d["version"])

    def partir():
        try:
            r = reprendre() if d["reprise"] else commencer(d["version"])
        except G.ErreurGitHub as ex:
            r = f"GitHub : {ex}. Rien n'a été publié."
        except (Exception, SystemExit) as ex:
            _core.logger.exception("Publication lancée depuis le téléphone.")
            r = f"Publication impossible ({G.masquer(str(ex))[:200]}). {REPRENDRE}"
        _question.clear()                                      # la réponse est attendue au téléphone, pas un « oui » sur le PC
        G.annoncer(r, r, telephone=not G.demander_au_telephone(G._depot(depots()[1]), "Tests déjà réussis"))
    threading.Thread(target=partir, daemon=True, name="happy-publication-depart").start()
    return f"C'est parti pour HAPPY {d['version']}. Je te préviens dès que j'ai besoin de toi."


NOMS_ETAPES = ("Tests", "Envoi", "GitHub", "Installeur", "En ligne")
FINI_VISIBLE_S = 600


def progression():
    """Où en est la publication (ou l'envoi d'un dépôt), pour l'appli du téléphone ; None s'il n'y a rien à suivre.
    Une étape dont on ne connaît pas la durée n'a pas de pourcentage (« part » vaut None) : rien n'est inventé."""
    e, envoi = etat(), G.envoi_pour_interface()
    if e.get("etape") == "fini" and time.time() - e.get("t", 0) < FINI_VISIBLE_S:
        return _carte(f"HAPPY {e['version']}", NOMS_ETAPES, 4, "fini", 1, "En ligne. Les HAPPY installés la proposeront d'eux-mêmes.")
    titre, noms = (f"HAPPY {e['version']}", NOMS_ETAPES) if en_cours() else (None, NOMS_ETAPES[:2])
    if titre and e["etape"] == "github":
        ici = envoi if envoi and envoi["etape"] == "github" else {}
        if ici.get("etat") != "echec" and _veilleur and _veilleur.is_alive():
            return _carte(titre, noms, 2, "en_cours", None, ici.get("detail") or "GitHub refait les tests. Je fusionne s'ils réussissent tous.")
        return _carte(titre, noms, 2, "pause", None, f"En pause. {REPRENDRE}")
    if titre and e["etape"] == "fabrication":
        if e.get("installeur"):
            m = sys.modules.get("happy_signature")
            a = m.accord_telephone() if m else None
            return _carte(titre, noms, 4, "accord" if a else "en_cours", None, "L'installeur est prêt : il attend ton visage." if a else "L'installeur est prêt. La suite est dans la fenêtre ouverte sur ton PC.")
        depuis = int((time.time() - e["debut"]) // 60) if e.get("debut") else 0
        return _carte(titre, noms, 3, "en_cours", None, f"L'installeur se fabrique depuis {depuis} min." if depuis else "L'installeur se fabrique.")
    if not envoi or envoi["etape"] == "github":       # « github » : fusion d'une publication finie ou arrêtée
        return _carte(titre, noms, 0, "pause", None, f"En pause. {REPRENDRE}") if titre else None
    titre, etape = titre or envoi["nom"], envoi["etape"]
    n = 1 if etape in ("accord", "envoi", "github") else 0
    if envoi["etat"] == "echec":
        return _carte(titre, noms, n, "echec", None, envoi["detail"] or "Rien n'est parti.")
    if envoi["etat"] == "fini":
        return _carte(titre, noms, 1, "en_cours" if len(noms) > 2 else "fini", None, envoi["detail"] or "Le code est sur GitHub.")
    if etape == "tests" and envoi["total"]:
        minutes = round(envoi["reste_s"] / 60)
        return _carte(titre, noms, 0, "en_cours", envoi["fait"] / envoi["total"],
                      f"{envoi['fait']} tests sur {envoi['total']}" + (f" · encore {minutes} min environ" if minutes else ""), envoi["tests"])
    return _carte(titre, noms, n, "accord" if etape == "accord" else "en_cours", None, envoi["detail"] or {
        "preparation": "Je compare avec GitHub.", "outils": "Je prépare les outils de test.", "verification": "Je relance un par un les tests qui ont échoué.", "correction": "Je corrige l'erreur trouvée.",
        "accord": "Les tests sont finis : il attend ton accord.", "envoi": "J'envoie sur GitHub et je vérifie chaque fichier."}.get(etape, ""), envoi["tests"])


def _carte(titre: str, noms: tuple, ici: int, etat_: str, part, texte: str, tests: str = "") -> dict:
    return {"titre": titre, "etapes": list(noms), "ici": ici, "etat": etat_, "part": None if part is None else round(part, 3), "texte": texte, "tests": tests}


# ---------------------------------------------------------------- branchement sur happy.py
_DEBUT = r"^\W*(?:(?:happy|jarvis|ok|bon|alors)\W+)*(?:est-ce que )?(?:(?:tu peux|peux[- ]tu|je veux que tu|il faut)\s+)?"
_POLI = r"(?:\s+(?:stp|s'il te pla[iî]t|maintenant))?\W*$"
_RE_PUBLIE = re.compile(_DEBUT + r"(?:publie[rsz]?|sor[st]|sortir|mets? en ligne|mettre en ligne)\s+(?:l['’ ]\s*|la |une |le )?(?:nouvel(?:le)?s? |nouveau )?"
                        r"(?:install(?:at)?eurs?|version|mise [àa] jour de happy)(?:\s+de happy)?"
                        r"(?:\s+sur (?:mon |le )?(?:github|d[ée]p[ôo]t happy[_ -]release|happy[_ -]release))?"
                        r"(?:\s*,?\s*(?:en |la |avec le |version |num[ée]ro )*" + _NUM + r")?" + _POLI, re.I)
_RE_REPRENDS = re.compile(_DEBUT + r"(?:reprends?|reprendre|continue[rz]?|relance[rz]?)\s+(?:la )?publication(?:\s+de (?:l['’ ]\s*install(?:at)?eur|happy))?" + _POLI, re.I)
_RE_ARRETE = re.compile(_DEBUT + r"(?:arr[êe]te[rz]?|annule[rz]?|stoppe[rz]?|abandonne[rz]?)\s+la publication(?:\s+de (?:l['’ ]\s*install(?:at)?eur|happy))?" + _POLI, re.I)
_RE_OU = re.compile(r"^\W*(?:(?:happy|jarvis)\W+)?(?:o[ùu] en (?:est|es)[- ]?(?:tu)?)\s+(?:la |(?:avec|dans) la )?publication(?:\s+de (?:l['’ ]\s*install(?:at)?eur|happy))?" + _POLI, re.I)


def traiter_reflexe(t: str, original: str = ""):
    """Message tapé ou dit sur le PC (le téléphone et Telegram ne passent jamais ici)."""
    if getattr(getattr(_core, "_local_lecteur", None), "distant", False):
        return None
    texte = _en_chiffres(original or t).replace("’", "'")
    try:
        if _question:
            import happy_registre
            pose = _question.get("t", 0)                       # une autre question posée depuis : ce « oui » est pour elle
            propose, encore = _question.get("propose", ""), time.time() - pose < QUESTION_S and happy_registre.en_attente().get("t", 0) < pose
            _question.clear()                                  # une seule réponse attendue : passer à autre chose la referme
            m = _RE_NUMERO.match(texte)
            if encore and (m or _RE_OUI.match(texte)):
                return commencer(m.group(1) if m else propose)
            if encore and _RE_NON.match(texte):
                return "D'accord, je ne publie rien."
        m = _RE_PUBLIE.match(texte)
        if m:
            return commencer(m.group(1) or "")
        if _RE_REPRENDS.match(texte):
            return reprendre()
        if _RE_ARRETE.match(texte):
            return arreter() or None                           # rien en cours : « annule la publication » est pour happy_github
        if _RE_OU.match(texte):
            return situation()
    except G.ErreurGitHub as ex:
        return f"GitHub : {ex}. Rien n'a été publié."
    except (Exception, SystemExit) as ex:
        _core.logger.exception("Publication d'une version.")
        return f"Publication impossible ({G.masquer(str(ex))[:200]}). {REPRENDRE}"
    return None


def nouveau_tour():
    pass


def enregistrer(core):
    global _core
    _core = core
    import happy_signature
    happy_signature._core = core
    G.SUITES_DU_OUI.append(suite_du_oui)
    G.APRES_ENVOI.append(apres_envoi)
    # après le registre et les tâches de fond, qui attendent aussi un « oui », et avant tous les autres réflexes
    avant = [core.MODULES.index(m) for m in map(sys.modules.get, ("happy_registre", "happy_taches_fond")) if m in core.MODULES]
    core.MODULES.insert(max(avant, default=-1) + 1, sys.modules[__name__])
