"""
region03_grand_cathedral  —  Elden-Ring-flavoured gothic cathedral + throne hall tile.

120 x 120 m, built in Blender Z-up, exported glTF Y-up.

World axes while building (Blender):  +X = east, +Y = north, +Z = up.
glTF export maps  (x, y, z)_blender -> (x, z, -y)_gltf, so
  glTF +X = east, glTF +Z = south, glTF +Y = up.

Seam contract with region01 (this tile is placed at gltf offset (0, 0, -120)
= blender (0, +120, 0), i.e. NORTH of region01):

    world border profile   y = 2.0 + 3.0 * smoothstep((60 - z_gltf) / 120)

Every point of this tile sits at z_gltf <= -60 in world space, so
(60 - z_gltf)/120 >= 1 and smoothstep clamps to 1:  the profile is a flat
y = 5.0 on all four borders, including the shared border with region01
(z_gltf = -60, region01's north gate), which region01 also resolves to 5.0.
final_h() therefore converges to 5.0 inside the 6 m apron, and the 6 m road
crosses the border at 5.0 + 0.06 = 5.06 on both sides.
"""
import bpy, bmesh, math, json, os, random
from mathutils import Vector, Matrix, Euler

ROOT = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(ROOT, "textures")
OUT_DIR = "/workspace/downloads/maps"
os.makedirs(OUT_DIR, exist_ok=True)
BLEND_OUT = os.path.join(ROOT, "region03.blend")

rng = random.Random(30317)

# ------------------------------------------------------------------ constants
TILE = 120.0
HALF = 60.0
BORDER_Y = 5.0           # world-space border profile value for this tile
ROAD_Y = 5.06            # border road plane = ground + 0.06
FLOOR = 9.0              # cathedral floor level


def ss01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------ terrain field
def undulation(x, y):
    return (0.11 * math.sin(x * 0.062 + 0.7) * math.cos(y * 0.049 + 1.3)
            + 0.07 * math.sin(x * 0.15 + 2.1) * math.sin(y * 0.125 + 0.4)
            + 0.035 * math.sin(x * 0.37 + 0.9) * math.cos(y * 0.31 + 2.0))


KNOLLS = [
    (34.0, -38.0, 12.0, 0.9), (48.0, -18.0, 10.0, 0.7), (44.0, 22.0, 13.0, 1.1),
    (-34.0, 30.0, 12.0, 0.8), (-48.0, 8.0, 11.0, 0.9), (12.0, 52.0, 10.0, 0.6),
    (-14.0, 50.0, 9.0, 0.5), (-44.0, -34.0, 11.0, 0.7),
]


def knolls(x, y):
    h = 0.0
    for (cx, cy, r, hh) in KNOLLS:
        d = math.hypot(x - cx, y - cy)
        if d < r:
            h += hh * (1.0 - d / r) ** 2
    return h


def garden_h(x, y):
    return 5.0 + undulation(x, y) + knolls(x, y)


def platform_w(y):
    """half-width of the cathedral terrace at this y"""
    if y > 42.0:
        return lerp(21.5, 7.0, ss01((y - 42.0) / 12.0))
    if y >= -14.0:
        return 21.5
    if y <= -40.0:
        return 10.5
    return lerp(10.5, 25.0, ss01((y + 40.0) / 26.0))


def platform_h(y):
    """walking level of the terrace: flat floor at the cathedral, ramp on the stair"""
    if y > 43.0:
        return lerp(FLOOR, 5.06, ss01((y - 43.0) / 11.0))
    if y >= -16.0:
        return FLOOR
    if y <= -40.0:
        return ROAD_Y
    return lerp(ROAD_Y, FLOOR, (y + 40.0) / 24.0) - 0.12


ROADS = []


def _dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    cx, cy = ax + dx * t, ay + dy * t
    return math.hypot(px - cx, py - cy), t


def road_override(x, y):
    best = (0.0, 0.0)
    for r in ROADS:
        pts = r["pts"]
        reach = r["w"] + r["blend"]
        for i in range(len(pts) - 1):
            ax, ay, az = pts[i]
            bx, by, bz = pts[i + 1]
            d, t = _dist_seg(x, y, ax, ay, bx, by)
            if d < reach:
                w = 1.0 - ss01((d - r["w"]) / r["blend"])
                if w > best[0]:
                    best = (w, lerp(az, bz, t))
    return best


