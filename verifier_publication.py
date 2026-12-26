"""
HAPPY -- VÉRIFIER AVANT DE PUBLIER (une seule version du projet depuis la 7.0)

    python verifier_publication.py          # -> ..\\HAPPY_<version>.zip, prêt à publier sur GitHub

Depuis la 7.0 il n'y a plus d'« édition » séparée : ce dossier EST ce qui est publié. Ce script ne fabrique donc plus
de seconde version ; il vérifie que le projet peut être publié tel quel, puis l'emballe :
    * aucun secret ni donnée personnelle (clés, jetons, adresse mail, nom de compte, chemin de ton dossier Windows),
      aucune trace de l'ancien Labo ni balise <PRIVE> ;
    * tout le code compile, et les tests passent sur la copie exacte de ce qui sera publié ;
    * l'historique git n'est PAS publié (il contient l'histoire du Labo) : seule la photo actuelle des fichiers l'est.
Tes fichiers personnels (idées, recette, fiche portfolio, historique du Labo) sont dans ..\\HAPPY_perso, jamais publié.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ICI = os.path.dirname(os.path.abspath(__file__))
EXCLUS_DOSSIERS = {".git", ".venv", "venv", "build", "dist", "installateur", "__pycache__", "node_modules", ".idea", ".vscode"}
EXCLUS_FICHIERS = {"google_acces.json"}        # va dans l'installeur (build_web.bat), jamais dans le code publié
EXCLUS_EXTENSIONS = {".7z", ".zip", ".pyc", ".log"}
TEXTE = {".py", ".pyw", ".js", ".css", ".html", ".bat", ".md", ".txt", ".json", ".iss", ".spec", ".webmanifest"}

FUITES = [
    (r"\bevo[./\\](?!lution)", "référence au dossier evo/"),
    (r"_moteur_evo|evo\.session|evo\.gardien", "moteur d'auto-amélioration"),
    (r"\bLabo\b|\bLABO\b|data-page=\"labo\"|/api/labo", "page Labo"),
    (r"Self-Evolution|arret_urgence|bac_a_sable|\bgardien\b", "moteur d'auto-amélioration"),
    (r"<PRIVE/?>|</PRIVE>", "balise <PRIVE> restée"),
    (r"\bgsk_[A-Za-z0-9]{20,}", "clé Groq"),
    (r"\btvly-[A-Za-z0-9-]{10,}", "clé Tavily"),
    (r"\b\d{6,}:[A-Za-z0-9_-]{30,}\b", "jeton de bot Telegram"),
    (r"GOCSPX-[A-Za-z0-9_-]{10,}", "secret Google"),
    (r"AIza[0-9A-Za-z_-]{30,}|\bAQ\.[0-9A-Za-z_-]{30,}", "clé Google"),
    (r"\b(?!(?:toi|moi|exemple|example|test|jarvis|paul|prenom\.nom)@)[\w.+-]+@gmail\.com", "adresse Gmail"),
    (r"muetf|florianmuet", "nom de ton compte"),
    (r"[A-Za-z]:\\\\?Users\\\\?(?!TonNom|<)[A-Za-z]", "chemin d'un dossier utilisateur Windows"),
]
FUITES_IGNOREES = {"LICENCE_OpenJarvis_Apache-2.0.txt",        # texte de licence (faux positifs)
                   "verifier_publication.py"}                  # ses propres motifs de recherche


def version() -> str:
    with open(os.path.join(ICI, "happy.py"), encoding="utf-8") as f:
        m = re.search(r'^VERSION_JARVIS = "([^"]+)"', f.read(), re.M)
    return ".".join(m.group(1).split(".")[:2]) if m else "0"        # version AFFICHÉE


def copier(destination: str) -> list:
    """Copie exacte de ce qui sera publié (sans rien transformer)."""
    copies = []
    for dossier, sous, fichiers in os.walk(ICI):
        sous[:] = [d for d in sous if d not in EXCLUS_DOSSIERS and not d.startswith(("home_", "jarvis_test_"))]
        for f in fichiers:
            source = os.path.join(dossier, f)
            rel = os.path.relpath(source, ICI).replace("\\", "/")
            if rel in EXCLUS_FICHIERS or os.path.splitext(f)[1].lower() in EXCLUS_EXTENSIONS:
                continue
            cible = os.path.join(destination, *rel.split("/"))
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            shutil.copy2(source, cible)
            copies.append(rel)
    return copies


def chercher_fuites(racine: str) -> list:
    trouvees = []
    for dossier, _, fichiers in os.walk(racine):
        for f in fichiers:
            if f in FUITES_IGNOREES or os.path.splitext(f)[1].lower() not in TEXTE:
                continue
            chemin = os.path.join(dossier, f)
            with open(chemin, encoding="utf-8", errors="replace") as fh:
                for n, ligne in enumerate(fh, 1):
                    for motif, quoi in FUITES:
                        if re.search(motif, ligne):
                            trouvees.append(f"{os.path.relpath(chemin, racine)}:{n} : {quoi} -> {ligne.strip()[:90]}")
    return trouvees


def verifier(racine: str) -> list:
    problemes = []
    for dossier, _, fichiers in os.walk(racine):
        for f in fichiers:
            if f.endswith((".py", ".pyw")):
                try:
                    with open(os.path.join(dossier, f), encoding="utf-8") as fh:
                        compile(fh.read(), f, "exec")
                except SyntaxError as e:
                    problemes.append(f"{f} ne compile pas : {e}")
    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(racine, "tests", "lancer.py")],
                       cwd=racine, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    print(r.stdout[-2500:])
    if r.returncode != 0:
        problemes.append("des tests échouent (voir ci-dessus)")
    return problemes


def main():
    v = version()
    archive = os.path.abspath(os.path.join(ICI, "..", f"HAPPY_{v}.zip"))
    print(f"Vérification de HAPPY {v} avant publication")
    with tempfile.TemporaryDirectory(prefix="happy_publication_") as copie:
        fichiers = copier(copie)
        print(f"  {len(fichiers)} fichiers à publier.")
        fuites = chercher_fuites(copie)
        if fuites:
            print("\n[REFUS] À retirer avant publication :\n  " + "\n  ".join(fuites[:40]))
            sys.exit(1)
        print("  Aucun secret, aucune donnée personnelle, aucune trace du Labo.")
        problemes = verifier(copie)
        if problemes:
            print("\n[REFUS] " + "\n  ".join(problemes))
            sys.exit(1)
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for rel in fichiers:
                z.write(os.path.join(copie, *rel.split("/")), os.path.join("HAPPY", rel))
    print(f"\nPrêt à publier : {archive}")


if __name__ == "__main__":
    main()
