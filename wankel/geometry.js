// Exact Wankel kinematics, shared by the renderer (browser) and check.mjs (node).
//
// Base frame: housing major axis along x. Shaft angle `a` (radians).
//   rotor centre      = e * (cos a, sin a)            (orbits on the eccentric)
//   rotor orientation = a / 3                         (rotor turns 1x per 3 shaft turns)
//   apex k            = centre + R * dir(a/3 + 2πk/3)
// Substituting θ = a/3 + 2πk/3 gives  e·dir(3θ) + R·dir(θ): the epitrochoid,
// so the apexes ride exactly on the housing wall.

export const R = 7;      // generating radius (centre -> apex)
export const E = 1;      // eccentricity
export const FLANK_SAG = 0.95; // flank bulge (sagitta) — validated by check.mjs

export const TAU = Math.PI * 2;

export function housingPoint(t) {
  return [E * Math.cos(3 * t) + R * Math.cos(t), E * Math.sin(3 * t) + R * Math.sin(t)];
}

export function housingCurve(n = 720) {
  const pts = [];
  for (let i = 0; i < n; i++) pts.push(housingPoint((i / n) * TAU));
  return pts;
}

export function rotorCentre(a) {
  return [E * Math.cos(a), E * Math.sin(a)];
}

export function apexAngle(a, k) {
  return a / 3 + (k * TAU) / 3;
}

// Flank between apex k and k+1 in rotor-local coordinates (rotor at origin, orientation 0),
// as a circular arc with sagitta FLANK_SAG. Returns n+1 points from apex k to apex k+1.
export function flankLocal(k, n = 48) {
  const p0 = [R * Math.cos((k * TAU) / 3), R * Math.sin((k * TAU) / 3)];
  const p1 = [R * Math.cos(((k + 1) * TAU) / 3), R * Math.sin(((k + 1) * TAU) / 3)];
  const half = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 2;
  const s = FLANK_SAG;
  const rad = (half * half + s * s) / (2 * s);
  const midAng = ((k + 0.5) * TAU) / 3;          // outward direction of this flank
  const chordMidDist = R / 2;                      // chord midpoint distance from centre
  const cDist = chordMidDist + s - rad;            // arc centre along midAng (negative = behind)
  const cx = cDist * Math.cos(midAng), cy = cDist * Math.sin(midAng);
  const a0 = Math.atan2(p0[1] - cy, p0[0] - cx);
  let a1 = Math.atan2(p1[1] - cy, p1[0] - cx);
  while (a1 < a0) a1 += TAU;
  const pts = [];
  for (let i = 0; i <= n; i++) {
    const t = a0 + ((a1 - a0) * i) / n;
    pts.push([cx + rad * Math.cos(t), cy + rad * Math.sin(t)]);
  }
  return pts;
}

// Full rotor outline in local coords (closed, CCW).
export function rotorOutlineLocal(n = 48) {
  const pts = [];
  for (let k = 0; k < 3; k++) pts.push(...flankLocal(k, n).slice(0, -1));
  return pts;
}

export function toWorld(local, a) {
  const [cx, cy] = rotorCentre(a);
  const r = a / 3, c = Math.cos(r), s = Math.sin(r);
  return local.map(([x, y]) => [cx + x * c - y * s, cy + x * s + y * c]);
}

// Chamber k: gas between flank k (apex k -> apex k+1) and the housing wall.
// Polygon = housing arc from apex k to apex k+1, then flank back from apex k+1 to apex k.
export function chamberPolygon(a, k, n = 64) {
  const t0 = apexAngle(a, k);
  const wall = [];
  for (let i = 0; i <= n; i++) wall.push(housingPoint(t0 + ((TAU / 3) * i) / n));
  const flank = toWorld(flankLocal(k, n), a).reverse();
  return [...wall, ...flank.slice(1, -1)];
}

export function polygonAreaCentroid(pts) {
  let A = 0, cx = 0, cy = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[(i + 1) % pts.length];
    const f = x0 * y1 - x1 * y0;
    A += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f;
  }
  A /= 2;
  return { area: Math.abs(A), cx: cx / (6 * A), cy: cy / (6 * A) };
}

// Phase from where the chamber sits (base frame, CCW rotation):
//   ports at -90° (minimum volume, overlap), spark plugs at +90° (compression TDC).
export const PHASES = ['intake', 'compression', 'power', 'exhaust'];
export function chamberPhase(a, k) {
  const { cx, cy } = polygonAreaCentroid(chamberPolygon(a, k, 32));
  let ang = Math.atan2(cy, cx) + Math.PI / 2;     // 0 at the ports
  ang = ((ang % TAU) + TAU) % TAU;
  return { phase: PHASES[Math.floor(ang / (Math.PI / 2))], progress: (ang % (Math.PI / 2)) / (Math.PI / 2), ang };
}
