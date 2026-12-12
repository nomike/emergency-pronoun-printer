#!/usr/bin/env python3
"""Pick a random pronoun set, render a label, and print it on a Brother QL printer.

Designed to run with no arguments using config.yaml. Extension points for a
Raspberry Pi push-button and offline WLED trigger live in prepare_print() /
trigger_animation() so those follow-ups can plug in without reshaping the flow.
"""

from __future__ import annotations

import argparse
import logging
import random
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import yaml

from render_text_png import parse_size, render_text_to_png

ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG = ROOT / "config.yaml"


def _silence_brother_ql_deprecation() -> None:
    """Quiet upstream noise: brother_ql 0.9.4 still imports its own legacy module.

    `brother_ql.conversion` / `BrotherQLRaster` pull in
    `brother_ql.devicedependent`, which logs a deprecation warning on import
    even though there is no public replacement path yet.
    """
    logging.getLogger("brother_ql.devicedependent").setLevel(logging.ERROR)


def load_config(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"config must be a mapping: {path}")
    return data


def resolve_path(base: Path, value: str | Path) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (base / p).resolve()


def load_pronouns(path: Path) -> list[str]:
    pronouns: list[str] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            pronouns.append(line)
    if not pronouns:
        raise ValueError(f"no pronouns found in {path}")
    return pronouns


def choose_pronoun(pronouns: list[str]) -> str:
    return random.choice(pronouns)


def trigger_animation(config: dict[str, Any]) -> None:
    """Signal the WLED controller that a print cycle is starting.

    Pulses a GPIO pin wired to the ESP32 button input (no WiFi needed).
    Does nothing unless `wled.enabled` is true.
    """
    wled = config.get("wled") or {}
    if not wled.get("enabled"):
        return
    from wled_trigger import pulse

    pulse(wled)


def wait_for_animation(config: dict[str, Any]) -> None:
    """Pause so a WLED animation can finish before the label prints."""
    wled = config.get("wled") or {}
    if not wled.get("enabled"):
        return
    delay = float(wled.get("animation_delay_seconds", 0))
    if delay > 0:
        print(f"WLED: waiting {delay:.1f}s for the animation", file=sys.stderr)
        time.sleep(delay)


def prepare_print(config: dict[str, Any]) -> None:
    """Hooks that run before rendering/printing (button debounce, WLED, …)."""
    wled = config.get("wled") or {}
    if not wled.get("enabled"):
        if wled:
            print(
                "WLED: disabled (wled.enabled is not true); skipping animation and delay",
                file=sys.stderr,
            )
        return
    trigger_animation(config)
    wait_for_animation(config)


def print_label(image: Path, printer: dict[str, Any]) -> None:
    backend = printer.get("backend", "pyusb")
    model = printer["model"]
    device = printer["device"]
    label = printer["label"]

    _silence_brother_ql_deprecation()
    from brother_ql.backends.helpers import send
    from brother_ql.conversion import convert
    from brother_ql.raster import BrotherQLRaster

    qlr = BrotherQLRaster(model)
    qlr.exception_on_warning = True
    instructions = convert(qlr=qlr, images=[str(image)], label=str(label), cut=True)
    send(
        instructions=instructions,
        printer_identifier=str(device),
        backend_identifier=str(backend),
        blocking=True,
    )


def run(config_path: Path, dry_run: bool = False, pronoun: str | None = None) -> str:
    config_dir = config_path.parent
    config = load_config(config_path)

    pronouns_path = resolve_path(config_dir, config.get("pronouns_file", "pronouns.txt"))
    pronouns = load_pronouns(pronouns_path)
    chosen = pronoun if pronoun is not None else choose_pronoun(pronouns)

    label_cfg = config.get("label") or {}
    size = parse_size(str(label_cfg.get("size", "956x165")))
    margin = int(label_cfg.get("margin", 3))
    style = str(label_cfg.get("style", "normal"))
    font_value = label_cfg.get("font")
    font = resolve_path(config_dir, font_value) if font_value else None

    with tempfile.TemporaryDirectory(prefix="pronoun-label-") as tmp:
        image_path = Path(tmp) / "label.png"
        render_text_to_png(
            text=chosen,
            output=image_path,
            size=size,
            margin=margin,
            font=font,
            style=style,
        )

        if dry_run:
            keep = ROOT / f"dry_run_{chosen.replace('/', '_')}.png"
            keep.write_bytes(image_path.read_bytes())
            print(f"Dry run: rendered {chosen!r} -> {keep}", file=sys.stderr)
            return chosen

        printer = config.get("printer") or {}
        for key in ("model", "device", "label"):
            if key not in printer:
                raise KeyError(f"printer.{key} missing in {config_path}")

        # Label is ready: play the WLED animation, wait for it, then print.
        prepare_print(config)
        print_label(image_path, printer)

    print(chosen)
    return chosen


def main() -> None:
    p = argparse.ArgumentParser(
        description=(
            "Select a random pronoun set from the configured list, render a "
            "label, and print it. With no arguments, uses config.yaml next to "
            "this script."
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
        help="Render only; write a PNG in the project dir and do not print.",
    )
    p.add_argument(
        "--pronoun",
        help="Print this pronoun set instead of choosing at random (for testing).",
    )
    args = p.parse_args()

    if not args.config.is_file():
        p.error(f"config not found: {args.config}")

    try:
        run(args.config, dry_run=args.dry_run, pronoun=args.pronoun)
    except Exception as exc:  # noqa: BLE001 — top-level CLI boundary
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
