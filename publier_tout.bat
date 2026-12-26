@echo off
rem HAPPY : la fin de "publie l'installateur" (voir publier_tout.py). HAPPY ouvre cette fenetre une fois le code en ligne.
rem Arrete en route ? Relance ce fichier : ce qui est deja fait n'est pas refait.
setlocal
cd /d "%~dp0"
title HAPPY - publier l'installeur
call :python
"%PY%" -X utf8 publier_tout.py verifier
if errorlevel 1 goto :arret
"%PY%" -X utf8 publier_tout.py fabriquer
if errorlevel 11 goto :arret
if errorlevel 10 goto :publier
if errorlevel 1 goto :arret
rem Sans clavier : les "Appuyez sur une touche" de build_exe.bat et build_web.bat n'arretent pas la suite
call build_exe.bat <nul
title HAPPY - publier l'installeur
call :python
:publier
"%PY%" -X utf8 publier_tout.py publier
if errorlevel 1 goto :arret
"%PY%" publier_tout.py rouvrir
goto :fin

:arret
echo.
echo Publication en pause. Relance publier_tout.bat, ou dis a HAPPY "reprends la publication".
call :python
"%PY%" publier_tout.py rouvrir
:fin
echo.
pause
endlocal
exit /b

rem Le Python de HAPPY ; build_exe.bat le refait a neuf, donc on le cherche de nouveau apres.
:python
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" exit /b
set "PY=python"
where py >nul 2>&1 && set "PY=py"
exit /b
