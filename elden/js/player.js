/* ══════════════════════════════════════════════════════════════════
   player.js — 3인칭 소울라이크 컨트롤러
   · 카메라 기준 이동 + SLERP 회전, 선입력 버퍼(0.22s)
   · 약공격 3연 콤보 / 강공격 / 구르기(i-frame 0.05~0.42) / 에스트 성배
   · 애니메이션 클립 미러링(오른팔 스윙 → 무기 든 왼팔) + 절차적 상체 보정
   ══════════════════════════════════════════════════════════════════ */
import * as THREE from 'three';
import { clone as cloneSkinned } from '../vendor/three/examples/jsm/utils/SkeletonUtils.js';
import { SlashTrail } from './vfx.js?v=10';
import { normalizeModel, enhanceTextures } from './util.js?v=10';
import { WEAPONS, ENCHANTS } from './gear.js?v=10';

const _v1 = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _v3 = new THREE.Vector3();
const _v4 = new THREE.Vector3();
const _q1 = new THREE.Quaternion();
const _e1 = new THREE.Euler();

const GRAVITY = -28;
const STEP_UP = 0.8;
/* 점프: 약 1.2m 상승(정점 0.29s) — 묵직하고 빠른 체공 */
const JUMP_V = 8.2;
const JUMP_STAMINA = 5;
const PLUNGE_STAMINA = 14;

export const CLASSES = {
  knight: {
    key: 'knight', file: 'Paladin_mx.glb', name: '방랑 기사', en: 'VAGABOND KNIGHT',
    desc: '판금 갑주에 검 한 자루. 가장 정직한 소울의 길.',
    stats: [3, 3, 4], hp: 130, stamina: 110, atk: 1.0, color: 0x9fb6d8, height: 1.86, weapon: 'straight'
  },
  crystal: {
    key: 'crystal', file: 'Maria_mx.glb', name: '수정 기사', en: 'CRYSTAL KNIGHT',
    desc: '무거운 수정 대검. 느리지만 한 번의 강타가 전부를 가른다.',
    stats: [4, 2, 5], hp: 145, stamina: 100, atk: 1.18, color: 0x8fd8e8, height: 1.8, weapon: 'great'
  },
  samurai: {
    key: 'samurai', file: 'CyberSamurai_rigged.glb', name: '유랑 사무라이', en: 'RONIN SAMURAI',
    desc: '빠른 카타나 연격. 종이처럼 얇은 몸, 칼날 같은 회피.',
    stats: [2, 5, 3], hp: 112, stamina: 125, atk: 0.9, color: 0xd8b06a, height: 1.8, weapon: 'twin'
  }
};

/* 오른팔 스윙 클립을 왼팔(무기 손)로 옮긴다.
   양팔 트랙을 서로 맞바꾸고, 미러링을 위해 Y/Z 사원수 성분과 X 위치를 뒤집는다. */
function mirrorClipToLeft(clip) {
  const out = clip.clone();
  out.name = clip.name + '_L';
  const map = {
    'upper_arm.R': 'upper_arm.L', 'forearm.R': 'forearm.L',
    'hand.R': 'hand.L', 'shoulder.R': 'shoulder.L'
  };
  const rev = {};
  for (const k in map) rev[map[k]] = k;
  const tracks = [];
  for (const tr of out.tracks) {
    const i = tr.name.lastIndexOf('.');
    if (i < 0) { tracks.push(tr); continue; }
    const bone = tr.name.substring(0, i), prop = tr.name.substring(i + 1);
    let target = null;
    if (map[bone]) target = map[bone];
    else if (rev[bone]) target = rev[bone];
    if (target && (prop === 'quaternion' || prop === 'position')) {
      const nt = tr.clone();
      nt.name = target + '.' + prop;
      const v = nt.values;
      if (prop === 'quaternion') {
        for (let k = 0; k < v.length; k += 4) { v[k + 1] = -v[k + 1]; v[k + 2] = -v[k + 2]; }
      } else {
        for (let k = 0; k < v.length; k += 3) v[k] = -v[k];
      }
      tracks.push(nt);
    } else {
      tracks.push(tr);
    }
  }
  out.tracks = tracks;
  return out;
}

function subclipSec(clip, start, end, name) {
  const fps = 30;
  const s = Math.max(0, Math.round(start * fps));
  const e = Math.max(s + 2, Math.round(end * fps));
  const c = THREE.AnimationUtils.subclip(clip, name, s, e, fps);
  c.name = name;
  return c;
}

export class Player {
  constructor(game) {
    this.game = game;
    this.root = new THREE.Group();
    game.scene.add(this.root);

    this.pos = new THREE.Vector3();
    this.vel = new THREE.Vector3();
    this.yaw = 0;
    this.targetYaw = 0;
    this.grounded = true;
    this.groundY = 0;
    this.airT = 0;            // 공중 체류 시간
    this.fallSpeed = 0;       // 착지 충격 계산용
    this.plungeHit = false;

    this.classKey = 'knight';
    this.maxHp = 130; this.hp = 130;
    this.maxStamina = 110; this.stamina = 110;
    this.maxFp = 70; this.fp = 70;
    this.flasks = 4; this.maxFlasks = 4;
    this.runes = 0;
    this.atkMul = 1;

    this.state = 'idle';
    this.stateT = 0;
    this.moveMag = 0;
    this.moveDirX = 0; this.moveDirZ = 0;
    this.attackIndex = 0;
    this.comboQueued = false;
    this.hitDone = false;
    this.buffer = null;          // {act, t}
    this.invuln = 0;
    this.staminaDelay = 0;
    this.moving = false;
    this.sprinting = false;
    this.speed = 0;
    this.speedNorm = 0;
    this.lockTarget = null;
    this.dead = false;
    this.spawnPoint = new THREE.Vector3();
    this.spawnYaw = 0;
    this.damageTakenFlash = 0;
    this.lastSafePos = new THREE.Vector3();

    // vfx
    this.trail = new SlashTrail(game.scene, 0xcfe4ff, 24);
    this.trail2 = new SlashTrail(game.scene, 0xffe7c0, 24);
    this.curTrail = this.trail;

    this.model = null;
    this.mixer = null;
    this.bones = {};
    this.actions = {};
    this.baseW = { idle: 1, walk: 0 };
    this.attackAnimT = 0;
    this.riposteTarget = null;
    this.parried = 0;
    this.rollTilt = 0;
    this.anchor = { base: new THREE.Object3D(), tip: new THREE.Object3D() };

    /* ── 2차 장비/가드 시스템 ── */
    this.weapon = WEAPONS.straight;
    this.enchant = null;          // { key, mul, t, dur }
    this.guardCounterUntil = -1;  // 이 시각까지 강공격 → 가드 카운터
    this.guardBlockT = 0;
    this.guardBrokenUntil = 0;
    this.guardFlash = 0;
  }

