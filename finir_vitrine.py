"""
FINIR LA VITRINE GITHUB DE HAPPY (à lancer avec finir_vitrine.bat)

    python finir_vitrine.py               montre ce qui changerait, sans rien modifier
    python finir_vitrine.py --appliquer   montre, demande « oui », puis applique
    python finir_vitrine.py --annuler     remet les textes, les descriptions et la demande n°3 comme avant

Sur happy_release : README anglais et français, page d'accueil, page de confidentialité, version.json, description, sujets,
et fermeture de la vieille demande n°3. Sur Happy_framework : les deux README, la description et les sujets.
Aucun code, aucune version publiée et aucun installeur n'est touché. Un fichier modifié en ligne entre-temps n'est pas écrasé.
Utilise GitHub CLI (« gh »), comme ranger_releases.py : aucun mot de passe ni jeton n'est écrit ici.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
SAUVEGARDE = os.path.join(ICI, "vitrine_avant.json")
COMPTE = "flomuet2006"
VIEILLE_DEMANDE = 3
DEPOTS = {
    "happy_release": {
        "description": "Windows installers and updates for HAPPY, a personal AI assistant in French. In active development.",
        "homepage": f"https://github.com/{COMPTE}/Happy_framework",
        "sujets": ["ai-assistant", "personal-assistant", "windows", "french", "installer"],
        "message": "Présente le dépôt comme le canal de téléchargement de HAPPY",
    },
    "Happy_framework": {
        "description": "HAPPY: a personal AI assistant for Windows, in French. Voice, memory, PC control and multi-step plans. "
                       "Nothing irreversible without your yes. In active development. AGPL-3.0.",
        "homepage": f"https://github.com/{COMPTE}/happy_release/releases/latest",
        "sujets": ["ai-assistant", "voice-assistant", "python", "windows", "french", "pywebview"],
        "message": "README : liens vers happy_release, écart possible entre le code et l'installeur",
    },
}
# Empreintes des versions que ces fichiers remplacent. Toute autre version en ligne est laissée telle quelle.
CONNUES = {'Happy_framework': {'README.fr.md': ['5b32536e46b0f96e054bf8f12315de6e4aa917fe'],
                     'README.md': ['c34b5dbf27505526bbfffbede76a8563bebeec00']},
 'happy_release': {'README.fr.md': ['5283890b4309cb8a23610463fe821c150bb033fc', 'fd49cddaf49e8849d8925762e61ae4b226819508'],
                   'README.md': ['6b1faad49d780a5c2b5d24e83adad33f8a6e248f', 'c29157f7a593d48fd7c0ab80d2a18bb1737e8a37'],
                   'confidentialite.html': ['730d00b0d13f3c87820e42bb42ee6f880b251b5a',
                                            '42df164eacf80f58a3d93228aa77e31b4c0878bc'],
                   'index.html': ['c200a03c03df29dfd6d14270a856a02f87b43e1c', 'fcfef8517e4687ddc1bebed23c36e247dd18d18f'],
                   'version.json': ['48e042b5418a7bee78be197ca16f95dd29e52579']}}


def gh(*args, entree=None):
    try:
        r = subprocess.run(["gh", *args], input=entree, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise SystemExit("[ERREUR] GitHub CLI est absent : installe-le avec « winget install GitHub.cli ».")
    if r.returncode != 0:
        detail = (r.stderr or r.stdout).strip()[-300:]
        conseil = ""
        if re.search(r"gh auth login|HTTP 401", detail):
            conseil = "\nTu n'es pas connecté à GitHub : lance « gh auth login », puis recommence."
        elif re.search(r"HTTP 40[34]", detail):
            conseil = "\nLe compte connecté n'a pas le droit de modifier ce dépôt : vérifie-le avec « gh auth status »."
        raise SystemExit(f"[ERREUR] gh {' '.join(args[:4])} : {detail}{conseil}\nEnvoie cette capture à Claude si ça se répète.")
    return r.stdout


def lire(chemin):
    return json.loads(gh("api", chemin))


def ecrire(methode, chemin, **champs):
    return json.loads(gh("api", "-X", methode, chemin, "--input", "-", entree=json.dumps(champs)) or "{}")


def empreinte(octets):
    """La même empreinte que Git."""
    return hashlib.sha1(b"blob %d\0" % len(octets) + octets).hexdigest()


def dit_oui(question):
    return input(f"\n{question} (oui/non) ").strip().lower() in ("oui", "o")


def examiner(nom):
    """Ce qui est en ligne, et ce qui doit changer. GitHub redirige les lectures d'un dépôt renommé, mais pas les
    écritures : on utilise toujours son vrai nom actuel."""
    voulu, infos = DEPOTS[nom], lire(f"repos/{COMPTE}/{nom}")
    depot, branche = infos["full_name"], infos["default_branch"]
    tete = lire(f"repos/{depot}/git/ref/heads/{branche}")["object"]["sha"]
    arbre = lire(f"repos/{depot}/git/commits/{tete}")["tree"]["sha"]
    en_ligne = {e["path"]: e["sha"] for e in lire(f"repos/{depot}/git/trees/{arbre}")["tree"] if e["type"] == "blob"}
    fichiers, laisses = {}, []
    dossier = os.path.join(ICI, "fichiers", nom)
    for f in sorted(os.listdir(dossier)):
        with open(os.path.join(dossier, f), "rb") as h:
            octets = h.read().replace(b"\r\n", b"\n")
        if en_ligne.get(f) == empreinte(octets):
            continue
        if f in en_ligne and en_ligne[f] not in CONNUES[nom].get(f, []):
            laisses.append(f)
        else:
            fichiers[f] = octets.decode("utf-8")
    champs = {c: voulu[c] for c in ("description", "homepage") if (infos.get(c) or "") != voulu[c]}
    sujets = voulu["sujets"] if sorted(infos.get("topics") or []) != sorted(voulu["sujets"]) else None
    demande = None
    if nom == "happy_release":
        d = lire(f"repos/{depot}/pulls/{VIEILLE_DEMANDE}")
        demande = d["title"] if d["state"] == "open" else None
    return {"nom": nom, "depot": depot, "branche": branche, "tete": tete, "arbre": arbre, "fichiers": fichiers, "laisses": laisses,
            "champs": champs, "sujets": sujets, "demande": demande,
            "avant": {"depot": depot, "branche": branche, "fichiers": {f: en_ligne.get(f) for f in fichiers},
                      "description": infos.get("description") or "", "homepage": infos.get("homepage") or "",
                      "sujets": infos.get("topics") or [], "demande": bool(demande)}}


def montrer(e):
    print(f"\n{e['depot']}")
    for f in e["fichiers"]:
        print(f"  {'remplace' if e['avant']['fichiers'][f] else 'ajoute  '}  {f}")
    for f in e["laisses"]:
        print(f"  [LAISSÉ]  {f} : il a été modifié en ligne depuis, je n'y touche pas")
    if "description" in e["champs"]:
        print(f"  description : {e['avant']['description'] or '(vide)'}\n           -> {e['champs']['description']}")
    if "homepage" in e["champs"]:
        print(f"  site        : {e['avant']['homepage'] or '(vide)'} -> {e['champs']['homepage']}")
    if e["sujets"]:
        print(f"  sujets      : {', '.join(e['avant']['sujets']) or '(aucun)'}\n           -> {', '.join(e['sujets'])}")
    if e["demande"]:
        print(f"  ferme la demande n°{VIEILLE_DEMANDE}, sans la fusionner : {e['demande']}")
    if not (e["fichiers"] or e["champs"] or e["sujets"] or e["demande"]):
        print("  rien à changer")


def envoyer(depot, branche, elements, message):
    """Un seul commit pour tous les fichiers. Sans « force » : si quelqu'un a publié entre-temps, GitHub refuse."""
    tete = lire(f"repos/{depot}/git/ref/heads/{branche}")["object"]["sha"]
    base = lire(f"repos/{depot}/git/commits/{tete}")["tree"]["sha"]
    arbre = ecrire("POST", f"repos/{depot}/git/trees", base_tree=base, tree=elements)["sha"]
    commit = ecrire("POST", f"repos/{depot}/git/commits", message=message, tree=arbre, parents=[tete])["sha"]
    ecrire("PATCH", f"repos/{depot}/git/refs/heads/{branche}", sha=commit, force=False)


