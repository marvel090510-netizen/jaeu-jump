"""Re-import the exported GLB into a clean Blender and verify integrity."""
import bpy, os, sys

GLB = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/workspace/downloads/maps/region01_ruined_citadel.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)

objs = [o for o in bpy.context.scene.objects]
meshes = [o for o in objs if o.type == "MESH"]
empties = [o for o in objs if o.type == "EMPTY"]
lights = [o for o in objs if o.type == "LIGHT"]

tris = 0
minv = [1e9] * 3
maxv = [-1e9] * 3
for o in meshes:
    o.data.calc_loop_triangles()
    tris += len(o.data.loop_triangles)
    for v in o.data.vertices:
        w = o.matrix_world @ v.co
        for i in range(3):
            minv[i] = min(minv[i], w[i])
            maxv[i] = max(maxv[i], w[i])

print("=== GLB RE-IMPORT VERIFY ===")
print("objects      :", len(objs), "meshes:", len(meshes), "empties:", len(empties), "lights:", len(lights))
print("triangles    :", tris)
print("bbox blender : x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f" %
      (minv[0], maxv[0], minv[1], maxv[1], minv[2], maxv[2]))
print("tile size    : %.2f x %.2f" % (maxv[0] - minv[0], maxv[1] - minv[1]))

missing_uv, missing_mat = [], []
for o in meshes:
    if not o.data.uv_layers:
        missing_uv.append(o.name)
    if len(o.data.materials) == 0:
        missing_mat.append(o.name)
print("meshes w/o UV:", missing_uv or "none")
print("meshes w/o mat:", missing_mat or "none")

imgs = [i for i in bpy.data.images if i.name != "Render Result"]
unpacked = [i.name for i in imgs if i.packed_file is None and not i.filepath]
print("images       :", len(imgs), "unpacked/missing:", unpacked or "none")

mats = sorted({m.name for o in meshes for m in o.data.materials if m})
print("materials    :", len(mats))
print("  " + ", ".join(mats))

names = sorted(o.name for o in empties)
print("empties      :", names)

# texture resolution report
res = {}
for i in imgs:
    res[i.name] = tuple(i.size)
print("textures     :")
for k in sorted(res)[:40]:
    print("   %-34s %s" % (k, res[k]))