  async load(key) {
    const cfg = CLASSES[key] || CLASSES.knight;
    if (this.model) {
      this.root.remove(this.model);
      this.model.traverse(o => { if (o.isMesh) { o.geometry.dispose(); } });
    }
    const gltf = await this.game.assets.loadChar(cfg.file);
    const src = gltf.scene;
    const model = cloneSkinned(src);
    model.traverse(o => {
      if (o.isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        o.frustumCulled = false;
        if (o.material) {
          o.material = o.material.clone();
          enhanceTextures(o.material, this.game.renderer ? this.game.renderer.capabilities.getMaxAnisotropy() : 8);
          o.material.envMapIntensity = 0.85;
          /* 믹사모 FBX 머티리얼은 금속도가 높게 잡혀 환경광 없이 새까맣게 보인다 → 표준 PBR 로 눌러 준다 */
          o.material.metalness = Math.min(0.22, o.material.metalness ?? 0.2);
          o.material.roughness = Math.max(0.55, o.material.roughness ?? 0.7);
          if ('specularIntensity' in o.material) o.material.specularIntensity = 0.35;
          o.material.side = THREE.FrontSide;
        }
      }
    });
    // 원본 GLB는 원점이 골반 → 스켈레톤 높이를 재서 1.78m로 정규화
    const norm = normalizeModel(model, CLASSES[key].height || 1.78);
    this.norm = norm;
    this.model = model;
    this.root.add(model);

    // bones — GLTFLoader 가 '.' 을 지우므로(upper_arm.L → upper_armL) 두 표기를 모두 찾는다
    const ALIAS = {
      'shoulder.L': ['shoulder.L', 'shoulderL', 'LeftShoulder'],
      'shoulder.R': ['shoulder.R', 'shoulderR', 'RightShoulder'],
      'upper_arm.L': ['upper_arm.L', 'upper_armL', 'LeftArm'],
      'upper_arm.R': ['upper_arm.R', 'upper_armR', 'RightArm'],
      'forearm.L': ['forearm.L', 'forearmL', 'LeftForeArm'],
      'forearm.R': ['forearm.R', 'forearmR', 'RightForeArm'],
      'hand.L': ['hand.L', 'handL', 'LeftHand'],
      'hand.R': ['hand.R', 'handR', 'RightHand'],
      'thigh.L': ['thigh.L', 'thighL', 'LeftUpLeg'],
      'thigh.R': ['thigh.R', 'thighR', 'RightUpLeg'],
      'shin.L': ['shin.L', 'shinL', 'LeftLeg'],
      'shin.R': ['shin.R', 'shinR', 'RightLeg'],
      'foot.L': ['foot.L', 'footL', 'LeftFoot'],
      'foot.R': ['foot.R', 'footR', 'RightFoot']
    };
    /* 믹사모 리깅은 'mixamorig:LeftArm' → three 로더가 'mixamorigLeftArm' 로 만든다.
       별칭 후보마다 접두어를 붙인 표기까지 함께 찾는다. */
    const expand = (arr) => {
      const out = [];
      for (const n of arr) {
        const cap = n.charAt(0).toUpperCase() + n.slice(1);
        out.push(n, 'mixamorig' + n, 'mixamorig:' + n, 'mixamorig' + cap, 'mixamorig:' + cap);
        if (n.indexOf('.') >= 0) out.push('mixamorig' + n.replace('.', ''), 'mixamorig' + cap.replace('.', ''));
      }
      return out;
    };
    this.bones = {};
    const names = ['root', 'hips', 'spine', 'chest', 'neck', 'head',
      'shoulder.L', 'shoulder.R', 'upper_arm.L', 'upper_arm.R', 'forearm.L', 'forearm.R',
      'hand.L', 'hand.R', 'thigh.L', 'thigh.R', 'shin.L', 'shin.R', 'foot.L', 'foot.R'];
    for (const n of names) {
      let b = null;
      for (const cand of expand(ALIAS[n] || [n])) { b = model.getObjectByName(cand); if (b) break; }
      if (b) this.bones[n] = b;
    }
    this.bonesRest = {};
    for (const n in this.bones) this.bonesRest[n] = this.bones[n].quaternion.clone();

    // animations
    this.mixer = new THREE.AnimationMixer(model);
    const clips = gltf.animations || [];
    const normName = (c) => String(c.name || '').toLowerCase();
    const find = (n) => clips.find(c => normName(c) === n) || clips.find(c => normName(c).indexOf(n) >= 0);
    /* 믹사모 리깅(Attack1/2/3 · Run · Guard · Hit · Death · Jump · Cast) 우선,
       없으면 예전 4클립(Idle/Walk/Attack/Roar) 리깅으로 동작한다. */
    this.mixamo = !!(find('attack1') || find('run'));
    const idleClip = find('idle') || clips[0];
    const walkClip = find('walk') || idleClip;
    const runClip = find('run') || walkClip;
    const atkClip = find('attack1') || find('attack') || idleClip;
    const roarClip = find('cast') || find('roar') || atkClip;
    const guardClip = find('guard') || null;
    const hitClip = find('hit') || null;
    const deathClip = find('death') || null;
    const jumpClip = find('jump') || null;

    this.clips = {
      idle: idleClip, walk: walkClip, run: runClip, attack: atkClip, roar: roarClip,
      guard: guardClip, hit: hitClip, death: deathClip, jump: jumpClip
    };

    const A = this.actions;
    A.idle = this.mixer.clipAction(idleClip); A.idle.play(); A.idle.setEffectiveWeight(1);
    A.walk = this.mixer.clipAction(walkClip); A.walk.play(); A.walk.setEffectiveWeight(0);
    A.run = this.mixer.clipAction(runClip); A.run.play(); A.run.setEffectiveWeight(0);

    /* 공격 3연: 믹사모 클립이 있으면 그대로, 없으면 한 클립을 3등분해 미러링 */
    let sw1 = find('attack1'), sw2 = find('attack2'), sw3 = find('attack3');
    if (!sw2 || !sw3) {
      const mirrored = mirrorClipToLeft(atkClip);
      const d = mirrored.duration || 1.33;
      const third = d / 3;
      sw1 = subclipSec(mirrored, 0, third * 1.06, 'swing1');
      sw2 = subclipSec(mirrored, third * 1.02, third * 2.08, 'swing2');
      sw3 = subclipSec(mirrored, third * 2.04, d, 'swing3');
      this.swordHand = 'L';
    } else {
      this.swordHand = 'R';
    }
    this.swing = { 1: sw1, 2: sw2, 3: sw3 };
    this.roarClip = roarClip;
    A.swing1 = this.mixer.clipAction(sw1);
    A.swing2 = this.mixer.clipAction(sw2);
    A.swing3 = this.mixer.clipAction(sw3);
    for (const k of ['swing1', 'swing2', 'swing3']) {
      A[k].setEffectiveWeight(0);
      A[k].setLoop(THREE.LoopOnce, 1);
      A[k].clampWhenFinished = true;
    }
    A.idle.setLoop(THREE.LoopRepeat, Infinity);
    A.walk.setLoop(THREE.LoopRepeat, Infinity);
    A.run.setLoop(THREE.LoopRepeat, Infinity);

    /* 보조 클립(가드·피격·사망·점프) */
    for (const [key, clip] of [['guard', guardClip], ['hit', hitClip], ['death', deathClip], ['jump', jumpClip]]) {
      if (!clip) { A[key] = null; continue; }
      const a = this.mixer.clipAction(clip);
      A[key] = a;
      a.setEffectiveWeight(0);
      if (key === 'guard') { a.setLoop(THREE.LoopRepeat, Infinity); a.play(); }
      else { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; }
    }

    // weapon trail anchors (hand → outward along arm)
    this.lastTrailA = new THREE.Vector3();
    this.lastTrailB = new THREE.Vector3();
    return this;
  }

  /* ── reset ─────────────────────────────────────────────────────── */
  spawnAt(p, yaw) {
    this.pos.copy(p);
    this.pos.y = this.game.world.top(p.x, p.z) + 0.15;
    this.vel.set(0, 0, 0);
    this.yaw = this.targetYaw = yaw;
    this.root.position.copy(this.pos);
    this.root.rotation.y = yaw;
    this.hp = this.maxHp;
    this.stamina = this.maxStamina;
    this.fp = this.maxFp;
    this.dead = false;
    this.state = 'idle';
    this.stateT = 0;
    this.invuln = 0;
    this.lockTarget = null;
    this.guardCounterUntil = -1;
    this.guardBrokenUntil = 0;
    this.guardBlockT = 0;
    this.model.rotation.set(0, 0, 0);
    if (this.norm) this.model.scale.setScalar(this.norm.scale);
    this.model.position.set(0, this.norm ? this.norm.baseY : 0, 0);
    this.lastSafePos.copy(this.pos);
  }

