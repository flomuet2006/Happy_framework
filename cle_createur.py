"""
OUTIL DU CRÉATEUR : clé qui réserve l'analyse du réseau au créateur de HAPPY.
==============================================================================
À lancer sur TON PC, dans le dossier des sources de HAPPY. Jamais inclus dans l'installeur.

    python cle_createur.py init      une seule fois : crée ta paire de clés.
                                     - la clé PRIVÉE va dans %USERPROFILE%\\.happy_createur\\cle_privee.pem,
                                       chiffrée par une phrase de passe que tu choisis : ne la donne JAMAIS,
                                       ne la mets jamais dans le dépôt ni dans un zip ;
                                     - la clé PUBLIQUE est écrite dans createur.pub (dossier des sources) :
                                       elle part dans l'installeur, elle sert seulement à vérifier.
    python cle_createur.py signer    sur le PC où tu utilises HAPPY (le tien) : écrit ~/.happy/createur.cle,
                                     liée à CE PC et à CE compte Windows. Profil : « principal » par défaut,
                                     ou --profil <id> (Réglages › Profils).
    python cle_createur.py voir      montre ce que contient la clé de ce PC et si HAPPY l'accepte.
    python cle_createur.py phrase    change la phrase de passe de la clé privée (la clé elle-même ne change pas).
    publier_github.py signe aussi chaque mise à jour avec cette clé (phrase de passe demandée) : les HAPPY installés
                                     refusent d'installer tout seuls un fichier qu'elle n'a pas signé.
    cle_createur.bat                 le plus simple : trouve ou crée la clé, signe ce PC, vérifie (= « assistant »).
    python cle_createur.py auto      ce que fait build_exe.bat : « init » au tout premier build du créateur, puis
                                     « signer » si la clé de ce PC manque ; rien du tout chez les autres.

Garde une copie de cle_privee.pem (clé USB, gestionnaire de mots de passe) : si tu la perds, il faudra refaire
« init », publier une nouvelle version de HAPPY avec le nouveau createur.pub, puis « signer » de nouveau.
"""
import argparse
import base64
import getpass
import json
import os
import re
import sys
import time

import happy_coffre
import happy_createur as C

ICI = os.path.dirname(os.path.abspath(__file__))
PRIVEE = os.path.join(os.path.expanduser("~"), ".happy_createur", "cle_privee.pem")
try:
    import happy_chemins
    DONNEES = happy_chemins.dossier_donnees()          # le MÊME dossier que HAPPY (~/.happy, ou ~/.jarvis pas encore renommé)
except ImportError:
    DONNEES = os.path.join(os.path.expanduser("~"), ".happy")


def _crypto():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return serialization, Ed25519PrivateKey
    except ImportError:
        sys.exit("Il faut le module cryptography : python -m pip install cryptography")


def _integrer(publique: bytes):
    """Écrit la clé PUBLIQUE dans happy_createur.py (CLE_PUBLIQUE_INTEGREE) : le .exe la contient alors toujours,
    même si createur.pub est oublié par le build ou par un nouveau zip. Rien de secret : elle sert seulement à vérifier."""
    chemin = os.path.join(ICI, "happy_createur.py")
    try:
        with open(chemin, encoding="utf-8") as f:
            texte = f.read()
    except OSError:
        return
    valeur = base64.b64encode(publique).decode()
    nouveau = re.sub(r'^CLE_PUBLIQUE_INTEGREE = ".*"$', f'CLE_PUBLIQUE_INTEGREE = "{valeur}"', texte, count=1, flags=re.M)
    if nouveau != texte:
        with open(chemin, "w", encoding="utf-8", newline="") as f:
            f.write(nouveau)
        print(f"Clé publique écrite dans happy_createur.py : le prochain build (.exe) la contiendra.")


def _ecrire_publique(publique: bytes, remplacer: bool = False):
    """createur.pub dans les sources (pour l'installeur), dans ~/.happy_createur et dans le dossier de données
    (copies qui survivent à un nouveau zip ou à un .exe sans le fichier), et dans le code lui-même."""
    texte = base64.b64encode(publique).decode() + "\n"
    for dossier in (ICI, C.dossier_createur(), DONNEES):
        chemin = os.path.join(dossier, C.FICHIER_PUBLIQUE)
        if os.path.exists(chemin) and not remplacer:
            continue
        os.makedirs(dossier, exist_ok=True)
        with open(chemin, "w", encoding="ascii") as f:
            f.write(texte)
    _integrer(publique)


