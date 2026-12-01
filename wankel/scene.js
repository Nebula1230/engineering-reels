import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import * as G from './geometry.js';

// Shared engine model. Drivers (loop.js, explainer.js) call drawFrame(state).
export const W = 1080, H = 1920;

// ---- renderer / scene ---------------------------------------------------
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(W, H);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
document.body.prepend(renderer.domElement);

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.55;

const camera = new THREE.PerspectiveCamera(30, W / H, 1, 400);

const key = new THREE.DirectionalLight(0xffffff, 2.2);
key.position.set(-12, 18, 26);
scene.add(key);
const rim = new THREE.DirectionalLight(0x8fb4ff, 1.4);
rim.position.set(16, -10, -8);
scene.add(rim);
scene.add(new THREE.AmbientLight(0x404a5c, 0.6));

// Engine group, base frame: major axis = x, spark plugs on top, ports underneath.
export const engine = new THREE.Group();
engine.position.y = 0.6;
scene.add(engine);

export const D = 3;                 // housing depth
export const ROTOR_D = 2.7;

// ---- helpers ------------------------------------------------------------
const v2 = (pts) => pts.map(([x, y]) => new THREE.Vector2(x, y));
function shapeFrom(pts, holes = []) {
  const s = new THREE.Shape(v2(pts));
  for (const h of holes) s.holes.push(new THREE.Path(v2(h)));
  return s;
}
function extrude(shape, depth, bevel = 0.06) {
  const g = new THREE.ExtrudeGeometry(shape, {
    depth: depth - 2 * bevel, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel,
    bevelSegments: 2, curveSegments: 1, steps: 1,
  });
  g.translate(0, 0, -(depth - 2 * bevel) / 2);
  return g;
}
const circle = (r, n = 64, cx = 0, cy = 0) =>
  Array.from({ length: n }, (_, i) => [cx + r * Math.cos((i / n) * G.TAU), cy + r * Math.sin((i / n) * G.TAU)]);

// Gear profile (radius modulated by a clipped cosine). External and internal
// gears share the formula: where cos(n·φ) > 0 the profile is pushed outward
// (a tooth on the external gear, a tooth space on the internal one), so they
// interleave at the mesh point for any shaft angle — see geometry notes.
function gearProfile(n, pitch, m, internal) {
  const pts = [], N = n * 16;
  for (let i = 0; i < N; i++) {
    const phi = (i / N) * G.TAU;
    const w = Math.max(-1, Math.min(1, 1.7 * Math.cos(n * phi)));
    const out = internal ? 1.25 * m : m, inn = internal ? m : 1.25 * m;
    const r = w > 0 ? pitch + out * w : pitch + inn * w;
    pts.push([r * Math.cos(phi), r * Math.sin(phi)]);
  }
  return pts;
}

// ---- materials ----------------------------------------------------------
export const mat = {
  housing: new THREE.MeshStandardMaterial({ color: 0xb9c1cc, metalness: 0.75, roughness: 0.38 }),
  sidePlate: new THREE.MeshStandardMaterial({ color: 0x3a4250, metalness: 0.6, roughness: 0.55 }),
  rotor: new THREE.MeshStandardMaterial({ color: 0x7d8796, metalness: 0.85, roughness: 0.28 }),
  seal: new THREE.MeshStandardMaterial({ color: 0xd88b4a, metalness: 0.9, roughness: 0.25 }),
  gear: new THREE.MeshStandardMaterial({ color: 0x9aa3ae, metalness: 0.9, roughness: 0.3 }),
  brass: new THREE.MeshStandardMaterial({ color: 0xcaa25a, metalness: 0.9, roughness: 0.3 }),
  shaft: new THREE.MeshStandardMaterial({ color: 0xd7dde5, metalness: 1.0, roughness: 0.18 }),
  ceramic: new THREE.MeshStandardMaterial({ color: 0xf2efe8, metalness: 0.0, roughness: 0.35 }),
  bolt: new THREE.MeshStandardMaterial({ color: 0x59606b, metalness: 0.9, roughness: 0.35 }),
};
export const PHASE_COLOR = {
  intake: new THREE.Color('#3d9bff'), compression: new THREE.Color('#ffbe2e'),
  power: new THREE.Color('#ff4a26'), exhaust: new THREE.Color('#a77bff'),
};

