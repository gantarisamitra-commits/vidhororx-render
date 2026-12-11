#!/usr/bin/env python3
"""TULANG DI DANDANG — EPISODE PENUH v2 REMAKE (Horor ID Tumbal), renderer per-frame.

REMAKE PENUH 20 menit: semua 74 chunk C0-C73 di-render fresh
(0-1.236,64 dtk) dalam 13 segmen absolut ~100 dtk.
SATU-SATUNYA sumber waktu: episode-penuh-v2/audio/timings-episode-penuh-v2.json
(73 chunk bicara + C0 cold open) + episode-penuh-v2/beatmap-episode-penuh-v2.json.
Mesin (kamera statis, dandang kanonik, kain, uap, subtitle 33px, fog,
glow, paste_speaker) = render_rebuild_v5.py yang sudah lolos Gate 2,
diteruskan lewat render_episode_penuh.py (v1, lanjutan C42-C73).
Delta v2: Hendra 1 style BARU (*-v2 + varian hadap-kiri), Rian 4 pose baru,
BG L7-L13 (L13 turunan code L3), tutup LOCK -45 px C37-C41 (tanpa leaning
lid), C44 rian-tulang-besar, C48/C61 menulis-surat di letter_gelap,
C49 L12, C51 L4 + celemek v2, C69 laci + membuka-laci, C70 L10.
Usage (staging farm): python3 render_episode_penuh_v2.py --t0 T0 --t1 T1 --out OUT
Usage (lokal, dari staging): python3 render_episode_penuh_v2.py --seg N / --smoke
"""
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sendikaon_lib as lib

W, H = 1920, 1080
FPS = 24
HERE = Path(__file__).resolve().parent
SEG_DIR = HERE / "segments-v2"
FRAMES = HERE / "frames-v2"
SPR = HERE / "sprites"
BG = HERE / "backgrounds"  # v4: TIDAK dipakai lagi (arsip); BG = referensi AI-gen
REF = HERE / "referensi" / "lokasi"

clamp01 = lib.clamp01
lerp = lib.lerp
WARM = lib.WARM
RED = lib.RED
RED_DK = lib.RED_DK
WOOD = lib.WOOD
INK = (6, 9, 12)

with open(HERE / "audio" / "timings-episode-penuh-v2.json") as f:
    T = json.load(f)
TOTAL = float(T["total"])                  # 1236,64 dtk (mix v2)
CHUNK_STARTS = T["chunk_starts"]          # C1..C73 (v2)
CHUNK_DURS = T["chunk_durations"]
CHUNK_LABELS = T["chunk_labels"]
CHUNK_NAMES = T["chunk_names"]
C15_START = CHUNK_STARTS[14]              # 201,43 awal Bagian 2 (chunk C15, v2)
FADE_START = TOTAL - 5.0                  # black fade penutup 5,0 dtk (C73)
SEGMENTS = [(0.0, 100.0), (100.0, 200.0), (200.0, 300.0),
            (300.0, 400.0), (400.0, 500.0), (500.0, 600.0),
            (600.0, 700.0), (700.0, 800.0), (800.0, 900.0),
            (900.0, 1000.0), (1000.0, 1100.0), (1100.0, 1200.0),
            (1200.0, TOTAL)]
# Jangkar event audio v5 (BUKAN hardcode waktu v3):
#  - lid C12 = event lid_c12 timings v5 (177,43; v3: 164,79)
#  - tulang C10 = event bone_c10 timings v5 (149,82; v3: 139,80);
#    jendela angkat tutup = [t-0,5 , t+3,2] seperti v3 (139,3-143,0).
LID_C12_T = float(T["events"]["lid_c12"])
LID_C64_T = float(T["events"]["lid_c64"])  # 1061,57 v2 (C64, tutup terangkat sendiri)
BONE_C10_T = float(T["events"]["bone_c10"])
BONE_C10_T0, BONE_C10_T1 = BONE_C10_T - 0.5, BONE_C10_T + 3.2
# Split visual yang mengikuti batas SUB-CHUNK audio v5 (bukan 0,5d/0,55d):
#  - C9: two-shot s.d. akhir sub-chunk Wito (131,40), lalu Rian sendiri
#    untuk penutup Nora (motif "serakah").
#  - C37: paruh 1 s.d. awal hitungan Rian p2a (509,64), lalu Rian -ck +
#    tutup bersandar + tulang di bukaan.
C9_SPLIT_T = float(T["subchunks"]["C9"][2]["t_end"])
C37_SPLIT_T = float(T["subchunks"]["C37"][1]["t_start"])
# Push-in C32 v5: chunk hanya 3,59 dtk (v3: 17,29) — durasi 6,43 dtk TIDAK
# muat; LAJU dipertahankan (v3: +2,36% / 6,43 dtk = 0,3668%/dtk), durasi
# dipotong ke 0,45*d chunk; pintu-ajar tetap tampil dari 0,5d.
C32_PUSHIN_RATE = (1.085 / 1.06 - 1) / 6.43
C32_PUSHIN_DUR = min(6.43, 0.45 * CHUNK_DURS[CHUNK_LABELS.index("C32")])
C32_PUSHIN_Z1 = 1.06 * (1 + C32_PUSHIN_RATE * C32_PUSHIN_DUR)

with open(HERE / "beatmap-episode-penuh-v2.json") as f:
    BM = json.load(f)
CHUNKS = {c["id"]: c for c in BM["chunks"]}


def _speaker_token(s):
    """Timings v5 TIDAK punya chunk_speakers (v3 punya) — turunkan dari
    speaker chunk beatmap (token pertama = penutur utama; chunk campuran
    -> narator, sama seperti konvensi v3). Dipakai chunk_at() untuk flag
    `speaking` di sprites_draw; hanya berpengaruh di chunk 1 penutur
    (C6/C8/C11/C16/C20/C23/C29/C34)."""
    s = (s or "").strip()
    if s.startswith("Nora"):
        return "nora"
    if s.startswith("Rian"):
        return "rian"
    if s.startswith("Pak Wito"):
        return "wito"
    if s.startswith("Pocong"):
        return "pocong"
    if s.startswith("Pak Hendra"):
        return "hendra"
    return "nora"


def _speaker_from_file(fn):
    """Penutur dari nama file suara timings (C1-C73; beatmap lanjutan
    hanya berisi C42-C73, jadi CHUNKS tidak mencakup C1-C41)."""
    for tok in ("nora", "hendra", "rian", "pocong", "wito"):
        if f"-{tok}-" in fn:
            return tok
    return "nora"


CHUNK_SPEAKERS = [_speaker_from_file(T["subchunks"][lab][0]["file"])
                  for lab in CHUNK_LABELS]

# Jam dinding rebuild (salinan CLOCK_BY_CHUNK build_backgrounds.py step 4).
CLOCK_BY_CHUNK = {
    "C0": (9, 0), "C1": (9, 0), "C2": (12, 0), "C3": (9, 0), "C4": (9, 0),
    "C5": (9, 0), "C6": (9, 0), "C7": (9, 0), "C8": (12, 0), "C9": (12, 0),
    "C10": (12, 7), "C11": (12, 7), "C12": (12, 7), "C13": (12, 7),
    "C14": (12, 7),
    "C15": (9, 0), "C16": (12, 0), "C17": (9, 0), "C18": (9, 0),
    "C19": (9, 0), "C20": (10, 30), "C21": (10, 30), "C22": (10, 30),
    "C23": (10, 30), "C24": (12, 11), "C25": (12, 11), "C26": (12, 11),
    "C27": (12, 11), "C28": (12, 11), "C29": (12, 11), "C30": (12, 11),
    "C31": (12, 11), "C32": (12, 35), "C33": (12, 40), "C34": (12, 40),
    "C35": (12, 45), "C36": (12, 45), "C37": (12, 45), "C38": (12, 45),
    "C39": (12, 45), "C40": (1, 0), "C41": (1, 0),
    "C42": (1, 5), "C43": (1, 5), "C44": (1, 5), "C45": (1, 5),
    "C46": (1, 5), "C47": (1, 20), "C48": (1, 20), "C49": (21, 0),
    "C50": (21, 0), "C51": (21, 0), "C52": (21, 0), "C53": (0, 15),
    "C54": (0, 15), "C55": (0, 15), "C56": (0, 15), "C57": (0, 15),
    "C58": (0, 15), "C59": (0, 15), "C60": (21, 0), "C61": (9, 0),
    "C62": (21, 0), "C63": (12, 0), "C64": (0, 0), "C65": (0, 0),
    "C66": (0, 0), "C67": (0, 0), "C68": (0, 7), "C69": (0, 7),
    "C70": (0, 7), "C71": (0, 7), "C72": (0, 7), "C73": (0, 7),
}
# Chunk dengan clock_cut glow hangat (2,5 dtk, di awal chunk — konvensi v2).
CLOCK_CUT_GLOW = {"C2", "C6", "C8", "C10", "C16", "C19", "C20", "C24",
                  "C30", "C32", "C33", "C42", "C47", "C49", "C53", "C62",
                  "C63", "C64", "C69"}
# Clock cut TANPA glow (atmosferik, jam tampil di wide): C18, C35, C40.
# C30/C40: cut di tengah chunk (setelah paruh 1), bukan di awal.
CLOCK_CUT_MID = {"C30", "C40"}  # v5: cut di tengah chunk (paruh 1 + 2,5 dtk)

# --- v3 (Gate 2 ronde 2), jangkar ulang v5 ---
# Bisikan C33 (maya "Rian... Rian...") 457,45-459,64 dtk (voice event v5;
# v3: 485,88-488,07) — subtitle bisikan
# (Tumbal: semua putih) tampil di rentang itu, prioritas di atas subtitle
# narasi. v5: bisikan jatuh di JEDA 3,0 dtk antara C33 p1 (berakhir 457,10)
# dan p2 (mulai 460,10) — tidak menimpa narasi lagi (overlap 0,00 dtk).
WHISPER_SUB = (471.92, 474.11, ["Rian... Rian..."])  # v2: bisikan C33 (file v3 dipakai ulang)
# v4: kain lap LEBAR O5b di tutup dandang BESAR — tampil di shot dapur
# C18-C36 (kontinuitas; TIDAK di C37: tutup digeser ke samping dan kain
# ikut tutup — tidak tampil). Konstanta FINAL terukur dari sprite asli
# kain-lap-dandang-ck-lebar.png (1454x1072): KAIN_W=575 -> tinggi 424 px,
# paste top y=515; lebar opaque di pita tutup (y 560-630):
# 437/466/480/493/499 px (target audit 480-500 px di y~600: 480 px);
# tutup 415 px tertutup penuh + drape ~30-40 px tiap sisi di rim.
# (Agen aset: W=550 -> 456 px di y=600, di bawah target; agen audit:
# placeholder W=520 -> ~431 px. W=575 adalah hasil ukur ulang render v4.)
# KOREKSI test still: sprite O5b bentuknya taplak meja bulat — rok penuh
# (bawah y=939) MENELAN dandang: di framing C18/C22 (kamera ccy 410,
# frame terlihat s.d. y=842) badan dandang 0 px terlihat, shot terbaca
# "meja bertaplak" (test still /tmp/test-v4/c18.png + c23.png). Rok
# DIPOTONG di render (_kain_sprite) ke KAIN_BOTTOM_Y=770 (penerimaan
# audit: dangle 760-830; = panjang dangle v3, 140 px di bawah rim 630) —
# lebar di pita tutup + tutupan penuh TIDAK berubah; badan dandang
# terlihat 770-990 (220 px full frame, ~72 px di framing C18/C22).
KAIN_CHUNKS = {f"C{i}" for i in range(18, 37)}  # v2: kain O5b di tutup DANDANG BESAR C18-C36 (v5)
KAIN_CX, KAIN_CY, KAIN_W = 960, 727, 575
KAIN_BOTTOM_Y = 770
# C37 paruh 2: 6 tulang kecil sprite di dalam bukaan dandang (pusat, sudut).
C37_BONES = [(850, 610, -18), (920, 616, 8), (990, 608, -6),
             (1050, 614, 14), (890, 620, 22), (1030, 618, -12)]


def chunk_at(t):
    """(label, speaker, u) chunk yang sedang berbunyi di t; C0 = cold open.
    FIX 2 v2 (dipertahankan): jeda 0,8 dtk antar-chunk MENAHAN chunk
    sebelumnya (u=1.0) — bukan chunk baru, bukan C41.
    v5: di luar semua rentang chunk (hanya ekor black fade 572,20-573,70)
    fallback menahan C41 (by design — frame sudah hitam); TIDAK PERNAH
    mengembalikan chunk acak di tengah video (bug flash v1)."""
    if t < 5.0:
        return ("C0", "none", clamp01(t / 5.0))
    prev = None
    for i, (s, d) in enumerate(zip(CHUNK_STARTS, CHUNK_DURS)):
        if s <= t < s + d:
            return (CHUNK_LABELS[i], CHUNK_SPEAKERS[i], clamp01((t - s) / d))
        if t < s:  # jeda sebelum chunk i -> tahan chunk sebelumnya
            return prev if prev is not None else (CHUNK_LABELS[i], CHUNK_SPEAKERS[i], 0.0)
        prev = (CHUNK_LABELS[i], CHUNK_SPEAKERS[i], 1.0)
    return ("C73", "nora", 1.0)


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
    """Dandang disebut -> glow tiap chunk itu (daftar = v2 + C2)."""
    e = 0.0
    for lab, (s, d) in zip(CHUNK_LABELS, zip(CHUNK_STARTS, CHUNK_DURS)):
        if lab in ("C2", "C4", "C6", "C8", "C9", "C10", "C12", "C13",
                   "C18", "C22", "C23", "C35", "C36", "C37", "C38", "C40",
                   "C42", "C44", "C45", "C48", "C55", "C58",
                   "C62", "C64", "C66"):
            e = max(e, hl_pulse(t, s, s + d))
    return e


def hl_jam_env(t):
    """Glow jam menyala saat waktu disebut (cut 2,5 dtk, glow hangat)."""
    e = 0.0
    for lab in CLOCK_CUT_GLOW:
        s, d = chunk_bounds(lab)
        if lab in CLOCK_CUT_MID:
            e = max(e, hl_pulse(t, s + 0.5 * d, s + 0.5 * d + 2.5))
        else:
            e = max(e, hl_pulse(t, s, s + 2.5))
    return e


def draw_wall_clock(frame, hour, minute, cx=1300, cy=200, r=55):
    """Jam dinding code-drawn, jarum eksplisit per chunk (v2/step 4)."""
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
    ma = 2 * math.pi * minute / 60 - math.pi / 2
    ha = 2 * math.pi * ((hour % 12) + minute / 60) / 12 - math.pi / 2
    d.line([(cx, cy), (cx + 40 * math.cos(ma), cy + 40 * math.sin(ma))],
           fill=(30, 26, 22), width=4)
    d.line([(cx, cy), (cx + 26 * math.cos(ha), cy + 26 * math.sin(ha))],
           fill=(30, 26, 22), width=6)
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(30, 26, 22))


