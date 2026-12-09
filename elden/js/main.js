/* ══════════════════════════════════════════════════════════════════
   main.js — ASHEN CITADEL
   타이틀 → 지역 로드 → 3직업 → 소울라이크 전투 → 보스
   ══════════════════════════════════════════════════════════════════ */
import * as THREE from 'three';
import { GLTFLoader } from '../vendor/three/examples/jsm/loaders/GLTFLoader.js';
import { World } from './world.js?v=10';
import { Player, CLASSES } from './player.js?v=10';
import { Enemy } from './enemy.js?v=10';
import { VFX } from './vfx.js?v=10';
import { AudioEngine } from './audio.js?v=10';
import { UI } from './ui.js?v=10';
import { Input } from './input.js?v=10';
import { WEAPONS, ITEMS, ENCHANTS } from './gear.js?v=10';
import { EffectComposer } from '../vendor/three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from '../vendor/three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from '../vendor/three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from '../vendor/three/examples/jsm/postprocessing/OutputPass.js';

const CHAR_BASE = '../rpg-assets/rigged-3d/';
const MODEL_V = '?v=10';   // 모델 캐시 무효화

/* ── assets ──────────────────────────────────────────────────────── */
class Assets {
  constructor() {
    this.loader = new GLTFLoader();
    this.cache = new Map();
  }
  loadChar(file) {
    if (this.cache.has(file)) return this.cache.get(file);
    const p = this.loader.loadAsync(CHAR_BASE + file + MODEL_V);
    this.cache.set(file, p);
    return p;
  }
}

/* ── camera rig ──────────────────────────────────────────────────── */
class CameraRig {
  constructor(camera, world) {
    this.camera = camera;
    this.world = world;
    this.yaw = Math.PI;
    this.pitch = 0.26;
    this.tYaw = Math.PI;
    this.tPitch = 0.26;
    this.dist = 5.4;
    this.tDist = 5.4;
    this.baseFov = camera.fov;
    this.punch = 0;
    this.shakeAmp = 0;
    this.shakeT = 0;
    this.shakeDur = 0;
    this._pivot = new THREE.Vector3();
    this._desired = new THREE.Vector3();
    this._dir = new THREE.Vector3();
    this._look = new THREE.Vector3();
    this.mode = 'follow';
    this.orbitA = 0;
    this.zoom = 1;
    this.zoomTarget = 1;
    this.fpv = false;
    this.shoulder = 0.55;
    this._tSm = 1;
    this._pivotSm = new THREE.Vector3();
    this._pivotInit = false;
  }

  setFPV(on) {
    this.fpv = !!on;
    if (this.fpv) {
      this.tPitch = Math.max(-0.9, Math.min(0.9, this.tPitch));
    }
  }

  /* 보스 막타 연출용 줌인 */
  zoomPunch(k, dur) {
    this.zoomTarget = k;
    this._zoomHold = dur || 1.2;
  }

  shake(amp, dur) {
    if (amp > this.shakeAmp || this.shakeT <= 0) {
      this.shakeAmp = amp;
      this.shakeDur = dur;
      this.shakeT = dur;
    }
  }
  fovPunch(deg) { this.punch = Math.min(12, this.punch + deg); }

  onInput(delta, sens = 0.0026) {
    this.tYaw -= delta.dx * sens;
    this.tPitch += delta.dy * sens;
    const lim = this.fpv ? 1.15 : 1.02;
    this.tPitch = Math.max(-lim, Math.min(lim, this.tPitch));
    if (delta.wheel) {
      this.tDist = Math.max(3.6, Math.min(8.5, this.tDist + delta.wheel * 0.0022));
    }
  }

  setPose(yaw, pitch, dist) { this.tYaw = yaw; this.tPitch = pitch; this.tDist = dist; }

  update(dt, player, lockTarget) {
    const cam = this.camera;
    this.punch *= Math.max(0, 1 - 7 * dt);

    if (this.mode === 'orbit') {
      this.orbitA += dt * 0.06;
      const p = this._pivot.set(0, 8.9, 0);
      const r = 12.5;
      cam.position.set(p.x + Math.sin(this.orbitA) * r, p.y + 2.4 + Math.sin(this.orbitA * 0.7) * 0.8, p.z + Math.cos(this.orbitA) * r);
      cam.lookAt(p.x, p.y + 0.4, p.z);
      this.setFov();
      return;
    }

    // lock-on camera framing
    if (lockTarget && lockTarget.alive && !this.fpv) {
      const dx = lockTarget.pos.x - player.pos.x;
      const dz = lockTarget.pos.z - player.pos.z;
      const want = Math.atan2(dx, dz);
      let d = want - this.tYaw;
      while (d > Math.PI) d -= Math.PI * 2;
      while (d < -Math.PI) d += Math.PI * 2;
      this.tYaw += d * Math.min(1, 5.2 * dt);
      /* 대상이 크면(보스) 피치를 올려 잘리지 않게 프레이밍 */
      const dHor = Math.hypot(dx, dz);
      const eyeY = player.pos.y + 1.5;
      const tgtH = (lockTarget.norm && lockTarget.norm.height) || lockTarget.height || 2;
      const tgtY = lockTarget.pos.y + tgtH * 0.55;
      const wantPitch = Math.max(-0.1, Math.min(0.6, -Math.atan2(tgtY - eyeY, Math.max(1.5, dHor))));
      this.tPitch += (wantPitch - this.tPitch) * Math.min(1, 3.4 * dt);
      this.tDist += (5.0 - this.tDist) * Math.min(1, 2.2 * dt);
    }

    // smooth
    let dy = this.tYaw - this.yaw;
    while (dy > Math.PI) dy -= Math.PI * 2;
    while (dy < -Math.PI) dy += Math.PI * 2;
    this.yaw += dy * Math.min(1, 16 * dt);
    this.pitch += (this.tPitch - this.pitch) * Math.min(1, 14 * dt);
    this.dist += (this.tDist - this.dist) * Math.min(1, 8 * dt);
    if (this._zoomHold > 0) {
      this._zoomHold -= dt;
      if (this._zoomHold <= 0) this.zoomTarget = 1;
    }
    this.zoom += (this.zoomTarget - this.zoom) * Math.min(1, 3.4 * dt);

    const pivot = this._pivot.copy(player.pos);
    pivot.y += 1.45;
    if (!this._pivotInit) { this._pivotSm.copy(pivot); this._pivotInit = true; }
    this._pivotSm.lerp(pivot, Math.min(1, 16 * dt));
    pivot.copy(this._pivotSm);
    if (lockTarget && lockTarget.alive) {
      // aim at mid-point between player and foe for framing
      const dx = lockTarget.pos.x - player.pos.x, dz = lockTarget.pos.z - player.pos.z;
      const d = Math.hypot(dx, dz);
      pivot.x += dx * 0.16; pivot.z += dz * 0.16;
      pivot.y += Math.min(0.5, d * 0.02);
    }

    /* 1인칭: 눈 높이 고정 시점 */
    if (this.fpv) {
      const cp0 = Math.cos(this.pitch), sp0 = Math.sin(this.pitch);
      cam.position.set(player.pos.x, player.pos.y + 1.58, player.pos.z);
      cam.lookAt(
        cam.position.x + Math.sin(this.yaw) * cp0,
        cam.position.y - sp0,
        cam.position.z + Math.cos(this.yaw) * cp0
      );
      if (this.shakeT > 0) {
        this.shakeT -= dt;
        const k = Math.max(0, this.shakeT / this.shakeDur);
        const a = this.shakeAmp * k * k;
        cam.position.y += Math.sin(performance.now() * 0.02) * a * 0.12;
        if (this.shakeT <= 0) this.shakeAmp = 0;
      }
      this.setFov();
      return;
    }

    const cp = Math.cos(this.pitch), sp = Math.sin(this.pitch);
    const dir = this._dir.set(Math.sin(this.yaw) * cp, -sp, Math.cos(this.yaw) * cp);
    const effDist = this.dist * this.zoom;
    /* 어깨 너머 시점: 오른쪽으로 살짝 비켜 세워 캐릭터가 시야를 덜 가리게 */
    const hLen = Math.hypot(dir.x, dir.z) || 1;
    const rx = -dir.z / hLen, rz = dir.x / hLen;
    const desired = this._desired.copy(pivot).addScaledVector(dir, -effDist);
    desired.x += rx * this.shoulder; desired.z += rz * this.shoulder;

    // wall / terrain collision (벽 안으로 파고들면 추가로 당긴다 — 부드럽게 수렴)
    if (this.world) {
      let t = this.world.raySafeT(pivot.x, pivot.y, pivot.z, desired.x, desired.y, desired.z);
      t = Math.max(0.18, t);
      for (let k = 0; k < 7; k++) {
        const d2 = effDist * t;
        _camDesired.copy(pivot).addScaledVector(dir, -d2);
        const gy = this.world.ground(_camDesired.x, _camDesired.z, _camDesired.y + 0.5);
        const inside = this.world.isBlocked(_camDesired.x, _camDesired.z, _camDesired.y - 1.5) ||
                       (_camDesired.y < gy + 0.3);
        if (!inside) break;
        t *= 0.7;
      }
      /* 들어갈 때는 빠르게, 빠질 때는 천천히 → 벽 앞에서 튀지 않는다 */
      const kk = t < this._tSm ? 26 : 5;
      this._tSm += (t - this._tSm) * Math.min(1, kk * dt);
      desired.copy(pivot).addScaledVector(dir, -(effDist * this._tSm));
      desired.x += rx * this.shoulder * this._tSm; desired.z += rz * this.shoulder * this._tSm;
    }

    // shake
    let sx = 0, sy = 0, sz = 0;
    if (this.shakeT > 0) {
      this.shakeT -= dt;
      const k = Math.max(0, this.shakeT / this.shakeDur);
      const a = this.shakeAmp * k * k;
      const t = performance.now() * 0.001;
      sx = Math.sin(t * 71.3) * a * 0.6 + Math.sin(t * 41.7) * a * 0.4;
      sy = Math.cos(t * 63.1) * a * 0.6 + Math.cos(t * 37.3) * a * 0.4;
      sz = Math.sin(t * 53.7) * a * 0.35;
      if (this.shakeT <= 0) this.shakeAmp = 0;
    }

    cam.position.set(desired.x + sx, desired.y + sy, desired.z + sz);
    const look = this._look.copy(pivot).addScaledVector(dir, 1.2);
    cam.lookAt(look.x, look.y + sy * 0.5, look.z);
    if (this.shakeT > 0) cam.rotateZ(Math.sin(performance.now() * 0.05) * this.shakeAmp * 0.02);
    this.setFov();
  }

