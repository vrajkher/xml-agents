@echo off
:: Launch Hermes in the foreground with a console for diagnostics.
setlocal
set "HERMES_ROOT=%LOCALAPPDATA%\Hermes"
if not exist "%HERMES_ROOT%\venv\Scripts\python.exe" (
    echo Hermes is not installed. Run HermesSetup.exe first.
    pause
    exit /b 1
)
"%HERMES_ROOT%\venv\Scripts\python.exe" -m hermes --foreground
