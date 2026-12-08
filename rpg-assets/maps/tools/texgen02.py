"""
Procedural PBR texture set for region02_blighted_village.

Reuses the region01 generators for the shared stone / cobble / iron / bark sets and
adds the swamp-and-village sets:
    swamp_mud, moss_stone, plaster, timber, shingle, thatch, water,
    reed (alpha card), willow (alpha card), tuft (alpha card)

Usage: python3 texgen02.py <textures_out_dir>
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import texgen as T

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "textures")
os.makedirs(OUT, exist_ok=True)
RNG = np.random.default_rng(91324)

ss = T.ss
fbm = T.fbm
vnoise = T.vnoise
cracks = T.cracks
grain_field = T.grain_field
contrast = T.contrast
save_maps = T.save_maps


def mix3(col, target, m):
    t = np.array(target, np.float32)
    return col * (1 - m[..., None]) + t[None, None, :] * m[..., None]


# ---------------------------------------------------------------- swamp mud
def swamp_mud(name="swamp_mud", size=1024, meters=6.0):
    h = w = size
    big = fbm(h, w, 4, RNG, 5)
    mid = fbm(h, w, 12, RNG, 5)
    fine = fbm(h, w, 90, RNG, 4)
    micro = fbm(h, w, 250, RNG, 3)
    wet = ss((fbm(h, w, 3, RNG, 4) - 0.40) / 0.22)
    pud = ss((wet - 0.78) / 0.07)
    rut = ss((fbm(h, w, 9, RNG, 3, aniso=0.22) - 0.56) / 0.12)
    rot = ss((fbm(h, w, 6, RNG, 4) - 0.52) / 0.18)
    alg = wet * ss((fbm(h, w, 14, RNG, 4) - 0.54) / 0.20)
    spk = ss((fbm(h, w, 190, RNG, 3) - 0.745) / 0.05)

    hgt = 0.46 + 0.16 * (mid - 0.5) + 0.06 * (fine - 0.5) + 0.03 * (micro - 0.5)
    hgt -= 0.10 * rut + 0.16 * pud + 0.05 * wet
    hgt += 0.12 * spk

    col = np.ones((h, w, 3), np.float32) * np.array([0.058, 0.047, 0.034], np.float32)
    col *= (0.55 + 1.0 * big)[..., None]
    col *= (1 + 0.95 * (fine - 0.5))[..., None]
    col *= (1 + 0.55 * (micro - 0.5))[..., None]
    col = mix3(col, (0.024, 0.030, 0.014), np.clip(rot * 0.75, 0, 1))
    col = mix3(col, (0.040, 0.064, 0.026), np.clip(alg * 0.85, 0, 1))
    col = mix3(col, (0.145, 0.138, 0.118), np.clip(spk * 0.9, 0, 1))
    col *= (1 - 0.55 * pud[..., None] * 0.5)                 # puddles read darker
    cr = cracks(size, 14, RNG, 1, 2, (0.05, 0.30))
    col *= (1 - 0.45 * cr[..., None])
    hgt -= 0.22 * cr

    rough = 0.93 - 0.55 * wet - 0.20 * pud + 0.05 * (fine - 0.5) - 0.06 * alg
    rough = np.clip(rough, 0.14, 1.0)
    save_maps(name, col, rough, hgt, 2.0)


# ---------------------------------------------------------------- mossy village stone
def moss_stone(name="moss_stone", size=1024, meters=3.2):
    T.stone_ashlar(name, size, meters, 7, 4, (0.170, 0.163, 0.145), moss=0.95,
                   joint_px=6, rng=RNG, dark=1.25, high_detail=True)


# ---------------------------------------------------------------- lime plaster infill
def plaster(name="plaster", size=1024, meters=3.0):
    h = w = size
    big = fbm(h, w, 4, RNG, 5)
    fine = fbm(h, w, 70, RNG, 4)
    micro = fbm(h, w, 240, RNG, 3)
    stain = ss((fbm(h, w, 4, RNG, 5, aniso=0.35) - 0.44) / 0.30)
    fell = ss((fbm(h, w, 7, RNG, 4) - 0.665) / 0.055)
    grime = ss((fbm(h, w, 16, RNG, 4) - 0.60) / 0.16)

    hgt = 0.62 + 0.08 * (big - 0.5) + 0.05 * (fine - 0.5) + 0.03 * (micro - 0.5)
    hgt -= 0.40 * fell
    col = np.ones((h, w, 3), np.float32) * np.array([0.335, 0.310, 0.262], np.float32)
    col *= (0.80 + 0.45 * big)[..., None]
    col *= (1 + 0.55 * (fine - 0.5))[..., None]
    col *= (1 + 0.30 * (micro - 0.5))[..., None]
    col *= (1 - 0.55 * stain[..., None])
    col *= (1 - 0.30 * grime[..., None])
    # exposed lath / stone where the plaster has fallen away
    lath = 0.5 + 0.5 * np.sin(np.arange(h)[:, None] * 1.35 + fine * 4)
    under = np.ones((h, w, 3), np.float32) * np.array([0.085, 0.072, 0.056], np.float32)
    under *= (0.55 + 0.8 * lath * 0.6 + 0.5 * fine)[..., None]
    col = col * (1 - fell[..., None] * 0.95) + under * fell[..., None] * 0.95
    cr = cracks(size, 34, RNG, 1, 3, (0.05, 0.40))
    halo = np.asarray(Image.fromarray((cr * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(2.0)), dtype=np.float32) / 255.0
    col *= (1 - 0.55 * cr[..., None]) * (1 - 0.18 * halo[..., None])
    hgt -= 0.55 * cr + 0.08 * halo
    # a little moss creeping up from the damp base
    moss = ss((fbm(h, w, 8, RNG, 4) - 0.62) / 0.12) * 0.45
    col = mix3(col, (0.052, 0.078, 0.026), moss)
    rough = np.clip(0.90 + 0.06 * fine + 0.05 * fell, 0.55, 1.0)
    save_maps(name, col, rough, hgt, 1.5)


# ---------------------------------------------------------------- old timber
def timber(name="timber", size=1024, meters=2.6):
    h = w = size
    g1 = fbm(h, w, 10, RNG, 5, aniso=0.10)
    g2 = fbm(h, w, 42, RNG, 4, aniso=0.08)
    fine = fbm(h, w, 150, RNG, 3, aniso=0.35)
    rings = 0.5 + 0.5 * np.sin(g1 * 46.0 + g2 * 7.0)
    split = ss((np.abs(g2 - 0.5) * 2.8 - 0.72) / 0.20)
    silver = ss((fbm(h, w, 5, RNG, 4) - 0.48) / 0.30)
    rotm = ss((fbm(h, w, 7, RNG, 4) - 0.58) / 0.16)

    hgt = 0.52 + 0.30 * (g1 - 0.5) + 0.10 * rings + 0.06 * (fine - 0.5) - 0.30 * split
    col = np.ones((h, w, 3), np.float32) * np.array([0.088, 0.064, 0.044], np.float32)
    col *= (0.48 + 1.35 * g1)[..., None]
    col *= (1 + 0.85 * (fine - 0.5))[..., None]
    col *= (0.90 + 0.20 * rings)[..., None]
    col = mix3(col, (0.150, 0.140, 0.124), silver * 0.55)         # sun-bleached grain
    col = mix3(col, (0.030, 0.026, 0.020), np.clip(split * 0.9, 0, 1))
    col = mix3(col, (0.036, 0.045, 0.024), np.clip(rotm * 0.7, 0, 1))
    # knots
    for _ in range(9):
        kx, ky = RNG.random() * w, RNG.random() * h
        r = 9 + RNG.random() * 16
        ys, xs = np.ogrid[:h, :w]
        d = np.sqrt(((xs - kx) / r) ** 2 + ((ys - ky) / (r * 1.5)) ** 2)
        k = ss((1.0 - d) / 0.35)
        col *= (1 - 0.45 * k[..., None])
        hgt += 0.12 * k * (1 - ss((d - 0.6) / 0.4))
    # nail heads
    for _ in range(5):
        kx, ky = RNG.random() * w, RNG.random() * h
        r = 3 + RNG.random() * 2
        ys, xs = np.ogrid[:h, :w]
        d = np.sqrt((xs - kx) ** 2 + (ys - ky) ** 2)
        k = ss((r - d) / 1.2)
        col = mix3(col, (0.115, 0.070, 0.045), k)
        hgt += 0.20 * k
    rough = np.clip(0.88 + 0.06 * fine - 0.10 * silver + 0.05 * rotm, 0.45, 1.0)
    save_maps(name, col, rough, hgt, 2.4)


# ---------------------------------------------------------------- wooden shingles
def shingle(name="shingle", size=1024, meters=2.0, rows=10, cols=8):
    h = w = size
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    rowf = V * rows
    rowi = np.floor(rowf).astype(np.int32) % rows
    fy = rowf - np.floor(rowf)
    off = (rowi % 2) * 0.5
    uu = (U + off / cols) % 1.0
    colf = uu * cols
    coli = np.floor(colf).astype(np.int32) % cols
    fx = colf - np.floor(colf)

    prof = RNG.random((rows, cols)).astype(np.float32)
    tone = RNG.random((rows, cols)).astype(np.float32)
    pid = rowi * cols + coli
    pv = prof.ravel()[pid]
    pt = tone.ravel()[pid]

    edge = np.minimum(np.minimum(fx, 1 - fx) * (w / cols), (1 - fy) * (h / rows))
    gap = ss((1.6 - edge) / 2.2)
    fine = fbm(h, w, 70, RNG, 4, aniso=0.25)
    grain = fbm(h, w, 220, RNG, 3, aniso=0.2)
    wet = ss((fbm(h, w, 5, RNG, 4) - 0.44) / 0.28)

    # the row above laps over the top of each shingle: shadow band + highlight lip
    rowshadow = ss((0.22 - fy) / 0.20)
    lip = ss((fy - 0.80) / 0.20)

    dome = 1.0 - (np.abs(fx - 0.5) ** 2 * 0.9 + np.abs(fy - 0.5) ** 2 * 0.6)
    hgt = 0.50 + 0.14 * pv + 0.16 * dome + 0.05 * (fine - 0.5) - 0.42 * gap
    hgt += 0.10 * lip - 0.06 * rowshadow
    col = np.ones((h, w, 3), np.float32) * np.array([0.062, 0.053, 0.042], np.float32)
    col *= (0.50 + 0.95 * pv)[..., None]
    col *= (0.90 + 0.22 * pt)[..., None]
    col *= (1 + 0.70 * (fine - 0.5))[..., None]
    col *= (1 + 0.45 * (grain - 0.5))[..., None]
    col *= (1 - 0.42 * rowshadow[..., None])
    col *= (1 + 0.16 * lip[..., None])
    col = mix3(col, (0.030, 0.028, 0.024), gap * 0.92)
    col = mix3(col, (0.130, 0.125, 0.110), wet * 0.30)
    moss = ss((fbm(h, w, 10, RNG, 4) - 0.50) / 0.16) * 0.70
    col = mix3(col, (0.038, 0.058, 0.022), moss * (0.45 + 0.9 * gap))
    hgt += 0.06 * moss
    rough = np.clip(0.86 + 0.08 * fine + 0.06 * gap - 0.14 * wet, 0.38, 1.0)
    save_maps(name, col, rough, hgt, 2.6)


# ---------------------------------------------------------------- rotten thatch
def thatch(name="thatch", size=512, meters=2.4):
    h = w = size
    strand = fbm(h, w, 40, RNG, 5, aniso=0.06)
    fine = fbm(h, w, 130, RNG, 4, aniso=0.08)
    layer = 0.5 + 0.5 * np.sin(np.arange(h)[:, None] / h * math.tau * 9 + strand * 6)
    hole = ss((fbm(h, w, 9, RNG, 4) - 0.63) / 0.10)
    moss = ss((fbm(h, w, 12, RNG, 4) - 0.50) / 0.18)

    hgt = 0.5 + 0.35 * (strand - 0.5) + 0.12 * (fine - 0.5) + 0.10 * layer - 0.45 * hole
    col = np.ones((h, w, 3), np.float32) * np.array([0.135, 0.108, 0.062], np.float32)
    col *= (0.50 + 1.25 * strand)[..., None]
    col *= (1 + 0.9 * (fine - 0.5))[..., None]
    col *= (0.85 + 0.30 * layer)[..., None]
    col = mix3(col, (0.028, 0.026, 0.020), hole)
    col = mix3(col, (0.050, 0.074, 0.026), moss * 0.6)
    rough = np.clip(0.94 + 0.05 * fine, 0.6, 1.0)
    save_maps(name, col, rough, hgt, 2.2)


# ---------------------------------------------------------------- marsh turf
def marsh_ground(name="marsh_ground", size=1024, meters=7.0):
    h = w = size
    big = fbm(h, w, 3, RNG, 5)
    mid = fbm(h, w, 11, RNG, 5)
    fine = fbm(h, w, 90, RNG, 4)
    micro = fbm(h, w, 300, RNG, 3)
    turf = ss((fbm(h, w, 8, RNG, 4) - 0.46) / 0.20)
    rot = ss((fbm(h, w, 5, RNG, 4) - 0.54) / 0.18)
    straw = ss((fbm(h, w, 140, RNG, 3) - 0.64) / 0.06) * 0.55
    hgt = 0.4 * mid + 0.1 * fine + 0.10 * turf - 0.08 * rot + 0.05 * straw
    base = np.array([0.052, 0.056, 0.030], np.float32)      # wet olive turf
    dirt = np.array([0.082, 0.068, 0.046], np.float32)
    col = ones = np.ones((h, w, 3), np.float32)
    col = col * dirt[None, None, :] * (1 - turf[..., None]) + col * base[None, None, :] * turf[..., None]
    col *= (0.55 + 1.0 * big)[..., None]
    col *= (1 + 1.1 * (fine - 0.5))[..., None]
    col *= (1 + 0.55 * (micro - 0.5))[..., None]
    col = mix3(col, (0.028, 0.034, 0.016), np.clip(rot * 0.8, 0, 1))
    col = mix3(col, (0.105, 0.090, 0.055), np.clip(straw, 0, 1))
    col = mix3(col, (0.11, 0.105, 0.095), np.clip(ss((fbm(h, w, 60, RNG, 3) - 0.74) / 0.05) * 0.8, 0, 1))
    rough = np.clip(0.94 + 0.04 * fine - 0.05 * turf, 0.55, 1.0)
    save_maps(name, col, rough, hgt, 1.5)


# ---------------------------------------------------------------- swamp water
def water(name="water", size=512):
    h = w = size
    rip1 = fbm(h, w, 5, RNG, 3)
    rip2 = fbm(h, w, 13, RNG, 3)
    rip3 = fbm(h, w, 30, RNG, 2)
    hgt = 0.70 * rip1 + 0.24 * rip2 + 0.06 * rip3
    sheen = ss((fbm(h, w, 6, RNG, 4) - 0.46) / 0.30)
    col = np.ones((h, w, 3), np.float32) * np.array([0.010, 0.015, 0.013], np.float32)
    col *= (0.65 + 0.7 * rip1)[..., None]
    col = mix3(col, (0.020, 0.032, 0.016), sheen * 0.30)
    rough = np.clip(0.035 + 0.055 * sheen + 0.03 * rip2, 0.02, 0.14)
    save_maps(name, col, rough, hgt, 0.9)


# ---------------------------------------------------------------- alpha cards
def _alpha_save(name, rgba):
    Image.fromarray(rgba, "RGBA").save(os.path.join(OUT, f"{name}.png"))
    print("wrote", name, rgba.shape[1], "x", rgba.shape[0], "(alpha)")


def reed_card(name="reed", size=512):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rr = np.random.default_rng(4412)
    for i in range(70):
        x0 = 40 + rr.random() * (size - 80)
        hgt = size * (0.45 + rr.random() * 0.52)
        lean = (rr.random() - 0.5) * 60
        wdt = 2 + rr.random() * 3
        shade = 0.55 + rr.random() * 0.5
        g = (int(70 * shade), int(88 * shade), int(38 * shade), 255)
        pts_l, pts_r = [], []
        steps = 9
        for k in range(steps + 1):
            t = k / steps
            cx = x0 + lean * t * t
            cy = size - 4 - hgt * t
            taper = wdt * (1 - 0.72 * t)
            pts_l.append((cx - taper, cy))
            pts_r.append((cx + taper, cy))
        d.polygon(pts_l + pts_r[::-1], fill=g)
        # seed head on some stems
        if i % 4 == 0:
            cx = x0 + lean
            cy = size - 4 - hgt
            r = 4 + rr.random() * 3
            d.ellipse([cx - r, cy - r * 2.4, cx + r, cy + r * 0.6],
                      fill=(int(74 * shade), int(52 * shade), int(30 * shade), 255))
    # dry blades at the base
    for i in range(28):
        x0 = 30 + rr.random() * (size - 60)
        hgt = size * (0.18 + rr.random() * 0.26)
        lean = (rr.random() - 0.5) * 90
        shade = 0.6 + rr.random() * 0.5
        d.line([(x0, size - 4), (x0 + lean * 0.5, size - 4 - hgt * 0.6), (x0 + lean, size - 4 - hgt)],
               fill=(int(120 * shade), int(96 * shade), int(52 * shade), 235), width=3)
    rgba = np.asarray(img, dtype=np.uint8)
    _alpha_save(name, rgba)


def willow_card(name="willow", size=512):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rr = np.random.default_rng(771)
    for i in range(210):
        x0 = 10 + rr.random() * (size - 20)
        y0 = rr.random() * size * 0.20
        length = size * (0.55 + rr.random() * 0.45)
        lean = (rr.random() - 0.5) * 34
        shade = 0.45 + rr.random() * 0.65
        col = (int(62 * shade), int(84 * shade), int(38 * shade), 255)
        pts = []
        for k in range(8):
            t = k / 7
            pts.append((x0 + lean * t * t + math.sin(t * 4 + i) * 4, y0 + length * t))
        d.line(pts, fill=col, width=2 if i % 3 else 3)
        # leaves along the strand
        for k in range(1, 8):
            t = k / 8
            px = x0 + lean * t * t + math.sin(t * 4 + i) * 4
            py = y0 + length * t
            r = 2.4 + rr.random() * 1.8
            d.ellipse([px - r, py - r * 1.5, px + r, py + r * 0.7], fill=col)
    rgba = np.asarray(img, dtype=np.uint8)
    _alpha_save(name, rgba)


def tuft_card(name="tuft", size=256):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rr = np.random.default_rng(1310)
    for i in range(46):
        x0 = size * 0.5 + (rr.random() - 0.5) * size * 0.75
        hgt = size * (0.30 + rr.random() * 0.62)
        lean = (rr.random() - 0.5) * 40
        shade = 0.5 + rr.random() * 0.6
        col = (int(64 * shade), int(80 * shade), int(36 * shade), 255)
        d.line([(x0, size - 2), (x0 + lean * 0.4, size - 2 - hgt * 0.55),
                (x0 + lean, size - 2 - hgt)], fill=col, width=2 + int(rr.random() * 2))
    rgba = np.asarray(img, dtype=np.uint8)
    _alpha_save(name, rgba)


if __name__ == "__main__":
    which = sys.argv[2] if len(sys.argv) > 2 else "all"
    if which in ("all", "mud"):
        swamp_mud()
    if which in ("all", "stone"):
        moss_stone()
    if which in ("all", "plaster"):
        plaster()
    if which in ("all", "timber"):
        timber()
    if which in ("all", "shingle"):
        shingle()
    if which in ("all", "thatch"):
        thatch()
    if which in ("all", "water"):
        water()
    if which in ("all", "turf"):
        marsh_ground()
    if which in ("all", "alpha"):
        reed_card()
        willow_card()
        tuft_card()
    print("R2 TEX DONE ->", OUT)
