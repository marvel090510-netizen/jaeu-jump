"""
Add the region02 entry (sockets, stats, landmarks, seam result) to map_manifest.json.

Usage: python3 make_manifest02.py [region02_glb] [manifest_json]
"""
import json, os, struct, sys
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mm", os.path.join(HERE, "make_manifest.py"))
MM = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MM)

GLB = sys.argv[1] if len(sys.argv) > 1 else "/workspace/downloads/maps/region02_blighted_village.glb"
MANIFEST = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/maps/map_manifest.json"

TILE, HALF = 120.0, 60.0
OFFSET = (0.0, 0.0, 120.0)          # region02 sits south of region01 (+Z)
BORDER = 2.0                        # world-space profile value on every region02 border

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
            all_y.append(MM.apply(M, p)[1])
    tris += mt
    per_mesh.append({"node": nd.get("name", "node%d" % i), "triangles": mt})
per_mesh.sort(key=lambda d: -d["triangles"])

special = {}
for i, nd in enumerate(nodes):
    nm = nd.get("name", "")
    if nm.startswith("SOCKET") or nm.startswith("SPAWN") or nm in (
            "SITE_OF_GRACE", "SQUARE_CENTER", "BROKEN_BRIDGE", "CHAPEL_TOWER"):
        t = nd.get("translation", [0, 0, 0])
        special[nm] = [round(t[0] + OFFSET[0], 4), round(t[1] + OFFSET[1], 4), round(t[2] + OFFSET[2], 4)]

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
    "bounds_world_z": [60.0, 180.0],
}

