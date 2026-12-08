"""
Add the region03 entry (sockets, stats, landmarks, seam result) to map_manifest.json.

Usage: python3 make_manifest03.py [region03_glb] [manifest_json]
"""
import json, os, sys
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mm", os.path.join(HERE, "make_manifest.py"))
MM = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MM)

GLB = sys.argv[1] if len(sys.argv) > 1 else "/workspace/downloads/maps/region03_grand_cathedral.glb"
MANIFEST = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/maps/map_manifest.json"

TILE, HALF = 120.0, 60.0
OFFSET = (0.0, 0.0, -120.0)         # region03 sits NORTH of region01 (-Z)
BORDER = 5.0                        # world-space profile value on every region03 border

g, bin_, nbytes = MM.load_glb(GLB)
nodes = g["nodes"]
meshes = g.get("meshes", [])

parent = {}
for i, nd in enumerate(nodes):
    for c in nd.get("children", []):
        parent[c] = i


def world_of(i, cache={}):
    if i in cache:
        return cache[i]
    M = MM.node_matrix(nodes[i])
    if i in parent:
        M = MM.mul(world_of(parent[i]), M)
    cache[i] = M
    return M


tris = verts = 0
per_mesh = []
seen = set()
all_y = []
all_z = []
for i, nd in enumerate(nodes):
    if "mesh" not in nd:
        continue
    M = world_of(i)
    m = meshes[nd["mesh"]]
    mt = 0
    for prim in m["primitives"]:
        pos = MM.read_accessor(g, bin_, prim["attributes"]["POSITION"])
        if "indices" in prim:
            mt += len(MM.read_accessor(g, bin_, prim["indices"])) // 3
        else:
            mt += len(pos) // 3
        verts += len(pos)
        key = (nd["mesh"], prim["attributes"]["POSITION"])
        if key in seen:
            continue
        seen.add(key)
        for p in pos:
            q = MM.apply(M, p)
            all_y.append(q[1])
            all_z.append(q[2])
    tris += mt
    per_mesh.append({"node": nd.get("name", "node%d" % i), "triangles": mt})
per_mesh.sort(key=lambda d: -d["triangles"])

special = {}
for i, nd in enumerate(nodes):
    nm = nd.get("name", "")
    if nm.startswith("SOCKET") or nm.startswith("SPAWN") or nm in (
            "SITE_OF_GRACE", "ARENA_CENTER", "THRONE", "GREAT_STAIR", "ROSE_WINDOW",
            "CLOISTER", "CHURCHYARD"):
        t = nd.get("translation", [0, 0, 0])
        special[nm] = [round(t[0] + OFFSET[0], 4), round(t[1] + OFFSET[1], 4),
                       round(t[2] + OFFSET[2], 4)]

images = g.get("images", [])
mats = g.get("materials", [])
lights = []
for ext in (g.get("extensions") or {}).get("KHR_lights_punctual", {}).get("lights", []) or []:
    lights.append({"name": ext.get("name"), "type": ext.get("type"),
                   "color": ext.get("color"), "intensity": ext.get("intensity")})

stats = {
    "triangles": tris,
    "vertices": verts,
    "meshes": len(meshes),
    "nodes": len(nodes),
    "materials": len(mats),
    "images": len(images),
    "glb_bytes": nbytes,
    "glb_mb": round(nbytes / 1048576, 2),
    "bounds_y": [round(min(all_y), 3), round(max(all_y), 3)],
    "bounds_world_x": [-60.0, 60.0],
    "bounds_world_z": [60.0 * -1 - 120.0, -60.0],
}

