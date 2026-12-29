"""
HAPPY -- FABRIQUER L'APPLI POUR MAC ET LINUX (l'équivalent de build_web.bat, qui fait celle de Windows)

    ./installer.sh                                  # une fois : crée .venv avec les modules
    .venv/bin/python construire_app.py              # -> installateur/HAPPY-Mac-….dmg ou installateur/HAPPY-Linux-….AppImage
    .venv/bin/python construire_app.py --complet    # refuse de fabriquer s'il manque un module privé ou un gros fichier

GitHub le lance tout seul après chaque publication de l'installeur Windows (.github/happy_release/workflows/mac-linux.yml).
PyInstaller ne sait fabriquer que pour le système sur lequel il tourne : un Mac pour Mac, un Linux pour Linux.

Avant de livrer, l'appli est VRAIMENT lancée (« --verifier-appli ») dans un dossier personnel vide : si le cœur, la page ou
un module essentiel manque, rien n'est produit.
"""
import argparse
import glob
import importlib.util
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile

import happy_os

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "installateur")
TRAVAIL = os.path.join(ICI, "build", "app")
MAC = sys.platform == "darwin"

ESSENTIELS = ["webview", "groq", "requests", "psutil", "numpy", "PIL", "speech_recognition", "pyaudio", "cryptography", "keyring"]
PRIVES = ["happy_mobile", "happy_cerveau_agent", "happy_missions"]
GROS_FICHIERS = ["web/modeles/catalogue3d.npz", "web/modeles/IronMan-MarkII-opt.glb", "web/modeles/IronMan-Reshade-opt.glb",
                 "web/vendor/mermaid.min.js", "web/vendor/mediapipe/wasm/vision_wasm_internal.wasm"]
# Modules pris en entier (données et bibliothèques comprises) quand ils sont installés : les mêmes que build_web.bat, sans ceux de Windows.
ENTIERS = ["webview", "piper", "onnxruntime", "speech_recognition", "groq", "mss", "pystray", "kokoro_onnx", "espeakng_loader",
           "phonemizer", "mediapipe", "youtube_transcript_api", "cryptography", "playwright", "sherpa_onnx", "imageio_ffmpeg",
           "screen_brightness_control", "pvporcupine", "onnx_asr", "huggingface_hub", "faster_whisper", "ctranslate2", "av",
           "tokenizers", "pynput", "pypresence", "certifi"]
SIMPLES = ["pypdf", "cv2", "PIL.ImageGrab", "tzlocal"]
# Hors de HAPPY : outils du dépôt, jamais utilisés par l'appli.
OUTILS = {"construire_app", "changer_version", "publier_github", "publier_tout", "publier_windows", "verifier_publication", "cle_createur", "lire_version", "modele_entrainement",
          "relais_happy"}


