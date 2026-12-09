/* ══════════════════════════════════════════════════════════════════
   world.js — region streaming, heightfield cache, wall colliders
   구역 GLB(120m 타일)를 매니페스트 기반으로 배치하고,
   로드 시 1회 지형 높이 그리드 + 성벽 밴드를 추출해 O(1) 판정한다.
   (매 프레임 Raycaster 금지 — iPhone WebGL 예산)
   ══════════════════════════════════════════════════════════════════ */
import * as THREE from 'three';
import { GLTFLoader } from '../vendor/three/examples/jsm/loaders/GLTFLoader.js';

const MANIFEST_URL = '../rpg-assets/maps/map_manifest.json';
const MAP_BASE = '../rpg-assets/maps/';

/* heightfield resolution */
const CELL = 0.5;
const MAX_LAYERS = 8;
const LAYER_MERGE = 0.22;     // 이내 면은 같은 층으로 병합
const WALL_DILATE = 1;        // 플레이어 반경 보정(셀)

const NO_WALL = ['Grass', 'Props_Grass', 'SiteOfGrace', 'Braziers', 'Brazier', 'Light'];

/* ── collision grid ─────────────────────────────────────────────── */
class CollisionGrid {
  constructor(minX, maxX, minZ, maxZ) {
    this.minX = minX; this.minZ = minZ;
    this.nx = Math.ceil((maxX - minX) / CELL) + 1;
    this.nz = Math.ceil((maxZ - minZ) / CELL) + 1;
    const n = this.nx * this.nz;
    this.layers = new Float32Array(n * MAX_LAYERS).fill(-9999);
    this.count = new Uint8Array(n);
    this.wallMin = new Float32Array(n).fill(9999);
    this.wallMax = new Float32Array(n).fill(-9999);
    this.wallFlag = new Uint8Array(n);
  }

  idx(ix, iz) { return iz * this.nx + ix; }

  _push(i, y) {
    const c = this.count[i];
    const base = i * MAX_LAYERS;
    const L = this.layers;
    // merge into an existing layer if close
    for (let k = 0; k < c; k++) {
      const v = L[base + k];
      if (Math.abs(v - y) <= LAYER_MERGE) {
        if (y > v) L[base + k] = y;
        return;
      }
    }
    if (c < MAX_LAYERS) {
      let k = c;
      // insertion sort (descending)
      while (k > 0 && L[base + k - 1] < y) { L[base + k] = L[base + k - 1]; k--; }
      L[base + k] = y;
      this.count[i] = c + 1;
    } else if (y > L[base + MAX_LAYERS - 1]) {
      L[base + MAX_LAYERS - 1] = y;
      // re-sort tail
      let k = MAX_LAYERS - 1;
      while (k > 0 && L[base + k - 1] < L[base + k]) {
        const t = L[base + k]; L[base + k] = L[base + k - 1]; L[base + k - 1] = t; k--;
      }
    }
  }

  addTriangle(ax, ay, az, bx, by, bz, cx, cy, cz, nx, ny, nz, wallSide) {
    const minX = Math.min(ax, bx, cx), maxX = Math.max(ax, bx, cx);
    const minZ = Math.min(az, bz, cz), maxZ = Math.max(az, bz, cz);
    const i0 = Math.max(0, Math.floor((minX - this.minX) / CELL));
    const i1 = Math.min(this.nx - 1, Math.ceil((maxX - this.minX) / CELL));
    const j0 = Math.max(0, Math.floor((minZ - this.minZ) / CELL));
    const j1 = Math.min(this.nz - 1, Math.ceil((maxZ - this.minZ) / CELL));

    const isGround = Math.abs(ny) >= 0.42;
    const yMin = Math.min(ay, by, cy), yMax = Math.max(ay, by, cy);
    if (!isGround && !wallSide) {
      // near-vertical but tagged non-wall → skip (leaf cards etc.)
    }

    for (let j = j0; j <= j1; j++) {
      const pz = this.minZ + j * CELL;
      for (let i = i0; i <= i1; i++) {
        const px = this.minX + i * CELL;
        if (isGround) {
          // point inside triangle in XZ?
          if (triBary(px, pz, ax, az, bx, bz, cx, cz) > 0) {
            const y = ay * d0 + by * d1 + cy * d2;
            this._push(this.idx(i, j), y);
          }
        } else if (wallSide) {
          const dist = triDist2D(px, pz, ax, az, bx, bz, cx, cz);
          if (dist < CELL * 0.62) {
            const k = this.idx(i, j);
            if (yMin < this.wallMin[k]) this.wallMin[k] = yMin;
            if (yMax > this.wallMax[k]) this.wallMax[k] = yMax;
            this.wallFlag[k] = 1;
          }
        }
      }
    }
  }

