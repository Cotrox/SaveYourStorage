@echo off
setlocal
cd /d "%~dp0"
if not defined SYS_BUILD_PYTHON set "SYS_BUILD_PYTHON=python"
"%SYS_BUILD_PYTHON%" -m PyInstaller --noconfirm --clean --distpath build\staging packaging\SaveYourStorage.spec
if errorlevel 1 exit /b 1
if not exist "build\staging\SaveYourStorage\SaveYourStorage.exe" exit /b 1
if not exist "dist\Portable\" mkdir "dist\Portable"
copy /y "build\staging\SaveYourStorage-Standalone.exe" "dist\Portable\SaveYourStorage.exe" >nul
if errorlevel 1 exit /b 1
echo Build completata: dist\Portable\SaveYourStorage.exe
exit /b 0