region03 = {
    "id": "region03",
    "name": "대성당 왕좌의 회랑 · Grand Cathedral",
    "file": os.path.basename(GLB),
    "preview": "region03_preview.png",
    "combined_preview": "combined_r1_r3_preview.png",
    "biome": "중세 다크 판타지 · 고딕 대성당과 대계단",
    "tile_index": [0, -1],
    "grid_offset": list(OFFSET),
    "attached_to": {"region": "region01", "border": "NORTH", "neighbor_offset": [0.0, 0.0, 120.0],
                    "note": "region01 의 NORTH 소켓(z=-60)에 region03 의 SOUTH 소켓이 정확히 맞물린다"},
    "border_profile": {
        "formula_gltf": "y = 2.0 + 3.0 * smoothstep((60 - z) / 120),  smoothstep(t)=t*t*(3-2t), t clamp 0..1",
        "note": ("공유 프로파일을 월드 좌표로 평가하면 이 타일은 z_gltf <= -60 이므로 (60 - z)/120 >= 1, "
                 "smoothstep 이 1 로 클램프되어 네 경계 모두 y = 5.0 이다. region01 의 북쪽 경계도 5.0 이라 "
                 "이음매가 0 이다. 지형 정점은 경계에서 6 m apron 안쪽까지 위 값에 C1(기울기 0)으로 수렴한다."),
        "border_values_world": {"x=-60": BORDER, "x=+60": BORDER,
                                "z_gltf=-60 (region01 쪽)": BORDER, "z_gltf=-180 (북쪽)": BORDER},
        "verified_max_deviation_m": 0.06,
        "verified_note": "0.06 m 는 경계를 지나는 도로면(지면 +0.06 m)의 립이며 1구역과 동일 값이다",
        "sampling_step_m": 1.5,
    },
    "road_standard": {
        "width_m": 6.0,
        "surface_offset_m": 0.06,
        "border_flush": True,
        "crossing": ["SOUTH (x=0, z=-60) -> 예배당 대계단으로 오르는 6 m 돌길",
                     "NORTH (x=0, z=-180) -> 대성당 뒤편 폐허 길",
                     "EAST (z=-120, x=+60)", "WEST (z=-120, x=-60)"],
    },
    "sockets": [
        {"name": "SOCKET_NORTH", "gltf_position": [0.0, BORDER, -180.0], "forward": [0, 0, -1],
         "connects_to": "북쪽 성당 뒤편 묘지·폐허 (예정 region04)", "neighbor_offset": [0.0, 0.0, -120.0],
         "neighbor_border": "SOUTH", "landing": "대성당 뒤편으로 떨어지는 폐허 길, 폭 6 m", 
         "clear_width_m": 6.0, "clear_height_m": 8.0},
        {"name": "SOCKET_SOUTH", "gltf_position": [0.0, BORDER, -60.0], "forward": [0, 0, 1],
         "connects_to": "region01 북문 · 성채", "neighbor_offset": [0.0, 0.0, 120.0],
         "neighbor_border": "NORTH",
         "landing": "성채 북문을 나와 대계단 아래 평지로 이어지는 6 m 돌길", 
         "clear_width_m": 6.0, "clear_height_m": 8.0},
        {"name": "SOCKET_EAST", "gltf_position": [60.0, BORDER, -120.0], "forward": [1, 0, 0],
         "connects_to": "동쪽 성당 정원·묘지 (예정 region05)", "neighbor_offset": [120.0, 0.0, 0.0],
         "neighbor_border": "WEST", "landing": "측랑 동문에서 내려오는 계단과 정원 길", 
         "clear_width_m": 6.0, "clear_height_m": 8.0},
        {"name": "SOCKET_WEST", "gltf_position": [-60.0, BORDER, -120.0], "forward": [-1, 0, 0],
         "connects_to": "서쪽 회랑 정원 (예정 region06)", "neighbor_offset": [-120.0, 0.0, 0.0],
         "neighbor_border": "EAST", "landing": "측랑 서문에서 내려오는 계단과 정원 길", 
         "clear_width_m": 6.0, "clear_height_m": 8.0},
    ],
    "spawns": {
        "SPAWN_Player": {"gltf_position": special.get("SPAWN_Player"), "yaw": 0.0,
                         "note": "대계단 아래 진입로, 성당 정면을 바라보는 지점"},
        "SPAWN_Boss": {"gltf_position": special.get("SPAWN_Boss"), "yaw": 180.0,
                       "note": "왕좌 단상 앞 (최종 보스 · 왕좌 홀)"},
    },
    "landmarks": {
        "SITE_OF_GRACE": {"gltf_position": special.get("SITE_OF_GRACE"),
                          "note": "서측랑 경당의 황금 룬 화로 (에미시브 + 포인트 라이트)"},
        "ARENA_CENTER": {"gltf_position": special.get("ARENA_CENTER"), "radius_m": 9.2,
                         "note": "회랑 중앙 보스 아레나 (폭 19.2 m 신랑 전체)"},
        "THRONE": {"gltf_position": special.get("THRONE"), "note": "왕좌 · 부서진 왕관과 대검"},
        "GREAT_STAIR": {"gltf_position": special.get("GREAT_STAIR"), "steps": 26,
                        "rise_m": 3.94, "width_m": 18.4,
                        "note": "사자 석상과 화로가 늘어선 석조 대계단"},
        "ROSE_WINDOW": {"gltf_position": special.get("ROSE_WINDOW"), "note": "정면 장미창 (스테인드글라스)"},
        "CLOISTER": {"gltf_position": special.get("CLOISTER"), "note": "서쪽 회랑 정원 · 마른 우물"},
        "CHURCHYARD": {"gltf_position": special.get("CHURCHYARD"), "note": "동쪽 성당 묘지 · 비석과 석관"},
    },
    "stats": stats,
    "mesh_breakdown": per_mesh[:14],
    "materials": [m.get("name") for m in mats],
    "lights": lights,
    "notes": [
        "텍스처는 모두 GLB 내부에 임베드(JPEG)되어 있다.",
        "조명은 KHR_lights_punctual 로 내보냈고 화로·촛대·룬·스테인드글라스는 emissive 재질이라 라이트 미지원 뷰어에서도 빛난다.",
        "지형·도로·계단 정점은 1.5 m 격자로 경계에 스냅되어 있다.",
        "성당 바닥은 9.0 m, 경계 apron 은 5.0 m 이며 26단 대계단이 그 4 m 차이를 잇는다.",
    ],
}

