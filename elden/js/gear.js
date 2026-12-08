/* ══════════════════════════════════════════════════════════════════
   gear.js — 무기 3종 · 인챈트 · 아이템 정의
   ══════════════════════════════════════════════════════════════════ */

/* 무기별 스탯/모션 차이
   dmg    : 기본 피해 배율
   spd    : 모션 재생 속도(높을수록 빠름)
   stam   : 스태미나 소모 배율
   range/arc : 약공격 사거리·판정각(rad, 반각)
   heavy*  : 강공격 사거리·판정각
   lunge  : 공격 시 전진 거리 */
export const WEAPONS = {
  straight: {
    key: 'straight', name: '방랑 기사 직검', en: 'STRAIGHT SWORD',
    dmg: 1.0, spd: 1.0, stam: 1.0,
    range: 2.75, arc: 1.25, heavyRange: 3.35, heavyArc: 1.50, lunge: 1.7,
    icon: '†', desc: '빠르고 정직한 한 손 검. 콤보가 가볍다.'
  },
  great: {
    key: 'great', name: '성채의 대검', en: 'GREAT SWORD',
    dmg: 1.42, spd: 0.80, stam: 1.40,
    range: 3.15, arc: 1.48, heavyRange: 3.85, heavyArc: 1.78, lunge: 2.15,
    icon: '⚔', desc: '느리지만 한 방이 갑주를 부순다.'
  },
  twin: {
    key: 'twin', name: '쌍곡검', en: 'TWIN BLADES',
    dmg: 0.72, spd: 1.32, stam: 0.72,
    range: 2.45, arc: 1.15, heavyRange: 2.95, heavyArc: 1.35, lunge: 1.95,
    icon: '⚔', desc: '짧고 잦은 연격. 스태미나 소모가 적다.'
  }
};

export const ENCHANTS = {
  fire: { key: 'fire', name: '화염', mul: 1.28, dur: 80, trail: 0xff8a3c, spark: 0xffb060, css: '#ff9a3c' },
  magic: { key: 'magic', name: '마력', mul: 1.34, dur: 80, trail: 0x9fd8ff, spark: 0xaee6ff, css: '#9fd8ff' }
};

export const ITEMS = {
  shard: { key: 'shard', name: '룬 조각', kind: 'rune', runes: 140, desc: '룬 140을 얻는다.' },
  ember: { key: 'ember', name: '재의 불씨', kind: 'flask', flasks: 2, desc: '에스트 성배를 2개 채운다.' },
  fire: { key: 'fire', name: '화염 인챈트', kind: 'enchant', el: 'fire', desc: '무기에 화염을 두른다 — 피해 +28%, 80초.' },
  magic: { key: 'magic', name: '마력 인챈트', kind: 'enchant', el: 'magic', desc: '무기에 마력을 두른다 — 피해 +34%, 80초.' },
  weaponGreat: { key: 'weaponGreat', name: '성채의 대검', kind: 'weapon', weapon: 'great', desc: '장비하면 대검을 쓴다.' },
  weaponTwin: { key: 'weaponTwin', name: '쌍곡검', kind: 'weapon', weapon: 'twin', desc: '장비하면 쌍곡검을 쓴다.' }
};

export const DROPS = {
  mob: ['shard', 'shard', 'ember'],
  midboss: ['weaponTwin', 'shard', 'ember']
};
