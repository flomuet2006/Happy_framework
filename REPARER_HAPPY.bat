@echo off
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul
title Réparation de HAPPY
echo ============================================================
echo   REPARATION DE HAPPY
echo   Reparation de l'environnement et des dependances
echo ============================================================
echo.

if not exist "happy_web.py" (
  echo [ERREUR] Ce fichier doit etre place dans le dossier principal HAPPY.
  goto :echec
)
if not exist "requirements.txt" (
  echo [ERREUR] requirements.txt est absent. Extrais d'abord l'archive HAPPY corrigee.
  goto :echec
)

set "PIP_NO_CACHE_DIR=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PYBASE="
for %%V in (3.12 3.13 3.11 3.10) do call :trouver_python %%V
if not defined PYBASE (
  python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1 && set "PYBASE=python"
)
if not defined PYBASE (
  echo [ERREUR] Python 3.10 a 3.13 est introuvable.
  echo Installe Python 3.12 depuis python.org, puis relance ce fichier.
  goto :echec
)
echo Python de base : %PYBASE%

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1
  if errorlevel 1 (
    echo L'ancien environnement Python n'est pas compatible. Il sera conserve en sauvegarde.
    for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "STAMP=%%I"
    if not defined STAMP set "STAMP=ancien"
    move ".venv" ".venv-sauvegarde-%STAMP%" >nul
    if errorlevel 1 (
      echo [ERREUR] Impossible de sauvegarder .venv. Ferme HAPPY et relance ce fichier.
      goto :echec
    )
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo Creation de l'environnement Python isole de HAPPY...
  %PYBASE% -m venv .venv
  if errorlevel 1 (
    echo [ERREUR] Creation de .venv impossible.
    goto :echec
  )
)
set "HAPPY_PY=%CD%\.venv\Scripts\python.exe"
set "HAPPY_PYW=%CD%\.venv\Scripts\pythonw.exe"

echo.
echo Mise a jour de pip...
"%HAPPY_PY%" -m pip install --upgrade pip
if errorlevel 1 goto :pip_echec

echo.
echo Installation des dependances principales...
"%HAPPY_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto :pip_echec

if exist "requirements-options.txt" (
  echo.
  echo Installation des modules facultatifs listes dans requirements-options.txt.
  echo Les modules indisponibles seront signales sans bloquer la reparation.
  for /f "usebackq eol=# tokens=*" %%P in ("requirements-options.txt") do call :installer_option "%%P"
)

echo.
echo Verification des modules principaux...
"%HAPPY_PY%" -c "import webview, groq, requests, psutil, numpy"
if errorlevel 1 goto :pip_echec

if not exist "Lancer_HAPPY_Web.pyw" (
  echo [ERREUR] Lancer_HAPPY_Web.pyw est absent.
  goto :echec
)

echo.
echo Reparation terminee. Lancement de HAPPY...
set "JARVIS_SANS_VENV=1"
start "HAPPY" "%HAPPY_PYW%" "%CD%\Lancer_HAPPY_Web.pyw"
if errorlevel 1 goto :echec
echo HAPPY a ete lance avec son environnement Python dedie.
timeout /t 3 >nul
endlocal
exit /b 0

:trouver_python
if defined PYBASE exit /b
py -%~1 -c "import sys" >nul 2>&1 && set "PYBASE=py -%~1"
exit /b

:installer_option
echo   - %~1
"%HAPPY_PY%" -m pip install "%~1"
if errorlevel 1 echo     [INFO] Module facultatif non installe ; la fonction associee restera desactivee.
exit /b 0

:pip_echec
echo.
echo [ERREUR] Installation des dependances impossible.
echo Verifie la connexion Internet, puis relance REPARER_HAPPY.bat.
goto :echec

:echec
echo.
echo La reparation n'a pas pu se terminer. Lis le message ci-dessus.
pause
endlocal
exit /b 1
