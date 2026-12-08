/* ══════════════════════════════════════════════════════════════════
   vfx.js — 검기 트레일 · 스파크 · 먼지 · 충격파 · 예고 장판
   모든 풀은 사전 할당 (프레임 내 new 금지)
   ══════════════════════════════════════════════════════════════════ */
import * as THREE from 'three';

const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _m = new THREE.Matrix4();

function glowTexture(kind) {
  const s = 64;
  const cv = document.createElement('canvas');
  cv.width = cv.height = s;
  const c = cv.getContext('2d');
  if (kind === 'spark') {
    const g = c.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
    g.addColorStop(0, 'rgba(255,255,255,1)');
    g.addColorStop(0.25, 'rgba(255,236,180,0.95)');
    g.addColorStop(0.55, 'rgba(255,170,60,0.4)');
    g.addColorStop(1, 'rgba(255,120,20,0)');
    c.fillStyle = g; c.fillRect(0, 0, s, s);
  } else if (kind === 'dust') {
    const g = c.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
    g.addColorStop(0, 'rgba(255,255,255,0.55)');
    g.addColorStop(0.6, 'rgba(200,190,170,0.16)');
    g.addColorStop(1, 'rgba(160,150,130,0)');
    c.fillStyle = g; c.fillRect(0, 0, s, s);
  } else if (kind === 'trail') {
    const g = c.createLinearGradient(0, 0, 0, s);
    g.addColorStop(0, 'rgba(255,255,255,0)');
    g.addColorStop(0.35, 'rgba(255,255,255,0.9)');
    g.addColorStop(0.7, 'rgba(255,255,255,1)');
    g.addColorStop(1, 'rgba(255,255,255,0)');
    c.fillStyle = g; c.fillRect(0, 0, s, s);
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/* ── particle system ─────────────────────────────────────────────── */
class ParticlePool {
  constructor(scene, count, tex, blending, baseSize, gravity) {
    this.count = count;
    this.pos = new Float32Array(count * 3);
    this.col = new Float32Array(count * 3);
    this.size = new Float32Array(count);
    this.vel = new Float32Array(count * 3);
    this.life = new Float32Array(count);
    this.maxLife = new Float32Array(count);
    this.drag = new Float32Array(count);
    this.grav = gravity;
    this.cursor = 0;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3));
    g.setAttribute('size', new THREE.BufferAttribute(this.size, 1));
    const mat = new THREE.PointsMaterial({
      size: baseSize, map: tex, vertexColors: true, transparent: true,
      depthWrite: false, blending, sizeAttenuation: true, opacity: 1
    });
    this.points = new THREE.Points(g, mat);
    this.points.frustumCulled = false;
    scene.add(this.points);
    this.geo = g;
    this.dirty = false;
  }

  emit(x, y, z, vx, vy, vz, r, g, b, life, size, drag) {
    const i = this.cursor++ % this.count;
    const i3 = i * 3;
    this.pos[i3] = x; this.pos[i3 + 1] = y; this.pos[i3 + 2] = z;
    this.vel[i3] = vx; this.vel[i3 + 1] = vy; this.vel[i3 + 2] = vz;
    this.col[i3] = r; this.col[i3 + 1] = g; this.col[i3 + 2] = b;
    this.life[i] = life; this.maxLife[i] = life; this.size[i] = size;
    this.drag[i] = drag == null ? 1.6 : drag;
    this.dirty = true;
  }

  update(dt) {
    if (!this.dirty) return;
    let alive = 0;
    for (let i = 0; i < this.count; i++) {
      if (this.life[i] <= 0) continue;
      alive++;
      this.life[i] -= dt;
      const i3 = i * 3;
      if (this.life[i] <= 0) {
        this.col[i3] = this.col[i3 + 1] = this.col[i3 + 2] = 0;
        this.size[i] = 0;
        continue;
      }
      const d = Math.max(0, 1 - this.drag[i] * dt);
      this.vel[i3] *= d; this.vel[i3 + 1] *= d; this.vel[i3 + 2] *= d;
      this.vel[i3 + 1] += this.grav * dt;
      this.pos[i3] += this.vel[i3] * dt;
      this.pos[i3 + 1] += this.vel[i3 + 1] * dt;
      this.pos[i3 + 2] += this.vel[i3 + 2] * dt;
      const k = this.life[i] / this.maxLife[i];
      const f = k * k;
      this.col[i3] *= 1; // colors already scaled at emit
      this.points.geometry.attributes.color.array[i3] = this.baseCols ? 0 : this.baseCols;
      // fade by shrinking size (additive → dims)
      this.size[i] = this.size[i];
      this._fade(i, i3, f);
    }
    if (alive === 0) this.dirty = false;
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;
    this.geo.attributes.size.needsUpdate = true;
  }

  _fade(i, i3, f) { /* overridden */ }
}

