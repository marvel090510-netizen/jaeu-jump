/* ══════════════════════════════════════════════════════════════════
   enemy.js — 일반 몹 · 중간보스 · 성채 보스
   강인도(poise) · 텔레그래프 · 2페이즈 · 연계 패턴
   ══════════════════════════════════════════════════════════════════ */
import * as THREE from 'three';
import { clone as cloneSkinned } from '../vendor/three/examples/jsm/utils/SkeletonUtils.js';
import { normalizeModel, enhanceTextures } from './util.js?v=10';
import { restyleBossMaterials, applyBossStance } from './restyle.js?v=10';

const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();
const _e = new THREE.Euler();

const MOB_DEFS = {
  knight: { file: 'Skeletonzombie_mx.glb', name: '성채의 망령 기사', hp: 160, speed: 2.0, dmg: 26, scale: 1.0, runes: 90 },
  ice: { file: 'Vampire_mx.glb', name: '서리 흡혈귀', hp: 190, speed: 1.75, dmg: 29, scale: 1.02, runes: 110 },
  fox: { file: 'Maria_mx.glb', name: '그림자 검객', hp: 145, speed: 2.55, dmg: 24, scale: 0.99, runes: 120, tint: 0x8898bb },
  bear: { file: 'Warrok_mx.glb', name: '갑주 투사', hp: 240, speed: 1.6, dmg: 33, scale: 1.15, runes: 130 }
};

/* ── 성문 수문장(midboss_optimized) 전용 8클립 ─────────────────────
   Idle / Walk / Charge / HeavySlash / Slam / Roar / Hit / Death
   각 클립의 텔레그래프·타격 프레임(30fps 기준)에 맞춰 windup/active를 잡았다. */
const GATE_CLIPS = ['Idle', 'Walk', 'Charge', 'HeavySlash', 'Slam', 'Roar', 'Hit', 'Death'];

/* GLTFLoader 가 노드 이름의 '.' 을 지우므로(upper_arm.L → upper_armL) 두 표기를 모두 찾는다 */
const BONE_ALIAS = {
  hips: ['hips', 'Hips'],
  spine: ['spine', 'Spine'],
  chest: ['chest', 'Spine2', 'Spine1'],
  neck: ['neck', 'Neck'],
  head: ['head', 'Head'],
  'hand.L': ['hand.L', 'handL', 'LeftHand'],
  'hand.R': ['hand.R', 'handR', 'RightHand'],
  'forearm.L': ['forearm.L', 'forearmL', 'LeftForeArm'],
  'forearm.R': ['forearm.R', 'forearmR', 'RightForeArm'],
  'upper_arm.L': ['upper_arm.L', 'upper_armL', 'LeftArm'],
  'upper_arm.R': ['upper_arm.R', 'upper_armR', 'RightArm'],
  'shoulder.L': ['shoulder.L', 'shoulderL', 'LeftShoulder'],
  'shoulder.R': ['shoulder.R', 'shoulderR', 'RightShoulder'],
  'wing_base.L': ['wing_base.L', 'wing_baseL'],
  'wing_base.R': ['wing_base.R', 'wing_baseR'],
  foot: ['foot.L', 'footL', 'LeftFoot']
};

/* 방패 강타(HeavySlash 22f 타격) / 지면 강타(Slam 25f) / 방패 돌진(Charge 루프) */
const GATE_PATTERNS = {
  gateBash: { id: 'gatebash', clip: 'heavy', windup: 0.62, active: 0.16, recover: 0.40, range: 3.3, arc: 1.75, dmg: 1.0, tele: 3.2 },
  gateSlam: { id: 'gateslam', clip: 'slam', windup: 0.78, active: 0.18, recover: 0.34, range: 3.7, arc: 3.4, dmg: 1.35, aoe: 4.3, tele: 4.4 },
  gateCharge: { id: 'gatecharge', clip: 'charge', windup: 0.58, active: 0.62, recover: 0.70, range: 3.0, arc: 1.8, dmg: 1.15, dash: 13, tele: 2.8 }
};

const PATTERNS = {
  mobSlash: { id: 'slash', windup: 0.52, active: 0.16, recover: 0.62, range: 2.9, arc: 1.35, dmg: 1.0, tele: 2.3 },
  bossSweep: { id: 'sweep', windup: 0.72, active: 0.2, recover: 0.95, range: 4.6, arc: 2.0, dmg: 1.0, tele: 3.6 },
  bossSlam: { id: 'slam', windup: 1.08, active: 0.22, recover: 1.15, range: 4.4, arc: 3.2, dmg: 1.35, aoe: 4.4, tele: 4.4 },
  bossCharge: { id: 'charge', windup: 0.82, active: 0.55, recover: 1.0, range: 2.6, arc: 1.6, dmg: 1.1, dash: 11, tele: 2.6 },
  bossCombo: { id: 'combo', windup: 0.6, active: 0.14, recover: 0.42, range: 4.2, arc: 1.8, dmg: 0.85, tele: 3.2, chain: 2 },
  bossSpikes: { id: 'spikes', windup: 1.25, active: 0.3, recover: 1.2, dmg: 1.05, tele: 0, spikes: 3 }
};

