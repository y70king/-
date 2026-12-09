// Instagram Story cut (1080x1920, ~17 s) — deterministic: every frame is a pure function of time t.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

// ======== editable brand info ========
const CONFIG = {
  brand: 'يوسف',
  sub: 'لبحوث التخرّج',
  contact: 'واتساب  07770002805',
  insta: '@_.yking',
};
// =====================================

const TL = await (await fetch('story_timeline.json')).json();
const S = TL.scenes;
const W = 1080, H = 1920;

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const prog = (t, a, d) => clamp((t - a) / d);
const eOutC = x => 1 - Math.pow(1 - x, 3);
const eInOutC = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
const eOutBack = x => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
const eOutExpo = x => x >= 1 ? 1 : 1 - Math.pow(2, -10 * x);
function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const wordT = (i, w) => S[i].vo + S[i].words[w][1];
const end = i => S[i].start + S[i].dur;

await Promise.all([400, 700, 900].map(w => document.fonts.load(`${w} 80px Cairo`, 'مداد بحث 0123')));
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(W, H); renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
document.getElementById('stage').prepend(renderer.domElement);

const scene = new THREE.Scene();
{
  const c = document.createElement('canvas'); c.width = 576; c.height = 1024;
  const g = c.getContext('2d'); const gr = g.createRadialGradient(288, 470, 30, 288, 512, 700);
  gr.addColorStop(0, '#1b2a5c'); gr.addColorStop(.45, '#0d1535'); gr.addColorStop(1, '#04060f');
  g.fillStyle = gr; g.fillRect(0, 0, 576, 1024);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; scene.background = tex;
}
scene.fog = new THREE.FogExp2(0x080c1f, 0.022);
const camera = new THREE.PerspectiveCamera(55, W / H, 0.1, 500); scene.add(camera);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.add(new THREE.AmbientLight(0x8090ff, 0.35));
const key = new THREE.DirectionalLight(0xffe2b0, 1.5); camera.add(key); key.position.set(4, 6, 2);
const rim = new THREE.DirectionalLight(0x6f8cff, 1.4); camera.add(rim); rim.position.set(-6, 2, -6);

const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 }));
composer.addPass(new RenderPass(scene, camera));
composer.addPass(new UnrealBloomPass(new THREE.Vector2(W, H), 0.7, 0.5, 0.97));
composer.addPass(new OutputPass());

const GOLD = new THREE.MeshStandardMaterial({ color: 0xe9b24c, metalness: 1, roughness: 0.28 });
const NAVY = new THREE.MeshStandardMaterial({ color: 0x18214a, metalness: 0.35, roughness: 0.55 });
const glowMat = (hex, k = 3) => { const m = new THREE.MeshBasicMaterial({ color: hex, transparent: true }); m.color.multiplyScalar(k); m.userData.base = m.color.clone(); return m; };

