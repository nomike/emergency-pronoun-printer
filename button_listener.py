#!/usr/bin/env python3
"""Watch a GPIO push-button and run print_pronoun.py on each valid press.

Intended to run under systemd on a Raspberry Pi. Requires a `button` section in
config.yaml (see config.yaml.example).
"""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from print_pronoun import DEFAULT_CONFIG, ROOT, load_config

LOG = logging.getLogger("button_listener")


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


def require_button_config(config: dict[str, Any]) -> dict[str, Any]:
    button = config.get("button")
    if not isinstance(button, dict):
        raise ValueError(
            "config is missing a `button` mapping; copy keys from config.yaml.example"
        )
    if "gpio_pin" not in button:
        raise ValueError("button.gpio_pin is required")
    pull = str(button.get("pull", "up")).lower()
    if pull != "up":
        raise ValueError("button.pull must be 'up' (active-low NO wiring)")
    edge = str(button.get("edge", "falling")).lower()
    if edge != "falling":
        raise ValueError("button.edge must be 'falling' for active-low presses")
    return button


class PrintGate:
    """Serialize prints; enforce a cooldown after each job *finishes*."""

    def __init__(self, cooldown_seconds: float) -> None:
        self._cooldown = max(0.0, cooldown_seconds)
        self._lock = threading.Lock()
        self._busy = False
        self._cooldown_until = 0.0

    def try_acquire(self) -> bool:
        with self._lock:
            now = time.monotonic()
            if self._busy:
                LOG.info("Ignoring press: print already in progress")
                return False
            if now < self._cooldown_until:
                remaining = self._cooldown_until - now
                LOG.info("Ignoring press: cooldown (%.1fs left)", remaining)
                return False
            self._busy = True
            return True

    def release(self) -> None:
        with self._lock:
            self._busy = False
            self._cooldown_until = time.monotonic() + self._cooldown


def run_print(config_path: Path, python: Path) -> None:
    script = ROOT / "print_pronoun.py"
    cmd = [str(python), str(script), "-c", str(config_path)]
    LOG.info("Starting print: %s", " ".join(cmd))
    result = subprocess.run(cmd, cwd=str(ROOT), check=False)
    if result.returncode != 0:
        LOG.error("print_pronoun.py exited with %s", result.returncode)
    else:
        LOG.info("Print finished successfully")


def _run_job(
    gate: PrintGate,
    config_path: Path,
    python: Path,
    dry_run: bool,
) -> None:
    try:
        if dry_run:
            LOG.info("Dry run: would print (button press accepted)")
            return
        run_print(config_path, python)
    except Exception:  # noqa: BLE001 — keep the listener alive
        LOG.exception("Print job failed")
    finally:
        gate.release()


def on_press(
    gate: PrintGate,
    config_path: Path,
    python: Path,
    dry_run: bool,
) -> None:
    """Handle a press without blocking the GPIO callback thread.

    The job runs on its own thread so presses made while it runs are seen
    immediately (and dropped by the gate) instead of queueing up behind the
    callback and firing a second print once the first one finishes.
    """
    if not gate.try_acquire():
        return
    threading.Thread(
        target=_run_job,
        args=(gate, config_path, python, dry_run),
        name="print-job",
        daemon=True,
    ).start()


def listen(config_path: Path, dry_run: bool = False) -> None:
    config = load_config(config_path)
    button = require_button_config(config)

    pin = int(button["gpio_pin"])
    debounce_ms = float(button.get("debounce_ms", 50))
    cooldown = float(button.get("cooldown_seconds", 5))
    bounce_time = max(0.0, debounce_ms / 1000.0)

    try:
        from gpiozero import Button
        from gpiozero.pins.lgpio import LGPIOFactory
    except ImportError as exc:
        raise SystemExit(
            "gpiozero + lgpio are required on the Pi.\n"
            "Install distro packages and use a venv that can see them:\n"
            "  sudo apt install python3-gpiozero python3-lgpio\n"
            "  python3 -m venv --system-site-packages .venv\n"
            "Do not pip-install lgpio (needs a native build)."
        ) from exc

    gate = PrintGate(cooldown)
    python = Path(sys.executable)

    try:
        factory = LGPIOFactory()
        btn = Button(
            pin,
            pull_up=True,
            bounce_time=bounce_time,
            pin_factory=factory,
        )
    except Exception as exc:
        raise SystemExit(
            f"Could not open BCM GPIO {pin} via lgpio: {exc}\n"
            "On Raspberry Pi OS Bookworm/Trixie:\n"
            "  sudo apt install python3-lgpio python3-gpiozero\n"
            "  # venv must include system site-packages:\n"
            "  #   python3 -m venv --system-site-packages .venv\n"
            "  # or set include-system-site-packages = true in .venv/pyvenv.cfg\n"
            "Also ensure your user is in the gpio group (then re-login)."
        ) from exc

    LOG.info(
        "Listening on BCM %s (pull-up, debounce=%.0fms, cooldown=%.1fs)%s",
        pin,
        debounce_ms,
        cooldown,
        " [dry-run]" if dry_run else "",
    )

    btn.when_pressed = lambda: on_press(gate, config_path, python, dry_run)

    # Block forever; gpiozero callbacks run on the pin factory thread.
    threading.Event().wait()


def main() -> None:
    configure_logging()
    p = argparse.ArgumentParser(
        description=(
            "Watch a GPIO push-button and run print_pronoun.py on each press. "
            "Requires a `button` section in config.yaml."
        )
    )
    p.add_argument(
        "-c",
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help=f"Path to YAML config (default: {DEFAULT_CONFIG})",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Log accepted presses only; do not run print_pronoun.py.",
    )
    args = p.parse_args()

    if not args.config.is_file():
        p.error(f"config not found: {args.config}")

    try:
        listen(args.config, dry_run=args.dry_run)
    except KeyboardInterrupt:
        LOG.info("Stopped")
    except Exception as exc:  # noqa: BLE001 — top-level CLI boundary
        LOG.error("%s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
