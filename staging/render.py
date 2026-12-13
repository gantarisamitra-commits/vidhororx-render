#!/usr/bin/env python3
"""Renderer Day 06 Foto Tetangga Sebelah (Horor ID Tumbal).
Adaptasi pola Day03 (timings.json/subtitles.json, PLAN tuple, farm segments)
+ Day05 (fog plates, glow, hold/sub-shot <=8dtk, cache fase).
Kontrak: KONTRAK-ASET.md. P01-P68 = C2-C69/70 (P=C-1), + C0 cold open.
Foto: normal -> belakang P13 -> tengah P24 -> depan P33 -> twist P64/P65.
Jumpscare flash+scale-jump HANYA anchors jumpscare1/jumpscare2 timings.
Usage:
  --validate-plan            (tanpa aset/timings: cek PLAN vs kontrak)
  --plan-json                (struktur PLAN; +waktu bila timings ada)
  --write-tracing PATH       (TRACING-BERLAPIS.md dari PLAN yg sama)
  --stills DIR               (butuh bg/sprites/timings/subtitles)
  --t0 S --t1 S --out FILE   (render range, video saja)
Tanpa watermark/teks channel. Subtitle putih DejaVu Sans Bold 33px,
stroke hitam 2px, maks 2 baris (unit dari subtitles.json).
Facing: sprite default menghadap KANAN; flip=True menghadap KIRI
(file sprites/<nama>-flip.png bila ada, else flip horizontal di kode).
Dialog: tokoh kiri tanpa flip, tokoh kanan flip -> saling berhadapan.
"""
import argparse, json, math, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1920, 1080, 24
HERE = Path(__file__).resolve().parent
BGF = {f"L{i}": f"bg-l{i}" for i in range(1, 14)}
GRADES = {"siang": (1.14, (1.02, 1.02, 1.0)), "pagi": (1.08, (1.04, 1.02, 0.96)),
          "sore": (0.98, (1.09, 0.99, 0.88)), "senja": (0.88, (1.10, 0.96, 0.84)),
          "malam": (0.84, (0.97, 0.99, 1.04)), "gelap": (0.62, (0.94, 0.98, 1.06)),
          "padam": (0.38, (0.92, 0.97, 1.07)), "terang": (1.2, (1.03, 1.02, 0.98))}
# kontrak sprite (KONTRAK-ASET.md) — validasi parse file bila ada, ini fallback
CONTRACT_SPRITES = set("""ratih-berdiri ratih-cemas ratih-ponsel ratih-telinga-dinding
ratih-duduk-lutut ratih-kunci ratih-jatuh-duduk ratih-balik-foto ratih-koper
usman-berdiri usman-marah usman-duduk-lantai usman-menunduk usman-berdoa
enah-berdiri enah-lemas enah-serah-kunci enah-tirai pocong-depan pocong-belakang
pocong-parsial pocong-samping pembeli-1 pembeli-2 pelayat-1 pelayat-2
usman-muda-pasang obj-foto-normal obj-foto-belakang obj-foto-tengah obj-foto-depan
obj-foto-twist obj-amplop obj-ponsel obj-kalender obj-kunci obj-foto-balik
obj-surat obj-koper obj-radio obj-kursi obj-tirai""".split())
CANON_H = {"ratih": 680, "usman": 690, "enah": 650, "pocong": 860,
           "pembeli": 660, "pelayat": 660}
SITTING = {"ratih-duduk-lutut", "ratih-jatuh-duduk", "usman-duduk-lantai",
           "usman-berdoa", "enah-lemas"}  # tinggi lebih kecil, base tetap 1000
POSE_PEGANG_FOTO = {"ratih-balik-foto", "usman-muda-pasang"}  # jgn + obj-foto*

def E(s, cx, h=680, fy=1000, **o):
    d = {"name": s, "cx": cx, "h": h, "fy": fy}; d.update(o); return d
def R(s, cx=700, h=680, **o): return E(s, cx, h, 1000, **o)          # Ratih 680
def U(s, cx=700, h=690, **o): return E(s, cx, h, 1000, **o)          # Usman 690
def EN(s, cx=700, h=650, **o): return E(s, cx, h, 1000, **o)         # Enah 650
def FOTO(v, cx=960, h=700, fy=940, **o):                        # foto dinding/closeup
    o.setdefault("glow", 1); return E(f"obj-foto-{v}", cx, h, fy, **o)
def S(frac, bg, grade, els, note="", **opts):
    return {"frac": frac, "bg": bg, "grade": grade, "els": els,
            "note": note, "opts": opts}

