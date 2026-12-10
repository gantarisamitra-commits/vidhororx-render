#!/usr/bin/env python3
"""TULANG DI DANDANG — 10 menit (Horor ID Tumbal), renderer per-frame.

Salinan render_3menit_v3.py + Bagian 2 (C15-C41). Semua lock v3
dipertahankan penuh (FIX 1-5, LAPORAN-PILOT-3menit-v3.md):
  FIX 1 — kamera: DEFAULT DIAM. Dolly/push-in/pull-back = 0x.
    Akar masalah v2 (audit deterministik dari kode, audit_z_code.py):
    BUKAN cuma 2x dolly keyframe — highlight-nudge `z *= (1+0.08*e)`
    berdenyut ~1.5 dtk di SETIAP chunk penyebutan dandang/surat:
    |dz/dt| > 0.5%/dtk selama 90.2 dtk (50% durasi), ~61 puncak napas,
    z 1.000-1.313. V3: HAPUS semua modulasi z (nudge + dolly + pull-back);
    yang boleh hanya pan lateral, slide, tilt, tremble beat tegang.
  FIX 2 — isi frame kosong dengan POSE KARAKTER: v2 TIDAK menggambar
    sprite apa pun di 130-145 (C10) dan 158.5-168 (C12b) — frame hanya
    dandang. V3: close-up RIAN-BERTANYA baru (130-145, C10) + Rian-heran
    di C12b; S5b 108-115 close-up Wito saja.
  FIX 3 — kata benda konkret HARUS TAMPIL, termasuk WAKTU: jam dinding
    code-drawn (1300,200) r=55, jarum dinamis per chunk (21:00 / 22:30 /
    24:00 / 00:07 / 00:10 / 00:12 / 00:15), glow saat waktu disebut
    (C6, C8, C10). Papan menu close-up 45-52 (C4 "tidak pernah ditulis
    di papan menu"). Audit semua kata benda di laporan v3.
  FIX 4 — tracing narasi beat-by-beat (15 beat) + ROTASI SHOT: dandang
    close-up hanya 3x (S0, C4b, C12b); shot lain: papan menu, dining
    wide, surat, two-shot, close-up Wito, close-up Rian-bertanya, pintu,
    kitchen wide. Dandang = jangkar, bukan satu-satunya shot.
Bagian 2 (baru di file ini): shot per chunk C15-C41 mengikuti
skenario-10menit.md + beatmap-10menit.json — kamera STATIS (cut antar
shot), highlight = glow saja TANPA nudge, jam dinamis 21:00 -> 22:30 ->
00:11 -> 00:35 -> 00:40 -> 00:45 -> 01:00, penampakan ke-2 (C24-C25)
parsial di lorong, TANPA jumpscare/flash/dentum.
Usage (lokal): python3 render_10menit.py --seg N   (0..5, atau --all)
       python3 render_10menit.py --smoke  (48 frame, cek cepat)
Usage (farm):  python3 render_10menit.py --t0 T0 --t1 T1 --out OUT
       (render range absolut, video-only; dipakai driver farm
       render_sendikaon.py — staging/render.py = file ini)
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

# Helper vendored (sendikaon_lib.py, di samping file ini — SAMA untuk
# render lokal dan farm; tanpa path absolut /home/hatch).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sendikaon_lib as lib

W, H = 1920, 1080
FPS = 24
HERE = Path(__file__).resolve().parent
SEG_DIR = HERE / "segments"
FRAMES = HERE / "frames"
# Sprite: SEMUA dari sprites/ 10 menit — sprite v3 yang dipakai ulang
# sudah disalin ke sini (rian-standing/menoleh/heran/bertanya,
# wito-menunjuk/serius, pocong-distant-v2/standing-v2). Satu sumber =
# render lokal dan farm identik (tanpa path absolut ke proyek 3 menit).
SPR = HERE / "sprites"
SPR10 = HERE / "sprites"

clamp01 = lib.clamp01
lerp = lib.lerp
WARM = lib.WARM
RED = lib.RED
RED_DK = lib.RED_DK
WOOD = lib.WOOD
INK = (6, 9, 12)
TEAL_DK = (13, 32, 40)

with open(HERE / "timings-10menit.json") as f:
    T = json.load(f)
TOTAL = float(T["total"])                  # ~600 dtk (terukur dari audio)
CHUNK_STARTS = T["chunk_starts"]          # C1..C41
CHUNK_DURS = T["chunk_durations"]
CHUNK_SPEAKERS = T["chunk_speakers"]
CHUNK_LABELS = T["chunk_labels"]
C15_START = CHUNK_STARTS[14]              # awal Bagian 2 (chunk C15)
FADE_START = TOTAL - 2.4                  # black fade penutup (2,4 dtk)
SEGMENTS = [(0.0, 100.0), (100.0, 200.0), (200.0, 300.0),
            (300.0, 400.0), (400.0, 500.0), (500.0, TOTAL)]


def chunk_at(t):
    """(label, speaker, u) chunk yang sedang berbunyi di t; C0 = cold open."""
    if t < 5.0:
        return ("C0", "none", clamp01(t / 5.0))
    for i, (s, d) in enumerate(zip(CHUNK_STARTS, CHUNK_DURS)):
        if s <= t < s + d:
            return (CHUNK_LABELS[i], CHUNK_SPEAKERS[i], clamp01((t - s) / d))
    return ("C41", "nora", 1.0)


def chunk_bounds(lab):
    """(start, end) absolut chunk berlabel lab (C1..C41)."""
    i = CHUNK_LABELS.index(lab)
    return CHUNK_STARTS[i], CHUNK_STARTS[i] + CHUNK_DURS[i]


def hl_pulse(t, t0, t1):
    """Glow envelope satu chunk: naik-turun halus x denyut ~1.5 dtk."""
    if t < t0 or t > t1:
        return 0.0
    u = clamp01((t - t0) / max(0.01, t1 - t0))
    return math.sin(math.pi * u) * (0.65 + 0.35 * math.sin(2 * math.pi * t / 1.5))


def dandang_glow_env(t):
    """Dandang disebut di C4,C6,C8,C9,C10,C12,C13 -> glow tiap chunk itu."""
    e = 0.0
    for lab, (s, d) in zip(CHUNK_LABELS, zip(CHUNK_STARTS, CHUNK_DURS)):
        if lab in ("C4", "C6", "C8", "C9", "C10", "C12", "C13",
                   "C18", "C22", "C23", "C35", "C36", "C37", "C38", "C40"):
            e = max(e, hl_pulse(t, s, s + d))
    return e


def clock_time(t):
    """Waktu di jam dinding per chunk (jarum analog, 12 jam).
    Bagian 1 (pilot, ambang = start chunk terukur): C1-C6 21:00;
    C7 22:30; C8-C9 24:00; C10 00:07; C11 00:10; C12 00:12; C13-C14 00:15.
    Bagian 2 (skenario-10menit.md): C15-C19 21:00; C20-C23 22:30;
    C24-C31 00:11; C32 00:35; C33-C34 00:40; C35-C39 00:45; C40-C41 01:00."""
    if t < C15_START:
        if t < 83.0:
            return (9, 0)
        if t < 96.7:
            return (10, 30)
        if t < 127.0:
            return (12, 0)
        if t < 141.6:
            return (12, 7)
        if t < 153.6:
            return (12, 10)
        if t < 164.0:
            return (12, 12)
        return (12, 15)
    lab, _, _ = chunk_at(t)
    if lab in ("C15", "C16", "C17", "C18", "C19"):
        return (9, 0)
    if lab in ("C20", "C21", "C22", "C23"):
        return (10, 30)
    if lab in ("C24", "C25", "C26", "C27", "C28", "C29", "C30", "C31"):
        return (12, 11)
    if lab == "C32":
        return (12, 35)
    if lab in ("C33", "C34"):
        return (12, 40)
    if lab in ("C35", "C36", "C37", "C38", "C39"):
        return (12, 45)
    return (1, 0)


def hl_jam_env(t):
    """Glow jam menyala saat waktu disebut: C6 'jam sembilan', C8 'jam dua
    belas malam', C10 'jam dua belas lewat tujuh menit'."""
    e = 0.0
    for lab, (s, d) in zip(CHUNK_LABELS, zip(CHUNK_STARTS, CHUNK_DURS)):
        if lab in ("C6", "C8", "C10", "C19", "C24", "C32", "C33"):
            e = max(e, hl_pulse(t, s, s + d))
    return e


def draw_wall_clock(frame, t, cx=1300, cy=200, r=55):
    """Jam dinding code-drawn, jarum dinamis per clock_time(t).
    Default (1300,200) r=55 = dinding dapur (FIX 3 v3); di ruang makan
    dipakai (1500,200) supaya tidak menabrak papan menu (C19/C28)."""
    cx, cy, r = cx, cy, r
    d = ImageDraw.Draw(frame, "RGBA")
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(214, 204, 178))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(40, 34, 26), width=5)
    for k in range(12):
        ang = 2 * math.pi * k / 12 - math.pi / 2
        r1 = r - 6
        r2 = r - 16 if k % 3 == 0 else r - 11
        d.line([(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
                (cx + r2 * math.cos(ang), cy + r2 * math.sin(ang))],
               fill=(40, 34, 26), width=4 if k % 3 == 0 else 2)
    hour, minute = clock_time(t)
    ma = 2 * math.pi * minute / 60 - math.pi / 2
    ha = 2 * math.pi * ((hour % 12) + minute / 60) / 12 - math.pi / 2
    d.line([(cx, cy), (cx + 40 * math.cos(ma), cy + 40 * math.sin(ma))],
           fill=(30, 26, 22), width=4)
    d.line([(cx, cy), (cx + 26 * math.cos(ha), cy + 26 * math.sin(ha))],
           fill=(30, 26, 22), width=6)
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(30, 26, 22))


