/* ══════════════════════════════════════════════════════════════════
   input.js — 키보드/마우스(Pointer Lock) + 모바일 가상 패드
   ══════════════════════════════════════════════════════════════════ */
export class Input {
  constructor(canvas, game) {
    this.canvas = canvas;
    this.game = game;
    this.keys = {};
    this.move = { x: 0, y: 0 };
    this.press = { light: false, heavy: false, roll: false, jump: false, flask: false, lock: false, parry: false, ash: false, grace: false, inventory: false, mute: false, help: false, weapon1: false, weapon2: false, weapon3: false, fpv: false };
    this.sprintHold = false;      // 구르기 버튼 길게 = 달리기
    this.rollHeld = false;
    this.stickMag = 0;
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
      if (k === 'KeyV') this.press.jump = true;
      if (k === 'KeyR') this.press.flask = true;
      if (k === 'KeyQ' || k === 'Tab') { this.press.lock = true; e.preventDefault(); }
      if (k === 'KeyE') this.press.ash = true;
      if (k === 'KeyF') this.press.parry = true;
      if (k === 'KeyG') this.press.grace = true;
      if (k === 'KeyC') this.hold.guard = true;
      if (k === 'KeyI') { if (this.game.state === 'menu') this.game.closePanels(); else this.press.inventory = true; }
      if (k === 'KeyT') this.press.fpv = true;
      if (k === 'KeyM') this.press.mute = true;
      if (k === 'KeyH') this.press.help = true;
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
    addEventListener('blur', () => { this.keys = {}; this.sprint = false; this.hold.guard = false; if (this._resetStick) this._resetStick(); });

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

    /* ── touch: 조이스틱 · 카메라 드래그 · 버튼 ───────────────────────
       포인터(손가락)마다 id 를 따로 추적해 조이스틱·시점·공격 버튼을 동시에 써도
       서로 좌표를 뺏지 않게 한다. */
    const stickZone = document.getElementById('stick-zone');
    const stickBase = document.getElementById('stick-base');
    const stickKnob = document.getElementById('stick-knob');
    const DEADZONE = 0.08;
    const STICK_SIZE = 118;

    if (stickZone && stickBase && stickKnob) {
      let stickPtr = null;
      let center = { x: 0, y: 0 };
      let radius = 34;

      /* 베이스를 손가락 위치에 놓고, 실제 사각형에서 중심·반경을 다시 잰다 */
      const placeBase = (cx, cy) => {
        const half = STICK_SIZE / 2;
        const left = Math.max(4, Math.min(window.innerWidth - STICK_SIZE - 4, cx - half));
        const bottom = Math.max(4, Math.min(window.innerHeight - STICK_SIZE - 4, window.innerHeight - cy - half));
        stickBase.style.left = left + 'px';
        stickBase.style.bottom = bottom + 'px';
        stickBase.style.top = 'auto';
      };

      const measure = () => {
        const br = stickBase.getBoundingClientRect();
        const kr = stickKnob.getBoundingClientRect();
        center = { x: br.left + br.width / 2, y: br.top + br.height / 2 };
        radius = Math.max(16, (br.width - Math.min(kr.width, br.width * 0.62)) / 2);
      };

      const reset = () => {
        this.stick.active = false;
        this.stick.x = 0; this.stick.y = 0;
        this.stickMag = 0;
        stickBase.classList.remove('active');
        stickKnob.style.transform = 'translate(0,0)';
        stickBase.style.left = '';
        stickBase.style.bottom = '';
        stickBase.style.top = '';
      };

      const begin = e => {
        if (stickPtr !== null) return;
        if (e.pointerType === 'mouse') return;         // 데스크톱 마우스는 키보드로 조작한다
        stickPtr = e.pointerId;
        placeBase(e.clientX, e.clientY);
        stickBase.classList.add('active');
        stickKnob.style.transform = 'translate(0,0)';
        measure();
        this.stick.active = true;
        this.stick.x = 0; this.stick.y = 0;
        try { stickZone.setPointerCapture(e.pointerId); } catch (err) { /* 구형 브라우저 */ }
        e.preventDefault();
      };

      const move = e => {
        if (e.pointerId !== stickPtr) return;
        const dx = e.clientX - center.x;
        const dy = e.clientY - center.y;
        const len = Math.hypot(dx, dy);
        const ux = len > 0.0001 ? dx / len : 0;
        const uy = len > 0.0001 ? dy / len : 0;
        const cl = Math.min(1, len / radius);
        stickKnob.style.transform = 'translate(' + (ux * cl * radius).toFixed(1) + 'px,' + (uy * cl * radius).toFixed(1) + 'px)';
        /* 데드존: 손가락이 살짝 흔들려도 캐릭터가 서성대지 않게 */
        const out = cl <= DEADZONE ? 0 : Math.min(1, (cl - DEADZONE) / (1 - DEADZONE));
        this.stick.x = ux * out;
        this.stick.y = uy * out;
        this.stickMag = cl;
        e.preventDefault();
      };

      const end = e => {
        if (e && e.pointerId !== stickPtr) return;
        stickPtr = null;
        reset();
        if (e) { try { stickZone.releasePointerCapture(e.pointerId); } catch (err) { /* 이미 해제됨 */ } }
      };

      stickZone.addEventListener('pointerdown', begin);
      stickZone.addEventListener('pointermove', move);
      stickZone.addEventListener('pointerup', end);
      stickZone.addEventListener('pointercancel', end);
      stickZone.addEventListener('lostpointercapture', end);
      this._resetStick = () => { stickPtr = null; reset(); };
    }

    /* 오른쪽 화면 드래그 = 시점 회전 (손가락 하나만) */
    c.addEventListener('pointerdown', e => {
      if (e.pointerType === 'mouse') return;
      if (this.camTouchId !== null) return;
      if (e.clientX < window.innerWidth * 0.40) return;
      this.camTouchId = e.pointerId;
      this._camLast = { x: e.clientX, y: e.clientY };
      try { c.setPointerCapture(e.pointerId); } catch (err) { /* 무시 */ }
    }, { passive: true });
    c.addEventListener('pointermove', e => {
      if (e.pointerId !== this.camTouchId) return;
      this.cam.dx += (e.clientX - this._camLast.x) * 2.05;
      this.cam.dy += (e.clientY - this._camLast.y) * 2.05;
      this._camLast.x = e.clientX; this._camLast.y = e.clientY;
      e.preventDefault();
    }, { passive: false });
    const endCamPointer = e => {
      if (e.pointerId !== this.camTouchId) return;
      this.camTouchId = null;
      try { c.releasePointerCapture(e.pointerId); } catch (err) { /* 무시 */ }
    };
    c.addEventListener('pointerup', endCamPointer);
    c.addEventListener('pointercancel', endCamPointer);

    /* 버튼 — 포인터 캡처로 손가락이 버튼 밖으로 미끄러져도 정확히 떼진다 */
    document.querySelectorAll('.tbtn').forEach(btn => {
      const act = btn.dataset.act;
      let ptr = null;
      const down = e => {
        if (ptr !== null) return;
        ptr = e.pointerId;
        btn.classList.add('hit');
        this._button(act, true);
        try { btn.setPointerCapture(e.pointerId); } catch (err) { /* 무시 */ }
        e.preventDefault(); e.stopPropagation();
      };
      const up = e => {
        if (ptr !== null && e.pointerId !== ptr) return;
        ptr = null;
        btn.classList.remove('hit');
        this._button(act, false);
        e.preventDefault(); e.stopPropagation();
      };
      btn.addEventListener('pointerdown', down);
      btn.addEventListener('pointerup', up);
      btn.addEventListener('pointercancel', up);
      btn.addEventListener('lostpointercapture', up);
      btn.addEventListener('contextmenu', e => e.preventDefault());
    });
  }

