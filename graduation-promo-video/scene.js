// 3D motion-graphics promo (Arabic) — deterministic: every frame is a pure function of time t.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

// ======== editable brand info ========
const CONFIG = {
  brand: 'مِداد',
  sub: 'للاستشارات البحثية ومشاريع التخرّج',
  contact: 'واتساب  0500000000',
};
// =====================================

const TL = await (await fetch('timeline.json')).json();
const S = TL.scenes;
const W = 1920, H = 1080;

// ---------- math helpers ----------
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const prog = (t, a, d) => clamp((t - a) / d);
const eOutC = x => 1 - Math.pow(1 - x, 3);
const eInOutC = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
const eOutBack = x => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
const eOutExpo = x => x >= 1 ? 1 : 1 - Math.pow(2, -10 * x);
function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const wordT = (i, w) => S[i].vo + S[i].words[w][1];      // absolute time a VO word is spoken

// ---------- renderer ----------
await Promise.all([400, 700, 900].map(w => document.fonts.load(`${w} 80px Cairo`, 'مداد بحث 0123')));
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(W, H); renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
document.getElementById('stage').prepend(renderer.domElement);

const scene = new THREE.Scene();
{
  const c = document.createElement('canvas'); c.width = 1024; c.height = 576;
  const g = c.getContext('2d'); const gr = g.createRadialGradient(512, 260, 30, 512, 288, 700);
  gr.addColorStop(0, '#1b2a5c'); gr.addColorStop(.45, '#0d1535'); gr.addColorStop(1, '#04060f');
  g.fillStyle = gr; g.fillRect(0, 0, 1024, 576);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; scene.background = tex;
}
scene.fog = new THREE.FogExp2(0x080c1f, 0.022);
const camera = new THREE.PerspectiveCamera(40, W / H, 0.1, 500); scene.add(camera);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.add(new THREE.AmbientLight(0x8090ff, 0.35));
const key = new THREE.DirectionalLight(0xffe2b0, 1.5); key.position.set(5, 8, 6); scene.add(key);
camera.add(key); key.position.set(4, 6, 2);   // key light follows the camera
const rim = new THREE.DirectionalLight(0x6f8cff, 1.4); camera.add(rim); rim.position.set(-6, 2, -6);

const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 });
const composer = new EffectComposer(renderer, rt);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(W, H), 0.7, 0.5, 0.97);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ---------- materials ----------
const GOLD = new THREE.MeshStandardMaterial({ color: 0xe9b24c, metalness: 1, roughness: 0.28 });
const NAVY = new THREE.MeshStandardMaterial({ color: 0x18214a, metalness: 0.35, roughness: 0.55 });
const glowMat = (hex, k = 3) => { const m = new THREE.MeshBasicMaterial({ color: hex, transparent: true }); m.color.multiplyScalar(k); m.userData.base = m.color.clone(); return m; };

// ---------- text ----------
const PX = 0.0042;           // world units per canvas px (HUD plane sits 8 units ahead of camera)
function goldGrad(g, top, bot) { const gr = g.createLinearGradient(0, top, 0, bot); gr.addColorStop(0, '#fff3c9'); gr.addColorStop(.5, '#f3c260'); gr.addColorStop(1, '#c98a2b'); return gr; }
function textCanvas(text, o = {}) {
  const size = o.size || 110, weight = o.weight || 900, padX = o.padX ?? (o.glow ? size * .6 : 40), padY = o.padY ?? (o.glow ? size * .45 : 20);
  const c = document.createElement('canvas'); let g = c.getContext('2d');
  const font = `${weight} ${size}px Cairo, "Noto Color Emoji"`;
  g.font = font; const tw = Math.ceil(g.measureText(text).width);
  c.width = tw + padX * 2; c.height = Math.ceil(size * 1.75) + padY * 2;
  g = c.getContext('2d'); g.font = font; g.direction = 'rtl'; g.textAlign = 'center'; g.textBaseline = 'middle';
  if (o.bg) {
    const r = c.height / 2 - 6; g.beginPath(); g.roundRect(4, 4, c.width - 8, c.height - 8, r);
    g.fillStyle = o.bg === 'gold' ? goldGrad(g, 0, c.height) : o.bg; g.fill();
    if (o.border) { g.lineWidth = 4; g.strokeStyle = o.border; g.stroke(); }
  }
  if (o.glow) { g.shadowColor = o.glow; g.shadowBlur = size * 0.35; }
  g.fillStyle = o.color === 'gold' ? goldGrad(g, c.height * .3, c.height * .75) : (o.color || '#e4e8f6');
  g.fillText(text, c.width / 2, c.height / 2 + size * 0.06);
  if (o.glow) { g.shadowBlur = 0; g.fillText(text, c.width / 2, c.height / 2 + size * 0.06); }
  return { c, tw };
}
function textMesh(text, o = {}) {
  const { c, tw } = textCanvas(text, o); const k = o.k || PX;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, depthTest: false, toneMapped: false, fog: false, side: THREE.DoubleSide });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(c.width * k, c.height * k), mat);
  m.userData.iw = (o.bg ? c.width : tw) * k; m.renderOrder = 10;
  return m;
}
// A line of words that animate in one by one (laid out right-to-left)
class Phrase {
  constructor(text, o = {}) {
    this.g = new THREE.Group(); this.style = o.style || 'flip';
    const parts = o.split === false ? [text] : text.split(' ');
    this.ms = parts.map(p => textMesh(p, o));
    const gap = (o.size || 110) * 0.36 * (o.k || PX);
    const total = this.ms.reduce((s, m) => s + m.userData.iw, 0) + gap * (this.ms.length - 1);
    let x = o.align === 'right' ? 0 : o.align === 'left' ? total : total / 2;
    for (const m of this.ms) { m.userData.x = x - m.userData.iw / 2; x -= m.userData.iw + gap; this.g.add(m); }
    this.times = this.ms.map((_, i) => i * 0.12); this.tout = 1e9; this.dur = o.dur || 0.85;
    if (o.pos) this.g.position.copy(o.pos);
  }
  at(times, tout) { this.times = Array.isArray(times) ? times : this.ms.map((_, i) => times + i * 0.12); this.tout = tout; return this; }
  update(t) {
    this.g.visible = t > this.times[0] - 0.05 && t < this.tout + 1;
    if (!this.g.visible) return;
    this.ms.forEach((m, i) => {
      const p = prog(t, this.times[i], this.dur), q = prog(t, this.tout + i * 0.04, 0.55);
      const e = eOutC(p), eb = eOutBack(p), eq = eInOutC(q);
      m.position.set(m.userData.x, 0, 0); m.rotation.set(0, 0, 0); m.scale.setScalar(1);
      if (this.style === 'flip') { m.rotation.x = (1 - e) * -1.5; m.position.y = (1 - e) * -0.5; m.position.z = (1 - e) * -2; }
      else if (this.style === 'zoom') { m.scale.setScalar(lerp(1.7, 1, eOutExpo(p))); m.position.z = (1 - eOutExpo(p)) * 1.5; }
      else if (this.style === 'pop') { m.scale.setScalar(Math.max(0.01, eb)); m.rotation.z = (1 - e) * 0.25; }
      else if (this.style === 'swing') { m.rotation.y = (1 - eb) * 1.6; m.position.x += (1 - e) * 0.8; }
      m.position.z += eq * 2.2; m.position.y += eq * 0.4; m.rotation.y += eq * -0.5;
      m.material.opacity = clamp(p * 1.8) * (1 - eq);
    });
  }
}

