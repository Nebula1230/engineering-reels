// ~41 s explainer: hook -> parts -> follow one face through 4 strokes -> all together -> end card.
import * as THREE from 'three';
import * as G from './geometry.js';
import {
  drawFrame, phaseStyle, tag, place, project, mat, portMats, PHASE_COLOR,
  rotor, intakeEnd, exhaustEnd, plugTop, D, ROTOR_D,
} from './scene.js';

const DURATION = 41;
const T = { parts: 3.2, follow: 13, payoff: 31, end: 38 };
const FOLLOW = 0;                                   // the face we follow

// ---- easing helpers -----------------------------------------------------
const clamp01 = (x) => Math.max(0, Math.min(1, x));
const smooth = (x) => { x = clamp01(x); return x * x * (3 - 2 * x); };
const lerp = (a, b, w) => a + (b - a) * w;
const ramp = (t, t0, t1) => smooth((t - t0) / (t1 - t0));

// ---- shaft speed (rev/s) and its integral -------------------------------
// Follow segment is a constant 3 shaft turns (= exactly one rotor turn = one full cycle of a face).
const W_FOLLOW = 3 / (T.payoff - T.follow);
function omega(t) {
  let w = 0.5;
  w = lerp(w, 0.25, ramp(t, T.parts, T.parts + 0.8));
  w = lerp(w, W_FOLLOW, ramp(t, T.follow - 0.8, T.follow));
  w = lerp(w, 0.55, ramp(t, T.payoff, T.payoff + 1.5));
  return w;
}
const DT = 1 / 600, revs = [0];
for (let i = 1; i <= DURATION / DT + 2; i++) revs.push(revs[i - 1] + omega((i - 0.5) * DT) * DT);
const revsAt = (t) => { const x = t / DT, i = Math.floor(x); return lerp(revs[i], revs[i + 1], x - i); };

// Shaft angle where the followed face starts its intake stroke (phase angle wraps 2π -> 0).
let aStart = 0;
for (let i = 1, prev = G.chamberPhase(0, FOLLOW).ang; i <= 3000; i++) {
  const a = (i / 3000) * 3 * G.TAU, ang = G.chamberPhase(a, FOLLOW).ang;
  if (ang < prev - Math.PI) { aStart = a; break; }
  prev = ang;
}
const shaftAngle = (t) => aStart + G.TAU * (revsAt(t) - revsAt(T.follow));

// When does the followed face change stroke?
const strokeTimes = [];
for (let t = T.follow, last = null; t < T.payoff; t += 1 / 240) {
  const p = G.chamberPhase(shaftAngle(t), FOLLOW).phase;
  if (p !== last) { strokeTimes.push({ phase: p, t }); last = p; }
}

// ---- camera keyframes ---------------------------------------------------
const CAM = [
  // t, dist, yaw, pitch, targetY
  [0, 66, 0.5, 0.3, 1.6], [T.parts, 83, 0.18, 0.2, -1.6], [8, 83, -0.15, 0.2, -1.6], [T.follow, 80, 0, 0.16, -1.6],
  [22, 78, 0.12, 0.2, -1.6], [T.payoff, 82, -0.08, 0.18, -1.6], [T.end, 83, 0.25, 0.22, -1.6], [DURATION, 85, 0.32, 0.24, -1.6],
];
function camAt(t) {
  let i = 0;
  while (i < CAM.length - 2 && t > CAM[i + 1][0]) i++;
  const [t0, d0, y0, p0, g0] = CAM[i], [t1, d1, y1, p1, g1] = CAM[i + 1];
  const w = smooth((t - t0) / (t1 - t0));
  return { dist: lerp(d0, d1, w), yaw: lerp(y0, y1, w), pitch: lerp(p0, p1, w), targetY: lerp(g0, g1, w) };
}

