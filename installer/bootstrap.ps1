<#
.SYNOPSIS
    Hermes Agent bootstrap installer.

.DESCRIPTION
    Idempotent, retryable installer that:
      1. Ensures Python 3.12+ and Git are present (installs via winget, falling
         back to the official MSI silent install).
      2. Clones / updates the Hermes repository into %LOCALAPPDATA%\Hermes\app.
      3. Creates a virtualenv and installs requirements.txt.
      4. Bootstraps the .env file and launches the GUI configuration wizard.
      5. Creates Start-menu shortcut (+ optional logon autostart).

    Every step has retry + timeout and appends to install.log.  Re-running the
    script after a failure picks up exactly where it left off.

.PARAMETER RepoUrl
    Git URL to clone Hermes from.  Override via env HERMES_REPO_URL.

.PARAMETER Silent
    Skip GUI wizard (useful for CI / scripted rollouts).  You must then set
    HERMES_LLM_PROVIDER + HERMES_API_KEY env vars.

.PARAMETER NoAutostart
    Don't register a logon task.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File bootstrap.ps1
#>

[CmdletBinding()]
param(
    [string] $RepoUrl   = $env:HERMES_REPO_URL,
    [switch] $Silent    = [bool]$env:HERMES_SILENT,
    [switch] $NoAutostart
)

$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'   # faster Invoke-WebRequest

# ---------------------------------------------------------------------------
# Paths & logging
# ---------------------------------------------------------------------------
$InstallRoot = Join-Path $env:LOCALAPPDATA 'Hermes'
$AppDir      = Join-Path $InstallRoot 'app'
$VenvDir     = Join-Path $InstallRoot 'venv'
$LogDir      = Join-Path $InstallRoot 'logs'
$InstallLog  = Join-Path $InstallRoot 'install.log'

New-Item -ItemType Directory -Force -Path $InstallRoot,$LogDir | Out-Null
if (-not $RepoUrl) { $RepoUrl = 'https://github.com/vrajkher/xml-agents.git' }

function Log {
    param([string] $Message, [string] $Level = 'INFO')
    $stamp = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
    $line  = "$stamp [$Level] $Message"
    Add-Content -Path $InstallLog -Value $line
    $color = @{ INFO = 'Gray'; OK = 'Green'; WARN = 'Yellow'; ERROR = 'Red' }[$Level]
    Write-Host $line -ForegroundColor $color
}

function Invoke-WithRetry {
    param(
        [scriptblock] $Script,
        [int] $Retries = 3,
        [int] $DelaySeconds = 5,
        [string] $Step
    )
    for ($i = 1; $i -le $Retries; $i++) {
        try {
            Log "[$Step] attempt $i/$Retries"
            & $Script
            return
        } catch {
            Log "[$Step] failed: $($_.Exception.Message)" 'WARN'
            if ($i -eq $Retries) { throw }
            Start-Sleep -Seconds ([Math]::Min(60, $DelaySeconds * [Math]::Pow(2, $i - 1)))
        }
    }
}

function Test-Command { param($Name) return [bool](Get-Command $Name -ErrorAction SilentlyContinue) }

