# -*- coding: utf-8 -*-
"""Порівняння двох прогонів скріншотів (вимір природної варіативності даних)."""
import sys
from pathlib import Path
from PIL import Image, ImageChops
shots = Path(__file__).resolve().parent / "shots"
la, lb = sys.argv[1], sys.argv[2]
for p in sorted(shots.glob(la + "-*.png")):
    tab = p.name[len(la) + 1:]
    q = shots / (lb + "-" + tab)
    if not q.exists():
        continue
    ia, ib = Image.open(p).convert("RGB"), Image.open(q).convert("RGB")
    if ia.size != ib.size:
        print("%-10s SIZE mismatch" % tab); continue
    d = ImageChops.difference(ia, ib)
    h = d.histogram()
    px = ia.size[0] * ia.size[1]
    changed = sum(h[i * 256 + j] for i in range(3) for j in range(1, 256))
    print("%-10s changed_px=%.4f%% bbox=%s" % (tab, 100.0 * changed / px, d.getbbox()))
