@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Fabrication du logiciel RoadMaper

rem Windows verrouille un programme ouvert : la fabrication echouerait a moitie.
tasklist /FI "IMAGENAME eq RoadMaper.exe" 2>nul | find /I "RoadMaper.exe" >nul && (
    echo.
    echo   RoadMaper est ouvert. Ferme-le, puis relance ce fichier.
    echo.
    pause
    exit /b 1
)

rem Un environnement a part : celui de demarrer.bat reste intact.
if not exist ".venv-logiciel\Scripts\python.exe" (
    py -3 -m venv .venv-logiciel 2>nul || python -m venv .venv-logiciel || goto echec
)
".venv-logiciel\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements-logiciel.txt || goto echec
".venv-logiciel\Scripts\python.exe" -m PyInstaller --noconfirm --clean --log-level WARN roadmaper.spec || goto echec

echo.
echo   Termine : dist\RoadMaper\RoadMaper.exe
echo   Le dossier dist\RoadMaper est a garder en entier.

rem L'installateur, en plus, si Inno Setup est la : https://jrsoftware.org/isdl.php
set "ISCC="
for %%I in (".outils\innosetup\ISCC.exe" "%ProgramFiles%\Inno Setup 7\ISCC.exe" "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe") do if not defined ISCC if exist %%I set "ISCC=%%~I"
if not defined ISCC (
    echo.
    echo   Pas d'installateur : il faut Inno Setup, https://jrsoftware.org/isdl.php
    goto fin
)
set "VERSION="
for /f "tokens=2 delims== " %%V in ('findstr /b /c:"VERSION = " modules\version.py') do set "VERSION=%%~V"
"%ISCC%" /Qp /DVersion=%VERSION% installateur.iss || goto echec
echo   Installateur : dist\RoadMaper-Installation-%VERSION%.exe

:fin
echo.
pause
exit /b 0

:echec
echo.
echo   La fabrication a echoue. Le message ci-dessus dit pourquoi.
echo.
pause
exit /b 1
