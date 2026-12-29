#!/usr/bin/env python3
"""
GOBREW :: tools/make_assets.py
Генерирует демо-ассеты в psp/assets/:
  - sfx (wav, чистый stdlib): jump, coin, clear
  - music (wav, чистый stdlib): короткий чиптюн-луп
  - tiles.png, player.png (нужен Pillow; без него движок рисует заглушки сам)

Запуск:  python tools/make_assets.py
"""
import math
import struct
import sys
import wave
import pathlib

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "psp" / "assets"
SR = 22050  # sample rate


# ------------------------------------------------------------- wav utils
def write_wav(path: pathlib.Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = b"".join(struct.pack("<h", max(-32767, min(32767, int(s * 32767)))) for s in samples)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)
    print(f"  {path.relative_to(ASSETS.parent)} ({len(samples) / SR:.2f}s)")


def square(t: float, freq: float) -> float:
    return 0.7 if math.sin(2 * math.pi * freq * t) >= 0 else -0.7


def tone(freq: float, dur: float, wavefn=square, vol: float = 0.5, slide: float = 0.0) -> list[float]:
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / SR
        f = freq + slide * (i / n)
        env = min(1.0, (n - i) / (SR * 0.02))  # короткий fade-out
        out.append(wavefn(t, f) * vol * env)
    return out


def silence(dur: float) -> list[float]:
    return [0.0] * int(SR * dur)


def mix(*tracks: list[float]) -> list[float]:
    n = max(len(t) for t in tracks)
    out = [0.0] * n
    for tr in tracks:
        for i, s in enumerate(tr):
            out[i] += s
    m = max(1.0, max(abs(s) for s in out))
    return [s / m * 0.85 for s in out]


# ------------------------------------------------------------------ sfx
def make_sfx() -> None:
    print("sfx (stdlib wav):")
    write_wav(ASSETS / "sfx" / "jump.wav", tone(330, 0.16, slide=+520, vol=0.5))
    write_wav(ASSETS / "sfx" / "coin.wav",
              tone(988, 0.07, vol=0.45) + tone(1319, 0.12, vol=0.45))
    write_wav(ASSETS / "sfx" / "clear.wav",
              tone(523, 0.1) + tone(659, 0.1) + tone(784, 0.1) + tone(1047, 0.22))


# ---------------------------------------------------------------- music
def make_music() -> None:
    """Простой чиптюн-луп ~9.6s: бас + лид + хэт-подобный шум."""
    print("music (stdlib wav):")
    bpm = 100
    beat = 60 / bpm
    # секвенция (ноты в Гц, 0 = пауза) по 8-х нот
    lead_seq = [659, 0, 784, 0, 880, 0, 784, 0,
                659, 0, 587, 0, 659, 0, 0, 0,
                523, 0, 587, 0, 659, 0, 587, 0,
                523, 0, 494, 0, 440, 0, 0, 0]
    bass_seq = [165, 0, 0, 0, 165, 0, 0, 0,
                131, 0, 0, 0, 131, 0, 0, 0,
                147, 0, 0, 0, 147, 0, 0, 0,
                110, 0, 0, 0, 110, 0, 0, 0]
    lead, bass = [], []
    for i in range(len(lead_seq)):
        f, fb = lead_seq[i], bass_seq[i]
        lead += tone(f, beat / 2, vol=0.32) if f else silence(beat / 2)
        bass += tone(fb, beat / 2, wavefn=lambda t, fr: math.sin(2 * math.pi * fr * t) * 0.8,
                     vol=0.4) if fb else silence(beat / 2)
    write_wav(ASSETS / "music" / "loop.wav", mix(lead, bass))


# ------------------------------------------------------------------ png
def make_png() -> None:
    try:
        from PIL import Image, ImageDraw  # type: ignore
    except ImportError:
        print("PNG skipped (no Pillow; движок сам нарисует заглушки). "
              "pip install pillow, чтобы получить настоящие тайлы/спрайт.")
        return
    print("png (Pillow):")
    T = 16
    tiles = Image.new("RGBA", (T * 4, T), (0, 0, 0, 0))
    d = ImageDraw.Draw(tiles)
    # 1 трава
    d.rectangle([0, 0, T - 1, T - 1], fill=(96, 66, 46, 255))
    d.rectangle([0, 0, T - 1, 3], fill=(64, 220, 160, 255))
    d.rectangle([0, 4, T - 1, 5], fill=(46, 160, 120, 255))
    # 2 земля
    d.rectangle([T, 0, T * 2 - 1, T - 1], fill=(96, 66, 46, 255))
    for x, y in ((T + 3, 4), (T + 10, 9), (T + 6, 13)):
        d.point((x, y), fill=(70, 48, 34, 255))
    # 3 кирпич
    d.rectangle([T * 2, 0, T * 3 - 1, T - 1], fill=(210, 120, 95, 255))
    for yy in (0, 4, 8, 12):
        d.line([T * 2, yy, T * 3 - 1, yy], fill=(180, 90, 70, 255))
    d.line([T * 2 + 8, 0, T * 2 + 8, 4], fill=(180, 90, 70, 255))
    d.line([T * 2 + 4, 4, T * 2 + 4, 8], fill=(180, 90, 70, 255))
    d.line([T * 2 + 12, 8, T * 2 + 12, 12], fill=(180, 90, 70, 255))
    # 4 флаг
    d.rectangle([T * 3, 0, T * 3 + 1, T - 1], fill=(120, 120, 130, 255))
    d.polygon([T * 3 + 2, 1, T * 4 - 1, 4, T * 3 + 2, 7], fill=(255, 214, 64, 255))
    tiles.save(ASSETS / "tiles.png")

    # игрок: 2 кадра 16x16
    pl = Image.new("RGBA", (T * 2, T), (0, 0, 0, 0))
    dp = ImageDraw.Draw(pl)
    for frame in range(2):
        ox = frame * T
        dp.rectangle([ox + 4, 1, ox + 11, 6], fill=(80, 220, 255, 255))     # голова
        dp.point((ox + 6, 3), fill=(255, 255, 255, 255))
        dp.point((ox + 9, 3), fill=(255, 255, 255, 255))
        dp.rectangle([ox + 5, 7, ox + 10, 12], fill=(90, 160, 255, 255))    # тело
        if frame == 0:
            dp.rectangle([ox + 6, 13, ox + 9, 14], fill=(255, 170, 60, 255))
        else:
            dp.rectangle([ox + 4, 13, ox + 6, 15], fill=(255, 170, 60, 255))
            dp.rectangle([ox + 9, 12, ox + 11, 14], fill=(255, 170, 60, 255))
    pl.save(ASSETS / "player.png")
    print(f"  tiles.png (64x16), player.png (32x16)")


def main() -> int:
    make_sfx()
    make_music()
    make_png()
    print("done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
