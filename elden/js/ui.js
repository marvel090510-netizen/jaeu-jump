/* ══════════════════════════════════════════════════════════════════
   ui.js — 엘든링풍 HUD / 배너 / 보스바 / 락온 · 적 체력
   ══════════════════════════════════════════════════════════════════ */
import * as THREE from 'three';

const _p = new THREE.Vector3();

export class UI {
  constructor() {
    const $ = id => document.getElementById(id);
    this.el = {
      hud: $('hud'), hpFill: $('hp-fill'), hpLag: $('hp-lag'), stFill: $('st-fill'), fpFill: $('fp-fill'),
      gm: $('grace-menu'), gmName: $('gm-grace-name'), gmRunes: $('gm-runes'), gmRows: $('gm-rows'), gmList: $('gm-list'),
      cine: $('cine'), cineSub: $('cine-sub'), cineName: $('cine-name'),
      portrait: $('portrait'), ptClose: $('pt-close'),
      flask: $('flask'), flaskCount: $('flask-count'), runes: $('rune-count'),
      boss: $('bossbar'), bossName: $('boss-name'), bossFill: $('boss-fill'), bossLag: $('boss-lag'),
      bossPhase: document.querySelector('.boss-phase'),
      banner: $('banner'), bannerText: $('banner-text'), bannerSub: $('banner-sub'),
      toast: $('toast'), lock: $('lockon'), enemyHp: $('enemy-hp'), objective: $('objective'),
      objSub: $('obj-sub'), objTitle: document.querySelector('.obj-title'),
      death: $('death'), pause: $('pause'), hurt: $('hurt-flash'), heal: $('heal-flash'),
      keybar: $('keybar'), touch: $('touch'), load: $('loading'), loadFill: $('load-fill'), loadPct: $('load-pct'),
      loadSub: $('load-sub'), title: $('title-screen'),
      inventory: $('inventory'), invSub: $('inv-sub'), invWeapons: $('inv-weapons'), invItems: $('inv-items'),
      hudWeapon: $('hud-weapon'), hudEnchant: $('hud-enchant'), hudGuard: $('hud-guard'),
      killFlash: $('kill-flash')
    };
    this.enemyBar = this.el.enemyHp;
    this.enemyBarInner = document.createElement('i');
    this.enemyBar.appendChild(this.enemyBarInner);
    this.enemyName = document.createElement('span');
    this.enemyName.className = 'nm';
    this.enemyBar.appendChild(this.enemyName);
    this.bossState = { active: false, ratio: 1, lag: 1, dmgT: 0 };
    this.bannerTimer = null;
    this.toastTimer = null;
    this.dmgEls = [];
    this.bossDmgEl = document.createElement('div');
    this.bossDmgEl.style.cssText = 'position:absolute;right:-6px;top:-18px;font-family:var(--serif);font-size:12px;color:#e8cf9a;opacity:0;transition:opacity .5s, transform .5s;text-shadow:0 1px 4px #000';
    this.el.boss.style.position = 'absolute';
    this.el.boss.appendChild(this.bossDmgEl);
  }

  showHUD(on) { this.el.hud.classList.toggle('hidden', !on); }

  updateFp(fp, maxFp) {
    this.el.fpFill.style.transform = 'scaleX(' + Math.max(0, Math.min(1, fp / maxFp)) + ')';
  }

  portrait(on) { this.el.portrait.classList.toggle('hidden', !on); }

  cine(show, name, sub) {
    const c = this.el.cine;
    if (show) {
      this.el.cineName.textContent = name || '';
      this.el.cineSub.textContent = sub || '';
      c.classList.remove('hidden');
      requestAnimationFrame(() => c.classList.add('on'));
    } else {
      c.classList.remove('on');
      setTimeout(() => c.classList.add('hidden'), 700);
    }
  }

  graceMenu(show, data) {
    const g = this.el.gm;
    if (!show) { g.classList.add('hidden'); return; }
    g.classList.remove('hidden');
    this.el.gmName.textContent = data.graceName || '축복';
    this.el.gmRunes.textContent = data.runes;
    this.el.gmRows.innerHTML = '';
    data.stats.forEach(st => {
      const row = document.createElement('div');
      row.className = 'gm-row' + (data.runes >= st.cost ? '' : ' dis');
      row.innerHTML = `<span class="nm">${st.name}<span class="gm-stat-add">${st.desc}</span></span>
        <span class="lv">${st.level}</span><span class="cost ${data.runes >= st.cost ? 'ok' : ''}">${st.cost}</span><span class="plus">+</span>`;
      row.addEventListener('click', () => { if (data.runes >= st.cost) data.onLevel(st.key); });
      this.el.gmRows.appendChild(row);
    });
    this.el.gmList.innerHTML = '';
    data.graces.forEach(gr => {
      const it = document.createElement('div');
      it.className = 'gm-item' + (gr.here ? ' here' : '');
      it.textContent = gr.name + (gr.here ? ' · 현재 위치' : '');
      if (!gr.here) it.addEventListener('click', () => data.onTravel(gr));
      this.el.gmList.appendChild(it);
    });
  }

