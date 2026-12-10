#!/usr/bin/env python3
"""sendikaon_lib — vendored helpers for the Sendikaon (/hororbromuse)
per-frame renderer, self-contained for the GitHub Actions render farm.

Verbatim copies (no behaviour change) of the helpers that
render_3menit_v3.py used to import from four different project folders:
  - procedural_1menit_v3 (kendi-bakmi-1menit): clamp01, lerp,
    scale_alpha, build_fogs
  - dynamic_move (test-fullcode-2d/dynamic): make_fog
  - procedural_scene (test-fullcode-2d): radial_glow
  - procedural_1menit_kuntilanak_v2 (kuntilanak): WARM/RED/RED_DK/WOOD,
    draw_teplok_lamp, draw_dust
  - procedural_2menit_v3ext_v2 (kuntilanak): grade_sprite, paste_sprite
Vendored 2026-12-10 so a staging branch carries ONE file instead of
four cross-project imports with absolute /home/hatch paths.
Only Pillow + numpy + stdlib. No file reads at import time.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

W, H = 1920, 1080

# --- palette (procedural_1menit_kuntilanak_v2) ---
WARM = (255, 176, 92)
RED = (198, 40, 32)
RED_DK = (140, 26, 22)
WOOD = (38, 30, 24)


def clamp01(x):
    return max(0.0, min(1.0, x))


def lerp(a, b, u):
    return a + (b - a) * u


def scale_alpha(layer, factor):
    """Multiply a fog plate's alpha channel by factor (thinner fog)."""
    arr = np.array(layer)
    arr[..., 3] = (arr[..., 3].astype(np.float32) * factor).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def make_fog(size, n_blobs, y_lo, y_hi, seed):
    rnd = random.Random(seed)
    w, h = size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(n_blobs):
        x = rnd.randint(-100, w)
        y = rnd.randint(y_lo, y_hi)
        rx, ry = rnd.randint(140, 360), rnd.randint(40, 100)
        d.ellipse([x - rx, y - ry, x + rx, y + ry],
                  fill=(235, 240, 245, rnd.randint(28, 60)))
    return layer.filter(ImageFilter.GaussianBlur(70))


def build_fogs():
    """v3 FOG (Fix 2): 3 layers instead of v2's 2 flat plates.
      ground: dense, low (y 0.68-1.05), 3 breathing levels (picked by
        a slow 25 s sine — no per-frame full-size alpha math).
      mid: thin full-frame haze, drifts opposite the ground layer.
      high: very thin wisp band, top half, fastest drift.
    Total opacity is LOWER than v2 so characters stay readable;
    S4 keeps the extra 0.7 thinning (user flag from the 40s video)."""
    print("building v3 fog plates (3 layers) ...", flush=True)
    ground = [scale_alpha(make_fog((W, H), 18, int(H * 0.68),
                                   int(H * 1.05), seed=4), f)
              for f in (0.45, 0.50, 0.55)]
    ground_s4 = [scale_alpha(g, 0.7) for g in ground]
    mid = scale_alpha(make_fog((W, H), 26, -100, H, seed=3), 0.20)
    high = scale_alpha(make_fog((W, H), 14, int(H * 0.05),
                                int(H * 0.50), seed=6), 0.14)
    return {"ground": ground, "ground_s4": ground_s4,
            "mid": mid, "mid_s4": scale_alpha(mid, 0.7),
            "high": high, "high_s4": scale_alpha(high, 0.7)}


def radial_glow(size, centre, radius, colour, peak=0.85):
    """Warm radial glow on a transparent layer (numpy distance falloff)."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - centre[0]) ** 2 + (yy - centre[1]) ** 2) / radius
    fall = np.clip(1.0 - d, 0, 1) ** 2 * peak
    alpha = (fall * 255).astype(np.uint8)
    layer = np.zeros((h, w, 4), dtype=np.uint8)
    layer[..., 0], layer[..., 1], layer[..., 2] = colour
    layer[..., 3] = alpha
    return Image.fromarray(layer, "RGBA")


def draw_teplok_lamp(frame, cx, cy, t, scale=1.0):
    """Hanging teplok lamp: glass body + flame that flickers (2.5s)."""
    d = ImageDraw.Draw(frame, "RGBA")
    wdt = int(46 * scale)
    hgt = int(88 * scale)
    flick = 0.85 + 0.15 * math.sin(2 * math.pi * t / 2.5)
    d.rounded_rectangle([cx - wdt // 2, cy - hgt // 2, cx + wdt // 2, cy + hgt // 2],
                        radius=10, fill=(70, 52, 30))
    d.rounded_rectangle([cx - wdt // 2, cy - hgt // 2, cx + wdt // 2, cy + hgt // 2],
                        radius=10, outline=(150, 110, 60), width=3)
    fh = int(34 * scale * flick)
    d.ellipse([cx - 9, cy + 6 - fh, cx + 9, cy + 14], fill=(255, 196, 90))
    d.ellipse([cx - 5, cy + 2 - fh // 2, cx + 5, cy + 12], fill=(255, 236, 170))


def draw_dust(frame, t, cx, cy, n=14, spread=260):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = np.random.RandomState(5)
    for i in range(n):
        bx = rng.uniform(cx - spread, cx + spread)
        by = rng.uniform(cy - spread * 0.6, cy + spread * 0.6)
        ph = rng.uniform(0, 6.28)
        x = bx + 12 * math.sin(t * 0.4 + ph)
        y = by + 8 * math.sin(t * 0.55 + ph * 2)
        a = int(70 + 50 * math.sin(t * 0.8 + ph))
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(220, 200, 160, max(0, a)))
    frame.alpha_composite(layer)


def grade_sprite(path, brightness=0.90):
    """v3 Part 2 rule: entering characters use brightness 0.85-0.95
    (NOT the 0.72 night-grade in SPRITES.md) + a warm rim glow from
    the nearest lamp + a brighter background behind them."""
    sp = Image.open(path).convert("RGBA")
    sp = ImageEnhance.Brightness(sp).enhance(brightness)
    sp = ImageEnhance.Color(sp).enhance(0.95)
    return sp


def paste_sprite(frame, spr, cx, feet_y, scale=1.0, angle=0.0, alpha=1.0):
    """Paste a sprite centred on cx with feet at feet_y; optional slow
    rotation about the feet (head turn / sway). Returns nothing."""
    w = max(1, int(spr.width * scale))
    h = max(1, int(spr.height * scale))
    s = spr.resize((w, h), Image.LANCZOS)
    if alpha < 1.0:
        arr = np.array(s)
        arr[..., 3] = (arr[..., 3].astype(np.float32) * alpha).astype(np.uint8)
        s = Image.fromarray(arr, "RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(s, (int(cx - w // 2), int(feet_y - h)))
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC,
                             center=(int(cx), int(feet_y)))
    frame.alpha_composite(layer)