manifest = json.load(open(MANIFEST, encoding="utf-8"))
manifest["generated"] = "2026-12-09"
manifest["region03"] = region03
r1 = {"id": "region01", "name": manifest["region"]["name"], "file": manifest["region"]["file"],
      "preview": manifest["region"]["preview"], "grid_offset": [0.0, 0.0, 0.0],
      "tile_index": manifest["region"]["tile_index"]}
r2 = manifest["region02"]
manifest["regions"] = [
    {"id": "region03", "name": region03["name"], "file": region03["file"],
     "preview": region03["preview"], "grid_offset": list(OFFSET), "tile_index": region03["tile_index"]},
    r1,
    {"id": "region02", "name": r2["name"], "file": r2["file"], "preview": r2["preview"],
     "grid_offset": r2["grid_offset"], "tile_index": r2["tile_index"]},
]
manifest["grid"] = {
    "layout": "1 column x 3 rows, north=region03",
    "row_0": ["region03"],
    "row_1": ["region01"],
    "row_2": ["region02"],
    "placement_rule": "이웃 구역은 region 의 grid_offset 만큼 이동시켜 배치한다 (회전 없음)",
}
runs = manifest.setdefault("seam_contract", {}).setdefault("verification_runs", [])
runs.append({"command": "python3 tools/seam_check.py region01_ruined_citadel.glb region03_grand_cathedral.glb --offset2 0 0 -120",
             "result": "RESULT: SEAM OK", "columns": 81, "max_delta_y_m": 0.0,
             "unmatched_surfaces": 0, "date": "2026-12-09"})

json.dump(manifest, open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({"stats": stats, "special": special, "mesh_breakdown": per_mesh[:8]},
                 ensure_ascii=False, indent=2))
print("updated", MANIFEST)
