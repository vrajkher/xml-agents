<#
.SYNOPSIS
    Register or unregister the HermesAgent logon scheduled task.

.EXAMPLE
    .\register_autostart.ps1              # register
    .\register_autostart.ps1 -Remove      # unregister
#>
[CmdletBinding()]
param([switch] $Remove)

$ErrorActionPreference = 'Stop'
$Task = 'HermesAgent'
$pythonw = Join-Path $env:LOCALAPPDATA 'Hermes\venv\Scripts\pythonw.exe'

if ($Remove) {
    schtasks /Delete /F /TN $Task | Out-Null
    Write-Host "Removed scheduled task $Task." -ForegroundColor Green
    return
}

if (-not (Test-Path $pythonw)) {
    throw "Hermes venv not found at $pythonw. Run HermesSetup.exe first."
}

$tr = "`"$pythonw`" -m hermes"
schtasks /Create /F /TN $Task /SC ONLOGON /RL LIMITED /IT /TR $tr | Out-Null
Write-Host "Registered $Task to run at logon." -ForegroundColor Green