# ------------------------------------------------------------------ FIX 1: steam lokal
def _steam_wisp_v2(t, phase, w=120, h=200):
    """Profil uap BENAR (salinan _steam_wisp_v7 Kendi Bakmi, LOKAL di sini
    supaya p3.draw_steam yang dipakai proyek lain tidak ikut berubah).
    Akar bug v1: di p3, `yn = yy / h` adalah 0 di ATAS layer dan 1 di
    BAWAH (dandang), tapi alpha `(1 - yn)` + sigma `8 + 30*yn` diperlakukan
    seolah 0 = dandang — hasilnya uap PALING PADAT di atas, nyaris hilang
    di dandang. Ukur v1: alpha wisp atas 20,5 / tengah 24,1 / bawah 16,8;
    frame t=2,0 luminansi kolom uap atas 89,9 > bawah 77,3 (bawah/atas 0,86).
    Perbaikan: `yb = 1 - yn` (0 di dandang, 1 di atas) dan SEMUA digerakkan
    yb — sigma sempit->melebar, alpha padat->transparan, wobble membesar
    ke atas. Uap tebal di bawah dekat dandang, wispy di atas, maks 110 px."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    yn = yy / h
    yb = 1.0 - yn  # tinggi di atas dandang: 0 di dandang, 1 di atas
    sigma = 8 + 30 * yb  # sempit di dandang, melebar saat naik
    cx = w / 2 + 15 * np.sin(yb * 5.0 + t * 1.6 + phase) \
        + 6 * np.sin(yb * 9.0 - t * 1.1 + phase * 2.0)
    alpha = np.exp(-((xx - cx) / sigma) ** 2) * (1 - yb * 0.85) \
        * ((1 - yb) ** 1.2) * 0.40
    cx2 = w / 2 - 22 + 12 * np.sin(yb * 6.0 + t * 1.9 + phase)
    alpha = alpha + np.exp(-((xx - cx2) / (sigma * 0.7)) ** 2) \
        * (1 - yb * 0.9) * ((1 - yb) ** 1.2) * 0.16
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = 214, 222, 226
    arr[..., 3] = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA").filter(ImageFilter.GaussianBlur(7))


def draw_steam_v2(img, x, y_base, t, height=110, scale=1.0, phase=None):
    """Pengganti lokal p3.draw_steam (profil dibalik, FIX 1)."""
    height = min(height, 110)
    if phase is None:
        phase = (x % 7) * 1.3
    w2 = int(120 * scale)
    h2 = int(200 * scale * height / 110.0)
    layer = _steam_wisp_v2(t, phase).resize((w2, h2), Image.BILINEAR)
    rise = int(8 * math.sin(t * 0.5 + phase))
    img.alpha_composite(layer, (int(x - w2 / 2), int(y_base - h2 - rise)))


# ------------------------------------------------------------------ bases
def _wall_planks(img, y0=0, y1=1080, w=160, c1=(16, 20, 24), c2=(12, 15, 18)):
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(0, W, w):
        d.rectangle([x, y0, x + w - 4, y1], fill=c1 if (x // w) % 2 == 0 else c2)
        d.line([(x, y0), (x, y1)], fill=(6, 8, 10), width=4)


def _floor(img, y0=880):
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, y0, W, H], fill=(10, 12, 14))
    d.rectangle([0, y0, W, y0 + 6], fill=(22, 18, 14))


def draw_dandang_body(d, cx, cy_top, scale=1.0, body=(36, 44, 50),
                      rim=(64, 74, 82)):
    """Badan dandang (tanpa tutup — tutup layer terpisah). cy_top = rim."""
    rx = int(360 * scale)
    ry = int(52 * scale)
    bot_rx = int(300 * scale)
    hgt = int(320 * scale)
    # badan trapesium + dasar
    d.polygon([(cx - rx, cy_top), (cx + rx, cy_top),
               (cx + bot_rx, cy_top + hgt), (cx - bot_rx, cy_top + hgt)],
              fill=body)
    d.ellipse([cx - bot_rx, cy_top + hgt - 30 * scale,
               cx + bot_rx, cy_top + hgt + 30 * scale], fill=(28, 34, 40))
    # highlight sisi kiri (cahaya lampu) + bayangan kanan
    d.polygon([(cx - rx, cy_top), (cx - rx + 70 * scale, cy_top),
               (cx - bot_rx + 55 * scale, cy_top + hgt),
               (cx - bot_rx, cy_top + hgt)], fill=(52, 64, 72))
    d.polygon([(cx + rx - 60 * scale, cy_top), (cx + rx, cy_top),
               (cx + bot_rx, cy_top + hgt),
               (cx + bot_rx - 45 * scale, cy_top + hgt)], fill=(24, 30, 36))
    # rim atas (isi gelap = dalam dandang)
    d.ellipse([cx - rx, cy_top - ry, cx + rx, cy_top + ry], fill=(14, 18, 20))
    d.ellipse([cx - rx, cy_top - ry, cx + rx, cy_top + ry],
              outline=rim, width=max(3, int(6 * scale)))
    return rx, ry, hgt


def draw_bones(d, cx, cy, scale=1.0):
    """Tulang ayam di dalam dandang (terlihat saat tutup terangkat/bergeser)."""
    bone = (198, 192, 176)
    bone_dk = (150, 144, 128)
    rng = np.random.RandomState(3)
    for k in range(4):
        bx = cx + int(rng.uniform(-180, 180) * scale)
        by = cy + int(rng.uniform(-18, 18) * scale)
        ang = rng.uniform(-0.6, 0.6)
        ln = int(90 * scale)
        dx, dy = math.cos(ang) * ln / 2, math.sin(ang) * ln / 2
        d.line([(bx - dx, by - dy), (bx + dx, by + dy)], fill=bone,
               width=max(3, int(10 * scale)))
        for sgn in (-1, 1):
            ex, ey = bx + sgn * dx, by + sgn * dy
            d.ellipse([ex - 9 * scale, ey - 9 * scale, ex + 9 * scale, ey + 9 * scale],
                      fill=bone)
            d.ellipse([ex - 9 * scale, ey - 9 * scale, ex + 9 * scale, ey + 9 * scale],
                      outline=bone_dk, width=2)


def lid_layer(cx, cy, scale, lift=0.0, shift_x=0.0, tilt=0.0, vibr=0.0):
    """Tutup dandang sebagai layer terpisah (bisa terangkat/bergeser/bergetar)."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    rx = int(375 * scale)
    ry = int(58 * scale)
    lx = cx + shift_x
    ly = cy - lift + vibr
    d.ellipse([lx - rx, ly - ry, lx + rx, ly + ry], fill=(66, 76, 86))
    d.ellipse([lx - rx, ly - ry, lx + rx, ly + ry],
              outline=(110, 122, 132), width=max(3, int(5 * scale)))
    d.ellipse([lx - rx + 30 * scale, ly - ry + 12 * scale,
               lx + rx - 30 * scale, ly - ry + 26 * scale], fill=(88, 98, 108))
    # gagang
    d.ellipse([lx - 34 * scale, ly - ry - 26 * scale,
               lx + 34 * scale, ly - ry + 6 * scale], fill=(48, 56, 64))
    d.ellipse([lx - 34 * scale, ly - ry - 26 * scale,
               lx + 34 * scale, ly - ry + 6 * scale],
              outline=(120, 130, 140), width=3)
    if tilt:
        layer = layer.rotate(tilt, resample=Image.BICUBIC, center=(int(lx), int(ly)))
    return layer


def build_kitchen():
    """Dapur resto malam: dinding gelap, dandang besar di tengah, kompor,
    lampu kuning redup (glow dipasang dinamis di frame_at)."""
    img = Image.new("RGBA", (W, H), (8, 10, 12, 255))
    _wall_planks(img)
    _floor(img)
    d = ImageDraw.Draw(img, "RGBA")
    # jendela kecil kiri (bulan redup) + rak kanan
    d.rectangle([120, 150, 330, 420], fill=(10, 16, 22))
    d.rectangle([120, 150, 330, 420], outline=(40, 48, 52), width=5)
    d.line([(225, 150), (225, 420)], fill=(40, 48, 52), width=4)
    d.line([(120, 285), (330, 285)], fill=(40, 48, 52), width=4)
    d.ellipse([250, 180, 300, 230], fill=(200, 208, 190, 255))
    for y in (180, 300, 420):
        d.rectangle([1560, y, 1840, y + 16], fill=(46, 38, 30))
        for k in range(3):
            d.rectangle([1590 + k * 90, y - 70, 1640 + k * 90, y],
                        fill=(30, 38, 44))
    # kompor di bawah dandang
    d.rectangle([700, 950, 1220, 1010], fill=(26, 28, 30))
    d.rectangle([700, 950, 1220, 1010], outline=(60, 60, 62), width=4)
    # dandang
    draw_dandang_body(d, 960, 640, 1.0)
    return img


LAMP_X = (480, 960, 1440)  # lampu gantung dining (FIX 5: acuan rim light)
FIG_FILL = (58, 62, 72)      # FIX 5: siluet diterangkan (v1: (8,10,12) ~ tak terlihat)
RIM = (255, 190, 110, 200)   # FIX 5: rim hangat di sisi menghadap lampu


def _nearest_lamp_side(sx):
    """Sisi kepala/bahu yang menghadap lampu gantung terdekat."""
    lx = min(LAMP_X, key=lambda v: abs(v - sx))
    return "left" if lx < sx else "right"