  setVitals(hp, maxHp, st, maxSt) {
    const hr = Math.max(0, hp / maxHp);
    const sr = Math.max(0, st / maxSt);
    this.el.hpFill.style.transform = 'scaleX(' + hr + ')';
    this.el.hpLag.style.transform = 'scaleX(' + hr + ')';
    this.el.stFill.style.transform = 'scaleX(' + sr + ')';
  }

  updateFlask(n) {
    this.el.flaskCount.textContent = n;
    this.el.flask.classList.toggle('empty', n <= 0);
  }

  setRunes(n) { this.el.runes.textContent = n; }

  hpFlash(heal) {
    const e = heal ? this.el.heal : this.el.hurt;
    e.style.opacity = heal ? '1' : '0.95';
    setTimeout(() => { e.style.opacity = '0'; }, heal ? 220 : 130);
  }

  /* ── boss bar ──────────────────────────────────────────────────── */
  bossShow(name, ratio) {
    this.el.bossName.textContent = name;
    this.bossState.active = true;
    this.bossState.ratio = ratio; this.bossState.lag = ratio;
    this.el.bossFill.style.transform = 'scaleX(' + ratio + ')';
    this.el.bossLag.style.transform = 'scaleX(' + ratio + ')';
    this.el.boss.classList.remove('hidden');
    this.el.boss.style.opacity = '0';
    this.el.bossPhase.classList.remove('on');
    requestAnimationFrame(() => { this.el.boss.style.transition = 'opacity 1.1s';	this.el.boss.style.opacity = '1'; });
  }
  bossSet(ratio) {
    if (ratio < this.bossState.ratio) {
      this.bossState.lag = this.bossState.ratio;
      setTimeout(() => {
        if (!this.bossState.active) return;
        this.el.bossLag.style.transform = 'scaleX(' + Math.max(0, ratio) + ')';
      }, 260);
    }
    this.bossState.ratio = ratio;
    this.el.bossFill.style.transform = 'scaleX(' + Math.max(0, ratio) + ')';
  }
  bossPhase() {
    this.el.bossPhase.textContent = 'PHASE II';
    this.el.bossPhase.classList.add('on');
  }
  bossHide() {
    this.bossState.active = false;
    this.el.boss.style.transition = 'opacity 1.2s';
    this.el.boss.style.opacity = '0';
    setTimeout(() => this.el.boss.classList.add('hidden'), 1300);
  }
  popDamage(n) {
    this.bossDmgEl.textContent = '-' + Math.round(n);
    this.bossDmgEl.style.opacity = '1';
    this.bossDmgEl.style.transform = 'translateY(0)';
    clearTimeout(this._dmgT);
    this._dmgT = setTimeout(() => {
      this.bossDmgEl.style.opacity = '0';
      this.bossDmgEl.style.transform = 'translateY(-8px)';
    }, 700);
  }

  /* ── banners ───────────────────────────────────────────────────── */
  banner(text, sub, kind = '', dur = 3000) {
    const b = this.el.banner;
    this.el.bannerText.textContent = text;
    this.el.bannerSub.textContent = sub || '';
    b.className = kind ? kind : '';
    b.classList.remove('hidden');
    requestAnimationFrame(() => b.classList.add('show'));
    clearTimeout(this.bannerTimer);
    this.bannerTimer = setTimeout(() => {
      b.classList.remove('show');
      setTimeout(() => b.classList.add('hidden'), 1000);
    }, dur);
  }