// ---- text track ---------------------------------------------------------
const textEl = document.getElementById('text');
const track = [];
function text(cls, html, t0, t1, color) {
  const el = document.createElement('div');
  el.className = cls;
  el.innerHTML = html;
  if (color) el.querySelector('.title').style.color = color;
  textEl.appendChild(el);
  track.push({ el, t0, t1 });
}
const header = (kicker, title, t0, t1, color) =>
  text('hdr', `<div class="kicker">${kicker}</div><div class="title">${title}</div>`, t0, t1, color);
const caption = (html, t0, t1) => text('cap', html, t0, t1);

header('THE WANKEL ENGINE', 'No pistons.', -1, T.parts);
caption('No valves either. Just one spinning triangle.<br>Here’s how it works ↓', 0.4, T.parts);

header('HOW IT WORKS', 'The parts', T.parts, T.follow);
const PARTS = [
  { key: 'housing', t: T.parts + 0.2, html: '<b>Housing</b>: a fat oval, called an epitrochoid.' },
  { key: 'rotor', t: 5.2, html: '<b>Rotor</b>: a rounded triangle. Its 3 tips always touch the wall.' },
  { key: 'shaft', t: 7.2, html: '<b>Eccentric shaft</b>: the rotor rides on its off-centre lobe and turns it.' },
  { key: 'plugs', t: 9.2, html: '<b>Spark plugs</b>: they fire where the chamber is squeezed tightest.' },
  { key: 'ports', t: 11.0, html: '<b>Ports</b>: just holes in the wall. No valves needed.' },
];
PARTS.forEach((p, i) => caption(p.html, p.t, PARTS[i + 1]?.t ?? T.follow));

const STROKE = {
  intake: ['1 · Intake', 'The chamber grows past the intake port and <b>sucks in</b> air and fuel.'],
  compression: ['2 · Compress', 'The rotor keeps turning. The chamber shrinks and <b>squeezes</b> the mix.'],
  power: ['3 · Power', '<b>Spark!</b> The burning gas shoves the rotor around. That’s the power.'],
  exhaust: ['4 · Exhaust', 'The chamber shrinks again and <b>pushes out</b> the burnt gas.'],
};
strokeTimes.forEach((s, i) => {
  const t1 = strokeTimes[i + 1]?.t ?? T.payoff;
  const color = '#' + PHASE_COLOR[s.phase].getHexString();
  header('FOLLOW ONE FACE', STROKE[s.phase][0], s.t, t1, color);
  caption(STROKE[s.phase][1].replace('<b>', `<b style="color:${color}">`), s.t, t1);
});

header('NOW ALL TOGETHER', '3 faces at once', T.payoff, T.end);
caption('Every face does all 4 strokes in each turn of the rotor…', T.payoff + 0.2, 34.6);
caption('…so you get <b>3 power pulses</b> per rotor turn, and the shaft spins <b>3×</b> faster.', 34.6, T.end);

header('THE WANKEL ENGINE', 'Smooth &amp; compact', T.end, DURATION + 1);
caption('Light, smooth and loves to rev. Made famous by the Mazda RX-7 and RX-8.', T.end + 0.3, DURATION + 1);

function updateText(t) {
  for (const { el, t0, t1 } of track) {
    const o = Math.min(clamp01((t - t0) / 0.35), clamp01((t1 - t) / 0.35));
    el.style.opacity = o;
    el.style.transform = `translateY(${(1 - o) * 16}px)`;
    el.style.display = o > 0 ? '' : 'none';
  }
}