# PLAN: 2 shot/chunk mengikuti Visual skenario-day-06.md (P=C-1).
PLAN = {
"C0": [S(0, "L13", "gelap", [FOTO("belakang", 1180, 560, 860)],
         "cold open: dari dapur gelap lewat celah tirai, foto belakang glow", fadein=1.2),
       S(0.55, "L13", "gelap",
         [FOTO("belakang", 1180, 560, 860, alpha=0.85),
          E("obj-tirai", 760, 760, 940, move=(430, 0), sway=1)],
         "tirai menutup sendiri (geser), lalu black fade ke P01", fadeout=1.0)],
"P01": [S(0, "L2", "malam", [FOTO("normal", 1380, 470, 830)], "hook: dua kontrakan, foto sebelah highlight menghadap pintu"),
        S(0.55, "L4", "malam", [FOTO("normal", 960, 700, 930)], "foto normal menghadap pintu depan")],
"P02": [S(0, "L1", "malam", [E("obj-amplop", 700, 500, 1000), E("obj-surat", 1250, 640, 1010, glow=1)], "amplop dibuka, surat di meja bukti"),
        S(0.55, "L1", "malam", [E("obj-surat", 760, 660, 1010, glow=1), FOTO("normal", 1320, 520, 960, alpha=0.85)], "surat + salinan foto berdampingan")],
"P03": [S(0, "L7", "malam", [R("ratih-berdiri", 800)], "Ratih di kontrakan petak ujung"),
        S(0.55, "L7", "gelap", [R("ratih-cemas", 720)], "dinding bersama tanpa jarak")],
"P04": [S(0, "L8", "malam", [], "gang sempit selebar satu langkah, dua jendela berhadapan"),
        S(0.55, "L13", "gelap", [FOTO("normal", 1280, 430, 840)], "dari dapur Ratih terlihat foto ruang tengah sebelah")],
"P05": [S(0, "L5", "siang", [U("usman-berdiri", 520), EN("enah-berdiri", 920), E("pembeli-1", 1380, 660, 1000, flip=1)], "warung kelontong teras, pembeli antre di gang sepi"),
        S(0.55, "L5", "siang", [EN("enah-berdiri", 700, speak=1), E("pembeli-2", 1280, 660, 1000, flip=1)], "Enah melayani pembeli, warung mendadak laris", dialogue=1)],
"P06": [S(0, "L4", "sore", [E("usman-muda-pasang", 960, 690, 1000)], "kilasan: Usman muda memasang bingkai foto (pose pegang, tanpa obj-foto)"),
        S(0.55, "L4", "sore", [FOTO("normal", 960, 680, 930)], "foto terpasang menghadap pintu")],
"P07": [S(0, "L4", "malam", [FOTO("normal", 960, 760, 960)], "close-up foto: ayah duduk di tengah"),
        S(0.55, "L4", "malam", [EN("enah-berdiri", 650, speak=1), U("usman-berdiri", 1280, flip=1)], "Enah: foto orang mati jangan menghadap pintu", dialogue=1)],
"P08": [S(0, "L6", "malam", [U("usman-berdiri", 620), E("pembeli-1", 1080, 660, 1000, flip=1), E("pembeli-2", 1500, 660, 1000, flip=1)], "warung tidak pernah sepi"),
        S(0.55, "L4", "gelap", [EN("enah-tirai", 1100)], "Enah menutup tirai lebih awal malam Jumat (pose tirai, tanpa obj-tirai)")],
"P09": [S(0, "L1", "malam", [E("obj-surat", 960, 700, 1010, glow=1)], "surat Ratih: hitungan tujuh malam Jumat"),
        S(0.55, "L1", "gelap", [E("obj-kalender", 960, 640, 1000, glow=1)], "kalender tujuh malam Jumat ditandai")],
"P10": [S(0, "L13", "gelap", [FOTO("normal", 1250, 500, 860)], "Jumat pertama: lampu sebelah remang, ayah menoleh ke pintu", flicker=1),
        S(0.55, "L4", "gelap", [FOTO("normal", 960, 720, 940)], "wajah ayah mengarah lurus ke pintu depan", flicker=1)],
"P11": [S(0, "L5", "pagi", [R("ratih-berdiri", 620, speak=1), EN("enah-berdiri", 1280, flip=1)], "Ratih bertanya sambil membeli gula", dialogue=1),
        S(0.55, "L5", "pagi", [R("ratih-cemas", 520), EN("enah-berdiri", 960, flip=1), U("usman-berdiri", 1450, flip=1, speak=1)], "Enah heran, Usman tertawa mengira salah lihat", dialogue=1)],
"P12": [S(0, "L1", "gelap", [E("obj-surat", 960, 700, 1010, glow=1)], "kalimat tumbal dalam surat"),
        S(0.55, "L1", "gelap", [FOTO("normal", 960, 680, 950, alpha=0.8)], "cahaya menyapu barisan belakang foto")],
"P13": [S(0, "L3", "gelap", [R("ratih-cemas", 760)], "Jumat kedua: Ratih menunggu di dapur lampu padam"),
        S(0.55, "L13", "gelap", [FOTO("belakang", 1180, 600, 900)], "sosok berkafan kecil di barisan belakang", pushin=0.10)],
"P14": [S(0, "L4", "gelap", [FOTO("belakang", 960, 780, 970)], "close-up sosok: ikat kepala+kaki, wajah tertutup kain"),
        S(0.55, "L7", "gelap", [R("ratih-telinga-dinding", 820)], "langkah melompat pelan di balik dinding kamar")],
"P15": [S(0, "L3", "gelap", [R("ratih-ponsel", 860, tremble=1)], "memotret jendela, tangan gemetar (pose pegang ponsel, tanpa obj-ponsel)"),
        S(0.55, "L13", "gelap", [FOTO("belakang", 1150, 540, 880, tilt=-4)], "gambar miring di layar: sosok tetap di dalam foto")],
"P16": [S(0, "L5", "pagi", [R("ratih-ponsel", 620, speak=1), EN("enah-berdiri", 1280, flip=1)], "menunjukkan gambar ke Enah di warung", dialogue=1),
        S(0.55, "L5", "pagi", [R("ratih-ponsel", 600), EN("enah-berdiri", 1260, flip=1, speak=1)], "Enah: dari dalam rumah kami foto tidak pernah berubah", dialogue=1)],
"P17": [S(0, "L5", "siang", [U("usman-marah", 620, speak=1), R("ratih-cemas", 1280, flip=1)], "Usman mengambil ponsel, menghapus gambar: jangan ikut campur", dialogue=1),
        S(0.55, "L4", "gelap", [E("obj-tirai", 1100, 780, 960, sway=1)], "tirai ruang tengah tidak pernah dibuka lagi")],
"P18": [S(0, "L13", "gelap", [E("obj-tirai", 1180, 780, 960, move=(60, 0), sway=1)], "celah tirai: cahaya lampu bergerak di ruang kosong", flicker=1),
        S(0.55, "L3", "gelap", [R("ratih-cemas", 760)], "Ratih mengintai dari dapur gelap")],
"P19": [S(0, "L5", "siang", [EN("enah-lemas", 700, 600, speak=1), E("pembeli-1", 1300, 660, 1000, flip=1)], "Enah lemas tiap Jumat, tetap melayani sambil tersenyum", dialogue=1),
        S(0.55, "L5", "sore", [E("obj-kalender", 960, 620, 1000, glow=1)], "kalender berganti Jumat ke Senin")],
"P20": [S(0, "L13", "gelap", [E("obj-tirai", 1180, 780, 960, move=(90, 0))], "Jumat ketiga: celah tirai terbuka lebih lebar, hening"),
        S(0.55, "L4", "gelap", [E("pocong-belakang", 760, 860, 1000), FOTO("belakang", 1380, 500, 880)], "KILASAN: pocong membelakangi jendela menghadap foto", hold=1)],
"P21": [S(0, "L4", "gelap", [E("obj-kursi", 780, 560, 1000), FOTO("belakang", 1350, 520, 890)], "kursi bergeser menghadap foto"),
        S(0.55, "L3", "gelap", [R("ratih-cemas", 760, tremble=1)], "Ratih menahan napas, sosok sudah tidak ada")],
"P22": [S(0, "L9", "pagi", [EN("enah-berdiri", 650, speak=1), R("ratih-berdiri", 1280, flip=1)], "Enah bercerita mimpi ayah mertua di ambang pintu", dialogue=1),
        S(0.55, "L9", "pagi", [EN("enah-lemas", 700, 600, speak=1), R("ratih-cemas", 1280, flip=1)], "memanggil namanya berulang dari luar rumah", dialogue=1)],
"P23": [S(0, "L8", "sore", [R("ratih-berdiri", 560, speak=1), U("usman-berdiri", 1150, flip=1), EN("enah-lemas", 1560, 560, flip=1)], "Ratih usul foto dibalik menghadap dinding", dialogue=1),
        S(0.55, "L8", "sore", [R("ratih-cemas", 620), U("usman-marah", 1280, flip=1, speak=1)], "Usman menolak: utang warung belum lunas", dialogue=1)],
"P24": [S(0, "L13", "gelap", [FOTO("tengah", 1200, 600, 900)], "Jumat keempat: sosok pindah ke barisan tengah, lebih besar"),
        S(0.55, "L4", "gelap", [FOTO("tengah", 960, 780, 970)], "semua wajah di foto menoleh ke arahnya")],
"P25": [S(0, "L7", "gelap", [R("ratih-telinga-dinding", 820)], "Ratih menempelkan telinga ke dinding bersama"),
        S(0.55, "L4", "gelap", [U("usman-berdoa", 800, 580), FOTO("tengah", 1400, 480, 880, alpha=0.85)], "Usman memohon sendiri di ruang tengah")],
"P26": [S(0, "L7", "gelap", [R("ratih-duduk-lutut", 860, 540)], "langkah berhenti tepat di sisi tempat tidur"),
        S(0.55, "L7", "padam", [R("ratih-duduk-lutut", 860, 540, alpha=0.9)], "hening sangat lama sampai fajar")],
"P27": [S(0, "L7", "malam", [R("ratih-berdiri", 720), E("obj-radio", 1320, 420, 1000, glow=1, sway=1)], "tidur lampu menyala, radio berbunyi pelan"),
        S(0.55, "L8", "gelap", [], "gang sempit gelap, ada yang menunggu")],
"P28": [S(0, "L3", "gelap", [R("ratih-cemas", 800, tremble=1)], "Jumat kelima: suara Enah memanggil dari balik dinding, hening sebelum"),
        S(0.55, "L2", "gelap", [], "rumah sebelah gelap kosong, Enah belum pulang berobat")],
"P29": [S(0, "L3", "gelap", [R("ratih-duduk-lutut", 860, 540)], "Ratih tidak menjawab, duduk memeluk lutut di dapur"),
        S(0.55, "L13", "padam", [R("ratih-duduk-lutut", 700, 520)], "cahaya jendela sebelah padam")],
"P30": [S(0, "L9", "sore", [EN("enah-serah-kunci", 650, speak=1), R("ratih-berdiri", 1280, flip=1)], "Enah menitipkan kunci: tolong balikkan foto itu", dialogue=1),
        S(0.55, "L9", "sore", [R("ratih-kunci", 960)], "Ratih menggenggam kunci titipan (pose pegang, tanpa obj-kunci)")],
"P31": [S(0, "L1", "malam", [E("obj-kunci", 960, 230, 980, glow=1)], "close-up kunci seperti menggenggam bara"),
        S(0.55, "L1", "malam", [E("obj-surat", 720, 640, 1010, glow=1), E("obj-kunci", 1330, 190, 980)], "surat: aku hanya tetangga sebelah")],
"P32": [S(0, "L8", "sore", [U("usman-marah", 620, speak=1), R("ratih-kunci", 1280, flip=1)], "Usman marah di gang: foto urusan rumahku", dialogue=1),
        S(0.55, "L9", "sore", [EN("enah-lemas", 960, 600)], "Enah menunduk di teras")],
"P33": [S(0, "L6", "senja", [E("obj-tirai", 1100, 720, 960, sway=1)], "Jumat keenam: warung tutup sebelum magrib"),
        S(0.55, "L13", "gelap", [FOTO("depan", 1180, 660, 930)], "sosok berkafan paling depan memenuhi foto")],
"P34": [S(0, "L13", "gelap", [E("obj-tirai", 1180, 780, 960, move=(120, 0))], "tirai tersibak dari dalam, tidak ada angin, hening"),
        S(0.38, "L4", "gelap", [E("pocong-depan", 1150, 920, 1180, jump=1)], "JUMPSCARE1 parsial di balik jendela menghadap dapur Ratih")],
"P35": [S(0, "L3", "gelap", [R("ratih-jatuh-duduk", 860, 540)], "Ratih menjerit jatuh terduduk di lantai dapur"),
        S(0.55, "L13", "padam", [E("obj-tirai", 1180, 780, 960)], "jendela sebelah gelap, tirai tertutup rapat")],
"P36": [S(0, "L3", "gelap", [R("ratih-kunci", 860, tremble=1)], "tidak tidur sampai pagi, memegang kunci gemetar"),
        S(0.55, "L3", "pagi", [R("ratih-cemas", 800)], "fajar perlahan di jendela dapur, pintu tidak pernah terbuka")],
"P37": [S(0, "L6", "pagi", [E("obj-tirai", 1100, 640, 900, sway=1)], "warung tutup tirai separuh turun, Enah meninggal (tanpa mayat)"),
        S(0.55, "L7", "pagi", [R("ratih-telinga-dinding", 820)], "tangis Usman dari balik dinding")],
"P38": [S(0, "L12", "siang", [R("ratih-cemas", 560), E("pelayat-1", 1050, 660, 1000), E("pelayat-2", 1450, 660, 1000, flip=1)], "Ratih melayat, kunci di saku"),
        S(0.55, "L12", "siang", [R("ratih-berdiri", 700), FOTO("normal", 1350, 560, 900)], "dari dalam foto tampak biasa saja")],
"P39": [S(0, "L12", "siang", [FOTO("normal", 960, 760, 960)], "close-up foto normal dari dalam: semua tersenyum"),
        S(0.55, "L12", "siang", [R("ratih-cemas", 650), FOTO("normal", 1330, 540, 900)], "kursi (BG L12) masih menghadap foto")],
"P40": [S(0, "L12", "siang", [U("usman-duduk-lantai", 700, 560, speak=1), R("ratih-cemas", 1300, flip=1)], "PENGAKUAN: Usman duduk di lantai menangis, hening sebelum", dialogue=1),
        S(0.55, "L12", "siang", [U("usman-duduk-lantai", 900, 580, speak=1)], "malu dipandang rendah keluarga besar")],
"P41": [S(0, "L4", "sore", [E("usman-muda-pasang", 860, 690, 1000)], "kilasan: peringatan sejak awal soal foto menghadap pintu"),
        S(0.55, "L4", "gelap", [FOTO("normal", 960, 700, 940)], "yang datang menagih bukan rezeki")],
"P42": [S(0, "L5", "siang", [U("usman-berdiri", 600), E("pembeli-1", 1100, 660, 1000, flip=1), E("pembeli-2", 1500, 660, 1000, flip=1)], "dua sisi: warung laris dari sisi Usman"),
        S(0.55, "L13", "gelap", [FOTO("depan", 1180, 620, 920)], "dari sisi Ratih tagihan berjalan selangkah demi selangkah")],
"P43": [S(0, "L12", "siang", [R("ratih-ponsel", 620, speak=1), U("usman-menunduk", 1280, flip=1)], "salinan gambar ponsel ditunjukkan ke Usman", dialogue=1),
        S(0.55, "L12", "siang", [U("usman-menunduk", 960, speak=1)], "Usman menunduk, tidak membantah lagi")],
"P44": [S(0, "L1", "malam", [E("obj-kalender", 960, 640, 1000, glow=1)], "Jumat ketujuh tinggal enam hari, selangkah dari pintu"),
        S(0.55, "L9", "sore", [U("usman-duduk-lantai", 900, 560)], "Usman menyerah duduk pasrah di teras")],
"P45": [S(0, "L7", "malam", [R("ratih-kunci", 860)], "kunci titipan masih di saku, pesan Enah terngiang"),
        S(0.55, "L7", "malam", [E("obj-koper", 960, 540, 1000)], "koper terbuka lalu ditutup lagi, tidak jadi pindah")],
"P46": [S(0, "L1", "malam", [E("obj-surat", 960, 700, 1010, glow=1)], "surat: aku memilih tinggal"),
        S(0.55, "L7", "gelap", [R("ratih-cemas", 820)], "menatap dinding bersama rumah sebelah")],
"P47": [S(0, "L5", "sore", [U("usman-berdiri", 650), R("ratih-berdiri", 1280, flip=1, speak=1)], "enam hari menemani membuka warung seadanya", dialogue=1),
        S(0.55, "L13", "gelap", [FOTO("depan", 1300, 620, 920)], "sosok makin dekat ke tepi bingkai")],
"P48": [S(0, "L4", "gelap", [FOTO("depan", 960, 780, 970)], "hari keenam: tidak ada lagi yang tersenyum di foto"),
        S(0.55, "L4", "padam", [FOTO("depan", 960, 840, 990)], "sosok membelakangi mereka di barisan depan")],
"P49": [S(0, "L9", "malam", [R("ratih-kunci", 620), U("usman-berdoa", 1300, 580, flip=1, speak=1)], "Jumat ketujuh: Ratih masuk dengan kunci, Usman berdoa di teras", dialogue=1),
        S(0.55, "L4", "malam", [FOTO("normal", 960, 700, 940)], "di dalam foto tampak biasa, semua tersenyum")],
"P50": [S(0, "L4", "malam", [FOTO("normal", 960, 720, 940)], "dua sisi: dari dalam tidak ada yang salah"),
        S(0.55, "L13", "gelap", [FOTO("depan", 1180, 640, 930)], "dari jendela dapur tagihan berjalan menuju pintu")],
"P51": [S(0, "L4", "gelap", [R("ratih-cemas", 860)], "Ratih mematikan lampu, berdiri lama dalam gelap"),
        S(0.55, "L4", "padam", [R("ratih-cemas", 860, tremble=1)], "langkah melompat berhenti di balik daun pintu, hening", flicker=1)],
"P52": [S(0, "L4", "padam", [], "pintu depan terbuka sendiri sangat perlahan (engsel)"),
        S(0.45, "L4", "gelap", [E("pocong-depan", 960, 860, 1000)], "PENAMPAKAN PENUH tahan di ambang pintu, tidak bergerak", hold=1)],
"P53": [S(0, "L4", "gelap", [R("ratih-cemas", 800)], "Ratih berbalik hendak membalik foto"),
        S(0.38, "L4", "gelap", [R("ratih-cemas", 700, tremble=1), E("pocong-depan", 1280, 860, 1000, flip=1, jump=1)], "JUMPSCARE2 pocong tepat di belakang, sentuhan dingin di pergelangan")],
"P54": [S(0, "L4", "gelap", [R("ratih-balik-foto", 900)], "Ratih menarik bingkai membaliknya (pose pegang, tanpa obj-foto)"),
        S(0.55, "L4", "padam", [E("obj-foto-balik", 960, 700, 940, glow=1)], "foto menghadap dinding, DENTUM, lampu teras padam", flicker=1)],
"P55": [S(0, "L4", "malam", [E("obj-foto-balik", 960, 680, 940)], "ambang pintu kosong, foto tetap menghadap dinding"),
        S(0.55, "L9", "malam", [U("usman-duduk-lantai", 900, 560)], "Usman terduduk menangis di teras, rumah sunyi")],
"P56": [S(0, "L5", "pagi", [U("usman-berdiri", 650, speak=1), R("ratih-berdiri", 1280, flip=1)], "warung ditutup selamanya, utang dilunasi", dialogue=1),
        S(0.55, "L6", "pagi", [], "warung kosong pagi hari")],
"P57": [S(0, "L10", "pagi", [E("obj-foto-balik", 960, 620, 1000)], "bingkai foto dibakar di halaman belakang, asap naik lurus", smoke=1),
        S(0.55, "L8", "pagi", [R("ratih-cemas", 760)], "Ratih menyaksikan dari gang sempit", smoke=1)],
"P58": [S(0, "L2", "malam", [E("obj-tirai", 1350, 640, 920, sway=1)], "rumah sebelah kosong bertahun-tahun"),
        S(0.55, "L9", "malam", [E("obj-tirai", 1100, 760, 960)], "tirai ruang tengah selalu tertutup rapat malam Jumat")],
"P59": [S(0, "L11", "malam", [R("ratih-berdiri", 700), E("obj-amplop", 1320, 480, 1000)], "kontrakan baru: amplop berisi salinan foto"),
        S(0.55, "L11", "malam", [R("ratih-koper", 900, walk=1)], "Ratih pindah tidak lama setelahnya")],
"P60": [S(0, "L11", "malam", [R("ratih-berdiri", 860)], "tidak pernah memasang foto menghadap pintu"),
        S(0.55, "L11", "gelap", [E("obj-tirai", 1100, 760, 960, sway=1)], "tirai ditutup lebih awal tiap malam Jumat")],
"P61": [S(0, "L11", "malam", [E("obj-amplop", 760, 520, 1000), E("obj-kunci", 1300, 190, 980, glow=1)], "amplop cokelat di laci, kunci titipan di sampingnya"),
        S(0.55, "L11", "gelap", [E("obj-amplop", 960, 600, 1000, glow=1)], "tidak berani membuang salinan itu")],
"P62": [S(0, "L1", "malam", [E("obj-surat", 720, 640, 1010, glow=1), FOTO("belakang", 1330, 500, 950, alpha=0.85)], "surat + salinan foto sampai ke meja host"),
        S(0.55, "L1", "malam", [E("obj-surat", 960, 700, 1010, glow=1)], "pesan halaman terakhir: jangan pura-pura tidak tahu")],
"P63": [S(0, "L1", "gelap", [E("obj-surat", 960, 720, 1010, glow=1)], "surat: salinan ikut berubah tiap malam Jumat"),
        S(0.55, "L1", "gelap", [FOTO("belakang", 960, 680, 950)], "salinan mulai ter-highlight")],
"P64": [S(0, "L1", "gelap", [FOTO("twist", 960, 720, 960)], "TWIST: Ratih kini di barisan belakang salinan foto, hening", pushin=0.10),
        S(0.55, "L1", "gelap", [FOTO("twist", 960, 800, 980)], "tersenyum kaku menghadap pintu rumah barunya")],
"P65": [S(0, "L1", "gelap", [FOTO("twist", 960, 820, 990)], "TWIST pocong di samping Ratih dalam foto, selangkah lebih dekat"),
        S(0.55, "L1", "padam", [FOTO("twist", 960, 760, 970, alpha=0.9)], "separuh tertutup bayangan bingkai, hening")],
"P66": [S(0, "L1", "malam", [E("obj-surat", 960, 700, 1010, glow=1)], "surat terakhir: akan membaliknya malam itu juga"),
        S(0.55, "L11", "gelap", [R("ratih-cemas", 700), E("obj-tirai", 1300, 700, 950)], "kontrakan baru malam Jumat, tirai tertutup")],
"P67": [S(0, "L1", "gelap", [FOTO("twist", 960, 700, 950, alpha=0.85)], "moral: foto mulai memasukkan wajah kita"),
        S(0.55, "L1", "padam", [FOTO("twist", 960, 780, 970)], "wajah Ratih di barisan belakang ter-highlight pelan")],
"P68": [S(0, "L2", "malam", [], "CTA: dua kontrakan berdempetan di latar gelap"),
        S(0.55, "L1", "gelap", [E("obj-amplop", 720, 520, 1000), E("obj-foto-balik", 1320, 540, 960)], "salinan terbalik di amplop menghadap dinding, cut tail black fade", fadeout=2.5)],
}
# SFX beat per chunk (peta-sinkron; audio worker yg mix, renderer catat saja)
SFX = {"C0": "serangga malam dipotong, tirai tertutup (gong momen)",
 "P10": "serangga malam + dengung lampu remang", "P14": "langkah melompat di balik dinding",
 "P15": "kamera ponsel 2008", "P20": "HENING sebelum kilasan", "P21": "gesekan kursi pelan",
 "P26": "HENING panjang langkah berhenti", "P28": "HENING sebelum panggilan nama",
 "P34": "HENING + JUMPSCARE1", "P37": "tangis balik dinding, warung tutup",
 "P40": "HENING sebelum pengakuan", "P51": "HENING + langkah berhenti di balik pintu",
 "P52": "engsel pintu terbuka perlahan", "P53": "JUMPSCARE2 disentuh",
 "P54": "DENTUM 1x + lampu teras padam + langkah menjauh",
 "P57": "api membakar bingkai", "P64": "HENING sebelum twist", "P65": "HENING twist pocong"}

