# Emergency pronoun printer

Art project that prints small labels with a random German or English personal
pronoun / neo-pronoun set on a Brother QL label printer.

## Requirements

- Python 3.10+
- A Brother QL printer supported by [`brother_ql`](https://github.com/pklaus/brother_ql)
- Dependencies (prefer a venv):

```bash
python3 -m venv .venv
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
| `button` / `wled` | Commented stubs for the Raspberry Pi follow-ups |

YAML keeps printer USB IDs, label geometry, and later GPIO/WLED timing in one
place — better than hard-coding, and easy to tweak on a headless Pi without
editing Python.

## Layout

| File | Role |
|------|------|
| `print_pronoun.py` | Main entry: pick → (future WLED wait) → render → print |
| `render_text_png.py` | 1-bit PNG renderer (also usable standalone) |
| `pronouns.txt` | Pronoun sets |
| `config.yaml.example` | Template for local `config.yaml` |

`print_pronoun.py` calls `prepare_print()` before rendering. That hook already
contains `trigger_animation()` / `wait_for_animation()` placeholders so a
push-button listener and an offline GPIO pulse to a WLED/ESP32 controller can
slot in later without changing the print path.

## Standalone renderer

```bash
./render_text_png.py "er/ihm" --size 956x165 --margin 3 -o er_ihm.png
```

## Planned follow-ups

- Deploy on a headless Raspberry Pi (current Raspbian)
- GPIO push-button to trigger `print_pronoun.py`
- Offline WLED animation via GPIO (Pi → ESP32 as a button press), then delay
  before printing

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