// ---- part tags + highlights ---------------------------------------------
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const partTags = {
  housing: [{ el: tag('Housing', 'tag pill'), p: V(-6.8, 8.1, D / 2), anchor: 'above' }],
  rotor: [{ el: tag('Rotor', 'tag pill'), p: V(3.9 * Math.cos(Math.PI / 3), 3.9 * Math.sin(Math.PI / 3), ROTOR_D / 2), obj: rotor }],
  shaft: [{ el: tag('Eccentric shaft', 'tag pill'), p: V(1.4, -0.3, D / 2 + 1.7), anchor: 'right' }],
  plugs: [{ el: tag('Spark plugs', 'tag pill'), p: V(plugTop.x + 1.6, plugTop.y - 0.6, 0), anchor: 'right', stays: true }],
  ports: [
    { el: tag('Intake', 'tag pill'), p: V(intakeEnd.x, intakeEnd.y - 2.6, 0), anchor: 'below', stays: true },
    { el: tag('Exhaust', 'tag pill'), p: V(exhaustEnd.x, exhaustEnd.y - 2.6, 0), anchor: 'below', stays: true },
  ],
};
const HI = new THREE.Color('#ffbe2e');
const highlightMats = {
  housing: [mat.housing], rotor: [mat.rotor], shaft: [mat.brass, mat.shaft],
  plugs: [mat.ceramic], ports: [portMats.intake, portMats.exhaust],
};

function updateParts(t) {
  PARTS.forEach((p, i) => {
    const t1 = PARTS[i + 1]?.t ?? T.follow;
    const on = Math.min(clamp01((t - p.t) / 0.3), clamp01((t1 + 0.1 - t) / 0.3));  // active window
    for (const m of highlightMats[p.key]) { m.emissive.copy(HI); m.emissiveIntensity = 0.32 * on; }
    for (const pt of partTags[p.key]) {
      const shown = t >= p.t;
      // non-staying tags leave when the parts tour ends; staying ones go quiet (no border)
      let o = clamp01((t - p.t) / 0.3);
      if (!pt.stays) o *= clamp01((T.follow - 0.2 - t) / 0.4);
      pt.el.style.opacity = shown ? o : 0;
      pt.el.style.borderColor = on > 0.5 ? '#ffbe2e' : 'transparent';
      pt.el.style.background = on > 0.5 ? 'rgba(9,13,20,0.78)' : 'transparent';
      if (o > 0) {
        const pop = 0.85 + 0.15 * smooth((t - p.t) / 0.25);
        const [x, y] = project(pt.p, pt.obj || undefined);
        place(pt.el, [x, y], pt.anchor);
        pt.el.style.transform += ` scale(${pop})`;
      }
    }
  });
}

// ---- chamber looks ------------------------------------------------------
const NEUTRAL = { color: new THREE.Color('#4a5874'), glow: 0.18, opacity: 0.55, label: 0, spark: true };
const DIM = { color: new THREE.Color('#38425a'), glow: 0.1, opacity: 0.42, label: 0, spark: false };
const mix = (a, b, w) => ({
  color: a.color.clone().lerp(b.color, w), glow: lerp(a.glow, b.glow, w),
  opacity: lerp(a.opacity, b.opacity, w), label: lerp(+a.label, +b.label, w), spark: w > 0.5 ? b.spark : a.spark,
});

function styleAt(t) {
  return (k, phase, progress) => {
    const full = phaseStyle(phase, progress);
    const fullNoLabel = { ...full, label: 0 };
    if (t < T.parts) return mix(fullNoLabel, NEUTRAL, ramp(t, T.parts - 0.4, T.parts + 0.4));
    if (t < T.follow - 0.8) return NEUTRAL;
    const followed = k === FOLLOW;
    if (t < T.payoff) {
      const w = ramp(t, T.follow - 0.8, T.follow);
      return followed ? mix(NEUTRAL, full, w) : mix(NEUTRAL, DIM, w);
    }
    return followed ? full : mix(DIM, full, ramp(t, T.payoff, T.payoff + 0.8));
  };
}

// ---- frame --------------------------------------------------------------
window.DURATION = DURATION;
window.renderFrame = (t) => {
  drawFrame({
    t,
    a: shaftAngle(t),
    cam: camAt(t),
    style: styleAt(t),
    flowOpacity: t < 10.8 ? 0.25 : 1,
    overlay: () => { updateText(t); updateParts(t); },
  });
};

await document.fonts.ready;
window.renderFrame(0);
window.READY = true;
