# Emergency pronoun printer

Art project that prints small labels with a random German or English personal
pronoun / neo-pronoun set on a Brother QL label printer. On a Raspberry Pi, a
GPIO push-button can trigger prints via a systemd-backed listener.

## Requirements

- Python 3.10+
- A Brother QL printer supported by [`brother_ql`](https://github.com/pklaus/brother_ql)
- On the Pi (button listener): user in the `gpio` group, plus distro packages
  `python3-gpiozero` and `python3-lgpio` (do **not** `pip install lgpio` —
  PyPI builds from source and needs swig/`Python.h`)
- Dependencies (prefer a venv):

**Desktop / non-Pi** (printer utilities only):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Raspberry Pi** (button listener needs system `lgpio`):

```bash
sudo apt install python3-gpiozero python3-lgpio
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Quick start

1. Copy the example config and edit it for your printer:

```bash
cp config.yaml.example config.yaml
```

   Set `printer.device` to your USB path (from `brother_ql -b pyusb discover`
   or the `usb://…` URL you already use). `config.yaml` is gitignored so local
   device IDs stay out of the repo.
2. Optionally extend [`pronouns.txt`](pronouns.txt) — one set per line
   (`sie/ihr`, `they/them`, `xier/xiem`, …). Comments (`#`) and blank lines
   are ignored.
3. Print a random label:

```bash
./print_pronoun.py
```

Useful flags:

```bash
./print_pronoun.py --dry-run              # render only, keep a PNG
./print_pronoun.py --pronoun "dey/deren"  # skip the random pick
./print_pronoun.py -c /path/to/config.yaml
```

The chosen pronoun set is printed to stdout after a successful print.

## Configuration

[`config.yaml.example`](config.yaml.example) is the template; copy it to
`config.yaml` (gitignored) and edit locally. Sections:

| Section | Purpose |
|---------|---------|
| `pronouns_file` | Path to the pronoun list |
| `label` | PNG size, margin, optional font/style |
| `printer` | `brother_ql` backend, model, USB device, label media |
| `button` | GPIO pin, debounce, cooldown for `button_listener.py` |
| `wled` | Offline ESP32 / WLED animation trigger (GPIO pulse + print delay) |

## Layout

| File | Role |
|------|------|
| `print_pronoun.py` | One-shot: pick → render → WLED animation + wait → print |
| `button_listener.py` | Watch GPIO and invoke `print_pronoun.py` |
| `wled_trigger.py` | Pulse a GPIO low to press the WLED button input |
| `render_text_png.py` | 1-bit PNG renderer (also usable standalone) |
| `pronouns.txt` | Pronoun sets |
| `config.yaml.example` | Template for local `config.yaml` |
| `deploy/emergency-pronoun-button.service` | systemd unit for the listener |

## Push-button (Raspberry Pi)

Use a **normally-open (NO)** momentary switch, **active-low**:

```text
  3.3V (internal pull-up)
      |
   BCM GPIO (e.g. 17) ---- NO button ---- GND
```

- Short cable: internal pull-up only (no external resistor).
- Long / noisy cable: **10 kΩ** from the GPIO pin to **3.3V**, still switch to GND.
- Never put 5V on a GPIO pin.

Minimal Pi setup:

1. Distro GPIO packages + venv that can import them (see Requirements above).
2. Uncomment and adjust the `button` section in `config.yaml` (`gpio_pin`,
   `debounce_ms`, `cooldown_seconds`).
3. Put the service user in the `gpio` group (once), then re-login:

```bash
sudo usermod -aG gpio epp
```

4. Test without printing:

```bash
.venv/bin/python button_listener.py --dry-run
```

If you already created a venv **without** `--system-site-packages`, either
recreate it with that flag, or set in `.venv/pyvenv.cfg`:

```text
include-system-site-packages = true
```

5. Install and enable the systemd unit (paths assume `/home/epp/…`; edit the
   unit if your checkout differs):

```bash
sudo cp deploy/emergency-pronoun-button.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now emergency-pronoun-button.service
```

Follow logs:

```bash
journalctl -u emergency-pronoun-button.service -f
```

Presses are ignored while a job (animation + print) is running, and for
`cooldown_seconds` after it **finishes**. Keep the cooldown small (1-3 s); the
job itself already blocks extra presses, so a long cooldown only makes the
button feel dead. After changing `button_listener.py` or the `button` section,
restart the listener: `sudo systemctl restart emergency-pronoun-button.service`.

## Standalone renderer

```bash
./render_text_png.py "er/ihm" --size 956x165 --margin 3 -o er_ihm.png
```

## WLED animation (offline)

The Pi presses a "virtual button" on the ESP32 by pulsing a GPIO low; no WiFi.
Idle HIGH, pulse LOW for `pulse_ms`.

```text
Pi GND ------------------------------ ESP32 GND
Pi BCM 27 ---[ 1 kΩ ]---+------------ ESP32 button GPIO
                        |
                  10 kΩ to 3.3V (ESP32 side)
```

- Share GND only; both sides are 3.3 V.
- The 10 kΩ pull-up keeps the line HIGH whenever the Pi pin is released (for
  example between runs, since `print_pronoun.py` exits after each print).
- In WLED: set that GPIO as a pushbutton (LED Preferences) and assign your
  one-shot playlist preset to short press (Time & Macros).

Enable it in `config.yaml` (it is off by default):

```yaml
wled:
  enabled: true
  trigger: gpio
  gpio_pin: 27
  pulse_ms: 100
  animation_delay_seconds: 3.5   # >= playlist duration, plus margin
```

Flow per press: render label → pulse GPIO → wait `animation_delay_seconds` →
print. Dry runs (`--dry-run`) never touch the GPIO. Edits to the `wled`, `label`
and `printer` sections apply on the next press (each press starts a fresh
`print_pronoun.py`); the `button` section is read once, so restart the listener
after changing it.

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
