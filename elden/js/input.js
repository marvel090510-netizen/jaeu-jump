/* ══════════════════════════════════════════════════════════════════
   input.js — 키보드/마우스(Pointer Lock) + 모바일 가상 패드
   ══════════════════════════════════════════════════════════════════ */
export class Input {
  constructor(canvas, game) {
    this.canvas = canvas;
    this.game = game;
    this.keys = {};
    this.move = { x: 0, y: 0 };
    this.press = { light: false, heavy: false, roll: false, flask: false, lock: false, parry: false, ash: false, grace: false, inventory: false, mute: false, weapon1: false, weapon2: false, weapon3: false };
    this.hold = { guard: false };
    this.cam = { dx: 0, dy: 0, wheel: 0 };
    this.sprint = false;
    this.locked = false;
    this.isTouch = ('ontouchstart' in window) || navigator.maxTouchPoints > 1;
    this.noLock = /[?&]nolock/.test(location.search);
    this.dragging = false;
    this.lastMouse = { x: 0, y: 0 };
    this.stickId = null;
    this.camTouchId = null;
    this.stick = { x: 0, y: 0, active: false };
    this._bind();
  }

  _bind() {
    const c = this.canvas;
    addEventListener('keydown', e => {
      if (e.repeat) { if (e.code === 'Tab') e.preventDefault(); return; }
      const k = e.code;
      this.keys[k] = true;
      if (k === 'Space') { this.press.roll = true; e.preventDefault(); }
      if (k === 'KeyR') this.press.flask = true;
      if (k === 'KeyQ' || k === 'Tab') { this.press.lock = true; e.preventDefault(); }
      if (k === 'KeyE') this.press.ash = true;
      if (k === 'KeyF') this.press.parry = true;
      if (k === 'KeyG') this.press.grace = true;
      if (k === 'KeyC') this.hold.guard = true;
      if (k === 'KeyI') { if (this.game.state === 'menu') this.game.closePanels(); else this.press.inventory = true; }
      if (k === 'KeyM') this.press.mute = true;
      if (k === 'Digit1') this.press.weapon1 = true;
      if (k === 'Digit2') this.press.weapon2 = true;
      if (k === 'Digit3') this.press.weapon3 = true;
      if (k === 'ShiftLeft' || k === 'ShiftRight') this.sprint = true;
      if (k === 'Escape') { if (this.game.state === 'menu') this.game.closePanels(); else this.togglePauseGame(); }
      if (k === 'KeyP') this.game.debugToggle && this.game.debugToggle();
    });
    addEventListener('keyup', e => {
      this.keys[e.code] = false;
      if (e.code === 'KeyC') this.hold.guard = false;
      if (e.code === 'ShiftLeft' || e.code === 'ShiftRight') this.sprint = false;
    });
    addEventListener('blur', () => { this.keys = {}; this.sprint = false; this.stick.active = false; this.stick.x = this.stick.y = 0; this.hold.guard = false; });

    c.addEventListener('contextmenu', e => e.preventDefault());
    addEventListener('contextmenu', e => { if (this.game.state === 'play') e.preventDefault(); }, { passive: false });
    ['gesturestart', 'gesturechange', 'gestureend'].forEach(ev =>
      addEventListener(ev, e => e.preventDefault(), { passive: false }));
    addEventListener('dblclick', e => e.preventDefault(), { passive: false });
    document.addEventListener('touchmove', e => { if (e.touches.length > 1) e.preventDefault(); }, { passive: false });
    addEventListener('keydown', e => { if (e.code === 'Tab' || e.code === 'Space' || e.code.startsWith('Arrow')) e.preventDefault(); }, { passive: false });
    document.addEventListener('dragstart', e => e.preventDefault());
    c.addEventListener('mousedown', e => {
      if (this.game.state !== 'play') return;
      if (e.button === 0) {
        this.press.light = true;
        if (!this.locked && this.isTouch === false && !this.noLock) {
          try { c.requestPointerLock && c.requestPointerLock(); } catch (err) { /* 헤드리스/권한 거부 */ }
        }
      } else if (e.button === 2) {
        this.press.heavy = true;
      }
      this.dragging = true;
      this.lastMouse.x = e.clientX; this.lastMouse.y = e.clientY;
    });
    addEventListener('mouseup', e => { if (e.button === 0) this.dragging = false; });
    addEventListener('mousemove', e => {
      if (this.locked) {
        this.cam.dx += e.movementX || 0;
        this.cam.dy += e.movementY || 0;
      } else if (this.dragging && this.game.state === 'play') {
        this.cam.dx += e.clientX - this.lastMouse.x;
        this.cam.dy += e.clientY - this.lastMouse.y;
        this.lastMouse.x = e.clientX; this.lastMouse.y = e.clientY;
      }
    });
    document.addEventListener('pointerlockchange', () => {
      this.locked = document.pointerLockElement === c;
      this.game.onPointerLockChange(this.locked);
    });
    c.addEventListener('wheel', e => {
      this.cam.wheel += e.deltaY;
      e.preventDefault();
    }, { passive: false });

    /* touch */
    const stickZone = document.getElementById('stick-zone');
    const stickBase = document.getElementById('stick-base');
    const stickKnob = document.getElementById('stick-knob');
    if (stickZone) {
      stickZone.addEventListener('touchstart', e => {
        const t = e.changedTouches[0];
        this.stickId = t.identifier;
        this.stick.active = true;
        this._stickOrigin = { x: t.clientX, y: t.clientY };
        stickBase.classList.add('active');
        stickBase.style.left = (t.clientX - 59) + 'px';
        stickBase.style.bottom = (window.innerHeight - t.clientY - 59) + 'px';
        stickKnob.style.transform = 'translate(0,0)';
        e.preventDefault();
      }, { passive: false });
      stickZone.addEventListener('touchmove', e => {
        for (const t of e.changedTouches) {
          if (t.identifier !== this.stickId) continue;
          const dx = t.clientX - this._stickOrigin.x;
          const dy = t.clientY - this._stickOrigin.y;
          const R = 52;
          const l = Math.hypot(dx, dy);
          const cl = Math.min(1, l / R);
          const ang = Math.atan2(dy, dx);
          const kx = Math.cos(ang) * cl * R, ky = Math.sin(ang) * cl * R;
          stickKnob.style.transform = 'translate(' + kx + 'px,' + ky + 'px)';
          this.stick.x = cl * Math.cos(ang);
          this.stick.y = cl * Math.sin(ang);
        }
        e.preventDefault();
      }, { passive: false });
      const endStick = e => {
        for (const t of e.changedTouches) {
          if (t.identifier === this.stickId) {
            this.stickId = null; this.stick.active = false;
            this.stick.x = this.stick.y = 0;
            stickBase.classList.remove('active');
            stickKnob.style.transform = 'translate(0,0)';
            stickBase.style.left = ''; stickBase.style.bottom = '';
          }
        }
      };
      stickZone.addEventListener('touchend', endStick);
      stickZone.addEventListener('touchcancel', endStick);
    }

    // camera drag on right half
    c.addEventListener('touchstart', e => {
      for (const t of e.changedTouches) {
        if (this.camTouchId === null && t.clientX > window.innerWidth * 0.42 &&
          !t.target.closest || (t.target === c && this.camTouchId === null)) {
          this.camTouchId = t.identifier;
          this._camLast = { x: t.clientX, y: t.clientY };
        }
      }
    }, { passive: true });
    c.addEventListener('touchmove', e => {
      for (const t of e.changedTouches) {
        if (t.identifier !== this.camTouchId) continue;
        this.cam.dx += (t.clientX - this._camLast.x) * 1.35;
        this.cam.dy += (t.clientY - this._camLast.y) * 1.35;
        this._camLast.x = t.clientX; this._camLast.y = t.clientY;
      }
      e.preventDefault();
    }, { passive: false });
    const endCam = e => {
      for (const t of e.changedTouches) if (t.identifier === this.camTouchId) this.camTouchId = null;
    };
    c.addEventListener('touchend', endCam);
    c.addEventListener('touchcancel', endCam);

    // buttons
    document.querySelectorAll('.tbtn').forEach(btn => {
      const act = btn.dataset.act;
      const down = e => {
        btn.classList.add('hit');
        if (act === 'light') this.press.light = true;
        if (act === 'heavy') this.press.heavy = true;
        if (act === 'roll') this.press.roll = true;
        if (act === 'flask') this.press.flask = true;
        if (act === 'lock') this.press.lock = true;
        if (act === 'parry') this.press.parry = true;
        if (act === 'ash') this.press.ash = true;
        if (act === 'grace') this.press.grace = true;
        if (act === 'guard') this.hold.guard = true;
        if (act === 'bag') this.press.inventory = true;
        if (act === 'mute') this.press.mute = true;
        e.preventDefault(); e.stopPropagation();
      };
      const up = e => {
        btn.classList.remove('hit');
        if (act === 'guard') this.hold.guard = false;
        e.preventDefault(); e.stopPropagation();
      };
      btn.addEventListener('touchstart', down, { passive: false });
      btn.addEventListener('touchend', up, { passive: false });
      btn.addEventListener('mousedown', down);
      btn.addEventListener('mouseup', up);
    });
  }

  /* poll movement each frame */
  sample() {
    let mx = 0, my = 0;
    if (this.keys['KeyW'] || this.keys['ArrowUp']) my += 1;
    if (this.keys['KeyS'] || this.keys['ArrowDown']) my -= 1;
    if (this.keys['KeyA'] || this.keys['ArrowLeft']) mx -= 1;
    if (this.keys['KeyD'] || this.keys['ArrowRight']) mx += 1;
    if (this.stick.active && !mx && !my) { mx = this.stick.x; my = -this.stick.y; }
    this.move.x = mx; this.move.y = my;
    this.sprintKey = this.keys['ShiftLeft'] || this.keys['ShiftRight'];
    return this.move;
  }

  consumeCam() {
    const d = { dx: this.cam.dx, dy: this.cam.dy, wheel: this.cam.wheel };
    this.cam.dx = 0; this.cam.dy = 0; this.cam.wheel = 0;
    return d;
  }

  clearPress() {
    const p = this.press;
    p.light = p.heavy = p.roll = p.flask = p.lock = p.parry = p.ash = p.grace = false;
    p.inventory = p.mute = p.weapon1 = p.weapon2 = p.weapon3 = false;
  }

  togglePauseGame() { this.game.togglePause(); }
}
