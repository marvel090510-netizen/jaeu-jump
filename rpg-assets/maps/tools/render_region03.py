"""Render the inspection shots of region03 and build the 2x2 montage source frames.

  blender -b --factory-startup -noaudio --python render_region03.py -- [--quick] [--only=NAME] [--diag]
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
BLEND = os.path.join(ROOT, "region03.blend")
OUT = "/workspace/downloads/maps"
SHOTS = os.path.join(ROOT, "shots")
os.makedirs(SHOTS, exist_ok=True)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in argv
SAMPLES = 10 if QUICK else 40
RES = (480, 270) if QUICK else (1152, 648)
ONLY = None
for a in argv:
    if a.startswith("--only="):
        ONLY = a.split("=")[1]

bpy.ops.wm.open_mainfile(filepath=BLEND)
import build_region03 as B

sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = False
sc.cycles.max_bounces = 5
sc.cycles.transparent_max_bounces = 6
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.render.resolution_x, sc.render.resolution_y = RES
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 1.0

sc.view_layers[0].use_pass_z = True
sc.use_nodes = True
ct = sc.node_tree
ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers")
gl = ct.nodes.new("CompositorNodeGlare")
gl.glare_type = "FOG_GLOW"
gl.quality = "HIGH"
gl.threshold = 1.40
gl.size = 7
gl.mix = -0.25
cb = ct.nodes.new("CompositorNodeColorBalance")
cb.correction_method = "LIFT_GAMMA_GAIN"
cb.lift = (0.955, 0.985, 1.06)
cb.gamma = (1.01, 1.0, 0.985)
cb.gain = (1.10, 1.0, 0.92)
mr = ct.nodes.new("CompositorNodeMapRange")
mr.inputs["From Min"].default_value = 90.0
mr.inputs["From Max"].default_value = 520.0
mr.inputs["To Min"].default_value = 0.0
mr.inputs["To Max"].default_value = 0.16
fogc = ct.nodes.new("CompositorNodeMixRGB")
fogc.blend_type = "MIX"
fogc.inputs[2].default_value = (0.30, 0.325, 0.335, 1)
mk = ct.nodes.new("CompositorNodeEllipseMask")
mk.width, mk.height = 1.05, 1.05
bl = ct.nodes.new("CompositorNodeBlur")
bl.size_x = bl.size_y = 220
mul = ct.nodes.new("CompositorNodeMixRGB")
mul.blend_type = "MULTIPLY"
mul.inputs["Fac"].default_value = 0.50
mixv = ct.nodes.new("CompositorNodeMixRGB")
mixv.blend_type = "MIX"
mixv.inputs["Fac"].default_value = 0.55
cp = ct.nodes.new("CompositorNodeComposite")
ct.links.new(rl.outputs["Image"], gl.inputs["Image"])
ct.links.new(gl.outputs["Image"], cb.inputs["Image"])
ct.links.new(rl.outputs["Depth"], mr.inputs["Value"])
ct.links.new(cb.outputs["Image"], fogc.inputs[1])
ct.links.new(mr.outputs["Value"], fogc.inputs["Fac"])
ct.links.new(mk.outputs["Mask"], bl.inputs["Image"])
ct.links.new(fogc.outputs["Image"], mul.inputs[1])
ct.links.new(bl.outputs["Image"], mul.inputs[2])
ct.links.new(fogc.outputs["Image"], mixv.inputs[1])
ct.links.new(mul.outputs["Image"], mixv.inputs[2])
ct.links.new(mixv.outputs["Image"], cp.inputs["Image"])


def build_backdrop():
    R = 300.0
    step = 6.0
    n = int(2 * R / step)
    verts, idx = [], {}
    for j in range(n + 1):
        for i in range(n + 1):
            x = -R + i * step
            y = -R + j * step
            idx[(i, j)] = len(verts)
            verts.append((x, y, B.final_h(x, y)))
    faces = []
    for j in range(n):
        for i in range(n):
            x = -R + i * step
            y = -R + j * step
            if abs(x) < B.HALF - 0.5 and abs(y) < B.HALF - 0.5:
                continue
            a = idx[(i, j)]; b = idx[(i + 1, j)]; c = idx[(i + 1, j + 1)]; d = idx[(i, j + 1)]
            faces.append((a, b, c, d))
    me = bpy.data.meshes.new("Backdrop")
    me.from_pydata(verts, [], faces)
    me.validate()
    mat = bpy.data.materials.get("R3_Churchyard") or bpy.data.materials[0]
    me.materials.append(mat)
    ob = bpy.data.objects.new("Backdrop", me)
    bpy.context.scene.collection.objects.link(ob)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co.x / 7.0, co.y / 7.0)
    return ob


def shrink_images(limit=1024):
    n = 0
    for im in bpy.data.images:
        try:
            if max(im.size) > limit:
                im.scale(limit, limit)
                n += 1
        except Exception:
            pass
    return n


print("shrank %d images" % shrink_images())

if not QUICK and "--nobd" not in argv:
    build_backdrop()

world = sc.world
nt = world.node_tree
for n in nt.nodes:
    if n.type == "BACKGROUND":
        n.inputs["Strength"].default_value = 1.15


def cam(name, loc, tgt, lens=35.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    d = Vector(tgt) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


views = [
    ("01_aerial_se", (84.0, -94.0, 82.0), (0.0, 6.0, 18.0), 35.0),
    ("02_approach", (22.0, -62.0, 9.0), (0.0, -12.0, 19.0), 30.0),
    ("03_nave", (0.0, -11.5, 12.4), (0.0, 30.0, 17.0), 26.0),
    ("04_throne", (-1.5, 12.0, 14.2), (0.0, 36.0, 14.6), 28.0),
]
if "--diag" in argv:
    views += [
        ("05_stair", (16.0, -44.0, 9.0), (0.0, -18.0, 10.0), 30.0),
        ("06_apse_out", (0.0, 56.0, 16.0), (0.0, 34.0, 13.0), 32.0),
        ("07_cloister", (-48.0, -16.0, 12.0), (-28.0, 4.0, 7.0), 30.0),
        ("08_aerial_n", (10.0, 58.0, 72.0), (0.0, 10.0, 14.0), 38.0),
    ]

for name, loc, tgt, lens in views:
    if ONLY and ONLY not in name:
        continue
    c = cam(name, loc, tgt, lens)
    sc.camera = c
    sc.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", sc.render.filepath)
