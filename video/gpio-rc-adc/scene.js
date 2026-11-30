// Deterministic scene for the 20 s GPIO -> RC -> ADC explainer.
// window.renderAt(t) paints the whole frame from t alone; no clock, no animation loop
// while capturing. Tools/gen_gpio_rc_adc_video.py drives it frame by frame.
import * as THREE from 'three';

const DATA = window.GPIO_RC_DATA;
if (!DATA) throw new Error('GPIO_RC_DATA missing: run tools/gen_gpio_rc_adc_video.py --check');

const DURATION = DATA.duration;
const CUES = DATA.cues;
const SAMPLES = DATA.samples;           // { t: ms[], vin: V[], vout: V[] }
const CIRCUIT = DATA.circuit;
const CAPTURE = new URLSearchParams(location.search).has('capture');
if (CAPTURE) document.body.classList.add('capture');

const CYAN = 0x38bdf8;
const AMBER = 0xfbbf24;
const GREEN = 0x34d399;
const RED = 0xfb7185;
const PLATE = 0x0b2033;
const COPPER = 0xc27a3a;

const FULL_SCALE = (1 << CIRCUIT.adc_bits) - 1;
const SAMPLE_V = CIRCUIT.vcc * (1 - Math.exp(-CIRCUIT.sample_ms / CIRCUIT.tau_ms));
const SETTLED_V = CIRCUIT.vcc * (1 - Math.exp(-CIRCUIT.settled_ms / CIRCUIT.tau_ms));
const CODE_SAMPLE = Math.round((SAMPLE_V / CIRCUIT.vcc) * FULL_SCALE);
const CODE_SETTLED = Math.round((SETTLED_V / CIRCUIT.vcc) * FULL_SCALE);

const canvas = document.getElementById('scene');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.setSize(canvas.clientWidth || 730, canvas.clientHeight || 358, false);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(33, (canvas.clientWidth || 730) / (canvas.clientHeight || 358), 0.1, 120);
camera.position.set(13.4, 12.1, 15.3);
camera.lookAt(0, 0, 0.9);

scene.add(new THREE.HemisphereLight(0xbfe8ff, 0x06111f, 1.05));
const key = new THREE.DirectionalLight(0xffffff, 2.3);
key.position.set(10, 16, 8);
scene.add(key);
const rim = new THREE.DirectionalLight(0x38bdf8, 0.85);
rim.position.set(-12, 7, -9);
scene.add(rim);

const std = (color, opts = {}) => new THREE.MeshStandardMaterial({
  color,
  roughness: 0.62,
  metalness: 0.18,
  ...opts,
});
const glow = (color, intensity = 1.6) => new THREE.MeshStandardMaterial({
  color: 0x08131f,
  emissive: color,
  emissiveIntensity: intensity,
  roughness: 0.35,
  metalness: 0.1,
});

function box(w, h, d, x, y, z, material) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  mesh.position.set(x, y, z);
  scene.add(mesh);
  return mesh;
}
function edged(mesh, color = CYAN, opacity = 0.35) {
  const line = new THREE.LineSegments(
    new THREE.EdgesGeometry(mesh.geometry),
    new THREE.LineBasicMaterial({ color, transparent: true, opacity }),
  );
  mesh.add(line);
  return line;
}
function wire(a, b, color = COPPER, radius = 0.055, parent = scene) {
  const va = new THREE.Vector3(...a);
  const vb = new THREE.Vector3(...b);
  const dir = new THREE.Vector3().subVectors(vb, va);
  const mesh = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, dir.length(), 12),
    std(color, { roughness: 0.4, metalness: 0.65 }),
  );
  mesh.position.copy(va).addScaledVector(dir, 0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize());
  parent.add(mesh);
  return mesh;
}
function pad(x, z, color = COPPER, r = 0.16) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 0.05, 20), std(color, { metalness: 0.7, roughness: 0.35 }));
  mesh.position.set(x, 0.03, z);
  scene.add(mesh);
  return mesh;
}