const hud = new THREE.Group(); hud.position.z = -8; camera.add(hud);
const phrases = [];
const addPhrase = (parent, text, o, times, tout) => { const p = new Phrase(text, o).at(times, tout); parent.add(p.g); phrases.push(p); return p; };

// ---------- scene layout ----------
const O = [V(0, 0, 0), V(60, 0, 0), V(120, 0, 0), V(120, 0, 0), V(180, 0, 0), V(240, 0, 0), V(300, 0, 0)];
const end = i => S[i].start + S[i].dur;
const groups = S.map((_, i) => { const g = new THREE.Group(); g.position.copy(O[i]); scene.add(g); return g; });
groups[3] = groups[2];
const updaters = [];

// ---------- ambient dust ----------
const DUST = 2600, dr = rng(11);
const dBase = new Float32Array(DUST * 3), dPos = new Float32Array(DUST * 3), dSize = new Float32Array(DUST), dCol = new Float32Array(DUST * 3), dPh = new Float32Array(DUST);
for (let i = 0; i < DUST; i++) {
  dBase.set([lerp(-25, 330, dr()), lerp(-12, 14, dr()), lerp(-60, 18, dr())], i * 3);
  dSize[i] = lerp(0.05, 0.22, dr() ** 2); dPh[i] = dr() * 100;
  const gold = dr() < 0.6; dCol.set(gold ? [1, .78, .42] : [.55, .65, 1], i * 3);
}
function pointsMat(alpha = 1) {
  return new THREE.ShaderMaterial({
    uniforms: { uA: { value: alpha }, uK: { value: 1 } }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `attribute float size; attribute vec3 color; varying vec3 vC; uniform float uK;
      void main(){ vec4 mv=modelViewMatrix*vec4(position,1.); gl_PointSize=size*uK*(900./-mv.z); gl_Position=projectionMatrix*mv; vC=color; }`,
    fragmentShader: `varying vec3 vC; uniform float uA; void main(){ float d=length(gl_PointCoord-.5); float a=smoothstep(.5,.0,d); a*=a; gl_FragColor=vec4(vC*1.6,a*uA); }`,
  });
}
const dGeo = new THREE.BufferGeometry();
dGeo.setAttribute('position', new THREE.BufferAttribute(dPos, 3)); dGeo.setAttribute('size', new THREE.BufferAttribute(dSize, 1)); dGeo.setAttribute('color', new THREE.BufferAttribute(dCol, 3));
const dust = new THREE.Points(dGeo, pointsMat(0.55)); dust.frustumCulled = false; scene.add(dust);
updaters.push(t => {
  for (let i = 0; i < DUST; i++) {
    const p = dPh[i];
    dPos[i * 3] = dBase[i * 3] + Math.sin(t * 0.21 + p) * 0.8;
    dPos[i * 3 + 1] = dBase[i * 3 + 1] + Math.sin(t * 0.17 + p * 1.3) * 0.6 + t * 0.04;
    dPos[i * 3 + 2] = dBase[i * 3 + 2] + Math.cos(t * 0.19 + p) * 0.8;
  }
  dGeo.attributes.position.needsUpdate = true;
});

function radialSprite(hex, scale) {
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d');
  const gr = g.createRadialGradient(128, 128, 0, 128, 128, 128); gr.addColorStop(0, hex); gr.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  s.scale.setScalar(scale); return s;
}