// ---- housing ------------------------------------------------------------
const SE = { a: 9.7, b: 8.0, n: 3.6 };     // superellipse outline of the housing block
const seY = (x) => SE.b * Math.pow(1 - Math.pow(Math.abs(x) / SE.a, SE.n), 1 / SE.n);
function superellipse(grow = 0, n = 200) {
  const pts = [];
  for (let i = 0; i < n; i++) {
    const t = (i / n) * G.TAU, c = Math.cos(t), s = Math.sin(t);
    pts.push([(SE.a + grow) * Math.sign(c) * Math.pow(Math.abs(c), 2 / SE.n),
              (SE.b + grow) * Math.sign(s) * Math.pow(Math.abs(s), 2 / SE.n)]);
  }
  return pts;
}

const PORT_T = { intake: -Math.PI / 2 + 0.36, exhaust: -Math.PI / 2 - 0.36 };
const PLUG_T = [Math.PI / 2 - 0.13, Math.PI / 2 + 0.13];

// Housing bore = epitrochoid, with small recesses where ports and plugs open.
function boreWithRecesses() {
  const N = 900, pts = [];
  const recess = (t, t0, width, depth) => {
    let d = Math.atan2(Math.sin(t - t0), Math.cos(t - t0));
    const x = Math.abs(d) / width;
    return x < 1 ? depth * Math.pow(Math.cos((x * Math.PI) / 2), 0.6) : 0;
  };
  for (let i = 0; i < N; i++) {
    const t = (i / N) * G.TAU;
    let [x, y] = G.housingPoint(t);
    // outward normal of the epitrochoid
    const dx = -3 * G.E * Math.sin(3 * t) - G.R * Math.sin(t);
    const dy = 3 * G.E * Math.cos(3 * t) + G.R * Math.cos(t);
    const len = Math.hypot(dx, dy), nx = dy / len, ny = -dx / len;
    const r = recess(t, PORT_T.intake, 0.13, 0.9) + recess(t, PORT_T.exhaust, 0.13, 0.9)
            + recess(t, PLUG_T[0], 0.04, 0.35) + recess(t, PLUG_T[1], 0.04, 0.35);
    pts.push([x + nx * r, y + ny * r]);
  }
  return pts;
}

const bore = boreWithRecesses();
engine.add(new THREE.Mesh(extrude(shapeFrom(superellipse(), [bore]), D, 0.12), mat.housing));

const plate = new THREE.Mesh(extrude(shapeFrom(superellipse(0.35)), 0.6, 0.1), mat.sidePlate);
plate.position.z = -D / 2 - 0.3;
engine.add(plate);

// bolts on the housing face
for (let i = 0; i < 10; i++) {
  const t = (i / 10) * G.TAU + 0.31;
  const c = Math.cos(t), s = Math.sin(t);
  const x = (SE.a - 0.75) * Math.sign(c) * Math.pow(Math.abs(c), 2 / SE.n);
  const y = (SE.b - 0.75) * Math.sign(s) * Math.pow(Math.abs(s), 2 / SE.n);
  const b = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.3, 6), mat.bolt);
  b.rotation.x = Math.PI / 2;
  b.position.set(x, y, D / 2 + 0.12);
  engine.add(b);
}

// ---- ports (peripheral) and spark plugs ---------------------------------
export const portMats = {};
const tubeMat = (kind) => (portMats[kind] = new THREE.MeshStandardMaterial({ color: 0x8c96a3, metalness: 0.8, roughness: 0.35 }));
const flowCones = [];
function addPort(kind) {
  const [px, py] = G.housingPoint(PORT_T[kind]);
  const yOut = -seY(px);
  const len = 2.6;
  const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.85, 0.85, len, 40, 1, true), tubeMat(kind));
  pipe.material.side = THREE.DoubleSide;
  pipe.position.set(px, yOut - len / 2 + 0.6, 0);
  engine.add(pipe);
  const flange = new THREE.Mesh(new THREE.TorusGeometry(0.88, 0.14, 12, 48), mat.housing);
  flange.rotation.x = Math.PI / 2;
  flange.position.set(px, yOut - len + 0.6, 0);
  engine.add(flange);
  const glow = new THREE.Mesh(new THREE.CircleGeometry(0.8, 40),
    new THREE.MeshBasicMaterial({ color: PHASE_COLOR[kind === 'intake' ? 'intake' : 'exhaust'] }));
  glow.rotation.x = Math.PI / 2;
  glow.position.set(px, yOut - len + 0.62, 0);
  engine.add(glow);
  // flow arrows: intake flows toward the engine (+y), exhaust away (-y)
  for (let i = 0; i < 3; i++) {
    const cone = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.75, 24),
      new THREE.MeshBasicMaterial({ color: PHASE_COLOR[kind], transparent: true }));
    if (kind === 'exhaust') cone.rotation.z = Math.PI;
    engine.add(cone);
    flowCones.push({ cone, kind, i, x: px, y0: yOut - len + 0.2 });
  }
  return { x: px, y: yOut - len + 0.6 };
}
export const intakeEnd = addPort('intake');
export const exhaustEnd = addPort('exhaust');