def _head_rim_arc(d, sx, sy, sc, bob=0.0):
    """Rim hangat mengikuti lengkung kepala (busur, bukan garis lurus —
    garis lurus di probe pertama terbaca seperti tongkat lepas)."""
    box = [sx - 26 * sc, sy - 110 * sc + bob, sx + 26 * sc, sy - 58 * sc + bob]
    if _nearest_lamp_side(sx) == "left":
        d.arc(box, 90, 270, fill=RIM, width=5)
    else:
        d.arc(box, 270, 360, fill=RIM, width=5)
        d.arc(box, 0, 90, fill=RIM, width=5)


def draw_dining_figure(d, sx, sy, sc, bob=0.0):
    """Satu pelanggan duduk (FIX 5): siluet diterangkan + rim hangat.
    Dipakai build_dining (statis) dan frame_at (kepala bergoyang)."""
    d.ellipse([sx - 26 * sc, sy - 110 * sc + bob, sx + 26 * sc, sy - 58 * sc + bob],
              fill=FIG_FILL)
    d.polygon([(sx - 55 * sc, sy), (sx + 55 * sc, sy),
               (sx + 34 * sc, sy - 62 * sc), (sx - 34 * sc, sy - 62 * sc)],
              fill=FIG_FILL)
    _head_rim_arc(d, sx, sy, sc, bob)


def build_dining():
    """Ruang makan resto ramai: meja + kursi samar, siluet pelanggan,
    lampu hangat (3 lampu gantung). FIX 5: pelanggan diterangkan (fill
    + rim hangat), lampu meja kecil di meja depan + glow hangat supaya
    tiap tokoh TERBACA, bukan siluet samar."""
    img = Image.new("RGBA", (W, H), (10, 12, 14, 255))
    _wall_planks(img, y1=700)
    _floor(img, y0=700)
    d = ImageDraw.Draw(img, "RGBA")
    # papan menu kosong (tanpa teks) + jendela malam
    d.rectangle([700, 120, 1220, 300], fill=(20, 16, 12))
    d.rectangle([700, 120, 1220, 300], outline=(90, 70, 40), width=6)
    d.rectangle([140, 140, 420, 380], fill=(10, 16, 22))
    d.rectangle([140, 140, 420, 380], outline=(40, 48, 52), width=5)
    d.ellipse([330, 170, 380, 220], fill=(200, 208, 190, 255))
    # meja + kursi (2 baris)
    for (tx, ty, tw) in ((420, 760, 340), (1150, 760, 340), (780, 900, 380)):
        d.ellipse([tx, ty, tx + tw, ty + 46], fill=(52, 40, 28))
        d.ellipse([tx, ty, tx + tw, ty + 46], outline=(90, 68, 44), width=4)
        d.rectangle([tx + 20, ty + 40, tx + 44, ty + 130], fill=(34, 26, 18))
        d.rectangle([tx + tw - 44, ty + 40, tx + tw - 20, ty + 130], fill=(34, 26, 18))
        # piring + mangkuk samar
        d.ellipse([tx + 70, ty + 12, tx + 130, ty + 34], fill=(150, 142, 120))
        d.ellipse([tx + tw - 130, ty + 12, tx + tw - 70, ty + 34], fill=(120, 110, 92))
    # lampu meja kecil di meja depan-tengah (FIX 5: sumber cahaya praktis
    # yang menerangi baris depan P5/P6; glow hangatnya di frame_at)
    d.line([(970, 900), (970, 862)], fill=(60, 48, 32), width=6)
    d.polygon([(950, 864), (990, 864), (984, 840), (956, 840)], fill=(255, 190, 110))
    d.ellipse([962, 846, 978, 862], fill=(255, 220, 150))
    # pelanggan duduk (kepala + bahu), posisi tetap (bob di frame_at)
    for (sx, sy, sc) in ((500, 700, 1.0), (700, 700, 1.0), (1240, 700, 1.0),
                         (1440, 700, 1.0), (880, 830, 1.1), (1080, 830, 1.1)):
        draw_dining_figure(d, sx, sy, sc)
    # antrean di pintu kiri bawah (ramai) — diterangkan + rim (FIX 5)
    for i, sx in enumerate((60, 150, 240)):
        d.ellipse([sx - 22, 880, sx + 22, 924], fill=FIG_FILL)
        d.polygon([(sx - 46, 1080), (sx + 46, 1080), (sx + 30, 920),
                   (sx - 30, 920)], fill=FIG_FILL)
        d.arc([sx - 22, 880, sx + 22, 924], 270, 360, fill=RIM, width=4)
        d.arc([sx - 22, 880, sx + 22, 924], 0, 90, fill=RIM, width=4)
    return img


