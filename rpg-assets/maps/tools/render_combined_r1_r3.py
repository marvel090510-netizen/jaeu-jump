"""
Combined preview: import the exported GLBs of region01 and region03, place region03 at
the contract offset (gltf 0, 0, -120 -> blender 0, +120, 0) and render the joint.

  blender -b --factory-startup -noaudio --python render_combined_r1_r3.py -- [--quick] [--only=NAME]
"""
import bpy, math, os, sys
from mathutils import Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
OUT = "/workspace/downloads/maps"
SHOTS = os.path.join(ROOT, "shots")
os.makedirs(SHOTS, exist_ok=True)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in argv
SAMPLES = 10 if QUICK else 36
RES = (480, 270) if QUICK else (1152, 648)
ONLY = None
for a in argv:
    if a.startswith("--only="):
        ONLY = a.split("=")[1]

R1 = os.path.join(OUT, "region01_ruined_citadel.glb")
R3 = os.path.join(OUT, "region03_grand_cathedral.glb")
OFFSET_Y = 120.0           # gltf (0,0,-120) in blender coordinates

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

import build_region01 as B1
import build_region03 as B3


def shrink_images(limit=768):
    n = 0
    for im in bpy.data.images:
        try:
            if max(im.size) > limit:
                im.scale(limit, limit)
                n += 1
        except Exception:
            pass
    return n


def import_tile(path):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.context.scene.objects if o not in before]
    print("imported %-30s %3d objects, shrank %d images"
          % (os.path.basename(path), len(objs), shrink_images()))
    return objs


r1_objs = import_tile(R1)
r3_objs = import_tile(R3)
root = bpy.data.objects.new("R3_ROOT", None)
root.empty_display_size = 2.0
sc.collection.objects.link(root)
for o in r3_objs:
    if o.parent is None:
        o.parent = root
root.location.y = OFFSET_Y
print("region01 %d objects, region03 %d objects moved to blender y %+0.1f"
      % (len(r1_objs), len(r3_objs), OFFSET_Y))


def world_h(x, y):
    if y >= 60.0:
        return B3.final_h(x, y - 120.0)
    return B1.final_h(x, y)


def build_backdrop():
    RX, RY = 300.0, 400.0
    step = 8.0
    nx, ny = int(2 * RX / step), int(2 * RY / step)
    verts, idx = [], {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            x = -RX + i * step
            y = -RY + 20 + j * step
            idx[(i, j)] = len(verts)
            verts.append((x, y, world_h(x, y)))
    faces = []
    for j in range(ny):
        for i in range(nx):
            x = -RX + i * step
            y = -RY + 20 + j * step
            in1 = abs(x) < 59.5 and abs(y) < 59.5
            in3 = abs(x) < 59.5 and 60.5 < y < 179.5
            if in1 or in3:
                continue
            a = idx[(i, j)]; b = idx[(i + 1, j)]; c = idx[(i + 1, j + 1)]; d = idx[(i, j + 1)]
            faces.append((a, b, c, d))
    me = bpy.data.meshes.new("Backdrop")
    me.from_pydata(verts, [], faces)
    me.validate()
    mat = bpy.data.materials.get("R1_GrassTuft") or bpy.data.materials[0]
    for m in bpy.data.materials:
        if "Ground" in m.name or "Turf" in m.name:
            mat = m
            break
    me.materials.append(mat)
    ob = bpy.data.objects.new("Backdrop", me)
    sc.collection.objects.link(ob)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co.x / 7.0, co.y / 7.0)
    return ob


# ---------------------------------------------------------------- render setup
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.render.threads_mode = "FIXED"
sc.render.threads = 4
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = False
sc.cycles.max_bounces = 5
sc.cycles.transparent_max_bounces = 6
sc.render.resolution_x, sc.render.resolution_y = RES
sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 1.02

sc.view_layers[0].use_pass_z = True
sc.use_nodes = True
ct = sc.node_tree
ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers")
gl = ct.nodes.new("CompositorNodeGlare")
gl.glare_type = "FOG_GLOW"
gl.quality = "HIGH"
gl.threshold = 1.4
gl.size = 7
gl.mix = -0.25
cb = ct.nodes.new("CompositorNodeColorBalance")
cb.correction_method = "LIFT_GAMMA_GAIN"
cb.lift = (0.955, 0.985, 1.06)
cb.gamma = (1.01, 1.0, 0.985)
cb.gain = (1.10, 1.0, 0.92)
mr = ct.nodes.new("CompositorNodeMapRange")
mr.inputs["From Min"].default_value = 110.0
mr.inputs["From Max"].default_value = 640.0
mr.inputs["To Min"].default_value = 0.0
mr.inputs["To Max"].default_value = 0.14
fogc = ct.nodes.new("CompositorNodeMixRGB")
fogc.blend_type = "MIX"
fogc.inputs[2].default_value = (0.30, 0.325, 0.335, 1)
cp = ct.nodes.new("CompositorNodeComposite")
ct.links.new(rl.outputs["Image"], gl.inputs["Image"])
ct.links.new(gl.outputs["Image"], cb.inputs["Image"])
ct.links.new(rl.outputs["Depth"], mr.inputs["Value"])
ct.links.new(cb.outputs["Image"], fogc.inputs[1])
ct.links.new(mr.outputs["Value"], fogc.inputs["Fac"])
ct.links.new(fogc.outputs["Image"], cp.inputs["Image"])

w = bpy.data.worlds.new("World")
sc.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
outw = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
tcw = nt.nodes.new("ShaderNodeTexCoord")
sepp = nt.nodes.new("ShaderNodeSeparateXYZ")
rmp = nt.nodes.new("ShaderNodeValToRGB")
crr = rmp.color_ramp
crr.elements[0].position = 0.0
crr.elements[0].color = (0.060, 0.068, 0.082, 1)
crr.elements[1].position = 0.55
crr.elements[1].color = (0.34, 0.35, 0.35, 1)
m1 = crr.elements.new(0.24)
m1.color = (0.145, 0.155, 0.165, 1)
m2 = crr.elements.new(0.68)
m2.color = (0.26, 0.275, 0.285, 1)
m3 = crr.elements.new(1.0)
m3.color = (0.095, 0.115, 0.155, 1)
nt.links.new(tcw.outputs["Generated"], sepp.inputs["Vector"])
nt.links.new(sepp.outputs["Z"], rmp.inputs["Fac"])
nt.links.new(rmp.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.95
nt.links.new(bg.outputs["Background"], outw.inputs["Surface"])

if not QUICK:
    build_backdrop()


def cam(name, loc, tgt, lens=38.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    d = Vector(tgt) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(ob)
    return ob


views = [
    ("01_combined_aerial", (128, -56, 168), (4, 62, 4), 38.0),
    ("02_gate_from_r1", (26.0, 44.0, 22.0), (0.0, 86.0, 10.0), 40.0),
    ("03_gate_from_r3", (2.0, 78.0, 7.6), (0.0, 52.0, 9.0), 32.0),
    ("04_cathedral_from_gate", (0.0, 62.0, 8.4), (0.0, 110.0, 26.0), 30.0),
]
if QUICK:
    views = views[:2]

for name, loc, tgt, lens in views:
    if ONLY and ONLY not in name:
        continue
    c = cam(name, loc, tgt, lens)
    sc.camera = c
    sc.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", sc.render.filepath)
