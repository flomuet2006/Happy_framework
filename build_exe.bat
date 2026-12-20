@echo off
setlocal
cd /d "%~dp0"
title HAPPY - installation des modules et construction de l'exe
echo ============================================================
echo   HAPPY - build_exe.bat
echo   1. cree un Python reserve a HAPPY (dossier .venv)
echo   2. y installe TOUS les modules (voix, micro, Whisper...)
echo   3. construit l'exe et l'installeur (build_web.bat)
echo   Plus de "No module named ..." : HAPPY a son propre Python.
echo ============================================================
echo.

rem --- 1. Un Python compatible (3.10 a 3.13 : tous les modules y ont des paquets prets) ---
rem Sans cache pip : un cache verrouille (antivirus, ancien lancement en admin) bloquait l'installation
set "PIP_NO_CACHE_DIR=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PYBASE="
for %%v in (3.12 3.13 3.11 3.10) do call :essayer %%v
if not defined PYBASE (
    python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1 && set "PYBASE=python"
)
if not defined PYBASE (
    echo [ERREUR] Aucun Python 3.10 a 3.13 trouve.
    echo          Installe Python 3.12 depuis python.org ^(coche "Add python.exe to PATH"^),
    echo          puis relance build_exe.bat.
    goto :fin
)
echo Python utilise : %PYBASE%

rem --- 2. Environnement reserve a HAPPY, refait a neuf a chaque construction ---
rem Un .venv reutilise peut garder des modules abimes ou melanges.
taskkill /F /IM HappyWeb.exe >nul 2>&1
if exist .venv rmdir /s /q .venv
if exist .venv (
    echo [ERREUR] Impossible de supprimer .venv : ferme HAPPY et les terminaux, ou redemarre le PC.
    goto :fin
)
if not exist ".venv\Scripts\python.exe" (
    echo Creation de l'environnement .venv ...
    %PYBASE% -m venv .venv
    if errorlevel 1 (
        echo [ERREUR] Impossible de creer .venv.
        goto :fin
    )
)
set "PY=%CD%\.venv\Scripts\python.exe"
"%PY%" -m pip install --upgrade pip >nul

echo.
echo Installation des modules obligatoires ...
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERREUR] Installation des modules obligatoires impossible.
    echo          Lis le message au-dessus : connexion Internet, ou un fichier bloque par l'antivirus.
    echo          Si "Permission denied" persiste : ferme les autres terminaux et relance build_exe.bat.
    goto :fin
)

echo.
echo Installation des modules facultatifs ^(voix, micro, Whisper...^) ...
set "ECHECS="
for /f "usebackq eol=# tokens=*" %%p in ("requirements-options.txt") do call :option "%%p"

rem Carte graphique NVIDIA : bibliotheques CUDA pour Whisper
where nvidia-smi >nul 2>&1
if not errorlevel 1 (
    echo Carte NVIDIA detectee : bibliotheques CUDA pour Whisper ...
    "%PY%" -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*" >nul 2>&1 || set "ECHECS=%ECHECS% CUDA"
)
echo.
if defined ECHECS (
    echo [Info] Non installes :%ECHECS%  ^(seules ces fonctions seront desactivees^)
) else (
    echo Tous les modules sont installes.
)

rem --- Essai de la voix Piper AVANT de construire ---
set "VOIX=%USERPROFILE%\.happy\voix\fr_FR-tom-medium.onnx"
if exist "%VOIX%" (
    echo Essai de la voix Piper ...
    "%PY%" -c "import os,io,wave; from piper import PiperVoice; v=PiperVoice.load(os.environ['VOIX']); w=wave.open(io.BytesIO(),'wb'); getattr(v,'synthesize_wav',v.synthesize)('Bonjour.',w)" || (
        echo [ERREUR] La voix Piper ne marche pas : construction arretee. Copie le message ci-dessus.
        goto :fin
    )
    echo Voix Piper OK.
) else (
    echo [Info] Voix fr_FR-tom-medium absente : essai ignore.
)

rem --- Cle createur : sur le PC du createur seulement (rien ailleurs) ---
if exist "cle_createur.py" (
    "%PY%" cle_createur.py auto
    if errorlevel 1 echo [Info] Cle createur non creee : relance build_exe.bat plus tard.
)

rem --- 3. Construction avec CE Python (build_web.bat utilise "python" du PATH) ---
set "PATH=%CD%\.venv\Scripts;%PATH%"
set "VIRTUAL_ENV=%CD%\.venv"
echo.
call build_web.bat %*
endlocal
exit /b

:essayer
if defined PYBASE exit /b
py -%1 -c "import sys" >nul 2>&1 && set "PYBASE=py -%1"
exit /b

:option
echo   - %~1
"%PY%" -m pip install %1 >nul 2>&1 || set "ECHECS=%ECHECS% %~1"
exit /b

:fin
echo.
pause
endlocal
