@echo off
setlocal
set "HERMES_ROOT=%LOCALAPPDATA%\Hermes"
echo This will remove Hermes from %HERMES_ROOT%.
set /p CONFIRM=Continue (Y/N)?
if /I not "%CONFIRM%"=="Y" exit /b 1

schtasks /Delete /F /TN HermesAgent >nul 2>&1

:: Stop any running python / pythonw processes owned by this user.
call "%~dp0stop_hermes.bat" >nul 2>&1

if exist "%HERMES_ROOT%\venv" rmdir /S /Q "%HERMES_ROOT%\venv"
if exist "%HERMES_ROOT%\app"  rmdir /S /Q "%HERMES_ROOT%\app"

if /I "%1"=="--purge" (
    rmdir /S /Q "%HERMES_ROOT%"
    echo Hermes fully removed (including logs and config).
) else (
    echo Hermes runtime removed. Config and logs preserved in %HERMES_ROOT%.
)
pause
