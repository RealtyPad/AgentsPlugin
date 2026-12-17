#!/usr/bin/env python3
"""Derive the ChatGPT directory images from the real RealtyPad logo (assets/realtypad-logo.png).

Run only when the brand logo changes: python3 chatgpt/make_assets.py
Needs Pillow. No new artwork: the logo is cropped, padded to a square and, for the dark
variants, lightened so the dark base of the house stays visible on a dark background.
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "assets" / "realtypad-logo.png"
OUT = ROOT / "assets"
LIGHT_MIX = (93, 240, 165)  # the logo's own brightest green
KEEP = 0.40  # share of the original color kept in the dark variants


def square(img: Image.Image, size: int, margin: float) -> Image.Image:
    box = img.getbbox()
    art = img.crop(box)
    side = max(art.size)
    inner = round(size * (1 - 2 * margin))
    scale = inner / side
    art = art.resize((max(1, round(art.width * scale)), max(1, round(art.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(art, ((size - art.width) // 2, (size - art.height) // 2), art)
    return canvas


def lighten(img: Image.Image) -> Image.Image:
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = tuple(round(c * KEEP + m * (1 - KEEP)) for c, m in zip((r, g, b), LIGHT_MIX)) + (a,)
    return img


def main() -> None:
    src = Image.open(SRC).convert("RGBA")
    OUT.mkdir(exist_ok=True)
    logo = square(src, 512, 0.10)
    icon = square(src, 256, 0.04)
    logo.save(OUT / "logo.png", optimize=True)
    lighten(logo.copy()).save(OUT / "logo-dark.png", optimize=True)
    icon.save(OUT / "icon.png", optimize=True)
    lighten(icon.copy()).save(OUT / "icon-dark.png", optimize=True)


if __name__ == "__main__":
    main()
