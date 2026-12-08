"""Render the 4 inspection shots of region02 and build the 2x2 montage."""
import bpy, bmesh, math, os, sys
from mathutils import Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
BLEND = os.path.join(ROOT, "region02.blend")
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
import build_region02 as B

sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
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

# bloom on lanterns / grace / runes  +  distance mist (compositor, no fog volume:
# an infinite world volume swallows the sky light and renders the scene black)
sc.view_layers[0].use_pass_z = True
sc.use_nodes = True
ct = sc.node_tree
ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers")
gl = ct.nodes.new("CompositorNodeGlare")
gl.glare_type = "FOG_GLOW"
gl.quality = "HIGH"
gl.threshold = 1.1
gl.size = 7
gl.mix = -0.30
cb = ct.nodes.new("CompositorNodeColorBalance")
cb.correction_method = "LIFT_GAMMA_GAIN"
cb.lift = (0.955, 0.985, 1.06)
cb.gamma = (1.01, 1.0, 0.985)
cb.gain = (1.10, 1.0, 0.92)
mr = ct.nodes.new("CompositorNodeMapRange")
mr.inputs["From Min"].default_value = 40.0
mr.inputs["From Max"].default_value = 340.0
mr.inputs["To Min"].default_value = 0.0
mr.inputs["To Max"].default_value = 0.30
fogc = ct.nodes.new("CompositorNodeMixRGB")
fogc.blend_type = "MIX"
fogc.inputs[2].default_value = (0.275, 0.295, 0.305, 1)
mk = ct.nodes.new("CompositorNodeEllipseMask")
mk.width, mk.height = 1.05, 1.05
bl = ct.nodes.new("CompositorNodeBlur")
bl.size_x = bl.size_y = 220
mul = ct.nodes.new("CompositorNodeMixRGB")
mul.blend_type = "MULTIPLY"
mul.inputs["Fac"].default_value = 0.55
mixv = ct.nodes.new("CompositorNodeMixRGB")
mixv.blend_type = "MIX"
mixv.inputs["Fac"].default_value = 0.62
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
    """render-only apron around the tile so the shot reads as open world"""
    R = 300.0
    step = 4.0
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
    mat = bpy.data.materials.get("R2_SwampMud")
    me.materials.append(mat)
    ob = bpy.data.objects.new("Backdrop", me)
    bpy.context.scene.collection.objects.link(ob)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co.x / 7.0, co.y / 7.0)
    return ob


if not QUICK and "--nobd" not in argv:
    build_backdrop()

# ---- darker, misty sky: a bright horizon bleaches the water into pale concrete
world = sc.world
nt = world.node_tree
nt.nodes.clear()
outw = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
tcw = nt.nodes.new("ShaderNodeTexCoord")
sepp = nt.nodes.new("ShaderNodeSeparateXYZ")
rmp = nt.nodes.new("ShaderNodeValToRGB")
crr = rmp.color_ramp
crr.elements[0].position = 0.0
crr.elements[0].color = (0.055, 0.062, 0.074, 1)
crr.elements[1].position = 0.55
crr.elements[1].color = (0.30, 0.315, 0.315, 1)
mid1 = crr.elements.new(0.24)
mid1.color = (0.135, 0.145, 0.155, 1)
mid2 = crr.elements.new(0.68)
mid2.color = (0.235, 0.250, 0.265, 1)
top = crr.elements.new(1.0)
top.color = (0.085, 0.100, 0.135, 1)
noisew = nt.nodes.new("ShaderNodeTexNoise")
noisew.inputs["Scale"].default_value = 2.2
noisew.inputs["Detail"].default_value = 5.0
nt.links.new(tcw.outputs["Generated"], sepp.inputs["Vector"])
nt.links.new(sepp.outputs["Z"], rmp.inputs["Fac"])
nt.links.new(tcw.outputs["Generated"], noisew.inputs["Vector"])
mixw = nt.nodes.new("ShaderNodeMix")
mixw.data_type = "RGBA"
mixw.inputs["Factor"].default_value = 0.35
nt.links.new(rmp.outputs["Color"], mixw.inputs[6])
nt.links.new(noisew.outputs["Fac"], mixw.inputs[7])
nt.links.new(mixw.outputs[2], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.85
nt.links.new(bg.outputs["Background"], outw.inputs["Surface"])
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
    ("01_aerial", (72, -92, 66), (0, -4, 3), 36.0),
    ("02_village_street", (6.0, -20.0, 4.3), (-2.0, 14.0, 3.4), 30.0),
    ("03_swamp_bridge", (-29.0, 13.0, 4.7), (-42.0, 11.4, 2.3), 32.0),
    ("04_chapel_grace", (-46.0, 40.0, 11.0), (-30.0, 26.0, 5.0), 28.0),
]
if "--diag" in argv:
    views += [
        ("05_square", (10.0, -8.0, 3.4), (2.0, 4.0, 2.6), 26.0),
        ("06_graveyard", (17.0, 12.0, 4.2), (28.0, 26.0, 3.0), 34.0),
    ]

for name, loc, tgt, lens in views:
    if ONLY and ONLY not in name:
        continue
    c = cam(name, loc, tgt, lens)
    sc.camera = c
    sc.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", sc.render.filepath)