const sparks = [];
for (const t of PLUG_T) {
  const [px, py] = G.housingPoint(t);
  const yWall = seY(px);
  const plug = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.7, 6), mat.bolt);
  body.position.y = yWall + 0.35;
  const ins = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.32, 1.5, 24), mat.ceramic);
  ins.position.y = yWall + 1.45;
  const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.4, 16), mat.shaft);
  cap.position.y = yWall + 2.4;
  plug.add(body, ins, cap);
  plug.position.x = px;
  engine.add(plug);
  const flash = new THREE.PointLight(0xffd27a, 0, 14, 1.6);
  flash.position.set(px, py + 0.1, 0.4);
  engine.add(flash);
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glowTexture(), color: 0xffe2a0, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  }));
  sprite.position.set(px, py - 0.3, D / 2 + 0.5);
  sprite.scale.setScalar(5.5);
  engine.add(sprite);
  sparks.push({ flash, sprite });
}
export const plugTop = { x: 0, y: seY(0) + 2.6 };

function glowTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, 'rgba(255,255,255,1)');
  grd.addColorStop(0.25, 'rgba(255,220,150,0.8)');
  grd.addColorStop(1, 'rgba(255,120,40,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

// ---- fixed gear, eccentric shaft ----------------------------------------
const M = 0.2; // gear module: 20T fixed (pitch 2E), 30T in the rotor (pitch 3E), centre distance = E
const fixedGear = new THREE.Mesh(extrude(shapeFrom(gearProfile(20, 2 * G.E, M, false), [circle(0.62)]), D / 2 - 0.05, 0.03), mat.gear);
fixedGear.position.z = -D / 4 - 0.02;
engine.add(fixedGear);

const shaftLen = D + 4.2;
const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.55, shaftLen, 40), mat.shaft);
shaft.rotation.x = Math.PI / 2;
shaft.position.z = -D / 2 - 0.6 + shaftLen / 2;
engine.add(shaft);

const lobe = new THREE.Mesh(new THREE.CylinderGeometry(1.75, 1.75, D / 2 - 0.1, 64), mat.brass);
lobe.rotation.x = Math.PI / 2;
lobe.position.z = D / 4;
engine.add(lobe);

// output disc on the front of the shaft with a marker so its 3x speed is visible
const outDisc = new THREE.Group();
const disc = new THREE.Mesh(new THREE.CylinderGeometry(1.35, 1.35, 0.35, 64), mat.shaft);
disc.rotation.x = Math.PI / 2;
const marker = new THREE.Mesh(new THREE.BoxGeometry(1.05, 0.3, 0.12),
  new THREE.MeshBasicMaterial({ color: 0xff4a26 }));
marker.position.set(0.72, 0, 0.2);
outDisc.add(disc, marker);
outDisc.position.z = D / 2 + 1.55;
engine.add(outDisc);

// ---- rotor --------------------------------------------------------------
export const rotor = new THREE.Group();
const rotorBody = new THREE.Mesh(
  extrude(shapeFrom(G.rotorOutlineLocal(64), [gearProfile(30, 3 * G.E, M, true).reverse()]), ROTOR_D, 0.05),
  mat.rotor);
rotor.add(rotorBody);
// combustion recesses on each flank face (shallow dark pockets on the front face) + apex seals
for (let k = 0; k < 3; k++) {
  const a = (k * G.TAU) / 3;
  const seal = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.18, ROTOR_D + 0.02), mat.seal);
  seal.position.set((G.R - 0.2) * Math.cos(a), (G.R - 0.2) * Math.sin(a), 0);
  seal.rotation.z = a;
  rotor.add(seal);
}
engine.add(rotor);

// ---- chambers (rebuilt every frame) -------------------------------------
const chambers = [0, 1, 2].map(() => {
  const m = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshStandardMaterial({
    color: 0xffffff, emissive: 0xffffff, emissiveIntensity: 0.45, roughness: 0.7, metalness: 0,
    transparent: true, opacity: 0.9, depthWrite: false, toneMapped: false,
  }));
  m.renderOrder = 2;
  engine.add(m);
  return m;
});