/* simpler: single generic pool with per-particle base color */
class Sparks {
  constructor(scene, count, tex) {
    this.count = count;
    this.p = new Float32Array(count * 3);
    this.c = new Float32Array(count * 3);
    this.base = new Float32Array(count * 3);
    this.v = new Float32Array(count * 3);
    this.life = new Float32Array(count);
    this.max = new Float32Array(count);
    this.sz = new Float32Array(count);
    this.baseSize = new Float32Array(count);
    this.drag = new Float32Array(count);
    this.grav = new Float32Array(count);
    this.cursor = 0;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.p, 3));
    g.setAttribute('color', new THREE.BufferAttribute(this.c, 3));
    const mat = new THREE.PointsMaterial({
      size: 1, map: tex, vertexColors: true, transparent: true, depthWrite: false,
      blending: THREE.AdditiveBlending, sizeAttenuation: true
    });
    this.points = new THREE.Points(g, mat);
    this.points.frustumCulled = false;
    this.points.renderOrder = 5;
    scene.add(this.points);
    this.geo = g;
  }

  emit(x, y, z, vx, vy, vz, r, gg, b, life, size, drag, grav) {
    const i = this.cursor++ % this.count, i3 = i * 3;
    this.p[i3] = x; this.p[i3 + 1] = y; this.p[i3 + 2] = z;
    this.v[i3] = vx; this.v[i3 + 1] = vy; this.v[i3 + 2] = vz;
    this.base[i3] = r; this.base[i3 + 1] = gg; this.base[i3 + 2] = b;
    this.c[i3] = r; this.c[i3 + 1] = gg; this.c[i3 + 2] = b;
    this.life[i] = life; this.max[i] = life;
    this.sz[i] = size; this.baseSize[i] = size;
    this.drag[i] = drag; this.grav[i] = grav;
    this.geo.attributes.position.needsUpdate = true;
  }

  update(dt, wind) {
    let any = false;
    for (let i = 0; i < this.count; i++) {
      if (this.life[i] <= 0) continue;
      any = true;
      const i3 = i * 3;
      this.life[i] -= dt;
      if (this.life[i] <= 0) {
        this.c[i3] = this.c[i3 + 1] = this.c[i3 + 2] = 0;
        this.p[i3 + 1] = -999;
        continue;
      }
      const d = Math.max(0, 1 - this.drag[i] * dt);
      this.v[i3] = this.v[i3] * d + (wind ? wind.x * dt : 0);
      this.v[i3 + 1] = this.v[i3 + 1] * d + this.grav[i] * dt;
      this.v[i3 + 2] = this.v[i3 + 2] * d + (wind ? wind.z * dt : 0);
      this.p[i3] += this.v[i3] * dt;
      this.p[i3 + 1] += this.v[i3 + 1] * dt;
      this.p[i3 + 2] += this.v[i3 + 2] * dt;
      const k = this.life[i] / this.max[i];
      const f = k * k * (3 - 2 * k);
      this.c[i3] = this.base[i3] * f;
      this.c[i3 + 1] = this.base[i3 + 1] * f;
      this.c[i3 + 2] = this.base[i3 + 2] * f;
    }
    if (any) {
      this.geo.attributes.position.needsUpdate = true;
      this.geo.attributes.color.needsUpdate = true;
    }
  }
}

