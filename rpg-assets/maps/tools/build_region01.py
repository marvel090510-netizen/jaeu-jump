"""
region01_ruined_citadel  —  Elden-Ring-flavoured medieval dark-fantasy region tile.
120 x 120 m, Blender Z-up built, exported glTF Y-up.

World axes while building (Blender):  +X = east, +Y = north, +Z = up.
glTF export maps  (x, y, z)_blender -> (x, z, -y)_gltf, so
  glTF +X = east, glTF +Z = south, glTF +Y = up.
"""
import bpy, bmesh, math, json, os, random
from mathutils import Vector, Matrix, Euler

ROOT = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(ROOT, "textures")
OUT_DIR = "/workspace/downloads/maps"
os.makedirs(OUT_DIR, exist_ok=True)
BLEND_OUT = os.path.join(ROOT, "region01.blend")

rng = random.Random(7717)

# ------------------------------------------------------------------ constants
TILE = 120.0
HALF = 60.0
MESA_TOP = 7.2
MESA_C = (0.0, 10.0)
MESA_H = (40.0, 34.0)      # half extents  -> y in [-24, 44]
SCARP = 12.0
MOAT_FLOOR_DROP = 1.55
BRIDGE_Z = 7.2
BRIDGE_Y0, BRIDGE_Y1 = -42.0, -22.0
STAIR_Y0, STAIR_Y1 = -54.0, -42.0

WALL_X = 33.0
WALL_Y0, WALL_Y1 = -20.0, 38.0
WALL_H = 8.6
WALL_T = 2.2
CORNER_R = 7.0
WALL_BASE = 6.9


def ss01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------ terrain field
def plain_h(y):
    return 2.0 + 3.0 * ss01((y + 60.0) / 120.0)


def mesa_sd(x, y):
    """signed distance (m, negative inside) to the citadel mesa footprint"""
    hx, hy = MESA_H
    r = 12.0
    qx = abs(x - MESA_C[0]) - (hx - r)
    qy = abs(y - MESA_C[1]) - (hy - r)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return outside + inside - r


def undulation(x, y):
    return (0.32 * math.sin(x * 0.083 + 1.3) * math.cos(y * 0.061)
            + 0.20 * math.sin(x * 0.19 + 0.4) * math.sin(y * 0.17 + 2.1)
            + 0.10 * math.sin(x * 0.41) * math.cos(y * 0.37))


def moat_mask(x, y, sd):
    ring = ss01((sd - 1.2) / 2.0) * ss01((11.0 - sd) / 2.5)
    fade = ss01((14.0 - y) / 12.0)          # no moat north of the gate
    return ring * fade


def terrain_h(x, y):
    base = plain_h(y) + undulation(x, y) * (0.6 if abs(x) > 46 or y < -46 else 1.0)
    sd = mesa_sd(x, y)
    m = 1.0 - ss01(sd / SCARP)
    h = base + (MESA_TOP - base) * m
    # rocky texture on the scarp, flat-ish top
    if m > 0.02:
        h += (0.0 if m > 0.9 else 0.35 * math.sin(x * 0.31) * math.cos(y * 0.27)) * m
    # dry moat ring
    mm = moat_mask(x, y, sd)
    if mm > 0.001:
        h = lerp(h, plain_h(y) - MOAT_FLOOR_DROP, mm)
    # flatten courtyard interior slightly under the paving
    return h


ROADS = [
    # (points [(x,y,z_road)], half width, override_half)
    dict(name="south", pts=[(0.0, -60.0, 2.02), (0.0, -56.0, 2.0), (0.0, -54.0, 2.02)],
         w=3.0, last=True),
    dict(name="north", pts=[(0.0, 38.0, 7.2), (0.0, 44.0, 6.55), (0.0, 50.0, 5.55), (0.0, 56.0, 5.05), (0.0, 60.0, 5.0)],
         w=3.0, last=False),
    dict(name="east", pts=[(33.0, 6.0, 7.2), (38.0, 5.2, 6.4), (44.0, 4.0, 5.3), (52.0, 2.0, 4.2), (58.0, 0.7, 3.6), (60.0, 0.0, 3.5)],
         w=3.0, last=False),
    dict(name="west", pts=[(-33.0, 6.0, 7.2), (-38.0, 5.2, 6.4), (-44.0, 4.0, 5.3), (-52.0, 2.0, 4.2), (-58.0, 0.7, 3.6), (-60.0, 0.0, 3.5)],
         w=3.0, last=False),
]


def _dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    cx, cy = ax + dx * t, ay + dy * t
    return math.hypot(px - cx, py - cy), t


def road_override(x, y):
    """returns (weight, height) of the nearest road corridor"""
    best = (0.0, 0.0)
    for r in ROADS:
        pts = r["pts"]
        for i in range(len(pts) - 1):
            ax, ay, az = pts[i]
            bx, by, bz = pts[i + 1]
            d, t = _dist_seg(x, y, ax, ay, bx, by)
            if d < 7.5:
                w = 1.0 - ss01((d - 3.2) / 4.3)
                if w > best[0]:
                    best = (w, lerp(az, bz, t))
    return best


def final_h(x, y):
    h = terrain_h(x, y)
    w, rh = road_override(x, y)
    if w > 0.001:
        h = lerp(h, rh - 0.06, w)
    # seam apron: last 6 m to every border must equal the shared border profile
    d_edge = min(HALF - abs(x), HALF - abs(y))
    if d_edge < 6.0:
        w2 = ss01(1.0 - d_edge / 6.0)
        w2 = w2 * w2 * (3 - 2 * w2)
        h = lerp(h, plain_h(y), w2)
    return h


# ------------------------------------------------------------------ mesh builder
class MB:
    def __init__(self, name):
        self.name = name
        self.v = []
        self.f = []
        self.m = []

    def add(self, verts, faces, mat, M=None):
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

    def build(self, materials):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        me.validate()
        for mat in materials:
            me.materials.append(mat)
        for i, poly in enumerate(me.polygons):
            poly.material_index = self.m[i]
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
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
        n = 1.0 + 0.28 * (rr.random() - 0.5) + 0.12 * math.sin(v.x * 4.1 + v.y * 3.3 + v.z * 2.7)
        out.append((v.x * radius * n, v.y * radius * n, v.z * radius * n * squash))
    M = mat_trans(center, (rr.random() * 0.3, rr.random() * 0.3, rr.random() * 6.28))
    if M_extra is not None:
        M = M_extra @ M
    mb.add(out, faces, mat, M)


def rock_face_outcrop(mb, mat, x, y, z, r, seed, n=5):
    """cluster of boulders that sells a cliff rim"""
    rr = random.Random(seed)
    for i in range(n):
        ang = rr.random() * math.tau
        rad = rr.random() * r
        boulder(mb, mat, (x + math.cos(ang) * rad, y + math.sin(ang) * rad,
                          z + rr.random() * r * 0.5 - r * 0.25),
                r * (0.32 + 0.4 * rr.random()), seed + i * 17, 0.8)


# ------------------------------------------------------------------ arch wall
def arch_top(x, arch):
    cx, aw, spring, apex_extra = arch
    half = aw / 2.0
    if abs(x - cx) >= half:
        return None
    R = aw * 1.16
    delta = R - half
    if x < cx:
        c = cx + delta
    else:
        c = cx - delta
    d = abs(x - c)
    if d > R:
        return spring
    return spring + math.sqrt(max(0.0, R * R - d * d)) - (R - half) * 0.0