// =============== SCENE 0 — the idea (light bulb) ===============
{
  const g = groups[0], s = S[0];
  const bulb = new THREE.Group(); bulb.position.set(-2.1, 0.1, 0); g.add(bulb);
  const prof = [V(0.42, -1.0, 0), V(0.46, -0.8, 0), V(0.55, -0.6, 0)];
  for (let a = -0.95; a <= Math.PI / 2 + 0.001; a += 0.1) prof.push(V(Math.max(0.001, 1.1 * Math.cos(a)), 0.5 + 1.1 * Math.sin(a), 0));
  const p2 = prof.map(v => new THREE.Vector2(v.x, v.y));
  const glass = new THREE.Mesh(new THREE.LatheGeometry(p2, 64), new THREE.MeshPhysicalMaterial({ color: 0xffe7b8, transparent: true, opacity: 0.16, roughness: 0.05, metalness: 0.1, side: THREE.DoubleSide, depthWrite: false }));
  const wire = new THREE.LineSegments(new THREE.WireframeGeometry(new THREE.LatheGeometry(p2.filter((_, i) => i % 2 === 0), 18)), new THREE.LineBasicMaterial({ color: 0xf2c46a, transparent: true, opacity: 0.22 }));
  bulb.add(glass, wire);
  const screw = new THREE.Mesh(new THREE.CylinderGeometry(0.43, 0.36, 0.6, 40), GOLD); screw.position.y = -1.3; bulb.add(screw);
  for (let i = 0; i < 4; i++) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.42 - i * 0.015, 0.035, 12, 40), GOLD); r.rotation.x = Math.PI / 2; r.position.y = -1.1 - i * 0.14; bulb.add(r); }
  const tip = new THREE.Mesh(new THREE.SphereGeometry(0.16, 20, 12), NAVY); tip.position.y = -1.62; bulb.add(tip);
  const fil = new THREE.CatmullRomCurve3([V(-.18, -.75, 0), V(-.2, .1, 0), V(-.28, .45, 0), V(-.14, .6, 0), V(0, .45, 0), V(.14, .6, 0), V(.28, .45, 0), V(.2, .1, 0), V(.18, -.75, 0)]);
  const filMat = glowMat(0xffc46a, 1);
  bulb.add(new THREE.Mesh(new THREE.TubeGeometry(fil, 120, 0.028, 8), filMat));
  const halo = radialSprite('rgba(255,200,110,1)', 7); halo.position.y = 0.5; bulb.add(halo);
  const light = new THREE.PointLight(0xffc37a, 0, 14); light.position.y = 0.5; bulb.add(light);

  // particles converging into the bulb outline
  const N = 1100, r = rng(5), from = new Float32Array(N * 3), to = new Float32Array(N * 3), pos = new Float32Array(N * 3), sz = new Float32Array(N), col = new Float32Array(N * 3), del = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    const v = prof[Math.floor(r() * (prof.length - 1)) + 1], ang = r() * Math.PI * 2;
    to.set([v.x * Math.cos(ang), v.y, v.x * Math.sin(ang)], i * 3);
    const R = lerp(6, 14, r()), th = r() * Math.PI * 2, ph = Math.acos(lerp(-1, 1, r()));
    from.set([R * Math.sin(ph) * Math.cos(th), R * Math.cos(ph) * 0.6, R * Math.sin(ph) * Math.sin(th)], i * 3);
    sz[i] = lerp(0.04, 0.12, r()); del[i] = r() * 1.2; col.set([1, lerp(.7, .9, r()), lerp(.35, .6, r())], i * 3);
  }
  const pg = new THREE.BufferGeometry(); pg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); pg.setAttribute('size', new THREE.BufferAttribute(sz, 1)); pg.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const pm = pointsMat(1); const pts = new THREE.Points(pg, pm); pts.frustumCulled = false; bulb.add(pts);

  const tOn = wordT(0, 4);
  addPhrase(hud, 'كُلُّ إنجازٍ عظيم', { size: 120, pos: V(2.15, 0.62, 0) }, [0, 1, 2].map(w => wordT(0, w)), end(0) - 0.55);
  addPhrase(hud, 'يبدأُ بفكرة', { size: 175, color: 'gold', glow: 'rgba(255,190,90,.55)', style: 'zoom', pos: V(2.15, -0.45, 0) }, [3, 4].map(w => wordT(0, w)), end(0) - 0.5);

  updaters.push(t => {
    g.visible = t < end(0) + 1.2; if (!g.visible) return;
    bulb.rotation.y = t * 0.35; bulb.position.y = 0.1 + Math.sin(t * 1.3) * 0.06;
    const on = eOutC(prog(t, tOn - 0.1, 0.7)), flick = on * (0.92 + 0.08 * Math.sin(t * 23) * (1 - prog(t, tOn + 0.5, 0.6)));
    filMat.color.copy(filMat.userData.base).multiplyScalar(lerp(0.35, 4.5, flick));
    halo.material.opacity = 0.1 + 0.5 * flick; halo.scale.setScalar(lerp(3, 5.5, on));
    light.intensity = 14 * flick; glass.material.opacity = 0.12 + 0.12 * on;
    const appear = prog(t, 0.6, 2.5); glass.visible = wire.visible = true;
    glass.material.opacity *= appear; wire.material.opacity = 0.25 * appear; screw.scale.setScalar(eOutBack(prog(t, 2.0, 0.8)) || 0.001);
    bulb.children.filter(c => c.geometry && c.geometry.type === 'TorusGeometry').forEach((c, i) => c.scale.setScalar(Math.max(.001, eOutBack(prog(t, 2.1 + i * .08, .6)))));
    tip.scale.setScalar(Math.max(.001, eOutBack(prog(t, 2.4, .6))));
    const burst = eInOutC(prog(t, end(0) - 0.6, 1.2));
    for (let i = 0; i < N; i++) {
      const e = eInOutC(prog(t, 0.2 + del[i], 2.6)), sw = (1 - e) * 2.8;
      const x = lerp(from[i * 3], to[i * 3], e), y = lerp(from[i * 3 + 1], to[i * 3 + 1], e), z = lerp(from[i * 3 + 2], to[i * 3 + 2], e);
      const c = Math.cos(sw), sn = Math.sin(sw), k = 1 + burst * (4 + (i % 7));
      pos[i * 3] = (x * c - z * sn) * k; pos[i * 3 + 1] = y * k + Math.sin(t * 3 + i) * 0.02; pos[i * 3 + 2] = (x * sn + z * c) * k;
    }
    pg.attributes.position.needsUpdate = true; pm.uniforms.uA.value = 1 - burst;
  });
  g.userData.cam = lt => ({ pos: V(Math.sin(lt * 0.22) * 1.2, 0.7 - lt * 0.03, lerp(15, 9.2, eInOutC(clamp(lt / 6.5)))), look: V(0, 0.2, 0) });
}