def init(args):
    serialization, Ed25519PrivateKey = _crypto()
    if os.path.exists(PRIVEE) and not args.forcer:
        sys.exit(f"Une clé privée existe déjà ({PRIVEE}). --forcer pour la remplacer (les anciennes clés créateur ne marcheront plus).")
    phrase = getpass.getpass("Phrase de passe pour protéger ta clé privée (12 caractères ou plus) : ")
    if len(phrase) < 12 or phrase != getpass.getpass("Encore une fois : "):
        sys.exit("Phrase trop courte ou différente : rien n'a été créé.")
    privee = Ed25519PrivateKey.generate()
    os.makedirs(os.path.dirname(PRIVEE), exist_ok=True)
    with open(PRIVEE, "wb") as f:
        f.write(privee.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.BestAvailableEncryption(phrase.encode("utf-8"))))
    publique = privee.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    _ecrire_publique(publique, remplacer=True)
    print(f"Clé privée : {PRIVEE} (garde-la secrète, fais-en une copie de secours)")
    print(f"Clé publique : {os.path.join(ICI, C.FICHIER_PUBLIQUE)} (à publier avec HAPPY)")
    print("Ensuite : python cle_createur.py signer (build_exe.bat le fait tout seul)")


def signer(args):
    serialization, _ = _crypto()
    if not os.path.exists(PRIVEE):
        sys.exit("Pas de clé privée : lance d'abord « python cle_createur.py init ».")
    with open(PRIVEE, "rb") as f:
        try:
            privee = serialization.load_pem_private_key(f.read(), getpass.getpass("Phrase de passe de ta clé privée : ").encode("utf-8"))
        except (ValueError, TypeError):
            sys.exit("Phrase de passe incorrecte.")
    c = C.charge_utile(args.profil, time.time())
    if not c["machine"]:
        sys.exit("Identifiant de ce PC introuvable.")
    contenu = {"cle": c, "signature": base64.b64encode(privee.sign(C.octets_signes(c))).decode()}
    publique = privee.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    profil, raison = C.verifier_cle(contenu, publique)
    if not profil:
        sys.exit("La clé produite ne se vérifie pas : " + raison)
    actuelle = C.cle_publique()
    if actuelle and publique != actuelle:
        print("Attention : la clé publique de cette copie de HAPPY ne correspond pas à ta clé privée : "
              "je la remplace par la bonne (relance ensuite le build pour le .exe).")
    _ecrire_publique(publique, remplacer=True)       # partout : sources, code, ~/.happy_createur, dossier de données
    os.makedirs(DONNEES, exist_ok=True)
    with open(os.path.join(DONNEES, C.FICHIER_CLE), "w", encoding="utf-8") as f:
        json.dump(contenu, f, indent=1)
    print(f"Clé créateur écrite : {os.path.join(DONNEES, C.FICHIER_CLE)} (PC {c['machine'][:8]}…, compte {c['compte']}, profil {c['profil']}).")
    print("Dans HAPPY : « apprends mon visage » sur ce profil ; ensuite, HAPPY t'ouvre l'analyse quand il te reconnaît à l'ouverture.")


def signer_maj(version: str, fichier: str, sha256: str) -> dict:
    """Signe un installeur (appelé par publier_github.py). La phrase de passe est demandée à chaque publication."""
    serialization, _ = _crypto()
    if not os.path.exists(PRIVEE):
        sys.exit(f"[ERREUR] Ta clé privée n'est pas sur ce PC ({PRIVEE}) : copie-la depuis ta sauvegarde, ou publie depuis ton autre PC.")
    with open(PRIVEE, "rb") as f:
        try:
            privee = serialization.load_pem_private_key(f.read(), getpass.getpass("  Phrase de passe de ta clé créateur (pour signer) : ").encode("utf-8"))
        except (ValueError, TypeError):
            sys.exit("[ERREUR] Phrase de passe incorrecte : rien n'a été publié.")
    publique = privee.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    contenu = {"version": version, "fichier": fichier, "sha256": sha256.lower(),
               "signature": base64.b64encode(privee.sign(C.octets_maj(version, fichier, sha256))).decode()}
    attendue = C.cle_programme(ICI)
    if publique != attendue:
        sys.exit("[ERREUR] Ce HAPPY ne contient pas la clé publique qui correspond à ta clé privée : les HAPPY installés refuseraient "
                 "la mise à jour suivante. Lance cle_createur.bat, refais build_web.bat, puis republie.")
    if C.verifier_maj(contenu, version, fichier, publique) != sha256.lower():
        sys.exit("[ERREUR] La signature ne se vérifie pas : rien n'a été publié.")
    return contenu


def integrer(_args=None):
    """Sans phrase de passe : si la clé créateur de ce PC est valable, met la clé publique qui la vérifie dans le
    code (happy_createur.py) et dans createur.pub, pour que le .exe la contienne. Appelé par build_web.bat."""
    if not C.lire(DONNEES)[0]:
        return
    pub = C.cle_publique()
    if pub and C._decoder_publique(C.CLE_PUBLIQUE_INTEGREE) != pub:
        _ecrire_publique(pub, remplacer=True)


