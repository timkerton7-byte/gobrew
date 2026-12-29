#!/usr/bin/env python3
"""
GOBREW :: tools/convert_assets.py
Конвертер артинок с ПК -> ассеты PSP (PNG, максимум 512x512 — лимит OneLua).

CLI:
  python tools/convert_assets.py hero_art.png                 -> psp/assets/hero_art.png
  python tools/convert_assets.py art/big.png out/skin.png --scale 0.4
  python tools/convert_assets.py sprites.png --max 256
"""
import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def convert(src: pathlib.Path, out: pathlib.Path, max_w: int = 512, max_h: int = 512,
            scale: float | None = None) -> str:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        raise SystemExit("нужен Pillow: pip install pillow")
    img = Image.open(src).convert("RGBA")
    orig = img.size
    factor = min(1.0, max_w / img.width, max_h / img.height)
    if scale:
        factor = min(factor, scale)
    if factor < 1.0:
        img = img.resize((max(1, int(img.width * factor)), max(1, int(img.height * factor))),
                         Image.NEAREST)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    return f"{src.name}: {orig[0]}x{orig[1]} -> {img.width}x{img.height} -> {out}"


def main() -> int:
    ap = argparse.ArgumentParser(description="PC art -> PSP assets")
    ap.add_argument("src")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--max", type=int, default=512, help="max width/height (default 512)")
    ap.add_argument("--scale", type=float, default=None, help="extra downscale factor 0..1")
    a = ap.parse_args()

    src = pathlib.Path(a.src)
    if not src.exists():
        print(f"not found: {src}", file=sys.stderr)
        return 1
    out = pathlib.Path(a.out) if a.out else ROOT / "psp" / "assets" / src.name
    print(convert(src, out, a.max, a.max, a.scale))
    return 0


if __name__ == "__main__":
    sys.exit(main())
