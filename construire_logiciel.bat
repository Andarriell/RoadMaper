@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Fabrication du logiciel streamdash

rem Un environnement a part : celui de demarrer.bat reste intact.
if not exist ".venv-logiciel\Scripts\python.exe" (
    py -3 -m venv .venv-logiciel 2>nul || python -m venv .venv-logiciel || goto echec
)
".venv-logiciel\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements-logiciel.txt || goto echec
".venv-logiciel\Scripts\python.exe" -m PyInstaller --noconfirm --clean --log-level WARN streamdash.spec || goto echec

echo.
echo   Termine : dist\streamdash\streamdash.exe
echo   Le dossier dist\streamdash est a garder en entier.
echo.
pause
exit /b

:echec
echo.
echo   La fabrication a echoue. Le message ci-dessus dit pourquoi.
echo.
pause
exit /b 1