// ---------- PCB ----------
const board = box(21, 0.3, 10.6, 0, -0.16, 0, std(0x0a2434, { roughness: 0.85, metalness: 0.05 }));
edged(board, 0x155e75, 0.55);
const grid = new THREE.GridHelper(20.4, 24, 0x155e75, 0x0e3a4c);
grid.position.y = 0.002;
grid.material.transparent = true;
grid.material.opacity = 0.28;
scene.add(grid);

// ---------- STM32 ----------
const mcu = box(3.8, 1.15, 3.1, -6.6, 0.6, 0, std(0x101c2b, { roughness: 0.5, metalness: 0.35 }));
edged(mcu, CYAN, 0.5);
box(2.9, 0.06, 2.2, -6.6, 1.2, 0, std(0x0b2233, { roughness: 0.25, metalness: 0.5 }));
for (let i = 0; i < 4; i += 1) {
  const z = -1.05 + i * 0.7;
  box(0.34, 0.16, 0.5, -4.6, 0.32, z, std(0xb8c7d9, { metalness: 0.8, roughness: 0.25 }));
}
// PB0 drives the RC node; PA0/ADC_IN0 is the high-Z sense pin (see README).
pad(-4.25, 0, 0xe2e8f0, 0.14);
const pb0 = new THREE.Mesh(new THREE.SphereGeometry(0.2, 20, 16), glow(CYAN, 0.4));
pb0.position.set(-4.25, 0.24, 0);
scene.add(pb0);
const pb0Ring = new THREE.Mesh(new THREE.TorusGeometry(0.5, 0.04, 10, 40), glow(CYAN, 1.6));
pb0Ring.rotation.x = -Math.PI / 2;
pb0Ring.position.set(-4.25, 0.26, 0);
pb0Ring.visible = false;
scene.add(pb0Ring);

// ---------- Resistor ----------
const resistor = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 1.9, 24), std(0xb98a52, { roughness: 0.55 }));
resistor.rotation.z = Math.PI / 2;
resistor.position.set(-2.05, 0.3, 0);
scene.add(resistor);
for (const offset of [-0.55, 0.1, 0.62]) {
  const band = new THREE.Mesh(new THREE.CylinderGeometry(0.365, 0.365, 0.16, 24), std(0x1f2937, { roughness: 0.4 }));
  band.rotation.z = Math.PI / 2;
  band.position.set(-2.05 + offset, 0.3, 0);
  scene.add(band);
}
wire([-4.1, 0.24, 0], [-3.0, 0.3, 0], COPPER, 0.07);
wire([-1.1, 0.3, 0], [0.8, 0.3, 0], COPPER, 0.07);

// ---------- RC node ----------
const node = new THREE.Mesh(new THREE.SphereGeometry(0.17, 20, 16), glow(AMBER, 0.6));
node.position.set(0.8, 0.3, 0);
scene.add(node);
const nodeRing = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.03, 10, 40), glow(AMBER, 1.2));
nodeRing.rotation.x = -Math.PI / 2;
nodeRing.position.set(0.8, 0.32, 0);
scene.add(nodeRing);
wire([0.8, 0.3, 0], [0.8, 0.3, 2.05], COPPER, 0.07);
wire([0.8, 0.3, 0], [4.35, 0.3, 0], COPPER, 0.07);

// ---------- Capacitor (two plates, charge fill between) ----------
const capA = box(1.35, 1.05, 0.09, 0.8, 0.68, 2.1, std(0x9fb3c8, { metalness: 0.75, roughness: 0.3 }));
const capB = box(1.35, 1.05, 0.09, 0.8, 0.68, 3.05, std(0x9fb3c8, { metalness: 0.75, roughness: 0.3 }));
edged(capA, AMBER, 0.4);
edged(capB, AMBER, 0.4);
const fillGeo = new THREE.BoxGeometry(1.15, 0.92, 0.78);
fillGeo.translate(0, 0.46, 0);
const fill = new THREE.Mesh(fillGeo, glow(CYAN, 0.15));
fill.position.set(0.8, 0.14, 2.58);
scene.add(fill);
wire([0.8, 0.3, 3.05], [0.8, 0.3, 4.15], COPPER, 0.07);
pad(0.8, 4.15, 0xe2e8f0, 0.15);

