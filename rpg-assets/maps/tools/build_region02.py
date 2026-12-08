"""
region02_blighted_village  —  Elden-Ring-flavoured drowned medieval village tile.

120 x 120 m, built in Blender Z-up, exported glTF Y-up.

World axes while building (Blender):  +X = east, +Y = north, +Z = up.
glTF export maps  (x, y, z)_blender -> (x, z, -y)_gltf, so
  glTF +X = east, glTF +Z = south, glTF +Y = up.

Seam contract with region01 (placed at gltf offset (0, 0, +120) = blender (0, -120, 0)):
  the shared world-space border profile is
      y = 2.0 + 3.0 * smoothstep((60 - z_gltf) / 120)
  and every point of this tile sits at z_gltf >= 60, so the profile evaluates to 2.0 on
  all four borders of this tile.  final_h() therefore converges to 2.0 inside the 6 m apron.
"""
import bpy, bmesh, math, json, os, random
from mathutils import Vector, Matrix, Euler

ROOT = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(ROOT, "textures")
OUT_DIR = "/workspace/downloads/maps"
os.makedirs(OUT_DIR, exist_ok=True)
BLEND_OUT = os.path.join(ROOT, "region02.blend")

rng = random.Random(20417)

# ------------------------------------------------------------------ constants
TILE = 120.0
HALF = 60.0
BORDER_Y = 2.0          # world-space border profile value for this tile
WATER_Y = 1.86
ROAD_Y0 = 2.06          # ground(2.00) + 0.06


def ss01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------ terrain field
def undulation(x, y):
    return (0.10 * math.sin(x * 0.071 + 1.1) * math.cos(y * 0.053)
            + 0.06 * math.sin(x * 0.17 + 0.4) * math.sin(y * 0.13 + 0.7)
            + 0.03 * math.sin(x * 0.41 + 2.0) * math.cos(y * 0.33))


def mound(x, y, cx, cy, rx, ry, hadd, inner=0.62):
    e = math.hypot((x - cx) / rx, (y - cy) / ry)
    if e >= 1.0:
        return 0.0
    return hadd * (1.0 - ss01((e - inner) / (1.0 - inner)))


# shallow swamp basins: (cx, cy, rx, ry, dig depth)
POOLS = [
    (-42.0, 26.0, 15.0, 14.0, 0.30),
    (-47.0, 2.0, 13.5, 16.0, 0.32),
    (-38.0, -22.0, 14.0, 12.5, 0.29),
    (-28.0, 45.0, 10.5, 9.0, 0.26),
    (-13.0, 43.0, 8.5, 8.0, 0.28),
    (8.0, 40.0, 10.0, 9.0, 0.27),
    (33.0, -31.0, 15.0, 13.0, 0.30),
    (46.0, -7.0, 12.0, 14.0, 0.28),
    (24.0, -47.0, 12.0, 9.0, 0.24),
    (-20.0, -38.0, 9.0, 7.0, 0.22),
    (-36.0, 12.0, 9.5, 5.8, 0.58),     # channel under the broken wooden bridge
    (-5.0, -48.0, 8.0, 6.0, 0.20),
    (-46.0, 12.6, 4.6, 4.0, 0.62),      # millrace beside the mill
]


def pool_dig(x, y):
    d = 0.0
    for (cx, cy, rx, ry, dep) in POOLS:
        e = math.hypot((x - cx) / rx, (y - cy) / ry)
        if e >= 1.0:
            continue
        w = 1.0 - ss01((e - 0.55) / 0.45)
        d = max(d, w * dep)
    return d


# low rocky knolls (south-east outcrop field, west shelf)
KNOLLS = [
    (46.0, -46.0, 13.0, 0.85), (52.0, -26.0, 9.0, 0.55), (36.0, 46.0, 11.0, 0.65),
    (-54.0, -40.0, 10.0, 0.55), (-56.0, 36.0, 8.0, 0.45), (18.0, 46.0, 8.0, 0.35),
]


def knoll(x, y):
    h = 0.0
    for (cx, cy, r, hh) in KNOLLS:
        d = math.hypot(x - cx, y - cy)
        if d < r:
            h += hh * (1.0 - d / r) ** 2
    return h


def terrain_h(x, y):
    h = 2.0 + undulation(x, y)
    h += knoll(x, y)
    # village plateau, chapel knoll, graveyard rise
    h += mound(x, y, -1.0, 6.0, 26.0, 27.0, 0.42)
    h += mound(x, y, -25.0, 27.0, 13.0, 12.0, 0.55)
    h += mound(x, y, 28.0, 26.0, 12.0, 11.0, 0.40)
    h += mound(x, y, -50.0, 15.0, 8.0, 7.0, 0.35)        # mill island
    h -= pool_dig(x, y)
    # muddy hummocks so the marsh floor is not a smooth bowl
    if h < 2.05:
        h += 0.05 * math.sin(x * 0.37 + 1.3) * math.cos(y * 0.41)
    return h


ROADS = []          # filled by build_roads(); (pts with z, half width, blend)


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


def final_h(x, y):
    h = terrain_h(x, y)
    w, rh = road_override(x, y)
    if w > 0.001:
        h = lerp(h, rh - 0.06, w)
    d_edge = min(HALF - abs(x), HALF - abs(y))
    if d_edge < 6.0:
        w2 = ss01(1.0 - d_edge / 6.0)
        w2 = w2 * w2 * (3 - 2 * w2)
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


# ------------------------------------------------------------------ arch helpers
def arch_top(x, arch):
    cx, aw, spring, apex_extra = arch
    half = aw / 2.0
    if abs(x - cx) >= half:
        return None
    R = aw * 1.16
    delta = R - half
    c = cx + delta if x < cx else cx - delta
    d = abs(x - c)
    if d > R:
        return spring
    return spring + math.sqrt(max(0.0, R * R - d * d))


def arch_panel(name, w, h, arches, thick, mat_idx, materials, seg_per_m=4.0):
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


def arch_ring(mb, mat, arch, depth, thick, M, seg=14):
    cx, aw, spring, _ = arch
    half = aw / 2.0
    xs = [cx - half + aw * i / seg for i in range(seg + 1)]
    for i in range(seg):
        x0, x1 = xs[i], xs[i + 1]
        z0, z1 = arch_top(x0, arch), arch_top(x1, arch)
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


MAT_ORDER = ["moss_stone", "stone_dark", "cobble", "cliff_rock", "ground", "swamp_mud",
             "iron", "timber", "plaster", "shingle", "thatch", "gold_rune", "fire",
             "grass", "reed", "willow", "water", "banner", "bark", "ground_r1"]
MI = {n: i for i, n in enumerate(MAT_ORDER)}


def build_materials():
    m = {}
    m["moss_stone"] = make_material("R2_MossStone", "moss_stone_bc.jpg", "moss_stone_rough.jpg",
                                    "moss_stone_normal.jpg")
    m["stone_dark"] = make_material("R2_StoneDark", "stone_dark_bc.jpg", "stone_dark_rough.jpg",
                                    "stone_dark_normal.jpg")
    m["cobble"] = make_material("R2_Cobble", "cobble_bc.jpg", "cobble_rough.jpg", "cobble_normal.jpg")
    m["cliff_rock"] = make_material("R2_CliffRock", "cliff_rock_bc.jpg", "cliff_rock_rough.jpg",
                                    "cliff_rock_normal.jpg")
    m["ground"] = make_material("R2_MarshTurf", "marsh_ground_bc.jpg", "marsh_ground_rough.jpg",
                                "marsh_ground_normal.jpg")
    m["swamp_mud"] = make_material("R2_SwampMud", "swamp_mud_bc.jpg", "swamp_mud_rough.jpg",
                                   "swamp_mud_normal.jpg")
    m["iron"] = make_material("R2_Iron", "iron_bc.jpg", "iron_rough.jpg", "iron_normal.jpg",
                              metallic=0.72)
    m["timber"] = make_material("R2_Timber", "timber_bc.jpg", "timber_rough.jpg", "timber_normal.jpg")
    m["plaster"] = make_material("R2_Plaster", "plaster_bc.jpg", "plaster_rough.jpg",
                                 "plaster_normal.jpg")
    m["shingle"] = make_material("R2_Shingle", "shingle_bc.jpg", "shingle_rough.jpg",
                                 "shingle_normal.jpg")
    m["thatch"] = make_material("R2_Thatch", "thatch_bc.jpg", "thatch_rough.jpg", "thatch_normal.jpg")
    m["gold_rune"] = make_material("R2_GoldRune", "gold_rune_bc.jpg", "gold_rune_rough.jpg",
                                   "gold_rune_normal.jpg", emit_tex="gold_rune_emit.jpg",
                                   emit_strength=3.5)
    m["fire"] = make_simple("R2_Fire", (1.0, 0.32, 0.05, 1), 1.0, emit=(1.0, 0.44, 0.12, 1),
                            emit_strength=9.0)
    m["grass"] = make_alpha_material("R2_Tuft", "grass_tuft.png", 0.93)
    m["reed"] = make_alpha_material("R2_Reed", "reed.png", 0.94)
    m["willow"] = make_alpha_material("R2_Willow", "willow.png", 0.92)
    m["water"] = make_material("R2_Water", "water_bc.jpg", "water_rough.jpg", "water_normal.jpg",
                              normal_strength=1.15)
    m["banner"] = make_material("R2_Banner", "banner_bc.jpg", "banner_rough.jpg", "banner_normal.jpg")
    m["bark"] = make_material("R2_Bark", "bark_bc.jpg", "bark_rough.jpg", "bark_normal.jpg")
    m["ground_r1"] = make_material("R2_NorthField", "ground_bc.jpg", "ground_rough.jpg",
                                   "ground_normal.jpg")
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
            hc = 0.25 * (H[i][j] + H[i + 1][j] + H[i][j + 1] + H[i + 1][j + 1])
            dry = ss01((hc - 2.10) / 0.28)
            wet = 1.0 - ss01((hc - 1.92) / 0.10)
            faces.append((a, b, c, d))
            yn = -HALF + (j + 0.5) * step
            if sl > 0.42:
                mats.append(MI["cliff_rock"])
            elif yn > 46.0 and wet < 0.4:
                mats.append(MI["ground_r1"])       # blend into region01's south field
            elif wet > 0.55:
                mats.append(MI["swamp_mud"])
            elif dry > 0.35:
                mats.append(MI["ground"])
            else:
                mats.append(MI["swamp_mud"] if (i * 3 + j * 5) % 7 else MI["ground"])
    mb.v = verts
    mb.f = faces
    mb.m = mats
    mb.uv = [None] * len(verts)
    ob = mb.build(materials)
    triplanar(ob, 7.0)
    return ob