  /* 버튼 이름 → 입력 상태 */
  _button(act, down) {
    switch (act) {
      case 'light': if (down) this.press.light = true; break;
      case 'heavy': if (down) this.press.heavy = true; break;
      case 'roll':
        if (down) { this.rollHeld = true; this._rollDown = performance.now(); }
        else {
          const held = performance.now() - (this._rollDown || 0);
          this.rollHeld = false; this.sprintHold = false;
          /* 짧게 탭 = 구르기, 길게 누름 = 달리기 */
          if (held < 240) this.press.roll = true;
        }
        break;
      case 'jump': if (down) this.press.jump = true; break;
      case 'flask': if (down) this.press.flask = true; break;
      case 'lock': if (down) this.press.lock = true; break;
      case 'parry': if (down) this.press.parry = true; break;
      case 'ash': if (down) this.press.ash = true; break;
      case 'grace': if (down) this.press.grace = true; break;
      case 'bag': if (down) this.press.inventory = true; break;
      case 'mute': if (down) this.press.mute = true; break;
      case 'view': if (down) this.press.fpv = true; break;
      case 'help': if (down) this.press.help = true; break;
      case 'guard': this.hold.guard = down; break;
    }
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
    if (this.rollHeld && performance.now() - (this._rollDown || 0) > 250) this.sprintHold = true;
    this.sprintKey = this.keys['ShiftLeft'] || this.keys['ShiftRight'] || this.sprintHold || this.stickMag > 0.88;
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
    p.inventory = p.mute = p.help = p.jump = p.weapon1 = p.weapon2 = p.weapon3 = false;
    p.fpv = false;
  }

  togglePauseGame() { this.game.togglePause(); }
}