def build_letter():
    """Amplop + kertas tulisan tangan di atas meja kayu gelap."""
    img = Image.new("RGBA", (W, H), (12, 10, 8, 255))
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(0, W, 170):
        d.rectangle([x, 0, x + 168, H], fill=WOOD if (x // 170) % 2 else (28, 22, 17))
        d.line([(x, 0), (x, H)], fill=(8, 6, 5), width=5)
    # kertas surat (tulisan tangan = garis bergelombang, TANPA teks asli)
    d.polygon([(700, 260), (1220, 260), (1220, 840), (700, 840)],
              fill=(214, 204, 178))
    d.polygon([(700, 260), (1220, 260), (1220, 840), (700, 840)],
              outline=(120, 110, 88), width=4)
    rng = np.random.RandomState(5)
    for r, y in enumerate(range(320, 800, 52)):
        pts = []
        for x in range(760, 1160, 24):
            pts.append((x, y + int(rng.uniform(-4, 4))))
        d.line(pts, fill=(70, 60, 48), width=3)
    # amplop di bawah kertas (kiri bawah), segel merah
    d.polygon([(560, 700), (900, 700), (900, 940), (560, 940)],
              fill=(196, 182, 150))
    d.polygon([(560, 700), (900, 700), (730, 830)], fill=(178, 164, 132))
    d.polygon([(560, 700), (900, 700), (730, 830)],
              outline=(120, 110, 88), width=3)
    d.ellipse([700, 780, 760, 840], fill=(150, 32, 26))
    # pena
    d.line([(1250, 800), (1420, 880)], fill=(40, 36, 30), width=10)
    d.polygon([(1420, 880), (1460, 896), (1428, 906)], fill=(180, 170, 140))
    return img


def build_door():
    """Pintu dapur: kusen gelap, celah cahaya tipis, dandang kecil kiri."""
    img = Image.new("RGBA", (W, H), (8, 10, 12, 255))
    _wall_planks(img)
    _floor(img)
    d = ImageDraw.Draw(img, "RGBA")
    # pintu (kanan): daun gelap + kusen
    d.rectangle([1300, 180, 1800, 980], fill=(16, 14, 12))
    d.rectangle([1300, 180, 1800, 980], outline=(52, 42, 32), width=10)
    d.rectangle([1340, 220, 1760, 940], fill=(12, 11, 10))
    d.line([(1550, 220), (1550, 940)], fill=(24, 20, 16), width=5)
    d.ellipse([1720, 560, 1750, 590], fill=(90, 80, 60))
    # celah cahaya tipis di sisi kiri pintu (dari balik pintu)
    d.rectangle([1292, 200, 1304, 960], fill=(255, 200, 120))
    # dandang kecil di kiri (untuk C12 tutup bergeser)
    draw_dandang_body(d, 620, 700, 0.62)
    d.rectangle([420, 950, 820, 990], fill=(26, 28, 30))
    return img


def build_lorong():
    """Lorong belakang dapur (Bagian 2): gelap, dinding menyempit ke
    ujung, pintu di ujung lorong, lampu kecil di atas pintu, lantai
    keramik basah berkilat di tengah."""
    img = Image.new("RGBA", (W, H), (8, 10, 12, 255))
    _wall_planks(img)
    _floor(img)
    d = ImageDraw.Draw(img, "RGBA")
    # dinding lorong menyempit (perspektif sederhana)
    d.polygon([(0, 0), (760, 180), (760, 900), (0, 1080)], fill=(10, 12, 14))
    d.polygon([(1920, 0), (1160, 180), (1160, 900), (1920, 1080)], fill=(10, 12, 14))
    # pintu ujung lorong
    d.rectangle([830, 220, 1090, 820], fill=(14, 12, 10))
    d.rectangle([830, 220, 1090, 820], outline=(52, 42, 32), width=8)
    d.line([(960, 220), (960, 820)], fill=(24, 20, 16), width=4)
    d.ellipse([1120, 560, 1150, 590], fill=(90, 80, 60))
    # lampu kecil di atas pintu ujung lorong (redup; menyala saat lamp_on)
    d.line([(960, 150), (960, 168)], fill=(60, 48, 32), width=5)
    d.ellipse([938, 168, 982, 212], fill=(120, 96, 60))
    # lantai basah: kilat memanjang di tengah lorong
    d.polygon([(760, 900), (1160, 900), (1400, 1080), (520, 1080)], fill=(22, 26, 30))
    d.polygon([(900, 920), (1020, 920), (1080, 1080), (840, 1080)], fill=(60, 70, 78))
    return img


def build_bases():
    return {
        "kitchen": build_kitchen(),
        "dining": build_dining(),
        "letter": build_letter(),
        "door": build_door(),
        "lorong": build_lorong(),
    }


# ------------------------------------------------------------------ helpers
def lamp_pulse(t):
    return 0.60 + 0.40 * math.sin(2 * math.pi * t / 2.5)


def apply_fog(frame, fogs, t):
    gi = int((math.sin(2 * math.pi * t / 25.0) + 1) / 2 * 2.99)
    frame.alpha_composite(fogs["ground"][gi],
                          (int(-40 + 40 * math.sin(t * 0.22)), 0))
    frame.alpha_composite(fogs["mid"],
                          (int(50 - 60 * math.sin(t * 0.17)), -20))
    frame.alpha_composite(fogs["high"],
                          (int(-30 + 30 * math.sin(t * 0.31)), 0))


def camera_crop(frame, z, ccx, ccy):
    cw, ch = int(W / z), int(H / z)
    x0 = max(0, min(W - cw, int(ccx) - cw // 2))
    y0 = max(0, min(H - ch, int(ccy) - ch // 2))
    return frame.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR).convert("RGB")


def keyframes(t, keys):
    """keys: [(t0,t1, z0,z1, cx0,cx1, cy0,cy1), ...] — hard cut antar key."""
    for (t0, t1, z0, z1, cx0, cx1, cy0, cy1) in keys:
        if t0 <= t < t1:
            u = clamp01((t - t0) / max(0.01, t1 - t0))
            return (lerp(z0, z1, u), lerp(cx0, cx1, u), lerp(cy0, cy1, u))
    t0, t1, z0, z1, cx0, cx1, cy0, cy1 = keys[-1]
    return (z1, cx1, cy1)


def paste_speaker(frame, spr, cx, feet_y, height, t, speaking, fear=False):
    """Sprite bicara WAJIB bergerak: head bob/sway +-8px + tremble saat takut."""
    if speaking:
        bob = 3.0 * math.sin(2 * math.pi * t / 0.9)
        sway = 0.8 * math.sin(2 * math.pi * t / 1.6)
        if fear:
            bob += 1.5 * math.sin(2 * math.pi * t / 7.0)
            sway += 0.5 * math.sin(2 * math.pi * t / 5.3)
    else:  # idle: napas pelan
        bob = 1.2 * math.sin(2 * math.pi * t / 2.4)
        sway = 0.3 * math.sin(2 * math.pi * t / 3.1)
    lib.paste_sprite(frame, spr, cx, int(feet_y + bob),
                     scale=height / spr.height, angle=sway)



# ------------------------------------------------------------------ Bagian 2
def part2_scene(t, lab, s, e):
    """Shot Bagian 2 (C15-C41) per chunk + sub-range.
    KAMERA: STATIS (cut antar shot) — maju-mundur 0x, TANPA nudge
    (lock v3). d = durasi chunk; sub-range dipotong dari (s, e).
    Return dict: base, keys, dcx/dcy/dsc (dandang, 0 = tidak ada),
    lift/shift/vibr/tilt (tutup), bones, steam, flags, tremble."""
    d = e - s
    out = {"base": "kitchen", "keys": [(s, e, 1.02, 1.02, 960, 960, 560, 560)],
           "dcx": 960, "dcy": 640, "dsc": 1.0,
           "lift": 0.0, "shift": 0.0, "vibr": 0.0, "tilt": 0.0,
           "bones": False, "steam": True, "flags": set(), "tremble": False}
    two = [(s, e, 1.02, 1.02, 960, 960, 560, 560)]
    med = [(s, e, 1.06, 1.06, 960, 960, 580, 580)]
    wide = [(s, e, 1.00, 1.00, 960, 960, 540, 540)]
    close_rian = [(s, e, 1.30, 1.30, 620, 620, 560, 560)]
    if lab == "C15":
        if t < s + 0.45 * d:
            out.update(base="letter",
                       keys=[(s, s + 0.45 * d, 1.02, 1.02, 960, 960, 540, 565)],
                       dcx=0, steam=False)
        else:
            out.update(base="kitchen",
                       keys=[(s + 0.45 * d, e, 1.00, 1.00, 960, 960, 540, 540)])
    elif lab == "C16":
        out.update(keys=two)
    elif lab == "C17":
        if t < s + 0.55 * d:
            out.update(keys=two)
        else:
            out.update(keys=[(s + 0.55 * d, e, 1.30, 1.30, 1300, 1300, 560, 560)])
    elif lab == "C18":
        out.update(keys=med)
    elif lab == "C19":
        if t < s + 0.6 * d:
            out.update(base="dining",
                       keys=[(s, s + 0.6 * d, 1.00, 1.00, 960, 960, 560, 560)],
                       dcx=0)
        else:
            out.update(base="door",
                       keys=[(s + 0.6 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=620, dcy=700, dsc=0.62)
    elif lab == "C20":
        if t < s + 0.5 * d:
            out.update(keys=med)
        else:
            out.update(base="lorong",
                       keys=[(s + 0.5 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0)
    elif lab == "C21":
        if t < s + 0.45 * d:
            out.update(keys=[(s, s + 0.45 * d, 1.30, 1.30, 620, 620, 560, 560)])
        else:
            out.update(base="lorong",
                       keys=[(s + 0.45 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0)
            if t < s + 0.45 * d + 1.5:
                out["flags"].add("lamp_on")
    elif lab == "C22":
        if t < s + 0.55 * d:
            out.update(keys=two)
        else:
            out.update(base="door",
                       keys=[(s + 0.55 * d, e, 1.60, 1.60, 1550, 1550, 575, 575)],
                       dcx=620, dcy=700, dsc=0.62)
    elif lab == "C23":
        if t < s + 0.5 * d:
            out.update(keys=[(s, s + 0.5 * d, 1.30, 1.30, 1300, 1300, 560, 560)])
        else:
            out.update(keys=[(s + 0.5 * d, e, 1.02, 1.02, 960, 960, 560, 560)])
    elif lab == "C24":
        if t < s + 0.45 * d:
            out.update(keys=wide)
        else:
            out.update(base="lorong",
                       keys=[(s + 0.45 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0)
    elif lab == "C25":
        out.update(base="lorong",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)], dcx=0)
    elif lab == "C26":
        if t < s + 0.4 * d:
            out.update(base="lorong",
                       keys=[(s, s + 0.4 * d, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0)
        else:
            out.update(base="lorong",
                       keys=[(s + 0.4 * d, e, 1.70, 1.70, 960, 960, 900, 900)],
                       dcx=0, flags={"floor_bone"})
    elif lab == "C27":
        if t < s + d / 3:
            out.update(base="lorong",
                       keys=[(s, s + d / 3, 1.70, 1.70, 960, 960, 900, 900)],
                       dcx=0, flags={"floor_bone"})
        elif t < s + 2 * d / 3:
            out.update(keys=[(s + d / 3, s + 2 * d / 3, 1.30, 1.30, 620, 620, 560, 560)])
        else:
            out.update(keys=[(s + 2 * d / 3, e, 1.06, 1.06, 960, 960, 580, 580)])
    elif lab == "C28":
        if t < s + 0.35 * d:
            out.update(base="dining",
                       keys=[(s, s + 0.35 * d, 1.00, 1.00, 960, 960, 560, 560)],
                       dcx=0)
        else:
            out.update(base="dining",
                       keys=[(s + 0.35 * d, e, 1.15, 1.15, 1100, 1100, 560, 560)],
                       dcx=0)
    elif lab == "C29":
        out.update(base="dining",
                   keys=[(s, e, 1.30, 1.30, 1200, 1200, 560, 560)], dcx=0)
    elif lab == "C30":
        if t < s + 0.5 * d:
            out.update(base="dining",
                       keys=[(s, s + 0.5 * d, 1.15, 1.15, 1100, 1100, 560, 560)],
                       dcx=0)
        else:
            out.update(keys=[(s + 0.5 * d, e, 1.06, 1.06, 960, 960, 580, 580)])
    elif lab == "C31":
        out.update(keys=close_rian)
    elif lab == "C32":
        if t < s + 0.5 * d:
            out.update(keys=med)
        else:
            out.update(base="door",
                       keys=[(s + 0.5 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=620, dcy=700, dsc=0.62, flags={"door_ajar"})
    elif lab == "C33":
        if t < s + d / 3:
            out.update(keys=[(s, s + d / 3, 1.00, 1.00, 960, 960, 540, 540)],
                       flags={"dark"})
        elif t < s + 2 * d / 3:
            out.update(keys=[(s + d / 3, s + 2 * d / 3, 1.30, 1.30, 620, 620, 560, 560)])
        else:
            out.update(base="door",
                       keys=[(s + 2 * d / 3, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=620, dcy=700, dsc=0.62, flags={"dark"})
    elif lab == "C34":
        if t < s + 0.55 * d:
            out.update(keys=[(s, s + 0.55 * d, 1.30, 1.30, 620, 620, 560, 560)])
        else:
            out.update(keys=[(s + 0.55 * d, e, 1.02, 1.02, 960, 960, 560, 560)])
    elif lab == "C35":
        out.update(keys=wide)
    elif lab == "C36":
        out.update(keys=med)
    elif lab == "C37":
        if t < s + 0.5 * d:
            out.update(keys=[(s, s + 0.5 * d, 1.22, 1.22, 960, 960, 640, 640)],
                       shift=-45.0 * clamp01((t - (s + 3.0)) / 0.6) if t >= s + 3.0 else 0.0)
            out["bones"] = out["shift"] < -8
        else:
            out.update(keys=[(s + 0.5 * d, e, 1.30, 1.30, 620, 620, 560, 560)],
                       shift=-45.0)
    elif lab == "C38":
        if t < s + 0.55 * d:
            out.update(keys=[(s, s + 0.55 * d, 1.30, 1.30, 960, 960, 640, 640)],
                       shift=-45.0, bones=True, flags={"big_bone"})
        else:
            out.update(keys=[(s + 0.55 * d, e, 1.30, 1.30, 620, 620, 560, 560)],
                       shift=-45.0)
    elif lab == "C39":
        out.update(keys=close_rian)
    elif lab == "C40":
        if t < s + 0.5 * d:
            out.update(keys=[(s, s + 0.5 * d, 1.30, 1.30, 620, 620, 560, 560)])
        else:
            out.update(keys=[(s + 0.5 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       flags={"dark"})
    elif lab == "C41":
        out.update(keys=close_rian)
    return out


def part2_sprites(frame, t, lab, s, e, speaker, dyn):
    """Sprite Bagian 2 (C15-C41). Arah hadap LOCKED: Rian kiri hadap
    kanan; Wito/Hendra kanan hadap kiri; 180 derajat dijaga.
    Pose mengikuti narasi per chunk (kualitas, bukan jumlah)."""
    d = e - s
    u = clamp01((t - s) / d)

    def sh(cx, feet_y=1000):
        dd = ImageDraw.Draw(frame, "RGBA")
        dd.ellipse([cx - 70, feet_y - 4, cx + 70, feet_y + 12], fill=(0, 0, 0, 90))

    if lab == "C15":
        return
    if lab == "C16":
        paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
        paste_speaker(frame, dyn["wito_serius"], 1300, 1000, 700, t, speaker == "wito")
        sh(620); sh(1300)
    elif lab == "C17":
        if t < s + 0.55 * d:
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_serius"], 1300, 1000, 700, t, False)
            sh(620); sh(1300)
        else:
            paste_speaker(frame, dyn["wito_serius"], 1300, 1000, 700, t, False)
            sh(1300)
    elif lab == "C18":
        paste_speaker(frame, dyn["wito_menutup"], 1300, 1000, 700, t, False)
        sh(1300)
    elif lab == "C19":
        if t >= s + 0.6 * d:
            paste_speaker(frame, dyn["rian_standing"], 700, 1000, 700, t, False)
            sh(700)
    elif lab == "C20":
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["rian_mengepel"], 620, 1000, 700, t,
                          speaker == "rian")
            sh(620)
        else:
            paste_speaker(frame, dyn["rian_menoleh"], 450, 1000, 650, t, False)
            sh(450)
    elif lab == "C21":
        if t < s + 0.45 * d:
            paste_speaker(frame, dyn["rian_membeku"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C22":
        if t < s + 0.55 * d:
            paste_speaker(frame, dyn["wito_menutup"], 1300, 1000, 700, t, False)
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
            sh(620); sh(1300)
    elif lab == "C23":
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["wito_serius"], 1300, 1000, 700, t,
                          speaker == "wito")
            sh(1300)
        else:
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_serius"], 1300, 1000, 700, t,
                          speaker == "wito")
            sh(620); sh(1300)
    elif lab == "C24":
        if t < s + 0.45 * d:
            paste_speaker(frame, dyn["rian_standing"], 500, 1000, 700, t, False)
            sh(500)
        else:
            paste_speaker(frame, dyn["rian_membeku"], 420, 1000, 600, t, False)
            sh(420)
            al = 0.55 * clamp01((t - (s + 0.45 * d)) / 3.0)
            if al > 0.01:
                lib.paste_sprite(frame, dyn["pocong_lorong"], 1350, 940,
                                 scale=650 / dyn["pocong_lorong"].height,
                                 angle=0.8 * math.sin(2 * math.pi * t / 3.0),
                                 alpha=al)
    elif lab == "C25":
        paste_speaker(frame, dyn["rian_membeku"], 420, 1000, 650, t, False)
        sh(420)
        lib.paste_sprite(frame, dyn["pocong_lorong"], 1350, 940,
                         scale=700 / dyn["pocong_lorong"].height,
                         angle=1.2 * math.sin(2 * math.pi * t / 3.0),
                         alpha=0.85)
    elif lab == "C26":
        if t < s + 0.4 * d:
            paste_speaker(frame, dyn["rian_heran"], 500, 1000, 700, t, False)
            sh(500)
        else:
            paste_speaker(frame, dyn["rian_memungut"], 800, 1000, 500, t, False)
            sh(800)
    elif lab == "C27":
        if t < s + d / 3:
            paste_speaker(frame, dyn["rian_memungut"], 800, 1000, 500, t, False)
            sh(800)
        elif t < s + 2 * d / 3:
            paste_speaker(frame, dyn["rian_bertanya"], 620, 1000, 700, t, False)
            sh(620)
        else:
            paste_speaker(frame, dyn["rian_memungut"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C28":
        if t >= s + 0.35 * d:
            paste_speaker(frame, dyn["hendra_dingin"], 1200, 1000, 720, t, False)
            paste_speaker(frame, dyn["rian_standing"], 700, 1000, 700, t, False)
            sh(700); sh(1200)
    elif lab == "C29":
        paste_speaker(frame, dyn["hendra_dingin"], 1200, 1000, 750, t,
                      speaker == "hendra")
        sh(1200)
    elif lab == "C30":
        if t < s + 0.5 * d:
            u2 = clamp01((t - s) / (0.5 * d))
            paste_speaker(frame, dyn["hendra_punggung"], int(1100 + 300 * u2),
                          1000, 700, t, False)
            sh(int(1100 + 300 * u2))
        else:
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C31":
        paste_speaker(frame, dyn["rian_menatap_tulang"], 620, 1000, 700, t, False)
        sh(620)
    elif lab == "C32":
        paste_speaker(frame, dyn["rian_standing"],
                      620 if t < s + 0.5 * d else 700, 1000, 700, t, False)
        sh(620 if t < s + 0.5 * d else 700)
    elif lab == "C33":
        if s + d / 3 <= t < s + 2 * d / 3:
            paste_speaker(frame, dyn["rian_membeku"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C34":
        if t < s + 0.55 * d:
            paste_speaker(frame, dyn["rian_membeku"], 620, 1000, 700, t,
                          speaker == "rian")
            sh(620)
    elif lab == "C35":
        return
    elif lab == "C36":
        paste_speaker(frame, dyn["rian_berjalan"], int(450 + 400 * u),
                      1000, 700, t, False)
        sh(int(450 + 400 * u))
    elif lab == "C37":
        if t >= s + 0.5 * d:
            paste_speaker(frame, dyn["rian_menghitung"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C38":
        if t >= s + 0.55 * d:
            paste_speaker(frame, dyn["rian_memungut"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C39":
        paste_speaker(frame, dyn["rian_tulang_lampu"], 620, 1000, 700, t, False)
        sh(620)
    elif lab == "C40":
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["rian_menatap_tulang"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C41":
        paste_speaker(frame, dyn["rian_menatap_tulang"], 620, 1000, 700, t, False)
        sh(620)


# ------------------------------------------------------------------ frame_at
def frame_at(t, bases, fogs, dyn):
    lab, speaker, u_chunk = chunk_at(t)
    if lab == "C0":
        cs, ce = 0.0, 5.0
    else:
        cs, ce = chunk_bounds(lab)
    p2flags = set()
    tremble = False  # FIX 2: hanya S6 (C10) yang bergetar
    # --- scene + camera keyframes ---
    if t < 5.0:
        base_key = "kitchen"
        # FIX 2: S0 STATIS (v1: dolly 1.18->1.22) — tutup terangkat yg bergerak
        keys = [(0.0, 5.0, 1.20, 1.20, 960, 960, 640, 640)]
        dandang_cx, dandang_cy, d_scale = 960, 640, 1.0
        lid_lift, lid_shift, lid_vibr, lid_tilt = 0.0, 0.0, 0.0, 0.0
        # cold open: tutup terangkat sendiri 0.8-2.5 dtk, lalu turun
        if 0.8 <= t < 2.5:
            lid_lift = 52.0 * math.sin(math.pi * clamp01((t - 0.8) / 1.7))
            lid_tilt = 3.5 * math.sin(math.pi * clamp01((t - 0.8) / 1.7))
        show_bones = lid_lift > 8
        steam = True
    elif t < 30.0:
        base_key = "kitchen"
        # FIX 2: S1 slow PAN (v1: 3 dolly berurutan) — z tetap, cx menyapu
        keys = [(5.0, 30.0, 1.02, 1.02, 960, 880, 550, 560)]
        dandang_cx, dandang_cy, d_scale = 960, 640, 1.0
        lid_lift = lid_shift = lid_vibr = lid_tilt = 0.0
        show_bones = False
        steam = True
    elif t < 60.0:
        # S2: wide resto ramai (30-45) STATIS -> CUT ke close-up PAPAN MENU
        # (45-52, C4 "tidak pernah ditulis di papan menu") -> CUT ke
        # close-up dandang (52-60). FIX 1 v3: DOLLY #1 DIHAPUS (dulu
        # 1.10->1.16 / 15 dtk); FIX 3 v3: papan menu dapat giliran tampil.
        base_key = "dining" if t < 52.0 else "kitchen"
        keys = [(30.0, 45.0, 1.00, 1.00, 960, 960, 560, 560),
                (45.0, 52.0, 1.60, 1.60, 960, 960, 210, 210),
                (52.0, 60.0, 1.16, 1.16, 960, 960, 640, 640)]
        dandang_cx, dandang_cy, d_scale = 960, 640, 1.0
        lid_lift = lid_shift = lid_vibr = lid_tilt = 0.0
        show_bones = False
        steam = True
    elif t < 75.0:
        base_key = "letter"
        # FIX 2: S3 TILT-DOWN pelan (v1: dolly 1.00->1.08) — z tetap, cy turun
        keys = [(60.0, 75.0, 1.02, 1.02, 960, 960, 540, 565)]
        dandang_cx = dandang_cy = d_scale = 0
        lid_lift = lid_shift = lid_vibr = lid_tilt = 0.0
        show_bones = False
        steam = False
    elif t < 100.0:
        base_key = "kitchen"
        # FIX 2: S4 STATIS penuh (v1: 3 key dolly naik-turun) — dialog statis,
        # gerakan dibawa pose + bicara (aturan kamera diam scene dialog)
        keys = [(75.0, 100.0, 1.02, 1.02, 960, 960, 560, 560)]
        dandang_cx, dandang_cy, d_scale = 960, 640, 1.0
        lid_lift = lid_shift = lid_vibr = lid_tilt = 0.0
        show_bones = False
        steam = True
    elif t < 130.0:
        base_key = "kitchen"
        # FIX 1 v3: DOLLY #2 DIHAPUS (dulu 1.06->1.12 / 12 dtk) — ganti CUT:
        # slide-ke-objek (100-108, z tetap) -> CUT close-up Wito (108-115,
        # C8 "Wito hanya menunjuk dandang itu") -> CUT two-shot medium
        # (115-130, z tetap). Gerakan maju-mundur = 0.
        keys = [(100.0, 108.0, 1.06, 1.06, 960, 930, 560, 580),
                (108.0, 115.0, 1.30, 1.30, 1300, 1300, 560, 560),
                (115.0, 130.0, 1.06, 1.06, 960, 960, 580, 580)]
        dandang_cx, dandang_cy, d_scale = 960, 640, 1.0
        lid_lift = lid_shift = lid_vibr = lid_tilt = 0.0
        show_bones = False
        steam = True
    elif t < 145.0:
        base_key = "kitchen"
        # FIX 1+2 v3: S6 = CLOSE-UP RIAN-BERTANYA STATIS (z 1.30 tetap,
        # dulu dolly 1.16->1.20) + TREMBLE hanya 137.5-143.5 (beat tegang
        # C10 tulang berderak, dulu tremble sepanjang 130-145).
        keys = [(130.0, 145.0, 1.30, 1.30, 620, 620, 560, 560)]
        tremble = 137.5 <= t < 143.5
        dandang_cx, dandang_cy, d_scale = 960, 640, 1.0
        # tutup bergetar saat tulang berderak (C10, ~140 dtk)
        lid_vibr = 4.0 * math.sin(2 * math.pi * t * 8.0) if 138.0 <= t < 143.0 else 0.0
        lid_lift = 6.0 if 138.0 <= t < 143.0 else 0.0
        lid_shift = lid_tilt = 0.0
        show_bones = lid_lift > 3
        steam = True
    elif t < 168.0:
        # FIX 4 (C12): scene pintu 145-158.5 (Rian-heran setelah pocong
        # hilang) lalu CUT ke close-up dandang 158.5-168 (tutup bergeser).
        # FIX 2: tanpa dolly — pintu STATIS, close-up dandang STATIS
        # (v1: dolly 1.00->1.12 ke dandang kecil di scene pintu).
        if t < 158.5:
            base_key = "door"
            keys = [(145.0, 158.5, 1.00, 1.00, 960, 960, 540, 540)]
            dandang_cx, dandang_cy, d_scale = 620, 700, 0.62
            lid_lift = lid_vibr = lid_tilt = lid_shift = 0.0
            show_bones = False
        else:
            base_key = "kitchen"
            keys = [(158.5, 168.0, 1.22, 1.22, 960, 960, 640, 640)]
            dandang_cx, dandang_cy, d_scale = 960, 640, 1.0
            lid_lift = lid_vibr = lid_tilt = 0.0
            # tutup bergeser 2 senti ke kiri saat SFX 160.21, lalu menetap
            lid_shift = -45.0 * clamp01((t - 160.21) / 0.6) if t >= 160.21 else 0.0
            show_bones = lid_shift < -8
        steam = True
    elif t < C15_START:
        base_key = "kitchen"
        # FIX 1 v3: S8 = CUT ke kitchen WIDE STATIS (z 1.00 tetap) — pull-back
        # 1.18->1.00 DIHAPUS (zoom-out 11 dtk juga gerakan maju-mundur).
        # Bagian 1 berakhir di C15_START (bukan 178.9): TIDAK ada black
        # fade di sini — cerita berlanjut ke Bagian 2.
        keys = [(168.0, C15_START, 1.00, 1.00, 960, 960, 540, 540)]
        dandang_cx, dandang_cy, d_scale = 960, 640, 1.0
        lid_lift = lid_vibr = lid_tilt = 0.0
        lid_shift = -45.0  # tutup tetap bergeser (jejak C12)
        show_bones = True
        steam = True
    else:
        # ---- Bagian 2 (C15-C41): shot per chunk, kamera STATIS ----
        sc = part2_scene(t, lab, cs, ce)
        base_key = sc["base"]
        keys = sc["keys"]
        dandang_cx, dandang_cy, d_scale = sc["dcx"], sc["dcy"], sc["dsc"]
        lid_lift, lid_shift = sc["lift"], sc["shift"]
        lid_vibr, lid_tilt = sc["vibr"], sc["tilt"]
        show_bones, steam = sc["bones"], sc["steam"]
        p2flags = sc["flags"]
        tremble = sc["tremble"]

    frame = bases[base_key].convert("RGBA")
    z, ccx, ccy = keyframes(t, keys)
    if tremble:  # FIX 2: getar kecil di beat tegang C10, z tetap
        ccx += 3.0 * math.sin(2 * math.pi * t * 6.0)
        ccy += 2.5 * math.sin(2 * math.pi * t * 7.3 + 1.0)

    # --- lampu dominan per scene (denyut 2,5 dtk) ---
    pulse = lamp_pulse(t)
    if base_key == "kitchen":
        a = dyn["glow_lamp"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * pulse).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_teplok_lamp(frame, 700, 300, t, scale=1.0)
        # api kompor kecil: nyala oranye mengintip di sisi bawah dandang
        fl = 0.7 + 0.3 * math.sin(2 * math.pi * t / 0.7)
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([760, 985, 1160, 1010], fill=(255, 120, 30, 28))
        for k, fx in enumerate((700, 1220)):
            fh = int((24 + 10 * math.sin(2 * math.pi * t / 0.7 + k * 2.1)) * fl)
            d.polygon([(fx - 20, 1002), (fx, 1002 - fh), (fx + 20, 1002)],
                      fill=(255, 140, 40, 220))
        # bulan lewat jendela (denyut pelan)
        f = 0.9 + 0.1 * math.sin(2 * math.pi * t / 4.0)
        a = dyn["glow_moon_win"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * f).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_dust(frame, t, 700, 300, n=10, spread=220)
        lib.draw_dust(frame, t, 960, 850, n=8, spread=200)
        # FIX 3 v3: jam dinding (jarum dinamis per chunk) — tampil di semua
        # shot dapur; glow-nya dipasang di seksi highlight di bawah.
        draw_wall_clock(frame, t)
    elif base_key == "dining":
        # FIX 5: cahaya praktis diperkuat — glow lampu gantung 0.55->0.85,
        # + wash hangat di dinding belakang baris duduk + glow lampu meja
        # depan + glow lantai dekat antrean, supaya tiap tokoh terbaca.
        for (lx, ly) in ((480, 200), (960, 180), (1440, 200)):
            # geser glow ke tiap lampu: buat layer per lampu dari glow generik
            gl = lib.radial_glow((W, H), (lx, ly), 270, WARM, peak=0.85)
            ga = np.array(gl)
            ga[..., 3] = (ga[..., 3].astype(np.float32) * pulse).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(ga, "RGBA"))
            lib.draw_teplok_lamp(frame, lx, ly, t, scale=0.9)
        for key in ("glow_dining_wash", "glow_table_lamp", "glow_queue_floor"):
            a = dyn[key].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * pulse).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
        # Bagian 2: jam dinding di ruang makan (1500,200) — C19 menyebut
        # "jam sembilan malam", C28/C30 di ruang makan malam hari.
        if t >= C15_START:
            draw_wall_clock(frame, t, cx=1500, cy=200)
        # pelanggan bergoyang pelan — gambar ulang kepala (fill + rim baru)
        d = ImageDraw.Draw(frame, "RGBA")
        for (sx, sy, sc, ph) in ((500, 700, 1.0, 0.0), (1240, 700, 1.0, 1.3),
                                 (880, 830, 1.1, 2.1)):
            bob = 2.0 * math.sin(2 * math.pi * t / 2.0 + ph)
            d.ellipse([sx - 26 * sc, sy - 110 * sc + bob, sx + 26 * sc, sy - 58 * sc + bob],
                      fill=FIG_FILL)
            _head_rim_arc(d, sx, sy, sc, bob)
    elif base_key == "letter":
        a = dyn["glow_letter_lamp"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * pulse).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_teplok_lamp(frame, 1500, 220, t, scale=1.0)
        lib.draw_dust(frame, t, 960, 540, n=10, spread=280)
    elif base_key == "lorong":
        # lampu kecil ujung lorong (redup, denyut pelan) + debu
        a = dyn["glow_lorong_lamp"].copy()
        lg = 0.8 + 0.2 * math.sin(2 * math.pi * t / 3.0)
        a[..., 3] = (a[..., 3].astype(np.float32) * lg).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_dust(frame, t, 960, 500, n=8, spread=220)
    elif base_key == "door":
        # celah cahaya tipis berdenyut pelan (dari balik pintu)
        a = dyn["glow_door_slit"].copy()
        sl = 0.75 + 0.25 * math.sin(2 * math.pi * t / 3.0)
        a[..., 3] = (a[..., 3].astype(np.float32) * sl).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_dust(frame, t, 1550, 600, n=8, spread=200)

    # --- dandang: tulang (saat tutup terangkat/bergeser) + tutup layer ---
    # HANYA di base yang menggambar badan dandang (kitchen/door); di
    # dining-wide dandang tidak terlihat, jadi tutup/uap TIDAK digambar.
    if dandang_cx and base_key in ("kitchen", "door"):
        d = ImageDraw.Draw(frame, "RGBA")
        if show_bones:
            draw_bones(d, dandang_cx, dandang_cy - 28, d_scale)
        frame.alpha_composite(lid_layer(dandang_cx, dandang_cy, d_scale,
                                        lift=lid_lift, shift_x=lid_shift,
                                        tilt=lid_tilt, vibr=lid_vibr))
        if steam:
            # FIX 1: uap lokal profil benar — tebal di bawah, wispy di atas
            draw_steam_v2(frame, dandang_cx, dandang_cy - 40, t,
                          height=110, scale=d_scale)

    # --- highlight glow (dandang / surat / pintu / jam / papan menu) ---
    # FIX 1 v3: glow HANYA cahaya (alpha) — kamera nudge DIHAPUS total:
    # `z *= (1+0.08*e)` + `ccx/ccy = lerp(...)` adalah penyebab utama
    # pusing di v2 (napas ~1.5 dtk di ~50% durasi, lihat audit_z_code.py).
    e_dandang = dandang_glow_env(t) if base_key in ("kitchen", "door") else 0.0
    if e_dandang > 0.02 and dandang_cx:
        a = dyn["hl_dandang"].copy() if dandang_cx == 960 else dyn["hl_dandang_small"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e_dandang)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        # tulang glow dingin tipis saat disebut (hanya di dandang besar)
        if dandang_cx == 960:
            a = dyn["hl_tulang"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.35 * e_dandang)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab == "C5":
        e = hl_pulse(t, CHUNK_STARTS[4], CHUNK_STARTS[4] + CHUNK_DURS[4])
        if e > 0.02:
            a = dyn["hl_surat"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    # FIX 3 v3: glow jam saat waktu disebut (C6, C8, C10)
    e_jam = hl_jam_env(t) if base_key == "kitchen" else 0.0
    if e_jam > 0.02:
        a = dyn["hl_jam"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e_jam)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
    # --- highlight Bagian 2 (glow saja, TANPA nudge — lock v3) ---
    if lab == "C15" and base_key == "letter":
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_surat"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab in ("C19", "C32", "C33") and base_key == "door":
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_pintu"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab in ("C24", "C25"):
        e = hl_pulse(t, cs, ce) if lab == "C25" else 0.4
        a = dyn["hl_pocong"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.6 * max(e, 0.3))).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab in ("C27", "C31", "C38", "C39", "C40", "C41"):
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_tulang"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.45 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab == "C28" and base_key == "dining":
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_papan"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab == "C19" and base_key == "dining":
        e_jam19 = hl_jam_env(t)
        if e_jam19 > 0.02:
            a = dyn["hl_jam_dining"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e_jam19)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    # FIX 3 v3: glow papan menu saat disebut (C4, 45-52)
    if base_key == "dining" and 45.0 <= t < 52.0:
        e_papan = hl_pulse(t, 45.0, 52.0)
        if e_papan > 0.02:
            a = dyn["hl_papan"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e_papan)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))

    # --- sprite ---
    if 75.0 <= t < 100.0:
        # two-shot: Rian kiri hadap kanan, Wito kanan hadap kiri
        rian_speaking = speaker == "rian"
        wito_speaking = speaker == "wito"
        if lab in ("C8", "C9"):
            wito_spr = dyn["wito_menunjuk"]
        else:
            wito_spr = dyn["wito_serius"]
        paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, rian_speaking)
        paste_speaker(frame, wito_spr, 1300, 1000, 700, t, wito_speaking)
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([620 - 70, 996, 620 + 70, 1012], fill=(0, 0, 0, 90))
        d.ellipse([1300 - 70, 996, 1300 + 70, 1012], fill=(0, 0, 0, 90))
    elif 100.0 <= t < 130.0:
        # S5: S5a slide (100-108) + S5c two-shot medium (115-130): dua tokoh.
        # S5b (108-115): CLOSE-UP Wito saja — dia yang menunjuk dandang
        # (C8 "Wito hanya menunjuk dandang itu"), Rian di luar frame kiri.
        if 108.0 <= t < 115.0:
            paste_speaker(frame, dyn["wito_menunjuk"], 1300, 1000, 700, t,
                          speaker == "wito")
            d = ImageDraw.Draw(frame, "RGBA")
            d.ellipse([1300 - 70, 996, 1300 + 70, 1012], fill=(0, 0, 0, 90))
        else:
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_menunjuk"], 1300, 1000, 700, t,
                          speaker == "wito")
            d = ImageDraw.Draw(frame, "RGBA")
            d.ellipse([620 - 70, 996, 620 + 70, 1012], fill=(0, 0, 0, 90))
            d.ellipse([1300 - 70, 996, 1300 + 70, 1012], fill=(0, 0, 0, 90))
    elif 130.0 <= t < 145.0:
        # FIX 2 v3 (C10): v2 TIDAK menggambar sprite apa pun di 130-145
        # (frame hanya dandang) — isi close-up RIAN-BERTANYA: ekspresi
        # bertanya dalam hati saat tulang berderak; jam 00:07 ikut tampil.
        paste_speaker(frame, dyn["rian_bertanya"], 620, 1000, 700, t, False)
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([620 - 70, 996, 620 + 70, 1012], fill=(0, 0, 0, 90))
    elif 145.0 <= t < 153.0:
        # S7: Rian menoleh ke pintu (kaget, takut) + pocong 2 kilasan (FIX 3:
        # sprite pocong-distant-v2; kilasan + waktu TETAP seperti v1)
        paste_speaker(frame, dyn["rian_menoleh"], 700, 1000, 700, t,
                      speaker == "rian", fear=True)
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([700 - 70, 996, 700 + 70, 1012], fill=(0, 0, 0, 90))
        pocong_on = (144.6 <= t < 147.4) or (149.3 <= t < 151.3)
        if pocong_on:
            # fade in/out 0.4 dtk tiap kilasan
            edges = [(144.6, 147.4), (149.3, 151.3)]
            al = 0.0
            for (a0, a1) in edges:
                if a0 <= t < a1:
                    al = min(clamp01((t - a0) / 0.4), clamp01((a1 - t) / 0.4))
            # kilasan 2: sedikit lebih dekat (lebih besar) — dia mendekat
            hgt = 520 if t < 148.0 else 560
            sway = 0.0 if t < 146.3 else 1.2 * math.sin(2 * math.pi * (t - 146.3) / 3.0)
            lib.paste_sprite(frame, dyn["pocong_distant"], 1560, 940,
                             scale=hgt / dyn["pocong_distant"].height,
                             angle=sway, alpha=0.70 * al)
            e = 0.6 * al
            a = dyn["hl_pintu"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * e).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
            # FIX 2: geser (pan) ke pintu saja — tanpa zoom/nudge saat pocong
            ccx = lerp(ccx, 1560, 0.25 * al)
    elif 153.0 <= t < 158.5:
        # FIX 4 (C12, bagian 1): pocong SUDAH hilang — potong ke Rian-heran
        # (bingung, bukan kaget): "Rian berkedip sekali. Sosok itu hilang."
        # Subjek = Rian-heran; pendukung = pintu kosong + celah cahaya.
        paste_speaker(frame, dyn["rian_heran"], 700, 1000, 700, t, False)
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([700 - 70, 996, 700 + 70, 1012], fill=(0, 0, 0, 90))
    elif 158.5 <= t < 168.0:
        # FIX 2 v3 (C12b): v2 juga tanpa sprite — Rian-heran di kiri frame,
        # close-up dandang di tengah (tutup bergeser, tulang terlihat).
        paste_speaker(frame, dyn["rian_heran"], 620, 1000, 700, t, False)
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([620 - 70, 996, 620 + 70, 1012], fill=(0, 0, 0, 90))

    elif t >= C15_START:
        # ---- sprite Bagian 2 ----
        part2_sprites(frame, t, lab, cs, ce, speaker, dyn)

    # --- overlay Bagian 2 (jejak / tulang besar / pintu / gelap) ---
    if "big_bone" in p2flags and dandang_cx:
        d = ImageDraw.Draw(frame, "RGBA")
        # tulang BESAR putih di rim dandang (C38) — goresan = garis samar,
        # BUKAN teks (subtitle OFF; nama Rian disampaikan narasi C39)
        d.line([(dandang_cx - 150, dandang_cy - 30),
                (dandang_cx + 170, dandang_cy - 55)], fill=(226, 222, 206), width=26)
        for (ex, ey) in ((dandang_cx - 150, dandang_cy - 30),
                         (dandang_cx + 170, dandang_cy - 55)):
            d.ellipse([ex - 22, ey - 22, ex + 22, ey + 22], fill=(226, 222, 206))
        d.line([(dandang_cx - 40, dandang_cy - 42),
                (dandang_cx + 60, dandang_cy - 50)], fill=(150, 144, 128), width=3)
    if "floor_bone" in p2flags:
        d = ImageDraw.Draw(frame, "RGBA")
        # jejak seretan kain + tulang kecil di lantai lorong (C26/C27)
        d.line([(700, 980), (1150, 900)], fill=(70, 80, 88), width=10)
        d.line([(1080, 930), (1180, 915)], fill=(210, 204, 188), width=12)
        d.ellipse([1072, 922, 1096, 946], fill=(210, 204, 188))
        d.ellipse([1160, 907, 1184, 931], fill=(210, 204, 188))
    if "door_ajar" in p2flags:
        d = ImageDraw.Draw(frame, "RGBA")
        # pintu sedikit terbuka: celah cahaya lebih lebar + uap keluar
        d.rectangle([1280, 200, 1312, 960], fill=(255, 200, 120))
        draw_steam_v2(frame, 1296, 600, t, height=80, scale=0.7)
    if "lamp_on" in p2flags:
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([935, 165, 985, 215], fill=(255, 220, 150))
        a = dyn["glow_lorong_lamp"].copy()
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if "dark" in p2flags:
        frame.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 70)))

    # --- fog3 (di atas segalanya, sebelum crop) ---
    apply_fog(frame, fogs, t)

    rgb = camera_crop(frame, z, ccx, ccy)

    # --- black fade: cold open 4.2-5.0 -> gelap, fade-in 5.0-5.8; akhir FADE_START..TOTAL ---
    if 4.2 <= t < 5.0:
        rgb = Image.blend(rgb, Image.new("RGB", (W, H), (0, 0, 0)),
                          clamp01((t - 4.2) / 0.8))
    elif 5.0 <= t < 5.8:
        rgb = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), rgb,
                          clamp01((t - 5.0) / 0.8))
    if t >= FADE_START:
        rgb = Image.blend(rgb, Image.new("RGB", (W, H), (0, 0, 0)),
                          clamp01((t - FADE_START) / 2.4))
    return rgb


def prepare():
    bases = build_bases()
    fogs = lib.build_fogs()
    dyn = {
        "glow_lamp": np.array(lib.radial_glow((W, H), (700, 300), 270, WARM, peak=0.85)),
        "glow_moon_win": np.array(lib.radial_glow((W, H), (225, 285), 160, (190, 210, 220), peak=0.25)),
        "glow_letter_lamp": np.array(lib.radial_glow((W, H), (1500, 220), 270, WARM, peak=0.85)),
        "glow_door_slit": np.array(lib.radial_glow((W, H), (1298, 580), 200, (255, 200, 120), peak=0.55)),
        # FIX 5: glow hangat dining — wash dinding baris duduk, lampu meja,
        # lantai antrean (dipakai di frame_at, dikali denyut lampu)
        "glow_dining_wash": np.array(lib.radial_glow((W, H), (960, 700), 520, WARM, peak=0.30)),
        "glow_table_lamp": np.array(lib.radial_glow((W, H), (970, 870), 200, WARM, peak=0.50)),
        "glow_queue_floor": np.array(lib.radial_glow((W, H), (150, 950), 220, WARM, peak=0.25)),
        "hl_dandang": np.array(lib.radial_glow((W, H), (960, 640), 340, WARM, peak=0.9)),
        "hl_dandang_small": np.array(lib.radial_glow((W, H), (620, 700), 220, WARM, peak=0.9)),
        "hl_tulang": np.array(lib.radial_glow((W, H), (960, 620), 200, (190, 210, 220), peak=0.5)),
        "hl_surat": np.array(lib.radial_glow((W, H), (960, 540), 300, WARM, peak=0.9)),
        "hl_pintu": np.array(lib.radial_glow((W, H), (1560, 600), 260, (255, 200, 140), peak=0.7)),
        # FIX 3 v3: glow jam dinding (1300,200) + glow papan menu (960,210)
        "hl_jam": np.array(lib.radial_glow((W, H), (1300, 200), 200, WARM, peak=0.9)),
        "hl_papan": np.array(lib.radial_glow((W, H), (960, 210), 260, WARM, peak=0.9)),
        # Bagian 2: glow lampu lorong + glow dingin pocong + glow jam dining
        "glow_lorong_lamp": np.array(lib.radial_glow((W, H), (960, 190), 200, WARM, peak=0.5)),
        "hl_pocong": np.array(lib.radial_glow((W, H), (1350, 600), 320, (190, 210, 220), peak=0.6)),
        "hl_jam_dining": np.array(lib.radial_glow((W, H), (1500, 200), 200, WARM, peak=0.9)),
        "rian_standing": lib.grade_sprite(SPR / "rian-standing.png", 0.90),
        "rian_menoleh": lib.grade_sprite(SPR / "rian-menoleh.png", 0.90),
        "rian_heran": lib.grade_sprite(SPR / "rian-heran.png", 0.90),  # FIX 4
        "rian_bertanya": lib.grade_sprite(SPR / "rian-bertanya.png", 0.90),  # FIX 2 v3
        "wito_menunjuk": lib.grade_sprite(SPR / "wito-menunjuk.png", 0.90),
        "wito_serius": lib.grade_sprite(SPR / "wito-serius.png", 0.90),
        "pocong_distant": lib.grade_sprite(SPR / "pocong-distant-v2.png", 0.90),  # FIX 3
        # ---- sprite baru Bagian 2 (sprites/ 10 menit) ----
        "rian_mengepel": lib.grade_sprite(SPR10 / "rian-mengepel.png", 0.90),
        "rian_memungut": lib.grade_sprite(SPR10 / "rian-memungut.png", 0.90),
        "rian_membeku": lib.grade_sprite(SPR10 / "rian-membeku.png", 0.90),
        "rian_menatap_tulang": lib.grade_sprite(SPR10 / "rian-menatap-tulang.png", 0.90),
        "rian_berjalan": lib.grade_sprite(SPR10 / "rian-berjalan.png", 0.90),
        "rian_menghitung": lib.grade_sprite(SPR10 / "rian-menghitung.png", 0.90),
        "rian_tulang_lampu": lib.grade_sprite(SPR10 / "rian-tulang-lampu.png", 0.90),
        "wito_menutup": lib.grade_sprite(SPR10 / "wito-menutup.png", 0.90),
        "hendra_dingin": lib.grade_sprite(SPR10 / "hendra-dingin.png", 0.90),
        "hendra_punggung": lib.grade_sprite(SPR10 / "hendra-punggung.png", 0.90),
        "pocong_lorong": lib.grade_sprite(SPR10 / "pocong-lorong.png", 0.90),
    }
    return bases, fogs, dyn


def _mid(lab, frac=0.5):
    i = CHUNK_LABELS.index(lab)
    return round(CHUNK_STARTS[i] + CHUNK_DURS[i] * frac, 2)


STILLS = {2.0: "t02-coldopen-10m", 35.0: "t35-dining-10m", 48.0: "t48-papan-menu-10m",
          55.0: "t55-dandang-glow-10m", 65.0: "t65-surat-10m",
          88.0: "t88-two-shot-10m", 112.0: "t112-wito-closeup-jam-10m",
          135.0: "t135-rian-bertanya-jam-10m", 140.0: "t140-tutup-bergetar-10m",
          150.0: "t150-pocong-pintu-10m", 156.0: "t156-rian-heran-10m",
          163.0: "t163-c12-dandang-10m", 170.0: "t170-kitchen-wide-10m",
          _mid("C16"): "c16-two-shot-aturan2-10m",
          _mid("C19", 0.3): "c19-dining-ramai-10m",
          _mid("C20", 0.3): "c20-mengepel-10m",
          _mid("C24", 0.8): "c24-lorong-sosok-10m",
          _mid("C25"): "c25-pocong-lorong-10m",
          _mid("C27", 0.6): "c27-bertanya-10m",
          _mid("C29"): "c29-hendra-10m",
          _mid("C31"): "c31-tulang-kecil-10m",
          _mid("C32", 0.7): "c32-pintu-0035-10m",
          _mid("C33", 0.5): "c33-membeku-10m",
          _mid("C37", 0.7): "c37-menghitung-10m",
          _mid("C38", 0.3): "c38-tulang-besar-10m",
          _mid("C39"): "c39-tulang-lampu-10m",
          _mid("C41", 0.3): "c41-tulang-nama-10m"}


def render_range(t0, t1, out, smoke=False):
    """Render range absolut [t0, t1) -> out (video-only). Dipakai farm
    (driver memanggil --t0/--t1/--out) dan render lokal per segmen."""
    n_frames = 48 if smoke else int(round((t1 - t0) * FPS))
    out = Path(out)
    print(f"range {t0}-{t1}s frames={n_frames} -> {out}", flush=True)
    bases, fogs, dyn = prepare()
    print("  bases+fogs+dyn ready", flush=True)
    FRAMES.mkdir(exist_ok=True)
    saved = {}
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-vf", "format=yuv420p", "-frames:v", str(n_frames),
         "-c:v", "libx264", "-crf", "23", "-preset", "medium",
         "-pix_fmt", "yuv420p", "-r", str(FPS), "-an", str(out)],
        stdin=subprocess.PIPE)
    t_start = time.time()
    try:
        for i in range(n_frames):
            t = t0 + i / FPS
            rgb = frame_at(t, bases, fogs, dyn)
            for target, name in STILLS.items():
                if name not in saved and t0 <= target < t1 and t >= target:
                    rgb.save(FRAMES / f"{name}.png")
                    saved[name] = round(t, 2)
                    print(f"  still {name} t={t:.2f}", flush=True)
            ff.stdin.write(rgb.tobytes())
            if i % 240 == 0:
                print(f"  frame {i}/{n_frames} t={t:.2f} elapsed={time.time() - t_start:.0f}s",
                      flush=True)
    finally:
        ff.stdin.close()
        ff.wait()
    print(f"range done exit={ff.returncode} {time.time() - t_start:.0f}s stills={saved}",
          flush=True)
    return ff.returncode


def render_segment(idx, smoke=False):
    t0, t1 = SEGMENTS[idx]
    out = SEG_DIR / f"video-base-10menit-seg{idx}.mp4"
    return render_range(t0, t1, out, smoke=smoke)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seg", type=int, default=None)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--t0", type=float, default=None)
    ap.add_argument("--t1", type=float, default=None)
    ap.add_argument("--out", type=str, default=None)
    a = ap.parse_args()
    if a.t0 is not None and a.t1 is not None and a.out:
        # Mode farm: render range absolut, video-only (tanpa cek exists).
        rc = render_range(a.t0, a.t1, a.out)
        if rc != 0:
            raise SystemExit(f"render_range ffmpeg exit {rc}")
        return
    SEG_DIR.mkdir(exist_ok=True)
    if a.smoke:
        render_segment(0, smoke=True)
        return
    segs = range(6) if a.all else [a.seg if a.seg is not None else 0]
    for idx in segs:
        out = SEG_DIR / f"video-base-10menit-seg{idx}.mp4"
        if out.exists():
            print(f"seg{idx} exists, skip ({out})", flush=True)
            continue
        rc = render_segment(idx)
        if rc != 0:
            raise SystemExit(f"seg{idx} ffmpeg exit {rc}")


if __name__ == "__main__":
    main()
