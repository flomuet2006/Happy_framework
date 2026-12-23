@echo off
rem Finit la presentation des deux depots GitHub de HAPPY : apercu, puis question avant de modifier (voir finir_vitrine.py)
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul

if not exist "finir_vitrine.py" (
    echo [ERREUR] finir_vitrine.py doit etre dans le meme dossier que ce fichier.
    echo Decompresse tout finir_vitrine.zip, puis relance.
    goto :fin
)

rem Chaque Python est essaye pour de vrai : le raccourci du Microsoft Store existe mais ne lance rien.
set "PY="
call :essayer "%~dp0.venv\Scripts\python.exe"
call :essayer "%~dp0..\.venv\Scripts\python.exe"
call :essayer "%~dp0..\HAPPY\.venv\Scripts\python.exe"
call :essayer "%~dp0..\..\.venv\Scripts\python.exe"
call :essayer "%USERPROFILE%\Documents\HAPPY\.venv\Scripts\python.exe"
call :essayer "%USERPROFILE%\Downloads\HAPPY\.venv\Scripts\python.exe"
call :essayer "%USERPROFILE%\Desktop\HAPPY\.venv\Scripts\python.exe"
if not defined PY py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
for /d %%d in ("%LOCALAPPDATA%\Programs\Python\Python3*") do call :essayer "%%~d\python.exe"
for /d %%d in ("%ProgramFiles%\Python3*") do call :essayer "%%~d\python.exe"
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"

if not defined PY (
    echo [ERREUR] Aucun Python trouve. Rien n'a ete modifie sur GitHub.
    echo.
    echo Copie finir_vitrine.bat, finir_vitrine.py et le dossier fichiers dans ton dossier HAPPY,
    echo celui qui contient happy.py et le dossier .venv, puis relance.
    echo Sinon, installe Python 3.12 depuis python.org en cochant "Add python.exe to PATH".
    goto :fin
)

echo Python utilise : %PY%
%PY% finir_vitrine.py --appliquer

:fin
echo.
pause
exit /b

:essayer
if defined PY exit /b
if not exist "%~1" exit /b
"%~1" -c "import sys" >nul 2>&1 && set "PY="%~1""
exit /b
