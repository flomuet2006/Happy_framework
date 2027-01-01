"""
HAPPY -- LA FIN DE « PUBLIE L'INSTALLATEUR » (lancé par publier_tout.bat, ouvert par HAPPY une fois le code fusionné)

    python publier_tout.py verifier     le code en ligne est-il bien celui de ce dossier ? (avant de passer 15 minutes à fabriquer)
    python publier_tout.py fabriquer    demande l'installeur à GitHub (publier_windows.py) ; s'il n'y arrive pas, ferme HAPPY pour que ce
                                        PC le fabrique.  Code 0 : à fabriquer ici ; 10 : prêt ; 1 : arrêt
    python publier_tout.py publier      ton « o », ta phrase de passe, la mise en ligne, puis HAPPY se rouvre

Arrêté en route ? Relance publier_tout.bat, ou dis à HAPPY « reprends la publication » : ce qui est déjà fait n'est pas refait.
Ta phrase de passe n'est lue que par cle_createur.py, dans cette fenêtre. Elle n'est ni affichée, ni enregistrée.
Si tu l'as préparé, ton téléphone signe à sa place, avec Face ID (happy_signature.py).
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

import happy_chemins
import publier_github as P
import publier_windows as W

DEJA_PRET = 10
ESSAIS_PHRASE = 3
DELAI_FERMETURE_S = 10
OUVERTURE_S = 120


def _chemin(*noms) -> str:
    return os.path.join(happy_chemins.dossier_donnees(), *noms)


def etat() -> dict:
    try:
        with open(_chemin("github", "publication.json"), encoding="utf-8") as f:
            e = json.load(f)
    except (OSError, ValueError):
        e = {}
    if e.get("etape") != "fabrication":
        raise SystemExit("[ERREUR] Aucune publication n'en est à cette étape. Dis à HAPPY « publie l'installateur ».")
    if P.version() != e["version"]:
        raise SystemExit(f"[ERREUR] La publication en cours est la {e['version']}, mais ce dossier est en {P.version()}. "
                         "Dis à HAPPY « arrête la publication », puis « publie l'installateur ».")
    return e


def noter(**infos):
    chemin = _chemin("github", "publication.json")
    e = {**etat(), **infos, "t": time.time()}
    with open(chemin + ".nouveau", "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)
    os.replace(chemin + ".nouveau", chemin)


def empreinte_sources() -> str:
    """Tout ce qui entre dans l'installeur : s'il change, l'installeur est à refaire."""
    h = hashlib.sha256()
    for nom in sorted(n for n in P.fichiers_appli() if not n.endswith((".bak", ".pyc"))):
        h.update(f"{nom}\0{P.sha256(os.path.join(P.ICI, *nom.split('/')))}\n".encode("utf-8"))
    return h.hexdigest()


def installeur_pret(e: dict) -> bool:
    return bool(e.get("installeur")) and os.path.isfile(P.INSTALLEUR) and e.get("sources") == empreinte_sources() \
        and e["installeur"] == P.sha256(P.INSTALLEUR)


