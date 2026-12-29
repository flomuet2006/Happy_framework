"""
HAPPY -- LANCEUR DES TESTS
===========================
Lance toutes les suites de tests/suites, chacune dans un dossier temporaire
neuf, avec une durée maximale, et compare leur sortie à la sortie ATTENDUE
(tests/attendu/<suite>.txt), après avoir masqué ce qui change d'une exécution à
l'autre (heures, durées, ports, adresses mémoire...).

Une suite réussit si :
    * elle se termine normalement (code 0) dans le temps imparti ;
    * aucune « Traceback » n'apparaît ;
    * sa sortie normalisée est identique à la sortie attendue.

Un changement n'est jamais « réussi » parce qu'on le pense : seulement parce que
ces suites passent (et que leurs sorties n'ont pas changé, sauf décision humaine).

Utilisation :
    python tests/lancer.py                    # tout lancer
    python tests/lancer.py t_google t_mcp     # quelques suites
    python tests/lancer.py --json resultat.json
    python tests/lancer.py --paralleles 4     # plusieurs suites à la fois
    python tests/lancer.py --reprise          # relance seule, une fois, une suite en échec (toujours sur GitHub)
    python tests/lancer.py --maj-attendus     # (HUMAIN seulement) enregistrer les sorties actuelles comme attendues

Sans dépendance hors de celles de HAPPY. Fonctionne sous Windows, Linux et macOS.
"""
import argparse
import difflib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.abspath(os.path.join(ICI, ".."))
SUITES = os.path.join(ICI, "suites")
ATTENDU = os.path.join(ICI, "attendu")
CATALOGUE = os.path.join(ICI, "suites.json")
DUREE_MAX_S = 240
REPRISES_MAX_S = 10 * 60        # au-delà, les seconds essais s'arrêtent : les suites restantes gardent leur échec

# Ce qui varie d'une exécution à l'autre sans que le comportement change.
MASQUES_COMMUNS = [
    (r"0x[0-9a-fA-F]{6,}", "0xADR"),
    (r"127\.0\.0\.1:\d+", "127.0.0.1:PORT"),
    (r"(?:(?:/private)?(?:/tmp|/var/folders)|[A-Za-z]:\\\\?Users\\\\?[^\s'\"]+\\\\?AppData)[^\s'\"]*", "TEMP"),
    (r"home_[A-Za-z0-9_]+", "HOME"),
    (r"\b\d+(?:[.,]\d+)?\s?(?:ms|s|Ko|Mo|jetons/s|tok/s)\b", "N_UNITE"),
    (r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:[.,]\d+)?(?:Z|[+-]\d{2}:\d{2})?)?", "DATE"),
    (r"\b\d{1,2}[:h]\d{2}(?::\d{2})?\b", "HH:MM"),
    (r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", "JJ/MM"),
    (r"\b1[6-9]\d{8}(?:\.\d+)?\b", "HORODATAGE"),
]


def catalogue() -> dict:
    """{suite: {"masques": [[regex, remplacement]], "reseau": bool, "lignes_ignorees": [regex],
    "necessite": [module Python facultatif : la suite est ignorée s'il n'est pas installé],
    "fichiers": [fichier du projet, « web/… » : la suite est ignorée s'il n'est pas dans cette copie, trop gros pour GitHub]}}.
    Une suite qui se termine avec le code 77 est ignorée aussi : sa dernière ligne dit pourquoi."""
    try:
        with open(CATALOGUE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def normaliser(texte: str, regles: dict) -> list:
    lignes = []
    ignorees = [re.compile(r) for r in regles.get("lignes_ignorees", [])]
    masques = [(re.compile(a), b) for a, b in MASQUES_COMMUNS + [tuple(m) for m in regles.get("masques", [])]]
    for ligne in texte.replace("\r\n", "\n").split("\n"):
        ligne = ligne.rstrip()
        if not ligne.strip() or any(r.search(ligne) for r in ignorees):
            continue
        for motif, remplacement in masques:
            ligne = motif.sub(remplacement, ligne)
        lignes.append(ligne)
    return lignes


def attendre_minuit(marge_s: int = 90):
    """Une suite à cheval sur minuit change de jour en route (« aujourd'hui » devient « hier ») : on la lance juste après."""
    t = time.localtime()
    reste = 86400 - (t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec)
    if reste <= marge_s:
        time.sleep(reste + 1)


def executer(commande: list, dossier: str, env: dict, delai: float) -> tuple:
    """(sortie, code). Au bout du délai, la suite ET tout ce qu'elle a lancé sont arrêtés. La sortie va dans des fichiers :
    avec un tube, un programme oublié par la suite le garde ouvert, et Windows attendrait sa fin sans limite."""
    with tempfile.TemporaryFile() as fo, tempfile.TemporaryFile() as fe:
        p = subprocess.Popen(commande, cwd=dossier, env=env, stdout=fo, stderr=fe, start_new_session=os.name != "nt")
        try:
            code = p.wait(delai)
        except BaseException as e:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=30)
            else:
                os.killpg(p.pid, signal.SIGKILL)
            p.kill()
            if not isinstance(e, subprocess.TimeoutExpired):
                raise
            code = "délai dépassé"
        textes = []
        for f in (fo, fe):
            f.seek(0)
            textes.append(f.read().decode("utf-8", "replace").replace("\r\n", "\n"))
    return "".join(textes), code


