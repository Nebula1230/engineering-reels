// Compares the Python port (wankel_geom.py) with geometry.js at random shaft angles.
import { execFileSync } from 'node:child_process';
import * as G from '../geometry.js';

const angles = Array.from({ length: 25 }, (_, i) => i * 0.7377);
const py = `
import json, sys; sys.path.insert(0, '${new URL('.', import.meta.url).pathname}')
import wankel_geom as W
out = []
for a in ${JSON.stringify(angles)}:
    for k in range(3):
        A, cx, cy = W.area_centroid(W.chamber_polygon(a, k, 80))
        ph, pr, _ = W.chamber_phase(a, k)
        out.append([A, cx, cy, ph, pr])
print(json.dumps(out))`;
const P = JSON.parse(execFileSync('python3', ['-c', py]).toString());
let maxErr = 0, phaseMismatch = 0, i = 0;
for (const a of angles) for (let k = 0; k < 3; k++, i++) {
  const { area, cx, cy } = G.polygonAreaCentroid(G.chamberPolygon(a, k, 80));
  const { phase, progress } = G.chamberPhase(a, k);
  const [A, pcx, pcy, ph, pr] = P[i];
  maxErr = Math.max(maxErr, Math.abs(A - area), Math.abs(cx - pcx), Math.abs(cy - pcy), Math.abs(pr - progress));
  if (ph !== phase) phaseMismatch++;
}
console.log(`compared ${i} chambers: max abs diff ${maxErr.toExponential(2)}, phase mismatches ${phaseMismatch}`);