# ------------------------------------------------------------ fermer HAPPY, le rouvrir
def _appel(d: dict, chemin: str, corps=None):
    r = urllib.request.Request(f"http://127.0.0.1:{int(d['port'])}/api/{chemin}", data=None if corps is None else json.dumps(corps).encode(),
                               method="GET" if corps is None else "POST",
                               headers={"X-Jarvis-Token": str(d["jeton"]), "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=5) as rep:
        return rep.read()


def happy_ouvert():
    """Ce qu'il faut pour lui parler, ou None. Il doit répondre : un vieux fichier oublié ne compte pas."""
    try:
        with open(_chemin("instance.json"), encoding="utf-8") as f:
            d = json.load(f)
        _appel(d, "etat")
        return d
    except (OSError, ValueError, KeyError):
        return None


def fermer_happy() -> bool:
    d = happy_ouvert()
    if not d:
        return False
    print(f"\n  HAPPY se ferme dans {DELAI_FERMETURE_S} secondes, le temps de fabriquer l'installeur. Il se rouvrira tout seul.")
    time.sleep(DELAI_FERMETURE_S)
    try:
        _appel(d, "quitter", {})
    except (OSError, ValueError):
        pass
    fin = time.time() + 25
    while happy_ouvert():
        if time.time() > fin:
            input("  HAPPY ne se ferme pas : quitte-le (clic droit sur son icône, près de l'horloge), puis appuie sur Entrée. ")
            fin = time.time() + 25
        time.sleep(1)
    time.sleep(4)                                    # Windows libère les fichiers de .venv un peu après
    return True


def rouvrir_happy():
    pythonw = os.path.join(P.ICI, ".venv", "Scripts", "pythonw.exe")
    if happy_ouvert() or not os.path.isfile(pythonw):
        return
    subprocess.Popen([pythonw, os.path.join(P.ICI, "Lancer_HAPPY_Web.pyw")], cwd=P.ICI, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))


# ------------------------------------------------------------ les trois étapes
def verifier() -> int:
    e = etat()
    print(f"\n  Publication de HAPPY {e['version']}\n  1. Le code en ligne est-il celui de ce dossier ?")
    P.pret(e["version"])
    print("     Oui.")
    return 0


def fabriquer() -> int:
    e = etat()
    if installeur_pret(e):
        print("  2. L'installeur de cette version est déjà fabriqué.")
        return DEJA_PRET
    print("  2. Fabrication de l'installeur (plusieurs minutes, tu n'as rien à faire).")
    sources = empreinte_sources()
    noter(installeur="", sources=sources, debut=time.time())
    try:
        W.par_github(e, sources, noter)
        noter(installeur=P.sha256(P.INSTALLEUR))
        print("     Installeur fabriqué par GitHub, téléchargé et vérifié.")
        return DEJA_PRET
    except (Exception, SystemExit) as ex:            # l'aide de GitHub ne doit jamais empêcher de publier
        print(f"     Sans l'aide de GitHub cette fois : {ex}\n     Ce PC fabrique l'installeur lui-même.")
    noter(debut=time.time())
    fermer_happy()
    return 0


def signature_du_telephone(version: str):
    """La signature donnée avec Face ID ; None : à toi de taper ta phrase ici ; False : tu as dit non."""
    import happy_signature
    if not happy_signature.prete():
        return None
    rouvrir_happy()                                  # fabriqué sur ce PC : HAPPY était fermé, et c'est lui qui parle au téléphone
    fin = time.time() + OUVERTURE_S
    while not (d := happy_ouvert()) and time.time() < fin:
        time.sleep(2)
    ident = ""
    try:
        import msvcrt
    except ImportError:
        msvcrt = None
    while d:
        try:
            r = json.loads(_appel(d, "signature", {"id": ident} if ident else {"version": version}))
        except (OSError, ValueError):                # HAPPY est occupé, ou redémarre
            r, d = {"etat": "absent"}, happy_ouvert() or d
        if r["etat"] == "signe":
            print("     Signé depuis ton téléphone.")
            return r["signature"]
        if r["etat"] == "refuse":
            return False
        if r["etat"] == "non":
            return None
        if r["etat"] == "attente" and not ident:
            ident = r["id"]
            print("     Ton téléphone te demande ton visage. Pour taper ta phrase de passe ici à la place, appuie sur Entrée.")
        elif r["etat"] == "inconnu":                 # HAPPY a redémarré, ou la question a trop attendu : on la repose
            ident = ""
        if msvcrt and msvcrt.kbhit() and msvcrt.getwch() in "\r\n":
            try:
                _appel(d, "signature", {"oublier": ident or "-"})
            except OSError:
                pass
            return None
        time.sleep(2)
    return None


def publier() -> int:
    e = etat()
    if not installeur_pret(e):
        if not os.path.isfile(P.INSTALLEUR) or os.path.getmtime(P.INSTALLEUR) < e.get("debut", time.time()):
            raise SystemExit("[ERREUR] L'installeur n'a pas été fabriqué : lis les messages au-dessus. Rien n'a été publié.")
        if e.get("sources") != empreinte_sources():
            raise SystemExit("[ERREUR] Le code a changé pendant la fabrication : l'installeur est à refaire. Rien n'a été publié.")
        noter(installeur=P.sha256(P.INSTALLEUR))
    print("  3. Mise en ligne sur GitHub.")
    signature = signature_du_telephone(e["version"])
    if signature is False:
        print("  Tu as dit non sur ton téléphone. Rien n'a été publié.")
        return 1
    code, accord = 1, []
    for essai in range(1, ESSAIS_PHRASE + 1):
        try:
            code = P.main(["--oui"], signature=signature) if signature else P.main(accord)
            break
        except SystemExit as ex:
            if "Phrase de passe incorrecte" not in str(ex) or essai == ESSAIS_PHRASE:
                raise
            print(f"\n  Phrase de passe incorrecte, rien n'est parti. Essai {essai + 1} sur {ESSAIS_PHRASE}.")
            accord = ["--oui"]                       # tu viens de dire « o » pour cette publication
    if code == 0:
        noter(etape="fini")
        try:
            import changer_version
            changer_version.sauver_snapshot(e["version"])      # point de comparaison de la prochaine description
        except Exception as ex:
            print(f"  [Info] Photo des sources non gardée ({ex}).")
    return code


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    etapes = {"verifier": verifier, "fabriquer": fabriquer, "publier": publier, "rouvrir": lambda: rouvrir_happy() or 0}
    if len(argv) != 1 or argv[0] not in etapes:
        print(__doc__)
        return 1
    return etapes[argv[0]]()


if __name__ == "__main__":
    sys.exit(main())
