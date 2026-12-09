/* ══════════════════════════════════════════════════════════════════
   restyle.js — 보스 2종의 재질·색감·전투 대기 자세 보정 (엘든링풍)

   · albedo 재조색 텍스처(restyled/*_albedo_ash.webp)로 갈아 끼운다.
     원본은 무지개빛 수정 / 타오르는 잿불이라, 저채도 흑철·잿빛·진홍·고대 금빛으로 눌렀다.
     (텍스처는 tools/restyle_tex.py 로 GLB 안의 albedo 를 재조색해 만든다)
   · 금속도·거칠기·환경반사·발광을 낮춰 묵직하게 만든다.
   · A포즈로 보이던 대기 자세는 본에 가산 회전(오프셋)을 얹어 어깨를 내리고
     팔꿈치를 굽힌 전투 자세로 바꾼다(애니메이션 위에 매 프레임 다시 적용).
   ══════════════════════════════════════════════════════════════════ */
import * as THREE from 'three';

const TEX_BASE = '../rpg-assets/rigged-3d/';
const TEX_VER = '?v=4';   // 재조색 텍스처를 갈 때마다 올려 캐시를 피한다

/* 보스별 재질/조명 톤 */
export const BOSS_STYLE = {
  'CrystalDemon_rigged.glb': {
    tex: 'restyled/crystal_albedo_ash.webp',
    color: 0xbdb8b0,          // 약간 잿빛으로 곱한다
    metalness: 0.3,
    roughness: 0.58,
    envMapIntensity: 0.9,
    emissive: 0x24100a,       // 낮게 깔리는 잿불
    emissiveIntensity: 0.32,
    glow: 0xff6a28
  },
  'ObsidianDemon_rigged.glb': {
    tex: 'restyled/obsidian_albedo_ash.webp',
    color: 0xc2bcb2,
    metalness: 0.35,
    roughness: 0.5,
    envMapIntensity: 0.85,
    emissive: 0x22100a,
    emissiveIntensity: 0.35,
    glow: 0xff7a33
  }
};

const texCache = new Map();
function loadAshTexture(file) {
  if (texCache.has(file)) return texCache.get(file);
  const t = new THREE.TextureLoader().load(TEX_BASE + file + TEX_VER, undefined, undefined, () => {});
  t.flipY = false;                       // glTF 규약과 동일
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.needsUpdate = true;
  texCache.set(file, t);
  return t;
}

/* ── 재질 보정 ───────────────────────────────────────────────────── */
export function restyleBossMaterials(model, file) {
  const st = BOSS_STYLE[file];
  if (!st) return null;
  const tex = loadAshTexture(st.tex);
  model.traverse(o => {
    if (!o.isMesh || !o.material) return;
    const m = o.material;
    if (m.map) m.map = tex;
    if (m.color) m.color.setHex(st.color);
    if ('metalness' in m) m.metalness = st.metalness;
    if ('roughness' in m) m.roughness = st.roughness;
    m.envMapIntensity = st.envMapIntensity;
    if (m.emissive) {
      m.emissive.setHex(st.emissive);
      m.emissiveIntensity = st.emissiveIntensity;
    }
    m.needsUpdate = true;
  });
  return st;
}

/* ── 전투 대기 자세(가산 회전) ─────────────────────────────────────
   원본 클립이 A포즈를 그대로 유지하므로, 어깨·상완·전완에 회전을 더해
   팔을 몸쪽으로 내리고 팔꿈치를 굽힌다. 매 프레임 믹서 뒤에 적용한다. */
const POSE = {
  'CrystalDemon_rigged.glb': {
    shoulder: [-0.08, 0, 0.14],
    upper: [-0.85, 0, 0.34],     // [x, y, z] 오일러(라디안) — 어깨를 몸쪽으로 내린다
    fore: [-0.35, 0, 0],         // 팔꿈치를 앞으로 굽힌다
    chest: [0.10, 0, 0],
    head: [0.05, 0, 0],
    wing: [0, 0, 0.10]
  },
  'ObsidianDemon_rigged.glb': {
    shoulder: [-0.06, 0, 0.12],
    upper: [-0.78, 0, 0.30],
    fore: [-0.32, 0, 0],
    chest: [0.08, 0, 0],
    head: [0.03, 0, 0],
    wing: [0, 0, 0.08]
  }
};

const _q = new THREE.Quaternion();
const _e = new THREE.Euler();

export function bossStance(file) { return POSE[file] || null; }

/* 한 본에 가산 회전을 적용한다. side = +1(왼쪽) / -1(오른쪽) */
export function applyBossStance(bones, file, weight = 1) {
  const p = POSE[file];
  if (!p || !bones) return;
  const w = weight;
  for (const side of [1, -1]) {
    const tag = side > 0 ? 'L' : 'R';
    const sh = bones['shoulder.' + tag], up = bones['upper_arm.' + tag], fo = bones['forearm.' + tag];
    if (sh) { _e.set(p.shoulder[0] * w, p.shoulder[1] * w * side, p.shoulder[2] * w * side); sh.quaternion.multiply(_q.setFromEuler(_e)); }
    if (up) { _e.set(p.upper[0] * w, p.upper[1] * w * side, p.upper[2] * w * side); up.quaternion.multiply(_q.setFromEuler(_e)); }
    if (fo) { _e.set(p.fore[0] * w, p.fore[1] * w, p.fore[2] * w * side); fo.quaternion.multiply(_q.setFromEuler(_e)); }
  }
  if (bones.chest) { _e.set(p.chest[0] * w, 0, 0); bones.chest.quaternion.multiply(_q.setFromEuler(_e)); }
  if (bones.head) { _e.set(p.head[0] * w, 0, 0); bones.head.quaternion.multiply(_q.setFromEuler(_e)); }
  for (const tag of ['L', 'R']) {
    const wb = bones['wing_base.' + tag];
    if (wb) { _e.set(0, 0, p.wing[2] * w * (tag === 'L' ? 1 : -1)); wb.quaternion.multiply(_q.setFromEuler(_e)); }
  }
}
