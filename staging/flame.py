"""Api lilin prosedural untuk LILIN DI BASKOM (pengganti sprite api v1).

Murni PIL + numpy. Deterministik sebagai fungsi waktu ``t`` (detik, float):
tidak ada state RNG, tidak ada jam dinding — frame yang sama pada ``t`` yang
sama selalu identik, aman untuk render farm segmen paralel.

Base baskom yang dipakai SELALU sprite ``baskom-lilin-belum-menyala.png``
(baskom + lilin + sumbu, tanpa api). Modul ini hanya menggambar api / asap /
bara di atasnya; panggil SETELAH sprite baskom ditempel dan SEBELUM elemen
berikutnya dalam daftar ``els`` renderer (tangan dsb. tetap bisa menutupi api).

API
---
draw_flame(frame_rgba, cx, base, w, t, mode, lean=0.0, amp=1.0,
           extinguish_t=None, seed=7, glow=1.0) -> dict info

frame_rgba : PIL.Image RGBA (1920x1080) ATAU numpy uint8 HxWx4.
             Dimodifikasi in-place; nilai balik adalah dict info (bukan frame).
cx, base, w: posisi baskom persis seperti elemen BASK() renderer v1 —
             cx = tengah baskom, base = dasar sprite, w = lebar tampil sprite.
t          : waktu scene dalam detik (float). Gunakan waktu absolut episode
             agar flicker kontinu antar-shot/segmen.
mode       : "tegak" | "bergoyang" | "padam" | "belum-menyala"
lean       : -1 (condong kiri) .. +1 (condong kanan). Rata-rata arah condong.
             Di mode "tegak" lean hanya kemiringan rata-rata kecil (x0.35).
amp        : kekerasan goyangan/flicker. 1.0 = normal-kuat.
             Saran: tegak tenang 0.7-1.0, bergoyang kecil ~0.35,
             bergoyang hebat 1.3-1.6. Di mode tegak amp hanya menskala
             amplitudo flicker (bukan condong besar).
extinguish_t: khusus mode "padam". Detik absolut saat api mati.
             t < extinguish_t-0.9  : api hidup normal (lean/amp berlaku)
             0.9 dtk sebelum mati   : api memanjang-menipis, gemetar,
                                      lalu menyusut dan mati tepat di
                                      extinguish_t
             t >= extinguish_t      : asap tipis membubung naik +-3.5 dtk
                                      (mengembang + memudar) + bara oranye
                                      di sumbu yang memudar +-2 dtk
             Tanpa extinguish_t     : keadaan lama sesudah padam — hanya
                                      wisp asap sangat tipis kontinu +
                                      bara hampir mati. Pakai ini bila shot
                                      dimulai lama setelah api padam.
seed       : membedakan fase noise antar-lilin/keadaan. Tetap untuk satu
             episode agar kontinu; ganti hanya bila perlu variasi.
glow       : skala halo hangat lokal modul ini (0 = mati). Renderer v1 sudah
             punya add_glow r=300; bila glow renderer dipertahankan penuh,
             pakai glow=0.5-0.7 di sini agar tidak dobel berlebihan.

Return dict info: anchor (ax, ay) sumbu di koordinat scene, tip (x, y) ujung
api, centroid perkiraan (x, y), height px, lean_eff, lit (bool), smoke (0..1).
Berguna untuk menyinkronkan glow renderer ke posisi/kecerahan api aktual.

Skala: semua ukuran proporsional terhadap w (kanonik 460, kecil 260).
Zoom kamera renderer terjadi sesudah komposisi, jadi tidak perlu kompensasi.
Gambar hanya di bbox lokal sekitar api/asap, bukan full-frame.
"""

import math

import numpy as np
from PIL import Image

# --- Geometri sprite base baskom-lilin-belum-menyala.png (1524x854) --------
# Anchor sumbu terukur (lihat INTEGRASI.md): titik tempat dasar api menempel,
# relatif terhadap sprite base. fx dari lebar sprite, fy dari tinggi sprite.
SPRITE_W = 1524
SPRITE_H = 854
ANCHOR_FX = 0.4961   # x = 756 / 1524 (tengah sumbu; sumbu x751-760, y150-215)
ANCHOR_FY = 0.2213   # y = 189 / 854  (dasar api sprite tegak y499 - dy310)

