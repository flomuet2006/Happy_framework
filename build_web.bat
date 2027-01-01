@echo off
setlocal
cd /d "%~dp0"
title Construction de Happy (interface web)
echo ============================================================
echo   HAPPY WEB - construction de l'executable et de l'installeur
echo   Astuce : "build_web.bat installeur" refait SEULEMENT l'installeur
echo ============================================================

rem Le Python reserve a HAPPY (cree par build_exe.bat) a TOUS les modules : on l'utilise toujours.
rem Avant : lance seul, ce script prenait le Python de Windows -> exe sans voix ni micro.
if exist ".venv\Scripts\python.exe" (
    set "PATH=%CD%\.venv\Scripts;%PATH%"
    set "VIRTUAL_ENV=%CD%\.venv"
    echo Python utilise : .venv ^(celui de build_exe.bat^)
) else (
    echo [Info] Pas de dossier .venv : lance plutot build_exe.bat, qui installe tous les modules.
)

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERREUR] Python est introuvable. Installe Python 3.10 a 3.12 et coche "Add to PATH".
    goto :fin
)
for %%f in (happy.py happy_serveur.py happy_accord.py happy_disque.py happy_quand.py happy_systeme.py happy_recherche.py happy_routines.py happy_diagnostic.py happy_mobile.py happy_groupe.py happy_push.py happy_missions.py happy_domotique.py happy_fichiers.py happy_reveil.py happy_porcupine.py happy_local.py happy_ecoute.py happy_google.py happy_telegram.py happy_mcp.py happy_serveur_mcp.py happy_mcp_pont.py happy_semantique.py happy_evolution.py happy_modele.py modele_entrainement.py happy_documents.py happy_accueil.py happy_journal.py happy_retours.py happy_projets.py happy_dev.py happy_dev_points.py happy_dev_temps.py happy_dev_voir.py happy_dev_methode.py happy_dev_ias.py happy_dev_savoir.py happy_dev_pieges.py happy_dev_constat.py happy_dev_exemple.py happy_dev_jumeau.py happy_dev_carnet.py happy_dev_boucle.py happy_dev_equipe.py happy_dev_examen.py happy_dev_sujets.py happy_dev_sujets_nova.py happy_scene.py happy_musique.py happy_film.py web\sons\atelier_rock.ogg happy_claquements.py happy_focus.py happy_whatsapp.py happy_connaissances.py happy_hud.py happy_kokoro.py happy_pocket.py happy_timbre.py happy_images.py happy_gestes.py happy_social.py happy_notes.py happy_securite.py happy_veille.py happy_navigateur.py happy_hologramme.py happy_modeles3d.py happy_forge.py happy_pieces.py happy_locuteurs.py happy_temps_reel.py happy_montage.py happy_allumage.py happy_fournisseurs.py happy_passerelle.py happy_consignes.py happy_bilan.py happy_quotidien.py happy_reseau.py happy_visage.py happy_video.py happy_partage.py happy_emploi.py happy_ecoledirecte.py happy_devoirs.py happy_matin.py happy_mail.py happy_maison.py happy_tele.py happy_appareils.py happy_poste.py happy_sante.py happy_scanner.py happy_autonomie.py happy_createur.py happy_agent.py happy_taches_fond.py happy_domaines.py happy_coffre.py happy_secrets.py happy_telecharge.py happy_github.py happy_essais.py happy_docteur.py happy_competences.py happy_archives.py happy_vigie.py happy_publication.py happy_revision.py happy_python_isole.py happy_conseil.py happy_applis.py happy_applis_essai.py happy_chemins.py happy_explication.py happy_studio.py happy_portfolio.py happy_pilotes.py happy_rapports.py happy_registre.py happy_confiance.py happy_guardian.py happy_permissions.py happy_demarrage.py happy_pannes.py happy_ia.py happy_voix.py happy_commandes.py happy_personnalite.py happy_surveillance.py happy_conversation.py happy_modes.py happy_constellation.py happy_langue.py happy_polyglotte.py web\palette.js web\bienvenue.js web\retours.js web\passerelle.js web\demarrage.js web\hud.html web\hologramme.html web\dev.html web\dev.js web\dev.css web\hologramme.js web\vendor\three-chargeurs\GLTFLoader.js web\vendor\three-chargeurs\BufferGeometryUtils.js web\vendor\three-chargeurs\FBXLoader.js web\vendor\three-chargeurs\NURBSCurve.js web\vendor\three-chargeurs\NURBSUtils.js web\vendor\three-chargeurs\fflate.module.js web\modeles\IronMan-MarkII-opt.glb web\modeles\IronMan-Reshade-opt.glb web\vendor\three-effets\UnrealBloomPass.js tests\lancer.py happy_spotify.py happy_auto.py happy_profils.py happy_sauvegarde.py happy_web.py happy_code.py lire_version.py happy_web.iss web\index.html web\langue.js web\choix-langue.js web\langues\en.json web\couleurs.js web\app.js web\code.js web\equipe.js web\equipe-scene.js web\maison.js web\maison-scene.js web\md.js web\style.css web\code.css web\interface.css web\clair.css web\coque.js web\coque.css web\economie.js web\acces.js web\constellation.js web\reseau.js web\scanner.js web\holo-suivi.js web\holo-mains.js web\holo-tablette.js web\holo-vols.js web\holo-matiere.js web\holo-gant.js web\holo-casque.js web\holo-analyse.js web\holo-regard.js web\holo-voir.js web\holo-marques.js web\holo-marqueurs.js web\holo-plan.js web\holo-motifs.js web\holo-cherche.js web\holo-tablette.css web\holo-casque.css web\carres.js web\m\m-scanner.js web\m\m-tablette.js web\vendor\aruco\aruco.mjs web\modeles\tablette-feuille.pdf web\holo-gestes.js web\holo-resultat.js web\holo-lumiere.js web\holo-decoupe.js web\holo-corps.js web\holo-pieces.js web\holo-armure.js web\modeles\pieces.json web\holo-scene.js web\holo-presentation.js web\vendor\mediapipe\vision_bundle.mjs web\vendor\mediapipe\wasm\vision_wasm_internal.js web\vendor\mediapipe\wasm\vision_wasm_internal.wasm web\visage.js web\panneaux.js web\briefing.js web\anneau.js web\vendor\three.module.min.js web\vendor\qrcode.js web\vendor\mermaid.min.js web\m\index.html web\m\m.js web\m\m-hud.js web\m\m-hud.css web\m\m-hud-avant.js web\m\happy-core-etats.js web\m\happy-core-geometrie.js web\m\happy-core-gl.js web\m\happy-core-2d.js web\m\happy-core.js web\m\polices\rajdhani-500.woff2 web\m\polices\rajdhani-600.woff2 web\m\polices\rajdhani-700.woff2 web\m\polices\sharetechmono-400.woff2 web\m\m.css web\m\m-futur.css web\m\m-clair.css web\m\sw.js web\m\manifest.webmanifest web\m\icon-192.png web\m\icon-512.png) do (
    if not exist "%%f" (
        echo [ERREUR] Fichier manquant : %%f
        goto :fin
    )
)
if not exist "happy_ai_router.py" (
    echo [ERREUR] Fichier manquant : happy_ai_router.py
    goto :fin
)
if not exist "happy_orchestrateur.py" (
    echo [ERREUR] Fichier manquant : happy_orchestrateur.py
    goto :fin
)
if not exist "happy_cerveau_agent.py" (
    echo [ERREUR] Fichier manquant : happy_cerveau_agent.py
    goto :fin
)
for /f %%v in ('python lire_version.py') do set VERSION=%%v
if "%VERSION%"=="" (
    echo [ERREUR] Impossible de lire VERSION_JARVIS dans happy.py.
    goto :fin
)
echo Version : %VERSION%