def appliquer(etats):
    if not os.path.exists(SAUVEGARDE):          # la toute première photo reste la référence pour --annuler
        with open(SAUVEGARDE, "w", encoding="utf-8") as f:
            json.dump([e["avant"] for e in etats], f, ensure_ascii=False, indent=1)
    for e in etats:
        depot = e["depot"]
        if e["fichiers"]:
            envoyer(depot, e["branche"], [{"path": f, "mode": "100644", "type": "blob", "content": t}
                                          for f, t in e["fichiers"].items()], DEPOTS[e["nom"]]["message"])
        if e["champs"]:
            ecrire("PATCH", f"repos/{depot}", **e["champs"])
        if e["sujets"]:
            ecrire("PUT", f"repos/{depot}/topics", names=e["sujets"])
        if e["demande"]:
            ecrire("PATCH", f"repos/{depot}/pulls/{VIEILLE_DEMANDE}", state="closed")
        print(f"[OK] {depot}")


def annuler():
    if not os.path.exists(SAUVEGARDE):
        raise SystemExit("Aucune sauvegarde (vitrine_avant.json) à côté de ce fichier.")
    with open(SAUVEGARDE, encoding="utf-8") as f:
        avant = json.load(f)
    if not dit_oui("Remettre les deux dépôts comme avant ?"):
        print("Rien n'a été modifié.")
        return
    for a in avant:
        if a["fichiers"]:
            envoyer(a["depot"], a["branche"], [{"path": f, "mode": "100644", "type": "blob", "sha": s}
                                               for f, s in a["fichiers"].items()], "Remet la présentation précédente")
        ecrire("PATCH", f"repos/{a['depot']}", description=a["description"], homepage=a["homepage"])
        ecrire("PUT", f"repos/{a['depot']}/topics", names=a["sujets"])
        if a["demande"]:
            ecrire("PATCH", f"repos/{a['depot']}/pulls/{VIEILLE_DEMANDE}", state="open")
        print(f"[OK] {a['depot']} est comme avant.")


def main():
    a = argparse.ArgumentParser(description="Finit la vitrine GitHub de HAPPY.")
    a.add_argument("--appliquer", action="store_true")
    a.add_argument("--annuler", action="store_true")
    o = a.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if o.annuler:
        return annuler()
    etats = [examiner(n) for n in DEPOTS]
    for e in etats:
        montrer(e)
    if not any(e["fichiers"] or e["champs"] or e["sujets"] or e["demande"] for e in etats):
        print("\nTout est déjà en place.")
    elif not o.appliquer:
        print("\nRien n'a été modifié : c'était un aperçu.")
    elif not dit_oui("Appliquer ?"):
        print("Rien n'a été modifié.")
    else:
        appliquer(etats)
        restent = [e for e in map(examiner, DEPOTS) if e["fichiers"] or e["champs"] or e["sujets"] or e["demande"]]
        if restent:
            print("\n[ATTENTION] GitHub n'affiche pas encore tout. Relance ce fichier dans une minute : il ne refera que ce qui manque.")
        else:
            print("\n[OK] La vitrine est à jour sur les deux dépôts.")


if __name__ == "__main__":
    main()
