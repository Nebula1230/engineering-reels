// 15 s seamless loop: 6 shaft turns (2 rotor turns), gentle camera sway.
import * as THREE from 'three';
import * as G from './geometry.js';
import { drawFrame, tag, place, project, intakeEnd, exhaustEnd, plugTop } from './scene.js';

const DURATION = 15, SHAFT_REVS = 6;
const partTags = [
  { el: tag('Intake'), p: new THREE.Vector3(intakeEnd.x, intakeEnd.y - 2.6, 0), anchor: 'below' },
  { el: tag('Exhaust'), p: new THREE.Vector3(exhaustEnd.x, exhaustEnd.y - 2.6, 0), anchor: 'below' },
  { el: tag('Spark plugs'), p: new THREE.Vector3(plugTop.x + 1.6, plugTop.y - 0.6, 0), anchor: 'right' },
];

window.DURATION = DURATION;
window.renderFrame = (t) => {
  const u = (t % DURATION) / DURATION;
  drawFrame({
    t,
    a: u * SHAFT_REVS * G.TAU,
    cam: { dist: 83, yaw: 0.36 * Math.sin(u * G.TAU), pitch: 0.2 + 0.05 * Math.sin(u * G.TAU * 2) },
    overlay: () => { for (const pt of partTags) place(pt.el, project(pt.p), pt.anchor); },
  });
};

await document.fonts.ready;
window.renderFrame(0);
window.READY = true;