def present(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def version() -> str:
    with open(os.path.join(ICI, "happy.py"), encoding="utf-8") as f:
        return re.search(r'^VERSION_JARVIS\s*=\s*"([^"]+)"', f.read(), re.M).group(1)


def modules_happy() -> list:
    return sorted(n for n in (os.path.basename(c)[:-3] for c in glob.glob(os.path.join(ICI, "happy*.py"))) if n not in OUTILS)


def lancer(args, **options):
    print("  $", " ".join(os.path.basename(str(args[0])) if i == 0 else str(a) for i, a in enumerate(args))[:160], flush=True)
    return subprocess.run([str(a) for a in args], check=True, **options)


def controler(complet: bool):
    manque = [m for m in ESSENTIELS if not present(m)]
    if not MAC and not present("PyQt6.QtWebEngineWidgets"):
        manque.append("pywebview[qt]")
    if manque:
        raise SystemExit(f"[ERREUR] Modules obligatoires absents : {', '.join(manque)}. Lance ./installer.sh, puis recommence.")
    if complet:
        manque = [m + ".py" for m in PRIVES if not os.path.isfile(os.path.join(ICI, m + ".py"))]
        manque += [f for f in GROS_FICHIERS if not os.path.isfile(os.path.join(ICI, f))]
        if manque:
            raise SystemExit("[ERREUR] La version complète demande aussi : " + ", ".join(manque))
    absents = [m for m in ENTIERS + SIMPLES if not present(m)]
    print("Modules facultatifs absents :", ", ".join(absents) or "aucun")


def compiler() -> str:
    """PyInstaller. Renvoie le dossier (Linux) ou l'appli (Mac) produit."""
    shutil.rmtree(TRAVAIL, ignore_errors=True)
    dist = os.path.join(TRAVAIL, "dist")
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed", "--name", "HAPPY",
            "--distpath", dist, "--workpath", os.path.join(TRAVAIL, "travail"), "--specpath", TRAVAIL, "--log-level", "WARN"]
    for source, cible in (("web", "web"), ("voix", "voix"), ("LICENCES_TIERCES.md", "."), ("LICENCE_OpenJarvis_Apache-2.0.txt", "."),
                          ("LICENSE", "."), ("modele_entrainement.py", "."), ("createur.pub", "."), ("happy.ico", "."), ("happy.png", ".")):
        if os.path.exists(os.path.join(ICI, source)):
            args += ["--add-data", os.path.join(ICI, source) + ":" + cible]
    for m in modules_happy() + [m for m in SIMPLES if present(m)]:
        args += ["--hidden-import", m]
    for m in ENTIERS:
        if present(m):
            args += ["--collect-all", m]
    args += ["--collect-submodules", "keyring.backends"]
    if present("pyttsx3"):
        args += ["--collect-submodules", "pyttsx3"]
    if MAC:
        args += ["--osx-bundle-identifier", "fr.happy.assistant", "--icon", os.path.join(ICI, "happy.png")]
    else:
        args += ["--hidden-import", "PyQt6.QtWebEngineWidgets", "--hidden-import", "PyQt6.QtWebChannel", "--hidden-import", "qtpy"]
    lancer(args + [os.path.join(ICI, "happy_web.py")], cwd=ICI)
    return os.path.join(dist, "HAPPY.app" if MAC else "HAPPY")


def finir_mac(app: str):
    """Info.plist : sans ces phrases, macOS ferme l'appli dès qu'elle demande le micro ou la caméra."""
    chemin = os.path.join(app, "Contents", "Info.plist")
    with open(chemin, "rb") as f:
        infos = plistlib.load(f)
    infos.update({
        "CFBundleShortVersionString": version(), "CFBundleVersion": version(), "CFBundleDisplayName": "HAPPY",
        "NSHighResolutionCapable": True, "LSApplicationCategoryType": "public.app-category.productivity",
        "NSMicrophoneUsageDescription": "HAPPY t'écoute quand tu lui parles.",
        "NSCameraUsageDescription": "HAPPY utilise la caméra pour les gestes et la reconnaissance de ton visage, si tu les actives.",
        "NSAppleEventsUsageDescription": "HAPPY pilote tes applis (musique, fenêtres) quand tu le lui demandes.",
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}})
    with open(chemin, "wb") as f:
        plistlib.dump(infos, f)
    # Signature locale (« ad hoc ») : obligatoire sur Apple Silicon. Sans compte développeur payant, macOS avertit à la première ouverture.
    lancer(["codesign", "--force", "--deep", "--sign", "-", app])
    lancer(["codesign", "--verify", "--deep", app])


def alleger(dossier: str):
    """Retire ce que HAPPY n'ouvre jamais : traductions et outils de Qt."""
    for motif in ("PyQt6/Qt6/translations/*.qm", "PyQt6/Qt6/qml", "PyQt6/Qt6/resources/qtwebengine_devtools_resources.pak"):
        for chemin in glob.glob(os.path.join(dossier, "_internal", motif)):
            shutil.rmtree(chemin) if os.path.isdir(chemin) else os.remove(chemin)


def verifier(programme: list):
    """Lance l'appli dans un dossier personnel vide, sans fenêtre, et exige une réponse correcte."""
    attendus = [m for m in modules_happy() if m != "happy_web"]
    with tempfile.TemporaryDirectory(prefix="happy_verif_") as maison:
        env = {c: v for c, v in os.environ.items() if not c.startswith(("PYTHON", "VIRTUAL_ENV"))}
        env.update(HOME=maison, JARVIS_SANS_RESEAU="1", HAPPY_MODULES_ATTENDUS=",".join(attendus),
                   HAPPY_MODULES_PRIVES=",".join(m for m in PRIVES if m not in attendus))
        if MAC or os.environ.get("DISPLAY"):
            env["HAPPY_VERIFIER_FENETRE"] = "1"
        r = subprocess.run([*programme, "--verifier-appli"], env=env, capture_output=True, text=True, errors="replace", timeout=300)
    print("  ", (r.stdout.strip().splitlines() or ["(aucune réponse)"])[-1])
    if r.returncode != 0:
        print(r.stderr[-3000:])
        raise SystemExit("[ERREUR] L'appli fabriquée ne démarre pas correctement : elle n'est pas livrée.")


