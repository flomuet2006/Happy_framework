@echo off
rem Remet HAPPY comme avant la derniere modification de HAPPY-DEV. Marche meme si HAPPY ne demarre plus.
setlocal
cd /d "%~dp0"
chcp 65001 >nul
title HAPPY-DEV : revenir en arriere
echo Ferme HAPPY avant de continuer.
pause
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto :lancer
set "PY=py"
where py >nul 2>&1 || set "PY=python"
:lancer
"%PY%" -X utf8 happy_dev.py --annuler
echo.
pause
endlocal
