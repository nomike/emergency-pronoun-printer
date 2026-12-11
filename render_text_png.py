#!/usr/bin/env python3
"""Render text to a 1-bit PNG with auto-scaled, centered typography (no word wrap)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WHITE = 255
BLACK = 0

DEFAULT_FONT_CANDIDATES = [
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
    Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
]


def parse_size(s: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d+)\s*[xX]\s*(\d+)", s.strip())
    if not m:
        raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT, e.g. 165x956")
    w, h = int(m.group(1)), int(m.group(2))
    if w < 1 or h < 1:
        raise argparse.ArgumentTypeError("width and height must be positive")
    return w, h


def resolve_default_font() -> Path:
    for p in DEFAULT_FONT_CANDIDATES:
        if p.is_file():
            return p
    raise FileNotFoundError(
        "No default font found. Install DejaVu or pass --font PATH_TO_TTF."
    )


def font_path_for_style(font_path: Path, style: str) -> Path:
    if style == "normal":
        return font_path
    d = font_path.parent
    stem = font_path.stem
    ext = font_path.suffix if font_path.suffix else ".ttf"
    candidates: list[str]
    if style == "bold":
        candidates = [f"{stem}-Bold", f"{stem}Bold", f"{stem}-Bd", f"{stem}Bd"]
    elif style == "italic":
        candidates = [
            f"{stem}-Oblique",
            f"{stem}-Italic",
            f"{stem}Oblique",
            f"{stem}It",
        ]
    elif style == "bold-italic":
        candidates = [
            f"{stem}-BoldOblique",
            f"{stem}-BoldItalic",
            f"{stem}BoldOblique",
        ]
    else:
        raise ValueError(f"unknown style {style!r}")
    for name in candidates:
        for e in (ext, ".ttf", ".otf", ".TTF", ".OTF"):
            p = d / f"{name}{e}"
            if p.is_file():
                return p
    return font_path


def load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size=size)


def layout_fits(
    text: str,
    font: ImageFont.FreeTypeFont,
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    margin: int,
    img_w: int,
    img_h: int,
) -> bool:
    if not text.strip():
        return True
    bbox = draw.multiline_textbbox(
        (cx, cy), text, font=font, anchor="mm", align="center", spacing=0
    )
    left, top, right, bottom = bbox
    return (
        left >= margin - 0.5
        and top >= margin - 0.5
        and right <= img_w - margin + 0.5
        and bottom <= img_h - margin + 0.5
    )


def best_font_size(
    text: str,
    font_path: Path,
    area_w: int,
    area_h: int,
    margin: int,
    img_w: int,
    img_h: int,
) -> tuple[int, ImageFont.FreeTypeFont]:
    scratch = Image.new("1", (1, 1), WHITE)
    draw = ImageDraw.Draw(scratch)
    cx = margin + area_w / 2.0
    cy = margin + area_h / 2.0

    lo, hi = 1, max(area_w, area_h) * 4
    best = 1
    best_font = load_font(font_path, 1)

    while lo <= hi:
        mid = (lo + hi) // 2
        try:
            font = load_font(font_path, mid)
        except OSError:
            hi = mid - 1
            continue
        if layout_fits(text, font, draw, cx, cy, margin, img_w, img_h):
            best = mid
            best_font = font
            lo = mid + 1
        else:
            hi = mid - 1

    if best < 1:
        best = 1
    best_font = load_font(font_path, best)
    return best, best_font


def render_text_to_png(
    text: str,
    output: Path,
    size: tuple[int, int],
    margin: int,
    font: Path | None = None,
    style: str = "normal",
) -> Path:
    """Render *text* to a 1-bit PNG and return the output path."""
    img_w, img_h = size
    if margin < 0:
        raise ValueError("margin must be non-negative")
    if 2 * margin >= img_w or 2 * margin >= img_h:
        raise ValueError("margin is too large for the given size")

    base_font = font if font is not None else resolve_default_font()
    if not base_font.is_file():
        raise FileNotFoundError(f"font not found: {base_font}")

    font_path = font_path_for_style(base_font, style)
    if style != "normal" and font_path == base_font:
        print(
            f"Warning: no separate {style} font next to {base_font}; using regular file.",
            file=sys.stderr,
        )

    area_w = img_w - 2 * margin
    area_h = img_h - 2 * margin

    image = Image.new("1", (img_w, img_h), WHITE)
    draw = ImageDraw.Draw(image)
    if text.strip():
        _, loaded = best_font_size(
            text, font_path, area_w, area_h, margin, img_w, img_h
        )
        cx = margin + area_w / 2.0
        cy = margin + area_h / 2.0
        draw.multiline_text(
            (cx, cy),
            text,
            font=loaded,
            fill=BLACK,
            anchor="mm",
            align="center",
            spacing=0,
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG")
    return output


def main() -> None:
    p = argparse.ArgumentParser(
        description=(
            "Render text to a 1-bit black/white PNG, centered and scaled to fit. "
            "Lines are not wrapped; use newline characters for multiple lines."
        )
    )
    p.add_argument(
        "text",
        nargs="+",
        help="Text to render. Use \\n in the argument for line breaks (no automatic wrap).",
    )
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("output.png"),
        help="Output PNG path (default: output.png)",
    )
    p.add_argument(
        "--size",
        type=parse_size,
        required=True,
        metavar="WxH",
        help="Image size in pixels, e.g. 165x956",
    )
    p.add_argument(
        "--margin",
        type=int,
        required=True,
        help="Uniform margin in pixels on all four sides",
    )
    p.add_argument(
        "--font",
        type=Path,
        metavar="PATH",
        help="Path to a .ttf/.otf file (regular style). Default: system DejaVu Sans if found.",
    )
    p.add_argument(
        "--style",
        choices=("normal", "bold", "italic", "bold-italic"),
        default="normal",
        help="Font style; tries common bold/italic filenames next to --font",
    )
    args = p.parse_args()
    raw = " ".join(args.text).replace("\\n", "\n")

    try:
        render_text_to_png(
            text=raw,
            output=args.output,
            size=args.size,
            margin=args.margin,
            font=args.font,
            style=args.style,
        )
    except (ValueError, FileNotFoundError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
