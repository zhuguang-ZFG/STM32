# -*- coding: utf-8 -*-
"""Content regression: frozen facts in ch31 figures must match
docs/v5-motion/38-encoder-speed-measurement.md (the chapter's corrections)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fig_ch31 import wrap_triage  # noqa: E402


def svg_text():
    return wrap_triage().svg()


def test_wrap_delta_is_106_not_6():
    """65530 → 100 wraps to +106; the plate must not print the stale +6."""
    t = svg_text()
    assert "mod 65536 − 32768 = +106" in t
    assert "− 32768 = +6" not in t


def test_window_count_is_44_not_4400():
    """600 rpm = 10 rev/s; a 10 ms window holds 44 counts, not 4400 (100x)."""
    t = svg_text()
    assert "10 ms 窗最多 44 计数" in t
    assert "4400" not in t