// ---------- ADC ----------
const adc = box(2.6, 1.0, 2.4, 5.85, 0.55, 0, std(0x0e2a24, { roughness: 0.55, metalness: 0.3 }));
edged(adc, GREEN, 0.6);
const adcScreen = box(1.6, 0.06, 1.35, 5.85, 1.08, 0, std(0x062019, { roughness: 0.2 }));
const adcRing = new THREE.Mesh(new THREE.TorusGeometry(0.95, 0.05, 10, 48), glow(GREEN, 1.4));
adcRing.rotation.x = -Math.PI / 2;
adcRing.position.set(5.85, 0.14, 0);
scene.add(adcRing);
wire([4.35, 0.3, 0], [5.85, 0.3, 0], COPPER, 0.07);

// ---------- charge particles ----------
const chargePath = new THREE.CatmullRomCurve3([
  new THREE.Vector3(-0.9, 0.32, 0),
  new THREE.Vector3(0.8, 0.32, 0),
  new THREE.Vector3(0.8, 0.32, 1.35),
  new THREE.Vector3(0.8, 0.62, 2.1),
]);
const particles = [];
for (let i = 0; i < 12; i += 1) {
  const p = new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 10), glow(AMBER, 1.8));
  scene.add(p);
  particles.push(p);
}

// ---------- HTML labels ----------
const labelDefs = [
  ['label-mcu', new THREE.Vector3(-6.6, 1.55, 0), [0, 0]],
  ['label-pb0', new THREE.Vector3(-4.25, 0.75, 0), [-52, 26]],
  ['label-r', new THREE.Vector3(-2.05, 0.95, 0), [32, -16]],
  ['label-c', new THREE.Vector3(0.8, 1.65, 2.6), [0, 0]],
  ['label-adc', new THREE.Vector3(5.85, 1.55, 0), [0, 0]],
  ['label-gnd', new THREE.Vector3(0.8, 0.45, 4.6), [0, 0]],
].map(([id, anchor, offset]) => ({ el: document.getElementById(id), anchor, offset }));
const project = new THREE.Vector3();
function updateLabels() {
  camera.updateMatrixWorld();
  const w = canvas.clientWidth || 730;
  const h = canvas.clientHeight || 358;
  for (const { el, anchor, offset } of labelDefs) {
    project.copy(anchor).project(camera);
    const x = (project.x * 0.5 + 0.5) * w + offset[0];
    const y = (-project.y * 0.5 + 0.5) * h + offset[1];
    el.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
  }
}

// ---------- chart ----------
const SVG = 'http://www.w3.org/2000/svg';
const chart = document.getElementById('chart');
const CW = 438;
const CH = 200;
const ML = 42;
const MR = 12;
const MT = 14;
const MB = 28;
const PW = CW - ML - MR;
const PH = CH - MT - MB;
const TX = (ms) => ML + (ms / 50) * PW;
const VY = (v) => MT + (1 - Math.min(v, 3.6) / 3.6) * PH;

function svg(tag, attrs = {}, parent = chart) {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  parent.appendChild(node);
  return node;
}

for (const v of [0, 1, 2, 3, 3.3]) {
  svg('line', { x1: ML, x2: CW - MR, y1: VY(v), y2: VY(v), stroke: 'rgba(148,163,184,0.16)', 'stroke-width': 1 });
  svg('text', { x: ML - 8, y: VY(v) + 3.5, fill: '#7f95a9', 'font-size': 11, 'text-anchor': 'end', 'font-family': 'ui-monospace, monospace' }).textContent = v.toFixed(1);
}
for (const ms of [0, 10, 20, 30, 40]) {
  svg('text', { x: TX(ms), y: CH - 10, fill: '#7f95a9', 'font-size': 11, 'text-anchor': 'middle', 'font-family': 'ui-monospace, monospace' }).textContent = `${ms}`;
}
svg('text', { x: CW - MR, y: CH - 10, fill: '#7f95a9', 'font-size': 11, 'text-anchor': 'end', 'font-family': 'ui-monospace, monospace' }).textContent = '50 ms';
svg('text', { x: ML - 8, y: MT - 4, fill: '#5f778c', 'font-size': 11, 'text-anchor': 'end' }).textContent = 'V';