export class Enemy {
  constructor(game, def) {
    this.game = game;
    this.def = def;
    this.name = def.name;
    this.kind = def.kind || 'mob';
    this.maxHp = def.hp;
    this.hp = def.hp;
    this.alive = true;
    this.speed = def.speed || 2;
    this.dmg = def.dmg || 26;
    this.scale = def.scale || 1;
    this.runes = def.runes || 100;

    this.pos = new THREE.Vector3().copy(def.pos);
    this.home = def.pos.clone();
    this.yaw = def.yaw || 0;
    this.vel = new THREE.Vector3();
    this.root = new THREE.Group();
    this.root.position.copy(this.pos);
    game.scene.add(this.root);

    this.state = 'idle';
    this.stateT = 0;
    this.aggro = false;
    this.phase = 1;
    this.poise = this.kind === 'mob' ? 40 : (this.kind === 'boss' ? 170 : 120);
    this.maxPoise = this.poise;
    this.poiseTimer = 0;
    this.hitFlash = 0;
    this.pattern = null;
    this.patternT = 0;
    this.patternHit = false;
    this.chainLeft = 0;
    this.cooldown = 0.8 + Math.random() * 1.4;
    this.staggerT = 0;
    this.matList = [];
    this.teleObj = null;
    this.deathT = 0;
    this.trail = null;
    this.engaged = false;
    this.animSpeed = 1;
    this.baseEmissive = [];
    this.lastDamageAt = 0;
    this.riposteUntil = 0;

    /* 8클립 수문장 (midboss_optimized.glb) */
    this.gate = !!def.gateClips;
    this.atk = null;
  }