  setFov() {
    const target = this.baseFov + this.punch;
    if (Math.abs(this.camera.fov - target) > 0.01) {
      this.camera.fov = target;
      this.camera.updateProjectionMatrix();
    }
  }
}
const _tmpPivot = new THREE.Vector3();
const _camDesired = new THREE.Vector3();
function pivolFix(pivot, dir, d, out) {
  return _tmpPivot.copy(pivot).addScaledVector(dir, -d);
}

/* ── 1인칭 뷰모델 (검) ────────────────────────────────────────────── */
class ViewModel {
  constructor(game) {
    this.game = game;
    const g = new THREE.Group();
    const steel = new THREE.MeshStandardMaterial({ color: 0xd2d8e2, metalness: 0.92, roughness: 0.22 });
    const gold = new THREE.MeshStandardMaterial({ color: 0x9a7f46, metalness: 0.85, roughness: 0.38 });
    const leather = new THREE.MeshStandardMaterial({ color: 0x241d16, roughness: 0.92 });
    const blade = new THREE.Mesh(new THREE.BoxGeometry(0.028, 0.012, 0.92), steel);
    blade.position.set(0, 0, -0.52);
    const edge = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.016, 0.92), steel);
    edge.position.set(0, 0, -0.52);
    const guard = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.026, 0.035), gold);
    guard.position.set(0, 0, -0.05);
    const grip = new THREE.Mesh(new THREE.CylinderGeometry(0.021, 0.023, 0.19, 8), leather);
    grip.rotation.x = Math.PI / 2; grip.position.set(0, 0, 0.06);
    for (const m of [blade, edge, guard, grip]) { m.castShadow = false; m.receiveShadow = false; m.frustumCulled = false; }
    g.add(blade, edge, guard, grip);
    this.basePos = new THREE.Vector3(0.30, -0.26, -0.55);
    this.baseRot = new THREE.Euler(-0.10, 0.16, -0.30);
    g.position.copy(this.basePos);
    g.rotation.copy(this.baseRot);
    g.visible = false;
    this.group = g;
    this.camera = game.camera;
    this.camera.add(g);
    this.t = 0;
  }

  update(dt, player) {
    const on = !!this.game.fpv;
    this.group.visible = on;
    if (!on) return;
    const t = (this.t += dt);
    let rx = this.baseRot.x, ry = this.baseRot.y, rz = this.baseRot.z;
    let px = 0, py = 0, pz = 0;
    if (player.state === 'attack') {
      const k = Math.min(1, player.stateT / Math.max(0.22, player.attackDur || 0.6));
      const sw = Math.sin(Math.min(1, k * 1.1) * Math.PI);
      rx = this.baseRot.x - sw * 1.5;
      rz = this.baseRot.z + sw * 1.1;
      py = -sw * 0.10;
    } else if (player.state === 'guard') {
      rx = this.baseRot.x + 0.30; ry = this.baseRot.y + 0.45; pz = 0.10; py = 0.06;
    } else if (player.state === 'roll') {
      rx = this.baseRot.x - 0.9; py = -0.22; pz = 0.15;
    } else if (player.state === 'plunge') {
      rx = this.baseRot.x - 1.7;
    } else if (player.sprinting) {
      const s = Math.sin(t * 9.0);
      px = s * 0.012; py = Math.abs(Math.cos(t * 9.0)) * 0.014;
      rz = this.baseRot.z + s * 0.05;
    } else {
      py = Math.sin(t * 1.7) * 0.006;
    }
    const k = Math.min(1, 16 * dt);
    this.group.rotation.x += (rx - this.group.rotation.x) * k;
    this.group.rotation.y += (ry - this.group.rotation.y) * k;
    this.group.rotation.z += (rz - this.group.rotation.z) * k;
    this.group.position.x += (this.basePos.x + px - this.group.position.x) * k;
    this.group.position.y += (this.basePos.y + py - this.group.position.y) * k;
    this.group.position.z += (this.basePos.z + pz - this.group.position.z) * k;
  }
}

/* ── Game ────────────────────────────────────────────────────────── */
class Game {
  constructor() {
    this.state = 'boot';
    this.time = 0;
    this.hitstopT = 0;
    this.enemies = [];
    this.scheduled = [];
    this.lockTarget = null;
    this.paused = false;
    this.canPointerLock = true;
    this.isMobile = matchMedia('(pointer: coarse)').matches || ('ontouchstart' in window && innerWidth < 900);
    this.lowSpec = /[?&]q=low/.test(location.search);
    this.fps = 0; this._fpsAcc = 0; this._fpsN = 0;
    this.deaths = 0;
    this.slowT = 0; this.slowScale = 1;
    this.cine = null;
    this.waves = [];
    this.playerLevels = { hp: 0, st: 0, str: 0 };
    this.graceLit = new Set();
    this.lastGrace = null;
    this.bossEngaged = false;

    /* ── 2차 시스템: 소지품 · 무기 · 드랍 · 안개 문 ── */
    this.inv = { items: {}, weapons: { straight: true, great: false, twin: false } };
    this.pickups = [];
    this.chests = [];
    this.fogGates = [];
    this.northVeil = null;
    this.menuMode = null;
  }

