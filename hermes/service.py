"""Register / unregister Hermes to start automatically at user login.

We use Task Scheduler (``schtasks``) rather than a Windows service so the
agent runs in the user session and can show a tray icon.  The task is
per-user — no admin rights required after install.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TASK_NAME = "HermesAgent"


def register_autostart(python_exe: Path, log_dir: Path) -> None:
    """Create a scheduled task that runs Hermes at user logon."""
    if sys.platform != "win32":
        raise RuntimeError("Autostart registration is Windows-only.")

    action = f'"{python_exe}" -m hermes'
    log_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "schtasks", "/Create", "/F",
        "/TN", TASK_NAME,
        "/SC", "ONLOGON",
        "/RL", "LIMITED",
        "/TR", action,
        "/IT",
    ]
    subprocess.run(cmd, check=True)


def unregister_autostart() -> None:
    if sys.platform != "win32":
        return
    subprocess.run(["schtasks", "/Delete", "/F", "/TN", TASK_NAME], check=False)


def is_registered() -> bool:
    if sys.platform != "win32":
        return False
    result = subprocess.run(
        ["schtasks", "/Query", "/TN", TASK_NAME],
        capture_output=True,
    )
    return result.returncode == 0