/* ── slash ribbon ────────────────────────────────────────────────── */
export class SlashTrail {
  constructor(scene, color, max = 26) {
    this.max = max;
    this.samples = [];
    for (let i = 0; i < max; i++) this.samples.push({ a: new THREE.Vector3(), b: new THREE.Vector3(), t: 0, on: false });
    this.n = 0;
    this.color = new THREE.Color(color);
    const g = new THREE.BufferGeometry();
    this.posArr = new Float32Array(max * 2 * 3);
    this.colArr = new Float32Array(max * 2 * 3);
    this.uvArr = new Float32Array(max * 2 * 2);
    const idx = [];
    for (let i = 0; i < max - 1; i++) {
      const a = i * 2, b = i * 2 + 1, c = (i + 1) * 2, d = (i + 1) * 2 + 1;
      idx.push(a, b, c, b, d, c);
    }
    g.setIndex(idx);
    g.setAttribute('position', new THREE.BufferAttribute(this.posArr, 3));
    g.setAttribute('color', new THREE.BufferAttribute(this.colArr, 3));
    g.setAttribute('uv', new THREE.BufferAttribute(this.uvArr, 2));
    for (let i = 0; i < max; i++) {
      const u = i / (max - 1);
      this.uvArr[i * 4] = u; this.uvArr[i * 4 + 1] = 0;
      this.uvArr[i * 4 + 2] = u; this.uvArr[i * 4 + 3] = 1;
    }
    const mat = new THREE.MeshBasicMaterial({
      vertexColors: true, transparent: true, blending: THREE.AdditiveBlending,
      depthWrite: false, side: THREE.DoubleSide, opacity: 1
    });
    this.mesh = new THREE.Mesh(g, mat);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 6;
    scene.add(this.mesh);
    this.geo = g;
    this.active = false;
    this.fade = 0.16;
  }

  begin() {
    this.active = true;
    for (const s of this.samples) { s.on = false; s.t = 0; }
    this.n = 0;
  }

  push(a, b) {
    // shift ring buffer
    const s = this.samples[this.n % this.max];
    s.a.copy(a); s.b.copy(b); s.t = 0; s.on = true;
    this.n++;
  }

  update(dt, intensity = 1) {
    if (!this.active) { this.mesh.visible = false; return; }
    this.mesh.visible = true;
    let alive = 0;
    const order = [];
    for (let i = 0; i < this.max; i++) {
      const s = this.samples[(this.n + i) % this.max];
      if (!s.on) continue;
      s.t += dt;
      if (s.t > this.fade) { s.on = false; continue; }
      order.push(s);
      alive++;
    }
    // newest last → draw from oldest (index 0)
    order.sort((p, q) => q.t - p.t);
    const N = order.length;
    for (let i = 0; i < this.max; i++) {
      const i3 = i * 3;
      if (i < N) {
        const s = order[i];
        this.posArr[i * 6] = s.a.x; this.posArr[i * 6 + 1] = s.a.y; this.posArr[i * 6 + 2] = s.a.z;
        this.posArr[i * 6 + 3] = s.b.x; this.posArr[i * 6 + 4] = s.b.y; this.posArr[i * 6 + 5] = s.b.z;
        const age = s.t / this.fade;
        const f = Math.pow(1 - age, 1.6) * intensity;
        const c = this.color;
        this.colArr[i * 6] = c.r * f * 0.15;
        this.colArr[i * 6 + 1] = c.g * f * 0.2;
        this.colArr[i * 6 + 2] = c.b * f * 0.3;
        this.colArr[i * 6 + 3] = c.r * f;
        this.colArr[i * 6 + 4] = c.g * f;
        this.colArr[i * 6 + 5] = c.b * f;
      } else {
        for (let k = 0; k < 6; k++) this.posArr[i * 6 + k] = this.posArr[(N ? N - 1 : 0) * 6 + k] || 0;
        for (let k = 0; k < 6; k++) this.colArr[i * 6 + k] = 0;
      }
    }
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;
    this.geo.setDrawRange(0, Math.max(0, (N - 1) * 6));
    if (alive === 0) { this.active = false; this.mesh.visible = false; }
  }

  end() { this.active = false; }
}