def lancer_suite(nom: str, regles: dict, racine: str = RACINE, python: str = sys.executable) -> dict:
    chemin = os.path.join(SUITES, nom + ".py")
    if regles.get("reseau") and os.environ.get("JARVIS_SANS_RESEAU"):
        return {"suite": nom, "statut": "ignorée", "raison": "a besoin d'Internet (exécution sans réseau)",
                "duree_s": 0.0}
    manquants = [m for m in regles.get("necessite", []) if subprocess.run(
        [python, "-c", f"import {m}"], capture_output=True).returncode != 0]
    if manquants:
        return {"suite": nom, "statut": "ignorée", "raison": f"bibliothèque facultative absente : {', '.join(manquants)}",
                "duree_s": 0.0}
    absents = [f for f in regles.get("fichiers", []) if not os.path.isfile(os.path.join(racine, *f.split("/")))]
    if absents:
        return {"suite": nom, "statut": "ignorée", "raison": f"fichier absent de cette copie : {', '.join(absents)}", "duree_s": 0.0}
    attendre_minuit()
    dossier = tempfile.mkdtemp(prefix="jarvis_test_")
    env = {**os.environ, "JARVIS_RACINE": racine, "PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8",
           # Sous Windows, expanduser() lit USERPROFILE plutôt que HOME. Rediriger
           # aussi le profil et AppData garantit qu'une suite ne touche pas au profil réel.
           "HOME": dossier, "USERPROFILE": dossier,
           "APPDATA": os.path.join(dossier, "AppData", "Roaming"),
           "LOCALAPPDATA": os.path.join(dossier, "AppData", "Local"),
           "TEMP": dossier, "TMP": dossier, "TMPDIR": dossier,       # TMPDIR : macOS et Linux
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",   # une suite qui finit par os._exit garde sa sortie
           "JARVIS_SANS_MCP": "1", "JARVIS_SANS_TELEGRAM": "1",
           "JARVIS_SANS_VECTEURS": "1", "JARVIS_SANS_EVOLUTION": "1", "JARVIS_TEST": "1",
           # rien ne part tout seul selon l'heure ou le jour : le résultat est le même le matin, le soir ou le dimanche
           "JARVIS_SANS_BILAN": "1", "JARVIS_SANS_MODELE": "1", "JARVIS_SANS_BRIEF": "1",
           # hasard reproductible (tests/outils/sitecustomize.py fixe la graine)
           "PYTHONPATH": os.path.join(ICI, "outils") + os.pathsep + os.environ.get("PYTHONPATH", "")}
    debut = time.time()
    try:
        sortie, code = executer([python, "-X", "utf8", chemin], dossier, env, regles.get("duree_max_s", DUREE_MAX_S))
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    duree = round(time.time() - debut, 2)
    obtenu = normaliser(sortie, regles)
    attendu_chemin = os.path.join(ATTENDU, nom + ".txt")
    attendu = None
    if os.path.exists(attendu_chemin):
        with open(attendu_chemin, encoding="utf-8") as f:
            attendu = [l for l in f.read().split("\n") if l]
    ecarts = list(difflib.unified_diff(attendu or [], obtenu, "attendu", "obtenu", lineterm="", n=1)) if attendu is not None else []
    tracebacks = sortie.count("Traceback (most recent call last)")
    if code == 77:                                   # la suite dit elle-même qu'elle ne peut pas tourner sur ce PC
        statut, raison, ecarts = "ignorée", (obtenu[-1] if obtenu else ""), []
    elif code != 0:
        statut, raison = "échec", f"code de sortie {code}"
    elif tracebacks:
        statut, raison = "échec", f"{tracebacks} erreur(s) Python (Traceback)"
    elif attendu is None:
        statut, raison = "sans_reference", "pas de sortie attendue enregistrée"
    elif ecarts:
        statut, raison = "échec", "la sortie a changé"
    else:
        statut, raison = "ok", ""
    return {"suite": nom, "statut": statut, "raison": raison, "duree_s": duree, "ecarts": ecarts[:80],
            "sortie": "\n".join(obtenu)[-6000:], "complet": "\n".join(obtenu),
            "brut": sortie[-4000:] if statut != "ok" else ""}


def suites_disponibles() -> list:
    return sorted(f[:-3] for f in os.listdir(SUITES) if f.startswith(("t_", "reg_")) and f.endswith(".py"))