def contract_sprites():
    p = HERE / "KONTRAK-ASET.md"
    if p.exists():
        txt = p.read_text()
        found = {s for s in CONTRACT_SPRITES if s in txt}
        if len(found) >= 30: return found
    return CONTRACT_SPRITES

def validate_plan():
    errs, warns = [], []
    contract = contract_sprites()
    labels = [f"P{i:02d}" for i in range(1, 69)]
    if sorted(k for k in PLAN if k != "C0") != labels:
        errs.append(f"chunk PLAN != P01-P68: {sorted(PLAN)}")
    if "C0" not in PLAN: errs.append("C0 cold open hilang")
    push, jumps = [], []
    foto_first = {}
    for lab in ["C0"] + labels:
        shots = PLAN.get(lab, [])
        if lab != "C0" and len(shots) != 2:
            errs.append(f"{lab}: {len(shots)} shot (wajib 2)")
        for si, sh in enumerate(shots):
            if sh["bg"] not in BGF: errs.append(f"{lab}#{si} BG {sh['bg']} di luar L1-L13")
            if sh["grade"] not in GRADES: errs.append(f"{lab}#{si} grade {sh['grade']}")
            if sh["opts"].get("pushin"): push.append(lab)
            names = [e["name"] for e in sh["els"]]
            for n in names:
                if n not in contract: errs.append(f"{lab}#{si} sprite {n} tidak di kontrak")
            if len(names) != len(set(names)):
                errs.append(f"{lab}#{si} objek dobel {names}")
            foto = [n for n in names if n.startswith("obj-foto-")]
            if len(foto) > 1: errs.append(f"{lab}#{si} foto dobel {foto}")
            if foto and (set(names) & POSE_PEGANG_FOTO):
                errs.append(f"{lab}#{si} foto + pose pegang foto {names}")
            for n in foto:
                foto_first.setdefault(n, lab)
            chars = [e for e in sh["els"] if not e["name"].startswith("obj-")]
            for e in chars:
                # pengecualian P34: pocong parsial separuh badan, bawah terpotong bingkai jendela/frame
                if lab == "P34" and e["name"] == "pocong-depan":
                    if e.get("jump"): jumps.append(lab)
                    continue
                if e["fy"] != 1000: errs.append(f"{lab}#{si} {e['name']} feet_y={e['fy']} !=1000")
                fam = e["name"].split("-")[0]
                if e["name"] == "pocong-parsial" and e["h"] != 760:
                    errs.append(f"{lab} pocong parsial h={e['h']} !=760")
                elif e["name"] not in SITTING and e["name"] != "pocong-parsial" and fam in CANON_H and e["h"] != CANON_H[fam]:
                    errs.append(f"{lab}#{si} {e['name']} h={e['h']} != kanonik {CANON_H[fam]}")
                if e.get("jump"): jumps.append(lab)
            if sh["opts"].get("dialogue"):
                cs = sorted(chars, key=lambda e: e["cx"])
                if len(cs) < 2: errs.append(f"{lab}#{si} dialogue <2 tokoh")
                elif cs[0].get("flip") or not cs[-1].get("flip"):
                    errs.append(f"{lab}#{si} facing dialog: kiri flip={cs[0].get('flip')} kanan flip={cs[-1].get('flip')} (wajib kiri hadap kanan, kanan flip hadap kiri)")
                if not any(e.get("speak") for e in cs):
                    warns.append(f"{lab}#{si} dialogue tanpa speak bob")
    if push != ["P13", "P64"]: errs.append(f"push-in {push} != [P13,P64] maks 2x")
    if jumps != ["P34", "P53"]: errs.append(f"jump scale {jumps} != [P34,P53]")
    expect_first = {"obj-foto-belakang": "C0", "obj-foto-tengah": "P24",
                    "obj-foto-depan": "P33", "obj-foto-twist": "P64"}
    for k, v in expect_first.items():
        if foto_first.get(k) != v:
            errs.append(f"{k} pertama {foto_first.get(k)} != {v}")
    # tahap foto tidak mundur setelah maju (kecuali normal/balik/belakang-salinan P62-63)
    stage = {"obj-foto-normal": 0, "obj-foto-belakang": 1, "obj-foto-tengah": 2,
             "obj-foto-depan": 3, "obj-foto-twist": 4}
    for lab in labels:
        n = int(lab[1:])
        for sh in PLAN[lab]:
            for e in sh["els"]:
                if e["name"] in stage:
                    s = stage[e["name"]]
                    if s == 1 and n < 13: errs.append(f"{lab} foto belakang sebelum P13")
                    if s == 2 and not (24 <= n <= 32): errs.append(f"{lab} foto tengah di luar P24-P32")
                    if s == 3 and n < 33: errs.append(f"{lab} foto depan sebelum P33")
                    if s == 4 and n < 64: errs.append(f"{lab} foto twist sebelum P64")
    return errs, warns

