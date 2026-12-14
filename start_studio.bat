@echo off
rem Start Govee Curtain Studio and open it in the browser.
rem Extra arguments go to the server, e.g.  start_studio.bat --port 9000
setlocal
cd /d "%~dp0"

set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    echo Python 3.8+ was not found. Install it from https://www.python.org/downloads/
    pause
    exit /b 1
)

set "PORT=8080"
:args
if "%~1"=="" goto run
if /i "%~1"=="--port" set "PORT=%~2"
set "ARGS=%ARGS% %1"
shift
goto args

:run
rem Open the page once the server has had a moment to start.
start "" /b cmd /c "ping -n 3 127.0.0.1 >nul & start http://127.0.0.1:%PORT%"
%PY% -m govee_studio%ARGS%
if errorlevel 1 pause