// =============== SCENE 1 — graduation cap ===============
function makeCap() {
  const cap = new THREE.Group();
  const skull = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.92, 0.6, 64), NAVY); skull.position.y = -0.05; cap.add(skull);
  const bMat = NAVY.clone(); bMat.color.set(0x232e63);
  const board = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.08, 2.3), bMat); board.position.y = 0.3; board.rotation.y = Math.PI / 4; cap.add(board);
  const edge = new THREE.LineSegments(new THREE.EdgesGeometry(board.geometry), new THREE.LineBasicMaterial({ color: 0xffd27a })); board.add(edge);
  const btn = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.07, 24), GOLD); btn.position.y = 0.37; cap.add(btn);
  const cord = new THREE.CatmullRomCurve3([V(0, .37, 0), V(.8, .36, .04), V(1.5, .35, 0), V(1.63, .2, 0), V(1.64, -.45, 0)]);
  cap.add(new THREE.Mesh(new THREE.TubeGeometry(cord, 60, 0.022, 8), GOLD));
  const fr = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.13, 0.45, 20), GOLD); fr.position.set(1.64, -0.68, 0); cap.add(fr);
  return cap;
}
{
  const g = groups[1], s = S[1];
  const cap = makeCap(); g.add(cap);
  const rings = [0, 1].map(i => { const m = new THREE.Mesh(new THREE.TorusGeometry(2.4 + i * 0.5, 0.012, 8, 160), glowMat(0xffc76e, 2.2)); g.add(m); return m; });
  const halo = radialSprite('rgba(90,120,255,.55)', 9); halo.position.z = -2; g.add(halo);
  addPhrase(hud, 'بحثُ تخرُّجِك', { size: 165, color: 'gold', glow: 'rgba(255,190,90,.5)', style: 'zoom', pos: V(0, 1.95, 0) }, [0, 1].map(w => wordT(1, w)), end(1) - 0.5);
  addPhrase(hud, 'الخطوةُ الأخيرةُ نحوَ حُلمِك', { size: 105, pos: V(0, -1.95, 0) }, [3, 4, 5, 6].map(w => wordT(1, w)), end(1) - 0.5);
  updaters.push(t => {
    const lt = t - s.start; g.visible = lt > -1.2 && lt < s.dur + 1.2; if (!g.visible) return;
    const rise = eOutBack(prog(lt, -0.2, 1.6));
    cap.position.y = lerp(-4, 0, rise) + Math.sin(lt * 1.4) * 0.08;
    cap.rotation.set(0.28 + Math.sin(lt * .8) * .05, lt * 0.5 + (1 - rise) * 6, Math.sin(lt * .6) * .06);
    cap.scale.setScalar(lerp(0.4, 1.25, eOutC(prog(lt, -0.2, 1.4))));
    rings.forEach((m, i) => { m.rotation.set(Math.PI / 2 - 0.35 + i * 0.5 + Math.sin(lt * .4) * .08, Math.sin(lt * .3 + i) * .2, lt * (0.4 + i * .2)); m.scale.setScalar(eOutExpo(prog(lt, 0.4 + i * .2, 1.2)) || .001); });
  });
  g.userData.cam = lt => { const a = lerp(-0.45, 0.35, clamp(lt / s.dur)); return { pos: V(Math.sin(a) * 9.5, 1.1, Math.cos(a) * 9.5), look: V(0, 0.15, 0) }; };
}