def arch_panel(name, w, h, arches, thick, mat_idx, materials, seg_per_m=4.0):
    """Wall panel in local XZ (y=0), with pointed-arch openings. Solidified."""
    N = max(8, int(w * seg_per_m))
    xs = [-w / 2 + w * i / N for i in range(N + 1)]
    bottoms = []
    for x in xs:
        b = 0.0
        for a in arches:
            t = arch_top(x, a)
            if t is not None:
                b = max(b, t)
        bottoms.append(b)
    mb = MB(name)
    for i in range(N):
        b0, b1 = bottoms[i], bottoms[i + 1]
        if b0 >= h - 0.02 and b1 >= h - 0.02:
            continue
        mb.add([(xs[i], 0, b0), (xs[i + 1], 0, b1), (xs[i + 1], 0, h), (xs[i], 0, h)],
               [(0, 1, 2, 3)], mat_idx)
    ob = mb.build(materials)
    sol = ob.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = thick
    sol.offset = 0.0
    sol.use_even_offset = True
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=sol.name)
    return ob


def arch_ring(mb, mat, arch, depth, thick, M, seg=16):
    """voussoir band around a pointed arch: thickness along Y, depth along the arch normal."""
    cx, aw, spring, _ = arch
    half = aw / 2.0
    xs = [cx - half + aw * i / seg for i in range(seg + 1)]
    for i in range(seg):
        x0, x1 = xs[i], xs[i + 1]
        z0 = arch_top(x0, arch)
        z1 = arch_top(x1, arch)
        if z0 is None or z1 is None:
            continue
        n0 = Vector((x1 - x0, 0, z1 - z0))
        if n0.length < 1e-6:
            continue
        n0.normalize()
        nx, nz = -n0.z, n0.x
        if nz < 0:
            nx, nz = -nx, -nz
        yo, yi = thick / 2, -thick / 2
        v = [(x0, yi, z0), (x1, yi, z1),
             (x1 + nx * depth, yi, z1 + nz * depth), (x0 + nx * depth, yi, z0 + nz * depth),
             (x0, yo, z0), (x1, yo, z1),
             (x1 + nx * depth, yo, z1 + nz * depth), (x0 + nx * depth, yo, z0 + nz * depth)]
        f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        mb.add(v, f, mat, M)