  toast(text, dur = 2200) {
    this.el.toast.textContent = text;
    this.el.toast.classList.remove('hidden');
    requestAnimationFrame(() => this.el.toast.classList.add('show'));
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => {
      this.el.toast.classList.remove('show');
      setTimeout(() => this.el.toast.classList.add('hidden'), 400);
    }, dur);
  }

  objective(sub) {
    if (sub) this.el.objSub.textContent = sub;
    this.el.objective.classList.add('show');
  }

  /* ── world-anchored widgets ────────────────────────────────────── */
  project(pos, camera, w, h) {
    _p.copy(pos).project(camera);
    if (_p.z > 1) return null;
    return { x: (_p.x * 0.5 + 0.5) * w, y: (-_p.y * 0.5 + 0.5) * h };
  }

  lockAt(pos, camera, on) {
    const w = window.innerWidth, h = window.innerHeight;
    if (!on) { this.el.lock.classList.remove('on'); return; }
    const s = this.project(pos, camera, w, h);
    if (!s) { this.el.lock.classList.remove('on'); return; }
    this.el.lock.classList.add('on');
    this.el.lock.style.transform = 'translate(' + s.x + 'px,' + s.y + 'px)';
  }

  enemyBarAt(pos, camera, ratio, name, on) {
    if (!on) { this.enemyBar.style.opacity = '0'; return; }
    const w = window.innerWidth, h = window.innerHeight;
    const s = this.project(pos, camera, w, h);
    if (!s) { this.enemyBar.style.opacity = '0'; return; }
    this.enemyBar.style.opacity = '1';
    this.enemyBar.style.transform = 'translate(' + s.x + 'px,' + s.y + 'px) translate(-50%,-50%)';
    this.enemyBarInner.style.transform = 'scaleX(' + Math.max(0, ratio) + ')';
    this.enemyName.textContent = name || '';
  }

  death(on) {
    this.el.death.classList.toggle('show', on);
    this.el.death.classList.toggle('hidden', false);
    if (on) {
      this.el.hud.style.transition = 'opacity .8s';
      this.el.hud.style.opacity = '0.25';
    } else {
      this.el.hud.style.opacity = '1';
      setTimeout(() => this.el.death.classList.add('hidden'), 400);
    }
  }

  pause(on) { this.el.pause.classList.toggle('hidden', !on); }

  loading(pct, sub) {
    this.el.load.classList.remove('hidden');
    this.el.loadFill.style.width = (pct * 100).toFixed(1) + '%';
    this.el.loadPct.textContent = Math.round(pct * 100) + '%';
    if (sub) this.el.loadSub.textContent = sub;
  }
  hideLoading() { this.el.load.classList.add('hidden'); }

  showKeybar(on) { this.el.keybar.classList.toggle('hidden', !on); }

  /* H 키 — 하단 키 안내를 접었다 펼친다 */
  toggleKeybar() {
    const k = this.el.keybar;
    if (!k) return;
    const hidden = k.classList.toggle('hidden');
    this.toast(hidden ? '키 안내 숨김 · H 로 다시 보기' : '키 안내 표시 · H 로 숨기기', 1400);
  }
  showTouch(on) { this.el.touch.classList.toggle('hidden', !on); }

  /* ── 장비 · 소지품 ────────────────────────────────────────────── */
  setWeapon(w) {
    if (!this.el.hudWeapon) return;
    this.el.hudWeapon.textContent = w.name;
  }

  setEnchant(e) {
    const el = this.el.hudEnchant;
    if (!el) return;
    if (!e) { el.classList.remove('on'); el.textContent = ''; return; }
    el.textContent = e.name + ' 인챈트';
    el.style.color = e.css;
    el.classList.add('on');
  }

  guardIndicator(on) {
    if (this.el.hudGuard) this.el.hudGuard.classList.toggle('on', !!on);
  }

  killFlash(on) {
    const el = this.el.killFlash;
    if (!el) return;
    el.classList.toggle('on', !!on);
    if (on) setTimeout(() => el.classList.remove('on'), 480);
  }

  inventory(show, data) {
    const el = this.el.inventory;
    if (!el) return;
    if (!show) { el.classList.add('hidden'); return; }
    el.classList.remove('hidden');
    this.el.invSub.textContent = data.sub || '';
    const box = this.el.invWeapons;
    box.innerHTML = '';
    data.weapons.forEach(w => {
      const it = document.createElement('div');
      it.className = 'inv-item' + (w.equipped ? ' on' : '');
      it.innerHTML = `<div class="ic">${w.icon || '†'}</div><div class="tx"><div class="nm">${w.name}${w.equipped ? '<span class="tag">장비 중</span>' : ''}</div><div class="ds">${w.desc}</div></div>`;
      it.addEventListener('click', () => data.onEquip(w.key));
      box.appendChild(it);
    });
    const items = this.el.invItems;
    items.innerHTML = '';
    if (!data.items.length) {
      const it = document.createElement('div');
      it.className = 'inv-item dis';
      it.innerHTML = '<div class="ic">·</div><div class="tx"><div class="nm">비어 있음</div><div class="ds">적을 쓰러뜨리거나 보물상자를 열어 얻는다.</div></div>';
      items.appendChild(it);
    }
    data.items.forEach(it => {
      const row = document.createElement('div');
      row.className = 'inv-item';
      row.innerHTML = `<div class="ic">${it.icon || '◇'}</div><div class="tx"><div class="nm">${it.name}</div><div class="ds">${it.desc}</div></div><div class="ct">×${it.count}</div>`;
      row.addEventListener('click', () => data.onUse(it.key));
      items.appendChild(row);
    });
  }
}
