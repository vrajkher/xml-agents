@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Hermes Agent - One-Click Installer

:: ---------------------------------------------------------------------------
:: Self-elevate if not already admin.
:: ---------------------------------------------------------------------------
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo Requesting administrator rights...
    powershell -NoProfile -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)

cls
echo.
echo  ==========================================================
echo                 Hermes Agent  ^|  One-Click Installer
echo  ==========================================================
echo.
echo  This will install Python, Git and the Hermes Agent.
echo  Please keep this window open until it finishes.
echo.

:: Launch the PowerShell bootstrap with Bypass so no global policy changes are needed.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap.ps1" %*
set EXITCODE=%errorlevel%

echo.
if %EXITCODE% neq 0 (
    echo  *** Installation FAILED. See the log file:
    echo      %LOCALAPPDATA%\Hermes\install.log
) else (
    echo  *** Installation COMPLETE.
)
echo.
pause
exit /b %EXITCODE%
