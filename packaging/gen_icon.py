#!/usr/bin/env python3
"""
GOBREW :: packaging/gen_icon.py
Генерирует пиксельную иконку GoBrew (изометрический куб) -> packaging/icon.png
Пиксель-арт в стиле процедурных заглушек движка. Нужен Pillow.
"""
import pathlib
import sys

from PIL import Image, ImageDraw

GRID = 32
SCALE = 8
OUT = pathlib.Path(__file__).resolve().parent / "icon.png"

BG = (0, 0, 0, 0)
DARK = (16, 20, 28, 255)
TOP = (100, 235, 170, 255)     # мятный верх
LEFT = (56, 160, 118, 255)
RIGHT = (36, 110, 82, 255)
GLOW = (255, 214, 64, 255)     # золотая искра


def main() -> int:
    img = Image.new("RGBA", (GRID, GRID), BG)
    d = ImageDraw.Draw(img)
    # изометрический куб
    top = [(16, 5), (26, 10), (16, 15), (6, 10)]
    left = [(6, 10), (16, 15), (16, 27), (6, 22)]
    right = [(26, 10), (16, 15), (16, 27), (26, 22)]
    d.polygon(top, fill=TOP, outline=DARK)
    d.polygon(left, fill=LEFT, outline=DARK)
    d.polygon(right, fill=RIGHT, outline=DARK)
    # искры-пиксели (как монетки в демо)
    d.point((27, 5), fill=GLOW)
    d.point((5, 17), fill=GLOW)
    d.point((23, 29), fill=GLOW)
    img = img.resize((GRID * SCALE, GRID * SCALE), Image.NEAREST)
    img.save(OUT)
    print(f"icon: {OUT} ({img.size[0]}x{img.size[1]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