# Ukuran api nominal relatif lebar baskom w. Sprite tegak v1: tinggi api
# 484/1525 = 0.317*w, lebar 79/1525 = 0.052*w (sangat ramping). Prosedural
# dibuat sedikit lebih lebar agar terbaca di w kecil, tinggi hampir sama.
FLAME_H = 0.305      # x w  (140 px @ w=460, 79 px @ w=260)
FLAME_W = 0.068      # x w  (31 px @ w=460, 18 px @ w=260) lebar maks badan


def wick_anchor(cx, base, w):
    """Koordinat scene (ax, ay) titik sumbu untuk baskom di (cx, base, w)."""
    h = w * SPRITE_H / SPRITE_W
    return cx + (ANCHOR_FX - 0.5) * w, base - h + ANCHOR_FY * h


def _noise(t, seed, k=0):
    """Noise halus multi-frekuensi deterministik, kisaran kira-kira -1..1.

    Jumlah sinus frekuensi tak-harmonis; fase diturunkan dari seed+k.
    """
    p = seed * 12.9898 + k * 78.233
    return (
        0.46 * math.sin(2 * math.pi * 1.31 * t + p)
        + 0.28 * math.sin(2 * math.pi * 2.87 * t + p * 1.7 + 1.3)
        + 0.16 * math.sin(2 * math.pi * 5.43 * t + p * 2.3 + 4.1)
        + 0.10 * math.sin(2 * math.pi * 11.9 * t + p * 3.1 + 2.2)
    )


def _smoothstep(a, b, x):
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3 - 2 * u)


def _flame_state(t, mode, lean, amp, extinguish_t, seed):
    """Hitung parameter api sesaat. Return dict; lit=False bila mati."""
    lean = max(-1.0, min(1.0, float(lean)))
    amp = max(0.0, float(amp))
    st = {"lit": True, "h_mul": 1.0, "w_mul": 1.0, "lean_eff": 0.0,
          "sway": 0.0, "alpha": 1.0, "tremble": 0.0, "smoke": 0.0,
          "ember": 0.0, "smoke_age": None, "smoke_lean": 0.0}

    if mode == "belum-menyala":
        st["lit"] = False
        return st

    if mode == "padam":
        if extinguish_t is None:
            # Keadaan lama sesudah padam: wisp sangat tipis + bara hampir mati.
            st.update(lit=False, smoke=0.30, ember=0.18, smoke_age=None,
                      smoke_lean=lean)
            return st
        dt = t - extinguish_t
        if dt >= 0:
            st.update(
                lit=False,
                smoke=float(np.exp(-dt / 1.55)) if dt < 4.5 else 0.0,
                ember=float(np.exp(-dt / 0.85)) if dt < 3.0 else 0.0,
                smoke_age=dt, smoke_lean=lean,
            )
            return st
        if dt > -0.9:
            # 0.9 dtk terakhir: memanjang-menipis -> gemetar -> menyusut mati.
            p = (dt + 0.9) / 0.9                      # 0..1 menuju mati
            # menyusut dulu, lalu memanjang-menipis (puncak p~0.62),
            # terakhir runtuh dan mati tepat di extinguish_t
            shrink = 1.0 - 0.18 * _smoothstep(0.0, 0.35, p)
            elong = math.exp(-((p - 0.62) / 0.20) ** 2)
            collapse = _smoothstep(0.72, 1.0, p)
            st["h_mul"] = shrink * (1.0 + 0.30 * elong) * (1.0 - 0.85 * collapse)
            st["w_mul"] = (1.0 - 0.25 * _smoothstep(0.0, 0.40, p)) \
                * (1.0 - 0.32 * elong) * (1.0 - 0.50 * collapse)
            st["alpha"] = 1.0 - 0.85 * _smoothstep(0.78, 1.0, p)
            st["tremble"] = 0.25 + 0.75 * p
            st["lean_eff"] = lean * 0.7 + 0.30 * p * _noise(t * 2.7, seed, 5)
            st["sway"] = 0.35 * p
            return st
        # jauh sebelum padam: jatuh ke perilaku hidup di bawah (tegak/lean)

    # --- api hidup: tegak / bergoyang / padam-sebelum-waktunya -------------
    n_h = _noise(t, seed, 1)
    n_w = _noise(t, seed, 2)
    n_l = _noise(t, seed, 3)
    if mode == "bergoyang":
        # Condong rata-rata besar ke arah lean + osilasi tidak stabil.
        # amp kecil (0.35) = goyang halus; amp besar = hebat, kadang
        # hampir roboh lalu tegak lagi.
        osc = (0.34 * math.sin(2 * math.pi * 1.63 * t + seed)
               + 0.20 * math.sin(2 * math.pi * 3.71 * t + seed * 2.1)
               + 0.22 * n_l)
        st["lean_eff"] = lean * (0.82 + 0.18 * _noise(t, seed, 4)) \
            + amp * osc * (0.55 if lean else 1.0)
        st["h_mul"] = 1.0 + 0.07 * amp * n_h \
            - 0.20 * min(1.0, abs(st["lean_eff"])) * min(amp, 1.2)
        st["w_mul"] = 1.0 + 0.10 * amp * n_w \
            - 0.16 * min(1.0, abs(st["lean_eff"]))
        st["sway"] = 0.30 * amp
        st["tremble"] = 0.35 * amp
    else:  # tegak (dan padam jauh sebelum extinguish_t)
        a = 0.45 + 0.55 * amp          # amp=1 -> flicker penuh normal
        st["lean_eff"] = lean * 0.35 + 0.055 * a * n_l
        st["h_mul"] = 1.0 + 0.065 * a * n_h
        st["w_mul"] = 1.0 + 0.09 * a * n_w
        st["sway"] = 0.10 * a
        st["tremble"] = 0.12 * a
    st["lean_eff"] = max(-1.35, min(1.35, st["lean_eff"]))
    return st


