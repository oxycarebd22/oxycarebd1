#!/usr/bin/env python
"""WCAG contrast check for theme token pairs (Wave 4.11).

Parses hex vars from frontend/assets/css/theme.css (light :root and the
data-theme="dark" block) and reports ratios for text/background pairs.
Exits non-zero if any checked pair is below 4.5:1.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend/assets/css/theme.css").read_text(encoding="utf-8")


def block_vars(selector_pattern):
    m = re.search(selector_pattern + r"\s*\{([^}]*)\}", CSS)
    if not m:
        return {}
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{3,8})", m.group(1)))


def luminance(hexcolor):
    h = hexcolor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)][:3]

    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


PAIRS = [
    ("text", "bg"), ("text", "surface"), ("muted", "bg"), ("muted", "surface"),
    ("brand", "surface"), ("success", "success-bg"), ("warning", "warning-bg"),
    ("danger", "danger-bg"), ("info", "info-bg"),
]

failures = []
for name, pattern in (("light", r":root"), ("dark", r':root\[data-theme="dark"\]')):
    vars_ = block_vars(pattern)
    print(f"[{name}]")
    for fg, bg in PAIRS:
        if fg not in vars_ or bg not in vars_:
            print(f"  skip {fg}/{bg}")
            continue
        r = ratio(vars_[fg], vars_[bg])
        status = "OK " if r >= 4.5 else "FAIL"
        print(f"  {status} --{fg} on --{bg}: {r:.2f}:1")
        if r < 4.5:
            failures.append((name, fg, bg, round(r, 2)))

if failures:
    print("CONTRAST FAILURES:", failures)
    sys.exit(1)
print("contrast ok: all checked pairs >= 4.5:1")