// ---------- text ----------
const PX = 0.0042;
function goldGrad(g, top, bot) { const gr = g.createLinearGradient(0, top, 0, bot); gr.addColorStop(0, '#fff3c9'); gr.addColorStop(.5, '#f3c260'); gr.addColorStop(1, '#c98a2b'); return gr; }
function textCanvas(text, o = {}) {
  const size = o.size || 110, weight = o.weight || 900, padX = o.padX ?? (o.glow ? size * .6 : 40), padY = o.padY ?? (o.glow ? size * .45 : 20);
  const c = document.createElement('canvas'); let g = c.getContext('2d');
  const font = `${weight} ${size}px Cairo, "Noto Color Emoji"`;
  g.font = font; const tw = Math.ceil(g.measureText(text).width);
  c.width = tw + padX * 2; c.height = Math.ceil(size * 1.75) + padY * 2;
  g = c.getContext('2d'); g.font = font; g.direction = o.dir || 'rtl'; g.textAlign = 'center'; g.textBaseline = 'middle';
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
class Phrase {
  constructor(text, o = {}) {
    this.g = new THREE.Group(); this.style = o.style || 'flip';
    const parts = o.split === false ? [text] : text.split(' ');
    this.ms = parts.map(p => textMesh(p, o));
    const gap = (o.size || 110) * 0.36 * (o.k || PX);
    const total = this.ms.reduce((s, m) => s + m.userData.iw, 0) + gap * (this.ms.length - 1);
    let x = total / 2;
    for (const m of this.ms) { m.userData.x = x - m.userData.iw / 2; x -= m.userData.iw + gap; this.g.add(m); }
    this.tout = 1e9; this.dur = o.dur || 0.7;
    if (o.pos) this.g.position.copy(o.pos);
  }
  at(times, tout) { this.times = Array.isArray(times) ? times : this.ms.map((_, i) => times + i * 0.1); this.tout = tout; return this; }
  update(t) {
    this.g.visible = t > this.times[0] - 0.05 && t < this.tout + 1;
    if (!this.g.visible) return;
    this.ms.forEach((m, i) => {
      const p = prog(t, this.times[i], this.dur), q = prog(t, this.tout + i * 0.04, 0.45);
      const e = eOutC(p), eb = eOutBack(p), eq = eInOutC(q);
      m.position.set(m.userData.x, 0, 0); m.rotation.set(0, 0, 0); m.scale.setScalar(1);
      if (this.style === 'flip') { m.rotation.x = (1 - e) * -1.5; m.position.y = (1 - e) * -0.5; m.position.z = (1 - e) * -2; }
      else if (this.style === 'zoom') { m.scale.setScalar(lerp(1.7, 1, eOutExpo(p))); m.position.z = (1 - eOutExpo(p)) * 1.5; }
      else if (this.style === 'pop') { m.scale.setScalar(Math.max(0.01, eb)); m.rotation.z = (1 - e) * 0.25; }
      m.position.z += eq * 2.2; m.position.y += eq * 0.4; m.rotation.y += eq * -0.5;
      m.material.opacity = clamp(p * 1.8) * (1 - eq);
    });
  }
}
const hud = new THREE.Group(); hud.position.z = -8; camera.add(hud);   // HUD: ~4.7 wide × 8.3 tall
const phrases = [];
const addPhrase = (parent, text, o, times, tout) => { const p = new Phrase(text, o).at(times, tout); parent.add(p.g); phrases.push(p); return p; };

function pointsMat(alpha = 1) {
  return new THREE.ShaderMaterial({
    uniforms: { uA: { value: alpha } }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `attribute float size; attribute vec3 color; varying vec3 vC;
      void main(){ vec4 mv=modelViewMatrix*vec4(position,1.); gl_PointSize=size*(1600./-mv.z); gl_Position=projectionMatrix*mv; vC=color; }`,
    fragmentShader: `varying vec3 vC; uniform float uA; void main(){ float d=length(gl_PointCoord-.5); float a=smoothstep(.5,.0,d); a*=a; gl_FragColor=vec4(vC*1.6,a*uA); }`,
  });
}
function radialSprite(hex, scale) {
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d');
  const gr = g.createRadialGradient(128, 128, 0, 128, 128, 128); gr.addColorStop(0, hex); gr.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  s.scale.setScalar(scale); return s;
}
function pointCloud(N, fill) {
  const pos = new Float32Array(N * 3), sz = new Float32Array(N), col = new Float32Array(N * 3);
  fill(sz, col);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('size', new THREE.BufferAttribute(sz, 1)); g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const m = pointsMat(1), p = new THREE.Points(g, m); p.frustumCulled = false; return { p, pos, g, m };
}

const O = [V(0, 0, 0), V(60, 0, 0), V(120, 0, 0), V(180, 0, 0)];
const groups = S.map((_, i) => { const g = new THREE.Group(); g.position.copy(O[i]); scene.add(g); return g; });
const updaters = [];

// ---------- ambient dust ----------
{
  const N = 1800, r = rng(11), base = new Float32Array(N * 3), ph = new Float32Array(N);
  const D = pointCloud(N, (sz, col) => { for (let i = 0; i < N; i++) { sz[i] = lerp(0.05, 0.2, r() ** 2); col.set(r() < .6 ? [1, .78, .42] : [.55, .65, 1], i * 3); } });
  for (let i = 0; i < N; i++) { base.set([lerp(-12, 192, r()), lerp(-16, 16, r()), lerp(-40, 14, r())], i * 3); ph[i] = r() * 100; }
  D.m.uniforms.uA.value = 0.55; scene.add(D.p);
  updaters.push(t => {
    for (let i = 0; i < N; i++) {
      D.pos[i * 3] = base[i * 3] + Math.sin(t * .21 + ph[i]) * .8;
      D.pos[i * 3 + 1] = base[i * 3 + 1] + Math.sin(t * .17 + ph[i] * 1.3) * .6 + t * .06;
      D.pos[i * 3 + 2] = base[i * 3 + 2] + Math.cos(t * .19 + ph[i]) * .8;
    }
    D.g.attributes.position.needsUpdate = true;
  });
}

// ====== SCENE 0 — hook: light bulb + "مشروع تخرجك؟" ======
{
  const g = groups[0];
  const bulb = new THREE.Group(); bulb.position.set(0, 2.0, 0); g.add(bulb);
  const prof = [V(0.42, -1.0, 0), V(0.46, -0.8, 0), V(0.55, -0.6, 0)];
  for (let a = -0.95; a <= Math.PI / 2 + 0.001; a += 0.1) prof.push(V(Math.max(0.001, 1.1 * Math.cos(a)), 0.5 + 1.1 * Math.sin(a), 0));
  const p2 = prof.map(v => new THREE.Vector2(v.x, v.y));
  const glass = new THREE.Mesh(new THREE.LatheGeometry(p2, 64), new THREE.MeshPhysicalMaterial({ color: 0xffe7b8, transparent: true, opacity: 0.16, roughness: 0.05, side: THREE.DoubleSide, depthWrite: false }));
  const wire = new THREE.LineSegments(new THREE.WireframeGeometry(new THREE.LatheGeometry(p2.filter((_, i) => i % 2 === 0), 18)), new THREE.LineBasicMaterial({ color: 0xf2c46a, transparent: true, opacity: 0.22 }));
  bulb.add(glass, wire);
  const screw = new THREE.Mesh(new THREE.CylinderGeometry(0.43, 0.36, 0.6, 40), GOLD); screw.position.y = -1.3; bulb.add(screw);
  const rings = [0, 1, 2, 3].map(i => { const r = new THREE.Mesh(new THREE.TorusGeometry(0.42 - i * 0.015, 0.035, 12, 40), GOLD); r.rotation.x = Math.PI / 2; r.position.y = -1.1 - i * 0.14; bulb.add(r); return r; });
  const fil = new THREE.CatmullRomCurve3([V(-.18, -.75, 0), V(-.2, .1, 0), V(-.28, .45, 0), V(-.14, .6, 0), V(0, .45, 0), V(.14, .6, 0), V(.28, .45, 0), V(.2, .1, 0), V(.18, -.75, 0)]);
  const filMat = glowMat(0xffc46a, 1); bulb.add(new THREE.Mesh(new THREE.TubeGeometry(fil, 120, 0.028, 8), filMat));
  const halo = radialSprite('rgba(255,200,110,1)', 5); halo.position.y = 0.5; bulb.add(halo);
  const light = new THREE.PointLight(0xffc37a, 0, 14); light.position.y = 0.5; bulb.add(light);
  const N = 900, r = rng(5), from = new Float32Array(N * 3), to = new Float32Array(N * 3), del = new Float32Array(N);
  const P = pointCloud(N, (sz, col) => { for (let i = 0; i < N; i++) { sz[i] = lerp(0.04, 0.12, r()); col.set([1, lerp(.7, .9, r()), lerp(.35, .6, r())], i * 3); } });
  for (let i = 0; i < N; i++) {
    const v = prof[Math.floor(r() * (prof.length - 1)) + 1], ang = r() * Math.PI * 2;
    to.set([v.x * Math.cos(ang), v.y, v.x * Math.sin(ang)], i * 3);
    const R = lerp(5, 11, r()), th = r() * Math.PI * 2, ph = Math.acos(lerp(-1, 1, r()));
    from.set([R * Math.sin(ph) * Math.cos(th), R * Math.cos(ph), R * Math.sin(ph) * Math.sin(th)], i * 3); del[i] = r() * 0.5;
  }
  bulb.add(P.p);
  const tOn = wordT(0, 3);
  addPhrase(hud, 'مشروعُ تخرُّجِك؟', { size: 118, color: 'gold', glow: 'rgba(255,190,90,.5)', style: 'zoom', pos: V(0, -0.75, 0) }, [2, 3].map(w => wordT(0, w)), end(0) - 0.4);
  addPhrase(hud, 'نرافقُك', { size: 100, pos: V(0, -1.75, 0) }, wordT(0, 0), end(0) - 0.4);
  addPhrase(hud, 'خطوةً بخطوة', { size: 115, pos: V(0, -2.55, 0) }, [4, 5].map(w => wordT(0, w)), end(0) - 0.4);
  updaters.push(t => {
    g.visible = t < end(0) + 1; if (!g.visible) return;
    bulb.rotation.y = t * 0.5; bulb.position.y = 2.0 + Math.sin(t * 1.5) * 0.06;
    const on = eOutC(prog(t, tOn - 0.1, 0.5)), flick = on * (0.92 + 0.08 * Math.sin(t * 23) * (1 - prog(t, tOn + 0.4, 0.5)));
    filMat.color.copy(filMat.userData.base).multiplyScalar(lerp(0.35, 4.5, flick));
    halo.material.opacity = 0.1 + 0.5 * flick; halo.scale.setScalar(lerp(2.5, 5, on)); light.intensity = 14 * flick;
    const ap = prog(t, 0.2, 1.4); glass.material.opacity = (0.12 + 0.12 * on) * ap; wire.material.opacity = 0.25 * ap;
    screw.scale.setScalar(Math.max(.001, eOutBack(prog(t, 0.8, 0.6))));
    rings.forEach((c, i) => c.scale.setScalar(Math.max(.001, eOutBack(prog(t, 0.9 + i * .06, .5)))));
    const burst = eInOutC(prog(t, end(0) - 0.5, 1.0));
    for (let i = 0; i < N; i++) {
      const e = eInOutC(prog(t, del[i], 1.5)), sw = (1 - e) * 2.8;
      const x = lerp(from[i * 3], to[i * 3], e), y = lerp(from[i * 3 + 1], to[i * 3 + 1], e), z = lerp(from[i * 3 + 2], to[i * 3 + 2], e);
      const c = Math.cos(sw), sn = Math.sin(sw), k = 1 + burst * (4 + (i % 7));
      P.pos[i * 3] = (x * c - z * sn) * k; P.pos[i * 3 + 1] = y * k; P.pos[i * 3 + 2] = (x * sn + z * c) * k;
    }
    P.g.attributes.position.needsUpdate = true; P.m.uniforms.uA.value = 1 - burst;
  });
  g.userData.cam = lt => ({ pos: V(Math.sin(lt * .3) * .8, 0.5, lerp(13, 10.5, eInOutC(clamp(lt / 5)))), look: V(0, 0.3, 0) });
}

// ====== SCENE 1 — services: 4 cards flip in, synced to the voice ======
{
  const g = groups[1];
  const items = [['🗺️', 'خطة البحث', 0], ['📚', 'جمع المراجع', 1], ['📊', 'التحليل الإحصائي', 2], ['✍️', 'التدقيق والتنسيق', 4]];
  const nums = ['١', '٢', '٣', '٤'], ys = [2.0, 0.65, -0.7, -2.05];
  const cards = items.map(([ic, label, w], i) => {
    const c = document.createElement('canvas'); c.width = 900; c.height = 250; const x = c.getContext('2d');
    x.beginPath(); x.roundRect(6, 6, 888, 238, 40); x.fillStyle = 'rgba(14,22,56,.94)'; x.fill(); x.lineWidth = 5; x.strokeStyle = '#e6b552'; x.stroke();
    x.beginPath(); x.arc(780, 125, 80, 0, 6.283); x.fillStyle = goldGrad(x, 45, 205); x.fill();
    x.font = '84px "Noto Color Emoji"'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(ic, 780, 132);
    x.direction = 'rtl'; x.textAlign = 'right'; x.font = '900 70px Cairo'; x.fillStyle = '#f3f5ff'; x.fillText(label, 665, 132);
        const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
    const front = new THREE.MeshBasicMaterial({ map: tex, transparent: true, toneMapped: false });
    const m = new THREE.Mesh(new THREE.BoxGeometry(4.4, 1.22, 0.08), [GOLD, GOLD, GOLD, GOLD, front, NAVY]);
    m.userData = { y: ys[i], side: i % 2 ? -1 : 1, ta: wordT(1, w) }; g.add(m); return m;
  });
  const halo = radialSprite('rgba(80,110,255,.45)', 14); halo.position.z = -3; g.add(halo);
  updaters.push(t => {
    const lt = t - S[1].start; g.visible = lt > -1 && lt < S[1].dur + 1; if (!g.visible) return;
    cards.forEach((m, i) => {
      const d = m.userData, p = prog(t, d.ta - 0.12, 0.75), e = eOutBack(p), out = eInOutC(prog(t, end(1) - 0.45 + i * 0.05, 0.6));
      m.visible = p > 0;
      m.position.set(d.side * (1 - eOutC(p)) * 4 - out * d.side * 5, d.y + Math.sin(t * 1.6 + i) * 0.04, (1 - eOutC(p)) * -3);
      m.rotation.set(Math.sin(t * .9 + i) * .05, d.side * (1 - e) * 1.9 + Math.sin(t * .7 + i) * .12, 0);
      m.scale.setScalar(Math.max(.001, 0.6 + 0.4 * eOutC(p)));
    });
  });
  g.userData.cam = lt => ({ pos: V(Math.sin(lt * .5) * 0.5, 0.3, 11.2 - lt * 0.15), look: V(0, 0, 0) });
}

// ====== SCENE 2 — price coin ======
{
  const g = groups[2];
  const c = document.createElement('canvas'); c.width = c.height = 512; const x = c.getContext('2d');
  x.fillStyle = goldGrad(x, 0, 512); x.fillRect(0, 0, 512, 512);
  x.beginPath(); x.arc(256, 256, 205, 0, 6.283); x.fillStyle = '#121a42'; x.fill();
  x.lineWidth = 6; x.strokeStyle = '#ffe7a6'; x.beginPath(); x.arc(256, 256, 180, 0, 6.283); x.stroke();
  x.font = '190px "Noto Color Emoji"'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText('💰', 256, 270);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const face = new THREE.MeshStandardMaterial({ map: tex, metalness: .3, roughness: .4 });
  const coin = new THREE.Group(); g.add(coin);
  const m = new THREE.Mesh(new THREE.CylinderGeometry(1.5, 1.5, 0.24, 96), [GOLD, face, face]); m.rotation.x = Math.PI / 2; coin.add(m);
  const halo = radialSprite('rgba(255,190,100,.5)', 8); halo.position.set(0, 1.2, -1.5); g.add(halo);
  const ta = wordT(2, 0);
  addPhrase(hud, 'بأسعارٍ', { size: 150, color: 'gold', glow: 'rgba(255,190,90,.5)', style: 'zoom', pos: V(0, -1.1, 0) }, ta, end(2) - 0.35);
  addPhrase(hud, 'تناسبُ الطلاب', { size: 120, pos: V(0, -2.15, 0) }, [1, 2].map(w => wordT(2, w)), end(2) - 0.35);
  updaters.push(t => {
    const lt = t - S[2].start; g.visible = lt > -1 && lt < S[2].dur + 1; if (!g.visible) return;
    const p = prog(t, ta - 0.3, 1.0), e = eOutC(p), out = eInOutC(prog(t, end(2) - 0.4, 0.6));
    coin.position.y = lerp(6, 1.2, eOutBack(p)) + Math.sin(t * 1.6) * .08 + out * 4;
    coin.rotation.y = (1 - e) * Math.PI * 4 + Math.sin(t * 1.1) * .35;
    coin.scale.setScalar(Math.max(.001, 0.5 + 0.5 * e)); halo.material.opacity = e * (1 - out);
  });
  g.userData.cam = lt => ({ pos: V(Math.sin(lt * .4) * .8, 0.2, 10.5 - lt * 0.2), look: V(0, 0, 0) });
}

// ====== SCENE 3 — ink drop → logo → CTA ======
{
  const g = groups[3], s = S[3];
  const drop = new THREE.Mesh(new THREE.SphereGeometry(0.22, 32, 20), glowMat(0xffc46a, 3)); g.add(drop);
  const rings = [0, 1, 2, 3].map(() => { const m = new THREE.Mesh(new THREE.RingGeometry(0.96, 1, 128), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xffc46a).multiplyScalar(2.5), transparent: true, side: THREE.DoubleSide, depthWrite: false })); m.rotation.x = -Math.PI / 2; m.position.y = -3.2; g.add(m); return m; });
  const big = new THREE.Mesh(new THREE.TorusGeometry(2.55, 0.016, 8, 200), glowMat(0xffc46a, 2.6)); big.position.set(0, 1.9, -1); g.add(big);
  const halo = radialSprite('rgba(255,190,100,.55)', 9); halo.position.set(0, 1.9, -2); g.add(halo);
  const logo = textMesh(CONFIG.brand, { size: 205, color: 'gold', glow: 'rgba(255,190,90,.65)', k: 0.0062 }); logo.position.set(0, 2.0, 0); g.add(logo);
  const tLand = s.start + 0.45, tLogo = wordT(3, 0);
  addPhrase(g, CONFIG.sub, { size: 120, k: 0.0052, pos: V(0, -0.35, 0), color: 'gold', style: 'zoom' }, [1, 2].map(w => wordT(3, w)), 1e9);
  addPhrase(g, 'تواصلْ معنا الآن', { size: 110, k: 0.0052, pos: V(0, -1.25, 0) }, [3, 4, 5].map(w => wordT(3, w)), 1e9);
  addPhrase(g, `${CONFIG.contact}  📲`, { size: 78, k: 0.0052, pos: V(0, -2.3, 0.2), style: 'pop', split: false, bg: 'gold', color: '#101634', padX: 70 }, wordT(3, 3) + 0.15, 1e9);
  addPhrase(g, `📷  ${CONFIG.insta}`, { size: 74, k: 0.0052, pos: V(0, -3.3, 0.2), style: 'pop', split: false, dir: 'ltr', bg: 'rgba(16,22,52,.92)', border: '#e6b552', color: '#f3f5ff', padX: 70 }, wordT(3, 4) + 0.15, 1e9);
  const N = 450, r = rng(77), vel = new Float32Array(N * 3);
  const P = pointCloud(N, (sz, col) => { for (let i = 0; i < N; i++) { sz[i] = lerp(.05, .14, r()); col.set(r() < .8 ? [1, .8, .45] : [.6, .7, 1], i * 3); } });
  for (let i = 0; i < N; i++) { const th = r() * 6.283, ph = Math.acos(lerp(-1, 1, r())), sp = lerp(2, 6, r()); vel.set([Math.sin(ph) * Math.cos(th) * sp * .6, Math.cos(ph) * sp + 1.5, Math.sin(ph) * Math.sin(th) * sp * .5], i * 3); }
  P.p.position.set(0, 2.0, 0); g.add(P.p);
  updaters.push(t => {
    const lt = t - s.start; g.visible = lt > -1; if (!g.visible) return;
    const f = prog(t, tLand - 0.6, 0.6); drop.visible = f > 0 && f < 1; drop.position.y = lerp(7, -3.2, f * f); drop.scale.set(1, 1 + f * .8, 1);
    rings.forEach((m, i) => { const p = prog(t, tLand + i * 0.25, 2.2); m.visible = p > 0 && p < 1; m.scale.setScalar(0.1 + eOutC(p) * 5); m.material.opacity = (1 - p) * .9; });
    const lp = prog(t, tLogo - 0.1, 0.9);
    logo.visible = lp > 0; logo.scale.setScalar(Math.max(.001, lerp(0.3, 1, eOutBack(lp)))); logo.position.y = lerp(-1.5, 2.0, eOutC(lp)) + Math.sin(t) * .04;
    logo.rotation.y = (1 - eOutC(lp)) * 1.2 + Math.sin(t * .8) * .08; logo.material.opacity = clamp(lp * 2);
    big.scale.setScalar(Math.max(.001, eOutExpo(prog(t, tLogo, 1.2)))); big.rotation.set(Math.sin(t * .5) * .15, Math.sin(t * .4) * .2, t * .3);
    halo.material.opacity = prog(t, tLogo, 1.2) * .9;
    const bt = t - tLogo; P.p.visible = bt > 0;
    for (let i = 0; i < N; i++) { const e = 1 - Math.exp(-bt * 1.6); P.pos[i * 3] = vel[i * 3] * e; P.pos[i * 3 + 1] = vel[i * 3 + 1] * e - .2 * bt * bt; P.pos[i * 3 + 2] = vel[i * 3 + 2] * e; }
    P.g.attributes.position.needsUpdate = true; P.m.uniforms.uA.value = clamp(1 - bt / 3.5);
  });
  g.userData.cam = lt => ({ pos: V(Math.sin(lt * .25) * .6, 0.5, lerp(12.5, 10.8, eInOutC(clamp(lt / s.dur)))), look: V(0, -0.15, 0) });
}

