"""Detect installed Tally Prime / Tally ERP 9 on Windows."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class TallyInfo:
    installed: bool
    product: Optional[str] = None  # e.g. "Tally Prime" / "Tally ERP 9"
    install_path: Optional[Path] = None
    version: Optional[str] = None


_KNOWN_PATHS = [
    (r"C:\Program Files\TallyPrime", "Tally Prime"),
    (r"C:\Program Files (x86)\TallyPrime", "Tally Prime"),
    (r"C:\Program Files\Tally.ERP9", "Tally ERP 9"),
    (r"C:\Program Files (x86)\Tally.ERP9", "Tally ERP 9"),
    (r"C:\Tally.ERP9", "Tally ERP 9"),
]


def _detect_from_paths() -> Optional[TallyInfo]:
    for raw, product in _KNOWN_PATHS:
        p = Path(os.path.expandvars(raw))
        if p.exists() and (p / "tally.exe").exists():
            return TallyInfo(installed=True, product=product, install_path=p)
    return None


def _detect_from_registry() -> Optional[TallyInfo]:
    if sys.platform != "win32":
        return None
    try:
        import winreg  # type: ignore
    except ImportError:  # pragma: no cover
        return None

    keys = [
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, base in keys:
        try:
            with winreg.OpenKey(hive, base) as root:
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(root, i)
                    except OSError:
                        break
                    i += 1
                    try:
                        with winreg.OpenKey(root, sub) as k:
                            name, _ = winreg.QueryValueEx(k, "DisplayName")
                            if "Tally" not in name:
                                continue
                            try:
                                loc, _ = winreg.QueryValueEx(k, "InstallLocation")
                            except FileNotFoundError:
                                loc = None
                            try:
                                ver, _ = winreg.QueryValueEx(k, "DisplayVersion")
                            except FileNotFoundError:
                                ver = None
                            return TallyInfo(
                                installed=True,
                                product=name,
                                install_path=Path(loc) if loc else None,
                                version=ver,
                            )
                    except OSError:
                        continue
        except OSError:
            continue
    return None


def detect_tally() -> TallyInfo:
    """Best-effort detection. Returns ``TallyInfo(installed=False)`` if nothing found."""
    found = _detect_from_paths() or _detect_from_registry()
    return found or TallyInfo(installed=False)
