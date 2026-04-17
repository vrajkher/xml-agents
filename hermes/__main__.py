"""Command-line entry point: `python -m hermes` / `hermes`."""

from __future__ import annotations

import sys

import click

from . import __version__
from .agent import HermesAgent
from .config import load_config
from .logging_config import configure_logging
from .tally.client import TallyClient
from .tally.detector import detect_tally


@click.group(invoke_without_command=True)
@click.option("--foreground", is_flag=True, help="Run the agent in the foreground (no tray).")
@click.version_option(__version__, prog_name="hermes")
@click.pass_context
def main(ctx: click.Context, foreground: bool) -> None:
    """Hermes Agent — run with no subcommand to start the agent."""
    if ctx.invoked_subcommand is not None:
        return
    cfg = load_config()
    configure_logging(cfg)
    agent = HermesAgent(cfg)
    agent.run(tray=cfg.tray and not foreground)


@main.command("doctor")
def doctor() -> None:
    """Check configuration, Tally connectivity and LLM credentials."""
    cfg = load_config()
    configure_logging(cfg)

    click.echo(f"Hermes {__version__}")
    click.echo(f"  Config file : {cfg.source}")
    click.echo(f"  LLM provider: {cfg.llm_provider} ({cfg.llm_model or 'default'})")
    click.echo(f"  LLM key set : {'yes' if cfg.llm_api_key else 'NO'}")

    info = detect_tally()
    if info.installed:
        click.echo(f"  Tally found : {info.product} at {info.install_path}")
    else:
        click.echo("  Tally found : no (install detection only — gateway may still work)")

    client = TallyClient(cfg.tally_host, cfg.tally_port, timeout=cfg.tally_timeout)
    try:
        company = client.current_company()
        click.echo(f"  Tally gateway: OK (company = {company or 'none open'})")
    except Exception as exc:  # noqa: BLE001
        click.echo(f"  Tally gateway: FAIL ({exc})", err=True)
        sys.exit(2)


@main.command("configure")
def configure_cmd() -> None:
    """Open the configuration wizard (Tkinter)."""
    import importlib.util
    from pathlib import Path

    # installer_gui.py lives alongside the hermes/ package in the installed tree
    # (%LOCALAPPDATA%\Hermes\app\installer\installer_gui.py).
    pkg_root = Path(__file__).resolve().parent.parent
    script = pkg_root / "installer" / "installer_gui.py"
    if not script.exists():
        click.echo(f"Configuration wizard not found at {script}", err=True)
        sys.exit(1)
    spec = importlib.util.spec_from_file_location("installer_gui", script)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    assert spec and spec.loader
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    module.run_configure()


if __name__ == "__main__":
    main()
