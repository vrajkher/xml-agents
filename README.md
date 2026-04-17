# Hermes Agent — One-Click Installer (Windows)

Automated installer and runtime for the **Hermes Agent**, an AI assistant that
integrates with **Tally Prime / Tally ERP 9** for accounting workflow
automation. Designed for accounting professionals with no technical background —
the entire setup is driven by a single double-click.

## What you get

- `HermesSetup.bat` / `HermesSetup.exe` — one-click installer
- Automatic install of Python, Git, Hermes dependencies
- GUI configuration screen (API keys, Tally port, autostart)
- Tally XML/HTTP connector (auto-detected, default port 9000)
- Secure API-key storage via Windows DPAPI
- Start-menu shortcut and optional "run at login" registration

## Install (end-user)

1. Download `HermesSetup.exe` (or the `installer/` folder as a zip).
2. Double-click `HermesSetup.exe` — or right-click `installer\HermesSetup.bat`
   and choose **Run as administrator**.
3. Follow the on-screen prompts: pick your LLM provider, paste your API key,
   accept the default Tally port (9000) unless you've changed it.
4. Click **Finish**. Hermes starts in the background and appears in your
   system tray.

No command-line, no Python knowledge, no environment variables to set by hand.

## Repository layout

```
hermes/               # Agent runtime (Python package)
  agent.py            # Main agent loop
  config.py           # .env + DPAPI-backed secret storage
  llm.py              # Anthropic / OpenAI / Gemini provider abstraction
  logging_config.py   # Rotating file + console logging
  service.py          # Windows autostart via Task Scheduler
  tally/
    client.py         # HTTP/XML client for Tally gateway
    detector.py       # Detect installed Tally Prime / ERP 9
    schemas.py        # XML request builders

installer/
  HermesSetup.bat     # Double-click entry point
  bootstrap.ps1       # PowerShell bootstrap (installs Python/Git, clones)
  installer_gui.py    # Tkinter GUI — progress + configuration wizard
  installer.iss       # Inno Setup script (produces HermesSetup.exe)
  build_installer.ps1 # Build .exe on a Windows build machine

scripts/
  start_hermes.bat         # Start the agent manually
  register_autostart.ps1   # Register Windows Task Scheduler entry

requirements.txt
.env.example
QUICKSTART.md
TROUBLESHOOTING.md
```

## Build the installer (.exe)

On a Windows build machine with [Inno Setup 6](https://jrsoftware.org/isinfo.php)
installed and on `PATH`:

```powershell
cd installer
.\build_installer.ps1
```

This produces `installer\output\HermesSetup.exe`.

## Configuration

All runtime config lives in `%LOCALAPPDATA%\Hermes\.env`. API keys are written
encrypted via Windows DPAPI to `%LOCALAPPDATA%\Hermes\secrets.dat`; the plain
`.env` never contains them. See `.env.example` for all available keys.

## Uninstall

Use **Settings → Apps** or run `%LOCALAPPDATA%\Hermes\uninstall.bat`. This
removes the venv, scheduled task and start-menu shortcut. Logs and config are
preserved unless you pass `--purge`.

## Support

- Quick start for non-technical users: see `QUICKSTART.md`.
- Install failed / agent won't start: see `TROUBLESHOOTING.md`.
