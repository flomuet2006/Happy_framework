@echo off
rem Cle createur de HAPPY : trouve ou cree ta cle, signe ce PC, verifie. Double-clique ce fichier.
cd /d "%~dp0"
set "PY=%CD%\.venv\Scripts\python.exe"
if exist "%PY%" goto :lancer
rem pas de .venv : le Python de Windows suffit (il faut juste le module cryptography)
set "PY=python"
where py >nul 2>&1 && set "PY=py"
"%PY%" -c "import cryptography" >nul 2>&1 || "%PY%" -m pip install cryptography
:lancer
"%PY%" cle_createur.py assistant
echo.
pause