  dilateWalls() {
    const src = this.wallFlag.slice();
    const nx = this.nx, nz = this.nz;
    for (let j = 1; j < nz - 1; j++) {
      for (let i = 1; i < nx - 1; i++) {
        const k = j * nx + i;
        if (src[k]) continue;
        for (let dj = -WALL_DILATE; dj <= WALL_DILATE; dj++) {
          for (let di = -WALL_DILATE; di <= WALL_DILATE; di++) {
            if (src[k + dj * nx + di]) {
              this.wallFlag[k] = 1;
              this.wallMin[k] = this.wallMin[k + dj * nx + di];
              this.wallMax[k] = this.wallMax[k + dj * nx + di];
              dj = 99; break;
            }
          }
        }
      }
    }
  }

  /* height at (x,z): highest layer at or below ceilY */
  height(x, z, ceilY) {
    let fx = (x - this.minX) / CELL, fz = (z - this.minZ) / CELL;
    if (fx < 0 || fz < 0 || fx > this.nx - 1.001 || fz > this.nz - 1.001) return -9999;
    const i = fx | 0, j = fz | 0;
    const tx = fx - i, tz = fz - j;
    const lim = ceilY + 0.001;
    const h00 = this._pick(i, j, lim), h10 = this._pick(i + 1, j, lim);
    const h01 = this._pick(i, j + 1, lim), h11 = this._pick(i + 1, j + 1, lim);
    const a = h00 + (h10 - h00) * tx;
    const b = h01 + (h11 - h01) * tx;
    return a + (b - a) * tz;
  }

  _pick(i, j, lim) {
    const k = j * this.nx + i;
    const c = this.count[k];
    const base = k * MAX_LAYERS;
    for (let l = 0; l < c; l++) {
      const v = this.layers[base + l];
      if (v <= lim) return v;
    }
    return -9999;
  }

  /* topmost surface ignoring ceiling (for placement) */
  topHeight(x, z) { return this.height(x, z, 9999); }

  at(i, j) {
    return i >= 0 && j >= 0 && i < this.nx && j < this.nz && this.count[j * this.nx + i] > 0;
  }

  wallAt(x, z, y0, y1) {
    const i = Math.round((x - this.minX) / CELL), j = Math.round((z - this.minZ) / CELL);
    if (i < 0 || j < 0 || i >= this.nx || j >= this.nz) return true;
    const k = j * this.nx + i;
    if (!this.wallFlag[k]) return false;
    return this.wallMax[k] > y0 && this.wallMin[k] < y1;
  }

  /* segment vs terrain+walls — returns safe fraction 0..1 */
  raySafeT(x0, y0, z0, x1, y1, z1) {
    const dx = x1 - x0, dy = y1 - y0, dz = z1 - z0;
    const len = Math.hypot(dx, dz) + Math.abs(dy) * 0.5;
    const steps = Math.max(4, Math.min(26, Math.ceil(len / 0.45)));
    for (let s = 1; s <= steps; s++) {
      const t = s / steps;
      const x = x0 + dx * t, y = y0 + dy * t, z = z0 + dz * t;
      const h = this.height(x, z, 9999);
      if (h > -9998 && y < h + 0.22) return Math.max(0, (s - 1) / steps - 0.02);
      if (this.wallAt(x, z, y - 0.15, y + 0.15)) return Math.max(0, (s - 1) / steps - 0.02);
    }
    return 1;
  }
}

/* 2D barycentric-ish: returns >0 inside, -1 outside; writes weights */
let d0 = 0, d1 = 0, d2 = 0;
function triBary(px, pz, ax, az, bx, bz, cx, cz) {
  const v0x = bx - ax, v0z = bz - az, v1x = cx - ax, v1z = cz - az;
  const v2x = px - ax, v2z = pz - az;
  const den = v0x * v1z - v1x * v0z;
  if (Math.abs(den) < 1e-9) return -1;
  const u = (v2x * v1z - v1x * v2z) / den;
  const v = (v0x * v2z - v2x * v0z) / den;
  const w = 1 - u - v;
  if (u < 0 || v < 0 || w < 0) {
    // expand by ~4cm for edge continuity
    const m = Math.min(u, v, w);
    if (m < -0.03) return -1;
  }
  d0 = w; d1 = u; d2 = v;
  return 1;
}