def auto(_args):
    """Appelé par build_exe.bat. Sur le PC du créateur : crée la paire de clés au tout premier build, puis la clé de
    ce PC si elle manque. Ailleurs (sources récupérées avec un createur.pub déjà fait) : ne fait RIEN et ne dit rien."""
    if os.path.exists(PRIVEE):
        if not C.lire(DONNEES)[0]:
            print("Cle createur de ce PC ...")
            signer(argparse.Namespace(profil="principal"))
        integrer()
        return
    if os.path.exists(os.path.join(ICI, C.FICHIER_PUBLIQUE)) or C._decoder_publique(C.CLE_PUBLIQUE_INTEGREE):
        # sources d'un AUTRE créateur (clé publique déjà dans le code ou à côté) : on ne crée jamais de clé ici,
        # sinon celui qui compile ces sources deviendrait « créateur » à la place du vrai
        if not C.lire(DONNEES)[0]:
            print("[Info] Pas de cle createur sur ce PC (la cle privee est sur un autre PC). "
                  "Si c'est ton PC de createur : double-clique cle_createur.bat.")
        return
    print("Premier build du createur : creation de ta cle (une seule fois).")
    init(argparse.Namespace(forcer=False))
    signer(argparse.Namespace(profil="principal"))


def phrase(_args):
    """Change la phrase de passe de la clé privée, SANS changer la clé (createur.pub et createur.cle restent valables)."""
    serialization, _ = _crypto()
    if not os.path.exists(PRIVEE):
        sys.exit("Pas de clé privée sur ce PC.")
    with open(PRIVEE, "rb") as f:
        try:
            privee = serialization.load_pem_private_key(f.read(), getpass.getpass("Phrase de passe ACTUELLE : ").encode("utf-8"))
        except (ValueError, TypeError):
            sys.exit("Phrase de passe incorrecte : rien n'a changé.")
    nouvelle = getpass.getpass("NOUVELLE phrase de passe (12 caractères ou plus) : ")
    if len(nouvelle) < 12 or nouvelle != getpass.getpass("Encore une fois : "):
        sys.exit("Phrase trop courte ou différente : rien n'a changé.")
    tmp = PRIVEE + ".tmp"
    with open(tmp, "wb") as f:
        f.write(privee.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.BestAvailableEncryption(nouvelle.encode("utf-8"))))
    os.replace(tmp, PRIVEE)
    print("Phrase de passe changée. Ta clé reste la même : rien à refaire dans HAPPY.")
    print("Si tu avais une copie de secours de cle_privee.pem, remplace-la par le nouveau fichier.")


def telephone(_args):
    """Ouvert par HAPPY après « prépare la signature » : ta phrase de passe, une fois, et ton téléphone pourra signer avec Face ID."""
    import happy_signature
    serialization, _ = _crypto()
    if not os.path.exists(PRIVEE):
        sys.exit("Pas de clé privée sur ce PC.")
    print("Signer les installeurs de HAPPY avec ton téléphone. Ta phrase de passe ne sort pas de cette fenêtre.")
    for reste in (2, 1, 0):
        with open(PRIVEE, "rb") as f:
            try:
                privee = serialization.load_pem_private_key(f.read(), getpass.getpass("Phrase de passe de ta clé créateur : ").encode("utf-8"))
                break
            except (ValueError, TypeError):
                print("Phrase de passe incorrecte." + (f" Encore {reste} essai(s)." if reste else " Rien n'a changé."))
    else:
        return
    try:
        happy_signature.ranger_cle(privee.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()))
    except ValueError as e:
        sys.exit(f"Rien n'a changé : {e}.")
    print("C'est prêt : au prochain installeur, ton téléphone te demandera ton visage.")
    print("Pour l'enlever : dis « retire la signature » dans l'appli HAPPY.")
    input("Appuie sur Entrée pour fermer. ")


