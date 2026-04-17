"""Configuration loading and secret storage.

The runtime reads plaintext settings from a ``.env`` file living in
``%LOCALAPPDATA%\\Hermes``.  API keys never touch the ``.env`` file — they're
kept in ``secrets.dat`` next to it, encrypted with Windows DPAPI (so only the
same Windows user on the same machine can decrypt them).

On non-Windows dev machines DPAPI is unavailable; we fall back to
``cryptography.fernet`` with a per-user key file so the test suite runs on
Linux/macOS.  The fallback is not considered secure for production use.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values

APP_NAME = "Hermes"


def app_dir() -> Path:
    """Return the per-user application directory (created if missing)."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


# ---------------------------------------------------------------------------
# Secret storage
# ---------------------------------------------------------------------------


def _secrets_path() -> Path:
    return app_dir() / "secrets.dat"


def _dpapi_protect(plaintext: bytes) -> bytes:
    import win32crypt  # type: ignore

    blob = win32crypt.CryptProtectData(plaintext, "Hermes secrets", None, None, None, 0)
    return base64.b64encode(blob)


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    import win32crypt  # type: ignore

    blob = base64.b64decode(ciphertext)
    _, plaintext = win32crypt.CryptUnprotectData(blob, None, None, None, 0)
    return plaintext


def _fernet_key_path() -> Path:
    return app_dir() / ".fernet.key"


def _fernet() -> "object":
    from cryptography.fernet import Fernet

    key_file = _fernet_key_path()
    if not key_file.exists():
        key_file.write_bytes(Fernet.generate_key())
        try:
            key_file.chmod(0o600)
        except OSError:
            pass
    return Fernet(key_file.read_bytes())


def save_secrets(secrets: dict[str, str]) -> None:
    """Write the secrets dict encrypted to disk."""
    plaintext = json.dumps(secrets, separators=(",", ":")).encode("utf-8")
    if sys.platform == "win32":
        blob = _dpapi_protect(plaintext)
    else:
        blob = _fernet().encrypt(plaintext)
    path = _secrets_path()
    path.write_bytes(blob)
    try:
        path.chmod(0o600)
    except OSError:
        pass


def load_secrets() -> dict[str, str]:
    path = _secrets_path()
    if not path.exists():
        return {}
    raw = path.read_bytes()
    try:
        if sys.platform == "win32":
            plaintext = _dpapi_unprotect(raw)
        else:
            plaintext = _fernet().decrypt(raw)
    except Exception:
        return {}
    try:
        return json.loads(plaintext.decode("utf-8"))
    except ValueError:
        return {}


# ---------------------------------------------------------------------------
# Config dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HermesConfig:
    llm_provider: str
    llm_model: Optional[str]
    llm_api_key: Optional[str]

    tally_host: str
    tally_port: int
    tally_company: Optional[str]
    tally_timeout: int

    log_level: str
    log_dir: Path
    log_max_bytes: int
    log_backups: int

    tray: bool
    ui_port: int

    source: Path

    @property
    def default_model(self) -> str:
        return {
            "anthropic": "claude-sonnet-4-6",
            "openai": "gpt-4o",
            "gemini": "gemini-2.0-flash",
        }.get(self.llm_provider, "claude-sonnet-4-6")

    @property
    def resolved_model(self) -> str:
        return self.llm_model or self.default_model


def _expand(path_like: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(path_like)))


def _get(env: dict[str, str | None], key: str, default: str) -> str:
    value = env.get(key)
    return value if value not in (None, "") else default


def load_config(env_file: Optional[Path] = None) -> HermesConfig:
    """Load config from ``.env`` and secrets file, with environment overrides."""
    env_file = env_file or (app_dir() / ".env")

    # Merge (lowest-to-highest priority): .env file, then os.environ.
    merged: dict[str, str | None] = {}
    if env_file.exists():
        merged.update(dotenv_values(env_file))
    for key in (
        "LLM_PROVIDER", "LLM_MODEL",
        "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY",
        "TALLY_HOST", "TALLY_PORT", "TALLY_COMPANY", "TALLY_TIMEOUT",
        "HERMES_LOG_LEVEL", "HERMES_LOG_DIR",
        "HERMES_LOG_MAX_BYTES", "HERMES_LOG_BACKUPS",
        "HERMES_TRAY", "HERMES_UI_PORT",
    ):
        if key in os.environ:
            merged[key] = os.environ[key]

    secrets = load_secrets()

    provider = _get(merged, "LLM_PROVIDER", "anthropic").lower()
    api_key = secrets.get(_provider_key_name(provider)) or merged.get(_provider_key_name(provider)) or None

    log_dir = _expand(_get(merged, "HERMES_LOG_DIR", str(app_dir() / "logs")))
    log_dir.mkdir(parents=True, exist_ok=True)

    return HermesConfig(
        llm_provider=provider,
        llm_model=merged.get("LLM_MODEL") or None,
        llm_api_key=api_key,
        tally_host=_get(merged, "TALLY_HOST", "127.0.0.1"),
        tally_port=int(_get(merged, "TALLY_PORT", "9000")),
        tally_company=merged.get("TALLY_COMPANY") or None,
        tally_timeout=int(_get(merged, "TALLY_TIMEOUT", "30")),
        log_level=_get(merged, "HERMES_LOG_LEVEL", "INFO").upper(),
        log_dir=log_dir,
        log_max_bytes=int(_get(merged, "HERMES_LOG_MAX_BYTES", str(10 * 1024 * 1024))),
        log_backups=int(_get(merged, "HERMES_LOG_BACKUPS", "5")),
        tray=_get(merged, "HERMES_TRAY", "true").lower() in ("1", "true", "yes", "on"),
        ui_port=int(_get(merged, "HERMES_UI_PORT", "7878")),
        source=env_file,
    )


def _provider_key_name(provider: str) -> str:
    return {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "gemini": "GEMINI_API_KEY",
    }.get(provider, "ANTHROPIC_API_KEY")


def write_env_template(target: Path, template: Path) -> None:
    """Copy ``template`` to ``target`` if ``target`` doesn't already exist."""
    if target.exists():
        return
    target.write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