// =============== SCENES 2 & 3 — chaos → order (papers) ===============
function paperTex(seed) {
  const r = rng(seed), c = document.createElement('canvas'); c.width = 360; c.height = 500; const g = c.getContext('2d');
  g.fillStyle = '#d9d3c6'; g.fillRect(0, 0, 360, 500);
  g.fillStyle = '#2b3a78'; g.fillRect(250 - r() * 80, 34, 80 + r() * 80, 16);
  for (let y = 80; y < 470; y += 22) { const w = lerp(150, 300, r()); g.fillStyle = y % 132 === 80 ? '#c9952f' : '#9aa0b5'; g.fillRect(330 - w, y, w, 7); }
  if (r() < .5) { g.strokeStyle = '#2b3a78'; g.lineWidth = 3; g.strokeRect(40, 300, 140, 100); for (let i = 0; i < 5; i++) { g.fillStyle = '#c9952f'; const h = 20 + r() * 70; g.fillRect(55 + i * 25, 395 - h, 16, h); } }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
{
  const g = groups[2], s2 = S[2], s3 = S[3];
  const NP = 26, r = rng(21), papers = [];
  const geo = new THREE.PlaneGeometry(1.0, 1.39);
  for (let i = 0; i < NP; i++) {
    const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: paperTex(100 + i), color: 0xbfbfbf, side: THREE.DoubleSide, roughness: .9, envMapIntensity: .4 }));
    m.userData = { R: lerp(2.2, 5.5, r()), a0: r() * 6.28, w: (r() < .5 ? -1 : 1) * lerp(.15, .45, r()), y: lerp(-2.6, 2.6, r()), rv: V(lerp(-1.5, 1.5, r()), lerp(-1.5, 1.5, r()), lerp(-1, 1, r())), ph: r() * 6, d: r() * 0.5, rz: lerp(-.06, .06, r()) };
    g.add(m); papers.push(m);
  }
  // clock
  const clock = new THREE.Group(); clock.position.set(-3.4, 1.0, 1.2); g.add(clock);
  clock.add(new THREE.Mesh(new THREE.TorusGeometry(0.9, 0.06, 16, 64), glowMat(0xff9a5c, 2.4)));
  const face = new THREE.Mesh(new THREE.CircleGeometry(0.86, 64), new THREE.MeshStandardMaterial({ color: 0x0f1736, transparent: true, opacity: .85 })); clock.add(face);
  for (let i = 0; i < 12; i++) { const tk = new THREE.Mesh(new THREE.BoxGeometry(.04, i % 3 ? .08 : .16, .02), GOLD); const a = i / 12 * 6.283; tk.position.set(Math.sin(a) * .72, Math.cos(a) * .72, .02); tk.rotation.z = -a; clock.add(tk); }
  const hand = (len, w) => { const p = new THREE.Group(); const b = new THREE.Mesh(new THREE.BoxGeometry(w, len, .03), GOLD); b.position.y = len / 2; p.add(b); p.position.z = .04; clock.add(p); return p; };
  const hH = hand(.42, .07), hM = hand(.66, .045);
  // stack target (becomes a book)
  const stack = new THREE.Group(); stack.position.set(-2.3, -0.6, 0.5); g.add(stack);
  const cover = (() => {
    const c = document.createElement('canvas'); c.width = 500; c.height = 690; const x = c.getContext('2d');
    x.fillStyle = '#16204a'; x.fillRect(0, 0, 500, 690); x.strokeStyle = '#e6b552'; x.lineWidth = 8; x.strokeRect(24, 24, 452, 642); x.lineWidth = 2; x.strokeRect(40, 40, 420, 610);
    x.font = '120px "Noto Color Emoji"'; x.textAlign = 'center'; x.fillText('🎓', 250, 250);
    x.font = '900 72px Cairo'; x.direction = 'rtl'; x.fillStyle = goldGrad(x, 330, 420); x.fillText('بحث التخرّج', 250, 400);
    x.font = '700 34px Cairo'; x.fillStyle = '#c9cfe6'; x.fillText('إعداد الطالب · ١٤٤٨هـ', 250, 480);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
    const side = new THREE.MeshStandardMaterial({ color: 0x16204a, roughness: .6 });
    const mats = [side, side, new THREE.MeshStandardMaterial({ map: t, roughness: .5 }), side, side, side];
    return new THREE.Mesh(new THREE.BoxGeometry(1.08, 0.06, 1.47), mats);
  })();
  stack.add(cover);
  const tmpM = new THREE.Matrix4(), tmpP = V(0, 0, 0), tmpQ = new THREE.Quaternion(), tmpS = V(1, 1, 1), eul = new THREE.Euler(), qA = new THREE.Quaternion();

  addPhrase(hud, 'حائرٌ في اختيارِ العنوان؟', { size: 82, weight: 700, split: false, bg: 'rgba(20,30,70,.82)', border: '#e6b552', style: 'pop', padX: 60, pos: V(2.2, 1.6, 0) }, wordT(2, 0), end(2) - 0.55);
  addPhrase(hud, 'الوقتُ يضيق', { size: 82, weight: 700, split: false, bg: 'rgba(20,30,70,.82)', border: '#ff9a5c', style: 'pop', padX: 60, pos: V(2.9, 0.25, 0) }, wordT(2, 4), end(2) - 0.5);
  addPhrase(hud, 'المراجعُ متفرِّقة؟', { size: 82, weight: 700, split: false, bg: 'rgba(20,30,70,.82)', border: '#e6b552', style: 'pop', padX: 60, pos: V(2.3, -1.1, 0) }, wordT(2, 6), end(2) - 0.45);
  addPhrase(hud, 'نحنُ هنا لنرافقَك', { size: 105, pos: V(2.2, 1.05, 0) }, [0, 1, 2].map(w => wordT(3, w)), end(3) - 0.5);
  addPhrase(hud, 'في رحلتِك البحثية', { size: 105, pos: V(2.2, 0.15, 0) }, [3, 4, 5].map(w => wordT(3, w)), end(3) - 0.5);
  addPhrase(hud, 'خطوةً بخطوة', { size: 160, color: 'gold', glow: 'rgba(255,190,90,.5)', style: 'zoom', pos: V(2.2, -1.0, 0) }, [6, 7].map(w => wordT(3, w)), end(3) - 0.45);

  updaters.push(t => {
    const lt = t - s2.start; g.visible = lt > -1.2 && t < end(3) + 1.2; if (!g.visible) return;
    const lt3 = t - s3.start;
    const cIn = eOutBack(prog(t, wordT(2, 4) - 0.25, 0.7)), cOut = eInOutC(prog(lt3, -0.2, 0.6));
    clock.scale.setScalar(Math.max(.001, cIn * (1 - cOut))); clock.rotation.y = Math.sin(lt) * .25 + 0.35;
    hM.rotation.z = -Math.max(0, t - wordT(2, 4) + .3) * 7; hH.rotation.z = hM.rotation.z / 12 - 1;
    // book reveal
    const drop = eOutC(prog(lt3, 2.1, 0.7)), tilt = eInOutC(prog(lt3, 2.6, 1.6));
    stack.rotation.set(lerp(0, 1.05, tilt), lerp(0, 0.55, tilt), 0); stack.position.y = -0.6 + tilt * 0.35;
    cover.position.y = NP * 0.022 + 0.04 + (1 - drop) * 3; cover.visible = lt3 > 2.0; cover.rotation.y = (1 - drop) * 1.5;
    stack.updateMatrix();
    papers.forEach((m, i) => {
      const u = m.userData, burst = eOutExpo(prog(lt, -0.3 + u.d * .6, 1.3)), a = u.a0 + lt * u.w;
      const cp = V(Math.cos(a) * u.R * burst, u.y * burst + Math.sin(lt * .9 + u.ph) * .35, Math.sin(a) * u.R * .55 * burst - 1);
      eul.set(u.ph + lt * u.rv.x, u.ph * 2 + lt * u.rv.y, lt * u.rv.z); qA.setFromEuler(eul);
      tmpM.compose(V(0, i * 0.022, 0), new THREE.Quaternion().setFromEuler(new THREE.Euler(-Math.PI / 2, 0, u.rz)), tmpS).premultiply(stack.matrix);
      tmpM.decompose(tmpP, tmpQ, V(0, 0, 0));
      const k = eInOutC(prog(lt3, 0.0 + i * 0.055, 1.2));
      m.position.lerpVectors(cp, tmpP, k); m.quaternion.slerpQuaternions(qA, tmpQ, k);
      m.scale.setScalar(Math.max(.001, burst));
      m.visible = t < end(3) + 1;
    });
  });
  g.userData.cam = lt => ({ pos: V(Math.sin(lt * .35) * .9, 0.6 + Math.sin(lt * .5) * .2, 11.5 - lt * 0.12), look: V(0, 0, 0) });
  groups[3] = new THREE.Group(); // scene 3 shares the papers group; give it its own camera path
  groups[3].userData.cam = lt => ({ pos: V(lerp(0.2, -0.6, clamp(lt / s3.dur)), lerp(1.4, 2.0, eInOutC(clamp(lt / 4))), 10.2 - lt * 0.25), look: V(-0.3, -0.2, 0) });
  groups[3].position.copy(O[3]);
}

