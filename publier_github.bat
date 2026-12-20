@echo off
rem HAPPY : publie installateur\Happy-Setup.exe dans une Release GitHub (voir publier_github.py)
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
"%PY%" publier_github.py %*
echo.
pause