// ---------- camera director (whip transitions) ----------
const camOf = (i, t) => { const p = groups[i].userData.cam(t - S[i].start); return { pos: p.pos.add(O[i]), look: p.look.add(O[i]) }; };
const TR = 0.8;
function placeCamera(t) {
  let i = 0; while (i < S.length - 1 && t >= S[i + 1].start - TR / 2) i++;
  let pos, look, roll = 0; const b = S[i].start;
  if (i > 0 && t < b + TR / 2) {
    const w = eInOutC((t - (b - TR / 2)) / TR), A = camOf(i - 1, t), B = camOf(i, t);
    pos = A.pos.lerp(B.pos, w); look = A.look.lerp(B.look, w);
    roll = Math.sin(w * Math.PI) * (i % 2 ? 0.25 : -0.25); pos.z += Math.sin(w * Math.PI) * 4;
  } else { const C = camOf(i, t); pos = C.pos; look = C.look; }
  camera.position.copy(pos); camera.up.set(Math.sin(roll), Math.cos(roll), 0); camera.lookAt(look);
}

const fade = document.getElementById('fade');
function renderAt(t) {
  placeCamera(t); updaters.forEach(u => u(t)); phrases.forEach(p => p.update(t));
  fade.style.opacity = Math.max(1 - prog(t, 0, 0.4), prog(t, TL.total - 0.6, 0.55));
  composer.render();
}
window.renderAt = renderAt; window.TOTAL = TL.total; window.READY = true;

if (location.search.includes('play')) {
  const ac = new AudioContext();
  const buf = await ac.decodeAudioData(await (await fetch('audio/story_mix.wav')).arrayBuffer());
  document.body.addEventListener('click', () => {
    ac.resume(); const t0 = ac.currentTime + 0.1, s = ac.createBufferSource(); s.buffer = buf; s.connect(ac.destination); s.start(t0);
    const loop = () => { renderAt(Math.min(ac.currentTime - t0, TL.total)); requestAnimationFrame(loop); }; loop();
  }, { once: true });
  renderAt(0.0001);
}
