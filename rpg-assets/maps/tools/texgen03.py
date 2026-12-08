"""
Procedural PBR set for region03_grand_cathedral.

New maps only; the grass / cobble / iron / bark / rune / banner / timber / moss sets are
copied from region01 + region02 so both tiles share a look at the border.
Writes BaseColor (sRGB), Roughness (linear), Normal (tangent, OpenGL +Y) JPEGs.

  python3 texgen03.py [outdir]
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import texgen as T                      # helpers: fbm, ss, save_maps, cracks, ...

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "textures")
os.makedirs(OUT, exist_ok=True)
T.OUT = OUT
RNG = np.random.default_rng(312009)
ss = T.ss
fbm = T.fbm
contrast = T.contrast
grain_field = T.grain_field
cracks = T.cracks
save_maps = T.save_maps
nrm = T.normal_from_height
to_srgb = T.to_srgb


# ---------------------------------------------------------------- pale marble ashlar
def marble_ashlar(name, size=2048, rows=14, cols=7, tint=(0.40, 0.385, 0.355),
                  moss=0.30, joint_px=4, vein=0.5):
    """bright weathered marble in big smooth-dressed blocks, grey-blue veining,
    rain streaks, chipped arrises, moss only in the lowest joints."""
    h = w = size
    rng = RNG
    roff = rng.random(rows).astype(np.float32)
    blockv = rng.random((rows, cols)).astype(np.float32)
    blockt = rng.random((rows, cols)).astype(np.float32)
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    rowf = V * rows
    rowi = np.floor(rowf).astype(np.int32) % rows
    fy = rowf - np.floor(rowf)
    uu = (U + roff[rowi]) % 1.0
    colf = uu * cols
    coli = np.floor(colf).astype(np.int32) % cols
    fx = colf - np.floor(colf)

    bx, by = w / cols, h / rows
    d = np.minimum(np.minimum(fx, 1 - fx) * bx, np.minimum(fy, 1 - fy) * by)
    mortar = ss((joint_px + 1.6 - d) / 3.0)

    bidx = rowi * cols + coli
    bv = blockv.ravel()[bidx]
    bt = blockt.ravel()[bidx]

    fine = fbm(h, w, 90, rng, 5)
    micro = fbm(h, w, 340, rng, 2)
    grain = grain_field(h, w, rng)
    coarse = fbm(h, w, 5, rng, 4)
    streak = fbm(h, w, 4, rng, 5, aniso=0.06)
    patch = fbm(h, w, 9, rng, 4)
    chipl = ss((fbm(h, w, 34, rng, 3) - 0.63) / 0.09)

    # veining: two warped band systems, thin and soft
    warp = fbm(h, w, 6, rng, 4)
    v1 = np.abs(np.sin((U * 3.0 + V * 1.4 + warp * 2.6) * math.pi * 2.0))
    v2 = np.abs(np.sin((U * -1.7 + V * 3.6 + warp * 3.4) * math.pi * 2.0))
    veinm = np.exp(-((v1 - 0.02) / 0.020) ** 2) * 0.65 + np.exp(-((v2 - 0.02) / 0.016) ** 2) * 0.45
    veinm = np.clip(veinm * (0.35 + 0.9 * fbm(h, w, 13, rng, 3)), 0, 1) * vein

    dome = 1.0 - (np.abs(fx - 0.5) ** 2 * 0.85 + np.abs(fy - 0.5) ** 2 * 0.85)
    hgt = 0.58 + 0.06 * bv + 0.10 * dome + 0.06 * (fine - 0.5) + 0.05 * (micro - 0.5)
    hgt = hgt - 0.42 * mortar - 0.14 * chipl * mortar + 0.035 * (grain - 0.5)
    hgt -= 0.02 * veinm

    base = np.array(tint, np.float32)
    col = np.ones((h, w, 3), np.float32) * base
    col *= (0.80 + 0.42 * bv)[..., None]
    col *= (1.0 + 0.55 * (fine - 0.5))[..., None]
    col *= (1.0 + 0.36 * (micro - 0.5))[..., None]
    col *= (1.0 + 0.30 * (grain - 0.5))[..., None]
    col *= (1.0 - 0.30 * streak * (0.35 + 0.65 * coarse))[..., None]
    col[..., 0] *= 0.985 + 0.05 * bt
    col[..., 2] *= 1.02 - 0.07 * bt
    col *= (1 - 0.22 * chipl[..., None])
    # veins: cooler and a touch darker than the field
    vc = np.array([0.255, 0.255, 0.245], np.float32)
    col = col * (1 - 0.55 * veinm[..., None]) + vc * 0.55 * veinm[..., None]
    ao = ss((joint_px + 11.0 - d) / 9.0) * (1 - mortar)
    col *= (1 - 0.22 * ao[..., None])
    mcol = np.array([0.115, 0.112, 0.100], np.float32)
    col = col * (1 - 0.90 * mortar[..., None]) + mcol * 0.90 * mortar[..., None]
    col *= (1 - 0.12 * ss((coarse - 0.55) / 0.3)[..., None])
    # moss / damp only near joints
    m, mc = T.moss_layer(h, w, patch, mortar, moss, np.array([0.052, 0.082, 0.026], np.float32))
    m = np.clip(m * (0.45 + 0.9 * fine), 0, 1)
    col = col * (1 - m[..., None] * 0.92) + mc * m[..., None] * 0.92
    # soot / dust wash in the upper weathering
    dust = ss((fbm(h, w, 7, rng, 4) - 0.55) / 0.25) * 0.22
    col = col * (1 - dust[..., None]) + np.array([0.30, 0.285, 0.26], np.float32) * dust[..., None]
    cr = cracks(size, 22, rng, 1, 2)
    halo = np.asarray(Image.fromarray((cr * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(2.0)), dtype=np.float32) / 255.0
    col *= (1 - 0.18 * halo[..., None])
    col *= (1 - 0.55 * cr[..., None])
    hgt -= 0.30 * cr + 0.07 * halo

    rough = 0.74 + 0.14 * fine + 0.06 * mortar + 0.05 * (bv - 0.5) - 0.06 * m + 0.06 * chipl
    rough = np.clip(rough, 0.30, 1.0)
    save_maps(name, col, rough, hgt, 1.9)


# ---------------------------------------------------------------- marble paving
def marble_floor(name="marble_floor", size=1024, cells=4, tint=(0.400, 0.378, 0.335)):
    """grand marble paving: alternating cream / warm grey field with a dark inlay line,
    polished but grinned down in the traffic lanes."""
    h = w = size
    rng = RNG
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    cf = U * cells
    cg = V * cells
    ci = np.floor(cf).astype(np.int32)
    cj = np.floor(cg).astype(np.int32)
    fx = cf - np.floor(cf)
    fy = cg - np.floor(cg)
    px, py = w / cells, h / cells
    d = np.minimum(np.minimum(fx, 1 - fx) * px, np.minimum(fy, 1 - fy) * py)
    joint = ss((4.5 - d) / 2.5)
    alt = ((ci + cj) % 2).astype(np.float32)

    fine = fbm(h, w, 120, rng, 5)
    micro = fbm(h, w, 380, rng, 2)
    grain = grain_field(h, w, rng)
    wear = fbm(h, w, 7, rng, 4)
    patch = fbm(h, w, 11, rng, 4)
    warp = fbm(h, w, 5, rng, 4)
    vein = np.exp(-((np.abs(np.sin((U * 2.2 + V * 1.1 + warp * 3.0) * math.pi * 2)) - 0.02) / 0.02) ** 2)
    vein = np.clip(vein * (0.4 + 0.8 * fbm(h, w, 17, rng, 3)), 0, 1)

    col = np.ones((h, w, 3), np.float32) * np.array(tint, np.float32)
    col *= (0.74 + 0.34 * alt + 0.10 * fbm(h, w, 3, rng, 3))[..., None]
    col[..., 0] *= 1.0 + 0.05 * (1 - alt)
    col[..., 2] *= 1.0 - 0.06 * (1 - alt)
    col *= (1 + 0.45 * (fine - 0.5))[..., None]
    col *= (1 + 0.30 * (micro - 0.5))[..., None]
    col *= (1 + 0.20 * (grain - 0.5))[..., None]
    col = col * (1 - 0.20 * vein[..., None]) + np.array([0.24, 0.235, 0.225], np.float32) * 0.20 * vein[..., None]
    # dark inlay around each slab
    band = ss((10.0 - np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)) * min(px, py)) / 3.0)
    col *= (1 - 0.55 * band[..., None])
    col = col * (1 - 0.85 * joint[..., None]) + np.array([0.09, 0.085, 0.078], np.float32) * 0.85 * joint[..., None]
    dirt = ss((wear - 0.42) / 0.30)
    col *= (1 - 0.22 * dirt[..., None])
    col = col * (1 - 0.28 * ss((patch - 0.62) / 0.15)[..., None])
    cr = cracks(size, 30, rng, 1, 2)
    col *= (1 - 0.35 * cr[..., None])
    hgt = 0.55 + 0.06 * (fine - 0.5) + 0.04 * (micro - 0.5) - 0.5 * joint - 0.20 * band - 0.25 * cr
    rough = np.clip(0.36 + 0.30 * dirt + 0.16 * fine + 0.10 * joint, 0.18, 0.92)
    save_maps(name, col, rough, hgt, 1.4)


# ---------------------------------------------------------------- worn royal carpet
def carpet(name="carpet", size=1024):
    h = w = size
    rng = RNG
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    weave = 0.5 + 0.5 * np.sin(U * math.tau * 120) * np.sin(V * math.tau * 120)
    pile = fbm(h, w, 160, rng, 4)
    dirt = fbm(h, w, 5, rng, 4)
    fine = fbm(h, w, 60, rng, 4)
    fade = ss((fbm(h, w, 4, rng, 4, aniso=0.25) - 0.34) / 0.40)

    col = np.ones((h, w, 3), np.float32) * np.array([0.150, 0.017, 0.020], np.float32)
    col *= (0.55 + 0.85 * dirt)[..., None]
    col *= (1 + 0.35 * (pile - 0.5))[..., None]
    col *= (1 + 0.25 * (fine - 0.5))[..., None]
    col = col * (1 - 0.45 * fade[..., None]) + np.array([0.085, 0.030, 0.028], np.float32) * 0.45 * fade[..., None]
    # gold border bands + repeated diamond motif
    edge = ss((0.055 - np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))) / 0.006)
    inner = ss((0.036 - np.abs(np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V)) - 0.075)) / 0.005)
    gold = np.clip(edge + inner * 0.9, 0, 1)
    dm = np.abs(np.abs((U - 0.5) * 2) + np.abs((V - 0.5) * 2) - 0.5)
    motif = ss((0.035 - dm) / 0.010) * ss((0.40 - np.abs(np.abs((V - 0.5) * 2) - 0.28)) / 0.05)
    gold = np.clip(gold + motif * 0.55 * (0.4 + 0.8 * dirt), 0, 1)
    gold = gold * (0.35 + 0.75 * fade)
    col = col * (1 - 0.92 * gold[..., None]) + np.array([0.36, 0.245, 0.070], np.float32) * 0.92 * gold[..., None]
    # worn-through patches (darker, no pile)
    worn = ss((fbm(h, w, 9, rng, 4) - 0.66) / 0.08)
    col = col * (1 - 0.55 * worn[..., None]) + np.array([0.055, 0.045, 0.035], np.float32) * 0.55 * worn[..., None]
    hgt = 0.45 + 0.10 * weave + 0.06 * pile + 0.10 * gold - 0.30 * worn
    rough = np.clip(0.94 - 0.25 * gold + 0.04 * pile, 0.35, 1.0)
    save_maps(name, col, rough, hgt, 1.0)


# ---------------------------------------------------------------- stained glass
def stained_glass(name="stained_glass", size=1024):
    """leaded jewel glass; emissive map is the backlit version (sun through the window)."""
    h = w = size
    rng = RNG
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    # pointed-lancet lead grid: diamond quarries, finer at the border
    q = 0.105
    a = np.abs(((U / q + V / q) % 1.0) - 0.5)
    b = np.abs(((U / q - V / q) % 1.0) - 0.5)
    lead = np.maximum(ss((0.055 - a) / 0.020), ss((0.055 - b) / 0.020))
    border = ss((0.06 - np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))) / 0.012)
    medallion = ss((0.24 - np.sqrt((U - 0.5) ** 2 + (V - 0.52) ** 2)) / 0.012)
    lead = np.clip(lead + border * 0.9 + medallion * 0.7, 0, 1)

    # per-quarry jewel colour
    ci = np.floor(U / q * 2).astype(np.int32)
    cj = np.floor(V / q * 2).astype(np.int32)
    hsh = np.mod(np.sin(ci * 12.9898 + cj * 78.233) * 43758.5453, 1.0).astype(np.float32)
    jewel = np.zeros((h, w, 3), np.float32)
    palette = np.array([[0.05, 0.10, 0.42],   # deep blue
                        [0.36, 0.03, 0.05],   # crimson
                        [0.42, 0.28, 0.03],   # amber
                        [0.03, 0.20, 0.10],   # emerald
                        [0.12, 0.06, 0.30]],  # violet
                       np.float32)
    idx = (hsh * len(palette)).astype(np.int32) % len(palette)
    jewel = palette[idx]
    # central medallion: gold figure glow
    jewel = jewel * (1 - medallion[..., None] * 0.85) + np.array([0.55, 0.36, 0.08], np.float32) * medallion[..., None] * 0.85
    # grime / uneven transmission
    grime = fbm(h, w, 7, rng, 4)
    fine = fbm(h, w, 90, rng, 4)
    jewel *= (0.55 + 0.75 * grime)[..., None]
    jewel *= (1 + 0.25 * (fine - 0.5))[..., None]
    col = jewel * (1 - lead[..., None]) + np.array([0.012, 0.012, 0.014], np.float32) * lead[..., None]
    emis = jewel * (1 - lead[..., None]) * (0.45 + 0.9 * grime)[..., None] * 1.55
    emis += np.array([0.02, 0.015, 0.006], np.float32) * (1 - lead[..., None])
    hgt = 0.5 + 0.10 * (fine - 0.5) + 0.35 * lead
    rough = np.clip(0.22 + 0.35 * lead + 0.20 * grime, 0.12, 0.85)
    save_maps(name, col, rough, hgt, 0.9, emis=np.clip(emis, 0, 1))
    # second, cooler/darker variant for the small lancets (same file, different UV scale)


# ---------------------------------------------------------------- dusty vault stone
def vault_stone(name="vault_stone", size=1024, tint=(0.255, 0.240, 0.215)):
    """inner-face coursed rubble / plaster of the vault webs: dusty, soot-streaked,
    with mould in the damp corners."""
    h = w = size
    rng = RNG
    ashlar = T.stone_ashlar
    # reuse the block engine at 1024 through a temp file name, then re-tint: cheaper to
    # build a dedicated coursing here
    rows, cols = 9, 5
    roff = rng.random(rows).astype(np.float32)
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    rowf = V * rows
    rowi = np.floor(rowf).astype(np.int32) % rows
    fy = rowf - np.floor(rowf)
    uu = (U + roff[rowi]) % 1.0
    colf = uu * cols
    fx = colf - np.floor(colf)
    d = np.minimum(np.minimum(fx, 1 - fx) * w / cols, np.minimum(fy, 1 - fy) * h / rows)
    joint = ss((3.5 - d) / 2.2)
    bv = (np.floor(rowi * cols + colf).astype(np.int32) % (rows * cols)).astype(np.float32)
    bv = tv = np.mod(np.sin(bv * 4.13) * 37.7, 1.0).astype(np.float32)

    fine = fbm(h, w, 80, rng, 5)
    micro = fbm(h, w, 300, rng, 2)
    grain = grain_field(h, w, rng)
    soot = fbm(h, w, 4, rng, 5, aniso=0.10)
    patch = fbm(h, w, 8, rng, 4)
    col = np.ones((h, w, 3), np.float32) * np.array(tint, np.float32)
    col *= (0.72 + 0.55 * bv)[..., None]
    col *= (1 + 0.55 * (fine - 0.5))[..., None]
    col *= (1 + 0.30 * (micro - 0.5))[..., None]
    col *= (1 - 0.45 * ss((soot - 0.45) / 0.35)[..., None])
    col = col * (1 - 0.85 * joint[..., None]) + np.array([0.075, 0.070, 0.062], np.float32) * 0.85 * joint[..., None]
    m, mc = T.moss_layer(h, w, patch, joint, 0.5, np.array([0.045, 0.070, 0.030], np.float32))
    m = np.clip(m * (0.5 + 0.9 * fine), 0, 1) * 0.8
    col = col * (1 - m[..., None] * 0.85) + mc * m[..., None] * 0.85
    hgt = 0.55 + 0.08 * bv + 0.05 * (fine - 0.5) + 0.03 * (grain - 0.5) - 0.45 * joint
    rough = np.clip(0.88 + 0.08 * fine - 0.10 * m, 0.5, 1.0)
    save_maps(name, col, rough, hgt, 1.6)


# ---------------------------------------------------------------- gold trim
def gold_trim(name="gold_ornament", size=512):
    h = w = size
    rng = RNG
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    bands = np.zeros((h, w), np.float32)
    for cy in (0.16, 0.5, 0.84):
        bands = np.maximum(bands, ss((0.045 - np.abs(V - cy)) / 0.012))
    fil = np.abs(np.sin(U * math.tau * 9))
    filigree = ss((0.22 - np.abs(fil - 0.5) * 2 - 0.12) / 0.06) * ss(
        (0.30 - np.abs(V - 0.5)) / 0.05)
    dent = np.maximum(bands, filigree * 0.85)
    grime = fbm(h, w, 12, rng, 4)
    ding = ss((fbm(h, w, 30, rng, 4) - 0.60) / 0.12)
    col = np.ones((h, w, 3), np.float32) * np.array([0.640, 0.455, 0.160], np.float32)
    col *= (0.62 + 0.50 * grime)[..., None]
    col = col * (1 - 0.55 * ding[..., None]) + np.array([0.055, 0.048, 0.040], np.float32) * 0.55 * ding[..., None]
    col = col * (1 - 0.75 * (1 - dent)[..., None]) + np.array([0.10, 0.095, 0.090], np.float32) * 0.75 * (1 - dent)[..., None]
    hgt = 0.25 + 0.65 * dent + 0.05 * grime
    rough = np.clip(0.20 + 0.45 * ding - 0.08 * dent, 0.12, 0.85)
    emis = dent[..., None] * np.array([0.95, 0.62, 0.20], np.float32) * 0.35
    save_maps(name, col, rough, hgt, 1.1, emis=np.clip(emis, 0, 1))


# ---------------------------------------------------------------- slate roof
def slate(name="slate", size=512):
    h = w = size
    rng = RNG
    V, U = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    rows = 8
    rowf = V * rows
    rowi = np.floor(rowf).astype(np.int32)
    fy = rowf - np.floor(rowf)
    off = (rowi % 2) * 0.5
    colf = (U * 5 + off)
    fx = colf - np.floor(colf)
    d = np.minimum(np.minimum(fx, 1 - fx) * w / 5, fy * h / rows)
    joint = ss((3.0 - d) / 2.2)
    tone = np.mod(np.sin(np.floor(colf) * 7.1 + rowi * 3.7) * 53.1, 1.0).astype(np.float32)
    fine = fbm(h, w, 60, rng, 4)
    grime = fbm(h, w, 5, rng, 4)
    col = np.ones((h, w, 3), np.float32) * np.array([0.055, 0.058, 0.065], np.float32)
    col *= (0.6 + 0.85 * tone + 0.4 * grime)[..., None]
    col *= (1 + 0.4 * (fine - 0.5))[..., None]
    col *= (1 - 0.7 * joint[..., None])
    m = ss((grime - 0.55) / 0.22) * 0.35
    col = col * (1 - m[..., None]) + np.array([0.040, 0.065, 0.028], np.float32) * m[..., None]
    hgt = 0.5 + 0.35 * ss((1.0 - fy) / 0.4) + 0.05 * fine - 0.4 * joint
    rough = np.clip(0.72 + 0.18 * fine, 0.4, 1.0)
    save_maps(name, col, rough, hgt, 1.7)




# ---------------------------------------------------------------- churchyard turf
def churchyard(name="churchyard", size=1024):
    """dark overgrown turf with worn dirt paths, moss and small rubble flecks"""
    h = w = size
    big = fbm(h, w, 3, RNG, 5)
    mid = fbm(h, w, 11, RNG, 5)
    fine = fbm(h, w, 90, RNG, 4)
    micro = fbm(h, w, 300, RNG, 3)
    grassm = ss((fbm(h, w, 7, RNG, 4) - 0.42) / 0.22)
    hgt = 0.4 * mid + 0.1 * fine + 0.14 * grassm
    g = np.array([0.030, 0.052, 0.016], np.float32)
    g2 = np.array([0.052, 0.078, 0.026], np.float32)
    d = np.array([0.095, 0.078, 0.052], np.float32)
    col = d[None, None, :] * (1 - grassm[..., None]) + (g * (1 - fine[..., None]) + g2 * fine[..., None]) * grassm[..., None]
    col *= (0.60 + 0.85 * big)[..., None]
    col *= (1 + 1.15 * (fine - 0.5))[..., None]
    col *= (1 + 0.5 * (micro - 0.5))[..., None]
    straw = ss((fbm(h, w, 140, RNG, 3) - 0.64) / 0.05) * (1 - grassm) * 0.45
    col = col * (1 - straw[..., None]) + np.array([0.16, 0.13, 0.07], np.float32) * straw[..., None]
    stone = ss((fbm(h, w, 190, RNG, 3) - 0.74) / 0.04)
    col = col * (1 - 0.75 * stone[..., None]) + np.array([0.20, 0.195, 0.180], np.float32) * 0.75 * stone[..., None]
    hgt += 0.12 * stone + 0.05 * straw
    rough = np.clip(0.95 + 0.04 * fine - 0.03 * grassm, 0.6, 1.0)
    save_maps(name, col, rough, hgt, 1.3)


if __name__ == "__main__":
    marble_ashlar("marble_pale", 2048)
    marble_ashlar("granite_ashlar", 1024, rows=8, cols=5, tint=(0.215, 0.205, 0.190),
                  moss=0.55, joint_px=5, vein=0.25)
    marble_floor("marble_floor", 1024)
    carpet("carpet", 1024)
    stained_glass("stained_glass", 1024)
    vault_stone("vault_stone", 1024)
    gold_trim("gold_ornament", 512)
    slate("slate", 512)
    churchyard("churchyard", 1024)
    print("ALL DONE", OUT)