// ---- HTML tags ----------------------------------------------------------
const tagsEl = document.getElementById('tags');
export function tag(html, cls = 'tag') {
  const el = document.createElement('div');
  el.className = cls;
  el.innerHTML = html;
  tagsEl.appendChild(el);
  return el;
}
const phaseTags = [0, 1, 2].map(() => tag('', 'ph'));
const tmp = new THREE.Vector3();
export function project(p, obj = engine) {
  tmp.copy(p).applyMatrix4(obj.matrixWorld).project(camera);
  return [(tmp.x * 0.5 + 0.5) * W, (-tmp.y * 0.5 + 0.5) * H];
}
export function place(el, [x, y], anchor = 'center') {
  const tx = anchor === 'right' ? '0%' : '-50%', ty = anchor === 'above' ? '-100%' : anchor === 'below' ? '0%' : '-50%';
  el.style.transform = `translate(${x}px, ${y}px) translate(${tx}, ${ty})`;
}

// ---- frame --------------------------------------------------------------
export const LABEL = { intake: 'INTAKE', compression: 'COMPRESS', power: 'POWER', exhaust: 'EXHAUST' };

// Default chamber look: phase colour, power stroke glows white-hot after ignition.
export function phaseStyle(phase, progress) {
  const color = PHASE_COLOR[phase].clone();
  let glow = 0.45;
  if (phase === 'power') {
    color.lerp(new THREE.Color('#fff1b0'), 0.65 * Math.pow(1 - progress, 4));
    glow = 0.45 + 1.6 * Math.pow(1 - progress, 2.2);
  }
  return { color, glow, opacity: 0.9, label: true, spark: true };
}

// state: { a: shaft angle, cam: {dist, yaw, pitch}, t: seconds (flow arrows),
//          style?(k, phase, progress) -> {color, glow, opacity, label, spark},
//          flowOpacity?: 0..1, overlay?(): place HTML after matrices are fresh }
export function drawFrame(state) {
  const { a, cam, t } = state;
  const [cx, cy] = G.rotorCentre(a);
  const { dist, yaw, pitch } = cam;
  camera.position.set(dist * Math.sin(yaw) * Math.cos(pitch), dist * Math.sin(pitch), dist * Math.cos(yaw) * Math.cos(pitch));
  camera.lookAt(0, cam.targetY ?? -0.6, 0);
  camera.updateMatrixWorld(true);   // labels are projected before render(): refresh matrices now

  rotor.position.set(cx, cy, 0);
  rotor.rotation.z = a / 3;
  lobe.position.x = cx; lobe.position.y = cy;
  outDisc.rotation.z = a;
  engine.updateMatrixWorld(true);

  let sparkLevel = 0;
  for (let k = 0; k < 3; k++) {
    const poly = G.chamberPolygon(a, k, 80);
    const m = chambers[k];
    m.geometry.dispose();
    m.geometry = extrude(shapeFrom(poly), ROTOR_D - 0.1, 0);
    const { phase, progress } = G.chamberPhase(a, k);
    const st = (state.style || ((k, p, q) => phaseStyle(p, q)))(k, phase, progress);
    m.material.color.copy(st.color);
    m.material.emissive.copy(st.color);
    m.material.emissiveIntensity = st.glow;
    m.material.opacity = st.opacity;
    if (st.spark) {
      if (phase === 'power') sparkLevel = Math.max(sparkLevel, Math.max(0, 1 - progress / 0.12));
      if (phase === 'compression' && progress > 0.94) sparkLevel = Math.max(sparkLevel, (progress - 0.94) / 0.06);
    }
    const el = phaseTags[k];
    el.style.opacity = st.label === true ? 1 : st.label || 0;
    if (st.label) {
      const { cx: gx, cy: gy } = G.polygonAreaCentroid(poly);
      el.textContent = LABEL[phase];
      el.style.color = '#' + PHASE_COLOR[phase].getHexString();
      place(el, project(new THREE.Vector3(gx, gy, ROTOR_D / 2 + 0.1)));
    }
  }
  for (const s of sparks) {
    s.flash.intensity = 320 * sparkLevel;
    s.sprite.material.opacity = sparkLevel;
    s.sprite.visible = sparkLevel > 0.01;
  }

  // flow arrows (period 1.5 s)
  const fu = (t % 1.5) / 1.5, fo = state.flowOpacity ?? 1;
  for (const f of flowCones) {
    let s = (fu + f.i / 3) % 1;
    if (f.kind === 'exhaust') s = 1 - s;               // move away from the engine
    f.cone.position.set(f.x, f.y0 - 2.2 + s * 2.0, 0);
    f.cone.material.opacity = Math.sin(s * Math.PI) * 0.95 * fo;
  }

  state.overlay?.();
  renderer.render(scene, camera);
}
