#!/usr/bin/env python3
"""Generate docs/index.html: self-contained visual review, images embedded."""
import base64, io, os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = [
    ("progress/32_ref_westcoast.jpg", "REF vanilla West Coast USA, Redwood Forest"),
    ("progress/31_ref_italy.jpg", "REF vanilla Italy, Norte"),
    ("refs/ref3.jpg", "REF real Glendora Mountain Road"),
    ("refs/ref2.jpg", "REF real Glendora Ridge Road"),
    ("progress/70_gcdensity_mid.jpg", "OURS rebuild51 GC density+fog Mid spawn"),
    ("progress/69_cobble_mid.jpg", "OURS rebuild50 cobble normals Mid spawn"),
    ("progress/68_macro_mid.jpg", "OURS rebuild49 achromatic macro Mid spawn"),
    ("progress/67_gcvswap_mid.jpg", "OURS rebuild48 GC v-swap + achromatic macro (snow overshoot) Mid spawn"),
    ("progress/66_reviewfix_mid.jpg", "OURS rebuild47 review fixes verified Mid spawn"),
    ("progress/65_tufts_mid.jpg", "OURS rebuild46 tuft demotion Mid spawn (GC cards flat - regression)"),
    ("progress/64_terrain8_mid.jpg", "OURS rebuild45 terrain straw Mid spawn"),
    ("progress/61_terrain5_mid.jpg", "OURS rebuild42 terrain macro fix Mid spawn"),
    ("progress/57_terrain_mid.jpg", "OURS rebuild38 terrain overshoot black Mid spawn"),
    ("progress/56_species_mid.jpg", "OURS rebuild37 chaparral species Mid spawn"),
    ("progress/55_species_sheet.jpg", "OURS chaparral species contact sheet"),
    ("progress/54_gc_dense_mid.jpg", "OURS rebuild35 GroundCover dense Mid spawn"),
    ("progress/41_ground5_mid.jpg", "OURS rebuild23 ground pass 5 Mid spawn"),
    ("progress/40_ground4_mid.jpg", "OURS rebuild22 ground pass 4 Mid spawn"),
    ("progress/38_ground2_mid.jpg", "OURS rebuild20 ground pass 2 Mid spawn"),
    ("progress/37_ground_mid.jpg", "OURS rebuild19 ground pass Mid spawn"),
    ("progress/36_fix_mid.jpg", "OURS rebuild18 roadside+veg fixes Mid spawn"),
    ("progress/35_roadside_veg_mid.jpg", "OURS rebuild17 poles/walls/rockfall, flaws visible"),
    ("progress/34_road_mid.jpg", "OURS rebuild16 road surface Mid spawn"),
    ("progress/33_vs_topmaps.jpg", "Stack: West Coast / Italy / ours"),
    ("progress/28_farhills_mid.jpg", "OURS rebuild14 far hills + seam"),
    ("progress/26_tuned_mid.jpg", "OURS rebuild13 tuned vegetation"),
    ("progress/24_vanilla_veg_mid.jpg", "OURS rebuild12 vanilla vegetation"),
    ("progress/21_vs_real_v2.jpg", "OURS color v2 vs real"),
    ("progress/16_top3b_mid.jpg", "OURS GroundCover + terrain PBR"),
    ("progress/11_fixed_spawn_vulkan.jpg", "OURS first working build, Foothills"),
]

def embed(path, w=900):
    im = Image.open(os.path.join(ROOT, path)).convert("RGB")
    if im.width > w:
        im = im.resize((w, int(im.height * w / im.width)))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=74)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

review = open(os.path.join(ROOT, "REVIEW.md")).read()
import html
parts = ["<!doctype html><meta charset=utf-8><title>beamng-gmr visual review</title>",
"<meta name=viewport content='width=device-width, initial-scale=1'>" "<style>body{font-family:system-ui;max-width:900px;margin:2em auto;padding:0 1em;background:#111;color:#eee}"
"img{width:100%;border-radius:6px}figure{margin:2em 0}figcaption{color:#bbb;margin:.4em 0}"
"pre{white-space:pre-wrap;background:#1c1c1c;padding:1em;border-radius:6px}</style>",
"<h1>beamng-gmr – visual review</h1>"]
for path, cap in SHOTS:
    if os.path.exists(os.path.join(ROOT, path)):
        parts.append(f"<figure><figcaption>{html.escape(cap)} ({path})</figcaption>"
                     f"<img src='{embed(path)}'></figure>")
parts.append(f"<h2>REVIEW.md</h2><pre>{html.escape(review)}</pre>")
out = os.path.join(ROOT, "docs/index.html")
open(out, "w").write("\n".join(parts))
print(out, os.path.getsize(out))