def _draw_flame_field(arr, ax, ay, w, t, st, seed, glow):
    """Gambar badan api + halo ke arr float32 HxWx3 (RGB) di bbox lokal.

    Semua profil vertikal dihitung sebagai vektor kolom (bukan full-frame
    2D per operasi) — kunci performa di bbox lokal.
    """
    H = FLAME_H * w * st["h_mul"]
    Wd = FLAME_W * w * st["w_mul"]
    lean_px = st["lean_eff"] * 0.68 * H       # geser ujung api
    glow_r = 0.30 * w * glow
    x_lo = int(math.floor(ax - max(Wd, glow_r) - abs(lean_px) - 8))
    x_hi = int(math.ceil(ax + max(Wd, glow_r) + abs(lean_px) + 8))
    y_lo = int(math.floor(ay - H - max(glow_r * 0.8, 10)))
    y_hi = int(math.ceil(ay + 0.10 * w))
    fh, fw = arr.shape[:2]
    x0, x1 = max(0, x_lo), min(fw, x_hi)
    y0, y1 = max(0, y_lo), min(fh, y_hi)
    if x1 <= x0 or y1 <= y0:
        return (ax, ay - H), (ax, ay - 0.4 * H)
    xs = np.arange(x0, x1, dtype=np.float32)[None, :]          # baris
    ys = np.arange(y0, y1, dtype=np.float32)[:, None]          # kolom
    # v: 0 di dasar api (sumbu), 1 di ujung. Sedikit di bawah 0 = perut api
    # membulat menutupi ujung sumbu.
    v = (ay - ys) / H                                          # kolom
    vc = np.clip(v, 0.0, 1.0)
    # garis tengah api: dasar tetap di sumbu, makin ke ujung makin condong;
    # sway = gelombang berjalan ke atas (ujung bergoyang, dasar diam).
    bend = lean_px * vc ** 1.4
    sway = (st["sway"] * 0.16 * H * vc ** 2
            * np.sin(2 * math.pi * (1.9 * t - 0.85 * vc) + seed * 1.7))
    trem = (st["tremble"] * 0.020 * H * vc
            * math.sin(2 * math.pi * 13.7 * t + seed))
    cx_line = ax + bend + sway + trem                          # kolom
    # profil lebar tetes: nol di ujung, maks di v~0.30, membulat di dasar.
    prof = (vc ** 0.52) * ((1 - vc) ** 1.05) / 0.382
    # riak tepi berjalan: siluet tidak pernah kaku/mengembang seragam
    ripple = 1.0 + 0.07 * np.sin(2 * math.pi * (2.6 * vc - 2.2 * t) + seed) \
        + 0.05 * np.sin(2 * math.pi * (5.1 * vc - 3.7 * t) + seed * 2.0)
    half = np.maximum(0.5 * Wd * prof * ripple, 0.6)           # kolom
    d = np.abs(xs - cx_line) / half                            # 2D
    in_v = _smoothstep(-0.10, -0.015, v) * (1 - _smoothstep(0.985, 1.03, v))
    body = (1 - _smoothstep(0.55, 1.02, d)) * in_v
    # inti terang: lebih sempit, hanya 60% tinggi bawah-tengah
    core_v = _smoothstep(-0.02, 0.10, v) * (1 - _smoothstep(0.42, 0.68, v))
    core = (1 - _smoothstep(0.0, 0.62, d)) * core_v
    # pangkal biru sangat tipis khas api lilin (subtil, gaya ilustrasi)
    blue = (1 - _smoothstep(0.0, 0.85, d)) \
        * ((1 - _smoothstep(0.0, 0.13, v)) * _smoothstep(-0.08, -0.01, v))

    alpha = np.clip(body * 0.96, 0, 1) * st["alpha"]
    # ramp warna: tepi oranye tua -> badan oranye -> inti kuning pucat
    edge = np.array([214, 84, 18], np.float32)
    mid = np.array([252, 140, 26], np.float32)
    hot = np.array([255, 214, 110], np.float32)
    pale = np.array([255, 243, 196], np.float32)
    m1 = np.clip(1 - d, 0, 1)[..., None]
    col = edge + (mid - edge) * m1
    cm = np.clip(core, 0, 1)[..., None]
    col = col * (1 - cm) + hot * cm
    cm2 = np.clip((core - 0.55) * 1.6, 0, 1)[..., None]
    col = col * (1 - cm2) + pale * cm2
    bm = np.clip(blue * 0.55, 0, 1)[..., None]
    col = col * (1 - bm) + np.array([70, 110, 235], np.float32) * bm

    sub = arr[y0:y1, x0:x1]
    a3 = alpha[..., None]
    sub[:] = col * a3 + sub * (1 - a3)

    # halo hangat lokal (aditif, lembut) — menyatu dengan glow renderer;
    # pusat mengikuti centroid api, kecerahan ikut flicker tinggi api.
    if glow > 0.01:
        gx = ax + lean_px * 0.38
        gy = ay - 0.42 * H
        dist = np.sqrt((xs - gx) ** 2 + (ys - gy) ** 2) / max(glow_r, 1.0)
        halo = np.clip(1 - dist, 0, 1) ** 2.2
        halo *= 0.16 * st["alpha"] * (0.92 + 0.10 * _noise(t, seed, 6))
        sub[:] = sub + halo[..., None] * np.array([255, 166, 74], np.float32)

    tip_x = ax + lean_px + st["sway"] * 0.16 * H \
        * math.sin(2 * math.pi * (1.9 * t - 0.85) + seed * 1.7)
    cent_x = ax + lean_px * 0.40
    return (tip_x, ay - H), (cent_x, ay - 0.40 * H)


