#!/usr/bin/env python3
"""
seam_check.py — verify that two adjacent region tiles join without a step, gap or
overlap along their shared border, using the shared border profile from
map_manifest.json.

Usage
-----
  # 1) check one tile against the manifest profile (border must be on the curve)
  python3 seam_check.py region01_ruined_citadel.glb

  # 2) check two tiles that are meant to sit next to each other
  python3 seam_check.py region01_ruined_citadel.glb region02_xxx.glb \
          --offset2 0 0 120

Exit code 0 = seam OK, 1 = seam problem.

The border profile is the single height function every region must share:

    y(z) = 2.0 + 3.0 * smoothstep((60 - z) / 120)

so a tile's surface on any border plane must satisfy  |y - y(z)| ~ 0.
"""
import json, math, os, struct, sys, argparse

TILE = 120.0
HALF = 60.0
TOL = 0.08          # metres — anything above this is a visible step
NODE_SKIP = ("Backdrop",)


def plain(z):
    t = max(0.0, min(1.0, (60.0 - z) / 120.0))
    return 2.0 + 3.0 * (t * t * (3 - 2 * t))


def load_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise SystemExit("not a GLB: " + path)
    off, js, bin_ = 12, None, None
    while off < length:
        clen, ctype = struct.unpack_from("<I4s", data, off)
        chunk = data[off + 8: off + 8 + clen]
        if ctype.rstrip(b"\x00") == b"JSON":
            js = json.loads(chunk.decode("utf-8"))
        elif ctype.rstrip(b"\x00") == b"BIN":
            bin_ = chunk
        off += 8 + clen + (-clen % 4)
    return js, bin_


COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def acc(g, bin_, i):
    a = g["accessors"][i]
    bv = g["bufferViews"][a["bufferView"]]
    fmt, size = COMP[a["componentType"]]
    n = NCOMP[a["type"]]
    stride = bv.get("byteStride") or size * n
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    return [struct.unpack_from("<" + fmt * n, bin_, start + k * stride) for k in range(a["count"])]


def trs(nd):
    t = nd.get("translation", [0, 0, 0])
    return t


def tile_vertices(path, offset=(0, 0, 0)):
    g, bin_ = load_glb(path)
    parent = {}
    for i, nd in enumerate(g["nodes"]):
        for c in nd.get("children", []):
            parent[c] = i
    out = []
    for i, nd in enumerate(g["nodes"]):
        if "mesh" not in nd:
            continue
        if any(s in nd.get("name", "") for s in NODE_SKIP):
            continue
        # accumulate translation through parents (tiles use no rotation/scale)
        acc_t = [0.0, 0.0, 0.0]
        j = i
        while True:
            tt = trs(g["nodes"][j])
            acc_t = [acc_t[k] + tt[k] for k in range(3)]
            if j in parent:
                j = parent[j]
            else:
                break
        for prim in g["meshes"][nd["mesh"]]["primitives"]:
            for p in acc(g, bin_, prim["attributes"]["POSITION"]):
                out.append((p[0] + acc_t[0] + offset[0],
                            p[1] + acc_t[1] + offset[1],
                            p[2] + acc_t[2] + offset[2]))
    return out


def border_points(verts, axis, value, eps=0.02):
    k = 0 if axis == "x" else 2
    return [v for v in verts if abs(v[k] - value) < eps]


def check_profile(verts, axis, value):
    pts = border_points(verts, axis, value)
    if not pts:
        return None, 0
    dev = max(abs(v[1] - plain(v[2])) for v in pts)
    bad = [v for v in pts if abs(v[1] - plain(v[2])) > TOL]
    return (dev, len(pts), len(bad)), len(pts)


def nearest_grid(pts, cell=1.0):
    grid = {}
    for v in pts:
        key = (round(v[0] / cell), round(v[2] / cell))
        grid.setdefault(key, []).append(v)
    return grid


def _dedupe(xs, tol=1e-3):
    """the exporter splits border vertices at material / normal seams, so the same
    surface height can appear several times in one column — collapse those."""
    out = []
    for v in sorted(xs):
        if not out or abs(v - out[-1]) > tol:
            out.append(v)
    return out


def _match_sets(ya, yb, tol):
    """Match the surfaces (terrain, road lip, ...) of one border column.

    A border column can carry more than one surface height: the bare terrain on the
    profile and the road ribbon 0.06 m above it.  Comparing every height of one tile
    with every height of the other would report that road lip as a seam error, so each
    surface is paired with its nearest counterpart instead.  Returns
    (worst residual of a matched pair, number of surfaces left without a counterpart).
    """
    ya = _dedupe(ya)
    yb = _dedupe(yb)
    used = [False] * len(yb)
    worst = 0.0
    unmatched = 0
    for y in ya:
        best, bi = None, -1
        for i, v in enumerate(yb):
            if used[i]:
                continue
            d = abs(v - y)
            if best is None or d < best:
                best, bi = d, i
        if best is None or best > tol:
            unmatched += 1
        else:
            used[bi] = True
            worst = max(worst, best)
    unmatched += sum(1 for u in used if not u)
    return worst, unmatched


