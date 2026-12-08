"""
Inspect region01 GLB: node/socket table, triangle stats, embedded textures,
then write downloads/maps/map_manifest.json and verify the border seam.

Usage: python3 make_manifest.py [glb_path] [out_json]
"""
import json, os, struct, sys, math

GLB = sys.argv[1] if len(sys.argv) > 1 else "/workspace/downloads/maps/region01_ruined_citadel.glb"
OUTJSON = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/maps/map_manifest.json"

TILE = 120.0
HALF = 60.0


def load_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF", "not a glb"
    off = 12
    js, bin_ = None, None
    while off < length:
        clen, ctype = struct.unpack_from("<I4s", data, off)
        chunk = data[off + 8: off + 8 + clen]
        if ctype.strip(b"\x00") == b"JSON":
            js = json.loads(chunk.decode("utf-8"))
        elif ctype.strip(b"\x00") == b"BIN":
            bin_ = chunk
        off += 8 + clen + (-clen % 4)
    return js, bin_, len(data)


COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_accessor(g, bin_, idx):
    acc = g["accessors"][idx]
    bv = g["bufferViews"][acc["bufferView"]]
    fmt, size = COMP[acc["componentType"]]
    n = NCOMP[acc["type"]]
    stride = bv.get("byteStride") or (size * n)
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    out = []
    for i in range(acc["count"]):
        o = start + i * stride
        out.append(struct.unpack_from("<" + fmt * n, bin_, o))
    return out


def node_matrix(nd):
    if "matrix" in nd:
        m = nd["matrix"]
        return [[m[0], m[4], m[8], m[12]],
                [m[1], m[5], m[9], m[13]],
                [m[2], m[6], m[10], m[14]],
                [m[3], m[7], m[11], m[15]]]
    t = nd.get("translation", [0, 0, 0])
    r = nd.get("rotation", [0, 0, 0, 1])
    s = nd.get("scale", [1, 1, 1])
    x, y, z, w = r
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    M = [[R[i][j] * s[j] for j in range(3)] + [t[i]] for i in range(3)]
    M.append([0, 0, 0, 1])
    return M


def mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def apply(M, p):
    return [sum(M[i][k] * (p[k] if k < 3 else 1.0) for k in range(4)) for i in range(3)]


def plain(z):
    t = max(0.0, min(1.0, (60.0 - z) / 120.0))
    return 2.0 + 3.0 * (t * t * (3 - 2 * t))


