@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-studio.ps1" %*
set "studio_exit_code=%ERRORLEVEL%"
if not "%studio_exit_code%"=="0" pause
exit /b %studio_exit_code%