// =============== SCENE 4 — the research journey ===============
{
  const g = groups[4], s = S[4];
  const curve = new THREE.CatmullRomCurve3([V(0, -1.2, 8), V(2.4, -1.2, 0), V(-2.4, -1.2, -9), V(2.4, -1.2, -18), V(-2.4, -1.2, -27), V(2.4, -1.2, -36), V(0, -1.2, -45), V(0, -1.2, -52)], false, 'catmullrom', 0.5);
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 800, 0.045, 8), glowMat(0xffc46a, 3)); g.add(tube);
  const tube2 = new THREE.Mesh(new THREE.TubeGeometry(curve, 800, 0.22, 8), new THREE.MeshBasicMaterial({ color: 0x3a56c8, transparent: true, opacity: .18, depthWrite: false })); g.add(tube2);
  const grid = new THREE.GridHelper(140, 140, 0x2a3c8a, 0x1a2558); grid.material.transparent = true; grid.material.opacity = .35; grid.position.set(0, -1.3, -20); g.add(grid);
  const orb = new THREE.Mesh(new THREE.SphereGeometry(0.14, 24, 16), glowMat(0xfff0c8, 4)); g.add(orb);
  const orbHalo = radialSprite('rgba(255,200,120,1)', 2.2); orb.add(orbHalo);
  const items = [
    ['💡', 'اختيار الفكرة', 1], ['🗺️', 'خطة البحث', 3], ['📚', 'جمع المراجع', 7],
    ['📊', 'التحليل الإحصائي', 8], ['✍️', 'التنسيق والتدقيق', 11], ['🎓', 'عرض المناقشة', 15],
  ];
  const nums = ['١', '٢', '٣', '٤', '٥', '٦'];
  const us = [0.13, 0.28, 0.43, 0.58, 0.73, 0.88];
  const cards = items.map(([ic, label, w], i) => {
    const c = document.createElement('canvas'); c.width = 760; c.height = 440; const x = c.getContext('2d');
    x.beginPath(); x.roundRect(6, 6, 748, 428, 36); x.fillStyle = 'rgba(14,22,56,.94)'; x.fill(); x.lineWidth = 5; x.strokeStyle = '#e6b552'; x.stroke();
    x.beginPath(); x.arc(380, 150, 92, 0, 6.283); x.fillStyle = goldGrad(x, 60, 240); x.fill();
    x.font = '100px "Noto Color Emoji"'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(ic, 380, 158);
    x.direction = 'rtl'; x.font = '900 78px Cairo'; x.fillStyle = '#f3f5ff'; x.fillText(label, 380, 330);
    x.font = '900 52px Cairo'; x.fillStyle = '#e6b552'; x.textAlign = 'right'; x.fillText(nums[i], 712, 70);
    const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
    const front = new THREE.MeshBasicMaterial({ map: tex, transparent: true, toneMapped: false });
    const m = new THREE.Mesh(new THREE.BoxGeometry(3.4, 1.97, 0.07), [GOLD, GOLD, GOLD, GOLD, front, NAVY]);
    const side = i % 2 === 0 ? 1 : -1, p = curve.getPointAt(us[i]);
    const base = V(side * 3.3, 0.6, p.z);
    m.userData = { base, side, ta: wordT(4, w) }; g.add(m);
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 1.55, 6), glowMat(0xffc46a, 2.5)); beam.position.set(base.x, -0.5, base.z); g.add(beam); m.userData.beam = beam;
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.09, 16, 10), glowMat(0xffd38a, 3)); dot.position.set(p.x, -1.2, p.z); g.add(dot); m.userData.dot = dot;
    return m;
  });
  // camera schedule along the path, knots synced to the narration
  const knots = [[-0.6, 0.0], ...cards.map((m, i) => [m.userData.ta - s.vo + s.start - s.start, us[i] - 0.07]), [s.dur + 0.6, 0.9]]
    .map(([lt, u]) => [lt + (s.vo - s.start), u]);
  knots[0][0] = -0.6; knots[knots.length - 1][0] = s.dur + 0.6;
  const uAt = lt => { for (let i = 0; i < knots.length - 1; i++) { const [a, ua] = knots[i], [b, ub] = knots[i + 1]; if (lt <= b) return lerp(ua, ub, clamp((lt - a) / (b - a))); } return knots.at(-1)[1]; };
  const uSmooth = lt => { let s_ = 0; for (let k = -6; k <= 6; k++) s_ += uAt(lt + k * 0.12); return s_ / 13; };
  addPhrase(hud, 'رحلتك البحثية معنا', { size: 78, color: 'gold', weight: 900, pos: V(0, 2.45, 0), style: 'flip' }, s.start + 0.3, end(4) - 0.5);
  const total = tube.geometry.index.count;
  updaters.push(t => {
    const lt = t - s.start; g.visible = lt > -1.2 && lt < s.dur + 1.2; if (!g.visible) return;
    const u = clamp(uSmooth(lt), 0, 0.98), rev = clamp(u + 0.3, 0, 1);
    tube.geometry.setDrawRange(0, Math.floor(total * rev / 6) * 6); tube2.geometry.setDrawRange(0, Math.floor(total * rev / 6) * 6);
    orb.position.copy(curve.getPointAt(clamp(u + 0.12, 0, 1))); orb.position.y += 0.15 + Math.sin(lt * 4) * .04;
    cards.forEach((m, i) => {
      const d = m.userData, p = prog(t, d.ta - 0.15, 0.9), e = eOutBack(p);
      m.visible = p > 0; m.position.copy(d.base); m.position.y = lerp(-1.6, d.base.y, eOutC(p)) + Math.sin(t * 1.5 + i) * 0.05;
      m.rotation.set(0, -d.side * 0.32 + (1 - e) * d.side * 1.8, 0); m.scale.setScalar(Math.max(.001, e));
      d.beam.scale.y = Math.max(.001, eOutC(p)); d.beam.position.y = -1.2 + 0.5 * eOutC(p);
      d.dot.scale.setScalar(1 + 1.5 * Math.exp(-Math.max(0, t - d.ta) * 3) * (t > d.ta ? 1 : 0));
    });
  });
  g.userData.cam = lt => {
    const u = clamp(uSmooth(lt), 0, 0.98), p = curve.getPointAt(u), a = curve.getPointAt(clamp(u + 0.09, 0, 1));
    return { pos: V(p.x * 0.2 + Math.sin(lt * .5) * .5, 3.0, p.z + 10.5), look: V(a.x * 0.2, -0.4, a.z) };
  };
}

