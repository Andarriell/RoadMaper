@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title streamdash

if exist ".venv\Scripts\python.exe" goto installer

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto pas_de_python

echo Premier lancement : installation en cours, une minute environ...
%PY% -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul || goto pas_de_python
%PY% -m venv .venv || goto echec

:installer
rem Reinstalle seulement si requirements.txt a change.
fc /b requirements.txt ".venv\installe.txt" >nul 2>nul && goto lancer
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto echec
copy /y requirements.txt ".venv\installe.txt" >nul

:lancer
echo.
echo   streamdash tourne. Garde cette fenetre ouverte pendant ton stream.
echo   Ferme-la pour tout arreter.
echo.
".venv\Scripts\python.exe" start.py
pause
exit /b

:pas_de_python
echo.
echo   Il faut Python 3.10 ou plus recent.
echo   Telecharge-le sur https://www.python.org/downloads/
echo   Pendant l'installation, coche "Add python.exe to PATH", puis relance ce fichier.
echo.
pause
exit /b 1

:echec
echo.
echo   L'installation a echoue. Verifie ta connexion internet, puis relance ce fichier.
echo.
pause
exit /b 1