  async boot() {
    this.ui = new UI();
    this.ui.loading(0.01, '성채의 재를 흩는 중');

    const canvas = document.getElementById('c');
    const renderer = new THREE.WebGLRenderer({
      canvas, antialias: !this.isMobile, powerPreference: 'high-performance', alpha: false,
      stencil: false, depth: true,
      // QA/스크린샷용 (?cap=1): 캡처 시 드로잉 버퍼를 유지한다
      preserveDrawingBuffer: /[?&]cap=1/.test(location.search)
    });
    const dprCap = this.lowSpec ? 1.0 : (this.isMobile ? 1.75 : 1.75);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, dprCap));
    renderer.setSize(innerWidth, innerHeight, false);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.3;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = !this.lowSpec;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.shadowMap.autoUpdate = true;
    this.renderer = renderer;

    /* WebGL 컨텍스트 손실(저사양 기기 메모리 부족 등) 복구:
       - lost: 기본 동작을 막고 안내를 띄운다(브라우저가 복구를 시도한다)
       - restored: 후처리 렌더 타겟이 깨지므로 새로 시작한다 */
    canvas.addEventListener('webglcontextlost', (e) => {
      e.preventDefault();
      this.contextLost = true;
      if (this.ui) this.ui.toast('그래픽 장치를 다시 잡는 중…', 3000);
    });
    canvas.addEventListener('webglcontextrestored', () => {
      this.contextLost = false;
      setTimeout(() => location.reload(), 900);
    });

    const scene = new THREE.Scene();
    this.scene = scene;
    scene.fog = new THREE.FogExp2(0x1a1720, 0.0055);

    const camera = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.1, 400);
    camera.position.set(0, 14, 26);
    this.camera = camera;

    this._setupSky(scene, renderer);
    this._setupLights(scene);

    // post
    const composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    const bloom = new UnrealBloomPass(
      new THREE.Vector2(innerWidth * (this.isMobile ? 0.5 : 0.7), innerHeight * (this.isMobile ? 0.5 : 0.7)),
      this.isMobile ? 0.46 : 0.6, 0.62, 0.78);
    if (!this.lowSpec) composer.addPass(bloom);
    composer.addPass(new OutputPass());
    this.composer = composer;
    this.bloom = bloom;

    this.audio = new AudioEngine();
    this.vfx = new VFX(scene);
    this.assets = new Assets();
    this.cameraRig = new CameraRig(camera, null);
    scene.add(camera);
    this.input = new Input(canvas, this);
    this.player = new Player(this);
    this.fpv = false;
    this.viewModel = new ViewModel(this);
    this._bindUI();

    // world
    this.world = new World(scene);
    await this.world.load(p => this.ui.loading(0.02 + p * 0.8, '폐허 성채와 늪지 마을을 불러오는 중'));
    this.cameraRig.world = this.world;
    this.cameraRig.mode = 'orbit';

    this.ui.loading(0.86, '기사를 깨우는 중');
    await this.player.load('knight');
    this.ui.loading(1, '준비 완료');

    // title pose
    const arena = this.world.arenaBoss ? this.world.arenaBoss.center : new THREE.Vector3(0, 8, 0);
    this.player.spawnAt(new THREE.Vector3(arena.x, 0, arena.z + 1.5), Math.PI);
    this.player.yaw = 0; this.player.targetYaw = 0;
    this.player.root.rotation.y = 0;

    this.ui.hideLoading();
    this.state = 'title';
    document.getElementById('title-screen').classList.remove('gone');
    this._kerb();
    this._loop();
  }

  _setupSky(scene, renderer) {
    const geo = new THREE.SphereGeometry(190, 32, 20);
    const mat = new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false, fog: false,
      uniforms: {
        top: { value: new THREE.Color(0x090b14) },
        mid: { value: new THREE.Color(0x241a22) },
        bot: { value: new THREE.Color(0x6b3a24) },
        sunDir: { value: new THREE.Vector3(0.55, 0.12, 0.82).normalize() }
      },
      vertexShader: `
        varying vec3 vDir;
        void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
      fragmentShader: `
        varying vec3 vDir; uniform vec3 top; uniform vec3 mid; uniform vec3 bot; uniform vec3 sunDir;
        void main(){
          float h = clamp(vDir.y*0.5+0.5, 0.0, 1.0);
          vec3 c = mix(bot, mid, smoothstep(0.42, 0.62, h));
          c = mix(c, top, smoothstep(0.6, 0.92, h));
          float sun = pow(max(dot(normalize(vDir), sunDir), 0.0), 14.0);
          c += vec3(1.0, 0.55, 0.22) * sun * 0.55;
          float glow = pow(max(dot(normalize(vDir), sunDir), 0.0), 2.4);
          c += vec3(0.45, 0.18, 0.06) * glow * 0.18;
          // subtle stars
          float st = step(0.9992, fract(sin(dot(floor(vDir.xy*420.0), vec2(12.9898,78.233)))*43758.5453));
          c += vec3(st) * smoothstep(0.35,0.9,h) * 0.55;
          gl_FragColor = vec4(c, 1.0);
        }`
    });
    const sky = new THREE.Mesh(geo, mat);
    sky.frustumCulled = false;
    scene.add(sky);
    this.sky = sky;

    // environment reflections (armor needs this)
    const pmrem = new THREE.PMREMGenerator(renderer);
    pmrem.compileEquirectangularShader();
    const envScene = new THREE.Scene();
    const em = new THREE.Mesh(new THREE.SphereGeometry(40, 24, 16), mat.clone());
    em.material.side = THREE.BackSide;
    envScene.add(em);
    const rt = pmrem.fromScene(envScene, 0.02);
    scene.environment = rt.texture;
    pmrem.dispose();
  }

  _setupLights(scene) {
    const hemi = new THREE.HemisphereLight(0x7288b4, 0x3f3024, 1.55);
    scene.add(hemi);

    const sun = new THREE.DirectionalLight(0xffbe86, 3.3);
    sun.position.set(46, 58, 34);
    sun.castShadow = true;
    const sz = this.lowSpec ? 512 : (this.isMobile ? 1024 : 2048);
    sun.shadow.mapSize.set(sz, sz);
    const d = 42;
    sun.shadow.camera.left = -d; sun.shadow.camera.right = d;
    sun.shadow.camera.top = d; sun.shadow.camera.bottom = -d;
    sun.shadow.camera.near = 1; sun.shadow.camera.far = 190;
    sun.shadow.bias = -0.0009;
    sun.shadow.normalBias = 0.045;
    scene.add(sun);
    scene.add(sun.target);
    this.sun = sun;

    const rim = new THREE.DirectionalLight(0x4a6ba8, 1.05);
    rim.position.set(-40, 26, -50);
    scene.add(rim);
    this.rim = rim;

    // 카메라 보조광 — 캐릭터가 어둠에 묻히지 않게 (그림자 없음)
    const fill = new THREE.PointLight(0xffd6ad, 15, 16, 2);
    scene.add(fill);
    this.fill = fill;
  }

  /* ── UI wiring ─────────────────────────────────────────────────── */
  _bindUI() {
    const cards = document.getElementById('class-pick');
    const startBtn = document.getElementById('start-btn');
    const hint = document.getElementById('start-hint');
    const keys = Object.keys(CLASSES);
    cards.innerHTML = '';
    keys.forEach(k => {
      const c = CLASSES[k];
      const el = document.createElement('div');
      el.className = 'class-card' + (k === 'knight' ? ' sel' : '');
      el.dataset.key = k;
      el.innerHTML = `<div class="cc-mark"></div>
        <h3>${c.name}</h3>
        <div class="cc-en">${c.en}</div>
        <div class="cc-desc">${c.desc}</div>
        <div class="cc-stats">${c.stats.map(s => '<i class="' + (s >= 3 ? 'on' : '') + '"></i>').join('')}</div>`;
      el.addEventListener('click', () => {
        this.selectClass(k);
        cards.querySelectorAll('.class-card').forEach(e => e.classList.toggle('sel', e === el));
      });
      cards.appendChild(el);
    });
    this.selectedClass = 'knight';
    startBtn.disabled = false;
    hint.textContent = 'Esc 로 일시정지';
    startBtn.addEventListener('click', () => this.startRun());
    document.getElementById('resume-btn').addEventListener('click', () => this.togglePause(false));

    // first gesture → audio (헤드리스 QA 는 ?noaudio=1 로 오디오 초기화를 건너뛴다)
    const noAudio = /[?&]noaudio=1/.test(location.search);
    const unlock = () => {
      if (noAudio) { removeEventListener('pointerdown', unlock); removeEventListener('keydown', unlock); return; }
      this.audio.init().then(() => {
        if (!this._musicStarted) {
          this._musicStarted = true;
          this.audio.setMusic('explore');
        }
      });
      removeEventListener('pointerdown', unlock);
      removeEventListener('keydown', unlock);
    };
    addEventListener('pointerdown', unlock);
    addEventListener('keydown', unlock);

    addEventListener('resize', () => this.resize());
    document.getElementById('pt-close').addEventListener('click', () => {
      this.portraitDismissed = true;
      this.ui.portrait(false);
    });
    addEventListener('orientationchange', () => setTimeout(() => this.resize(), 240));
  }

  async selectClass(key) {
    if (!CLASSES[key] || this._classToken === key) return;
    this._classToken = key;
    this.selectedClass = key;
    this.audio.play('uiClick', { vol: 0.5 });
    await this.player.load(key);
    if (this.state === 'title') {
      const arena = this.world.arenaBoss ? this.world.arenaBoss.center : new THREE.Vector3(0, 8, 0);
      this.player.spawnAt(new THREE.Vector3(arena.x, 0, arena.z + 1.5), Math.PI);
      this.player.yaw = 0; this.player.targetYaw = 0;
      this.player.root.rotation.y = 0;
      this.player.invuln = 0;
    } else {
      this.player.revive();
      this.player.spawnAt(this.player.spawnPoint, this.player.spawnYaw);
      this.applyClassStats();
    }
  }

  applyClassStats() {
    const c = CLASSES[this.selectedClass];
    this.player.maxHp = c.hp; this.player.hp = c.hp;
    this.player.maxStamina = c.stamina; this.player.stamina = c.stamina;
    this.player.atkMul = c.atk;
    const startWeapon = c.weapon || 'straight';
    this.inv.weapons[startWeapon] = true;
    this.player.setWeapon(startWeapon);
    this.ui.setWeapon(this.player.weapon);
    this.ui.setVitals(this.player.hp, this.player.maxHp, this.player.stamina, this.player.maxStamina);
  }

  startRun() {
    if (this.state !== 'title') return;
    this.state = 'play';
    this.audio.play('titleRise', { vol: 0.8 });
    this.audio.play('uiConfirm', { vol: 0.7 });
    document.getElementById('title-screen').classList.add('gone');
    this.cameraRig.mode = 'follow';
    this.ui.showHUD(true);
    this.ui.showKeybar(!this.isMobile);
    this.ui.showTouch(this.isMobile);
    this.applyClassStats();
    this.player.flasks = this.player.maxFlasks;
    this.ui.updateFlask(this.player.flasks);
    this.ui.setRunes(0);

    const sp = this.world.spawnPoint.clone();
    const yaw = Math.PI; // facing north (-Z)
    this.player.spawnAt(sp, yaw === 0 ? 0 : yaw);
    this.player.spawnPoint.copy(sp);
    this.player.spawnYaw = 0; // face the citadel (north = -Z → yaw PI? see forward)
    this.player.targetYaw = Math.PI;
    this.player.yaw = Math.PI;
    this.lastGrace = null;

    // grace triggers
    this.world.graces.forEach(g => { g.lit = false; });
    this.ui.objective('북쪽 폐허 성채로 향하라');
    this.cameraRig.setPose(Math.PI, 0.24, 5.6);
    this.cameraRig.yaw = Math.PI; this.cameraRig.tYaw = Math.PI;

    setTimeout(() => {
      this.ui.banner('잿빛 성채', 'ASHEN CITADEL', 'gold', 2600);
    }, 500);
    setTimeout(() => {
      this.ui.toast(this.isMobile
        ? '좌측 패드로 이동 · 오른쪽 드래그로 시점 · 버튼으로 공격'
        : 'WASD 이동 · 마우스로 시점 · 좌클릭 공격', 3600);
    }, 3200);

    this.spawnEnemies();
    this._spawnGraceFX();
    this._setupVeils();
    this._spawnChests();
    this.ui.setWeapon(this.player.weapon);
    this.ui.setEnchant(null);
    this.ui.guardIndicator(false);
  }

  /* 후반 구역(대성당) 백그라운드 스트리밍 — 몹 로드가 끝난 뒤에 시작해
     GPU 메모리 피크를 피한다. */
  _beginStreaming() {
    if (this._streaming || !this.world.deferredIds || !this.world.deferredIds.length) return;
    this._streaming = true;
    this.ui.toast('북쪽 대성당을 불러오는 중…', 2400);
    setTimeout(() => {
      this.world.loadDeferred(this.world.deferredIds, (id) => this.onRegionLoaded(id));
    }, 900);
  }

  /* ── 안개 문 · 결계 ────────────────────────────────────────────── */
  _setupVeils() {
    const W = this.world;
    // 1) 북문(z=-60) 너머 대성당: 스트리밍 완료까지 통행 차단
    if (W.deferredIds && W.deferredIds.indexOf('region03') >= 0 && !W.regionReady.region03) {
      const v = W.addVeil({
        id: 'north_gate', x: 0, z: -57.5, width: 7.6, height: 8.6,
        y0: W.top(0, -57.5) - 0.2, color: 0xffe2a6, opacity: 0.7, blocking: true
      });
      this.northVeil = v;
    }
    // 2) 1구역 아레나 보스 앞 황금 안개 문
    const a = W.arenaBoss;
    if (a) {
      const z = a.center.z + a.radius + 1.2;
      const v = W.addVeil({
        id: 'fog_arena', x: 0, z, width: Math.min(13, a.radius * 1.2), height: 7.6,
        y0: W.top(0, z) - 0.1, color: 0xffd07a, opacity: 0.46, blocking: false
      });
      this.fogGates.push({ id: 'fog_arena', veil: v, z, boss: this.boss, triggered: false });
    }
  }

  _setupFinalFog() {
    const lm = this.world.landmarks && this.world.landmarks.ARENA03;
    if (!lm || this.fogGates.some(g => g.id === 'fog_final')) return;
    const z = lm.z + 10.6;
    const v = this.world.addVeil({
      id: 'fog_final', x: 0, z, width: 13, height: 8.4,
      y0: this.world.ground(0, z, lm.y + 2.5) - 0.1, color: 0xffcf82, opacity: 0.5, blocking: false
    });
    this.fogGates.push({ id: 'fog_final', veil: v, z, boss: this.finalBoss, triggered: false });
  }

  updateFogGates(dt) {
    const p = this.player;
    for (const g of this.fogGates) {
      if (g.cleared) continue;
      const near = Math.abs(p.pos.z - g.z) < 1.3 && Math.abs(p.pos.x - g.veil.x) < g.veil.halfW;
      if (!g.triggered && near) {
        g.triggered = true;
        g.veil.blocking = true;   // 지나간 뒤에는 돌아갈 수 없다
        this.ui.banner('황금 안개를 지났다', 'FOG GATE', 'grace', 2000);
        this.ui.killFlash(true);
        this.cameraRig.fovPunch(5);
        this.cameraRig.shake(0.3, 0.35);
        this.audio.play('grace', { vol: 0.5, rate: 0.8 });
        this.audio.setMusic('boss');
        this.vfx.ring(p.pos.clone().setY(p.pos.y + 0.05), 0.6, 9, 0.9, 0xffd48a, 0.8);
        this.vfx.souls(p.pos.clone().setY(p.pos.y + 1), 0xffd9a0, 34);
        const b = g.boss || (g.id === 'fog_final' ? this.finalBoss : null);
        if (b && b.alive && b.model) b.aggro = true;
      }
      if (g.triggered && g.boss && !g.boss.alive) {
        g.cleared = true;
        g.veil.targetFade = 0;
        g.veil.blocking = false;
      }
    }
  }

  /* ── enemies ───────────────────────────────────────────────────── */
  async spawnEnemies() {
    const W = this.world;
    const defs = [
      /* 늪지 마을 (region02, offset z+120) */
      { file: 'Maria_mx.glb', name: '그림자 검객', kind: 'mob', hp: 145, speed: 2.6, dmg: 24, scale: 1.0, height: 1.85, runes: 120, x: 12, z: 116, yaw: 0.6, ry: 2.6, tint: 0x8898bb },
      { file: 'Skeletonzombie_mx.glb', name: '성채의 망령 기사', kind: 'mob', hp: 165, speed: 2.0, dmg: 26, scale: 1.0, height: 2.05, runes: 95, x: -13, z: 110, yaw: 2.2, ry: 2.6 },
      { file: 'Warrok_mx.glb', name: '갑주 투사', kind: 'mob', hp: 250, speed: 1.62, dmg: 34, scale: 1.15, height: 2.65, runes: 150, x: 26, z: 96, yaw: 3.6, ry: 2.6 },
      /* 성채 (region01) */
      { file: 'Skeletonzombie_mx.glb', name: '성채의 망령 기사', kind: 'mob', hp: 170, speed: 2.0, dmg: 26, scale: 1.0, height: 2.05, runes: 100, x: -15, z: 4, yaw: 1.2, ry: 7.6 },
      { file: 'Vampire_mx.glb', name: '서리 흡혈귀', kind: 'mob', hp: 200, speed: 1.78, dmg: 30, scale: 1.03, height: 1.95, runes: 120, x: 15, z: -10, yaw: 4.2, ry: 7.6 },
      { file: 'Maria_mx.glb', name: '그림자 검객', kind: 'mob', hp: 150, speed: 2.55, dmg: 25, scale: 1.0, height: 1.85, runes: 120, x: 6, z: 16, yaw: 2.9, ry: 7.6, tint: 0x8898bb }
    ];

    // 중간보스: 성문의 수문장 (midboss_optimized — 방패 8클립)
    const midPos = new THREE.Vector3(0, 0, 22.5);
    midPos.y = W.top(midPos.x, midPos.z);
    const mid = new Enemy(this, {
      file: 'MidbossGatekeeper_rigged.glb', name: '성문의 수문장 · 도른', kind: 'midboss',
      hp: 860, speed: 2.35, dmg: 42, rawScale: 2.0, gateClips: true, runes: 900,
      pos: midPos, yaw: Math.PI
    });
    this.midboss = mid;
    this.enemies.push(mid);

    // citadel boss (arena)
    const bp = W.arenaBoss ? W.arenaBoss.center.clone() : new THREE.Vector3(0, 0, 0);
    bp.y = W.top(bp.x, bp.z);
    const boss = new Enemy(this, {
      file: 'Demon_mx.glb', name: '수정 성채의 악마 · 아르곤', kind: 'boss',
      hp: 1080, speed: 2.15, dmg: 44, scale: 1.95, runes: 2400,
      pos: bp, yaw: 0
    });
    this.boss = boss;
    this.bossHome = bp.clone();
    this.enemies.push(boss);

    const queue = [...defs.map(d => ({ type: 'mob', d })), { type: 'mid', e: mid }, { type: 'boss', e: boss }];
    for (const item of queue) {
      if (this.state === 'boot') return;
      try {
        if (item.type === 'mob') {
          const d = item.d;
          const p = W.findOpen(d.x, d.z, d.ry || 2.6);
          const e = new Enemy(this, Object.assign({}, d, { pos: p, yaw: d.yaw, kind: 'mob' }));
          await e.load();
          this.enemies.push(e);
          e.root.visible = true;
          // hidden until loaded
        } else {
          item.e.root.visible = false;
          await item.e.load();
          item.e.root.visible = true;
        }
      } catch (err) {
        console.warn('enemy load failed', err && err.message);
      }
    }
    this.allEnemiesReady = true;
    this._beginStreaming();
  }

  _spawnGraceFX() {
    for (const g of this.world.graces) {
      const light = new THREE.PointLight(0xffc46a, 8, 14, 1.7);
      light.position.copy(g.pos).add(new THREE.Vector3(0, 1.2, 0));
      this.scene.add(light);
      g.light = light;
      g.baseI = 8;
      g.t = Math.random() * 10;
    }
  }

  onRegionLoaded(id) {
    if (id === 'region03') {
      this.spawnFinalBoss();
      this._setupFinalFog();
      this._spawnChests([{ x: 32, z: -122, loot: ['magic', 'ember'] }]);
      if (this.northVeil) {
        this.northVeil.targetFade = 0;
        this.northVeil.blocking = false;
      }
      if (this.ui) {
        this.ui.toast('북문이 열렸다 — 대성당으로 향하라', 2800);
        this.ui.banner('대성당 · 왕좌의 회랑', 'GRAND CATHEDRAL', 'grace', 2600);
        this.audio.play('titleRise', { vol: 0.5, rate: 0.8 });
      }
    }
  }

  async spawnFinalBoss() {
    if (this.finalBoss) return;
    const center = (this.world.landmarks && this.world.landmarks.ARENA03)
      ? this.world.landmarks.ARENA03.clone()
      : new THREE.Vector3(0, 9.05, -136);
    center.y = this.world.ground(center.x, center.z, center.y + 1.5);
    const boss = new Enemy(this, {
      file: 'Paladin_mx.glb', name: '무너진 왕좌의 주인 · 오르반', kind: 'boss',
      hp: 1500, speed: 2.3, dmg: 52, scale: 3.1, runes: 5000, pos: center, yaw: Math.PI, tint: 0x8a7f96
    });
    this.finalBoss = boss;
    this.enemies.push(boss);
    boss.root.visible = false;
    try {
      await boss.load();
      boss.root.visible = true;
    } catch (e) { console.warn('final boss load failed', e && e.message); }
  }

  /* ── combat helpers ────────────────────────────────────────────── */
  hitEnemies(origin, dir, range, arc, dmg, opts = {}) {
    let hits = 0;
    const ox = origin.x, oz = origin.z;
    const dx = dir.x, dz = dir.z;
    for (const e of this.enemies) {
      if (!e.alive || !e.model) continue;
      const ex = e.pos.x - ox, ez = e.pos.z - oz;
      const dist = Math.hypot(ex, ez);
      const rad = (e.kind === 'boss' ? 1.9 : e.kind === 'midboss' ? 1.5 : 0.85);
      if (dist > range + rad) continue;
      const dy = Math.abs(e.pos.y - origin.y);
      if (dy > 2.6) continue;
      const nx = ex / (dist || 1), nz = ez / (dist || 1);
      const ang = Math.acos(Math.max(-1, Math.min(1, nx * dx + nz * dz)));
      if (ang > arc && dist > rad + 0.5) continue;
      // hit point
      const hp = new THREE.Vector3(e.pos.x, e.pos.y + (e.kind === 'mob' ? 1.15 : 1.5) * e.scale * 0.7, e.pos.z);
      e.takeDamage(dmg, opts, origin);
      this.vfx.spark(hp, dir, opts.spark != null ? opts.spark : 0xffd9a0, opts.heavy ? 30 : 18, opts.heavy ? 1.5 : 1);
      this.vfx.blood(hp, dir, opts.heavy ? 12 : 7);
      this.vfx.flashAt(hp, 0xffb478, opts.heavy ? 30 : 16, 0.12);
      this.audio.play(opts.heavy ? 'hitHeavy' : 'hit', { vol: 0.85, rate: 0.95 + Math.random() * 0.15 });
      if (opts.heavy) this.audio.play('slashHeavy', { vol: 0.5, rate: 0.9 });
      hits++;
      if (e.kind !== 'mob') this.ui.bossSet(e.hp / e.maxHp);
      if (!e.aggro) e.aggro = true;
    }
    return hits;
  }

  onEnemyDeath(enemy) {
    this.player.runes += enemy.runes;
    this.ui.setRunes(this.player.runes);
    if (enemy === this.lockTarget) this.lockTarget = null;
    this.rollDrop(enemy);
    if (enemy.kind === 'mob') {
      this.ui.toast('+' + enemy.runes + ' 룬', 1200);
      return;
    }
    this.bossKillSequence(enemy);
  }

  /* ── 보스 막타 연출: 0.25배속 + 줌인 + 플래시 + FELLED 배너 ──────── */
  bossKillSequence(enemy) {
    const isFinal = enemy === this.finalBoss;
    this.slowmo(0.25, 1.7);
    this.cameraRig.zoomPunch(0.58, 1.9);
    this.cameraRig.shake(0.5, 0.7);
    this.cameraRig.fovPunch(7);
    this.ui.killFlash(true);
    this.vfx.flashAt(enemy.pos.clone().setY(enemy.pos.y + 1.7), 0xffcf80, 46, 0.55);
    this.vfx.ring(enemy.pos.clone().setY(enemy.pos.y + 0.05), 1, 14, 1.1, 0xffd48a, 0.9);
    this.audio.setMusic('none');
    this.audio.play('bossDeath', { vol: 1.0, rate: isFinal ? 0.62 : 0.8 });
    this.bossEngaged = false;

    setTimeout(() => {
      this.ui.banner(isFinal ? 'DEMIGOD FELLED' : 'GREAT ENEMY FELLED',
        isFinal ? '무너진 왕좌의 주인 쓰러지다' : enemy.name + ' 쓰러지다', 'gold', 4200);
      this.audio.play('win', { vol: 0.95, rate: isFinal ? 0.92 : 1 });
    }, 460);

    if (enemy === this.midboss) {
      setTimeout(() => {
        this.ui.objective('성채 깊은 곳, 무너진 왕좌로 향하라');
        this.ui.toast('성문이 열렸다', 2200);
      }, 3200);
    } else if (enemy === this.boss) {
      setTimeout(() => {
        this.ui.objective('북쪽 대성당, 무너진 왕좌로 향하라');
        this.ui.toast('성채 북문의 결계가 걷혔다 — 대성당으로', 3200);
      }, 3200);
    } else if (enemy === this.finalBoss) {
      setTimeout(() => {
        this.ui.objective('재가 다시 잠들었다');
        setTimeout(() => this.ui.banner('잿빛 성채', '축하한다, 방랑자여 — 왕좌는 이제 너의 것이다', 'grace', 5600), 4200);
      }, 3200);
    }
    setTimeout(() => { if (!this.player.dead) this.audio.setMusic('explore'); }, 4200);
  }

  onPlayerDeath() {
    this.deaths++;
    this.ui.death(true);
    this.audio.play('lose', { vol: 1.0 });
    this.audio.setMusic('none');
    this.lockTarget = null;
    setTimeout(() => {
      this.respawn();
    }, 4200);
  }

  respawn() {
    this.ui.death(false);
    this.player.revive();
    const g = this.lastGrace ? this.lastGrace.pos : this.world.spawnPoint;
    const yaw = this.lastGrace ? this.lastGrace.yaw || 0 : Math.PI;
    this.player.spawnAt(g.clone(), yaw);
    this.player.spawnPoint.copy(g);
    this.player.flasks = this.player.maxFlasks;
    this.player.hp = this.player.maxHp;
    this.ui.updateFlask(this.player.flasks);
    this.audio.setMusic('explore');
    this.bossEngaged = false;
    // reset bosses that were engaged
    for (const e of this.enemies) {
      if (!e.alive) continue;
      if (e === this.boss) { e.hp = e.maxHp; e.phase = 1; e.pos.copy(this.bossHome); }
      if (e === this.midboss) { e.hp = e.maxHp; e.phase = 1; }
      e.aggro = false; e.state = 'idle'; e.ui = null;
      e.actions && e.actions.roar && e.actions.roar.setEffectiveWeight(0);
    }
    if (this.boss) this.ui.bossHide();
    // 안개 문 초기화 (살아있는 보스의 문은 다시 통행 가능)
    for (const g of this.fogGates) {
      if (g.boss && !g.boss.alive) continue;
      g.triggered = false;
      g.veil.blocking = false;
      g.veil.targetFade = 1;
    }
    this.closePanels();
  }

  hitstop(sec) { this.hitstopT = Math.max(this.hitstopT, sec); }

  schedule(delay, fn) { this.scheduled.push({ t: delay, fn }); }

  slowmo(scale, dur) { this.slowScale = scale; this.slowT = Math.max(this.slowT, dur); }

  findRiposteTarget(pos, yaw, range) {
    let best = null, bestD = range;
    const fx = Math.sin(yaw), fz = Math.cos(yaw);
    for (const e of this.enemies) {
      if (!e.alive || !e.model) continue;
      if (!e.riposteUntil || this.time > e.riposteUntil) continue;
      const dx = e.pos.x - pos.x, dz = e.pos.z - pos.z;
      const d = Math.hypot(dx, dz);
      if (d > bestD) continue;
      const dot = (dx * fx + dz * fz) / (d || 1);
      if (dot < -0.2) continue;
      best = e; bestD = d;
    }
    return best;
  }

  /* 전회: 전방으로 뻗는 황금 검기 파동 */
  spawnAshWave(pos, dir, mul) {
    const geo = new THREE.RingGeometry(0.72, 1.0, 40, 1, -1.0, 2.0);
    geo.rotateX(-Math.PI / 2);
    const mat = new THREE.MeshBasicMaterial({
      color: 0xffdc94, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide, depthWrite: false
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(pos.x + dir.x * 1.3, pos.y + 0.75, pos.z + dir.z * 1.3);
    mesh.rotation.y = Math.atan2(dir.x, dir.z);
    mesh.scale.setScalar(1.1);
    this.scene.add(mesh);
    const w = { mesh, dir: dir.clone(), t: 0, dur: 0.62, hit: new Set(), mul, pos: pos.clone() };
    this.waves.push(w);
    this.audio.play('ult_sword' in this.audio.buffers ? 'ult_sword' : 'slashHeavy', { vol: 0.9, rate: 0.9 });
    this.audio.play('slashHeavy', { vol: 0.8, rate: 0.7 });
    this.vfx.spark(pos.clone().setY(pos.y + 1.0), dir, 0xffe0a0, 24, 1.4);
    this.vfx.flashAt(pos.clone().setY(pos.y + 1.2), 0xffcf80, 26, 0.25);
  }

  updateWaves(dt) {
    for (let i = this.waves.length - 1; i >= 0; i--) {
      const w = this.waves[i];
      w.t += dt;
      const k = w.t / w.dur;
      const dist = 17 * (1 - Math.pow(1 - k, 1.7));
      w.mesh.position.set(w.pos.x + w.dir.x * dist, w.pos.y + 0.78, w.pos.z + w.dir.z * dist);
      w.mesh.scale.setScalar(1.1 + k * 1.9);
      w.mesh.material.opacity = Math.max(0, 1 - Math.pow(k, 1.8));
      const cx = w.mesh.position.x, cz = w.mesh.position.z;
      // trail sparks
      if (Math.random() < 0.9) {
        this.vfx.spark(new THREE.Vector3(cx, w.pos.y + 0.7 + Math.random() * 1.4, cz), w.dir, 0xffd88c, 2, 0.5);
      }
      for (const e of this.enemies) {
        if (!e.alive || !e.model || w.hit.has(e)) continue;
        const d = Math.hypot(e.pos.x - cx, e.pos.z - cz);
        if (d < 2.3) {
          w.hit.add(e);
          const dmg = Math.round(42 * w.mul);
          e.takeDamage(dmg, { heavy: true, poise: 55 }, w.pos);
          const hp = new THREE.Vector3(e.pos.x, e.pos.y + 1.3, e.pos.z);
          this.vfx.spark(hp, w.dir, 0xffe0a8, 26, 1.5);
          this.vfx.blood(hp, w.dir, 10);
          this.audio.play('hitHeavy', { vol: 0.85, rate: 1.1 });
          this.cameraRig.shake(0.35, 0.2);
        }
      }
      if (w.t >= w.dur) {
        this.scene.remove(w.mesh);
        w.mesh.geometry.dispose(); w.mesh.material.dispose();
        this.waves.splice(i, 1);
      }
    }
  }

  /* ── 보스 2페이즈 연출 ─────────────────────────────────────────── */
  bossCinematic(boss) {
    if (this.cine) return;
    const lines = boss.kind === 'boss'
      ? ['“…아직, 재가 식지 않았다.”', '“무너진 왕좌에 다시 불을 지피마.”']
      : ['“성문은… 네게 열리지 않는다.”', '“이 다리에서 재가 되어라.”'];
    const line = lines[Math.floor(Math.random() * lines.length)];
    this.cine = { t: 0, dur: 3.0, boss, from: this.camera.position.clone() };
    this.ui.cine(true, boss.name, line);
    this.audio.play('phase', { vol: 0.9, rate: 1 });
    this.slowmo(0.32, 2.4);
    if (document.pointerLockElement) { /* keep lock; camera is scripted */ }
  }

  updateCine(raw) {
    const c = this.cine;
    if (!c) return;
    c.t += raw;
    const b = c.boss;
    const k = Math.min(1, c.t / 0.55);
    const hold = 1.9;
    const outK = Math.max(0, Math.min(1, (c.t - (0.55 + hold)) / 0.55));
    const h = (b.norm ? b.norm.height : 3.2);
    const ang = b.yaw + 0.7;
    const dist = h * 1.55;
    const target = new THREE.Vector3(
      b.pos.x + Math.sin(ang) * dist,
      b.pos.y + h * 0.52,
      b.pos.z + Math.cos(ang) * dist
    );
    const look = new THREE.Vector3(b.pos.x, b.pos.y + h * 0.55, b.pos.z);
    const cam = this.camera.position;
    if (outK <= 0) {
      cam.lerpVectors(c.from, target, k * k * (3 - 2 * k));
      this.camera.lookAt(look);
    } else {
      // 복귀: 플레이어 뒤로
      const p = this.player.pos;
      const back = new THREE.Vector3(
        p.x - Math.sin(this.cameraRig.yaw) * 5.4,
        p.y + 2.6,
        p.z - Math.cos(this.cameraRig.yaw) * 5.4
      );
      cam.lerpVectors(target, back, outK * outK * (3 - 2 * outK));
      this.camera.lookAt(p.x, p.y + 1.4, p.z);
    }
    if (c.t >= 0.55 + hold + 0.55) {
      this.cine = null;
      this.ui.cine(false);
    }
  }

  /* ── 축복 메뉴 ─────────────────────────────────────────────────── */
  openGraceMenu(grace) {
    if (this.state !== 'play') return;
    this.state = 'menu';
    if (document.pointerLockElement) document.exitPointerLock();
    this.audio.play('uiConfirm', { vol: 0.7, rate: 0.9 });
    this.renderGraceMenu(grace);
  }

  renderGraceMenu(grace) {
    const p = this.player;
    const lv = this.playerLevels;
    const base = 150;
    const total = lv.hp + lv.st + lv.str;
    const cost = Math.round(base * Math.pow(1.17, total));
    const stats = [
      { key: 'hp', name: '생명력', desc: '+14 HP', level: lv.hp + 1, cost },
      { key: 'st', name: '지구력', desc: '+10 ST', level: lv.st + 1, cost },
      { key: 'str', name: '힘', desc: '+6% 공격', level: lv.str + 1, cost }
    ];
    const graces = this.world.graces.filter(g => g.lit).map(g => ({
      name: g.name, pos: g.pos, here: grace && g === grace
    }));
    this.ui.graceMenu(true, {
      graceName: grace ? grace.name : '축복',
      runes: p.runes,
      stats,
      graces: graces.length ? graces : [{ name: '아직 발견한 축복이 없다', here: true }],
      onLevel: (key) => this.levelUp(key, cost, grace),
      onTravel: (g) => this.fastTravel(g)
    });
  }

  levelUp(key, cost, grace) {
    const p = this.player;
    if (p.runes < cost) { this.audio.play('uiClick', { vol: 0.4 }); return; }
    p.runes -= cost;
    this.playerLevels[key]++;
    if (key === 'hp') { p.maxHp += 14; p.hp = p.maxHp; }
    if (key === 'st') { p.maxStamina += 10; p.stamina = p.maxStamina; }
    if (key === 'str') { p.atkMul *= 1.06; }
    this.ui.setRunes(p.runes);
    this.ui.setVitals(p.hp, p.maxHp, p.stamina, p.maxStamina);
    this.audio.play('grace', { vol: 0.5 });
    this.vfx.souls(p.pos.clone().setY(p.pos.y + 1), 0xffe0a0, 16);
    this.renderGraceMenu(grace);
  }

  fastTravel(g) {
    const p = this.player;
    this.closeGraceMenu();
    this.ui.banner('축복 이동', g.name, 'grace', 2200);
    this.game && null;
    setTimeout(() => {
      p.spawnAt(g.pos.clone().add(new THREE.Vector3(0, 0.2, 0)), 0);
      p.flasks = p.maxFlasks;
      p.hp = p.maxHp;
      p.fp = p.maxFp;
      this.ui.updateFlask(p.flasks);
      this.audio.play('grace', { vol: 0.75 });
      this.cameraRig.setPose(0, 0.25, 5.6);
      this.cameraRig.yaw = 0; this.cameraRig.tYaw = 0;
      // 가까운 보스 리셋
      for (const e of this.enemies) {
        if (e.kind !== 'mob' && e.alive) { e.aggro = false; e.state = 'idle'; }
      }
      this.ui.bossHide();
      this.activeBoss = null;
    }, 350);
  }

  closeGraceMenu() {
    this.closePanels();
  }

  /* ══ 소지품 · 무기 · 드랍 · 보물상자 ══════════════════════════════ */
  addItem(key, n = 1) {
    const def = ITEMS[key];
    if (!def) return;
    if (def.kind === 'weapon') {
      if (this.inv.weapons[def.weapon]) {
        this.player.runes += 140;
        this.ui.setRunes(this.player.runes);
        this.ui.toast('이미 가진 무기 — 룬으로 변환', 1600);
        return;
      }
      this.inv.weapons[def.weapon] = true;
      this.ui.toast(def.name + ' 획득 — 소지품(I)에서 장비 가능', 2800);
      this.audio.play('uiConfirm', { vol: 0.85 });
      return;
    }
    this.inv.items[key] = (this.inv.items[key] || 0) + n;
    this.ui.toast(def.name + (n > 1 ? ' ×' + n : '') + ' 획득', 1800);
    this.audio.play('shard', { vol: 0.5, rate: 1.1 });
  }

  rollDrop(enemy) {
    const pos = enemy.pos.clone();
    if (enemy === this.midboss) {
      this.spawnPickup(pos, 'weaponTwin', -0.8);
      this.spawnPickup(pos, 'ember', 0.8);
      return;
    }
    if (enemy === this.boss) {
      this.spawnPickup(pos, 'weaponGreat', -0.9);
      this.spawnPickup(pos, 'fire', 0.9);
      return;
    }
    if (enemy === this.finalBoss) {
      this.spawnPickup(pos, 'magic', -0.9);
      this.spawnPickup(pos, 'ember', 0.9);
      return;
    }
    const r = Math.random();
    if (r < 0.42) this.spawnPickup(pos, 'shard', (Math.random() - 0.5) * 1.2);
    else if (r < 0.52) this.spawnPickup(pos, 'ember', (Math.random() - 0.5) * 1.2);
  }

  spawnPickup(pos, key, spread = 0) {
    const def = ITEMS[key];
    if (!def) return;
    const color = def.kind === 'weapon' ? 0xffe6b0 : (def.el === 'fire' ? 0xff9040 : def.el === 'magic' ? 0x9fd8ff : 0xd9c07a);
    const geo = new THREE.OctahedronGeometry(0.17, 0);
    const mat = new THREE.MeshStandardMaterial({
      color, emissive: color, emissiveIntensity: 1.5, metalness: 0.6, roughness: 0.3,
      transparent: true, opacity: 0.96
    });
    const mesh = new THREE.Mesh(geo, mat);
    const g = this.world.top(pos.x + spread, pos.z);
    const baseY = (g < -9 ? pos.y : g) + 0.85;
    mesh.position.set(pos.x + spread, baseY, pos.z);
    this.scene.add(mesh);
    this.pickups.push({ mesh, key, baseY, t: Math.random() * 6, taken: false });
    this.vfx.souls(mesh.position.clone(), color, 12);
  }

  updatePickups(dt) {
    const p = this.player;
    for (let i = this.pickups.length - 1; i >= 0; i--) {
      const it = this.pickups[i];
      it.t += dt;
      it.mesh.rotation.y += dt * 1.6;
      it.mesh.position.y = it.baseY + Math.sin(it.t * 2.1) * 0.14;
      const d = Math.hypot(it.mesh.position.x - p.pos.x, it.mesh.position.z - p.pos.z);
      if (d < 1.7 && Math.abs(it.mesh.position.y - p.pos.y) < 2.6) {
        this.addItem(it.key, 1);
        this.vfx.spark(it.mesh.position.clone(), null, 0xffe0a0, 20, 1.1);
        this.scene.remove(it.mesh);
        it.mesh.geometry.dispose(); it.mesh.material.dispose();
        this.pickups.splice(i, 1);
      }
    }
  }

  equipWeapon(key) {
    if (!this.inv.weapons[key]) {
      this.ui.toast('아직 얻지 못한 무기다', 1400);
      return;
    }
    if (this.player.setWeapon(key)) {
      this.ui.setWeapon(this.player.weapon);
      this.ui.toast(this.player.weapon.name + ' 장비', 1600);
      this.audio.play('uiConfirm', { vol: 0.7 });
      if (this.state === 'menu') this.renderInventory();
    }
  }

  toggleMute() {
    const m = this.audio.toggleMute();
    this.ui.toast(m ? '음소거' : '소리 켜짐', 1200);
    const el = document.querySelector('.tbtn.mute');
    if (el) el.classList.toggle('off', m);
  }

  useItem(key) {
    const def = ITEMS[key];
    const cnt = this.inv.items[key] || 0;
    if (!def || cnt <= 0) return;
    if (def.kind === 'rune') {
      this.player.runes += def.runes;
      this.ui.setRunes(this.player.runes);
    } else if (def.kind === 'flask') {
      this.player.flasks = Math.min(this.player.maxFlasks, this.player.flasks + (def.flasks || 1));
      this.ui.updateFlask(this.player.flasks);
    } else if (def.kind === 'enchant') {
      this.player.applyEnchant(def.el);
      this.ui.setEnchant(ENCHANTS[def.el]);
    } else if (def.kind === 'weapon') {
      this.equipWeapon(def.weapon);
      return;
    }
    this.audio.play('uiConfirm', { vol: 0.7 });
    this.inv.items[key] = cnt - 1;
    if (this.inv.items[key] <= 0) delete this.inv.items[key];
    this.renderInventory();
  }

  renderInventory() {
    const weapons = Object.keys(WEAPONS)
      .filter(k => this.inv.weapons[k])
      .map(k => Object.assign({}, WEAPONS[k], { equipped: this.player.weapon.key === k }));
    const items = Object.keys(this.inv.items).map(k => Object.assign({}, ITEMS[k], { count: this.inv.items[k] }));
    this.ui.inventory(true, {
      sub: this.selectedClass === 'knight' ? '방랑 기사의 짐' : this.selectedClass === 'crystal' ? '수정 기사의 짐' : '유랑 사무라이의 짐',
      weapons, items,
      onEquip: (k) => { this.equipWeapon(k); this.renderInventory(); },
      onUse: (k) => this.useItem(k)
    });
  }

  toggleInventory() {
    if (this.state === 'play') this.openInventory();
    else if (this.state === 'menu' && this.menuMode === 'inventory') this.closePanels();
  }

  openInventory() {
    if (this.state !== 'play') return;
    this.state = 'menu';
    this.menuMode = 'inventory';
    if (document.pointerLockElement) document.exitPointerLock();
    this.audio.play('uiClick', { vol: 0.6 });
    this.renderInventory();
  }

  closePanels() {
    this.ui.inventory(false);
    this.ui.graceMenu(false);
    this.menuMode = null;
    if (this.state === 'menu') {
      this.state = 'play';
      this.lastTime = performance.now();
    }
  }

  /* ── 보물상자 ──────────────────────────────────────────────────── */
  _spawnChests(extra) {
    const spots = extra || [
      { x: 19, z: 7, loot: ['weaponGreat', 'shard'] },
      { x: 28, z: 94, loot: ['fire', 'shard'] }
    ];
    for (const s of spots) {
      const gy = this.world.top(s.x, s.z);
      if (gy < -9) continue;
      const grp = new THREE.Group();
      const wood = new THREE.MeshStandardMaterial({ color: 0x4a3520, roughness: 0.85, metalness: 0.1 });
      const iron = new THREE.MeshStandardMaterial({ color: 0x6d5a3a, roughness: 0.55, metalness: 0.7, emissive: 0x150d05 });
      const base = new THREE.Mesh(new THREE.BoxGeometry(1.25, 0.62, 0.8), wood);
      base.position.y = 0.31; base.castShadow = true; base.receiveShadow = true;
      const lid = new THREE.Mesh(new THREE.BoxGeometry(1.28, 0.2, 0.84), iron);
      lid.position.set(0, 0.68, -0.02); lid.castShadow = true;
      const band = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.1, 0.86), iron);
      band.position.y = 0.36;
      grp.add(base, lid, band);
      grp.position.set(s.x, gy, s.z);
      grp.rotation.y = Math.random() * Math.PI * 2;
      this.scene.add(grp);
      this.chests.push({ grp, lid, pos: new THREE.Vector3(s.x, gy, s.z), loot: s.loot, opened: false, t: 0 });
    }
  }

  updateChests(dt) {
    const p = this.player;
    for (const c of this.chests) {
      if (c.opened) {
        c.t += dt;
        c.lid.rotation.x = Math.min(-1.5, c.lid.rotation.x - dt * 3.4);
        continue;
      }
      const d = Math.hypot(c.pos.x - p.pos.x, c.pos.z - p.pos.z);
      if (d < 2.2 && Math.abs(c.pos.y - p.pos.y) < 2.5) {
        c.opened = true;
        this.ui.toast('보물상자를 열었다', 1600);
        this.audio.play('uiConfirm', { vol: 0.8, rate: 0.85 });
        this.vfx.spark(c.pos.clone().setY(c.pos.y + 0.8), null, 0xffd88c, 26, 1.3);
        c.loot.forEach((k, i) => this.spawnPickup(c.pos.clone().setY(c.pos.y), k, (i - 0.5) * 0.9));
      }
    }
  }

  togglePause(force) {
    if (this.state !== 'play') return;
    const on = force === undefined ? !this.paused : force;
    this.paused = on;
    this.ui.pause(on);
    if (on) {
      this.audio.suspend();
      if (document.pointerLockElement) document.exitPointerLock();
    } else {
      this.audio.resume();
      this.input.requestLockSafe && this.input.requestLockSafe();
      this.lastTime = performance.now();
    }
  }

  onPointerLockChange(locked) {
    this.canPointerLock = true;
  }

  debugToggle() {
    this.debugTop = !this.debugTop;
    if (this.debugTop) {
      this._dbgCam = this.camera.clone();
    }
  }

  /* ── lock-on ───────────────────────────────────────────────────── */
  toggleLock() {
    if (this.lockTarget) { this.lockTarget = null; this.audio.play('uiClick', { vol: 0.3 }); return; }
    const p = this.player;
    let best = null, bestScore = 1e9;
    const fx = Math.sin(p.yaw), fz = Math.cos(p.yaw);
    for (const e of this.enemies) {
      if (!e.alive || !e.model) continue;
      const dx = e.pos.x - p.pos.x, dz = e.pos.z - p.pos.z;
      const d = Math.hypot(dx, dz);
      if (d > 26 || d < 0.5) continue;
      if (Math.abs(e.pos.y - p.pos.y) > 9) continue;
      const dot = (dx * fx + dz * fz) / d;
      const facing = dot > 0.2 ? 0 : 1;
      const score = d * 0.6 + facing * 14 + (1 - dot) * 6;
      if (score < bestScore) { bestScore = score; best = e; }
    }
    if (best) {
      this.lockTarget = best;
      this.audio.play('uiClick', { vol: 0.4 });
    }
  }

  /* ── frame ─────────────────────────────────────────────────────── */
  _loop() {
    this.lastTime = performance.now();
    this._lastRaf = performance.now();
    const tick = (now) => {
      this._lastRaf = performance.now();
      requestAnimationFrame(tick);
      this._tick(now);
    };
    this._tickFn = tick;
    requestAnimationFrame(tick);
    // 일부 브라우저/헤드리스에서 rAF가 멈추면 타이머로 이어간다 (탭이 보일 때만)
    setInterval(() => {
      const now = performance.now();
      if (document.visibilityState === 'visible' && now - this._lastRaf > 400) {
        this._lastRaf = now;
        this._tick(now);
      }
    }, 200);
  }

  _tick(now) {
    let raw = (now - this.lastTime) / 1000;
    this.lastTime = now;
    if (raw > 0.125) raw = 0.125;
    if (raw <= 0) raw = 0.001;
    this._fpsAcc += raw; this._fpsN++;
    if (this._fpsAcc > 0.5) { this.fps = Math.round(this._fpsN / this._fpsAcc); this._fpsAcc = 0; this._fpsN = 0; }

    if (this.cine) this.updateCine(raw);
    if (this.state === 'play' && !this.paused) {
      if (this.hitstopT > 0) {
        this.hitstopT -= raw;
        this.cameraRig.update(raw, this.player, this.lockTarget);
        this.vfx.update(0.0001);
        this.render();
        return;
      }
      this.time += raw;
      let dt = raw;
      if (this.slowT > 0) { this.slowT -= raw; dt = raw * this.slowScale; }
      this.update(dt);
    } else if (this.state === 'title') {
      this.titleTime = (this.titleTime || 0) + raw;
      this.cameraRig.mode = 'orbit';
      this.cameraRig.update(raw, this.player, null);
      this.world.update(this.titleTime, raw);
      this.player.mixer && this.player.mixer.update(raw * 0.85);
      this.player.root.position.copy(this.player.pos);
      this.vfx.update(raw);
      this.render();
    } else if (this.state === 'boot') {
    } else {
      this.render();
    }
  }

  update(dt) {
    const p = this.player;
    const input = this.input;
    input.sample();

    // camera input
    const d = input.consumeCam();
    if (!this.lockTarget) this.cameraRig.onInput(d, this.isMobile ? 0.0036 : 0.0026);
    else this.cameraRig.onInput({ dx: d.dx * 0.35, dy: d.dy * 0.35, wheel: d.wheel }, this.isMobile ? 0.0036 : 0.0026);

    // player intent
    const cine = !!this.cine;
    const pin = {
      move: cine ? { x: 0, y: 0 } : input.move,
      sprint: cine ? false : input.sprintKey,
      attackLight: cine ? false : input.press.light,
      attackHeavy: cine ? false : input.press.heavy,
      roll: cine ? false : input.press.roll,
      jump: cine ? false : input.press.jump,
      flask: cine ? false : input.press.flask,
      parry: cine ? false : input.press.parry,
      ash: cine ? false : input.press.ash,
      guard: cine ? false : input.hold.guard
    };
    if (!cine && input.press.lock) this.toggleLock();
    if (!cine && input.press.grace) this.tryGraceMenu();
    if (!cine && input.press.inventory) this.toggleInventory();
    if (!cine && input.press.mute) this.toggleMute();
    if (!cine && input.press.help) this.ui.toggleKeybar();
    if (!cine) {
      if (input.press.weapon1) this.equipWeapon('straight');
      if (input.press.weapon2) this.equipWeapon('great');
      if (input.press.weapon3) this.equipWeapon('twin');
    }

    if (!cine && input.press.fpv) this.toggleFPV();
    p.lockTarget = this.lockTarget;
    p.update(dt, pin, this.cameraRig.yaw, this.camera);
    if (this.viewModel) this.viewModel.update(dt, p);
    input.clearPress();

    if (this.lockTarget && (!this.lockTarget.alive || !this.lockTarget.model)) this.lockTarget = null;

    // enemies (시네마틱 중에는 보스만 움직인다)
    for (const e of this.enemies) {
      if (!e.model) continue;
      if (cine && e !== this.cine.boss) { e.mixer.update(dt * 0.35); continue; }
      e.update(dt, p);
      if (e.removed) continue;
    }
    this.updateWaves(dt);
    this.updateFogGates(dt);
    this.updatePickups(dt);
    this.updateChests(dt);
    this.ui.guardIndicator(p.isGuarding());

    // boss engagement (하나의 활성 보스만 바 표시)
    const bosses = [this.midboss, this.boss].filter(b => b && b.alive && b.aggro);
    const act = bosses.length ? bosses[bosses.length - 1] : null;
    if (act) {
      if (this.activeBoss !== act) {
        this.activeBoss = act;
        this.ui.bossShow(act.name, act.hp / act.maxHp);
        this.audio.setMusic('boss');
        if (act === this.boss && !this.bossIntroShown) {
          this.bossIntroShown = true;
          this.ui.banner('수정 성채의 악마', '아르곤, 무너진 왕좌의 주인', 'gold', 2600);
        }
      }
      this.ui.bossSet(act.hp / act.maxHp);
    } else if (this.activeBoss && (!this.activeBoss.alive)) {
      this.activeBoss = null;
      this.ui.bossHide();
    }

    // grace proximity
    this._checkGrace(dt);
    this._toggleGraceBtn(this._nearGrace);

    // scheduled
    for (let i = this.scheduled.length - 1; i >= 0; i--) {
      this.scheduled[i].t -= dt;
      if (this.scheduled[i].t <= 0) {
        const fn = this.scheduled[i].fn;
        this.scheduled.splice(i, 1);
        fn();
      }
    }

    // camera
    if (!cine) this.cameraRig.update(dt, p, this.lockTarget);
    this.sun.position.set(p.pos.x + 46, p.pos.y + 58, p.pos.z + 34);
    if (this.fill) {
      this.fill.position.set(
        this.camera.position.x, this.camera.position.y + 0.6, this.camera.position.z
      );
    }
    this.sun.target.position.copy(p.pos);

    // world & fx
    this.world.update(this.time, dt);
    this.vfx.update(dt);

    // HUD
    this.ui.setVitals(p.hp, p.maxHp, p.stamina, p.maxStamina);
    this.ui.lockAt(this.lockTarget ? this.lockTarget.pos.clone().setY(this.lockTarget.pos.y + 1.4) : null, this.camera, !!this.lockTarget && this.lockTarget.alive);
    this._updateEnemyBar();

    // tension audio
    const nearest = this._nearestEnemyDist();
    this.audio.setTension(Math.max(0, 1 - nearest / 18));

    this.render();
  }

  _nearestEnemyDist() {
    let m = 99;
    for (const e of this.enemies) {
      if (!e.alive || !e.model) continue;
      const d = Math.hypot(e.pos.x - this.player.pos.x, e.pos.z - this.player.pos.z);
      if (d < m) m = d;
    }
    return m;
  }

  _updateEnemyBar() {
    let target = this.lockTarget;
    if (!target) {
      let best = 18;
      for (const e of this.enemies) {
        if (!e.alive || !e.model || e.kind !== 'mob') continue;
        if (this.time - (e.lastDamageAt || -9) > 6) continue;
        const d = Math.hypot(e.pos.x - this.player.pos.x, e.pos.z - this.player.pos.z);
        if (d < best) { best = d; target = e; }
      }
    }
    if (target && target.kind === 'mob' && target.alive) {
      const pos = target.pos.clone().setY(target.pos.y + 2.15 * target.scale);
      this.ui.enemyBarAt(pos, this.camera, target.hp / target.maxHp, target.name, true);
    } else {
      this.ui.enemyBarAt(null, this.camera, 0, '', false);
    }
  }

  _checkGrace(dt) {
    const p = this.player;
    let nearAny = false;
    for (const g of this.world.graces) {
      g.t += dt;
      if (g.light) {
        g.light.intensity = g.baseI * (0.85 + 0.15 * Math.sin(g.t * 3.1) + 0.06 * Math.sin(g.t * 7.7));
      }
      if (Math.hypot(g.pos.x - p.pos.x, g.pos.z - p.pos.z) < 4.2) nearAny = true;
      if (!g.lit) {
        const d = Math.hypot(g.pos.x - p.pos.x, g.pos.z - p.pos.z);
        if (d < 3.2) {
          g.lit = true;
          this.lastGrace = g;
          p.flasks = p.maxFlasks;
          p.hp = p.maxHp;
          this.ui.updateFlask(p.flasks);
          this.audio.play('grace', { vol: 0.8 });
          this.ui.banner('축복을 발견했습니다', g.name, 'grace', 3200);
          this.ui.objective('성채로 향하는 길을 따라가라');
          this.vfx.souls(g.pos.clone().add(new THREE.Vector3(0, 0.6, 0)), 0xffd98a, 30);
        }
      }
    }
    this._nearGrace = nearAny;
  }

  _toggleGraceBtn(on) {
    const el = document.querySelector('.tbtn.grace');
    if (el) el.classList.toggle('show', !!on && this.isMobile);
  }

  tryGraceMenu() {
    const p = this.player;
    for (const g of this.world.graces) {
      const d = Math.hypot(g.pos.x - p.pos.x, g.pos.z - p.pos.z);
      if (d < 4.0) {
        g.lit = true;
        this.lastGrace = g;
        p.flasks = p.maxFlasks;
        p.hp = p.maxHp;
        p.stamina = p.maxStamina;
        p.fp = p.maxFp;
        p.spawnPoint.copy(g.pos);
        this.ui.updateFlask(p.flasks);
        this.ui.setVitals(p.hp, p.maxHp, p.stamina, p.maxStamina);
        this.audio.play('grace', { vol: 0.6 });
        this.vfx.souls(g.pos.clone().add(new THREE.Vector3(0, 0.6, 0)), 0xffd98a, 22);
        this.openGraceMenu(g);
        return;
      }
    }
    this.ui.toast('가까이에 축복이 없다', 1400);
  }

  render() {
    this.composer.render();
  }

  resize() {
    const w = innerWidth, h = innerHeight;
    this.camera.aspect = w / h;
    // 세로 화면에서는 살짝 넓게
    this.camera.fov = (w / h < 1) ? 70 : 62;
    this.cameraRig.baseFov = this.camera.fov;
    this.camera.updateProjectionMatrix();
    this.renderer.setPixelRatio(Math.min(devicePixelRatio || 1, this.lowSpec ? 1.0 : 1.75));
    this.renderer.setSize(w, h, false);
    this.composer.setSize(w, h);
    if (this.bloom) this.bloom.resolution.set(w * 0.6, h * 0.6);
    this.checkOrientation();
  }

  toggleFPV() {
    this.fpv = !this.fpv;
    this.cameraRig.setFPV(this.fpv);
    this.player.setFPV(this.fpv);
    if (this.viewModel) this.viewModel.group.visible = this.fpv;
    this.ui.toast(this.fpv ? '1인칭 시점 · T 로 전환' : '3인칭 시점 · T 로 전환', 1200);
  }

  _kerb() { /* noop */ }

  checkOrientation() {
    const portrait = innerHeight > innerWidth * 1.02;
    const touch = this.isMobile;
    if (portrait && touch && !this.portraitDismissed) this.ui.portrait(true);
    else this.ui.portrait(false);
  }
}

/* ── boot ────────────────────────────────────────────────────────── */
const game = new Game();
window.__GAME__ = game;
window.__SNAP__ = (mime) => { game.render(); return game.renderer.domElement.toDataURL(mime || 'image/png'); };
window.__RENDER_MS__ = () => { const t0 = performance.now(); game.render(); return performance.now() - t0; };
window.addEventListener('error', e => { console.error('RUNTIME', e.message); });
game.boot().catch(err => {
  console.error('BOOT FAILED', err);
  const el = document.getElementById('load-sub');
  if (el) el.textContent = '불러오기 실패: ' + (err && err.message);
});
