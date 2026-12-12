"""Trigger a WLED animation by pulsing a GPIO line (acts like a pressed button).

The Pi drives the ESP32 button input: idle HIGH, pulse LOW for `pulse_ms`.
Wiring: Pi GND <-> ESP32 GND, Pi BCM pin --[1k]--> ESP32 button GPIO.
Add an external 10k pull-up to 3.3V on the ESP32 button GPIO so the line stays
HIGH while the Pi pin is released (e.g. after this process exits).
"""

from __future__ import annotations

import sys
import time
from typing import Any


def pulse(wled: dict[str, Any]) -> None:
    trigger = str(wled.get("trigger", "gpio")).lower()
    if trigger != "gpio":
        raise ValueError(f"wled.trigger {trigger!r} is not supported (only 'gpio')")
    if "gpio_pin" not in wled:
        raise ValueError("wled.gpio_pin is required when wled.enabled is true")

    pin = int(wled["gpio_pin"])
    pulse_ms = float(wled.get("pulse_ms", 100))

    try:
        from gpiozero import OutputDevice
        from gpiozero.pins.lgpio import LGPIOFactory
    except ImportError as exc:
        raise RuntimeError(
            "gpiozero + lgpio are required for the WLED trigger "
            "(sudo apt install python3-gpiozero python3-lgpio; "
            "venv needs --system-site-packages)"
        ) from exc

    # active_high=False: on() drives the pin LOW (button pressed), off() HIGH.
    device = OutputDevice(
        pin,
        active_high=False,
        initial_value=False,
        pin_factory=LGPIOFactory(),
    )
    try:
        print(f"WLED: pulsing BCM {pin} low for {pulse_ms:.0f} ms", file=sys.stderr)
        device.on()
        time.sleep(max(0.0, pulse_ms / 1000.0))
        device.off()
    finally:
        device.close()