/* distance from point to triangle edge in 2D (inside → 0) */
function triDist2D(px, pz, ax, az, bx, bz, cx, cz) {
  const inside = triBary(px, pz, ax, az, bx, bz, cx, cz) > 0 && d0 >= 0 && d1 >= 0 && d2 >= 0;
  if (inside) return 0;
  let m = segDist2(px, pz, ax, az, bx, bz);
  const d = segDist2(px, pz, bx, bz, cx, cz); if (d < m) m = d;
  const e = segDist2(px, pz, cx, cz, ax, az); if (e < m) m = e;
  return m;
}
function segDist2(px, pz, ax, az, bx, bz) {
  const dx = bx - ax, dz = bz - az;
  const L2 = dx * dx + dz * dz;
  let t = L2 === 0 ? 0 : ((px - ax) * dx + (pz - az) * dz) / L2;
  t = t < 0 ? 0 : t > 1 ? 1 : t;
  const cx = ax + dx * t, cz = az + dz * t;
  return Math.hypot(px - cx, pz - cz);
}

/* ── World ──────────────────────────────────────────────────────── */
export class World {
  constructor(scene) {
    this.scene = scene;
    this.regions = [];
    this.grid = null;
    this.graces = [];
    this.flickerLights = [];
    this.manifest = null;
    this.collideList = [];      // {x,z,r} optional prop cylinders
    this.bounds = { minX: -60, maxX: 60, minZ: -60, maxZ: 180 };
    this._tmp = new THREE.Vector3();
    this.spawnPoint = new THREE.Vector3(0, 3, 68);
    this.spawnYaw = Math.PI;
    this.veils = [];            // 안개 문 / 결계 (구역 스트리밍 대기, 보스 아레나)
    this.regionReady = {};
    this.deferredIds = [];
  }

  async load(onProgress) {
    const loader = new GLTFLoader();
    const manRes = await fetch(MANIFEST_URL, { cache: 'force-cache' });
    const manifest = await manRes.json();
    this.manifest = manifest;

    let regions = (manifest.regions && manifest.regions.length)
      ? manifest.regions.slice()
      : [Object.assign({}, manifest.region, { grid_offset: [0, 0, 0] })];
    // 디버그/저사양: ?only=region01 → 해당 구역만 스트리밍
    const only = (location.search.match(/[?&]only=([a-z0-9_,]+)/) || [])[1];
    if (only) {
      const set = only.split(',');
      const f = regions.filter(r => set.indexOf(r.id) >= 0);
      if (f.length) regions = f;
      this.deferredIds = [];
    } else {
      // 무거운 후반 구역은 백그라운드 스트리밍 (먼저 진입 가능)
      const DEFER = ['region03'];
      this.deferredIds = regions.filter(r => DEFER.indexOf(r.id) >= 0).map(r => r.id);
      regions = regions.filter(r => DEFER.indexOf(r.id) < 0);
    }

    // aggregate expected byte sizes for a real % readout
    let totalBytes = 0;
    for (const r of regions) {
      const st = (r.id === 'region02' && manifest.region02 && manifest.region02.stats) ? manifest.region02.stats
        : manifest.stats;
      r._bytes = (st && st.glb_bytes) || 20e6;
      totalBytes += r._bytes;
    }
    const progress = makeAggregator(onProgress, totalBytes);

    const loaded = await Promise.all(regions.map((r, i) => new Promise((resolve, reject) => {
      loader.load(MAP_BASE + r.file,
        g => resolve(g),
        ev => progress.add(i, ev.loaded, ev.total),
        err => reject(err));
    })));

    // build collision grid over all tiles
    const offs = regions.map(r => r.grid_offset || [0, 0, 0]);
    let minX = 1e9, maxX = -1e9, minZ = 1e9, maxZ = -1e9;
    const allRegions = (manifest.regions || []).slice();
    allRegions.forEach(r => {
      const o = r.grid_offset || [0, 0, 0];
      minX = Math.min(minX, o[0] - 60); maxX = Math.max(maxX, o[0] + 60);
      minZ = Math.min(minZ, o[2] - 60); maxZ = Math.max(maxZ, o[2] + 60);
    });
    this.bounds = { minX, maxX, minZ, maxZ };
    const grid = new CollisionGrid(minX - 2, maxX + 2, minZ - 2, maxZ + 2);
    this.grid = grid;

    regions.forEach((r, i) => {
      this._addRegionGeometry(loaded[i].scene, offs[i], grid);
      this.scene.add(loaded[i].scene);
      this.regions.push({ id: r.id, root: loaded[i].scene, offset: offs[i], info: r });
    });
    grid.dilateWalls();

    // map-authored lights: keep warm braziers only, drop baked 'Sun' (lux scale blows out)
    for (const r of this.regions) this._tuneRegionLights(r.root);

    // landmarks / graces / spawn from manifest (world space)
    this._readSpawns(manifest, regions, offs);
    return this;
  }