# ---- timings/subtitles: dukung format Day03 & Day05, lazy load ----
_T = None
def load_timing():
    global _T
    if _T: return _T
    chunks, anchors, cold, total = {}, {}, 6.0, None
    for cand in (HERE / "timings.json", HERE / "audio" / "timings.json"):
        if cand.exists():
            t = json.load(open(cand)); cold = float(t.get("cold_open", 6.0))
            total = float(t["total"]); anchors = dict(t.get("anchors", {}))
            for c in t["chunks"]:
                chunks[c["label"]] = (float(c.get("cursor_before", c["start"]) + c.get("insert_before", 0)),
                                      float(c["end"]) + float(c.get("hold_after", 0)))
            break
    else:
        tf, al = HERE / "audio" / "timing-final.json", HERE / "audio" / "alignment.json"
        if tf.exists() and al.exists():  # format Day05
            t = json.load(open(tf)); a = json.load(open(al))
            total = float(t.get("total_durasi_s") or t.get("total_s") or t["total_durasi"])
            co = t.get("cold_open"); cold = float(co["end"] if isinstance(co, dict) else t.get("cold_open_s", 6.0))
            for k in ("jumpscare1", "jumpscare2", "dentum"):
                if k in t: anchors[k] = float(t[k]["t"] if isinstance(t[k], dict) else t[k])
            for c in (a.get("chunk") or a.get("chunks")):
                lab = c.get("label") or c.get("id")
                if lab.startswith("C") and lab != "C0": lab = f"P{int(lab[1:])-1:02d}"
                chunks[lab] = (float(c.get("episode_start", c.get("t_start"))),
                               float(c.get("episode_end", c.get("t_end"))))
    if not chunks:
        raise SystemExit("timings belum ada (timings.json / audio/timing-final.json+alignment.json) — jalankan --validate-plan dulu")
    subs = []
    for cand in (HERE / "subtitles.json", HERE / "audio" / "subtitles.json",
                 HERE / "audio" / "subtitle-units.json"):
        if cand.exists():
            d = json.load(open(cand))
            subs = d.get("units") or d.get("unit") if isinstance(d, dict) else d
            subs = [{"start": float(u.get("start", u.get("t_start"))),
                     "end": float(u.get("end", u.get("t_end"))),
                     "lines": u["lines"][:2]} for u in subs]
            break
    if total is None: total = max(e for _, e in chunks.values()) + 4.0
    _T = {"chunks": chunks, "anchors": anchors, "cold_open": cold,
          "total": total, "subs": subs}
    return _T