  get forward() { return _v1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw)); }

  get dmgMul() {
    return this.atkMul * this.weapon.dmg * (this.enchant ? this.enchant.mul : 1);
  }

  setWeapon(key) {
    const w = WEAPONS[key];
    if (!w || this.weapon.key === w.key) return false;
    this.weapon = w;
    if (this.game.ui && this.game.ui.setWeapon) this.game.ui.setWeapon(w);
    return true;
  }

  applyEnchant(elKey) {
    const e = ENCHANTS[elKey];
    if (!e) return;
    this.enchant = { key: e.key, mul: e.mul, t: e.dur, dur: e.dur };
    this.trail.color.set(e.trail);
    this.trail2.color.set(e.trail);
    if (this.game.ui && this.game.ui.setEnchant) this.game.ui.setEnchant(e);
    this.game.vfx.souls(this.pos.clone().setY(this.pos.y + 1.1), e.trail, 22);
    this.game.audio.play('charge', { vol: 0.5, rate: 1.4 });
  }

  clearEnchant() {
    if (!this.enchant) return;
    this.enchant = null;
    this.trail.color.set(0xcfe4ff);
    this.trail2.color.set(0xffe7c0);
    if (this.game.ui && this.game.ui.setEnchant) this.game.ui.setEnchant(null);
  }

  get sparkColor() { return this.enchant ? ENCHANTS[this.enchant.key].spark : 0xffd9a0; }

  /* ── input intent helpers ──────────────────────────────────────── */
  pushBuffer(act) { this.buffer = { act, t: 0.24 }; }
  consumeBuffer(act) {
    if (this.buffer && (this.buffer.act === act || !act)) { const a = this.buffer.act; this.buffer = null; return a; }
    return null;
  }

  canAct() {
    return !this.dead && this.state !== 'roll' && this.state !== 'hurt';
  }

  /* ── main update ───────────────────────────────────────────────── */
  update(dt, input, camYaw, camera) {
    const world = this.game.world;
    if (this.dead) { this.updateDead(dt); return; }
    if (this.buffer) { this.buffer.t -= dt; if (this.buffer.t <= 0) this.buffer = null; }
    this.stateT += dt;
    this.invuln = Math.max(0, this.invuln - dt);
    this.damageTakenFlash = Math.max(0, this.damageTakenFlash - dt);
    this.guardBlockT = Math.max(0, this.guardBlockT - dt);
    this.guardFlash = Math.max(0, this.guardFlash - dt);

    /* 인챈트 지속시간 */
    if (this.enchant) {
      this.enchant.t -= dt;
      if (this.enchant.t <= 0) {
        this.clearEnchant();
        this.game.ui.toast('무기의 기운이 사그라들었다', 1400);
      }
    }

    // ── intent
    const iv = input.move;                       // {x,y} -1..1 (screen)
    let mx = iv.x, mz = iv.y;
    const mag = Math.min(1, Math.hypot(mx, mz));
    this.sprinting = input.sprint && mag > 0.55 && this.stamina > 1 &&
      (this.state === 'idle' || this.state === 'move' || this.state === 'sprint');

    // camera-relative direction — 카메라가 실제로 보는 방향을 기준으로 계산한다
    // (1·3인칭 모두 yaw 0, ±π/2, π에서 WASD/스틱 방향이 화면과 일치)
    let dirX = 0, dirZ = 0;
    if (mag > 0.06) {
      let fx, fz;
      if (camera && camera.getWorldDirection) {
        camera.getWorldDirection(_v4);
        _v4.y = 0;
        if (_v4.lengthSq() < 1e-6) { fx = Math.sin(camYaw); fz = Math.cos(camYaw); }
        else { _v4.normalize(); fx = _v4.x; fz = _v4.z; }
      } else {
        fx = Math.sin(camYaw); fz = Math.cos(camYaw);
      }
      /* right = fwd × up = (-fz, 0, fx) */
      dirX = fx * mz - fz * mx;
      dirZ = fz * mz + fx * mx;
      const l = Math.hypot(dirX, dirZ) || 1;
      dirX /= l; dirZ /= l;
    }
    this.moveDirX = dirX; this.moveDirZ = dirZ;
    this.moveMag = mag;

    this.moving = mag > 0.06;

    // ── state actions
    switch (this.state) {
      case 'idle': case 'move': case 'sprint':
        if (!this.grounded) {
          /* 공중: 이동은 유지하고, 강공격은 내려찍기로 이어진다 */
          this.groundMove(dt, dirX, dirZ, mag, world);
          if (input.attackHeavy && this.stamina >= PLUNGE_STAMINA) { this.startPlunge(); break; }
          if (input.attackLight) this.startAttack(1);
          break;
        }
        if (input.guard && this.stamina > 6 && this.game.time > this.guardBrokenUntil) {
          this.startGuard();
          break;
        }
        if (input.jump && this.stamina > 2) { this.startJump(); }
        this.groundMove(dt, dirX, dirZ, mag, world);
        if (input.attackLight) { this.pushBuffer('light'); }
        if (input.attackHeavy) { this.pushBuffer('heavy'); }
        if (input.roll) { this.pushBuffer('roll'); }
        if (input.flask) { this.pushBuffer('flask'); }
        if (input.parry) { this.pushBuffer('parry'); }
        if (input.ash) { this.pushBuffer('ash'); }
        if (input.riposte) { this.pushBuffer('light'); }
        this.tryStartAction();
        break;

      case 'attack':
        this.updateAttack(dt, dirX, dirZ, mag, input);
        break;

      case 'roll':
        this.updateRoll(dt, dirX, dirZ);
        break;

      case 'flask':
        this.updateFlask(dt, dirX, dirZ);
        break;

      case 'hurt':
        this.updateHurt(dt);
        break;

      case 'parry':
        this.updateParry(dt);
        break;
      case 'parrySuccess':
        this.vel.multiplyScalar(1 - Math.min(1, 8 * dt));
        if (this.stateT > 0.42) { this.state = 'idle'; this.stateT = 0; const b0 = this.buffer; if (b0 && b0.act === 'light') { this.buffer = null; this.tryRiposte(); } }
        break;

      case 'ash':
        this.updateAsh(dt);
        break;

      case 'riposte':
        this.vel.multiplyScalar(1 - Math.min(1, 10 * dt));
        if (this.stateT > 0.75) { this.state = 'idle'; this.stateT = 0; }
        break;

      case 'guard':
        this.updateGuard(dt, dirX, dirZ, mag, input);
        break;

      case 'plunge':
        this.updatePlunge(dt, dirX, dirZ);
        break;

      case 'guardCounter':
        this.updateGuardCounter(dt);
        break;
    }

    // ── FP regen
    if (this.fp < this.maxFp) {
      this.fp = Math.min(this.maxFp, this.fp + 3.2 * dt);
      if (!this._fpui || this.game.time - this._fpui > 0.2) { this._fpui = this.game.time; this.game.ui.updateFp(this.fp, this.maxFp); }
    }

    // ── stamina regen
    this.staminaDelay = Math.max(0, this.staminaDelay - dt);
    if (this.staminaDelay <= 0 && this.state !== 'attack' && this.state !== 'roll' && !this.sprinting) {
      this.stamina = Math.min(this.maxStamina, this.stamina + 30 * dt);
    }
    if (this.sprinting && mag > 0.1) {
      this.stamina -= 15 * dt;
      if (this.stamina <= 0) { this.stamina = 0; this.sprinting = false; }
    }

    // ── facing
    if (this.lockTarget && this.lockTarget.alive && (this.state === 'attack' || this.state === 'flask')) {
      _v2.copy(this.lockTarget.pos).sub(this.pos);
      this.targetYaw = Math.atan2(_v2.x, _v2.z);
    } else if (this.moving && this.state !== 'attack' && this.state !== 'roll') {
      this.targetYaw = Math.atan2(dirX, dirZ);
    }
    const turnRate = (this.state === 'attack') ? 9.0 : (this.state === 'roll' ? 8.5 : 16.0);
    let dyaw = this.targetYaw - this.yaw;
    while (dyaw > Math.PI) dyaw -= Math.PI * 2;
    while (dyaw < -Math.PI) dyaw += Math.PI * 2;
    this.yaw += dyaw * Math.min(1, turnRate * dt);
    this.root.rotation.y = this.yaw;

    // ── vertical
    this.applyGravity(dt, world);

    // ── animation
    this.updateAnim(dt, mag);
    this.root.position.copy(this.pos);
  }

  /* ── locomotion ────────────────────────────────────────────────── */
  groundMove(dt, dirX, dirZ, mag, world) {
    const targetSpeed = mag * (this.sprinting ? 6.8 : 4.2);
    const accel = this.grounded ? 34 : 10;
    const vx = dirX * targetSpeed, vz = dirZ * targetSpeed;
    this.vel.x += (vx - this.vel.x) * Math.min(1, accel * dt);
    this.vel.z += (vz - this.vel.z) * Math.min(1, accel * dt);
    if (mag < 0.06) {
      const f = Math.min(1, 26 * dt);
      this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
    }
    this.moveWithCollision(dt, world);
    this.state = (mag > 0.1) ? (this.sprinting ? 'sprint' : 'move') : 'idle';
    this.stateT = 0;
  }

  moveWithCollision(dt, world) {
    const p = this.pos;
    const feet = p.y;
    const stepH = STEP_UP;
    const canGo = (nx, nz) => {
      if (world.veilAt && world.veilAt(nx, nz, feet)) return false;
      if (world.isBlocked(nx, nz, feet)) return false;
      const g = world.stepGround ? world.stepGround(nx, nz, feet) : world.ground(nx, nz, feet);
      if (g > -9 && g - feet > stepH) return false;
      return true;
    };
    const nx = p.x + this.vel.x * dt;
    const nz = p.z + this.vel.z * dt;
    let movedX = false, movedZ = false;
    if (canGo(nx, nz)) {
      p.x = nx; p.z = nz; movedX = movedZ = true;
    } else {
      /* 축 분리 슬라이딩: 벽에 닿아도 X/Z 중 가능한 축으로 미끄러진다 */
      if (canGo(nx, p.z)) { p.x = nx; this.vel.z *= 0.35; movedX = true; }
      else if (canGo(p.x, nz)) { p.z = nz; this.vel.x *= 0.35; movedZ = true; }
      else { this.vel.x *= 0.15; this.vel.z *= 0.15; }
    }
    /* 계단·낮은 단차: 0.8m 이하는 걸어서 올라간다 */
    if ((movedX || movedZ) && this.grounded) {
      const g = world.stepGround ? world.stepGround(p.x, p.z, feet) : world.ground(p.x, p.z, feet);
      if (g > -9 && g > feet + 0.02 && g - feet <= stepH) { p.y = g; this.vel.y = 0; }
    }
    // world bounds
    const b = world.bounds;
    p.x = Math.max(b.minX + 2, Math.min(b.maxX - 2, p.x));
    p.z = Math.max(b.minZ + 2, Math.min(b.maxZ - 2, p.z));
    world.resolve(p, 0.42, p.y);
  }

  applyGravity(dt, world) {
    const g = world.ground(this.pos.x, this.pos.z, this.pos.y);
    const wasAir = !this.grounded;
    this.fallSpeed = this.vel.y;
    if (this.pos.y <= g + 0.08 && this.vel.y <= 0.2) {
      this.pos.y = g;
      this.vel.y = 0;
      this.grounded = true;
      this.lastSafePos.copy(this.pos);
    } else {
      this.vel.y += GRAVITY * dt;
      this.pos.y += this.vel.y * dt;
      this.grounded = false;
      if (this.pos.y < g) { this.pos.y = g; this.vel.y = 0; this.grounded = true; }
    }
    if (!this.grounded) this.airT += dt; else this.airT = 0;
    /* 착지 — 공중에서 떨어졌다면 먼지와 함께 무게감을 준다 */
    if (wasAir && this.grounded && this.state !== 'plunge') this.onLand();
    if (this.pos.y < -12) this.kill('추락');
  }

  /* ── 점프 ──────────────────────────────────────────────────────── */
  startJump() {
    if (!this.grounded || this.state === 'roll') return false;
    /* 입력 방향이 있으면 즉시 그쪽을 바라보고 뛰다 */
    if (this.moveMag > 0.2) { this.yaw = this.targetYaw = Math.atan2(this.moveDirX, this.moveDirZ); }
    this.vel.y = JUMP_V;
    this.grounded = false;
    this.airT = 0;
    this.plungeHit = false;
    this.stamina = Math.max(0, this.stamina - JUMP_STAMINA);
    this.staminaDelay = 0.35;
    const ja = this.actions.jump;
    if (ja) {
      for (const k of ['swing1', 'swing2', 'swing3']) this.actions[k].setEffectiveWeight(0);
      if (this.actions.guard) this.actions.guard.setEffectiveWeight(0);
      ja.reset();
      ja.setEffectiveTimeScale(1.15);
      ja.setEffectiveWeight(1);
      ja.play();
    }
    if (this.moveMag > 0.2) { this.vel.x = this.moveDirX * 3.1; this.vel.z = this.moveDirZ * 3.1; }
    /* 점프음은 거슬리지 않게 아주 작은 저역 발구름만 */
    this.game.audio.play('land', { vol: 0.09, rate: 1.45, rev: 0.1 });
    this.game.vfx.dustBurst(this.pos, 6, 0.7, 0.3);
    return true;
  }

  onLand() {
    const v = -this.fallSpeed;
    if (this.actions.jump) this.actions.jump.fadeOut(0.12);
    if (v < 3.2) return;
    const k = Math.min(1, (v - 3.2) / 9);
    this.game.vfx.dustBurst(this.pos, 6 + Math.round(10 * k), 0.8 + k, 0.4);
    this.game.audio.play('land', { vol: 0.12 + 0.2 * k, rate: 1.05 });
    if (v > 9) {
      this.game.cameraRig.shake(0.4 + 0.3 * k, 0.22);
      this.game.hitstop(0.03);
    }
  }

  /* 공중 강공격 — 내려찍기 */
  startPlunge() {
    if (this.grounded) return false;
    this.state = 'plunge';
    this.stateT = 0;
    this.plungeHit = false;
    this.stamina = Math.max(0, this.stamina - PLUNGE_STAMINA);
    this.staminaDelay = 0.5;
    this.vel.y = Math.min(this.vel.y, -3) - 13.5;
    this.vel.x *= 0.35; this.vel.z *= 0.35;
    const a = this.actions.swing3;
    if (a) {
      for (const k of ['swing1', 'swing2', 'swing3']) this.actions[k].setEffectiveWeight(k === 'swing3' ? 1 : 0);
      a.reset(); a.setEffectiveTimeScale(1.5); a.setEffectiveWeight(1); a.play();
    }
    this.curTrail = this.trail2; this.curTrail.begin();
    this.trailIntensity = 1;
    this.game.audio.play('slashHeavy', { vol: 0.55, rate: 0.8 });
    return true;
  }

  updatePlunge(dt, dirX, dirZ) {
    const f = Math.min(1, 6 * dt);
    this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
    this.moveWithCollision(dt, this.game.world);
    if (!this.grounded) this.sampleTrail();
    if (this.grounded && !this.plungeHit) {
      this.plungeHit = true;
      this.impactPlunge();
    }
    if (this.plungeHit && this.stateT > 0.26) {
      this.state = 'idle'; this.stateT = 0;
      this.curTrail.end();
      if (this.actions.swing3) this.actions.swing3.fadeOut(0.18);
    }
  }

  impactPlunge() {
    const g = this.game;
    const dir = _v1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const dmg = 54 * this.dmgMul;
    const hits = g.hitEnemies(this.pos.clone(), dir, 3.6, Math.PI * 0.92, dmg, {
      heavy: true, poise: 70, knock: 1.4, spark: this.sparkColor
    });
    const c = this.pos.clone().setY(this.pos.y + 0.12);
    g.vfx.ring(c, 0.6, 4.6, 0.45, this.enchant ? this.sparkColor : 0xffb060, 0.95);
    g.vfx.dustBurst(this.pos, 26, 2.3, 0.5);
    g.vfx.spark(c, dir, this.sparkColor, 22, 1.5);
    g.cameraRig.shake(0.95, 0.4);
    g.cameraRig.fovPunch(6);
    g.audio.play('slam', { vol: 0.85, rate: 0.9 });
    if (hits > 0) g.hitstop(0.075);
  }

  /* ── actions ───────────────────────────────────────────────────── */
  tryStartAction() {
    const b = this.buffer;
    if (!b) return;
    if (b.act === 'roll' && this.stamina >= 18) {
      this.buffer = null;
      this.startRoll();
    } else if (b.act === 'light' && this.stamina >= 14) {
      this.buffer = null;
      if (this.game.findRiposteTarget(this.pos, this.yaw, 3.4)) { this.tryRiposte(); return; }
      this.startAttack(1);
    } else if (b.act === 'heavy' && this.stamina >= 18) {
      this.buffer = null;
      if (this.game.time < this.guardCounterUntil) { this.startGuardCounter(); return; }
      this.startAttack(3, true);
    } else if (b.act === 'flask' && this.flasks > 0 && this.hp < this.maxHp) {
      this.buffer = null;
      this.startFlask();
    } else if (b.act === 'parry') {
      this.buffer = null;
      this.startParry();
    } else if (b.act === 'ash' && this.stamina >= 22 && this.fp >= 20) {
      this.buffer = null;
      this.startAsh();
    }
  }

  /* ── 패링 ──────────────────────────────────────────────────────── */
  startParry() {
    this.state = 'parry';
    this.stateT = 0;
    this.parryWindow = 0.24;
    this.stamina = Math.max(0, this.stamina - 6);
    this.staminaDelay = 0.4;
    this.vel.multiplyScalar(0.2);
    this.audioFlash = 0;
    this.game.audio.play('swing', { vol: 0.22, rate: 1.5 });
  }

  isParryActive() {
    return this.state === 'parry' && this.stateT >= 0.02 && this.stateT <= this.parryWindow;
  }

  onParry(enemy) {
    this.state = 'parrySuccess';
    this.stateT = 0;
    this.invuln = 0.55;
    this.parried = 0.6;
    this.game.slowmo(0.32, 0.42);
    this.game.cameraRig.shake(0.7, 0.32);
    this.game.cameraRig.fovPunch(6);
    const p = this.pos.clone().setY(this.pos.y + 1.25);
    this.game.vfx.spark(p, null, 0xffe6a0, 46, 1.8);
    this.game.vfx.ring(this.pos.clone().setY(this.pos.y + 0.05), 0.4, 4.2, 0.5, 0xffd27a, 0.95);
    this.game.vfx.flashAt(p, 0xffd08a, 34, 0.2);
    this.game.audio.play('counter', { vol: 1.0, rate: 0.9 });
    this.game.audio.play('hitHeavy', { vol: 0.8, rate: 0.7 });
    this.game.ui.toast('패링 성공 — 치명타의 기회', 1400);
    enemy.enterStagger(2.6);
    enemy.riposteUntil = this.game.time + 3.0;
  }

  /* ── 전회(Ash of War) ─────────────────────────────────────────── */
  startAsh() {
    this.state = 'ash';
    this.stateT = 0;
    this.stamina = Math.max(0, this.stamina - 22);
    this.fp = Math.max(0, this.fp - 20);
    this.staminaDelay = 0.7;
    this.vel.multiplyScalar(0.1);
    this.ashFired = false;
    this.curTrail = this.trail2;
    this.game.audio.play('charge', { vol: 0.7, rate: 1.1 });
    this.game.ui.updateFp(this.fp, this.maxFp);
  }

  /* ── 치명타 ───────────────────────────────────────────────────── */
  tryRiposte() {
    const t = this.game.findRiposteTarget(this.pos, this.yaw, 3.2);
    if (!t) return false;
    this.state = 'riposte';
    this.stateT = 0;
    this.riposteTarget = t;
    t.riposteUntil = 0;
    this.invuln = 1.2;
    _v2.copy(t.pos).sub(this.pos); _v2.y = 0;
    this.yaw = this.targetYaw = Math.atan2(_v2.x, _v2.z);
    this.game.hitstop(0.16);
    const dmg = Math.round(150 * this.atkMul);
    const hp = new THREE.Vector3(t.pos.x, t.pos.y + 1.3 * (t.norm ? 1 : 1), t.pos.z);
    this.game.cameraRig.shake(0.85, 0.5);
    this.game.cameraRig.fovPunch(9);
    this.game.vfx.spark(hp, _v2, 0xffd48a, 60, 2.2);
    this.game.vfx.blood(hp, _v2, 24);
    this.game.vfx.flashAt(hp, 0xffc070, 46, 0.22);
    this.game.audio.play('hitFinish', { vol: 1.0, rate: 0.85 });
    this.game.audio.play('slashHeavy', { vol: 0.8, rate: 0.8 });
    this.game.ui.popDamage(dmg);
    t.takeDamage(dmg, { heavy: true, poise: 999 }, this.pos);
    this.game.hitstop(0.12);
    return true;
  }

  startAttack(idx, heavy = false) {
    this.state = 'attack';
    this.stateT = 0;
    this.attackIndex = idx;
    this.heavy = heavy;
    this.hitDone = false;
    this.comboWindow = false;
    /* 즉각 회전: 이동 입력 방향(또는 록온 대상)으로 바로 돌아간다 */
    if (this.lockTarget && this.lockTarget.alive) {
      _v2.copy(this.lockTarget.pos).sub(this.pos);
      this.yaw = this.targetYaw = Math.atan2(_v2.x, _v2.z);
    } else if (this.moveMag > 0.2) {
      this.yaw = this.targetYaw = Math.atan2(this.moveDirX, this.moveDirZ);
    }
    this.root.rotation.y = this.yaw;
    const w = this.weapon;
    this.stamina = Math.max(0, this.stamina - (heavy ? 30 : 14) * w.stam);
    this.staminaDelay = 0.55;
    const a = this.actions['swing' + idx];
    const ts = (heavy ? 0.78 : (idx === 3 ? 0.92 : 1.06)) * w.spd;
    if (a) {
      for (const k of ['swing1', 'swing2', 'swing3']) this.actions[k].setEffectiveWeight(k === 'swing' + idx ? 1 : 0);
      a.reset();
      a.setEffectiveTimeScale(ts);
      a.setEffectiveWeight(1);
      a.play();
    }
    this.attackDur = (this.swing[idx] ? this.swing[idx].duration : 0.7) / ts;
    this.hitAt = this.attackDur * (heavy ? 0.52 : 0.42);
    this.comboAt = this.attackDur * 0.55;
    this.endAt = this.attackDur * 0.82;
    // lunge
    _v1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const lunge = (heavy ? 2.4 : 1.7) * (w.lunge / 1.7);
    this.vel.x = _v1.x * lunge;
    this.vel.z = _v1.z * lunge;
    this.curTrail = heavy ? this.trail2 : this.trail;
    this.curTrail.begin();
    this.trailIntensity = 1;
    this.game.audio.play(heavy ? 'slashHeavy' : 'slash', { vol: heavy ? 0.8 : 0.55, rate: 0.9 + Math.random() * 0.2 });
  }

  updateAttack(dt, dirX, dirZ, mag, input) {
    const t = this.stateT;
    // friction
    const f = Math.min(1, 7 * dt);
    this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
    // allow small steering
    if (this.lockTarget) {
      _v2.copy(this.lockTarget.pos).sub(this.pos);
      const d = Math.hypot(_v2.x, _v2.z) || 1;
      this.vel.x += (_v2.x / d) * 3.5 * dt;
      this.vel.z += (_v2.z / d) * 3.5 * dt;
    }
    this.moveWithCollision(dt, this.game.world);
    this.game.world.resolve(this.pos, 0.42, this.pos.y);

    // trail sampling
    if (t < this.attackDur * 0.75) this.sampleTrail();

    // hit
    if (!this.hitDone && t >= this.hitAt) {
      this.hitDone = true;
      this.doSwingHit();
    }

    // buffered combo
    if (input.attackLight) this.pushBuffer('light');
    if (input.attackHeavy) this.pushBuffer('heavy');
    if (input.roll) this.pushBuffer('roll');
    if (input.parry) this.pushBuffer('parry');

    /* 후딜 후반부 캔슬: 구르기 · 가드로 부드럽게 이어진다 */
    if (t >= this.attackDur * 0.45 && this.buffer && this.buffer.act === 'roll' && this.stamina >= 18) {
      this.buffer = null; this.curTrail.end(); this.startRoll(); return;
    }
    if (t >= this.attackDur * 0.52 && input.guard && this.stamina > 6 && this.game.time > this.guardBrokenUntil) {
      this.curTrail.end(); this.startGuard(); return;
    }
    if (t >= this.endAt) {
      if (this.buffer && this.buffer.act === 'light' && this.stamina >= 14) {
        this.buffer = null;
        this.startAttack(this.attackIndex === 1 ? 2 : 3);
        return;
      }
      if (this.buffer && this.buffer.act === 'roll' && this.stamina >= 18) {
        this.buffer = null; this.startRoll(); return;
      }
      if (this.buffer && this.buffer.act === 'heavy' && this.stamina >= 30) {
        this.buffer = null; this.startAttack(3, true); return;
      }
      this.endAttack();
    }
  }

  endAttack() {
    this.state = 'idle';
    this.stateT = 0;
    this.curTrail.end();
    for (const k of ['swing1', 'swing2', 'swing3']) {
      this.actions[k].fadeOut(0.16);
    }
  }

  doSwingHit() {
    const heavy = this.heavy;
    const w = this.weapon;
    const range = heavy ? w.heavyRange : w.range;
    const arc = heavy ? w.heavyArc : w.arc;   // radians half-angle
    const dmg = (heavy ? 46 : (this.attackIndex === 3 ? 30 : 22)) * this.dmgMul;
    const dir = _v1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const origin = _v3.copy(this.pos);
    const hits = this.game.hitEnemies(origin, dir, range, arc, dmg, {
      heavy, poise: heavy ? 42 : (this.attackIndex === 3 ? 18 : 11),
      knock: heavy ? 1.6 : 0.6, spark: this.sparkColor
    });
    // camera kick
    this.game.cameraRig.shake(heavy ? 0.62 : 0.3, 0.22);
    this.game.cameraRig.fovPunch(heavy ? 5 : 2.4);
    if (hits > 0) {
      this.game.hitstop(heavy ? 0.085 : 0.062);
    } else {
      // whiff sound of air
      this.game.audio.play('swing', { vol: 0.18, rate: 1.2 });
    }
  }

  sampleTrail() {
    const handKey = this.swordHand === 'L' ? 'hand.L' : 'hand.R';
    const armKey = this.swordHand === 'L' ? 'upper_arm.L' : 'upper_arm.R';
    const hand = this.bones[handKey] || this.bones['hand.L'];
    const sh = this.bones[armKey] || this.bones['upper_arm.L'];
    if (!hand || !sh) return;
    this.root.updateMatrixWorld(true);
    _v2.setFromMatrixPosition(hand.matrixWorld);
    _v3.setFromMatrixPosition(sh.matrixWorld);
    // tip: outward along forearm
    const dx = _v2.x - _v3.x, dy = _v2.y - _v3.y, dz = _v2.z - _v3.z;
    const l = Math.hypot(dx, dy, dz) || 1;
    this.lastTrailA.set(_v2.x + (dx / l) * 0.25, _v2.y + (dy / l) * 0.25, _v2.z + (dz / l) * 0.25);
    this.lastTrailB.set(_v2.x + (dx / l) * 1.35, _v2.y + (dy / l) * 1.35, _v2.z + (dz / l) * 1.35);
    this.curTrail.push(this.lastTrailA, this.lastTrailB);
  }

  updateParry(dt) {
    const f = Math.min(1, 10 * dt);
    this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
    this.grounded && this.applyGravity(dt, this.game.world);
    if (this.stateT > 0.5) { this.state = 'idle'; this.stateT = 0; }
    // 가드 자세: 왼팔을 가슴 앞으로
    if (this.bones['upper_arm.L']) {
      const k = Math.min(1, this.stateT / 0.08) * (1 - Math.min(1, Math.max(0, (this.stateT - 0.3) / 0.2)));
      _q1.setFromEuler(_e1.set(-0.55 * k, 0.5 * k, -0.25 * k));
      this.bones['upper_arm.L'].quaternion.multiply(_q1);
      if (this.bones['forearm.L']) {
        _q1.setFromEuler(_e1.set(-1.25 * k, 0, 0));
        this.bones['forearm.L'].quaternion.multiply(_q1);
      }
    }
  }

  updateAsh(dt) {
    const f = Math.min(1, 9 * dt);
    this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
    this.moveWithCollision(dt, this.game.world);
    if (!this.ashFired && this.stateT > 0.3) {
      this.ashFired = true;
      const dir = _v1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      this.game.spawnAshWave(this.pos, dir, this.atkMul);
      this.game.cameraRig.shake(0.5, 0.3);
      this.game.cameraRig.fovPunch(5);
      this.game.hitstop(0.05);
    }
    if (this.stateT > 0.62) { this.state = 'idle'; this.stateT = 0; }
  }

  /* ── roll ──────────────────────────────────────────────────────── */
  startRoll() {
    this.state = 'roll';
    this.stateT = 0;
    this.stamina = Math.max(0, this.stamina - 18);
    this.staminaDelay = 0.6;
    this.invuln = 0.42;
    /* 입력이 있으면 그 방향(카메라 기준), 없으면 바라보는 방향으로 치고 나간다 */
    let dx = Math.sin(this.yaw), dz = Math.cos(this.yaw);
    if (this.moveMag > 0.18) { dx = this.moveDirX; dz = this.moveDirZ; }
    this.rollDir = _v2.set(dx, 0, dz).clone().normalize();
    this.yaw = this.targetYaw = Math.atan2(this.rollDir.x, this.rollDir.z);
    this.root.rotation.y = this.yaw;
    this.rollSpeed = 8.5;
    this.rollEnd = 4.5;
    this.vel.x = this.rollDir.x * this.rollSpeed;
    this.vel.z = this.rollDir.z * this.rollSpeed;
    this.rollTilt = 0;
    if (this.actions.jump) this.actions.jump.fadeOut(0.1);
    this.game.audio.play('dash', { vol: 0.45, rate: 0.95 + Math.random() * 0.1 });
    this.game.vfx.dustBurst(this.pos, 12, 1.2, 0.42);
    this.curTrail.end();
  }

  updateRoll(dt, dirX, dirZ) {
    const t = this.stateT;
    /* 0.42초 감속 임펄스: 8.5 → 4.5 m/s, 총 약 2.7m 전진 */
    const k = Math.min(1, t / 0.42);
    let sp = this.rollSpeed + (this.rollEnd - this.rollSpeed) * k;
    if (t > 0.42) sp = Math.max(0, this.rollEnd * (1 - (t - 0.42) / 0.12));
    /* 초반 살짝 방향 보정 */
    if (t < 0.16 && Math.hypot(dirX, dirZ) > 0.25) {
      this.rollDir.x += dirX * dt * 2.4; this.rollDir.z += dirZ * dt * 2.4;
      const l = Math.hypot(this.rollDir.x, this.rollDir.z) || 1;
      this.rollDir.x /= l; this.rollDir.z /= l;
    }
    this.vel.x = this.rollDir.x * sp;
    this.vel.z = this.rollDir.z * sp;
    this.moveWithCollision(dt, this.game.world);

    // visual tumble
    const p = Math.min(1, t / 0.44);
    this.rollTilt = p * Math.PI * 2;
    this.model.rotation.x = -this.rollTilt * 0.92;
    this.model.position.y = this.norm.baseY - Math.sin(p * Math.PI) * 0.34;
    if (t > 0.06 && t < 0.18) this.game.vfx.dustBurst(this.pos, 5, 0.8, 0.5);

    if (t >= 0.56) {
      this.model.rotation.x = 0;
      this.model.position.y = this.norm.baseY;
      this.state = 'idle';
      this.stateT = 0;
      const b = this.buffer;
      if (b && b.act === 'light' && this.stamina >= 14) { this.buffer = null; this.startAttack(1); return; }
      if (b && b.act === 'roll' && this.stamina >= 18) { this.buffer = null; this.startRoll(); return; }
      if (b && b.act === 'flask' && this.flasks > 0) { this.buffer = null; this.startFlask(); return; }
    }
  }

  /* ── estus ─────────────────────────────────────────────────────── */
  startFlask() {
    this.state = 'flask';
    this.stateT = 0;
    this.flasks--;
    this.healed = false;
    this.game.audio.play('estus', { vol: 0.7 });
    this.game.ui.updateFlask(this.flasks);
  }

  updateFlask(dt, dirX, dirZ) {
    const f = Math.min(1, 8 * dt);
    this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
    this.moveWithCollision(dt, this.game.world);
    if (!this.healed && this.stateT > 0.42) {
      this.healed = true;
      const heal = Math.round(this.maxHp * 0.58);
      this.hp = Math.min(this.maxHp, this.hp + heal);
      this.game.ui.hpFlash(true);
      this.game.audio.play('grace', { vol: 0.35 });
    }
    if (this.stateT >= 1.05) { this.state = 'idle'; this.stateT = 0; }
  }

  /* ── 가드 & 가드 카운터 ────────────────────────────────────────── */
  isGuarding() {
    return this.state === 'guard' && this.game.time > this.guardBrokenUntil;
  }

  startGuard() {
    this.state = 'guard';
    this.stateT = 0;
    this.vel.multiplyScalar(0.25);
    const a = this.actions && this.actions.guard;
    if (a) {
      for (const k of ['swing1', 'swing2', 'swing3']) this.actions[k].setEffectiveWeight(0);
      a.reset(); a.setEffectiveTimeScale(1); a.setEffectiveWeight(1); a.play(); a.fadeIn(0.12);
    }
    this.game.audio.play('uiClick', { vol: 0.18, rate: 0.7 });
  }

  endGuard() {
    if (this.actions && this.actions.guard) this.actions.guard.fadeOut(0.14);
    this.state = 'idle';
    this.stateT = 0;
  }

  updateGuard(dt, dirX, dirZ, mag, input) {
    const w = this.game.world;
    // 가드 유지: 스태미나 소모
    this.stamina = Math.max(0, this.stamina - 3.6 * dt);
    this.staminaDelay = 0.35;
    if (this.stamina <= 0) { this.guardBreak(); return; }
    const sp = mag * 1.75;
    const vx = dirX * sp, vz = dirZ * sp;
    this.vel.x += (vx - this.vel.x) * Math.min(1, 16 * dt);
    this.vel.z += (vz - this.vel.z) * Math.min(1, 16 * dt);
    this.moveWithCollision(dt, w);
    if (input.attackHeavy) this.pushBuffer('heavy');
    if (input.attackLight) this.pushBuffer('light');
    if (input.roll) { this.buffer = null; this.startRoll(); return; }
    if (this.buffer && this.buffer.act === 'heavy') {
      this.buffer = null;
      if (this.game.time < this.guardCounterUntil) { this.startGuardCounter(); return; }
      this.startAttack(3, true);
      return;
    }
    if (this.buffer && this.buffer.act === 'light') {
      this.buffer = null;
      this.startAttack(1);
      return;
    }
    if (!input.guard && this.stateT > 0.08) { this.endGuard(); }
  }

  /* 막은 직후 강공격 → 가드 카운터 */
  startGuardCounter() {
    this.state = 'guardCounter';
    this.stateT = 0;
    this.hitDone = false;
    this.guardCounterUntil = -1;
    this.stamina = Math.max(0, this.stamina - 24 * this.weapon.stam);
    this.staminaDelay = 0.7;
    this.invuln = Math.max(this.invuln, 0.2);
    const a = this.actions.swing3;
    if (a) {
      for (const k of ['swing1', 'swing2', 'swing3']) this.actions[k].setEffectiveWeight(k === 'swing3' ? 1 : 0);
      a.reset();
      a.setEffectiveTimeScale(0.95);
      a.setEffectiveWeight(1);
      a.play();
    }
    this.attackDur = (this.swing[3] ? this.swing[3].duration : 0.7) / 0.95;
    this.hitAt = this.attackDur * 0.40;
    this.endAt = this.attackDur * 0.86;
    _v1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    this.vel.x = _v1.x * 3.6;
    this.vel.z = _v1.z * 3.6;
    this.curTrail = this.trail2;
    this.curTrail.begin();
    this.trailIntensity = 1.5;
    const p = this.pos.clone().setY(this.pos.y + 1.15);
    this.game.vfx.ring(this.pos.clone().setY(this.pos.y + 0.05), 0.5, 4.6, 0.5, this.sparkColor, 0.95);
    this.game.vfx.spark(p, _v1, this.sparkColor, 34, 1.6);
    this.game.vfx.flashAt(p, 0xffe0a8, 30, 0.2);
    this.game.cameraRig.shake(0.55, 0.3);
    this.game.cameraRig.fovPunch(6);
    this.game.hitstop(0.1);
    this.game.audio.play('counter', { vol: 1.0, rate: 1.05 });
    this.game.audio.play('slashHeavy', { vol: 0.6, rate: 1.1 });
    this.game.ui.toast('가드 카운터', 1200);
  }

  updateGuardCounter(dt) {
    const f = Math.min(1, 6 * dt);
    this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
    this.moveWithCollision(dt, this.game.world);
    if (this.stateT < this.attackDur * 0.7) this.sampleTrail();
    if (!this.hitDone && this.stateT >= this.hitAt) {
      this.hitDone = true;
      this.doGuardCounterHit();
    }
    if (this.stateT >= this.endAt) {
      this.curTrail.end();
      for (const k of ['swing1', 'swing2', 'swing3']) this.actions[k].fadeOut(0.16);
      this.state = 'idle';
      this.stateT = 0;
    }
  }

  doGuardCounterHit() {
    const w = this.weapon;
    const dir = _v1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const dmg = 58 * this.dmgMul;
    const hits = this.game.hitEnemies(_v3.copy(this.pos), dir, w.range + 0.5, w.arc + 0.35, dmg, {
      heavy: true, poise: 165, guardCounter: true, spark: 0xffe6b0
    });
    const hp = this.pos.clone().setY(this.pos.y + 1.3);
    this.game.vfx.ring(hp, 0.5, 3.4, 0.4, 0xffd68a, 0.9);
    this.game.cameraRig.shake(0.8, 0.4);
    this.game.cameraRig.fovPunch(8);
    this.game.hitstop(0.12);
    if (hits > 0) this.game.ui.toast('가드 카운터 — 자세 붕괴', 1400);
  }

  onGuardBlock(dmg, fromPos, opts) {
    const cost = 14 + dmg * 0.55;
    this.stamina = Math.max(0, this.stamina - cost);
    this.staminaDelay = 1.0;
    this.guardBlockT = 0.3;
    this.guardFlash = 0.28;
    this.guardCounterUntil = this.game.time + 0.95;
    const chip = Math.max(1, Math.round(dmg * 0.12));
    this.hp -= chip;
    this.game.ui.hpFlash(false);
    this.game.cameraRig.shake(0.22, 0.2);
    const p = this.pos.clone().setY(this.pos.y + 1.2);
    this.game.vfx.spark(p, null, 0xffe2a8, 22, 1.2);
    this.game.vfx.flashAt(p, 0xffc880, 16, 0.12);
    this.game.audio.play('guard', { vol: 0.85, rate: 1.0 });
    this.game.audio.play('hitHeavy', { vol: 0.35, rate: 1.6 });
    this.game.ui.popDamage(chip);
    if (this.hp <= 0) { this.hp = 0; this.kill(); return true; }
    if (this.stamina <= 0) { this.guardBreak(); return true; }
    return true;
  }

  guardBreak() {
    this.state = 'hurt';
    this.stateT = 0;
    this.hurtDur = 0.85;
    this.guardBrokenUntil = this.game.time + 1.6;
    this.guardCounterUntil = -1;
    this.vel.multiplyScalar(0.2);
    this.game.ui.toast('가드 붕괴', 1400);
    this.game.audio.play('bossStagger', { vol: 0.5, rate: 1.2 });
    this.game.cameraRig.shake(0.5, 0.35);
  }

  /* ── damage / death ────────────────────────────────────────────── */
  takeDamage(dmg, fromPos, opts = {}) {
    if (this.dead || this.invuln > 0 || this.state === 'riposte') {
      if (this.invuln > 0 && !opts.silent) this.game.audio.play('counter', { vol: 0.25 });
      return false;
    }
    // 가드: 정면에서 온 공격을 막는다
    if (this.isGuarding() && fromPos && !opts.unblockable) {
      let dx = fromPos.x - this.pos.x, dz = fromPos.z - this.pos.z;
      const l = Math.hypot(dx, dz) || 1; dx /= l; dz /= l;
      const facing = Math.sin(this.yaw) * dx + Math.cos(this.yaw) * dz;
      if (facing > 0.05) return this.onGuardBlock(dmg, fromPos, opts);
    }
    this.hp -= dmg;
    this.staminaDelay = 0.9;
    this.damageTakenFlash = 0.35;
    this.game.ui.hpFlash(false);
    this.game.cameraRig.shake(opts.heavy ? 0.55 : 0.32, 0.3);
    this.game.audio.play('hurt', { vol: 0.7, rate: 0.95 + Math.random() * 0.15 });
    this.game.vfx.blood(this.pos.clone().setY(this.pos.y + 1.2), null, 8);
    if (this.hp <= 0) { this.hp = 0; this.kill(); return true; }
    // interrupt if light attack
    if (!opts.noStun) {
      this.state = 'hurt';
      this.stateT = 0;
      this.hurtDur = opts.heavy ? 0.62 : 0.34;
      this.model.rotation.x = 0;
      this.curTrail.end();
      for (const k of ['swing1', 'swing2', 'swing3']) this.actions[k].fadeOut(0.1);
      const hit = this.actions.hit;
      if (hit) {
        hit.reset();
        hit.setEffectiveTimeScale(opts.heavy ? 0.9 : 1.15);
        hit.setEffectiveWeight(1);
        hit.play();
        this.hurtDur = Math.max(this.hurtDur, Math.min(0.7, hit.getClip().duration * (opts.heavy ? 0.8 : 0.55)));
      }
      if (fromPos) {
        _v2.copy(this.pos).sub(fromPos); _v2.y = 0; _v2.normalize();
        this.vel.x = _v2.x * 3.4; this.vel.z = _v2.z * 3.4;
      }
    }
    return true;
  }

  updateHurt(dt) {
    const f = Math.min(1, 9 * dt);
    this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
    this.moveWithCollision(dt, this.game.world);
    if (this.stateT >= this.hurtDur) { this.state = 'idle'; this.stateT = 0; }
  }

  kill(reason) {
    if (this.dead) return;
    this.dead = true;
    this.state = 'dead';
    this.hp = 0;
    this.model.rotation.x = 0;
    const d = this.actions && this.actions.death;
    if (d) {
      for (const k of ['swing1', 'swing2', 'swing3']) this.actions[k].setEffectiveWeight(0);
      if (this.actions.guard) this.actions.guard.setEffectiveWeight(0);
      if (this.actions.jump) this.actions.jump.setEffectiveWeight(0);
      d.reset(); d.setEffectiveTimeScale(1); d.setEffectiveWeight(1); d.play();
    }
    this.game.onPlayerDeath(reason);
  }

  updateDead(dt) {
    const t = (this._deadT = (this._deadT || 0) + dt);
    if (this.actions && this.actions.death) {
      /* 모c캡 사망 클립이 자세를 맡는다 */
      this.mixer.update(dt);
    } else {
      const k = Math.min(1, t / 0.7);
      this.model.rotation.x = -k * Math.PI * 0.46;
      this.model.position.y = (this.norm ? this.norm.baseY : 0) - k * 0.72;
    }
    this.pos.y = Math.max(this.pos.y, this.game.world.ground(this.pos.x, this.pos.z, this.pos.y + 2));
  }

  setFPV(on) {
    this.fpv = !!on;
    if (this.model) this.model.visible = !on;
  }

  revive() {
    this._deadT = 0;
    this.model.rotation.set(0, 0, 0);
    this.model.position.set(0, this.norm ? this.norm.baseY : 0, 0);
    if (this.actions && this.actions.death) this.actions.death.setEffectiveWeight(0);
    if (this.actions && this.actions.hit) this.actions.hit.setEffectiveWeight(0);
  }

  /* ── animation blend ──────────────────────────────────────────── */
  updateAnim(dt, mag) {
    const A = this.actions;
    if (!this.mixer) return;
    const spd = Math.hypot(this.vel.x, this.vel.z);
    const target = Math.min(1, spd / 4.15);
    this.speedNorm += (target - this.speedNorm) * Math.min(1, 9 * dt);

    const attacking = this.state === 'attack' || this.state === 'plunge';
    const rolling = this.state === 'roll';
    const airborne = !this.grounded && !rolling;
    const baseW = attacking || rolling ? 0.1 : 1.0;
    const w = this.speedNorm;
    /* 걷기 ↔ 달리기 모c캡 불렌딩 (약 3.4m/s 를 경계로) */
    const runMix = Math.max(0, Math.min(1, (spd - 3.2) / 2.4));
    const airW = airborne && A.jump ? Math.min(1, this.airT / 0.08) : 0;
    A.idle.setEffectiveWeight((1 - w) * baseW * (1 - airW));
    A.walk.setEffectiveWeight(w * baseW * (1 - runMix) * (1 - airW));
    A.walk.setEffectiveTimeScale(Math.max(0.7, Math.min(2.1, spd / 1.6)));
    if (A.run) {
      A.run.setEffectiveWeight(w * baseW * runMix * (1 - airW));
      A.run.setEffectiveTimeScale(Math.max(0.85, Math.min(1.9, spd / 3.1)));
    }
    if (A.jump) A.jump.setEffectiveWeight(airW);
    if (A.guard) A.guard.setEffectiveWeight(this.state === 'guard' ? 1 : 0);

    this.mixer.update(dt);

    /* 믹서가 본 쿼터니언을 덮어쓰므로 절차적 자세는 믹서 뒤에 얹는다 */
    if (this.state === 'flask') {
      // upper-body reach: keep anim, add small nod
      this.applyPoseOffsets('flask');
    } else if (this.state === 'hurt') {
      this.applyPoseOffsets('hurt');
    } else if (this.state === 'guard') {
      /* 모c캡 가드 클립이 있으면 절차적 자세는 최소한만 얹는다 */
      if (!A.guard) this.guardPose(1);
    } else if (this.state === 'guardCounter') {
      this.guardPose(Math.max(0, 1 - this.stateT / 0.14));
    } else if (!this.grounded) {
      this.airPose(this.state === 'plunge' ? 0.5 : 1);
    }

    // procedural upper-body overlay (additive)
    if (this.state === 'attack') {
      const k = this.stateT / this.attackDur;
      const p = Math.min(1, k / 0.55);
      const tw = (this.attackIndex === 2 ? -1 : 1) * (this.heavy ? 1.4 : 1.0);
      const lean = Math.sin(Math.min(1, p) * Math.PI) * 0.22 * tw;
      const spine = this.bones['spine'];
      if (spine) {
        _q1.setFromEuler(_e1.set(lean * 0.4, lean, 0));
        spine.quaternion.multiply(_q1);
      }
      const root = this.bones['root'];
      if (root) {
        _q1.setFromEuler(_e1.set(0, -lean * 0.5, 0));
        root.quaternion.multiply(_q1);
      }
    }
  }

  /* 가드 자세 — 왼팔(방패)을 몸 앞으로, 상체 살짝 숙임 */
  guardPose(k) {
    const b = this.bones;
    if (!b['upper_arm.L']) return;
    const block = this.guardFlash > 0 ? 0.35 : 0;
    _q1.setFromEuler(_e1.set(-0.62 * k, 0.62 * k, -0.3 * k - block));
    b['upper_arm.L'].quaternion.multiply(_q1);
    if (b['forearm.L']) {
      _q1.setFromEuler(_e1.set(-1.32 * k, 0, 0));
      b['forearm.L'].quaternion.multiply(_q1);
    }
    if (b.chest) {
      _q1.setFromEuler(_e1.set(0.1 * k, -0.24 * k, 0));
      b.chest.quaternion.multiply(_q1);
    }
  }

  /* 공중 자세: 무릎을 끌어올리고 팔을 살짝 벌려 도약의 무게를 준다 */
  airPose(k) {
    const b = this.bones;
    const t = Math.min(1, this.airT / 0.12);
    const w = k * t;
    if (b['thigh.L']) { _q1.setFromEuler(_e1.set(-0.62 * w, 0, 0)); b['thigh.L'].quaternion.multiply(_q1); }
    if (b['thigh.R']) { _q1.setFromEuler(_e1.set(-0.48 * w, 0, 0)); b['thigh.R'].quaternion.multiply(_q1); }
    if (b['shin.L']) { _q1.setFromEuler(_e1.set(0.85 * w, 0, 0)); b['shin.L'].quaternion.multiply(_q1); }
    if (b['shin.R']) { _q1.setFromEuler(_e1.set(0.70 * w, 0, 0)); b['shin.R'].quaternion.multiply(_q1); }
    if (b['upper_arm.L']) { _q1.setFromEuler(_e1.set(0.22 * w, 0, 0.30 * w)); b['upper_arm.L'].quaternion.multiply(_q1); }
    if (b['upper_arm.R']) { _q1.setFromEuler(_e1.set(-0.15 * w, 0, -0.24 * w)); b['upper_arm.R'].quaternion.multiply(_q1); }
    if (b.chest) { _q1.setFromEuler(_e1.set(0.12 * w, 0, 0)); b.chest.quaternion.multiply(_q1); }
  }

  applyPoseOffsets(kind) {    const b = this.bones;
    if (!b.chest) return;
    if (kind === 'hurt') {
      const k = Math.min(1, this.stateT / 0.2);
      _q1.setFromEuler(_e1.set(-0.25 * (1 - k), 0, 0.1 * (1 - k)));
      b.chest.quaternion.multiply(_q1);
    } else if (kind === 'flask') {
      const k = Math.min(1, this.stateT / 0.35);
      _q1.setFromEuler(_e1.set(0.12 * k, 0, 0));
      b.chest.quaternion.multiply(_q1);
      if (b.head) { _q1.setFromEuler(_e1.set(-0.3 * k, 0, 0)); b.head.quaternion.multiply(_q1); }
    }
  }
}
