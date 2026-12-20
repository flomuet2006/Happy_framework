@echo off
rem Lance les tests de HAPPY (avec le Python de HAPPY s'il existe).
rem   tests.bat                 tout lancer
rem   tests.bat t_google        une suite
rem   tests.bat --maj-attendus  (decision humaine) enregistrer les sorties actuelles comme attendues
setlocal
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -X utf8 tests\lancer.py %*
echo.
pause
endlocal
