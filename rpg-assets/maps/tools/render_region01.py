"""Render the 4 inspection shots of region01 and build the 2x2 montage."""
import bpy, bmesh, math, os, sys
from mathutils import Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
BLEND = os.path.join(ROOT, "region01.blend")
OUT = "/workspace/downloads/maps"
SHOTS = os.path.join(ROOT, "shots")
os.makedirs(SHOTS, exist_ok=True)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in argv
SAMPLES = 8 if QUICK else 40
RES = (480, 270) if QUICK else (1152, 648)
ONLY = None
for a in argv:
    if a.startswith("--only="):
        ONLY = a.split("=")[1]

bpy.ops.wm.open_mainfile(filepath=BLEND)
import build_region01 as B

sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 5
sc.cycles.transparent_max_bounces = 4
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.render.resolution_x, sc.render.resolution_y = RES
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 0.45

# bloom on the flames / runes
sc.use_nodes = True
ct = sc.node_tree
ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers")
gl = ct.nodes.new("CompositorNodeGlare")
gl.glare_type = "FOG_GLOW"
gl.quality = "HIGH"
gl.threshold = 1.15
gl.size = 7
gl.mix = -0.25
cb = ct.nodes.new("CompositorNodeColorBalance")
cb.correction_method = "LIFT_GAMMA_GAIN"
cb.lift = (0.965, 0.99, 1.05)
cb.gamma = (1.01, 1.0, 0.99)
cb.gain = (1.10, 1.0, 0.90)
mk = ct.nodes.new("CompositorNodeEllipseMask")
mk.width, mk.height = 1.05, 1.05
bl = ct.nodes.new("CompositorNodeBlur")
bl.size_x = bl.size_y = 220
mul = ct.nodes.new("CompositorNodeMixRGB")
mul.blend_type = "MULTIPLY"
mul.inputs["Fac"].default_value = 0.55
mixv = ct.nodes.new("CompositorNodeMixRGB")
mixv.blend_type = "MIX"
mixv.inputs["Fac"].default_value = 0.65
cp = ct.nodes.new("CompositorNodeComposite")
ct.links.new(rl.outputs["Image"], gl.inputs["Image"])
ct.links.new(gl.outputs["Image"], cb.inputs["Image"])
ct.links.new(mk.outputs["Mask"], bl.inputs["Image"])
ct.links.new(cb.outputs["Image"], mul.inputs[1])
ct.links.new(bl.outputs["Image"], mul.inputs[2])
ct.links.new(cb.outputs["Image"], mixv.inputs[1])
ct.links.new(mul.outputs["Image"], mixv.inputs[2])
ct.links.new(mixv.outputs["Image"], cp.inputs["Image"])

# ---- surrounding terrain ring (render-only) so the tile reads as part of a
# continuous world and proves the border profile stitches without a step
def build_backdrop():
    R = 300.0
    step = 4.0
    n = int(2 * R / step)
    verts = []
    idx = {}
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
    mat = bpy.data.materials.get("R01_Ground")
    me.materials.append(mat)
    ob = bpy.data.objects.new("Backdrop", me)
    bpy.context.scene.collection.objects.link(ob)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co.x / 7.0, co.y / 7.0)
    return ob


if not QUICK:
    build_backdrop()
    world = sc.world
    nt = world.node_tree
    out = [n for n in nt.nodes if n.type == "OUTPUT_WORLD"][0]
    if "--vol" in argv:
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Density"].default_value = 0.0012
        vol.inputs["Anisotropy"].default_value = 0.4
        vol.inputs["Color"].default_value = (0.66, 0.72, 0.86, 1)
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])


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
    ("01_aerial", (64, -88, 86), (0, 7, 5), 40.0),
    ("02_south_bridge", (0.5, -46.5, 9.4), (0, -18, 8.6), 24.0),
    ("03_boss_arena", (13.0, -15.5, 10.8), (0, 2.0, 7.8), 24.0),
    ("04_torch_arch", (2.5, 27.0, 7.7), (0.0, 38.0, 17.5), 24.0),
]
if "--diag" in argv:
    views += [
        ("05_arena_diag", (9.0, -9.0, 12.5), (0, 1, 7.6), 28.0),
        ("07_bridgeB", (23, -40, 6.4), (-2, -28, 6.2), 42.0),
    ]

for name, loc, tgt, lens in views:
    if ONLY and ONLY not in name:
        continue
    c = cam(name, loc, tgt, lens)
    sc.camera = c
    sc.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", sc.render.filepath)