/* ── shockwave ring ──────────────────────────────────────────────── */
class RingPool {
  constructor(scene, count) {
    this.items = [];
    const geo = new THREE.RingGeometry(0.72, 1, 48);
    geo.rotateX(-Math.PI / 2);
    for (let i = 0; i < count; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: 0xffd9a0, transparent: true, opacity: 0, blending: THREE.AdditiveBlending,
        depthWrite: false, side: THREE.DoubleSide
      });
      const m = new THREE.Mesh(geo, mat);
      m.visible = false;
      m.frustumCulled = false;
      scene.add(m);
      this.items.push({ mesh: m, life: 0, max: 1, from: 0, to: 1, y: 0 });
    }
    this.cursor = 0;
  }
  spawn(x, y, z, from, to, life, color, opacity = 0.9) {
    const it = this.items[this.cursor++ % this.items.length];
    it.mesh.position.set(x, y + 0.06, z);
    it.mesh.visible = true;
    it.mesh.material.color.set(color);
    it.mesh.material.opacity = opacity;
    it.from = from; it.to = to; it.life = life; it.max = life; it.op = opacity;
    it.mesh.scale.setScalar(from);
  }
  update(dt) {
    for (const it of this.items) {
      if (it.life <= 0) continue;
      it.life -= dt;
      const k = 1 - it.life / it.max;
      const r = it.from + (it.to - it.from) * (1 - Math.pow(1 - k, 2.4));
      it.mesh.scale.setScalar(r);
      it.mesh.material.opacity = Math.max(0, it.op * (1 - k) * (1 - k));
      if (it.life <= 0) it.mesh.visible = false;
    }
  }
}

/* ── ground telegraph ────────────────────────────────────────────── */
class Telegraphs {
  constructor(scene, count) {
    this.items = [];
    const geo = new THREE.CircleGeometry(1, 40);
    geo.rotateX(-Math.PI / 2);
    for (let i = 0; i < count; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: 0xff3a20, transparent: true, opacity: 0, blending: THREE.AdditiveBlending,
        depthWrite: false, side: THREE.DoubleSide
      });
      const m = new THREE.Mesh(geo, mat);
      m.visible = false; m.frustumCulled = false;
      scene.add(m);
      // crisp rim
      const rim = new THREE.Mesh(new THREE.RingGeometry(0.955, 1, 48).rotateX(-Math.PI / 2), mat.clone());
      rim.visible = false; m.add(rim);
      this.items.push({ mesh: m, rim, life: 0, dur: 1, radius: 3 });
    }
    this.cursor = 0;
  }
  spawn(x, y, z, radius, dur, color = 0xff3a20) {
    const it = this.items[this.cursor++ % this.items.length];
    it.mesh.position.set(x, y + 0.07, z);
    it.mesh.scale.setScalar(radius);
    it.mesh.visible = true; it.rim.visible = true;
    it.mesh.material.color.set(color); it.rim.material.color.set(color);
    it.dur = dur; it.life = dur;
    return it;
  }
  update(dt, t) {
    for (const it of this.items) {
      if (it.life <= 0) { if (it.mesh.visible) { it.mesh.visible = false; } continue; }
      it.life -= dt;
      const k = 1 - it.life / it.dur;
      const pulse = 0.35 + 0.35 * Math.abs(Math.sin(it.life * 16));
      it.mesh.material.opacity = k * pulse;
      it.rim.material.opacity = 0.35 + 0.5 * k;
      if (it.life <= 0) { it.mesh.visible = false; }
    }
  }
}

/* ── VFX facade ──────────────────────────────────────────────────── */
export class VFX {
  constructor(scene) {
    this.scene = scene;
    const sparkTex = glowTexture('spark');
    const dustTex = glowTexture('dust');
    this.sparks = new Sparks(scene, 420, sparkTex);
    this.dust = new Sparks(scene, 260, dustTex);
    this.rings = new RingPool(scene, 8);
    this.tele = new Telegraphs(scene, 6);
    this.trails = [];
    this.flash = new THREE.PointLight(0xffc27a, 0, 12, 2);
    this.flash.visible = false;
    scene.add(this.flash);
    this.flashT = 0;
    this.wind = new THREE.Vector3(0.6, 0, 0.3);
    this.debris = [];
    this._graces = [];
  }