def _draw_smoke_ember(arr, ax, ay, w, t, st, seed):
    """Asap membubung + bara sumbu. Partikel deterministik fungsi waktu."""
    age = st["smoke_age"]           # None = wisp kontinu keadaan lama
    strength = st["smoke"]
    if strength > 0.003:
        rise_max = 0.44 * w
        n = 30
        # bbox asap
        x_lo, x_hi = int(ax - 0.34 * w), int(ax + 0.34 * w)
        y_lo, y_hi = int(ay - rise_max - 0.16 * w), int(ay + 0.05 * w)
        fh, fw = arr.shape[:2]
        x0, x1 = max(0, x_lo), min(fw, x_hi)
        y0, y1 = max(0, y_lo), min(fh, y_hi)
        if x1 > x0 and y1 > y0:
            smoke_a = np.zeros((y1 - y0, x1 - x0), np.float32)
            # kolom wisp kontinu dari sumbu ke atas (menyambungkan asap
            # partikel ke sumbu; tanpa ini asap tampak melayang terpisah)
            col_h = rise_max * (1.0 if age is None
                                else min(1.0, 0.30 + age / 1.3))
            xs = np.arange(x0, x1, dtype=np.float32)[None, :]
            ys = np.arange(y0, y1, dtype=np.float32)[:, None]
            frac = np.clip((ay - ys) / max(col_h, 1.0), 0.0, 1.0)  # kolom
            center = ax + st.get("smoke_lean", 0.0) * 0.10 * w * frac ** 1.5 \
                + 0.030 * w * frac * np.sin(
                    2 * math.pi * (0.45 * t - 1.15 * frac) + seed)
            sigma = (0.007 + 0.028 * frac) * w
            col_a = np.exp(-((xs - center) ** 2) / (2 * sigma ** 2))
            bands = 0.72 + 0.28 * np.sin(
                2 * math.pi * (3.0 * frac - 0.85 * t) + seed)
            col_a *= (0.42 * strength * (1 - frac) ** 0.85 * bands
                      * _smoothstep(0.0, 0.04, frac)
                      * (1 - _smoothstep(0.78, 1.0, frac)))
            smoke_a += col_a.astype(np.float32)
            for i in range(n):
                # partikel lahir bergiliran; umur partikel deterministik.
                # age!=None: lahir di age=i*0.085 (emisi ~2.5 dtk sesudah mati)
                # age None : siklus kontinu periode 2.55 dtk (wisp sisa)
                if age is not None:
                    pa = age - i * 0.085
                else:
                    pa = (t + i * 0.085) % 2.55
                life = 2.3
                if pa < 0 or pa > life:
                    continue
                u = pa / life
                # naik melambat, melebar, berkelok halus makin ke atas
                py = ay - rise_max * (1 - (1 - u) ** 1.25)
                drift = (0.034 * w * u * math.sin(seed + i * 0.7)
                         + 0.035 * w * u * math.sin(2 * math.pi * (0.45 * pa)
                                                    + i * 1.31 + seed))
                px = ax + drift
                rad = (0.016 + 0.056 * u) * w
                env = math.sin(math.pi * min(u * 1.18, 1.0)) ** 1.3
                amp = 0.30 * strength * env
                if amp < 0.002:
                    continue
                # gaussian hanya di sub-bbox partikel (performa)
                sx0 = max(x0, int(px - rad * 2)); sx1 = min(x1, int(px + rad * 2))
                sy0 = max(y0, int(py - rad * 2)); sy1 = min(y1, int(py + rad * 2))
                if sx1 <= sx0 or sy1 <= sy0:
                    continue
                yy, xx = np.mgrid[sy0:sy1, sx0:sx1].astype(np.float32)
                g = np.exp(-(((xx - px) ** 2 + (yy - py) ** 2)
                             / (2 * (rad * 0.62) ** 2)))
                smoke_a[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] += amp * g
            smoke_a = np.clip(smoke_a, 0, 0.62)
            # asap abu kebiruan terang tipis: terbaca di latar gelap,
            # tidak jadi gumpalan putih
            col = np.array([170, 182, 194], np.float32)
            sub = arr[y0:y1, x0:x1]
            a3 = smoke_a[..., None]
            sub[:] = col[None, None, :] * a3 + sub * (1 - a3)

    ember = st["ember"]
    if ember > 0.003:
        # bara oranye kecil di ujung sumbu, berdenyut saat memudar
        pulse = 0.82 + 0.18 * math.sin(2 * math.pi * 2.3 * t + seed)
        rad = max(1.8, 0.014 * w)
        glow_r = 0.055 * w
        x0 = max(0, int(ax - glow_r * 2)); x1 = min(arr.shape[1], int(ax + glow_r * 2))
        y0 = max(0, int(ay - glow_r * 2)); y1 = min(arr.shape[0], int(ay + glow_r * 2))
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dist2 = (xx - ax) ** 2 + (yy - ay) ** 2
        core = np.exp(-dist2 / (2 * rad ** 2))
        halo = np.exp(-dist2 / (2 * glow_r ** 2))
        add = (core * 1.0 + halo * 0.30) * ember * pulse
        warm = np.array([255, 116, 30], np.float32)
        sub = arr[y0:y1, x0:x1]
        sub[:] = sub + add[..., None] * warm[None, None, :]