def shot_at(t):
    T = load_timing()
    if t < T["cold_open"]:
        shots = PLAN["C0"]; frac = t / max(0.01, T["cold_open"])
        cur, start = shots[0], 0.0
        for s in shots:
            if frac >= s["frac"]: cur, start = s, s["frac"] * T["cold_open"]
        return "C0", cur, start, frac
    labels = [f"P{i:02d}" for i in range(1, 69)]
    for i, lab in enumerate(labels):
        if lab not in T["chunks"]: continue
        s, e = T["chunks"][lab]
        nxt = T["chunks"][labels[i + 1]][0] if i + 1 < len(labels) and labels[i + 1] in T["chunks"] else T["total"]
        end = max(e, min(nxt, T["total"])) if i + 1 < len(labels) else T["total"]
        if s <= t < end or (lab == labels[-1] and t >= s):
            frac = (t - s) / max(0.1, end - s); shots = PLAN[lab]; cur = shots[0]; start = s
            for sh in shots:
                if frac >= sh["frac"]: cur, start = sh, s + sh["frac"] * (end - s)
            # sub-shot <=8dtk: shot panjang non-hold digeser zoom ringan per 7dtk
            sub = 0
            shot_end = end
            idx = shots.index(cur)
            if idx + 1 < len(shots): shot_end = s + shots[idx + 1]["frac"] * (end - s)
            if not cur["opts"].get("hold") and shot_end - start > 8.5:
                sub = int((t - start) // 7.0)
            return lab, cur, start, frac, sub
    lab = labels[-1]
    return lab, PLAN[lab][-1], T["chunks"].get(lab, (0, T["total"]))[0], 1.0, 0

_cache = {}
def bg_img(name, grade):
    key = (name, grade)
    if key in _cache: return _cache[key]
    p = None
    for d in (HERE / "bg", HERE / "referensi" / "lokasi"):
        for ext in ("jpg", "png", "jpeg", "webp"):
            q = d / f"{BGF[name]}.{ext}"
            if q.exists(): p = q; break
        if p: break
    if p is None: raise SystemExit(f"BG {name} ({BGF[name]}.jpg) belum ada di bg/")
    im = Image.open(p).convert("RGB")
    if im.size != (W, H):
        tw, th = im.width, int(im.width * 9 / 16)
        if th <= im.height:
            y0 = min(im.height - th, int((im.height - th) * 0.62))
            im = im.crop((0, y0, tw, y0 + th))
        im = im.resize((W, H), Image.LANCZOS)
    b, tint = GRADES[grade]
    a = np.asarray(im).astype(np.float32) * b * np.array(tint)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    _cache[key] = im; return im

def spr(name, h, flip=False):
    key = (name, h, flip)
    if key in _cache: return _cache[key]
    p = HERE / "sprites" / f"{name}.png"
    use_flip = flip
    if flip and (HERE / "sprites" / f"{name}-flip.png").exists():
        p = HERE / "sprites" / f"{name}-flip.png"; use_flip = False
    if not p.exists(): raise SystemExit(f"sprite {p} belum ada")
    im = Image.open(p).convert("RGBA")
    if use_flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    w = max(1, int(im.width * h / im.height))
    im = im.resize((w, h), Image.LANCZOS)
    _cache[key] = im; return im

_fog = None; _vig = None; _noise = None; _font = None
def apply_fog(frame, t, strength=0.5):
    global _fog
    if _fog is None:
        plates = []
        for seed, alpha in ((7, 0.30), (13, 0.22)):
            rng = np.random.RandomState(seed)
            small = rng.rand(36, 64).astype(np.float32)
            im = Image.fromarray((small * 255).astype(np.uint8)).resize((W, 420), Image.BICUBIC)
            im = im.filter(ImageFilter.GaussianBlur(40))
            a = (np.array(im).astype(np.float32) / 255.0) ** 2 * alpha
            arr = np.zeros((420, W, 4), dtype=np.uint8)
            arr[..., 0], arr[..., 1], arr[..., 2] = 168, 186, 196
            arr[..., 3] = (a * 255).astype(np.uint8)
            p = Image.fromarray(arr, "RGBA")
            wide = Image.new("RGBA", (2 * W, 420), (0, 0, 0, 0))
            wide.alpha_composite(p, (0, 0)); wide.alpha_composite(p, (W, 0))
            plates.append(wide)
        _fog = plates
    global _fog_scaled
    try: scaled = _fog_scaled
    except NameError: scaled = _fog_scaled = {}
    sk = round(strength, 2)
    if sk not in scaled:
        scaled[sk] = [w if sk == 1.0 else
                      (lambda q: (q.putalpha(q.getchannel("A").point(
                          lambda v: int(v * sk))), q)[1])(w.copy()) for w in _fog]
    for k, wide in enumerate(scaled[sk]):
        dx = int((t * (9 if k == 0 else -6) + k * 700) % W)
        frame.alpha_composite(wide.crop((dx, 0, dx + W, 420)), (0, H - 420 + k * 40))
    return frame

def font():
    global _font
    if _font is None:
        for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                  str(HERE / "DejaVuSans-Bold.ttf")):
            try: _font = ImageFont.truetype(p, 33); break
            except Exception: pass
    return _font