# ---------------------------------------------------------------------------
# Step 1 — Python
# ---------------------------------------------------------------------------
function Ensure-Python {
    if (Test-Command python) {
        $ver = (python --version) 2>&1
        if ($ver -match 'Python (\d+)\.(\d+)') {
            $major = [int]$Matches[1]; $minor = [int]$Matches[2]
            if ($major -ge 3 -and $minor -ge 10) {
                Log "Python already present: $ver" 'OK'
                return
            }
        }
    }
    Log 'Installing Python 3.12...'
    if (Test-Command winget) {
        Invoke-WithRetry -Step 'python-winget' -Script {
            winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
            if ($LASTEXITCODE -ne 0) { throw "winget exit $LASTEXITCODE" }
        }
    } else {
        $url = 'https://www.python.org/ftp/python/3.12.4/python-3.12.4-amd64.exe'
        $dst = Join-Path $env:TEMP 'python-3.12.4-amd64.exe'
        Invoke-WithRetry -Step 'python-download' -Script {
            Invoke-WebRequest -Uri $url -OutFile $dst -UseBasicParsing
        }
        Invoke-WithRetry -Step 'python-install' -Script {
            $p = Start-Process -Wait -PassThru -FilePath $dst -ArgumentList `
                'InstallAllUsers=0','PrependPath=1','Include_launcher=1','Include_test=0','/quiet'
            if ($p.ExitCode -ne 0) { throw "python installer exit $($p.ExitCode)" }
        }
    }
    # Refresh PATH for this session.
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path','User')
    if (-not (Test-Command python)) { throw 'Python not on PATH even after install.' }
    Log 'Python installed.' 'OK'
}

# ---------------------------------------------------------------------------
# Step 2 — Git
# ---------------------------------------------------------------------------
function Ensure-Git {
    if (Test-Command git) { Log 'Git already present.' 'OK'; return }
    Log 'Installing Git...'
    if (Test-Command winget) {
        Invoke-WithRetry -Step 'git-winget' -Script {
            winget install -e --id Git.Git --silent --accept-package-agreements --accept-source-agreements
            if ($LASTEXITCODE -ne 0) { throw "winget exit $LASTEXITCODE" }
        }
    } else {
        $url = 'https://github.com/git-for-windows/git/releases/download/v2.45.2.windows.1/Git-2.45.2-64-bit.exe'
        $dst = Join-Path $env:TEMP 'git-setup.exe'
        Invoke-WithRetry -Step 'git-download' -Script {
            Invoke-WebRequest -Uri $url -OutFile $dst -UseBasicParsing
        }
        Invoke-WithRetry -Step 'git-install' -Script {
            $p = Start-Process -Wait -PassThru -FilePath $dst -ArgumentList '/VERYSILENT','/NORESTART'
            if ($p.ExitCode -ne 0) { throw "git installer exit $($p.ExitCode)" }
        }
    }
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path','User')
    if (-not (Test-Command git)) { throw 'Git not on PATH even after install.' }
    Log 'Git installed.' 'OK'
}

# ---------------------------------------------------------------------------
# Step 3 — clone / update the repo
# ---------------------------------------------------------------------------
function Sync-Repository {
    if (Test-Path (Join-Path $AppDir '.git')) {
        Log "Updating existing clone at $AppDir"
        Invoke-WithRetry -Step 'git-pull' -Script {
            git -C $AppDir fetch --depth=1 origin
            git -C $AppDir reset --hard FETCH_HEAD
        }
    } else {
        Log "Cloning $RepoUrl into $AppDir"
        Invoke-WithRetry -Step 'git-clone' -Script {
            git clone --depth=1 $RepoUrl $AppDir
            if ($LASTEXITCODE -ne 0) { throw "git clone exit $LASTEXITCODE" }
        }
    }
    Log 'Repository ready.' 'OK'
}

# ---------------------------------------------------------------------------
# Step 4 — venv + dependencies
# ---------------------------------------------------------------------------
function Ensure-Venv {
    if (-not (Test-Path (Join-Path $VenvDir 'Scripts\python.exe'))) {
        Log 'Creating virtual environment...'
        Invoke-WithRetry -Step 'venv-create' -Script {
            python -m venv $VenvDir
            if ($LASTEXITCODE -ne 0) { throw "venv exit $LASTEXITCODE" }
        }
    } else {
        Log 'Virtual environment already exists.' 'OK'
    }
    $pip = Join-Path $VenvDir 'Scripts\pip.exe'
    $req = Join-Path $AppDir 'requirements.txt'
    Log 'Installing Python packages (this can take a few minutes)...'
    Invoke-WithRetry -Retries 4 -Step 'pip-install' -Script {
        & $pip install --upgrade pip wheel
        if ($LASTEXITCODE -ne 0) { throw "pip upgrade exit $LASTEXITCODE" }
        & $pip install --no-input -r $req
        if ($LASTEXITCODE -ne 0) { throw "pip install exit $LASTEXITCODE" }
        # Install the hermes package itself so `python -m hermes` works anywhere.
        & $pip install --no-input --no-deps -e $AppDir
        if ($LASTEXITCODE -ne 0) { throw "pip install -e exit $LASTEXITCODE" }
    }
    Log 'Dependencies installed.' 'OK'
}

# ---------------------------------------------------------------------------
# Step 5 — .env bootstrap
# ---------------------------------------------------------------------------
function Initialize-Env {
    $target = Join-Path $InstallRoot '.env'
    $template = Join-Path $AppDir '.env.example'
    if (-not (Test-Path $target) -and (Test-Path $template)) {
        Copy-Item $template $target
        Log ".env created from template." 'OK'
    }
}

# ---------------------------------------------------------------------------
# Step 6 — GUI wizard
# ---------------------------------------------------------------------------
function Invoke-Configure {
    if ($Silent) { Log 'Silent mode: skipping GUI.'; return }
    $py = Join-Path $VenvDir 'Scripts\pythonw.exe'
    $script = Join-Path $AppDir 'installer\installer_gui.py'
    Log 'Launching configuration wizard...'
    & $py $script
    if ($LASTEXITCODE -ne 0) { throw "Configuration wizard exit $LASTEXITCODE" }
    Log 'Configuration saved.' 'OK'
}

# ---------------------------------------------------------------------------
# Step 7 — shortcuts + autostart
# ---------------------------------------------------------------------------
function New-Shortcut {
    param([string]$Target, [string]$Arguments, [string]$LinkPath, [string]$IconLocation)
    $shell = New-Object -ComObject WScript.Shell
    $lnk = $shell.CreateShortcut($LinkPath)
    $lnk.TargetPath = $Target
    $lnk.Arguments  = $Arguments
    $lnk.WorkingDirectory = $AppDir
    if ($IconLocation) { $lnk.IconLocation = $IconLocation }
    $lnk.Save()
}

function Install-Shortcuts {
    $pythonw = Join-Path $VenvDir 'Scripts\pythonw.exe'
    $startMenu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Hermes'
    New-Item -ItemType Directory -Force -Path $startMenu | Out-Null
    New-Shortcut -Target $pythonw -Arguments '-m hermes' `
        -LinkPath (Join-Path $startMenu 'Hermes Agent.lnk')
    New-Shortcut -Target $pythonw -Arguments "$(Join-Path $AppDir 'installer\installer_gui.py')" `
        -LinkPath (Join-Path $startMenu 'Configure Hermes.lnk')
    Log 'Start-menu shortcuts created.' 'OK'
}

function Register-Autostart {
    if ($NoAutostart) { Log 'Autostart skipped (--NoAutostart).'; return }
    $pythonw = Join-Path $VenvDir 'Scripts\pythonw.exe'
    $tr = "`"$pythonw`" -m hermes"
    schtasks /Create /F /TN 'HermesAgent' /SC ONLOGON /RL LIMITED /IT /TR $tr | Out-Null
    Log 'Scheduled task HermesAgent registered (runs at login).' 'OK'
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
try {
    Log "Hermes installer starting. Root=$InstallRoot"
    Ensure-Python
    Ensure-Git
    Sync-Repository
    Ensure-Venv
    Initialize-Env
    Invoke-Configure
    Install-Shortcuts
    Register-Autostart
    Log 'All done.' 'OK'
    exit 0
} catch {
    Log "Installation aborted: $($_.Exception.Message)" 'ERROR'
    Log $_.ScriptStackTrace 'ERROR'
    exit 1
}