# ------------------------------------------------------------------ scene set-up
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, tex, rough_tex=None, normal_tex=None, emit_tex=None,
                  metallic=0.0, emit_strength=0.0, uv_scale=1.0, tint=(1, 1, 1, 1)):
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
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if emit_tex:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img(os.path.join(TEX_DIR, emit_tex))
        nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
        nt.links.new(n.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def make_grass_material():
    mat = bpy.data.materials.new("R01_GrassTuft")
    mat.use_nodes = True
    mat.blend_method = "CLIP"
    mat.alpha_threshold = 0.45
    mat.use_backface_culling = False
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    n = nt.nodes.new("ShaderNodeTexImage")
    im = bpy.data.images.load(os.path.join(TEX_DIR, "grass_tuft.png"))
    im.pack()
    n.image = im
    n.interpolation = "Smart"
    nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
    nt.links.new(n.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(n.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.92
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


MAT_ORDER = ["stone_wall", "stone_dark", "cobble", "cliff_rock", "ground",
             "iron", "bark", "arena_mosaic", "gold_rune", "banner", "fire", "grass"]
MI = {n: i for i, n in enumerate(MAT_ORDER)}


def build_materials():
    m = {}
    m["stone_wall"] = make_material("R01_StoneWall", "stone_wall_bc.jpg", "stone_wall_rough.jpg", "stone_wall_normal.jpg")
    m["stone_dark"] = make_material("R01_StoneDark", "stone_dark_bc.jpg", "stone_dark_rough.jpg", "stone_dark_normal.jpg")
    m["cobble"] = make_material("R01_Cobble", "cobble_bc.jpg", "cobble_rough.jpg", "cobble_normal.jpg")
    m["cliff_rock"] = make_material("R01_CliffRock", "cliff_rock_bc.jpg", "cliff_rock_rough.jpg", "cliff_rock_normal.jpg")
    m["ground"] = make_material("R01_Ground", "ground_bc.jpg", "ground_rough.jpg", "ground_normal.jpg")
    m["iron"] = make_material("R01_Iron", "iron_bc.jpg", "iron_rough.jpg", "iron_normal.jpg", metallic=0.75)
    m["bark"] = make_material("R01_Bark", "bark_bc.jpg", "bark_rough.jpg", "bark_normal.jpg")
    m["arena_mosaic"] = make_material("R01_ArenaMosaic", "arena_mosaic_bc.jpg", "arena_mosaic_rough.jpg",
                                      "arena_mosaic_normal.jpg", emit_tex="arena_mosaic_emit.jpg", emit_strength=0.9)
    m["gold_rune"] = make_material("R01_GoldRune", "gold_rune_bc.jpg", "gold_rune_rough.jpg",
                                   "gold_rune_normal.jpg", emit_tex="gold_rune_emit.jpg", emit_strength=3.5)
    m["banner"] = make_material("R01_Banner", "banner_bc.jpg", "banner_rough.jpg", "banner_normal.jpg")
    m["fire"] = make_simple("R01_Fire", (1.0, 0.32, 0.05, 1), 1.0, emit=(1.0, 0.42, 0.10, 1), emit_strength=8.0)
    m["grass"] = make_grass_material()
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
            slope = (abs(H[i][j] - H[i + 1][j + 1]) + abs(H[i + 1][j] - H[i][j + 1])) / (2 * step * 1.414)
            faces.append((a, b, c, d))
            if slope > 0.55:
                mats.append(MI["cliff_rock"])
            elif slope > 0.32:
                mats.append(MI["cliff_rock"] if (i + j) % 3 else MI["ground"])
            else:
                mats.append(MI["ground"])
    mb.v = verts
    mb.f = faces
    mb.m = mats
    ob = mb.build(materials)
    triplanar(ob, 7.0)
    return ob


# ------------------------------------------------------------------ paving / roads
def build_paving(materials):
    mb = MB("Courtyard_Paving")
    x0, x1, y0, y1 = -31.5, 31.5, -18.5, 36.0
    nx, ny = 42, 36
    for i in range(nx):
        for j in range(ny):
            ax = lerp(x0, x1, i / nx)
            bx = lerp(x0, x1, (i + 1) / nx)
            ay = lerp(y0, y1, j / ny)
            by = lerp(y0, y1, (j + 1) / ny)
            z = MESA_TOP + 0.02 + 0.012 * math.sin(ax * 0.7) * math.cos(ay * 0.6)
            mb.add([(ax, ay, z), (bx, ay, z), (bx, by, z), (ax, by, z)], [(0, 1, 2, 3)], MI["cobble"])
    ob = mb.build(materials)
    triplanar(ob, 2.4)
    return ob


def road_ribbon(materials, pts, name, half_w=3.0, tex_scale=2.4, z_off=0.06):
    mb = MB(name)
    # resample
    dense = []
    for i in range(len(pts) - 1):
        ax, ay, az = pts[i]
        bx, by, bz = pts[i + 1]
        n = max(2, int(math.hypot(bx - ax, by - ay) / 1.5))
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
    for i in range(len(dense) - 1):
        v = [left[i], right[i], right[i + 1], left[i + 1]]
        mb.add([(p[0], p[1], p[2] + z_off) for p in v], [(0, 1, 2, 3)], MI["cobble"])
    ob = mb.build(materials)
    triplanar(ob, tex_scale)
    return ob


def build_roads(materials):
    obs = []
    obs.append(road_ribbon(materials, [(0, -60, 2.0), (0, -56, 2.0), (0, -54.2, 2.0)], "Road_South_A"))
    obs.append(road_ribbon(materials, [(0, -42.5, BRIDGE_Z), (0, -32, BRIDGE_Z), (0, -22, BRIDGE_Z)],
                           "Road_Bridge", half_w=3.0, z_off=0.03))
    obs.append(road_ribbon(materials, [(0, -22, BRIDGE_Z), (0, -18, BRIDGE_Z), (0, -8, BRIDGE_Z),
                                       (0, 0, BRIDGE_Z), (0, 12, BRIDGE_Z), (0, 26, BRIDGE_Z), (0, 38, BRIDGE_Z)],
                           "Road_Courtyard"))
    for r in ROADS[1:]:
        obs.append(road_ribbon(materials, r["pts"], "Road_" + r["name"]))
    return obs


# ------------------------------------------------------------------ walls
def rrect_path(hx, hy, r, cy, step=1.2):
    pts = []
    corners = [(hx - r, cy - hy + r, -math.pi / 2), (hx - r, cy + hy - r, 0.0),
               (-hx + r, cy + hy - r, math.pi / 2), (-hx + r, cy - hy + r, math.pi)]
    for i in range(4):
        cxp, cyp, a0 = corners[i]
        n = max(2, int(r * math.pi / 2 / step))
        for k in range(n + 1):
            a = a0 + (k / n) * (math.pi / 2)
            pts.append((cxp + math.cos(a) * r, cyp + math.sin(a) * r))
    # order: start bottom-right going ccw? ensure ordered loop
    return pts


def build_walls(materials):
    mb = MB("Citadel_Walls")
    stone = MI["stone_wall"]
    dark = MI["stone_dark"]

    hx, hy, cy = WALL_X, (WALL_Y1 - WALL_Y0) / 2, (WALL_Y1 + WALL_Y0) / 2
    path = []
    # manually ordered loop: south edge(+x), east, north(-x), west
    def line(a, b, n):
        return [(lerp(a[0], b[0], k / n), lerp(a[1], b[1], k / n)) for k in range(n)]

    def arc(cx, cyy, r, a0, a1, n):
        return [(cx + math.cos(lerp(a0, a1, k / n)) * r, cyy + math.sin(lerp(a0, a1, k / n)) * r)
                for k in range(n + 1)]

    r = CORNER_R
    path += line((-hx + r, WALL_Y0), (hx - r, WALL_Y0), 20)
    path += arc(hx - r, WALL_Y0 + r, r, -math.pi / 2, 0, 4)
    path += line((hx, WALL_Y0 + r), (hx, WALL_Y1 - r), 22)
    path += arc(hx - r, WALL_Y1 - r, r, 0, math.pi / 2, 4)
    path += line((hx - r, WALL_Y1), (-hx + r, WALL_Y1), 20)
    path += arc(-hx + r, WALL_Y1 - r, r, math.pi / 2, math.pi, 4)
    path += line((-hx, WALL_Y1 - r), (-hx, WALL_Y0 + r), 22)
    path += arc(-hx + r, WALL_Y0 + r, r, math.pi, math.pi * 1.5, 4)
    path.append(path[0])

    gates = [((0, WALL_Y1), 10.5), ((0, WALL_Y0), 7.0), ((hx, 6.0), 5.0), ((-hx, 6.0), 5.0)]

    def in_gate(p):
        for c, hwid in gates:
            if math.hypot(p[0] - c[0], p[1] - c[1]) < hwid:
                return True
        return False

    collap = [((-22, WALL_Y1 - 4), 14), ((hx - 3, -12), 10), ((-hx + 2, 24), 9)]

    for i in range(len(path) - 1):
        a, b = path[i], path[i + 1]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        if in_gate((mx, my)):
            continue
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L < 1e-4:
            continue
        ang = math.atan2(dy, dx)
        hh = WALL_H * (0.94 + 0.12 * math.sin(i * 1.7))
        for c, rad in collap:
            d = math.hypot(mx - c[0], my - c[1])
            if d < rad:
                hh *= lerp(0.28, 1.0, ss01(d / rad) ** 0.7)
        if hh < 1.2:
            continue
        M = mat_trans((mx, my, WALL_BASE + hh / 2), (0, 0, ang))
        box(mb, stone, (L + 0.35, WALL_T, hh), M)
        # plinth
        box(mb, dark, (L + 0.4, WALL_T + 0.5, 1.2), mat_trans((mx, my, WALL_BASE - 0.55), (0, 0, ang)))
        # crenellations on the outer face
        if hh > WALL_H * 0.55 and i % 1 == 0:
            outward = 1 if (my < WALL_Y0 + 0.1 or my > WALL_Y1 - 0.1 or abs(mx) > hx - 0.1) else 0
            n_m = max(1, int(L / 1.55))
            for k in range(n_m):
                if (i * 7 + k) % 9 == 0:
                    continue
                t = (k + 0.5) / n_m
                px = lerp(a[0], b[0], t)
                py = lerp(a[1], b[1], t)
                nx, ny = -math.sin(ang), math.cos(ang)
                # push toward outside
                sgn = 1.0 if (px * nx + py * ny) > 0 else -1.0
                box(mb, stone, (1.02, 0.62, 1.15),
                    mat_trans((px + nx * sgn * (WALL_T / 2 - 0.35), py + ny * sgn * (WALL_T / 2 - 0.35),
                               WALL_BASE + hh + 0.55), (0, 0, ang)))
        # buttress
        if i % 7 == 3 and hh > WALL_H * 0.7:
            nx, ny = -math.sin(ang), math.cos(ang)
            sgn = 1.0 if (mx * nx + my * ny) > 0 else -1.0
            box(mb, dark, (1.5, 1.4, hh * 0.92),
                mat_trans((mx + nx * sgn * (WALL_T / 2 + 0.5), my + ny * sgn * (WALL_T / 2 + 0.5),
                           WALL_BASE + hh * 0.46), (0, 0, ang)))

    # towers
    tower_pos = [(hx - r, WALL_Y0 + r), (hx - r, WALL_Y1 - r), (-hx + r, WALL_Y1 - r), (-hx + r, WALL_Y0 + r)]
    for ti, (tx, ty) in enumerate(tower_pos):
        broken = ti in (1, 3)
        rad = 3.9 if ti in (1, 2) else 3.4
        segs = 18
        jag = None
        if broken:
            jag = [0.55 + 0.45 * abs(math.sin(i * 2.3 + ti)) for i in range(segs)]
        cyl(mb, stone, rad * 1.07, rad, 11.2, segs, mat_trans((tx, ty, WALL_BASE - 0.6)), jag=jag)
        cyl(mb, dark, rad * 1.12, rad * 1.07, 1.4, segs, mat_trans((tx, ty, WALL_BASE - 0.8)))
        if not broken:
            cyl(mb, stone, rad, rad * 1.04, 1.0, segs, mat_trans((tx, ty, WALL_BASE + 10.6)))
            for k in range(segs):
                if k % 3 == 2:
                    continue
                a = k * math.tau / segs
                box(mb, stone, (1.0, 0.7, 1.15),
                    mat_trans((tx + math.cos(a) * (rad - 0.35), ty + math.sin(a) * (rad - 0.35),
                               WALL_BASE + 11.15), (0, 0, a + math.pi / 2)))
            # conical roof on one tower
            if ti == 2:
                cyl(mb, dark, rad * 1.05, 0.15, 3.6, segs, mat_trans((tx, ty, WALL_BASE + 11.7)))
        # window slits
        for k in range(3):
            a = k * 1.7 + ti
            box(mb, dark, (0.42, 0.42, 1.5),
                mat_trans((tx + math.cos(a) * rad * 0.98, ty + math.sin(a) * rad * 0.98,
                           WALL_BASE + 5.0), (0, 0, a)))

    # stone revetment along the mesa rim (retaining wall above the moat)
    import math as _m
    hx2, hy2 = MESA_H[0] - 1.6, MESA_H[1] - 1.6
    for side in range(4):
        n = 34
        for k in range(n):
            t = (k + 0.5) / n
            if side == 0:      # south
                x = -hx2 + 2 * hx2 * t; y = MESA_C[1] - hy2; ang = 0.0
            elif side == 1:    # north
                x = hx2 - 2 * hx2 * t; y = MESA_C[1] + hy2; ang = 0.0
            elif side == 2:    # east
                x = hx2; y = MESA_C[1] - hy2 + 2 * hy2 * t; ang = _m.pi / 2
            else:              # west
                x = -hx2; y = MESA_C[1] + hy2 - 2 * hy2 * t; ang = _m.pi / 2
            if abs(x) > 36 or abs(y) > 40:
                continue
            if 9.0 < math.hypot(x, 0) and abs(x) < 12 and abs(y - MESA_C[1]) > hy2 - 1:
                pass
            box(mb, stone, (2.45, 1.1, 1.55),
                mat_trans((x, y, MESA_TOP - 0.72), (0, 0, ang)))
    # inner stair block against the east wall
    for k in range(9):
        box(mb, stone, (3.0, 1.05, 0.42), mat_trans((24.5, 12.0 - k * 0.95, WALL_BASE + 0.2 + k * 0.42)))
    return mb.build(materials)


def build_gatehouses(materials):
    obs = []
    stone = MI["stone_wall"]
    dark = MI["stone_dark"]
    # ---- north gatehouse
    mb = MB("Gate_North")
    W, H, T = 24.0, 15.8, 3.2
    ob = arch_panel("Gate_North_Panel", W, H, [(0.0, 8.0, 5.6, 0)], T, stone, materials)
    ob.location = (0, WALL_Y1, WALL_BASE)
    bpy.context.view_layer.objects.active = ob
    obs.append(ob)
    arch_ring(mb, dark, (0.0, 8.0, 5.6, 0), 0.9, T + 1.0, mat_trans((0, WALL_Y1, WALL_BASE)))
    # portcullis bars (half raised)
    for k in range(7):
        box(mb, MI["iron"], (0.16, 0.16, 4.6), mat_trans((-3.0 + k * 1.0, WALL_Y1, WALL_BASE + 12.2)))
    # flanking towers
    for sx in (-1, 1):
        cx = sx * 9.5
        cyl(mb, stone, 3.5, 3.1, 16.2, 16, mat_trans((cx, WALL_Y1 - 0.4, WALL_BASE)))
        cyl(mb, dark, 3.7, 3.5, 1.2, 16, mat_trans((cx, WALL_Y1 - 0.4, WALL_BASE + 15.8)))
        for k in range(16):
            if k % 3 == 2:
                continue
            a = k * math.tau / 16
            box(mb, stone, (1.0, 0.65, 1.1),
                mat_trans((cx + math.cos(a) * 3.0, WALL_Y1 - 0.4 + math.sin(a) * 3.0,
                           WALL_BASE + 17.0), (0, 0, a + math.pi / 2)))
        for k in range(2):
            box(mb, dark, (0.5, 0.5, 1.6),
                mat_trans((cx + 3.25, WALL_Y1 - 0.4 + (k - 0.5) * 1.6, WALL_BASE + 7.4)))
    # machicolation corbels + string course
    for k in range(11):
        box(mb, dark, (0.8, 1.0, 0.8), mat_trans((-9 + k * 1.85, WALL_Y1 - T / 2 - 0.55, WALL_BASE + H - 1.1)))
    box(mb, dark, (W + 1., T + 1.2, 0.5), mat_trans((0, WALL_Y1 - T / 2 - 0.1, WALL_BASE + H - 0.5)))
    # approach steps
    for k in range(4):
        box(mb, stone, (9.0, 1.0, 0.42), mat_trans((0, WALL_Y1 + 1.6 + k * 0.95, WALL_BASE - 0.05 + k * 0.42)))
    obs.append(mb.build(materials))

    # ---- south gatehouse (smaller)
    mb2 = MB("Gate_South")
    ob = arch_panel("Gate_South_Panel", 15.0, 12.0, [(0.0, 6.0, 4.0, 0)], 2.8, stone, materials)
    ob.location = (0, WALL_Y0, WALL_BASE)
    bpy.context.view_layer.objects.active = ob
    obs.append(ob)
    arch_ring(mb2, dark, (0.0, 6.0, 4.0, 0), 0.75, 3.6, mat_trans((0, WALL_Y0, WALL_BASE)))
    for sx in (-1, 1):
        box(mb2, stone, (2.6, 3.4, 12.4), mat_trans((sx * 7.4, WALL_Y0, WALL_BASE + 6.2)))
        for k in range(3):
            box(mb2, stone, (1.0, 0.7, 1.1), mat_trans((sx * 7.4 + (k - 1) * 0.85, WALL_Y0 - 0.1, WALL_BASE + 12.95)))
    box(mb2, dark, (16.0, 3.2, 0.5), mat_trans((0, WALL_Y0, WALL_BASE + 11.4)))
    obs.append(mb2.build(materials))

    # ---- east / west posterns
    for sx, nm in ((1, "East"), (-1, "West")):
        mbp = MB("Gate_" + nm)
        ob = arch_panel("Gate_" + nm + "_Panel", 11.0, 9.8, [(0.0, 4.6, 3.2, 0)], 2.4, stone, materials)
        ob.location = (sx * WALL_X, 6.0, WALL_BASE)
        ob.rotation_euler = (0, 0, math.pi / 2)
        bpy.context.view_layer.objects.active = ob
        obs.append(ob)
        arch_ring(mbp, dark, (0.0, 4.6, 3.2, 0), 0.6, 3.2,
                  mat_trans((sx * WALL_X, 6.0, WALL_BASE), (0, 0, math.pi / 2)))
        for k in range(4):
            box(mbp, dark, (0.7, 1.4, 0.9), mat_trans((sx * (WALL_X + 0.9), 6.0 + (k - 1.5) * 2.2, WALL_BASE + 8.2)))
        obs.append(mbp.build(materials))
    return obs


# ------------------------------------------------------------------ bridge
def build_bridge(materials):
    mb = MB("Bridge_South")
    stone = MI["stone_wall"]
    dark = MI["stone_dark"]
    L = BRIDGE_Y1 - BRIDGE_Y0          # 20
    z = BRIDGE_Z
    M = mat_trans((0, BRIDGE_Y0, 0), (0, 0, math.pi / 2))   # local +X -> world -Y? check below
    # local X runs along the bridge; rotate so local +X maps to world +Y (north)
    M = mat_trans((0, BRIDGE_Y0, 0), (0, 0, math.pi / 2))
    arches = [(5.0, 4.2, 2.4, 0), (10.0, 4.2, 2.4, 0), (15.0, 4.2, 2.4, 0)]
    for sx in (-1, 1):
        ob = arch_panel("Bridge_Side_%d" % (sx + 2), L, z - 0.4, arches, 0.55, stone, materials)
        ob.matrix_world = mat_trans((sx * 3.0, BRIDGE_Y0, 0.15), (0, 0, math.pi / 2))
        bpy.context.view_layer.objects.active = ob
        mb.add([], [], MI["stone_wall"])
        # merge later through join; keep object list
        if not hasattr(build_bridge, "objs"):
            build_bridge.objs = []
        build_bridge.objs.append(ob)
    # deck
    box(mb, dark, (L + 1.0, 6.6, 0.9), mat_trans((0, (BRIDGE_Y0 + BRIDGE_Y1) / 2, z - 0.45)))
    # cornice under deck
    box(mb, stone, (L + 0.8, 7.0, 0.4), mat_trans((0, (BRIDGE_Y0 + BRIDGE_Y1) / 2, z - 1.0)))
    # parapets with missing blocks + coping
    for sx in (-1, 1):
        px = sx * 3.15
        for k in range(20):
            if (k * 5 + sx) % 11 == 0:
                continue
            yy = BRIDGE_Y0 + 0.5 + k * 1.0
            hh = 1.15 if (k * 3 + sx) % 17 else 0.6
            box(mb, stone, (1.02, 0.46, hh), mat_trans((px, yy, z + hh / 2)))
            if hh > 1.0 and (k + sx) % 3 != 0:
                box(mb, dark, (1.06, 0.62, 0.16), mat_trans((px, yy, z + hh + 0.08)))
        # occasional missing gap: nothing
    # piers
    for ay, py in ((5.0, 0), (10.0, 0), (15.0, 0)):
        yy = BRIDGE_Y0 + ay
        box(mb, dark, (6.2, 1.5, 3.0), mat_trans((0, yy, 1.2)))
        box(mb, stone, (6.8, 0.7, 1.0), mat_trans((0, yy, 2.6)))
    # abutments
    box(mb, stone, (9.0, 3.6, z + 0.2), mat_trans((0, BRIDGE_Y0 + 0.2, (z - 0.2) / 2)))
    box(mb, stone, (9.0, 3.6, z + 0.2), mat_trans((0, BRIDGE_Y1 - 0.2, (z - 0.2) / 2)))
    # south stairway down to the plain
    nstep = 14
    for k in range(nstep):
        yy = BRIDGE_Y0 - 0.6 - k * 0.86
        zz = z - (k + 1) * (z - 2.0) / nstep
        box(mb, stone, (7.4, 0.9, 0.5), mat_trans((0, yy, zz)))
        box(mb, dark, (7.4, 0.9, zz - 0.4), mat_trans((0, yy, (zz - 0.4) / 2)))
    for sx in (-1, 1):
        box(mb, dark, (0.9, 13.0, 1.1), mat_trans((sx * 4.1, BRIDGE_Y0 - 7.0, 2.2)))
    ob = mb.build(materials)
    return [ob] + getattr(build_bridge, "objs", [])


# ------------------------------------------------------------------ arena
def build_arena(materials):
    mb = MB("Arena")
    stone = MI["stone_wall"]
    dark = MI["stone_dark"]
    cx, cy = 0.0, 0.0
    seg = 64
    # stepped dais: flat treads + vertical risers (solid, no floating rim)
    treads = [(10.80, 11.72, 0.66), (11.72, 12.86, 0.32)]
    for (r0, r1, zz) in treads:
        for k in range(seg):
            a0 = k * math.tau / seg
            a1 = (k + 1) * math.tau / seg
            v = [(cx + math.cos(a0) * r0, cy + math.sin(a0) * r0, MESA_TOP + zz),
                 (cx + math.cos(a1) * r0, cy + math.sin(a1) * r0, MESA_TOP + zz),
                 (cx + math.cos(a1) * r1, cy + math.sin(a1) * r1, MESA_TOP + zz),
                 (cx + math.cos(a0) * r1, cy + math.sin(a0) * r1, MESA_TOP + zz)]
            mb.add(v, [(0, 1, 2, 3)], stone)
    for (r, z0, z1) in [(11.72, 0.32, 0.66), (12.86, -0.02, 0.32)]:
        for k in range(seg):
            a0 = k * math.tau / seg
            a1 = (k + 1) * math.tau / seg
            v = [(cx + math.cos(a0) * r, cy + math.sin(a0) * r, MESA_TOP + z0),
                 (cx + math.cos(a1) * r, cy + math.sin(a1) * r, MESA_TOP + z0),
                 (cx + math.cos(a1) * r, cy + math.sin(a1) * r, MESA_TOP + z1),
                 (cx + math.cos(a0) * r, cy + math.sin(a0) * r, MESA_TOP + z1)]
            mb.add(v, [(0, 1, 2, 3)], stone)
    # mosaic disc (separate object with planar UV)
    mb2 = MB("Arena_Floor")
    R = 10.79
    rings = 16
    for k in range(seg):
        a0 = k * math.tau / seg
        a1 = (k + 1) * math.tau / seg
        for j in range(rings):
            r0 = R * j / rings
            r1 = R * (j + 1) / rings
            v = [(cx + math.cos(a0) * r0, cy + math.sin(a0) * r0, MESA_TOP + 0.665),
                 (cx + math.cos(a1) * r0, cy + math.sin(a1) * r0, MESA_TOP + 0.665),
                 (cx + math.cos(a1) * r1, cy + math.sin(a1) * r1, MESA_TOP + 0.665),
                 (cx + math.cos(a0) * r1, cy + math.sin(a0) * r1, MESA_TOP + 0.665)]
            mb2.add(v, [(0, 1, 2, 3)], MI["arena_mosaic"])
    ob_floor = mb2.build(materials)
    me = ob_floor.data
    uv = me.uv_layers.new(name="UVMap")
    RT = 13.0
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (0.5 + co.x / (2 * RT), 0.5 + co.y / (2 * RT))
    # broken column ring
    for k in range(8):
        a = math.pi / 8 + k * math.tau / 8
        bx, by = cx + math.cos(a) * 14.6, cy + math.sin(a) * 14.6
        if k == 3:
            # fallen column lying on the ground
            for s in range(5):
                cyl(mb, stone, 0.62, 0.62, 1.05, 12,
                    mat_trans((bx + s * 1.05 - 2.0, by - 0.4, MESA_TOP + 0.55), (0, math.pi / 2, 0)))
            continue
        hgt = [3.6, 1.4, 5.2, 2.2, 0.55, 4.4, 1.9, 3.0][k]
        cyl(mb, dark, 0.92, 0.86, 0.5, 14, mat_trans((bx, by, MESA_TOP + 0.02)))
        cyl(mb, stone, 0.78, 0.74, hgt, 14, mat_trans((bx, by, MESA_TOP + 0.5)))
        if k % 2 == 0:
            cyl(mb, stone, 0.98, 0.84, 0.6, 14, mat_trans((bx, by, MESA_TOP + 0.5 + hgt)))

    # altar / broken statue at the north of the arena
    ax, ay = 0.0, 8.6
    box(mb, dark, (5.2, 3.0, 1.1), mat_trans((ax, ay, MESA_TOP + 0.55)))
    box(mb, stone, (4.4, 2.3, 0.45), mat_trans((ax, ay, MESA_TOP + 1.28)))
    # kneeling knight statue, broken
    sx, sy, sz = ax, ay, MESA_TOP + 1.5
    box(mb, stone, (1.7, 1.05, 1.5), mat_trans((sx, sy, sz + 0.75)))
    box(mb, stone, (1.15, 0.85, 1.25), mat_trans((sx, sy - 0.05, sz + 2.1)))
    box(mb, stone, (0.6, 0.6, 0.62), mat_trans((sx, sy - 0.05, sz + 2.95)))
    # arms: one broken off
    box(mb, stone, (0.42, 0.42, 1.1), mat_trans((sx - 0.85, sy - 0.1, sz + 2.0), (0, 0.35, 0)))
    box(mb, stone, (0.4, 0.4, 0.55), mat_trans((sx + 0.82, sy - 0.12, sz + 2.35), (0, -0.15, 0)))
    # great sword stuck in the ground
    box(mb, iron_dark, (0.18, 0.06, 3.0), mat_trans((ax + 1.9, ay - 2.2, MESA_TOP + 1.5 + 1.2), (0, 0.06, 0.2)))
    box(mb, iron_dark, (0.75, 0.14, 0.14), mat_trans((ax + 1.9, ay - 2.2, MESA_TOP + 1.5 + 2.7), (0, 0.06, 0.2)))
    # fallen statue head
    boulder(mb, stone, (-3.4, 11.2, MESA_TOP + 0.75), 0.75, 91, 0.9)

    return [mb.build(materials), ob_floor]


iron_dark = MI["iron"]



def build_ruins(materials):
    """ruined chapel + cloister arcade inside the walls"""
    obs = []
    stone = MI["stone_wall"]
    dark = MI["stone_dark"]
    mb = MB("Ruins")
    # ---- chapel
    cx, cy, W, D, H = 21.0, 30.0, 12.0, 8.0, 7.6
    for sy in (-1, 1):
        o = arch_panel("Chapel_Wall_%d" % (sy + 2), W, H * 0.9,
                       [(-3.5, 2.0, 3.0, 0), (0.0, 2.1, 3.5, 0), (3.5, 2.0, 3.0, 0)],
                       0.9, stone, materials)
        o.location = (cx, cy + sy * D / 2, MESA_TOP)
        obs.append(o)
    # west gable end with door
    o = arch_panel("Chapel_End_W", D, H, [(0.0, 3.0, 2.6, 0)], 0.95, stone, materials)
    o.location = (cx - W / 2, cy, MESA_TOP)
    o.rotation_euler = (0, 0, math.pi / 2)
    obs.append(o)
    # east end: broken stub
    poly = [(-D / 2, 0), (D / 2, 0), (D / 2, H * 0.42), (1.6, H * 0.30), (-1.0, H * 0.62), (-D / 2, H * 0.34)]
    prism(mb, stone, poly, 0.0, 0.95, mat_trans((cx + W / 2, cy, MESA_TOP)))
    # gable triangle on the west end
    poly2 = [(-D / 2, 0), (D / 2, 0), (0, 3.2)]
    prism(mb, stone, poly2, 0.0, 0.95, mat_trans((cx - W / 2, cy, MESA_TOP + H)))
    # interior rubble + toppled roof beam
    for k in range(12):
        boulder(mb, MI["cliff_rock"], (cx + rng.uniform(-5, 5), cy + rng.uniform(-3, 3),
                                       MESA_TOP + rng.uniform(0, 0.5)), rng.uniform(0.2, 0.6), 8100 + k)
    box(mb, MI["bark"], (5.0, 0.3, 0.3), mat_trans((cx + 1.0, cy + 1.5, MESA_TOP + 0.6), (0, 0.2, 0.7)))
    box(mb, dark, (2.6, 1.4, 0.9), mat_trans((cx - 2.0, cy, MESA_TOP + 0.45)))
    # ---- cloister arcade along the west wall
    ax, ay0, ay1 = -29.4, 9.0, 23.0
    o = arch_panel("Arcade", ay1 - ay0, 6.4,
                   [(-5.6, 2.0, 2.9, 0), (-2.8, 2.0, 2.9, 0), (0.0, 2.0, 2.9, 0),
                    (2.8, 2.0, 2.9, 0), (5.6, 2.0, 2.9, 0)], 0.85, stone, materials)
    o.location = (ax, (ay0 + ay1) / 2, MESA_TOP)
    o.rotation_euler = (0, 0, math.pi / 2)
    obs.append(o)
    box(mb, dark, (0.7, ay1 - ay0 + 1.6, 0.45), mat_trans((ax, (ay0 + ay1) / 2, MESA_TOP + 6.4)))
    for k in range(6):
        box(mb, dark, (1.3, 0.55, 0.55), mat_trans((ax + 0.55, ay0 - 0.3 + k * 2.6, MESA_TOP + 6.0)))
    # fallen arch stones under the arcade
    for k in range(5):
        boulder(mb, stone, (ax + rng.uniform(0.6, 2.4), ay0 + 2 + k * 2.4,
                            MESA_TOP + rng.uniform(0.15, 0.5)), rng.uniform(0.25, 0.55), 8200 + k, 0.6)
    obs.append(mb.build(materials))
    return obs


# ------------------------------------------------------------------ props
def build_rocks(materials):
    mb = MB("Props_Rocks")
    rock = MI["cliff_rock"]
    # rim outcrops around the mesa scarp
    n = 34
    for k in range(n):
        a = k * math.tau / n + rng.random() * 0.1
        rx = MESA_H[0] * (0.94 + 0.06 * math.sin(a * 3))
        ry = MESA_H[1] * (0.94 + 0.06 * math.cos(a * 2))
        x = MESA_C[0] + math.cos(a) * rx
        y = MESA_C[1] + math.sin(a) * ry
        z = terrain_h(x, y) + 0.2
        rock_face_outcrop(mb, rock, x, y, z, 2.6, 1000 + k, n=4)
    # moat rim boulders
    for k in range(26):
        a = rng.uniform(-math.pi, 0.15 * math.pi)
        x = MESA_C[0] + math.cos(a) * (MESA_H[0] + rng.uniform(1, 12))
        y = MESA_C[1] + math.sin(a) * (MESA_H[1] + rng.uniform(1, 12))
        if abs(x) > 56 or abs(y) > 56:
            continue
        boulder(mb, rock, (x, y, terrain_h(x, y) + 0.1), rng.uniform(0.7, 2.4), 2000 + k)
    # scattered rubble in the courtyard
    for k in range(70):
        x = rng.uniform(-32, 32)
        y = rng.uniform(-18, 36)
        if math.hypot(x, y) < 15:
            continue
        z = MESA_TOP + 0.05
        boulder(mb, rock, (x, y, z), rng.uniform(0.12, 0.45), 3000 + k, 0.6)
    # rubble piles at collapsed wall sections
    for c in [(-22, WALL_Y1 - 6), (WALL_X - 5, -12), (-WALL_X + 4, 24)]:
        for k in range(16):
            boulder(mb, rock, (c[0] + rng.uniform(-5, 5), c[1] + rng.uniform(-4, 4),
                               MESA_TOP + rng.uniform(0, 0.6)), rng.uniform(0.25, 0.9), 4000 + k)
    # rock shelves on the mesa scarp (breaks up the smooth cliff)
    for k in range(64):
        a = k * math.tau / 64 + rng.uniform(-0.05, 0.05)
        rad = 1.0 + rng.uniform(3.0, 10.0)
        x = MESA_C[0] + math.cos(a) * (MESA_H[0] * 0.985 + rad)
        y = MESA_C[1] + math.sin(a) * (MESA_H[1] * 0.985 + rad)
        if abs(x) > 58 or abs(y) > 58:
            continue
        z = terrain_h(x, y)
        if abs(x) > 56 or abs(y) > 56:
            continue
        boulder(mb, rock, (x, y, z + rng.uniform(-0.3, 0.5)), rng.uniform(0.9, 2.6), 6000 + k, 0.85)
    # cliff outcrops south of the moat
    for k in range(18):
        x = rng.uniform(-50, 50)
        y = rng.uniform(-46, -30)
        boulder(mb, rock, (x, y, terrain_h(x, y) + 0.1), rng.uniform(0.6, 2.2), 5000 + k)
    ob = mb.build(materials)
    triplanar(ob, 8.0)
    return ob


def tree(mb, base, height, rad, depth, seed, M=None):
    rr = random.Random(seed)
    def branch(p, h, r, d, ang_z, tilt):
        if d < 0 or h < 0.35:
            return
        M2 = mat_trans(p, (tilt, 0, ang_z))
        seg = 7
        cyl(mb, MI["bark"], r, r * 0.68, h, seg, M2, cap_b=False)
        tip = M2 @ Vector((0, 0, h))
        nb = rr.randint(1, 3) if d > 1 else rr.randint(0, 2)
        for i in range(nb):
            a = ang_z + rr.uniform(-1.4, 1.4)
            tl = tilt + rr.uniform(-0.55, 0.62)
            if nn_ok(d):
                branch(tuple(tip), h * rr.uniform(0.62, 0.82), r * 0.66, d - 1,
                       a, max(-0.9, min(0.9, tl)))
    nn_ok = lambda d: True
    branch(base, height, rad, depth, rr.uniform(0, 6.28), rr.uniform(-0.12, 0.12))


def build_trees(materials):
    mb = MB("Props_Trees")
    spots = [(-27, -14), (26, 22), (-30, 26), (21, -8), (-16, 31), (29, 8),
             (-24, 2), (13, -16), (-38, -8), (38, -6), (-44, 20), (44, 14)]
    for i, (x, y) in enumerate(spots):
        z = terrain_h(x, y) - 0.15 if abs(x) > 31 or y < -18 or y > 36 else MESA_TOP - 0.1
        h = rng.uniform(6.0, 9.5)
        tree(mb, (x, y, z), h, 0.52 + rng.random() * 0.18, 4, 7000 + i)
        # root flare
        boulder(mb, MI["cliff_rock"], (x, y, z + 0.15), 0.9, 7100 + i, 0.35)
    ob = mb.build(materials)
    triplanar(ob, 2.0)
    return ob


def build_graves(materials):
    mb = MB("Props_Graves")
    stone = MI["stone_wall"]
    terra = []
    for k in range(26):
        x = rng.uniform(-30, 30)
        y = rng.uniform(-40, 34)
        if 15 < math.hypot(x, y + 4) < 20:
            continue
        if math.hypot(x, y) < 16:
            continue
        z = terrain_h(x, y)
        if z < 1.0:
            continue
        terra.append((x, y, z))
    for i, (x, y, z) in enumerate(terra[:18]):
        w = rng.uniform(0.55, 1.0)
        h = rng.uniform(0.7, 1.6)
        t = rng.uniform(0.16, 0.26)
        tilt = rng.uniform(-0.22, 0.22)
        if i % 5 == 0:
            h *= 0.4
        poly = [(-w / 2, 0), (w / 2, 0), (w / 2, h * 0.7), (0, h), (-w / 2, h * 0.7)]
        prism(mb, stone, poly, -0.15, t, mat_trans((x, y, z), (tilt, rng.uniform(-0.2, 0.2), rng.uniform(0, 3.14))))
    # broken stone sarcophagus
    box(mb, stone, (2.4, 1.1, 0.7), mat_trans((12.5, 18.0, MESA_TOP + 0.35), (0, 0.04, 0.5)))
    box(mb, stone, (2.5, 1.2, 0.18), mat_trans((13.4, 18.9, MESA_TOP + 0.1), (0.1, 0.1, 0.7)))
    ob = mb.build(materials)
    triplanar(ob, 4.0)
    return ob


def build_props_wood(materials):
    mb = MB("Props_Wood")
    wood = MI["bark"]
    iron = MI["iron"]
    # barrels
    for (x, y, z) in [(-12.0, 30.0, MESA_TOP), (14.5, 27.5, MESA_TOP), (-19.0, 24.0, MESA_TOP)]:
        cyl(mb, wood, 0.44, 0.38, 0.95, 12, mat_trans((x, y, z + 0.02)))
        for zz in (0.18, 0.72):
            cyl(mb, iron, 0.455, 0.44, 0.07, 12, mat_trans((x, y, z + zz)))
        if (x + y) % 2 < 1:
            cyl(mb, iron, 0.42, 0.42, 0.05, 12, mat_trans((x, y, z + 0.93)))
    # broken cart
    cx, cy, cz = -8.5, -12.0, MESA_TOP
    box(mb, wood, (3.4, 1.7, 0.18), mat_trans((cx, cy, cz + 0.62), (0, 0, 0.4)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(mb, wood, (0.12, 0.12, 0.6), mat_trans((cx + sx * 1.4, cy + sy * 0.7, cz + 0.32), (0, 0, 0.4)))
    for sy in (-1, 1):
        cyl(mb, wood, 0.62, 0.62, 0.12, 12, mat_trans((cx + 1.2, cy + sy * 0.95, cz + 0.55), (math.pi / 2, 0, 0.4)))
        cyl(mb, iron, 0.14, 0.14, 2.6, 8, mat_trans((cx + 2.4, cy + sy * 0.55, cz + 0.6), (0, 0, 1.2)))
    # plank + crate
    box(mb, wood, (2.2, 0.22, 0.1), mat_trans((7.0, -14.0, MESA_TOP + 0.12), (0, 0.3, 1.1)))
    box(mb, wood, (0.9, 0.9, 0.8), mat_trans((-14.0, -6.0, MESA_TOP + 0.4), (0, 0.1, 0.6)))
    ob = mb.build(materials)
    triplanar(ob, 2.0)
    return ob


def build_braziers(materials):
    mb = MB("Braziers")
    iron = MI["iron"]
    fire = MI["fire"]
    spots = [(-16.0, 16.5), (16.0, 16.5), (-18.0, -12.0), (18.5, -11.0),
             (-7.5, 34.0), (7.5, 34.0), (0.0, -19.5), (-27.0, 6.0), (27.0, 6.0)]
    lights = []
    for i, (x, y) in enumerate(spots):
        z = MESA_TOP if math.hypot(x, y) < 33 else terrain_h(x, y)
        cyl(mb, iron, 0.34, 0.16, 0.25, 10, mat_trans((x, y, z + 0.02)))
        cyl(mb, iron, 0.11, 0.11, 1.05, 8, mat_trans((x, y, z + 0.22)))
        cyl(mb, iron, 0.62, 0.72, 0.42, 14, mat_trans((x, y, z + 1.22)))
        cyl(mb, iron, 0.72, 0.78, 0.09, 14, mat_trans((x, y, z + 1.62)))
        for k in range(3):
            a = k * math.tau / 3
            box(mb, iron, (0.08, 0.08, 0.55),
                mat_trans((x + math.cos(a) * 0.42, y + math.sin(a) * 0.42, z + 0.28), (0, 0.25 * math.cos(a), a)))
        # flames: stacked emissive cones
        for k in range(3):
            r = 0.42 - k * 0.1
            cyl(mb, fire, r, r * 0.2, 0.55 + 0.22 * k, 8,
                mat_trans((x, y, z + 1.6 + k * 0.28), (0, 0, k * 0.7)))
        lights.append((x, y, z + 2.1))
    ob = mb.build(materials)
    return ob, lights


def build_grace(materials):
    """Site of Grace: golden rune brazier"""
    mb = MB("SiteOfGrace")
    x, y = -8.0, 22.0
    z = MESA_TOP
    cyl(mb, MI["stone_dark"], 0.95, 0.8, 0.45, 14, mat_trans((x, y, z + 0.02)))
    cyl(mb, MI["stone_dark"], 0.62, 0.55, 0.75, 14, mat_trans((x, y, z + 0.45)))
    cyl(mb, MI["gold_rune"], 0.68, 0.68, 0.06, 16, mat_trans((x, y, z + 1.2)))
    for k in range(5):
        a = k * math.tau / 5
        cyl(mb, MI["gold_rune"], 0.045, 0.02, 0.55, 6,
            mat_trans((x + math.cos(a) * 0.5, y + math.sin(a) * 0.5, z + 1.22)))
    cyl(mb, MI["fire"], 0.30, 0.02, 1.1, 10, mat_trans((x, y, z + 1.26), (0, 0, 0.4)))
    ob = mb.build(materials)
    return ob, (x, y, z + 1.8)



def build_grass(materials):
    mb = MB("Grass")
    g = MI["grass"]
    n = 0
    tries = 0
    while n < 360 and tries < 4000:
        tries += 1
        x = rng.uniform(-57, 57)
        y = rng.uniform(-57, 57)
        if math.hypot(x, y) < 14.5:
            continue
        w, rh = road_override(x, y)
        if w > 0.55:
            continue
        z = final_h(x, y)
        if z < 0.6:
            continue
        # avoid the bridge deck footprint
        if 4.5 < abs(x) < 8 and -44 < y < -18:
            continue
        h = rng.uniform(0.22, 0.52)
        wd = h * rng.uniform(0.9, 1.4)
        rot = rng.uniform(0, 6.28)
        for k in range(2):
            a = rot + k * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            v = [(-wd / 2 * ca, -wd / 2 * sa, 0), (wd / 2 * ca, wd / 2 * sa, 0),
                 (wd / 2 * ca, wd / 2 * sa, h), (-wd / 2 * ca, -wd / 2 * sa, h)]
            mb.add(v, [(0, 1, 2, 3)], g, mat_trans((x, y, z - 0.03)))
        n += 1
    # denser tufts along wall feet and rock edges
    for k in range(90):
        ang = rng.uniform(0, 6.28)
        rr = rng.uniform(29.0, 32.0)
        x, y = math.cos(ang) * rr, 10.0 + math.sin(ang) * rr * 0.85
        if abs(x) > 31 or y < -18 or y > 35:
            continue
        h = rng.uniform(0.2, 0.45)
        for j in range(2):
            a = rng.uniform(0, 6.28)
            ca, sa = math.cos(a), math.sin(a)
            v = [(-h / 2 * ca, -h / 2 * sa, 0), (h / 2 * ca, h / 2 * sa, 0),
                 (h / 2 * ca, h / 2 * sa, h), (-h / 2 * ca, -h / 2 * sa, h)]
            mb.add(v, [(0, 1, 2, 3)], g, mat_trans((x, y, MESA_TOP - 0.02)))
    ob = mb.build(materials)
    me = ob.data
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for i, li in enumerate(poly.loop_indices):
            uv.data[li].uv = [(0, 0), (1, 0), (1, 1), (0, 1)][i]
    return ob


def build_banners(materials):
    mb = MB("Banners")
    def banner(x, y, z, w, h, rot=0.0, sag=0.35):
        nx, ny = 6, 4
        for i in range(nx):
            for j in range(ny):
                u0, u1 = i / nx, (i + 1) / nx
                v0, v1 = j / ny, (j + 1) / ny
                def P(u, v):
                    xx = x + (u - 0.5) * w
                    zz = z - v * h
                    wav = math.sin(u * 3.4) * 0.10 * v + math.sin(v * 5.0) * 0.04
                    return (xx, y + wav, zz - sag * u * (1 - u) * 2 - v * 0.15)
                v = [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)]
                mb.add(v, [(0, 1, 2, 3)], MI["banner"])
    banner(-4.0, WALL_Y1 - 3.4, WALL_BASE + 9.4, 2.2, 4.4)
    banner(4.0, WALL_Y1 - 3.4, WALL_BASE + 9.4, 2.2, 4.4)
    banner(-12.5, WALL_Y0 + 3.0, WALL_BASE + 7.4, 1.8, 3.4)
    banner(0.0, WALL_Y1 - 3.5, WALL_BASE + 14.6, 1.6, 3.0)
    ob = mb.build(materials)
    triplanar(ob, 2.0)
    return ob


# ------------------------------------------------------------------ lights & world
def build_lights(brazier_pts, grace_pt):
    for i, (x, y, z) in enumerate(brazier_pts):
        ld = bpy.data.lights.new("BrazierLight_%02d" % i, "POINT")
        ld.energy = 90
        ld.color = (1.0, 0.55, 0.22)
        ld.shadow_soft_size = 0.35
        ob = bpy.data.objects.new("BrazierLight_%02d" % i, ld)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)
    gd = bpy.data.lights.new("GraceLight", "POINT")
    gd.energy = 140
    gd.color = (1.0, 0.78, 0.42)
    gd.shadow_soft_size = 0.5
    go = bpy.data.objects.new("GraceLight", gd)
    go.location = grace_pt
    bpy.context.scene.collection.objects.link(go)

    sd = bpy.data.lights.new("Sun", "SUN")
    sd.energy = 5.6
    sd.color = (1.0, 0.88, 0.72)
    sd.angle = math.radians(2.5)
    so = bpy.data.objects.new("Sun", sd)
    so.rotation_euler = (math.radians(58), 0, math.radians(128))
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
    cr.elements[0].color = (0.020, 0.023, 0.032, 1)
    cr.elements[1].position = 0.52
    cr.elements[1].color = (0.55, 0.50, 0.44, 1)
    e = cr.elements.new(0.40)
    e.color = (0.13, 0.14, 0.17, 1)
    e2 = cr.elements.new(0.60)
    e2.color = (0.30, 0.33, 0.40, 1)
    e3 = cr.elements.new(1.0)
    e3.color = (0.12, 0.15, 0.22, 1)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.4
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["Factor"].default_value = 0.22
    nt.links.new(ramp.outputs["Color"], mix.inputs[6])
    nt.links.new(noise.outputs["Fac"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.35
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_empties():
    defs = [
        ("SOCKET_NORTH", (0, HALF, 5.0), 0.0),
        ("SOCKET_SOUTH", (0, -HALF, 2.0), 0.0),
        ("SOCKET_EAST", (HALF, 0, 3.5), 90.0),
        ("SOCKET_WEST", (-HALF, 0, 3.5), 90.0),
        ("SPAWN_Player", (0, -55.0, 2.05), 0.0),
        ("SPAWN_Boss", (0, 0.0, MESA_TOP + 0.70), 0.0),
        ("SITE_OF_GRACE", (-8.0, 22.0, MESA_TOP + 0.1), 0.0),
        ("ARENA_CENTER", (0, 0, MESA_TOP + 0.6), 0.0),
    ]
    for name, loc, rz in defs:
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "ARROWS"
        e.empty_display_size = 1.6
        e.location = loc
        e.rotation_euler = (0, 0, math.radians(rz))
        bpy.context.scene.collection.objects.link(e)


# ------------------------------------------------------------------ main
def main():
    clear()
    materials, mdict = build_materials()

    terrain = build_terrain(materials)
    paving = build_paving(materials)
    roads = build_roads(materials)
    walls = build_walls(materials)
    gates = build_gatehouses(materials)
    bridge = build_bridge(materials)
    arena = build_arena(materials)
    rocks = build_rocks(materials)
    trees = build_trees(materials)
    graves = build_graves(materials)
    wood = build_props_wood(materials)
    braziers, blights = build_braziers(materials)
    grace, gpt = build_grace(materials)
    banners = build_banners(materials)
    ruins = build_ruins(materials)
    grass = build_grass(materials)

    # join arch-panel pieces into logical groups
    def join(objs, name):
        objs = [o for o in objs if o and o.name in bpy.data.objects]
        if not objs:
            return None
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = name
        ob.data.name = name + "_mesh"
        return ob

    bridge_all = join(bridge, "Bridge_South_Group")
    gates_all = join(gates, "Gatehouses")
    ruins_all = join(ruins, "Ruins")
    for ob in (terrain, paving, walls, bridge_all, gates_all, arena[0], arena[1], rocks,
               trees, graves, wood, braziers, grace, banners, ruins_all, grass, *roads):
        if ob is None:
            continue
        if not ob.data.uv_layers:
            triplanar(ob, 4.0)

    add_empties()
    build_lights(blights, gpt)

    tri_total = 0
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH":
            ob.data.calc_loop_triangles()
            tri_total += len(ob.data.loop_triangles)
    print("TOTAL_TRIS", tri_total)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("saved", BLEND_OUT)

    # ---------------- export glb
    bpy.ops.object.select_all(action="DESELECT")
    glb = os.path.join(OUT_DIR, "region01_ruined_citadel.glb")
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
