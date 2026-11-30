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
  var penShape = null;
  var penLength = 0;
  var lastPen = { x: -1, y: -1, visible: false, phase: null, progress: 0 };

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
    steps: Array.prototype.slice.call(document.querySelectorAll('.step'))
  };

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
      { d: 'M 560 460 C 600 455 620 380 660 320 C 690 276 715 258 740 250', kind: 'ink' },
      { d: 'M 620 460 L 620 320', kind: 'ink' },
      { d: 'M 560 480 L 620 480 L 620 490 L 560 490', kind: 'ink' },
      { d: 'M 560 460 C 600 455 620 380 660 320', kind: 'color', color: '#1f7fa8' },
      { d: 'M 614 320 A 6 6 0 1 0 626 320 A 6 6 0 1 0 614 320', kind: 'color', color: '#b8791b' }
    ],
    sample: [
      { d: 'M 794 194 L 982 192 L 984 514 L 796 516 Z', kind: 'ink' },
      { d: 'M 800 460 C 830 440 850 360 860 330 C 880 290 920 268 960 260', kind: 'ink' },
      { d: 'M 860 250 L 860 460', kind: 'ink' },
      { d: 'M 860 330 L 930 330 L 930 360', kind: 'ink' },
      { d: 'M 860 330 C 880 290 920 268 960 260', kind: 'color', color: '#2f8060' },
      { d: 'M 854 330 A 6 6 0 1 0 866 330 A 6 6 0 1 0 854 330', kind: 'color', color: '#2f8060' }
    ],
    settle: [
      { d: 'M 1034 194 L 1222 192 L 1224 514 L 1036 516 Z', kind: 'ink' },
      { d: 'M 1040 330 C 1080 300 1120 280 1160 278 L 1216 278', kind: 'ink' },
      { d: 'M 1080 380 L 1180 380 L 1180 450 L 1080 450 Z', kind: 'ink' },
      { d: 'M 1100 410 L 1100 430 M 1120 410 L 1120 430 M 1140 410 L 1140 430 M 1160 410 L 1160 430', kind: 'ink' },
      { d: 'M 1080 380 L 1180 380 L 1180 450 L 1080 450 Z', kind: 'color', color: '#2f8060' },
      { d: 'M 1210 278 A 6 6 0 1 0 1222 278 A 6 6 0 1 0 1210 278', kind: 'color', color: '#2f8060' }
    ]
  };

  function clamp(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }

  function svgEl(tag, attrs, parent) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) Object.keys(attrs).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    if (parent) parent.appendChild(node);
    return node;
  }

  // ---------- electrical timing, identical to scene.js ----------
  function simMsAt(t) {
    if (t <= 3.8) return 0;
    if (t < 7.2) return ((t - 3.8) / 3.4) * 5;
    if (t < 9.6) return 5 + ((t - 7.2) / 2.4) * 5;
    if (t < 11.2) return 10;
    if (t < 13.6) return 10 + ((t - 11.2) / 2.4) * 5;
    if (t < 15.8) return 15;
    if (t < 18.2) return 15 + ((t - 15.8) / 2.4) * 35;
    return 50;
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
  }


  // ---------- per-frame paint ----------
  function compute(tIn) {
    var t = clamp(tIn, 0, DURATION);
    var tMs = t * 1000;
    var simMs = simMsAt(t);
    var v = voltageAt(simMs);
    var ratio = Math.min(v / CIRCUIT.vcc, 1);
    var cue = cueAt(t);
    var stepOn = t >= 0.8;
    var sampleFail = t >= 1.25 && t < 2.55;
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
      finalGaze: s.finalGaze
    };
  }

  window.renderAt = renderAt;
  window.videoInfo = { duration: DURATION, fps: FPS, width: WIDTH, height: HEIGHT };
  window.whiteboardDebug = debug;
  window.videoReady = false;

  renderAt(0);

  fetch('whiteboard.json').then(function (r) {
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