# ------------------------------------------------------------------ steam (v2, profil benar: tebal bawah, wispy atas)
def _steam_wisp_v2(t, phase, w=120, h=200):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    yn = yy / h
    yb = 1.0 - yn  # 0 di dandang, 1 di atas
    sigma = 8 + 30 * yb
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
    height = min(height, 110)
    if phase is None:
        phase = (x % 7) * 1.3
    w2 = int(120 * scale)
    h2 = int(200 * scale * height / 110.0)
    layer = _steam_wisp_v2(t, phase).resize((w2, h2), Image.BILINEAR)
    rise = int(8 * math.sin(t * 0.5 + phase))
    img.alpha_composite(layer, (int(x - w2 / 2), int(y_base - h2 - rise)))


def draw_bones(d, cx, cy, scale=1.0):
    """Tulang ayam di dalam dandang (v2, tidak berubah)."""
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


with open(HERE / "sprites" / "dandang-ai-geometry.json") as _f:
    _GEO = json.load(_f)
DANDANG_AI_SCALE = _GEO["scale"]
_LID_CACHE = {}


def _lid_sprite(scale):
    """Sprite tutup AI di-resize sekali per skala (dipanggil tiap frame)."""
    if scale not in _LID_CACHE:
        spr = Image.open(SPR / "dandang-ai-lid.png").convert("RGBA")
        s = DANDANG_AI_SCALE * scale
        _LID_CACHE[scale] = spr.resize(
            (max(1, round(spr.width * s)), max(1, round(spr.height * s))),
            Image.LANCZOS)
    return _LID_CACHE[scale]