def main():
    g, bin_, nbytes = load_glb(GLB)
    nodes = g["nodes"]
    meshes = g.get("meshes", [])

    # world matrices
    world = {}
    parent = {}
    for i, nd in enumerate(nodes):
        for c in nd.get("children", []):
            parent[c] = i

    def world_of(i):
        if i in world:
            return world[i]
        M = node_matrix(nodes[i])
        if i in parent:
            M = mul(world_of(parent[i]), M)
        world[i] = M
        return M

    tris = 0
    verts = 0
    per_mesh = []
    border_pts = []      # (x, y, z) of vertices lying exactly on a border plane
    all_x = []
    all_y = []
    seen_pos = set()
    for i, nd in enumerate(nodes):
        if "mesh" not in nd:
            continue
        M = world_of(i)
        m = meshes[nd["mesh"]]
        mt = 0
        for prim in m["primitives"]:
            pos = read_accessor(g, bin_, prim["attributes"]["POSITION"])
            if "indices" in prim:
                idx = read_accessor(g, bin_, prim["indices"])
                mt += len(idx) // 3
            else:
                mt += len(pos) // 3
            verts += len(pos)
            key = (nd["mesh"], prim["attributes"]["POSITION"])
            if key in seen_pos:
                continue
            seen_pos.add(key)
            for p in pos:
                q = apply(M, p)
                all_x.append(q[0])
                all_y.append(q[1])
                for ax in (0, 2):
                    v = q[ax]
                    if abs(abs(v) - HALF) < 2e-3:
                        border_pts.append(q)
                        break
        tris += mt
        per_mesh.append({"node": nd.get("name", "node%d" % i), "triangles": mt})
    per_mesh.sort(key=lambda d: -d["triangles"])

    # border seam verification
    devs = {}
    for name, sel in (("x=+60", lambda q: abs(q[0] - HALF) < 2e-3),
                      ("x=-60", lambda q: abs(q[0] + HALF) < 2e-3),
                      ("z=+60", lambda q: abs(q[2] - HALF) < 2e-3),
                      ("z=-60", lambda q: abs(q[2] + HALF) < 2e-3)):
        pts = [q for q in border_pts if sel(q)]
        if not pts:
            devs[name] = {"verts": 0, "max_dev": None}
            continue
        mx = max(abs(q[1] - plain(q[2])) for q in pts)
        devs[name] = {"verts": len(pts), "max_dev_m": round(mx, 5)}

    # sockets / empties
    special = {}
    for i, nd in enumerate(nodes):
        nm = nd.get("name", "")
        if nm.startswith("SOCKET") or nm.startswith("SPAWN") or nm in ("SITE_OF_GRACE", "ARENA_CENTER"):
            t = nd.get("translation", [0, 0, 0])
            special[nm] = [round(t[0], 4), round(t[1], 4), round(t[2], 4)]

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
        "bounds_x": [round(min(all_x), 3), round(max(all_x), 3)],
        "bounds_y": [round(min(all_y), 3), round(max(all_y), 3)],
    }

    samples = [[round(z, 3), round(plain(z), 5)] for z in range(-60, 61, 1)]
    checksum = 0
    for z, y in samples:
        checksum = (checksum * 131 + int(round(y * 10000))) & 0xFFFFFFFF

    manifest = {
        "schema": "pickle.region-map-manifest/1",
        "generated": "2026-12-09",
        "region": {
            "id": "region01",
            "name": "중세 폐허 성채 · Ruined Citadel",
            "file": os.path.basename(GLB),
            "preview": "region01_preview.png",
            "biome": "중세 다크 판타지 · 폐허 성채",
            "tile_index": [0, 0],
            "grid_offset": [0.0, 0.0, 0.0],
        },
        "coordinate_system": {
            "format": "glTF 2.0 (GLB), Y-up",
            "up": "+Y",
            "north": "-Z",
            "east": "+X",
            "units": "meters",
            "tile_size": [TILE, TILE],
            "tile_bounds_x": [-HALF, HALF],
            "tile_bounds_z": [-HALF, HALF],
            "origin": "타일 중심. 지면 기준선은 경계 프로파일 참조",
        },
        "border_profile": {
            "description": "4개 경계 지면 높이를 정의하는 단일 연속 함수. 이웃 구역도 같은 함수를 그대로 구현하면 경계선 정점이 1:1로 일치해 틈·겹침·단차가 0이 된다.",
            "formula_gltf": "y = 2.0 + 3.0 * smoothstep((60 - z) / 120),  smoothstep(t)=t*t*(3-2t), t clamp 0..1",
            "formula_blender": "y = 2.0 + 3.0 * smoothstep((y_blender + 60) / 120)  (Blender Y-up 아날로그)",
            "applies_to": "x = -60, x = +60, z = -60, z = +60 (네 경계 전부, 경계선 위의 모든 점)",
            "apron_depth_m": 6.0,
            "apron_rule": "경계에서 6m 안쪽까지는 내부 지형(절벽·해자·언덕)을 제거하고 위 함수값에 C1(기울기 0)으로 수렴시켰다. 따라서 경계선에서는 y가 정확히 함수값이다.",
            "sampling_step_m": 1.5,
            "sampling_note": "본 구역 지형 정점은 X=±60, Z=±60 에 1.5m 간격(81개)으로 스냅되어 있다. 이웃 구역이 다른 간격을 써도 위 연속 함수를 쓰면 경계선상의 점은 동일 평면 위에 놓인다.",
            "corners": [
                {"name": "NORTH_EAST", "position": [HALF, round(plain(-60), 3), -HALF]},
                {"name": "NORTH_WEST", "position": [-HALF, round(plain(-60), 3), -HALF]},
                {"name": "SOUTH_EAST", "position": [HALF, round(plain(60), 3), HALF]},
                {"name": "SOUTH_WEST", "position": [-HALF, round(plain(60), 3), HALF]},
            ],
            "samples_1m": samples,
            "checksum": "0x%08X" % checksum,
            "verified_max_deviation_m": devs,
        },
        "road_standard": {
            "width_m": 6.0,
            "surface_offset_m": 0.06,
            "border_flush": True,
            "border_flush_note": "도로면은 경계에서 지면(위 프로파일) + 0.06m. 이웃 구역도 같은 폭(6m)·같은 오프셋을 쓰면 이음매 없이 이어진다.",
            "center_offset": [0.0, 0.06, 0.0],
            "edge": "경계 통과부 좌우 1.0m는 지면과 같은 높이의 흙/자갈 어깨",
        },
        "sockets": [
            {
                "name": "SOCKET_NORTH",
                "gltf_position": [0.0, round(plain(-60), 3), -60.0],
                "forward": [0, 0, -1],
                "road_center": [0.0, round(plain(-60), 3), -60.0],
                "road_width_m": 6.0,
                "surface_y": round(plain(-60), 3),
                "connects_to": "성채 본관 · 왕좌 구역 (예정 region02)",
                "neighbor_offset": [0, 0, -120],
                "neighbor_border": "SOUTH",
                "landing": "북문 앞 평탄 광장, 성벽 안쪽으로 완만한 내리막 6m",
                "clear_width_m": 6.0,
                "clear_height_m": 8.0,
            },
            {
                "name": "SOCKET_SOUTH",
                "gltf_position": [0.0, round(plain(60), 3), 60.0],
                "forward": [0, 0, 1],
                "road_center": [0.0, round(plain(60), 3), 60.0],
                "road_width_m": 6.0,
                "surface_y": round(plain(60), 3),
                "connects_to": "들판 · 폐허 마을 (예정 region03)",
                "neighbor_offset": [0, 0, 120],
                "neighbor_border": "NORTH",
                "landing": "석조 아치 다리 남단에서 계단으로 내려온 평지, 스폰 지점",
                "clear_width_m": 6.0,
                "clear_height_m": 8.0,
            },
            {
                "name": "SOCKET_EAST",
                "gltf_position": [60.0, round(plain(0), 3), 0.0],
                "forward": [1, 0, 0],
                "road_center": [60.0, round(plain(0), 3), 0.0],
                "road_width_m": 6.0,
                "surface_y": round(plain(0), 3),
                "connects_to": "동쪽 숲길 · 돌길 (예정 region04)",
                "neighbor_offset": [120, 0, 0],
                "neighbor_border": "WEST",
                "landing": "성벽 동쪽 출입구에서 내려오는 돌계단 길",
                "clear_width_m": 6.0,
                "clear_height_m": 8.0,
            },
            {
                "name": "SOCKET_WEST",
                "gltf_position": [-60.0, round(plain(0), 3), 0.0],
                "forward": [-1, 0, 0],
                "road_center": [-60.0, round(plain(0), 3), 0.0],
                "road_width_m": 6.0,
                "surface_y": round(plain(0), 3),
                "connects_to": "서쪽 바위 협곡 · 지하 유적 입구 (예정 region05)",
                "neighbor_offset": [-120, 0, 0],
                "neighbor_border": "EAST",
                "landing": "성벽 서쪽 출입구, 바위 노두 사이로 내려가는 길",
                "clear_width_m": 6.0,
                "clear_height_m": 8.0,
            },
        ],
        "spawns": {
            "SPAWN_Player": {"gltf_position": special.get("SPAWN_Player"), "yaw": 0.0, "note": "남쪽 다리 건너편 평지. 성문(북쪽)을 바라보게 yaw 180° 로 두면 된다"},
            "SPAWN_Boss": {"gltf_position": special.get("SPAWN_Boss"), "yaw": 0.0, "note": "중앙 아레나 석판 위"},
        },
        "landmarks": {
            "SITE_OF_GRACE": {"gltf_position": special.get("SITE_OF_GRACE"), "note": "황금 룬 화로 (에미시브 + 포인트 라이트)"},
            "ARENA_CENTER": {"gltf_position": special.get("ARENA_CENTER"), "radius_m": 10.9},
            "BOSS_ARENA": {"center": [0.0, 7.8, 0.0], "radius_m": 10.9, "dais_height_m": 0.6},
            "BRIDGE_SOUTH": {"deck_y": 7.2, "span_z": [-42.0, -22.0], "width_m": 6.6, "arches": 3},
        },
        "seam_contract": {
            "rules": [
                "모든 구역은 120 x 120m, 경계 X/Z = ±60 정확히.",
                "경계 높이는 border_profile.formula_gltf 하나만 사용한다 (예외 없음).",
                "경계 6m apron 안쪽에는 지형 기복·구조물·프롭을 두지 않는다.",
                "도로는 폭 6.0m, 중심 x/z 오프셋 0, 도로면 = 지면 + 0.06m.",
                "모서리 4점은 corners 표 값을 공유한다 (인접 4구역이 같은 점을 참조).",
                "이웃 구역은 neighbor_offset 만큼 이동시켜 배치한다. 회전 없음.",
                "경계를 가로지르는 구조물(성벽·다리)은 경계에서 6m 이상 떨어뜨린다.",
            ],
            "verification": "seam_check.py 로 두 구역 GLB의 경계 정점을 비교할 수 있다.",
        },
        "stats": stats,
        "mesh_breakdown": per_mesh[:14],
        "materials": [m.get("name") for m in mats],
        "lights": lights,
        "notes": [
            "텍스처는 모두 GLB 내부에 임베드(PNG/JPEG)되어 있어 외부 파일 없이 그대로 렌더된다.",
            "조명은 KHR_lights_punctual 로 내보냈고, 화로·룬은 emissive 재질이라 라이트 미지원 뷰어에서도 빛난다.",
        ],
    }

    with open(OUTJSON, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(json.dumps({"stats": stats, "borders": devs, "special": special,
                      "mesh_breakdown": per_mesh[:8]}, ensure_ascii=False, indent=2))
    print("wrote", OUTJSON)


if __name__ == "__main__":
    main()