def lancer(noms=None, racine: str = RACINE, paralleles: int = 1, reprise: bool = False) -> dict:
    regles = catalogue()
    noms = noms or suites_disponibles()
    debut = time.time()
    resultats = []

    def afficher(res):
        print(f"  {'✓' if res['statut'] == 'ok' else '·' if res['statut'] == 'ignorée' else '✗'} {res['suite']:<20} "
              f"{res['statut']:<14} {res['duree_s']:>6.1f} s  {res['raison']}", flush=True)

    with ThreadPoolExecutor(max(1, paralleles)) as equipe:
        for res in equipe.map(lambda nom: lancer_suite(nom, regles.get(nom, {}), racine), noms):
            resultats.append(res)
            afficher(res)
    # Un ordinateur occupé peut ralentir une suite : elle a droit à un second essai, seule. Le rapport le dit.
    fin_reprises = time.monotonic() + REPRISES_MAX_S
    for i, res in enumerate(resultats):
        if reprise and res["statut"] == "échec" and time.monotonic() < fin_reprises:
            print(f"    second essai de {res['suite']}…", flush=True)
            second = lancer_suite(res["suite"], regles.get(res["suite"], {}), racine)
            if second["statut"] == "ok":
                resultats[i] = {**second, "raison": "réussie au second essai", "reprise": True, "premier_essai": res["ecarts"]}
                afficher(resultats[i])
    bilan = {s: sum(1 for r in resultats if r["statut"] == s) for s in ("ok", "échec", "ignorée", "sans_reference")}
    return {"bilan": bilan, "reussi": bilan["échec"] == 0 and bilan["sans_reference"] == 0,
            "duree_s": round(time.time() - debut, 1), "resultats": resultats, "python": sys.version.split()[0]}


def resume_github(resultat: dict):
    """Sur GitHub : le bilan de ce système en tête de la page des tests, sans ouvrir le journal."""
    chemin = os.environ.get("GITHUB_STEP_SUMMARY")
    if not chemin:
        return
    b, rates = resultat["bilan"], [r for r in resultat["resultats"] if r["statut"] in ("échec", "sans_reference")]
    lignes = [f"### {'✅' if resultat['reussi'] else '❌'} {os.environ.get('RUNNER_OS') or sys.platform} : {b['ok']} réussis, "
              f"{len(rates)} en échec, {b['ignorée']} ignorés", ""]
    lignes += [f"- `{r['suite']}` : {r['raison']}" for r in rates]
    with open(chemin, "a", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")


def main():
    for flux in (sys.stdout, sys.stderr):            # console Windows (cp1252) : « ✓ » ne doit pas faire planter le lanceur
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Tests de HAPPY")
    p.add_argument("suites", nargs="*")
    p.add_argument("--json", help="écrit le résultat détaillé dans ce fichier")
    p.add_argument("--maj-attendus", action="store_true", help="enregistre les sorties actuelles comme attendues")
    p.add_argument("--details", action="store_true", help="affiche le détail de chaque échec (toujours sur GitHub)")
    p.add_argument("--paralleles", type=int, default=1, help="nombre de suites lancées en même temps")
    p.add_argument("--reprise", action="store_true", help="une suite en échec est relancée seule une fois (toujours sur GitHub)")
    p.add_argument("--racine", default=RACINE, help="dossier du code à tester (une copie, par exemple)")
    a = p.parse_args()
    print(f"Tests de HAPPY ({a.racine})")
    resultat = lancer(a.suites or None, os.path.abspath(a.racine), a.paralleles,
                      (a.reprise or bool(os.environ.get("GITHUB_ACTIONS"))) and not a.maj_attendus)
    if a.maj_attendus:
        os.makedirs(ATTENDU, exist_ok=True)
        for r in resultat["resultats"]:
            if r["statut"] in ("ok", "sans_reference", "échec") and not r.get("brut", "").count("Traceback"):
                with open(os.path.join(ATTENDU, r["suite"] + ".txt"), "w", encoding="utf-8") as f:
                    f.write(r.get("complet", r["sortie"]) + "\n")       # en entier (avant : 6000 derniers caractères)
        print("Sorties attendues mises à jour.")
    for r in resultat["resultats"]:
        r.pop("complet", None)                       # le rapport JSON garde seulement la fin de la sortie
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=1)
    if a.details or os.environ.get("GITHUB_ACTIONS"):   # sur GitHub : le détail de chaque échec dans le journal
        for r in resultat["resultats"]:
            if r["statut"] not in ("échec", "sans_reference"):
                continue
            # Texte simple, sans groupes repliés : une copie du journal emporte tout le détail.
            print(f"\n--- détail {r['suite']} : {r.get('raison', '')}")
            print("\n".join((r.get("ecarts") or [])[:80]))
            brut = r.get("brut") or ""
            if "Traceback" in brut:
                print(brut[brut.rfind("Traceback"):][-2500:])
    resume_github(resultat)
    b = resultat["bilan"]
    print(f"\n{b['ok']} réussie(s), {b['échec']} en échec, {b['ignorée']} ignorée(s), "
          f"{b['sans_reference']} sans référence -- {resultat['duree_s']} s")
    sys.exit(0 if resultat["reussi"] else 1)


if __name__ == "__main__":
    main()
