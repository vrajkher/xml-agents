# Hermes Troubleshooting Guide

Symptom-first reference. Find your symptom, follow the fix.

## Installation

### "Windows protected your PC" dialog

Expected for unsigned installers. Click **More info** → **Run anyway**. If
your organisation blocks this via policy, ask IT to whitelist the SHA-256
hash printed in `installer/release_notes.txt`.

### "This app has been blocked by your system administrator"

Your machine has SmartScreen or AppLocker policies. Ask IT to allow
`HermesSetup.exe` or install from the PowerShell bootstrap instead:

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\bootstrap.ps1
```

### Installer hangs on "Installing Python"

Usually a slow or proxied internet connection. The installer waits up to 10
minutes per step. If it actually fails:

1. Close the installer.
2. Install Python 3.12 manually from <https://python.org/downloads>. Tick
   **Add python.exe to PATH** during install.
3. Re-run `HermesSetup.exe`. It detects the existing Python and skips that
   step.

### Installer hangs on "Cloning repository"

You're behind a corporate proxy that blocks Git. Set the proxy env vars
before re-running:

```powershell
setx HTTPS_PROXY "http://your.proxy:8080"
setx HTTP_PROXY  "http://your.proxy:8080"
```

Open a fresh console and re-run the installer.

### "Access denied" creating `%LOCALAPPDATA%\Hermes`

Run the installer as the currently logged-in user, not as a different admin
account. `%LOCALAPPDATA%` is per-user — installing as someone else puts
Hermes in the wrong profile.

### `pip install` fails with SSL / certificate error

Corporate MITM proxy with a custom CA. Add the company CA bundle:

```powershell
setx PIP_CERT "C:\path\to\company-ca-bundle.pem"
setx REQUESTS_CA_BUNDLE "C:\path\to\company-ca-bundle.pem"
```

## Tally integration

### "Cannot connect to Tally on 127.0.0.1:9000"

Check in order:

1. Is Tally Prime actually running? Look at the taskbar.
2. In Tally: **F1 → Settings → Connectivity → Client/Server configuration**.
   Set **TallyPrime is acting as** to **Both** and **Port** to **9000**.
3. Windows Firewall may be blocking loopback. Temporarily disable firewall
   and retry; if that fixes it, add an inbound rule for
   `tally.exe` on port 9000.
4. Another app using port 9000? Run `netstat -ano | findstr :9000`. If
   another process owns it, change Tally's port to 9001 and update
   `TALLY_PORT` in `%LOCALAPPDATA%\Hermes\.env`.

### "XML parse error" or "Tally returned empty response"

Tally sometimes returns empty bodies when the requested company isn't open.
Make sure the correct company is loaded in Tally before asking Hermes to
fetch data. Set `TALLY_COMPANY` in `.env` to pin a specific company.

### Hermes posts voucher but Tally shows nothing

You're in **Educational / demo** mode. Tally Educational won't accept
altering POST requests. Use a licensed Tally installation.

## Agent runtime

### Tray icon never appears

Open PowerShell and run:

```powershell
& "$env:LOCALAPPDATA\Hermes\venv\Scripts\python.exe" -m hermes --foreground
```

You'll see the real error. Most common: missing or invalid API key — run
`%LOCALAPPDATA%\Hermes\configure.bat` to re-enter it.

### "401 Unauthorized" or "Invalid API key"

Open `%LOCALAPPDATA%\Hermes\configure.bat` and paste a fresh key. Keys are
re-encrypted each time you save.

### "Rate limit exceeded"

Your LLM account is out of quota or throttled. Check your provider
dashboard. Hermes retries with exponential backoff up to 4 times, then
surfaces the error in the log.

### Agent slow / high CPU

- Check `%LOCALAPPDATA%\Hermes\logs\hermes.log` for a runaway loop.
- Open Task Manager → Details → `python.exe` — is it one process or many?
  If many, a previous run didn't exit cleanly. Run
  `%LOCALAPPDATA%\Hermes\stop.bat` then `start_hermes.bat`.

## Autostart

### Doesn't start at login

```powershell
schtasks /Query /TN "HermesAgent"
```

If the task is missing, re-run `scripts\register_autostart.ps1` as your user.
If it exists but is `Disabled`, re-enable in Task Scheduler.

### Want to disable autostart without uninstalling

```powershell
schtasks /Change /TN "HermesAgent" /DISABLE
```

## Collecting logs for support

Zip these and send to your administrator:

- `%LOCALAPPDATA%\Hermes\logs\*`
- `%LOCALAPPDATA%\Hermes\install.log`
- Output of `%LOCALAPPDATA%\Hermes\configure.bat --diagnostics`

Never include `secrets.dat` or the `.env` file — they contain your API keys.
