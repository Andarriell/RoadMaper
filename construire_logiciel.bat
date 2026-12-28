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
echo.
pause
exit /b

:echec
echo.
echo   La fabrication a echoue. Le message ci-dessus dit pourquoi.
echo.
pause
exit /b 1