def flame_info(cx, base, w, t, mode, lean=0.0, amp=1.0,
               extinguish_t=None, seed=7):
    """Keadaan api sesaat tanpa menggambar (untuk glow renderer, dsb.).

    Return dict: anchor, lit, lean_eff, height px, alpha, smoke, ember,
    centroid perkiraan. Deterministik, sama seperti yang digambar
    draw_flame pada parameter yang sama.
    """
    ax, ay = wick_anchor(cx, base, w)
    st = _flame_state(float(t), mode, lean, amp, extinguish_t, seed)
    h = FLAME_H * w * st["h_mul"] if st["lit"] else 0.0
    return {"anchor": (ax, ay), "lit": st["lit"],
            "lean_eff": st["lean_eff"], "height": h,
            "alpha": st["alpha"] if st["lit"] else 0.0,
            "smoke": st["smoke"], "ember": st["ember"],
            "centroid": (ax + st["lean_eff"] * 0.68 * h * 0.40,
                         ay - 0.40 * h)}


def draw_flame(frame_rgba, cx, base, w, t, mode, lean=0.0, amp=1.0,
               extinguish_t=None, seed=7, glow=1.0):
    """Gambar api/asap/bara prosedural di atas frame. Lihat docstring modul.

    Mengembalikan dict info; frame dimodifikasi in-place.
    """
    if mode not in ("tegak", "bergoyang", "padam", "belum-menyala"):
        raise ValueError(f"mode tidak dikenal: {mode!r}")
    ax, ay = wick_anchor(cx, base, w)
    info = {"anchor": (ax, ay), "tip": (ax, ay), "centroid": (ax, ay),
            "height": 0.0, "lean_eff": 0.0, "lit": False, "smoke": 0.0}
    if mode == "belum-menyala":
        return info
    st = _flame_state(float(t), mode, lean, amp, extinguish_t, seed)
    info.update(lean_eff=st["lean_eff"], lit=st["lit"], smoke=st["smoke"])

    # bbox lokal saja (bukan full-frame) — kunci performa <30 ms/frame
    x_lo, x_hi, y_lo, y_hi = ax, ax, ay, ay + 0.12 * w
    if st["smoke"] > 0 or st["ember"] > 0:
        x_lo, x_hi = ax - 0.36 * w, ax + 0.36 * w
        y_lo = ay - 0.62 * w
    if st["lit"]:
        H = FLAME_H * w * st["h_mul"]
        reach = max(FLAME_W * w, 0.30 * w * glow) \
            + abs(st["lean_eff"]) * 0.68 * H + 10
        x_lo, x_hi = min(x_lo, ax - reach), max(x_hi, ax + reach)
        y_lo = min(y_lo, ay - H - 0.26 * w * glow - 10)
    is_pil = isinstance(frame_rgba, Image.Image)
    fw, fh = (frame_rgba.size if is_pil
              else (frame_rgba.shape[1], frame_rgba.shape[0]))
    x0, x1 = max(0, int(math.floor(x_lo))), min(fw, int(math.ceil(x_hi)))
    y0, y1 = max(0, int(math.floor(y_lo))), min(fh, int(math.ceil(y_hi)))
    if x1 <= x0 or y1 <= y0:
        return info
    if is_pil:
        crop = frame_rgba.crop((x0, y0, x1, y1)).convert("RGBA")
        arr = np.array(crop).astype(np.float32)
    else:
        arr = np.asarray(frame_rgba[y0:y1, x0:x1]).astype(np.float32)
    rgb = arr[..., :3]
    lax, lay = ax - x0, ay - y0       # anchor relatif crop

    if st["lit"]:
        tip, cent = _draw_flame_field(rgb, lax, lay, w, float(t), st,
                                      seed, glow)
        info.update(tip=(tip[0] + x0, tip[1] + y0),
                    centroid=(cent[0] + x0, cent[1] + y0),
                    height=FLAME_H * w * st["h_mul"])
    if st["smoke"] > 0 or st["ember"] > 0:
        _draw_smoke_ember(rgb, lax, lay, w, float(t), st, seed)

    out = np.clip(arr, 0, 255).astype(np.uint8)
    if is_pil:
        frame_rgba.paste(Image.fromarray(out, "RGBA"), (x0, y0))
    else:
        frame_rgba[y0:y1, x0:x1] = out
    return info