const linePath = (values, startMs, endMs) => {
  const step = Math.max(1, Math.floor(SAMPLES.t.length / 420));
  const points = [];
  for (let i = 0; i < SAMPLES.t.length; i += step) {
    const ms = SAMPLES.t[i];
    if (ms < startMs || ms > endMs) continue;
    points.push(`${TX(ms).toFixed(2)},${VY(values[i]).toFixed(2)}`);
  }
  const last = SAMPLES.t.length - 1;
  if (endMs >= SAMPLES.t[last]) points.push(`${TX(SAMPLES.t[last]).toFixed(2)},${VY(values[last]).toFixed(2)}`);
  return points.length ? `M${points.join('L')}` : '';
};

const gpioPath = svg('path', {
  id: 'gpio-trace',
  d: `M${TX(0)},${VY(0)} L${TX(0.5)},${VY(0)} L${TX(0.5)},${VY(3.3)} L${TX(50)},${VY(3.3)}`,
  fill: 'none', stroke: 'rgba(56,189,248,0.55)', 'stroke-width': 1.6, 'stroke-dasharray': '4 3',
});
const rcGhost = svg('path', { d: linePath(SAMPLES.vout, 0, 50), fill: 'none', stroke: 'rgba(251,191,36,0.28)', 'stroke-width': 1.6 });
const rcLive = svg('path', { fill: 'none', stroke: '#fbbf24', 'stroke-width': 2.4, 'stroke-linecap': 'round' });

const markers = new Map();
for (const [ms, label, anchor, dx, dy] of [
  [10, 'τ', 'end', -7, 0],
  [15, '15 ms 采样', 'start', 7, 0],
  [50, '5τ', 'end', -7, 0],
]) {
  svg('line', { x1: TX(ms), x2: TX(ms), y1: VY(0), y2: VY(3.3), stroke: 'rgba(148,163,184,0.35)', 'stroke-width': 1, 'stroke-dasharray': '3 4' });
  const text = svg('text', {
    x: TX(ms) + dx, y: VY(3.3) + 12,
    fill: '#93a9bd', 'font-size': 11, 'text-anchor': anchor, 'font-family': 'ui-monospace, monospace',
  });
  text.textContent = label;
  markers.set(ms, text);
}
const playLine = svg('line', { y1: VY(0), y2: VY(3.3), stroke: 'rgba(238,248,255,0.55)', 'stroke-width': 1 });
const playDot = svg('circle', { r: 4, fill: '#fbbf24', stroke: '#07111f', 'stroke-width': 1.5 });
const gpioDot = svg('circle', { r: 3, fill: '#38bdf8', stroke: '#07111f', 'stroke-width': 1.2 });
const sampleDot = svg('circle', { cx: TX(15), cy: VY(SAMPLE_V), r: 3.2, fill: '#34d399' });

// ---------- time -> electrical time ----------
function simMsAt(t) {
  if (t <= 3.8) return 0;
  if (t < 7.2) return ((t - 3.8) / 3.4) * 5;
  if (t < 9.6) return 5 + ((t - 7.2) / 2.4) * 5;
  if (t < 11.2) return 10; // hold tau so 63.2% is readable
  if (t < 13.6) return 10 + ((t - 11.2) / 2.4) * 5;
  if (t < 15.8) return 15; // hold the sample instant so the ADC readout is readable
  if (t < 18.2) return 15 + ((t - 15.8) / 2.4) * 35;
  return 50; // settled: 5 tau
}
function voltageAt(ms) {
  const t = SAMPLES.t;
  if (ms <= t[0]) return SAMPLES.vout[0];
  if (ms >= t[t.length - 1]) return SAMPLES.vout[t.length - 1];
  let lo = 0;
  let hi = t.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (t[mid] <= ms) lo = mid;
    else hi = mid;
  }
  const span = t[hi] - t[lo] || 1;
  const f = (ms - t[lo]) / span;
  return SAMPLES.vout[lo] + (SAMPLES.vout[hi] - SAMPLES.vout[lo]) * f;
}
function cueAt(t) {
  let found = CUES[0];
  for (const cue of CUES) if (t >= cue.start) found = cue;
  return found;
}
const fmtTime = (s) => {
  const total = Math.max(0, Math.floor(s));
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
};

