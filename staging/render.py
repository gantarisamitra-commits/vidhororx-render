#!/usr/bin/env python3
"""Renderer Day 06 Foto Tetangga Sebelah (Horor ID Tumbal).
Adaptasi pola Day03 (timings.json/subtitles.json, PLAN tuple, farm segments)
+ Day05 (fog plates, glow, hold/sub-shot <=8dtk, cache fase).
Kontrak: KONTRAK-ASET.md. P01-P68 = C2-C69/70 (P=C-1), + C0 cold open.
Foto: normal -> belakang P13 -> tengah P24 -> depan P33 -> twist P64/P65.
Jumpscare flash+scale-jump HANYA anchors jumpscare1/jumpscare2 timings.
Aturan visual baru (review Day03, diterapkan Day06):
  - Kamera DINAMIS halus tiap shot (push/pull/pan smoothstep, parallax
    BG 0.55x vs sprite 1.0x); statis HANYA hold kunci tercatat
    (kilasan P20, penampakan penuh P52, twist P64 sesudah push, jumpscare).
    Push-in tegas hanya P13/P64. Shot >8.5dtk: arah gerak berbalik halus
    per segmen 7dtk (ping-pong kontinu, tanpa jump-cut zoom).
  - Lampu berdenyut + spill radial hangat periode 2.5dtk di titik lampu/
    jendela per BG (LAMPS); flicker padam tetap di shot flicker.
  - Extras berpopulasi (extra-* + pembeli/pelayat) di shot konteks ramai
    siang/sore (warung/gang/teras/melayat), latar kecil h520-600 fy980-1000;
    malam sepi tetap sepi sesuai narasi.
Audit-plan koreksi review Day04 (7 poin, sebelum render penuh):
  1. Orientasi serah-terima: lengan/objek menghadap penerima (HANDOVER).
  2. Skala objek kanonik vs manusia/perabot (OBJ_MAX_H/OBJ_RATIO_MAX);
     objek besar hanya shot CLOSEUP_SHOTS tercatat tanpa tokoh seframe.
  3. Umur konsisten: usman-muda hanya kilasan P06/P41; enah-lemas &
     usman-berdoa pose berdiri penuh -> tinggi kanonik (bukan h560-600).
  4. Pasangan dialog diperapat (gap cx <=680, target ~500) satu adegan.
  5. Extras 8 tokoh berbeda + pelayat, maks 4 shot/tokoh, tidak sama
     di dua shot berurutan (validate).
  6. Dialog tetap dalam aktivitas narasi (melayani/ponsel/kunci/berdoa/
     duduk pengakuan); pose aktivitas tidak diganti berdiri polos.
  7. Penampakan utuh: P34 pocong-parsial di dalam bingkai jendela L13
     di balik tepi tirai; P20 kilasan menghadap foto dinding; P52 pocong
     di ambang pintu BG L4; twist P64 close-up tercatat.
Usage:
  --validate-plan            (tanpa aset/timings: cek PLAN vs kontrak)
  --audit-visual             (audit kamera/pose/extras/lampu terukur)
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
# extras latar (worker aset paralel; file sprites/extra-*.png + -flip)
EXTRA_SPRITES = {"extra-tetangga-sapu", "extra-ibu-warung",
                 "extra-pejalan", "extra-tetangga-jemur",
                 "extra-bapak-sepeda", "extra-ibu-belanja",
                 "extra-pemuda-motor", "extra-nenek-teras"}
CANON_H = {"ratih": 680, "usman": 690, "enah": 650, "pocong": 860,
           "pembeli": 660, "pelayat": 660}
SITTING = {"ratih-duduk-lutut", "ratih-jatuh-duduk", "usman-duduk-lantai"}
# enah-lemas/usman-berdoa = sprite berdiri penuh (bukan duduk): h kanonik,
# h560-600 lama terbaca anak/beda umur (audit poin 3).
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
"C0": [S(0, "L13", "gelap", [FOTO("belakang", 960, 420, 790)],
         "cold open: dari dapur gelap lewat celah tirai, foto belakang glow", fadein=1.2),
       S(0.55, "L13", "gelap",
         [FOTO("belakang", 960, 420, 790, alpha=0.85),
          E("obj-tirai", 620, 680, 860, move=(340, 0), sway=1)],
         "tirai menutup sendiri (geser), lalu black fade ke P01", fadeout=1.0)],
"P01": [S(0, "L2", "malam", [FOTO("normal", 1380, 380, 770)], "hook: dua kontrakan, foto sebelah highlight menghadap pintu"),
        S(0.55, "L4", "malam", [FOTO("normal", 960, 700, 930)], "foto normal menghadap pintu depan")],
"P02": [S(0, "L1", "malam", [E("obj-amplop", 700, 420, 1000), E("obj-surat", 1250, 620, 1010, glow=1)], "amplop dibuka, surat di meja bukti"),
        S(0.55, "L1", "malam", [E("obj-surat", 720, 620, 1010, glow=1), FOTO("normal", 1340, 440, 930, alpha=0.85)], "surat + salinan foto berdampingan")],
"P03": [S(0, "L7", "malam", [R("ratih-berdiri", 800)], "Ratih di kontrakan petak ujung"),
        S(0.55, "L7", "gelap", [R("ratih-cemas", 720)], "dinding bersama tanpa jarak")],
"P04": [S(0, "L8", "malam", [], "gang sempit selebar satu langkah, dua jendela berhadapan"),
        S(0.55, "L13", "gelap", [FOTO("normal", 1040, 380, 800)], "dari dapur Ratih terlihat foto ruang tengah sebelah")],
"P05": [S(0, "L5", "siang", [U("usman-berdiri", 560), EN("enah-berdiri", 940), E("pembeli-1", 1340, 660, 1000, flip=1)], "warung kelontong teras, pembeli antre di gang sepi"),
        S(0.55, "L5", "siang", [EN("enah-berdiri", 760, speak=1), E("pembeli-2", 1180, 660, 1000, flip=1)], "Enah melayani pembeli, warung mendadak laris", dialogue=1)],
"P06": [S(0, "L4", "sore", [E("usman-muda-pasang", 900, 760, 1160)], "kilasan: Usman muda memasang bingkai foto (pose pegang, tanpa obj-foto)"),
        S(0.55, "L4", "sore", [FOTO("normal", 960, 680, 930)], "foto terpasang menghadap pintu")],
"P07": [S(0, "L4", "malam", [FOTO("normal", 960, 760, 960)], "close-up foto: ayah duduk di tengah"),
        S(0.55, "L4", "malam", [EN("enah-berdiri", 720, speak=1), U("usman-berdiri", 1200, flip=1)], "Enah: foto orang mati jangan menghadap pintu", dialogue=1)],
"P08": [S(0, "L6", "malam", [U("usman-berdiri", 600), E("pembeli-1", 1040, 660, 1000, flip=1), E("pembeli-2", 1420, 660, 1000, flip=1)], "warung tidak pernah sepi"),
        S(0.55, "L4", "gelap", [EN("enah-tirai", 1100)], "Enah menutup tirai lebih awal malam Jumat (pose tirai, tanpa obj-tirai)")],
"P09": [S(0, "L1", "malam", [E("obj-surat", 960, 700, 1010, glow=1)], "surat Ratih: hitungan tujuh malam Jumat"),
        S(0.55, "L1", "gelap", [E("obj-kalender", 960, 640, 1000, glow=1)], "kalender tujuh malam Jumat ditandai")],
"P10": [S(0, "L13", "gelap", [FOTO("normal", 1040, 400, 800)], "Jumat pertama: lampu sebelah remang, ayah menoleh ke pintu", flicker=1),
        S(0.55, "L4", "gelap", [FOTO("normal", 960, 720, 940)], "wajah ayah mengarah lurus ke pintu depan", flicker=1)],
"P11": [S(0, "L5", "pagi", [R("ratih-berdiri", 700, speak=1), EN("enah-berdiri", 1200, flip=1)], "Ratih bertanya sambil membeli gula", dialogue=1),
        S(0.55, "L5", "pagi", [R("ratih-cemas", 560), EN("enah-berdiri", 980, flip=1), U("usman-berdiri", 1400, flip=1, speak=1)], "Enah heran, Usman tertawa mengira salah lihat", dialogue=1)],
"P12": [S(0, "L1", "gelap", [E("obj-surat", 960, 700, 1010, glow=1)], "kalimat tumbal dalam surat"),
        S(0.55, "L1", "gelap", [FOTO("normal", 960, 680, 950, alpha=0.8)], "cahaya menyapu barisan belakang foto")],
"P13": [S(0, "L3", "gelap", [R("ratih-cemas", 760)], "Jumat kedua: Ratih menunggu di dapur lampu padam"),
        S(0.55, "L13", "gelap", [FOTO("belakang", 1020, 480, 820)], "sosok berkafan kecil di barisan belakang", pushin=0.10)],
"P14": [S(0, "L4", "gelap", [FOTO("belakang", 960, 780, 970)], "close-up sosok: ikat kepala+kaki, wajah tertutup kain"),
        S(0.55, "L7", "gelap", [R("ratih-telinga-dinding", 820)], "langkah melompat pelan di balik dinding kamar")],
"P15": [S(0, "L3", "gelap", [R("ratih-ponsel", 860, tremble=1)], "memotret jendela, tangan gemetar (pose pegang ponsel, tanpa obj-ponsel)"),
        S(0.55, "L13", "gelap", [FOTO("belakang", 1040, 420, 800, tilt=-4)], "gambar miring di layar: sosok tetap di dalam foto")],
"P16": [S(0, "L5", "pagi", [R("ratih-ponsel", 700, speak=1), EN("enah-berdiri", 1180, flip=1)], "menunjukkan gambar ke Enah di warung", dialogue=1),
        S(0.55, "L5", "pagi", [R("ratih-ponsel", 640), EN("enah-berdiri", 1220, flip=1, speak=1)], "Enah: dari dalam rumah kami foto tidak pernah berubah", dialogue=1)],
"P17": [S(0, "L5", "siang", [U("usman-marah", 680, speak=1), R("ratih-cemas", 1220, flip=1)], "Usman mengambil ponsel, menghapus gambar: jangan ikut campur", dialogue=1),
        S(0.55, "L4", "gelap", [E("obj-tirai", 340, 760, 960, sway=1)], "tirai ruang tengah tidak pernah dibuka lagi")],
"P18": [S(0, "L13", "gelap", [E("obj-tirai", 960, 680, 860, move=(60, 0), sway=1)], "celah tirai: cahaya lampu bergerak di ruang kosong", flicker=1),
        S(0.55, "L3", "gelap", [R("ratih-cemas", 760)], "Ratih mengintai dari dapur gelap")],
"P19": [S(0, "L5", "siang", [EN("enah-lemas", 760, speak=1), E("pembeli-1", 1220, 660, 1000, flip=1)], "Enah lemas tiap Jumat, tetap melayani sambil tersenyum", dialogue=1),
        S(0.55, "L5", "sore", [E("obj-kalender", 1120, 420, 920, glow=1)], "kalender berganti Jumat ke Senin")],
"P20": [S(0, "L13", "gelap", [E("obj-tirai", 960, 680, 860, move=(90, 0))], "Jumat ketiga: celah tirai terbuka lebih lebar, hening"),
        S(0.55, "L4", "gelap", [E("pocong-belakang", 720, 860, 1000), FOTO("belakang", 1330, 400, 770)], "KILASAN: pocong membelakangi jendela menghadap foto", hold=1)],
"P21": [S(0, "L4", "gelap", [E("obj-kursi", 720, 380, 1000), FOTO("belakang", 1320, 400, 770)], "kursi bergeser menghadap foto"),
        S(0.55, "L3", "gelap", [R("ratih-cemas", 760, tremble=1)], "Ratih menahan napas, sosok sudah tidak ada")],
"P22": [S(0, "L9", "pagi", [EN("enah-berdiri", 720, speak=1), R("ratih-berdiri", 1200, flip=1)], "Enah bercerita mimpi ayah mertua di ambang pintu", dialogue=1),
        S(0.55, "L9", "pagi", [EN("enah-lemas", 740, speak=1), R("ratih-cemas", 1200, flip=1)], "memanggil namanya berulang dari luar rumah", dialogue=1)],
"P23": [S(0, "L8", "sore", [R("ratih-berdiri", 600, speak=1), U("usman-berdiri", 1120, flip=1), EN("enah-lemas", 1520, flip=1)], "Ratih usul foto dibalik menghadap dinding", dialogue=1),
        S(0.55, "L8", "sore", [R("ratih-cemas", 680), U("usman-marah", 1240, flip=1, speak=1)], "Usman menolak: utang warung belum lunas", dialogue=1)],
"P24": [S(0, "L13", "gelap", [FOTO("tengah", 1040, 420, 800)], "Jumat keempat: sosok pindah ke barisan tengah, lebih besar"),
        S(0.55, "L4", "gelap", [FOTO("tengah", 960, 780, 970)], "semua wajah di foto menoleh ke arahnya")],
"P25": [S(0, "L7", "gelap", [R("ratih-telinga-dinding", 820)], "Ratih menempelkan telinga ke dinding bersama"),
        S(0.55, "L4", "gelap", [U("usman-berdoa", 760), FOTO("tengah", 1360, 400, 770, alpha=0.85)], "Usman memohon sendiri di ruang tengah")],
"P26": [S(0, "L7", "gelap", [R("ratih-duduk-lutut", 860, 540)], "langkah berhenti tepat di sisi tempat tidur"),
        S(0.55, "L7", "padam", [R("ratih-duduk-lutut", 860, 540, alpha=0.9)], "hening sangat lama sampai fajar")],
"P27": [S(0, "L7", "malam", [R("ratih-berdiri", 720), E("obj-radio", 1410, 150, 750, glow=1, sway=1)], "tidur lampu menyala, radio berbunyi pelan"),
        S(0.55, "L8", "gelap", [], "gang sempit gelap, ada yang menunggu")],
"P28": [S(0, "L3", "gelap", [R("ratih-cemas", 800, tremble=1)], "Jumat kelima: suara Enah memanggil dari balik dinding, hening sebelum"),
        S(0.55, "L2", "gelap", [], "rumah sebelah gelap kosong, Enah belum pulang berobat")],
"P29": [S(0, "L3", "gelap", [R("ratih-duduk-lutut", 860, 540)], "Ratih tidak menjawab, duduk memeluk lutut di dapur"),
        S(0.55, "L13", "padam", [R("ratih-duduk-lutut", 700, 520)], "cahaya jendela sebelah padam")],
"P30": [S(0, "L9", "sore", [EN("enah-serah-kunci", 820, speak=1), R("ratih-berdiri", 1160, flip=1)], "Enah menitipkan kunci: tolong balikkan foto itu", dialogue=1),
        S(0.55, "L9", "sore", [R("ratih-kunci", 960)], "Ratih menggenggam kunci titipan (pose pegang, tanpa obj-kunci)")],
"P31": [S(0, "L1", "malam", [E("obj-kunci", 960, 150, 940, glow=1)], "close-up kunci seperti menggenggam bara"),
        S(0.55, "L1", "malam", [E("obj-surat", 720, 620, 1010, glow=1), E("obj-kunci", 1330, 110, 960)], "surat: aku hanya tetangga sebelah")],
"P32": [S(0, "L8", "sore", [U("usman-marah", 680, speak=1), R("ratih-kunci", 1180, flip=1)], "Usman marah di gang: foto urusan rumahku", dialogue=1),
        S(0.55, "L9", "sore", [EN("enah-lemas", 960)], "Enah menunduk di teras")],
"P33": [S(0, "L6", "senja", [E("obj-tirai", 760, 640, 900, sway=1)], "Jumat keenam: warung tutup sebelum magrib"),
        S(0.55, "L13", "gelap", [FOTO("depan", 1000, 420, 800)], "sosok berkafan paling depan memenuhi foto")],
"P34": [S(0, "L13", "gelap", [E("obj-tirai", 960, 680, 860, move=(120, 0))], "tirai tersibak dari dalam, tidak ada angin, hening"),
        S(0.38, "L13", "gelap", [E("pocong-parsial", 1010, 520, 810, jump=1), E("obj-tirai", 680, 680, 860, sway=1, alpha=0.9)], "JUMPSCARE1 pocong parsial di dalam bingkai jendela sebelah, separuh tertutup tepi tirai, menghadap dapur Ratih")],
"P35": [S(0, "L3", "gelap", [R("ratih-jatuh-duduk", 860, 540)], "Ratih menjerit jatuh terduduk di lantai dapur"),
        S(0.55, "L13", "padam", [E("obj-tirai", 960, 680, 860)], "jendela sebelah gelap, tirai tertutup rapat")],
"P36": [S(0, "L3", "gelap", [R("ratih-kunci", 860, tremble=1)], "tidak tidur sampai pagi, memegang kunci gemetar"),
        S(0.55, "L3", "pagi", [R("ratih-cemas", 800)], "fajar perlahan di jendela dapur, pintu tidak pernah terbuka")],
"P37": [S(0, "L6", "pagi", [E("obj-tirai", 760, 600, 880, sway=1)], "warung tutup tirai separuh turun, Enah meninggal (tanpa mayat)"),
        S(0.55, "L7", "pagi", [R("ratih-telinga-dinding", 820)], "tangis Usman dari balik dinding")],
"P38": [S(0, "L12", "siang", [R("ratih-cemas", 620), E("pelayat-1", 1020, 660, 1000), E("pelayat-2", 1380, 660, 1000, flip=1)], "Ratih melayat, kunci di saku"),
        S(0.55, "L12", "siang", [R("ratih-berdiri", 640), FOTO("normal", 1380, 400, 770)], "dari dalam foto tampak biasa saja")],
"P39": [S(0, "L12", "siang", [FOTO("normal", 960, 760, 960)], "close-up foto normal dari dalam: semua tersenyum"),
        S(0.55, "L12", "siang", [R("ratih-cemas", 640), FOTO("normal", 1360, 400, 770)], "kursi (BG L12) masih menghadap foto")],
"P40": [S(0, "L12", "siang", [U("usman-duduk-lantai", 760, 560, speak=1), R("ratih-cemas", 1220, flip=1)], "PENGAKUAN: Usman duduk di lantai menangis, hening sebelum", dialogue=1),
        S(0.55, "L12", "siang", [U("usman-duduk-lantai", 900, 580, speak=1)], "malu dipandang rendah keluarga besar")],
"P41": [S(0, "L4", "sore", [E("usman-muda-pasang", 880, 760, 1160)], "kilasan: peringatan sejak awal soal foto menghadap pintu"),
        S(0.55, "L4", "gelap", [FOTO("normal", 960, 700, 940)], "yang datang menagih bukan rezeki")],
"P42": [S(0, "L5", "siang", [U("usman-berdiri", 580), E("pembeli-1", 1020, 660, 1000, flip=1), E("pembeli-2", 1400, 660, 1000, flip=1)], "dua sisi: warung laris dari sisi Usman"),
        S(0.55, "L13", "gelap", [FOTO("depan", 1040, 420, 800)], "dari sisi Ratih tagihan berjalan selangkah demi selangkah")],
"P43": [S(0, "L12", "siang", [R("ratih-ponsel", 700, speak=1), U("usman-menunduk", 1200, flip=1)], "salinan gambar ponsel ditunjukkan ke Usman", dialogue=1),
        S(0.55, "L12", "siang", [U("usman-menunduk", 960, speak=1)], "Usman menunduk, tidak membantah lagi")],
"P44": [S(0, "L1", "malam", [E("obj-kalender", 960, 640, 1000, glow=1)], "Jumat ketujuh tinggal enam hari, selangkah dari pintu"),
        S(0.55, "L9", "sore", [U("usman-duduk-lantai", 900, 560)], "Usman menyerah duduk pasrah di teras")],
"P45": [S(0, "L7", "malam", [R("ratih-kunci", 860)], "kunci titipan masih di saku, pesan Enah terngiang"),
        S(0.55, "L7", "malam", [E("obj-koper", 960, 300, 1000)], "koper terbuka lalu ditutup lagi, tidak jadi pindah")],
"P46": [S(0, "L1", "malam", [E("obj-surat", 960, 700, 1010, glow=1)], "surat: aku memilih tinggal"),
        S(0.55, "L7", "gelap", [R("ratih-cemas", 820)], "menatap dinding bersama rumah sebelah")],
"P47": [S(0, "L5", "sore", [U("usman-berdiri", 720), R("ratih-berdiri", 1200, flip=1, speak=1)], "enam hari menemani membuka warung seadanya", dialogue=1),
        S(0.55, "L13", "gelap", [FOTO("depan", 1060, 420, 800)], "sosok makin dekat ke tepi bingkai")],
"P48": [S(0, "L4", "gelap", [FOTO("depan", 960, 780, 970)], "hari keenam: tidak ada lagi yang tersenyum di foto"),
        S(0.55, "L4", "padam", [FOTO("depan", 960, 800, 980)], "sosok membelakangi mereka di barisan depan")],
"P49": [S(0, "L9", "malam", [R("ratih-kunci", 700), U("usman-berdoa", 1240, flip=1, speak=1)], "Jumat ketujuh: Ratih masuk dengan kunci, Usman berdoa di teras", dialogue=1),
        S(0.55, "L4", "malam", [FOTO("normal", 960, 700, 940)], "di dalam foto tampak biasa, semua tersenyum")],
"P50": [S(0, "L4", "malam", [FOTO("normal", 960, 720, 940)], "dua sisi: dari dalam tidak ada yang salah"),
        S(0.55, "L13", "gelap", [FOTO("depan", 1040, 420, 800)], "dari jendela dapur tagihan berjalan menuju pintu")],
"P51": [S(0, "L4", "gelap", [R("ratih-cemas", 860)], "Ratih mematikan lampu, berdiri lama dalam gelap"),
        S(0.55, "L4", "padam", [R("ratih-cemas", 860, tremble=1)], "langkah melompat berhenti di balik daun pintu, hening", flicker=1)],
"P52": [S(0, "L4", "padam", [], "pintu depan terbuka sendiri sangat perlahan (engsel)"),
        S(0.45, "L4", "gelap", [E("pocong-depan", 1640, 860, 1000)], "PENAMPAKAN PENUH tahan di ambang pintu, tidak bergerak", hold=1)],
"P53": [S(0, "L4", "gelap", [R("ratih-cemas", 800)], "Ratih berbalik hendak membalik foto"),
        S(0.38, "L4", "gelap", [R("ratih-cemas", 720, tremble=1), E("pocong-depan", 1120, 860, 1000, flip=1, jump=1)], "JUMPSCARE2 pocong tepat di belakang, sentuhan dingin di pergelangan")],
"P54": [S(0, "L4", "gelap", [R("ratih-balik-foto", 900)], "Ratih menarik bingkai membaliknya (pose pegang, tanpa obj-foto)"),
        S(0.55, "L4", "padam", [E("obj-foto-balik", 960, 560, 900, glow=1)], "foto menghadap dinding, DENTUM, lampu teras padam", flicker=1)],
"P55": [S(0, "L4", "malam", [E("obj-foto-balik", 960, 540, 900)], "ambang pintu kosong, foto tetap menghadap dinding"),
        S(0.55, "L9", "malam", [U("usman-duduk-lantai", 900, 560)], "Usman terduduk menangis di teras, rumah sunyi")],
"P56": [S(0, "L5", "pagi", [U("usman-berdiri", 720, speak=1), R("ratih-berdiri", 1200, flip=1)], "warung ditutup selamanya, utang dilunasi", dialogue=1),
        S(0.55, "L6", "pagi", [], "warung kosong pagi hari")],
"P57": [S(0, "L10", "pagi", [E("obj-foto-balik", 960, 460, 1000)], "bingkai foto dibakar di halaman belakang, asap naik lurus", smoke=1),
        S(0.55, "L8", "pagi", [R("ratih-cemas", 760)], "Ratih menyaksikan dari gang sempit", smoke=1)],
"P58": [S(0, "L2", "malam", [E("obj-tirai", 1080, 520, 840, sway=1)], "rumah sebelah kosong bertahun-tahun"),
        S(0.55, "L9", "malam", [E("obj-tirai", 1020, 620, 900)], "tirai ruang tengah selalu tertutup rapat malam Jumat")],
"P59": [S(0, "L11", "malam", [R("ratih-berdiri", 700), E("obj-amplop", 1180, 230, 990)], "kontrakan baru: amplop berisi salinan foto"),
        S(0.55, "L11", "malam", [R("ratih-koper", 900, walk=1)], "Ratih pindah tidak lama setelahnya")],
"P60": [S(0, "L11", "malam", [R("ratih-berdiri", 860)], "tidak pernah memasang foto menghadap pintu"),
        S(0.55, "L11", "gelap", [E("obj-tirai", 1480, 700, 940, sway=1)], "tirai ditutup lebih awal tiap malam Jumat")],
"P61": [S(0, "L11", "malam", [E("obj-amplop", 760, 440, 1000), E("obj-kunci", 1300, 110, 960, glow=1)], "amplop cokelat di laci, kunci titipan di sampingnya"),
        S(0.55, "L11", "gelap", [E("obj-amplop", 960, 500, 1000, glow=1)], "tidak berani membuang salinan itu")],
"P62": [S(0, "L1", "malam", [E("obj-surat", 720, 620, 1010, glow=1), FOTO("belakang", 1340, 440, 930, alpha=0.85)], "surat + salinan foto sampai ke meja host"),
        S(0.55, "L1", "malam", [E("obj-surat", 960, 700, 1010, glow=1)], "pesan halaman terakhir: jangan pura-pura tidak tahu")],
"P63": [S(0, "L1", "gelap", [E("obj-surat", 960, 720, 1010, glow=1)], "surat: salinan ikut berubah tiap malam Jumat"),
        S(0.55, "L1", "gelap", [FOTO("belakang", 960, 680, 950)], "salinan mulai ter-highlight")],
"P64": [S(0, "L1", "gelap", [FOTO("twist", 960, 700, 950)], "TWIST: Ratih kini di barisan belakang salinan foto, hening", pushin=0.10),
        S(0.55, "L1", "gelap", [FOTO("twist", 960, 760, 970)], "tersenyum kaku menghadap pintu rumah barunya")],
"P65": [S(0, "L1", "gelap", [FOTO("twist", 960, 820, 990)], "TWIST pocong di samping Ratih dalam foto, selangkah lebih dekat"),
        S(0.55, "L1", "padam", [FOTO("twist", 960, 760, 970, alpha=0.9)], "separuh tertutup bayangan bingkai, hening")],
"P66": [S(0, "L1", "malam", [E("obj-surat", 960, 700, 1010, glow=1)], "surat terakhir: akan membaliknya malam itu juga"),
        S(0.55, "L11", "gelap", [R("ratih-cemas", 700), E("obj-tirai", 1480, 700, 940)], "kontrakan baru malam Jumat, tirai tertutup")],
"P67": [S(0, "L1", "gelap", [FOTO("twist", 960, 700, 950, alpha=0.85)], "moral: foto mulai memasukkan wajah kita"),
        S(0.55, "L1", "padam", [FOTO("twist", 960, 780, 970)], "wajah Ratih di barisan belakang ter-highlight pelan")],
"P68": [S(0, "L2", "malam", [], "CTA: dua kontrakan berdempetan di latar gelap"),
        S(0.55, "L1", "gelap", [E("obj-amplop", 720, 440, 1000), E("obj-foto-balik", 1320, 460, 920)], "salinan terbalik di amplop menghadap dinding, cut tail black fade", fadeout=2.5)],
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

# ---- EXTRAS berpopulasi: latar konteks ramai saja (siang/pagi/sore/senja;
# pengecualian P08a warung malam "tidak pernah sepi"). Ditaruh di awal els
# (di belakang tokoh utama), skala latar h520-600, fy980-1000, alpha sore
# lebih redup, facing ke arah aktivitas, pejalan bergeser pelan searah
# facing. Malam sepi/interior intim/dialog pengakuan: TANPA extras.
# (nama, cx, h, fy, flip, alpha[, move_dx])
EXTRAS = {
 # 8 extra berbeda + pelayat; maks 4 shot/tokoh; tidak sama berurutan.
 # kanan flip menghadap aktivitas, kiri tanpa flip; sepeda/motor/pejalan/
 # ibu-belanja bergeser pelan searah facing. Nenek duduk kursi di teras.
 ("P05", 0): [("extra-ibu-belanja", 1720, 560, 995, 1, 0.96, -50)],   # antre warung
 ("P05", 1): [("extra-pejalan", 300, 540, 990, 0, 0.96, 70)],
 ("P08", 0): [("extra-ibu-warung", 180, 540, 990, 0, 0.90)],   # warung malam ramai
 ("P11", 0): [("extra-nenek-teras", 1700, 540, 995, 1, 0.96)],  # duduk teras warung
 ("P11", 1): [("extra-ibu-belanja", 1720, 540, 990, 1, 0.96, -50)],
 ("P16", 0): [("extra-ibu-warung", 1740, 560, 995, 1, 0.96)],
 ("P16", 1): [("extra-ibu-belanja", 300, 540, 990, 0, 0.96, 50)],
 ("P17", 0): [("extra-pemuda-motor", 1610, 480, 990, 1, 0.94, -70)],  # motor lewat gang warung
 ("P19", 0): [("extra-ibu-belanja", 1720, 560, 995, 1, 0.96, -40)],   # antre berikutnya
 ("P19", 1): [("extra-nenek-teras", 300, 520, 990, 0, 0.92)],
 ("P22", 0): [("extra-tetangga-sapu", 1660, 560, 995, 1, 0.96)],
 ("P22", 1): [("extra-nenek-teras", 300, 520, 990, 0, 0.96)],
 ("P23", 0): [("extra-pejalan", 180, 520, 985, 0, 0.92, 80)],
 ("P23", 1): [("extra-tetangga-jemur", 1720, 560, 995, 1, 0.92)],
 ("P30", 0): [("extra-bapak-sepeda", 1600, 520, 990, 1, 0.92, -60)],  # sepeda lewat gang
 ("P30", 1): [("extra-tetangga-jemur", 320, 540, 990, 0, 0.92)],
 ("P32", 0): [("extra-pemuda-motor", 1610, 480, 990, 1, 0.92, -70)],
 ("P32", 1): [("extra-tetangga-sapu", 320, 560, 995, 0, 0.92)],
 ("P33", 0): [("extra-pejalan", 1740, 520, 985, 1, 0.88, -70)],  # senja, warung tutup
 ("P37", 0): [("extra-nenek-teras", 320, 520, 990, 0, 0.96)],   # tetangga menengok warung tutup
 ("P38", 1): [("pelayat-1", 280, 600, 1000, 0, 0.97)],          # melayat latar
 ("P39", 1): [("pelayat-2", 1760, 600, 1000, 1, 0.97)],
 ("P42", 0): [("extra-ibu-warung", 180, 540, 990, 0, 0.96)],
 ("P43", 0): [("pelayat-1", 1760, 600, 1000, 1, 0.97)],
 ("P44", 1): [("extra-tetangga-jemur", 320, 540, 990, 0, 0.92)],
 ("P47", 0): [("extra-bapak-sepeda", 1620, 520, 990, 1, 0.92, -60)],
 ("P56", 0): [("extra-bapak-sepeda", 1620, 520, 990, 1, 0.96, -60)],
 ("P57", 1): [("extra-tetangga-sapu", 1520, 560, 995, 1, 0.96)],
}
for (_lab, _si), _xs in EXTRAS.items():
    _els = []
    for _x in _xs:
        _e = E(_x[0], _x[1], _x[2], _x[3], flip=_x[4], alpha=_x[5], bg_extra=1)
        if len(_x) > 6: _e.update(move=(_x[6], 0), move_dur=6.0)
        _els.append(_e)
    PLAN[_lab][_si]["els"] = _els + PLAN[_lab][_si]["els"]

# ---- KAMERA dinamis halus: mode bergantian arah per shot (indeks global),
# amplitudo kecil, smoothstep. Statis hanya HOLD tercatat + jumpscare.
CAM_CYCLE = ["push", "pan_r", "pull", "pan_l", "push", "pan_d",
             "pull", "pan_r", "push", "pan_l", "pull", "pan_u"]
CAM_HOLDS = {("P20", 1): "kilasan pocong (hold kunci)",
             ("P52", 1): "penampakan penuh (hold kunci)",
             ("P64", 1): "twist sesudah push-in (hold kunci)"}
_SHOT_IDX = {}
for _i, _lab in enumerate(["C0"] + [f"P{j:02d}" for j in range(1, 69)]):
    for _si in range(len(PLAN[_lab])): _SHOT_IDX[(_lab, _si)] = len(_SHOT_IDX)

def camera_mode(lab, si, shot):
    if shot["opts"].get("pushin"): return "pushin_tegas"
    if (lab, si) in CAM_HOLDS or shot["opts"].get("hold"): return "hold"
    if any(e.get("jump") for e in shot["els"]): return "hold_jumpscare"
    return CAM_CYCLE[_SHOT_IDX[(lab, si)] % len(CAM_CYCLE)]

def _smooth(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)

def camera_state(mode, u):
    """(zoom, ox, oy) pada progres shot u 0..1 (smoothstep di dalam)."""
    s = _smooth(u)
    if mode == "push":  return 1.030 + 0.038 * s, 0.0, 0.0
    if mode == "pull":  return 1.068 - 0.038 * s, 0.0, 0.0
    if mode == "pan_r": return 1.055, -30 + 60 * s, 0.0
    if mode == "pan_l": return 1.055, 30 - 60 * s, 0.0
    if mode == "pan_d": return 1.055, 0.0, -15 + 30 * s
    if mode == "pan_u": return 1.055, 0.0, 15 - 30 * s
    if mode == "pushin_tegas": return 1.020 + 0.100 * s, 0.0, 0.0
    return 1.0, 0.0, 0.0  # hold / hold_jumpscare

def camera_at(lab, si, shot, t, start, end):
    """State kamera di waktu t; shot >8.5dtk ping-pong per segmen 7dtk
    (kontinu, arah berbalik halus) kecuali push-in tegas & hold."""
    mode = camera_mode(lab, si, shot)
    dur = max(0.1, end - start); el = min(dur, max(0.0, t - start))
    if mode in ("hold", "hold_jumpscare", "pushin_tegas") or dur <= 8.5:
        return mode, camera_state(mode, el / dur)
    seg = int(el // 7.0); u = (el - seg * 7.0) / min(7.0, dur - seg * 7.0)
    a = camera_state(mode, 0.0); b = camera_state(mode, 1.0)
    if seg % 2: a, b = b, a
    s = _smooth(u)
    return mode, tuple(a[k] + (b[k] - a[k]) * s for k in range(3))

def warp(im, z, ox, oy):
    """Zoom+pan crop; z>=1.02 utk mode dinamis, hold z=1 tanpa resize."""
    if z <= 1.001 and abs(ox) < 0.5 and abs(oy) < 0.5: return im
    nw, nh = int(round(W * z)), int(round(H * z))
    big = im.resize((nw, nh), Image.BILINEAR)
    x0 = int(round((nw - W) / 2 + ox)); y0 = int(round((nh - H) / 2 + oy))
    x0 = min(max(0, x0), nw - W); y0 = min(max(0, y0), nh - H)
    return big.crop((x0, y0, x0 + W, y0 + H))

# ---- LAMPU berdenyut + spill: titik lampu/jendela per BG (koordinat
# 1920x1080 dari BG asli), periode 2.5dtk. L10 halaman pagi: tanpa lampu.
LAMPS = {"L1": (1560, 540, "lampu meja"), "L2": (520, 520, "lampu teras/jendela"),
         "L3": (1240, 340, "lampu kamar"), "L4": (1740, 220, "lampu ruang tengah"),
         "L5": (360, 480, "lampu warung"), "L6": (1500, 500, "lampu teras warung"),
         "L7": (1340, 680, "lampu kamar"), "L8": (340, 360, "lampu gang/jendela"),
         "L9": (1620, 500, "lampu teras"), "L11": (1220, 700, "lampu kamar"),
         "L12": (1700, 280, "lampu ruang melayat"), "L13": (980, 540, "jendela sebelah")}
LAMP_PERIOD = 2.5
_GRADE_LAMP = {"siang": 0.35, "pagi": 0.4, "terang": 0.3, "sore": 0.7,
               "senja": 0.85, "malam": 1.0, "gelap": 1.0, "padam": 0.15}

def lamp_level(t, grade, flicker=False):
    """0..1 denyut lampu (sinus periode 2.5dtk) x kekuatan grade x flicker."""
    base = 0.5 + 0.5 * math.sin(2 * math.pi * t / LAMP_PERIOD - math.pi / 2)
    lvl = (0.25 + 0.75 * base) * _GRADE_LAMP.get(grade, 1.0)
    if flicker:
        lvl *= 0.25 + 0.75 * (1 if math.sin(t * 23) > -0.2 else 0.15)
    return min(1.0, lvl)

def apply_lamp(im, bg, grade, t, flicker=False):
    """Glow inti hangat + spill radial seirama denyut, di layer BG
    (ikut parallax BG). Level terkuantisasi 0..12 utk cache."""
    if bg not in LAMPS: return im
    gx, gy, _ = LAMPS[bg]
    q = int(round(lamp_level(t, grade, flicker) * 12))
    if q <= 0: return im
    key = ("lamp", q)
    if key not in _cache:
        r = 440
        g = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        gd.ellipse([r - 430, r - 430, r + 430, r + 430],
                   fill=(255, 186, 96, int(10 + q * 3.2)))       # spill
        gd.ellipse([r - 210, r - 210, r + 210, r + 210],
                   fill=(255, 196, 110, int(16 + q * 4.5)))      # halo
        gd.ellipse([r - 85, r - 85, r + 85, r + 85],
                   fill=(255, 214, 140, int(26 + q * 7.0)))      # inti
        _cache[key] = g.filter(ImageFilter.GaussianBlur(55))
    g = _cache[key]
    out = im.convert("RGBA"); out.alpha_composite(g, (gx - 440, gy - 440))
    return out.convert("RGB")

# pengulangan pose persis antar shot berurutan yang DISENGAJA (audit pose)
POSE_REPEAT_REASONS = {
 ("P05", "enah-berdiri"): "kontinuitas melayani pembeli; cx geser, speak bob shot2, extras+ kamera beda",
 ("P11", "enah-berdiri"): "facing dialog terkunci (kanan flip); Ratih berubah berdiri->cemas",
 ("P16", "ratih-ponsel"): "pose pegang ponsel wajib kontinuitas menunjukkan gambar; cx dilebarkan, speak berganti ke Enah",
 ("P16", "enah-berdiri"): "facing dialog terkunci; speak berganti, extras pindah sisi",
 ("P26", "ratih-duduk-lutut"): "hening disengaja: grade malam->padam, kamera push/pull beda arah",
 ("P29", "ratih-duduk-lutut"): "kontinuitas tidak menjawab panggilan; BG L3->L13, cx geser, cahaya padam",
 ("P40", "usman-duduk-lantai"): "pengakuan satu adegan: shot2 close (Ratih keluar frame), cx geser",
 ("P51", "ratih-cemas"): "hening disengaja: gelap->padam+flicker+tremble shot2",
 ("P53", "ratih-cemas"): "berbalik lalu jumpscare: pocong masuk frame + tremble shot2",
}

# ---- AUDIT 7 POIN koreksi review Day04 (plan-level, terukur) ----
# Poin 2: skala objek kanonik. Rasio = h_objek / h_manusia acuan shot
# (tokoh tertinggi seframe; tanpa tokoh acuan 680). Objek di atas batas
# normal HANYA boleh di CLOSEUP_SHOTS tercatat DAN tanpa tokoh seframe.
OBJ_RATIO_MAX = {"obj-foto": 0.62, "obj-foto-balik": 0.70, "obj-kursi": 0.60,
                 "obj-radio": 0.30, "obj-koper": 0.48, "obj-kunci": 0.20,
                 "obj-amplop": 0.35, "obj-surat": 0.55, "obj-kalender": 0.65,
                 "obj-tirai": 1.15, "obj-ponsel": 0.30}
OBJ_CLOSEUP_RATIO_MAX = {"obj-foto": 1.21, "obj-foto-balik": 0.85,
                         "obj-kunci": 0.23, "obj-amplop": 0.75,
                         "obj-surat": 1.06, "obj-kalender": 0.95}
def _obj_kind(name):
    return "obj-foto" if name.startswith("obj-foto-") and name != "obj-foto-balik" else name
# shot close-up objek tercatat: objek besar terbaca, tanpa tokoh pembanding
CLOSEUP_SHOTS = {
 ("P01",1),("P02",0),("P02",1),("P06",1),("P07",0),("P09",0),("P09",1),
 ("P10",1),("P12",0),("P12",1),("P13",1),("P14",0),("P24",1),("P31",0),
 ("P31",1),("P39",0),("P41",1),("P44",0),("P46",0),("P48",0),("P48",1),
 ("P49",1),("P50",0),("P54",1),("P55",0),("P61",0),("P61",1),("P62",0),
 ("P62",1),("P63",0),("P63",1),("P64",0),("P64",1),("P65",0),("P65",1),
 ("P66",0),("P67",0),("P67",1),("P68",1)}
# Poin 1: orientasi serah-terima/dipegang. Sprite default: enah-serah-kunci
# lengan+kunci ke KANAN; ratih-balik-foto bingkai di KANAN; ratih-ponsel
# layar ke depan, badan menghadap kanan; ratih-kunci kunci di tangan kanan
# atas; usman-marah menunjuk KANAN; ratih-koper koper sisi kiri (trailing).
# (lab,si,pemberi,penerima/arah,flip_pemberi_wajib,catatan)
HANDOVER = [
 ("P30",0,"enah-serah-kunci","ratih-berdiri",False,"kunci di ujung lengan kanan Enah menghadap Ratih di kanan; cx 820->1160 tangan dekat penerima"),
 ("P54",0,"ratih-balik-foto",None,False,"bingkai di kanan Ratih menghadap dinding kanan, punggung bingkai ke kamera"),
 ("P16",0,"ratih-ponsel","enah-berdiri",False,"layar ponsel menghadap Enah di kanan"),
 ("P16",1,"ratih-ponsel","enah-berdiri",False,"layar ponsel menghadap Enah di kanan"),
 ("P43",0,"ratih-ponsel","usman-menunduk",False,"layar ponsel menghadap Usman di kanan"),
 ("P17",0,"usman-marah","ratih-cemas",False,"telunjuk Usman mengarah ke Ratih di kanan (mengambil ponsel)"),
 ("P32",0,"ratih-kunci","usman-marah",True,"flip: kunci di sisi kiri menghadap Usman di kiri"),
 ("P49",0,"ratih-kunci","usman-berdoa",False,"kunci terangkat ke arah pintu/Usman di kanan"),
 ("P06",0,"usman-muda-pasang",None,False,"bingkai di kanan atas menghadap dinding"),
 ("P41",0,"usman-muda-pasang",None,False,"bingkai di kanan atas menghadap dinding"),
]
# Poin 6: dialog tetap dalam aktivitas narasi (pose aktivitas, bukan berdiri polos)
DIALOG_ACTIVITY = {
 ("P05",1): "Enah melayani pembeli di warung (berdiri melayani + pembeli antre)",
 ("P11",0): "Ratih membeli gula sambil bertanya di warung",
 ("P16",0): "Ratih menunjukkan gambar ponsel (pose pegang ponsel)",
 ("P16",1): "Ratih tetap memegang ponsel saat Enah menjawab",
 ("P17",0): "Usman marah menunjuk/mengambil ponsel",
 ("P19",0): "Enah lemas tetap melayani pembeli (pose lemas, h kanonik)",
 ("P22",0): "Enah bercerita di teras berhadapan Ratih",
 ("P23",0): "usul di gang; Enah lemas di sisi teras (pose lemas)",
 ("P30",0): "Enah menyerahkan kunci (pose serah kunci)",
 ("P32",0): "Ratih memegang kunci titipan saat dimarahi di gang",
 ("P40",0): "Usman duduk di lantai mengaku, Ratih mendengarkan berhadapan",
 ("P43",0): "Ratih menunjukkan ponsel, Usman menunduk",
 ("P47",0): "menemani membuka warung seadanya (berdiri di warung)",
 ("P49",0): "Ratih masuk membawa kunci, Usman berdoa di teras (pose berdoa)",
}
# Poin 4: shot pasangan yang idealnya unit sticker utuh (kontak fisik);
# plan merapatkan+facing, TANPA generate aset — dilaporkan apa adanya.
UNIT_STICKER_RISK = [
 "P30#1 serah kunci: tangan Enah dekat Ratih tapi pose Ratih berdiri tidak mengulurkan tangan menerima",
 "P16/P43 ponsel ditunjukkan: layar tidak menyatu ke tatapan penerima (pose pegang terpisah)",
 "P17#1 Usman mengambil ponsel: tidak ada kontak tangan-ponsel dalam sprite pisah",
 "P53#2 sentuhan pergelangan pocong: pocong di belakang Ratih, kontak tidak literal",
 "P23#1 Enah 'duduk lemas di teras' narasi: hanya ada pose enah-lemas berdiri membungkuk",
]
def flat_shots():
    labs = ["C0"] + [f"P{i:02d}" for i in range(1, 69)]
    return [(lab, si, PLAN[lab][si]) for lab in labs for si in range(len(PLAN[lab]))]
def extras_counts():
    import collections
    c = collections.Counter()
    for lab, si, sh in flat_shots():
        for e in sh["els"]:
            if e.get("bg_extra"): c[e["name"]] += 1
    return c
def extras_consecutive():
    seq = [(lab, si, {e["name"] for e in sh["els"] if e.get("bg_extra")})
           for lab, si, sh in flat_shots()]
    return [(seq[i][0], seq[i][1], seq[i+1][0], seq[i+1][1], sorted(seq[i][2] & seq[i+1][2]))
            for i in range(len(seq)-1) if seq[i][2] & seq[i+1][2]]
def object_ratios():
    """[(lab,si,obj,h,ratio,closeup,ada_tokoh)] semua objek bernama."""
    out = []
    for lab, si, sh in flat_shots():
        hum = [e for e in sh["els"] if not e["name"].startswith("obj-")]
        fg = [e["h"] for e in hum if not e.get("bg_extra")]
        ref = max([680] + fg)
        for e in sh["els"]:
            if e["name"].startswith("obj-"):
                out.append((lab, si, e["name"], e["h"], e["h"]/ref,
                            (lab, si) in CLOSEUP_SHOTS, bool(hum)))
    return out
def handover_check():
    out = []
    for lab, si, giver, recv, flip, note in HANDOVER:
        els = {e["name"]: e for e in PLAN[lab][si]["els"]}
        g = els.get(giver)
        ok = bool(g) and bool(g.get("flip")) == flip
        if recv:
            r = els.get(recv)
            ok = ok and bool(r) and ((g["cx"] < r["cx"]) != flip or g["cx"] == r["cx"])
            # pemberi kiri tanpa flip / pemberi kanan flip: objek ke penerima
            ok = ok and ((not flip and g["cx"] < r["cx"]) or (flip and g["cx"] > r["cx"]))
        out.append((lab, si, giver, recv, ok, note))
    return out

def pose_repeats():
    """[(lab_a,lab_b,name,flip)] pose+flip sama persis di shot berurutan
    utk tokoh yg sama (extras latar dikecualikan)."""
    labs = ["C0"] + [f"P{i:02d}" for i in range(1, 69)]
    flat = [(lab, si, PLAN[lab][si]) for lab in labs for si in range(len(PLAN[lab]))]
    out = []
    for (la, _, sa), (lb, _, sb) in zip(flat, flat[1:]):
        ma = {e["name"].split("-")[0]: e for e in sa["els"]
              if not e["name"].startswith("obj-") and not e.get("bg_extra")}
        for e in sb["els"]:
            if e["name"].startswith("obj-") or e.get("bg_extra"): continue
            fam = e["name"].split("-")[0]
            if fam in ma and ma[fam]["name"] == e["name"] and \
               bool(ma[fam].get("flip")) == bool(e.get("flip")):
                out.append((la, lb, e["name"], bool(e.get("flip"))))
    return out

def contract_sprites():
    p = HERE / "KONTRAK-ASET.md"
    if p.exists():
        txt = p.read_text()
        found = {s for s in CONTRACT_SPRITES if s in txt}
        if len(found) >= 30: return found | EXTRA_SPRITES
    return CONTRACT_SPRITES | EXTRA_SPRITES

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
                if e.get("bg_extra"):  # extras latar: skala kecil, fy latar
                    _lo = 460 if ("sepeda" in e["name"] or "motor" in e["name"]) else 520
                    if not (_lo <= e["h"] <= 600):
                        errs.append(f"{lab}#{si} extra {e['name']} h={e['h']} di luar {_lo}-600")
                    if not (980 <= e["fy"] <= 1000):
                        errs.append(f"{lab}#{si} extra {e['name']} fy={e['fy']} di luar 980-1000")
                    if e["name"].startswith("extra-") and e["name"] not in EXTRA_SPRITES:
                        errs.append(f"{lab}#{si} extra {e['name']} tidak dikenal")
                    for m in chars:
                        if not m.get("bg_extra") and abs(m["cx"] - e["cx"]) < 260:
                            errs.append(f"{lab}#{si} extra {e['name']}@{e['cx']} terlalu dekat tokoh {m['name']}@{m['cx']}")
                    continue
                # pengecualian P34: pocong-parsial separuh badan di dalam
                # bingkai jendela L13 (fy=sill jendela, bukan lantai)
                if lab == "P34" and e["name"] == "pocong-parsial":
                    if e.get("jump"): jumps.append(lab)
                    if sh["bg"] != "L13": errs.append("P34 pocong parsial wajib BG L13 jendela")
                    if not (480 <= e["h"] <= 560 and 780 <= e["fy"] <= 840 and 900 <= e["cx"] <= 1120):
                        errs.append(f"P34 pocong parsial di luar bingkai jendela cx{e['cx']} h{e['h']} fy{e['fy']}")
                    continue
                # usman-muda-pasang sprite torso terpotong pinggang: fy di
                # bawah frame agar potongan tidak terbaca badan separuh
                if e["name"] == "usman-muda-pasang":
                    if lab not in ("P06", "P41"):
                        errs.append(f"{lab} usman-muda di luar kilasan P06/P41")
                    if e["fy"] <= H: errs.append(f"{lab} usman-muda fy={e['fy']} potongan pinggang terlihat")
                    continue
                if e["fy"] != 1000: errs.append(f"{lab}#{si} {e['name']} feet_y={e['fy']} !=1000")
                fam = e["name"].split("-")[0]
                if e["name"] == "pocong-parsial" and lab != "P34":
                    errs.append(f"{lab} pocong-parsial hanya untuk P34 jendela")
                elif e["name"] not in SITTING and e["name"] != "pocong-parsial" and fam in CANON_H and e["h"] != CANON_H[fam]:
                    errs.append(f"{lab}#{si} {e['name']} h={e['h']} != kanonik {CANON_H[fam]}")
                if e.get("jump"): jumps.append(lab)
            if sh["opts"].get("dialogue"):
                cs = sorted([e for e in chars if not e.get("bg_extra")],
                            key=lambda e: e["cx"])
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
    # kamera: 0 shot statis di luar hold kunci tercatat + jumpscare
    for lab in ["C0"] + labels:
        for si, sh in enumerate(PLAN[lab]):
            mode = camera_mode(lab, si, sh)
            if mode in ("hold", "hold_jumpscare") and (lab, si) not in CAM_HOLDS \
               and not any(e.get("jump") for e in sh["els"]):
                errs.append(f"{lab}#{si} kamera statis di luar hold tercatat")
            if mode not in ("hold", "hold_jumpscare"):
                z0 = camera_state(mode, 0.0); z1 = camera_state(mode, 1.0)
                if max(abs(z1[k] - z0[k]) for k in range(3)) < 0.03:
                    errs.append(f"{lab}#{si} amplitudo kamera {mode} terlalu kecil")
    # extras: hanya shot konteks ramai tercatat; malam sepi tetap sepi
    for lab in ["C0"] + labels:
        for si, sh in enumerate(PLAN[lab]):
            xs = [e for e in sh["els"] if e.get("bg_extra")]
            if xs and (lab, si) not in EXTRAS:
                errs.append(f"{lab}#{si} extras di luar tabel penempatan")
            if xs and sh["grade"] in ("malam", "gelap", "padam") and (lab, si) != ("P08", 0):
                errs.append(f"{lab}#{si} extras di shot {sh['grade']} sepi")
    if not any(e.get("bg_extra") for v in PLAN.values() for s in v for e in s["els"]):
        errs.append("tidak ada extras berpopulasi")
    # pose: pengulangan persis berurutan wajib punya alasan tercatat
    for la, lb, name, flip in pose_repeats():
        if (la, name) not in POSE_REPEAT_REASONS and (lb, name) not in POSE_REPEAT_REASONS:
            errs.append(f"pose sama persis berurutan {la}->{lb} {name} flip={flip} tanpa alasan")
    # --- audit 7 poin koreksi Day04 ---
    # 1 orientasi serah-terima
    for lab, si, giver, recv, ok, note in handover_check():
        if not ok: errs.append(f"orientasi serah-terima {lab}#{si+1} {giver}->{recv} kebalik")
    # 2 skala objek vs manusia/perabot (rasio terukur)
    for lab, si, name, h, ratio, closeup, hum in object_ratios():
        kind = _obj_kind(name)
        if closeup and hum:
            errs.append(f"{lab}#{si+1} close-up {name} seframe tokoh (wajib tanpa pembanding)")
        lim = OBJ_CLOSEUP_RATIO_MAX.get(kind, OBJ_RATIO_MAX.get(kind, 9)) if closeup \
            else OBJ_RATIO_MAX.get(kind, 9)
        if ratio > lim:
            errs.append(f"{lab}#{si+1} skala {name} h{h} rasio {ratio:.2f} > {lim} "
                        f"({'close-up' if closeup else 'normal'})")
    # 3 umur: pose berdiri penuh tokoh utama wajib h kanonik (cek di atas);
    #    enah-lemas/usman-berdoa eksplisit
    for lab, si, sh in flat_shots():
        for e in sh["els"]:
            if e["name"] in ("enah-lemas",) and e["h"] != CANON_H["enah"]:
                errs.append(f"{lab}#{si+1} enah-lemas h{e['h']} != kanonik {CANON_H['enah']}")
            if e["name"] in ("usman-berdoa",) and e["h"] != CANON_H["usman"]:
                errs.append(f"{lab}#{si+1} usman-berdoa h{e['h']} != kanonik {CANON_H['usman']}")
    # 4 pasangan dialog rapat satu adegan (gap cx antar tokoh utama)
    for lab, si, sh in flat_shots():
        if sh["opts"].get("dialogue"):
            cs = sorted([e for e in sh["els"] if not e["name"].startswith("obj-")
                         and not e.get("bg_extra")], key=lambda e: e["cx"])
            for a, b in zip(cs, cs[1:]):
                if b["cx"] - a["cx"] > 680:
                    errs.append(f"{lab}#{si+1} pasangan dialog terlalu jauh gap {b['cx']-a['cx']}px")
    # 5 extras tidak berulang: 8 extra berbeda, maks 4/tokoh, tidak berurutan
    ec = extras_counts()
    distinct = {k for k in ec if k.startswith("extra-")}
    if distinct != EXTRA_SPRITES:
        errs.append(f"extras berbeda {sorted(distinct)} != 8 extra {sorted(EXTRA_SPRITES)}")
    for k, v in ec.items():
        if v > 4: errs.append(f"extra {k} muncul {v}x > 4 shot")
    for la, sa, lb, sb, same in extras_consecutive():
        errs.append(f"extra sama berurutan {la}#{sa+1}->{lb}#{sb+1} {same}")
    # 7 penampakan khusus komposisi utuh
    p52 = [e for e in PLAN["P52"][1]["els"] if e["name"] == "pocong-depan"]
    if not p52 or p52[0]["cx"] < 1500:
        errs.append("P52 pocong wajib di ambang pintu BG L4 (cx>=1500)")
    p20 = {e["name"]: e for e in PLAN["P20"][1]["els"]}
    if not ("pocong-belakang" in p20 and any(k.startswith("obj-foto") for k in p20)
            and p20["pocong-belakang"]["cx"] < max(e["cx"] for k, e in p20.items() if k.startswith("obj-foto"))):
        errs.append("P20 kilasan pocong-belakang wajib menghadap foto di kanannya")
    # lampu: semua BG kecuali L10 (halaman pagi) punya titik lampu
    for bg in BGF:
        if bg != "L10" and bg not in LAMPS: errs.append(f"BG {bg} tanpa titik lampu")
    return errs, warns

def lamp_roi_diff(bg, grade="gelap"):
    """Variasi ROI lampu antar fase denyut (puncak vs lembah) pada layer BG.
    Terukur: mean |diff| piksel di kotak 360x360 sekitar titik lampu."""
    if bg not in LAMPS: return 0.0
    base = bg_img(bg, grade)
    hi = apply_lamp(base, bg, grade, LAMP_PERIOD / 2)   # sin puncak
    lo = apply_lamp(base, bg, grade, 0.0)               # lembah
    gx, gy, _ = LAMPS[bg]
    box = (max(0, gx - 180), max(0, gy - 180), min(W, gx + 180), min(H, gy + 180))
    a = np.asarray(hi.crop(box)).astype(np.int16)
    b = np.asarray(lo.crop(box)).astype(np.int16)
    return float(np.abs(a - b).mean())

def audit_visual():
    import collections
    labs = ["C0"] + [f"P{i:02d}" for i in range(1, 69)]
    modes = collections.Counter()
    statis, extras_shots = [], []
    for lab in labs:
        for si, sh in enumerate(PLAN[lab]):
            m = camera_mode(lab, si, sh); modes[m] += 1
            if m in ("hold", "hold_jumpscare"):
                statis.append(f"{lab}#{si+1}:{m}")
            xs = [e["name"] for e in sh["els"] if e.get("bg_extra")]
            if xs: extras_shots.append(f"{lab}#{si+1} {sh['bg']}/{sh['grade']} {','.join(xs)}")
    print("KAMERA modes:", dict(modes))
    print(f"KAMERA statis {len(statis)} (hold tercatat+jumpscare saja):", statis)
    print(f"EXTRAS {len(extras_shots)} shot berpopulasi:")
    for x in extras_shots: print("  ", x)
    reps = pose_repeats()
    print(f"POSE sama persis berurutan: {len(reps)}")
    for la, lb, name, flip in reps:
        print(f"   {la}->{lb} {name} flip={flip}: "
              f"{POSE_REPEAT_REASONS.get((la, name)) or POSE_REPEAT_REASONS.get((lb, name)) or 'TANPA ALASAN'}")
    print("AUDIT 1 ORIENTASI serah-terima:")
    for lab, si, giver, recv, ok, note in handover_check():
        print(f"   {'OK ' if ok else 'KEBALIK'} {lab}#{si+1} {giver} -> {recv or 'dinding'}: {note}")
    print("AUDIT 2 SKALA objek (rasio maks per jenis, normal vs close-up tercatat):")
    import collections as _c
    _mx = {}
    for lab, si, name, h, ratio, closeup, hum in object_ratios():
        k = (_obj_kind(name), "closeup" if closeup else "normal")
        if k not in _mx or ratio > _mx[k][0]: _mx[k] = (ratio, lab, si, name, h)
    for k in sorted(_mx):
        ratio, lab, si, name, h = _mx[k]
        lim = OBJ_CLOSEUP_RATIO_MAX.get(k[0], OBJ_RATIO_MAX.get(k[0], 9)) if k[1] == "closeup" else OBJ_RATIO_MAX.get(k[0], 9)
        print(f"   {k[0]} {k[1]}: maks rasio {ratio:.2f} (batas {lim}) @ {lab}#{si+1} {name} h{h}")
    print(f"   close-up tercatat {len(CLOSEUP_SHOTS)} shot, semua tanpa tokoh: "
          f"{all(not any(not e['name'].startswith('obj-') for e in PLAN[l][i]['els']) for l, i in CLOSEUP_SHOTS)}")
    print("AUDIT 3 UMUR: usman-muda hanya", [lab for lab, si, sh in flat_shots()
          for e in sh["els"] if e["name"] == "usman-muda-pasang"],
          "| enah-lemas h", sorted({e["h"] for _, _, sh in flat_shots() for e in sh["els"] if e["name"] == "enah-lemas"}),
          "| usman-berdoa h", sorted({e["h"] for _, _, sh in flat_shots() for e in sh["els"] if e["name"] == "usman-berdoa"}))
    print("AUDIT 4 PASANGAN dialog gap cx (px):")
    for lab, si, sh in flat_shots():
        if sh["opts"].get("dialogue"):
            cs = sorted([e for e in sh["els"] if not e["name"].startswith("obj-")
                         and not e.get("bg_extra")], key=lambda e: e["cx"])
            print(f"   {lab}#{si+1} " + " + ".join(e["name"] for e in cs)
                  + " gap=" + ",".join(str(b["cx"]-a["cx"]) for a, b in zip(cs, cs[1:])))
    print("AUDIT 5 EXTRAS hitungan per tokoh:", dict(extras_counts()),
          "total", sum(extras_counts().values()),
          "| sama berurutan:", extras_consecutive() or "0")
    print("AUDIT 6 DIALOG dalam aktivitas:")
    for (lab, si), note in sorted(DIALOG_ACTIVITY.items()):
        print(f"   {lab}#{si+1} {note}")
    print("AUDIT 7 PENAMPAKAN khusus: P20 kilasan pocong-belakang@720 menghadap foto@1330 h400; "
          "P34 pocong-parsial@1010 h520 fy810 di jendela L13 balik tepi tirai@680; "
          "P52 pocong@1640 ambang pintu L4; P64 twist close-up tercatat h700/760")
    print("RISIKO unit sticker (tidak digenerate, dilaporkan):")
    for r in UNIT_STICKER_RISK: print("   -", r)
    print("LAMPU ROI diff puncak-vs-lembah (mean |diff| 0-255, grade gelap):")
    for bg in sorted(LAMPS, key=lambda b: int(b[1:])):
        print(f"   {bg} {LAMPS[bg][2]} @{LAMPS[bg][:2]}: {lamp_roi_diff(bg):.2f}")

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
        cur, start, si = shots[0], 0.0, 0
        for i, s in enumerate(shots):
            if frac >= s["frac"]: cur, start, si = s, s["frac"] * T["cold_open"], i
        end = shots[si + 1]["frac"] * T["cold_open"] if si + 1 < len(shots) else T["cold_open"]
        return "C0", cur, start, end, frac, si
    labels = [f"P{i:02d}" for i in range(1, 69)]
    for i, lab in enumerate(labels):
        if lab not in T["chunks"]: continue
        s, e = T["chunks"][lab]
        nxt = T["chunks"][labels[i + 1]][0] if i + 1 < len(labels) and labels[i + 1] in T["chunks"] else T["total"]
        end = max(e, min(nxt, T["total"])) if i + 1 < len(labels) else T["total"]
        if s <= t < end or (lab == labels[-1] and t >= s):
            frac = (t - s) / max(0.1, end - s); shots = PLAN[lab]
            cur, start, idx = shots[0], s, 0
            for i, sh in enumerate(shots):
                if frac >= sh["frac"]: cur, start, idx = sh, s + sh["frac"] * (end - s), i
            shot_end = s + shots[idx + 1]["frac"] * (end - s) if idx + 1 < len(shots) else end
            return lab, cur, start, shot_end, frac, idx
    lab = labels[-1]
    return lab, PLAN[lab][-1], T["chunks"].get(lab, (0, T["total"]))[0], T["total"], 1.0, len(PLAN[lab]) - 1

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
    lab, shot, start, shot_end, frac, si = shot_at(t)
    bg, grade, els, opts = shot["bg"], shot["grade"], shot["els"], shot["opts"]
    cam_mode, (cz, cox, coy) = camera_at(lab, si, shot, t, start, shot_end)
    im = bg_img(bg, grade).copy()
    # ambient: pulse global halus + flicker lampu (shot flicker saja)
    pulse = 1.0 + 0.02 * math.sin(t * 0.7)
    if opts.get("flicker"):
        pulse *= 0.72 + 0.28 * (1 if math.sin(t * 23) > -0.2 else 0.25) * (0.85 + 0.15 * math.sin(t * 7.3))
    if abs(pulse - 1) > 0.003:  # LUT terkuantisasi, hindari float full-frame
        lut = _cache.setdefault(("lut", round(pulse, 2)),
                                [min(255, int(i * round(pulse, 2))) for i in range(256)] * 3)
        im = im.point(lut)
    # lampu berdenyut + spill di titik lampu BG (ikut parallax BG)
    im = apply_lamp(im, bg, grade, t, flicker=bool(opts.get("flicker")))
    # layer sprite transparan: parallax kamera penuh (BG 0.55x di bawah)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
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
        if e.get("bg_extra"):  # extras latar tetap hidup, tidak mengganggu fokus
            if "sepeda" in name or "motor" in name: bob += int(2.5 * math.sin(t * 7.0 + cx))
            elif "sapu" in name: sway += int(6 * math.sin(t * 2.2 + cx))
            elif "jemur" in name: sway += int(4 * math.sin(t * 1.4 + cx))
            else: bob += int(2 * math.sin(t * 1.3 + cx * 0.01))
        if e.get("move"):
            u = min(1.0, max(0.0, (t - start) / e.get("move_dur", 3.0)))
            u = u * u * (3 - 2 * u)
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
            g = _cache[gk]; ov.alpha_composite(g, (x - 70, y - 70))
        ov.alpha_composite(s, (x, y))
        d = ImageDraw.Draw(ov, "RGBA")
    if opts.get("smoke"):  # asap api P57 naik lurus
        for k in range(4):
            ph = (t * 0.22 + k / 4) % 1.0
            x = 960 + math.sin(t * 1.3 + k * 2.1) * 16 * (0.4 + ph)
            y = 640 - ph * 420; r = 26 + ph * 90
            d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=(215, 218, 220, int(64 * (1 - ph))))
    # kamera dinamis halus + parallax: BG bergerak 0.55x amplitudo sprite
    im = warp(im, 1.0 + (cz - 1.0) * 0.55, cox * 0.55, coy * 0.55)
    ov = warp(ov, cz, cox, coy)
    rgba = im.convert("RGBA"); rgba.alpha_composite(ov)
    fog_s = 0.55 if grade in ("gelap", "padam", "malam") else 0.2
    rgba = apply_fog(rgba, t, fog_s)
    im = rgba.convert("RGB")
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
                       "opts": s["opts"], "camera": camera_mode(lab, si, s),
                       "lamp": LAMPS.get(s["bg"], (None, None, "tanpa lampu"))[2],
                       "els": [{k: e[k] for k in e} for e in s["els"]]}
                      for si, s in enumerate(PLAN[lab])]})
    return out

def write_tracing(path):
    lines = ["# TRACING BERLAPIS DAY 06 — Foto Tetangga Sebelah Berubah Tiap Malam Jumat — Cirebon 2008",
             "", "Generate dari PLAN render_day06.py (sumber sama dgn render). P=C-1, 2 shot/chunk,",
             "kamera DINAMIS halus tiap shot (push/pull/pan smoothstep, parallax BG 0.55x; statis hanya",
             "hold kunci P20/P52/P64-sesudah-push + jumpscare; push-in tegas hanya P13/P64),",
             "lampu berdenyut+spill periode 2.5dtk per BG, extras latar [extra] di shot ramai siang/sore,",
             "feet_y=1000 (extras latar 980-1000), facing: kiri hadap kanan / kanan flip.",
             "Audit Day04: objek [close-up] hanya shot tercatat tanpa tokoh; skala objek normal",
             "rasio <= batas OBJ_RATIO_MAX; extras 8 tokoh maks 4x tidak berurutan; P34 pocong-parsial",
             "di jendela L13; P52 pocong di ambang pintu; dialog dalam aktivitas (DIALOG_ACTIVITY).",
             "", "| Chunk | Shot | BG | Sprite/pose (cx,h,flip) | Objek | SFX beat | Cahaya | Kamera | Visual |",
             "|---|---|---|---|---|---|---|---|---|"]
    for lab in ["C0"] + [f"P{i:02d}" for i in range(1, 69)]:
        for i, s in enumerate(PLAN[lab]):
            chars = ", ".join(f"{e['name']}@{e['cx']},h{e['h']}" + (",flip" if e.get("flip") else "")
                              + (",speak" if e.get("speak") else "") + (",jump" if e.get("jump") else "")
                              + ("[extra]" if e.get("bg_extra") else "")
                              for e in s["els"] if not e["name"].startswith("obj-")) or "-"
            objs = ", ".join(e["name"] + f"@h{e['h']}" + ("[close-up]" if (lab, i) in CLOSEUP_SHOTS else "")
                             for e in s["els"] if e["name"].startswith("obj-")) or "-"
            cam = camera_mode(lab, i, s)
            if cam in ("hold", "hold_jumpscare"):
                cam += " (" + CAM_HOLDS.get((lab, i), "jumpscare") + ")"
            light = (s["grade"] + ("+flicker" if s["opts"].get("flicker") else "")
                     + f"+lampu-berdenyut[{LAMPS.get(s['bg'], (0, 0, 'tanpa lampu'))[2]}]+fog/glow")
            lines.append(f"| {lab} | {i+1} | {s['bg']} | {chars} | {objs} | "
                         f"{SFX.get(lab,'ambience kontekstual') if i==0 else '-'} | {light} | {cam} | {s['note']} |")
    Path(path).write_text("\n".join(lines) + "\n")
    print(f"tracing {len(lines)-7} baris -> {path}")

def render_range(t0, t1, out):
    n = int(round((t1 - t0) * FPS)); print(f"range {t0}-{t1} frames={n} -> {out}", flush=True)
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "25", "-threads", "2", "-pix_fmt", "yuv420p", str(out)],
        stdin=subprocess.PIPE)
    ts = time.time()
    try:
        for i in range(n):
            proc.stdin.write(frame(t0 + i / FPS).tobytes())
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
    ap.add_argument("--audit-visual", action="store_true")
    ap.add_argument("--stills-sample")
    ap.add_argument("--stills-v3")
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
    if a.audit_visual:
        audit_visual(); return
    if a.plan_json:
        print(json.dumps(plan_json(), indent=1)); return
    if a.stills_sample:
        T = load_timing(); out = Path(a.stills_sample); out.mkdir(parents=True, exist_ok=True)
        sample = [("P01", 0), ("P05", 0), ("P10", 0), ("P11", 1), ("P13", 1),
                  ("P16", 1), ("P20", 1), ("P22", 0), ("P23", 1), ("P30", 0),
                  ("P38", 1), ("P42", 0), ("P52", 1), ("P57", 1), ("P64", 0), ("P64", 1)]
        for lab, si in sample:
            s, e = T["chunks"][lab]
            nxt = PLAN[lab][si + 1]["frac"] if si + 1 < len(PLAN[lab]) else 1.0
            t = s + (PLAN[lab][si]["frac"] + nxt) / 2 * (e - s)
            frame(t).resize((960, 540)).save(
                out / f"v2-{lab}{'ab'[si]}-{camera_mode(lab, si, PLAN[lab][si])}.jpg", quality=88)
            print(f"v2-{lab}{'ab'[si]} t={t:.1f} cam={camera_mode(lab, si, PLAN[lab][si])}")
        print("stills-sample", len(sample), "->", out); return
    if a.stills_v3:
        T = load_timing(); out = Path(a.stills_v3); out.mkdir(parents=True, exist_ok=True)
        sample = [("P05",0),("P06",0),("P11",0),("P16",1),("P17",0),("P19",0),
                  ("P20",1),("P21",0),("P23",0),("P25",1),("P27",0),("P30",0),
                  ("P32",0),("P34",1),("P38",0),("P38",1),("P40",0),("P45",1),
                  ("P47",0),("P49",0),("P52",1),("P54",0),("P57",1),("P59",0),
                  ("P64",0),("P64",1)]
        for lab, si in sample:
            s0, e0 = T["chunks"][lab]
            nxt = PLAN[lab][si + 1]["frac"] if si + 1 < len(PLAN[lab]) else 1.0
            t = s0 + (PLAN[lab][si]["frac"] + nxt) / 2 * (e0 - s0)
            if lab == "P34": t = T["anchors"].get("jumpscare1", t) + 0.30
            frame(t).resize((960, 540)).save(out / f"v3-{lab}{'ab'[si]}.jpg", quality=88)
            print(f"v3-{lab}{'ab'[si]} t={t:.1f}")
        print("stills-v3", len(sample), "->", out); return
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