  _addRegionGeometry(root, off, grid) {
    const v = new THREE.Vector3(), v2 = new THREE.Vector3(), v3 = new THREE.Vector3();
    const nm = new THREE.Vector3();
    root.position.set(off[0], off[1], off[2]);
    root.updateMatrixWorld(true);
    root.traverse(o2 => {
      if (!o2.isMesh) return;
      o2.castShadow = true;
      o2.receiveShadow = true;
      if (o2.material) {
        o2.material.envMapIntensity = 0.55;
        if (o2.material.map) o2.material.map.anisotropy = 4;
      }
      const name = o2.name || '';
      const isGrass = /grass|tuft/i.test(name);
      const noWall = NO_WALL.some(n => name.indexOf(n) === 0);
      if (isGrass) o2.castShadow = false;
      const geo = o2.geometry;
      if (!geo || !geo.attributes.position) return;
      const pos = geo.attributes.position;
      const index = geo.index;
      const mat = o2.matrixWorld;
      const triCount = index ? index.count / 3 : pos.count / 3;
      for (let t = 0; t < triCount; t++) {
        let ia, ib, ic;
        if (index) { ia = index.getX(t * 3); ib = index.getX(t * 3 + 1); ic = index.getX(t * 3 + 2); }
        else { ia = t * 3; ib = t * 3 + 1; ic = t * 3 + 2; }
        v.fromBufferAttribute(pos, ia).applyMatrix4(mat);
        v2.fromBufferAttribute(pos, ib).applyMatrix4(mat);
        v3.fromBufferAttribute(pos, ic).applyMatrix4(mat);
        const e1x = v2.x - v.x, e1y = v2.y - v.y, e1z = v2.z - v.z;
        const e2x = v3.x - v.x, e2y = v3.y - v.y, e2z = v3.z - v.z;
        nm.set(e1y * e2z - e1z * e2y, e1z * e2x - e1x * e2z, e1x * e2y - e1y * e2x);
        const len = nm.length() || 1;
        grid.addTriangle(v.x, v.y, v.z, v2.x, v2.y, v2.z, v3.x, v3.y, v3.z,
          nm.x / len, nm.y / len, nm.z / len, !noWall && !isGrass);
      }
    });
  }

  /* 백그라운드 구역 스트리밍 (예: 대성당) */
  async loadDeferred(ids, onDone) {
    const man = this.manifest;
    const list = (man.regions || []).filter(r => ids.indexOf(r.id) >= 0 && !this.regions.some(x => x.id === r.id));
    const loader = new GLTFLoader();
    for (const r of list) {
      try {
        const g = await loader.loadAsync(MAP_BASE + r.file);
        const off = r.grid_offset || [0, 0, 0];
        this._addRegionGeometry(g.scene, off, this.grid);
        this.scene.add(g.scene);
        this.grid.dilateWalls();
        this.regions.push({ id: r.id, root: g.scene, offset: off, info: r });
        this.regionReady[r.id] = true;
        // 이 구역의 축복 추가
        const src = man[r.id] || {};
        const lm = src.landmarks;
        if (lm && lm.SITE_OF_GRACE) {
          const w = this._posToWorld(lm.SITE_OF_GRACE.gltf_position, off);
          this.graces.push({ pos: w, name: this._graceName(r.id), regionId: r.id, lit: false });
        }
        this.landmarks = this.landmarks || {};
        if (lm && lm.ARENA_CENTER) this.landmarks.ARENA03 = this._posToWorld(lm.ARENA_CENTER.gltf_position, off);
        this._tuneRegionLights(g.scene);
        onDone && onDone(r.id, this);
      } catch (e) {
        if (typeof console !== 'undefined') console.warn('deferred region failed', r.id, e && e.message);
      }
    }
  }