// ---------- DOM refs ----------
const dom = {
  title: document.getElementById('title'),
  kicker: document.getElementById('kicker'),
  subtitle: document.getElementById('subtitle-text'),
  takeaway: document.getElementById('takeaway-text'),
  voltage: document.getElementById('voltage'),
  voltageNote: document.getElementById('voltage-note'),
  adc: document.getElementById('adc'),
  adcNote: document.getElementById('adc-note'),
  timecode: document.getElementById('timecode'),
  steps: [...document.querySelectorAll('.step')],
};

// ---------- per-frame paint ----------
function renderAt(tIn) {
  const t = Math.min(Math.max(tIn, 0), DURATION);
  const simMs = simMsAt(t);
  const v = voltageAt(simMs);
  const ratio = Math.min(v / CIRCUIT.vcc, 1);
  const stepOn = t >= 0.8;

  // GPIO step stays at PB0; the RC node only lights up once charge moves.
  pb0.material.emissiveIntensity = stepOn ? 1.9 : 0.15;
  pb0.scale.setScalar(stepOn ? 1.12 : 0.78);
  const stepK = stepOn ? Math.min(1, Math.max(0, (t - 0.8) / 1.1)) : 0;
  pb0Ring.visible = stepOn && stepK < 1;
  if (pb0Ring.visible) {
    pb0Ring.scale.setScalar(0.6 + stepK * 2.4);
    pb0Ring.material.emissiveIntensity = 2.4 * (1 - stepK);
  }
  const charging = simMs > 0.2;
  nodeRing.visible = charging;
  if (charging) {
    const chargePhase = (simMs % 2.5) / 2.5;
    nodeRing.scale.setScalar(1 + chargePhase * 0.65);
    nodeRing.material.emissiveIntensity = 0.35 + ratio * 1.4;
  }
  node.material.emissiveIntensity = charging ? 0.4 + ratio * 1.2 : 0.15;
  resistor.material.emissive.setHex(AMBER);
  resistor.material.emissiveIntensity = stepOn ? 0.12 + ratio * 0.12 : 0;

  // capacitor fill level; no fill before the node actually charges
  fill.visible = charging;
  fill.scale.y = Math.max(0.02, ratio);
  fill.material.emissiveIntensity = charging ? 0.25 + ratio * 1.4 : 0;

  // charge particles
  const moving = simMs > 0.05;
  for (let i = 0; i < particles.length; i += 1) {
    const p = particles[i];
    p.visible = moving;
    if (!moving) continue;
    const u = (simMs * 0.11 + i / particles.length) % 1;
    const pos = chargePath.getPointAt(u);
    p.position.copy(pos);
    p.material.emissiveIntensity = 0.8 + 1.4 * (1 - u);
    p.scale.setScalar(0.75 + 0.5 * (1 - u));
  }

  // Two ADC beats: an immediate sample in the hook (red, still 0 V),
  // then the real 15 ms sample pulse (green).
  const local = Math.max(0, t - 11.6);
  const sampleFail = t >= 1.25 && t < 2.55;
  const sampling = t >= 11.2 && t < 15.8;
  adcRing.visible = sampleFail || sampling;
  if (sampleFail) {
    const k = ((t - 1.25) % 0.65) / 0.65;
    adcRing.scale.setScalar(0.7 + k * 1.5);
    adcRing.material.emissive.setHex(RED);
    adcRing.material.emissiveIntensity = 2.2 * (1 - k);
    adcScreen.material.emissive.setHex(RED);
    adcScreen.material.emissiveIntensity = 0.55 + 0.3 * Math.sin((t - 1.25) * 14);
  } else if (sampling) {
    const k = (local % 0.9) / 0.9;
    adcRing.scale.setScalar(0.7 + k * 1.5);
    adcRing.material.emissive.setHex(GREEN);
    adcRing.material.emissiveIntensity = 2.2 * (1 - k);
    adcScreen.material.emissive.setHex(GREEN);
    adcScreen.material.emissiveIntensity = 0.55 + 0.3 * Math.sin(local * 8);
  } else {
    adcScreen.material.emissive.setHex(GREEN);
    adcScreen.material.emissiveIntensity = 0.05;
  }

  // headline / subtitle / takeaway
  const cue = cueAt(t);
  if (dom.title.textContent !== cue.title) dom.title.textContent = cue.title;
  if (dom.kicker.textContent !== cue.kicker) dom.kicker.textContent = cue.kicker;
  if (dom.subtitle.textContent !== cue.subtitle) dom.subtitle.textContent = cue.subtitle;
  if (dom.takeaway.textContent !== cue.takeaway) dom.takeaway.textContent = cue.takeaway;
  const stepIndex = cue.step ?? 0;
  dom.steps.forEach((el, i) => el.classList.toggle('active', i === stepIndex));

  // readouts
  dom.voltage.textContent = `${v.toFixed(3)} V`;
  const code = Math.round((v / CIRCUIT.vcc) * FULL_SCALE);
  dom.adc.textContent = stepOn ? String(code) : '—';
  dom.adc.classList.toggle('warn', sampleFail);
  dom.adcNote.classList.toggle('warn', sampleFail);
  dom.voltageNote.textContent = !stepOn
    ? '等待 GPIO 拉高'
    : v < 0.0005
      ? 'PB0 已拉高，节点仍为 0 V'
      : simMs < 9.9
        ? `已充电 ${(ratio * 100).toFixed(1)}%`
        : simMs < 10.1
          ? `1τ · ${(ratio * 100).toFixed(1)}%`
          : simMs < 14.9
            ? `约 ${(simMs / CIRCUIT.tau_ms).toFixed(2)}τ · 继续充电`
            : simMs < 15.1
              ? '15 ms 采样点 · 保持读数'
              : simMs < 49
                ? `约 ${(simMs / CIRCUIT.tau_ms).toFixed(2)}τ · 继续充电`
                : `≈ 5τ · ${(ratio * 100).toFixed(1)}% 接近稳定`;
  if (!stepOn) {
    dom.adcNote.textContent = 'Vref = 3.3 V';
  } else if (sampleFail) {
    dom.adcNote.textContent = '立即采样：0 码（节点未充电）';
  } else if (simMs >= CIRCUIT.settled_ms) {
    dom.adcNote.textContent = `比 15 ms 采样高 ${CODE_SETTLED - CODE_SAMPLE} 码`;
  } else if (code === 0) {
    dom.adcNote.textContent = '立即采样仍为 0 码';
  } else {
    dom.adcNote.textContent = `采样值 = V / ${CIRCUIT.vcc} × ${FULL_SCALE}`;
  }
  dom.timecode.textContent = `${fmtTime(t)} / ${fmtTime(DURATION)}`;

  // chart
  rcLive.setAttribute('d', linePath(SAMPLES.vout, 0, simMs));
  playLine.setAttribute('x1', TX(simMs));
  playLine.setAttribute('x2', TX(simMs));
  playDot.setAttribute('cx', TX(simMs));
  playDot.setAttribute('cy', VY(v));
  gpioDot.setAttribute('cx', TX(simMs));
  gpioDot.setAttribute('cy', VY(CIRCUIT.vcc));
  gpioDot.setAttribute('opacity', stepOn ? 1 : 0);
  gpioPath.setAttribute('opacity', stepOn ? 1 : 0);
  markers.get(10).setAttribute('fill', simMs >= 10 ? '#fcd34d' : '#93a9bd');
  markers.get(15).setAttribute('fill', simMs >= 15 ? '#6ee7b7' : '#93a9bd');
  markers.get(50).setAttribute('fill', simMs >= 50 ? '#6ee7b7' : '#93a9bd');
  sampleDot.setAttribute('opacity', simMs >= 15 ? 1 : 0.65);

  renderer.render(scene, camera);
  updateLabels();
}

window.renderAt = renderAt;
window.videoInfo = { duration: DURATION, fps: DATA.fps, width: DATA.width, height: DATA.height };

if (CAPTURE) {
  renderAt(0);
} else {
  const started = performance.now();
  const loop = (now) => {
    renderAt(((now - started) / 1000) % DURATION);
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
}

document.fonts.ready.then(() => {
  if (CAPTURE) renderAt(0);
  window.videoReady = true;
});