def _visages() -> dict:
    """Les visages enregistrés dans HAPPY, {profil: …} (fichier chiffré par ton compte Windows depuis la 10.1)."""
    try:
        d = happy_coffre.lire_json(os.path.join(DONNEES, "visages.json"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def voir(_args):
    print("\n".join(C.diagnostic(DONNEES)))
    profil, raison = C.lire(DONNEES)
    if not profil:
        return
    # le visage qui ouvre l'accès doit être enregistré sur CE profil
    visages = _visages()
    try:
        with open(os.path.join(DONNEES, "profils.json"), encoding="utf-8") as f:
            noms = {p["id"]: p.get("prenom") or p.get("nom") or p["id"] for p in json.load(f).get("liste", []) if isinstance(p, dict) and p.get("id")}
    except (OSError, ValueError, AttributeError):
        noms = {}
    noms.setdefault("principal", "Principal")
    if profil in visages:
        print(f"Visage enregistré sur ce profil : oui. À l'ouverture de HAPPY, ton visage + Windows Hello ouvrent l'accès.")
    else:
        autres = ", ".join(f"« {noms.get(k, k)} » (id {k})" for k in visages) or "aucun"
        print(f"ATTENTION : aucun visage n'est enregistré sur le profil « {noms.get(profil, profil)} » lié à la clé.")
        print(f"Visages enregistrés : {autres}.")
        if visages:
            k = next(iter(visages))
            print(f"Pour lier la clé à ton profil : python cle_createur.py signer --profil {k}")
        else:
            print("Configure ton visage dans HAPPY (Réglages › Profils) sur ce profil.")


def _profil_du_visage():
    """Profil à lier à la clé : celui qui porte ton visage s'il n'y en a qu'un, sinon on demande."""
    visages = list(_visages())
    if not visages or "principal" in visages and len(visages) == 1:
        return "principal"
    if len(visages) == 1:
        print(f"Ton visage est enregistré sur le profil {visages[0]} : la clé sera liée à ce profil.")
        return visages[0]
    for n, k in enumerate(visages, 1):
        print(f"  {n}. {k}")
    while True:
        r = input("Plusieurs visages enregistrés : numéro du TIEN ? ").strip()
        if r.isdigit() and 1 <= int(r) <= len(visages):
            return visages[int(r) - 1]


def _ouvrir_dossier(chemin):
    os.makedirs(chemin, exist_ok=True)
    try:
        import happy_os                        # Windows : l'Explorateur ; macOS : le Finder ; Linux : xdg-open
        happy_os.ouvrir(chemin)
    except (AttributeError, OSError):
        pass


def assistant(_args):
    """Ce que fait cle_createur.bat : tout, dans l'ordre, sans avoir à connaître les commandes."""
    print("=== Clé créateur de HAPPY ===\n")
    pub = os.path.exists(os.path.join(ICI, C.FICHIER_PUBLIQUE))
    if not os.path.exists(PRIVEE):
        print(f"Pas de clé privée sur ce PC ({PRIVEE}).")
        if pub:
            print("Mais createur.pub existe : la clé a été créée sur un autre PC (là où tu as fait le premier build).\n")
        print("  1. Je copie cle_privee.pem depuis mon autre PC (recommandé : la clé reste la même partout)")
        print("  2. Créer une NOUVELLE clé ici (l'ancienne ne marchera plus : il faudra refaire le build")
        print("     et copier la nouvelle clé sur l'autre PC)")
        print("  3. Quitter")
        choix = ""
        while choix not in ("1", "2", "3"):
            choix = input("Ton choix (1, 2 ou 3) : ").strip()
        if choix == "3":
            return
        if choix == "1":
            print(f"\nSur l'autre PC, prends %USERPROFILE%\\.happy_createur\\cle_privee.pem (clé USB ou OneDrive perso).")
            print(f"Colle-le dans le dossier qui vient de s'ouvrir : {os.path.dirname(PRIVEE)}")
            _ouvrir_dossier(os.path.dirname(PRIVEE))
            while not os.path.exists(PRIVEE):
                if input("Appuie sur Entrée quand c'est fait (q pour quitter) : ").strip().lower() == "q":
                    return
                if not os.path.exists(PRIVEE):
                    print("Je ne vois toujours pas cle_privee.pem dans ce dossier (vérifie le nom exact).")
        else:
            init(argparse.Namespace(forcer=False))
            print("\nIMPORTANT : relance build_exe.bat pour que HAPPY contienne la nouvelle clé publique.")
    profil, _ = C.lire(DONNEES)
    if profil:
        print(f"\nLa clé de ce PC est déjà valable (profil {profil}).")
    else:
        print("\nSignature de la clé de ce PC.")
        signer(argparse.Namespace(profil=_profil_du_visage()))
    integrer()
    print("\n--- Vérification ---")
    voir(None)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Clé créateur de HAPPY (analyse du réseau).")
    s = p.add_subparsers(dest="action", required=True)
    i = s.add_parser("init"); i.add_argument("--forcer", action="store_true"); i.set_defaults(f=init)
    g = s.add_parser("signer"); g.add_argument("--profil", default="principal"); g.set_defaults(f=signer)
    v = s.add_parser("voir"); v.set_defaults(f=voir)
    u = s.add_parser("auto"); u.set_defaults(f=auto)
    ph = s.add_parser("phrase"); ph.set_defaults(f=phrase)
    s.add_parser("telephone").set_defaults(f=telephone)
    s.add_parser("assistant").set_defaults(f=assistant)
    s.add_parser("integrer").set_defaults(f=integrer)
    a = p.parse_args()
    a.f(a)
