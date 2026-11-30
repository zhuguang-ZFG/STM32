#!/usr/bin/env python3
"""Render the 20 s GPIO -> RC -> ADC explainer from real ngspice data and a Three.js page.

    python tools/gen_gpio_rc_adc_video.py --check   # ngspice data + page/layout checks only
    python tools/gen_gpio_rc_adc_video.py           # 600 frames + narration + MP4 + report

Sources live in video/gpio-rc-adc/. The generated data.js is written there so the page is
inspectable; large media goes to final-videos/gpio-rc-adc/ (gitignored) and scratch to .temp/.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import http.server
import json
import math
import os
import re
import shutil
import subprocess
import threading
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "video" / "gpio-rc-adc"
OUT = ROOT / "final-videos" / "gpio-rc-adc"
WORK = ROOT / ".temp" / "gpio-rc-adc"
DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"
SAPI_VOICE = "Microsoft Huihui Desktop"
LAYOUT_TOL = 2.0
CHART_MIN_FONT = 11.0


def log(tag: str, message: str) -> None:
    print(f"[{tag}] {message}", flush=True)


def fail(message: str) -> None:
    print(f"[FAIL] {message}", flush=True)
    raise SystemExit(1)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(cmd: list[str], cwd: Path | None = None, quiet: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        check=True,
        text=True,
        stdout=subprocess.DEVNULL if quiet else None,
        stderr=subprocess.STDOUT if quiet else None,
    )


# ---------------------------------------------------------------- storyboard / ngspice


def load_storyboard() -> dict:
    path = SRC / "storyboard.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if abs(data["duration"] - 20.0) > 1e-9 or data["fps"] != 30:
        fail(f"storyboard must be 20 s at 30 fps, got {data['duration']} s / {data['fps']} fps")
    if data["width"] != 1280 or data["height"] != 720:
        fail("storyboard must be 1280x720")
    cues = data["cues"]
    if not cues or cues[0]["start"] != 0:
        fail("first cue must start at 0")
    for prev, cur in zip(cues, cues[1:]):
        if abs(prev["end"] - cur["start"]) > 1e-9:
            fail(f"cues not contiguous: {prev['id']} ends {prev['end']}, {cur['id']} starts {cur['start']}")
    if abs(cues[-1]["end"] - data["duration"]) > 1e-9:
        fail("last cue must end at duration")
    for cue in cues:
        for field in ("id", "title", "kicker", "subtitle", "takeaway", "say", "step"):
            if field not in cue:
                fail(f"cue {cue.get('id')} missing {field}")
        if cue["subtitle"] != cue["say"]:
            fail(f"cue {cue['id']} subtitle must transcribe the narration")
    return data


def run_ngspice() -> list[tuple[float, float, float]]:
    WORK.mkdir(parents=True, exist_ok=True)
    netlist = WORK / "netlist.cir"
    shutil.copy2(SRC / "netlist.cir", netlist)
    for stale in ("response.csv", "ngspice.log"):
        (WORK / stale).unlink(missing_ok=True)
    try:
        run(["ngspice", "-b", "-o", "ngspice.log", netlist.name], cwd=WORK, quiet=False)
    except FileNotFoundError:
        fail("ngspice not found in PATH")
    except subprocess.CalledProcessError as exc:
        fail(f"ngspice failed: {exc}")
    csv_path = WORK / "response.csv"
    if not csv_path.is_file():
        fail("ngspice produced no response.csv")
    rows: list[tuple[float, float, float]] = []
    for line in csv_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith(("*", "#")):
            continue
        try:
            values = [float(part) for part in line.split()]
        except ValueError:
            continue
        if len(values) >= 4:
            rows.append((values[0] * 1000.0, values[1], values[3]))
        elif len(values) == 3:
            rows.append((values[0] * 1000.0, values[1], values[2]))
        elif len(values) == 2:
            rows.append((values[0] * 1000.0, values[1], values[1]))
    rows = [row for row in rows if math.isfinite(row[0]) and row[0] >= 0]
    if len(rows) < 500:
        fail(f"response.csv has only {len(rows)} usable rows")
    log("spice", f"{len(rows)} rows from {netlist.name}")
    return rows


def interpolate(rows: list[tuple[float, float, float]], ms: float, column: int) -> float:
    if ms <= rows[0][0]:
        return rows[0][column]
    if ms >= rows[-1][0]:
        return rows[-1][column]
    lo, hi = 0, len(rows) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if rows[mid][0] <= ms:
            lo = mid
        else:
            hi = mid
    span = rows[hi][0] - rows[lo][0] or 1.0
    frac = (ms - rows[lo][0]) / span
    return rows[lo][column] + (rows[hi][column] - rows[lo][column]) * frac


def tau_fit(rows: list[tuple[float, float, float]], target: float) -> float:
    for prev, cur in zip(rows, rows[1:]):
        if prev[2] < target <= cur[2]:
            span = cur[2] - prev[2] or 1.0
            frac = (target - prev[2]) / span
            return prev[0] + (cur[0] - prev[0]) * frac
    return float("nan")


def validate_spice(storyboard: dict, rows: list[tuple[float, float, float]]) -> dict:
    circuit = storyboard["circuit"]
    vcc = circuit["vcc"]
    tau_ms = circuit["tau_ms"]
    analytic = lambda ms: vcc * (1.0 - math.exp(-ms / tau_ms))
    fitted = tau_fit(rows, vcc * (1.0 - math.exp(-1.0)))
    checkpoints = {}
    for ms in (10.0, 15.0, circuit["sample_ms"], circuit["settled_ms"]):
        checkpoints[ms] = interpolate(rows, ms, 2)
    final_vin = interpolate(rows, circuit["settled_ms"], 1)
    adc = lambda volts: int(round(volts / vcc * 4095))
    checks = [
        ("rows", 500, len(rows), 0, len(rows) >= 500),
        ("vin settles to Vcc", vcc, final_vin, 1e-3, abs(final_vin - vcc) <= 1e-3),
        ("tau fit", tau_ms, fitted, 0.15, abs(fitted - tau_ms) <= 0.15),
    ]
    for ms, value in checkpoints.items():
        checks.append((f"vout @ {ms:g} ms", analytic(ms), value, 2e-3, abs(value - analytic(ms)) <= 2e-3))
    sample_v = checkpoints[circuit["sample_ms"]]
    settled_v = checkpoints[circuit["settled_ms"]]
    checks.append(("adc @ sample", 3181, adc(sample_v), 0, adc(sample_v) == 3181))
    checks.append(("adc @ settled", 4067, adc(settled_v), 0, adc(settled_v) == 4067))
    for name, expected, actual, tol, ok in checks:
        mark = "ok" if ok else "BAD"
        if isinstance(expected, int) and isinstance(actual, int) and tol == 0:
            detail = f"expected {expected}, got {actual}"
        else:
            detail = f"expected {expected:.6g}, got {actual:.6g}, tol {tol:g}"
        log(mark, f"{name}: {detail}")
    if not all(item[4] for item in checks):
        fail("ngspice data did not match the analytic RC contract")
    return {
        "rows": len(rows),
        "tau_fit_ms": round(fitted, 4),
        "vin_final": round(final_vin, 6),
        "vout_10ms": round(checkpoints[10.0], 6),
        "vout_15ms": round(checkpoints[15.0], 6),
        "vout_50ms": round(checkpoints[50.0], 6),
        "adc_15ms": adc(sample_v),
        "adc_50ms": adc(settled_v),
        "checks": [name for name, *_ in checks],
    }


def write_data(storyboard: dict, rows: list[tuple[float, float, float]], spice: dict) -> Path:
    # Round hard enough to keep the file small; keep enought digits for 12-bit ADC steps.
    samples = {
        "t": [round(row[0], 4) for row in rows],
        "vin": [round(row[1], 6) for row in rows],
        "vout": [round(row[2], 7) for row in rows],
    }
    payload = {
        "duration": storyboard["duration"],
        "fps": storyboard["fps"],
        "width": storyboard["width"],
        "height": storyboard["height"],
        "circuit": storyboard["circuit"],
        "cues": storyboard["cues"],
        "samples": samples,
        "spice": {
            "engine": "ngspice-47",
            "netlist": "video/gpio-rc-adc/netlist.cir",
            "netlist_sha256": sha256(SRC / "netlist.cir"),
            "tau_fit_ms": spice["tau_fit_ms"],
        },
    }
    path = SRC / "data.js"
    body = "// Generated by tools/gen_gpio_rc_adc_video.py from ngspice-47. Do not edit by hand.\n"
    path.write_text(body + "window.GPIO_RC_DATA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    log("data", f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.0f} KiB, {len(rows)} samples)")
    return path


# ---------------------------------------------------------------- browser checks


def serve_root() -> tuple[http.server.ThreadingHTTPServer, str]:
    handler = partial(_QuietHandler, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


LAYOUT_JS = """() => {
  const rect = (el) => { const b = el.getBoundingClientRect(); return {l:b.left,t:b.top,r:b.right,b:b.bottom,w:b.width,h:b.height}; };
  const labels = [...document.querySelectorAll('.scene-label')].map(el => ({id: el.id, text: el.textContent, ...rect(el)}));
  const h1 = document.querySelector('#title');
  const panel = document.querySelector('.circuit-panel');
  const takeaway = document.querySelector('.takeaway');
  const subtitle = document.querySelector('.subtitle');
  const chartPanel = document.querySelector('.chart-panel');
  const readouts = document.querySelector('.readouts');
  return {
    viewport: {w: innerWidth, h: innerHeight, dpr: devicePixelRatio},
    doc: {sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight},
    app: rect(document.querySelector('#app')),
    canvas: rect(document.querySelector('#scene')),
    panel: rect(panel),
    headline: rect(h1),
    hint: {sw: h1.scrollWidth, cw: h1.clientWidth},
    takeaway: rect(takeaway),
    subtitle: rect(subtitle),
    chartPanel: rect(chartPanel),
    readouts: rect(readouts),
    labels,
    chartPaths: document.querySelectorAll('#chart path').length,
    chartMinFont: Math.min(...[...document.querySelectorAll('#chart text')].map(el => parseFloat(getComputedStyle(el).fontSize))),
    title: h1.textContent,
    subtitleText: document.querySelector('#subtitle-text').textContent,
    voltage: document.querySelector('#voltage').textContent,
    voltageNote: document.querySelector('#voltage-note').textContent,
    adc: document.querySelector('#adc').textContent,
    adcNote: document.querySelector('#adc-note').textContent,
    adcWarn: document.querySelector('#adc').classList.contains('warn'),
    gpioOpacity: document.querySelector('#gpio-trace')?.getAttribute('opacity') ?? null,
    timecode: document.querySelector('#timecode').textContent,
    timecodeDisplay: getComputedStyle(document.querySelector('#timecode')).display,
  };
}"""


def assert_layout(snapshot: dict, at: float) -> list[str]:
    problems = []
    app, panel = snapshot["app"], snapshot["panel"]
    if (app["w"], app["h"]) != (1280, 720):
        problems.append(f"t={at:g}: app is {app['w']}x{app['h']}, expected 1280x720")
    if snapshot["doc"]["sw"] > 1280 or snapshot["doc"]["sh"] > 720:
        problems.append(f"t={at:g}: page scrolls {snapshot['doc']['sw']}x{snapshot['doc']['sh']}")
    if abs(snapshot["canvas"]["w"] - 730) > 1 or abs(snapshot["canvas"]["h"] - 358) > 1:
        problems.append(f"t={at:g}: canvas is {snapshot['canvas']['w']}x{snapshot['canvas']['h']}")
    if snapshot["hint"]["sw"] > snapshot["hint"]["cw"] + 1:
        problems.append(f"t={at:g}: title overflows its column ({snapshot['hint']['sw']} > {snapshot['hint']['cw']})")
    if snapshot["headline"]["b"] > panel["t"] + 2:
        problems.append(f"t={at:g}: headline bottom {snapshot['headline']['b']:.1f} overlaps circuit top {panel['t']:.1f}")
    if snapshot["takeaway"]["b"] > snapshot["subtitle"]["t"] + 2:
        problems.append(f"t={at:g}: takeaway bottom {snapshot['takeaway']['b']:.1f} overlaps subtitle top {snapshot['subtitle']['t']:.1f}")
    if snapshot["readouts"]["b"] > snapshot["chartPanel"]["b"] - 4:
        problems.append(f"t={at:g}: readouts bottom {snapshot['readouts']['b']:.1f} exceeds chart panel {snapshot['chartPanel']['b']:.1f}")
    if snapshot["chartMinFont"] < CHART_MIN_FONT:
        problems.append(f"t={at:g}: smallest chart label is {snapshot['chartMinFont']:g}px, below {CHART_MIN_FONT:g}px")
    if snapshot.get("timecodeDisplay") != "none":
        problems.append(f"t={at:g}: preview timecode is visible in capture (display={snapshot.get('timecodeDisplay')!r})")
    for label in snapshot["labels"]:
        if (label["l"] < panel["l"] - LAYOUT_TOL or label["r"] > panel["r"] + LAYOUT_TOL
                or label["t"] < panel["t"] - LAYOUT_TOL or label["b"] > panel["b"] + LAYOUT_TOL):
            problems.append(f"t={at:g}: label {label['id']} outside circuit panel: {label}")
    for i, first in enumerate(snapshot["labels"]):
        for second in snapshot["labels"][i + 1:]:
            if (first["l"] < second["r"] - 1 and second["l"] < first["r"] - 1
                    and first["t"] < second["b"] - 1 and second["t"] < first["b"] - 1):
                problems.append(f"t={at:g}: labels overlap: {first['id']} / {second['id']}")
    return problems


def _blank(path: Path) -> tuple[float, float]:
    from PIL import Image, ImageStat

    image = Image.open(path).convert("L")
    stat = ImageStat.Stat(image)
    return stat.mean[0], stat.stddev[0]


def check_page(storyboard: dict, spice: dict) -> None:
    from PIL import Image
    from playwright.sync_api import sync_playwright

    server, base = serve_root()
    check_dir = WORK / "check"
    shutil.rmtree(check_dir, ignore_errors=True)
    check_dir.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(args=["--enable-unsafe-swiftshader", "--force-color-profile=srgb"])
            context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            page = context.new_page()
            console: list[str] = []
            page.on("console", lambda msg: console.append(f"{msg.type}: {msg.text}") if msg.type == "error" else None)
            page.on("pageerror", lambda exc: console.append(f"pageerror: {exc}"))
            page.add_init_script("window.__CAPTURE__ = true;")
            page.goto(base + "/video/gpio-rc-adc/index.html?capture=1", wait_until="load")
            page.wait_for_function("window.videoReady === true", timeout=45000)
            info = page.evaluate("window.videoInfo")
            if info != {"duration": 20.0, "fps": 30, "width": 1280, "height": 720}:
                fail(f"window.videoInfo mismatch: {info}")
            log("page", f"ready: {info}")

            problems: list[str] = []
            for cue in storyboard["cues"]:
                t = cue["start"] + 0.25
                page.evaluate("t => window.renderAt(t)", t)
                snapshot = page.evaluate(LAYOUT_JS)
                problems += assert_layout(snapshot, t)
                if snapshot["title"] != cue["title"]:
                    problems.append(f"t={t:g}: title {snapshot['title']!r} != {cue['title']!r}")
                if snapshot["subtitleText"] != cue["subtitle"]:
                    problems.append(f"t={t:g}: subtitle mismatch")
            page.evaluate("t => window.renderAt(t)", 15.0)
            sample = page.evaluate(LAYOUT_JS)
            if not sample["voltage"].startswith("2.56"):
                problems.append(f"t=15: voltage readout {sample['voltage']!r}, expected 2.56x V")
            if sample["adc"] != "3181":
                problems.append(f"t=15: ADC readout {sample['adc']!r}, expected 3181")
            page.evaluate("t => window.renderAt(t)", 0.1)
            zero = page.evaluate(LAYOUT_JS)
            if zero["adc"] != "—":
                problems.append(f"t=0.1: ADC should be blank before the GPIO step, got {zero['adc']!r}")
            if zero["title"] != storyboard["cues"][0]["title"]:
                problems.append("t=0.1: hook title missing")
            if zero["gpioOpacity"] != "0":
                problems.append(f"t=0.1: GPIO trace should be hidden before the step, got opacity {zero['gpioOpacity']!r}")
            page.evaluate("t => window.renderAt(t)", 1.8)
            immediate = page.evaluate(LAYOUT_JS)
            if immediate["gpioOpacity"] != "1":
                problems.append(f"t=1.8: GPIO trace should be visible after the step, got opacity {immediate['gpioOpacity']!r}")
            if immediate["adc"] != "0":
                problems.append(f"t=1.8: immediate sample should read 0, got {immediate['adc']!r}")
            if "立即采样" not in immediate["adcNote"]:
                problems.append(f"t=1.8: failure note missing, got {immediate['adcNote']!r}")
            if not immediate["adcWarn"]:
                problems.append("t=1.8: ADC readout is not marked as a failed sample")
            page.evaluate("t => window.renderAt(t)", 3.9)
            early = page.evaluate(LAYOUT_JS)
            if not early["adc"].isdigit() or int(early["adc"]) <= 0:
                problems.append(f"t=3.9: ADC should have started rising, got {early['adc']!r}")
            if "0 码" in early["adcNote"]:
                problems.append(f"t=3.9: ADC {early['adc']} but note still claims 0 码: {early['adcNote']!r}")
            if early["voltage"] != "0.000 V" and "仍为 0" in early["voltageNote"]:
                problems.append(f"t=3.9: voltage {early['voltage']} but note still claims 0 V: {early['voltageNote']!r}")
            page.evaluate("t => window.renderAt(t)", 18.15)
            nearly = page.evaluate(LAYOUT_JS)
            if "886" in nearly["adcNote"]:
                problems.append(
                    f"t=18.15: settled delta shown before 50 ms, got {nearly['adcNote']!r} (ADC {nearly['adc']!r})"
                )
            page.evaluate("t => window.renderAt(t)", 18.6)
            settled = page.evaluate(LAYOUT_JS)
            if settled["adc"] != "4067":
                problems.append(f"t=18.6: settled ADC readout {settled['adc']!r}, expected 4067")
            if "886" not in settled["adcNote"]:
                problems.append(f"t=18.6: 15 ms comparison missing, got {settled['adcNote']!r}")
            if settled["adcWarn"]:
                problems.append("t=18.6: settled ADC readout should not be a warning")

            times = (0.1, 1.8, 3.9, 5.4, 9.4, 15.0, 18.6)

            def fresh_page():
                context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
                fresh = context.new_page()
                fresh.on("pageerror", lambda exc: problems.append(f"fresh page pageerror: {exc}"))
                fresh.add_init_script("window.__CAPTURE__ = true;")
                fresh.goto(base + "/video/gpio-rc-adc/index.html?capture=1", wait_until="load")
                fresh.wait_for_function("window.videoReady === true", timeout=45000)
                return context, fresh

            # Extract key frames on a page whose render history starts clean, then
            # replay the same sequence on another clean page. A rerun must produce
            # byte-identical frames, not merely similar ones.
            capture_context, capture_page = fresh_page()
            hashes = []
            for t in times:
                capture_page.evaluate("t => window.renderAt(t)", t)
                shot = check_dir / f"t{t:04.1f}.png"
                capture_page.screenshot(path=str(shot))
                mean, stddev = _blank(shot)
                if stddev < 8:
                    problems.append(f"t={t:g}: frame nearly blank (mean {mean:.1f}, std {stddev:.1f})")
                with Image.open(shot) as image:
                    if image.size != (1280, 720):
                        problems.append(f"t={t:g}: frame is {image.size[0]}x{image.size[1]}, expected 1280x720")
                hashes.append(sha256(shot))
                log("frame", f"t={t:g} -> {shot.name} ({shot.stat().st_size / 1024:.0f} KiB, std {stddev:.1f})")
            if len(set(hashes)) != len(hashes):
                problems.append("key frames are not all distinct")

            # A second fresh page replays the exact same time sequence: this is the
            # determinism contract that a rerun of the frame extractor must satisfy.
            capture_context.close()
            replay_context, replay_page = fresh_page()
            for t, expected in zip(times, hashes):
                replay_page.evaluate("t => window.renderAt(t)", t)
                replay = check_dir / f"replay-t{t:04.1f}.png"
                replay_page.screenshot(path=str(replay))
                if sha256(replay) != expected:
                    problems.append(f"t={t:g}: fresh replay differs from the first extraction")
                with Image.open(replay) as image:
                    if image.size != (1280, 720):
                        problems.append(f"t={t:g} replay: frame is {image.size[0]}x{image.size[1]}, expected 1280x720")
            replay_context.close()
            if console:
                problems += [f"browser console {line}" for line in console]

            if problems:
                for problem in problems:
                    log("BAD", problem)
                fail(f"{len(problems)} page/layout problems")
            log("page", f"layout, readouts, {len(hashes)} distinct 1280x720 frames; fresh replay pixel-identical")
            log("spice", f"tau={spice['tau_fit_ms']} ms  v15={spice['vout_15ms']} V  adc15={spice['adc_15ms']}")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------- narration


def sapi_tts(text: str, dest: Path) -> None:
    wav = dest.with_suffix(".wav")
    env = dict(os.environ, GPIO_RC_SAPI_TEXT=text, GPIO_RC_SAPI_OUT=str(wav))
    subprocess.check_call(
        ["powershell", "-NoProfile", "-Command",
         "Add-Type -AssemblyName System.Speech;"
         "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
         "$s.Rate = 0; $s.Volume = 100;"
         "$s.SetOutputToWaveFile($env:GPIO_RC_SAPI_OUT);"
         "$s.Speak($env:GPIO_RC_SAPI_TEXT);"
         "$s.Dispose()"],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", str(dest)])
    wav.unlink(missing_ok=True)
    if dest.stat().st_size < 800:
        fail("SAPI produced a suspiciously small clip")


async def edge_tts(text: str, dest: Path, voice: str) -> None:
    import edge_tts

    last: Exception | None = None
    for attempt in range(3):
        try:
            com = edge_tts.Communicate(text, voice, rate=os.environ.get("GPIO_RC_TTS_RATE", "+0%"))
            await com.save(str(dest))
            if dest.stat().st_size < 800:
                raise RuntimeError("clip too small")
            return
        except Exception as exc:  # network hiccups are common; retry, then fall back
            last = exc
            await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(str(last))


def synthesize(storyboard: dict, audio_dir: Path) -> dict:
    voice = os.environ.get("GPIO_RC_TTS_VOICE", DEFAULT_VOICE)
    audio_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    fallback_reason = None
    used_voice = voice
    for index, cue in enumerate(storyboard["cues"]):
        dest = audio_dir / f"{index:02d}.mp3"
        dest.unlink(missing_ok=True)
        log("tts", f"{cue['id']}: {cue['say']}")
        try:
            asyncio.run(edge_tts(cue["say"], dest, voice))
        except Exception as exc:
            fallback_reason = f"edge-tts {voice} failed: {exc}"
            used_voice = SAPI_VOICE + " (SAPI)"
            log("warn", fallback_reason + f" -> {SAPI_VOICE}")
            sapi_tts(cue["say"], dest)
        clips.append({"cue": cue["id"], "path": dest, "say": cue["say"]})
    return {"voice": used_voice, "fallback": fallback_reason, "clips": clips}


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        check=True, text=True, capture_output=True,
    )
    return float(result.stdout.strip())


def fit_and_place(storyboard: dict, narration: dict, audio_dir: Path) -> list[dict]:
    fitted = []
    for index, (cue, clip) in enumerate(zip(storyboard["cues"], narration["clips"])):
        wav = audio_dir / f"{index:02d}.wav"
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip["path"]), "-ac", "1", "-ar", "44100", str(wav)])
        duration = probe_duration(wav)
        lead = 0.22
        tail = 0.12
        available = cue["end"] - cue["start"] - lead - tail
        tempo = 1.0
        if duration > available:
            tempo = duration / available
            if tempo > 1.6:
                fail(f"{cue['id']}: narration {duration:.2f}s cannot fit {available:.2f}s (atempo {tempo:.2f} > 1.6)")
            adjusted = audio_dir / f"{index:02d}-fit.wav"
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-filter:a", f"atempo={tempo:.4f}", str(adjusted)])
            wav = adjusted
            duration = probe_duration(wav)
        start = cue["start"] + lead
        if start + duration > cue["end"] - 0.04:
            fail(f"{cue['id']}: fitted narration still overruns the cue ({duration:.2f}s)")
        fitted.append({"cue": cue["id"], "start": start, "duration": duration, "tempo": tempo, "path": wav})
        log("audio", f"{cue['id']}: {duration:.2f}s @ {start:.2f}s (cue {cue['start']:.2f}-{cue['end']:.2f}, atempo {tempo:.3f})")
    return fitted


def mix_audio(duration: float, fitted: list[dict], dest: Path) -> None:
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for item in fitted:
        cmd += ["-i", str(item["path"])]
    chains = []
    for index, item in enumerate(fitted):
        delay = int(round(item["start"] * 1000))
        chains.append(f"[{index}:a]aformat=sample_rates=44100:channel_layouts=mono,adelay={delay}:all=1[a{index}]")
    inputs = "".join(f"[a{index}]" for index in range(len(fitted)))
    mix = inputs + (
        f"amix=inputs={len(fitted)}:normalize=0:duration=longest,"
        f"apad=whole_dur={duration},atrim=0:{duration},"
        "loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )
    cmd += ["-filter_complex", ";".join(chains + [mix]), "-map", "[aout]", "-ar", "44100", "-ac", "1", str(dest)]
    run(cmd)
    log("audio", f"mixed {len(fitted)} cues -> {dest.name} ({probe_duration(dest):.2f}s)")


# ---------------------------------------------------------------- frames / encode


def render_frames(storyboard: dict, frame_dir: Path) -> int:
    from playwright.sync_api import sync_playwright

    server, base = serve_root()
    total = int(round(storyboard["duration"] * storyboard["fps"]))
    shutil.rmtree(frame_dir, ignore_errors=True)
    frame_dir.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(args=["--enable-unsafe-swiftshader", "--force-color-profile=srgb"])
            context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            page = context.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.add_init_script("window.__CAPTURE__ = true;")
            page.goto(base + "/video/gpio-rc-adc/index.html?capture=1", wait_until="load")
            page.wait_for_function("window.videoReady === true", timeout=45000)
            for index in range(total):
                page.evaluate("t => window.renderAt(t)", index / storyboard["fps"])
                page.screenshot(path=str(frame_dir / f"{index:05d}.png"))
                if index % 60 == 0 or index == total - 1:
                    log("frames", f"{index + 1}/{total}")
            if errors:
                fail("browser errors during capture: " + "; ".join(errors[:3]))
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    return total


def encode(storyboard: dict, frame_dir: Path, audio: Path, dest: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-framerate", str(storyboard["fps"]), "-i", str(frame_dir / "%05d.png"),
        "-i", str(audio),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
        str(dest),
    ]
    run(cmd)
    log("mp4", f"encoded {dest.relative_to(ROOT)} ({dest.stat().st_size / (1024 * 1024):.1f} MiB)")


def write_srt(storyboard: dict, dest: Path) -> None:
    def stamp(seconds: float) -> str:
        ms = int(round(seconds * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    blocks = []
    for index, cue in enumerate(storyboard["cues"], start=1):
        blocks.append(f"{index}\n{stamp(cue['start'])} --> {stamp(cue['end'])}\n{cue['subtitle']}\n")
    dest.write_text("\n".join(blocks), encoding="utf-8")
    log("srt", f"{dest.name}: {len(storyboard['cues'])} cues")


def extract_artifacts(storyboard: dict, mp4: Path, report_dir: Path) -> tuple[Path, Path]:
    poster = report_dir / "poster.png"
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "13.6", "-i", str(mp4), "-frames:v", "1", str(poster)])
    mids = [int(round(cue.get("shot", (cue["start"] + cue["end"]) / 2) * storyboard["fps"])) for cue in storyboard["cues"]]
    selector = "+".join(f"eq(n\\,{frame})" for frame in mids)
    sheet = report_dir / "contact-sheet.jpg"
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4),
        "-vf", f"select='{selector}',scale=384:216,tile={len(mids)}x1",
        "-frames:v", "1", "-q:v", "3", str(sheet),
    ])
    log("artifacts", f"poster + contact sheet ({len(mids)} frames)")
    return poster, sheet


def measure_loudness(path: Path) -> dict:
    result = subprocess.run(
        ["ffmpeg", "-nostats", "-i", str(path), "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"],
        text=True, capture_output=True,
    )
    summary = result.stderr.rsplit("Summary:", 1)[-1]
    integrated = re.search(r"I:\s*(-?[\d.]+) LUFS", summary)
    lra = re.search(r"LRA:\s*([\d.]+) LU", summary)
    peak = re.search(r"Peak:\s*(-?[\d.]+) dBFS", summary)
    if not (integrated and peak):
        fail("could not measure loudness of the final mix")
    return {
        "integrated_lufs": float(integrated.group(1)),
        "lra_lu": float(lra.group(1)) if lra else None,
        "true_peak_dbfs": float(peak.group(1)),
    }


def probe_media(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)],
        check=True, text=True, capture_output=True,
    )
    data = json.loads(result.stdout)
    video = next(stream for stream in data["streams"] if stream["codec_type"] == "video")
    audio = next((stream for stream in data["streams"] if stream["codec_type"] == "audio"), None)
    return {
        "duration_s": round(float(data["format"]["duration"]), 3),
        "width": video["width"],
        "height": video["height"],
        "fps": video["r_frame_rate"],
        "video_codec": video["codec_name"],
        "pix_fmt": video.get("pix_fmt"),
        "frames": int(video.get("nb_read_frames", 0)),
        "audio_codec": audio["codec_name"] if audio else None,
        "audio_channels": audio.get("channels") if audio else None,
        "audio_rate": int(audio["sample_rate"]) if audio else None,
        "size_bytes": int(data["format"]["size"]),
    }


# ---------------------------------------------------------------- main


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate ngspice data and page layout, then stop")
    parser.add_argument("--keep-frames", action="store_true", help="keep .temp/gpio-rc-adc/frames after encoding")
    args = parser.parse_args()

    storyboard = load_storyboard()
    rows = run_ngspice()
    spice = validate_spice(storyboard, rows)
    data_path = write_data(storyboard, rows, spice)
    check_page(storyboard, spice)
    if args.check:
        log("done", "check mode: SPICE, layout, readouts and key frames all verified")
        return

    frame_dir = WORK / "frames"
    audio_dir = WORK / "audio"
    OUT.mkdir(parents=True, exist_ok=True)
    narration = synthesize(storyboard, audio_dir)
    log("tts", f"voice: {narration['voice']}" + (f" (fallback: {narration['fallback']})" if narration["fallback"] else ""))
    fitted = fit_and_place(storyboard, narration, audio_dir)
    soundtrack = WORK / "narration.wav"
    mix_audio(storyboard["duration"], fitted, soundtrack)

    render_frames(storyboard, frame_dir)
    mp4 = OUT / "gpio-rc-adc-20s.mp4"
    encode(storyboard, frame_dir, soundtrack, mp4)
    srt = OUT / "gpio-rc-adc-20s.srt"
    write_srt(storyboard, srt)
    poster, sheet = extract_artifacts(storyboard, mp4, OUT)

    media = probe_media(mp4)
    loudness = measure_loudness(mp4)
    expected_frames = int(round(storyboard["duration"] * storyboard["fps"]))
    checks = {
        "duration_20s": abs(media["duration_s"] - storyboard["duration"]) <= 0.05,
        "resolution_1280x720": (media["width"], media["height"]) == (1280, 720),
        "fps_30": media["fps"] in ("30/1", "30"),
        "frames_600": media["frames"] == expected_frames,
        "h264_aac": media["video_codec"] == "h264" and media["audio_codec"] == "aac",
        "loudness_-18..-13_lufs": -18.0 <= loudness["integrated_lufs"] <= -13.0,
        "true_peak_below_0": loudness["true_peak_dbfs"] < 0.0,
    }
    for name, ok in checks.items():
        log("ok" if ok else "BAD", f"media {name}")
    if not all(checks.values()):
        fail("media verification failed")

    report = {
        "video": mp4.name,
        "storyboard": "video/gpio-rc-adc/storyboard.json",
        "netlist": "video/gpio-rc-adc/netlist.cir",
        "data": "video/gpio-rc-adc/data.js",
        "spice": spice,
        "media": media,
        "loudness": loudness,
        "sha256": {
            "mp4": sha256(mp4),
            "srt": sha256(srt),
            "data.js": sha256(data_path),
            "poster": sha256(poster),
            "contact_sheet": sha256(sheet),
        },
        "narration": {
            "voice": narration["voice"],
            "fallback": narration["fallback"],
            "clips": [
                {"cue": item["cue"], "start_s": round(item["start"], 3),
                 "duration_s": round(item["duration"], 3), "atempo": round(item["tempo"], 4)}
                for item in fitted
            ],
        },
        "subtitles": len(storyboard["cues"]),
        "checks": checks,
        "generated_by": "tools/gen_gpio_rc_adc_video.py",
    }
    (OUT / "media-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log("report", f"wrote {(OUT / 'media-report.json').relative_to(ROOT)}")

    if not args.keep_frames:
        shutil.rmtree(frame_dir, ignore_errors=True)
        shutil.rmtree(audio_dir, ignore_errors=True)
        log("clean", "removed .temp frames and narration clips")
    log("done", f"final video: {mp4.relative_to(ROOT)}")



if __name__ == "__main__":
    main()