def lid_layer(cx, cy, scale, lift=0.0, shift_x=0.0, tilt=0.0, vibr=0.0):
    """Tutup dandang AI Gate 2 — sprite dandang-ai-lid.png (bukan code).
    Kanonik: seam (garis temu tutup-badan) di cy-10 (rim 630 saat cy=640,
    mengikuti anchor lama); skala seragam DANDANG_AI_SCALE x `scale`.
    Titik seam di sprite dibaca dari dandang-ai-geometry.json.
    shift_x: -22 px = +2 cm (C12); -45 px = +4 cm total (C37)."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    spr = _lid_sprite(scale)
    s = DANDANG_AI_SCALE * scale
    sx, sy = _GEO["lid"]["seam_in_sprite"]
    lx = cx + shift_x
    ly = cy - 10 - lift + vibr  # seam y
    layer.alpha_composite(spr, (int(lx - sx * s), int(ly - sy * s)))
    if tilt:
        layer = layer.rotate(tilt, resample=Image.BICUBIC,
                             center=(int(lx), int(ly)))
    return layer


# --- v3: badan dandang / kain / tutup bersandar (sprite, bukan code) ---
_BODY_CACHE = {}
_KAIN_CACHE = {}


def _body_sprite():
    """Sprite badan dandang AI (satu referensi, dipakai ulang) — skala
    kanonik DANDANG_AI_SCALE; seam (678.5,120) -> (960,630)."""
    if "body" not in _BODY_CACHE:
        spr = Image.open(SPR / "dandang-ai-body.png").convert("RGBA")
        s = DANDANG_AI_SCALE
        _BODY_CACHE["body"] = spr.resize(
            (max(1, round(spr.width * s)), max(1, round(spr.height * s))),
            Image.LANCZOS)
    return _BODY_CACHE["body"]


def _body_layer():
    """Badan dandang sebagai layer full-frame, paste (705,585) — seam di
    (960,630). Dipakai di C37 (L1v tanpa dandang baked)."""
    spr = _body_sprite()
    sx, sy = _GEO["body"]["seam_in_sprite"]
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(spr, (int(960 - sx * DANDANG_AI_SCALE),
                                int(630 - sy * DANDANG_AI_SCALE)))
    return layer


# v4 P1: _body_fg_layer() DIHAPUS — foreground-body pass penyebab bacaan
# "masuk ke dalam dandang" (C18/C22/C37p2). Penghapusan hanya aman bersama
# perubahan kamera P2/P4 (kaki dipotong tepi bawah frame, bukan dandang).


def _kain_sprite():
    """v4: kain lap LEBAR O5b chroma-key, resize lebar KAIN_W=575 px
    (tinggi 424 px). Sprite lama kain-lap-dandang-ck.png SUPERSEDED.
    Rok dipotong di KAIN_BOTTOM_Y=770 (lihat konstanta di atas)."""
    if "kain" not in _KAIN_CACHE:
        spr = Image.open(SPR / "kain-lap-dandang-ck-lebar.png").convert("RGBA")
        h = round(KAIN_W * spr.height / spr.width)  # 424 (penuh)
        spr = spr.resize((KAIN_W, h), Image.LANCZOS)
        top = KAIN_CY - h // 2  # 515 (puncak kain)
        spr = spr.crop((0, 0, spr.width, KAIN_BOTTOM_Y - top))  # rok -> y 770
        _KAIN_CACHE["kain"] = (spr, top)
    return _KAIN_CACHE["kain"]


def _kain_layer():
    """v4: kain lap lebar O5b di tutup dandang besar; paste top tetap
    KAIN_CY - tinggi_penuh/2 = 515 (crop rok tidak menggeser puncak)."""
    spr, top = _kain_sprite()
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(spr, (KAIN_CX - KAIN_W // 2, top))
    return layer


# v4 P1: _kain_dangle_layer() DIHAPUS — hanya dipakai foreground pass.


def _leaning_lid_layer():
    """Tutup bersandar di samping dandang (C37p2): paste (1120,690), -62 deg
    (dari komposit fix_rian_v32)."""
    spr = _lid_sprite(1.0).rotate(-62, expand=True, resample=Image.BICUBIC)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(spr, (1120, 690))
    return layer


def lid_shift_at(t, lab):
    """Geser tutup kanonik: 0 s.d. C11; -22 px dari C12 (animasi saat SFX
    61 t=164,79); -45 px dari C37 (animasi s+3,0 dtk, 0,6 dtk)."""
    if lab in ("C37", "C38", "C39", "C40", "C41"):
        s, _ = chunk_bounds(lab)
        if lab == "C37":
            return -22.0 - 23.0 * clamp01((t - (s + 3.0)) / 0.6) if t >= s + 3.0 else -22.0
        return -45.0
    if lab in ("C12", "C13", "C14", "C15", "C16", "C17", "C18", "C19", "C20",
               "C21", "C22", "C23", "C24", "C25", "C26", "C27", "C28", "C29",
               "C30", "C31", "C32", "C33", "C34", "C35", "C36"):
        if lab == "C12":
            # v5: animasi tutup saat SFX 61 (event lid_c12 = 177,43).
            return (-22.0 * clamp01((t - LID_C12_T) / 0.6)
                    if t >= LID_C12_T else 0.0)
        return -22.0
    return 0.0


def draw_panci_kecil(d, cx, cy_top, scale=1.0):
    """Panci kecil REDESIGN Gate 2 (salinan backgrounds/build_backgrounds.py
    O2 — staging v4 tidak membawa backgrounds/, jadi fungsi ikut di sini).
    Ramping 190x120 (rasio 0,63 vs dandang ~0,89), tutup CEMBUNG + kenop
    kecil, gagang LOOP dua sisi (outline), stainless lebih terang
    (150-214 vs dandang AI ~100-140). cy_top = atas badan (rim); dome
    naik ~44 px di atasnya; dasar di cy_top+120 (duduk di counter y=900
    saat cy_top=780). Dipakai v4 di atas L1v (tanpa panci baked)."""
    w2 = int(95 * scale)
    hgt = int(120 * scale)
    d.polygon([(cx - w2, cy_top), (cx + w2, cy_top),
               (cx + int(w2 * 0.86), cy_top + hgt),
               (cx - int(w2 * 0.86), cy_top + hgt)], fill=(150, 158, 166))
    d.polygon([(cx - w2 + 6 * scale, cy_top), (cx - w2 + 30 * scale, cy_top),
               (cx - int(w2 * 0.86) + 26 * scale, cy_top + hgt),
               (cx - int(w2 * 0.86) + 6 * scale, cy_top + hgt)],
              fill=(178, 186, 194))
    d.polygon([(cx + w2 - 26 * scale, cy_top), (cx + w2 - 6 * scale, cy_top),
               (cx + int(w2 * 0.86) - 6 * scale, cy_top + hgt),
               (cx + int(w2 * 0.86) - 26 * scale, cy_top + hgt)],
              fill=(112, 120, 128))
    d.ellipse([cx - int(w2 * 0.86), cy_top + hgt - 10 * scale,
               cx + int(w2 * 0.86), cy_top + hgt + 10 * scale],
              fill=(104, 112, 120))
    d.rectangle([cx - w2, cy_top, cx + w2, cy_top + 9 * scale],
                fill=(198, 206, 214))
    for sgn in (-1, 1):
        if sgn < 0:
            x0, x1 = cx - w2 - 30 * scale, cx - w2 + 4 * scale
        else:
            x0, x1 = cx + w2 - 4 * scale, cx + w2 + 30 * scale
        d.rounded_rectangle([x0, cy_top + 34 * scale, x1, cy_top + 62 * scale],
                            radius=int(10 * scale), outline=(168, 176, 184),
                            width=max(3, int(6 * scale)))
    d.pieslice([cx - w2, cy_top - 44 * scale, cx + w2, cy_top + 44 * scale],
               180, 360, fill=(182, 190, 198))
    d.pieslice([cx - w2, cy_top - 44 * scale, cx + w2, cy_top + 44 * scale],
               180, 360, outline=(210, 218, 226), width=2)
    d.ellipse([cx - 12 * scale, cy_top - 62 * scale,
               cx + 12 * scale, cy_top - 40 * scale], fill=(140, 148, 156))
    d.ellipse([cx - 12 * scale, cy_top - 62 * scale,
               cx + 12 * scale, cy_top - 40 * scale],
              outline=(200, 208, 216), width=2)


# ------------------------------------------------------------------ bases (v4: referensi AI-gen, SATU MODE BG SAJA)
def _load_ref(stem):
    """Muat satu referensi lokasi AI-gen, resize 1920x1080 di kode.
    Lokal: .png; staging farm: .jpg (builder mengonversi agar <=20 MB)."""
    for ext in (".png", ".jpg"):
        p = REF / f"{stem}{ext}"
        if p.exists():
            im = Image.open(p).convert("RGBA")
            if im.size != (W, H):
                im = im.resize((W, H), Image.LANCZOS)
            return im
    raise FileNotFoundError(f"referensi lokasi {stem} tidak ditemukan di {REF}")


def build_bases():
    # v4 (INVENTARIS-REFERENSI.md §7): 0 base code-drawn. Semua BG AI-gen
    # + animasi coding (jam/uap/kabut/glow). backgrounds/base-*.png
    # SUPERSEDED — arsip, jangan dipakai. dandang_closeup MATI (tidak
    # pernah dipakai scene(); close-up C38 = kunci kamera di atas dapur).
    # kitchen = L1v (tanpa dandang baked) + sprite badan/tutup kanonik di
    # frame_at (keputusan render v4 — lihat header).
    _l1v = _load_ref("ref-dapur-tanpa-dandang")
    _l3 = _load_ref("ref-ruang-makan")
    # L13 (v2, INVENTARIS §10): turunan CODE dari L3 — x0,7 + tint dingin.
    # Bukan generate baru (2 generate AI ditolak); identitas/layout SAMA
    # PERSIS dengan L3. Preseden: L1v downscale diterima di v3.
    _l13 = ImageEnhance.Brightness(_l3.convert("RGB")).enhance(0.7)
    _l13 = Image.blend(_l13, Image.new("RGB", (W, H), (150, 170, 200)),
                       0.15).convert("RGBA")
    # letter_gelap (v2): turunan gelap+blur L5 untuk shot menulis-surat —
    # sprite menulis-surat SUDAH membawa meja+kursi sendiri; di atas L5
    # akan ada meja ganda (INVENTARIS §9). Bukan BG code-drawn murni:
    # turunan AI-ref, seperti L13.
    _l5 = _load_ref("ref-surat")
    _lg = ImageEnhance.Brightness(_l5.convert("RGB")).enhance(0.45)
    _lg = _lg.filter(ImageFilter.GaussianBlur(6)).convert("RGBA")
    return {
        "kitchen": _l1v,
        "kitchen_tanpa": _l1v,
        "dining": _l3,
        "dining_gelap": _l13,
        "letter": _l5,
        "letter_gelap": _lg,
        "door_closed": _load_ref("ref-pintu-dapur"),
        "door_locked": _load_ref("ref-pintu-dapur-terkunci"),
        "door_ajar": _load_ref("ref-pintu-dapur-ajar"),
        "lorong": _load_ref("ref-lorong"),
        "lorong_trace": _load_ref("ref-lorong-jejak"),
        "pintu_keluar": _load_ref("ref-pintu-keluar"),
        "jalan": _load_ref("ref-jalan-sepi-malam"),
        "rumah": _load_ref("ref-rumah-hendra-gelap"),
        "warung": _load_ref("ref-warung-baru"),
        "laci": _load_ref("ref-laci-warung"),
        "pintu_warung": _load_ref("ref-pintu-dapur-warung"),
        "dapur_kursi": _load_ref("ref-dapur-kursi-kosong"),
    }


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
    """Sprite bicara WAJIB bergerak: head bob/sway + tremble saat takut."""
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


def despill_green(img):
    """Kurangi fringe hijau di tepi semi-transparan (pocong v3, P8):
    piksel dengan G jauh di atas R/B ditarik ke max(R,B). Hanya dipakai
    saat load sprite pocong — file sprite TIDAK diubah."""
    a = np.array(img).astype(np.float32)
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    edge = (al > 20) & (al < 250)
    grn = edge & (g > r + 15) & (g > b + 15)
    a[..., 1][grn] = np.maximum(r[grn], b[grn])
    return Image.fromarray(a.astype(np.uint8), "RGBA")

# ------------------------------------------------------------------ subtitle (ON, FINAL 33 px)
SUB_FONT_PATHS = [HERE / "DejaVuSans-Bold.ttf",
                  Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]


def _sub_font():
    for p in SUB_FONT_PATHS:
        if p.exists():
            return ImageFont.truetype(str(p), 33)
    raise FileNotFoundError("DejaVuSans-Bold.ttf tidak ditemukan (lokal/staging)")


def _split_sentences(text):
    """Pecah teks chunk per kalimat (pertahankan terminator)."""
    parts = re.split(r"(?<=[.?!])\s+", text.strip())
    return [p for p in parts if p]


def _sub_units_for(text, s, e, chunk_id, speaker):
    """Unit subtitle per kalimat di dalam SATU span (sub-chunk): durasi
    per kalimat proporsional jumlah kata; kalimat >2 baris dipecah 2 unit.
    Kembalikan list (t0, t1, lines, meta)."""
    font = _sub_font()
    units = []
    dur = e - s
    sents = _split_sentences(text)
    words = [len(x.split()) for x in sents]
    tot = sum(words) or 1
    tcur = s
    for sent, w in zip(sents, words):
        sdur = dur * w / tot
        lines, cur = [], ""
        for word in sent.split():
            trial = (cur + " " + word).strip()
            if font.getlength(trial) <= 1750:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        meta = {"chunk": chunk_id, "speaker": speaker, "text": sent,
                "t_start": round(tcur, 2), "t_end": round(tcur + sdur, 2)}
        if len(lines) <= 2:
            units.append((tcur, tcur + sdur, lines, meta))
        else:
            half = len(lines) // 2
            m1 = dict(meta, t_end=round(tcur + sdur / 2, 2))
            m2 = dict(meta, t_start=round(tcur + sdur / 2, 2))
            units.append((tcur, tcur + sdur / 2, lines[:half], m1))
            units.append((tcur + sdur / 2, tcur + sdur, lines[half:], m2))
        tcur += sdur
    return units


SUBS_META = []


def _split_text_by_words(text, word_counts):
    """Belah teks chunk per jumlah kata sub-chunk timings (C55/C56/C64/
    C69: beatmap lanjutan tidak punya subchunks, teks hanya ada utuh)."""
    words = text.split()
    out, i = [], 0
    for n in word_counts:
        out.append(" ".join(words[i:i + n]))
        i += n
    if i < len(words) and out:
        out[-1] = out[-1] + " " + " ".join(words[i:])
    return out


def build_subtitles():
    """Daftar (t0, t1, [baris]) per unit tampil — v5: SATU unit per
    KALIMAT DI DALAM SUB-CHUNK (teks dari beatmap subchunks + span dari
    timings v5 subchunks, dipasangkan urut per chunk). Chunk tanpa
    subchunks di beatmap (C6/C8/C14/C16/C23/C24/C29/C39, 8 chunk) memakai
    teks chunk penuh + span sub-chunk tunggal timings (= span chunk).
    Maks 2 baris, lebar maks 1750 px @33px. SUBS_META sejajar SUBS:
    {chunk, speaker, text, t_start, t_end} per unit (dipakai verifier
    audit (m1)/(o) + subtitle-units-v5.json)."""
    global SUBS_META
    units, meta = [], []
    for c in BM["chunks"]:
        cid = c["id"]
        text = c.get("text", "")
        if cid == "C0" or not text:
            continue
        tsc = T["subchunks"][cid]          # timings v2: >=1 sub-chunk/chunk
        bsc = c.get("subchunks")           # beatmap v2: chunk punya subchunks
        if cid == "C33":
            # v2: beatmap C33 punya 3 subchunk (incl. p-whisper) vs timings
            # 2 — buang p-whisper; subtitle bisikan dari WHISPER_SUB.
            bsc = [bs for bs in bsc if bs.get("part") != "p-whisper"]
        if bsc:
            assert len(bsc) == len(tsc), \
                f"sub-chunk {cid}: beatmap {len(bsc)} vs timings {len(tsc)}"
            pairs = [(bs.get("text", ""), bs.get("speaker", c.get("speaker")),
                      ts["t_start"], ts["t_end"])
                     for bs, ts in zip(bsc, tsc)]
        elif len(tsc) == 1:
            pairs = [(text, c.get("speaker"), tsc[0]["t_start"], tsc[0]["t_end"])]
        else:
            # Lanjutan tanpa subchunks beatmap (C55/C56/C64/C69): belah
            # teks utuh per jumlah kata tiap sub-chunk timings.
            parts = _split_text_by_words(
                text, [ts.get("words", 0) for ts in tsc])
            spk2 = {"C55": "Nora", "C56": "Pak Hendra",
                    "C64": "Nora", "C69": "Nora"}.get(cid, c.get("speaker"))
            pairs = [(parts[0], c.get("speaker"),
                      tsc[0]["t_start"], tsc[0]["t_end"])]
            for part, ts in zip(parts[1:], tsc[1:]):
                pairs.append((part, spk2, ts["t_start"], ts["t_end"]))
        for (txt, spk, s, e) in pairs:
            for (t0, t1, lines, m) in _sub_units_for(txt, s, e, cid, spk):
                units.append((t0, t1, lines))
                meta.append(m)
    SUBS_META = meta
    return units, _sub_font()


def write_subtitle_units(path=None):
    """Tulis daftar unit subtitle v5 (teks + start/end + speaker + chunk)
    sebagai JSON — dipakai verifier audit (m1)/(o)."""
    import json as _json
    p = Path(path) if path else HERE / "subtitle-units-episode-penuh-v2.json"
    if not SUBS_META:
        build_subtitles()
    p.write_text(_json.dumps(
        {"version": "episode-penuh-v2", "total_s": TOTAL,
         "font_px": 33, "units": SUBS_META}, indent=2, ensure_ascii=False))
    return p


SUBS, SUB_FONT = build_subtitles()


def draw_subtitle(rgb, t):
    """Bakar subtitle 33px putih stroke hitam 2px, bawah-tengah ~90px
    dari bawah. Dipanggil SETELAH camera_crop, SEBELUM black fade.
    v3: bisikan C33 (WHISPER_SUB) prioritas di atas subtitle narasi."""
    lines = None
    if WHISPER_SUB[0] <= t < WHISPER_SUB[1]:
        lines = WHISPER_SUB[2]
    else:
        for (t0, t1, ls) in SUBS:
            if t0 <= t < t1:
                lines = ls
                break
    if not lines:
        return
    d = ImageDraw.Draw(rgb, "RGBA")
    lh = 42
    block_h = lh * len(lines)
    y_top = 990 - block_h
    for i, line in enumerate(lines):
        wlen = SUB_FONT.getlength(line)
        x = (W - wlen) / 2
        d.text((x, y_top + i * lh), line, font=SUB_FONT,
               fill=(255, 255, 255, 255), stroke_width=2,
               stroke_fill=(0, 0, 0, 255))


# ------------------------------------------------------------------ scene per chunk
def scene(t, lab, s, e):
    """Shot per chunk + sub-range (dari trace step 5 / beatmap shot).
    KAMERA: STATIS (cut antar shot) kecuali 2 push-in pelan (C32, C38).
    Return dict: base, keys, dcx/dcy/dsc (dandang, 0 = tidak ada),
    lift/shift/vibr/tilt (tutup), bones, steam, flags, no_lid (P1: C10
    tutup dibawa sprite — lid_layer TIDAK digambar), clock_cut (z 1.60
    di jam), no_clock (P5: C9)."""
    d = e - s
    out = {"base": "kitchen", "keys": [(s, e, 1.02, 1.02, 960, 960, 560, 560)],
           "dcx": 960, "dcy": 640, "dsc": 1.0,
           "lift": 0.0, "shift": 0.0, "vibr": 0.0, "tilt": 0.0,
           "bones": False, "steam": True, "flags": set(), "tremble": False,
           "no_lid": False, "clock_cut": False, "no_clock": False}
    two = [(s, e, 1.02, 1.02, 960, 960, 560, 560)]
    med = [(s, e, 1.06, 1.06, 960, 960, 580, 580)]
    wide = [(s, e, 1.00, 1.00, 960, 960, 540, 540)]
    close_rian = [(s, e, 1.30, 1.30, 620, 620, 560, 560)]
    clock_keys = lambda ccx: [(s, s + 2.5, 1.60, 1.60, ccx, ccx, 200, 200)]

    if lab == "C0":
        out.update(keys=[(0.0, 5.0, 1.20, 1.20, 960, 960, 640, 640)])
        if 0.8 <= t < 2.5:
            u = math.sin(math.pi * clamp01((t - 0.8) / 1.7))
            out["lift"] = 52.0 * u
            out["tilt"] = 3.5 * u
        out["bones"] = out["lift"] > 8
    elif lab == "C1":
        if t < s + 0.40 * d:
            out.update(base="dining",
                       keys=[(s, s + 0.40 * d, 1.00, 1.00, 960, 960, 560, 560)],
                       dcx=0, steam=False)
        else:
            out.update(base="letter",
                       keys=[(s + 0.40 * d, e, 1.02, 1.02, 960, 960, 550, 550)],
                       dcx=0, steam=False)
    elif lab == "C2":
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        else:
            out.update(keys=[(s + 2.5, e, 1.02, 1.02, 960, 960, 560, 560)])
    elif lab == "C3":
        out.update(base="dining", keys=wide, dcx=0, steam=False)
    elif lab == "C4":
        if t < s + 0.65 * d:
            out.update(keys=[(s, s + 0.65 * d, 1.22, 1.22, 960, 960, 640, 640)])
        else:
            out.update(base="dining",
                       keys=[(s + 0.65 * d, e, 1.60, 1.60, 960, 960, 210, 210)],
                       dcx=0, steam=False, flags={"papan"})
    elif lab == "C5":
        if t < s + 0.45 * d:
            out.update(base="letter",
                       keys=[(s, s + 0.45 * d, 1.02, 1.02, 960, 960, 550, 550)],
                       dcx=0, steam=False)
        else:
            out.update(keys=[(s + 0.45 * d, e, 1.02, 1.02, 960, 960, 560, 560)])
    elif lab == "C6":
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        else:
            out.update(keys=[(s + 2.5, e, 1.02, 1.02, 960, 960, 560, 560)])
    elif lab == "C7":
        if t < s + 0.5 * d:
            out.update(keys=two)
        else:
            out.update(base="dining",
                       keys=[(s + 0.5 * d, e, 1.15, 1.15, 1100, 1100, 560, 560)],
                       dcx=0, steam=False, flags={"papan"})
    elif lab == "C8":
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        else:
            out.update(keys=[(s + 2.5, e, 1.30, 1.30, 1300, 1300, 560, 560)])
    elif lab == "C9":
        # P5: jam TIDAK tampil di frame C9 (CLOCK_BY_CHUNK C9=(12,0) bekas
        # cut aturan; jam cerita 21:00) — no_clock sepanjang chunk.
        # v5: split di akhir sub-chunk Wito (C9_SPLIT_T=131,40) — two-shot
        # menutupi dialog Rian+Wito; Rian sendiri untuk penutup Nora.
        if t < C9_SPLIT_T:
            out.update(keys=[(s, C9_SPLIT_T, 1.30, 1.30, 1300, 1300, 560, 560)],
                       no_clock=True)
        else:
            out.update(keys=[(C9_SPLIT_T, e, 1.22, 1.22, 960, 960, 640, 640)],
                       no_clock=True)
    elif lab == "C10":
        # P1: tutup dibawa sprite (nopot) — lid_layer TIDAK digambar.
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True, no_lid=True)
        else:
            out.update(keys=[(s + 2.5, e, 1.22, 1.22, 960, 960, 640, 640)],
                       no_lid=True)
        # tulang berderak SFX 60 (event bone_c10 v5 = 149,82): tutup
        # "terangkat" (sprite naik + tulang terlihat di rim), lalu kembali.
        if BONE_C10_T0 <= t < BONE_C10_T1:
            out["bones"] = True
    elif lab == "C11":
        out.update(base="door_closed",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False)
    elif lab == "C12":
        out.update(keys=[(s, e, 1.22, 1.22, 960, 960, 640, 640)])
        out["shift"] = lid_shift_at(t, lab)
        out["bones"] = out["shift"] < -8
    elif lab == "C13":
        out.update(keys=med)
        out["shift"] = -22.0
        out["bones"] = True
    elif lab == "C14":
        out.update(keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False, flags={"black"})
    elif lab == "C15":
        if t < s + 0.45 * d:
            out.update(base="letter",
                       keys=[(s, s + 0.45 * d, 1.02, 1.02, 960, 960, 550, 550)],
                       dcx=0, steam=False)
        else:
            out.update(keys=[(s + 0.45 * d, e, 1.00, 1.00, 960, 960, 540, 540)])
        out["shift"] = -22.0
    elif lab == "C16":
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        else:
            out.update(keys=[(s + 2.5, e, 1.02, 1.02, 960, 960, 560, 560)])
        out["shift"] = -22.0
    elif lab == "C17":
        if t < s + 0.55 * d:
            out.update(keys=two)
        else:
            out.update(keys=[(s + 0.55 * d, e, 1.30, 1.30, 1300, 1300, 560, 560)])
        out["shift"] = -22.0
    elif lab == "C18":
        # v4 P2: subjek Wito + dandang BESAR (kain lebar di tutupnya,
        # tangan Wito di atas kain); panci kecil cuma latar kanan.
        # Medium shot kamera (1150,410) z=1.25 — kaki Wito dipotong tepi
        # bawah frame (bukan dandang); badan utuh di samping dandang.
        out.update(keys=[(s, e, 1.25, 1.25, 1150, 1150, 410, 410)])
        out["shift"] = -22.0
    elif lab == "C19":
        if t < s + 2.5:
            out.update(base="dining",
                       keys=[(s, s + 2.5, 1.60, 1.60, 1500, 1500, 200, 200)],
                       dcx=0, steam=False, clock_cut=True)
        elif t < s + 0.6 * d:
            out.update(base="dining",
                       keys=[(s + 2.5, s + 0.6 * d, 1.00, 1.00, 960, 960, 560, 560)],
                       dcx=0, steam=False)
        else:
            out.update(base="door_closed",
                       keys=[(s + 0.6 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
        out["shift"] = -22.0
    elif lab == "C20":
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        elif t < s + 0.5 * d:
            out.update(keys=[(s + 2.5, s + 0.5 * d, 1.06, 1.06, 960, 960, 580, 580)])
        else:
            out.update(base="lorong",
                       keys=[(s + 0.5 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
        out["shift"] = -22.0
    elif lab == "C21":
        if t < s + 0.45 * d:
            # v3: shot 1 LORONG (bukan dapur) — Rian lanjut dari posisi
            # akhir C20 (470) lalu berjalan ke 585; kamera ikut bergerak.
            out.update(base="lorong",
                       keys=[(s, s + 3.0, 1.30, 1.30, 470, 585, 560, 560),
                             (s + 3.0, s + 0.45 * d, 1.30, 1.30, 585, 585, 560, 560)])
        else:
            out.update(base="lorong",
                       keys=[(s + 0.45 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
            if t < s + 0.45 * d + 1.5:
                out["flags"].add("lamp_on")
        out["shift"] = -22.0
    elif lab == "C22":
        if t < s + 0.55 * d:
            # v4 P3: sama persis seperti C18 (Wito -ck + kain lebar).
            out.update(keys=[(s, s + 0.55 * d, 1.25, 1.25, 1150, 1150, 410, 410)])
        else:
            out.update(base="door_locked",
                       keys=[(s + 0.55 * d, e, 1.60, 1.60, 1550, 1550, 575, 575)],
                       dcx=0, dcy=0, dsc=0, steam=False)
        out["shift"] = -22.0
    elif lab == "C23":
        # Gate 2 v2: close-up Wito + two-shot di-reframe ke Wito/panci
        # (medium shot); dandang besar cuma latar kiri.
        if t < s + 0.5 * d:
            out.update(keys=[(s, s + 0.5 * d, 1.25, 1.25, 1400, 1400, 560, 560)])
        else:
            out.update(keys=[(s + 0.5 * d, e, 1.25, 1.25, 1400, 1400, 560, 560)])
        out["shift"] = -22.0
    elif lab == "C24":
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        elif t < s + 0.45 * d:
            out.update(keys=[(s + 2.5, s + 0.45 * d, 1.00, 1.00, 960, 960, 540, 540)])
        else:
            out.update(base="lorong",
                       keys=[(s + 0.45 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
        out["shift"] = -22.0
    elif lab == "C25":
        out.update(base="lorong",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)], dcx=0,
                   steam=False)
        out["shift"] = -22.0
    elif lab == "C26":
        if t < s + 0.4 * d:
            out.update(base="lorong_trace",
                       keys=[(s, s + 0.4 * d, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
        else:
            out.update(base="lorong_trace",
                       keys=[(s + 0.4 * d, e, 1.70, 1.70, 960, 960, 900, 900)],
                       dcx=0, steam=False)
        out["shift"] = -22.0
    elif lab == "C27":
        if t < s + d / 3:
            out.update(base="lorong_trace",
                       keys=[(s, s + d / 3, 1.70, 1.70, 960, 960, 900, 900)],
                       dcx=0, steam=False)
        elif t < s + 2 * d / 3:
            out.update(keys=[(s + d / 3, s + 2 * d / 3, 1.30, 1.30, 620, 620, 560, 560)])
        else:
            out.update(keys=[(s + 2 * d / 3, e, 1.06, 1.06, 960, 960, 580, 580)])
        out["shift"] = -22.0
    elif lab == "C28":
        if t < s + 0.35 * d:
            out.update(base="dining",
                       keys=[(s, s + 0.35 * d, 1.00, 1.00, 960, 960, 560, 560)],
                       dcx=0, steam=False)
        else:
            out.update(base="dining",
                       keys=[(s + 0.35 * d, e, 1.15, 1.15, 1100, 1100, 560, 560)],
                       dcx=0, steam=False)
        out["shift"] = -22.0
    elif lab == "C29":
        out.update(base="dining",
                   keys=[(s, e, 1.30, 1.30, 1200, 1200, 560, 560)], dcx=0,
                   steam=False)
        out["shift"] = -22.0
    elif lab == "C30":
        if t < s + 0.5 * d:
            out.update(base="pintu_keluar",
                       keys=[(s, s + 0.5 * d, 1.15, 1.15, 1100, 1100, 560, 560)],
                       dcx=0, steam=False)
        elif t < s + 0.5 * d + 2.5:
            out.update(keys=[(s + 0.5 * d, s + 0.5 * d + 2.5, 1.60, 1.60,
                              1300, 1300, 200, 200)], clock_cut=True)
        else:
            out.update(keys=[(s + 0.5 * d + 2.5, e, 1.06, 1.06, 960, 960, 580, 580)])
        out["shift"] = -22.0
    elif lab == "C31":
        if t < s + 0.5 * d:
            out.update(keys=close_rian)
        else:
            # Gate 2 v2: close-up TANGAN Rian + tulang kecil — kamera di
            # telapak (675.5, 532.6, ukur sprite rian-menatap-tulang-
            # di-telapak-tangan.png); dandang bukan fokus.
            out.update(keys=[(s + 0.5 * d, e, 2.00, 2.00, 676, 676, 533, 533)],
                       flags={"tulang_kecil"})
        out["shift"] = -22.0
    elif lab == "C32":
        # v5: chunk hanya 3,59 dtk (v3: 17,29) — push-in 6,43 dtk TIDAK
        # muat. LAJU dipertahankan (0,37%/dtk): z 1.06->C32_PUSHIN_Z1
        # selama C32_PUSHIN_DUR, lalu tahan s.d. 0,5d, lalu pintu-ajar.
        if t < s + C32_PUSHIN_DUR:
            out.update(keys=[(s, s + C32_PUSHIN_DUR, 1.06, C32_PUSHIN_Z1,
                              960, 960, 580, 580)])
        elif t < s + 0.5 * d:
            out.update(keys=[(s + C32_PUSHIN_DUR, s + 0.5 * d, C32_PUSHIN_Z1,
                              C32_PUSHIN_Z1, 960, 960, 580, 580)])
        else:
            out.update(base="door_ajar",
                       keys=[(s + 0.5 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, dcy=0, dsc=0, steam=False, flags={"door_ajar"})
        out["shift"] = -22.0
    elif lab == "C33":
        # P11: TANPA overlay dark (lampu dapur tetap menyala).
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        elif t < s + d / 3:
            out.update(keys=[(s + 2.5, s + d / 3, 1.00, 1.00, 960, 960, 540, 540)])
        elif t < s + 2 * d / 3:
            out.update(keys=[(s + d / 3, s + 2 * d / 3, 1.30, 1.30, 620, 620, 560, 560)])
        else:
            out.update(base="door_ajar",
                       keys=[(s + 2 * d / 3, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
        out["shift"] = -22.0
    elif lab == "C34":
        if t < s + 0.55 * d:
            out.update(keys=[(s, s + 0.55 * d, 1.30, 1.30, 620, 620, 560, 560)])
        else:
            out.update(keys=[(s + 0.55 * d, e, 1.02, 1.02, 960, 960, 560, 560)])
        out["shift"] = -22.0
    elif lab == "C35":
        # Jam 00:45 atmosferik tampil di wide, TANPA glow penanda.
        out.update(keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)])
        out["shift"] = -22.0
    elif lab == "C36":
        out.update(keys=med)
        out["shift"] = -22.0
    elif lab == "C37":
        # v3: BG L1v tanpa dandang/tutup (dandang = sprite, bukan baked);
        # paruh 2 frame rapat di dandang + Rian (1000,560), bukan (620,560).
        # v5: split di awal hitungan Rian (C37_SPLIT_T=509,64, sub-chunk
        # p2a) — bukan 0,5d (506,03, masih narasi Nora p1).
        out.update(base="kitchen_tanpa")
        if t < C37_SPLIT_T:
            out.update(keys=[(s, C37_SPLIT_T, 1.22, 1.22, 960, 960, 640, 640)])
            out["shift"] = lid_shift_at(t, lab)
            out["bones"] = out["shift"] < -8
        else:
            # v4 P4: kamera ccy 560->440 (kaki Rian dipotong tepi bawah
            # frame); paruh 1 TIDAK DIUBAH.
            out.update(keys=[(C37_SPLIT_T, e, 1.30, 1.30, 1000, 1000, 440, 440)],
                       shift=-45.0)
    elif lab == "C38":
        if t < s + 10.51:
            # PUSH-IN #2: tulang besar, z 1.30->1.34 selama 10,51 dtk
            # = +3,08% total, 0,29%/dtk — SANGAT pelan, satu arah.
            out.update(keys=[(s, s + 10.51, 1.30, 1.34, 960, 960, 640, 640)],
                       shift=-45.0, bones=True, flags={"big_bone"})
        else:
            out.update(keys=[(s + 10.51, e, 1.30, 1.30, 620, 620, 560, 560)],
                       shift=-45.0)
    elif lab == "C39":
        out.update(keys=close_rian)
        out["shift"] = -45.0
    elif lab == "C40":
        if t < s + 0.5 * d:
            out.update(keys=[(s, s + 0.5 * d, 1.30, 1.30, 620, 620, 560, 560)])
        elif t < s + 0.5 * d + 2.5:
            # Cut jam 01:00 atmosferik — TANPA glow penanda.
            out.update(keys=[(s + 0.5 * d, s + 0.5 * d + 2.5, 1.60, 1.60,
                              1300, 1300, 200, 200)], clock_cut=True)
        else:
            out.update(keys=[(s + 0.5 * d + 2.5, e, 1.00, 1.00, 960, 960, 540, 540)])
        out["shift"] = -45.0
    elif lab == "C41":
        out.update(keys=close_rian)
        out["shift"] = -45.0

    # ---- LANJUTAN C42-C73 (episode penuh; t >= 573,70) ----
    elif lab == "C42":
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        else:
            out.update(keys=[(s + 2.5, e, 1.02, 1.02, 960, 960, 560, 560)])
        out["shift"] = -45.0
    elif lab == "C43":
        out.update(keys=two)
        out["shift"] = -45.0
    elif lab == "C44":
        out.update(keys=close_rian)
        out["shift"] = -45.0
    elif lab == "C45":
        out.update(keys=[(s, e, 1.22, 1.22, 960, 960, 560, 560)])
        out["shift"] = -45.0
    elif lab == "C46":
        out.update(keys=two)
        out["shift"] = -45.0
    elif lab == "C47":
        if t < s + 2.5:
            out.update(base="jalan", keys=clock_keys(1300), clock_cut=True,
                       dcx=0, steam=False)
        else:
            out.update(base="jalan",
                       keys=[(s + 2.5, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
    elif lab == "C48":
        # v2: sprite menulis-surat SUDAH membawa meja+kursi; di atas
        # letter_gelap (turunan gelap L5) supaya tidak ada meja ganda.
        out.update(base="letter_gelap",
                   keys=[(s, e, 1.30, 1.30, 750, 750, 700, 700)],
                   dcx=0, steam=False)
    elif lab == "C49":
        if t < s + 2.5:
            out.update(base="dining",
                       keys=[(s, s + 2.5, 1.60, 1.60, 1500, 1500, 200, 200)],
                       dcx=0, steam=False, clock_cut=True)
        else:
            # v2: L12 dapur-kursi-kosong — kursi Wito ter-bake di BG
            # (tanpa sticker kursi); Rian masuk-gelisah di kiri (620).
            out.update(base="dapur_kursi",
                       keys=[(s + 2.5, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
        out["shift"] = -45.0
    elif lab == "C50":
        out.update(base="dining",
                   keys=[(s, e, 1.15, 1.15, 1100, 1100, 560, 560)],
                   dcx=0, steam=False, flags={"papan"})
        out["shift"] = -45.0
    elif lab == "C51":
        # v2: BG L4 (dinding pintu dapur, tempat paku celemek); celemek
        # v2 layer paling depan; Rian menatap-celemek di kiri.
        out.update(base="door_closed",
                   keys=[(s, e, 1.30, 1.30, 1150, 1150, 560, 560)],
                   dcx=0, steam=False)
        out["shift"] = -45.0
    elif lab == "C52":
        out.update(base="door_locked",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False)
    elif lab == "C53":
        if t < s + 2.5:
            out.update(keys=clock_keys(1300), clock_cut=True)
        else:
            out.update(keys=[(s + 2.5, e, 1.00, 1.00, 960, 960, 540, 540)])
        out["shift"] = -45.0
    elif lab == "C54":
        out.update(base="dining",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False)
    elif lab == "C55":
        out.update(base="dining",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False)
    elif lab == "C56":
        out.update(keys=[(s, e, 1.30, 1.30, 960, 960, 560, 560)])
        out["shift"] = -45.0
    elif lab == "C57":
        out.update(keys=two)
        out["shift"] = -45.0
    elif lab == "C58":
        if t < s + 0.5 * d:
            out.update(keys=[(s, s + 0.5 * d, 1.30, 1.30, 960, 960, 560, 560)])
        else:
            out.update(keys=[(s + 0.5 * d, e, 1.22, 1.22, 960, 960, 640, 640)])
        out["shift"] = -45.0
    elif lab == "C59":
        out.update(keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)])
        out["shift"] = -45.0
    elif lab == "C60":
        out.update(base="rumah",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False)
    elif lab == "C61":
        # v2: seperti C48 tapi TANPA sprite tulang (tulang kecil hilang).
        out.update(base="letter_gelap",
                   keys=[(s, e, 1.30, 1.30, 750, 750, 700, 700)],
                   dcx=0, steam=False)
    elif lab == "C62":
        # L3v gelap-sengaja: dandang kanonik + glow kuat (frame_at).
        if t < s + 2.5:
            out.update(base="dining_gelap",
                       keys=[(s, s + 2.5, 1.60, 1.60, 1500, 1500, 200, 200)],
                       clock_cut=True)
        else:
            out.update(base="dining_gelap",
                       keys=[(s + 2.5, e, 1.00, 1.00, 960, 960, 540, 540)])
        out["shift"] = -45.0
    elif lab == "C63":
        out.update(keys=two)
        out["shift"] = -45.0
    elif lab == "C64":
        if t < s + 2.5:
            out.update(base="kitchen_tanpa", keys=clock_keys(1300),
                       clock_cut=True)
        else:
            out.update(base="kitchen_tanpa",
                       keys=[(s + 2.5, e, 1.22, 1.22, 960, 960, 640, 640)])
        out["shift"] = -45.0
        # Tutup terangkat sendiri saat SFX 61 (event lid_c64 = 1030,02).
        out["lift"] = 52.0 * clamp01((t - LID_C64_T) / 1.0) if t >= LID_C64_T else 0.0
        out["bones"] = out["lift"] > 8
        # TANPA big_bone overlay: sprite tulang 340 px menimpa tutup yang
        # sedang terangkat; tulang baru diwakili draw_bones di bukaan.
    elif lab == "C65":
        out.update(keys=close_rian)
        out["shift"] = -45.0
    elif lab == "C66":
        # Hendra di SAMPING dandang (lock v4/v5): kamera seperti C18.
        # no_clock: jam (1300,200) jatuh tepat di belakang kepala Hendra.
        out.update(keys=[(s, e, 1.25, 1.25, 1150, 1150, 410, 410)],
                   no_clock=True)
        out["shift"] = -45.0
    elif lab == "C67":
        if t < s + 0.5 * d:
            out.update(base="letter",
                       keys=[(s, s + 0.5 * d, 1.02, 1.02, 960, 960, 550, 550)],
                       dcx=0, steam=False)
        else:
            out.update(base="dining",
                       keys=[(s + 0.5 * d, e, 1.00, 1.00, 960, 960, 560, 560)],
                       dcx=0, steam=False, flags={"papan"})
        out["shift"] = -45.0
    elif lab == "C68":
        out.update(base="warung",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False)
    elif lab == "C69":
        if t < s + 2.5:
            out.update(base="laci", keys=clock_keys(1300), clock_cut=True,
                       dcx=0, steam=False)
        elif t < s + 0.55 * d:
            # Close-up laci: tulang kecil kembali (preset 130 px + glow).
            out.update(base="laci",
                       keys=[(s + 2.5, s + 0.55 * d, 1.30, 1.30, 960, 960, 600, 600)],
                       dcx=0, steam=False)
        else:
            # Wide (FIX pra-farm): laci + tulang + glow SAJA — tanpa Rian
            # (BG top-down tak bisa menampung figur berdiri).
            out.update(base="laci",
                       keys=[(s + 0.55 * d, e, 1.00, 1.00, 960, 960, 540, 540)],
                       dcx=0, steam=False)
    elif lab == "C70":
        # v2: L10 pintu dapur warung — pocong distant DI ambang pintu
        # (pusat pintu x~1220), bukan di dinding kanan.
        out.update(base="pintu_warung",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False)
    elif lab == "C71":
        out.update(base="letter",
                   keys=[(s, e, 1.02, 1.02, 960, 960, 550, 550)],
                   dcx=0, steam=False)
    elif lab == "C72":
        out.update(base="letter",
                   keys=[(s, e, 1.02, 1.02, 960, 960, 550, 550)],
                   dcx=0, steam=False)
    elif lab == "C73":
        out.update(base="letter",
                   keys=[(s, e, 1.00, 1.00, 960, 960, 540, 540)],
                   dcx=0, steam=False)
    if out["dcx"] == 0:
        out["dcy"], out["dsc"] = 0, 0
    return out


def _pocong_penuh(frame, dyn, t, s, cx, height, alpha):
    """Pocong penuh badan (C54-C55): sway +/-8 px + tilt +/-1,5 deg."""
    sway = 8.0 * math.sin(2 * math.pi * (t - s) / 6.0)
    tilt = 1.5 * math.sin(2 * math.pi * (t - s) / 7.0)
    lib.paste_sprite(frame, dyn["pocong_lorong"], int(cx + sway), 900,
                     scale=height / dyn["pocong_lorong"].height,
                     angle=tilt, alpha=alpha)


def _pocong_latar(frame, dyn, t, alpha, cx=1500):
    """Pocong diam di latar (C56/C57/C59): kecil, redup, sway pelan."""
    lib.paste_sprite(frame, dyn["pocong_lorong"], cx, 900,
                     scale=500 / dyn["pocong_lorong"].height,
                     angle=1.0 * math.sin(2 * math.pi * t / 5.0), alpha=alpha)


def _draw_key(frame, x, y):
    """Kunci pintu tergantung di paku (O17, code overlay seperti jam)."""
    d = ImageDraw.Draw(frame, "RGBA")
    d.ellipse([x - 14, y - 14, x + 14, y + 14], outline=(200, 170, 90, 255), width=5)
    d.line([(x, y + 12), (x + 6, y + 58)], fill=(200, 170, 90, 255), width=6)
    d.line([(x + 6, y + 44), (x + 20, y + 44)], fill=(200, 170, 90, 255), width=5)
    d.line([(x + 6, y + 54), (x + 18, y + 54)], fill=(200, 170, 90, 255), width=5)


# ------------------------------------------------------------------ sprites per chunk
def sprites_draw(frame, t, lab, s, e, speaker, dyn):
    """Sprite per chunk (trace step 5). Arah hadap LOCKED: Rian kiri
    hadap kanan; Wito/Hendra kanan hadap kiri; 180 derajat dijaga.
    Pose mengikuti narasi per chunk (kualitas, bukan jumlah)."""
    d = e - s
    u = clamp01((t - s) / d)

    def sh(cx, feet_y=1000):
        dd = ImageDraw.Draw(frame, "RGBA")
        dd.ellipse([cx - 70, feet_y - 4, cx + 70, feet_y + 12], fill=(0, 0, 0, 90))

    if lab in ("C0", "C1", "C2", "C3", "C4", "C14", "C35"):
        return  # tanpa tokoh (C3/C4 figuran digambar di frame_at)
    if lab == "C5":
        if t >= s + 0.45 * d:
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_serius"], 1300, 1000, 700, t, False)
            sh(620); sh(1300)
    elif lab == "C6":
        if t >= s + 2.5:
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t,
                          speaker == "rian")
            paste_speaker(frame, dyn["wito_serius"], 1300, 1000, 700, t, False)
            sh(620); sh(1300)
    elif lab == "C7":
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_serius"], 1300, 1000, 700, t, False)
            sh(620); sh(1300)
        else:
            paste_speaker(frame, dyn["hendra_dingin"], 1200, 1000, 730, t, False)
            sh(1200)
    elif lab == "C8":
        if t >= s + 2.5:
            paste_speaker(frame, dyn["rian_mendengarkan"], 700, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_menunjuk"], 1300, 1000, 700, t,
                          speaker == "wito")
            sh(700); sh(1300)
    elif lab == "C9":
        if t < C9_SPLIT_T:
            paste_speaker(frame, dyn["rian_bertanya"], 700, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_menunjuk"], 1300, 1000, 700, t, False)
            sh(700); sh(1300)
        else:
            paste_speaker(frame, dyn["rian_bertanya"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C10":
        if t >= s + 2.5:
            # P1: sprite tanpa panci; tutup dibawa sprite (lid_layer mati).
            # Angkat sedikit + kembali saat tulang berderak (jendela
            # BONE_C10_T0-BONE_C10_T1, event bone_c10 v5 = 149,82).
            lift = 0.0
            if BONE_C10_T0 <= t < BONE_C10_T1:
                lift = 14.0 * math.sin(math.pi * clamp01(
                    (t - BONE_C10_T0) / (BONE_C10_T1 - BONE_C10_T0)))
            paste_speaker(frame, dyn["rian_angkat_tutup"], 700, int(1000 - lift),
                          700, t, False,
                          fear=(BONE_C10_T0 <= t < BONE_C10_T1))
            sh(700)
    elif lab == "C11":
        paste_speaker(frame, dyn["rian_menoleh"], 700, 1000, 700, t,
                      speaker == "rian", fear=True)
        sh(700)
        # Pocong distant-v3: 2 kilasan (fade in/out 0,4 dtk), tinggi 620 px
        # = 57% frame (trace: 55-65% tinggi frame).
        edges = [(s + 1.0, s + 3.8), (s + 5.0, s + 7.0)]
        al = 0.0
        for (a0, a1) in edges:
            if a0 <= t < a1:
                al = min(clamp01((t - a0) / 0.4), clamp01((a1 - t) / 0.4))
        if al > 0.01:
            sway = 1.2 * math.sin(2 * math.pi * (t - s) / 3.0) if t > s + 2.7 else 0.0
            lib.paste_sprite(frame, dyn["pocong_distant"], 1560, 940,
                             scale=620 / dyn["pocong_distant"].height,
                             angle=sway, alpha=0.70 * al)
    elif lab == "C12":
        paste_speaker(frame, dyn["rian_heran"], 620, 1000, 700, t, False)
        sh(620)
    elif lab == "C13":
        paste_speaker(frame, dyn["rian_standing"], 500, 1000, 700, t, False)
        sh(500)
    elif lab == "C15":
        if t >= s + 0.45 * d:
            paste_speaker(frame, dyn["rian_masuk_gelisah"], 700, 1000, 600, t, False)
            sh(700)
    elif lab == "C16":
        if t >= s + 2.5:
            paste_speaker(frame, dyn["rian_mendengarkan"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_aturan"], 1300, 1000, 700, t,
                          speaker == "wito")
            sh(620); sh(1300)
    elif lab == "C17":
        if t < s + 0.55 * d:
            paste_speaker(frame, dyn["rian_menelan"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_menunduk"], 1300, 1000, 700, t, False)
            sh(620); sh(1300)
        else:
            paste_speaker(frame, dyn["wito_menunduk"], 1300, 1000, 700, t, False)
            sh(1300)
    elif lab == "C18":
        # v4 P2: Wito -ck di SAMPING kanan dandang (cx 1305, feet 862);
        # tangan (x 1159-1291, y 545-660) menekan tepi kanan kain lebar
        # (kain y~600: x 720-1200); badan utuh di depan dandang, kaki
        # dipotong tepi bawah frame. TANPA foreground-body pass.
        paste_speaker(frame, dyn["wito_kain_ck"], 1305, 862, 700, t, False)
        paste_speaker(frame, dyn["rian_mendengarkan"], 620, 1000, 700, t, False)
        sh(620)
    elif lab == "C19":
        if t >= s + 0.6 * d:
            paste_speaker(frame, dyn["rian_melayani"], 700, 1000, 700, t, False)
            sh(700)
    elif lab == "C20":
        if s + 2.5 <= t < s + 0.5 * d:
            paste_speaker(frame, dyn["rian_mengepel"], 620, 1000, 700, t,
                          speaker == "rian")
            sh(620)
        elif t >= s + 0.5 * d:
            ux = clamp01((t - (s + 0.5 * d)) / 3.0)
            rx = int(lerp(620, 470, ux))
            paste_speaker(frame, dyn["rian_berhenti"], rx, 1000, 650, t, False)
            sh(rx)
    elif lab == "C21":
        # P3: Rian HANYA di close-up (620->585); shot lorong tanpa sprite
        # (tidak ada lompat posisi 470 -> 620 di shot lorong yang sama).
        if t < s + 0.45 * d:
            # v3: lanjut dari 470 (akhir C20), bukan 620.
            ux = clamp01((t - s) / 3.0)
            rx = int(lerp(470, 585, ux))
            paste_speaker(frame, dyn["rian_menoleh_lampu"], rx, 1000, 700, t, False)
            sh(rx)
    elif lab == "C22":
        if t < s + 0.55 * d:
            # v4 P3: sama seperti C18 (cx 1305).
            paste_speaker(frame, dyn["wito_kain_ck"], 1305, 862, 700, t, False)
            paste_speaker(frame, dyn["rian_mendengarkan"], 620, 1000, 700, t, False)
            sh(620)
        else:
            paste_speaker(frame, dyn["wito_mengunci"], 1300, 1000, 700, t, False)
            sh(1300)
    elif lab == "C23":
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["wito_aturan"], 1300, 1000, 700, t,
                          speaker == "wito")
            sh(1300)
        else:
            paste_speaker(frame, dyn["rian_mendengarkan"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["wito_aturan"], 1300, 1000, 700, t,
                          speaker == "wito")
            sh(620); sh(1300)
    elif lab == "C24":
        if s + 2.5 <= t < s + 0.45 * d:
            paste_speaker(frame, dyn["rian_standing"], 500, 1000, 700, t, False)
            sh(500)
        elif t >= s + 0.45 * d:
            paste_speaker(frame, dyn["rian_membeku"], 420, 1000, 600, t, False)
            sh(420)
            al = 0.85 * clamp01((t - (s + 0.45 * d)) / 3.0)
            if al > 0.01:
                lib.paste_sprite(frame, dyn["pocong_lorong"], 1350, 900,
                                 scale=700 / dyn["pocong_lorong"].height,
                                 angle=1.2 * math.sin(2 * math.pi * t / 3.0),
                                 alpha=al)
    elif lab == "C25":
        paste_speaker(frame, dyn["rian_membeku"], 420, 1000, 650, t, False)
        sh(420)
        lib.paste_sprite(frame, dyn["pocong_lorong"], 1350, 900,
                         scale=700 / dyn["pocong_lorong"].height,
                         angle=1.5 * math.sin(2 * math.pi * t / 3.0),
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
            paste_speaker(frame, dyn["rian_menatap_tulang"], 620, 1000, 700, t, False)
            sh(620)
        else:
            # P2: simpan-di-saku reuse rian-gugup-pegang-saku (cek visual).
            paste_speaker(frame, dyn["rian_gugup_saku"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C28":
        if t >= s + 0.35 * d:
            paste_speaker(frame, dyn["hendra_dingin_kiri"], 1200, 1000, 730, t, False)
            ux = clamp01((t - (s + 0.35 * d)) / 3.0)
            rx = int(lerp(900, 700, ux))
            paste_speaker(frame, dyn["rian_gugup_saku"], rx, 1000, 700, t, False)
            sh(rx); sh(1200)
    elif lab == "C29":
        paste_speaker(frame, dyn["hendra_dingin_kiri"], 1200, 1000, 730, t,
                      speaker == "hendra")
        paste_speaker(frame, dyn["rian_menunduk"], 700, 1000, 700, t, False)
        sh(700); sh(1200)
    elif lab == "C30":
        if t < s + 0.5 * d:
            u2 = clamp01((t - s) / (0.5 * d))
            hx = int(lerp(1100, 1520, u2))
            al = 1.0 - clamp01((u2 - 0.72) / 0.28)
            lib.paste_sprite(frame, dyn["hendra_punggung"], hx, 1000,
                             scale=730 / dyn["hendra_punggung"].height,
                             alpha=al)
            sh(hx)
        elif t >= s + 0.5 * d + 2.5:
            ux = clamp01((t - (s + 0.5 * d + 2.5)) / 3.0)
            rx = int(lerp(860, 620, ux))
            paste_speaker(frame, dyn["rian_berjalan"], rx, 1000, 700, t, False)
            sh(rx)
    elif lab == "C31":
        paste_speaker(frame, dyn["rian_tulang_telapak"], 620, 1000, 700, t, False)
        sh(620)
        if t >= s + 0.5 * d:
            # Gate 2 v2: tulang kecil DIPERBESAR di telapak — sprite
            # tulang-kecil.png (100 px canvas, ~164 px PCA di frame akhir
            # z=2.00, ukur ambang 150) di atas tulang kecil yang
            # tergambar di sprite Rian (28 px canvas); pusat telapak
            # (675.5, 532.6), sudut sprite sejajar tulang tergambar
            # (161.9 vs 163.2 deg) tanpa rotasi.
            bone = dyn["tulang_kecil"]
            bw2 = 100
            bh2 = int(bw2 * bone.height / bone.width)
            frame.alpha_composite(bone.resize((bw2, bh2), Image.LANCZOS),
                                  (int(675.5 - bw2 / 2), int(532.6 - bh2 / 2)))
    elif lab == "C32":
        # P4 (2026-12-10, cek visual): rian-menatap-pintu-diam TIDAK bisa
        # dibedakan dari rian-standing (MAD 5,19, postur/arah sama) — ganti
        # ke reuse rian-standing (bukan buat pose baru).
        paste_speaker(frame, dyn["rian_standing"], 620 if t < s + 0.5 * d else 700,
                      1000, 700, t, False)
        sh(620 if t < s + 0.5 * d else 700)
    elif lab == "C33":
        if s + d / 3 <= t < s + 2 * d / 3:
            paste_speaker(frame, dyn["rian_membeku"], 620, 1000, 700, t, False,
                          fear=True)
            sh(620)
    elif lab == "C34":
        if t < s + 0.55 * d:
            paste_speaker(frame, dyn["rian_menjawab"], 620, 1000, 700, t,
                          speaker == "rian")
            sh(620)
    elif lab == "C36":
        paste_speaker(frame, dyn["rian_berjalan"], int(450 + 400 * u),
                      1000, 700, t, False)
        sh(int(450 + 400 * u))
    elif lab == "C37":
        if t >= C37_SPLIT_T:
            # v4 P4: Rian -ck di KIRI dandang (cx 750, feet 872); tangan
            # (x 771-848, ujung jari 828-848) di sepertiga kiri bukaan
            # (775-1145); badan penuh DI DEPAN dandang, kaki dipotong
            # tepi bawah frame. TANPA foreground-body pass.
            paste_speaker(frame, dyn["rian_hitung_ck"], 750, 872, 720, t, False)
    elif lab == "C38":
        if t >= s + 10.51:
            paste_speaker(frame, dyn["rian_tulang_besar"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C39":
        paste_speaker(frame, dyn["rian_tulang_lampu"], 620, 1000, 700, t, False)
        sh(620)
    elif lab == "C40":
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["rian_pucat"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C41":
        paste_speaker(frame, dyn["rian_tulang_besar"], 620, 1000, 700, t, False)
        sh(620)
    elif lab == "C42":
        if t >= s + 2.5:
            hx = int(lerp(1520, 1300, clamp01((t - (s + 2.5)) / 3.0)))
            paste_speaker(frame, dyn["rian_tulang_besar"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["hendra_berjalan_kiri"], hx, 1000, 730, t, False)
            sh(620); sh(hx)
    elif lab == "C43":
        paste_speaker(frame, dyn["rian_tulang_besar"], 620, 1000, 700, t, False)
        paste_speaker(frame, dyn["hendra_dingin_kiri"], 1300, 1000, 730, t,
                      speaker == "hendra")
        sh(620); sh(1300)
    elif lab == "C44":
        paste_speaker(frame, dyn["rian_tulang_besar"], 620, 1000, 700, t,
                      speaker == "rian", fear=True)
        sh(620)
    elif lab == "C45":
        paste_speaker(frame, dyn["rian_gugup_saku"], 620, 1000, 700, t, False)
        paste_speaker(frame, dyn["hendra_dingin_kiri"], 1300, 1000, 730, t, False)
        sh(620); sh(1300)
    elif lab == "C46":
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["rian_tulang_besar"], 620, 1000, 700, t, False)
            paste_speaker(frame, dyn["hendra_dingin_kiri"], 1300, 1000, 730, t,
                          speaker == "hendra")
            sh(620); sh(1300)
        else:
            u2 = clamp01((t - (s + 0.5 * d)) / (0.5 * d))
            hx = int(lerp(1300, 1520, u2))
            al = 1.0 - clamp01((u2 - 0.72) / 0.28)
            lib.paste_sprite(frame, dyn["hendra_punggung"], hx, 1000,
                             scale=730 / dyn["hendra_punggung"].height, alpha=al)
            paste_speaker(frame, dyn["rian_tulang_besar"], 620, 1000, 700, t, False)
            sh(620); sh(hx)
    elif lab == "C47":
        if t >= s + 2.5:
            rx = int(lerp(1100, 700, u))
            paste_speaker(frame, dyn["rian_berjalan"], rx, 1000, 700, t, False)
            sh(rx)
    elif lab == "C48":
        # v2: sprite menulis-surat SUDAH membawa meja+kursi (display 417,
        # kepala ~98 px — pose duduk, spec inventaris §12); tulang kecil
        # 130 px di atas kertas, pusat (760,770) di frame pra-crop.
        paste_speaker(frame, dyn["rian_menulis_surat"], 750, 1000, 417, t, False)
        sh(750)
        # FIX pra-farm: tulang 130 px DI ATAS LENGAN Rian (pusat 760,770
        # jatuh di lengan). Kertas di frame x 761-851 (ukur sprite);
        # tulang 80 px, pusat (806,788) = di atas kertas, di bawah tangan.
        bone = dyn["tulang_kecil"]
        bw2 = 80
        bh2 = int(bw2 * bone.height / bone.width)
        frame.alpha_composite(bone.resize((bw2, bh2), Image.LANCZOS),
                              (806 - bw2 // 2, 788 - bh2 // 2))
    elif lab == "C49":
        # v2: kursi Wito TER-BAKE di BG L12 (tanpa sticker); Rian
        # masuk-gelisah di kiri (620), muncul setelah jam-cut 2,5 dtk.
        if t >= s + 2.5:
            paste_speaker(frame, dyn["rian_masuk_gelisah"], 620, 1000, 600, t, False)
            sh(620)
    elif lab == "C50":
        paste_speaker(frame, dyn["hendra_menjelaskan_kiri"], 1200, 1000, 730, t,
                      speaker == "hendra")
        sh(1200)
    elif lab == "C51":
        # v2: Rian menatap-celemek (700) di kiri; celemek v2 (520, kaki
        # 820 — tergantung di paku, bukan berdiri di lantai) layer depan.
        paste_speaker(frame, dyn["rian_menatap_celemek"], 620, 1000, 700, t, False)
        lib.paste_sprite(frame, dyn["celemek"], 1300, 820,
                         scale=520 / dyn["celemek"].height)
        sh(620)
    elif lab == "C52":
        paste_speaker(frame, dyn["rian_standing"], 700, 1000, 700, t, False)
        lib.paste_sprite(frame, dyn["celemek"], 350, 950,
                         scale=500 / dyn["celemek"].height)
        _draw_key(frame, 520, 480)
        sh(700)
    elif lab == "C53":
        if t >= s + 2.5:
            paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
            sh(620)
    elif lab == "C54":
        # Pocong di KIRI (500), Hendra di KANAN (1300) menghadap kiri
        # ke arah pocong — aturan hadap (sebelumnya Hendra kiri membelakangi pocong).
        _pocong_penuh(frame, dyn, t, s, 500, 650, 0.85)
        paste_speaker(frame, dyn["hendra_pucat_kiri"], 1300, 1000, 730, t, False)
        sh(1300)
    elif lab == "C55":
        _pocong_penuh(frame, dyn, t, s, 500, 650, 0.85)
        paste_speaker(frame, dyn["hendra_pucat_kiri"], 1300, 1000, 730, t, False,
                      fear=True)
        sh(1300)
    elif lab == "C56":
        _pocong_latar(frame, dyn, t, 0.5, cx=350)
        paste_speaker(frame, dyn["hendra_mengaku_kiri"], 960, 1000, 850, t,
                      speaker == "hendra")
        sh(960)
    elif lab == "C57":
        _pocong_latar(frame, dyn, t, 0.55, cx=350)
        paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
        paste_speaker(frame, dyn["hendra_mengaku_kiri"], 1300, 1000, 730, t,
                      speaker == "hendra")
        sh(620); sh(1300)
    elif lab == "C58":
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["hendra_menunduk_kiri"], 960, 1000, 850, t,
                          speaker == "hendra")
            sh(960)
    elif lab == "C59":
        _pocong_latar(frame, dyn, t, 0.7, cx=1500)
        paste_speaker(frame, dyn["hendra_menunduk_kiri"], 1000, 1000, 730, t, False)
        paste_speaker(frame, dyn["rian_standing"], 500, 1000, 700, t, False)
        sh(1000); sh(500)
    elif lab == "C61":
        # v2: menulis-surat TANPA tulang (tulang kecil hilang dari meja).
        paste_speaker(frame, dyn["rian_menulis_surat"], 750, 1000, 417, t, False)
        sh(750)
    # C69 wide: TANPA sprite Rian (FIX pra-farm — BG laci top-down:
    # figur berdiri 404 px tampak mini berdiri DI ATAS laci). Shot wide =
    # laci + tulang + glow (reveal objek). Sprite membuka-laci-v2 tidak
    # dipakai di video final (dicatat di laporan verifikasi).
    elif lab in ("C60", "C62", "C64", "C67", "C71", "C72", "C73"):
        return
    elif lab == "C63":
        paste_speaker(frame, dyn["rian_standing"], 620, 1000, 700, t, False)
        paste_speaker(frame, dyn["hendra_memohon_kiri"], 1300, 1000, 730, t,
                      speaker == "hendra", fear=True)
        sh(620); sh(1300)
    elif lab == "C65":
        paste_speaker(frame, dyn["rian_pucat"], 620, 1000, 700, t,
                      speaker == "rian", fear=True)
        sh(620)
    elif lab == "C66":
        paste_speaker(frame, dyn["hendra_mengangguk_kiri"], 1305, 862, 730, t, False)
        if t < s + 0.5 * d:
            paste_speaker(frame, dyn["rian_berjalan"], 620, 1000, 700, t, False)
            sh(620)
        else:
            u2 = clamp01((t - (s + 0.5 * d)) / (0.5 * d))
            rx = int(lerp(620, 250, u2))
            al = 1.0 - clamp01((u2 - 0.75) / 0.25)
            lib.paste_sprite(frame, dyn["rian_berjalan"], rx, 1000,
                             scale=700 / dyn["rian_berjalan"].height, alpha=al)
            sh(rx)
    elif lab == "C68":
        paste_speaker(frame, dyn["rian_standing"], 700, 1000, 500, t,
                      speaker == "rian")
        sh(700)
    elif lab == "C70":
        # Kilasan twist 3 dtk (s+7 s.d. s+10), fade 0,4 dtk.
        al = 0.0
        if s + 7.0 <= t < s + 10.0:
            al = 0.70 * min(clamp01((t - (s + 7.0)) / 0.4),
                            clamp01((s + 10.0 - t) / 0.4))
        if al > 0.01:
            # v2: pocong DI ambang pintu L10 (pusat pintu x~1220, kaki 950).
            lib.paste_sprite(frame, dyn["pocong_distant"], 1220, 950,
                             scale=620 / dyn["pocong_distant"].height,
                             angle=1.2 * math.sin(2 * math.pi * (t - s) / 3.0),
                             alpha=al)
        paste_speaker(frame, dyn["rian_menoleh"], 700, 1000, 700, t, False,
                      fear=(al > 0.01))
        sh(700)



# ------------------------------------------------------------------ frame_at
def frame_at(t, bases, fogs, dyn):
    lab, speaker, u_chunk = chunk_at(t)
    if lab == "C0":
        cs, ce = 0.0, 5.0
    else:
        cs, ce = chunk_bounds(lab)
    # v2 FIX 2 (defense in depth): jepit t ke [cs, ce] sebelum scene/sprite.
    ts = min(max(t, cs), ce)
    sc = scene(ts, lab, cs, ce)
    base_key = sc["base"]
    keys = sc["keys"]
    dandang_cx, dandang_cy, d_scale = sc["dcx"], sc["dcy"], sc["dsc"]
    lid_lift, lid_shift = sc["lift"], sc["shift"]
    lid_vibr, lid_tilt = sc["vibr"], sc["tilt"]
    show_bones, steam = sc["bones"], sc["steam"]
    flags = sc["flags"]
    tremble = sc["tremble"]

    if "black" in flags:
        # C14: layar gelap, tapi subtitle baris pocong tetap tampil.
        rgb = Image.new("RGB", (W, H), (0, 0, 0))
        draw_subtitle(rgb, t)
        return rgb

    frame = bases[base_key].convert("RGBA")
    z, ccx, ccy = keyframes(t, keys)
    if tremble:
        ccx += 3.0 * math.sin(2 * math.pi * t * 6.0)
        ccy += 2.5 * math.sin(2 * math.pi * t * 7.3 + 1.0)

    # --- lampu dominan per scene (denyut 2,5 dtk) ---
    # Wash SUDAH di-bake ke base (pulse mean 0,6) — glow dinamis di sini
    # hanya komponen di atas mean (0,5x peak v2) supaya tidak over-bright.
    pulse = lamp_pulse(t)
    dyn_f = max(0.0, pulse - 0.6) / 0.4  # 0..1 di atas mean
    if base_key in ("kitchen", "kitchen_tanpa"):
        # v4: panci kecil code (O2, 1460,780) di atas L1v — di L1v tidak
        # ada panci baked (seperti baked di base-kitchen v3); digambar
        # di awal supaya glow/karakter di atasnya. TIDAK di kitchen_tanpa
        # (C37: tanpa panci kecil — audit (h)).
        if base_key == "kitchen":
            draw_panci_kecil(ImageDraw.Draw(frame, "RGBA"), 1460, 780)
        a = dyn["glow_kitchen_wash"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * dyn_f)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        a = dyn["glow_lamp"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * dyn_f)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        # v3: L1v sudah punya lentera baked — teplok dinamis HANYA di kitchen.
        if base_key == "kitchen":
            lib.draw_teplok_lamp(frame, 700, 300, t, scale=1.0)
        # Api kompor HANYA di shot lebar/medium (z<1.15): di close-up
        # dandang, nyala di tepi bawah frame menembus subtitle (bug still).
        if z < 1.15:
            fl = 0.7 + 0.3 * math.sin(2 * math.pi * t / 0.7)
            d = ImageDraw.Draw(frame, "RGBA")
            d.ellipse([760, 985, 1160, 1010], fill=(255, 120, 30, 28))
            for k, fx in enumerate((700, 1220)):
                fh = int((24 + 10 * math.sin(2 * math.pi * t / 0.7 + k * 2.1)) * fl)
                d.polygon([(fx - 20, 1002), (fx, 1002 - fh), (fx + 20, 1002)],
                          fill=(255, 140, 40, 220))
        f = 0.9 + 0.1 * math.sin(2 * math.pi * t / 4.0)
        a = dyn["glow_moon_win"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * f).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_dust(frame, t, 700, 300, n=10, spread=220)
        lib.draw_dust(frame, t, 960, 850, n=8, spread=200)
        # Jam dinding (jarum dinamis per chunk) — P5: C9 TIDAK digambar.
        if not sc["no_clock"]:
            hr, mn = CLOCK_BY_CHUNK[lab]
            draw_wall_clock(frame, hr, mn)
    elif base_key == "dining":
        for (lx, ly) in ((480, 200), (960, 180), (1440, 200)):
            gl = lib.radial_glow((W, H), (lx, ly), 270, WARM, peak=0.85)
            ga = np.array(gl)
            ga[..., 3] = (ga[..., 3].astype(np.float32) * (0.5 * dyn_f)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(ga, "RGBA"))
            # v4: lampu teplok code DIHAPUS di dining — ref-ruang-makan
            # sudah punya 3 lampu dinding baked di posisi beda (terukur:
            # (504,248), (957,118), (1401,280) vs code (480,200),
            # (960,180), (1440,200)); fixture code akan double di atas
            # globe baked / papan menu. Glow lembut di atas tetap.
        for key in ("glow_dining_wash", "glow_table_lamp", "glow_queue_floor"):
            a = dyn[key].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * dyn_f)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
        if t >= C15_START or lab in ("C3", "C4", "C7"):
            hr, mn = CLOCK_BY_CHUNK[lab]
            draw_wall_clock(frame, hr, mn, cx=1500, cy=200)
        # Figuran (v2 FIX 3/5/6): 6 duduk + 3 antrean skala 0,45 (SAMA —
        # perbaikan bug v2 skala 0,27), goyang lateral per-varian.
        _fig_seated = ((500, 700, 1.0, "fig_a", 2.0, 0.0),
                       (700, 700, 1.0, "fig_b", 2.6, 1.1),
                       (1240, 700, 1.0, "fig_c", 3.1, 2.2),
                       (1440, 700, 1.0, "fig_d", 2.3, 0.7),
                       (880, 830, 1.1, "fig_e", 2.9, 1.9),
                       (1080, 830, 1.1, "fig_f", 3.4, 2.8))
        _fig_queue = ((60, "fig_g", 2.2, 0.4), (150, "fig_h", 2.8, 1.6),
                      (240, "fig_i", 3.3, 2.5))
        _ramai = lab in ("C3", "C19")
        _sepi = lab in ("C28", "C29", "C30", "C49")
        _seated = _fig_seated if _ramai else (_fig_seated[3:4] if _sepi else ())
        for (sx, sy, sc_, key, per, ph) in _seated:
            spr = dyn[key]
            sway = 4.0 * math.sin(2 * math.pi * t / per + ph)
            bob = 1.5 * math.sin(2 * math.pi * t / (per * 1.3) + ph)
            _sc = 0.45 * sc_
            w2 = int(spr.width * _sc)
            h2 = int(spr.height * _sc)
            top = int(sy - 84 + bob - 118 * _sc)
            frame.alpha_composite(
                spr.resize((w2, h2), Image.LANCZOS),
                (int(sx - w2 / 2 + sway), top))
        if _ramai:
            for (qx, key, per, ph) in _fig_queue:
                spr = dyn[key]
                sway = 1.2 * math.sin(2 * math.pi * t / per + ph)
                bob = 1.0 * math.sin(2 * math.pi * t / (per * 1.2) + ph)
                lib.paste_sprite(frame, spr, qx, int(1000 + bob),
                                 scale=0.45, angle=sway)
    elif base_key == "letter":
        a = dyn["glow_letter_lamp"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * dyn_f)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_teplok_lamp(frame, 1500, 220, t, scale=1.0)
        lib.draw_dust(frame, t, 960, 540, n=10, spread=280)
    elif base_key in ("lorong", "lorong_trace"):
        a = dyn["glow_lorong_wash"].copy()
        lg0 = 0.8 + 0.2 * math.sin(2 * math.pi * t / 3.0)
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * lg0)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        a = dyn["glow_lorong_lamp"].copy()
        lg = 0.8 + 0.2 * math.sin(2 * math.pi * t / 3.0)
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * lg)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_dust(frame, t, 960, 500, n=8, spread=220)
    elif base_key.startswith("door"):
        a = dyn["glow_door_slit"].copy()
        sl = 0.75 + 0.25 * math.sin(2 * math.pi * t / 3.0)
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * sl)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        lib.draw_dust(frame, t, 1550, 600, n=8, spread=200)
    elif base_key == "dining_gelap":
        # L3v gelap-sengaja (C62): jangan naikkan base; glow dandang +
        # cahaya bulan yang membuat subjek terbaca (inventaris §2).
        a = dyn["glow_moon_win"].copy()
        f = 0.9 + 0.1 * math.sin(2 * math.pi * t / 4.0)
        a[..., 3] = (a[..., 3].astype(np.float32) * f).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        a = dyn["glow_lentera"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * 0.6).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        hr, mn = CLOCK_BY_CHUNK[lab]
        draw_wall_clock(frame, hr, mn, cx=1500, cy=200)
        lib.draw_dust(frame, t, 960, 540, n=8, spread=220)
    elif base_key in ("jalan", "rumah", "warung", "laci", "pintu_warung", "dapur_kursi"):
        a = dyn["glow_moon_win"].copy()
        f = 0.9 + 0.1 * math.sin(2 * math.pi * t / 4.0)
        a[..., 3] = (a[..., 3].astype(np.float32) * f).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        if base_key in ("warung", "laci"):
            # Cahaya lentera warung baru (L9/L9v, 1 lentera).
            a = dyn["glow_lentera"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.7 + 0.3 * math.sin(2 * math.pi * t / 2.5))).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
        if sc.get("clock_cut"):
            hr, mn = CLOCK_BY_CHUNK[lab]
            draw_wall_clock(frame, hr, mn)
        lib.draw_dust(frame, t, 960, 540, n=8, spread=220)

    # --- dandang: tulang (tutup terangkat/bergeser) + tutup layer ---
    # v4: badan dandang = sprite kanonik di atas L1v (bukan baked di base);
    # tutup + tulang + uap dinamis. P1: C10 no_lid — tutup dibawa sprite,
    # lid_layer TIDAK digambar.
    if dandang_cx and base_key == "kitchen":
        # v4: BG dapur = L1v (tanpa dandang baked) — badan dandang =
        # sprite kanonik di atas L1v (seperti C37 di v3); seam (960,630).
        frame.alpha_composite(_body_layer())
        d = ImageDraw.Draw(frame, "RGBA")
        if show_bones:
            draw_bones(d, dandang_cx, dandang_cy - 28, d_scale)
        if not sc["no_lid"]:
            frame.alpha_composite(lid_layer(dandang_cx, dandang_cy, d_scale,
                                            lift=lid_lift, shift_x=lid_shift,
                                            tilt=lid_tilt, vibr=lid_vibr))
        # v4: kain lap LEBAR O5b di tutup dandang BESAR (shot dapur C18-C36).
        if lab in KAIN_CHUNKS:
            frame.alpha_composite(_kain_layer())
        if steam:
            draw_steam_v2(frame, dandang_cx, dandang_cy - 40, t,
                          height=110, scale=d_scale)
    elif dandang_cx and base_key == "kitchen_tanpa":
        # v2 LOCK (perbaikan diskontinuitas v1 C37->C38): tutup TETAP di
        # atas rim, geser -45 px, sudut SAMA di C37-C41 — TIDAK PERNAH
        # bersandar di samping (leaning lid v5 DIHAPUS). Tulang di bukaan
        # tampil lewat draw_bones di celah geseran (paruh 1) + C38 big_bone.
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([960 - 185, 630 - 32, 960 + 185, 630 + 2],
                  fill=(12, 10, 8, 255))
        frame.alpha_composite(_body_layer())
        if show_bones:
            draw_bones(d, dandang_cx, dandang_cy - 28, d_scale)
        if not sc["no_lid"]:
            frame.alpha_composite(lid_layer(dandang_cx, dandang_cy, d_scale,
                                            lift=lid_lift, shift_x=lid_shift,
                                            tilt=lid_tilt, vibr=lid_vibr))
        if steam:
            draw_steam_v2(frame, dandang_cx, dandang_cy - 40, t,
                          height=110, scale=d_scale)
    elif dandang_cx and base_key == "dining_gelap":
        # C62: dandang kanonik di resto gelap + glow kuat (gelap-sengaja).
        frame.alpha_composite(_body_layer())
        d = ImageDraw.Draw(frame, "RGBA")
        if show_bones:
            draw_bones(d, dandang_cx, dandang_cy - 28, d_scale)
        if not sc["no_lid"]:
            frame.alpha_composite(lid_layer(dandang_cx, dandang_cy, d_scale,
                                            lift=lid_lift, shift_x=lid_shift,
                                            tilt=lid_tilt, vibr=lid_vibr))
        if steam:
            draw_steam_v2(frame, dandang_cx, dandang_cy - 40, t,
                          height=110, scale=d_scale)
        a = dyn["hl_dandang"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * 0.9).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))

    # --- highlight glow (dandang / surat / pintu / jam / papan menu) ---
    # Glow HANYA cahaya — kamera nudge DIHAPUS total (lock v3).
    e_dandang = dandang_glow_env(t) if base_key in ("kitchen", "kitchen_tanpa", "dining_gelap") else 0.0
    if e_dandang > 0.02 and dandang_cx:
        a = dyn["hl_dandang"].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e_dandang)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
        if dandang_cx == 960:
            a = dyn["hl_tulang"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.35 * e_dandang)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab in ("C1", "C5", "C15", "C48", "C61", "C67", "C71") and base_key in ("letter", "letter_gelap"):
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_surat"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    e_jam = hl_jam_env(t) if base_key in ("kitchen", "dining", "dining_gelap", "jalan", "laci", "pintu_warung", "dapur_kursi") else 0.0
    if e_jam > 0.02 and not sc["no_clock"]:
        a = (dyn["hl_jam_dining"] if base_key in ("dining", "dining_gelap") else dyn["hl_jam"]).copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.55 * e_jam)).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab in ("C11", "C17", "C19", "C22", "C32", "C33", "C52") and base_key.startswith("door"):
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_pintu"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab in ("C54", "C55", "C70"):
        e = hl_pulse(t, cs + 7.0, cs + 10.0) if lab == "C70" else hl_pulse(t, cs, ce)
        _key = "hl_pocong_kiri" if lab in ("C54", "C55") else "hl_pocong_pintu"
        a = dyn[_key].copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * (0.6 * max(e, 0.3))).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab in ("C26", "C27", "C31", "C37", "C38", "C39", "C40", "C41",
               "C42", "C44", "C45", "C48", "C61", "C64", "C65", "C69"):
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_tulang"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.45 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if lab == "C69" and t >= cs + 2.5:
        # FIX pra-farm: tulang kecil di laci (sebelumnya HANYA glow, sprite
        # tulang tidak pernah digambar). Pusat (900,470) frame pra-crop;
        # close-up z=1.30 -> ~175 px di output; wide z=1.0 -> 135 px.
        # FIX2 pra-farm: posisi pertama (900,470) jatuh DI ATAS kain lap
        # putih — tulang putih di atas kain putih = tak terbaca. Pindah ke
        # kayu gelap di antara sendok dan kain (frame 760,585) + bayangan
        # lembut di bawah tulang supaya terbaca di permukaan apa pun.
        bone = dyn["tulang_kecil"]
        bw2 = 135
        bh2 = int(bw2 * bone.height / bone.width)
        # FIX3 pra-farm: elips keras alpha 110 tampak seperti stiker
        # hitam pekat — ganti bayangan LEMBUT (blur) supaya natural.
        _sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        _sd = ImageDraw.Draw(_sh)
        _sd.ellipse([760 - bw2 // 2 - 14, 585 - bh2 // 2 - 8,
                     760 + bw2 // 2 + 18, 585 + bh2 // 2 + 12],
                    fill=(0, 0, 0, 90))
        frame.alpha_composite(_sh.filter(ImageFilter.GaussianBlur(8)))
        frame.alpha_composite(bone.resize((bw2, bh2), Image.LANCZOS),
                              (760 - bw2 // 2, 585 - bh2 // 2))
    if lab == "C51":
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_celemek"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if "papan" in flags:
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_papan"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))
    if "panci" in flags:
        e = hl_pulse(t, cs, ce)
        if e > 0.02:
            a = dyn["hl_panci"].copy()
            a[..., 3] = (a[..., 3].astype(np.float32) * (0.5 * e)).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a, "RGBA"))

    # --- sprite ---
    sprites_draw(frame, ts, lab, cs, ce, speaker, dyn)

    # v4 P1: foreground-body pass DIHAPUS total (penyebab bacaan "masuk
    # ke dalam dandang"). Efek samping yang diketahui: glow hl_dandang
    # yang di v3 tertutup pass kini tampil lagi di depan dandang (di
    # belakang karakter — glow digambar sebelum sprites_draw); itu
    # perilaku semula yang dimaksud; verifikasi Gate 2 (audit j) cek
    # glow tidak mengaburkan kain.

    # --- overlay (tulang besar / pintu ajar / lampu lorong) ---
    if "big_bone" in flags and dandang_cx:
        spr = dyn["tulang_besar"]
        bw, bh = 340, int(340 * spr.height / spr.width)
        frame.alpha_composite(
            spr.resize((bw, bh), Image.LANCZOS),
            (int(dandang_cx - bw / 2), int(dandang_cy - 28 - bh / 2)))
    if "door_ajar" in flags:
        # Celah lebar SUDAH di base-door_ajar; uap keluar celah = efek.
        draw_steam_v2(frame, 1296, 600, t, height=80, scale=0.7)
    if "lamp_on" in flags:
        d = ImageDraw.Draw(frame, "RGBA")
        d.ellipse([935, 165, 985, 215], fill=(255, 220, 150))
        a = dyn["glow_lorong_lamp"].copy()
        frame.alpha_composite(Image.fromarray(a, "RGBA"))

    # --- fog3 (di atas segalanya, sebelum crop) ---
    apply_fog(frame, fogs, t)

    rgb = camera_crop(frame, z, ccx, ccy)

    # --- subtitle (33px, ON) — setelah crop, sebelum fade ---
    draw_subtitle(rgb, t)

    # --- black fade: cold open 4.2-5.0 -> gelap, fade-in 5.0-5.8;
    # C14->C15 fade-in 201,43-202,23; akhir FADE_START..TOTAL (5,0 dtk) ---
    if 4.2 <= t < 5.0:
        rgb = Image.blend(rgb, Image.new("RGB", (W, H), (0, 0, 0)),
                          clamp01((t - 4.2) / 0.8))
    elif 5.0 <= t < 5.8:
        rgb = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), rgb,
                          clamp01((t - 5.0) / 0.8))
    if C15_START <= t < C15_START + 0.8:
        rgb = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), rgb,
                          clamp01((t - C15_START) / 0.8))
    if t >= FADE_START:
        rgb = Image.blend(rgb, Image.new("RGB", (W, H), (0, 0, 0)),
                          clamp01((t - FADE_START) / 5.0))
    elif t >= 1209.85:
        # C72: black fade dimulai pelan di akhir chunk (v2: C72 mulai 1209,85).
        rgb = Image.blend(rgb, Image.new("RGB", (W, H), (0, 0, 0)),
                          0.25 * clamp01((t - 1209.85) / 3.0))
    return rgb

# ------------------------------------------------------------------ prepare
def prepare():
    bases = build_bases()
    fogs = lib.build_fogs()
    # v3: 6 tulang kecil C37 (precompute sekali — resize/rotasi per frame
    # boros). Paste di (cx-60, cy-38) = pusat opaque (86,54) skala 0.7.
    _bone0 = lib.grade_sprite(SPR / "tulang-kecil.png", 1.0)
    _c37_bones = []
    for (cx, cy, ang) in C37_BONES:
        _b = _bone0.resize((round(_bone0.width * 0.7),
                            round(_bone0.height * 0.7)), Image.LANCZOS)
        if ang:
            _b = _b.rotate(ang, expand=True, resample=Image.BICUBIC)
        _c37_bones.append((_b, cx - 60, cy - 38))
    dyn = {
        "glow_lamp": np.array(lib.radial_glow((W, H), (700, 300), 270, WARM, peak=0.85)),
        "glow_moon_win": np.array(lib.radial_glow((W, H), (225, 285), 160, (190, 210, 220), peak=0.25)),
        "glow_letter_lamp": np.array(lib.radial_glow((W, H), (1500, 220), 270, WARM, peak=0.85)),
        "glow_door_slit": np.array(lib.radial_glow((W, H), (1298, 580), 200, (255, 200, 120), peak=0.55)),
        "glow_dining_wash": np.array(lib.radial_glow((W, H), (960, 700), 520, WARM, peak=0.45)),
        "glow_table_lamp": np.array(lib.radial_glow((W, H), (970, 870), 200, WARM, peak=0.65)),
        "glow_queue_floor": np.array(lib.radial_glow((W, H), (150, 950), 220, WARM, peak=0.40)),
        "glow_kitchen_wash": np.array(lib.radial_glow((W, H), (960, 500), 620, WARM, peak=0.35)),
        "glow_lentera": np.array(lib.radial_glow((W, H), (1400, 350), 300, WARM, peak=0.7)),
        "glow_lorong_wash": np.array(lib.radial_glow((W, H), (960, 540), 520, WARM, peak=0.30)),
        "hl_dandang": np.array(lib.radial_glow((W, H), (960, 640), 340, WARM, peak=0.9)),
        "hl_tulang": np.array(lib.radial_glow((W, H), (960, 620), 200, (190, 210, 220), peak=0.5)),
        "hl_surat": np.array(lib.radial_glow((W, H), (960, 540), 300, WARM, peak=0.9)),
        "hl_pintu": np.array(lib.radial_glow((W, H), (1560, 600), 260, (255, 200, 140), peak=0.7)),
        "hl_jam": np.array(lib.radial_glow((W, H), (1300, 200), 200, WARM, peak=0.9)),
        "hl_papan": np.array(lib.radial_glow((W, H), (960, 210), 260, WARM, peak=0.9)),
        "hl_panci": np.array(lib.radial_glow((W, H), (1460, 780), 200, WARM, peak=0.6)),
        "glow_lorong_lamp": np.array(lib.radial_glow((W, H), (960, 190), 200, WARM, peak=0.5)),
        "hl_pocong": np.array(lib.radial_glow((W, H), (1350, 600), 320, (190, 210, 220), peak=0.6)),
        "hl_pocong_kiri": np.array(lib.radial_glow((W, H), (500, 600), 320, (190, 210, 220), peak=0.6)),
        "hl_pocong_pintu": np.array(lib.radial_glow((W, H), (1220, 600), 320, (190, 210, 220), peak=0.6)),
        "hl_celemek": np.array(lib.radial_glow((W, H), (1300, 550), 260, WARM, peak=0.7)),
        "hl_jam_dining": np.array(lib.radial_glow((W, H), (1500, 200), 200, WARM, peak=0.9)),
        # ---- sprite (semua dari sprites/ rebuild) ----
        "rian_standing": lib.grade_sprite(SPR / "rian-standing.png", 0.90),
        "rian_menoleh": lib.grade_sprite(SPR / "rian-menoleh.png", 0.90),
        "rian_heran": lib.grade_sprite(SPR / "rian-heran.png", 0.90),
        "rian_bertanya": lib.grade_sprite(SPR / "rian-bertanya.png", 0.90),
        "rian_mengepel": lib.grade_sprite(SPR / "rian-mengepel.png", 0.90),
        "rian_memungut": lib.grade_sprite(SPR / "rian-memungut.png", 0.90),
        "rian_membeku": lib.grade_sprite(SPR / "rian-membeku.png", 0.90),
        "rian_menatap_tulang": lib.grade_sprite(SPR / "rian-menatap-tulang.png", 0.90),
        "rian_berjalan": lib.grade_sprite(SPR / "rian-berjalan.png", 0.90),
        "rian_tulang_lampu": lib.grade_sprite(SPR / "rian-tulang-lampu.png", 0.90),
        "rian_tulang_besar": lib.grade_sprite(SPR / "rian-tulang-besar.png", 0.90),
        "rian_mendengarkan": lib.grade_sprite(SPR / "rian-mendengarkan-aturan.png", 0.90),
        "rian_menelan": lib.grade_sprite(SPR / "rian-menelan-ludah-melirik-pintu.png", 0.90),
        "rian_melayani": lib.grade_sprite(SPR / "rian-melayani-melirik-pintu.png", 0.90),
        "rian_berhenti": lib.grade_sprite(SPR / "rian-berhenti-menoleh-lorong.png", 0.90),
        "rian_gugup_saku": lib.grade_sprite(SPR / "rian-gugup-pegang-saku.png", 0.90),
        "rian_menunduk": lib.grade_sprite(SPR / "rian-menunduk.png", 0.90),
        "rian_tulang_telapak": lib.grade_sprite(SPR / "rian-menatap-tulang-di-telapak-tangan.png", 0.90),
        "rian_menjawab": lib.grade_sprite(SPR / "rian-menjawab-lalu-diam.png", 0.90),
        "rian_pucat": lib.grade_sprite(SPR / "rian-pucat-menatap-tulang.png", 0.90),
        "rian_masuk_gelisah": lib.grade_sprite(SPR / "rian-masuk-resto-gelisah.png", 0.90),
        # ---- Rian v2 (4 pose baru) ----
        "rian_menoleh_lampu": lib.grade_sprite(SPR / "rian-menoleh-lampu-v2.png", 0.90),
        "rian_menatap_celemek": lib.grade_sprite(SPR / "rian-menatap-celemek-v2.png", 0.90),
        "rian_membuka_laci": lib.grade_sprite(SPR / "rian-membuka-laci-v2.png", 0.90),
        "rian_menulis_surat": lib.grade_sprite(SPR / "rian-menulis-surat-v2.png", 0.90),
        # P1: sprite tanpa panci (pot di-erase; lid dipertahankan).
        "rian_angkat_tutup": lib.grade_sprite(SPR / "rian-mengangkat-tutup-mengintip-nopot.png", 0.90),
        "wito_menunjuk": lib.grade_sprite(SPR / "wito-menunjuk.png", 0.90),
        "wito_serius": lib.grade_sprite(SPR / "wito-serius.png", 0.90),
        "wito_aturan": lib.grade_sprite(SPR / "wito-serius-memberi-aturan.png", 0.90),
        "wito_menunduk": lib.grade_sprite(SPR / "wito-menunduk-menjelaskan.png", 0.90),
        "wito_mengunci": lib.grade_sprite(SPR / "wito-mengunci-pintu.png", 0.90),
        "hendra_dingin": lib.grade_sprite(SPR / "hendra-dingin-v2.png", 0.90),
        "hendra_punggung": lib.grade_sprite(SPR / "hendra-punggung-v2.png", 0.90),
        # ---- Hendra v2: 1 style BARU (semua pose + varian hadap-kiri) ----
        "hendra_dingin_kiri": lib.grade_sprite(SPR / "hendra-dingin-v2-hadap-kiri.png", 0.90),
        "hendra_menjelaskan": lib.grade_sprite(SPR / "hendra-menjelaskan-tegas-v2.png", 0.90),
        "hendra_menjelaskan_kiri": lib.grade_sprite(SPR / "hendra-menjelaskan-tegas-v2-hadap-kiri.png", 0.90),
        "hendra_pucat": lib.grade_sprite(SPR / "hendra-pucat-gemetar-v2.png", 0.90),
        "hendra_pucat_kiri": lib.grade_sprite(SPR / "hendra-pucat-gemetar-v2-hadap-kiri.png", 0.90),
        "hendra_mengaku": lib.grade_sprite(SPR / "hendra-mengaku-v2.png", 0.90),
        "hendra_mengaku_kiri": lib.grade_sprite(SPR / "hendra-mengaku-v2-hadap-kiri.png", 0.90),
        "hendra_memohon": lib.grade_sprite(SPR / "hendra-memohon-v2.png", 0.90),
        "hendra_memohon_kiri": lib.grade_sprite(SPR / "hendra-memohon-v2-hadap-kiri.png", 0.90),
        "hendra_mengangguk": lib.grade_sprite(SPR / "hendra-mengangguk-menerima-v2.png", 0.90),
        "hendra_mengangguk_kiri": lib.grade_sprite(SPR / "hendra-mengangguk-menerima-v2-hadap-kiri.png", 0.90),
        "hendra_berjalan_kiri": lib.grade_sprite(SPR / "hendra-berjalan-masuk-v2-hadap-kiri.png", 0.90),
        "hendra_menunduk": lib.grade_sprite(SPR / "hendra-menunduk-v2.png", 0.90),
        "hendra_menunduk_kiri": lib.grade_sprite(SPR / "hendra-menunduk-v2-hadap-kiri.png", 0.90),
        "celemek": lib.grade_sprite(SPR / "celemek-wito-tergantung-v2.png", 0.90),
        # P8: pocong v3 di-despill saat load (fringe hijau tipis).
        "pocong_distant": despill_green(lib.grade_sprite(SPR / "pocong-distant-v3.png", 0.90)),
        "pocong_lorong": despill_green(lib.grade_sprite(SPR / "pocong-standing-v3.png", 0.90)),
        "tulang_besar": lib.grade_sprite(SPR / "tulang-besar.png", 1.0),
        "tulang_kecil": _bone0,
        # v3: sticker chroma-key (Wito kain + Rian hitung) + 6 tulang C37.
        "wito_kain_ck": lib.grade_sprite(
            HERE / "referensi" / "karakter" / "sticker-wito-kain-ck.png", 0.90),
        "rian_hitung_ck": lib.grade_sprite(
            HERE / "referensi" / "karakter" / "sticker-rian-hitung-ck.png", 0.90),
        "c37_bones": _c37_bones,
        "fig_a": lib.grade_sprite(SPR / "figuran" / "figuran-a-baju-merah.png", 1.0),
        "fig_b": lib.grade_sprite(SPR / "figuran" / "figuran-b-baju-biru.png", 1.0),
        "fig_c": lib.grade_sprite(SPR / "figuran" / "figuran-c-baju-kuning.png", 1.0),
        "fig_d": lib.grade_sprite(SPR / "figuran" / "figuran-d-baju-hijau.png", 1.0),
        "fig_e": lib.grade_sprite(SPR / "figuran" / "figuran-e-baju-ungu.png", 1.0),
        "fig_f": lib.grade_sprite(SPR / "figuran" / "figuran-f-baju-putih.png", 1.0),
        "fig_g": lib.grade_sprite(SPR / "figuran" / "figuran-g-berdiri-baju-coklat.png", 1.0),
        "fig_h": lib.grade_sprite(SPR / "figuran" / "figuran-h-berdiri-baju-pink.png", 1.0),
        "fig_i": lib.grade_sprite(SPR / "figuran" / "figuran-i-berdiri-baju-abu.png", 1.0),
    }
    return bases, fogs, dyn


def _mid(lab, frac=0.5):
    i = CHUNK_LABELS.index(lab)
    return round(CHUNK_STARTS[i] + CHUNK_DURS[i] * frac, 2)


STILLS = {
          2.0: "t02-coldopen",
          9.0: "c01-dining-wide",
          14.33: "c01-surat",
          20.13: "c02-jam-cut",
          40.75: "c03-dining-ramai",
          52.21: "c04-dandang-closeup",
          57.69: "c04-papan-menu",
          63.17: "c05-surat",
          69.36: "c05-two-shot",
          74.87: "c06-jam-cut",
          81.48: "c06-two-shot",
          94.31: "c07-hendra",
          99.89: "c08-jam-cut",
          108.33: "c08-wito",
          124.2: "c09-wito",
          136.61: "c09-dandang-tumbal",
          142.55: "c10-jam-cut",
          155.31: "c10-angkat-tutup",
          164.57: "c11-kilasan-1",
          169.07: "c11-kilasan-2",
          180.98: "c12-tutup-bergeser",
          191.84: "c13-menatap-jauh",
          199.0: "c14-black",
          204.01: "c15-surat",
          210.46: "c15-wide",
          216.13: "c16-jam-cut",
          226.02: "c16-two-shot",
          234.67: "c17-two-shot",
          239.96: "c17-wito-closeup",
          250.04: "c18-kain-dandang",
          259.01: "c19-jam-cut",
          267.93: "c19-dining-ramai",
          273.87: "c19-pintu",
          279.65: "c20-jam-cut",
          284.81: "c20-mengepel",
          290.98: "c20-lorong",
          297.91: "c21-menoleh-lampu",
          305.54: "c21-lorong-lampu",
          316.06: "c22-two-shot-kain",
          324.62: "c22-kunci",
          333.04: "c23-wito",
          338.65: "c23-two-shot",
          344.65: "c24-jam-cut",
          352.98: "c24-wide",
          363.64: "c24-lorong-sosok",
          380.07: "c25-pocong-lorong",
          393.89: "c26-lorong",
          399.29: "c26-lantai",
          404.39: "c27-memungut",
          404.75: "c27-menatap",
          405.11: "c27-saku",
          409.27: "c28-sepi",
          417.1: "c28-hendra-kiri",
          426.31: "c29-hendra-kiri",
          436.07: "c30-pintu-keluar",
          443.43: "c30-jam-cut",
          448.69: "c30-kembali",
          454.39: "c31-rian",
          456.73: "c31-tulang",
          460.35: "c32-pushin",
          462.14: "c32-pintu-ajar",
          464.66: "c33-jam-cut",
          470.14: "c33-membeku",
          472.5: "c33-bisikan",
          479.39: "c33-pintu",
          486.45: "c34-menjawab",
          498.8: "c35-wide-sunyi",
          506.25: "c36-berjalan",
          516.1: "c37-dandang",
          523.8: "c37-menghitung",
          535.82: "c38-tulang-besar",
          544.88: "c38-tangan",
          555.35: "c39-tulang-lampu",
          566.66: "c40-rian-pucat",
          571.12: "c40-jam-cut",
          575.58: "c40-wide",
          581.28: "c41-tulang-nama",
          586.49: "c42-jam-cut",
          598.53: "c42-two-shot",
          612.09: "c43-two-shot",
          624.91: "c44-tulang-besar",
          641.51: "c45-saku",
          665.46: "c46-pergi",
          672.47: "c47-jam-cut",
          683.4: "c47-jalan",
          697.73: "c48-menulis-surat",
          707.92: "c49-jam-cut",
          717.7: "c49-kursi-kosong",
          732.1: "c50-hendra-jelas",
          749.41: "c51-celemek",
          766.23: "c52-pintu-terkunci",
          776.51: "c53-jam-cut",
          791.13: "c53-sunyi",
          810.04: "c54-pocong-penuh",
          833.54: "c55-pocong-diam",
          858.17: "c56-pengakuan",
          908.86: "c57-two-shot",
          949.46: "c58-dandang",
          968.36: "c59-dentum",
          987.62: "c60-rumah-gelap",
          1003.76: "c61-meja-kosong",
          1020.15: "c62-dandang-gelap",
          1043.19: "c63-memohon",
          1069.69: "c64-tutup-terangkat",
          1090.78: "c65-pucat",
          1111.4: "c66-mengangguk",
          1127.6: "c67-surat",
          1147.01: "c68-warung",
          1163.63: "c69-laci",
          1170.62: "c69-buka-laci",
          1184.23: "c70-pocong-twist",
          1201.71: "c71-moral",
          1216.19: "c72-cta",
          1229.23: "c73-penutup",
          }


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
    out = SEG_DIR / f"seg-{idx}.mp4"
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
        rc = render_range(a.t0, a.t1, a.out)
        if rc != 0:
            raise SystemExit(f"render_range ffmpeg exit {rc}")
        return
    SEG_DIR.mkdir(exist_ok=True)
    if a.smoke:
        render_segment(0, smoke=True)
        return
    segs = range(13) if a.all else [a.seg if a.seg is not None else 0]
    for idx in segs:
        out = SEG_DIR / f"seg-{idx}.mp4"
        if out.exists():
            print(f"seg{idx} exists, skip ({out})", flush=True)
            continue
        rc = render_segment(idx)
        if rc != 0:
            raise SystemExit(f"seg{idx} ffmpeg exit {rc}")


if __name__ == "__main__":
    main()