  makeTrail(color) {
    const t = new SlashTrail(this.scene, color);
    this.trails.push(t);
    return t;
  }

  /* burst of hot sparks */
  spark(pos, dir, color, count = 16, power = 1) {
    const c = new THREE.Color(color);
    for (let i = 0; i < count; i++) {
      const sp = power * (2.2 + Math.random() * 4.5);
      const vx = (Math.random() - 0.5) * sp * 0.8 + (dir ? dir.x * sp * 0.55 : 0);
      const vy = Math.random() * sp * 0.9 + 0.6;
      const vz = (Math.random() - 0.5) * sp * 0.8 + (dir ? dir.z * sp * 0.55 : 0);
      const life = 0.18 + Math.random() * 0.4;
      const s = 0.06 + Math.random() * 0.14;
      this.sparks.emit(pos.x, pos.y, pos.z, vx, vy, vz,
        c.r, c.g, c.b, life, s, 2.2, -7.5);
    }
  }

  /* blood / ichor mist */
  blood(pos, dir, count = 10) {
    for (let i = 0; i < count; i++) {
      const sp = 1.6 + Math.random() * 3;
      this.sparks.emit(pos.x, pos.y, pos.z,
        (Math.random() - 0.5) * sp + (dir ? dir.x * 2 : 0),
        Math.random() * sp * 0.8,
        (Math.random() - 0.5) * sp + (dir ? dir.z * 2 : 0),
        0.42, 0.05, 0.05, 0.3 + Math.random() * 0.35, 0.07 + Math.random() * 0.1, 2.8, -9);
    }
  }

  dustBurst(pos, count = 14, power = 1, color = 0.5) {
    for (let i = 0; i < count; i++) {
      const a = Math.random() * Math.PI * 2;
      const sp = (0.8 + Math.random() * 2.2) * power;
      this.dust.emit(pos.x + Math.cos(a) * 0.2, pos.y + 0.05, pos.z + Math.sin(a) * 0.2,
        Math.cos(a) * sp, 0.5 + Math.random() * 1.2, Math.sin(a) * sp,
        color, color * 0.95, color * 0.85, 0.5 + Math.random() * 0.6, 0.35 + Math.random() * 0.5, 2.4, -1.2);
    }
  }

  /* rising soul wisps */
  souls(pos, color = 0xc9a961, count = 26) {
    const c = new THREE.Color(color);
    for (let i = 0; i < count; i++) {
      const a = Math.random() * Math.PI * 2;
      const r = Math.random() * 0.7;
      this.sparks.emit(pos.x + Math.cos(a) * r, pos.y + Math.random() * 0.6, pos.z + Math.sin(a) * r,
        Math.cos(a) * 0.35, 0.9 + Math.random() * 1.5, Math.sin(a) * 0.35,
        c.r, c.g, c.b, 1.1 + Math.random() * 1.2, 0.1 + Math.random() * 0.16, 0.5, 0.35);
    }
  }

  ring(pos, from, to, life, color = 0xffd9a0, opacity = 0.85) {
    this.rings.spawn(pos.x, pos.y, pos.z, from, to, life, color, opacity);
  }

  telegraph(pos, radius, dur, color) {
    return this.tele.spawn(pos.x, pos.y, pos.z, radius, dur, color);
  }

  flashAt(pos, color = 0xffb060, intensity = 22, dur = 0.16) {
    this.flash.position.copy(pos);
    this.flash.color.set(color);
    this.flash.intensity = intensity;
    this.flash.visible = true;
    this.flashT = dur;
    this.flashMax = dur;
    this.flashBase = intensity;
  }

  update(dt) {
    this.sparks.update(dt, this.wind);
    this.dust.update(dt, this.wind);
    this.rings.update(dt);
    this.tele.update(dt);
    for (const t of this.trails) t.update(dt);
    if (this.flashT > 0) {
      this.flashT -= dt;
      this.flash.intensity = this.flashBase * Math.max(0, this.flashT / this.flashMax);
      if (this.flashT <= 0) this.flash.visible = false;
    }
  }
}
