@echo off
setlocal
cd /d "%~dp0"
python server.py --desktop
if errorlevel 1 (
    echo Avvio fallito. Verifica che Python sia installato e disponibile nel PATH.
    pause
    exit /b 1
)
