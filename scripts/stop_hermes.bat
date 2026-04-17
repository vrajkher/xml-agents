@echo off
:: Stop any running Hermes agent processes.
setlocal
for /f "tokens=2" %%p in ('tasklist /FI "IMAGENAME eq pythonw.exe" /FO CSV /NH ^| findstr /I "pythonw"') do (
    echo Stopping pid %%~p
    taskkill /PID %%~p /F >nul 2>&1
)
for /f "tokens=2" %%p in ('tasklist /FI "IMAGENAME eq python.exe" /FO CSV /NH ^| findstr /I "python"') do (
    taskkill /PID %%~p /F >nul 2>&1
)
echo Done.
