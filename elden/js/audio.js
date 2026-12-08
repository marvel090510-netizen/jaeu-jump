/* ══════════════════════════════════════════════════════════════════
   audio.js — WebAudio 엔진
   · manus-sfx mp3(내장 파일) 로드 + 실패 시 합성 폴백 (404 콘솔 에러 없음)
   · 생성형 다크 앰비언트 BGM (드론 · 패드 · 종 · 보스 심장박동)
   · 검기/타격/구르기/포효/성배/축복 합성 레이어
   ══════════════════════════════════════════════════════════════════ */

const SFX_FILES = {
  slash: 'slash.mp3', slashHeavy: 'slash_heavy.mp3',
  hit: 'hit.mp3', hitHeavy: 'hit_heavy.mp3', hitFinish: 'hit_finish.mp3',
  dash: 'dash.mp3', roar: 'roar.mp3', slam: 'slam.mp3',
  shard: 'crystal_shard.mp3', shatter: 'shatter.mp3',
  bossHurt: 'boss_hurt.mp3', bossStagger: 'boss_stagger.mp3', bossDeath: 'boss_death.mp3',
  win: 'win.mp3', lose: 'lose.mp3', phase: 'phase_shift.mp3',
  uiClick: 'ui_click.mp3', uiConfirm: 'ui_confirm.mp3', titleRise: 'title_rise.mp3',
  warn: 'warn_deadly.mp3', heartbeat: 'heartbeat_low.mp3', rock: 'rock.mp3',
  counter: 'counter.mp3', charge: 'ult_charge_full.mp3', hurt: 'hurt.mp3', land: 'land.mp3'
};

const K = 0.0; // silence

export class AudioEngine {
  constructor() {
    this.ctx = null;
    this.buffers = {};
    this.ready = false;
    this.musicMode = 'none';
    this.musicGainVal = 0.32;
    this.tension = 0;
    this._musicNodes = [];
    this._timers = [];
    this._lastPlay = {};
    this.muted = false;
  }

