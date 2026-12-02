# -*- coding: utf-8 -*-
"""Порівняння скріншотів до/після CSP-рефакторингу."""
import sys
from pathlib import Path
from PIL import Image, ImageChops

shots = Path(__file__).resolve().parent / "shots"
pairs = sorted(p.name for p in shots.glob("phase0-baseline-*.png"))
for a in pairs:
    tab = a[len("phase0-baseline-"):]
    b = "phase6-visual-" + tab
    pa, pb = shots / a, shots / b
    if not pb.exists():
        print("%-10s MISSING %s" % (tab, b));
        continue
    ia, ib = Image.open(pa).convert("RGB"), Image.open(pb).convert("RGB")
    if ia.size != ib.size:
        print("%-10s SIZE %s vs %s" % (tab, ia.size, ib.size));
        continue
    diff = ImageChops.difference(ia, ib)
    bbox = diff.getbbox()
    h = diff.histogram()
    px = ia.size[0] * ia.size[1]
    changed = sum(h[i * 256 + j] for i in range(3) for j in range(1, 256))
    print("%-10s changed_px=%.4f%% bbox=%s" % (tab, 100.0 * changed / px, bbox))
