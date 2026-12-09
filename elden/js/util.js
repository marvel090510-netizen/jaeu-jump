/* ══════════════════════════════════════════════════════════════════
   util.js — 모델 정규화 / 공용 수학
   ══════════════════════════════════════════════════════════════════ */
import * as THREE from 'three';

const _p = new THREE.Vector3();

/**
 * 스켈레톤 본의 실제 높이를 재서 목표 키로 스케일하고 발을 y=0에 맞춘다.
 * (원본 GLB는 원점이 골반 근처라 그대로 쓰면 땅에 반쯤 박힌다)
 */
export function normalizeModel(model, targetHeight) {
  model.updateMatrixWorld(true);
  let mn = 1e9, mx = -1e9, n = 0;
  model.traverse(o => {
    if (o.isBone) {
      o.getWorldPosition(_p);
      if (_p.y < mn) mn = _p.y;
      if (_p.y > mx) mx = _p.y;
      n++;
    }
  });
  if (n < 2 || !isFinite(mn) || mx - mn < 0.05) {
    // fallback: bounding box
    const box = new THREE.Box3().setFromObject(model);
    mn = box.min.y; mx = box.max.y;
    if (mx - mn < 0.05) { mn = 0; mx = 1.8; }
  }
  const h = mx - mn;
  const s = targetHeight / h;
  model.scale.setScalar(s);
  const baseY = -mn * s;
  model.position.y = baseY;
  // 머리 위 여유(투구·뿔) 약간
  return { scale: s, baseY, height: targetHeight, rawHeight: h };
}

/** 텍스처 필터링 보강: 밉맵 + 이방성 필터로 비스듬한 면의 번짐/계단을 줄인다 */
export function enhanceTextures(material, maxAniso = 8) {
  if (!material) return;
  const aniso = Math.min(8, maxAniso || 8);
  const tune = (t, srgb) => {
    if (!t) return;
    t.anisotropy = aniso;
    t.generateMipmaps = true;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.magFilter = THREE.LinearFilter;
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.needsUpdate = true;
  };
  tune(material.map, true);
  tune(material.emissiveMap, true);
  tune(material.normalMap, false);
  tune(material.roughnessMap, false);
  tune(material.metalnessMap, false);
  tune(material.aoMap, false);
  material.needsUpdate = true;
}