def road_dist(x, y):
    best = 1e9
    for r in ROADS:
        pts = r["pts"]
        for i in range(len(pts) - 1):
            d, _ = _dist_seg(x, y, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
            best = min(best, d - r["w"])
    return best


def terrain_h(x, y):
    pw = platform_w(y)
    ph = platform_h(y)
    d = abs(x) - pw
    if d <= 0.0:
        h = ph
    else:
        h = lerp(ph, garden_h(x, y), ss01(d / 7.0))
    return h


def final_h(x, y):
    h = terrain_h(x, y)
    w, rh = road_override(x, y)
    if w > 0.001:
        h = lerp(h, rh - 0.06, w)
    d_edge = min(HALF - abs(x), HALF - abs(y))
    if d_edge < 6.0:
        w2 = ss01(1.0 - d_edge / 6.0)
        h = lerp(h, BORDER_Y, w2)
    return h


# ------------------------------------------------------------------ mesh builder
class MB:
    def __init__(self, name):
        self.name = name
        self.v = []
        self.f = []
        self.m = []
        self.uv = []

    def add(self, verts, faces, mat, M=None, uvs=None):
        base = len(self.v)
        if M is not None:
            for p in verts:
                q = M @ Vector(p)
                self.v.append((q.x, q.y, q.z))
        else:
            self.v.extend([tuple(p) for p in verts])
        for f in faces:
            self.f.append(tuple(base + i for i in f))
            self.m.append(mat)
        if uvs is None:
            self.uv.extend([None] * len(verts))
        else:
            self.uv.extend(uvs)

    def build(self, materials, recalc=True):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        me.validate()
        for mat in materials:
            me.materials.append(mat)
        for i, poly in enumerate(me.polygons):
            poly.material_index = self.m[i]
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        if recalc:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
        if all(u is not None for u in self.uv) and self.uv:
            uvl = me.uv_layers.new(name="UVMap")
            for li, loop in enumerate(me.loops):
                uvl.data[li].uv = self.uv[loop.vertex_index]
        return ob


def mat_trans(loc=(0, 0, 0), rot=(0, 0, 0), scl=(1, 1, 1)):
    return (Matrix.Translation(Vector(loc))
            @ Euler(rot, "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal(Vector(scl).to_4d()))


BOX_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def box(mb, mat, size, M, skip=()):
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
         (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    fs = [BOX_F[i] for i in range(6) if i not in skip]
    mb.add(v, fs, mat, M)


def wedge(mb, mat, size, M, taper=0.5):
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    t = taper
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
         (-sx * t, -sy * t, sz), (sx * t, -sy * t, sz), (sx * t, sy * t, sz), (-sx * t, sy * t, sz)]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mb.add(v, fs, mat, M)


def cyl(mb, mat, r0, r1, h, seg, M, cap_b=True, cap_t=True, phase=0.0, jag=None):
    v = []
    for i in range(seg):
        a = phase + i * math.tau / seg
        v.append((math.cos(a) * r0, math.sin(a) * r0, 0.0))
    for i in range(seg):
        a = phase + i * math.tau / seg
        zz = h if jag is None else h * jag[i % len(jag)]
        v.append((math.cos(a) * r1, math.sin(a) * r1, zz))
    f = []
    for i in range(seg):
        j = (i + 1) % seg
        f.append((i, j, seg + j, seg + i))
    if cap_b:
        f.append(tuple(range(seg - 1, -1, -1)))
    if cap_t:
        f.append(tuple(range(seg, 2 * seg)))
    mb.add(v, f, mat, M)


def prism(mb, mat, poly, z0, z1, M, cap=True):
    n = len(poly)
    v = [(p[0], p[1], z0) for p in poly] + [(p[0], p[1], z1) for p in poly]
    f = []
    for i in range(n):
        j = (i + 1) % n
        f.append((i, j, n + j, n + i))
    if cap:
        f.append(tuple(range(n - 1, -1, -1)))
        f.append(tuple(range(n, 2 * n)))
    mb.add(v, f, mat, M)


def icosphere(sub=1):
    t = (1 + 5 ** 0.5) / 2
    raw = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
           (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    verts = [Vector(v).normalized() for v in raw]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9),
             (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2),
             (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
             (8, 6, 7), (9, 8, 1)]
    for _ in range(sub):
        cache = {}
        nf = []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k in cache:
                return cache[k]
            v = (verts[a] + verts[b]).normalized()
            verts.append(v)
            cache[k] = len(verts) - 1
            return cache[k]

        for (a, b, c) in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = nf
    return verts, faces


def boulder(mb, mat, center, radius, seed, squash=0.75, M_extra=None):
    rr = random.Random(seed)
    verts, faces = icosphere(1)
    out = []
    for v in verts:
        n = 1.0 + 0.30 * (rr.random() - 0.5) + 0.13 * math.sin(v.x * 4.1 + v.y * 3.3 + v.z * 2.7)
        out.append((v.x * radius * n, v.y * radius * n, v.z * radius * n * squash))
    M = mat_trans(center, (rr.random() * 0.3, rr.random() * 0.3, rr.random() * 6.28))
    if M_extra is not None:
        M = M_extra @ M
    mb.add(out, faces, mat, M)


def rock_cluster(mb, mat, x, y, z, r, seed, n=5):
    rr = random.Random(seed)
    for i in range(n):
        ang = rr.random() * math.tau
        rad = rr.random() * r
        boulder(mb, mat, (x + math.cos(ang) * rad, y + math.sin(ang) * rad,
                          z + rr.random() * r * 0.35 - r * 0.2),
                r * (0.30 + 0.42 * rr.random()), seed + i * 31, 0.78)


def ribbon3d(mb, mat, pts, w, h, up=(0, 0, 1)):
    """sweep a rectangular section (w wide, h tall) along a 3D polyline"""
    U = Vector(up)
    rings = []
    for i, p in enumerate(pts):
        P = Vector(p)
        if i == 0:
            T = (Vector(pts[1]) - P)
        elif i == len(pts) - 1:
            T = (P - Vector(pts[-2]))
        else:
            T = (Vector(pts[i + 1]) - Vector(pts[i - 1]))
        if T.length < 1e-6:
            T = Vector((0, 1, 0))
        T.normalize()
        S = T.cross(U)
        if S.length < 1e-6:
            S = Vector((1, 0, 0))
        S.normalize()
        rings.append([P + S * (w / 2) - U * (h / 2), P - S * (w / 2) - U * (h / 2),
                      P - S * (w / 2) + U * (h / 2), P + S * (w / 2) + U * (h / 2)])
    v = []
    for r in rings:
        v.extend([tuple(x) for x in r])
    f = []
    for i in range(len(rings) - 1):
        a, b = i * 4, (i + 1) * 4
        for k in range(4):
            k2 = (k + 1) % 4
            f.append((a + k, a + k2, b + k2, b + k))
    f.append((0, 1, 2, 3))
    f.append((len(v) - 4, len(v) - 3, len(v) - 2, len(v) - 1))
    mb.add(v, f, mat)


# ------------------------------------------------------------------ gothic helpers
def arch_z(xl, a, apex):
    """height of a pointed arch (relative to the spring line) at local x `xl`"""
    if abs(xl) >= a:
        return None
    c = (apex * apex - a * a) / (2.0 * a)
    R = c + a
    d = c - xl if xl < 0 else c + xl
    return math.sqrt(max(0.0, R * R - d * d))


def arch_pts(a, apex, seg=14):
    """pointed arch polyline from (-a, 0) to (+a, 0), apex `apex` above the spring"""
    pts = []
    for i in range(seg + 1):
        xl = -a + 2 * a * i / seg
        pts.append((xl, arch_z(xl, a, apex) or 0.0))
    return pts


def arch_band(mb, mat, M, a, apex, depth, thick, seg=14):
    """moulded pointed-arch band (archivolt) in local XZ, extruded +Y"""
    pts = arch_pts(a, apex, seg)
    n = len(pts)
    for i in range(n - 1):
        (x0, z0), (x1, z1) = pts[i], pts[i + 1]
        tx, tz = x1 - x0, z1 - z0
        L = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / L, tx / L
        if nz < 0:
            nx, nz = -nx, -nz
        v = [(x0, 0, z0), (x1, 0, z1), (x1 + nx * thick, 0, z1 + nz * thick),
             (x0 + nx * thick, 0, z0 + nz * thick),
             (x0, depth, z0), (x1, depth, z1), (x1 + nx * thick, depth, z1 + nz * thick),
             (x0 + nx * thick, depth, z0 + nz * thick)]
        f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        mb.add(v, f, mat, M)


def glass_fill(mb, mat, M, a, spring, apex, z_bot=None, seg=14):
    """stained-glass sheet filling a pointed opening; one UV tile per window"""
    z_bot = 0.0 if z_bot is None else z_bot
    pts = arch_pts(a, apex, seg)
    zmax = apex - z_bot
    for i in range(len(pts) - 1):
        (x0, z0), (x1, z1) = pts[i], pts[i + 1]
        u0 = (x0 + a) / (2 * a)
        u1 = (x1 + a) / (2 * a)
        v0 = 0.0
        v1 = (z0 - z_bot) / zmax if zmax > 0 else 1.0
        v2 = (z1 - z_bot) / zmax if zmax > 0 else 1.0
        v = [(x0, 0, z0), (x1, 0, z1), (x1, 0, z_bot), (x0, 0, z_bot)]
        mb.add(v, [(0, 1, 2, 3)], mat, M, uvs=[(u0, v1), (u1, v2), (u1, v0), (u0, v0)])


def wall_panel(name, W, H, openings, thick, mat_idx, materials, seg_per_m=3.0):
    """flat masonry panel in local XZ with pointed-arch openings
    (cx, half_w, spring, apex[, sill]) — the hole runs from `sill` to the arch top."""
    N = max(10, int(W * seg_per_m))
    xs = [-W / 2 + W * i / N for i in range(N + 1)]
    bottoms, sills = [], []
    for x in xs:
        b, sl = 0.0, 0.0
        for op in openings:
            cx, a, spring, apex = op[:4]
            sill = op[4] if len(op) > 4 else 0.0
            z = arch_z(x - cx, a, apex)
            if z is not None:
                if spring + z > b:
                    b = spring + z
                    sl = sill
        bottoms.append(b)
        sills.append(sl)
    mb = MB(name)
    for i in range(N):
        b0, b1 = bottoms[i], bottoms[i + 1]
        if b0 >= H - 0.02 and b1 >= H - 0.02:
            continue
        if min(sills[i], sills[i + 1]) > 0.02:
            s = min(sills[i], sills[i + 1])
            mb.add([(xs[i], 0, 0.0), (xs[i + 1], 0, 0.0), (xs[i + 1], 0, s), (xs[i], 0, s)],
                   [(0, 1, 2, 3)], mat_idx)
        mb.add([(xs[i], 0, b0), (xs[i + 1], 0, b1), (xs[i + 1], 0, H), (xs[i], 0, H)],
               [(0, 1, 2, 3)], mat_idx)
    ob = mb.build(materials)
    sol = ob.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = thick
    sol.offset = 0.0
    sol.use_even_offset = True
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=sol.name)
    return ob


def wall_rects(mb, mat, M, x0, x1, z0, z1, thick, holes):
    """axis-aligned wall slab with rectangular holes: [(hx0,hx1,hz0,hz1), ...]"""
    xs = sorted({x0, x1} | {h[0] for h in holes} | {h[1] for h in holes})
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        if xb - xa < 1e-6:
            continue
        xm = (xa + xb) / 2
        segs = [(z0, z1)]
        for (hx0, hx1, hz0, hz1) in holes:
            if hx0 <= xm <= hx1:
                new = []
                for (a, b) in segs:
                    if hz1 <= a or hz0 >= b:
                        new.append((a, b))
                        continue
                    if hz0 > a:
                        new.append((a, hz0))
                    if hz1 < b:
                        new.append((hz1, b))
                segs = new
        for (a, b) in segs:
            if b - a > 1e-3:
                box(mb, mat, (xb - xa, thick, b - a),
                    M @ Matrix.Translation(((xa + xb) / 2, 0, (a + b) / 2)))


def sheet(name, verts, faces, mat_idx, materials, thick=0.30):
    mb = MB(name)
    mb.v = [tuple(v) for v in verts]
    mb.f = [tuple(f) for f in faces]
    mb.m = [mat_idx] * len(faces)
    mb.uv = [None] * len(verts)
    ob = mb.build(materials)
    if thick > 0:
        sol = ob.modifiers.new("solid", "SOLIDIFY")
        sol.thickness = thick
        sol.offset = 0.0
        sol.use_even_offset = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=sol.name)
    return ob


# ------------------------------------------------------------------ materials
def make_material(name, tex, rough_tex=None, normal_tex=None, emit_tex=None,
                  metallic=0.0, emit_strength=0.0, tint=(1, 1, 1, 1), normal_strength=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Base Color"].default_value = tint

    def img(path):
        im = bpy.data.images.load(path)
        im.pack()
        return im

    if tex:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img(os.path.join(TEX_DIR, tex))
        n.interpolation = "Smart"
        nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
        nt.links.new(n.outputs["Color"], bsdf.inputs["Base Color"])
    if rough_tex:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img(os.path.join(TEX_DIR, rough_tex))
        n.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
        nt.links.new(n.outputs["Color"], bsdf.inputs["Roughness"])
    if normal_tex:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img(os.path.join(TEX_DIR, normal_tex))
        n.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if emit_tex:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img(os.path.join(TEX_DIR, emit_tex))
        nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
        nt.links.new(n.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def make_alpha_material(name, texfile, rough=0.92, tint=(1, 1, 1, 1)):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.blend_method = "CLIP"
    mat.alpha_threshold = 0.42
    mat.use_backface_culling = False
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    n = nt.nodes.new("ShaderNodeTexImage")
    im = bpy.data.images.load(os.path.join(TEX_DIR, texfile))
    im.pack()
    n.image = im
    n.interpolation = "Smart"
    nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
    nt.links.new(n.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(n.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Base Color"].default_value = tint
    return mat


def make_simple(name, base, rough, metallic=0.0, emit=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = base
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if emit:
        b.inputs["Emission Color"].default_value = emit
        b.inputs["Emission Strength"].default_value = emit_strength
    return mat


MAT_ORDER = ["marble", "floor", "granite", "vault", "cobble", "cliff", "ground", "moss",
             "gold_rune", "gold_trim", "iron", "carpet", "timber", "bark", "grass",
             "glass", "fire", "banner", "slate", "dark"]
MI = {n: i for i, n in enumerate(MAT_ORDER)}


def build_materials():
    m = {}
    m["marble"] = make_material("R3_Marble", "marble_pale_bc.jpg", "marble_pale_rough.jpg",
                                "marble_pale_normal.jpg", normal_strength=0.55)
    m["floor"] = make_material("R3_MarbleFloor", "marble_floor_bc.jpg", "marble_floor_rough.jpg",
                               "marble_floor_normal.jpg")
    m["granite"] = make_material("R3_Granite", "granite_ashlar_bc.jpg", "granite_ashlar_rough.jpg",
                                 "granite_ashlar_normal.jpg")
    m["vault"] = make_material("R3_Vault", "vault_stone_bc.jpg", "vault_stone_rough.jpg",
                               "vault_stone_normal.jpg")
    m["cobble"] = make_material("R3_Cobble", "cobble_bc.jpg", "cobble_rough.jpg", "cobble_normal.jpg")
    m["cliff"] = make_material("R3_Rock", "cliff_rock_bc.jpg", "cliff_rock_rough.jpg",
                               "cliff_rock_normal.jpg")
    m["ground"] = make_material("R3_Churchyard", "churchyard_bc.jpg", "churchyard_rough.jpg",
                                "churchyard_normal.jpg")
    m["moss"] = make_material("R3_MossStone", "moss_stone_bc.jpg", "moss_stone_rough.jpg",
                              "moss_stone_normal.jpg")
    m["gold_rune"] = make_material("R3_GoldRune", "gold_rune_bc.jpg", "gold_rune_rough.jpg",
                                   "gold_rune_normal.jpg", emit_tex="gold_rune_emit.jpg",
                                   emit_strength=1.6, metallic=0.55)
    m["gold_trim"] = make_material("R3_GoldTrim", "gold_ornament_bc.jpg", "gold_ornament_rough.jpg",
                                   "gold_ornament_normal.jpg", emit_tex="gold_ornament_emit.jpg",
                                   emit_strength=0.75, metallic=0.95)
    m["iron"] = make_material("R3_Iron", "iron_bc.jpg", "iron_rough.jpg", "iron_normal.jpg",
                              metallic=0.72)
    m["carpet"] = make_material("R3_Carpet", "carpet_bc.jpg", "carpet_rough.jpg", "carpet_normal.jpg")
    m["timber"] = make_material("R3_Timber", "timber_bc.jpg", "timber_rough.jpg", "timber_normal.jpg")
    m["bark"] = make_material("R3_Bark", "bark_bc.jpg", "bark_rough.jpg", "bark_normal.jpg")
    m["grass"] = make_alpha_material("R3_Tuft", "grass_tuft.png", 0.93)
    m["glass"] = make_material("R3_StainedGlass", "stained_glass_bc.jpg", "stained_glass_rough.jpg",
                               "stained_glass_normal.jpg", emit_tex="stained_glass_emit.jpg",
                               emit_strength=0.80)
    _b = m["glass"].node_tree.nodes.get("Principled BSDF")
    if _b:
        try:
            _b.inputs["Specular IOR Level"].default_value = 0.10
            _b.inputs["Roughness"].default_value = 0.55
            _b.inputs["IOR"].default_value = 1.05
        except Exception:
            pass
    m["fire"] = make_simple("R3_Fire", (0.9, 0.25, 0.03, 1), 1.0, emit=(1.0, 0.28, 0.04, 1),
                            emit_strength=2.4)
    m["banner"] = make_material("R3_Banner", "banner_bc.jpg", "banner_rough.jpg", "banner_normal.jpg")
    m["slate"] = make_material("R3_Slate", "slate_bc.jpg", "slate_rough.jpg", "slate_normal.jpg")
    m["dark"] = make_material("R3_StoneDark", "granite_ashlar_bc.jpg", "granite_ashlar_rough.jpg",
                              "granite_ashlar_normal.jpg", tint=(0.34, 0.335, 0.325, 1))
    return [m[n] for n in MAT_ORDER], m


def triplanar(ob, scale):
    me = ob.data
    if "UVMap" in me.uv_layers:
        me.uv_layers.remove(me.uv_layers["UVMap"])
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:
                u, v = co.y, co.z
            elif ax == 1:
                u, v = co.x, co.z
            else:
                u, v = co.x, co.y
            uv.data[li].uv = (u / scale, v / scale)


# ------------------------------------------------------------------ terrain mesh
def build_terrain(materials):
    N = 80
    step = TILE / N
    mb = MB("Terrain")
    H = [[final_h(-HALF + i * step, -HALF + j * step) for j in range(N + 1)] for i in range(N + 1)]
    verts = [(-HALF + i * step, -HALF + j * step, H[i][j]) for j in range(N + 1) for i in range(N + 1)]
    faces, mats = [], []
    for j in range(N):
        for i in range(N):
            a = j * (N + 1) + i
            b = a + 1
            c = a + (N + 1) + 1
            d = a + (N + 1)
            sl = (abs(H[i][j] - H[i + 1][j + 1]) + abs(H[i + 1][j] - H[i][j + 1])) / (2 * step * 1.414)
            xc = -HALF + (i + 0.5) * step
            yc = -HALF + (j + 0.5) * step
            hc = 0.25 * (H[i][j] + H[i + 1][j] + H[i][j + 1] + H[i + 1][j + 1])
            on_terrace = abs(xc) < platform_w(yc) + 1.0 and -42.0 < yc < 52.0
            faces.append((a, b, c, d))
            if sl > 0.62:
                mats.append(MI["cliff"])
            elif road_dist(xc, yc) < 1.2:
                mats.append(MI["cobble"])
            elif on_terrace and yc < -4.0:
                mats.append(MI["cobble"] if (i * 3 + j * 5) % 5 else MI["ground"])
            elif hc > 8.6:
                mats.append(MI["granite"] if (i + j) % 7 == 0 else MI["ground"])
            else:
                mats.append(MI["ground"])
    mb.v = verts
    mb.f = faces
    mb.m = mats
    mb.uv = [None] * len(verts)
    ob = mb.build(materials)
    triplanar(ob, 7.0)
    return ob


def build_paving(materials):
    """marble paving of nave + aisles + crossing + apse + forecourt, 1.2 m slabs"""
    mb = MB("Cathedral_Paving")
    S = 4.8                      # metres per texture tile (4 x 1.2 m slabs)

    def quad(p0, p1, p2, p3):
        mb.add([p0, p1, p2, p3], [(0, 1, 2, 3)], MI["floor"],
               uvs=[(p0[0] / S, p0[1] / S), (p1[0] / S, p1[1] / S),
                    (p2[0] / S, p2[1] / S), (p3[0] / S, p3[1] / S)])

    z = FLOOR + 0.05

    def rect(x0, x1, y0, y1, dz=0.0):
        nx = max(1, int((x1 - x0) / 2.4))
        ny = max(1, int((y1 - y0) / 2.4))
        for i in range(nx):
            for j in range(ny):
                xa = x0 + (x1 - x0) * i / nx
                xb = x0 + (x1 - x0) * (i + 1) / nx
                ya = y0 + (y1 - y0) * j / ny
                yb = y0 + (y1 - y0) * (j + 1) / ny
                quad((xa, ya, z + dz), (xb, ya, z + dz), (xb, yb, z + dz), (xa, yb, z + dz))

    rect(-18.4, 18.4, -13.2, 22.4)          # nave + aisles
    rect(-21.3, 21.3, 22.4, 30.4)           # crossing + transept
    rect(-12.0, 12.0, -16.2, -13.2)         # forecourt landing
    # apse fan
    cx, cy, R = 0.0, 30.4, 10.3
    seg = 22
    for i in range(seg):
        a0 = math.pi * i / seg
        a1 = math.pi * (i + 1) / seg
        p0 = (cx, cy, z)
        p1 = (cx + math.cos(a0) * R, cy + math.sin(a0) * R, z)
        p2 = (cx + math.cos(a1) * R, cy + math.sin(a1) * R, z)
        mb.add([p0, p1, p2], [(0, 1, 2)], MI["floor"],
               uvs=[(p0[0] / S, p0[1] / S), (p1[0] / S, p1[1] / S), (p2[0] / S, p2[1] / S)])
    return mb.build(materials)


# ------------------------------------------------------------------ roads
def road_z(pts2d, floor=ROAD_Y):
    zs = [max(terrain_h(x, y), floor) for (x, y) in pts2d]
    for _ in range(2):
        zs = [zs[0]] + [(zs[i - 1] + 2 * zs[i] + zs[i + 1]) / 4.0 for i in range(1, len(zs) - 1)] + [zs[-1]]
    out = []
    for (x, y), z in zip(pts2d, zs):
        if abs(abs(x) - HALF) < 1e-6 or abs(abs(y) - HALF) < 1e-6:
            z = BORDER_Y
        out.append((x, y, z))
    return out


MAIN_S = [(0, -60), (0, -54), (0, -48), (0, -44), (0, -40)]
BACK_N = [(0, 44), (0, 47), (0, 50), (0, 54), (0, 60)]
SIDE_E = [(23.0, 0), (28.0, 0), (34.0, 0), (44.0, 0), (52.0, 0), (60.0, 0)]
SIDE_W = [(-23.0, 0), (-28.0, 0), (-34.0, 0), (-44.0, 0), (-52.0, 0), (-60.0, 0)]


def add_roads():
    ROADS.clear()
    ROADS.append(dict(name="main_s", pts=road_z(MAIN_S), w=3.0, blend=3.4,
                      mat=MI["cobble"], off=0.06))
    ROADS.append(dict(name="back_n", pts=road_z(BACK_N), w=3.0, blend=3.0,
                      mat=MI["cobble"], off=0.06))
    ROADS.append(dict(name="side_e", pts=road_z(SIDE_E), w=3.0, blend=3.4,
                      mat=MI["cobble"], off=0.06))
    ROADS.append(dict(name="side_w", pts=road_z(SIDE_W), w=3.0, blend=3.4,
                      mat=MI["cobble"], off=0.06))
    # side staircases only carve the terrain (the steps themselves are drawn separately)
    for sx in (-1, 1):
        pts = []
        for i in range(9):
            t = i / 8.0
            pts.append((sx * lerp(19.2, 26.0, t), 0.0, lerp(FLOOR, 6.05, t) - 0.38))
        ROADS.append(dict(name="sstair_%d" % sx, pts=pts, w=2.7, blend=2.2,
                          mat=MI["granite"], off=0.0, draw=False))
    return ROADS


def road_ribbon(materials, pts, name, half_w=3.0, tex_scale=2.4, z_off=0.06, mat=None,
                kerb=False):
    mb = MB(name)
    dense = []
    for i in range(len(pts) - 1):
        ax, ay, az = pts[i]
        bx, by, bz = pts[i + 1]
        n = max(2, int(math.hypot(bx - ax, by - ay) / 1.4))
        for k in range(n):
            t = k / n
            dense.append((lerp(ax, bx, t), lerp(ay, by, t), lerp(az, bz, t)))
    dense.append(pts[-1])
    left, right = [], []
    for i, (x, y, z) in enumerate(dense):
        if i == 0:
            dx, dy = dense[1][0] - x, dense[1][1] - y
        elif i == len(dense) - 1:
            dx, dy = x - dense[-2][0], y - dense[-2][1]
        else:
            dx, dy = dense[i + 1][0] - dense[i - 1][0], dense[i + 1][1] - dense[i - 1][1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L

        def cl(px, py):
            return (max(-HALF, min(HALF, px)), max(-HALF, min(HALF, py)), z)

        left.append(cl(x + nx * half_w, y + ny * half_w))
        right.append(cl(x - nx * half_w, y - ny * half_w))
    uvv = 0.0
    for i in range(len(dense) - 1):
        seg = math.hypot(dense[i + 1][0] - dense[i][0], dense[i + 1][1] - dense[i][1])
        w = 2 * half_w
        uv0 = (0.0, uvv / tex_scale)
        uv1 = (w / tex_scale, uvv / tex_scale)
        uv2 = (w / tex_scale, (uvv + seg) / tex_scale)
        uv3 = (0.0, (uvv + seg) / tex_scale)
        uvv += seg
        v = [left[i], right[i], right[i + 1], left[i + 1]]
        mb.add([(p[0], p[1], p[2] + z_off) for p in v], [(0, 1, 2, 3)], mat,
               uvs=[uv0, uv1, uv2, uv3])
    ob = mb.build(materials)
    if not ob.data.uv_layers:
        triplanar(ob, tex_scale)
    return ob


def build_roads(materials):
    return [road_ribbon(materials, r["pts"], "Road_" + r["name"], half_w=r["w"],
                        z_off=r["off"], mat=r["mat"]) for r in ROADS if r.get("draw", True)]


# ------------------------------------------------------------------ layout constants
FAC_Y = -13.5            # facade wall centre line
PX = 9.6                 # nave arcade axis
AISLE = 18.5             # aisle outer wall axis
PIER_TOP = 14.2          # capital / arcade spring
ARC_APEX = 4.2           # arcade arch rise above the spring
CLER_TOP = 24.0          # top of the clerestory wall / vault spring
VAULT_APEX = 28.6
AISLE_TOP = 14.2
PIER_Y = [-10.0, -4.6, 0.8, 6.2, 11.6, 17.0, 22.4]
BAYS = [(PIER_Y[i], PIER_Y[i + 1]) for i in range(len(PIER_Y) - 1)]
AX = 30.4                # apse centre y
AR = 10.6                # apse radius
ROT90 = Matrix.Rotation(math.pi / 2, 4, "Z")


def poly_wall(mb, mat, M, pts_xz, thick):
    """extrude a 2D polygon given in local XZ along local Y"""
    n = len(pts_xz)
    v = [(p[0], 0.0, p[1]) for p in pts_xz] + [(p[0], thick, p[1]) for p in pts_xz]
    f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        f.append((i, j, n + j, n + i))
    mb.add(v, f, mat, M)


def panel_from_quads(name, quads, mat_idx, materials, thick):
    mb = MB(name)
    for q in quads:
        mb.add(q, [(0, 1, 2, 3)], mat_idx)
    ob = mb.build(materials)
    if thick > 0:
        sol = ob.modifiers.new("solid", "SOLIDIFY")
        sol.thickness = thick
        sol.offset = 0.0
        sol.use_even_offset = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=sol.name)
    return ob


# ------------------------------------------------------------------ great stair
def build_stair(mb, objs):
    """26-step processional flight from the approach (5.06) to the terrace (9.0)"""
    y0, y1 = -40.0, -16.0
    n = 26
    hw = 9.2
    rise = (FLOOR - ROAD_Y) / n
    tread = (y1 - y0) / n
    for i in range(n):
        ya = y0 + i * tread
        top = ROAD_Y + (i + 1) * rise
        # stone tread, slightly oversize so the nosing overhangs
        box(mb, MI["granite"], (2 * hw, tread + 0.16, 0.34),
            mat_trans((0, ya + tread / 2, top - 0.17)))
        # worn centre channel
        if i % 3 == 0:
            box(mb, MI["marble"], (2 * hw - 1.2, tread + 0.14, 0.06),
                mat_trans((0, ya + tread / 2, top + 0.01)))
    # cheek walls / balustrade
    for sx in (-1, 1):
        box(mb, MI["granite"], (0.95, 24.4, 0.55), mat_trans((sx * (hw + 0.5), -28.0, ROAD_Y + 1.4), (0.163, 0, 0)))
        for k in range(12):
            y = y0 + 0.9 + k * 2.0
            t = (y - y0) / (y1 - y0)
            z = ROAD_Y + (FLOOR - ROAD_Y) * ss01(t)
            box(mb, MI["granite"], (1.15, 1.15, 1.5), mat_trans((sx * (hw + 0.5), y, z + 0.75)))
            box(mb, MI["marble"], (1.35, 1.35, 0.16), mat_trans((sx * (hw + 0.5), y, z + 1.55)))
            if k % 4 == 1:
                cyl(mb, MI["marble"], 0.30, 0.02, 1.1, 6, mat_trans((sx * (hw + 0.5), y, z + 1.62)))
    # rubble on the edges of the flight
    rr = random.Random(3111)
    for k in range(22):
        x = rr.uniform(-hw - 0.4, hw + 0.4)
        y = rr.uniform(y0 + 1.0, y1 - 1.0)
        t = (y - y0) / (y1 - y0)
        z = ROAD_Y + (FLOOR - ROAD_Y) * ss01(t)
        if abs(x) > hw - 1.4 and rr.random() < 0.5:
            boulder(mb, MI["cliff"], (x, y, z + 0.12), rr.uniform(0.25, 0.55), 3200 + k, 0.5)
    # carpet runner up the middle
    for i in range(n):
        ya = y0 + i * tread
        top = ROAD_Y + (i + 1) * rise
        if 9 <= i <= 11 or 17 <= i <= 18:
            continue                    # torn away
        mb.add([(-1.65, ya + 0.02, top + 0.035), (1.65, ya + 0.02, top + 0.035),
                (1.65, ya + tread + 0.02, top + 0.035), (-1.65, ya + tread + 0.02, top + 0.035)],
               [(0, 1, 2, 3)], MI["carpet"],
               uvs=[(0.02, 0), (0.98, 0), (0.98, 1), (0.02, 1)])


def build_side_stairs(mb):
    """two side staircases: aisle door (9.0) down to the garden path (6.0)"""
    for sx in (-1, 1):
        n = 16
        x0, x1 = 19.2, 26.0
        z0, z1 = FLOOR, 6.05
        rise = (z0 - z1) / n
        tread = (x1 - x0) / n
        for i in range(n):
            x = x0 + i * tread
            top = z0 - (i + 1) * rise
            box(mb, MI["granite"], (tread + 0.12, 5.4, 0.36), mat_trans((x + tread / 2, 0, top - 0.18)))
        for sy in (-1, 1):
            box(mb, MI["granite"], (x1 - x0 + 1.2, 0.8, 0.9),
                mat_trans(((x0 + x1) / 2, sy * 3.1, (z0 + z1) / 2 - 0.2), (0, -0.185, 0)))
        # porch jamb
        for sy in (-1, 1):
            box(mb, MI["marble"], (1.0, 1.0, 4.6), mat_trans((19.0, sy * 2.7, FLOOR + 2.3)))
            cyl(mb, MI["marble"], 0.55, 0.02, 1.4, 6, mat_trans((19.0, sy * 2.7, FLOOR + 4.6)))


# ------------------------------------------------------------------ piers & arcade
def pier(mb, x, y, z0=FLOOR, z1=PIER_TOP, r=0.66):
    cyl(mb, MI["marble"], r, r * 0.96, z1 - z0 - 0.9, 14, mat_trans((x, y, z0 + 0.45)))
    for k in range(4):
        a = k * math.tau / 4 + math.pi / 4
        cyl(mb, MI["marble"], 0.235, 0.215, z1 - z0 - 1.5, 8,
            mat_trans((x + math.cos(a) * (r + 0.16), y + math.sin(a) * (r + 0.16), z0 + 0.6)))
    # base
    box(mb, MI["granite"], (2.05, 2.05, 0.42), mat_trans((x, y, z0 + 0.21)))
    box(mb, MI["granite"], (1.75, 1.75, 0.26), mat_trans((x, y, z0 + 0.55)))
    # capital
    box(mb, MI["marble"], (1.85, 1.85, 0.30), mat_trans((x, y, z1 - 0.15)))
    box(mb, MI["marble"], (1.60, 1.60, 0.22), mat_trans((x, y, z1 - 0.40)))
    # gilded collar
    box(mb, MI["gold_trim"], (1.30, 1.30, 0.10), mat_trans((x, y, z1 - 0.56)))


def build_nave(mb, objs, materials):
    # piers
    for y in PIER_Y:
        for sx in (-1, 1):
            pier(mb, sx * PX, y)
    # respond piers against the facade
    for sx in (-1, 1):
        box(mb, MI["marble"], (0.9, 1.0, 5.4), mat_trans((sx * PX, FAC_Y + 0.9, FLOOR + 2.7)))

    # ---- nave wall (arcade arches + clerestory windows) both sides
    W = 35.9
    cy = (FAC_Y + PIER_Y[-1]) / 2.0
    openings = []
    for (ya, yb) in BAYS:
        mid = (ya + yb) / 2.0
        openings.append((mid - cy, (yb - ya) / 2.0 - 0.66, 0.0, ARC_APEX))
    win_open = []
    for (ya, yb) in BAYS:
        mid = (ya + yb) / 2.0
        for dx in (-1.12, 1.12):
            win_open.append((mid + dx - cy, 0.60, 4.9, 3.35, 2.15))
    for sx in (-1, 1):
        M = Matrix.Translation((sx * PX, cy, PIER_TOP)) @ ROT90
        pan = wall_panel("NaveWall_%d" % (sx + 2), W, CLER_TOP - PIER_TOP, openings + win_open,
                         1.30, MI["marble"], materials, seg_per_m=3.4)
        pan.matrix_world = M
        objs.append(pan)
        for (cx, a, spring, apex, sill) in win_open:
            glass_fill(mb, MI["glass"], M @ Matrix.Translation((cx, 0, spring)), a, 0.0, apex,
                       z_bot=sill - spring)
            # central mullion + sill
            box(mb, MI["iron"], (0.09, 0.14, spring + apex - sill - 0.3),
                M @ Matrix.Translation((cx, 0, sill + (spring + apex - sill) / 2)))
            box(mb, MI["marble"], (2 * a + 0.5, 1.6, 0.18),
                M @ Matrix.Translation((cx, 0, sill - 0.02)))
        # archivolts on the arcade arches
        for (ya, yb) in BAYS:
            mid = (ya + yb) / 2.0
            M2 = Matrix.Translation((sx * (PX + 0.66), mid, PIER_TOP)) @ ROT90
            arch_band(mb, MI["marble"], M2, (yb - ya) / 2.0 - 0.66, ARC_APEX, 1.1, 0.34, 16)

    # ---- aisle outer walls
    AW = 35.4
    acy = (FAC_Y + 0.0) / 2.0 + 0.0
    acy = (FAC_Y + PIER_Y[-1]) / 2.0
    aopen = []
    for yy in (-10.8, -5.4, 5.4, 10.8, 16.2, 21.0):
        aopen.append((yy - acy, 0.95, 1.9, 3.0, 1.05))
    aopen.append((0.0 - acy, 1.45, 2.3, 2.2))       # side door on the boundary road axis
    for sx in (-1, 1):
        M = Matrix.Translation((sx * AISLE, acy, FLOOR)) @ ROT90
        pan = wall_panel("AisleWall_%d" % (sx + 2), AW, AISLE_TOP - FLOOR, aopen,
                         1.25, MI["marble"], materials, seg_per_m=3.4)
        pan.matrix_world = M
        objs.append(pan)
        for (cx, a, spring, apex, sill) in aopen[:-1]:
            glass_fill(mb, MI["glass"], M @ Matrix.Translation((cx, 0, spring)), a, 0.0, apex,
                       z_bot=sill - spring)
            box(mb, MI["iron"], (0.07, 0.12, spring + apex - sill - 0.2),
                M @ Matrix.Translation((cx, 0, sill + (spring + apex - sill) / 2)))
            box(mb, MI["marble"], (2 * a + 0.5, 1.3, 0.16),
                M @ Matrix.Translation((cx, 0, sill - 0.02)))
        # door reveal: dark timber leaves inside the side door
        box(mb, MI["timber"], (2.6, 0.35, 2.4),
            M @ Matrix.Translation((0.0 - acy, 0, 1.55)))
        box(mb, MI["marble"], (0.9, AW, 0.30), mat_trans((sx * AISLE, acy, AISLE_TOP - 0.15)))

    # ---- aisle ceilings: flat ribbed slabs, east side broken open
    for sx in (-1, 1):
        for bi, (ya, yb) in enumerate(BAYS):
            if sx > 0 and bi in (2, 4):
                continue                        # collapsed
            mb.add([(sx * PX, ya, 13.55), (sx * AISLE, ya, 13.55),
                    (sx * AISLE, yb, 13.55), (sx * PX, yb, 13.55)],
                   [(0, 1, 2, 3)], MI["vault"])
            ribbon3d(mb, MI["marble"],
                     [(sx * PX, ya, 13.35), (sx * (PX + AISLE) / 2, ya, 13.15), (sx * AISLE, ya, 13.35)],
                     0.30, 0.34)
            ribbon3d(mb, MI["marble"],
                     [(sx * PX, ya, 13.3), (sx * PX, yb, 13.3)], 0.26, 0.30)
        # arcade spandrel strip above the arches, closing the aisle from the nave
        box(mb, MI["marble"], (0.55, AW, 0.6), mat_trans((sx * PX, acy, 13.9)))

    # ---- nave vault: ribs + webs
    for bi, (ya, yb) in enumerate(BAYS):
        mid = (ya + yb) / 2.0
        # transverse rib on the pier line
        pts = [(PX * -1 * 0 + x, ya, CLER_TOP + z) for (x, z) in
               [(-PX, 0.0), (-PX * 0.72, VAULT_APEX - CLER_TOP - 0.55), (-PX * 0.4, VAULT_APEX - CLER_TOP - 0.05),
                (0, VAULT_APEX - CLER_TOP), (PX * 0.4, VAULT_APEX - CLER_TOP - 0.05),
                (PX * 0.72, VAULT_APEX - CLER_TOP - 0.55), (PX, 0.0)]]
        ribbon3d(mb, MI["marble"], pts, 0.46, 0.52)
        # diagonal ribs
        for sx in (-1, 1):
            dp = []
            for k in range(11):
                t = k / 10.0
                x = lerp(sx * PX, -sx * PX, t)
                y = lerp(ya, yb, t)
                z = CLER_TOP + (VAULT_APEX - CLER_TOP) * math.sin(math.pi * t) ** 0.75
                dp.append((x, y, z))
            ribbon3d(mb, MI["marble"], dp, 0.38, 0.46)
        # ridge rib
        ribbon3d(mb, MI["marble"], [(0, ya, VAULT_APEX), (0, mid, VAULT_APEX - 0.12), (0, yb, VAULT_APEX)],
                 0.34, 0.40)
        # web
        if bi == 3:
            continue                            # this bay is open to the sky
        hole = 0.0
        if bi in (1, 5):
            hole = 0.52
        rr = random.Random(4100 + bi)
        NX, NY = 7, 4
        verts = []
        for j in range(NY + 1):
            row = []
            for i in range(NX + 1):
                u = -1 + 2 * i / NX
                v = -1 + 2 * j / NY
                x = u * PX
                y = lerp(ya, yb, (v + 1) / 2)
                f = (1 - u * u) * (0.5 + 0.5 * (1 - v * v))
                z = CLER_TOP + (VAULT_APEX - CLER_TOP) * max(0.0, f) ** 0.85
                row.append((x, y, z))
            verts.append(row)
        quads = []
        for j in range(NY):
            for i in range(NX):
                u = -1 + 2 * (i + 0.5) / NX
                v = -1 + 2 * (j + 0.5) / NY
                if hole > 0 and (u * u * 0.8 + v * v) < hole:
                    continue
                quads.append([verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]])
        objs.append(sheet("VaultWeb_%02d" % bi, [p for q in quads for p in q],
                          [(4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3) for k in range(len(quads))],
                          MI["vault"], materials, 0.26))


# ------------------------------------------------------------------ facade & towers
def build_facade(mb, objs, materials):
    W = 37.0
    H = 21.0                     # 9.0 .. 30.0
    openings = [(0.0, 3.6, 6.2, 8.0), (-11.9, 1.7, 4.0, 3.8), (11.9, 1.7, 4.0, 3.8)]
    pan = wall_panel("Facade", W, H, openings, 1.7, MI["marble"], materials, seg_per_m=3.0)
    pan.location = (0, FAC_Y, FLOOR)
    objs.append(pan)
    # portal archivolts, stepping outwards
    for depth, thick in ((0.85, 0.44), (0.35, 0.30)):
        for (cx, a, spring, apex) in openings:
            M = Matrix.Translation((cx, FAC_Y - 0.85 - depth, FLOOR + spring))
            arch_band(mb, MI["marble"], M, a, apex, depth, thick, 16)
    # doors: the great portal stands open (leaves torn off), side doors still shut
    for (cx, a, spring, apex) in openings[1:]:
        box(mb, MI["timber"], (2 * a - 0.5, 0.45, spring + apex * 0.55),
            mat_trans((cx, FAC_Y + 0.55, FLOOR + (spring + apex * 0.55) / 2)))
        box(mb, MI["iron"], (2 * a - 0.3, 0.16, 0.24),
            mat_trans((cx, FAC_Y + 0.30, FLOOR + 2.1)))
    # one leaf still hanging by a hinge inside the great portal
    box(mb, MI["timber"], (0.4, 3.4, 6.2), mat_trans((-3.0, FAC_Y + 2.1, FLOOR + 3.1), (0, 0, 0.18)))
    # jamb figures either side of the great portal
    for sx in (-1, 1):
        for k in range(4):
            zz = FLOOR + 0.2 + k * 3.1
            box(mb, MI["marble"], (0.70, 0.70, 2.6), mat_trans((sx * (3.95 + 0.0), FAC_Y - 0.55, zz + 1.3)))
            box(mb, MI["marble"], (0.55, 0.55, 0.42), mat_trans((sx * 3.95, FAC_Y - 0.62, zz + 2.45)))
            box(mb, MI["granite"], (0.92, 0.92, 0.28), mat_trans((sx * 3.95, FAC_Y - 0.55, zz)))
    # tympanum: gilded rune over the doors
    cyl(mb, MI["gold_rune"], 1.15, 1.15, 0.12, 22,
        mat_trans((0.0, FAC_Y + 0.35, FLOOR + 10.6), (math.pi / 2, 0, 0)))
    cyl(mb, MI["marble"], 1.45, 1.45, 0.10, 22,
        mat_trans((0.0, FAC_Y + 0.42, FLOOR + 10.6), (math.pi / 2, 0, 0)))
    # ---- rose storey
    wall_rects(mb, MI["marble"], Matrix.Translation((0, FAC_Y, 0)), -W / 2, W / 2, 30.0, 39.6, 1.7,
               [(-4.35, 4.35, 30.4, 39.2)])
    # two lancets flanking the rose
    for sx in (-1, 1):
        cxx = sx * 7.2
        mb.add([(cxx - 1.05, FAC_Y + 0.02, 31.2), (cxx + 1.05, FAC_Y + 0.02, 31.2),
                (cxx + 1.05, FAC_Y + 0.02, 38.4), (cxx - 1.05, FAC_Y + 0.02, 38.4)],
               [(0, 1, 2, 3)], MI["glass"], uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        M = Matrix.Translation((cxx, FAC_Y - 0.10, 31.2))
        arch_band(mb, MI["marble"], M @ Matrix.Translation((0, 0, 4.2)), 1.05, 3.0, 0.55, 0.32, 12)
        for dz in (-1.0, 1.0):
            box(mb, MI["marble"], (0.28, 0.62, 7.4), mat_trans((cxx + dz * 1.15, FAC_Y - 0.16, 34.8)))
        box(mb, MI["marble"], (2.6, 0.62, 0.30), mat_trans((cxx, FAC_Y - 0.16, 31.1)))
    # glass filling the whole square light, then the stone wheel in front of it
    mb.add([(-4.35, FAC_Y + 0.02, 30.4), (4.35, FAC_Y + 0.02, 30.4),
            (4.35, FAC_Y + 0.02, 39.2), (-4.35, FAC_Y + 0.02, 39.2)],
           [(0, 1, 2, 3)], MI["glass"], uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    rc = (0.0, FAC_Y - 0.10, 34.8)
    seg = 28
    r0, r1 = 3.55, 4.30
    for i in range(seg):
        a0 = math.tau * i / seg
        a1 = math.tau * (i + 1) / seg
        def P(rad, a):
            return (rc[0] + math.cos(a) * rad, rc[1], rc[2] + math.sin(a) * rad)
        q = [P(r0, a0), P(r1, a0), P(r1, a1), P(r0, a1)]
        mb.add(q + [(p[0], p[1] - 0.55, p[2]) for p in q],
               [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)],
               MI["marble"])
    for k in range(12):
        a = math.tau * k / 12
        L = 3.55
        box(mb, MI["marble"], (0.36, 0.5, L),
            mat_trans((rc[0] + math.cos(a) * L / 2, rc[1] - 0.02, rc[2] + math.sin(a) * L / 2),
                      (0, -a + math.pi / 2, 0)))
    cyl(mb, MI["marble"], 0.95, 0.95, 0.6, 12, mat_trans((rc[0], rc[1] - 0.30, rc[2] - 0.0), (math.pi / 2, 0, 0)))
    cyl(mb, MI["gold_trim"], 0.62, 0.62, 0.24, 12, mat_trans((rc[0], rc[1] - 0.36, rc[2]), (math.pi / 2, 0, 0)))
    # ---- gable above the rose
    poly = [(-18.5, 39.6), (-18.5, 41.2), (-13.5, 40.4), (-8.0, 42.6), (-2.0, 44.4),
            (3.4, 42.0), (7.6, 40.2), (12.0, 41.8), (18.5, 40.6), (18.5, 39.6)]
    poly_wall(mb, MI["marble"], Matrix.Translation((0, FAC_Y - 0.85, 0)), poly, 1.7)
    # facade buttress strips
    for sx in (-1, 1):
        for xx in (6.9, 14.6):
            box(mb, MI["marble"], (1.5, 1.7, 24.0), mat_trans((sx * xx, FAC_Y - 0.5, FLOOR + 12.0)))
            box(mb, MI["marble"], (2.0, 2.2, 0.5), mat_trans((sx * xx, FAC_Y - 0.5, FLOOR + 24.1)))
            cyl(mb, MI["marble"], 0.62, 0.02, 3.0, 6, mat_trans((sx * xx, FAC_Y - 0.5, FLOOR + 24.3)))


def build_towers(mb, objs, materials):
    for sx in (-1, 1):
        cx, cy = sx * 16.3, -16.6
        base = FLOOR
        box(mb, MI["granite"], (8.6, 8.6, 2.4), mat_trans((cx, cy, base - 1.15)))
        # shaft
        wedge(mb, MI["marble"], (7.4, 7.4, 30.5), mat_trans((cx, cy, base + 15.25)), taper=0.90)
        # corner buttresses
        for dx in (-1, 1):
            for dy in (-1, 1):
                wedge(mb, MI["granite"], (1.5, 1.5, 28.0),
                      mat_trans((cx + dx * 3.55, cy + dy * 3.55, base + 14.0)), taper=0.55)
        # string courses
        for z in (17.0, 23.5, 30.0, 36.0):
            box(mb, MI["granite"], (7.9, 7.9, 0.42), mat_trans((cx, cy, base + z)))
        # lancet slots on all four faces
        for (dx, dy, rot) in ((0, -1, 0), (0, 1, 0), (-1, 0, math.pi / 2), (1, 0, math.pi / 2)):
            px, py = cx + dx * 3.55, cy + dy * 3.55
            for z in (19.0, 25.5, 32.0):
                for off in (-1.35, 1.35):
                    box(mb, MI["dark"], (1.0, 0.35, 3.4),
                        mat_trans((px + (off if dy else 0), py + (off if dx else 0), base + z),
                                  (0, 0, rot)))
        # belfry openings
        for (dx, dy, rot) in ((0, -1, 0), (0, 1, 0), (-1, 0, math.pi / 2), (1, 0, math.pi / 2)):
            px, py = cx + dx * 3.5, cy + dy * 3.5
            box(mb, MI["dark"], (3.6, 0.6, 5.4), mat_trans((px, py, base + 33.4), (0, 0, rot)))
        # broken crown
        rr = random.Random(7000 + sx)
        for k in range(12):
            a = k * math.tau / 12
            hh = rr.uniform(0.7, 2.9)
            box(mb, MI["marble"], (1.9, 0.9, hh),
                mat_trans((cx + math.cos(a) * 3.35, cy + math.sin(a) * 3.35, base + 38.6 + hh / 2),
                          (0, 0, a + math.pi / 2)))
        for a in (0.5, 3.4):
            cyl(mb, MI["marble"], 0.62, 0.10, 4.2, 7,
                mat_trans((cx + math.cos(a) * 3.2, cy + math.sin(a) * 3.2, base + 39.0)))
        # a stunted broken spire stump
        cyl(mb, MI["marble"], 2.7, 1.1, 4.2, 8,
            mat_trans((cx, cy, base + 38.4)), jag=[0.55 + 0.45 * abs(math.sin(k * 1.9)) for k in range(8)])


# ------------------------------------------------------------------ buttresses
def build_buttresses(mb):
    for sx in (-1, 1):
        for yy in PIER_Y[:-1]:
            x0 = AISLE + 0.4
            # outer pier, stepped
            wedge(mb, MI["marble"], (2.9, 2.2, 7.6), mat_trans((sx * (x0 + 1.35), yy, 12.8)), taper=0.72)
            box(mb, MI["granite"], (3.4, 2.6, 1.1), mat_trans((sx * (x0 + 1.5), yy, 9.55)))
            # pinnacle
            cyl(mb, MI["marble"], 0.75, 0.62, 4.4, 6, mat_trans((sx * (x0 + 1.35), yy, 16.6)))
            cyl(mb, MI["marble"], 0.78, 0.02, 3.2, 6, mat_trans((sx * (x0 + 1.35), yy, 21.0)))
            # flying arch back into the clerestory
            pts = []
            for k in range(9):
                t = k / 8.0
                x = lerp(sx * (x0 + 1.2), sx * (PX + 0.5), t)
                z = lerp(16.9, 21.6, t) + 1.5 * math.sin(math.pi * t)
                pts.append((x, yy, z))
            ribbon3d(mb, MI["marble"], pts, 0.62, 0.7)


# ------------------------------------------------------------------ apse
def curved_panel(name, cx, cy, r, a0, a1, z0, height, openings, thick, mat_idx, materials, seg=44):
    """curved wall segment with pointed-arch openings (theta_c, half_w_m, spring, apex[, sill])"""
    quads = []
    angs = [a0 + (a1 - a0) * i / seg for i in range(seg + 1)]
    zs, sills = [], []
    for a in angs:
        zstart, sl = 0.0, 0.0
        for op in openings:
            thc, halfw, spring, apex = op[:4]
            sill = op[4] if len(op) > 4 else 0.0
            xl = (a - thc) * r
            if abs(xl) >= halfw:
                continue
            z = arch_z(xl, halfw, apex)
            if z is not None and spring + z > zstart:
                zstart = spring + z
                sl = sill
        zs.append(zstart)
        sills.append(sl)
    for i in range(seg):
        z0i, z1i = zs[i], zs[i + 1]
        if z0i >= height - 0.02 and z1i >= height - 0.02:
            continue
        a, b = angs[i], angs[i + 1]
        pa = (cx + math.cos(a) * r, cy + math.sin(a) * r)
        pb = (cx + math.cos(b) * r, cy + math.sin(b) * r)
        if min(sills[i], sills[i + 1]) > 0.02:
            s = min(sills[i], sills[i + 1])
            quads.append([(pa[0], pa[1], z0), (pb[0], pb[1], z0),
                          (pb[0], pb[1], z0 + s), (pa[0], pa[1], z0 + s)])
        quads.append([(pa[0], pa[1], z0 + z0i), (pb[0], pb[1], z0 + z1i),
                      (pb[0], pb[1], z0 + height), (pa[0], pa[1], z0 + height)])
    return panel_from_quads(name, quads, mat_idx, materials, thick)


def build_apse(mb, objs, materials):
    # apse wall with three tall lancets (the north one is shattered open)
    aopen = [(math.radians(55), 1.55, 4.9, 7.4, 2.4),
             (math.radians(90), 1.95, 4.4, 9.4, 3.1),
             (math.radians(125), 1.55, 4.9, 7.4, 2.4)]
    objs.append(curved_panel("ApseWall", 0.0, AX, AR, 0.0, math.pi, FLOOR, 15.0, aopen,
                             1.3, MI["marble"], materials, seg=54))
    for (thc, halfw, spring, apex, sill) in aopen[:1] + aopen[2:]:
        a = thc
        M = (Matrix.Translation((math.cos(a) * AR, AX + math.sin(a) * AR, FLOOR + spring))
             @ Matrix.Rotation(a - math.pi / 2, 4, "Z"))
        glass_fill(mb, MI["glass"], M, halfw, 0.0, apex, z_bot=sill - spring)
        box(mb, MI["iron"], (0.08, 0.12, spring + apex - sill - 0.3),
            M @ Matrix.Translation((0, 0, sill - spring + (spring + apex - sill) / 2)))
        box(mb, MI["marble"], (2 * halfw + 0.6, 1.4, 0.2), M @ Matrix.Translation((0, 0, sill - spring - 0.02)))
        for d in (-0.7, 0.7):
            arch_band(mb, MI["marble"], M, halfw + d * 0.12, apex + d * 0.10, 0.35, 0.22, 10)
    # archivolt over the shattered central light
    M = (Matrix.Translation((0.0, AX + AR, FLOOR + 4.4)) @ Matrix.Rotation(math.pi / 2, 4, "Z"))
    arch_band(mb, MI["marble"], M, 1.95, 9.4, 0.9, 0.5, 16)
    # apse ribs fanning to a broken boss
    for k in range(9):
        a = math.radians(10 + k * 20)
        p0 = (math.cos(a) * AR, AX + math.sin(a) * AR, FLOOR + 15.0)
        p1 = (math.cos(a) * AR * 0.45, AX + math.sin(a) * AR * 0.45, FLOOR + 20.4)
        p2 = (0.3, AX + 0.2, FLOOR + 21.6)
        ribbon3d(mb, MI["marble"], [p0, p1, p2], 0.4, 0.46)
    # apse cornice
    for k in range(36):
        a0 = math.pi * k / 36
        a1 = math.pi * (k + 1) / 36
        mb.add([(math.cos(a0) * (AR + 0.75), AX + math.sin(a0) * (AR + 0.75), FLOOR + 14.9),
                (math.cos(a1) * (AR + 0.75), AX + math.sin(a1) * (AR + 0.75), FLOOR + 14.9),
                (math.cos(a1) * (AR + 0.75), AX + math.sin(a1) * (AR + 0.75), FLOOR + 15.6),
                (math.cos(a0) * (AR + 0.75), AX + math.sin(a0) * (AR + 0.75), FLOOR + 15.6)],
               [(0, 1, 2, 3)], MI["granite"])
    # blind arcade running round the inside of the apse
    for k in range(7):
        a = math.radians(14 + k * 21)
        M = (Matrix.Translation((math.cos(a) * (AR - 0.05), AX + math.sin(a) * (AR - 0.05), FLOOR + 3.2))
             @ Matrix.Rotation(a - math.pi / 2, 4, "Z"))
        arch_band(mb, MI["marble"], M, 0.95, 2.6, 0.42, 0.34, 12)
        for d in (-1.0, 1.0):
            pa = a + d * 0.145
            box(mb, MI["marble"], (0.34, 0.34, 3.4),
                mat_trans((math.cos(pa) * (AR - 0.18), AX + math.sin(pa) * (AR - 0.18), FLOOR + 1.7)))
    # exterior buttress strips on the apse
    for k in range(5):
        a = math.radians(18 + k * 36)
        box(mb, MI["granite"], (1.5, 1.5, 11.0),
            mat_trans((math.cos(a) * (AR + 0.9), AX + math.sin(a) * (AR + 0.9), FLOOR + 5.5), (0, 0, a)))
        cyl(mb, MI["marble"], 0.55, 0.02, 2.6, 6,
            mat_trans((math.cos(a) * (AR + 0.9), AX + math.sin(a) * (AR + 0.9), FLOOR + 11.0)))
    # crossing piers flanking the apse mouth
    for sx in (-1, 1):
        pier(mb, sx * (PX + 0.2), AX - 0.2, FLOOR, PIER_TOP)

    # transept arms (short, ends collapsed open)
    for sx in (-1, 1):
        # side wall of the arm
        for yy in (22.4, 30.0):
            box(mb, MI["marble"], (11.9, 1.2, 12.0), mat_trans((sx * (PX + 6.0), yy, FLOOR + 6.0)))
        # broken end wall
        poly = [(0, 0), (0, 12.0), (0.4, 11.2), (1.6, 8.6), (2.4, 10.4), (3.6, 5.2), (4.6, 7.0), (4.6, 0)]
        poly_wall(mb, MI["marble"], Matrix.Translation((sx * (PX + 11.6), 22.4, FLOOR)) @ ROT90, poly, 7.6)
        # arm vault: only the ribs left
        for yy in (23.4, 26.2, 29.0):
            ribbon3d(mb, MI["marble"],
                     [(sx * (PX + 0.2), yy, 21.6), (sx * (PX + 5.8), yy, 22.9), (sx * (PX + 11.4), yy, 21.6)],
                     0.34, 0.4)
        # rose light at the end of the arm
        M = Matrix.Translation((sx * (PX + 11.55), 26.2, FLOOR + 8.0)) @ Matrix.Rotation(-sx * math.pi / 2, 4, "Z")
        mb.add([(-2.2, 0, -2.6), (2.2, 0, -2.6), (2.2, 0, 2.6), (-2.2, 0, 2.6)],
               [(0, 1, 2, 3)], MI["glass"], M, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])


# ------------------------------------------------------------------ throne hall
def build_throne(mb):
    # three-tier dais
    tiers = [(-8.6, 8.6, 30.6, 39.6, 9.10), (-7.2, 7.2, 31.4, 39.6, 9.38),
             (-5.9, 5.9, 32.2, 39.6, 9.66)]
    for (x0, x1, y0, y1, top) in tiers:
        box(mb, MI["marble"], (x1 - x0, y1 - y0, top - FLOOR + 0.3),
            mat_trans(((x0 + x1) / 2, (y0 + y1) / 2, (FLOOR + top) / 2 - 0.15)))
        # gold nosing
        box(mb, MI["gold_trim"], (x1 - x0 + 0.1, 0.22, 0.10), mat_trans((0, y0 + 0.1, top + 0.02)))
    # carpet up the dais
    for (y0, y1, top) in ((30.6, 31.4, 9.10), (31.4, 32.2, 9.38), (32.2, 39.6, 9.66)):
        mb.add([(-1.7, y0, top + 0.03), (1.7, y0, top + 0.03),
                (1.7, y1, top + 0.03), (-1.7, y1, top + 0.03)],
               [(0, 1, 2, 3)], MI["carpet"], uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])

    # ---- the throne itself
    tx, ty, tz = 0.0, 36.6, 9.66
    box(mb, MI["granite"], (3.9, 2.6, 0.55), mat_trans((tx, ty, tz + 0.27)))
    box(mb, MI["marble"], (3.2, 2.2, 0.55), mat_trans((tx, ty - 0.1, tz + 0.82)))
    # back
    box(mb, MI["marble"], (3.5, 0.55, 6.4), mat_trans((tx, ty + 0.95, tz + 4.3)))
    poly = [(-1.75, 0), (1.75, 0), (1.2, 1.3), (0.0, 2.1), (-1.2, 1.3)]
    poly_wall(mb, MI["marble"], Matrix.Translation((tx, ty + 0.70, tz + 7.5)) @ Matrix.Rotation(math.pi / 2, 4, "Z"),
              poly, 0.55)
    # armrests
    for sx in (-1, 1):
        box(mb, MI["marble"], (0.5, 2.0, 0.45), mat_trans((tx + sx * 1.55, ty - 0.2, tz + 1.15)))
        cyl(mb, MI["marble"], 0.28, 0.28, 1.5, 8, mat_trans((tx + sx * 1.55, ty - 1.0, tz + 0.55)))
    # gold rune on the back + gold edge trim
    cyl(mb, MI["gold_rune"], 0.82, 0.82, 0.10, 20,
        mat_trans((tx, ty + 0.62, tz + 4.9), (math.pi / 2, 0, 0)))
    cyl(mb, MI["gold_trim"], 1.02, 1.02, 0.06, 20,
        mat_trans((tx, ty + 0.66, tz + 4.9), (math.pi / 2, 0, 0)))
    for sx in (-1, 1):
        box(mb, MI["gold_trim"], (0.12, 0.14, 6.2), mat_trans((tx + sx * 1.72, ty + 0.66, tz + 4.3)))
    # ---- broken crown hanging above the throne
    crown_z = tz + 8.4
    seg = 24
    for i in range(seg):
        if 7 <= i <= 9:
            continue                     # a bite taken out of the ring
        a0 = math.tau * i / seg
        a1 = math.tau * (i + 1) / seg
        def P(rad, a):
            return (tx + math.cos(a) * rad, ty + math.sin(a) * rad * 0.75, crown_z + math.sin(a * 2) * 0.12)
        q = [P(1.45, a0), P(1.75, a0), P(1.75, a1), P(1.45, a1)]
        mb.add(q + [(p[0], p[1], p[2] + 0.30) for p in q],
               [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)],
               MI["gold_trim"])
    for k in range(7):
        a = math.tau * k / 7 + 0.2
        hh = 1.5 if k != 3 else 0.55
        box(mb, MI["gold_trim"], (0.30, 0.30, hh),
            mat_trans((tx + math.cos(a) * 1.6, ty + math.sin(a) * 1.2, crown_z + 0.3 + hh / 2), (0, 0, a)))
    # ---- shattered greatsword in the dais
    box(mb, MI["iron"], (0.34, 0.075, 5.4), mat_trans((1.9, 34.4, tz + 2.8), (0.10, 0.14, 0.22)))
    box(mb, MI["marble"], (0.20, 0.03, 4.4), mat_trans((1.9, 34.4, tz + 2.8), (0.10, 0.14, 0.22)))
    box(mb, MI["gold_trim"], (2.3, 0.22, 0.26), mat_trans((1.72, 34.35, tz + 5.3), (0, 0.14, 0.22)))
    box(mb, MI["timber"], (0.20, 0.20, 1.3), mat_trans((1.62, 34.33, tz + 6.0), (0, 0.14, 0.22)))
    cyl(mb, MI["gold_trim"], 0.26, 0.26, 0.28, 8, mat_trans((1.55, 34.31, tz + 6.7), (0, 0.14, 0.22)))
    # broken blade half lying on the steps
    box(mb, MI["iron"], (0.5, 0.12, 2.4), mat_trans((-3.4, 33.2, tz + 0.18), (0, 0.0, 1.25)))

    # ---- flanking king statues on plinths
    for sx, yy, hh in ((-1, 33.4, 4.4), (1, 33.4, 4.4), (-1, 39.2, 3.2), (1, 39.2, 3.2)):
        x = sx * 7.0
        box(mb, MI["granite"], (1.5, 1.5, 1.1), mat_trans((x, yy, 9.0 + 0.55)))
        box(mb, MI["marble"], (1.2, 1.2, 0.18), mat_trans((x, yy, 9.0 + 1.18)))
        statue_king(mb, x, yy, 9.0 + 1.25, hh, -sx * 0.35, 880 + int(sx * 3 + yy))


def statue_king(mb, x, y, z, h, yaw, seed):
    rr = random.Random(seed)
    M = mat_trans((x, y, z), (0, 0, yaw))
    # robe
    wedge(mb, MI["marble"], (1.05, 0.75, h * 0.55), M @ Matrix.Translation((0, 0, h * 0.275)), taper=0.68)
    # torso
    wedge(mb, MI["marble"], (0.95, 0.62, h * 0.22), M @ Matrix.Translation((0, 0, h * 0.66)), taper=0.85)
    # shoulders / cloak
    box(mb, MI["marble"], (1.35, 0.78, 0.22), M @ Matrix.Translation((0, 0, h * 0.78)))
    # head (some are broken)
    if rr.random() < 0.72:
        box(mb, MI["marble"], (0.5, 0.48, 0.52), M @ Matrix.Translation((0, 0.02, h * 0.86)))
        box(mb, MI["gold_trim"], (0.62, 0.60, 0.12), M @ Matrix.Translation((0, 0.02, h * 0.905)))
        cyl(mb, MI["gold_trim"], 0.34, 0.30, 0.10, 10, M @ Matrix.Translation((0, 0.02, h * 0.94)))
    else:
        box(mb, MI["marble"], (0.44, 0.42, 0.18), M @ Matrix.Translation((0, 0.02, h * 0.80)))
    # arms
    for sx in (-1, 1):
        box(mb, MI["marble"], (0.24, 0.26, h * 0.30), M @ Matrix.Translation((sx * 0.60, 0.02, h * 0.60)))
    # sword held point-down
    box(mb, MI["iron"], (0.10, 0.10, h * 0.5), M @ Matrix.Translation((0.52, -0.28, h * 0.26)))
    box(mb, MI["gold_trim"], (0.46, 0.14, 0.10), M @ Matrix.Translation((0.52, -0.28, h * 0.50)))
    # damage: chipped corner blocks at the base
    for k in range(3):
        a = rr.uniform(0, 6.28)
        box(mb, MI["marble"], (0.5, 0.3, 0.2),
            M @ Matrix.Translation((math.cos(a) * 0.9, math.sin(a) * 0.5, 0.06)))


# ------------------------------------------------------------------ light props
def build_grace(mb):
    """Site of Grace: golden rune brazier in the west aisle chapel"""
    x, y = -13.6, -5.0
    z = FLOOR + 0.05
    cyl(mb, MI["granite"], 1.15, 0.95, 0.42, 14, mat_trans((x, y, z)))
    cyl(mb, MI["marble"], 0.72, 0.62, 0.62, 14, mat_trans((x, y, z + 0.42)))
    cyl(mb, MI["gold_rune"], 0.80, 0.80, 0.08, 18, mat_trans((x, y, z + 1.04)))
    for k in range(5):
        a = k * math.tau / 5
        cyl(mb, MI["gold_rune"], 0.05, 0.02, 0.62, 6,
            mat_trans((x + math.cos(a) * 0.56, y + math.sin(a) * 0.56, z + 1.06)))
    cyl(mb, MI["fire"], 0.34, 0.02, 1.25, 10, mat_trans((x, y, z + 1.10), (0, 0, 0.4)))
    # small halo of gold rings on the floor
    for k in range(3):
        cyl(mb, MI["gold_rune"], 0.9 + k * 0.3, 0.9 + k * 0.3, 0.012, 24, mat_trans((x, y, z + 0.02)))
    return (x, y, z + 1.9)


def build_braziers(mb):
    pts = [(-6.8, -11.6), (6.8, -11.6), (-6.4, 20.6), (6.4, 20.6),
           (-8.4, -30.0), (8.4, -30.0), (-8.4, -20.0), (8.4, -20.0)]
    lights = []
    for (x, y) in pts:
        z = final_h(x, y) + 0.02
        cyl(mb, MI["iron"], 0.40, 0.20, 0.30, 10, mat_trans((x, y, z)))
        cyl(mb, MI["iron"], 0.13, 0.13, 1.15, 8, mat_trans((x, y, z + 0.24)))
        cyl(mb, MI["iron"], 0.72, 0.84, 0.46, 16, mat_trans((x, y, z + 1.34)))
        cyl(mb, MI["iron"], 0.84, 0.90, 0.10, 16, mat_trans((x, y, z + 1.78)))
        for k in range(3):
            a = k * math.tau / 3
            box(mb, MI["iron"], (0.09, 0.09, 0.62),
                mat_trans((x + math.cos(a) * 0.48, y + math.sin(a) * 0.48, z + 0.34),
                          (0, 0.28 * math.cos(a), a)))
        for k in range(3):
            r = 0.48 - k * 0.11
            cyl(mb, MI["fire"], r, r * 0.2, 0.62 + 0.24 * k, 8,
                mat_trans((x, y, z + 1.78 + k * 0.30), (0, 0, k * 0.7)))
        lights.append((x, y, z + 2.3))
    return lights


def build_candelabra(mb):
    pts = [(-4.6, -8.0), (4.6, -8.0), (-4.6, 2.0), (4.6, 2.0), (-4.6, 12.0), (4.6, 12.0),
           (-12.6, 6.0), (12.6, 6.0)]
    lights = []
    for i, (x, y) in enumerate(pts):
        z = FLOOR + 0.05
        cyl(mb, MI["iron"], 0.42, 0.30, 0.14, 10, mat_trans((x, y, z)))
        cyl(mb, MI["iron"], 0.075, 0.075, 2.5, 8, mat_trans((x, y, z + 0.14)))
        box(mb, MI["iron"], (1.35, 0.10, 0.10), mat_trans((x, y, z + 2.45)))
        for d in (-0.62, -0.30, 0.0, 0.30, 0.62):
            hh = 0.34 if abs(d) < 0.4 else 0.24
            cyl(mb, MI["iron"], 0.09, 0.11, 0.10, 8, mat_trans((x + d, y, z + 2.52)))
            cyl(mb, MI["gold_trim"], 0.045, 0.045, hh, 6, mat_trans((x + d, y, z + 2.60)))
            cyl(mb, MI["fire"], 0.035, 0.008, 0.16, 6, mat_trans((x + d, y, z + 2.60 + hh)))
        if i % 2 == 0:
            lights.append((x, y, z + 3.0))
    return lights


def build_banners(mb):
    def banner(x, y, z, w, h, rot=0.0, seed=0, torn=0.3):
        rr = random.Random(seed)
        nx, ny = 5, 5
        for i in range(nx):
            for j in range(ny):
                u0, u1 = i / nx, (i + 1) / nx
                v0, v1 = j / ny, (j + 1) / ny
                if v1 > 0.62 and rr.random() < torn:
                    continue
                def P(u, v):
                    px = x + (u - 0.5) * w * math.cos(rot)
                    py = y + (u - 0.5) * w * math.sin(rot) + 0.06 * math.sin(v * 5.0)
                    return (px, py, z - v * h)
                mb.add([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], [(0, 1, 2, 3)], MI["banner"],
                       uvs=[(u0, 1 - v0), (u1, 1 - v0), (u1, 1 - v1), (u0, 1 - v1)])

    for sx in (-1, 1):
        for yy in (-6.0, 4.0, 14.0):
            banner(sx * 9.25, yy, FLOOR + 11.2, 1.7, 3.6, math.pi / 2, 500 + int(yy))
    banner(0.0, 41.0, FLOOR + 13.0, 2.6, 6.0, 0.0, 600, 0.5)


def build_pews(mb):
    """wrecked choir stalls / benches in the aisles"""
    rr = random.Random(9200)
    for (x0, y0) in ((-15.2, -8.0), (-15.2, -4.0), (15.2, 2.0), (15.2, 6.0)):
        for k in range(4):
            x = x0 + (0.02 if x0 > 0 else -0.02)
            y = y0 + k * 1.5
            ang = rr.uniform(-0.06, 0.06)
            box(mb, MI["timber"], (0.65, 2.0, 0.14), mat_trans((x, y, FLOOR + 0.55), (0, ang, 0)))
            box(mb, MI["timber"], (0.16, 2.0, 0.55), mat_trans((x - 0.3, y, FLOOR + 0.28)))
            if rr.random() < 0.45:
                box(mb, MI["timber"], (0.6, 0.16, 0.9), mat_trans((x, y + 0.9, FLOOR + 0.45), (0.7, 0, 0.4)))


def build_debris(mb):
    """fallen masonry, broken shafts and rubble along the nave and forecourt"""
    rr = random.Random(9300)
    spots = []
    for _ in range(46):
        x = rr.uniform(-16.0, 16.0)
        y = rr.uniform(-12.0, 40.0)
        spots.append((x, y))
    for _ in range(26):
        x = rr.uniform(-14.0, 14.0)
        y = rr.uniform(-38.0, -14.0)
        spots.append((x, y))
    for k, (x, y) in enumerate(spots):
        on_dais = (y > 30.4 and abs(x) < 9.0)
        z = FLOOR + (0.6 if on_dais else 0.05)
        if road_dist(x, y) < 2.0 and y < -14:
            continue
        boulder(mb, MI["marble"], (x, y, z + 0.12), rr.uniform(0.22, 0.62), 9400 + k, 0.55)
        if k % 5 == 0:
            box(mb, MI["marble"], (0.9, 0.5, 0.35), mat_trans((x, y, z + 0.2), (0, 0, rr.uniform(0, 3))))
    # fallen column drums
    for (x, y, a) in ((-7.0, 16.0, 1.2), (6.5, -6.0, 0.3), (13.0, 24.0, 2.2), (-3.0, -24.0, 0.9)):
        z = FLOOR + 0.4 if y > -14 else final_h(x, y) + 0.4
        cyl(mb, MI["marble"], 0.55, 0.55, 1.3, 12, mat_trans((x, y, z), (math.pi / 2, 0, a)))


# ------------------------------------------------------------------ garden props
def statue_lion(mb, x, y, z, s=1.0, yaw=0.0, seed=0):
    M = mat_trans((x, y, z), (0, 0, yaw), (s, s, s))
    box(mb, MI["marble"], (2.5, 1.05, 0.45), M @ Matrix.Translation((0, 0, 0.55)))
    wedge(mb, MI["marble"], (1.9, 1.0, 0.72), M @ Matrix.Translation((-0.15, 0, 1.10)), taper=0.85)
    box(mb, MI["marble"], (0.85, 0.82, 0.78), M @ Matrix.Translation((0.92, 0, 1.42)))
    box(mb, MI["marble"], (0.62, 0.55, 0.42), M @ Matrix.Translation((1.30, 0, 1.30)))
    for sy in (-1, 1):
        box(mb, MI["marble"], (0.95, 0.26, 0.5), M @ Matrix.Translation((0.95, sy * 0.28, 0.30)))
        box(mb, MI["marble"], (0.16, 0.10, 0.16), M @ Matrix.Translation((1.12, sy * 0.42, 1.65)))
    box(mb, MI["marble"], (0.22, 0.18, 1.1), M @ mat_trans((-1.22, 0.1, 0.95), (0.5, 0, 0)))


def statue_knight(mb, x, y, z, s=1.0, yaw=0.0, seed=0, shield=True):
    M = mat_trans((x, y, z), (0, 0, yaw), (s, s, s))
    for sx in (-1, 1):
        box(mb, MI["marble"], (0.30, 0.32, 1.5), M @ Matrix.Translation((sx * 0.22, 0, 0.75)))
        box(mb, MI["marble"], (0.36, 0.52, 0.18), M @ Matrix.Translation((sx * 0.22, 0.08, 0.09)))
    box(mb, MI["marble"], (1.15, 0.72, 0.25), M @ Matrix.Translation((0, 0, 1.55)))
    wedge(mb, MI["marble"], (0.95, 0.62, 1.05), M @ Matrix.Translation((0, 0, 2.05)), taper=0.9)
    box(mb, MI["marble"], (1.30, 0.80, 0.22), M @ Matrix.Translation((0, 0, 2.62)))
    box(mb, MI["marble"], (0.52, 0.50, 0.60), M @ Matrix.Translation((0, 0, 2.90)))
    box(mb, MI["marble"], (0.16, 0.72, 0.12), M @ Matrix.Translation((0, 0, 3.02)))
    # sword, point down, hands on the pommel
    box(mb, MI["iron"], (0.12, 0.12, 2.2), M @ Matrix.Translation((0, -0.42, 1.05)))
    box(mb, MI["gold_trim"], (0.75, 0.16, 0.12), M @ Matrix.Translation((0, -0.42, 2.15)))
    cyl(mb, MI["gold_trim"], 0.13, 0.13, 0.26, 8, M @ Matrix.Translation((0, -0.42, 2.28)))
    if shield:
        prism(mb, MI["marble"], [(-0.52, 0), (0.52, 0), (0.52, 0.9), (0, 1.25), (-0.52, 0.9)],
              0.0, 0.14, M @ Matrix.Translation((-0.62, 0.30, 1.5)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        cyl(mb, MI["gold_trim"], 0.20, 0.20, 0.16, 10,
            M @ Matrix.Translation((-0.62, 0.30, 2.15)) @ Matrix.Rotation(math.pi / 2, 4, "Z"))


def tree(mb, base, height, rad, depth, seed, lean=(0, 0), mat=None):
    mat = MI["bark"] if mat is None else mat
    rr = random.Random(seed)

    def branch(p, h, r, d, ang_z, tilt):
        if d < 0 or h < 0.3:
            return
        M2 = mat_trans(p, (tilt, 0, ang_z))
        cyl(mb, mat, r, r * 0.66, h, 7, M2, cap_b=False)
        tip = M2 @ Vector((0, 0, h))
        nb = rr.randint(1, 3) if d > 1 else rr.randint(0, 2)
        for i in range(nb):
            a = ang_z + rr.uniform(-1.5, 1.5)
            tl = tilt + rr.uniform(-0.55, 0.6)
            branch(tuple(tip), h * rr.uniform(0.6, 0.82), r * 0.66, d - 1, a,
                   max(-0.95, min(0.95, tl)))

    branch(base, height, rad, depth, rr.uniform(0, 6.28), lean[1])


def build_gardens(mb, materials):
    objs = []
    # ---- cloister: two standing arcades around a dead courtyard (west of the nave)
    cx, cy = -30.0, 2.0
    W, D = 17.0, 13.0
    for (x0, x1, y0, y1, side) in ((cx - W / 2, cx + W / 2, cy + D / 2, cy + D / 2, "N"),
                                   (cx - W / 2, cx - W / 2, cy - D / 2, cy + D / 2, "W")):
        pass
    # north walk: arcade of 5 arches
    zc = 6.55
    for k in range(6):
        x = cx - W / 2 + k * W / 5
        box(mb, MI["moss"], (0.75, 0.9, 3.4), mat_trans((x, cy + D / 2, zc + 1.7)))
        box(mb, MI["marble"], (0.95, 1.1, 0.25), mat_trans((x, cy + D / 2, zc + 3.5)))
    for k in range(5):
        x = cx - W / 2 + (k + 0.5) * W / 5
        M = Matrix.Translation((x, cy + D / 2, zc + 3.55)) @ ROT90
        arch_band(mb, MI["moss"], M @ Matrix.Translation((0, -0.45, 0)), W / 10 - 0.4, 1.5, 0.9, 0.34, 10)
        if k in (1, 3):
            mb.add([(x - 1.3, cy + D / 2, zc + 1.1), (x + 1.3, cy + D / 2, zc + 1.1),
                    (x + 1.3, cy + D / 2, zc + 3.4), (x - 1.3, cy + D / 2, zc + 3.4)],
                   [(0, 1, 2, 3)], MI["dark"])
    box(mb, MI["moss"], (W + 1.0, 0.9, 0.6), mat_trans((cx, cy + D / 2, zc + 3.9)))
    # west walk, one storey, partly collapsed
    for k in range(4):
        y = cy - D / 2 + k * D / 3.6
        if k == 2:
            continue
        box(mb, MI["moss"], (0.8, 0.9, 3.2), mat_trans((cx - W / 2, y, zc + 1.6)))
    # courtyard: dry well, broken benches, dead tree
    cyl(mb, MI["moss"], 1.5, 1.35, 0.85, 16, mat_trans((cx, cy, final_h(cx, cy) - 0.1)))
    cyl(mb, MI["dark"], 1.15, 1.15, 0.2, 16, mat_trans((cx, cy, final_h(cx, cy) + 0.5)))
    for k in range(3):
        a = k * 2.1
        box(mb, MI["moss"], (2.2, 0.45, 0.42),
            mat_trans((cx + math.cos(a) * 4.0, cy + math.sin(a) * 4.0, final_h(cx, cy) + 0.22), (0, 0, a)))
    # ---- terrace parapet with a gap for the side stairs
    for (y0, y1) in ((-14.0, -2.2), (2.2, 24.0)):
        for sx in (-1, 1):
            n = int((y1 - y0) / 1.6)
            for k in range(n):
                yy = y0 + (k + 0.5) * (y1 - y0) / n
                box(mb, MI["moss"], (0.75, 1.55, 0.95), mat_trans((sx * 21.2, yy, FLOOR + 0.5)))
                if k % 3 == 0:
                    box(mb, MI["moss"], (0.95, 0.95, 1.35), mat_trans((sx * 21.2, yy, FLOOR + 0.7)))
    # ---- ruined approach walls flanking the road
    rr = random.Random(9500)
    for sx in (-1, 1):
        for k in range(6):
            y = -53.4 + k * 2.1
            hh = rr.uniform(0.6, 2.1)
            if abs(y + 52.0) < 1.6:
                continue
            box(mb, MI["moss"], (0.85, 2.2, hh), mat_trans((sx * 7.6, y, final_h(sx * 7.6, y) + hh / 2 - 0.1),
                                                           (0, 0, rr.uniform(-0.04, 0.04))))
    # gateposts framing the first view of the cathedral
    for sx in (-1, 1):
        x = sx * 7.0
        y = -52.0
        z = final_h(x, y)
        box(mb, MI["granite"], (2.0, 2.0, 0.5), mat_trans((x, y, z + 0.2)))
        box(mb, MI["marble"], (1.5, 1.5, 4.2), mat_trans((x, y, z + 2.3)))
        box(mb, MI["gold_trim"], (1.7, 1.7, 0.12), mat_trans((x, y, z + 3.2)))
        cyl(mb, MI["marble"], 0.98, 0.10, 1.9, 7, mat_trans((x, y, z + 4.35), (0, 0.05 * sx, 0)))
    # fallen lintel between them
    box(mb, MI["marble"], (9.0, 1.3, 0.8), mat_trans((0.4, -51.0, final_h(0, -51) + 0.4), (0, 0, 0.06)))

    # ---- statues along the great stair
    for sx in (-1, 1):
        statue_lion(mb, sx * 11.6, -41.6, final_h(sx * 11.6, -41.6), 1.5, -sx * math.pi / 2, 9700 + sx)
        statue_lion(mb, sx * 11.4, -16.6, FLOOR, 1.5, -sx * math.pi / 2, 9710 + sx)
        statue_knight(mb, sx * 8.2, -15.4, FLOOR, 1.25, math.pi, 9720 + sx)
        # pedestals
        box(mb, MI["granite"], (3.4, 3.4, 0.9), mat_trans((sx * 11.6, -41.6, final_h(sx * 11.6, -41.6) + 0.3)))
        box(mb, MI["granite"], (3.2, 3.2, 0.8), mat_trans((sx * 11.4, -16.6, FLOOR + 0.3)))
        box(mb, MI["granite"], (2.6, 2.2, 0.7), mat_trans((sx * 8.2, -15.4, FLOOR + 0.35)))
    # ---- churchyard (east)
    for k in range(26):
        x = rr.uniform(25.0, 42.0)
        y = rr.uniform(-12.0, 14.0)
        if abs(x - 40.0) < 2.5 and abs(y) < 3.0:
            continue
        z = final_h(x, y)
        tilt = rr.uniform(-0.22, 0.22)
        hh = rr.uniform(0.7, 1.5)
        if k % 6 == 0:
            box(mb, MI["moss"], (0.5, 0.34, hh), mat_trans((x, y, z + hh / 2), (0, 0, tilt)))
            box(mb, MI["moss"], (1.1, 0.32, 0.30), mat_trans((x, y, z + hh * 0.78), (0, 0, tilt)))
        else:
            box(mb, MI["moss"], (0.72, 0.28, hh), mat_trans((x, y, z + hh / 2), (tilt * 0.4, tilt, 0)))
        if k % 7 == 3:
            box(mb, MI["granite"], (2.1, 1.0, 0.75), mat_trans((x + 1.6, y, z + 0.35), (0, 0.05, 0.1)))
    # ---- rock outcrops on the terrace edge to hide the heightfield slope
    for k in range(34):
        sx = -1 if k % 2 else 1
        y = rr.uniform(-40.0, 44.0)
        x = sx * (platform_w(y) + rr.uniform(0.4, 4.5))
        if abs(y) < 3.0:
            continue
        z = final_h(x, y)
        boulder(mb, MI["cliff"], (x, y, z + 0.1), rr.uniform(0.6, 1.6), 9800 + k, 0.7)
    # ---- dead trees in the grounds
    spots = [(-24.0, -30.0), (-38.0, 22.0), (-46.0, -12.0), (30.0, 30.0), (44.0, -30.0),
             (12.0, 40.0), (-12.0, 46.0), (36.0, -6.0), (-52.0, 40.0), (52.0, 12.0)]
    for i, (x, y) in enumerate(spots):
        z = final_h(x, y)
        h = rr.uniform(6.0, 9.5)
        tree(mb, (x, y, z - 0.2), h, 0.48 + rr.random() * 0.18, 3, 9900 + i,
             lean=(0, rr.uniform(-0.18, 0.18)))
        boulder(mb, MI["cliff"], (x, y, z + 0.1), 0.9, 9950 + i, 0.35)
    ob = mb.build(materials)
    return ob


def build_grass(materials):
    mb = MB("Ground_Growth")
    g = MI["grass"]

    def tuft(x, y, z, h, wd, rot):
        for k in range(2):
            a = rot + k * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            v = [(-wd / 2 * ca, -wd / 2 * sa, 0), (wd / 2 * ca, wd / 2 * sa, 0),
                 (wd / 2 * ca, wd / 2 * sa, h), (-wd / 2 * ca, -wd / 2 * sa, h)]
            mb.add(v, [(0, 1, 2, 3)], g, mat_trans((x, y, z - 0.04)),
                   uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])

    n = 0
    tries = 0
    while n < 320 and tries < 6000:
        tries += 1
        x = rng.uniform(-57, 57)
        y = rng.uniform(-57, 57)
        if abs(x) < platform_w(y) and -16.5 < y < 42.0:
            continue
        if road_dist(x, y) < 0.9:
            continue
        z = final_h(x, y)
        tuft(x, y, z, rng.uniform(0.22, 0.5), rng.uniform(0.5, 0.9), rng.uniform(0, 6.28))
        n += 1
    # weeds pushing up through the cathedral paving
    for k in range(70):
        x = rng.uniform(-17.5, 17.5)
        y = rng.uniform(-12.5, 40.0)
        if abs(x) < 2.2:
            continue
        tuft(x, y, FLOOR + 0.06, rng.uniform(0.12, 0.3), rng.uniform(0.3, 0.55), rng.uniform(0, 6.28))
    ob = mb.build(materials)
    return ob


def build_rocks(materials):
    mb = MB("Rocks")
    rr = random.Random(9600)
    for k in range(60):
        x = rng.uniform(-56, 56)
        y = rng.uniform(-56, 56)
        if abs(x) < platform_w(y) + 1.0 and -18.0 < y < 43.0:
            continue
        if road_dist(x, y) < 2.0:
            continue
        rock_cluster(mb, MI["cliff"], x, y, final_h(x, y), rr.uniform(0.7, 1.9), 9650 + k,
                     n=rr.randint(3, 6))
    ob = mb.build(materials)
    triplanar(ob, 4.0)
    return ob


# ------------------------------------------------------------------ lights & empties
def build_lights(brazier_pts, candle_pts, grace_pt):
    for i, (x, y, z) in enumerate(brazier_pts):
        ld = bpy.data.lights.new("BrazierLight_%02d" % i, "POINT")
        ld.energy = 120
        ld.color = (1.0, 0.52, 0.20)
        ld.shadow_soft_size = 0.40
        ob = bpy.data.objects.new("BrazierLight_%02d" % i, ld)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)
    for i, (x, y, z) in enumerate(candle_pts):
        ld = bpy.data.lights.new("CandleLight_%02d" % i, "POINT")
        ld.energy = 70
        ld.color = (1.0, 0.66, 0.32)
        ld.shadow_soft_size = 0.22
        ob = bpy.data.objects.new("CandleLight_%02d" % i, ld)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)
    gd = bpy.data.lights.new("GraceLight", "POINT")
    gd.energy = 220
    gd.color = (1.0, 0.78, 0.40)
    gd.shadow_soft_size = 0.55
    go = bpy.data.objects.new("GraceLight", gd)
    go.location = grace_pt
    bpy.context.scene.collection.objects.link(go)
    # throne / apse rune glow
    td = bpy.data.lights.new("ThroneLight", "POINT")
    td.energy = 110
    td.color = (1.0, 0.72, 0.34)
    td.shadow_soft_size = 0.6
    to = bpy.data.objects.new("ThroneLight", td)
    to.location = (0.0, 32.2, FLOOR + 6.2)
    bpy.context.scene.collection.objects.link(to)
    # interior fill from the clerestory lights
    for i, (x, y, z) in enumerate(((-6.0, 2.0, 21.0), (6.0, 2.0, 21.0), (0.0, -8.0, 18.0),
                                   (-6.0, 16.0, 21.0), (6.0, 16.0, 21.0))):
        ld = bpy.data.lights.new("VaultLight_%02d" % i, "POINT")
        ld.energy = 170
        ld.color = (0.62, 0.72, 1.0)
        ld.shadow_soft_size = 1.6
        ob = bpy.data.objects.new("VaultLight_%02d" % i, ld)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)

    sd = bpy.data.lights.new("Sun", "SUN")
    sd.energy = 5.2
    sd.color = (1.0, 0.88, 0.74)
    sd.angle = math.radians(2.5)
    so = bpy.data.objects.new("Sun", sd)
    so.rotation_euler = (math.radians(54), 0, math.radians(58))
    bpy.context.scene.collection.objects.link(so)

    w = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.070, 0.078, 0.095, 1)
    cr.elements[1].position = 0.52
    cr.elements[1].color = (0.66, 0.62, 0.54, 1)
    e = cr.elements.new(0.30)
    e.color = (0.26, 0.26, 0.27, 1)
    e2 = cr.elements.new(0.62)
    e2.color = (0.46, 0.44, 0.42, 1)
    e3 = cr.elements.new(1.0)
    e3.color = (0.20, 0.24, 0.32, 1)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.4
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["Factor"].default_value = 0.32
    nt.links.new(ramp.outputs["Color"], mix.inputs[6])
    nt.links.new(noise.outputs["Fac"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_empties():
    defs = [
        ("SOCKET_NORTH", (0, HALF, BORDER_Y), 0.0),
        ("SOCKET_SOUTH", (0, -HALF, BORDER_Y), 0.0),
        ("SOCKET_EAST", (HALF, 0, BORDER_Y), 90.0),
        ("SOCKET_WEST", (-HALF, 0, BORDER_Y), 90.0),
        ("SPAWN_Player", (0.0, -50.0, ROAD_Y + 0.12), 0.0),
        ("SPAWN_Boss", (0.0, 35.6, FLOOR + 0.75), 180.0),
        ("SITE_OF_GRACE", (-13.6, -5.0, FLOOR + 1.9), 0.0),
        ("ARENA_CENTER", (0.0, 16.0, FLOOR + 0.05), 0.0),
        ("THRONE", (0.0, 36.6, FLOOR + 0.70), 180.0),
        ("GREAT_STAIR", (0.0, -28.0, ROAD_Y + 2.0), 0.0),
        ("ROSE_WINDOW", (0.0, FAC_Y, FLOOR + 25.8), 0.0),
        ("CLOISTER", (-30.0, 2.0, 6.6), 0.0),
        ("CHURCHYARD", (32.0, 2.0, 5.4), 0.0),
    ]
    for name, loc, rz in defs:
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "ARROWS"
        e.empty_display_size = 1.8
        e.location = loc
        e.rotation_euler = (0, 0, math.radians(rz))
        bpy.context.scene.collection.objects.link(e)


# ------------------------------------------------------------------ main
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials, mdict = build_materials()
    add_roads()

    terrain = build_terrain(materials)
    paving = build_paving(materials)
    roads = build_roads(materials)

    mb_cath = MB("Cathedral_Stone")
    objs = []
    build_stair(mb_cath, objs)
    build_side_stairs(mb_cath)
    build_nave(mb_cath, objs, materials)
    build_facade(mb_cath, objs, materials)
    build_towers(mb_cath, objs, materials)
    build_buttresses(mb_cath)
    build_apse(mb_cath, objs, materials)
    build_throne(mb_cath)
    build_pews(mb_cath)
    build_debris(mb_cath)

    mb_light = MB("LightProps")
    grace_pt = build_grace(mb_light)
    brazier_pts = build_braziers(mb_light)
    candle_pts = build_candelabra(mb_light)
    lightprops = mb_light.build(materials)

    mb_banner = MB("Banners")
    build_banners(mb_banner)
    banners = mb_banner.build(materials)

    mb_garden = MB("Grounds")
    gardens = build_gardens(mb_garden, materials)
    grass = build_grass(materials)
    rocks = build_rocks(materials)

    cathedral = mb_cath.build(materials)

    def join(o_list, name):
        o_list = [o for o in o_list if o and o.name in bpy.data.objects]
        if not o_list:
            return None
        bpy.ops.object.select_all(action="DESELECT")
        for o in o_list:
            o.select_set(True)
        bpy.context.view_layer.objects.active = o_list[0]
        if len(o_list) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = name
        ob.data.name = name + "_mesh"
        return ob

    shell = join(objs, "Cathedral_Shell")

    for ob in (terrain, paving, cathedral, shell, lightprops, banners, gardens, grass, rocks, *roads):
        if ob is None:
            continue
        if not ob.data.uv_layers:
            triplanar(ob, 4.6 if ob.name in ("Cathedral_Shell", "Cathedral_Stone") else 3.0)

    add_empties()
    build_lights(brazier_pts, candle_pts, grace_pt)

    tri_total = 0
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH":
            ob.data.calc_loop_triangles()
            tri_total += len(ob.data.loop_triangles)
            print("  %-26s %7d tris" % (ob.name, len(ob.data.loop_triangles)))
    print("TOTAL_TRIS", tri_total)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("saved", BLEND_OUT)

    bpy.ops.object.select_all(action="DESELECT")
    glb = os.path.join(OUT_DIR, "region03_grand_cathedral.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb,
        export_format="GLB",
        use_selection=False,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=True,
        export_cameras=False,
        export_extras=True,
        export_optimize_animation_size=False,
    )
    print("exported", glb, os.path.getsize(glb))


if __name__ == "__main__":
    main()