if /i "%~1"=="installeur" (
    if not exist "dist\HappyWeb\HappyWeb.exe" (
        echo [ERREUR] dist\HappyWeb\HappyWeb.exe est introuvable : lance d'abord build_web.bat sans argument.
        goto :fin
    )
    goto :inno
)

for %%m in (webview groq requests psutil) do (
    python -c "import %%m" >nul 2>&1
    if errorlevel 1 (
        echo [ERREUR] Module Python obligatoire absent : %%m   ^(lance plutot build_exe.bat, qui installe tout^)
        goto :fin
    )
)
for %%m in (speech_recognition pyaudio PIL pystray pyttsx3 playsound piper pypdf pycaw screen_brightness_control faster_whisper onnx_asr pvporcupine) do (
    python -c "import %%m" >nul 2>&1
    if errorlevel 1 echo [Info] Module optionnel absent : %%m ^(fonction correspondante desactivee^)
)

set EXTRA=
python -c "import pypdf" >nul 2>&1 && set EXTRA=%EXTRA% --hidden-import pypdf
python -c "import PIL" >nul 2>&1 && set EXTRA=%EXTRA% --hidden-import PIL.ImageGrab
python -c "import cv2" >nul 2>&1 && set EXTRA=%EXTRA% --hidden-import cv2
python -c "import dxcam" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all dxcam --collect-all comtypes
python -c "import mss" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all mss
python -c "import pystray" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all pystray
python -c "import kokoro_onnx" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all kokoro_onnx --collect-all espeakng_loader --collect-all phonemizer
python -c "import mediapipe, cv2" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all mediapipe --hidden-import cv2
python -c "import youtube_transcript_api" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all youtube_transcript_api
rem PC du createur : met sa cle publique dans le code avant de construire (aucune phrase de passe)
if exist cle_createur.py python cle_createur.py integrer
rem Cle publique du createur (rien de secret) : sans elle, le .exe ne reconnait jamais la cle createur
if exist createur.pub set EXTRA=%EXTRA% --add-data "createur.pub;."
python -c "import cryptography" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all cryptography
python -c "import playwright" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all playwright
python -c "import sherpa_onnx" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all sherpa_onnx
python -c "import imageio_ffmpeg" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all imageio_ffmpeg
python -c "import pycaw" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all pycaw --hidden-import comtypes.stream
python -c "import screen_brightness_control" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all screen_brightness_control
python -c "import pvporcupine" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all pvporcupine
python -c "import onnx_asr" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all onnx_asr --collect-all huggingface_hub
python -c "import faster_whisper" >nul 2>&1 && set EXTRA=%EXTRA% --collect-all faster_whisper --collect-all ctranslate2 --collect-all av --collect-all tokenizers
python -c "import nvidia.cublas, nvidia.cudnn" >nul 2>&1 && set EXTRA=%EXTRA% --collect-binaries nvidia.cublas --collect-binaries nvidia.cudnn

