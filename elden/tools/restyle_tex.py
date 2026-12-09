"""Boss albedo 재조색 — 수정 악마/흑요석 악마를 엘든링풍 저채도 팔레트로 눌러 준다.

사용법:
    python3 elden/tools/restyle_tex.py            # 두 보스 모두 생성
    python3 elden/tools/restyle_tex.py crystal    # 하나만

원본 GLB 안에 박힌 albedo(2048²)를 읽어 HSV 공간에서
색상(hue)을 제한 팔레트로 매핑하고, 채도·명도를 어둡게 압축한 뒤
rpg-assets/rigged-3d/restyled/<이름>_albedo_ash.webp 로 저장한다.

- crystal : 무지개 수정 → 흑철 · 잿빛 석재 · 어두운 진홍 · 고대 금빛
- obsidian: 타오르는 잿불 → 짙은 흑요석 · 은은한 금빛 잔광
"""
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
GLB_DIR = os.path.join(REPO, 'rpg-assets', 'rigged-3d')
OUT_DIR = os.path.join(GLB_DIR, 'restyled')


def glb_images(path):
    data = open(path, 'rb').read()
    off = 12
    chunks = []
    while off < len(data):
        clen, ctype = struct.unpack('<II', data[off:off + 8])
        chunks.append((ctype, data[off + 8:off + 8 + clen]))
        off += 8 + clen
    j = json.loads(chunks[0][1].decode('utf-8'))
    out = []
    for im in j.get('images', []):
        bv = j['bufferViews'][im['bufferView']]
        start = bv.get('byteOffset', 0)
        out.append((im.get('name', 'img'), chunks[1][1][start:start + bv['byteLength']]))
    return out


def rgb_to_hsv(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = a.max(2)
    mn = a.min(2)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    rm = m & (mx == r)
    gm = m & (mx == g) & ~rm
    bm = m & (mx == b) & ~rm & ~gm
    h[rm] = ((g[rm] - b[rm]) / d[rm]) % 6
    h[gm] = (b[gm] - r[gm]) / d[gm] + 2
    h[bm] = (r[bm] - g[bm]) / d[bm] + 4
    h = h * 60.0
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx


def hsv_to_rgb(h, s, v):
    h = (h % 360.0) / 60.0
    i = np.floor(h)
    f = h - i
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    i = i.astype(np.int32) % 6
    r = np.select([i == 0, i == 1, i == 2, i == 3, i == 4], [v, q, p, p, t], default=v)
    g = np.select([i == 0, i == 1, i == 2, i == 3, i == 4], [t, v, v, q, p], default=p)
    b = np.select([i == 0, i == 1, i == 2, i == 3, i == 4], [p, p, t, v, v], default=q)
    return np.stack([r, g, b], -1)


# (hue 하한, hue 상한, 목표 hue, 목표 채도, 목표 명도 배율)
CRYSTAL_PALETTE = [
    (325, 360, 352.0, 0.40, 0.92),   # 진홍
    (0,   20, 352.0, 0.40, 0.92),
    (20,  50, 30.0,  0.36, 1.02),    # 잿불
    (50,  75, 44.0,  0.28, 1.06),    # 고대 금빛
    (75,  160, 66.0,  0.08, 0.90),    # ash stone
    (160, 200, 208.0, 0.05, 0.84),   # cold steel
    (200, 255, 220.0, 0.07, 0.86),   # cold steel
    (255, 300, 292.0, 0.08, 0.82),   # violet iron
    (300, 325, 332.0, 0.12, 0.88),
]

OBSIDIAN_PALETTE = [
    (340, 360, 8.0,   0.42, 0.72),
    (0,   22, 8.0,    0.42, 0.72),   # 잿불 적
    (22,  50, 34.0,   0.34, 0.88),   # 금빛 잔광
    (50,  90, 46.0,   0.22, 0.92),
    (90,  200, 120.0, 0.07, 0.80),   # 잿빛
    (200, 300, 260.0, 0.10, 0.78),
    (300, 340, 320.0, 0.14, 0.74),
]


def grade(img, palette, light_curve, sat_scale, sand_glint, ember_cap):
    a = np.asarray(img.convert('RGB')).astype(np.float32) / 255.0
    h, s, v = rgb_to_hsv(a)
    th = np.zeros_like(h)
    ts = np.zeros_like(h)
    tv = np.ones_like(h)
    for lo, hi, dh, ds, dv in palette:
        m = (h >= lo) & (h < hi)
        th[m] = dh
        ts[m] = ds
        tv[m] = dv
    # 색상 경계가 딱딱 끊기지 않게 원래 채도가 낮은 픽셀은 색을 덜 준다
    sat = np.clip(s * sat_scale, 0, 0.5) + np.where(s > 0.10, 0.04, 0.0)
    sat = np.minimum(sat, ts * 1.15 + 0.02)
    # 명도: 어둡게 눌러 묵직하게, 하이라이트만 살짝 남긴다
    L = light_curve(v)
    L = np.minimum(L * tv, ember_cap)
    # 아주 밝은 면(모서리 반사)은 금빛 잔광으로
    glint = np.clip((v - 0.62) / 0.38, 0, 1) ** 2
    th = th * (1 - glint * sand_glint) + 44.0 * (glint * sand_glint)
    out = hsv_to_rgb(th, sat * (1 - glint * 0.30), L + glint * 0.05)
    # 아주 미세한 금속 틴트
    out *= np.array([0.98, 0.96, 0.93], dtype=np.float32)
    return Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8))


def main():
    which = sys.argv[1:] or ['crystal', 'obsidian']
    os.makedirs(OUT_DIR, exist_ok=True)
    specs = {
        'crystal': ('CrystalDemon_rigged.glb', CRYSTAL_PALETTE,
                    lambda v: 0.05 + (v ** 1.35) * 0.82, 0.52, 0.30, 0.58),
        'obsidian': ('ObsidianDemon_rigged.glb', OBSIDIAN_PALETTE,
                     lambda v: 0.04 + (v ** 1.3) * 0.72, 0.55, 0.25, 0.55),
    }
    for key in which:
        glb, palette, curve, sat_scale, glint, cap = specs[key]
        imgs = glb_images(os.path.join(GLB_DIR, glb))
        name, blob = imgs[0]
        raw = Image.open(__import__('io').BytesIO(blob))
        out = grade(raw, palette, light_curve=curve, sat_scale=sat_scale, sand_glint=glint, ember_cap=cap)
        # GPU 메모리를 아끼려 1024² 로 내려 저장한다(재질은 노이즈 아틀라스라 육안 차이가 거의 없다)
        out = out.resize((1024, 1024), Image.LANCZOS)
        dst = os.path.join(OUT_DIR, key + '_albedo_ash.webp')
        out.save(dst, 'WEBP', quality=88, method=4)
        out.resize((512, 512)).save('/workspace/tmp/prev_' + key + '_ash_512.png')
        print(key, '->', dst, os.path.getsize(dst), 'bytes', raw.size)


if __name__ == '__main__':
    main()
