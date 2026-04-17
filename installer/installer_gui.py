"""Tkinter configuration wizard.

The PowerShell bootstrap calls this with ``pythonw.exe installer_gui.py`` once
the environment is prepared.  The wizard:

- shows overall install progress (driven by install.log tailing);
- collects LLM provider + API key;
- collects Tally host/port + tests the connection;
- writes a plain .env and an encrypted secrets.dat via ``hermes.config``.

Designed to run from the Hermes virtualenv so all runtime deps (including
``hermes``) are importable.
"""

from __future__ import annotations

import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable

# Allow running the script directly from the cloned repo.
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hermes.config import app_dir, load_config, save_secrets  # noqa: E402
from hermes.tally.client import TallyClient, TallyError  # noqa: E402

PROVIDERS = [("Anthropic (Claude)", "anthropic"), ("OpenAI (GPT)", "openai"), ("Google Gemini", "gemini")]


class Wizard(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Hermes Agent — Setup")
        self.geometry("520x460")
        self.resizable(False, False)
        self._cfg = load_config()
        self._build()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass

        header = ttk.Label(
            self, text="Welcome to Hermes", font=("Segoe UI", 18, "bold")
        )
        header.pack(pady=(18, 2))
        ttk.Label(
            self, text="A few quick settings and you're done.", foreground="#555"
        ).pack(pady=(0, 14))

        frame = ttk.LabelFrame(self, text="LLM provider")
        frame.pack(fill="x", padx=18, pady=6)

        self.provider = tk.StringVar(value=self._cfg.llm_provider)
        for i, (label, value) in enumerate(PROVIDERS):
            ttk.Radiobutton(frame, text=label, value=value, variable=self.provider).grid(
                row=0, column=i, padx=6, pady=6, sticky="w"
            )

        ttk.Label(frame, text="API key:").grid(row=1, column=0, sticky="w", padx=6, pady=(8, 4))
        self.api_key = tk.StringVar(value="")
        entry = ttk.Entry(frame, textvariable=self.api_key, show="•", width=50)
        entry.grid(row=1, column=1, columnspan=2, sticky="we", padx=6, pady=(8, 4))
        ttk.Label(frame, text="Stored encrypted via Windows DPAPI.", foreground="#777").grid(
            row=2, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 6)
        )

        tally = ttk.LabelFrame(self, text="Tally connection")
        tally.pack(fill="x", padx=18, pady=6)

        ttk.Label(tally, text="Host").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        self.host = tk.StringVar(value=self._cfg.tally_host)
        ttk.Entry(tally, textvariable=self.host, width=20).grid(row=0, column=1, sticky="w")

        ttk.Label(tally, text="Port").grid(row=0, column=2, sticky="w", padx=6)
        self.port = tk.StringVar(value=str(self._cfg.tally_port))
        ttk.Entry(tally, textvariable=self.port, width=8).grid(row=0, column=3, sticky="w")

        self.test_btn = ttk.Button(tally, text="Test connection", command=self._test_tally)
        self.test_btn.grid(row=1, column=0, padx=6, pady=8, sticky="w")
        self.test_result = ttk.Label(tally, text="", foreground="#1f6feb")
        self.test_result.grid(row=1, column=1, columnspan=3, sticky="w")

        runtime = ttk.LabelFrame(self, text="Runtime")
        runtime.pack(fill="x", padx=18, pady=6)
        self.autostart = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            runtime, text="Start Hermes automatically when I log in",
            variable=self.autostart,
        ).pack(anchor="w", padx=6, pady=6)

        self.status = ttk.Label(self, text="", foreground="#b33")
        self.status.pack(fill="x", padx=18, pady=(4, 0))
        self.progress = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.progress.pack(fill="x", padx=18, pady=(6, 8))

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=18, pady=(2, 14))
        ttk.Button(bar, text="Cancel", command=self._cancel).pack(side="right", padx=4)
        self.finish_btn = ttk.Button(bar, text="Finish", command=self._finish)
        self.finish_btn.pack(side="right", padx=4)

    # ------------------------------------------------------------------
    def _in_thread(self, fn: Callable[[], None]) -> None:
        threading.Thread(target=fn, daemon=True).start()

    def _test_tally(self) -> None:
        self.test_result.configure(text="Testing…", foreground="#555")
        self.test_btn.state(["disabled"])

        def work() -> None:
            try:
                client = TallyClient(self.host.get().strip(), int(self.port.get().strip()))
                company = client.current_company()
                msg = f"OK — company: {company or '(none open)'}"
                colour = "#1f8f3a"
            except (TallyError, ValueError) as exc:
                msg = f"Failed: {exc}"
                colour = "#b33"
            self.after(0, lambda: self._after_test(msg, colour))

        self._in_thread(work)

    def _after_test(self, msg: str, colour: str) -> None:
        self.test_result.configure(text=msg, foreground=colour)
        self.test_btn.state(["!disabled"])

    # ------------------------------------------------------------------
    def _finish(self) -> None:
        if not self.api_key.get().strip():
            messagebox.showerror("Missing API key", "Please paste an API key before continuing.")
            return
        try:
            port = int(self.port.get().strip())
        except ValueError:
            messagebox.showerror("Invalid port", "Tally port must be a number.")
            return

        self.finish_btn.state(["disabled"])
        self.status.configure(text="Saving configuration…", foreground="#1f6feb")
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)
        self._in_thread(lambda: self._save(port))

    def _save(self, port: int) -> None:
        try:
            self._write_env(port)
            self._write_secret()
            if self.autostart.get() and sys.platform == "win32":
                from hermes.service import register_autostart  # local import

                venv_python = Path(sys.executable)
                register_autostart(venv_python, self._cfg.log_dir)
        except Exception as exc:  # noqa: BLE001
            self.after(0, lambda: self._fail(exc))
            return
        self.after(0, self._done)

    def _write_env(self, port: int) -> None:
        env_path = app_dir() / ".env"
        lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
        overrides = {
            "LLM_PROVIDER": self.provider.get(),
            "TALLY_HOST": self.host.get().strip(),
            "TALLY_PORT": str(port),
        }
        seen: set[str] = set()
        out: list[str] = []
        for line in lines:
            if "=" not in line or line.lstrip().startswith("#"):
                out.append(line); continue
            key = line.split("=", 1)[0].strip()
            if key in overrides:
                out.append(f"{key}={overrides[key]}")
                seen.add(key)
            else:
                out.append(line)
        for k, v in overrides.items():
            if k not in seen:
                out.append(f"{k}={v}")
        env_path.write_text("\n".join(out) + "\n", encoding="utf-8")

    def _write_secret(self) -> None:
        key_name = {
            "anthropic": "ANTHROPIC_API_KEY",
            "openai": "OPENAI_API_KEY",
            "gemini": "GEMINI_API_KEY",
        }[self.provider.get()]
        save_secrets({key_name: self.api_key.get().strip()})

    def _done(self) -> None:
        self.progress.stop()
        self.progress.configure(mode="determinate", value=100)
        self.status.configure(text="All done. You can close this window.", foreground="#1f8f3a")
        messagebox.showinfo(
            "Hermes ready",
            "Hermes is configured and will start automatically.\n\n"
            "Look for the tray icon near the clock.",
        )
        self.destroy()

    def _fail(self, exc: BaseException) -> None:
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.status.configure(text=f"Error: {exc}", foreground="#b33")
        self.finish_btn.state(["!disabled"])
        messagebox.showerror("Configuration failed", str(exc))

    def _cancel(self) -> None:
        if messagebox.askyesno("Cancel setup", "Quit the installer? You can re-run it later."):
            self.destroy()
            sys.exit(2)


def run_configure() -> None:
    Wizard().mainloop()


if __name__ == "__main__":
    run_configure()
