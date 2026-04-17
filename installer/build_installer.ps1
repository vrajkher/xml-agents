<#
.SYNOPSIS
    Build HermesSetup.exe from a Windows build machine.

.DESCRIPTION
    Requires Inno Setup 6 (iscc.exe) on PATH.  Produces
    installer\output\HermesSetup.exe.

    Optionally also builds a single-file PyInstaller executable of the
    configuration wizard (installer\output\HermesConfigure.exe) which is
    handy for running configuration after install without needing Python on
    PATH.
#>

[CmdletBinding()]
param(
    [switch] $WithPyInstaller,
    [string] $SignToolPath,
    [string] $SignCertFile,
    [securestring] $SignCertPassword
)

$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (Test-Path 'output') { Remove-Item -Recurse -Force 'output' }
    New-Item -ItemType Directory -Path 'output' | Out-Null

    if ($WithPyInstaller) {
        Write-Host 'Building HermesConfigure.exe (PyInstaller)...' -ForegroundColor Cyan
        python -m venv build-venv
        .\build-venv\Scripts\pip install --upgrade pip pyinstaller
        .\build-venv\Scripts\pip install -r ..\requirements.txt
        .\build-venv\Scripts\pyinstaller --noconfirm --clean --onefile --windowed `
            --name HermesConfigure --distpath output --workpath build --specpath build `
            installer_gui.py
    }

    if (-not (Get-Command iscc -ErrorAction SilentlyContinue)) {
        throw "iscc.exe (Inno Setup 6) not found on PATH. Install from https://jrsoftware.org/isinfo.php."
    }

    Write-Host 'Compiling Inno Setup installer...' -ForegroundColor Cyan
    iscc installer.iss
    if ($LASTEXITCODE -ne 0) { throw "iscc exit $LASTEXITCODE" }

    if ($SignToolPath) {
        if (-not $SignCertFile) { throw 'SignCertFile is required when SignToolPath is set.' }
        Write-Host 'Signing installer...' -ForegroundColor Cyan
        $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
            [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SignCertPassword))
        & $SignToolPath sign /fd SHA256 /f $SignCertFile /p $plain `
            /tr http://timestamp.digicert.com /td SHA256 output\HermesSetup.exe
    }

    Write-Host 'Build complete:' -ForegroundColor Green
    Get-ChildItem output
} finally {
    Pop-Location
}
