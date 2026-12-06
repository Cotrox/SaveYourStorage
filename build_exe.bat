@echo off
setlocal
cd /d "%~dp0"
if not defined SYS_BUILD_PYTHON set "SYS_BUILD_PYTHON=python"
"%SYS_BUILD_PYTHON%" -m PyInstaller --noconfirm --clean packaging\SaveYourStorage.spec
if errorlevel 1 exit /b 1
if not exist "dist\SaveYourStorage\SaveYourStorage.exe" exit /b 1
if not exist "dist\SaveYourStorage-Standalone.exe" exit /b 1
echo Build completata: dist\SaveYourStorage-Standalone.exe
exit /b 0