def build_water(materials):
    """flat water surface filling every hollow below WATER_Y"""
    mb = MB("Swamp_Water")
    N = 80
    step = TILE / N
    uvsc = 5.0
    for j in range(N):
        for i in range(N):
            x0, x1 = -HALF + i * step, -HALF + (i + 1) * step
            y0, y1 = -HALF + j * step, -HALF + (j + 1) * step
            hs = [final_h(x0, y0), final_h(x1, y0), final_h(x0, y1), final_h(x1, y1),
                  final_h((x0 + x1) / 2, (y0 + y1) / 2)]
            if min(hs) > WATER_Y - 0.01:
                continue
            if max(hs) < WATER_Y - 0.55:
                pass
            u0, u1 = x0 / uvsc, x1 / uvsc
            v0, v1 = y0 / uvsc, y1 / uvsc
            mb.add([(x0, y0, WATER_Y), (x1, y0, WATER_Y), (x1, y1, WATER_Y), (x0, y1, WATER_Y)],
                   [(0, 1, 2, 3)], MI["water"],
                   uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    return mb.build(materials)


# ------------------------------------------------------------------ roads
def road_z(pts2d, floor=2.02):
    zs = [max(terrain_h(x, y), floor) for (x, y) in pts2d]
    for _ in range(2):
        zs = [zs[0]] + [(zs[i - 1] + 2 * zs[i] + zs[i + 1]) / 4.0 for i in range(1, len(zs) - 1)] + [zs[-1]]
    out = []
    for (x, y), z in zip(pts2d, zs):
        if abs(abs(x) - HALF) < 1e-6 or abs(abs(y) - HALF) < 1e-6:
            z = BORDER_Y
        out.append((x, y, z))
    return out


MAIN_NS = [(0, 60), (0, 53), (-1.4, 45), (-4.0, 38), (-4.6, 31), (-2.6, 24), (0.4, 17),
           (1.6, 10), (1.0, 3), (-0.6, -4), (-2.2, -12), (-2.8, -20), (-1.6, -30),
           (-0.4, -40), (0.2, -50), (0, -60)]
MAIN_EW = [(-60, 0), (-50, 1.5), (-40, 2.0), (-30, 2.2), (-20, 1.6), (-10, 1.0), (0, 1.6),
           (10, 1.2), (20, 0.6), (30, 0.0), (42, -1.5), (52, -1.0), (60, 0)]
TRAIL_E = [(-15.5, 8.6), (-19.0, 9.6), (-22.5, 10.2), (-26.0, 10.8), (-30.5, 11.4)]
TRAIL_W = [(-41.8, 12.2), (-45.0, 12.8), (-48.0, 13.6), (-50.5, 14.4)]


def add_roads():
    ROADS.clear()
    ROADS.append(dict(name="main_ns", pts=road_z(MAIN_NS), w=3.0, blend=4.3,
                      mat=MI["cobble"], off=0.06))
    ROADS.append(dict(name="main_ew", pts=road_z(MAIN_EW), w=3.0, blend=4.3,
                      mat=MI["cobble"], off=0.06))
    ROADS.append(dict(name="trail_e", pts=road_z(TRAIL_E, floor=2.02), w=1.4, blend=2.6,
                      mat=MI["swamp_mud"], off=0.04))
    ROADS.append(dict(name="trail_w", pts=road_z(TRAIL_W, floor=2.02), w=1.4, blend=2.6,
                      mat=MI["swamp_mud"], off=0.04))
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
    left, right, centre = [], [], []
    for i, (x, y, z) in enumerate(dense):
        if i == 0:
            dx, dy = dense[1][0] - x, dense[1][1] - y
        elif i == len(dense) - 1:
            dx, dy = x - dense[-2][0], y - dense[-2][1]
        else:
            dx, dy = dense[i + 1][0] - dense[i - 1][0], dense[i + 1][1] - dense[i - 1][1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        centre.append((x, y, z, nx, ny))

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
        if kerb:
            # low stone kerb on both shoulders of the causeway
            for side, arr in ((1, left), (-1, right)):
                c0 = arr[i]
                c1 = arr[i + 1]
                mx, my = (c0[0] + c1[0]) / 2, (c0[1] + c1[1]) / 2
                if max(abs(mx), abs(my)) > HALF - 1.1:
                    continue        # keep the seam apron clear of props
                ang = math.atan2(c1[1] - c0[1], c1[0] - c0[0])
                box(mb, mat, (seg + 0.1, 0.38, 0.30),
                    mat_trans((mx, my, c0[2] + z_off - 0.02), (0, 0, ang)))
    ob = mb.build(materials)
    if not ob.data.uv_layers:
        triplanar(ob, tex_scale)
    return ob


def build_roads(materials):
    obs = []
    for r in ROADS:
        kerb = r["name"] in ("main_ns", "main_ew")
        obs.append(road_ribbon(materials, r["pts"], "Road_" + r["name"], half_w=r["w"],
                               z_off=r["off"], mat=r["mat"], kerb=kerb))
    return obs


# ------------------------------------------------------------------ half-timbered walls
def subtract_rects(W, H, openings):
    xs = sorted({-W / 2, W / 2} | {o[0] for o in openings} | {o[1] for o in openings})
    out = []
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        if xb - xa < 1e-6:
            continue
        xm = (xa + xb) / 2
        segs = [(-0.6, H)]
        for (ox0, ox1, oz0, oz1) in openings:
            if ox0 <= xm <= ox1:
                new = []
                for (a, b) in segs:
                    if oz1 <= a or oz0 >= b:
                        new.append((a, b))
                        continue
                    if oz0 > a:
                        new.append((a, oz0))
                    if oz1 < b:
                        new.append((oz1, b))
                segs = new
        for (a, b) in segs:
            if b - a > 1e-3:
                out.append((xa, xb, a, b))
    return out


def wall_panel(mb, x0, x1, z0, z1, thick, M, mat):
    box(mb, mat, (x1 - x0, thick, z1 - z0), M @ Matrix.Translation(((x0 + x1) / 2, 0, (z0 + z1) / 2)))


def half_timber_wall(mb, W, H, thick, openings, M, seed, bay=1.55, braces=0.55,
                     timber=MI["timber"], plaster=MI["plaster"], broken_top=None):
    rr = random.Random(seed)
    for (x0, x1, z0, z1) in subtract_rects(W, H, openings):
        wall_panel(mb, x0, x1, z0, z1, thick * 0.70, M, plaster)
    posts = {-W / 2, W / 2}
    for o in openings:
        posts.add(o[0])
        posts.add(o[1])
    n = max(1, int(round(W / bay)))
    for i in range(1, n):
        posts.add(-W / 2 + W * i / n)
    posts = sorted(posts)
    for x in posts:
        box(mb, timber, (0.17, thick + 0.05, H + 0.06), M @ Matrix.Translation((x, 0, H / 2)))
    box(mb, timber, (W + 0.14, thick + 0.07, 0.19), M @ Matrix.Translation((0, 0, H - 0.09)))
    box(mb, timber, (W + 0.10, thick + 0.05, 0.15), M @ Matrix.Translation((0, 0, 0.10)))
    box(mb, timber, (W + 0.06, thick + 0.04, 0.12), M @ Matrix.Translation((0, 0, H * 0.52)))
    for (x0, x1, z0, z1) in openings:
        cx = (x0 + x1) / 2
        box(mb, timber, (x1 - x0 + 0.26, thick + 0.05, 0.15), M @ Matrix.Translation((cx, 0, z1 + 0.07)))
        if z0 > 0.25:
            box(mb, timber, (x1 - x0 + 0.24, thick + 0.05, 0.13), M @ Matrix.Translation((cx, 0, z0 - 0.06)))
    for i in range(len(posts) - 1):
        xa, xb = posts[i], posts[i + 1]
        w = xb - xa
        if w < 1.0:
            continue
        if rr.random() > braces:
            continue
        top = H * 0.50
        bot = 0.16
        x0 = xa + 0.10
        x1 = xb - 0.10
        L = math.hypot(x1 - x0, top - bot)
        ang = math.atan2(top - bot, x1 - x0) * (1 if rr.random() < 0.5 else -1)
        box(mb, timber, (L, 0.12, 0.14),
            M @ mat_trans(((x0 + x1) / 2, 0, (top + bot) / 2), (0, ang, 0)))


def gable(mb, x, y_half, H, ridge_z, thick, mat, M):
    vs = [(x - thick / 2, -y_half, H), (x - thick / 2, y_half, H), (x - thick / 2, 0, ridge_z),
          (x + thick / 2, -y_half, H), (x + thick / 2, y_half, H), (x + thick / 2, 0, ridge_z)]
    fs = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    mb.add(vs, fs, mat, M)


def gable_roof(mb, W, D, H, rise, M, seed, mat_roof, broken=0.0, eave=0.5, rafters=True):
    rr = random.Random(seed)
    ridge_z = H + rise
    y_eave = D / 2 + eave
    z_eave = H - 0.12
    cols = max(3, int(round(W / 1.15)))
    rows = 4
    holes = []
    if broken > 0.01:
        for _ in range(1 + int(broken * 2.2)):
            holes.append((rr.random(), 0.25 + rr.random() * 0.65, 0.12 + rr.random() * 0.20))
    for sy in (1, -1):
        for j in range(rows):
            t0, t1 = j / rows, (j + 1) / rows
            ya, yb = sy * y_eave * t0, sy * y_eave * t1
            za = lerp(ridge_z, z_eave, t0)
            zb = lerp(ridge_z, z_eave, t1)
            for i in range(cols):
                x0 = -W / 2 + W * i / cols
                x1 = -W / 2 + W * (i + 1) / cols
                if holes:
                    cu = (i + 0.5) / cols
                    cv = (j + 0.5) / rows
                    skip = False
                    for (hx, hy, hr) in holes:
                        if ((cu - hx) ** 2 * 0.9 + (cv - hy) ** 2) < hr * hr:
                            skip = True
                            break
                    if skip and rr.random() < 0.85:
                        continue
                quad = [(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)]
                sl = math.hypot(y_eave / rows, (ridge_z - z_eave) / rows)
                uv = [(x0 / 1.6, j * sl / 1.6), (x1 / 1.6, j * sl / 1.6),
                      (x1 / 1.6, (j + 1) * sl / 1.6), (x0 / 1.6, (j + 1) * sl / 1.6)]
                mb.add(quad, [(0, 1, 2, 3)], mat_roof, M, uvs=uv)
    # ridge beam + purlins
    box(mb, MI["timber"], (W + 0.3, 0.22, 0.24), M @ Matrix.Translation((0, 0, ridge_z + 0.02)))
    for sy in (1, -1):
        box(mb, MI["timber"], (W + 0.2, 0.18, 0.20),
            M @ Matrix.Translation((0, sy * y_eave * 0.55, lerp(ridge_z, z_eave, 0.55) - 0.10)))
    if rafters:
        nr = max(3, int(round(W / 1.5)))
        for k in range(nr + 1):
            x = -W / 2 + W * k / nr
            for sy in (1, -1):
                L = math.hypot(y_eave, ridge_z - z_eave)
                ang = sy * math.atan2(ridge_z - z_eave, y_eave)
                box(mb, MI["timber"], (0.10, L, 0.12),
                    M @ mat_trans((x, sy * y_eave / 2, (ridge_z + z_eave) / 2 - 0.10), (ang, 0, 0)))
    # barge boards along the gable edges
    for sx in (-1, 1):
        for sy in (1, -1):
            L = math.hypot(y_eave, ridge_z - z_eave)
            ang = sy * math.atan2(ridge_z - z_eave, y_eave)
            box(mb, MI["timber"], (0.16, L, 0.10),
                M @ mat_trans((sx * (W / 2 + 0.05), sy * y_eave / 2, (ridge_z + z_eave) / 2 + 0.04),
                              (ang, 0, 0)))


def window_frame(mb, x0, x1, z0, z1, thick, M, shutter_seed=None):
    w = x1 - x0
    box(mb, MI["timber"], (w + 0.16, thick + 0.10, 0.10), M @ Matrix.Translation(((x0 + x1) / 2, 0, z1 + 0.05)))
    box(mb, MI["timber"], (w + 0.14, thick + 0.10, 0.10), M @ Matrix.Translation(((x0 + x1) / 2, 0, z0 - 0.04)))
    for x in (x0 - 0.04, x1 + 0.04):
        box(mb, MI["timber"], (0.09, thick + 0.10, z1 - z0), M @ Matrix.Translation((x, 0, (z0 + z1) / 2)))
    if shutter_seed is not None:
        rr = random.Random(shutter_seed)
        if rr.random() < 0.75:
            side = -1 if rr.random() < 0.5 else 1
            ang = rr.uniform(0.5, 1.25) * (1 if rr.random() < 0.5 else -1)
            box(mb, MI["timber"], (w * 0.92, 0.07, (z1 - z0) * 0.96),
                M @ mat_trans((x0 if side < 0 else x1, thick * 0.75, (z0 + z1) / 2),
                              (0, 0, ang * side)))


# ------------------------------------------------------------------ cottage
def cottage(mb, cx, cy, rot, W, D, H, seed, roof_mat=MI["shingle"], broken=0.0,
            two_storey=False, burned=False, collapse=0.0, door_side=-1):
    rr = random.Random(seed)
    z0 = final_h(cx, cy)
    M = mat_trans((cx, cy, z0), (0, 0, rot))
    # stone plinth
    box(mb, MI["moss_stone"], (W + 0.7, D + 0.7, 1.2), M @ Matrix.Translation((0, 0, -0.35)))
    # beaten earth / cobble floor
    box(mb, MI["cobble"], (W - 0.1, D - 0.1, 0.1), M @ Matrix.Translation((0, 0, 0.22)))
    th = 0.24
    door_w, door_h = 1.15, 2.05
    # ---- long walls (local x along the ridge, y = +-D/2)
    for sy in (1, -1):
        openings = []
        if sy == door_side:
            openings.append((-W / 2 + 1.4, -W / 2 + 1.4 + door_w, 0.0, door_h))
        # windows
        nwin = max(1, int((W - 1.2) / 2.6))
        for k in range(nwin):
            wx = -W / 2 + 1.9 + k * 2.7
            if sy == door_side and abs(wx - (-W / 2 + 1.4 + door_w / 2)) < 1.3:
                wx += 1.5
            if wx + 0.55 > W / 2 - 0.5:
                continue
            wz = 1.45 if not two_storey else 1.35
            openings.append((wx - 0.45, wx + 0.45, wz, wz + 0.72))
        if two_storey:
            for k in range(2):
                wx = -W / 4 + k * (W / 2)
                openings.append((wx - 0.42, wx + 0.42, 3.55, 4.25))
        if collapse > 0.4:
            openings.append((W / 2 - 2.4, W / 2 - 0.2, 2.6, H + 1.0))
        wallM = M @ Matrix.Translation((0, sy * D / 2, 0.22))
        half_timber_wall(mb, W, H, th, openings, wallM, seed + int(sy * 7))
        for (x0, x1, zz0, zz1) in openings:
            if zz1 <= H * 0.97 and (zz1 - zz0) < 1.3 and zz0 > 0.8:
                window_frame(mb, x0, x1, zz0, zz1, th, wallM, shutter_seed=seed + int(x0 * 5))
    # ---- gable walls
    for sx in (1, -1):
        openings = []
        if not two_storey:
            openings.append((-0.42, 0.42, 1.5, 2.22))
        wallM = M @ Matrix.Translation((sx * W / 2, 0, 0.22)) @ mat_trans((0, 0, 0), (0, 0, math.pi / 2))
        half_timber_wall(mb, D, H, th, openings, wallM, seed + int(sx * 13))
        gable(mb, sx * W / 2, D / 2, 0.22 + H, 0.22 + H + H * 0.62, th, MI["plaster"], M)
        # king post + barge
        box(mb, MI["timber"], (0.16, 0.16, H * 0.62), M @ Matrix.Translation((sx * W / 2, 0, 0.22 + H + H * 0.31)))
    # ---- upper floor slab
    if two_storey:
        box(mb, MI["timber"], (W - 0.2, D - 0.2, 0.22), M @ Matrix.Translation((0, 0, 3.35)))
        box(mb, MI["timber"], (W + 0.05, D + 0.05, 0.14), M @ Matrix.Translation((0, 0, 3.20)))
    # ---- door leaf
    if door_side in (1, -1):
        dx = -W / 2 + 1.4 + door_w / 2
        ang = rr.uniform(0.6, 1.3)
        box(mb, MI["timber"], (door_w * 0.95, 0.09, door_h * 0.94),
            M @ mat_trans((dx, door_side * (D / 2 + 0.12), 0.22 + door_h / 2), (0, 0, ang)))
    # ---- chimney
    chx = W / 2 - 0.95
    chh = 0.22 + H + H * 0.62 + 0.9 + rr.uniform(-0.2, 0.35)
    box(mb, MI["moss_stone"], (0.95, 0.95, chh), M @ Matrix.Translation((chx, D / 4, chh / 2 - 0.5)))
    box(mb, MI["stone_dark"], (1.15, 1.15, 0.22), M @ Matrix.Translation((chx, D / 4, chh - 0.45)))
    # ---- roof
    gable_roof(mb, W, D, 0.22 + H, H * 0.62, M, seed + 3, roof_mat, broken=broken)
    # ---- interior debris
    for k in range(6):
        boulder(mb, MI["cliff_rock"],
                (cx + rr.uniform(-W / 2 + 0.6, W / 2 - 0.6), cy + rr.uniform(-D / 2 + 0.6, D / 2 - 0.6),
                 z0 + 0.3), rr.uniform(0.12, 0.32), seed * 7 + k)
    # collapsed timber leaning in the doorway
    if collapse > 0.3:
        box(mb, MI["timber"], (0.22, 0.22, 3.6),
            M @ mat_trans((-W / 4, 0, 1.0), (0.9, 0.2, 0.4)))
    if burned:
        for k in range(5):
            box(mb, MI["timber"], (0.16, 0.16, rr.uniform(1.2, 2.6)),
                M @ mat_trans((rr.uniform(-W / 2, W / 2), rr.uniform(-D / 2, D / 2), 0.4),
                              (rr.uniform(-0.4, 0.4), rr.uniform(-0.4, 0.4), rr.uniform(0, 3))))


# ------------------------------------------------------------------ village square
def build_square(materials):
    mb = MB("Village_Square")
    cx, cy, R = 1.2, 2.0, 8.6
    seg = 30
    rings = 6
    z = final_h(cx, cy) + 0.03
    for k in range(seg):
        a0 = k * math.tau / seg
        a1 = (k + 1) * math.tau / seg
        for j in range(rings):
            r0 = R * j / rings
            r1 = R * (j + 1) / rings
            quad = [(cx + math.cos(a0) * r0, cy + math.sin(a0) * r0, z),
                    (cx + math.cos(a1) * r0, cy + math.sin(a1) * r0, z),
                    (cx + math.cos(a1) * r1, cy + math.sin(a1) * r1, z),
                    (cx + math.cos(a0) * r1, cy + math.sin(a0) * r1, z)]
            mb.add(quad, [(0, 1, 2, 3)], MI["cobble"])
    ob = mb.build(materials)
    triplanar(ob, 2.4)
    return ob


def build_well(mb, x, y, seed=5):
    z = final_h(x, y)
    rr = random.Random(seed)
    seg = 14
    for k in range(seg):
        a = k * math.tau / seg
        hh = rr.uniform(0.72, 0.92)
        box(mb, MI["moss_stone"], (0.46, 0.36, hh),
            mat_trans((x + math.cos(a) * 1.05, y + math.sin(a) * 1.05, z + hh / 2 - 0.18),
                      (0, 0, a + math.pi / 2)))
    cyl(mb, MI["stone_dark"], 0.80, 0.80, 0.20, seg, mat_trans((x, y, z - 0.42)))
    mb.add([(x - 0.72, y - 0.72, z + 0.34), (x + 0.72, y - 0.72, z + 0.34),
            (x + 0.72, y + 0.72, z + 0.34), (x - 0.72, y + 0.72, z + 0.34)],
           [(0, 1, 2, 3)], MI["water"])
    # timber frame + roof
    for sx in (-1, 1):
        box(mb, MI["timber"], (0.16, 0.16, 2.0), mat_trans((x + sx * 0.95, y, z + 0.75)))
        box(mb, MI["timber"], (0.12, 0.14, 0.9),
            mat_trans((x + sx * 0.78, y, z + 1.75), (0, sx * 0.35, 0)))
    box(mb, MI["timber"], (2.4, 0.18, 0.18), mat_trans((x, y, z + 1.95)))
    # little shingled roof over the well
    for sy in (1, -1):
        mb.add([(x - 1.3, y + sy * 0.05, z + 2.28), (x + 1.3, y + sy * 0.05, z + 2.28),
                (x + 1.3, y + sy * 0.95, z + 1.92), (x - 1.3, y + sy * 0.95, z + 1.92)],
               [(0, 1, 2, 3)] if sy > 0 else [(3, 2, 1, 0)], MI["shingle"],
               uvs=[(0, 0), (1.7, 0), (1.7, 0.6), (0, 0.6)])
    # windlass + rope + bucket
    cyl(mb, MI["timber"], 0.10, 0.10, 1.9, 8, mat_trans((x, y, z + 1.62), (0, math.pi / 2, 0)))
    cyl(mb, MI["iron"], 0.035, 0.035, 1.35, 6, mat_trans((x, y, z + 0.55)))
    cyl(mb, MI["timber"], 0.19, 0.15, 0.26, 10, mat_trans((x, y, z + 0.42)))


def build_signpost(mb, x, y):
    z = final_h(x, y)
    box(mb, MI["timber"], (0.16, 0.16, 2.7), mat_trans((x, y, z + 1.35), (0.03, 0.02, 0)))
    box(mb, MI["timber"], (1.05, 0.09, 0.24), mat_trans((x + 0.5, y, z + 2.3), (0, 0, 0.10)))
    box(mb, MI["timber"], (0.95, 0.09, 0.22), mat_trans((x - 0.45, y + 0.05, z + 1.95), (0, 0, -0.22)))
    box(mb, MI["timber"], (0.85, 0.09, 0.20), mat_trans((x + 0.4, y + 0.04, z + 1.6), (0, 0, 2.7)))


def build_cart(mb, x, y, rot, seed, sunk=False):
    rr = random.Random(seed)
    z = final_h(x, y)
    M = mat_trans((x, y, z), (0, 0, rot))
    # bed
    box(mb, MI["timber"], (3.6, 1.8, 0.16), M @ Matrix.Translation((0, 0, 0.78)))
    for sy in (-1, 1):
        box(mb, MI["timber"], (3.5, 0.1, 0.55), M @ Matrix.Translation((0, sy * 0.86, 1.02)))
    box(mb, MI["timber"], (0.1, 1.7, 0.5), M @ Matrix.Translation((1.75, 0, 1.0)))
    # wheels: one upright, one leaning, one missing
    for i, (wx, wy, up) in enumerate(((1.15, 1.0, True), (1.15, -1.0, False), (-1.15, 0.95, False))):
        if i == 1:
            continue
        Mp = M @ mat_trans((wx, wy, 0.62 if up else 0.30), (math.pi / 2 if up else 1.35, 0.5, 0))
        cyl(mb, MI["timber"], 0.62, 0.62, 0.12, 14, Mp)
        cyl(mb, MI["iron"], 0.66, 0.66, 0.05, 14, Mp @ Matrix.Translation((0, 0, 0.05)))
        for k in range(6):
            a = k * math.pi / 3
            box(mb, MI["timber"], (0.07, 1.16, 0.07),
                Mp @ mat_trans((0, 0, 0), (0, 0, a)))
        cyl(mb, MI["iron"], 0.10, 0.10, 0.22, 8, Mp @ Matrix.Translation((0, 0, 0.06)))
    # shafts
    for sy in (-1, 1):
        box(mb, MI["timber"], (2.3, 0.10, 0.10), M @ mat_trans((-2.5, sy * 0.55, 0.72), (0, 0.12, 0.05)))
    # crate + sack on the bed
    box(mb, MI["timber"], (0.7, 0.7, 0.6), M @ Matrix.Translation((-0.6, 0.1, 1.15)))
    if sunk:
        cyl(mb, MI["water"], 1.6, 1.6, 0.02, 14, mat_trans((x + 1.0, y - 0.8, WATER_Y)))


def build_fence(mb, pts, seed, height=1.05, broken=0.12, rails=3):
    rr = random.Random(seed)
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        L = math.hypot(bx - ax, by - ay)
        n = max(1, int(L / 2.2))
        for k in range(n):
            t = k / n
            px, py = lerp(ax, bx, t), lerp(ay, by, t)
            if rr.random() < broken:
                continue
            z = final_h(px, py)
            tilt = rr.uniform(-0.12, 0.12)
            box(mb, MI["timber"], (0.13, 0.13, height + 0.25),
                mat_trans((px, py, z + height / 2 - 0.1), (tilt, tilt * 0.6, 0)))
        for r in range(rails):
            if rr.random() < broken * 1.4:
                continue
            ang = math.atan2(by - ay, bx - ax)
            mx, my = (ax + bx) / 2, (ay + by) / 2
            z = final_h(mx, my) + 0.30 + r * 0.30
            box(mb, MI["timber"], (L, 0.09, 0.14),
                mat_trans((mx, my, z), (0, 0, ang)))


# ------------------------------------------------------------------ graveyard
def build_graveyard(materials, mb):
    cx, cy = 28.0, 26.0
    rr = random.Random(335)
    # iron fence with gate gap on the south side
    def fence_side(x0, y0, x1, y1, gate=None):
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(L / 2.3))
        ang = math.atan2(y1 - y0, x1 - x0)
        for k in range(n):
            t = k / n
            x, y = lerp(x0, x1, t), lerp(y0, y1, t)
            if gate and gate[0] <= t <= gate[1]:
                continue
            if rr.random() < 0.10:
                continue
            z = final_h(x, y)
            box(mb, MI["iron"], (0.09, 0.09, 1.55), mat_trans((x, y, z + 0.72), (rr.uniform(-0.06, 0.06), 0, 0)))
            cyl(mb, MI["iron"], 0.075, 0.01, 0.24, 6, mat_trans((x, y, z + 1.50)))
            if k % 3 == 0:
                box(mb, MI["iron"], (0.13, 0.13, 0.16), mat_trans((x, y, z + 1.44)))
        for r in (0.55, 1.15):
            if gate:
                for seg in ((0.0, gate[0]), (gate[1], 1.0)):
                    mx = lerp(x0, x1, (seg[0] + seg[1]) / 2)
                    my = lerp(y0, y1, (seg[0] + seg[1]) / 2)
                    z = final_h(mx, my)
                    box(mb, MI["iron"], (L * (seg[1] - seg[0]), 0.06, 0.07),
                        mat_trans((mx, my, z + r), (0, 0, ang)))
            else:
                mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                z = final_h(mx, my)
                box(mb, MI["iron"], (L, 0.06, 0.07), mat_trans((mx, my, z + r), (0, 0, ang)))

    fence_side(cx - 9, cy - 7.5, cx + 9, cy - 7.5, gate=(0.42, 0.58))
    fence_side(cx + 9, cy - 7.5, cx + 9, cy + 7.5)
    fence_side(cx + 9, cy + 7.5, cx - 9, cy + 7.5)
    fence_side(cx - 9, cy + 7.5, cx - 9, cy - 7.5)
    # headstones inside
    spots = []
    for i in range(5):
        for j in range(4):
            spots.append((cx - 6.4 + i * 3.2 + rr.uniform(-0.35, 0.35),
                          cy - 5.2 + j * 3.0 + rr.uniform(-0.35, 0.35)))
    rr.shuffle(spots)
    for idx, (x, y) in enumerate(spots[:15]):
        z = final_h(x, y)
        w = rr.uniform(0.52, 0.86)
        h = rr.uniform(0.65, 1.35)
        t = rr.uniform(0.14, 0.22)
        tilt = rr.uniform(-0.20, 0.20)
        rot = rr.uniform(0, math.pi)
        if idx % 6 == 0:
            h *= 0.45
            w *= 1.25
        poly = [(-w / 2, 0), (w / 2, 0), (w / 2, h * 0.72), (0, h), (-w / 2, h * 0.72)]
        prism(mb, MI["moss_stone"], poly, -0.25, t, mat_trans((x, y, z), (tilt, rr.uniform(-0.15, 0.15), rot)))
        if idx % 5 == 2:
            box(mb, MI["moss_stone"], (w + 0.12, t + 0.06, 0.12),
                mat_trans((x, y, z + 0.02), (0, 0, rot)))
    # two stone sarcophagi
    for (x, y, ang) in ((cx - 5.0, cy + 6.0, 0.10), (cx + 5.6, cy - 4.4, -0.35)):
        z = final_h(x, y)
        box(mb, MI["moss_stone"], (2.5, 1.15, 0.78), mat_trans((x, y, z + 0.3), (0, 0.03, ang)))
        box(mb, MI["stone_dark"], (2.7, 1.3, 0.16), mat_trans((x, y, z + 0.74), (0.04, 0.05, ang)))
        box(mb, MI["moss_stone"], (2.2, 0.9, 0.10), mat_trans((x + 0.9, y + 0.7, z + 0.55), (0.1, 0.2, ang)))
    # stone cross monument
    x, y = cx + 0.4, cy + 1.0
    z = final_h(x, y)
    box(mb, MI["stone_dark"], (1.5, 1.5, 0.55), mat_trans((x, y, z + 0.22)))
    box(mb, MI["moss_stone"], (0.42, 0.42, 2.4), mat_trans((x, y, z + 1.45), (0.03, 0, 0.2)))
    box(mb, MI["moss_stone"], (1.5, 0.34, 0.38), mat_trans((x, y, z + 2.05), (0, 0, 0.2)))
    # small mausoleum
    mx, my = cx + 12.5, cy + 5.0
    mz = final_h(mx, my)
    ob = arch_panel("Mausoleum_Front", 5.4, 4.6, [(-1.6, 2.0, 2.1, 0), (1.6, 2.0, 2.1, 0)],
                    0.9, MI["moss_stone"], materials)
    ob.location = (mx, my - 3.2, mz)
    ob.rotation_euler = (0, 0, 0)
    box(mb, MI["moss_stone"], (5.6, 0.9, 4.7), mat_trans((mx, my + 3.3, mz + 2.35)))
    for sx in (-1, 1):
        box(mb, MI["moss_stone"], (0.9, 6.6, 4.7), mat_trans((mx + sx * 2.4, my, mz + 2.35)))
    # broken gable roof over the mausoleum
    for sy in (-1, 1):
        quad = [(mx - 3.0, my + sy * 3.4, mz + 4.6), (mx + 3.0, my + sy * 3.4, mz + 4.6),
                (mx + 3.0, my + sy * 0.1, mz + 6.1), (mx - 3.0, my + sy * 0.1, mz + 6.1)]
        mb.add(quad, [(0, 1, 2, 3)] if sy > 0 else [(3, 2, 1, 0)], MI["shingle"],
               uvs=[(0, 0), (3.7, 0), (3.7, 2.0), (0, 2.0)])
    for k in range(6):
        boulder(mb, MI["cliff_rock"], (mx + rr.uniform(-3, 3), my + rr.uniform(-4, 4), mz + 0.2),
                rr.uniform(0.2, 0.5), 900 + k)
    return ob


# ------------------------------------------------------------------ chapel
def build_chapel(materials, mb, objs):
    cx, cy = -25.0, 27.0
    z = final_h(cx, cy)
    W, D, H = 15.0, 8.4, 6.3
    # nave side walls with pointed arch windows
    for sy in (1, -1):
        o = arch_panel("Chapel_Side_%d" % (sy + 2), W, H * 0.94,
                       [(-4.6, 2.1, 3.3, 0), (-1.5, 2.1, 3.9, 0), (1.6, 2.1, 3.6, 0), (4.7, 2.1, 2.4, 0)],
                       0.9, MI["moss_stone"], materials, seg_per_m=3.0)
        o.location = (cx, cy + sy * D / 2, z)
        if sy < 0:
            o.rotation_euler = (0, 0, math.pi)
        objs.append(o)
    # west gable wall with the door
    o = arch_panel("Chapel_West", D, H * 1.02, [(0.0, 2.9, 2.5, 0)], 1.0, MI["moss_stone"], materials)
    o.location = (cx - W / 2, cy, z)
    o.rotation_euler = (0, 0, math.pi / 2)
    objs.append(o)
    gable(mb, -W / 2, D / 2, H * 1.02, H * 1.02 + 2.6, 1.0, MI["moss_stone"],
          mat_trans((cx, cy, z)))
    # east end - collapsed stub
    poly = [(-D / 2, 0), (D / 2, 0), (D / 2, H * 0.46), (1.4, H * 0.30), (-0.9, H * 0.66), (-D / 2, H * 0.34)]
    prism(mb, MI["moss_stone"], poly, 0.0, 1.0, mat_trans((cx + W / 2, cy, z)))
    # roof: only a few trusses survive
    rr = random.Random(6161)
    for k in range(4):
        x = cx - W / 2 + 2.4 + k * 3.4
        box(mb, MI["timber"], (0.18, D - 0.4, 0.20), mat_trans((x, cy, z + H + 0.1), (0, 0, 0)))
        for sy in (1, -1):
            box(mb, MI["timber"], (0.16, math.hypot(D / 2, 2.6), 0.16),
                mat_trans((x, cy + sy * D / 4, z + H + 1.3), (sy * math.atan2(2.6, D / 2), 0, 0)))
    for k in range(3):
        mb.add([(cx - W / 2 + 1.0 + k * 4.6, cy - D / 2, z + H + 0.2),
                (cx - W / 2 + 1.0 + k * 4.6, cy + D / 2, z + H + 0.2),
                (cx - W / 2 + 1.0 + k * 4.6, cy + D / 2, z + H + 0.3),
                (cx - W / 2 + 1.0 + k * 4.6, cy - D / 2, z + H + 0.3)],
               [(0, 1, 2, 3)], MI["timber"])
    # altar + rubble + grace pedestal
    ax, ay = cx + 3.4, cy
    box(mb, MI["stone_dark"], (2.6, 1.5, 1.0), mat_trans((ax, ay, z + 0.45)))
    box(mb, MI["moss_stone"], (2.9, 1.75, 0.18), mat_trans((ax, ay, z + 0.98)))
    for k in range(16):
        boulder(mb, MI["cliff_rock"], (cx + rr.uniform(-6.5, 6.5), cy + rr.uniform(-3.4, 3.4),
                                       z + rr.uniform(0, 0.3)), rr.uniform(0.18, 0.55), 6100 + k)
    box(mb, MI["timber"], (6.2, 0.28, 0.28), mat_trans((cx - 1.5, cy + 1.6, z + 0.9), (0.1, 0.22, 0.7)))
    # ---- bell tower at the west end
    tx, ty = cx - W / 2 - 2.6, cy
    T = 4.8
    tw = 13.2
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(mb, MI["moss_stone"], (1.1, 1.1, tw), mat_trans((tx + sx * (T / 2 - 0.4), ty + sy * (T / 2 - 0.4), z + tw / 2 - 0.4)))
    # walls with slit windows and a broken crown
    hh = tw - 0.4
    for i in range(6):
        pass
    # tower skin as four panels of masonry with corner pillars
    for sx, sy, ang in ((-1, 0, math.pi / 2), (1, 0, math.pi / 2), (0, -1, 0), (0, 1, 0)):
        if sx:
            px, py = tx + sx * T / 2, ty
        else:
            px, py = tx, ty + sy * T / 2
        wall_h = hh if not (sy == 1) else hh * 0.55
        box(mb, MI["moss_stone"], (T, 0.55, wall_h),
            mat_trans((px, py, z + wall_h / 2), (0, 0, ang)))
        for k in range(2):
            box(mb, MI["stone_dark"], (0.42, 0.30, 1.35),
                mat_trans((px + (0.0 if not sx else 0.0), py, z + 3.4 + k * 3.6), (0, 0, ang)))
    # jagged broken top
    for k in range(10):
        a = k * math.tau / 10
        hgt = hh * (0.62 + 0.30 * abs(math.sin(k * 1.7)))
        box(mb, MI["moss_stone"], (1.5, 0.55, 0.9),
            mat_trans((tx + math.cos(a) * (T / 2 - 0.1), ty + math.sin(a) * (T / 2 - 0.1), z + hgt),
                      (0, 0, a + math.pi / 2)))
    # bell yoke + bell
    box(mb, MI["timber"], (0.3, T - 1.0, 0.3), mat_trans((tx, ty, z + 8.4)))
    cyl(mb, MI["stone_dark"], 0.55, 0.92, 1.25, 14,
        mat_trans((tx, ty, z + 7.1)), jag=[1.0] * 14)
    cyl(mb, MI["iron"], 0.16, 0.16, 0.30, 8, mat_trans((tx, ty, z + 6.9)))
    # cracked bell lying in the nave
    cyl(mb, MI["stone_dark"], 0.9, 0.62, 0.9, 14, mat_trans((cx - 4.5, cy - 2.4, z + 0.42), (0.5, 0.2, 0.0)))
    return (tx, ty)


# ------------------------------------------------------------------ swamp props
def build_broken_bridge(mb, x0, x1, ycen, seed=71):
    rr = random.Random(seed)
    deck_y = 2.62
    # stone abutments + steps down to the trail
    for ax, sgn in ((x0 - 0.9, 1), (x1 + 0.9, -1)):
        box(mb, MI["moss_stone"], (2.0, 5.6, 1.9), mat_trans((ax, ycen, deck_y - 1.1)))
        box(mb, MI["stone_dark"], (2.2, 5.9, 0.22), mat_trans((ax, ycen, deck_y - 0.20)))
        for k in range(3):
            box(mb, MI["moss_stone"], (0.62, 5.2, 0.40),
                mat_trans((ax + sgn * (1.3 + k * 0.62), ycen, deck_y - 0.38 - (k + 1) * 0.42)))
    # bent piles standing in the race
    for bx in (x0 + 1.6, (x0 + x1) / 2, x1 - 1.6):
        for sy in (-1, 1):
            cyl(mb, MI["timber"], 0.23, 0.19, 2.0, 8,
                mat_trans((bx, ycen + sy * 2.1, WATER_Y - 0.55),
                          (rr.uniform(-0.04, 0.04), rr.uniform(-0.04, 0.04), 0)))
        box(mb, MI["timber"], (0.36, 4.7, 0.26), mat_trans((bx, ycen, deck_y - 0.62)))
    # stringers
    for sy in (-1, 1):
        box(mb, MI["timber"], (x1 - x0 + 1.8, 0.24, 0.30),
            mat_trans(((x0 + x1) / 2, ycen + sy * 2.1, deck_y - 0.32)))
    # deck planks with a hole through the middle
    np_ = int((x1 - x0) / 0.46)
    for i in range(np_):
        px = x0 + (i + 0.5) * (x1 - x0) / np_
        t = (px - x0) / (x1 - x0)
        sag = 0.14 * math.sin(math.pi * t)
        if 0.40 < t < 0.58:
            continue
        if rr.random() < 0.11:
            continue
        ang = rr.uniform(-0.05, 0.05)
        box(mb, MI["timber"], (0.42, 4.5, 0.11),
            mat_trans((px, ycen, deck_y - sag), (ang, 0, 0)))
    # rail posts: far side collapsed, near side raggedy
    for i in range(7):
        px = x0 + 0.6 + i * (x1 - x0 - 1.2) / 6
        for sy in (-1, 1):
            if sy < 0 and rr.random() < 0.60:
                continue
            if sy > 0 and rr.random() < 0.18:
                continue
            hgt = rr.uniform(0.85, 1.15)
            lean = rr.uniform(-0.22, 0.22)
            box(mb, MI["timber"], (0.14, 0.14, hgt + 0.35),
                mat_trans((px, ycen + sy * 2.15, deck_y + hgt / 2 - 0.1), (lean, 0, 0)))
    # a rail still hanging on, and one dropped into the water
    box(mb, MI["timber"], (3.2, 0.10, 0.13),
        mat_trans(((x0 + x1) / 2 + 0.5, ycen - 2.15, deck_y + 0.92), (0.0, 0.30, 0.12)))
    box(mb, MI["timber"], (3.0, 0.10, 0.12),
        mat_trans(((x0 + x1) / 2 - 0.4, ycen - 2.7, WATER_Y + 0.03), (0, 0, 0.5)))
    # fallen planks drifting
    for k in range(3):
        box(mb, MI["timber"], (0.42, 2.6, 0.10),
            mat_trans((x0 + rr.uniform(0, x1 - x0), ycen + rr.uniform(-3.6, 3.6), WATER_Y + 0.02),
                      (0, 0, rr.uniform(0, 3.14))))


def build_mill(mb, x, y, seed=88):
    """roofless stone water-mill with a broken undershot wheel standing in the race"""
    rr = random.Random(seed)
    z = final_h(x, y)
    cyl(mb, MI["moss_stone"], 3.35, 3.05, 6.5, 20, mat_trans((x, y, z - 0.6)),
        jag=[0.45 + 0.5 * abs(math.sin(i * 3.1 + 1.2)) for i in range(20)])
    cyl(mb, MI["stone_dark"], 3.55, 3.40, 0.9, 20, mat_trans((x, y, z - 0.75)))
    # door and slit windows
    box(mb, MI["stone_dark"], (1.15, 0.55, 2.1), mat_trans((x + 3.15, y + 0.4, z + 0.55)))
    for k in range(3):
        a = -0.6 + k * 0.85
        box(mb, MI["stone_dark"], (0.40, 0.42, 1.25),
            mat_trans((x + math.cos(a) * 3.05, y + math.sin(a) * 3.05, z + 3.0), (0, 0, a)))
    # roof frame: a few rafters left standing over the drum, one corner still shingled
    for k in range(7):
        a = k * math.tau / 7 + 0.2
        L = 4.4
        box(mb, MI["timber"], (0.16, L, 0.16),
            mat_trans((x + math.cos(a) * 1.7, y + math.sin(a) * 1.7, z + 6.1),
                      (0.62 * math.sin(a), -0.62 * math.cos(a), a)))
    cyl(mb, MI["timber"], 3.3, 3.2, 0.22, 20, mat_trans((x, y, z + 6.45)), cap_b=False)
    for i in range(5):
        a0 = -0.5 + i * 0.30
        p0 = (x + math.cos(a0) * 3.3, y + math.sin(a0) * 3.3, z + 6.45)
        p1 = (x + math.cos(a0) * 2.0, y + math.sin(a0) * 2.0, z + 7.35)
        p2 = (x + math.cos(a0 + 0.30) * 2.0, y + math.sin(a0 + 0.30) * 2.0, z + 7.35)
        p3 = (x + math.cos(a0 + 0.30) * 3.3, y + math.sin(a0 + 0.30) * 3.3, z + 6.45)
        mb.add([p0, p3, p2, p1], [(0, 1, 2, 3)], MI["shingle"],
               uvs=[(0, 0), (1.2, 0), (1.2, 0.8), (0, 0.8)])
    # timber frame carrying the axle
    wx, wy = x + 3.5, y - 2.6
    wz = BORDER_Y + 2.05
    for sy in (-1.5, 1.5):
        box(mb, MI["timber"], (0.24, 0.24, 2.6), mat_trans((wx, wy + sy, z + 0.6)))
        box(mb, MI["timber"], (1.9, 0.20, 0.20), mat_trans((wx + 0.6, wy + sy, z + 1.85), (0, 0.35, 0)))
    # wheel: rims, spokes, paddles, axle
    R = 1.80
    for sy in (-0.42, 0.42):
        cyl(mb, MI["timber"], R, R, 0.15, 26, mat_trans((wx, wy + sy, wz), (math.pi / 2, 0, 0)),
            cap_b=False, cap_t=False)
        cyl(mb, MI["timber"], R - 0.32, R - 0.32, 0.11, 26, mat_trans((wx, wy + sy, wz), (math.pi / 2, 0, 0)),
            cap_b=False, cap_t=False)
    for k in range(10):
        a = k * math.tau / 10
        box(mb, MI["timber"], (0.09, 0.86, R - 0.10),
            mat_trans((wx + math.cos(a) * R / 2, wy, wz + math.sin(a) * R / 2), (0, math.pi / 2 - a, 0)))
        if k % 5 == 3:
            continue
        box(mb, MI["timber"], (0.55, 1.05, 0.09),
            mat_trans((wx + math.cos(a) * (R - 0.18), wy, wz + math.sin(a) * (R - 0.18)),
                      (0, math.pi / 2 - a, 0)))
    cyl(mb, MI["timber"], 0.26, 0.26, 1.6, 10, mat_trans((wx, wy, wz), (math.pi / 2, 0, 0)))
    # wooden flume from the mill down to the wheel
    box(mb, MI["timber"], (2.6, 0.9, 0.14), mat_trans((wx - 1.4, wy, wz + 1.2), (0, 0.34, 0.0)))
    for k in range(5):
        boulder(mb, MI["cliff_rock"], (x + rr.uniform(-4, 4), y + rr.uniform(-4, 4), z + 0.2),
                rr.uniform(0.25, 0.7), 880 + k)


def build_small_ruins(mb, x, y, rot, seed, materials=None):
    """a collapsed stone cottage / shrine: stubs of wall, a fallen lintel, rubble"""
    rr = random.Random(seed)
    z = final_h(x, y)
    M = mat_trans((x, y, z), (0, 0, rot))
    # long wall with a jagged, collapsed top
    for i in range(5):
        hh = rr.uniform(0.7, 2.9)
        box(mb, MI["moss_stone"], (1.15, 0.72, hh),
            M @ Matrix.Translation((-2.4 + i * 1.18, 0, hh / 2 - 0.15)))
    # return wall
    for i in range(3):
        hh = rr.uniform(0.5, 1.9)
        box(mb, MI["moss_stone"], (0.7, 1.1, hh),
            M @ Matrix.Translation((-2.75, 0.9 + i * 1.1, hh / 2 - 0.15)))
    # doorway jamb
    box(mb, MI["moss_stone"], (0.62, 0.7, 2.2), M @ Matrix.Translation((2.35, 0.2, 0.95)))
    # fallen lintel leaning across the gap
    box(mb, MI["stone_dark"], (3.2, 0.55, 0.55), M @ mat_trans((1.2, -0.5, 0.55), (0.1, 0.0, 0.52)))
    for k in range(9):
        boulder(mb, MI["cliff_rock"], (x + rr.uniform(-3.4, 3.4), y + rr.uniform(-2.4, 2.4), z + 0.15),
                rr.uniform(0.18, 0.55), seed * 3 + k)


def build_stall(mb, x, y, rot, seed=301):
    """market stall frame with a torn cloth awning"""
    rr = random.Random(seed)
    z = final_h(x, y)
    M = mat_trans((x, y, z), (0, 0, rot))
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(mb, MI["timber"], (0.13, 0.13, 2.3),
                M @ Matrix.Translation((sx * 1.1, sy * 0.75, 1.1)))
    for sy in (-1, 1):
        box(mb, MI["timber"], (2.5, 0.12, 0.12), M @ Matrix.Translation((0, sy * 0.75, 2.2)))
    # counter
    box(mb, MI["timber"], (2.3, 0.75, 0.10), M @ Matrix.Translation((0, 0.1, 0.85)))
    for sx in (-1, 1):
        box(mb, MI["timber"], (0.10, 0.70, 0.85), M @ Matrix.Translation((sx * 1.05, 0.1, 0.42)))
    # awning: sagging cloth panels, one corner torn away
    nx, ny = 4, 3
    for i in range(nx):
        for j in range(ny):
            if (i, j) in ((3, 0), (3, 2)):
                continue
            u0, u1 = -1.25 + 2.5 * i / nx, -1.25 + 2.5 * (i + 1) / nx
            v0, v1 = -0.9 + 1.8 * j / ny, -0.9 + 1.8 * (j + 1) / ny

            def P(u, v):
                return (u, v, 2.34 - 0.28 * (1 - (u / 1.35) ** 2) - 0.06 * j)
            Mq = M @ mat_trans((0, 0, 0), (0, 0, 0))
            mb.add([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], [(0, 1, 2, 3)], MI["banner"], Mq,
                   uvs=[(0, v0), (1, v0), (1, v1), (0, v1)])
    # goods: sacks and a crate
    for k in range(3):
        cyl(mb, MI["thatch"], 0.26, 0.20, 0.42, 8,
            M @ Matrix.Translation((-0.6 + k * 0.6, 0.05, 1.10)))
    box(mb, MI["timber"], (0.55, 0.45, 0.35), M @ Matrix.Translation((0.75, 0.0, 1.05)))


def haystack(mb, x, y, seed):
    rr = random.Random(seed)
    z = final_h(x, y)
    r = rr.uniform(0.9, 1.3)
    cyl(mb, MI["thatch"], r, r * 0.25, r * 1.5, 12, mat_trans((x, y, z - 0.15), (0, 0, rr.uniform(0, 3))))
    for k in range(3):
        a = rr.uniform(0, 6.28)
        cyl(mb, MI["thatch"], 0.10, 0.04, 0.9, 5,
            mat_trans((x + math.cos(a) * r * 0.6, y + math.sin(a) * r * 0.6, z + r * 0.4),
                      (rr.uniform(-0.4, 0.4), rr.uniform(-0.4, 0.4), 0)))


def build_lanterns(mb):
    pts = [(3.4, 27.0), (-6.6, 15.5), (7.8, -13.0), (-3.6, -33.0), (17.0, 3.4),
           (-19.5, 2.0), (20.0, 20.0), (-25.0, 21.5)]
    lights = []
    for (x, y) in pts:
        z = final_h(x, y)
        box(mb, MI["timber"], (0.16, 0.16, 2.5), mat_trans((x, y, z + 1.2), (0.02, -0.02, 0)))
        box(mb, MI["iron"], (0.30, 0.30, 0.06), mat_trans((x, y, z + 2.45)))
        for sx in (-1, 1):
            for sy in (-1, 1):
                box(mb, MI["iron"], (0.035, 0.035, 0.52), mat_trans((x + sx * 0.13, y + sy * 0.13, z + 2.2)))
        box(mb, MI["iron"], (0.30, 0.30, 0.06), mat_trans((x, y, z + 1.95)))
        box(mb, MI["fire"], (0.16, 0.16, 0.34), mat_trans((x, y, z + 2.2)))
        cyl(mb, MI["iron"], 0.19, 0.02, 0.22, 6, mat_trans((x, y, z + 2.5)))
        lights.append((x, y, z + 2.25))
    return lights


def build_braziers(mb):
    pts = [(-4.0, 2.0), (6.6, -2.4), (-24.0, 20.0)]
    lights = []
    for (x, y) in pts:
        z = final_h(x, y)
        cyl(mb, MI["iron"], 0.36, 0.17, 0.26, 10, mat_trans((x, y, z + 0.02)))
        cyl(mb, MI["iron"], 0.11, 0.11, 1.05, 8, mat_trans((x, y, z + 0.22)))
        cyl(mb, MI["iron"], 0.64, 0.74, 0.42, 14, mat_trans((x, y, z + 1.22)))
        cyl(mb, MI["iron"], 0.74, 0.80, 0.09, 14, mat_trans((x, y, z + 1.62)))
        for k in range(3):
            a = k * math.tau / 3
            box(mb, MI["iron"], (0.08, 0.08, 0.55),
                mat_trans((x + math.cos(a) * 0.44, y + math.sin(a) * 0.44, z + 0.28),
                          (0, 0.25 * math.cos(a), a)))
        for k in range(3):
            r = 0.44 - k * 0.10
            cyl(mb, MI["fire"], r, r * 0.2, 0.58 + 0.22 * k, 8,
                mat_trans((x, y, z + 1.62 + k * 0.28), (0, 0, k * 0.7)))
        lights.append((x, y, z + 2.1))
    return lights


def build_grace(mb):
    x, y = -26.5, 27.0
    z = final_h(x, y)
    cyl(mb, MI["stone_dark"], 0.98, 0.82, 0.45, 14, mat_trans((x, y, z + 0.02)))
    cyl(mb, MI["stone_dark"], 0.64, 0.56, 0.75, 14, mat_trans((x, y, z + 0.45)))
    cyl(mb, MI["gold_rune"], 0.70, 0.70, 0.06, 16, mat_trans((x, y, z + 1.2)))
    for k in range(5):
        a = k * math.tau / 5
        cyl(mb, MI["gold_rune"], 0.045, 0.02, 0.55, 6,
            mat_trans((x + math.cos(a) * 0.5, y + math.sin(a) * 0.5, z + 1.22)))
    cyl(mb, MI["fire"], 0.30, 0.02, 1.1, 10, mat_trans((x, y, z + 1.26), (0, 0, 0.4)))
    return (x, y, z + 1.8)


def build_banners(mb):
    def banner(x, y, z, w, h, rot=0.0, sag=0.30, seed=0):
        rr = random.Random(seed)
        nx, ny = 5, 4
        for i in range(nx):
            for j in range(ny):
                u0, u1 = i / nx, (i + 1) / nx
                v0, v1 = j / ny, (j + 1) / ny

                def P(u, v):
                    return (x + (u - 0.5) * w, y + math.sin(u * 3.1) * 0.09 * v + math.sin(v * 4.4) * 0.03,
                            z - v * h - sag * u * (1 - u) * 2 - v * 0.12)

                mb.add([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], [(0, 1, 2, 3)], MI["banner"])

    banner(-25.0 + 3.2, 27.0 + 4.25, 6.0 + 4.6, 1.5, 3.2, seed=11)
    banner(-25.0 - 3.2, 27.0 + 4.25, 6.0 + 4.6, 1.5, 3.2, seed=12)


def build_grass_and_reeds(materials):
    mb = MB("Swamp_Vegetation")
    g = MI["grass"]
    n = 0
    tries = 0
    while n < 300 and tries < 5000:
        tries += 1
        x = rng.uniform(-57, 57)
        y = rng.uniform(-57, 57)
        if road_dist(x, y) < 0.8:
            continue
        z = final_h(x, y)
        if z < 2.02:
            continue
        if mound(x, y, -1.0, 6.0, 26.0, 27.0, 0.42) < 0.02 and rng.random() < 0.5:
            continue
        h = rng.uniform(0.24, 0.55)
        wd = h * rng.uniform(0.9, 1.4)
        rot = rng.uniform(0, 6.28)
        for k in range(2):
            a = rot + k * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            v = [(-wd / 2 * ca, -wd / 2 * sa, 0), (wd / 2 * ca, wd / 2 * sa, 0),
                 (wd / 2 * ca, wd / 2 * sa, h), (-wd / 2 * ca, -wd / 2 * sa, h)]
            mb.add(v, [(0, 1, 2, 3)], g, mat_trans((x, y, z - 0.04)),
                   uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        n += 1
    # reeds + rushes along the water line
    m = 0
    tries = 0
    while m < 260 and tries < 6000:
        tries += 1
        x = rng.uniform(-57, 57)
        y = rng.uniform(-57, 57)
        z = final_h(x, y)
        if not (WATER_Y - 0.16 < z < WATER_Y + 0.22):
            continue
        if road_dist(x, y) < 1.0:
            continue
        h = rng.uniform(0.65, 1.45)
        wd = h * rng.uniform(0.60, 0.95)
        rot = rng.uniform(0, 6.28)
        for k in range(2):
            a = rot + k * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            v = [(-wd / 2 * ca, -wd / 2 * sa, 0), (wd / 2 * ca, wd / 2 * sa, 0),
                 (wd / 2 * ca, wd / 2 * sa, h), (-wd / 2 * ca, -wd / 2 * sa, h)]
            mb.add(v, [(0, 1, 2, 3)], MI["reed"], mat_trans((x, y, z - 0.06)),
                   uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        m += 1
    ob = mb.build(materials)
    return ob


# ------------------------------------------------------------------ trees
def tree(mb, base, height, rad, depth, seed, lean=(0, 0), mat=MI["bark"]):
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
            branch(tuple(tip), h * rr.uniform(0.6, 0.82), r * 0.66, d - 1, a, max(-0.95, min(0.95, tl)))

    branch(base, height, rad, depth, rr.uniform(0, 6.28), lean[1])


def build_trees(materials):
    mb = MB("Swamp_Trees")
    spots = [(-33.0, 31.5), (-45.0, -8.0), (-19.5, 35.0), (30.0, -18.0), (41.0, 12.0),
             (16.5, -31.0), (-9.0, 41.0), (35.0, 35.0), (-52.0, -22.0), (12.0, 36.0)]
    for i, (x, y) in enumerate(spots):
        z = final_h(x, y)
        h = rng.uniform(6.0, 9.0)
        tree(mb, (x, y, z - 0.2), h, 0.50 + rng.random() * 0.20, 3, 7100 + i,
             lean=(0, rng.uniform(-0.16, 0.16)))
        boulder(mb, MI["cliff_rock"], (x, y, z + 0.12), 0.95, 7150 + i, 0.35)
    # willows at the water's edge
    willows = [(-26.0, 20.5), (-49.0, 31.0), (-39.5, -15.0), (27.0, -39.0),
               (7.0, -30.0), (-15.0, -34.0), (45.0, -18.0)]
    for i, (x, y) in enumerate(willows):
        z = final_h(x, y)
        trunk_h = rng.uniform(4.4, 5.6)
        tree(mb, (x, y, z - 0.2), trunk_h, 0.48, 2, 7600 + i, lean=(0, rng.uniform(-0.22, 0.22)))
        # hanging curtain cards around the crown
        crown_z = z + trunk_h * 0.88
        rr = random.Random(7700 + i)
        for k in range(13):
            a = k * math.tau / 13 + rr.uniform(-0.2, 0.2)
            rad = rr.uniform(1.5, 3.1)
            px, py = x + math.cos(a) * rad, y + math.sin(a) * rad
            wdt = rr.uniform(1.1, 1.9)
            hgt = min(rr.uniform(2.2, 3.4), crown_z - z - 0.7)
            ca, sa = math.cos(a), math.sin(a)
            v = [(px - ca * wdt / 2, py - sa * wdt / 2, crown_z + 0.6),
                 (px + ca * wdt / 2, py + sa * wdt / 2, crown_z + 0.6),
                 (px + ca * wdt / 2, py + sa * wdt / 2, crown_z + 0.6 - hgt),
                 (px - ca * wdt / 2, py - sa * wdt / 2, crown_z + 0.6 - hgt)]
            mb.add(v, [(0, 1, 2, 3)], MI["willow"], uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
            v2 = [(px - sa * wdt / 2, py + ca * wdt / 2, crown_z + 0.5),
                  (px + sa * wdt / 2, py - ca * wdt / 2, crown_z + 0.5),
                  (px + sa * wdt / 2, py - ca * wdt / 2, crown_z + 0.5 - hgt),
                  (px - sa * wdt / 2, py + ca * wdt / 2, crown_z + 0.5 - hgt)]
            mb.add(v2, [(0, 1, 2, 3)], MI["willow"], uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        # crown cap: tilted cards closing the top of the weeping crown
        for k in range(4):
            a = k * math.tau / 4 + 0.4
            rr2 = rr.uniform(0.9, 1.8)
            px, py = x + math.cos(a) * rr2, y + math.sin(a) * rr2
            wdt = rr.uniform(2.2, 3.0)
            ca, sa = math.cos(a), math.sin(a)
            v3 = [(px - ca * wdt / 2, py - sa * wdt / 2, crown_z + 1.15),
                  (px + ca * wdt / 2, py + sa * wdt / 2, crown_z + 1.15),
                  (px + ca * wdt / 2, py + sa * wdt / 2, crown_z + 0.15),
                  (px - ca * wdt / 2, py - sa * wdt / 2, crown_z + 0.15)]
            mb.add(v3, [(0, 1, 2, 3)], MI["willow"], uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    # dead snags standing in the marsh
    for i, (x, y) in enumerate(((-41.0, 6.0), (-26.0, 42.0), (38.0, -36.0))):
        z = final_h(x, y)
        cyl(mb, MI["bark"], 0.34, 0.24, rng.uniform(3.0, 4.6), 8, mat_trans((x, y, z - 0.3)),
            jag=[0.6 + 0.4 * abs(math.sin(k * 2.3)) for k in range(8)])
        for k in range(3):
            a = rng.uniform(0, 6.28)
            box(mb, MI["bark"], (0.12, 0.12, rng.uniform(1.2, 2.4)),
                mat_trans((x, y, z + 2.2), (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), a)))
    ob = mb.build(materials)
    triplanar(ob, 2.0)
    return ob


def build_rocks(materials):
    mb = MB("Props_Rocks")
    rr = random.Random(4242)
    # knoll outcrops
    for i, (cx, cy, r, hh) in enumerate(KNOLLS):
        for k in range(14):
            a = rr.random() * math.tau
            rad = rr.random() * r
            x, y = cx + math.cos(a) * rad, cy + math.sin(a) * rad
            if abs(x) > 57 or abs(y) > 57:
                continue
            boulder(mb, MI["cliff_rock"], (x, y, final_h(x, y) + rr.uniform(-0.2, 0.4)),
                    rr.uniform(0.7, 2.6), 4300 + i * 20 + k, 0.8)
    # scattered mossy boulders / rubble
    n = 0
    tries = 0
    while n < 90 and tries < 2000:
        tries += 1
        x, y = rr.uniform(-56, 56), rr.uniform(-56, 56)
        if road_dist(x, y) < 1.2:
            continue
        z = final_h(x, y)
        boulder(mb, MI["cliff_rock"], (x, y, z + 0.05), rr.uniform(0.18, 0.9), 5000 + n, 0.6)
        n += 1
    # bank stones on the causeway shoulders
    for r in ROADS:
        if r["name"].startswith("trail"):
            continue
        pts = r["pts"]
        for i in range(1, len(pts) - 1, 2):
            x, y, z = pts[i]
            for side in (-1, 1):
                if rr.random() < 0.55:
                    continue
                px = x + side * (r["w"] + 0.35) + rr.uniform(-0.2, 0.2)
                py = y + rr.uniform(-0.4, 0.4)
                boulder(mb, MI["moss_stone"], (px, py, final_h(px, py) + 0.05),
                        rr.uniform(0.22, 0.45), 6000 + i * 3 + side, 0.5)
    ob = mb.build(materials)
    triplanar(ob, 6.0)
    return ob


def build_props_wood(materials):
    mb = MB("Props_Wood")
    rr = random.Random(919)
    # barrels, crates near the cottages
    for (x, y, rot) in ((-9.0, 9.5, 0.3), (9.6, 6.2, 1.1), (-11.5, -2.0, 0.7), (14.0, 15.0, 2.0)):
        z = final_h(x, y)
        cyl(mb, MI["timber"], 0.44, 0.38, 0.95, 12, mat_trans((x, y, z + 0.02), (0, 0, rot)))
        for zz in (0.18, 0.72):
            cyl(mb, MI["iron"], 0.455, 0.44, 0.07, 12, mat_trans((x, y, z + zz)))
        if rr.random() < 0.5:
            cyl(mb, MI["iron"], 0.42, 0.42, 0.05, 12, mat_trans((x, y, z + 0.93)))
    for (x, y, rot) in ((7.4, 8.2, 0.5), (-8.2, -9.0, 1.6), (16.5, -6.0, 0.2)):
        z = final_h(x, y)
        box(mb, MI["timber"], (0.9, 0.9, 0.8), mat_trans((x, y, z + 0.4), (0, 0.1, rot)))
        box(mb, MI["timber"], (1.0, 0.1, 0.09), mat_trans((x, y, z + 0.72), (0, 0.1, rot)))
    # plank piles
    for (x, y, rot) in ((-5.5, 15.0, 0.4), (18.5, 2.0, 1.2)):
        z = final_h(x, y)
        for k in range(4):
            box(mb, MI["timber"], (2.2, 0.28, 0.09),
                mat_trans((x + k * 0.05, y + k * 0.30, z + 0.06 + k * 0.1), (0, 0.02, rot)))
    # hay / straw bundles
    for (x, y, rot) in ((19.0, 17.5, 0.9), (-18.0, 12.5, 0.2)):
        z = final_h(x, y)
        for k in range(3):
            cyl(mb, MI["thatch"], 0.5, 0.5, 1.2, 10,
                mat_trans((x + k * 0.55, y, z + 0.5), (0, math.pi / 2, rot)))
    # washing line between two posts
    ob = mb.build(materials)
    triplanar(ob, 2.0)
    return ob


# ------------------------------------------------------------------ lights & world
def build_lights(brazier_pts, lantern_pts, grace_pt):
    for i, (x, y, z) in enumerate(brazier_pts):
        ld = bpy.data.lights.new("BrazierLight_%02d" % i, "POINT")
        ld.energy = 85
        ld.color = (1.0, 0.55, 0.22)
        ld.shadow_soft_size = 0.35
        ob = bpy.data.objects.new("BrazierLight_%02d" % i, ld)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)
    for i, (x, y, z) in enumerate(lantern_pts):
        ld = bpy.data.lights.new("LanternLight_%02d" % i, "POINT")
        ld.energy = 55
        ld.color = (1.0, 0.62, 0.30)
        ld.shadow_soft_size = 0.20
        ob = bpy.data.objects.new("LanternLight_%02d" % i, ld)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)
    gd = bpy.data.lights.new("GraceLight", "POINT")
    gd.energy = 150
    gd.color = (1.0, 0.78, 0.42)
    gd.shadow_soft_size = 0.5
    go = bpy.data.objects.new("GraceLight", gd)
    go.location = grace_pt
    bpy.context.scene.collection.objects.link(go)

    sd = bpy.data.lights.new("Sun", "SUN")
    sd.energy = 4.4
    sd.color = (1.0, 0.92, 0.82)
    sd.angle = math.radians(3.5)
    so = bpy.data.objects.new("Sun", sd)
    so.rotation_euler = (math.radians(62), 0, math.radians(122))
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
    cr.elements[0].color = (0.045, 0.050, 0.060, 1)
    cr.elements[1].position = 0.52
    cr.elements[1].color = (0.62, 0.63, 0.61, 1)
    e = cr.elements.new(0.30)
    e.color = (0.20, 0.22, 0.24, 1)
    e2 = cr.elements.new(0.62)
    e2.color = (0.38, 0.41, 0.44, 1)
    e3 = cr.elements.new(1.0)
    e3.color = (0.16, 0.19, 0.24, 1)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.0
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["Factor"].default_value = 0.30
    nt.links.new(ramp.outputs["Color"], mix.inputs[6])
    nt.links.new(noise.outputs["Fac"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.15
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_empties():
    defs = [
        ("SOCKET_NORTH", (0, HALF, BORDER_Y), 0.0),
        ("SOCKET_SOUTH", (0, -HALF, BORDER_Y), 0.0),
        ("SOCKET_EAST", (HALF, 0, BORDER_Y), 90.0),
        ("SOCKET_WEST", (-HALF, 0, BORDER_Y), 90.0),
        ("SPAWN_Player", (0.0, 52.0, 2.12), 180.0),
        ("SPAWN_Boss", (-25.0, 27.0, 3.10), 0.0),
        ("SITE_OF_GRACE", (-26.5, 27.0, 3.42), 0.0),
        ("SQUARE_CENTER", (1.2, 2.0, 2.50), 0.0),
        ("BROKEN_BRIDGE", (-36.0, 11.7, 2.18), 90.0),
        ("CHAPEL_TOWER", (-35.0, 27.0, 3.60), 0.0),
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
    add_roads()

    terrain = build_terrain(materials)
    water = build_water(materials)
    roads = build_roads(materials)
    square = build_square(materials)

    mb_village = MB("Village")
    build_well(mb_village, 5.6, 3.4)
    build_signpost(mb_village, 4.6, -3.6)
    build_cart(mb_village, -8.5, 6.2, 0.55, 31, sunk=True)
    build_cart(mb_village, 15.0, -2.0, -0.8, 32)
    build_stall(mb_village, -4.2, 9.6, 0.25, 301)
    haystack(mb_village, 25.5, 8.0, 611)
    haystack(mb_village, 27.6, 9.4, 612)
    haystack(mb_village, 26.4, 11.6, 613)
    build_fence(mb_village, [(17.0, -6.0), (27.0, -8.0), (35.0, -6.0)], 41)
    build_fence(mb_village, [(-16.0, 17.0), (-16.0, 24.0)], 42)
    build_fence(mb_village, [(-19.0, -4.0), (-19.0, -12.0), (-12.0, -14.0)], 43)
    # cottages + barn
    cottage(mb_village, -13.5, 13.0, 0.10, 7.6, 5.4, 3.2, 101, broken=0.25, door_side=-1)
    cottage(mb_village, -14.5, -8.0, -0.08, 6.6, 5.0, 3.0, 102, roof_mat=MI["thatch"],
            broken=0.35, collapse=0.6, door_side=1)
    cottage(mb_village, 12.8, 10.5, -0.14, 8.2, 5.8, 3.4, 103, broken=0.12,
            two_storey=True, door_side=1)
    cottage(mb_village, 13.0, -11.0, 0.06, 6.9, 5.2, 3.1, 104, broken=0.62, burned=True,
            door_side=-1)
    cottage(mb_village, -25.0, -1.0, 0.55, 6.2, 4.6, 2.9, 105, roof_mat=MI["thatch"],
            broken=0.5, collapse=0.7, door_side=1)
    cottage(mb_village, 23.5, 15.5, -0.42, 7.0, 5.2, 3.3, 106, roof_mat=MI["thatch"],
            broken=0.3, door_side=1)
    # open-front barn
    cottage(mb_village, -6.5, 21.5, 0.02, 11.0, 6.4, 4.2, 107, broken=0.35, door_side=-1)
    village = mb_village.build(materials)

    mb_grave = MB("Graveyard_Props")
    mausoleum = build_graveyard(materials, mb_grave)

    mb_chapel = MB("Chapel")
    objs = []
    tower_pt = build_chapel(materials, mb_chapel, objs)

    mb_swamp = MB("Swamp_Structures")
    build_broken_bridge(mb_swamp, -41.0, -31.5, 11.7)
    build_mill(mb_swamp, -50.0, 15.0)
    build_small_ruins(mb_swamp, 41.0, -41.0, 0.7, 701)
    build_small_ruins(mb_swamp, -30.0, -30.0, -0.4, 702)
    build_small_ruins(mb_swamp, 50.0, 30.0, 1.9, 703)
    build_cart(mb_swamp, -37.0, 20.0, 1.1, 33, sunk=True)
    # floating logs in the pools
    for (lx, ly, ang) in ((-43.0, 4.0, 0.6), (-40.5, 6.0, 0.2), (30.0, -28.0, 1.4),
                          (47.0, -4.0, 0.9), (-27.0, 43.0, 2.2)):
        cyl(mb_swamp, MI["bark"], 0.22, 0.19, rng.uniform(2.4, 4.2), 7,
            mat_trans((lx, ly, WATER_Y - 0.06), (math.pi / 2, 0, ang)))

    mb_lightprop = MB("Lightprops")
    lantern_pts = build_lanterns(mb_lightprop)
    brazier_pts = build_braziers(mb_lightprop)

    mb_grace = MB("SiteOfGrace")
    grace_pt = build_grace(mb_grace)

    mb_banner = MB("Banners")
    build_banners(mb_banner)

    rocks = build_rocks(materials)
    trees = build_trees(materials)
    wood = build_props_wood(materials)
    veg = build_grass_and_reeds(materials)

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

    graveyard = join([mb_grave.build(materials), mausoleum], "Graveyard")
    chapel = join([mb_chapel.build(materials)] + objs, "Chapel")
    swamp = mb_swamp.build(materials)
    lightprops = mb_lightprop.build(materials)
    grace = mb_grace.build(materials)
    banners = mb_banner.build(materials)

    for ob in (terrain, water, square, village, graveyard, chapel, swamp, lightprops,
               grace, banners, rocks, trees, wood, veg, *roads):
        if ob is None:
            continue
        if not ob.data.uv_layers:
            triplanar(ob, 3.0)

    add_empties()
    build_lights(brazier_pts, lantern_pts, grace_pt)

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
    glb = os.path.join(OUT_DIR, "region02_blighted_village.glb")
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