  async load() {
    const gltf = await this.game.assets.loadChar(this.def.file);
    const model = cloneSkinned(gltf.scene);
    model.traverse(o => {
      if (o.isMesh) {
        o.castShadow = this.kind !== 'mob' ? true : true;
        o.receiveShadow = true;
        o.frustumCulled = false;
        if (o.material) {
          o.material = o.material.clone();
          enhanceTextures(o.material, this.game.renderer ? this.game.renderer.capabilities.getMaxAnisotropy() : 8);
          o.material.envMapIntensity = 0.8;
          o.material.metalness = Math.min(0.22, o.material.metalness ?? 0.2);
          o.material.roughness = Math.max(0.55, o.material.roughness ?? 0.7);
          if ('specularIntensity' in o.material) o.material.specularIntensity = 0.35;
          if (this.def.tint != null && o.material.color) o.material.color.multiply(new THREE.Color(this.def.tint));
          this.matList.push(o.material);
          this.baseEmissive.push(o.material.emissive ? o.material.emissive.clone() : new THREE.Color(0));
        }
      }
    });
    if (this.def.rawScale) {
      // 원본 스케일 그대로 쓰는 모델(예: midboss_optimized.glb — 발바닥 y=0, 정면 +Z)
      model.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(model);
      const rawH = Math.max(0.2, box.max.y - Math.min(0, box.min.y));
      model.scale.setScalar(this.def.rawScale);
      model.position.y = -Math.min(0, box.min.y) * this.def.rawScale;
      this.norm = { scale: this.def.rawScale, baseY: model.position.y, height: rawH * this.def.rawScale, rawHeight: rawH };
    } else {
      const targetH = this.kind === 'boss' ? 5.2 : this.kind === 'midboss' ? 3.25 : (this.def.height || 2.0);
      this.norm = normalizeModel(model, targetH);
    }
    this.model = model;
    this.root.add(model);

    this.mixer = new THREE.AnimationMixer(model);
    const clips = gltf.animations || [];
    const find = n => clips.find(c => c.name.toLowerCase().indexOf(n) >= 0);
    const A = this.actions = {};

    if (this.gate) {
      const exact = n => clips.find(c => c.name === n) || clips.find(c => c.name.toLowerCase() === n.toLowerCase());
      this.clips8 = {};
      GATE_CLIPS.forEach(n => { this.clips8[n] = exact(n) || null; });
      this.clips = { idle: this.clips8.Idle || clips[0], walk: this.clips8.Walk || clips[0], roar: this.clips8.Roar || clips[0] };
      A.idle = this.mixer.clipAction(this.clips.idle);
      A.idle.setLoop(THREE.LoopRepeat, Infinity); A.idle.play(); A.idle.setEffectiveWeight(1);
      A.walk = this.mixer.clipAction(this.clips.walk);
      A.walk.setLoop(THREE.LoopRepeat, Infinity); A.walk.play(); A.walk.setEffectiveWeight(0);
      A.heavy = this.clips8.HeavySlash ? this.mixer.clipAction(this.clips8.HeavySlash) : A.idle;
      A.slam = this.clips8.Slam ? this.mixer.clipAction(this.clips8.Slam) : A.idle;
      A.charge = this.clips8.Charge ? this.mixer.clipAction(this.clips8.Charge) : A.idle;
      A.roar = this.clips8.Roar ? this.mixer.clipAction(this.clips8.Roar) : A.idle;
      A.hit = this.clips8.Hit ? this.mixer.clipAction(this.clips8.Hit) : null;
      A.death = this.clips8.Death ? this.mixer.clipAction(this.clips8.Death) : null;
      for (const k of ['heavy', 'slam', 'roar', 'hit', 'death']) {
        const a = A[k];
        if (!a || a === A.idle) continue;
        a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; a.setEffectiveWeight(0);
      }
      if (A.charge && A.charge !== A.idle) { A.charge.setLoop(THREE.LoopRepeat, Infinity); A.charge.setEffectiveWeight(0); }
    } else {
      this.clips = {
        idle: find('idle') || clips[0],
        walk: find('walk') || clips[0],
        run: find('run') || null,
        attack: find('attack1') || find('attack') || clips[0],
        roar: find('roar') || find('cast') || clips[0],
        hit: find('hit') || null,
        death: find('death') || null
      };
      A.idle = this.mixer.clipAction(this.clips.idle); A.idle.play(); A.idle.setEffectiveWeight(1);
      A.walk = this.mixer.clipAction(this.clips.walk); A.walk.play(); A.walk.setEffectiveWeight(0);
      if (this.clips.run) { A.run = this.mixer.clipAction(this.clips.run); A.run.play(); A.run.setEffectiveWeight(0); }
      if (this.clips.hit) { A.hit = this.mixer.clipAction(this.clips.hit); A.hit.setLoop(THREE.LoopOnce, 1); A.hit.clampWhenFinished = true; A.hit.setEffectiveWeight(0); }
      if (this.clips.death) { A.death = this.mixer.clipAction(this.clips.death); A.death.setLoop(THREE.LoopOnce, 1); A.death.clampWhenFinished = true; A.death.setEffectiveWeight(0); }
      A.attack = this.mixer.clipAction(this.clips.attack); A.attack.setLoop(THREE.LoopOnce, 1);
      A.attack.clampWhenFinished = true; A.attack.setEffectiveWeight(0);
      A.roar = this.mixer.clipAction(this.clips.roar); A.roar.setLoop(THREE.LoopOnce, 1);
      A.roar.clampWhenFinished = true; A.roar.setEffectiveWeight(0);
    }

    /* 보스 재질·색감 보정 (알베도 재조색 + 금속도/거칠기/발광) */
    if (this.kind === 'boss') {
      const st = restyleBossMaterials(model, this.def.file);
      if (st) {
        this.style = st;
        this.baseEmissive = [];
        for (const m of this.matList) this.baseEmissive.push(m.emissive ? m.emissive.clone() : new THREE.Color(0));
        if (this.glow && this.glow.material) this.glow.material.color.setHex(st.glow);
        this.stanceW = 1;
      }
    }

    this.bones = {};
    for (const n of ['hand.L', 'hand.R', 'upper_arm.L', 'upper_arm.R', 'forearm.L', 'forearm.R',
      'shoulder.L', 'shoulder.R', 'wing_base.L', 'wing_base.R', 'chest', 'head', 'root', 'hips']) {
      const base = BONE_ALIAS[n] || [n];
      const names = [];
      for (const c of base) {
        const cap = c.charAt(0).toUpperCase() + c.slice(1);
        names.push(c, 'mixamorig' + c, 'mixamorig:' + c, 'mixamorig' + cap, 'mixamorig:' + cap);
        if (c.indexOf('.') >= 0) names.push('mixamorig' + c.replace('.', ''), 'mixamorig' + cap.replace('.', ''));
      }
      let b = null;
      for (const cand of names) { b = model.getObjectByName(cand); if (b) break; }
      if (b) this.bones[n] = b;
    }
    // windup glow
    const gGeo = new THREE.SphereGeometry(0.11, 8, 6);
    this.glow = new THREE.Mesh(gGeo, new THREE.MeshBasicMaterial({
      color: this.kind === 'mob' ? 0xff5522 : 0xff7a30, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    this.glow.visible = false;
    this.root.add(this.glow);
    return this;
  }

  get height() {
    if (this.norm && this.norm.height) return this.norm.height;
    return (this.kind === 'boss' ? 3.6 : this.kind === 'midboss' ? 2.9 : 1.85) * 1;
  }

  /* 진행 중인 공격 액션 정지 (8클립/4클립 공용) */
  _stopAtk() {
    if (this.atk) this.atk.setEffectiveWeight(0);
    if (this.actions.attack) this.actions.attack.setEffectiveWeight(0);
    if (this.actions.charge && this.actions.charge !== this.actions.idle) this.actions.charge.setEffectiveWeight(0);
  }

  /* ── damage ────────────────────────────────────────────────────── */
  takeDamage(dmg, opts = {}, fromPos) {
    if (!this.alive) return 0;
    this.hp -= dmg;
    this.hitFlash = 0.14;
    this.lastDamageAt = this.game.time;
    if (!this.aggro) this.aggro = true;
    // poise
    this.poise -= (opts.poise || 10);
    this.poiseTimer = 2.2;
    this.game.ui.popDamage(dmg);

    if (this.hp <= 0) { this.die(); return dmg; }

    if (this.poise <= 0 && this.state !== 'roar') {
      this.poise = this.maxPoise;
      this.enterStagger();
    } else if (this.kind === 'mob' && (opts.heavy || dmg > this.maxHp * 0.2)) {
      // light stagger for mobs
      if (this.state !== 'stagger') this.enterStagger(0.5);
    }
    return dmg;
  }

  enterStagger(dur) {
    this.state = 'stagger';
    this.stateT = 0;
    this.staggerT = dur || (this.kind === 'mob' ? 0.85 : 1.9);
    this.pattern = null;
    this.riposteUntil = 0;
    this._stopAtk();
    if (this.actions.hit) {
      this.actions.hit.reset();
      this.actions.hit.setEffectiveTimeScale(1);
      this.actions.hit.setEffectiveWeight(1);
      this.actions.hit.play();
      this.staggerT = Math.max(this.staggerT, this.actions.hit.getClip().duration + 0.15);
    }
    this.game.audio.play('bossStagger', { vol: this.kind === 'mob' ? 0.3 : 0.7, rate: 1.05 });
    if (this.teleObj) { this.teleObj.life = 0; this.teleObj = null; }
  }

  die() {
    this.alive = false;
    this.state = 'dead';
    this.deathT = 0;
    this._stopAtk();
    if (this.actions.death) {
      this.actions.death.reset();
      this.actions.death.setEffectiveTimeScale(this.phase === 2 ? 0.9 : 1);
      this.actions.death.setEffectiveWeight(1);
      this.actions.death.play();
    }
    this.game.audio.play(this.kind === 'mob' ? 'bossDeath' : 'bossDeath',
      { vol: 0.85, rate: this.kind === 'mob' ? 1.25 : 0.85 });
    this.game.vfx.souls(this.pos.clone().setY(this.pos.y + 1.2), 0xc9a961, this.kind === 'mob' ? 20 : 40);
    if (this.teleObj) { this.teleObj.life = 0; this.teleObj = null; }
    this.game.onEnemyDeath(this);
  }

  /* ── update ────────────────────────────────────────────────────── */
  update(dt, player) {
    if (!this.model) return;
    this.stateT += dt;
    this.hitFlash = Math.max(0, this.hitFlash - dt);
    this.poiseTimer -= dt;
    if (this.poiseTimer <= 0 && this.poise < this.maxPoise) {
      this.poise = Math.min(this.maxPoise, this.poise + (this.kind === 'mob' ? 12 : 9) * dt);
    }

    // hit flash
    const f = this.hitFlash / 0.14;
    for (let i = 0; i < this.matList.length; i++) {
      const m = this.matList[i];
      if (!m.emissive) continue;
      if (f > 0) {
        m.emissive.setRGB(0.9 * f, 0.55 * f, 0.42 * f);
      } else {
        m.emissive.copy(this.baseEmissive[i]);
      }
    }

    if (this.state === 'dead') { this.updateDeath(dt); return; }

    const d = _a.copy(player.pos).sub(this.pos);
    const dist = Math.hypot(d.x, d.z);
    this.distToPlayer = dist;

    const aggroRange = this.kind === 'mob' ? 15 : 26;
    if (!this.aggro && dist < aggroRange && !player.dead) {
      this.aggro = true;
      this.game.audio.play('warn', { vol: this.kind === 'mob' ? 0.25 : 0.55 });
    }
    if (player.dead) this.aggro = false;

    // phase 2
    if (this.kind !== 'mob' && this.phase === 1 && this.hp <= this.maxHp * 0.5 && this.state !== 'roar') {
      this.startRoar();
      return;
    }

    switch (this.state) {
      case 'idle': this.updateIdle(dt, player, dist); break;
      case 'chase': this.updateChase(dt, player, dist); break;
      case 'windup': this.updateWindup(dt, player, dist); break;
      case 'active': this.updateActive(dt, player, dist); break;
      case 'recover': this.updateRecover(dt, player, dist); break;
      case 'stagger':
        if (this.stateT >= this.staggerT) {
          if (this.gate && this.actions.hit) this.actions.hit.fadeOut(0.14);
          this.pattern = null;
          this.state = 'chase'; this.stateT = 0; this.cooldown = 0.35;
        }
        break;
      case 'roar': this.updateRoar(dt, player); break;
    }

    // face player
    if (this.state !== 'dead' && this.state !== 'stagger' && this.aggro && dist < 30) {
      const tx = Math.atan2(d.x, d.z);
      let dy = tx - this.yaw;
      while (dy > Math.PI) dy -= Math.PI * 2;
      while (dy < -Math.PI) dy += Math.PI * 2;
      const rate = (this.state === 'windup') ? 1.6 : (this.state === 'active' ? 0.2 : 3.2);
      this.yaw += dy * Math.min(1, rate * dt);
    }

    // gravity / ground
    const gy = this.game.world.ground(this.pos.x, this.pos.z, this.pos.y + 1.5);
    this.pos.y += (gy - this.pos.y) * Math.min(1, 12 * dt);
    this.root.position.copy(this.pos);
    this.root.rotation.y = this.yaw;

    // anim blend
    const spd = Math.hypot(this.vel.x, this.vel.z);
    const w = Math.min(1, spd / Math.max(0.8, this.speed));
    const A = this.actions;
    const attacking = this.state === 'windup' || this.state === 'active';
    const baseW = attacking ? 0.0 : 1.0;
    const runMix = A.run ? Math.max(0, Math.min(1, (spd - 1.6) / 1.4)) : 0;
    A.idle.setEffectiveWeight((1 - w) * baseW);
    A.walk.setEffectiveWeight(w * baseW * (1 - runMix));
    A.walk.setEffectiveTimeScale(Math.max(0.6, Math.min(1.9, spd / 1.5)));
    if (A.run) {
      A.run.setEffectiveWeight(w * baseW * runMix);
      A.run.setEffectiveTimeScale(Math.max(0.8, Math.min(1.8, spd / 2.6)));
    }
    if (this.state === 'stagger') {
      A.idle.setEffectiveWeight(1 - w); A.walk.setEffectiveWeight(w);
    }
    this.mixer.update(dt);

    /* 전투 대기 자세 — A포즈로 벌어진 어깨를 내리고 팔꿈치를 굽힌다.
       믹서가 본 쿼터니언을 덮어쓴 뒤에 가산 회전을 얹어야 매 프레임 유지된다. */
    if (this.style) {
      const tw = this.state === 'roar' ? 0.25 : (this.state === 'stagger' ? 0.55 : 1);
      this.stanceW += (tw - this.stanceW) * Math.min(1, 5 * dt);
      applyBossStance(this.bones, this.def.file, this.stanceW);
    }

    // 치명타 기회 표시
    if (this.riposteUntil && this.game.time < this.riposteUntil && this.state === 'stagger') {
      this.glow.visible = true;
      this.glow.material.color.setHex(0xffd27a);
      this.glow.material.opacity = 0.55 + 0.35 * Math.sin(this.game.time * 14);
      this.glow.scale.setScalar(2.6);
      const chest = this.bones['chest'] || this.bones['hips'];
      if (chest) { _b.setFromMatrixPosition(chest.matrixWorld); this.glow.position.copy(this.root.worldToLocal(_b)); }
    } else if (this.state === 'stagger') {
      this.glow.visible = false;
    }

    // windup glow follow
    if (this.glow.visible) {
      const hand = this.bones['hand.L'] || this.bones['chest'];
      if (hand) {
        _b.setFromMatrixPosition(hand.matrixWorld);
        this.glow.position.copy(this.root.worldToLocal(_b));
      }
    }
  }

  updateIdle(dt, player, dist) {
    this.vel.multiplyScalar(1 - Math.min(1, 6 * dt));
    this.cooldown -= dt;
    if (this.aggro) { this.state = 'chase'; this.stateT = 0; }
  }

  updateChase(dt, player, dist) {
    this.cooldown -= dt;
    const stopRange = this.kind === 'mob' ? 2.4 : 3.6;
    if (dist > stopRange) {
      _b.set(player.pos.x - this.pos.x, 0, player.pos.z - this.pos.z).normalize();
      const sp = this.speed * (this.phase === 2 ? 1.22 : 1);
      this.vel.x += (_b.x * sp - this.vel.x) * Math.min(1, 8 * dt);
      this.vel.z += (_b.z * sp - this.vel.z) * Math.min(1, 8 * dt);
      this.moveAndCollide(dt);
    } else {
      this.vel.multiplyScalar(1 - Math.min(1, 10 * dt));
      if (this.cooldown <= 0) this.pickPattern(dist);
    }
    if (dist > 34) { this.aggro = false; this.state = 'idle'; }
  }

  moveAndCollide(dt) {
    const w = this.game.world;
    const p = this.pos;
    const nx = p.x + this.vel.x * dt, nz = p.z + this.vel.z * dt;
    if (!w.isBlocked(nx, nz, p.y) && w.ground(nx, nz, p.y) - p.y < 0.8) { p.x = nx; p.z = nz; }
    else {
      if (!w.isBlocked(nx, p.z, p.y)) p.x = nx;
      else if (!w.isBlocked(p.x, nz, p.y)) p.z = nz;
      else { this.vel.x *= -0.2; this.vel.z *= -0.2; }
    }
    const b = w.bounds;
    p.x = Math.max(b.minX + 2, Math.min(b.maxX - 2, p.x));
    p.z = Math.max(b.minZ + 2, Math.min(b.maxZ - 2, p.z));
  }

  pickPattern(dist) {
    const boss = this.kind !== 'mob';
    let p;
    if (!boss) {
      p = PATTERNS.mobSlash;
    } else if (this.gate) {
      /* 성문 수문장: 큰 선딜 방패 강타 · 방패 돌진 · 지면 강타 */
      const pool = dist > 7
        ? ['gateCharge', 'gateCharge', 'gateSlam']
        : ['gateBash', 'gateBash', 'gateSlam', 'gateCharge'];
      if (this.phase === 2) pool.push('gateBash', 'gateCharge');
      p = GATE_PATTERNS[pool[(Math.random() * pool.length) | 0]];
    } else {
      const pool = dist > 6
        ? ['bossCharge', 'bossCharge', 'bossSlam']
        : ['bossSweep', 'bossSlam', 'bossCombo', 'bossSweep', 'bossSlam'];
      if (this.kind === 'boss') {
        pool.push('bossSpikes');
        if (this.phase === 2) pool.push('bossSpikes', 'bossCombo');
      }
      const r = pool[(Math.random() * pool.length) | 0];
      p = PATTERNS[r];
    }
    this.startPattern(p, dist);
  }

  startPattern(p, dist) {
    this.pattern = p;
    this.state = 'windup';
    this.stateT = 0;
    this.patternHit = false;
    this.chainLeft = p.chain ? (p.chain - 1) : 0;
    const spd = this.phase === 2 ? 1.25 : 1;
    if (this.gate) {
      /* 클립 길이를 패턴 전체 길이에 맞춰 재생 → 클립의 타격 프레임과 판정이 일치 */
      const actName = p.clip || 'heavy';
      const act = this.actions[actName] || this.actions.heavy;
      this.atk = act;
      const clipDur = (act && act.getClip) ? act.getClip().duration : 1.2;
      const total = p.windup + p.active + p.recover;
      this.animSpeed = Math.max(0.6, Math.min(1.6, (clipDur / total) * spd));
      for (const k of ['heavy', 'slam', 'charge']) {
        const a = this.actions[k];
        if (a && a !== this.actions.idle && a !== act) a.setEffectiveWeight(0);
      }
      act.reset();
      act.setEffectiveTimeScale(this.animSpeed);
      act.setEffectiveWeight(1);
      act.play();
      if (p.clip === 'charge') act.setLoop(THREE.LoopRepeat, Infinity);
    } else {
      this.atk = this.actions.attack;
      this.animSpeed = (p.windup + p.active + p.recover) / ((this.clips.attack ? this.clips.attack.duration : 1.3)) * spd;
      this.animSpeed = Math.max(0.55, Math.min(2.2, this.animSpeed));
      this.actions.attack.reset();
      this.actions.attack.setEffectiveTimeScale(this.animSpeed);
      this.actions.attack.setEffectiveWeight(1);
      this.actions.attack.play();
    }

    // telegraph
    if (p.tele) {
      const tp = _c.copy(this.pos);
      tp.y = this.game.world.ground(tp.x, tp.z, tp.y + 1);
      if (p.aoe) {
        tp.x += Math.sin(this.yaw) * 0.01;
      } else {
        tp.x += Math.sin(this.yaw) * p.range * 0.42;
        tp.z += Math.cos(this.yaw) * p.range * 0.42;
      }
      this.teleObj = this.game.vfx.telegraph(tp, p.tele, p.windup, this.kind === 'mob' ? 0xff5522 : 0xff3a18);
    }
    this.glow.visible = true;
    this.glow.material.opacity = 0.15;
    if (this.kind !== 'mob') {
      this.game.audio.play('charge', { vol: 0.3, rate: this.kind === 'boss' ? 0.7 : 0.85 });
    }
  }

  updateWindup(dt, player, dist) {
    const p = this.pattern, t = this.stateT;
    this.vel.multiplyScalar(1 - Math.min(1, 9 * dt));
    // wind up glow pulse
    const k = Math.min(1, t / p.windup);
    this.glow.material.opacity = 0.2 + k * 0.85;
    this.glow.scale.setScalar(1 + k * 2.2);
    // slight step toward player for melee
    if (!p.aoe && dist > p.range * 0.8 && !p.spikes) {
      _b.set(player.pos.x - this.pos.x, 0, player.pos.z - this.pos.z).normalize();
      this.vel.x += _b.x * 3.2 * dt; this.vel.z += _b.z * 3.2 * dt;
      this.moveAndCollide(dt);
      this.vel.multiplyScalar(1 - Math.min(1, 5 * dt));
    }
    if (t >= p.windup) {
      this.state = 'active';
      this.stateT = 0;
      this.executeHit(player, p);
      if (this.teleObj) { this.teleObj.life = 0; this.teleObj = null; }
      this.glow.material.opacity = 0;
      this.glow.visible = false;
      // dash
      if (p.dash) {
        _b.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
        this.vel.x = _b.x * 15; this.vel.z = _b.z * 15;
      }
    }
  }

  updateActive(dt, player, dist) {
    const p = this.pattern;
    if (p.dash) {
      this.moveAndCollide(dt);
      const f = Math.min(1, 3.4 * dt);
      this.vel.x -= this.vel.x * f; this.vel.z -= this.vel.z * f;
      if (this.stateT > 0.1 && !this.patternHit) {
        if (dist < p.range) {
          this.patternHit = true;
          this.hitPlayer(p, player);
        }
      }
    } else {
      this.vel.multiplyScalar(1 - Math.min(1, 8 * dt));
    }
    if (this.stateT >= p.active) {
      this.state = 'recover';
      this.stateT = 0;
    }
  }

  updateRecover(dt, player, dist) {
    const p = this.pattern;
    if (!p) { this.state = 'chase'; this.stateT = 0; return; }
    this.vel.multiplyScalar(1 - Math.min(1, 8 * dt));
    if (this.stateT >= p.recover) {
      this._stopAtk();
      if (this.chainLeft > 0) {
        this.chainLeft--;
        const chainP = Object.assign({}, p, { windup: 0.34, recover: p.recover * 0.8, chain: 0 });
        // second hit comes slightly off-beat
        this.startPattern(chainP, dist);
        this.state = 'windup';
        this.stateT = -0.18;   // 엇박
        return;
      }
      this.state = 'chase';
      this.stateT = 0;
      const base = this.kind === 'mob' ? 1.1 : 0.9;
      this.cooldown = (this.phase === 2 ? base * 0.5 : base) + Math.random() * 0.7;
    }
  }

  executeHit(player, p) {
    const d = Math.hypot(player.pos.x - this.pos.x, player.pos.z - this.pos.z);
    if (p.spikes) {
      this.spawnSpikes(player);
      return;
    }
    if (p.aoe) {
      // ground slam: AOE around impact point
      const ix = this.pos.x + Math.sin(this.yaw) * 1.6;
      const iz = this.pos.z + Math.cos(this.yaw) * 1.6;
      const gy = this.game.world.ground(ix, iz, this.pos.y + 1);
      _c.set(ix, gy + 0.1, iz);
      this.game.vfx.ring(_c, 0.6, p.aoe * 1.15, 0.55, 0xffa860, 0.95);
      this.game.vfx.dustBurst(_c, 26, 2.4, 0.42);
      this.game.vfx.spark(_c, null, 0xffa050, 22, 1.6);
      this.game.cameraRig.shake(this.kind === 'boss' ? 1.0 : 0.7, 0.45);
      this.game.audio.play('slam', { vol: 0.9, rate: this.kind === 'boss' ? 0.8 : 0.95 });
      this.game.hitstop(0.05);
      const dd = Math.hypot(player.pos.x - ix, player.pos.z - iz);
      if (dd < p.aoe && Math.abs(player.pos.y - gy) < 3) {
        this.hitPlayer(p, player);
      }
      return;
    }
    // arc check
    _b.set(player.pos.x - this.pos.x, 0, player.pos.z - this.pos.z);
    const dist = _b.length();
    _b.normalize();
    const fwd = _c.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const dot = fwd.dot(_b);
    const ang = Math.acos(Math.max(-1, Math.min(1, dot)));
    if (dist < p.range + 0.9 && ang < p.arc * 0.5 + 0.5) {
      this.hitPlayer(p, player);
    }
    // swing whoosh
    this.game.audio.play(this.kind === 'mob' ? 'slash' : 'slashHeavy',
      { vol: this.kind === 'mob' ? 0.4 : 0.7, rate: 0.7, pan: 0 });
  }

  hitPlayer(p, player) {
    const dmg = Math.round(this.dmg * (p.dmg || 1) * (this.phase === 2 ? 1.12 : 1));
    const from = _c.copy(this.pos);
    // ── 패링 판정 (근접 공격만, 정면)
    if (!p.aoe && !p.spikes && player.isParryActive()) {
      _b.set(this.pos.x - player.pos.x, 0, this.pos.z - player.pos.z).normalize();
      const facing = Math.sin(player.yaw) * _b.x + Math.cos(player.yaw) * _b.z;
      if (facing > -0.15) {
        player.onParry(this);
        this.patternHit = true;
        this._stopAtk();
        return;
      }
    }
    player.takeDamage(dmg, from, { heavy: (p.dmg || 1) > 1.1 });
    this.game.audio.play('hitHeavy', { vol: 0.55, rate: 0.85 });
    this.game.vfx.blood(player.pos.clone().setY(player.pos.y + 1.1), null, 10);
  }

  spawnSpikes(player) {
    const n = 3;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2 + Math.random();
      const r = i === 0 ? 0 : 2.4 + Math.random() * 1.4;
      const x = player.pos.x + Math.cos(a) * r;
      const z = player.pos.z + Math.sin(a) * r;
      const gy = this.game.world.ground(x, z, this.pos.y + 1);
      const pos = new THREE.Vector3(x, gy, z);
      const delay = 0.28 * i;
      this.game.schedule(delay, () => {
        this.game.vfx.ring(pos, 0.4, 2.2, 0.42, 0x9fe8ff, 0.9);
        this.game.vfx.spark(pos.clone().setY(gy + 0.4), null, 0xaee6ff, 18, 1.3);
        this.game.vfx.dustBurst(pos, 10, 1.4, 0.4);
        this.game.audio.play('shard', { vol: 0.5, rate: 1.1 });
        const dd = Math.hypot(player.pos.x - x, player.pos.z - z);
        if (dd < 1.9) player.takeDamage(Math.round(this.dmg * 0.9), pos, { heavy: true });
      });
    }
    this.game.audio.play('shatter', { vol: 0.55, rate: 0.85 });
  }

  startRoar() {
    this.state = 'roar';
    this.stateT = 0;
    this.phase = 2;
    this._stopAtk();
    this.actions.roar.reset();
    this.actions.roar.setEffectiveWeight(1);
    this.actions.roar.setEffectiveTimeScale(1);
    this.actions.roar.play();
    this.game.audio.play('roar', { vol: 1.0, rate: this.kind === 'boss' ? 0.8 : 0.95 });
    this.game.audio.setMusic('boss');
    this.game.cameraRig.shake(0.9, 1.1);
    const p = this.pos.clone().setY(this.game.world.ground(this.pos.x, this.pos.z, this.pos.y + 1) + 0.1);
    this.game.vfx.ring(p, 0.8, 16, 1.0, 0xff6a30, 0.85);
    this.game.vfx.dustBurst(p, 30, 3, 0.4);
    if (this.teleObj) { this.teleObj.life = 0; this.teleObj = null; }
    this.game.ui.bossPhase();
    if (this.kind !== 'mob' && this.game.bossCinematic) this.game.bossCinematic(this);
  }

  updateRoar(dt, player) {
    this.vel.multiplyScalar(1 - Math.min(1, 6 * dt));
    if (this.stateT > 1.5) {
      this.actions.roar.setEffectiveWeight(0);
      this.state = 'chase';
      this.stateT = 0;
      this.cooldown = 0.25;
    }
  }

  updateDeath(dt) {
    this.deathT += dt;
    if (this.actions.death) {
      // 사망 클립(무릎 → 붕괴) 재생 후 서서히 사라진다
      if (this.deathT < 1.7) {
        this.mixer.update(dt);
        this.root.position.copy(this.pos);
        this.root.rotation.y = this.yaw;
        return;
      }
      const f = Math.min(1, (this.deathT - 1.7) / 1.3);
      for (const m of this.matList) {
        m.transparent = true;
        m.opacity = 1 - f;
        m.depthWrite = f < 0.5;
      }
      this.root.position.y = this.pos.y - f * 0.4;
      this.mixer.update(dt * 0.4);
      if (f >= 1) { this.root.visible = false; this.removed = true; }
      return;
    }
    const k = Math.min(1, this.deathT / 1.1);
    const s = this.scale;
    this.model.rotation.x = -k * Math.PI * 0.48;
    this.model.position.y = (this.norm ? this.norm.baseY : 0) - k * 0.9 * s;
    if (this.deathT > 1.6) {
      const f = Math.min(1, (this.deathT - 1.6) / 1.4);
      for (const m of this.matList) {
        m.transparent = true;
        m.opacity = 1 - f;
        m.depthWrite = f < 0.5;
      }
      this.root.position.y = -f * 0.5;
      if (f >= 1) { this.root.visible = false; this.removed = true; }
    }
    this.mixer.update(dt);
  }

  dispose() {
    this.game.scene.remove(this.root);
    this.root.traverse(o => {
      if (o.isMesh) { o.geometry.dispose(); if (o.material) o.material.dispose(); }
    });
  }
}