python -m pip install --upgrade pyinstaller
if errorlevel 1 goto :erreur

set ICONE=
if exist happy.ico set ICONE=--icon happy.ico

rmdir /s /q build\HappyWeb 2>nul
rmdir /s /q dist\HappyWeb 2>nul

python -m PyInstaller --noconfirm --clean --onedir --windowed --name HappyWeb %ICONE% ^
    --add-data "web;web" ^
    --add-data "LICENCES_TIERCES.md;." ^
    --add-data "LICENCE_OpenJarvis_Apache-2.0.txt;." ^
    --hidden-import happy_systeme ^
    --collect-all webview ^
    --collect-all piper ^
    --collect-all piper_tts ^
    --collect-all onnxruntime ^
    --collect-all speech_recognition ^
    --collect-all groq ^
    --collect-submodules pyttsx3 ^
    --hidden-import pyttsx3.drivers.sapi5 ^
    --hidden-import happy_serveur ^
    --hidden-import happy_direct ^
    --hidden-import happy_outils ^
    --hidden-import happy_code ^
    --hidden-import happy_pc ^
    --hidden-import happy_memoire ^
    --hidden-import happy_recherche ^
    --hidden-import happy_routines ^
    --hidden-import happy_diagnostic ^
    --hidden-import happy_mobile ^
    --hidden-import happy_spotify ^
    --hidden-import happy_auto ^
    --hidden-import happy_profils ^
    --hidden-import happy_selection ^
    --hidden-import happy_sauvegarde ^
    --hidden-import happy_vision ^
    --hidden-import happy_proactif ^
    --hidden-import happy_push ^
    --hidden-import happy_groupe ^
    --hidden-import happy_missions ^
    --hidden-import happy_rapports ^
    --hidden-import happy_registre ^
    --hidden-import happy_confiance ^
    --hidden-import happy_demarrage ^
    --hidden-import happy_ia ^
    --hidden-import happy_voix ^
    --hidden-import happy_commandes ^
    --hidden-import happy_personnalite ^
    --hidden-import happy_surveillance ^
    --hidden-import happy_conversation ^
    --hidden-import happy_domotique ^
    --hidden-import happy_fichiers ^
    --hidden-import happy_reveil ^
    --hidden-import happy_porcupine ^
    --hidden-import happy_local ^
    --hidden-import happy_ecoute ^
    --hidden-import happy_google ^
    --hidden-import happy_telegram ^
    --hidden-import happy_mcp ^
    --hidden-import happy_semantique ^
    --hidden-import happy_evolution ^
    --hidden-import happy_modele ^
    --hidden-import happy_documents ^
    --hidden-import happy_accueil ^
    --hidden-import happy_journal ^
    --hidden-import happy_retours ^
    --hidden-import happy_scene ^
    --hidden-import happy_point ^
    --hidden-import happy_courrier ^
    --hidden-import happy_absence ^
    --hidden-import happy_filmer ^
    --hidden-import happy_musique ^
    --hidden-import happy_film ^
    --hidden-import happy_projets ^
    --hidden-import happy_dev ^
    --hidden-import happy_dev_points ^
    --hidden-import happy_dev_temps ^
    --hidden-import happy_dev_voir ^
    --hidden-import happy_dev_methode ^
    --hidden-import happy_dev_ias ^
    --hidden-import happy_dev_savoir ^
    --hidden-import happy_dev_pieges ^
    --hidden-import happy_dev_constat ^
    --hidden-import happy_dev_exemple ^
    --hidden-import happy_dev_jumeau ^
    --hidden-import happy_dev_carnet ^
    --hidden-import happy_dev_boucle ^
    --hidden-import happy_dev_equipe ^
    --hidden-import happy_dev_examen ^
    --hidden-import happy_dev_sujets ^
    --hidden-import happy_dev_sujets_nova ^
    --hidden-import happy_claquements ^
    --hidden-import happy_focus ^
    --hidden-import happy_whatsapp ^
    --hidden-import happy_connaissances ^
    --hidden-import happy_hud ^
    --hidden-import happy_kokoro ^
    --hidden-import happy_pocket ^
    --hidden-import happy_timbre ^
    --hidden-import happy_images ^
    --hidden-import happy_gestes ^
    --hidden-import happy_modes ^
    --hidden-import happy_langue ^
    --hidden-import happy_polyglotte ^
    --hidden-import happy_social ^
    --hidden-import happy_notes ^
    --hidden-import happy_securite ^
    --hidden-import happy_veille ^
    --hidden-import happy_navigateur ^
    --hidden-import happy_cerveau_agent ^
    --hidden-import happy_choix ^
    --hidden-import happy_outil_recherche ^
    --hidden-import happy_hologramme ^
    --hidden-import happy_modeles3d ^
    --hidden-import happy_forge ^
    --hidden-import happy_pieces ^
    --hidden-import happy_locuteurs ^
    --hidden-import happy_temps_reel ^
    --hidden-import happy_montage ^
    --hidden-import happy_allumage ^
    --hidden-import happy_fournisseurs ^
    --hidden-import happy_passerelle ^
    --hidden-import happy_equipe ^
    --hidden-import happy_ia_decouverte ^
    --hidden-import happy_consignes ^
    --hidden-import happy_bilan ^
    --hidden-import happy_quotidien ^
    --hidden-import happy_reseau ^
    --hidden-import happy_serveur_mcp ^
    --hidden-import happy_visage ^
    --hidden-import happy_video ^
    --hidden-import happy_partage ^
    --hidden-import happy_emploi ^
    --hidden-import happy_ecoledirecte ^
    --hidden-import happy_devoirs ^
    --hidden-import happy_matin ^
    --hidden-import happy_mail ^
    --hidden-import happy_maison ^
    --hidden-import happy_tele ^
    --hidden-import happy_appareils ^
    --hidden-import happy_poste ^
    --hidden-import happy_sante ^
    --hidden-import happy_accord ^
    --hidden-import happy_disque ^
    --hidden-import happy_quand ^
    --hidden-import happy_scanner ^
    --hidden-import happy_autonomie ^
    --hidden-import happy_createur ^
    --hidden-import happy_agent ^
    --hidden-import happy_taches_fond ^
    --hidden-import happy_domaines ^
    --hidden-import happy_coffre ^
    --hidden-import happy_secrets ^
    --hidden-import happy_telecharge ^
    --hidden-import happy_github ^
    --hidden-import happy_essais ^
    --hidden-import happy_docteur ^
    --hidden-import happy_competences ^
    --hidden-import happy_archives ^
    --hidden-import happy_vigie ^
    --hidden-import happy_publication ^
    --hidden-import happy_signature ^
    --hidden-import happy_revision ^
    --hidden-import happy_python_isole ^
    --hidden-import happy_conseil ^
    --hidden-import happy_applis ^
    --hidden-import happy_applis_essai ^
    --hidden-import happy_chemins ^
    --hidden-import happy_explication ^
    --hidden-import happy_studio ^
    --hidden-import happy_portfolio ^
    --add-data "modele_entrainement.py;." ^
    %EXTRA% ^
    happy_web.py