  /* ── 안개 문 · 결계 베일 ─────────────────────────────────────
     반투명 황금 안개 평면. blocking=true 이면 통행을 막는다.
     구역 스트리밍 대기 베일과 보스 아레나 안개 문에 같이 쓴다. */
  _veilTexture(color) {
    const c = document.createElement('canvas');
    c.width = 128; c.height = 128;
    const g = c.getContext('2d');
    const grd = g.createLinearGradient(0, 0, 0, 128);
    grd.addColorStop(0, 'rgba(255,255,255,0.05)');
    grd.addColorStop(0.35, 'rgba(255,255,255,0.55)');
    grd.addColorStop(0.72, 'rgba(255,255,255,0.32)');
    grd.addColorStop(1, 'rgba(255,255,255,0.75)');
    g.fillStyle = grd; g.fillRect(0, 0, 128, 128);
    for (let i = 0; i < 26; i++) {
      const x = Math.random() * 128, y = Math.random() * 128;
      const r = 10 + Math.random() * 34;
      const rg = g.createRadialGradient(x, y, 0, x, y, r);
      rg.addColorStop(0, 'rgba(255,255,255,' + (0.04 + Math.random() * 0.09).toFixed(3) + ')');
      rg.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = rg; g.fillRect(x - r, y - r, r * 2, r * 2);
    }
    const t = new THREE.CanvasTexture(c);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(1.6, 1.0);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }

  addVeil(opt) {
    const { id, x, z } = opt;
    const width = opt.width || 6, height = opt.height || 8;
    const y0 = opt.y0 != null ? opt.y0 : this.ground(x, z, 999);
    const tex = this._veilTexture();
    const mat = new THREE.MeshBasicMaterial({
      map: tex, color: opt.color != null ? opt.color : 0xffd58a,
      transparent: true, opacity: opt.opacity != null ? opt.opacity : 0.55,
      blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide
    });
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(width, height, 1, 1), mat);
    mesh.position.set(x, y0 + height / 2, z);
    mesh.renderOrder = 4;
    mesh.frustumCulled = false;
    this.scene.add(mesh);
    const v = {
      id, mesh, mat, tex, x, z, width, height, y0, y1: y0 + height,
      halfW: width / 2, halfD: 0.85, blocking: !!opt.blocking,
      base: mat.opacity, fade: 1, t: Math.random() * 4
    };
    this.veils.push(v);
    return v;
  }

  getVeil(id) { return this.veils.find(v => v.id === id) || null; }

  /* 베일 통행 판정 (플레이어 이동 충돌) */
  veilAt(x, z, feetY) {
    for (let i = 0; i < this.veils.length; i++) {
      const v = this.veils[i];
      if (!v.blocking || v.fade < 0.35) continue;
      if (Math.abs(x - v.x) > v.halfW || Math.abs(z - v.z) > v.halfD) continue;
      if (feetY + 1.62 > v.y0 && feetY + 0.2 < v.y1) return true;
    }
    return false;
  }

  _posToWorld(p, off) {
    const outside = Math.abs(p[0]) > 60.5 || Math.abs(p[2]) > 60.5;
    const add = outside ? [0, 0, 0] : off;
    return new THREE.Vector3(p[0] + add[0], p[1] + add[1], p[2] + add[2]);
  }

  _graceName(id) {
    if (id === 'region02') return '폐허 마을 예배당';
    if (id === 'region03') return '대성당 서측랑 경당';
    return '성채의 축복';
  }

  _tuneRegionLights(root) {
    const kill = [];
    root.traverse(o => {
      if (o.isDirectionalLight || o.isAmbientLight || o.isSpotLight) { kill.push(o); return; }
      if (o.isPointLight) {
        if (/brazier|fire|grace|candle/i.test(o.name || '')) {
          o.distance = 15; o.decay = 1.7; o.intensity = Math.min(o.intensity, 30);
          this.flickerLights.push({ light: o, base: o.intensity, seed: Math.random() * 100 });
        } else kill.push(o);
      }
    });
    kill.forEach(o => { if (o.parent) o.parent.remove(o); });
  }

  _readSpawns(manifest, regions, offs) {
    // 구역 매니페스트는 (a) 자기 타일 로컬 좌표 또는 (b) 이미 월드 좌표일 수 있다.
    // 타일은 항상 120m(±60)이므로, 값이 타일 밖이면 월드 좌표로 간주한다.
    const toWorld = (p, off) => {
      const outside = Math.abs(p[0]) > 60.5 || Math.abs(p[2]) > 60.5;
      const add = outside ? [0, 0, 0] : off;
      return new THREE.Vector3(p[0] + add[0], p[1] + add[1], p[2] + add[2]);
    };
    let best = null;
    for (let i = 0; i < regions.length; i++) {
      const r = regions[i];
      const src = (manifest[r.id] && typeof manifest[r.id] === 'object') ? manifest[r.id] : {};
      const sp = (r.spawns && r.spawns.SPAWN_Player) || (src.spawns && src.spawns.SPAWN_Player);
      if (sp && sp.gltf_position) {
        const world = toWorld(sp.gltf_position, offs[i]);
        if (!best || world.z > best.pos.z) best = { pos: world, yaw: (sp.yaw || 0) * Math.PI / 180, region: r.id };
      }
    }
    if (best) { this.spawnPoint.copy(best.pos); this.spawnYaw = best.yaw; }
    else { this.spawnPoint.set(0, 3, 55); this.spawnYaw = 0; }

    for (let i = 0; i < regions.length; i++) {
      const r = regions[i];
      let src = (manifest[r.id] && typeof manifest[r.id] === 'object') ? manifest[r.id] : {};
      if (!src.landmarks && r.id === manifest.region.id) src = manifest;
      const lm = (r.landmarks) || (src.landmarks);
      if (lm && lm.SITE_OF_GRACE && lm.SITE_OF_GRACE.gltf_position) {
        const w = toWorld(lm.SITE_OF_GRACE.gltf_position, offs[i]);
        this.graces.push({ pos: w, name: this._graceName(r.id), regionId: r.id, lit: false, region: r.id });
      }
      // extra landmarks (for objective / debug)
      if (lm) {
        this.landmarks = this.landmarks || {};
        for (const k in lm) {
          if (k === 'SITE_OF_GRACE') continue;
          if (lm[k] && lm[k].gltf_position) this.landmarks[k] = toWorld(lm[k].gltf_position, offs[i]);
        }
      }
    }
    if (!this.graces.length) {
      this.graces.push({ pos: this.spawnPoint.clone(), name: '첫 번째 축복', regionId: 'region01', lit: false });
    }
    this.arenaBoss = null;
    const m1 = manifest.landmarks;
    if (m1 && m1.BOSS_ARENA) {
      this.arenaBoss = {
        center: new THREE.Vector3(m1.BOSS_ARENA.center[0], m1.BOSS_ARENA.center[1], m1.BOSS_ARENA.center[2]),
        radius: m1.BOSS_ARENA.radius_m
      };
    }
    const r2 = manifest.region02;
    if (r2 && r2.spawns && r2.spawns.SPAWN_Boss) {
      const p = r2.spawns.SPAWN_Boss.gltf_position;
      this.chapelBoss = new THREE.Vector3(p[0], p[1], p[2]);
    }
  }

  ground(x, z, ceilY) {
    const h = this.grid.height(x, z, ceilY + 0.6);
    return h < -9990 ? -10 : h;
  }
  top(x, z) {
    const h = this.grid.topHeight(x, z);
    return h < -9990 ? -10 : h;
  }

  /* 계단·낮은 단차는 벽으로 보지 않는다: 판정 밴드를 무릎(0.8m) 위에서 시작 */
  static get STEP_BAND() { return 0.8; }

  /* circle-vs-wall resolution → writes out {x,z} */
  resolve(pos, radius, feetY) {
    const g = this.grid;
    const y0 = feetY + 0.8, y1 = feetY + 1.75;
    const probes = 4;
    for (let it = 0; it < 2; it++) {
      let moved = false;
      for (let p = 0; p < probes; p++) {
        const a = (p / probes) * Math.PI * 2;
        const px = pos.x + Math.cos(a) * radius * 0.86;
        const pz = pos.z + Math.sin(a) * radius * 0.86;
        const i = Math.round((px - g.minX) / CELL), j = Math.round((pz - g.minZ) / CELL);
        if (i < 1 || j < 1 || i >= g.nx - 1 || j >= g.nz - 1) { moved = true; pos.x -= Math.cos(a) * 0.02; pos.z -= Math.sin(a) * 0.02; continue; }
        if (!g.at(i, j) || !g.wallAt(px, pz, y0, y1)) continue;
        // find the best escape among 8 directions
        let bx = 0, bz = 0, bestD = -1;
        for (let d = 0; d < 8; d++) {
          const ang = d * Math.PI / 4;
          const nx = Math.cos(ang), nz = Math.sin(ang);
          let dist = 0.12;
          for (; dist < radius * 2.4; dist += 0.12) {
            if (!g.wallAt(pos.x + nx * dist, pos.z + nz * dist, y0, y1)) break;
          }
          if (dist > bestD) { bestD = dist; bx = nx; bz = nz; }
        }
        if (bestD > 0 && bestD < radius * 1.9) { pos.x += bx * 0.05; pos.z += bz * 0.05; moved = true; }
      }
      if (!moved) break;
    }
    return pos;
  }

  /* 장애물을 피해 설 수 있는 바닥 지점 찾기 (스폰 배치용) */
  findOpen(x, z, refY, maxR = 7) {
    for (let a = 0; a < 60; a++) {
      const ang = a * 2.399963;
      const rad = Math.sqrt(a) * 0.9;
      if (rad > maxR) break;
      const px = x + Math.cos(ang) * rad, pz = z + Math.sin(ang) * rad;
      const gy = this.ground(px, pz, refY);
      if (gy < -9) continue;
      if (this.isBlocked(px, pz, gy)) continue;
      let ok = true;
      for (let k = 0; k < 4; k++) {
        const aa = k * Math.PI / 2;
        if (this.isBlocked(px + Math.cos(aa) * 0.75, pz + Math.sin(aa) * 0.75, gy)) { ok = false; break; }
      }
      if (ok) return new THREE.Vector3(px, gy, pz);
    }
    const g = this.ground(x, z, refY);
    return new THREE.Vector3(x, g < -9 ? 2 : g, z);
  }

  isBlocked(x, z, feetY) {
    return this.grid.wallAt(x, z, feetY + 0.8, feetY + 1.75);
  }

  /* 한 걸음으로 올라갈 수 있는 지면 높이 (계단·단차용, 발 기준 +0.9m까지 탐색) */
  stepGround(x, z, feetY) {
    const h = this.grid.height(x, z, feetY + 0.9);
    return h < -9990 ? -10 : h;
  }

  raySafeT(x0, y0, z0, x1, y1, z1) {
    return this.grid.raySafeT(x0, y0, z0, x1, y1, z1);
  }

  update(t, dt) {
    for (let i = 0; i < this.flickerLights.length; i++) {
      const f = this.flickerLights[i];
      const n = Math.sin(t * 7.3 + f.seed) * 0.5 + Math.sin(t * 13.7 + f.seed * 2.1) * 0.3 + Math.sin(t * 2.1 + f.seed) * 0.2;
      f.light.intensity = f.base * (0.82 + 0.18 * n);
    }
    for (let i = 0; i < this.veils.length; i++) {
      const v = this.veils[i];
      v.t += dt;
      v.tex.offset.y = (v.tex.offset.y + dt * 0.045) % 1;
      v.tex.offset.x = Math.sin(v.t * 0.23) * 0.06;
      v.fade += ((v.targetFade != null ? v.targetFade : 1) - v.fade) * Math.min(1, 1.6 * dt);
      const pulse = 0.82 + 0.18 * Math.sin(v.t * 1.9) + 0.06 * Math.sin(v.t * 6.3);
      v.mat.opacity = v.base * v.fade * pulse;
      v.mesh.visible = v.fade > 0.01;
    }
  }

  dispose() {
    for (const r of this.regions) {
      r.root.traverse(o => {
        if (o.isMesh) {
          o.geometry && o.geometry.dispose();
          if (o.material) {
            if (Array.isArray(o.material)) o.material.forEach(m => m.dispose());
            else o.material.dispose();
          }
        }
      });
      this.scene.remove(r.root);
    }
    this.regions.length = 0;
  }
}

function makeAggregator(cb, total) {
  const per = {};
  return {
    add(i, loaded, tot) {
      per[i] = { loaded, tot: tot || 0 };
      let sum = 0;
      for (const k in per) sum += per[k].loaded;
      const pct = Math.min(0.995, sum / total);
      cb && cb(pct);
    }
  };
}
