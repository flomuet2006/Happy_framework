@echo off
rem Verifie que HAPPY peut etre publie tel quel (aucun secret, tests OK), puis fabrique HAPPY_<version>.zip.
setlocal
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -X utf8 verifier_publication.py %*
echo.
pause
endlocal
