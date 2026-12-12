#!/usr/bin/env python3
"""LILIN DI BASKOM v2 — renderer per-frame (voice TTS narator tunggal +
api prosedural flame.py). Salinan v1 dimodifikasi; v1 utuh.

Adaptasi mesin episode TULANG v2 (kamera statis, subtitle 33px, jam code,
fog/glow, paste speaker bergerak) ke aset LILIN: 14 BG AI-gen polos +
sprite stiker chroma-key terpisah, skala kanonik Sari/Laras 680, Bambang
710, feet_y=1000, baskom lebar 460 tengah x=960 dasar y=990.
Sumber waktu SATU-SATUNYA: timings-v2.json (total 1178,52 dtk) +
beatmap + subtitle-units-v2. Shot plan per chunk di PLAN; shot >8,5 dtk
dipecah framing cut kecuali hold momen kunci. Jumpscare tepat 2:
flash+scale-jump sinkron hit audio dari timings (596,66 C43 &
848,88 C58). Dentum dari timings (929,18) = api padam visual.
Api prosedural: base sprite selalu belum-menyala + draw_flame sesudah
paste sprite (flame-v2/INTEGRASI.md); t api = waktu global frame.
Usage farm: python3 render.py --t0 T0 --t1 T1 --out OUT
Usage lokal: --seg N / --stills / --plan-json
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FPS = 24
HERE = Path(__file__).resolve().parent
SPR = HERE / "sprites"
REF = HERE / "referensi" / "lokasi"
SEG_DIR = HERE / "segments-v2"
FRAMES = HERE / "frames-check-v2"
# flame.py: di root staging (vendored) atau flame-v2/ (lokal proyek)
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
try:
    from flame import draw_flame, flame_info
except ImportError:
    sys.path.insert(0, str(HERE / "flame-v2"))
    from flame import draw_flame, flame_info
def _audio_file(name):
    """audio/ di staging, audio-v2/ di proyek lokal."""
    for d in ("audio", "audio-v2"):
        p = HERE / d / name
        if p.exists():
            return p
    return HERE / "audio" / name

with open(_audio_file("timings-v2.json")) as f:
    T = json.load(f)
TOTAL = float(T["total_s"])                       # 1178.52
CH = T["chunks"]                                  # C0..C77 t_start/t_end
with open(HERE / "beatmap-lilin-di-baskom.json") as f:
    BM = json.load(f)
BMCH = {c["id"]: c for c in BM["chunks"]}
with open(_audio_file("subtitle-units-v2.json")) as f:
    SUBS = json.load(f)["units"]
JUMPS = [float(j["hit_t"]) for j in T["jumpscare_hits"]]   # [596.66, 848.88]
DENTUM_T = float(T["dentum_t"])                   # 929.18

BG_FILES = {
    "L1": "ref-l1-ruang-tengah-malam", "L2": "ref-l2-meja-surat",
    "L3": "ref-l3-kampung-gunung-kawi", "L4": "ref-l4-dapur",
    "L5": "ref-l5-pintu-depan-sore", "L6": "ref-l6-pintu-belakang",
    "L7": "ref-l7-rumah-seberang-pagi", "L8": "ref-l8-jendela-dinding-seberang",
    "L9": "ref-l9-lorong-pos-ronda", "L10": "ref-l10-kamar",
    "L11": "ref-l11-halaman-rumah-sari-malam", "L12": "ref-l12-selokan-tanah-kosong",
    "L13": "ref-l13-rumah-kosong", "L14": "ref-l14-depan-rumah-tetangga-malam",
}
# grade: (brightness, tint RGB multiplier) — varian waktu dari ref yang sama
GRADES = {
    "malam": (1.00, (1.0, 1.0, 1.0)), "gelap": (0.66, (0.95, 0.98, 1.05)),
    "gelap_total": (0.40, (0.92, 0.97, 1.06)), "tengah_malam": (0.82, (0.96, 0.99, 1.04)),
    "fajar": (1.10, (1.08, 1.0, 0.88)), "pagi": (1.17, (1.04, 1.02, 0.96)),
    "siang": (1.24, (1.02, 1.02, 1.0)), "senja": (0.94, (1.10, 0.96, 0.84)),
    "sore": (1.06, (1.09, 0.99, 0.88)), "lampu_padam": (0.56, (0.94, 0.98, 1.06)),
}

def clamp01(x):
    return max(0.0, min(1.0, x))

def smooth(u):
    u = clamp01(u)
    return u * u * (3 - 2 * u)

# ---------------------------------------------------------------- elemen
# el = dict(name, cx, base, h|w, who, tremble, alpha, move, flip, dark, blur,
#           appear, jump, sway)
def E(name, cx, base=1000, h=None, w=None, **kw):
    d = {"name": name, "cx": cx, "base": base, "h": h, "w": w}
    d.update(kw)
    return d

def SARI(name, cx, h=680, **kw):
    return E(name, cx, 1000, h=h, who="sari", **kw)

def BAM(name, cx, h=710, **kw):
    return E(name, cx, 1000, h=h, who="bambang", **kw)

def BASK(state, cx=960, w=460, base=990, **kw):
    # v2: sprite base SELALU belum-menyala; api digambar prosedural
    return E("baskom-lilin-belum-menyala", cx, base, w=w, baskom=state, **kw)

def OBJ(name, cx, base=990, w=300, **kw):
    return E(name, cx, base, w=w, **kw)

def SH(bg, grade="malam", els=(), z=1.0, cc=(960, 640), hl=None, hold=False,
       push=None, clock=None, note=""):
    return {"bg": bg, "grade": grade, "els": list(els), "z": z, "cc": cc,
            "hl": hl, "hold": hold, "push": push, "clock": clock, "note": note}

# Posisi baku: dialog Bambang KIRI hadap kanan (file dasar), Sari KANAN
# hadap kiri (file dasar/flip tercatat), baskom tengah layer depan.
PLAN = {
"C0": [(1.0, SH("L1", "gelap", [BASK("bergoyang"),
        E("tangan-gemetar-di-atas-api", 1170, 770, h=260, tremble=1)],
        z=1.65, cc=(960, 760), hl=(960, 700, 300), hold=True,
        note="cold open close-up api bergoyang hebat + tangan gemetar, black fade"))],
"C1": [(0.62, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        hl=(960, 720, 300), clock=(23, 0, 0.66), note="hook: Sari + api tegak, cut jam 23:00")),
       (1.0, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        z=1.3, cc=(1150, 700), note="medium-close Sari menatap api tegak"))],
"C2": [(0.55, SH("L2", "malam", [OBJ("surat-amplop-cokelat", 800, 900, 780),
        OBJ("kain-hitam-terlipat", 1450, 910, 430)], z=1.12, cc=(960, 620),
        hl=(800, 700, 320), note="framing surat: amplop + kain terlipat")),
       (1.0, SH("L2", "malam", [OBJ("surat-amplop-cokelat", 800, 900, 780),
        OBJ("kain-hitam-terlipat", 1450, 910, 430)], z=1.45, cc=(1300, 680),
        hl=(1450, 760, 260), note="close kain hitam di amplop"))],
"C3": [(0.55, SH("L3", "malam", [], hl=(1330, 620, 300), note="wide kampung Gunung Kawi, jendela menyala")),
       (1.0, SH("L3", "malam", [], z=1.35, cc=(1280, 600), note="medium rumah kecil Sari"))],
"C4": [(0.3, SH("L2", "gelap", [OBJ("surat-amplop-cokelat", 960, 900, 820)],
        z=1.2, cc=(960, 640), hl=(960, 700, 320), note="surat selintas")),
       (1.0, SH("L4", "sore", [SARI("sari-dapur-berhenti-mengaduk", 780),
        OBJ("wadah-beras", 1380, 985, 360)], hl=(1380, 820, 280),
        note="dapur sore: Sari + wadah beras hampir kosong"))],
"C5": [(0.5, SH("L5", "sore", [BAM("bambang-masuk-membawa-kain", 680, move=(140, 0)),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1400)], hl=(680, 640, 280),
        note="Bambang pulang membawa kain hitam, halaman tanpa motor")),
       (1.0, SH("L5", "sore", [BAM("bambang-masuk-membawa-kain", 820),
        OBJ("kain-hitam-terlipat", 1080, 990, 300),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1450)], z=1.22, cc=(1050, 640),
        hl=(1080, 880, 260), note="kain hitam highlight"))],
"C6": [(0.6, SH("L1", "malam", [BAM("bambang-menjelaskan-menunjuk-baskom", 520),
        SARI("sari-berdiri-bertanya-cemas", 1400), BASK("belum-menyala")],
        hl=(960, 760, 300), clock=(23, 0, 0.30), note="two-shot aturan, cut jam 23:00")),
       (1.0, SH("L1", "malam", [BAM("bambang-menjelaskan-menunjuk-baskom", 520),
        SARI("sari-berdiri-bertanya-cemas", 1400), BASK("belum-menyala")],
        z=1.28, cc=(700, 620), note="close Bambang menjelaskan"))],
"C7": [(0.42, SH("L1", "malam", [BAM("bambang-serius-menghindar", 520),
        SARI("sari-berdiri-bertanya-cemas", 1400), BASK("belum-menyala")],
        z=1.3, cc=(1300, 620), hl=(960, 780, 260), note="close Sari bertanya (hadap kiri)")),
       (1.0, SH("L1", "malam", [BAM("bambang-serius-menghindar", 520),
        SARI("sari-berdiri-bertanya-cemas", 1400), BASK("belum-menyala")],
        z=1.3, cc=(620, 620), note="close Bambang menjawab tegak vs bergoyang"))],
"C8": [(0.55, SH("L1", "malam", [BAM("bambang-berjalan-pergi-punggung", 560, move=(-160, 0)),
        SARI("sari-duduk-diam-lelah", 1380, 450), BASK("belum-menyala")],
        hl=(960, 760, 300), note="Bambang pergi punggung, Sari menatap baskom")),
       (1.0, SH("L1", "malam", [SARI("sari-duduk-diam-lelah", 1380, 450), BASK("belum-menyala")],
        z=1.3, cc=(1180, 700), note="Sari sendiri depan baskom"))],
"C9": [(0.5, SH("L1", "gelap", [BASK("belum-menyala")], z=1.25, cc=(960, 740),
        hl=(960, 740, 320), push=(1.25, 1.34), hold=True,
        note="kalimat tumbal bisik: push-in pelan 1 ke baskom belum menyala")),
       (1.0, SH("L1", "gelap", [BASK("belum-menyala")], z=1.34, cc=(960, 740),
        push=(1.34, 1.42), hold=True,
        note="kalimat tumbal bisik: push-in pelan 1 ke baskom belum menyala, cahaya meredup"))],
"C10": [(0.55, SH("L1", "malam", [SARI("sari-menyalakan-lilin", 1360, 500), BASK("tegak")],
        hl=(960, 700, 300), clock=(23, 0, 0.18), note="menyalakan lilin malam pertama, cut jam")),
        (1.0, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        z=1.25, cc=(1150, 700), note="api tegak, kamar kosong latar"))],
"C11": [(0.55, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        z=1.35, cc=(1280, 680), hl=(960, 720, 260), note="close Sari monolog, api tegak foreground")),
        (1.0, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        z=1.55, cc=(1020, 740), note="close api tegak"))],
"C12": [(0.5, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        hl=(960, 740, 300), note="wide ruang tengah sunyi")),
        (1.0, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        z=1.22, cc=(620, 600), note="pintu kamar belakang + jendela"))],
"C13": [(0.5, SH("L1", "malam", [SARI("sari-menoleh-jendela-kaget", 1300, 520), BASK("tegak")],
        clock=(0, 10, 0.12), hl=(1500, 480, 280), note="gesekan dinding, cut jam 00:10, Sari menoleh")),
        (1.0, SH("L8", "malam", [], z=1.15, cc=(960, 560), hl=(960, 560, 340),
        note="dinding rumah seberang gelap, api tetap tegak (narasi)"))],
"C14": [(0.55, SH("L1", "malam", [SARI("sari-membeku-menatap-jendela", 1350), BASK("tegak")],
        z=1.3, cc=(1250, 620), note="close Sari membeku tremble, api tegak")),
        (1.0, SH("L1", "malam", [SARI("sari-membeku-menatap-jendela", 1350), BASK("tegak")],
        z=1.5, cc=(1010, 740), note="api tegak tidak bergoyang"))],
"C15": [(0.55, SH("L6", "fajar", [BAM("bambang-masuk-kain-penuh", 840, move=(120, 0)),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1480)], hl=(840, 640, 300),
        note="fajar pintu belakang: Bambang masuk kain menggembung")),
        (1.0, SH("L6", "fajar", [BAM("bambang-masuk-kain-penuh", 960),
        OBJ("kain-hitam-menggembung-penuh", 1240, 990, 330),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1520)], z=1.2, cc=(1050, 660),
        hl=(1240, 820, 280), note="kain penuh uang highlight"))],
"C16": [(0.55, SH("L1", "fajar", [BAM("bambang-menyerahkan-kain", 540),
        SARI("sari-berdiri-bertanya-cemas", 1400), BASK("padam")], hl=(960, 720, 280),
        note="two-shot fajar menyerahkan kain")),
        (1.0, SH("L1", "fajar", [BAM("bambang-menyerahkan-kain", 540),
        OBJ("kain-hitam-menggembung-penuh", 960, 990, 340),
        SARI("sari-berdiri-bertanya-cemas", 1420)], z=1.25, cc=(960, 700),
        hl=(960, 830, 280), note="kain menggembung di antara mereka"))],
"C17": [(0.55, SH("L1", "fajar", [SARI("sari-menghitung-uang", 1300, 480),
        OBJ("uang-kertas-tumpukan", 820, 990, 300),
        OBJ("kain-hitam-menggembung-penuh", 480, 990, 330)], hl=(820, 860, 300),
        note="menghitung uang tiga kali")),
        (1.0, SH("L1", "fajar", [SARI("sari-menghitung-uang", 1300, 480),
        OBJ("uang-kertas-tumpukan", 820, 990, 300)], z=1.4, cc=(950, 760),
        hl=(820, 860, 280), note="close uang pas"))],
"C18": [(0.55, SH("L7", "pagi", [E("figuran-warga-grup", 700, 1000, h=680, sway=1),
        SARI("sari-mengintip-jendela-hadap-kanan", 1720)], hl=(1500, 560, 300),
        note="pagi warga ribut depan rumah seberang terkunci, Sari mengintip foreground")),
        (1.0, SH("L7", "pagi", [E("figuran-warga-grup", 700, 1000, h=680, sway=1)],
        z=1.3, cc=(1400, 580), note="pintu terkunci rapat"))],
"C19": [(0.55, SH("L4", "pagi", [SARI("sari-dapur-berhenti-mengaduk", 560)], hl=(560, 560, 300),
        note="dapur pagi berhenti mengaduk")),
        (1.0, SH("L4", "pagi", [SARI("sari-dapur-berhenti-mengaduk", 560)], z=1.35, cc=(640, 580),
        note="close Sari sadar jumlah uang sama"))],
"C20": [(0.55, SH("L4", "pagi", [SARI("sari-pucat-tangan-di-mulut-hadap-kanan", 980)], z=1.25, cc=(980, 620),
        note="close Sari pucat monolog dapur")),
        (1.0, SH("L4", "pagi", [SARI("sari-pucat-tangan-di-mulut-hadap-kanan", 980)], z=1.45, cc=(980, 560),
        note="wajah pucat cahaya pagi"))],
"C21": [(0.5, SH("L1", "malam", [SARI("sari-tangan-melayang-di-atas-api", 1360, 500), BASK("bergoyang")],
        z=1.35, cc=(1100, 720), hl=(960, 700, 300), note="api bergoyang kecil pertama, tangan melayang")),
        (1.0, SH("L1", "malam", [SARI("sari-tangan-melayang-di-atas-api", 1360, 500), BASK("bergoyang")],
        z=1.6, cc=(1020, 740), note="close api miring kecil"))],
"C22": [(0.55, SH("L6", "tengah_malam", [BAM("bambang-masuk-tergesa-kain-separuh", 840, move=(120, 0)),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1480)], hl=(840, 640, 300),
        note="Bambang pulang tergesa kain separuh")),
        (1.0, SH("L6", "tengah_malam", [BAM("bambang-masuk-tergesa-kain-separuh", 960),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1500)], z=1.25, cc=(1000, 640),
        note="napas memburu, hampir tertangkap"))],
"C23": [(0.45, SH("L9", "malam", [E("figuran-berjaga-kentongan", 700, 1000, h=680, sway=1),
        E("figuran-berjaga-senter", 1320, 1000, h=660, sway=2),
        OBJ("kentongan", 1010, 860, 170)], hl=(1010, 640, 300),
        note="warga berjaga pos ronda + kentongan")),
        (1.0, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        clock=(23, 0, 0.55), hl=(960, 720, 300), note="Sari depan baskom jam sebelas, cut jam"))],
"C24": [(0.55, SH("L1", "malam", [SARI("sari-menoleh-jendela-kaget", 1320, 520), BASK("tegak")],
        hl=(1520, 480, 300), note="serangga berhenti, Sari menoleh jendela")),
        (1.0, SH("L1", "gelap", [SARI("sari-membeku-menatap-jendela", 1350), BASK("tegak")],
        z=1.25, cc=(1300, 600), note="sunyi, menatap dinding seberang"))],
"C25": [(1.0, SH("L8", "malam", [E("babi-menggesek-dinding", 900, 860, h=650, dark=1, blur=1, move=(160, 0)),
        SARI("sari-membeku-menatap-jendela-hadap-kanan", 1660)], hl=(960, 560, 360), hold=True,
        note="GLIMPSE puncak 1: bayangan babi besar menggesek dinding, tahan"))],
"C26": [(0.5, SH("L8", "lampu_padam", [E("babi-menggesek-dinding", 1060, 860, h=650, dark=1, blur=1)],
        hl=(1450, 430, 260), note="lampu seberang padam, bayangan berhenti")),
        (1.0, SH("L1", "gelap", [BASK("tegak"),
        E("tangan-gemetar-di-atas-api", 1150, 800, h=250, tremble=1)], z=1.4, cc=(1050, 740), note="tangan gemetar menahan napas"))],
"C27": [(0.45, SH("L9", "gelap", [], z=1.15, cc=(960, 600), note="lorong gelap kosong, bayangan hilang")),
        (1.0, SH("L6", "fajar", [BAM("bambang-masuk-kain-penuh", 900, move=(100, 0)),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1500)], hl=(900, 640, 300),
        note="fajar Bambang pulang kain penuh lagi"))],
"C28": [(0.6, SH("L1", "tengah_malam", [SARI("sari-menangis-diam-duduk", 1360, 450), BASK("tegak")],
        z=1.3, cc=(1200, 700), hl=(960, 720, 280), note="Sari sadar yang dijaga hidup olehnya")),
        (1.0, SH("L2", "gelap", [OBJ("surat-amplop-cokelat", 960, 900, 800)], z=1.25, cc=(960, 640),
        note="surat selintas"))],
"C29": [(0.5, SH("L7", "pagi", [OBJ("jejak-kaki-babi", 1150, 1000, 540),
        E("figuran-warga-grup", 420, 1000, h=560, sway=1)], hl=(1150, 820, 340),
        note="jejak kaki babi besar tanah basah")),
        (1.0, SH("L7", "pagi", [OBJ("jejak-kaki-babi", 1150, 1000, 540)], z=1.45, cc=(1150, 800),
        hl=(1150, 820, 320), note="close jejak, tidak ada berani menyentuh"))],
"C30": [(0.6, SH("L10", "malam", [BAM("bambang-melipat-kain-duduk", 600, 560),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1460)], clock=(23, 0, 0.25),
        hl=(600, 760, 300), note="kamar: melipat kain bawah kasur, cut jam")),
        (1.0, SH("L10", "malam", [BAM("bambang-melipat-kain-duduk", 600, 560),
        OBJ("kain-hitam-terlipat", 950, 990, 320),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1460)], z=1.2, cc=(850, 680),
        hl=(950, 880, 260), note="kain hitam dilipat"))],
"C31": [(0.55, SH("L10", "malam", [BAM("bambang-melipat-kain-duduk", 560, 560),
        SARI("sari-bertanya-tegas-mendesak", 1400)], z=1.28, cc=(1250, 620),
        note="close Sari bertanya tegas hadap kiri")),
        (1.0, SH("L10", "malam", [BAM("bambang-melipat-kain-duduk", 560, 560),
        SARI("sari-bertanya-tegas-mendesak", 1400)], z=1.15, cc=(960, 640),
        note="two-shot kamar"))],
"C32": [(0.55, SH("L10", "malam", [BAM("bambang-serius-menghindar", 620),
        OBJ("kain-hitam-terlipat", 1020, 990, 320),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1480)], z=1.28, cc=(700, 620),
        hl=(1020, 880, 260), note="close Bambang: dari kuncen")),
        (1.0, SH("L10", "malam", [BAM("bambang-serius-menghindar", 620),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1480)], note="jangan tanya syaratnya"))],
"C33": [(0.55, SH("L10", "malam", [BAM("bambang-serius-menghindar", 560),
        SARI("sari-bertanya-tegas-mendesak", 1360, move=(-70, 0))], note="two-shot Sari mendesak mendekat")),
        (1.0, SH("L10", "malam", [BAM("bambang-serius-menghindar", 560),
        SARI("sari-bertanya-tegas-mendesak", 1290)], z=1.25, cc=(1050, 620),
        note="kenapa api tidak boleh padam sendiri"))],
"C34": [(0.55, SH("L10", "gelap", [BAM("bambang-menjelaskan-menunjuk-baskom", 700),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1460)], z=1.3, cc=(780, 620),
        note="close Bambang serius: tidak akan pernah pulang")),
        (1.0, SH("L10", "gelap", [BAM("bambang-menjelaskan-menunjuk-baskom", 700),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1460)], z=1.45, cc=(720, 580),
        note="jaga apinya, tahan"))],
"C35": [(0.5, SH("L1", "malam", [SARI("sari-memadamkan-api", 1360, 500), BASK("tegak")],
        clock=(0, 0, 0.22), hl=(960, 700, 300), note="uji aturan jam dua belas, cut jam")),
        (1.0, SH("L1", "gelap", [BASK("padam"), E("tangan-memadamkan-api", 1090, 750, h=240, tremble=0)],
        z=1.5, cc=(1020, 740), hl=(960, 720, 280), note="jari memadamkan api tegak, asap"))],
"C36": [(0.5, SH("L6", "tengah_malam", [BAM("bambang-berdiri-membeku-kain-kosong", 880),
        SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1520)], hl=(880, 700, 300),
        note="pintu belakang: Bambang membeku kain kosong")),
        (1.0, SH("L6", "tengah_malam", [BAM("bambang-berdiri-membeku-kain-kosong", 880),
        SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1520)], z=1.25, cc=(1050, 640),
        note="menatap baskom lalu istrinya"))],
"C37": [(0.55, SH("L1", "malam", [BAM("bambang-marah-menunjuk", 540),
        SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1400), BASK("padam")],
        hl=(960, 760, 300), note="two-shot marah menunjuk baskom")),
        (1.0, SH("L1", "malam", [BAM("bambang-marah-menunjuk", 540),
        SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1400), BASK("padam")],
        z=1.28, cc=(700, 620), note="perjanjian tidak batal"))],
"C38": [(0.6, SH("L1", "gelap", [SARI("sari-duduk-diam-lelah", 1360, 450), BASK("padam")],
        z=1.3, cc=(1180, 720), hl=(960, 740, 300), note="belajar dua hal: padam sendiri terlarang")),
        (1.0, SH("L2", "gelap", [OBJ("surat-amplop-cokelat", 960, 900, 800)], z=1.25, cc=(960, 640),
        note="surat selintas"))],
"C39": [(0.55, SH("L9", "malam", [E("figuran-berjaga-kentongan", 680, 1000, h=680, sway=1),
        E("figuran-berjaga-senter", 1340, 1000, h=660, sway=2),
        OBJ("kentongan", 1010, 860, 170)], hl=(1010, 640, 300),
        note="malam kelima warga berjaga lebih banyak")),
        (1.0, SH("L9", "malam", [E("figuran-berjaga-kentongan", 680, 1000, h=680, sway=1),
        E("figuran-berjaga-senter", 1340, 1000, h=660, sway=2)], z=1.25, cc=(1010, 620),
        note="kentongan tiap jam, lampu rumah menyala"))],
"C40": [(0.5, SH("L1", "malam", [SARI("sari-menoleh-jendela-kaget", 1340, 520), BASK("bergoyang")],
        clock=(1, 0, 0.08), hl=(960, 700, 320), note="jam satu api bergoyang hebat, cut jam")),
        (1.0, SH("L1", "malam", [BASK("bergoyang")], z=1.6, cc=(1020, 740),
        hl=(1020, 680, 300), note="close api miring ditarik satu arah, jendela tertutup"))],
"C41": [(0.55, SH("L1", "malam", [SARI("sari-tangan-melayang-di-atas-api", 1360, 500), BASK("bergoyang")],
        z=1.35, cc=(1200, 700), note="Sari membeku tangan berhenti")),
        (1.0, SH("L1", "malam", [SARI("sari-tangan-melayang-di-atas-api", 1360, 500), BASK("bergoyang")],
        z=1.55, cc=(1080, 730), hl=(1020, 690, 280), note="tangan tidak mau bergerak"))],
"C42": [(0.62, SH("L1", "malam", [SARI("sari-membuka-jendela", 1380, 620), BASK("bergoyang")],
        hl=(1500, 480, 300), note="kentongan bertalu, Sari membuka jendela")),
        (1.0, SH("L11", "gelap", [SARI("sari-mengintip-jendela", 300)], hl=(1100, 700, 340),
        note="POV halaman kosong gelap, hening sebelum jumpscare"))],
"C43": [(0.55, SH("L11", "malam", [E("babi-melintas-luka", 1250, 990, h=470, move=(-420, 0),
        appear=JUMPS[0], jump=1), SARI("sari-mengintip-jendela", 280)],
        hl=(1050, 700, 360), hold=True,
        note="JUMPSCARE 1: flash+scale-jump babi luka melintas halaman sinkron hit kentongan")),
        (1.0, SH("L11", "gelap", [E("babi-melintas-luka", 760, 990, h=470, move=(-260, 0), alpha=0.85),
        SARI("sari-mengintip-jendela", 280)], hl=(760, 700, 320),
        note="babi berhenti menoleh lalu hilang ke gelap"))],
"C44": [(0.45, SH("L1", "gelap", [BASK("padam"), E("tangan-memadamkan-api", 1090, 750, h=240)],
        z=1.5, cc=(1020, 740), hl=(960, 720, 300), note="telapak tangan memadamkan api")),
        (1.0, SH("L6", "tengah_malam", [BAM("bambang-masuk-memegangi-punggung", 900, move=(110, 0)),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1500)], hl=(900, 640, 300),
        note="Bambang pulang memegangi punggung"))],
"C45": [(0.55, SH("L10", "pagi", [BAM("bambang-duduk-punggung-luka", 620, 540),
        SARI("sari-berdiri-menunggu-hadap-kanan", 1440)], hl=(620, 620, 320),
        note="pagi luka punggung jelas")),
        (1.0, SH("L10", "pagi", [BAM("bambang-duduk-punggung-luka", 620, 540),
        SARI("sari-pucat-tangan-di-mulut-hadap-kanan", 1440)], z=1.3, cc=(760, 620),
        note="luka sama dengan babi semalam"))],
"C46": [(0.55, SH("L1", "malam", [BAM("bambang-berdiri", 540),
        SARI("sari-duduk-diam-lelah", 1360, 450), BASK("belum-menyala")],
        hl=(960, 760, 300), note="malam keenam lilin tidak dinyalakan")),
        (1.0, SH("L1", "malam", [BAM("bambang-berdiri", 540),
        SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1400), BASK("belum-menyala")],
        z=1.2, cc=(1050, 660), note="bertanya terakhir kalinya"))],
"C47": [(0.55, SH("L1", "gelap", [BAM("bambang-berdiri", 540),
        SARI("sari-bertanya-tegas-mendesak", 1400), BASK("belum-menyala")],
        z=1.3, cc=(1150, 620), note="close Sari mendesak siapa yang dijanjikan")),
        (1.0, SH("L1", "gelap", [BAM("bambang-berdiri", 540),
        SARI("sari-bertanya-tegas-mendesak", 1400), BASK("belum-menyala")],
        note="hening sebelum pengakuan"))],
"C48": [(0.45, SH("L1", "gelap", [BAM("bambang-mengaku-menunduk", 620),
        OBJ("kain-hitam-terlipat", 1020, 990, 320),
        SARI("sari-membeku-menatap-jendela-hadap-kanan", 1480)], z=1.3, cc=(840, 620),
        hl=(1020, 880, 260), note="PENGAKUAN: yang paling disayangi")),
        (0.78, SH("L1", "gelap", [BAM("bambang-mengaku-menunduk", 620),
        SARI("sari-membeku-menatap-jendela-hadap-kanan", 1480)], z=1.45, cc=(680, 580),
        note="menyebut nama Laras")),
        (1.0, SH("L1", "gelap", [BAM("bambang-mengaku-menunduk", 620),
        SARI("sari-membeku-menatap-jendela-hadap-kanan", 1480)], note="two-shot hening sesudah nama"))],
"C49": [(0.55, SH("L1", "gelap", [BAM("bambang-mengaku-menunduk", 540),
        SARI("sari-pucat-tangan-di-mulut-hadap-kanan", 1400)], z=1.32, cc=(1280, 620),
        note="close Sari pucat: jangan bilang itu Laras")),
        (1.0, SH("L1", "gelap", [SARI("sari-pucat-tangan-di-mulut-hadap-kanan", 1400)], z=1.5, cc=(1400, 560),
        note="pintu kamar belakang tertutup latar"))],
"C50": [(0.5, SH("L1", "gelap", [BAM("bambang-mengaku-menunduk", 560),
        SARI("sari-membeku-menatap-jendela-hadap-kanan", 1420), BASK("belum-menyala")],
        hl=(960, 760, 300), note="two-shot malam ketujuh ditagih")),
        (1.0, SH("L1", "gelap", [BAM("bambang-mengaku-menunduk", 560),
        SARI("sari-membeku-menatap-jendela-hadap-kanan", 1420), BASK("belum-menyala")],
        z=1.25, cc=(760, 640), note="pikir bisa berhenti sebelum itu"))],
"C51": [(0.6, SH("L1", "gelap", [SARI("sari-menangis-diam-duduk", 1360, 450), BASK("belum-menyala")],
        z=1.3, cc=(1180, 720), hl=(960, 760, 300), note="realisasi enam malam ikut membunuh")),
        (1.0, SH("L2", "gelap", [OBJ("surat-amplop-cokelat", 960, 900, 800)], z=1.25, cc=(960, 640),
        note="surat selintas"))],
"C52": [(0.4, SH("L1", "gelap", [BAM("bambang-memohon-tangan-terulur", 620),
        SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1460)], z=1.3, cc=(740, 620),
        note="memohon: nyawaku gantinya")),
        (0.75, SH("L1", "gelap", [BAM("bambang-memohon-tangan-terulur", 620),
        SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1460)], note="jaga apinya apa pun terjadi")),
        (1.0, SH("L1", "gelap", [BAM("bambang-memohon-tangan-terulur", 620)], z=1.45, cc=(660, 580),
        note="mungkin hanya mengambil uangnya. Mungkin."))],
"C53": [(0.55, SH("L1", "malam", [BAM("bambang-mengaku-menunduk", 560),
        SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1400),
        OBJ("kain-hitam-terlipat", 960, 990, 320)], hl=(960, 880, 280),
        note="Sari berdiri tegak memutuskan")),
        (1.0, SH("L1", "malam", [SARI("sari-berdiri-tegak-memutuskan-hadap-kanan", 1280)],
        z=1.35, cc=(1280, 600), note="aku ibunya, aku yang memutuskan"))],
"C54": [(0.55, SH("L4", "gelap", [SARI("sari-memegang-kain-di-atas-api", 640),
        OBJ("kain-hitam-terlipat", 420, 840, 300)], hl=(420, 760, 300),
        note="membakar kain di dapur, api tidak menyentuh")),
        (1.0, SH("L4", "gelap", [SARI("sari-memegang-kain-di-atas-api", 640),
        OBJ("kain-hitam-terlipat", 420, 840, 300)], z=1.35, cc=(600, 680),
        note="kain tetap dingin"))],
"C55": [(0.55, SH("L1", "malam", [SARI("sari-menyalakan-lilin", 1360, 500), BASK("tegak")],
        clock=(23, 0, 0.16), hl=(960, 700, 320), note="malam ketujuh menyalakan terakhir, cut jam")),
        (1.0, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        z=1.3, cc=(1200, 700), note="tangan tenang terlalu tenang"))],
"C56": [(0.55, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        z=1.35, cc=(1240, 690), hl=(960, 720, 280), note="kalau tegak Laras diambil")),
        (1.0, SH("L1", "gelap", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("tegak")],
        note="malam ini aku menunggu"))],
"C57": [(0.5, SH("L1", "malam", [SARI("sari-duduk-bersila-menatap-api", 1380, 470), BASK("bergoyang")],
        clock=(0, 30, 0.14), hl=(960, 700, 320), note="lewat tengah malam kentongan mendekat, cut jam")),
        (1.0, SH("L9", "gelap", [E("figuran-berjaga-senter", 1180, 1000, h=660, sway=2),
        E("figuran-berjaga-kentongan", 700, 1000, h=680, sway=1)], z=1.15, cc=(960, 620),
        note="warga mendekat dari ujung kampung"))],
"C58": [(0.496, SH("L11", "gelap", [SARI("sari-mengintip-jendela", 300)], hl=(1150, 700, 340),
        hold=True, note="hening halaman gelap sebelum hit")),
        (1.0, SH("L11", "malam", [E("babi-berhenti-menatap-rumah", 1120, 990, h=500,
        appear=JUMPS[1], jump=1), SARI("sari-mengintip-jendela", 300)],
        hl=(1120, 700, 380), hold=True,
        note="JUMPSCARE 2: flash+scale-jump babi berhenti menatap rumah sinkron dengus"))],
"C59": [(0.5, SH("L1", "gelap", [SARI("sari-menoleh-jendela-kaget", 1340, 520), BASK("bergoyang")],
        z=1.3, cc=(1240, 680), note="dia melihatku")),
        (1.0, SH("L1", "gelap", [SARI("sari-tangan-melayang-di-atas-api", 1360, 500), BASK("bergoyang")],
        z=1.4, cc=(1120, 720), hl=(1020, 700, 300), note="menoleh ke baskom, warga dekat"))],
"C60": [(0.45, SH("L1", "gelap", [BASK("bergoyang"),
        E("tangan-gemetar-di-atas-api", 1120, 775, h=270, tremble=1)], z=1.45, cc=(1040, 740), hl=(1020, 690, 320), hold=True,
        note="KLIMAKS gema cold open: api bergoyang hebat tangan di atas api")),
        (1.0, SH("L1", "gelap", [SARI("sari-tangan-melayang-di-atas-api", 1360, 500), BASK("bergoyang")],
        z=1.35, cc=(1140, 720), note="aturan jelas padamkan, tangan terangkat"))],
"C61": [(0.6, SH("L1", "gelap", [BASK("bergoyang"),
        E("tangan-gemetar-di-atas-api", 1120, 775, h=270, tremble=1)], z=1.45, cc=(1040, 740), hold=True,
        note="satu gerakan saja Bapakmu pulang")),
        (1.0, SH("L2", "gelap", [OBJ("surat-amplop-cokelat", 960, 900, 800)], z=1.25, cc=(960, 640),
        note="surat selintas"))],
"C62": [(0.55, SH("L1", "gelap", [BASK("bergoyang"),
        E("tangan-gemetar-di-atas-api", 1090, 800, h=240, tremble=1,
        move=(250, 110), fade_out=(0.45, 0.95))],
        z=1.45, cc=(1040, 740), hl=(1020, 700, 320),
        note="close-up tangan ditarik kembali lalu fade; badan Sari shot berikutnya agar skala tidak campur")),
        (1.0, SH("L1", "gelap", [SARI("sari-duduk-diam-lelah", 1380, 450), BASK("bergoyang")],
        z=1.3, cc=(1180, 720), note="tidak menjaganya lagi"))],
"C63": [(0.416, SH("L1", "gelap", [SARI("sari-duduk-diam-lelah", 1380, 450), BASK("bergoyang")],
        z=1.45, cc=(1080, 740), hold=True, note="hening kentongan berhenti api bergoyang")),
        (1.0, SH("L1", "gelap_total", [SARI("sari-duduk-diam-lelah", 1380, 450, alpha=0.55), BASK("padam")],
        z=1.45, cc=(1080, 740), hold=True,
        note="API PADAM SENDIRI sinkron dentum (timings v2), rumah gelap total, tanpa flash"))],
"C64": [(0.5, SH("L1", "gelap_total", [SARI("sari-duduk-diam-lelah", 1380, 450, alpha=0.7), BASK("padam")],
        note="gelap, memilih Laras")),
        (1.0, SH("L1", "fajar", [SARI("sari-duduk-diam-lelah", 1380, 450), BASK("padam")],
        z=1.2, cc=(1150, 700), hl=(1500, 480, 300), note="cahaya fajar tipis jendela"))],
"C65": [(0.42, SH("L6", "fajar", [], hl=(960, 620, 340), note="pintu belakang tidak terbuka")),
        (1.0, SH("L12", "pagi", [OBJ("kain-hitam-basah-selokan", 1080, 970, 560),
        E("figuran-warga-grup", 460, 1000, h=560, sway=1)], hl=(1080, 820, 340),
        note="kain hitam di selokan ujung kampung"))],
"C66": [(0.5, SH("L12", "pagi", [OBJ("kain-hitam-basah-selokan", 980, 970, 580),
        OBJ("uang-kertas-tumpukan", 1380, 985, 260),
        E("figuran-warga-grup", 440, 1000, h=580, sway=1)], hl=(980, 820, 340),
        note="uang basah berlumpur dalam kain")),
        (1.0, SH("L12", "pagi", [OBJ("kain-hitam-basah-selokan", 980, 970, 580)], z=1.35, cc=(1080, 760),
        note="dikubur tanah kosong"))],
"C67": [(0.55, SH("L12", "pagi", [E("tangan-mengambil-lipatan-kain", 1080, 840, h=300),
        OBJ("kain-hitam-basah-selokan", 900, 980, 520)], z=1.3, cc=(980, 760),
        hl=(1050, 760, 300), note="mengambil selembar lipatan kain untuk bukti")),
        (1.0, SH("L2", "gelap", [OBJ("surat-amplop-cokelat", 820, 900, 760),
        OBJ("kain-hitam-terlipat", 1430, 910, 420)], z=1.2, cc=(1050, 650),
        hl=(1430, 760, 280), note="lipatan kain masuk amplop"))],
"C68": [(0.55, SH("L14", "malam", [SARI("sari-meletakkan-amplop-pergi", 1120),
        OBJ("surat-amplop-cokelat", 860, 990, 340)], hl=(960, 700, 320),
        note="mengembalikan uang diam-diam depan pintu tetangga")),
        (1.0, SH("L14", "malam", [SARI("sari-meletakkan-amplop-pergi", 1120, move=(-260, 0)),
        OBJ("surat-amplop-cokelat", 860, 990, 340)], z=1.18, cc=(900, 660),
        note="pergi, uang itu utang"))],
"C69": [(0.5, SH("L11", "pagi", [], note="rumah kecil ditinggalkan kosong siang")),
        (1.0, SH("L13", "siang", [BASK("belum-menyala")], hl=(960, 760, 320),
        note="ruang tengah kosong baskom tetap di lantai"))],
"C70": [(0.55, SH("L2", "malam", [E("tangan-membuka-amplop", 850, 910, h=500),
        OBJ("kain-hitam-terlipat", 1480, 920, 380)], hl=(850, 700, 320),
        note="Laras dewasa membuka amplop cokelat")),
        (1.0, SH("L2", "malam", [OBJ("surat-amplop-cokelat", 900, 900, 760),
        OBJ("kain-hitam-terlipat", 1470, 910, 420)], z=1.35, cc=(1150, 680),
        hl=(1470, 760, 280), note="surat + kain hitam terlipat"))],
"C71": [(0.45, SH("L13", "senja", [E("laras-masuk-berhenti", 1450, 1000, h=680, who="laras", move=(-120, 0)),
        BASK("belum-menyala")], hl=(960, 760, 320), note="Laras masuk rumah kosong senja")),
        (1.0, SH("L13", "senja", [E("laras-masuk-berhenti", 1330, 1000, h=680, who="laras"),
        BASK("belum-menyala")], z=1.2, cc=(1100, 700), note="baskom berdebu persis tempat Ibu duduk"))],
"C72": [(0.55, SH("L13", "senja", [E("laras-berlutut-memegang-surat", 1380, 1000, h=500, who="laras"),
        BASK("belum-menyala", cx=880)], hl=(880, 760, 320),
        note="Laras berlutut depan baskom memegang surat")),
        (1.0, SH("L13", "senja", [E("laras-berlutut-memegang-surat", 1380, 1000, h=500, who="laras"),
        BASK("belum-menyala", cx=880)], z=1.3, cc=(1100, 720),
        note="tidak ada yang menjaga Ibu"))],
"C73": [(0.55, SH("L13", "tengah_malam", [BASK("belum-menyala")], hl=(960, 760, 300),
        note="menginap, ruang tengah gelap baskom kering")),
        (1.0, SH("L13", "gelap", [BASK("belum-menyala")], z=1.2, cc=(960, 720),
        note="pintu kamar belakang tertutup"))],
"C74": [(0.55, SH("L13", "gelap", [E("laras-masuk-berhenti", 420, 1000, h=680, who="laras", alpha=0.6, dark=1),
        BASK("belum-menyala")], clock=(0, 0, 0.08), hl=(560, 620, 300),
        note="tengah malam terbangun, cut jam, siluet Laras di pintu")),
        (1.0, SH("L13", "gelap_total", [BASK("belum-menyala")], z=1.25, cc=(800, 700),
        hl=(700, 700, 340), note="cahaya kecil celah pintu berdenyut"))],
"C75": [(0.5, SH("L13", "tengah_malam", [BASK("tegak")], z=1.18, cc=(960, 740),
        hl=(960, 720, 340), push=(1.18, 1.26), hold=True,
        note="TWIST: lilin menyala tegak sendirian tanpa siapa-siapa")),
       (1.0, SH("L13", "tengah_malam", [BASK("tegak")], z=1.26, cc=(960, 740),
        push=(1.26, 1.34), hold=True,
        note="TWIST: lilin menyala tegak sendirian tanpa siapa-siapa, push-in pelan 2"))],
"C76": [(0.55, SH("L2", "gelap", [OBJ("surat-amplop-cokelat", 960, 900, 780)], z=1.25, cc=(960, 640),
        hl=(960, 700, 320), note="moral: surat selintas")),
        (1.0, SH("L13", "gelap_total", [BASK("tegak", w=300, base=920)], hl=(960, 780, 280),
        note="baskom menyala kecil latar gelap (jauh, terdokumentasi)"))],
"C77": [(0.5, SH("L13", "gelap_total", [BASK("tegak", w=260, base=910)], hl=(960, 790, 260),
        hold=True, note="CTA baskom kecil kejauhan")),
       (1.0, SH("L13", "gelap_total", [BASK("tegak", w=260, base=910)], z=1.18, cc=(960, 720),
        hold=True, note="CTA lanjut lalu black fade total"))],
}

# Fraksi sub-shot pertama C58/C63 berakhir TEPAT di hit2/dentum (timing v2):
# shot hening C58 -> jumpscare shot mulai di hit2; shot api C63 -> shot
# gelap-total mulai tepat dentum saat api mati + subtitle "padam sendiri".
for _lab, _hit in (("C58", JUMPS[1]), ("C63", DENTUM_T)):
    _s, _e = CH[_lab]["t_start"], CH[_lab]["t_end"]
    PLAN[_lab][0] = ((_hit - _s) / (_e - _s), PLAN[_lab][0][1])

# Parameter api prosedural per chunk (flame-v2/INTEGRASI.md).
# Return (mode, lean, amp, extinguish_t). Mode dasar dari state BASK;
# pengecualian: C35 shot1 tegak -> padam (fase menyusut mulai sebelum
# batas sub-shot saat jari memadamkan), C63 kedua shot padam ext=dentum
# (api hidup tenang-bergoyang kecil lalu menyusut-mati tepat dentum),
# C64 ext=dentum diteruskan (asap/bara memudar alami, sesudahnya wisp habis).
BERG = {"C0": (0.90, 1.5), "C21": (0.40, 0.35),
        "C40": (0.85, 1.1), "C41": (0.85, 1.1), "C42": (0.85, 1.1),
        "C57": (0.85, 1.2), "C59": (0.85, 1.2),
        "C60": (0.85, 1.4), "C61": (0.85, 1.4), "C62": (0.85, 1.4),
        "C63": (0.85, 1.4)}
def flame_params(lab, state):
    s, e = CH[lab]["t_start"], CH[lab]["t_end"]
    if lab == "C35":
        batas = s + PLAN["C35"][0][0] * (e - s)
        return "padam", 0.30, 0.8, batas + 0.5
    if lab == "C44" and state == "padam":
        return "padam", 0.30, 0.8, s + 0.6
    if lab in ("C63", "C64"):
        return "padam", 0.85, 1.4, DENTUM_T
    if state == "bergoyang":
        lean, amp = BERG.get(lab, (0.70, 1.0))
        return "bergoyang", lean, amp, None
    if state == "tegak":
        amp = 0.45 if lab == "C75" else 0.7 if lab in ("C76", "C77") else 0.8
        return "tegak", 0.0, amp, None
    if state == "padam":
        return "padam", 0.0, 0.8, None
    return "belum-menyala", 0.0, 0.8, None

SPEAKER_WHO = {"Sari": "sari", "Sari (kutipan surat)": "sari",
               "Sari (dalam hati)": "sari", "Bambang": "bambang",
               "Laras dewasa": "laras"}

def chunk_at(t):
    """Chunk aktif; jeda antar-chunk menahan chunk sebelumnya (u=1)."""
    if t < CH["C0"]["t_end"]:
        return "C0", clamp01(t / CH["C0"]["t_end"])
    prev = "C0"
    for i in range(78):
        lab = f"C{i}"
        s, e = CH[lab]["t_start"], CH[lab]["t_end"]
        if s <= t < e:
            return lab, clamp01((t - s) / (e - s))
        if t < s:
            return prev, 1.0
        prev = lab
    return "C77", 1.0

def shot_at(t):
    """(lab, shot, shot_t0, shot_t1, sub_index) — shot aktif di t."""
    lab, u = chunk_at(t)
    s, e = CH[lab]["t_start"], CH[lab]["t_end"]
    if t >= e:  # jeda: tahan shot terakhir chunk sebelumnya
        frac_end, shot = PLAN[lab][-1]
        return lab, shot, s, e, 0
    prev_frac = 0.0
    for frac_end, shot in PLAN[lab]:
        if u <= frac_end or frac_end == PLAN[lab][-1][0]:
            t0, t1 = s + prev_frac * (e - s), s + frac_end * (e - s)
            sub = 0
            if not shot["hold"] and (t1 - t0) > 8.5:
                sub = int((t - t0) // 7.0)
            return lab, shot, t0, t1, sub
        prev_frac = frac_end
    raise AssertionError(lab)

def plan_shots():
    """Daftar shot terukur (termasuk pecahan framing >8,5 dtk)."""
    out = []
    for i in range(78):
        lab = f"C{i}"
        s, e = CH[lab]["t_start"], CH[lab]["t_end"]
        prev = 0.0
        for frac_end, shot in PLAN[lab]:
            t0, t1 = s + prev * (e - s), s + frac_end * (e - s)
            if not shot["hold"] and (t1 - t0) > 8.5:
                n = math.ceil((t1 - t0) / 7.0)
                for k in range(n):
                    out.append({"chunk": lab, "t0": t0 + k * (t1 - t0) / n,
                                "t1": t0 + (k + 1) * (t1 - t0) / n,
                                "bg": shot["bg"], "hold": False, "sub": k,
                                "note": shot["note"]})
            else:
                out.append({"chunk": lab, "t0": t0, "t1": t1, "bg": shot["bg"],
                            "hold": shot["hold"], "sub": 0, "note": shot["note"]})
            prev = frac_end
    return out

# ---------------------------------------------------------------- aset
_sprite_cache = {}
_sprite_src = {}
def load_sprite(name, h=None, w=None, dark=False, blur=False, flip=False):
    key = (name, h, w, dark, blur, flip)
    if key in _sprite_cache:
        return _sprite_cache[key]
    if name not in _sprite_src:
        _sprite_src[name] = Image.open(SPR / f"{name}.png").convert("RGBA")
    im = _sprite_src[name]
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if w:
        h2 = max(1, round(im.height * w / im.width)); w2 = w
    else:
        w2 = max(1, round(im.width * h / im.height)); h2 = h
    im = im.resize((w2, h2), Image.LANCZOS)
    if dark:
        a = np.array(im).astype(np.float32)
        a[..., :3] *= 0.42
        im = Image.fromarray(a.astype(np.uint8), "RGBA")
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(3))
    _sprite_cache[key] = im
    return im

_base_cache = {}
def load_base(bg, grade):
    key = (bg, grade)
    if key in _base_cache:
        return _base_cache[key]
    stem = BG_FILES[bg]
    p = REF / f"{stem}.png"
    if not p.exists():
        p = REF / f"{stem}.jpg"
    im = Image.open(p).convert("RGB")
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    bright, tint = GRADES[grade]
    if bright != 1.0 or tint != (1.0, 1.0, 1.0):
        a = np.array(im).astype(np.float32) * bright
        a[..., 0] *= tint[0]; a[..., 1] *= tint[1]; a[..., 2] *= tint[2]
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    _base_cache[key] = im
    return im

_glow_cache = {}
def add_glow(arr, cx, cy, r, color, alpha):
    """Glow radial di bbox lokal saja (bukan full-frame) — kecepatan farm."""
    if alpha <= 0.003:
        return arr
    r = int(r)
    if r not in _glow_cache:
        yy, xx = np.mgrid[-r:r, -r:r].astype(np.float32)
        d = np.sqrt(xx ** 2 + yy ** 2) / r
        _glow_cache[r] = (np.clip(1 - d, 0, 1) ** 2).astype(np.float32)
    g0 = _glow_cache[r]
    cx, cy = int(round(cx)), int(round(cy))
    x0, x1 = max(0, cx - r), min(W, cx + r)
    y0, y1 = max(0, cy - r), min(H, cy + r)
    g = g0[y0 - cy + r:y1 - cy + r, x0 - cx + r:x1 - cx + r] * alpha
    for i in range(3):
        arr[y0:y1, x0:x1, i] += g * color[i]
    return arr

_fog = None
def fog_plate(seed, alpha):
    rng = np.random.RandomState(seed)
    small = rng.rand(36, 64).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((W, 420), Image.BICUBIC)
    im = im.filter(ImageFilter.GaussianBlur(40))
    a = (np.array(im).astype(np.float32) / 255.0) ** 2 * alpha
    arr = np.zeros((420, W, 4), dtype=np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = 168, 186, 196
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def apply_fog(frame, t, strength=1.0):
    global _fog
    if _fog is None:
        plates = []
        for seed, alpha in ((7, 0.34), (13, 0.26)):
            p = fog_plate(seed, alpha)
            wide = Image.new("RGBA", (2 * W, 420), (0, 0, 0, 0))
            wide.alpha_composite(p, (0, 0)); wide.alpha_composite(p, (W, 0))
            plates.append(wide)
        _fog = tuple(plates)
    for k, wide in enumerate(_fog):
        dx = int((t * (9 if k == 0 else -6) + k * 700) % W)
        y = H - 420 + (k * 40)
        crop = wide.crop((dx, 0, dx + W, 420))
        if strength != 1.0:
            crop.putalpha(crop.getchannel("A").point(lambda v: int(v * strength)))
        frame.alpha_composite(crop, (0, y))
    return frame

_font = None
def sub_font():
    global _font
    if _font is None:
        for cand in (HERE / "DejaVuSans-Bold.ttf",
                     Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
            if cand.exists():
                _font = ImageFont.truetype(str(cand), 33)
                break
    return _font

def draw_subtitle(frame, t):
    for u in SUBS:
        if u["t_start"] <= t < u["t_end"]:
            d = ImageDraw.Draw(frame)
            lines = u["lines"]
            lh = 42
            y = H - 36 - lh * len(lines)
            for ln in lines:
                tw = d.textlength(ln, font=sub_font())
                d.text(((W - tw) / 2, y), ln, font=sub_font(),
                       fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
                y += lh
            return u
    return None

def draw_clock(frame, hour, minute):
    """Cut jam: latar gelap blur + jam dinding code besar + glow."""
    bg = frame.convert("RGB").filter(ImageFilter.GaussianBlur(12))
    arr = np.array(bg).astype(np.float32) * 0.62
    bg = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    a = np.array(bg).astype(np.float32)
    a = add_glow(a, 960, 470, 460, (255, 196, 120), 0.35)
    bg = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(bg, "RGBA")
    cx, cy, r = 960, 470, 215
    d.ellipse([cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14], fill=(52, 40, 28, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(222, 210, 184, 255))
    for k in range(12):
        ang = 2 * math.pi * k / 12 - math.pi / 2
        r1, r2 = r - 14, r - (44 if k % 3 == 0 else 30)
        d.line([(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
                (cx + r2 * math.cos(ang), cy + r2 * math.sin(ang))],
               fill=(40, 34, 26, 255), width=9 if k % 3 == 0 else 5)
    ma = 2 * math.pi * minute / 60 - math.pi / 2
    ha = 2 * math.pi * ((hour % 12) + minute / 60) / 12 - math.pi / 2
    d.line([(cx, cy), (cx + 158 * math.cos(ma), cy + 158 * math.sin(ma))],
           fill=(30, 26, 22, 255), width=13)
    d.line([(cx, cy), (cx + 104 * math.cos(ha), cy + 104 * math.sin(ha))],
           fill=(30, 26, 22, 255), width=19)
    d.ellipse([cx - 15, cy - 15, cx + 15, cy + 15], fill=(30, 26, 22, 255))
    return bg

def flame_pos(el):
    """Posisi api di koordinat scene dari sprite baskom (tengah atas)."""
    w = el["w"]
    if el["baskom"] == "tegak":
        return el["cx"], el["base"] - w * 0.68
    if el["baskom"] == "bergoyang":
        return el["cx"] + w * 0.22, el["base"] - w * 0.62
    return el["cx"], el["base"] - w * 0.45

def frame_at(t):
    lab, shot, t0, t1, sub = shot_at(t)
    u_shot = clamp01((t - t0) / max(0.01, t1 - t0))
    frame = load_base(shot["bg"], shot["grade"]).convert("RGBA")
    arr = np.array(frame).astype(np.float32)
    # cahaya praktis: lentera L1/L13 kiri, lampu L8 kanan, pos L9 tengah
    if shot["bg"] in ("L1", "L13"):
        lamp_k = {"gelap_total": 0.3, "gelap": 0.65}.get(shot["grade"], 1.0)
        arr = add_glow(arr, 240, 300, 330, (255, 190, 110),
                       lamp_k * (0.16 + 0.03 * math.sin(2 * math.pi * t / 2.5)))
    if shot["bg"] == "L8" and shot["grade"] == "lampu_padam":
        arr = add_glow(arr, 1450, 430, 340, (-150, -140, -110), 0.85)
    if shot["bg"] == "L8" and shot["grade"] != "lampu_padam":
        arr = add_glow(arr, 1450, 430, 300, (255, 200, 120), 0.20)
    if shot["bg"] == "L9":
        arr = add_glow(arr, 1010, 560, 340, (255, 196, 116),
                       0.15 + 0.03 * math.sin(2 * math.pi * t / 2.5 + 1))
    # glow api lilin: sinkron posisi/kecerahan api prosedural aktual
    # (flame_info; alpha 0 saat mati -> glow ikut padam, flicker seirama)
    for el in shot["els"]:
        if el.get("baskom"):
            mode, lean, amp, ext = flame_params(lab, el["baskom"])
            info = flame_info(el["cx"], el["base"], el["w"], t, mode,
                              lean=lean, amp=amp, extinguish_t=ext)
            if info["lit"] and info["alpha"] > 0.01:
                fx, fy = info["centroid"]
                base_amp = 0.34 if mode == "bergoyang" else 0.30
                arr = add_glow(arr, fx, fy, 300, (255, 176, 92),
                               base_amp * info["alpha"])
    # highlight objek disebut: pulse ~1,5 dtk awal shot
    if shot["hl"] and (t - t0) < 1.5:
        hx, hy, hr = shot["hl"]
        env = math.sin(math.pi * clamp01((t - t0) / 1.5))
        arr = add_glow(arr, hx, hy, hr, (255, 205, 130), 0.30 * env)
    frame = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    # sprite layering: urutan els = belakang -> depan (objek dihadapi depan)
    speaker = SPEAKER_WHO.get(BMCH[lab]["speaker"])
    for el in shot["els"]:
        if "appear" in el and t < el["appear"]:
            continue
        h, w = el["h"], el["w"]
        if el.get("jump"):
            hit = min(JUMPS, key=lambda j: abs(j - t))
            if 0 <= t - hit < 0.6:
                f = 1 + 0.38 * math.exp(-(t - hit) / 0.09)
                if h: h = round(h * f)
                if w: w = round(w * f)
        spr = load_sprite(el["name"], h=h, w=w, dark=el.get("dark", False),
                          blur=el.get("blur", False), flip=el.get("flip", False))
        cx, base = el["cx"], el["base"]
        if el.get("move"):
            dx, dy = el["move"]
            cx += dx * smooth(u_shot); base += dy * smooth(u_shot)
        # gerakan hidup: bicara bob+tremble, diam napas/sway pelan
        if el.get("who") and el["who"] == speaker:
            base -= abs(math.sin(2 * math.pi * t * 2.8)) * 3
            cx += math.sin(2 * math.pi * t * 11) * 1.2
        elif el.get("who"):
            base -= math.sin(2 * math.pi * t / 3.6 + cx) * 1.6
            cx += math.sin(2 * math.pi * t / 5.2 + cx) * 1.5
        if el.get("tremble"):
            cx += math.sin(2 * math.pi * t * 11) * 2.2
            base += math.cos(2 * math.pi * t * 13) * 1.6
        if el.get("sway"):
            cx += math.sin(2 * math.pi * t / (4.5 + el["sway"]) + cx) * 4
        # bayangan kaki
        if el.get("who") or el["name"].startswith(("babi", "figuran")):
            sw = int(spr.width * 0.62)
            sh = Image.new("RGBA", (sw + 32, 58), (0, 0, 0, 0))
            d = ImageDraw.Draw(sh)
            d.ellipse([16, 16, sw + 16, 42], fill=(0, 0, 0, 90))
            frame.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)),
                                  (round(cx - sw / 2 - 16), round(base - 32)))
        alpha = el.get("alpha", 1.0)
        if el.get("fade_out"):
            f0, f1 = el["fade_out"]
            if u_shot > f0:
                alpha *= max(0.0, 1.0 - (u_shot - f0) / max(1e-6, f1 - f0))
        if alpha < 1.0:
            spr = spr.copy()
            spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
        frame.alpha_composite(spr, (round(cx - spr.width / 2), round(base - spr.height)))
        if el.get("baskom"):
            # api prosedural di atas sprite base; elemen els berikutnya
            # (tangan/karakter) tetap menutupi api. t = waktu global.
            mode, lean, amp, ext = flame_params(lab, el["baskom"])
            draw_flame(frame, cx, base, w or el["w"], t, mode, lean=lean,
                       amp=amp, extinguish_t=ext, glow=0.65)
    # fog ambient (luar kuat, dalam tipis) — scene tidak pernah diam total
    fog_s = 0.85 if shot["bg"] in ("L3", "L5", "L7", "L9", "L11", "L12", "L14") else 0.38
    if shot["grade"] in ("pagi", "siang"):
        fog_s *= 0.35
    frame = apply_fog(frame, t, fog_s)
    # cahaya celah pintu C74 shot 2: denyut pelan dari kiri
    if lab == "C74" and u_shot > 0.5:
        a = np.array(frame).astype(np.float32)
        a = add_glow(a, 700, 700, 380, (255, 190, 110),
                     0.20 + 0.09 * math.sin(2 * math.pi * t / 2.8))
        frame = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    # kamera: statis; framing cut sub-shot; push-in pelan maks 2x
    z, cc = shot["z"], shot["cc"]
    if shot["push"]:
        z = shot["push"][0] + (shot["push"][1] - shot["push"][0]) * smooth(u_shot)
    elif sub % 2 == 1:
        z = z * 1.18
        cc = (shot["hl"][0] if shot["hl"] else cc[0],
              shot["hl"][1] if shot["hl"] else cc[1])
    if z > 1.001:
        cw, chh = int(W / z), int(H / z)
        x0 = int(min(max(cc[0] - cw / 2, 0), W - cw))
        y0 = int(min(max(cc[1] - chh / 2, 0), H - chh))
        frame = frame.crop((x0, y0, x0 + cw, y0 + chh)).resize((W, H), Image.LANCZOS)
    # cut jam 2,5 dtk saat waktu disebut (lookup per chunk, bukan per shot:
    # jendela jam bisa jatuh di shot berikutnya, mis. C1)
    clock = next((sh["clock"] for _, sh in PLAN[lab] if sh["clock"]), None)
    if clock:
        hh, mm, frac = clock
        cs = CH[lab]["t_start"] + frac * (CH[lab]["t_end"] - CH[lab]["t_start"])
        if cs <= t < cs + 2.5:
            frame = draw_clock(frame, hh, mm)
    # flash jumpscare tepat 2 (cap strobe) ~0,15 dtk
    for hit in JUMPS:
        dt = t - hit
        if 0 <= dt < 0.16:
            alpha = 0.62 * (1 - dt / 0.16)
            white = Image.new("RGBA", (W, H), (255, 252, 244, int(alpha * 255)))
            frame.alpha_composite(white)
    # fade: cold open keluar, akhir video black fade (tanpa hold mati)
    black = 0.0
    if lab == "C0" and t > 4.1:
        black = clamp01((t - 4.1) / 0.9)
    if 5.0 <= t < CH["C1"]["t_start"]:
        black = 1.0
    if t > TOTAL - 4.2:
        black = max(black, clamp01((t - (TOTAL - 4.2)) / 4.2))
    if black > 0:
        frame.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(black * 255))))
    rgb = frame.convert("RGB")
    draw_subtitle(rgb, t)
    return rgb

def render_range(t0, t1, out):
    n = int(round((t1 - t0) * FPS))
    print(f"range {t0}-{t1}s frames={n} -> {out}", flush=True)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-vf", "format=yuv420p", "-frames:v", str(n),
         "-c:v", "libx264", "-crf", "23", "-preset", "medium",
         "-pix_fmt", "yuv420p", "-r", str(FPS), "-an", str(out)],
        stdin=subprocess.PIPE)
    t_start = time.time()
    try:
        for i in range(n):
            rgb = frame_at(t0 + i / FPS)
            ff.stdin.write(rgb.tobytes())
            if i % 480 == 0:
                print(f"  frame {i}/{n} t={t0 + i / FPS:.1f} "
                      f"elapsed={time.time() - t_start:.0f}s", flush=True)
    finally:
        ff.stdin.close(); ff.wait()
    print(f"range done exit={ff.returncode} {time.time() - t_start:.0f}s", flush=True)
    return ff.returncode

SEGMENTS = [(round(100.0 * i, 2), round(min(100.0 * (i + 1), TOTAL), 2))
            for i in range(math.ceil(TOTAL / 100.0))]

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seg", type=int, default=None)
    ap.add_argument("--t0", type=float, default=None)
    ap.add_argument("--t1", type=float, default=None)
    ap.add_argument("--out", type=str, default=None)
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--plan-json", action="store_true")
    a = ap.parse_args()
    if a.plan_json:
        print(json.dumps({"segments": SEGMENTS, "total": TOTAL,
                          "shots": plan_shots(), "jumps": JUMPS}, indent=1))
        return
    if a.stills:
        FRAMES.mkdir(exist_ok=True)
        for i in range(78):
            lab = f"C{i}"
            s, e = CH[lab]["t_start"], CH[lab]["t_end"]
            for frac, tag in ((0.3, "a"), (0.75, "b")):
                t = s + frac * (e - s)
                frame_at(t).save(FRAMES / f"{lab}-{tag}-{t:.1f}.png")
        for t, tag in [(JUMPS[0], "jump1-hit"), (JUMPS[0] + 0.26, "jump1-after"),
                       (JUMPS[1], "jump2-hit"), (JUMPS[1] + 0.26, "jump2-after"),
                       (DENTUM_T - 0.3, "dentum-before"), (DENTUM_T + 0.3, "dentum-after"),
                       (TOTAL - 0.6, "tail")]:
            frame_at(t).save(FRAMES / f"{tag}-{t}.png")
        print(f"stills -> {FRAMES}")
        return
    if a.t0 is not None and a.t1 is not None and a.out:
        rc = render_range(a.t0, a.t1, a.out)
        if rc != 0:
            raise SystemExit(f"render_range ffmpeg exit {rc}")
        return
    SEG_DIR.mkdir(exist_ok=True)
    idx = a.seg if a.seg is not None else 0
    t0, t1 = SEGMENTS[idx]
    render_range(t0, t1, SEG_DIR / f"seg-{idx}.mp4")

if __name__ == "__main__":
    main()
