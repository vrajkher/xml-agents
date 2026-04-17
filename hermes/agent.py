"""Hermes agent — orchestrates LLM + Tally to answer accounting questions."""

from __future__ import annotations

import logging
import signal
import sys
import threading
import time
from typing import Optional

from .config import HermesConfig
from .llm import LLMError, build_provider
from .tally.client import TallyClient, TallyError

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are Hermes, an AI assistant for accounting professionals using Tally Prime
or Tally ERP 9. You can:

- Answer questions about ledgers, trial balance, vouchers, stock items.
- Draft voucher XML for the user to approve before posting.
- Explain Tally errors in plain English.

Never invent account names or amounts. If a fact isn't available from Tally,
say so and ask the user. Keep responses short and practical — accountants are
busy.
"""


class HermesAgent:
    def __init__(self, cfg: HermesConfig) -> None:
        self.cfg = cfg
        self.tally = TallyClient(cfg.tally_host, cfg.tally_port, cfg.tally_timeout)
        self._llm = None  # lazy — avoid import cost if agent isn't actually used
        self._stop = threading.Event()

    @property
    def llm(self):  # noqa: ANN201
        if self._llm is None:
            self._llm = build_provider(self.cfg)
        return self._llm

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def ask(self, question: str) -> str:
        """Answer a natural-language accounting question."""
        context = self._collect_context()
        full_user = f"Context from Tally:\n{context}\n\nUser question:\n{question}"
        try:
            return self.llm.chat(SYSTEM_PROMPT, full_user)
        except LLMError as exc:
            return f"LLM error: {exc}"

    def _collect_context(self) -> str:
        """Pull a tiny slice of Tally state the LLM can ground answers in."""
        lines: list[str] = []
        try:
            company = self.tally.current_company()
            lines.append(f"Current company: {company or '(none open)'}")
        except TallyError as exc:
            lines.append(f"Tally unreachable: {exc}")
            return "\n".join(lines)

        try:
            ledgers = self.tally.list_ledgers(self.cfg.tally_company)
            if ledgers:
                preview = ", ".join(ledgers[:20])
                suffix = f" (+{len(ledgers) - 20} more)" if len(ledgers) > 20 else ""
                lines.append(f"Ledgers: {preview}{suffix}")
        except TallyError as exc:
            lines.append(f"Could not list ledgers: {exc}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Runtime
    # ------------------------------------------------------------------

    def run(self, tray: bool = True) -> None:
        """Main event loop. Blocks until stopped."""
        signal.signal(signal.SIGINT, lambda *_: self.stop())
        if sys.platform != "win32":
            signal.signal(signal.SIGTERM, lambda *_: self.stop())

        log.info(
            "Hermes starting (provider=%s, model=%s, tally=%s:%s)",
            self.cfg.llm_provider, self.cfg.resolved_model,
            self.cfg.tally_host, self.cfg.tally_port,
        )

        if tray:
            self._run_tray()
        else:
            self._run_headless()

    def stop(self) -> None:
        log.info("Hermes stopping")
        self._stop.set()

    def _run_headless(self) -> None:
        # Heartbeat loop; poll Tally every minute so logs show health.
        while not self._stop.is_set():
            ok = self.tally.ping()
            log.debug("Tally ping: %s", "ok" if ok else "fail")
            if self._stop.wait(60):
                break

    def _run_tray(self) -> None:
        try:
            import pystray
            from PIL import Image, ImageDraw
        except ImportError:
            log.warning("pystray/Pillow not available — running headless")
            return self._run_headless()

        img = Image.new("RGB", (64, 64), "white")
        draw = ImageDraw.Draw(img)
        draw.ellipse((4, 4, 60, 60), fill="#1f6feb")
        draw.text((20, 20), "H", fill="white")

        def _open_chat(_icon, _item):
            import webbrowser
            webbrowser.open(f"http://127.0.0.1:{self.cfg.ui_port}/")

        def _view_logs(_icon, _item):
            import subprocess
            subprocess.Popen(["notepad.exe", str(self.cfg.log_dir / "hermes.log")])

        def _quit(icon, _item):
            self.stop()
            icon.stop()

        menu = pystray.Menu(
            pystray.MenuItem("Open chat", _open_chat, default=True),
            pystray.MenuItem("View logs", _view_logs),
            pystray.MenuItem("Quit", _quit),
        )
        icon = pystray.Icon("Hermes", img, "Hermes Agent", menu)

        worker = threading.Thread(target=self._run_headless, daemon=True)
        worker.start()
        icon.run()