  async init() {
    if (this.ctx) { if (this.ctx.state === 'suspended') await this.ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = new AC();
    this.ctx = ctx;

    this.master = ctx.createGain(); this.master.gain.value = this.muted ? 0 : 0.85;
    this.comp = ctx.createDynamicsCompressor();
    this.comp.threshold.value = -16; this.comp.knee.value = 22; this.comp.ratio.value = 3.2;
    this.comp.attack.value = 0.004; this.comp.release.value = 0.22;

    this.busSfx = ctx.createGain(); this.busSfx.gain.value = 0.95;
    this.busMusic = ctx.createGain(); this.busMusic.gain.value = 0.0;

    this.reverb = ctx.createConvolver();
    this.reverb.buffer = this._impulse(3.4, 2.6);
    this.revGain = ctx.createGain(); this.revGain.gain.value = 0.5;

    this.busSfx.connect(this.comp);
    this.busMusic.connect(this.comp);
    this.revGain.connect(this.reverb);
    this.reverb.connect(this.comp);
    this.comp.connect(this.master);
    this.master.connect(ctx.destination);

    this.sfxSend = ctx.createGain(); this.sfxSend.gain.value = 0.34;
    this.busSfx.connect(this.sfxSend);
    this.sfxSend.connect(this.revGain);

    // wind bed (always)
    this._startWind();

    // load buffers (parallel, quiet failure)
    const entries = Object.entries(SFX_FILES);
    await Promise.all(entries.map(async ([k, f]) => {
      try {
        const res = await fetch('audio/' + f);
        if (!res.ok) throw new Error('x');
        const ab = await res.arrayBuffer();
        this.buffers[k] = await new Promise((ok, no) => {
          ctx.decodeAudioData(ab, ok, no);
        });
      } catch (e) { /* synthesis fallback handles it */ }
    }));
    this.ready = true;
  }

  _impulse(seconds, decay) {
    const ctx = this.ctx;
    const len = Math.floor(ctx.sampleRate * seconds);
    const buf = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = buf.getChannelData(ch);
      for (let i = 0; i < len; i++) {
        d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, decay);
      }
    }
    return buf;
  }

  _noiseBuf(seconds = 1) {
    if (!this._noise) {
      const ctx = this.ctx;
      const len = Math.floor(ctx.sampleRate * seconds);
      const b = ctx.createBuffer(1, len, ctx.sampleRate);
      const d = b.getChannelData(0);
      for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
      this._noise = b;
    }
    return this._noise;
  }

  /* ── wind ambience ─────────────────────────────────────────────── */
  _startWind() {
    const ctx = this.ctx;
    const src = ctx.createBufferSource();
    src.buffer = this._noiseBuf(4); src.loop = true;
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 480; lp.Q.value = 0.7;
    const hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 90;
    const g = ctx.createGain(); g.gain.value = 0.035;
    const lfo = ctx.createOscillator(); lfo.frequency.value = 0.07;
    const lfoG = ctx.createGain(); lfoG.gain.value = 0.022;
    lfo.connect(lfoG); lfoG.connect(g.gain);
    const lfo2 = ctx.createOscillator(); lfo2.frequency.value = 0.043;
    const lfo2G = ctx.createGain(); lfo2G.gain.value = 260;
    lfo2.connect(lfo2G); lfo2G.connect(lp.frequency);
    src.connect(hp); hp.connect(lp); lp.connect(g); g.connect(this.busSfx);
    src.start(); lfo.start(); lfo2.start();
    this._wind = { g };
  }

  /* ── one-shot ──────────────────────────────────────────────────── */
  play(name, opts = {}) {
    if (!this.ctx || this.ctx.state !== 'running') return;
    const now = this.ctx.currentTime;
    const key = name + (opts.key || '');
    if (this._lastPlay[key] && now - this._lastPlay[key] < (opts.minGap || 0.02)) return;
    this._lastPlay[key] = now;

    const vol = opts.vol == null ? 1 : opts.vol;
    if (vol <= 0.001) return;
    const rate = opts.rate || 1;
    const buf = this.buffers[name];

    if (buf) {
      const src = this.ctx.createBufferSource();
      src.buffer = buf;
      src.playbackRate.value = rate;
      const g = this.ctx.createGain();
      g.gain.value = vol;
      src.connect(g);
      g.connect(this.busSfx);
      if (opts.pan != null && this.ctx.createStereoPanner) {
        const p = this.ctx.createStereoPanner();
        p.pan.value = Math.max(-1, Math.min(1, opts.pan));
        g.disconnect(); g.connect(p); p.connect(this.busSfx);
        this._sendToReverb(p, opts.rev == null ? 0.5 : opts.rev);
      } else {
        this._sendToReverb(g, opts.rev == null ? 0.5 : opts.rev);
      }
      src.start(now);
    } else {
      this._synth(name, vol, rate);
    }
  }

  _sendToReverb(node, amount) {
    if (amount <= 0) return;
    const g = this.ctx.createGain(); g.gain.value = amount;
    node.connect(g); g.connect(this.revGain);
  }

  /* ── synthesized fallbacks + extra layers ──────────────────────── */
  _synth(name, vol = 1, rate = 1) {
    const ctx = this.ctx, t = ctx.currentTime;
    const out = ctx.createGain(); out.gain.value = vol; out.connect(this.busSfx);
    const env = (g, a, d, peak = 1) => {
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(peak, t + a);
      g.gain.exponentialRampToValueAtTime(0.0001, t + a + d);
    };
    if (name === 'swing' || name === 'swingHeavy') {
      const src = ctx.createBufferSource(); src.buffer = this._noiseBuf(1);
      src.playbackRate.value = 1.4 * rate;
      const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.Q.value = 1.4;
      bp.frequency.setValueAtTime(1500 * rate, t);
      bp.frequency.exponentialRampToValueAtTime(320 * rate, t + 0.26);
      const g = ctx.createGain(); env(g, 0.012, name === 'swingHeavy' ? 0.42 : 0.24, 0.55);
      src.connect(bp); bp.connect(g); g.connect(out);
      src.start(t); src.stop(t + 0.6);
    } else if (name === 'hit' || name === 'hitHeavy' || name === 'hitFinish2') {
      // metallic clang + low thump
      const o = ctx.createOscillator(); o.type = 'triangle';
      o.frequency.setValueAtTime(240 * rate, t);
      o.frequency.exponentialRampToValueAtTime(70, t + 0.18);
      const g = ctx.createGain(); env(g, 0.004, name === 'hitHeavy' ? 0.3 : 0.14, 0.7);
      o.connect(g); g.connect(out); o.start(t); o.stop(t + 0.5);
      const n = ctx.createBufferSource(); n.buffer = this._noiseBuf(1);
      const hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 2200;
      const ng = ctx.createGain(); env(ng, 0.002, 0.09, 0.35);
      n.connect(hp); hp.connect(ng); ng.connect(out); n.start(t); n.stop(t + 0.2);
    } else if (name === 'roll') {
      const n = ctx.createBufferSource(); n.buffer = this._noiseBuf(1);
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 900;
      const g = ctx.createGain(); env(g, 0.03, 0.3, 0.3);
      n.connect(lp); lp.connect(g); g.connect(out); n.start(t); n.stop(t + 0.5);
    } else if (name === 'estus') {
      for (let i = 0; i < 3; i++) {
        const o = ctx.createOscillator(); o.type = 'sine';
        const f = 420 + i * 90;
        o.frequency.setValueAtTime(f, t + i * 0.11);
        o.frequency.exponentialRampToValueAtTime(f * 0.72, t + i * 0.11 + 0.1);
        const g = ctx.createGain();
        g.gain.setValueAtTime(0.0001, t + i * 0.11);
        g.gain.exponentialRampToValueAtTime(0.18, t + i * 0.11 + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, t + i * 0.11 + 0.16);
        o.connect(g); g.connect(out); o.start(t + i * 0.11); o.stop(t + i * 0.11 + 0.2);
      }
    } else if (name === 'grace') {
      [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
        const o = ctx.createOscillator(); o.type = 'sine'; o.frequency.value = f;
        const g = ctx.createGain();
        g.gain.setValueAtTime(0.0001, t + i * 0.09);
        g.gain.exponentialRampToValueAtTime(0.14, t + i * 0.09 + 0.03);
        g.gain.exponentialRampToValueAtTime(0.0001, t + i * 0.09 + 2.2);
        o.connect(g); g.connect(out); o.start(t + i * 0.09); o.stop(t + i * 0.09 + 2.4);
        this._sendToReverb(g, 0.9);
      });
    } else if (name === 'step') {
      const n = ctx.createBufferSource(); n.buffer = this._noiseBuf(1);
      n.playbackRate.value = 0.7;
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 620;
      const g = ctx.createGain(); env(g, 0.004, 0.1, 0.16);
      n.connect(lp); lp.connect(g); g.connect(out); n.start(t); n.stop(t + 0.2);
    } else if (name === 'guard') {
      /* 방패로 막는 금속성 타격 */
      const n = ctx.createBufferSource(); n.buffer = this._noiseBuf(1);
      const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.Q.value = 5.5;
      bp.frequency.setValueAtTime(2600, t);
      bp.frequency.exponentialRampToValueAtTime(900, t + 0.18);
      const g = ctx.createGain(); env(g, 0.003, 0.22, 0.6);
      n.connect(bp); bp.connect(g); g.connect(out); n.start(t); n.stop(t + 0.4);
      const o = ctx.createOscillator(); o.type = 'triangle';
      o.frequency.setValueAtTime(320, t);
      o.frequency.exponentialRampToValueAtTime(120, t + 0.14);
      const og = ctx.createGain(); env(og, 0.004, 0.16, 0.4);
      o.connect(og); og.connect(out); o.start(t); o.stop(t + 0.3);
      this._sendToReverb(g, 0.35);
    } else if (name === 'roar2') {
      const o = ctx.createOscillator(); o.type = 'sawtooth';
      o.frequency.setValueAtTime(120, t);
      o.frequency.exponentialRampToValueAtTime(46, t + 1.2);
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 700; lp.Q.value = 3;
      const g = ctx.createGain(); env(g, 0.08, 1.1, 0.5);
      o.connect(lp); lp.connect(g); g.connect(out); o.start(t); o.stop(t + 1.4);
      this._sendToReverb(g, 0.7);
    }
  }

  /* ── mute ──────────────────────────────────────────────────────── */
  setMuted(on) {
    this.muted = !!on;
    if (!this.ctx) return this.muted;
    this.master.gain.cancelScheduledValues(this.ctx.currentTime);
    this.master.gain.setTargetAtTime(this.muted ? 0.0 : 0.85, this.ctx.currentTime, 0.06);
    return this.muted;
  }

  toggleMute() { return this.setMuted(!this.muted); }

  /* ── music ─────────────────────────────────────────────────────── */
  setMusic(mode) {
    if (!this.ctx) return;
    if (this.musicMode === mode) return;
    const ctx = this.ctx;
    const t = ctx.currentTime;
    // fade out existing
    if (this.busMusic.gain.value > 0.001 && this._musicStop) {
      this.busMusic.gain.cancelScheduledValues(t);
      this.busMusic.gain.setTargetAtTime(0.0, t, 0.9);
    }
    this._stopMusicNodes();
    this.musicMode = mode;
    if (mode === 'none') return;
    setTimeout(() => {
      if (this.musicMode !== mode) return;
      this._buildMusic(mode);
      this.busMusic.gain.cancelScheduledValues(this.ctx.currentTime);
      this.busMusic.gain.setTargetAtTime(this.musicGainVal, this.ctx.currentTime, 1.6);
      this._musicStop = true;
    }, 1400);
  }

  _stopMusicNodes() {
    for (const t of this._timers) clearTimeout(t);
    this._timers.length = 0;
    for (const n of this._musicNodes) {
      try { n.stop ? n.stop() : n.disconnect(); } catch (e) { }
    }
    this._musicNodes.length = 0;
  }

  _buildMusic(mode) {
    const ctx = this.ctx, t = ctx.currentTime;
    const boss = mode === 'boss';
    const root = boss ? 49 : 55; // G#1 / A1-ish

    // 1) drone
    [1, 1.5, 2.005].forEach((mul, i) => {
      const o = ctx.createOscillator();
      o.type = i === 2 ? 'triangle' : 'sawtooth';
      o.frequency.value = root * mul * (boss ? 1.06 : 0.94);
      o.detune.value = (i - 1) * 7;
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass';
      lp.frequency.value = boss ? 320 : 220; lp.Q.value = 2.4;
      const g = ctx.createGain(); g.gain.value = 0.0;
      g.gain.setTargetAtTime(i === 0 ? 0.16 : 0.075, t, 3.0);
      const lfo = ctx.createOscillator(); lfo.frequency.value = 0.05 + i * 0.017;
      const lg = ctx.createGain(); lg.gain.value = 60;
      lfo.connect(lg); lg.connect(lp.frequency); lfo.start(t);
      o.connect(lp); lp.connect(g); g.connect(this.busMusic);
      o.start(t);
      this._musicNodes.push(o, lfo);
    });

    // 2) pad chord swells
    const scale = boss ? [0, 1, 5, 7, 8] : [0, 3, 5, 7, 10];
    const base = boss ? 146.83 : 164.81;
    const padSwell = () => {
      if (this.musicMode !== mode) return;
      const now = ctx.currentTime;
      const degs = [];
      const n = 2 + Math.floor(Math.random() * 2);
      const start = Math.floor(Math.random() * scale.length);
      for (let i = 0; i < n; i++) degs.push(scale[(start + i * 2) % scale.length]);
      degs.forEach((d, i) => {
        const o = ctx.createOscillator();
        o.type = 'triangle';
        o.frequency.value = base * Math.pow(2, d / 12) * (i % 2 ? 2 : 1) * (1 + (Math.random() - 0.5) * 0.004);
        const g = ctx.createGain();
        const dur = 7 + Math.random() * 6;
        g.gain.setValueAtTime(0.0001, now);
        g.gain.exponentialRampToValueAtTime(0.055, now + dur * 0.42);
        g.gain.exponentialRampToValueAtTime(0.0001, now + dur);
        const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 1100; lp.Q.value = 0.8;
        o.connect(lp); lp.connect(g); g.connect(this.busMusic);
        this._sendToReverb(g, 1.0);
        o.start(now); o.stop(now + dur + 0.3);
        this._musicNodes.push(o);
      });
      this._timers.push(setTimeout(padSwell, 6500 + Math.random() * 5000));
    };
    padSwell();

    // 3) distant bell
    const bell = () => {
      if (this.musicMode !== mode) return;
      const now = ctx.currentTime;
      const f = (boss ? 220 : 261) * (Math.random() < 0.4 ? 1.5 : 1);
      const c = ctx.createOscillator(); c.type = 'sine'; c.frequency.value = f;
      const m = ctx.createOscillator(); m.type = 'sine'; m.frequency.value = f * 2.4;
      const mg = ctx.createGain(); mg.gain.value = f * 0.6;
      m.connect(mg); mg.connect(c.frequency); m.start(now); m.stop(now + 6);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.0001, now);
      g.gain.exponentialRampToValueAtTime(0.075, now + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, now + 5.5);
      c.connect(g); g.connect(this.busMusic); this._sendToReverb(g, 1.2);
      c.start(now); c.stop(now + 6);
      this._musicNodes.push(c, m);
      this._timers.push(setTimeout(bell, 11000 + Math.random() * 12000));
    };
    this._timers.push(setTimeout(bell, 2600));

    if (boss) {
      // 4) heartbeat / war drum
      const drum = () => {
        if (this.musicMode !== mode) return;
        const now = ctx.currentTime;
        const o = ctx.createOscillator(); o.type = 'sine';
        o.frequency.setValueAtTime(72, now);
        o.frequency.exponentialRampToValueAtTime(38, now + 0.22);
        const g = ctx.createGain();
        g.gain.setValueAtTime(0.0001, now);
        g.gain.exponentialRampToValueAtTime(0.34, now + 0.012);
        g.gain.exponentialRampToValueAtTime(0.0001, now + 0.42);
        o.connect(g); g.connect(this.busMusic);
        o.start(now); o.stop(now + 0.5);
        this._musicNodes.push(o);
        this._timers.push(setTimeout(drum, 1150));
      };
      drum();
      // 5) dissonant string tremolo
      const trem = ctx.createOscillator(); trem.type = 'sawtooth';
      trem.frequency.value = base * 4 * 1.03;
      const tl = ctx.createBiquadFilter(); tl.type = 'bandpass'; tl.frequency.value = 2400; tl.Q.value = 2.2;
      const tg = ctx.createGain(); tg.gain.value = 0.0;
      tg.gain.setTargetAtTime(0.028, t, 3.5);
      const tremLfo = ctx.createOscillator(); tremLfo.frequency.value = 7.5;
      const tremLfoG = ctx.createGain(); tremLfoG.gain.value = 0.02;
      tremLfo.connect(tremLfoG); tremLfoG.connect(tg.gain); tremLfo.start(t);
      trem.connect(tl); tl.connect(tg); tg.connect(this.busMusic);
      trem.start(t); this._musicNodes.push(trem, tremLfo);
    }
  }

  setTension(v) {
    this.tension = v;
    if (this._wind) this._wind.g.gain.setTargetAtTime(0.035 + v * 0.05, this.ctx.currentTime, 0.8);
  }

  duckMusic(on) {
    if (!this.ctx) return;
    this.busMusic.gain.setTargetAtTime(on ? 0.1 : this.musicGainVal, this.ctx.currentTime, 0.4);
  }

  suspend() { if (this.ctx && this.ctx.state === 'running') this.ctx.suspend(); }
  resume() { if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume(); }
}