if errorlevel 1 goto :erreur

if exist voix (
    xcopy /E /I /Y voix "dist\HappyWeb\voix" >nul
    echo Dossier voix copie.
) else (
    echo [Info] Pas de dossier "voix" : Happy utilisera la voix Windows.
)

rem --- Inno Setup -------------------------------------------------------
:inno
rem Acces Google livre avec HAPPY : l'utilisateur n'a plus qu'a cliquer sur « Se connecter ».
if exist google_acces.json (
    copy /Y google_acces.json "dist\HappyWeb\google_acces.json" >nul
    echo Acces Google inclus.
) else (
    echo [ATTENTION] google_acces.json absent : le bouton Google ne marchera pas chez les utilisateurs.
)
set "ISCC="
where ISCC.exe >nul 2>&1 && for /f "delims=" %%i in ('where ISCC.exe') do set "ISCC=%%i"
if "%ISCC%"=="" if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if "%ISCC%"=="" if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if "%ISCC%"=="" if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if "%ISCC%"=="" if exist "%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"
if "%ISCC%"=="" if exist "%ProgramFiles%\Inno Setup 7\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 7\ISCC.exe"
if "%ISCC%"=="" if exist "%LocalAppData%\Programs\Inno Setup 7\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 7\ISCC.exe"

