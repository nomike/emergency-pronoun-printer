# Emergency pronoun printer

Small utilities for label printing workflows. This repo includes **`render_text_png.py`**, a CLI that draws text onto a **1-bit (black and white) PNG** sized for thermal/label printers.

## Requirements

- Python 3.10+
- [Pillow](https://pillow.readthedocs.io/): `pip install pillow`

## `render_text_png.py`

Renders text so it is **horizontally and vertically centered** and **scaled as large as possible** while staying inside the printable area (image size minus a uniform margin on all sides).

- **No word wrapping** — the string is not broken to fit the width. Use newline characters for multiple lines (e.g. `printf 'line one\nline two'` or `$'a\nb'`).
- **1-bit PNG** — white background, black text; suitable for raster label pipelines.

### Usage

```text
python render_text_png.py TEXT... --size WxH --margin N [-o OUTPUT.png] [--font PATH] [--style STYLE]
```

| Option | Description |
|--------|-------------|
| `TEXT...` | One or more words (joined with spaces). Literal `\n` in the argument becomes a newline. |
| `--size WxH` | Image dimensions in pixels (e.g. `165x956`). |
| `--margin N` | Same inset in pixels on top, right, bottom, and left. |
| `-o`, `--output` | Output path (default: `output.png`). |
| `--font` | Path to a regular `.ttf` / `.otf`. If omitted, common Linux paths for DejaVu Sans are tried. |
| `--style` | `normal`, `bold`, `italic`, or `bold-italic` — looks for typical sibling font files next to `--font`. |

### Examples

```bash
python render_text_png.py "they/them" --size 165x956 --margin 8 -o label.png

python render_text_png.py "$(printf 'Line 1\nLine 2')" --size 300x400 --margin 12

python render_text_png.py "Hello" --size 400x200 --margin 20 \
  --font /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf --style bold
```

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
