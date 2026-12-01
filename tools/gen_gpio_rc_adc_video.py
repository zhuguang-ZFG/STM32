#!/usr/bin/env python3
"""Render the 20 s GPIO -> RC -> ADC explainer from real ngspice data and a Three.js page.

    python tools/gen_gpio_rc_adc_video.py --check   # ngspice data + page/layout checks only
    python tools/gen_gpio_rc_adc_video.py --1080p   # 1920x1080 publish master + Bilibili cover
    python tools/gen_gpio_rc_adc_video.py --whiteboard --1080p  # semantic ink-to-color whiteboard master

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
import time
import urllib.error
import urllib.request
import wave
from functools import partial
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "video" / "gpio-rc-adc"
OUT = ROOT / "final-videos" / "gpio-rc-adc"
WORK = ROOT / ".temp" / "gpio-rc-adc"
DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"
SAPI_VOICE = "Microsoft Huihui Desktop"
NARRATION_DIR = SRC / "narration"
AUDIO_SUFFIXES = (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac")
AI_VOICE_LABEL = "AI 配音"
FILE_VOICE_LABEL = "授权配音"
AZURE_TTS_ENDPOINT = "https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"
AZURE_OUTPUT_FORMAT = "audio-24khz-48kbitrate-mono-mp3"
LAYOUT_TOL = 2.0
CHART_MIN_FONT = 11.0
CAPTURE_SCALE_1080P = 1.5
PUBLISH_WIDTH = 1920
PUBLISH_HEIGHT = 1080
PUBLISH_BITRATE = "6M"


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


def _norm_text(value: str) -> str:
    return "".join(value.split())


def load_storyboard(path: Path | None = None, expected_duration: float = 20.0) -> dict:
    path = path or SRC / "storyboard.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if abs(data["duration"] - expected_duration) > 1e-9 or data["fps"] != 30:
        fail(f"storyboard must be {expected_duration:g} s at 30 fps, got {data['duration']} s / {data['fps']} fps")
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
        if _norm_text(cue["subtitle"]) != _norm_text(cue["say"]):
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
        "timing": storyboard.get("timing"),
        "effects": storyboard.get("effects"),
        "series": storyboard.get("series"),
        "episode": storyboard.get("episode"),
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
    canvasBuffer: {w: document.querySelector('#scene').width, h: document.querySelector('#scene').height},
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
    expected_buffer = (
        round(snapshot["canvas"]["w"] * snapshot["viewport"]["dpr"]),
        round(snapshot["canvas"]["h"] * snapshot["viewport"]["dpr"]),
    )
    actual_buffer = (snapshot["canvasBuffer"]["w"], snapshot["canvasBuffer"]["h"])
    if actual_buffer != expected_buffer:
        problems.append(
            f"t={at:g}: canvas backing buffer is {actual_buffer[0]}x{actual_buffer[1]}, "
            f"expected {expected_buffer[0]}x{expected_buffer[1]} at dpr {snapshot['viewport']['dpr']:g}"
        )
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


def check_page(storyboard: dict, spice: dict, scale: float = 1.0) -> None:
    from PIL import Image
    from playwright.sync_api import sync_playwright

    server, base = serve_root()
    check_dir = WORK / "check"
    shutil.rmtree(check_dir, ignore_errors=True)
    check_dir.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(args=["--enable-unsafe-swiftshader", "--force-color-profile=srgb"])
            context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=scale)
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
                context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=scale)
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
                    expected = (round(1280 * scale), round(720 * scale))
                    if image.size != expected:
                        problems.append(f"t={t:g}: frame is {image.size[0]}x{image.size[1]}, expected {expected[0]}x{expected[1]}")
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
                    expected = (round(1280 * scale), round(720 * scale))
                    if image.size != expected:
                        problems.append(f"t={t:g} replay: frame is {image.size[0]}x{image.size[1]}, expected {expected[0]}x{expected[1]}")
            replay_context.close()
            if console:
                problems += [f"browser console {line}" for line in console]

            if problems:
                for problem in problems:
                    log("BAD", problem)
                fail(f"{len(problems)} page/layout problems")
            log("page", f"layout, readouts, {len(hashes)} distinct {round(1280 * scale)}x{round(720 * scale)} frames; fresh replay pixel-identical")
            log("spice", f"tau={spice['tau_fit_ms']} ms  v15={spice['vout_15ms']} V  adc15={spice['adc_15ms']}")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

def load_whiteboard_annotation(storyboard: dict, path: Path | None = None, expected_duration_ms: int = 20000) -> dict:
    path = path or SRC / "whiteboard.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"invalid whiteboard annotation: {exc}")
    if data.get("canvas") != {"width": 1280, "height": 720}:
        fail("whiteboard canvas must be 1280x720")
    if data.get("sceneDurationMs") != expected_duration_ms:
        fail(f"whiteboard sceneDurationMs must be {expected_duration_ms}")
    cues = storyboard["cues"]
    elements = data.get("elements", [])
    if len(elements) != len(cues):
        fail(f"whiteboard needs one element per cue, got {len(elements)} for {len(cues)} cues")
    previous_end = 0
    for index, element in enumerate(elements):
        cue = cues[index]
        if element.get("id") != cue["id"] or element.get("sequence") != index + 1:
            fail(f"whiteboard element {index} must be sequence {index + 1} with id {cue['id']}")
        if _norm_text(element.get("subtitle", "")) != _norm_text(cue["say"]):
            fail(f"whiteboard element {cue['id']} subtitle must transcribe the cue")
        region = element.get("region", {})
        values = [region.get(key) for key in ("x", "y", "width", "height")]
        if not all(isinstance(value, int) for value in values):
            fail(f"whiteboard element {cue['id']} region must use integer pixels")
        x, y, width, height = values
        if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > 1280 or y + height > 720:
            fail(f"whiteboard element {cue['id']} region is outside the canvas: {region}")
        reveal = element.get("reveal", {})
        start = reveal.get("startMs")
        duration = reveal.get("durationMs")
        if not isinstance(start, int) or not isinstance(duration, int) or duration <= 0:
            fail(f"whiteboard element {cue['id']} reveal needs integer startMs/durationMs")
        end = start + duration
        if start < cue["start"] * 1000 or end > cue["end"] * 1000:
            fail(f"whiteboard element {cue['id']} reveal {start}-{end} ms is outside its cue")
        if start < previous_end:
            fail(f"whiteboard element {cue['id']} overlaps the previous region in time")
        previous_end = end
        for protected in reveal.get("protectedRegions", []):
            px, py = protected.get("x"), protected.get("y")
            pw, ph = protected.get("width"), protected.get("height")
            if not all(isinstance(value, int) for value in (px, py, pw, ph)):
                fail(f"whiteboard element {cue['id']} protected region must use integer pixels")
            if px < 0 or py < 0 or pw <= 0 or ph <= 0 or px + pw > 1280 or py + ph > 720:
                fail(f"whiteboard element {cue['id']} protected region is outside the canvas")
    if elements[0]["reveal"]["startMs"] < 100:
        fail("whiteboard first frame must stay clean for at least 100 ms")
    if data["sceneDurationMs"] - previous_end < 500:
        fail("whiteboard must reserve at least 500 ms for the final full-image gaze")
    log("whiteboard", f"annotation: {len(elements)} semantic regions, final gaze {data['sceneDurationMs'] - previous_end} ms")
    return data


WHITEBOARD_DOM_JS = """() => ({
  title: document.querySelector('#title').textContent,
  subtitle: document.querySelector('#subtitle-text').textContent,
  voltage: document.querySelector('#voltage').textContent,
  voltageNote: document.querySelector('#voltage-note').textContent,
  adc: document.querySelector('#adc').textContent,
  adcNote: document.querySelector('#adc-note').textContent,
  adcWarn: document.querySelector('#adc').classList.contains('warn'),
})"""


def check_whiteboard_page(
    storyboard: dict,
    spice: dict,
    scale: float = 1.0,
    annotation_path: Path | None = None,
    expected_duration_ms: int = 20000,
) -> None:
    from PIL import Image
    from playwright.sync_api import sync_playwright

    annotation = load_whiteboard_annotation(storyboard, annotation_path, expected_duration_ms)
    annotation_name = annotation_path.name if annotation_path else "whiteboard.json"
    duration = storyboard["duration"]
    long_mode = duration > 20
    immediate_t, early_t = (3.6, 6.0) if long_mode else (1.8, 3.9)
    sample_t, nearly_t, settled_t, final_t = (68.0, 83.0, 86.0, 89.8) if long_mode else (15.0, 18.15, 18.6, 19.8)
    first = annotation["elements"][0]
    pen_times = (
        ((first["reveal"]["startMs"] + first["reveal"]["durationMs"] * 0.25) / 1000, "ink", 0.375),
        ((first["reveal"]["startMs"] + first["reveal"]["durationMs"] * 0.8) / 1000, "color", 0.4),
    )
    server, base = serve_root()
    check_dir = WORK / "check-whiteboard"
    shutil.rmtree(check_dir, ignore_errors=True)
    check_dir.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(args=["--enable-unsafe-swiftshader", "--force-color-profile=srgb"])

            def fresh_page():
                context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=scale)
                page = context.new_page()
                page.on("pageerror", lambda exc: problems.append(f"pageerror: {exc}"))
                page.on("console", lambda msg: problems.append(f"console: {msg.text}") if msg.type == "error" else None)
                page.add_init_script("window.__CAPTURE__ = true;")
                page.goto(base + f"/video/gpio-rc-adc/whiteboard.html?capture=1&annotation={annotation_name}", wait_until="load")
                page.wait_for_function("window.videoReady === true", timeout=45000)
                return context, page

            def snapshot(page, t: float) -> tuple[dict, dict]:
                page.evaluate("t => window.renderAt(t)", t)
                return page.evaluate("t => window.whiteboardDebug(t)", t), page.evaluate(WHITEBOARD_DOM_JS)

            context, page = fresh_page()
            info = page.evaluate("window.videoInfo")
            if info != {"duration": duration, "fps": 30, "width": 1280, "height": 720}:
                problems.append(f"window.videoInfo mismatch: {info}")
            for cue, element in zip(storyboard["cues"], annotation["elements"]):
                t = element["reveal"]["startMs"] / 1000 + 0.35
                debug, dom_state = snapshot(page, t)
                expected_visible = [
                    element["id"] for element in annotation["elements"]
                    if element["reveal"]["startMs"] <= t * 1000
                ]
                if set(debug["visibleElements"]) != set(expected_visible):
                    problems.append(f"t={t:g}: visible regions {debug['visibleElements']} != {expected_visible}")
                if debug["activeElement"] != cue["id"]:
                    problems.append(f"t={t:g}: active region {debug['activeElement']!r} != {cue['id']!r}")
                if debug["futureLeaks"]:
                    problems.append(f"t={t:g}: future region leak: {debug['futureLeaks']}")
                if dom_state["title"] != cue["title"] or dom_state["subtitle"] != cue["subtitle"]:
                    problems.append(f"t={t:g}: title/subtitle mismatch")

            debug, _ = snapshot(page, 0.1)
            if debug["visibleElements"]:
                problems.append(f"t=0.1: first frame is not clean: {debug['visibleElements']}")
            if debug["paperColor"].lower() not in ("#f5ebd7", "rgb(245, 235, 215)"):
                problems.append(f"t=0.1: paper color is {debug['paperColor']!r}")
            if debug["fx"]["chargeParticles"] != 0 or debug["fx"]["pulse"] is not None or debug["fx"]["activeHighlight"] != 0:
                problems.append(f"t=0.1: motion effects should be idle, got {debug['fx']}")
            debug, immediate = snapshot(page, immediate_t)
            if immediate["adc"] != "0" or "立即采样" not in immediate["adcNote"] or not immediate["adcWarn"]:
                problems.append(f"t={immediate_t:g}: immediate-sample failure state missing: {immediate}")
            if debug["penText"] != "小电讲电路" or not debug["pen"]["visible"]:
                problems.append(f"t={immediate_t:g}: creator pen branding missing: {debug}")
            if debug["fx"]["pulse"] != "fail" or debug["fx"]["chargeParticles"] <= 0 or debug["fx"]["activeHighlight"] <= 0:
                problems.append(f"t={immediate_t:g}: failure pulse/charge motion missing, got {debug['fx']}")
            for t, phase, expected in pen_times:
                debug, _ = snapshot(page, t)
                if debug["pen"]["phase"] != phase or abs(debug["pen"]["progress"] - expected) > 1e-6:
                    problems.append(
                        f"t={t:g}: pen frontier {debug['pen']} does not match linear {phase} progress {expected}"
                    )
            debug, early = snapshot(page, early_t)
            if not early["adc"].isdigit() or int(early["adc"]) <= 0 or "0 码" in early["adcNote"]:
                problems.append(f"t={early_t:g}: early charge state is inconsistent: {early}")
            if debug["fx"]["pulse"] is not None or debug["fx"]["chargeParticles"] <= 0:
                problems.append(f"t={early_t:g}: charge flow state inconsistent, got {debug['fx']}")
            debug, sample = snapshot(page, sample_t)
            if sample["adc"] != "3181" or not sample["voltage"].startswith("2.56"):
                problems.append(f"t={sample_t:g}: sample readout mismatch: {sample}")
            if debug["fx"]["pulse"] != "sample" or debug["fx"]["traces"].get("tau") != 1 or debug["fx"]["traces"].get("sample") != 1:
                problems.append(f"t={sample_t:g}: sample pulse/data cursor incomplete, got {debug['fx']}")
            if debug["fx"]["traces"].get("settle") != 0:
                problems.append(f"t={sample_t:g}: settle trace leaked before its cue, got {debug['fx']['traces']}")
            _, nearly = snapshot(page, nearly_t)
            if "886" in nearly["adcNote"]:
                problems.append(f"t={nearly_t:g}: settled delta appears before 50 ms: {nearly}")
            debug, settled = snapshot(page, settled_t)
            if settled["adc"] != "4067" or "886" not in settled["adcNote"] or settled["adcWarn"]:
                problems.append(f"t={settled_t:g}: settled readout mismatch: {settled}")
            if debug["fx"]["pulse"] is not None or debug["fx"]["traces"].get("settle") != 1:
                problems.append(f"t={settled_t:g}: settled motion state incomplete, got {debug['fx']}")
            debug, _ = snapshot(page, final_t)
            if not debug["finalGaze"] or debug["pen"]["visible"] or len(debug["visibleElements"]) != len(annotation["elements"]):
                problems.append(f"t={final_t:g}: final gaze invariant failed: {debug}")
            if abs(debug["fx"]["progress"] - final_t / duration) > 1e-6 or debug["fx"]["chargeParticles"] != 0:
                problems.append(f"t={final_t:g}: final progress/particles incorrect, got {debug['fx']}")
            if any(abs(value - 1) > 1e-6 for value in debug["fx"]["traces"].values()):
                problems.append(f"t={final_t:g}: data traces not complete, got {debug['fx']['traces']}")
            context.close()

            times = (0.1, immediate_t, early_t, 27.0, 47.0, sample_t, settled_t, final_t) if long_mode else (0.1, immediate_t, early_t, 5.4, 9.4, sample_t, settled_t, final_t)
            capture_context, capture_page = fresh_page()
            hashes = []
            for t in times:
                debug, _ = snapshot(capture_page, t)
                if debug["futureLeaks"]:
                    problems.append(f"t={t:g}: future region leak in capture: {debug['futureLeaks']}")
                if debug["doc"]["sw"] > 1280 or debug["doc"]["sh"] > 720:
                    problems.append(f"t={t:g}: whiteboard page scrolls {debug['doc']}")
                shot = check_dir / f"t{t:04.1f}.png"
                capture_page.screenshot(path=str(shot))
                mean, stddev = _blank(shot)
                if stddev < 8:
                    problems.append(f"t={t:g}: frame nearly blank (mean {mean:.1f}, std {stddev:.1f})")
                with Image.open(shot) as image:
                    expected = (round(1280 * scale), round(720 * scale))
                    if image.size != expected:
                        problems.append(f"t={t:g}: frame is {image.size}, expected {expected}")
                hashes.append(sha256(shot))
            if len(set(hashes)) != len(hashes):
                problems.append("whiteboard key frames are not all distinct")
            capture_context.close()

            replay_context, replay_page = fresh_page()
            for t, expected in zip(times, hashes):
                snapshot(replay_page, t)
                replay = check_dir / f"replay-t{t:04.1f}.png"
                replay_page.screenshot(path=str(replay))
                if sha256(replay) != expected:
                    problems.append(f"t={t:g}: fresh whiteboard replay differs")
            replay_context.close()
            browser.close()
        if problems:
            for problem in problems:
                log("BAD", problem)
            fail(f"{len(problems)} whiteboard problems")
        log("page", f"whiteboard: {len(annotation['elements'])} semantic regions, no future leaks, {len(times)} distinct frames, final gaze verified")
        log("spice", f"tau={spice['tau_fit_ms']} ms  v15={spice['vout_15ms']} V  adc15={spice['adc_15ms']}")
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


async def edge_tts(text: str, dest: Path, voice: str, rate: str = "+0%", pitch: str = "+0Hz") -> None:
    import edge_tts

    last: Exception | None = None
    for attempt in range(3):
        try:
            com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
            await com.save(str(dest))
            if dest.stat().st_size < 800:
                raise RuntimeError("clip too small")
            return
        except Exception as exc:  # network hiccups are common; retry, then fall back
            last = exc
            await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(str(last))


def azure_tts(
    text: str,
    dest: Path,
    voice: str,
    rate: str = "+0%",
    pitch: str = "+0Hz",
    endpoint: str | None = None,
) -> None:
    key = os.environ.get("AZURE_SPEECH_KEY", "").strip()
    region = os.environ.get("AZURE_SPEECH_REGION", "").strip()
    if not key:
        fail("AZURE_SPEECH_KEY is not set")
    if not region:
        fail("AZURE_SPEECH_REGION is not set")
    if not re.fullmatch(r"[a-z0-9-]+", region):
        fail(f"AZURE_SPEECH_REGION looks invalid: {region!r}")
    if not re.fullmatch(r"[A-Za-z0-9-]+", voice):
        fail(f"Azure voice looks invalid: {voice!r}")
    for label, value, unit in (("rate", rate, "%"), ("pitch", pitch, "Hz")):
        if not re.fullmatch(rf"[+-]?\d+(?:\.\d+)?{unit}", value):
            fail(f"Azure {label} must look like +0{unit}: {value!r}")
    if endpoint is None:
        endpoint = AZURE_TTS_ENDPOINT.format(region=region)
    else:
        parsed = urlparse(endpoint)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            fail(f"Azure test endpoint must be loopback: {endpoint!r}")
    ssml = (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="zh-CN">'
        f'<voice name="{voice}"><prosody rate="{rate}" pitch="{pitch}">{xml_escape(text)}</prosody></voice>'
        "</speak>"
    )
    data = ssml.encode("utf-8")
    last: Exception | None = None
    for attempt in range(3):
        request = urllib.request.Request(
            endpoint,
            data=data,
            method="POST",
            headers={
                "Ocp-Apim-Subscription-Key": key,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": AZURE_OUTPUT_FORMAT,
                "User-Agent": "gpio-rc-adc-video/1.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                audio = response.read()
            if len(audio) < 800:
                raise RuntimeError("Azure Speech returned a suspiciously small clip")
            dest.write_bytes(audio)
            return
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace").strip()[:200]
            if exc.code in (401, 403):
                fail(f"Azure Speech rejected the credentials (HTTP {exc.code}): {detail}")
            last = RuntimeError(f"HTTP {exc.code}: {detail}")
        except Exception as exc:
            last = exc
        time.sleep(1.2 * (attempt + 1))
    raise RuntimeError(str(last))


def synthesize_azure(storyboard: dict, audio_dir: Path, endpoint: str | None = None) -> dict:
    voice = os.environ.get("GPIO_RC_TTS_VOICE", storyboard.get("voice", DEFAULT_VOICE))
    rate = os.environ.get("GPIO_RC_TTS_RATE", storyboard.get("tts_rate", "+0%"))
    pitch = os.environ.get("GPIO_RC_TTS_PITCH", storyboard.get("tts_pitch", "+0Hz"))
    audio_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    for index, cue in enumerate(storyboard["cues"]):
        dest = audio_dir / f"{index:02d}.mp3"
        dest.unlink(missing_ok=True)
        log("tts", f"{cue['id']}: {cue['say']}")
        try:
            azure_tts(cue["say"], dest, voice, rate, pitch, endpoint)
        except Exception as exc:
            fail(f"Azure Speech failed for cue {cue['id']}: {exc}")
        clips.append({"cue": cue["id"], "path": dest, "say": cue["say"]})
    return {
        "voice": voice,
        "fallback": None,
        "rate": rate,
        "pitch": pitch,
        "engine": "azure",
        "label": AI_VOICE_LABEL,
        "clips": clips,
    }


def synthesize(storyboard: dict, audio_dir: Path) -> dict:
    engine = os.environ.get("GPIO_RC_TTS_ENGINE", storyboard.get("tts_engine", "edge")).strip().lower()
    if engine in {"file", "files", "narration", "recording"}:
        return synthesize_from_files(storyboard)
    if engine in {"azure", "azure-tts", "azure_speech", "azure-speech"}:
        return synthesize_azure(storyboard, audio_dir)
    if engine not in {"edge", "sapi"}:
        fail(f"unknown GPIO_RC_TTS_ENGINE={engine!r}; use edge, sapi, files, or azure")
    voice = os.environ.get("GPIO_RC_TTS_VOICE", storyboard.get("voice", DEFAULT_VOICE))
    rate = os.environ.get("GPIO_RC_TTS_RATE", storyboard.get("tts_rate", "+0%"))
    pitch = os.environ.get("GPIO_RC_TTS_PITCH", storyboard.get("tts_pitch", "+0Hz"))
    audio_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    fallback_reason = None
    used_voice = voice
    used_engine = engine
    for index, cue in enumerate(storyboard["cues"]):
        dest = audio_dir / f"{index:02d}.mp3"
        dest.unlink(missing_ok=True)
        log("tts", f"{cue['id']}: {cue['say']}")
        if engine == "sapi":
            used_voice = SAPI_VOICE + " (SAPI)"
            sapi_tts(cue["say"], dest)
        else:
            try:
                asyncio.run(edge_tts(cue["say"], dest, voice, rate, pitch))
            except Exception as exc:
                fallback_reason = f"edge-tts {voice} failed: {exc}"
                used_voice = SAPI_VOICE + " (SAPI)"
                used_engine = "sapi"
                log("warn", fallback_reason + f" -> {SAPI_VOICE}")
                sapi_tts(cue["say"], dest)
        clips.append({"cue": cue["id"], "path": dest, "say": cue["say"]})
    return {
        "voice": used_voice,
        "fallback": fallback_reason,
        "rate": rate,
        "pitch": pitch,
        "engine": used_engine,
        "label": AI_VOICE_LABEL,
        "clips": clips,
    }


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        check=True, text=True, capture_output=True,
    )
    return float(result.stdout.strip())


def _find_narration_clip(directory: Path, index: int, cue_id: str) -> Path | None:
    for stem in (f"{index:02d}", f"{index:02d}-{cue_id}", f"{index:02d}_{cue_id}", cue_id):
        for candidate in sorted(directory.glob(f"{stem}.*")):
            if candidate.is_file() and candidate.suffix.lower() in AUDIO_SUFFIXES:
                return candidate
    return None


def synthesize_from_files(storyboard: dict) -> dict:
    directory = Path(os.environ.get("GPIO_RC_NARRATION_DIR", str(NARRATION_DIR))).expanduser()
    if not directory.is_dir():
        fail(f"narration directory not found: {directory} (set GPIO_RC_NARRATION_DIR)")
    clips = []
    for index, cue in enumerate(storyboard["cues"]):
        source = _find_narration_clip(directory, index, cue["id"])
        if source is None:
            fail(f"missing narration for cue {cue['id']}: expected {index:02d}-{cue['id']}.wav in {directory}")
        if source.stat().st_size < 800:
            fail(f"narration for cue {cue['id']} is empty: {source}")
        duration = probe_duration(source)
        if duration < 0.5:
            fail(f"narration for cue {cue['id']} is only {duration:.2f}s: {source}")
        log("tts", f"{cue['id']}: {source.name} ({duration:.2f}s)")
        clips.append({"cue": cue["id"], "path": source, "say": cue["say"]})
    label = os.environ.get("GPIO_RC_NARRATION_LABEL", FILE_VOICE_LABEL).strip() or FILE_VOICE_LABEL
    return {
        "voice": "file narration",
        "fallback": None,
        "rate": "native",
        "pitch": "native",
        "engine": "files",
        "label": label,
        "clips": clips,
    }


def fit_and_place(storyboard: dict, narration: dict, audio_dir: Path) -> list[dict]:
    audio_dir.mkdir(parents=True, exist_ok=True)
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


def make_sfx(kind: str, dest: Path) -> None:
    sample_rate = 44100
    durations = {"click": 0.10, "error": 0.32, "pour": 0.70, "whoosh": 0.45, "ding": 0.55, "beep": 0.16, "chime": 0.80, "success": 1.00}
    duration = durations.get(kind, 0.25)
    frames = int(sample_rate * duration)
    seed = 123456789
    pcm = bytearray()
    for index in range(frames):
        t = index / sample_rate
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        noise = seed / 0x7FFFFFFF * 2 - 1
        if kind == "click":
            value = math.sin(2 * math.pi * 1400 * t) * math.exp(-t * 55)
        elif kind == "error":
            value = (math.sin(2 * math.pi * 180 * t) + 0.45 * math.sin(2 * math.pi * 360 * t)) * math.exp(-t * 11)
        elif kind == "pour":
            value = noise * (0.35 + 0.65 * math.sin(math.pi * t / duration)) * 0.45
        elif kind == "whoosh":
            value = noise * math.sin(math.pi * t / duration) ** 2 * 0.55
        elif kind == "ding":
            value = (math.sin(2 * math.pi * 880 * t) + 0.35 * math.sin(2 * math.pi * 1320 * t)) * math.exp(-t * 6)
        elif kind == "beep":
            value = math.sin(2 * math.pi * 660 * t) * math.sin(math.pi * t / duration) ** 2
        elif kind in ("chime", "success"):
            value = (math.sin(2 * math.pi * 523.25 * t) + 0.55 * math.sin(2 * math.pi * 783.99 * t) + 0.30 * math.sin(2 * math.pi * 1046.5 * t)) * math.exp(-t * 4)
        else:
            value = noise * math.exp(-t * 18)
        pcm += int(max(-1.0, min(1.0, value * 0.55)) * 32767).to_bytes(2, "little", signed=True)
    with wave.open(str(dest), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm)


def mix_audio(duration: float, fitted: list[dict], dest: Path, sfx_events: list[dict] | None = None) -> None:
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for item in fitted:
        cmd += ["-i", str(item["path"])]
    sfx_dir = dest.parent / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    sfx_paths = []
    for index, event in enumerate(sfx_events or []):
        path = sfx_dir / f"{index:02d}-{event['kind']}.wav"
        make_sfx(event["kind"], path)
        sfx_paths.append((event, path))
        cmd += ["-i", str(path)]
    chains = []
    for index, item in enumerate(fitted):
        delay = int(round(item["start"] * 1000))
        chains.append(f"[{index}:a]aformat=sample_rates=44100:channel_layouts=mono,adelay={delay}:all=1[a{index}]")
    labels = [f"[a{index}]" for index in range(len(fitted))]
    for index, (event, _) in enumerate(sfx_paths):
        input_index = len(fitted) + index
        delay = int(round(event["time"] * 1000))
        chains.append(f"[{input_index}:a]volume=0.22,adelay={delay}:all=1[s{index}]")
        labels.append(f"[s{index}]")
    mix = "".join(labels) + (
        f"amix=inputs={len(labels)}:normalize=0:duration=longest,"
        f"apad=whole_dur={duration},atrim=0:{duration},"
        "loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )
    cmd += ["-filter_complex", ";".join(chains + [mix]), "-map", "[aout]", "-ar", "44100", "-ac", "1", str(dest)]
    run(cmd)
    log("audio", f"mixed {len(fitted)} cues + {len(sfx_paths)} SFX -> {dest.name} ({probe_duration(dest):.2f}s)")


# ---------------------------------------------------------------- frames / encode


def render_frames(storyboard: dict, frame_dir: Path, scale: float = 1.0, whiteboard: bool = False, annotation_name: str = "whiteboard.json") -> int:
    from playwright.sync_api import sync_playwright

    server, base = serve_root()
    total = int(round(storyboard["duration"] * storyboard["fps"]))
    shutil.rmtree(frame_dir, ignore_errors=True)
    frame_dir.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(args=["--enable-unsafe-swiftshader", "--force-color-profile=srgb"])
            context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=scale)
            page = context.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.add_init_script("window.__CAPTURE__ = true;")
            page.goto(base + (f"/video/gpio-rc-adc/whiteboard.html?capture=1&annotation={annotation_name}" if whiteboard else "/video/gpio-rc-adc/index.html?capture=1"), wait_until="load")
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


def encode(storyboard: dict, frame_dir: Path, audio: Path, dest: Path, publish: bool = False) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-framerate", str(storyboard["fps"]), "-i", str(frame_dir / "%05d.png"),
        "-i", str(audio),
        "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
    ]
    if publish:
        cmd += ["-b:v", PUBLISH_BITRATE, "-maxrate", "8M", "-bufsize", "12M"]
    else:
        cmd += ["-crf", "18"]
    cmd += [
        "-c:a", "aac", "-b:a", "192k" if publish else "128k", "-shortest", "-movflags", "+faststart",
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


def extract_artifacts(storyboard: dict, mp4: Path, report_dir: Path, suffix: str = "") -> tuple[Path, Path]:
    poster = report_dir / f"poster{suffix}.png"
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(storyboard.get("poster_time", 13.6)), "-i", str(mp4), "-frames:v", "1", str(poster)])
    mids = [int(round(cue.get("shot", (cue["start"] + cue["end"]) / 2) * storyboard["fps"])) for cue in storyboard["cues"]]
    selector = "+".join(f"eq(n\\,{frame})" for frame in mids)
    sheet = report_dir / f"contact-sheet{suffix}.jpg"
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4),
        "-vf", f"select='{selector}',scale=384:216,tile={len(mids)}x1",
        "-frames:v", "1", "-q:v", "3", str(sheet),
    ])
    log("artifacts", f"poster{suffix}.png + contact-sheet{suffix}.jpg ({len(mids)} frames)")
    return poster, sheet

def _cover_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    from PIL import ImageFont

    candidates = [
        Path("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    fail("cover font not found (Microsoft YaHei or Noto Sans CJK required)")


def extract_cover(poster: Path, dest: Path, narration: str = AI_VOICE_LABEL) -> Path:


    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    width, height = 1146, 717
    bg = (7, 17, 31)
    cyan = (56, 189, 248)
    amber = (251, 191, 36)
    green = (52, 211, 153)
    text = (238, 248, 255)
    muted = (147, 169, 189)

    font = _cover_font

    image = Image.new("RGBA", (width, height), bg + (255,))
    glow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse((700, -180, 1320, 440), fill=cyan + (34,))
    glow_draw.ellipse((790, 330, 1280, 850), fill=amber + (24,))
    image = Image.alpha_composite(image, glow.filter(ImageFilter.GaussianBlur(72))).convert("RGB")
    draw = ImageDraw.Draw(image, "RGBA")
    for x in range(0, width, 42):
        draw.line((x, 0, x, height), fill=(148, 163, 184, 10), width=1)
    for y in range(0, height, 42):
        draw.line((0, y, width, y), fill=(148, 163, 184, 10), width=1)

    draw.rounded_rectangle((54, 46, 316, 88), radius=21, fill=(56, 189, 248, 24), outline=(56, 189, 248, 110), width=1)
    draw.text((74, 55), "STM32 · 20 秒原理动画", font=font(20, True), fill=cyan)
    badge_font = font(20, True)
    badge_w = max(98, int(draw.textlength(narration, font=badge_font)) + 40)
    badge_left = 1092 - badge_w
    draw.rounded_rectangle((badge_left, 46, 1092, 88), radius=21, fill=(52, 211, 153, 20), outline=(52, 211, 153, 100), width=1)
    draw.text((badge_left + 20, 55), narration, font=badge_font, fill=green)

    draw.text((58, 128), "GPIO 拉高", font=font(60, True), fill=text)
    draw.text((58, 202), "ADC 却看不到", font=font(60, True), fill=text)
    draw.text((60, 292), "为什么要等 5τ 再采样？", font=font(30), fill=muted)
    draw.text((60, 360), "R 10 kΩ × C 1 µF", font=font(30, True), fill=amber)
    draw.text((60, 404), "τ = 10 ms", font=font(38, True), fill=amber)
    draw.line((60, 472, 488, 472), fill=(56, 189, 248, 70), width=2)
    draw.text((60, 500), "15 ms  →  2.564 V  →  3181", font=font(25, True), fill=text)
    draw.text((60, 544), "5τ      →  3.278 V  →  4067", font=font(25, True), fill=text)
    draw.text((60, 642), "PB0  →  RC 节点  →  PA0 / ADC_IN0", font=font(21), fill=muted)
    draw.line((528, 64, 528, 652), fill=(148, 163, 184, 45), width=1)

    with Image.open(poster) as source:
        source = source.convert("RGB")
        scale = source.width / 1280
        crop_box = (
            round(28 * scale), round(172 * scale),
            round((28 + 730) * scale), round((172 + 358) * scale),
        )
        circuit = source.crop(crop_box).resize((540, 265), Image.Resampling.LANCZOS)
    mask = Image.new("L", circuit.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, circuit.width, circuit.height), radius=18, fill=255)
    image.paste(circuit, (574, 142), mask)
    draw.rounded_rectangle((574, 142, 1114, 407), radius=18, outline=(56, 189, 248, 95), width=2)
    draw.text((586, 420), "充电不是瞬间完成的", font=font(22, True), fill=text)

    left, top, chart_w, chart_h = 602, 486, 472, 122
    draw.line((left, top, left, top + chart_h), fill=(147, 169, 189, 100), width=2)
    draw.line((left, top + chart_h, left + chart_w, top + chart_h), fill=(147, 169, 189, 100), width=2)
    points = []
    for index in range(101):
        ms = index / 2
        volts = 3.3 * (1 - math.exp(-ms / 10))
        points.append((left + ms / 50 * chart_w, top + chart_h - volts / 3.3 * chart_h))
    draw.line(points, fill=amber, width=4, joint="curve")
    for ms, label in ((15, "15 ms"), (50, "5τ")):
        volts = 3.3 * (1 - math.exp(-ms / 10))
        x = left + ms / 50 * chart_w
        y = top + chart_h - volts / 3.3 * chart_h
        draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=amber)
        draw.text((x - 28, top + chart_h + 12), label, font=font(18, True), fill=muted)
    draw.text((left, top - 30), "RC 节点电压", font=font(20, True), fill=muted)

    dest.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(dest, format="PNG", optimize=True)
    log("cover", f"wrote {dest.relative_to(ROOT)} ({dest.stat().st_size / 1024:.0f} KiB, 1146x717)")
    return dest

def extract_whiteboard_cover(poster: Path, dest: Path, duration: float = 20.0, narration: str = AI_VOICE_LABEL) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1146, 717
    paper = (245, 235, 215)
    ink = (63, 58, 52)
    muted = (110, 102, 90)
    cyan = (38, 132, 150)
    amber = (180, 120, 40)
    green = (45, 125, 95)
    image = Image.new("RGB", (width, height), paper)
    draw = ImageDraw.Draw(image)
    for x in range(0, width, 42):
        draw.line((x, 0, x, height), fill=(225, 213, 193), width=1)
    for y in range(0, height, 42):
        draw.line((0, y, width, y), fill=(225, 213, 193), width=1)
    draw.rounded_rectangle((54, 46, 300, 88), radius=21, fill=(232, 222, 201), outline=cyan, width=2)
    draw.text((74, 55), "STM32 · 白板手绘", font=_cover_font(20, True), fill=cyan)
    badge_font = _cover_font(20, True)
    badge_w = max(98, int(draw.textlength(narration, font=badge_font)) + 40)
    badge_left = 1092 - badge_w
    draw.rounded_rectangle((badge_left, 46, 1092, 88), radius=21, fill=(232, 222, 201), outline=green, width=2)
    draw.text((badge_left + 20, 55), narration, font=badge_font, fill=green)
    draw.text((58, 128), "GPIO 拉高", font=_cover_font(60, True), fill=ink)
    draw.text((58, 202), "ADC 却看不到", font=_cover_font(60, True), fill=ink)
    draw.text((60, 292), f"{duration:g} 秒看懂为什么要等 5τ", font=_cover_font(28), fill=muted)
    draw.text((60, 360), "R 10 kΩ × C 1 µF", font=_cover_font(30, True), fill=amber)
    draw.text((60, 404), "τ = 10 ms", font=_cover_font(38, True), fill=amber)
    draw.line((60, 472, 488, 472), fill=cyan, width=2)
    draw.text((60, 500), "15 ms  →  2.564 V  →  3181", font=_cover_font(25, True), fill=ink)
    draw.text((60, 544), "5τ      →  3.278 V  →  4067", font=_cover_font(25, True), fill=ink)
    draw.text((60, 642), "连续笔迹 · ink → color · 字幕驱动", font=_cover_font(21), fill=muted)
    draw.line((528, 64, 528, 652), fill=(190, 178, 158), width=2)

    with Image.open(poster) as source:
        source = source.convert("RGB")
        target_ratio = 600 / 338
        source_ratio = source.width / source.height
        if source_ratio > target_ratio:
            crop_w = round(source.height * target_ratio)
            left = (source.width - crop_w) // 2
            source = source.crop((left, 0, left + crop_w, source.height))
        else:
            crop_h = round(source.width / target_ratio)
            top = (source.height - crop_h) // 2
            source = source.crop((0, top, source.width, top + crop_h))
        preview = source.resize((600, 338), Image.Resampling.LANCZOS)
    mask = Image.new("L", preview.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, preview.width, preview.height), radius=18, fill=255)
    image.paste(preview, (520, 150), mask)
    draw.rounded_rectangle((520, 150, 1120, 488), radius=18, outline=cyan, width=2)
    draw.text((542, 510), "未开始区域不露线，画完的区域保留。", font=_cover_font(22, True), fill=ink)
    dest.parent.mkdir(parents=True, exist_ok=True)
    image.save(dest, format="PNG", optimize=True)
    log("cover", f"wrote {dest.relative_to(ROOT)} ({dest.stat().st_size / 1024:.0f} KiB, 1146x717)")
    return dest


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
        "video_bit_rate": int(video.get("bit_rate") or 0),
        "audio_bit_rate": int(audio.get("bit_rate") or 0) if audio else None,
    }


# ---------------------------------------------------------------- main


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate ngspice data and page layout, then stop")
    parser.add_argument("--keep-frames", action="store_true", help="keep .temp/gpio-rc-adc/frames after encoding")
    parser.add_argument("--1080p", dest="publish_1080p", action="store_true", help="render a 1920x1080, 6 Mbps publish master and Bilibili cover")
    parser.add_argument("--whiteboard", action="store_true", help="render the semantic ink-to-color whiteboard mode")
    parser.add_argument("--long", action="store_true", help="render the 90 s humor cut from storyboard-long.json")
    args = parser.parse_args()

    if args.long and not args.whiteboard:
        fail("--long currently supports the whiteboard mode only")
    expected_duration = 90.0 if args.long else 20.0
    storyboard_path = SRC / ("storyboard-long.json" if args.long else "storyboard.json")
    annotation_path = SRC / ("whiteboard-long.json" if args.long else "whiteboard.json")
    expected_duration_ms = int(expected_duration * 1000)
    storyboard = load_storyboard(storyboard_path, expected_duration)
    rows = run_ngspice()
    spice = validate_spice(storyboard, rows)
    data_path = write_data(storyboard, rows, spice)
    if args.whiteboard:
        load_whiteboard_annotation(storyboard, annotation_path, expected_duration_ms)
        check_whiteboard_page(
            storyboard,
            spice,
            CAPTURE_SCALE_1080P if args.publish_1080p else 1.0,
            annotation_path,
            expected_duration_ms,
        )
    else:
        check_page(storyboard, spice, CAPTURE_SCALE_1080P if args.publish_1080p else 1.0)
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
    mix_audio(storyboard["duration"], fitted, soundtrack, storyboard.get("sfx"))

    annotation_name = annotation_path.name if args.whiteboard else "whiteboard.json"
    render_frames(storyboard, frame_dir, CAPTURE_SCALE_1080P if args.publish_1080p else 1.0, whiteboard=args.whiteboard, annotation_name=annotation_name)
    length_suffix = "-90s" if args.long else "-20s"
    suffix = length_suffix + ("-whiteboard" if args.whiteboard else "") + ("-1080p" if args.publish_1080p else "")
    stem = f"gpio-rc-adc{length_suffix}" + ("-whiteboard" if args.whiteboard else "") + ("-1080p" if args.publish_1080p else "")
    mp4 = OUT / f"{stem}.mp4"
    encode(storyboard, frame_dir, soundtrack, mp4, publish=args.publish_1080p)
    srt = OUT / f"{stem}.srt"
    write_srt(storyboard, srt)
    poster, sheet = extract_artifacts(storyboard, mp4, OUT, suffix)
    narration_label = narration.get("label", AI_VOICE_LABEL)
    cover = (
        extract_whiteboard_cover(
            poster,
            OUT / f"bilibili-cover-whiteboard{'-90s' if args.long else ''}.png",
            storyboard["duration"],
            narration_label,
        )
        if args.whiteboard
        else extract_cover(poster, OUT / "bilibili-cover.png", narration_label)
    )
    media = probe_media(mp4)
    loudness = measure_loudness(mp4)
    expected_frames = int(round(storyboard["duration"] * storyboard["fps"]))
    expected_resolution = (PUBLISH_WIDTH, PUBLISH_HEIGHT) if args.publish_1080p else (1280, 720)
    resolution_check = "resolution_1920x1080" if args.publish_1080p else "resolution_1280x720"
    checks = {
        f"duration_{int(storyboard['duration'])}s": abs(media["duration_s"] - storyboard["duration"]) <= 0.05,
        resolution_check: (media["width"], media["height"]) == expected_resolution,
        "fps_30": media["fps"] in ("30/1", "30"),
        f"frames_{expected_frames}": media["frames"] == expected_frames,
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
        "storyboard": str(storyboard_path.relative_to(ROOT)).replace("\\", "/"),
        "netlist": "video/gpio-rc-adc/netlist.cir",
        "data": "video/gpio-rc-adc/data.js",
        "series": storyboard.get("series"),
        "episode": storyboard.get("episode"),
        "capture": {
            "mode": "whiteboard" if args.whiteboard else "threejs",
            "design_width": 1280,
            "design_height": 720,
            "device_scale_factor": CAPTURE_SCALE_1080P if args.publish_1080p else 1.0,
            "output_width": expected_resolution[0],
            "output_height": expected_resolution[1],
            "target_video_bitrate": PUBLISH_BITRATE if args.publish_1080p else None,
        },
        "spice": spice,
        "media": media,
        "loudness": loudness,
        "sha256": {
            "mp4": sha256(mp4),
            "srt": sha256(srt),
            "data.js": sha256(data_path),
            "poster": sha256(poster),
            "contact_sheet": sha256(sheet),
            "cover": sha256(cover),
        },
        "narration": {
            "engine": narration.get("engine", "edge"),
            "label": narration.get("label", AI_VOICE_LABEL),
            "voice": narration["voice"],
            "fallback": narration["fallback"],
            "rate": narration["rate"],
            "pitch": narration["pitch"],
            "clips": [
                {"cue": item["cue"], "start_s": round(item["start"], 3),
                 "duration_s": round(item["duration"], 3), "atempo": round(item["tempo"], 4)}
                for item in fitted
            ],
        },
        "sfx": storyboard.get("sfx", []),
        "subtitles": len(storyboard["cues"]),
        "checks": checks,
        "generated_by": "tools/gen_gpio_rc_adc_video.py",
    }
    report_path = OUT / f"media-report{suffix}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log("report", f"wrote {report_path.relative_to(ROOT)}")

    if not args.keep_frames:
        shutil.rmtree(frame_dir, ignore_errors=True)
        shutil.rmtree(audio_dir, ignore_errors=True)
        log("clean", "removed .temp frames and narration clips")
    log("done", f"final video: {mp4.relative_to(ROOT)}")



if __name__ == "__main__":
    main()
