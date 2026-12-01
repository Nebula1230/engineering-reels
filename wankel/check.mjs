// Numerical sanity checks on the kinematics before rendering anything.
import * as G from './geometry.js';

const housing = G.housingCurve(2000);
const inside = ([x, y]) => {
  let c = false;
  for (let i = 0, j = housing.length - 1; i < housing.length; j = i++) {
    const [xi, yi] = housing[i], [xj, yj] = housing[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
  }
  return c;
};
const distToWall = (p) => Math.min(...housing.map(([x, y]) => Math.hypot(x - p[0], y - p[1])));

// 1. apexes on the wall
let apexErr = 0;
for (let i = 0; i < 300; i++) {
  const a = (i / 300) * 3 * G.TAU;
  for (let k = 0; k < 3; k++) {
    const [x, y] = G.toWorld([[G.R * Math.cos((k * G.TAU) / 3), G.R * Math.sin((k * G.TAU) / 3)]], a)[0];
    const [hx, hy] = G.housingPoint(G.apexAngle(a, k));
    apexErr = Math.max(apexErr, Math.hypot(x - hx, y - hy));
  }
}
console.log('max apex-to-wall error:', apexErr.toExponential(2));

// 2. flanks never cross the wall; report min clearance (away from the apex tips)
let minClear = Infinity, crossings = 0;
const local = [];
for (let k = 0; k < 3; k++) local.push(...G.flankLocal(k, 60).slice(6, -6));
for (let i = 0; i < 360; i++) {
  const a = (i / 360) * 3 * G.TAU;
  for (const p of G.toWorld(local, a)) {
    if (!inside(p)) crossings++;
    else minClear = Math.min(minClear, distToWall(p));
  }
}
console.log('flank points outside housing:', crossings, '| min flank clearance:', minClear.toFixed(3));

// 3. volume extrema line up with the phase boundaries
const vols = [];
for (let i = 0; i < 720; i++) {
  const a = (i / 720) * 3 * G.TAU;          // one full rotor turn
  vols.push({ a, v: G.polygonAreaCentroid(G.chamberPolygon(a, 0)).area, ...G.chamberPhase(a, 0) });
}
const min = vols.reduce((m, x) => (x.v < m.v ? x : m)), max = vols.reduce((m, x) => (x.v > m.v ? x : m));
console.log(`chamber area min ${min.v.toFixed(2)} @ ${(min.ang * 180 / Math.PI).toFixed(1)}°, max ${max.v.toFixed(2)} @ ${(max.ang * 180 / Math.PI).toFixed(1)}° (0=ports, 180=spark)`);
console.log('compression ratio (2D):', (max.v / min.v).toFixed(2));
const seq = [];
for (const x of vols) if (seq.at(-1) !== x.phase) seq.push(x.phase);
console.log('phase sequence over one rotor turn:', seq.join(' -> '));
