"""
Procedural PBR texture set generator for region01_ruined_citadel.
Writes BaseColor (sRGB), Roughness (linear), Normal (tangent, OpenGL +Y) PNGs.
Pure numpy + PIL, tileable 2D patterns.

Authoring note: all albedo values below are LINEAR (physically plausible stone
albedo 0.06-0.25). They are converted to sRGB only at save time.
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else "textures"
os.makedirs(OUT, exist_ok=True)
RNG = np.random.default_rng(20261209)


def ss(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def vnoise(h, w, cy, cx, rng):
    g = rng.random((cy, cx)).astype(np.float32)
    ys = (np.arange(h, dtype=np.float32) + 0.5) / h * cy
    xs = (np.arange(w, dtype=np.float32) + 0.5) / w * cx
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    fy = ss(ys - y0)[:, None]
    fx = ss(xs - x0)[None, :]
    y1 = (y0 + 1) % cy
    x1 = (x0 + 1) % cx
    a = g[np.ix_(y0 % cy, x0 % cx)]
    b = g[np.ix_(y0 % cy, x1)]
    c = g[np.ix_(y1, x0 % cx)]
    d = g[np.ix_(y1, x1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(h, w, cells, rng, oct_n=5, pers=0.5, lac=2.0, aniso=1.0):
    tot = np.zeros((h, w), np.float32)
    amp, norm, c = 1.0, 0.0, float(cells)
    for _ in range(oct_n):
        ci = max(2, int(round(c)))
        cj = max(2, int(round(c * aniso)))
        tot += amp * vnoise(h, w, cj, ci, rng)
        norm += amp
        amp *= pers
        c *= lac
    return tot / norm


def contrast(x, k=1.0, mid=0.5):
    return np.clip((x - mid) * k + mid, 0, 1)


def normal_from_height(hgt, strength=1.0):
    dx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 0.5
    dy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 0.5
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(hgt)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.clip(np.stack([nx / l, ny / l, nz / l], -1) * 0.5 + 0.5, 0, 1)


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def grain_field(h, w, rng):
    """1-2px surface grain, slightly softened."""
    a = rng.random((h, w)).astype(np.float32)
    img = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    g = np.asarray(img, dtype=np.float32) / 255.0
    return contrast(g, 1.6, 0.5)


def save_maps(name, col, rough, hgt, nstrength=1.2, emis=None):
    h, w = hgt.shape
    Image.fromarray((to_srgb(col) * 255 + 0.5).astype(np.uint8)).convert("RGB").save(
        os.path.join(OUT, f"{name}_bc.jpg"), quality=94, subsampling=0)
    Image.fromarray((np.clip(rough, 0, 1) * 255 + 0.5).astype(np.uint8)).convert("L").save(
        os.path.join(OUT, f"{name}_rough.jpg"), quality=92)
    Image.fromarray((normal_from_height(hgt, nstrength) * 255 + 0.5).astype(np.uint8)).convert("RGB").save(
        os.path.join(OUT, f"{name}_normal.jpg"), quality=95, subsampling=0)
    if emis is not None:
        Image.fromarray((to_srgb(emis) * 255 + 0.5).astype(np.uint8)).convert("RGB").save(
            os.path.join(OUT, f"{name}_emit.jpg"), quality=92)
    print("wrote", name, w, "x", h)


def cracks(size, n, rng, wmin=1, wmax=2, length=(0.05, 0.30)):
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    for _ in range(n):
        x, y = rng.random() * size, rng.random() * size
        ang = rng.random() * math.tau
        pts = [(x, y)]
        steps = int(rng.integers(6, 18))
        step = size * (length[0] + rng.random() * (length[1] - length[0])) / steps
        for _ in range(steps):
            ang += (rng.random() - 0.5) * 1.0
            x += math.cos(ang) * step
            y += math.sin(ang) * step
            pts.append((x, y))
        d.line(pts, fill=int(150 + rng.random() * 105), width=int(rng.integers(wmin, wmax + 1)))
    return np.asarray(img, dtype=np.float32) / 255.0


def moss_layer(h, w, patch, crev, amt, col_moss):
    """Sparse moss: only damp patches and crevices. amt 0..1 overall strength."""
    damp = ss((patch - 0.58) / 0.16)
    m = np.clip(damp * 1.2 + crev * 0.55 - 0.42, 0, 1.6)
    m = ss(m / 1.0) * amt
    return m, col_moss


# ---------------------------------------------------------------- stone ashlar
def stone_ashlar(name, size=2048, meters=4.0, rows=8, cols=5,
                 tint=(0.21, 0.20, 0.175), moss=0.55, joint_px=5, rng=RNG, dark=1.0,
                 high_detail=True):
    h = w = size
    roff = rng.random(rows).astype(np.float32)
    blockv = rng.random((rows, cols)).astype(np.float32)
    blockt = rng.random((rows, cols)).astype(np.float32)
    blockr = rng.random((rows, cols)).astype(np.float32)
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    rowf = V * rows
    rowi = np.floor(rowf).astype(np.int32) % rows
    fy = rowf - np.floor(rowf)
    uu = (U + roff[rowi]) % 1.0
    colf = uu * cols
    coli = np.floor(colf).astype(np.int32) % cols
    fx = colf - np.floor(colf)

    bx = w / cols
    by = h / rows
    jx = np.minimum(fx, 1 - fx) * bx
    jy = np.minimum(fy, 1 - fy) * by
    d = np.minimum(jx, jy)
    mortar = ss((joint_px + 2.0 - d) / 3.5)

    bidx = rowi * cols + coli
    bv = blockv.ravel()[bidx]
    bt = blockt.ravel()[bidx]
    br = blockr.ravel()[bidx]

    fine = fbm(h, w, 80, rng, 5)
    micro = fbm(h, w, 320, rng, 2) if high_detail else fine
    grain = grain_field(h, w, rng)
    coarse = fbm(h, w, 5, rng, 4)
    streak = fbm(h, w, 4, rng, 5, aniso=0.10)      # vertical weather streaks
    patch = fbm(h, w, 9, rng, 4)

    dome = 1.0 - (np.abs(fx - 0.5) ** 2 * 1.2 + np.abs(fy - 0.5) ** 2 * 1.2)
    chipl = ss((fbm(h, w, 30, rng, 3) - 0.60) / 0.10)     # chipped corners
    hgt = 0.55 + 0.12 * bv + 0.16 * dome + 0.10 * (fine - 0.5) + 0.07 * (micro - 0.5)
    hgt = hgt - 0.45 * mortar - 0.16 * chipl * mortar
    hgt += 0.045 * (grain - 0.5)
    hgt -= 0.05 * ss((patch - 0.66) / 0.2)

    # albedo
    base = np.array(tint, np.float32)
    col = np.ones((h, w, 3), np.float32) * base
    col *= (0.62 + 0.85 * bv)[..., None]            # per-block tone
    col *= (1.0 + 1.15 * (fine - 0.5))[..., None]   # grain
    col *= (1.0 + 0.75 * (micro - 0.5))[..., None]
    col *= (1.0 + 0.55 * (grain - 0.5))[..., None]
    col *= (1.0 - 0.45 * streak * dark)[..., None]  # vertical soiling
    col[..., 0] *= 0.94 + 0.14 * bt                 # warm/cool blocks
    col[..., 1] *= 0.98 + 0.04 * (bt - 0.5)
    col[..., 2] *= 1.06 - 0.16 * bt
    col *= (1 - 0.28 * chipl[..., None])
    # mortar / joints (with AO falloff into the recess)
    ao = ss((joint_px + 12.0 - d) / 9.0) * (1 - mortar)
    col *= (1 - 0.30 * ao[..., None])
    mcol = np.array([0.085, 0.082, 0.072], np.float32)
    col = col * (1 - 0.92 * mortar[..., None]) + mcol * 0.92 * mortar[..., None]
    # damp base darkening
    col *= (1 - 0.18 * ss((coarse - 0.55) / 0.3)[..., None])
    # moss
    m, mcol2 = moss_layer(h, w, patch, mortar, moss, np.array([0.045, 0.075, 0.022], np.float32))
    m *= (0.5 + 0.9 * fine)
    m = np.clip(m, 0, 1)
    col = col * (1 - m[..., None] * 0.95) + mcol2 * m[..., None] * 0.95
    # pale lichen specks
    lich = ss((fbm(h, w, 55, rng, 4) - 0.70) / 0.06) * 0.45
    col = col * (1 - lich[..., None]) + np.array([0.30, 0.31, 0.26], np.float32) * lich[..., None]
    # cracks (dark line + soft AO halo)
    cr = cracks(size, 26, rng, 1, 3)
    halo = np.asarray(Image.fromarray((cr * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(2.2)), dtype=np.float32) / 255.0
    col *= (1 - 0.30 * halo[..., None])
    col *= (1 - 0.70 * cr[..., None])
    hgt -= 0.42 * cr + 0.10 * halo

    rough = 0.88 + 0.09 * fine + 0.05 * mortar - 0.10 * m + 0.03 * (bv - 0.5)
    rough = np.clip(rough, 0.35, 1.0)
    save_maps(name, col, rough, hgt, 2.2)


# ---------------------------------------------------------------- cobblestone
def cobble(name, size=1024, meters=2.4, cells=7, tint=(0.175, 0.165, 0.145), moss=0.5, wet=0.0):
    h = w = size
    rng = RNG
    pts = []
    for gy in range(cells + 1):
        for gx in range(cells + 1):
            pts.append(((gx + 0.5 + (rng.random() - 0.5) * 0.62) / cells,
                        (gy + 0.5 + (rng.random() - 0.5) * 0.62) / cells))
    pts = np.array(pts, np.float32)
    rad = 0.60 / cells

    fine = fbm(h, w, 110, rng, 5)
    micro = fbm(h, w, 300, rng, 2)
    grain = grain_field(h, w, rng)
    patch = fbm(h, w, 7, rng, 4)
    streak = fbm(h, w, 5, rng, 4, aniso=0.2)

    stone = np.zeros((h, w), np.float32)
    bv = np.zeros((h, w), np.float32)
    bt = np.zeros((h, w), np.float32)
    for i in range(len(pts)):
        px, py = pts[i]
        r = rad * (0.80 + 0.45 * rng.random())
        e = 0.74 + 0.55 * rng.random()
        ang = rng.random() * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        x0 = int((px - r * 1.4) * w); x1 = int((px + r * 1.4) * w) + 1
        y0 = int((py - r * 1.4) * h); y1 = int((py + r * 1.4) * h) + 1
        xs = np.arange(x0, x1) % w
        ys = np.arange(y0, y1) % h
        X = (xs / w)[None, :] - px
        Y = (ys / h)[:, None] - py
        X = (X + 0.5) % 1.0 - 0.5
        Y = (Y + 0.5) % 1.0 - 0.5
        Xr = X * ca + Y * sa
        Yr = -X * sa + Y * ca
        d = np.sqrt(Xr ** 2 + (Yr / e) ** 2) / r
        d *= 1.0 + 0.18 * (fine[np.ix_(ys, xs)] - 0.5)
        m = ss((1.0 - d) / 0.18)
        sub = np.ix_(ys, xs)
        better = m > stone[sub]
        stone[sub] = np.where(better, m, stone[sub])
        bv[sub] = np.where(better, rng.random(), bv[sub])
        bt[sub] = np.where(better, rng.random(), bt[sub])

    gap = 1.0 - stone
    hgt = 0.15 + stone * (0.55 + 0.10 * bv) - 0.55 * gap
    hgt += 0.08 * (fine - 0.5) + 0.05 * (micro - 0.5) + 0.05 * (grain - 0.5)
    hgt += 0.12 * stone * stone

    base = np.array(tint, np.float32)
    col = np.ones((h, w, 3), np.float32) * base
    col *= (0.55 + 1.05 * bv)[..., None]
    col *= (1 + 1.3 * (fine - 0.5))[..., None]
    col *= (1 + 0.7 * (micro - 0.5))[..., None]
    col *= (1 + 0.5 * (grain - 0.5))[..., None]
    col *= (1 - 0.40 * streak)[..., None]
    col[..., 0] *= 0.92 + 0.18 * bt
    col[..., 2] *= 1.07 - 0.16 * bt
    gcol = np.array([0.032, 0.028, 0.022], np.float32)
    col = col * (1 - 0.95 * gap[..., None]) + gcol * 0.95 * gap[..., None]
    m, mc = moss_layer(h, w, patch, gap, moss * 0.55, np.array([0.040, 0.070, 0.020], np.float32))
    m = np.clip(m * (0.55 + 0.9 * fine), 0, 1)
    col = col * (1 - m[..., None] * 0.9) + mc * m[..., None] * 0.9
    cr = cracks(size, 16, RNG, 1, 2)
    col *= (1 - 0.45 * cr[..., None])
    hgt -= 0.22 * cr

    wetm = ss((fbm(h, w, 6, RNG, 4) - 0.55) / 0.2) * wet
    rough = np.clip(0.86 + 0.10 * fine + 0.08 * gap - 0.12 * m - 0.45 * wetm * stone, 0.18, 1.0)
    save_maps(name, col, rough, hgt, 2.8)


# ---------------------------------------------------------------- rough rock
def rock(name, size=1024, meters=8.0, tint=(0.165, 0.155, 0.135), moss=0.7, strata=1.0):
    h = w = size
    big = fbm(h, w, 4, RNG, 5)
    mid = fbm(h, w, 13, RNG, 5)
    fine = fbm(h, w, 75, RNG, 4)
    micro = fbm(h, w, 240, RNG, 3)
    layer = fbm(h, w, 3, RNG, 4, aniso=0.06)
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    strata_h = np.sin(V * math.tau * 6 + layer * 5.0)
    hgt = 0.42 * big + 0.28 * mid + 0.10 * fine + 0.05 * micro
    hgt += strata * 0.10 * strata_h * (0.4 + 0.8 * big)
    hgt += 0.16 * (mid - 0.5) * np.sin(V * math.tau * 13 + big * 7)
    cr = cracks(size, 45, RNG, 1, 3, (0.1, 0.5))
    hgt -= 0.30 * cr
    col = np.ones((h, w, 3), np.float32) * np.array(tint, np.float32)
    col *= (0.55 + 1.0 * big)[..., None]
    col *= (1 + 1.2 * (fine - 0.5))[..., None]
    col *= (1 + 0.5 * (micro - 0.5))[..., None]
    col *= (1 + 0.22 * strata_h)[..., None]
    col[..., 0] *= 1.0 + 0.14 * mid
    col[..., 2] *= 1.0 - 0.12 * mid
    col *= (1 - 0.55 * cr[..., None])
    deep = ss(((1 - ss((hgt - 0.30) / 0.45)) - 0.35) / 0.4)
    m, mc = moss_layer(h, w, big, deep * 0.9, moss, np.array([0.042, 0.072, 0.020], np.float32))
    m = np.clip(m * (0.5 + 0.9 * fine), 0, 1)
    col = col * (1 - m[..., None] * 0.85) + mc * m[..., None] * 0.85
    lich = ss((fbm(h, w, 45, RNG, 4) - 0.68) / 0.06) * 0.45
    col = col * (1 - lich[..., None]) + np.array([0.31, 0.32, 0.27], np.float32) * lich[..., None]
    rough = np.clip(0.90 + 0.08 * fine - 0.08 * m, 0.45, 1.0)
    save_maps(name, col, rough, hgt, 2.0)


# ---------------------------------------------------------------- ground
def ground(name, size=1024, meters=8.0):
    h = w = size
    big = fbm(h, w, 3, RNG, 5)
    mid = fbm(h, w, 11, RNG, 5)
    fine = fbm(h, w, 90, RNG, 4)
    micro = fbm(h, w, 300, RNG, 3)
    grassm = ss((fbm(h, w, 8, RNG, 4) - 0.50) / 0.16)
    hgt = 0.4 * mid + 0.1 * fine + 0.12 * grassm
    g = np.array([0.055, 0.080, 0.028], np.float32)
    d = np.array([0.135, 0.105, 0.070], np.float32)
    col = d[None, None, :] * (1 - grassm[..., None]) + g[None, None, :] * grassm[..., None]
    col *= (0.55 + 1.0 * big)[..., None]
    col *= (1 + 1.3 * (fine - 0.5))[..., None]
    col *= (1 + 0.6 * (micro - 0.5))[..., None]
    # dry straw bits
    straw = ss((fbm(h, w, 150, RNG, 3) - 0.62) / 0.05) * (1 - grassm) * 0.5
    col = col * (1 - straw[..., None]) + np.array([0.22, 0.17, 0.09], np.float32) * straw[..., None]
    spk = ss((fbm(h, w, 200, RNG, 3) - 0.76) / 0.04)
    col = col * (1 - 0.7 * spk[..., None]) + np.array([0.19, 0.185, 0.17], np.float32) * spk[..., None] * 0.7
    hgt += 0.14 * spk + 0.06 * straw
    rough = np.clip(0.93 + 0.05 * fine - 0.04 * grassm, 0.55, 1.0)
    save_maps(name, col, rough, hgt, 1.4)


# ---------------------------------------------------------------- rusted iron
def iron(name, size=1024, meters=2.0):
    h = w = size
    base = fbm(h, w, 45, RNG, 5)
    rust = ss((fbm(h, w, 5, RNG, 5) - 0.44) / 0.18)
    flake = ss((fbm(h, w, 30, RNG, 4) - 0.55) / 0.10)
    pit = ss((fbm(h, w, 130, RNG, 4) - 0.66) / 0.08)
    hgt = 0.5 + 0.14 * base - 0.32 * pit + 0.10 * rust * flake
    col = np.ones((h, w, 3), np.float32) * np.array([0.045, 0.045, 0.048], np.float32)
    col *= (0.7 + 0.9 * base)[..., None]
    rc = np.array([0.19, 0.075, 0.028], np.float32)
    rr = np.clip(rust * (0.35 + 0.8 * flake), 0, 1)
    col = col * (1 - rr[..., None]) + rc * rr[..., None]
    col *= (1 - 0.55 * pit[..., None])
    rough = np.clip(0.45 + 0.45 * rr + 0.12 * base + 0.2 * pit, 0.28, 1.0)
    save_maps(name, col, rough, hgt, 1.8)


# ---------------------------------------------------------------- bark
def bark(name, size=512, meters=2.0):
    h = w = size
    g1 = fbm(h, w, 14, RNG, 4, aniso=0.12)
    g2 = fbm(h, w, 34, RNG, 4, aniso=0.10)
    fine = fbm(h, w, 120, RNG, 3, aniso=0.5)
    ridge = g1 * 0.65 + g2 * 0.35
    grooves = ss((np.abs(ridge - 0.5) * 2.6 - 0.55) / 0.25)
    hgt = 0.45 + 0.75 * (ridge - 0.5) + 0.12 * (fine - 0.5) - 0.30 * grooves
    col = np.ones((h, w, 3), np.float32) * np.array([0.085, 0.062, 0.045], np.float32)
    col *= (0.45 + 1.5 * ridge)[..., None]
    col *= (1 + 1.0 * (fine - 0.5))[..., None]
    col *= (1 - 0.55 * grooves[..., None])
    moss = ss((fbm(h, w, 7, RNG, 4) - 0.56) / 0.14) * 0.55
    col = col * (1 - moss[..., None]) + np.array([0.045, 0.070, 0.022], np.float32) * moss[..., None]
    rough = np.clip(0.88 + 0.08 * fine, 0.45, 1.0)
    save_maps(name, col, rough, hgt, 2.4)


# ---------------------------------------------------------------- arena mosaic
def arena_floor(name="arena_mosaic", size=2048):
    h = w = size
    m = size / 2.0
    Y = (np.arange(h)[:, None] - m) / m
    X = (np.arange(w)[None, :] - m) / m
    R = np.sqrt(X * X + Y * Y)
    A = np.arctan2(Y, X)

    base_n = fbm(h, w, 8, RNG, 5)
    fine = fbm(h, w, 95, RNG, 4)
    micro = fbm(h, w, 260, RNG, 3)
    patch = fbm(h, w, 5, RNG, 4)

    col = np.ones((h, w, 3), np.float32) * np.array([0.255, 0.245, 0.220], np.float32)
    col *= (0.66 + 0.78 * base_n)[..., None]
    col *= (1 + 1.2 * (fine - 0.5))[..., None]
    col *= (1 + 0.5 * (micro - 0.5))[..., None]
    hgt = 0.5 + 0.3 * base_n + 0.10 * fine
    gold = np.zeros((h, w), np.float32)

    def ring(r0, r1, val=1.0, aa=0.0035):
        return ss((r1 - R) / aa) * ss((R - r0) / aa) * val

    for rr in np.arange(0.08, 1.0, 0.055):
        j = np.exp(-((R - rr) / 0.0030) ** 2)
        hgt -= 0.12 * j
        col *= (1 - 0.30 * j[..., None])
    nb = 48
    aj = np.abs(((A * nb / math.tau + 0.5) % 1.0) - 0.5) * 2
    jj = ss((0.045 - aj) / 0.022) * ss((R - 0.06) / 0.02)
    hgt -= 0.10 * jj
    col *= (1 - 0.22 * jj[..., None])

    gold += ring(0.900, 0.945)
    gold += ring(0.845, 0.860)
    gold += ring(0.640, 0.664)
    gold += ring(0.400, 0.416)
    gold += ring(0.172, 0.192)
    nsp = 24
    sp = np.abs(((A * nsp / math.tau) % 1.0) - 0.5) * 2
    spoke = ss((0.09 - sp) / 0.045) * ss((R - 0.665) / 0.004) * ss((0.845 - R) / 0.004)
    gold += spoke * 0.95
    band = ss((0.632 - R) / 0.004) * ss((R - 0.428) / 0.004)
    for k in range(96):
        a0 = (k / 96.0) * math.tau
        seg = np.abs(np.angle(np.exp(1j * (A - a0))))
        rr0 = 0.455 + (0.028 if k % 4 == 0 else 0.0)
        rr1 = 0.605 - (0.040 if k % 5 == 0 else 0.0)
        tick = np.exp(-(seg / 0.005) ** 2) * band * ss((rr1 - R) / 0.003) * ss((R - rr0) / 0.003)
        gold += tick * 0.60
    star = np.zeros((h, w), np.float32)
    for k in range(8):
        a0 = k * math.tau / 8 + math.pi / 8
        ux, uy = math.cos(a0), math.sin(a0)
        px = X * ux + Y * uy
        py = -X * uy + Y * ux
        seg = (np.abs(py) < 0.011) & (px > 0.015) & (px < 0.170)
        star = np.maximum(star, seg.astype(np.float32))
    gold += star * ss((0.172 - R) / 0.006) * 0.95
    gold += ring(0.042, 0.062)
    wear = ss((patch - 0.34) / 0.28)
    gold = np.clip(gold * (0.45 + 0.62 * wear), 0, 1.0)

    goldc = np.array([0.36, 0.235, 0.055], np.float32)
    col = col * (1 - gold[..., None] * 0.92) + goldc * gold[..., None] * 0.92
    hgt += 0.09 * gold

    dirt = ss((fbm(h, w, 6, RNG, 4) - 0.42) / 0.3) * 0.45
    col *= (1 - dirt[..., None] * 0.55)
    rough = np.clip(0.84 + 0.12 * fine - 0.28 * gold, 0.22, 1.0)
    emis = (gold ** 1.25)[..., None] * np.array([1.0, 0.62, 0.18], np.float32) * 1.0
    save_maps(name, col, rough, hgt, 1.6, emis=emis)


# ---------------------------------------------------------------- gold ornament
def gold_rune(name="gold_rune", size=512):
    h = w = size
    m = size / 2
    Y = (np.arange(h)[:, None] - m) / m
    X = (np.arange(w)[None, :] - m) / m
    R = np.sqrt(X * X + Y * Y)
    A = np.arctan2(Y, X)
    img = np.zeros((h, w), np.float32)
    img += ss((0.05 - R) / 0.008)
    img += np.exp(-((R - 0.45) / 0.010) ** 2)
    for k in range(12):
        a0 = k * math.tau / 12
        d = np.abs(np.angle(np.exp(1j * (A - a0))))
        img += np.exp(-(d / 0.018) ** 2) * ss((0.45 - R) / 0.008) * ss((R - 0.05) / 0.008)
    img += np.exp(-((R - 0.28) / 0.008) ** 2) * 0.8
    img = np.clip(img, 0, 1)
    img *= (0.55 + 0.55 * ss((fbm(h, w, 6, RNG, 4) - 0.32) / 0.45))
    col = np.ones((h, w, 3), np.float32) * np.array([0.33, 0.21, 0.05], np.float32)
    rough = np.full((h, w), 0.32, np.float32)
    hgt = img * 0.5
    emis = img[..., None] * np.array([1.0, 0.66, 0.22], np.float32)
    save_maps(name, col, rough, hgt, 0.8, emis=emis)


# ---------------------------------------------------------------- banner cloth
def banner(name="banner", size=512):
    h = w = size
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    X = (U - 0.5) * 2
    weave = 0.5 + 0.5 * np.sin(U * math.tau * 80) * np.sin(V * math.tau * 80)
    dirt = fbm(h, w, 5, RNG, 4)
    fine = fbm(h, w, 70, RNG, 4)
    grime = fbm(h, w, 4, RNG, 4, aniso=0.4)
    col = np.ones((h, w, 3), np.float32) * np.array([0.135, 0.020, 0.018], np.float32)
    col *= (0.55 + 0.9 * dirt)[..., None]
    col *= (1 + 1.0 * (fine - 0.5))[..., None]
    col *= (1 - 0.4 * ss((grime - 0.5) / 0.25)[..., None])
    trim = ss((0.050 - np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))) / 0.010)
    col = col * (1 - trim[..., None]) + np.array([0.30, 0.20, 0.045], np.float32) * trim[..., None]
    R = np.sqrt(X ** 2 + ((V - 0.42) * 2) ** 2)
    emb = ss((0.030 - np.abs(R - 0.26)) / 0.008)
    emb += ss((0.085 - np.abs(X)) / 0.008) * ss((0.15 - np.abs(V - 0.42)) / 0.008)
    emb = np.clip(emb, 0, 1) * (0.45 + 0.7 * ss((fbm(h, w, 9, RNG, 4) - 0.35) / 0.35))
    col = col * (1 - emb[..., None] * 0.85) + np.array([0.32, 0.21, 0.05], np.float32) * emb[..., None] * 0.85
    hgt = 0.5 + 0.10 * weave + 0.04 * fine + 0.08 * emb
    rough = np.clip(0.90 + 0.06 * fine, 0.5, 1.0)
    save_maps(name, col, rough, hgt, 0.7)


if __name__ == "__main__":
    stone_ashlar("stone_wall", 2048, 4.0, 8, 5, (0.205, 0.195, 0.170), moss=0.60)
    stone_ashlar("stone_dark", 1024, 3.0, 6, 4, (0.115, 0.112, 0.102), moss=0.50, dark=1.15)
    cobble("cobble", 1024, 2.4, 7, (0.175, 0.163, 0.140), moss=0.55, wet=0.5)
    rock("cliff_rock", 1024, 8.0, (0.150, 0.140, 0.122), moss=0.75)
    ground("ground", 1024, 8.0)
    iron("iron", 1024, 2.0)
    bark("bark", 512, 2.0)
    arena_floor("arena_mosaic", 2048)
    gold_rune("gold_rune", 512)
    banner("banner", 512)
    print("ALL DONE")
