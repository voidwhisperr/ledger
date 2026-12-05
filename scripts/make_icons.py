
import os, subprocess, sys
from playwright.sync_api import sync_playwright
from PIL import Image
OUT = r"C:/Users/User/OneDrive/Документы/deepseek-harness/default-workspace/icons"
os.makedirs(OUT, exist_ok=True)

HTML = """<!doctype html><html><head><meta charset=utf-8><style>
html,body{margin:0;padding:0;background:#0E1014}
.stage{width:1024px;height:1024px;display:flex;align-items:center;justify-content:center;background:#0E1014}
svg{width:880px;height:880px}
</style></head><body><div class=stage>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<defs>
<linearGradient id="a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F9FBFE"/><stop offset="1" stop-color="#B2BCCC"/></linearGradient>
<linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#CED6E4"/><stop offset="1" stop-color="#7E8A9E"/></linearGradient>
<linearGradient id="p" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#B7F5D2"/><stop offset="1" stop-color="#4FBF86"/></linearGradient>
<clipPath id="sq"><rect x="4" y="4" width="56" height="56" rx="12"/></clipPath>
</defs>
<g clip-path="url(#sq)">
<rect x="4" y="4" width="56" height="56" fill="url(#a)"/>
<path d="M60 4 L60 60 L4 60 Z" fill="url(#b)"/>
<line x1="-2" y1="66" x2="66" y2="-2" stroke="#0E1014" stroke-width="7"/>
</g>
<circle cx="49.5" cy="49.5" r="12" fill="#0E1014"/>
<circle cx="49.5" cy="49.5" r="10.6" fill="url(#p)"/>
<path d="M44 49.5h11M49.5 44v11" stroke="#0A0C10" stroke-width="3" stroke-linecap="round"/>
</svg></div></body></html>"""
open(os.path.join(OUT, "icon.html"), "w", encoding="utf-8").write(HTML)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1024, "height": 1024}, device_scale_factor=1)
    pg.goto("file:///" + os.path.join(OUT, "icon.html").replace("\\", "/"))
    pg.wait_for_timeout(400)
    pg.screenshot(path=os.path.join(OUT, "master.png"))
    b.close()

m = Image.open(os.path.join(OUT, "master.png")).convert("RGB")
for size in (180, 192, 512, 1024):
    m.resize((size, size), Image.LANCZOS).save(os.path.join(OUT, "icon-%d.png" % size))
# maskable: safe zone — scale mark to 78% on full-bleed background
for size in (192, 512):
    canvas = Image.new("RGB", (size, size), (14, 16, 20))
    inner = int(size * 0.78)
    img = m.resize((inner, inner), Image.LANCZOS)
    off = (size - inner) // 2
    canvas.paste(img, (off, off))
    canvas.save(os.path.join(OUT, "icon-maskable-%d.png" % size))
print("generated", sorted(os.listdir(OUT)))
