// Deterministic SVG whiteboard scene for the 20 s GPIO -> RC -> ADC explainer.
// window.renderAt(t) paints the whole frame from t alone: no timers, no rAF,
// no clock reads while capturing. The annotation drives mask choreography;
// the electrical readouts mirror video/scene.js exactly.
(function () {
  'use strict';

  var CAPTURE = new URLSearchParams(location.search).has('capture');
  if (CAPTURE) document.body.classList.add('capture');

  var DATA = window.GPIO_RC_DATA || null;
  var CUES = DATA ? DATA.cues : [];
  var SAMPLES = DATA ? DATA.samples : { t: [], vout: [] };
  var CIRCUIT = DATA ? DATA.circuit : { vcc: 3.3, tau_ms: 10, adc_bits: 12, sample_ms: 15, settled_ms: 50 };
  var DURATION = DATA ? DATA.duration : 20;
  var FPS = DATA ? DATA.fps : 30;
  var WIDTH = DATA ? DATA.width : 1280;
  var HEIGHT = DATA ? DATA.height : 720;
  var TIMING = DATA && DATA.timing ? DATA.timing : null;
  var FX = DATA && DATA.effects ? DATA.effects : { stepOn: 0.8, sampleFail: [1.25, 2.55], sampling: [11.2, 15.8], chargeStart: 3.8 };
  var FULL_SCALE = (1 << CIRCUIT.adc_bits) - 1;
  var CODE_SAMPLE = Math.round(((CIRCUIT.vcc * (1 - Math.exp(-CIRCUIT.sample_ms / CIRCUIT.tau_ms))) / CIRCUIT.vcc) * FULL_SCALE);
  var CODE_SETTLED = Math.round(((CIRCUIT.vcc * (1 - Math.exp(-CIRCUIT.settled_ms / CIRCUIT.tau_ms))) / CIRCUIT.vcc) * FULL_SCALE);
  var SVG_NS = 'http://www.w3.org/2000/svg';
  var INK_SHARE = 2 / 3;

  var ann = null;
  var items = [];
  var penNode = document.getElementById('pen');
  var defs = document.getElementById('stage-defs');
  var layer = document.getElementById('art-layer');
  var fxLayer = document.getElementById('fx-layer');
  var progressFill = document.getElementById('progress-fill');
  var chargeGuides = [];
  var chargeParticles = [];
  var traces = [];
  var pulseFail = null;
  var pulseSample = null;
  var activeHighlight = null;
  var fxState = { progress: 0, chargeParticles: 0, pulse: null, traces: {} };
  var penShape = null;
  var penLength = 0;
  var lastPen = { x: -1, y: -1, visible: false, phase: null, progress: 0 };
  var penTrail = null;
  var inkDrops = [];
  var fxLabels = [];

  var dom = {
    title: document.getElementById('title'),
    kicker: document.getElementById('kicker'),
    subtitle: document.getElementById('subtitle-text'),
    takeaway: document.getElementById('takeaway-text'),
    voltage: document.getElementById('voltage'),
    voltageNote: document.getElementById('voltage-note'),
    adc: document.getElementById('adc'),
    adcNote: document.getElementById('adc-note'),
    timecode: document.getElementById('timecode'),
    seriesLabel: document.getElementById('series-label'),
    durationLabel: document.getElementById('duration-label'),
    steps: Array.prototype.slice.call(document.querySelectorAll('.step'))
  };
  if (dom.seriesLabel) {
    dom.seriesLabel.textContent = DATA && DATA.series
      ? DATA.series + (DATA.episode ? ' · ' + DATA.episode : '')
      : 'GPIO → RC → ADC';
  }
  if (dom.durationLabel) dom.durationLabel.textContent = DURATION + ' s · 30 fps · 白板手绘';

  // The line art lives in the annotation's pixel coordinates. Ink strokes are
  // drawn continuously with dashoffset; colour strokes are wiped left->right.
  var ART = {
    hook: [
      { d: 'M 74 194 L 262 192 L 264 514 L 76 516 Z', kind: 'ink' },
      { d: 'M 96 236 L 150 236 L 150 292 L 96 292 Z', kind: 'ink' },
      { d: 'M 150 264 L 200 264 L 200 226 L 250 226', kind: 'ink' },
      { d: 'M 96 380 L 250 380', kind: 'ink' },
      { d: 'M 200 226 L 250 226', kind: 'color', color: '#1f7fa8' },
      { d: 'M 194 380 A 6 6 0 1 0 206 380 A 6 6 0 1 0 194 380', kind: 'color', color: '#b8791b' }
    ],
    rc: [
      { d: 'M 314 194 L 502 192 L 504 514 L 316 516 Z', kind: 'ink' },
      { d: 'M 320 300 L 340 300 L 348 286 L 360 314 L 372 286 L 384 314 L 396 286 L 408 300 L 440 300', kind: 'ink' },
      { d: 'M 440 270 L 440 330 M 460 270 L 460 330', kind: 'ink' },
      { d: 'M 460 300 L 496 300 L 496 400 L 320 400', kind: 'ink' },
      { d: 'M 340 300 L 408 300', kind: 'color', color: '#b8791b' },
      { d: 'M 490 300 A 6 6 0 1 0 502 300 A 6 6 0 1 0 490 300', kind: 'color', color: '#1f7fa8' }
    ],
    tau: [
      { d: 'M 554 194 L 742 192 L 744 514 L 556 516 Z', kind: 'ink' },
      { d: 'M 620 460 L 620 320', kind: 'ink' },
      { d: 'M 560 480 L 620 480 L 620 490 L 560 490', kind: 'ink' }
    ],
    sample: [
      { d: 'M 794 194 L 982 192 L 984 514 L 796 516 Z', kind: 'ink' },
      { d: 'M 860 250 L 860 460', kind: 'ink' },
      { d: 'M 860 330 L 930 330 L 930 360', kind: 'ink' }
    ],
    settle: [
      { d: 'M 1034 194 L 1222 192 L 1224 514 L 1036 516 Z', kind: 'ink' },
      { d: 'M 1080 380 L 1180 380 L 1180 450 L 1080 450 Z', kind: 'ink' },
      { d: 'M 1100 410 L 1100 430 M 1120 410 L 1120 430 M 1140 410 L 1140 430 M 1160 410 L 1160 430', kind: 'ink' },
      { d: 'M 1080 380 L 1180 380 L 1180 450 L 1080 450 Z', kind: 'color', color: '#2f8060' }
    ]
  };

  function clamp(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }

  function svgEl(tag, attrs, parent) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) Object.keys(attrs).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    if (parent) parent.appendChild(node);
    return node;
  }

  function chartGeometry(region, endMs) {
    return {
      left: region.x + 24,
      right: region.x + region.width - 24,
      top: region.y + 54,
      bottom: endMs >= 50 ? region.y + 180 : region.y + region.height - 54,
      endMs: endMs
    };
  }

  function chartPoint(ms, geo) {
    var x = geo.left + clamp(ms / geo.endMs, 0, 1) * (geo.right - geo.left);
    var y = geo.bottom - clamp(voltageAt(ms) / CIRCUIT.vcc, 0, 1) * (geo.bottom - geo.top);
    return { x: x, y: y };
  }

  function buildEffects(elements) {
    fxLayer.textContent = '';
    chargeGuides = [];
    chargeParticles = [];
    traces = [];
    fxLabels = [];
    fxState = { progress: 0, chargeParticles: 0, pulse: null, traces: {}, labels: 0 };

    activeHighlight = svgEl('rect', {
      x: 0, y: 0, width: 0, height: 0, rx: 18, fill: 'none',
      stroke: '#b8791b', 'stroke-width': 3, 'stroke-dasharray': '10 8', opacity: 0
    }, fxLayer);
    penTrail = svgEl('path', {
      fill: 'none', stroke: '#b8791b', 'stroke-width': 7,
      'stroke-linecap': 'round', 'stroke-linejoin': 'round', opacity: 0
    }, fxLayer);
    for (var drop = 0; drop < 3; drop += 1) {
      inkDrops.push(svgEl('circle', { r: 2.4 + drop * 0.5, fill: '#b8791b', opacity: 0 }, fxLayer));
    }

    chargeGuides.push(svgEl('path', {
      d: 'M 150 264 L 200 264 L 200 226 L 250 226', fill: 'none', stroke: 'none'
    }, defs));
    chargeGuides.push(svgEl('path', {
      d: 'M 320 300 L 340 300 L 408 300 L 440 300 L 496 300 L 496 400 L 320 400',
      fill: 'none', stroke: 'none'
    }, defs));
    for (var i = 0; i < 10; i += 1) {
      chargeParticles.push({
        node: svgEl('circle', { r: 4.2, fill: '#b8791b', stroke: '#f5ebd7', 'stroke-width': 1.2, opacity: 0 }, fxLayer),
        guide: i < 5 ? 0 : 1,
        offset: (i % 5) / 5
      });
    }

    pulseFail = svgEl('circle', {
      cx: 200, cy: 380, r: 10, fill: 'none', stroke: '#b64b4b', 'stroke-width': 3, opacity: 0
    }, fxLayer);
    pulseSample = svgEl('circle', {
      cx: 860, cy: 330, r: 10, fill: 'none', stroke: '#2f8060', 'stroke-width': 3, opacity: 0
    }, fxLayer);

    elements.forEach(function (el) {
      if (el.label) {
        var labelBg = svgEl('rect', {
          x: el.region.x + 6, y: el.region.y + 8,
          width: el.region.width - 12, height: 56, rx: 6,
          fill: '#F5EBD7', opacity: 0
        }, fxLayer);
        var labelNode = svgEl('text', {
          x: el.region.x + 12, y: el.region.y + 34,
          fill: '#3b3a35', 'font-size': 14, 'font-weight': 700, opacity: 0
        }, fxLayer);
        labelNode.textContent = el.label;
        var subNode = svgEl('text', {
          x: el.region.x + 12, y: el.region.y + 52,
          fill: '#6f6a5d', 'font-size': 11, opacity: 0
        }, fxLayer);
        subNode.textContent = el.sublabel || '';
        fxLabels.push({ id: el.id, bg: labelBg, label: labelNode, sub: subNode });
      }
      if (['tau', 'sample', 'settle'].indexOf(el.id) < 0) return;
      var endMs = el.id === 'tau' ? CIRCUIT.tau_ms : (el.id === 'sample' ? CIRCUIT.sample_ms : CIRCUIT.settled_ms);
      var geo = chartGeometry(el.region, endMs);
      var points = [];
      for (var ms = 0; ms <= endMs; ms += Math.max(0.25, endMs / 80)) {
        var pt = chartPoint(ms, geo);
        points.push(pt.x.toFixed(2) + ',' + pt.y.toFixed(2));
      }
      var color = el.id === 'tau' ? '#1f7fa8' : '#2f8060';
      var trace = svgEl('path', {
        d: 'M' + points.join(' L'), fill: 'none', stroke: color, 'stroke-width': 3.2,
        'stroke-linecap': 'round', 'stroke-linejoin': 'round', opacity: 0
      }, fxLayer);
      var len = trace.getTotalLength();
      trace.setAttribute('stroke-dasharray', String(len));
      trace.setAttribute('stroke-dashoffset', String(len));
      var dot = svgEl('circle', { r: 5.5, fill: color, stroke: '#f5ebd7', 'stroke-width': 2, opacity: 0 }, fxLayer);
      var line = svgEl('line', {
        x1: geo.left, x2: geo.left, y1: geo.top, y2: geo.bottom,
        stroke: color, 'stroke-width': 1.2, 'stroke-dasharray': '4 5', opacity: 0
      }, fxLayer);
      traces.push({ id: el.id, geo: geo, trace: trace, dot: dot, line: line, len: len, endMs: endMs });
    });
  }

  function renderEffects(s) {
    if (!ann || !activeHighlight) {
      progressFill.style.width = (s.t / DURATION * 100).toFixed(3) + '%';
      return;
    }
    progressFill.style.width = (s.t / DURATION * 100).toFixed(3) + '%';
    var intro = s.cue ? clamp((s.t - s.cue.start) / 0.28, 0, 1) : 1;
    [dom.kicker, dom.title, dom.subtitle, dom.takeaway].forEach(function (el, index) {
      el.style.opacity = String(intro);
      el.style.transform = 'translateY(' + ((1 - intro) * (index === 2 ? 10 : 6)).toFixed(2) + 'px)';
    });

    if (s.active) {
      var r = s.active.region;
      activeHighlight.setAttribute('x', String(r.x - 5));
      activeHighlight.setAttribute('y', String(r.y - 5));
      activeHighlight.setAttribute('width', String(r.width + 10));
      activeHighlight.setAttribute('height', String(r.height + 10));
      activeHighlight.setAttribute('opacity', String(0.42 + 0.18 * Math.sin(s.t * 7)));
      activeHighlight.setAttribute('stroke-dashoffset', String(-s.t * 18));
    } else {
      activeHighlight.setAttribute('opacity', '0');
    }
    if (s.active && lastPen.visible && lastPen.phase === 'ink') {
      penTrail.setAttribute('d', s.active.guide.getAttribute('d'));
      penTrail.setAttribute('stroke-dasharray', String(s.active.guideLen));
      penTrail.setAttribute('stroke-dashoffset', String(s.active.guideLen * (1 - lastPen.progress)));
      penTrail.setAttribute('opacity', '0.30');
      inkDrops.forEach(function (drop, index) {
        var angle = s.t * 9 + index * 2.1;
        var radius = 9 + 4 * Math.sin(s.t * 5 + index);
        drop.setAttribute('cx', String(lastPen.x + Math.cos(angle) * radius));
        drop.setAttribute('cy', String(lastPen.y + Math.sin(angle) * radius));
        drop.setAttribute('opacity', String(0.55 + 0.25 * Math.sin(s.t * 8 + index)));
      });
      fxState.inkDrops = inkDrops.length;
    } else {
      penTrail.setAttribute('opacity', '0');
      inkDrops.forEach(function (drop) { drop.setAttribute('opacity', '0'); });
      fxState.inkDrops = 0;
    }
    fxState.activeHighlight = s.active ? Number(activeHighlight.getAttribute('opacity')) : 0;

    var visibleParticles = 0;
    chargeParticles.forEach(function (particle) {
      var guide = null;
      var u = 0;
      if (s.t >= FX.stepOn && s.t < FX.chargeStart && particle.guide === 0) {
        guide = chargeGuides[0];
        u = (s.t * 0.85 + particle.offset) % 1;
      } else if (s.simMs > 0 && s.simMs < CIRCUIT.settled_ms && particle.guide === 1) {
        guide = chargeGuides[1];
        u = (s.simMs * 0.16 + particle.offset) % 1;
      }
      if (guide && guide.getTotalLength()) {
        var pt = guide.getPointAtLength(u * guide.getTotalLength());
        particle.node.setAttribute('cx', String(pt.x));
        particle.node.setAttribute('cy', String(pt.y));
        particle.node.setAttribute('opacity', '0.95');
        visibleParticles += 1;
      } else {
        particle.node.setAttribute('opacity', '0');
      }
    });
    fxState.chargeParticles = visibleParticles;

    if (s.sampleFail) {
      var failPhase = ((s.t - FX.sampleFail[0]) % 0.65) / 0.65;
      pulseFail.setAttribute('r', String(8 + failPhase * 26));
      pulseFail.setAttribute('opacity', String(1 - failPhase));
    } else {
      pulseFail.setAttribute('opacity', '0');
    }
    var sampling = s.t >= FX.sampling[0] && s.t < FX.sampling[1];
    if (sampling) {
      var samplePhase = ((s.t - FX.sampling[0]) % 0.9) / 0.9;
      pulseSample.setAttribute('r', String(8 + samplePhase * 30));
      pulseSample.setAttribute('opacity', String(1 - samplePhase));
    } else {
      pulseSample.setAttribute('opacity', '0');
    }
    fxState.pulse = s.sampleFail ? 'fail' : (sampling ? 'sample' : null);

    traces.forEach(function (tr) {
      var item = items.filter(function (it) { return it.el.id === tr.id; })[0];
      var started = item && s.tMs >= item.startMs;
      var reveal = started ? item.inkProgress : 0;
      tr.trace.setAttribute('stroke-dashoffset', String(tr.len * (1 - reveal)));
      tr.trace.setAttribute('opacity', started ? '0.95' : '0');
      var pt = chartPoint(Math.min(s.simMs, tr.endMs), tr.geo);
      tr.dot.setAttribute('cx', String(pt.x));
      tr.dot.setAttribute('cy', String(pt.y));
      tr.dot.setAttribute('opacity', started ? '1' : '0');
      tr.line.setAttribute('x1', String(pt.x));
      tr.line.setAttribute('x2', String(pt.x));
      tr.line.setAttribute('opacity', started ? '0.28' : '0');
      fxState.traces[tr.id] = reveal;
    });
    var visibleLabels = 0;
    fxLabels.forEach(function (label) {
      var item = items.filter(function (it) { return it.el.id === label.id; })[0];
      var progress = item ? item.inkProgress : 0;
      var opacity = clamp((progress - 0.35) / 0.35, 0, 1);
      label.bg.setAttribute('opacity', String(opacity * 0.92));
      label.label.setAttribute('opacity', String(opacity));
      label.sub.setAttribute('opacity', String(opacity * 0.9));
      if (opacity > 0) visibleLabels += 1;
    });
    fxState.labels = visibleLabels;
    fxState.progress = s.t / DURATION;
  }

  // ---------- electrical timing, identical to scene.js ----------
  function simMsAt(t) {
    if (!TIMING || !TIMING.length) {
      if (t <= 3.8) return 0;
      if (t < 7.2) return ((t - 3.8) / 3.4) * 5;
      if (t < 9.6) return 5 + ((t - 7.2) / 2.4) * 5;
      if (t < 11.2) return 10;
      if (t < 13.6) return 10 + ((t - 11.2) / 2.4) * 5;
      if (t < 15.8) return 15;
      if (t < 18.2) return 15 + ((t - 15.8) / 2.4) * 35;
      return 50;
    }
    var previous = 0;
    for (var i = 0; i < TIMING.length; i += 1) {
      var segment = TIMING[i];
      if (t < segment.until) {
        if (segment.ms !== undefined) return segment.ms;
        var span = segment.until - previous || 1;
        return segment.from + (segment.to - segment.from) * ((t - previous) / span);
      }
      previous = segment.until;
    }
    var last = TIMING[TIMING.length - 1];
    return last.ms !== undefined ? last.ms : last.to;
  }
  function voltageAt(ms) {
    var t = SAMPLES.t;
    if (!t || !t.length) return 0;
    if (ms <= t[0]) return SAMPLES.vout[0];
    if (ms >= t[t.length - 1]) return SAMPLES.vout[t.length - 1];
    var lo = 0;
    var hi = t.length - 1;
    while (hi - lo > 1) {
      var mid = (lo + hi) >> 1;
      if (t[mid] <= ms) lo = mid; else hi = mid;
    }
    var span = t[hi] - t[lo] || 1;
    var f = (ms - t[lo]) / span;
    return SAMPLES.vout[lo] + (SAMPLES.vout[hi] - SAMPLES.vout[lo]) * f;
  }
  function cueAt(t) {
    var found = CUES[0] || null;
    for (var i = 0; i < CUES.length; i += 1) if (t >= CUES[i].start) found = CUES[i];
    return found;
  }
  function fmtTime(s) {
    var total = Math.max(0, Math.floor(s));
    return String(Math.floor(total / 60)).padStart(2, '0') + ':' + String(total % 60).padStart(2, '0');
  }

  // ---------- annotation -> persistent SVG groups ----------
  function subtract(mask, r) {
    if (!r) return;
    svgEl('rect', { x: r.x, y: r.y, width: r.width, height: r.height, fill: '#000' }, mask);
  }

  function build(annotation) {
    ann = annotation;
    defs.textContent = '';
    layer.textContent = '';
    items = [];

    var elements = ann.elements.slice().sort(function (a, b) { return a.sequence - b.sequence; });
    elements.forEach(function (el) {
      var r = el.region;
      var mask = svgEl('mask', {
        id: 'mask-' + el.id, maskUnits: 'userSpaceOnUse',
        x: 0, y: 0, width: ann.canvas.width, height: ann.canvas.height
      }, defs);
      svgEl('rect', { x: r.x, y: r.y, width: r.width, height: r.height, fill: '#fff' }, mask);
      elements.forEach(function (later) {
        if (later.sequence > el.sequence) subtract(mask, later.region);
      });
      (el.reveal.protectedRegions || []).forEach(function (p) { subtract(mask, p); });

      var colorClip = svgEl('clipPath', { id: 'color-' + el.id, clipPathUnits: 'userSpaceOnUse' }, defs);
      var colorRect = svgEl('rect', { x: r.x, y: r.y, width: 0, height: r.height }, colorClip);

      var group = svgEl('g', { 'class': 'element', 'data-el': el.id, mask: 'url(#mask-' + el.id + ')' }, layer);
      var inkGroup = svgEl('g', { 'class': 'ink-group' }, group);
      var colorGroup = svgEl('g', { 'class': 'color-group', 'clip-path': 'url(#color-' + el.id + ')' }, group);

      var inkPaths = [];
      var paths = ART[el.id] || [];
      paths.forEach(function (spec) {
        var attrs = { d: spec.d };
        if (spec.kind === 'ink') {
          attrs.class = 'ink';
          inkPaths.push(svgEl('path', attrs, inkGroup));
        } else {
          attrs.class = 'color';
          attrs.stroke = spec.color;
          svgEl('path', attrs, colorGroup);
        }
      });
      var inkTotal = 0;
      var inkSegments = inkPaths.map(function (path) {
        var len = path.getTotalLength();
        var segment = { path: path, len: len, start: inkTotal };
        path.__len = len;
        path.setAttribute('stroke-dasharray', String(len));
        path.setAttribute('stroke-dashoffset', String(len));
        inkTotal += len;
        return segment;
      });

      var hp = el.handPath || {};
      var inkDs = paths.filter(function (spec) { return spec.kind === 'ink'; })
        .map(function (spec) { return spec.d; });
      var d = inkDs.join(' ');
      if (!d && hp.points && hp.points.length) {
        d = hp.points.map(function (p, i) { return (i ? 'L ' : 'M ') + p[0] + ' ' + p[1]; }).join(' ');
      }
      var guide = svgEl('path', { d: d, fill: 'none', stroke: 'none' }, defs);
      var len = guide.getTotalLength ? guide.getTotalLength() : 0;

      items.push({
        el: el, region: r, group: group, inkPaths: inkPaths, inkSegments: inkSegments,
        inkTotal: inkTotal, colorRect: colorRect, guide: guide, guideLen: len,
        startMs: el.reveal.startMs,
        endMs: el.reveal.startMs + el.reveal.durationMs,
        durationMs: el.reveal.durationMs
      });
    });
    penShape = penNode;
    buildEffects(elements);
  }


  // ---------- per-frame paint ----------
  function compute(tIn) {
    var t = clamp(tIn, 0, DURATION);
    var tMs = t * 1000;
    var simMs = simMsAt(t);
    var v = voltageAt(simMs);
    var ratio = Math.min(v / CIRCUIT.vcc, 1);
    var cue = cueAt(t);
    var stepOn = t >= FX.stepOn;
    var sampleFail = t >= FX.sampleFail[0] && t < FX.sampleFail[1];
    var active = null;
    var total = 0;
    var gazeStart = 0;
    var allDone = items.length > 0;

    items.forEach(function (it) {
      var p = clamp((tMs - it.startMs) / it.durationMs, 0, 1);
      it.progress = p;
      it.inkProgress = clamp(p / INK_SHARE, 0, 1);
      it.colorProgress = clamp((p - INK_SHARE) / (1 - INK_SHARE), 0, 1);
      total += p;
      if (p > 0 && p < 1 && !active) active = it;
      if (p < 1) allDone = false;
      if (it.endMs > gazeStart) gazeStart = it.endMs;
    });
    var overall = items.length ? total / items.length : 0;
    var sceneMs = ann ? ann.sceneDurationMs : DURATION * 1000;
    var finalGaze = allDone && tMs >= gazeStart && tMs <= sceneMs;
    return {
      t: t, tMs: tMs, simMs: simMs, v: v, ratio: ratio, cue: cue,
      stepOn: stepOn, sampleFail: sampleFail, active: active,
      overall: overall, finalGaze: finalGaze
    };
  }

  function renderAt(tIn) {
    var s = compute(tIn);

    items.forEach(function (it) {
      var cursor = it.inkProgress * it.inkTotal;
      it.inkSegments.forEach(function (segment) {
        var local = segment.len ? clamp((cursor - segment.start) / segment.len, 0, 1) : 1;
        segment.path.setAttribute('stroke-dashoffset', String(segment.len * (1 - local)));
      });
      it.colorRect.setAttribute('width', String(it.region.width * it.colorProgress));
    });

    if (s.active && s.active.guide && s.active.guideLen) {
      var pt;
      if (s.active.inkProgress < 1) {
        var u = s.active.inkProgress;
        pt = s.active.guide.getPointAtLength(u * s.active.guideLen);
        lastPen = { x: pt.x, y: pt.y, visible: true, phase: 'ink', progress: u };
      } else {
        var wipe = s.active.colorProgress;
        pt = {
          x: s.active.region.x + s.active.region.width * wipe,
          y: s.active.region.y + s.active.region.height * 0.72
        };
        lastPen = { x: pt.x, y: pt.y, visible: true, phase: 'color', progress: wipe };
      }
      penNode.setAttribute('transform', 'translate(' + pt.x + ' ' + pt.y + ')');
      penNode.setAttribute('visibility', 'visible');
    } else {
      lastPen = { x: -1, y: -1, visible: false, phase: null, progress: 0 };
      penNode.setAttribute('visibility', 'hidden');
    }

    var cue = s.cue;
    if (cue) {
      if (dom.title.textContent !== cue.title) dom.title.textContent = cue.title;
      if (dom.kicker.textContent !== cue.kicker) dom.kicker.textContent = cue.kicker;
      if (dom.subtitle.textContent !== cue.subtitle) dom.subtitle.textContent = cue.subtitle;
      if (dom.takeaway.textContent !== cue.takeaway) dom.takeaway.textContent = cue.takeaway;
      dom.steps.forEach(function (el, i) { el.classList.toggle('active', i === (cue.step || 0)); });
    }

    dom.voltage.textContent = s.v.toFixed(3) + ' V';
    var code = Math.round((s.v / CIRCUIT.vcc) * FULL_SCALE);
    dom.adc.textContent = s.stepOn ? String(code) : '—';
    dom.adc.classList.toggle('warn', s.sampleFail);
    dom.adcNote.classList.toggle('warn', s.sampleFail);
    dom.voltageNote.textContent = !s.stepOn
      ? '等待 GPIO 拉高'
      : s.v < 0.0005
        ? 'PB0 已拉高，节点仍为 0 V'
        : s.simMs < 9.9
          ? '已充电 ' + (s.ratio * 100).toFixed(1) + '%'
          : s.simMs < 10.1
            ? '1τ · ' + (s.ratio * 100).toFixed(1) + '%'
            : s.simMs < 14.9
              ? '约 ' + (s.simMs / CIRCUIT.tau_ms).toFixed(2) + 'τ · 继续充电'
              : s.simMs < 15.1
                ? '15 ms 采样点 · 保持读数'
                : s.simMs < 49
                  ? '约 ' + (s.simMs / CIRCUIT.tau_ms).toFixed(2) + 'τ · 继续充电'
                  : '≈ 5τ · ' + (s.ratio * 100).toFixed(1) + '% 接近稳定';
    if (!s.stepOn) {
      dom.adcNote.textContent = 'Vref = 3.3 V';
    } else if (s.sampleFail) {
      dom.adcNote.textContent = '立即采样：0 码（节点未充电）';
    } else if (s.simMs >= CIRCUIT.settled_ms) {
      dom.adcNote.textContent = '比 15 ms 采样高 ' + (CODE_SETTLED - CODE_SAMPLE) + ' 码';
    } else if (code === 0) {
      dom.adcNote.textContent = '立即采样仍为 0 码';
    } else {
      dom.adcNote.textContent = '采样值 = V / ' + CIRCUIT.vcc + ' × ' + FULL_SCALE;
    }
    dom.timecode.textContent = fmtTime(s.t) + ' / ' + fmtTime(DURATION);
    renderEffects(s);
    return s;
  }

  function debug(t) {
    var s = compute(t);
    var visible = [];
    var leaks = [];
    items.forEach(function (it) {
      var inkShown = it.inkPaths.some(function (p) {
        return Number(p.getAttribute('stroke-dashoffset')) < (p.__len || 0) - 0.01;
      });
      var colorShown = Number(it.colorRect.getAttribute('width')) > 0.01;
      if (inkShown || colorShown) visible.push(it.el.id);
      if (s.tMs < it.startMs && (inkShown || colorShown)) leaks.push(it.el.id);
    });
    return {
      paperColor: ann && ann.style ? ann.style.paperColor : '#F5EBD7',
      doc: { sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight },
      visibleElements: visible,
      activeElement: s.active ? s.active.el.id : null,
      progress: s.overall,
      pen: { x: lastPen.x, y: lastPen.y, visible: lastPen.visible, phase: lastPen.phase, progress: lastPen.progress },
      penText: (document.querySelector('#pen text') || {}).textContent || '',
      futureLeaks: leaks,
      fx: fxState,
      finalGaze: s.finalGaze
    };
  }

  window.renderAt = renderAt;
  window.videoInfo = { duration: DURATION, fps: FPS, width: WIDTH, height: HEIGHT };
  window.whiteboardDebug = debug;
  window.videoReady = false;


  var annotationName = new URLSearchParams(location.search).get('annotation') || 'whiteboard.json';
  fetch(annotationName).then(function (r) {
    if (!r.ok) throw new Error('whiteboard.json HTTP ' + r.status);
    return r.json();
  }).then(function (annotation) {
    build(annotation);
    renderAt(0);
    window.videoReady = true;
  }).catch(function (err) {
    window.whiteboardError = String(err);
    window.videoReady = true;
  });
}());