def draw_subtitle(im, t):
    for u in load_timing()["subs"]:
        if u["start"] <= t < u["end"]:
            d = ImageDraw.Draw(im); f = font(); lh = 42
            y = H - 70 - lh * len(u["lines"])
            for ln in u["lines"]:
                w = d.textlength(ln, font=f)
                d.text(((W - w) / 2, y), ln, font=f, fill=(255, 255, 255),
                       stroke_width=2, stroke_fill=(0, 0, 0))
                y += lh
            break

def frame(t):
    T = load_timing(); total, cold = T["total"], T["cold_open"]
    jumps = [T["anchors"][k] for k in ("jumpscare1", "jumpscare2") if k in T["anchors"]]
    lab, shot, start, frac, sub = (shot_at(t) + (0,))[:5] if t < cold else shot_at(t)
    bg, grade, els, opts = shot["bg"], shot["grade"], shot["els"], shot["opts"]
    im = bg_img(bg, grade).copy()
    # ambient: cahaya jendela/lampu pulse + flicker lampu
    pulse = 1.0 + 0.02 * math.sin(t * 0.7)
    if opts.get("flicker"):
        pulse *= 0.72 + 0.28 * (1 if math.sin(t * 23) > -0.2 else 0.25) * (0.85 + 0.15 * math.sin(t * 7.3))
    if abs(pulse - 1) > 0.003:  # LUT terkuantisasi, hindari float full-frame
        lut = _cache.setdefault(("lut", round(pulse, 2)),
                                [min(255, int(i * round(pulse, 2))) for i in range(256)] * 3)
        im = im.point(lut)
    d = ImageDraw.Draw(im, "RGBA")
    # glow cahaya jendela pulse (posisi jendela sebelah / warung)
    if bg in ("L2", "L6", "L13", "L4"):
        gx, gy = (1350, 420) if bg in ("L2", "L13") else (960, 360)
        r = int((300 + 30 * math.sin(2 * math.pi * t / 2.8)) / 30) * 30
        gk = ("winglow", r)
        if gk not in _cache:
            g = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
            gd.ellipse([0, 0, r * 2, r * 2], fill=(255, 196, 110, 26))
            _cache[gk] = g.filter(ImageFilter.GaussianBlur(60))
        g = _cache[gk]; im.paste(g, (gx - r, gy - r), g)
        d = ImageDraw.Draw(im, "RGBA")
    jump_scale = 1.0
    for jt in jumps:  # scale-jump HANYA di anchor jumpscare
        if jt <= t < jt + 0.55: jump_scale = 1.0 + 0.45 * math.exp(-(t - jt) * 7)
    shot_frac = frac
    for e in els:
        name, cx, h, fy = e["name"], e["cx"], e["h"], e["fy"]
        hh = int(h * (jump_scale if e.get("jump") else 1.0))
        bob = sway = 0
        if e.get("speak"): bob = int(4 * math.sin(t * 6.0) + 2 * math.sin(t * 11.0))
        if e.get("sway"): sway = int(5 * math.sin(t * 1.6 + cx))  # tirai/radio goyang
        if e.get("walk"): sway = int(26 * math.sin(t * 1.1)); bob = int(abs(6 * math.sin(t * 4.4)))
        if e.get("tremble"): sway += int(2.2 * math.sin(t * 11)); bob += int(1.6 * math.cos(t * 13))
        if name.startswith("pocong"): bob += int(2 * math.sin(t * 0.9 + cx))
        if e.get("move"):
            u = min(1.0, max(0.0, (t - start) / 3.0)); u = u * u * (3 - 2 * u)
            sway += int(e["move"][0] * u); bob += int(e["move"][1] * u)
        s = spr(name, hh, flip=bool(e.get("flip")))
        if e.get("tilt"): s = s.rotate(e["tilt"], expand=True, resample=Image.BICUBIC)
        if e.get("alpha", 1) < 1:
            s = s.copy(); s.putalpha(s.split()[3].point(lambda v: int(v * e["alpha"])))
        x, y = int(cx + sway - s.width / 2), int(fy - hh + bob)
        if fy <= 1030 and not name.startswith("obj-"):
            d.ellipse([cx - s.width * 0.32, fy - 16, cx + s.width * 0.32, fy + 14], fill=(0, 0, 0, 70))
        if e.get("glow"):  # glow foto/objek bernama berdenyut
            lvl = int(2 + 2 * math.sin(t * 2.2))  # 0..4
            gk = ("glow", s.width, s.height, lvl)
            if gk not in _cache:
                g = Image.new("RGBA", (s.width + 140, s.height + 140), (0, 0, 0, 0))
                gd = ImageDraw.Draw(g)
                gd.ellipse([10, 10, g.width - 10, g.height - 10],
                           fill=(255, 196, 110, int((50 + lvl * 20) * 0.32)))
                _cache[gk] = g.filter(ImageFilter.GaussianBlur(40))
            g = _cache[gk]; im.paste(g, (x - 70, y - 70), g)
        im.paste(s, (x, y), s)
        d = ImageDraw.Draw(im, "RGBA")
    if opts.get("smoke"):  # asap api P57 naik lurus
        for k in range(4):
            ph = (t * 0.22 + k / 4) % 1.0
            x = 960 + math.sin(t * 1.3 + k * 2.1) * 16 * (0.4 + ph)
            y = 640 - ph * 420; r = 26 + ph * 90
            d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=(215, 218, 220, int(64 * (1 - ph))))
    rgba = im.convert("RGBA")
    fog_s = 0.55 if grade in ("gelap", "padam", "malam") else 0.2
    rgba = apply_fog(rgba, t, fog_s)
    im = rgba.convert("RGB")
    # kamera: statis default; push-in pelan hanya P13/P64; sub-shot zoom ringan
    z = 1.0
    if opts.get("pushin"): z = 1.0 + opts["pushin"] * min(1, frac * 1.6)
    elif sub % 2 == 1: z = 1.10
    if z > 1.001:
        nw, nh = int(W * z), int(H * z)
        im = im.resize((nw, nh), Image.LANCZOS).crop(((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))
    for jt in jumps:  # flash HANYA anchor jumpscare
        if jt <= t < jt + 0.16:
            a = int(200 * (1 - (t - jt) / 0.16))
            im = Image.blend(im, Image.new("RGB", (W, H), (255, 244, 220)), a / 255 * 0.8)
    # noise halus + vignette
    global _vig, _noise
    if _vig is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        dd = np.sqrt(((xx - W / 2) / (W * 0.72)) ** 2 + ((yy - H / 2) / (H * 0.72)) ** 2)
        va = (0.34 * np.clip(dd - 0.55, 0, 1) ** 1.5 * 255).astype(np.uint8)
        _vig = Image.fromarray(np.dstack([np.zeros((H, W, 3), np.uint8), va]), "RGBA")
        rng = np.random.RandomState(3); _noise = []
        for _ in range(6):
            n = rng.randint(0, 255, (H // 2, W // 2)).astype(np.uint8)
            tile = Image.fromarray(np.dstack([n, n, n,
                np.full((H // 2, W // 2), 9, np.uint8)]), "RGBA").resize((W, H), Image.NEAREST)
            _noise.append(tile)
    rgba2 = im.convert("RGBA")
    rgba2.alpha_composite(_vig)               # vignette overlay hitam
    rgba2.alpha_composite(_noise[int(t * FPS) % 6])  # noise halus tile
    im = rgba2.convert("RGB")
    # black fade awal / cold-open / akhir (cut tail, tanpa hold)
    fade = 0.0
    if t < 1.2: fade = max(fade, 1 - t / 1.2)
    if cold - 1.0 <= t < cold: fade = max(fade, t - (cold - 1.0))
    if opts.get("fadeout") and lab == "P68": fade = max(fade, min(1, frac * 1.4))
    if t > total - 3.0: fade = max(fade, (t - (total - 3.0)) / 3.0)
    if fade > 0: im = Image.blend(im, Image.new("RGB", (W, H), (0, 0, 0)), min(1, fade))
    draw_subtitle(im, t)
    return im

def plan_json():
    out = {"chunks": [], "pushin": ["P13", "P64"], "jumpscare_chunks": ["P34", "P53"]}
    try:
        T = load_timing(); out["total"] = T["total"]; out["cold_open"] = T["cold_open"]
        out["anchors"] = T["anchors"]
        segs, tt = [], 0.0
        while tt < T["total"]: segs.append([round(tt, 2), round(min(T["total"], tt + 100), 2)]); tt += 100
        out["segments"] = segs
    except SystemExit:
        out["total"] = None; out["note"] = "timings belum ada"
    for lab in ["C0"] + [f"P{i:02d}" for i in range(1, 69)]:
        out["chunks"].append({"label": lab, "sfx": SFX.get(lab, "ambience kontekstual + SFX disebut narasi"),
            "shots": [{"frac": s["frac"], "bg": s["bg"], "grade": s["grade"], "note": s["note"],
                       "opts": s["opts"],
                       "els": [{k: e[k] for k in e} for e in s["els"]]} for s in PLAN[lab]]})
    return out

def write_tracing(path):
    lines = ["# TRACING BERLAPIS DAY 06 — Foto Tetangga Sebelah Berubah Tiap Malam Jumat — Cirebon 2008",
             "", "Generate dari PLAN render_day06.py (sumber sama dgn render). P=C-1, 2 shot/chunk,",
             "kamera statis default (push-in hanya P13/P64), feet_y=1000, facing: kiri hadap kanan / kanan flip.",
             "", "| Chunk | Shot | BG | Sprite/pose (cx,h,flip) | Objek | SFX beat | Cahaya | Kamera | Visual |",
             "|---|---|---|---|---|---|---|---|---|"]
    for lab in ["C0"] + [f"P{i:02d}" for i in range(1, 69)]:
        for i, s in enumerate(PLAN[lab]):
            chars = ", ".join(f"{e['name']}@{e['cx']},h{e['h']}" + (",flip" if e.get("flip") else "")
                              + (",speak" if e.get("speak") else "") + (",jump" if e.get("jump") else "")
                              for e in s["els"] if not e["name"].startswith("obj-")) or "-"
            objs = ", ".join(e["name"] for e in s["els"] if e["name"].startswith("obj-")) or "-"
            cam = "push-in pelan" if s["opts"].get("pushin") else ("hold" if s["opts"].get("hold") else "statis")
            light = s["grade"] + ("+flicker" if s["opts"].get("flicker") else "") + "+fog/glow/pulse"
            lines.append(f"| {lab} | {i+1} | {s['bg']} | {chars} | {objs} | "
                         f"{SFX.get(lab,'ambience kontekstual') if i==0 else '-'} | {light} | {cam} | {s['note']} |")
    Path(path).write_text("\n".join(lines) + "\n")
    print(f"tracing {len(lines)-7} baris -> {path}")

def render_range(t0, t1, out):
    n = int(round((t1 - t0) * FPS)); print(f"range {t0}-{t1} frames={n} -> {out}", flush=True)
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", "1280x720", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "27", "-threads", "2", "-pix_fmt", "yuv420p", str(out)],
        stdin=subprocess.PIPE)
    ts = time.time()
    try:
        for i in range(n):
            proc.stdin.write(frame(t0 + i / FPS).resize((1280,720)).tobytes())
            if i % 480 == 0: print(f" frame {i}/{n} t={t0+i/FPS:.1f} {time.time()-ts:.0f}s", flush=True)
    finally:
        proc.stdin.close(); proc.wait()
    print(f"done exit={proc.returncode} {time.time()-ts:.0f}s", flush=True)
    return proc.returncode

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--t0", type=float); ap.add_argument("--t1", type=float)
    ap.add_argument("--out"); ap.add_argument("--stills")
    ap.add_argument("--plan-json", action="store_true")
    ap.add_argument("--validate-plan", action="store_true")
    ap.add_argument("--write-tracing")
    a = ap.parse_args()
    if a.validate_plan:
        errs, warns = validate_plan()
        for w in warns: print("WARN", w)
        for e in errs: print("FAIL", e)
        nshots = sum(len(v) for v in PLAN.values())
        used = sorted({e["name"] for v in PLAN.values() for s in v for e in s["els"]})
        print(f"PLAN chunks={len(PLAN)} (C0+P01-P68) shots={nshots} sprite_dipakai={len(used)}/{len(contract_sprites())}")
        print("tidak dipakai:", sorted(contract_sprites() - set(used)))
        print("VALIDASI PLAN:", "PASS" if not errs else f"FAIL {len(errs)}")
        raise SystemExit(1 if errs else 0)
    if a.plan_json:
        print(json.dumps(plan_json(), indent=1)); return
    if a.write_tracing:
        write_tracing(a.write_tracing); return
    if a.stills:
        T = load_timing(); out = Path(a.stills); out.mkdir(parents=True, exist_ok=True)
        times = [("C0", T["cold_open"] * 0.4)]
        for i in range(1, 69):
            lab = f"P{i:02d}"; s, e = T["chunks"][lab]
            times += [(f"{lab}a", s + 0.25 * (e - s)), (f"{lab}b", s + 0.75 * (e - s))]
        for k in ("jumpscare1", "jumpscare2"):
            if k in T["anchors"]: times.append((k, T["anchors"][k] + 0.05))
        for tag, t in times:
            frame(t).resize((960, 540)).save(out / f"still-{tag}-{t:.0f}.jpg", quality=85)
        print("stills", len(times), "->", out); return
    if a.t0 is not None and a.t1 is not None and a.out:
        rc = render_range(a.t0, a.t1, a.out)
        if rc: raise SystemExit(rc)
        return
    ap.error("pakai --validate-plan | --plan-json | --write-tracing PATH | --stills DIR | --t0 --t1 --out")

if __name__ == "__main__": main()
