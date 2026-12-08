@echo off
setlocal
pushd "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run Start_Studio.cmd to set up this Studio checkout.
    popd
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m studio.server --stop %*
set "studio_exit_code=%ERRORLEVEL%"
popd
if not "%studio_exit_code%"=="0" pause
exit /b %studio_exit_code%