// =============== SCENE 5 — value coins ===============
{
  const g = groups[5], s = S[5];
  const data = [['💰', 'أسعار تناسب الطلاب', 0], ['⏰', 'التزام بالمواعيد', 3], ['🔒', 'خصوصية تامّة', 6]];
  const xs = [3.9, 0, -3.9];
  const halo = radialSprite('rgba(80,110,255,.5)', 14); halo.position.z = -3; g.add(halo);
  const coins = data.map(([ic, label, w], i) => {
    const c = document.createElement('canvas'); c.width = c.height = 512; const x = c.getContext('2d');
    x.fillStyle = goldGrad(x, 0, 512); x.fillRect(0, 0, 512, 512);
    x.beginPath(); x.arc(256, 256, 205, 0, 6.283); x.fillStyle = '#121a42'; x.fill();
    x.lineWidth = 6; x.strokeStyle = '#ffe7a6'; x.beginPath(); x.arc(256, 256, 180, 0, 6.283); x.stroke();
    x.font = '190px "Noto Color Emoji"'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(ic, 256, 270);
    const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
    const face = new THREE.MeshStandardMaterial({ map: tex, metalness: .3, roughness: .4 });
    const coin = new THREE.Group(); coin.position.set(xs[i], 0.55, 0); g.add(coin);
    const m = new THREE.Mesh(new THREE.CylinderGeometry(1.05, 1.05, 0.18, 96), [GOLD, face, face]); m.rotation.x = Math.PI / 2; coin.add(m);
    const ta = wordT(5, w);
    addPhrase(g, label, { size: 66, k: 0.0052, pos: V(xs[i], -1.25, 0.3), style: 'flip' }, ta + 0.35, end(5) - 0.5);
    coin.userData = { ta }; return coin;
  });
  updaters.push(t => {
    const lt = t - s.start; g.visible = lt > -1.2 && lt < s.dur + 1.2; if (!g.visible) return;
    coins.forEach((c, i) => {
      const p = prog(t, c.userData.ta - 0.2, 1.3), e = eOutC(p), out = eInOutC(prog(t, end(5) - 0.6, 0.8));
      c.visible = p > 0; c.position.y = lerp(5, 0.55, eOutBack(p)) + Math.sin(t * 1.4 + i * 2) * 0.08 + out * 3;
      c.rotation.y = (1 - e) * Math.PI * 4 + Math.sin(t * 0.9 + i) * 0.35; c.scale.setScalar(Math.max(.001, (0.4 + 0.6 * e) * (1 - out)));
    });
  });
  g.userData.cam = lt => ({ pos: V(Math.sin(lt * .25) * 1.4, 0.4 + lt * 0.03, 12.6 - lt * 0.18), look: V(0, -0.1, 0) });
}