region02 = {
    "id": "region02",
    "name": "늪지대와 중세 폐허 마을 · Blighted Village",
    "file": os.path.basename(GLB),
    "preview": "region02_preview.png",
    "combined_preview": "combined_r1_r2_preview.png",
    "biome": "중세 다크 판타지 · 늪지 폐허 마을",
    "tile_index": [0, 1],
    "grid_offset": list(OFFSET),
    "attached_to": {"region": "region01", "border": "SOUTH", "neighbor_offset": [0.0, 0.0, -120.0],
                    "note": "region01 의 SOUTH 소켓(z=+60)에 region02 의 NORTH 소켓이 정확히 맞물린다"},
    "border_profile": {
        "formula_gltf": "y = 2.0 + 3.0 * smoothstep((60 - z) / 120),  smoothstep(t)=t*t*(3-2t), t clamp 0..1",
        "note": ("공유 프로파일을 월드 좌표로 평가하면 이 타일은 z_gltf >= 60 이므로 네 경계 모두 정확히 y = 2.0 이다. "
                 "지형 정점은 경계에서 6 m apron 안쪽까지 위 값에 C1(기울기 0)으로 수렴한다."),
        "border_values_world": {"x=-60": BORDER, "x=+60": BORDER, "z_gltf=+60 (region01 쪽)": BORDER,
                                "z_gltf=+180 (남쪽)": BORDER},
        "verified_max_deviation_m": 0.06,
        "verified_note": "0.06 m 는 경계를 지나는 도로면(지면 +0.06 m)의 립이며 1구역과 동일 값이다",
        "sampling_step_m": 1.5,
    },
    "road_standard": {
        "width_m": 6.0,
        "surface_offset_m": 0.06,
        "border_flush": True,
        "crossing": ["NORTH (x=0, z=+60) -> 남북 종주 돌길", "SOUTH (x=0, z=+180)",
                     "EAST (z=+120, x=+60)", "WEST (z=+120, x=-60)"],
    },
    "sockets": [
        {"name": "SOCKET_NORTH", "gltf_position": [0.0, BORDER, 60.0], "forward": [0, 0, -1],
         "connects_to": "region01 남쪽 성문·다리", "neighbor_offset": [0.0, 0.0, -120.0],
         "neighbor_border": "SOUTH", "landing": "성채 남문에서 내려온 돌길이 늪지 돌둑길로 이어지는 지점",
         "clear_width_m": 6.0, "clear_height_m": 8.0},
        {"name": "SOCKET_SOUTH", "gltf_position": [0.0, BORDER, 180.0], "forward": [0, 0, 1],
         "connects_to": "남쪽 심층 늪 (예정 region03)", "neighbor_offset": [0.0, 0.0, 120.0],
         "neighbor_border": "NORTH", "landing": "남쪽 늪길 종점, 폭 6 m 돌길이 그대로 이어진다",
         "clear_width_m": 6.0, "clear_height_m": 8.0},
        {"name": "SOCKET_EAST", "gltf_position": [60.0, BORDER, 120.0], "forward": [1, 0, 0],
         "connects_to": "동쪽 이끼 바위 지대 (예정 region04)", "neighbor_offset": [120.0, 0.0, 0.0],
         "neighbor_border": "WEST", "landing": "마을 동서 대로가 늪지를 건너는 지점",
         "clear_width_m": 6.0, "clear_height_m": 8.0},
        {"name": "SOCKET_WEST", "gltf_position": [-60.0, BORDER, 120.0], "forward": [-1, 0, 0],
         "connects_to": "서쪽 물안개 습지 (예정 region05)", "neighbor_offset": [-120.0, 0.0, 0.0],
         "neighbor_border": "EAST", "landing": "서쪽 대로가 얕은 늪을 stone causeway 로 지나는 지점",
         "clear_width_m": 6.0, "clear_height_m": 8.0},
    ],
    "spawns": {
        "SPAWN_Player": {"gltf_position": special.get("SPAWN_Player"), "yaw": 180.0,
                         "note": "북쪽 진입로에서 남쪽 마을을 바라보는 지점"},
        "SPAWN_Boss": {"gltf_position": special.get("SPAWN_Boss"), "yaw": 0.0,
                       "note": "예배당 제단 앞 (보스전 사용 시)"},
    },
    "landmarks": {
        "SITE_OF_GRACE": {"gltf_position": special.get("SITE_OF_GRACE"),
                          "note": "예배당 내부 제단 앞 황금 룬 화로 (에미시브 + 포인트 라이트)"},
        "SQUARE_CENTER": {"gltf_position": special.get("SQUARE_CENTER"), "radius_m": 8.6,
                          "note": "마을 광장 포장 원, 우물·표지판·노점"},
        "BROKEN_BRIDGE": {"gltf_position": special.get("BROKEN_BRIDGE"), "deck_y": 2.62,
                          "span_x": [-41.0, -31.5], "note": "무너진 목교, 중앙 plank 결손 + 난간 붕괴"},
        "CHAPEL_TOWER": {"gltf_position": special.get("CHAPEL_TOWER"), "note": "종탑 잔해, 종은 땅에 떨어져 있음"},
        "WATERMILL": {"gltf_position": [-50.0, 2.0, 135.0], "note": "물레방아 폐허 (수차 반쯤 물에 잠김)"},
        "VILLAGE": {"gltf_position": [-1.0, 2.4, 114.0], "note": "반쯤 무너진 half-timbered 가옥 6채 + 헛간"},
        "GRAVEYARD": {"gltf_position": [28.0, 2.6, 94.0], "note": "철제 울타리·석관·비석 묘지"},
    },
    "stats": stats,
    "mesh_breakdown": per_mesh[:14],
    "materials": [m.get("name") for m in mats],
    "lights": lights,
    "notes": [
        "텍스처는 모두 GLB 내부에 임베드(PNG/JPEG)되어 있다.",
        "조명은 KHR_lights_punctual 로 내보냈고 화로·랜턴·룬은 emissive 재질이라 라이트 미지원 뷰어에서도 빛난다.",
        "지형·도로·수면 정점은 1.5 m 격자로 경계에 스냅되어 있다.",
    ],
}

manifest = json.load(open(MANIFEST, encoding="utf-8"))
manifest["generated"] = "2026-12-09"
manifest["region02"] = region02
manifest["regions"] = [
    {"id": "region01", "name": manifest["region"]["name"], "file": manifest["region"]["file"],
     "preview": manifest["region"]["preview"], "grid_offset": [0.0, 0.0, 0.0],
     "tile_index": manifest["region"]["tile_index"]},
    {"id": "region02", "name": region02["name"], "file": region02["file"],
     "preview": region02["preview"], "grid_offset": list(OFFSET), "tile_index": region02["tile_index"]},
]
manifest["grid"] = {
    "layout": "1 column x 2 rows, north=region01",
    "row_0": ["region01"],
    "row_1": ["region02"],
    "placement_rule": "이웃 구역은 region 의 grid_offset 만큼 이동시켜 배치한다 (회전 없음)",
}
manifest.setdefault("seam_contract", {})["verification_runs"] = [
    {"command": "python3 tools/seam_check.py region01_ruined_citadel.glb region02_blighted_village.glb --offset2 0 0 120",
     "result": "RESULT: SEAM OK", "columns": 81, "max_delta_y_m": 0.0,
     "unmatched_surfaces": 0, "date": "2026-12-09"},
]

json.dump(manifest, open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({"stats": stats, "special": special, "mesh_breakdown": per_mesh[:6]},
                 ensure_ascii=False, indent=2))
print("updated", MANIFEST)