def emballer_mac(app: str, cible: str):
    """Un .dmg avec HAPPY et le raccourci Applications : on fait glisser l'un sur l'autre."""
    with tempfile.TemporaryDirectory(prefix="happy_dmg_") as contenu:
        lancer(["ditto", app, os.path.join(contenu, "HAPPY.app")])
        os.symlink("/Applications", os.path.join(contenu, "Applications"))
        lancer(["hdiutil", "create", "-volname", "HAPPY", "-srcfolder", contenu, "-ov", "-format", "UDZO", cible])


def emballer_linux(dossier: str, cible: str, outil: str):
    """Une AppImage : un seul fichier, à rendre exécutable puis à ouvrir. Rien à installer."""
    racine = os.path.join(TRAVAIL, "HAPPY.AppDir")
    shutil.rmtree(racine, ignore_errors=True)
    os.makedirs(racine)
    shutil.move(dossier, os.path.join(racine, "appli"))
    shutil.copy2(os.path.join(ICI, "happy.png"), os.path.join(racine, "happy.png"))
    with open(os.path.join(racine, "happy.desktop"), "w", encoding="utf-8") as f:
        f.write("[Desktop Entry]\nType=Application\nName=HAPPY\nComment=Assistant personnel\nExec=HAPPY\nIcon=happy\n"
                "Terminal=false\nCategories=Utility;\n")
    lanceur = os.path.join(racine, "AppRun")
    with open(lanceur, "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/appli/HAPPY" "$@"\n')
    os.chmod(lanceur, 0o755)
    # --appimage-extract-and-run : appimagetool est lui-même une AppImage, et les machines de GitHub n'ont pas FUSE.
    lancer([outil, "--appimage-extract-and-run", "--no-appstream", "--mksquashfs-opt", "-Xcompression-level", "--mksquashfs-opt", "19", racine, cible], env={**os.environ, "ARCH": "x86_64", "VERSION": version()})
    os.chmod(cible, 0o755)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Fabrique l'appli HAPPY pour ce Mac ou ce Linux.")
    a.add_argument("--complet", action="store_true", help="exiger les modules privés et les gros fichiers")
    a.add_argument("--appimagetool", default=shutil.which("appimagetool") or "", help="chemin d'appimagetool (Linux)")
    o = a.parse_args(argv)
    if os.name == "nt":
        raise SystemExit("[ERREUR] Sous Windows, c'est build_exe.bat qui fabrique l'installeur.")
    nom = happy_os.fichier_appli()
    if not nom:
        raise SystemExit(f"[ERREUR] Pas d'appli prévue pour ce processeur ({platform.machine()}).")
    if not MAC and not o.appimagetool:
        raise SystemExit("[ERREUR] appimagetool est introuvable : https://github.com/AppImage/appimagetool/releases")
    print(f"HAPPY {version()} -> {nom}")
    controler(o.complet)
    os.makedirs(SORTIE, exist_ok=True)
    cible = os.path.join(SORTIE, nom)
    if os.path.exists(cible):
        os.remove(cible)
    produit = compiler()
    if MAC:
        finir_mac(produit)
        verifier([os.path.join(produit, "Contents", "MacOS", "HAPPY")])
        emballer_mac(produit, cible)
    else:
        alleger(produit)
        verifier([os.path.join(produit, "HAPPY")])
        emballer_linux(produit, cible, o.appimagetool)
    print(f"[OK] installateur/{nom} ({os.path.getsize(cible) / 1e6:.0f} Mo)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str) and os.environ.get("GITHUB_ACTIONS"):
            print("::error::" + e.code.replace("\n", " "))      # la cause s'affiche sur la page de l'essai, sans ouvrir le journal
        raise