// =============== SCENE 6 — ink drop → logo → CTA ===============
{
  const g = groups[6], s = S[6];
  const drop = new THREE.Mesh(new THREE.SphereGeometry(0.22, 32, 20), glowMat(0xffc46a, 3)); g.add(drop);
  const rings = [0, 1, 2, 3].map(() => { const m = new THREE.Mesh(new THREE.RingGeometry(0.96, 1, 128), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xffc46a).multiplyScalar(2.5), transparent: true, side: THREE.DoubleSide, depthWrite: false })); m.rotation.x = -Math.PI / 2; m.position.y = -1.6; g.add(m); return m; });
  const big = new THREE.Mesh(new THREE.TorusGeometry(3.3, 0.018, 8, 200), glowMat(0xffc46a, 2.6)); big.position.set(0, 0.75, -1.2); g.add(big);
  const halo = radialSprite('rgba(255,190,100,.55)', 12); halo.position.set(0, 0.75, -2); g.add(halo);
  const logo = textMesh(CONFIG.brand.replace(/[\u064B-\u0652]/g, ''), { size: 300, color: 'gold', glow: 'rgba(255,190,90,.65)', k: 0.0062 }); logo.position.set(0, 1.25, 0); g.add(logo);
  const tLand = s.start + 0.55, tLogo = wordT(6, 0);
  addPhrase(g, CONFIG.sub, { size: 70, weight: 700, k: 0.0052, pos: V(0, -0.12, 0), style: 'flip', split: false, color: '#c9d1f2' }, tLogo + 0.6, 1e9);
  addPhrase(g, 'لأنَّ بحثَك يستحقُّ الأفضل', { size: 92, k: 0.0052, pos: V(0, -1.0, 0), style: 'flip' }, [1, 2, 3, 4].map(w => wordT(6, w)), 1e9);
  addPhrase(g, `${CONFIG.contact}  📲`, { size: 74, k: 0.0052, pos: V(0, -2.05, 0.2), style: 'pop', split: false, bg: 'gold', color: '#101634', padX: 70 }, wordT(6, 5), 1e9);
  // confetti burst
  const N = 500, r = rng(77), vel = new Float32Array(N * 3), pos = new Float32Array(N * 3), sz = new Float32Array(N), col = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) { const th = r() * 6.283, ph = Math.acos(lerp(-1, 1, r())), sp = lerp(2, 7, r()); vel.set([Math.sin(ph) * Math.cos(th) * sp, Math.cos(ph) * sp * .8 + 2, Math.sin(ph) * Math.sin(th) * sp * .5], i * 3); sz[i] = lerp(.05, .14, r()); col.set(r() < .8 ? [1, .8, .45] : [.6, .7, 1], i * 3); }
  const pg = new THREE.BufferGeometry(); pg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); pg.setAttribute('size', new THREE.BufferAttribute(sz, 1)); pg.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const pm = pointsMat(1); const pts = new THREE.Points(pg, pm); pts.frustumCulled = false; pts.position.set(0, 1.25, 0); g.add(pts);
  updaters.push(t => {
    const lt = t - s.start; g.visible = lt > -1.2; if (!g.visible) return;
    const f = prog(t, tLand - 0.75, 0.75); drop.visible = f > 0 && f < 1; drop.position.y = lerp(6, -1.6, f * f); drop.scale.set(1, 1 + f * 0.8, 1);
    rings.forEach((m, i) => { const p = prog(t, tLand + i * 0.28, 2.6); m.visible = p > 0 && p < 1; m.scale.setScalar(0.1 + eOutC(p) * 7); m.material.opacity = (1 - p) * 0.9; });
    const lp = prog(t, tLogo - 0.1, 1.1);
    logo.visible = lp > 0; logo.scale.setScalar(Math.max(.001, lerp(0.3, 1, eOutBack(lp)))); logo.position.y = lerp(-1.2, 1.25, eOutC(lp)) + Math.sin(t) * 0.04;
    logo.rotation.y = (1 - eOutC(lp)) * 1.2 + Math.sin(t * 0.7) * 0.08; logo.material.opacity = clamp(lp * 2);
    big.scale.setScalar(Math.max(.001, eOutExpo(prog(t, tLogo, 1.4)))); big.rotation.set(Math.sin(t * .5) * .15, Math.sin(t * .4) * .2, t * .3);
    halo.material.opacity = prog(t, tLogo, 1.5) * 0.9;
    const bt = t - tLogo; pts.visible = bt > 0;
    for (let i = 0; i < N; i++) { const e = 1 - Math.exp(-bt * 1.6); pos[i * 3] = vel[i * 3] * e; pos[i * 3 + 1] = vel[i * 3 + 1] * e - 0.35 * bt * bt * 0.6; pos[i * 3 + 2] = vel[i * 3 + 2] * e; }
    pg.attributes.position.needsUpdate = true; pm.uniforms.uA.value = clamp(1 - bt / 4.5);
  });
  g.userData.cam = lt => ({ pos: V(Math.sin(lt * .2) * 0.8, 1.5 - lt * 0.06, lerp(12.5, 10.2, eInOutC(clamp(lt / s.dur)))), look: V(0, 0.15, 0) });
}

// ---------- camera director with whip transitions ----------
const camOf = (i, t) => { const p = groups[i].userData.cam(t - S[i].start); return { pos: p.pos.add(O[i]), look: p.look.add(O[i]) }; };
const TR = 1.0;
function placeCamera(t) {
  let i = 0; while (i < S.length - 1 && t >= S[i + 1].start - TR / 2) i++;
  let pos, look, roll = 0;
  const b = S[i].start;
  if (i > 0 && t < b + TR / 2) {
    const w = eInOutC((t - (b - TR / 2)) / TR), A = camOf(i - 1, t), B = camOf(i, t);
    pos = A.pos.lerp(B.pos, w); look = A.look.lerp(B.look, w);
    roll = Math.sin(w * Math.PI) * (i % 2 ? 0.22 : -0.22);
    pos.z += Math.sin(w * Math.PI) * 4;   // pull back during the whip for a sense of travel
  } else { const C = camOf(i, t); pos = C.pos; look = C.look; }
  camera.position.copy(pos); camera.up.set(Math.sin(roll), Math.cos(roll), 0); camera.lookAt(look);
}

// ---------- frame ----------
const fade = document.getElementById('fade');
function renderAt(t) {
  placeCamera(t);
  updaters.forEach(u => u(t));
  phrases.forEach(p => p.update(t));
  fade.style.opacity = Math.max(1 - prog(t, 0, 0.9), prog(t, TL.total - 1.1, 1.0));
  composer.render();
}
window.renderAt = renderAt;
window.TOTAL = TL.total;
window.READY = true;

// live preview with audio: open index.html?play
if (location.search.includes('play')) {
  const ac = new AudioContext();
  const load = async u => ac.decodeAudioData(await (await fetch(u)).arrayBuffer());
  const bufs = await Promise.all([load('audio/music.wav'), ...S.map((_, i) => load(`audio/vo${i}.mp3`))]);
  document.body.addEventListener('click', () => {
    ac.resume(); const t0 = ac.currentTime + 0.1;
    const play = (b, at, gain) => { const s = ac.createBufferSource(), gn = ac.createGain(); gn.gain.value = gain; s.buffer = b; s.connect(gn).connect(ac.destination); s.start(t0 + at); };
    play(bufs[0], 0, 0.5); S.forEach((sc, i) => play(bufs[i + 1], sc.vo, 1));
    const loop = () => { renderAt(Math.min(ac.currentTime - t0, TL.total)); requestAnimationFrame(loop); }; loop();
  }, { once: true });
  renderAt(0.0001);
}