def compare_borders(a, b, axis, value_a, value_b, off_b):
    """compare the surface heights the two tiles present on their shared border line

    `value_a` is tile1's border plane in tile1 coordinates; `value_b` is tile2's border
    plane in *tile2* coordinates, so it is shifted by the tile offset before sampling
    (tile2's vertices already carry that offset).
    """
    k = 0 if axis == "x" else 2
    pa = border_points(a, axis, value_a)
    pb = border_points(b, axis, value_b + off_b[k])
    if not pa or not pb:
        return None
    # map both onto the shared line: use the along-border coordinate (x or z)
    idx = 2 if axis == "x" else 0
    ga = {}
    for v in pa:
        ga.setdefault(round(v[idx] * 2), []).append(v[1])
    gb = {}
    for v in pb:
        gb.setdefault(round(v[idx] * 2), []).append(v[1])
    keys = sorted(set(ga) & set(gb))
    worst = 0.0
    unmatched = 0
    for key in keys:
        w, u = _match_sets(ga[key], gb[key], TOL)
        worst = max(worst, w)
        unmatched += u
    return {"matched_samples": len(keys), "max_dy": round(worst, 4),
            "unmatched_surfaces": unmatched}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("glb1")
    ap.add_argument("glb2", nargs="?")
    ap.add_argument("--offset2", nargs=3, type=float, default=[0, 0, 0])
    ap.add_argument("--manifest", default=None)
    a = ap.parse_args()

    v1 = tile_vertices(a.glb1)
    xs = [v[0] for v in v1]
    zs = [v[2] for v in v1]
    print("tile1 %s" % os.path.basename(a.glb1))
    print("  vertices            : %d" % len(v1))
    print("  bounds x            : %.3f .. %.3f" % (min(xs), max(xs)))
    print("  bounds z            : %.3f .. %.3f" % (min(zs), max(zs)))
    ok = True
    for axis, val, label in (("x", HALF, "x=+60"), ("x", -HALF, "x=-60"),
                             ("z", HALF, "z=+60"), ("z", -HALF, "z=-60")):
        res, n = check_profile(v1, axis, val)
        if res is None:
            print("  %-6s : no vertices on this border" % label)
            continue
        dev, cnt, bad = res
        status = "OK" if dev <= TOL else "FAIL"
        if dev > TOL:
            ok = False
        print("  %-6s : %5d verts, max |y-profile| = %.4f m  -> %s" % (label, cnt, dev, status))

    if a.glb2:
        off = tuple(a.offset2)
        v2 = tile_vertices(a.glb2, off)
        print("\ntile2 %s  offset %s" % (os.path.basename(a.glb2), off))
        print("  bounds x : %.3f .. %.3f" % (min(v[0] for v in v2), max(v[0] for v in v2)))
        print("  bounds z : %.3f .. %.3f" % (min(v[2] for v in v2), max(v[2] for v in v2)))
        pairs = []
        if abs(off[0]) >= TILE - 0.01:
            pairs.append(("x", HALF if off[0] > 0 else -HALF, -HALF if off[0] > 0 else HALF))
        if abs(off[2]) >= TILE - 0.01:
            pairs.append(("z", HALF if off[2] > 0 else -HALF, -HALF if off[2] > 0 else HALF))
        if not pairs:
            print("  offset is not a tile step of 120 m — nothing to compare")
        for axis, va, vb in pairs:
            r = compare_borders(v1, v2, axis, va, vb, off)
            if r is None:
                print("  shared edge %s: one side has no border vertices" % axis)
                ok = False
                continue
            status = "OK" if (r["max_dy"] <= TOL and not r["unmatched_surfaces"]) else "FAIL"
            if status == "FAIL":
                ok = False
            print("  shared edge %s=%s : %d columns, max delta Y = %.4f m, unmatched surfaces %d -> %s"
                  % (axis, va, r["matched_samples"], r["max_dy"], r["unmatched_surfaces"], status))
        # also check tile2's own borders against the shared profile in world space
        print("  tile2 border profile (world space):")
        for axis, val, label in (("x", HALF, "x=+60"), ("x", -HALF, "x=-60"),
                                 ("z", HALF, "z=+60"), ("z", -HALF, "z=-60")):
            wv = val + off[0] if axis == "x" else val + off[2]
            res, n = check_profile(v2, axis, wv)
            if res is None:
                print("    %-6s : no vertices on this border" % label)
                ok = False
                continue
            dev, cnt, bad = res
            status = "OK" if dev <= TOL else "FAIL"
            if dev > TOL:
                ok = False
            print("    %-6s : %5d verts, max |y-profile| = %.4f m -> %s" % (label, cnt, dev, status))

    print("\nRESULT:", "SEAM OK" if ok else "SEAM PROBLEM")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