if "%ISCC%"=="" (
    echo.
    echo [ATTENTION] ISCC.exe ^(compilateur Inno Setup^) est introuvable automatiquement.
    set /p "ISCC=Colle ici le chemin complet de ISCC.exe, ou appuie sur Entree pour ignorer : "
)
if not "%ISCC%"=="" set "ISCC=%ISCC:"=%"
if "%ISCC%"=="" goto :manuel
if not exist "%ISCC%" (
    echo [ERREUR] Chemin invalide : %ISCC%
    goto :manuel
)

"%ISCC%" /DAppVersion=%VERSION% happy_web.iss
if errorlevel 1 goto :erreur

set "SHA="
for /f "skip=1 tokens=*" %%h in ('certutil -hashfile "installateur\Happy-Setup.exe" SHA256 2^>nul') do if not defined SHA set "SHA=%%h"
if defined SHA set "SHA=%SHA: =%"

echo.
echo ============================================================
echo   TERMINE : installateur\Happy-Setup.exe  version %VERSION%
if defined SHA (
    echo   SHA-256 : %SHA%
    > "installateur\Happy-Setup.exe.sha256" echo %SHA%
)
echo   L'executable seul est aussi dans dist\HappyWeb\HappyWeb.exe
echo ============================================================
goto :fin

:manuel
echo.
echo L'executable est pret dans dist\HappyWeb\HappyWeb.exe, mais l'installeur n'a pas ete cree.
echo Solution simple : double-clique sur happy_web.iss ^(Inno Setup^), puis Build ^> Compile ^(Ctrl+F9^).
echo Si Inno Setup n'est pas installe : jrsoftware.org, puis relance "build_web.bat installeur".
goto :fin

:erreur
echo.
echo [ERREUR] La construction a echoue. Lis les messages ci-dessus.

:fin
echo.
pause
endlocal
