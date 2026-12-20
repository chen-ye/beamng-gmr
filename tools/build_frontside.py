#!/usr/bin/env python3
"""Build GMR Frontside proof slice BeamNG level from USGS DEM/ortho + OSM.
Output: build/gmr_frontside.zip + build/level/ tree + build/report.json
"""
import json, math, os, shutil, sys, urllib.parse, urllib.request, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beamng_lib import Mesh, write_dae, write_json, write_lines, write_ter, material, yaw_matrix, yaw_matrix_angle, noise_texture, save_tex

ROOT = os.path.expanduser('~/workspace/beamng-gmr')
DATA = f'{ROOT}/data/frontside'
LEVEL_NAME = 'gmr_frontside'
OUT = f'{ROOT}/build/level/levels/{LEVEL_NAME}'
VP = f'/levels/{LEVEL_NAME}'  # virtual path prefix
# terrain extent (UTM 11N)
X0, Y0, S = 420200, 3777600, 8192
CX, CY = X0 + S // 2, Y0 + S // 2
BASE_Z, MAX_H = 150.0, 1600.0
rng = np.random.default_rng(20261219)

def utm(lat, lon, zone=11):
    a = 6378137; f = 1 / 298.257223563; k0 = 0.9996
    e2 = f * (2 - f); ep2 = e2 / (1 - e2)
    phi = math.radians(lat); lam = math.radians(lon); lam0 = math.radians((zone - 1) * 6 - 180 + 3)
    N = a / math.sqrt(1 - e2 * math.sin(phi) ** 2); T = math.tan(phi) ** 2
    C = ep2 * math.cos(phi) ** 2; A = math.cos(phi) * (lam - lam0)
    M = a * ((1 - e2/4 - 3*e2**2/64 - 5*e2**3/256) * phi - (3*e2/8 + 3*e2**2/32 + 45*e2**3/1024) * math.sin(2*phi)
             + (15*e2**2/256 + 45*e2**3/1024) * math.sin(4*phi) - (35*e2**3/3072) * math.sin(6*phi))
    x = k0 * N * (A + (1 - T + C) * A**3/6 + (5 - 18*T + T**2 + 72*C - 58*ep2) * A**5/120) + 500000
    y = k0 * (M + N * math.tan(phi) * (A**2/2 + (5 - T + 9*C + 4*C**2) * A**4/24
              + (61 - 58*T + T**2 + 600*C - 330*ep2) * A**6/720))
    return x, y

def local(x, y):
    return x - CX, y - CY

# ---------------- data loading ----------------
def load_dem2m():
    dem = np.zeros((4096, 4096), dtype='float32')
    for ty in range(2):
        for tx in range(2):
            tile = np.array(Image.open(f'{DATA}/dem2m_{ty}_{tx}.tif'), dtype='float32')
            dem[ty*2048:(ty+1)*2048, tx*2048:(tx+1)*2048] = tile
    return dem  # row0 = north

DEM2 = load_dem2m()
# 1m DEM tiles: (file, xmin, ymin, xmax, ymax)
TILES1 = []
for ty, (yb, yt) in enumerate([(3783700, 3785700), (3781700, 3783700), (3779700, 3781700), (3779200, 3779700)]):
    for tx, (xl, xr) in enumerate([(421400, 423400), (423400, 425400), (425400, 425800)]):
        TILES1.append((f'{DATA}/dem1m_{ty}_{tx}.tif', xl, yb, xr, yt))
RX0, RY0, RX1, RY1 = 421400, 3779200, 425800, 3785700
DEM1 = np.full((RY1 - RY0, RX1 - RX0), np.nan, dtype='float32')
for path, xl, yb, xr, yt in TILES1:
    tile = np.array(Image.open(path), dtype='float32')
    # tile row0 = north (yt); DEM1 row0 = north (RY1)
    r0 = RY1 - yt; c0 = xl - RX0
    DEM1[r0:r0 + tile.shape[0], c0:c0 + tile.shape[1]] = tile
print('DEM2', DEM2.shape, float(np.nanmin(DEM2)), float(np.nanmax(DEM2)),
      'DEM1', DEM1.shape, 'nan frac', float(np.isnan(DEM1).mean()))

def sample_dem1(xs, ys):
    """Bilinear sample 1m DEM at UTM coords (arrays). NaN outside."""
    fx = np.asarray(xs, dtype='float64') - RX0 - 0.5
    fy = (RY1 - np.asarray(ys, dtype='float64')) - 0.5
    x0 = np.floor(fx).astype(int); y0 = np.floor(fy).astype(int)
    tx = fx - x0; ty = fy - y0
    out = np.full(fx.shape, np.nan)
    ok = (x0 >= 0) & (y0 >= 0) & (x0 < DEM1.shape[1] - 1) & (y0 < DEM1.shape[0] - 1)
    if ok.any():
        a = DEM1[y0[ok], x0[ok]]; b = DEM1[y0[ok], x0[ok] + 1]
        c = DEM1[y0[ok] + 1, x0[ok]]; d = DEM1[y0[ok] + 1, x0[ok] + 1]
        out[ok] = (a * (1-tx[ok]) * (1-ty[ok]) + b * tx[ok] * (1-ty[ok])
                   + c * (1-tx[ok]) * ty[ok] + d * tx[ok] * ty[ok])
    return out

def sample_dem2(xs, ys):
    fx = (np.asarray(xs, dtype='float64') - X0) / 2 - 0.5
    fy = ((Y0 + S) - np.asarray(ys, dtype='float64')) / 2 - 0.5
    x0 = np.clip(np.floor(fx).astype(int), 0, 4094); y0 = np.clip(np.floor(fy).astype(int), 0, 4094)
    tx = np.clip(fx - x0, 0, 1); ty = np.clip(fy - y0, 0, 1)
    a = DEM2[y0, x0]; b = DEM2[y0, x0+1]; c = DEM2[y0+1, x0]; d = DEM2[y0+1, x0+1]
    return a*(1-tx)*(1-ty) + b*tx*(1-ty) + c*(1-tx)*ty + d*tx*ty

def sample_dem(xs, ys):
    xs = np.asarray(xs, dtype='float64'); ys = np.asarray(ys, dtype='float64')
    z = sample_dem1(xs, ys)
    bad = np.isnan(z)
    if bad.any():
        z[bad] = sample_dem2(xs[bad], ys[bad])
    return z

ORTHO = Image.open(f'{DATA}/ortho_extent.jpg').convert('RGB')  # 4096, 2m/px
ORTHO_A = np.asarray(ORTHO).astype('float32')

def ortho_sample(xs, ys):
    fx = np.clip(((np.asarray(xs) - X0) / 2 - 0.5).astype(int), 0, 4095)
    fy = np.clip((((Y0 + S) - np.asarray(ys)) / 2 - 0.5).astype(int), 0, 4095)
    return ORTHO_A[fy, fx]

def gauss_smooth(v, sigma):
    if sigma <= 0: return v.copy()
    r = max(1, int(sigma * 3))
    k = np.exp(-0.5 * (np.arange(-r, r+1) / sigma) ** 2); k /= k.sum()
    return np.convolve(np.pad(v, r, mode='edge'), k, mode='valid')

# ---------------- centerline ----------------
def build_centerline():
    d = json.load(open(f'{ROOT}/data/osm_gmr.json'))
    main = [e for e in d['elements'] if e['id'] == 31525773][0]['geometry'][::-1]
    pts = np.array([utm(p['lat'], p['lon']) for p in main])
    jx, jy = utm(34.2040389, -117.808757)
    j = int(np.argmin(np.hypot(pts[:, 0] - jx, pts[:, 1] - jy)))
    pts = pts[:j + 1]
    # resample every 3 m
    seg = np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1]))
    cum = np.concatenate([[0], np.cumsum(seg)])
    stations = np.arange(0, cum[-1], 3.0)
    x = np.interp(stations, cum, pts[:, 0]); y = np.interp(stations, cum, pts[:, 1])
    # light XY smoothing (sigma 2 stations = 6 m) to remove OSM jitter, keep hairpins
    x = gauss_smooth(x, 2.0); y = gauss_smooth(y, 2.0)
    dx = np.gradient(x); dy = np.gradient(y)
    norm = np.hypot(dx, dy); dx /= norm; dy /= norm
    # left normal
    nx, ny = -dy, dx
    # elevation: median across width, then base+bump decomposition
    offs = np.arange(-3, 3.1, 1.0)
    prof = np.stack([sample_dem(x + nx * o, y + ny * o) for o in offs], axis=1)
    center_raw = np.median(prof, axis=1)
    base = gauss_smooth(center_raw, 4.0)          # sigma 12 m
    bump = np.clip(center_raw - base, -0.25, 0.25) * 0.8
    z = base + bump + 0.12
    # camber per offset
    road_offs = np.array([-5.0, -3.6, -1.8, 0.0, 1.8, 3.6, 5.0])
    camber = []
    for o in road_offs:
        zo = sample_dem(x + nx * o, y + ny * o)
        rel = gauss_smooth(zo - center_raw, 3.0)
        camber.append(np.clip(rel, -0.45, 0.45) * 0.8)
    camber = np.stack(camber, axis=1)
    # curvature (signed, 1/m) from heading change
    heading = np.unwrap(np.arctan2(dy, dx))
    curv = gauss_smooth(np.gradient(heading) / 3.0, 3.0)
    grade = np.gradient(z) / 3.0
    print(f'centerline {cum[-1]/1000:.2f} km, {len(stations)} stations, '
          f'z {z.min():.0f}-{z.max():.0f} m, max |grade| {np.abs(grade).max()*100:.1f}%, '
          f'min radius {1/max(np.abs(curv).max(),1e-9):.0f} m, bump rms {np.sqrt((bump**2).mean())*100:.1f} cm')
    return dict(s=stations, x=x, y=y, z=z, dx=dx, dy=dy, nx=nx, ny=ny,
                curv=curv, grade=grade, road_offs=road_offs, camber=camber,
                center_raw=center_raw)

CL = build_centerline()
np.savez(f'{ROOT}/build/centerline.npz', **CL)

# ---------------- textures ----------------
def asphalt_texture(size=2048):
    """Pale weathered asphalt: aggregate speckle, wheel-track wear, soft
    patches, faint cracks, weathered paint. Returns (color, height)."""
    r = np.random.default_rng(11)
    # base: large blotch + fine aggregate
    base = np.asarray(noise_texture(size, (108, 106, 100), (30, 30, 28),
                                    seed=7, blotch=8, grain=6)).astype('float32')
    agg = r.normal(0, 13, (size, size)).astype('float32')
    # small stones: sparse bright/dark specks 1-2px
    stones = np.zeros((size, size), 'float32')
    n = size * size // 90
    ys, xs = r.integers(0, size, n), r.integers(0, size, n)
    stones[ys, xs] = r.choice([-38, -26, 30, 44], n)
    a = base + (agg + stones)[:, :, None]
    height = 0.5 + agg / 90 + stones / 160
    # soft-edged patches (darker fresh asphalt / lighter old)
    for _ in range(16):
        x, y = r.integers(0, size, 2); w, h = r.integers(80, 420, 2)
        f = r.uniform(0.78, 1.12)
        yy, xx = np.mgrid[0:h, 0:w]
        m = np.clip(np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / 26, 0, 1)
        y1, x1 = min(size, y + h), min(size, x + w)
        a[y:y1, x:x1] *= (1 + (f - 1) * m[:y1 - y, :x1 - x])[:, :, None]
    # faint cracks: thin, low contrast, mostly longitudinal
    for _ in range(42):
        x, y = r.integers(0, size, 2); ang = r.choice([1.57, 4.71]) + r.normal(0, 0.5)
        for _ in range(r.integers(30, 220)):
            ang += r.normal(0, 0.16); x += math.cos(ang) * 2; y += math.sin(ang) * 2
            xi, yi = int(x) % size, int(y) % size
            a[yi, xi] *= 0.74; height[yi, xi] -= 0.12
    # tar snakes: a few darker wavy seals
    for _ in range(7):
        x, y = r.integers(0, size, 2); ang = r.uniform(0, 6.28)
        for _ in range(r.integers(60, 200)):
            ang += r.normal(0, 0.3); x += math.cos(ang) * 2; y += math.sin(ang) * 2
            xi, yi = int(x) % size, int(y) % size
            a[max(0, yi-2):yi+3, max(0, xi-2):xi+3] *= 0.90
    img = Image.fromarray(np.clip(a, 0, 255).astype('uint8'))
    d = ImageDraw.Draw(img, 'RGBA')
    # weathered paint: edge lines + double yellow, broken by noise later
    for o in (-3.3, 3.3):
        u = (o + 5) / 10 * size
        d.rectangle([u - size // 256, 0, u + size // 256, size], fill=(160, 158, 148, 225))
    for o0, o1 in [(-0.19, -0.07), (0.07, 0.19)]:
        d.rectangle([(o0 + 5) / 10 * size, 0, (o1 + 5) / 10 * size, size],
                    fill=(128, 106, 58, 225))
    # shoulders handled by gmr_edge mesh (no baked stripe)
    a = np.asarray(img).astype('float32')
    # wheel-track wear: darker polished bands, lane centres at +-1.8m
    u = np.linspace(-5, 5, size)
    wear = np.ones(size, 'float32')
    for c in (-2.6, -1.0, 1.0, 2.6):
        wear -= 0.13 * np.exp(-((u - c) / 0.34) ** 2)
    wear -= 0.05 * np.exp(-(u / 0.5) ** 2)  # centre oil
    a *= wear[None, :, None]
    # transverse cracks: jagged partial-width dark lines across lanes
    dc = ImageDraw.Draw(img, 'RGBA')
    rc = np.random.default_rng(7)
    for _ in range(5):
        yy = int(rc.uniform(0, size)); x0 = int(rc.uniform(0.08, 0.3) * size)
        x1 = int(rc.uniform(0.6, 0.92) * size); pts = []
        for xx in range(x0, x1, 24):
            pts.append((xx, yy + int(rc.normal(0, 5))))
        dc.line(pts, fill=(38, 36, 32, 200), width=3)
        dc.line([(px_, py_ + 3) for px_, py_ in pts], fill=(120, 116, 106, 90), width=2)
    # paint wear + general fade blotches
    fade = np.asarray(noise_texture(size, (128, 128, 128), (80, 80, 80),
                                    seed=17, blotch=14, grain=10)).astype('float32')[:, :, 0] / 255
    a *= (0.86 + 0.28 * fade)[:, :, None]
    # dust/gravel erosion over paint + edges: asphalt-colored speckle
    dust = r.random((size, size)) < 0.30
    paint_zone = np.zeros(size, bool)
    for o in (-3.3, -0.13, 0.13, 3.3):
        paint_zone |= np.abs(u - o) < 0.16
    m = dust & paint_zone[None, :]
    a[m] = a[m] * 0.55 + np.array([104, 100, 92], 'float32') * 0.45
    # edge raveling: gravel speckle eating into asphalt margins
    m2 = (r.random((size, size)) < 0.30) & (np.abs(u)[None, :] > 3.35) & (np.abs(u)[None, :] < 3.75)
    a[m2] = a[m2] * 0.5 + np.array([96, 86, 68], 'float32') * 0.5
    return Image.fromarray(np.clip(a, 0, 255).astype('uint8')), np.clip(height, 0, 1)

def foliage_texture(size, palette, seed, density=2600, blob=(6, 16), shape='round'):
    """Returns (color_img opaque, opacity_img) for alpha-test cards."""
    r = np.random.default_rng(seed)
    color = Image.new('RGB', (size, size), tuple(int(c * 0.55) for c in palette[0]))
    op = Image.new('L', (size, size), 0)
    dc, do = ImageDraw.Draw(color), ImageDraw.Draw(op)
    cx = cy = size / 2
    for _ in range(density):
        # radial falloff so card edges are sparse
        ang = r.uniform(0, 6.28); rad = abs(r.normal(0, 0.34)) * size
        x, y = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * (0.75 if shape == 'round' else 1.0)
        w = r.uniform(*blob); h = w * r.uniform(0.55, 0.9)
        col = palette[r.integers(0, len(palette))]
        jit = r.uniform(0.7, 1.3)
        col = tuple(min(255, int(c * jit)) for c in col)
        dc.ellipse([x - w/2, y - h/2, x + w/2, y + h/2], fill=col)
        do.ellipse([x - w/2, y - h/2, x + w/2, y + h/2], fill=255)
    return color, op

def chevron_texture(size=256):
    img = Image.new('RGB', (size, size // 2), (240, 190, 20))
    d = ImageDraw.Draw(img)
    for k in range(3):
        x = 30 + k * 70
        d.polygon([(x, 18), (x + 44, size // 4), (x, size // 2 - 18), (x + 22, size // 2 - 18),
                   (x + 66, size // 4), (x + 22, 18)], fill=(15, 15, 15))
    return img


# Chaparral species (asset pass 2026-12-20): procedural card textures with
# branch structure + species palettes matched to user photos. Game lighting
# brightens cards, so palettes sit darker than the photos.
SPECIES = {  # name: (leaf palette, stem color, style, blob size, density)
    'chamise':   ([(52, 58, 38), (66, 70, 44), (42, 48, 32), (84, 82, 52)], (74, 62, 48), 'fine', (5, 10), 9000),
    'manzanita': ([(34, 52, 30), (44, 62, 36), (28, 44, 26), (58, 74, 42)], (96, 44, 34), 'round', (9, 18), 4200),
    'ceanothus': ([(30, 48, 30), (40, 58, 36), (24, 40, 26), (52, 66, 42)], (66, 54, 42), 'round', (8, 16), 5200),
    'scrub_oak': ([(36, 50, 28), (48, 60, 34), (30, 42, 24), (62, 70, 40)], (70, 58, 44), 'round', (9, 19), 4600),
    'toyon':     ([(34, 54, 30), (46, 64, 36), (28, 46, 26), (60, 76, 42)], (72, 56, 42), 'round', (8, 16), 4800),
    'sage':      ([(96, 102, 84), (112, 116, 96), (82, 88, 72), (126, 128, 106)], (92, 84, 66), 'fine', (6, 12), 5600),
    'yucca':     ([(58, 78, 62), (74, 94, 74), (46, 64, 52), (92, 110, 88)], (80, 76, 58), 'rosette', (3, 6), 0),
    'snag':      ([(120, 116, 108)], (104, 100, 92), 'snag', (3, 6), 0),
}

def species_texture(name, seed):
    pal, stem, style, blob, density = SPECIES[name]
    size = 512
    r = np.random.default_rng(seed)
    color = Image.new('RGB', (size, size), tuple(int(c * 0.5) for c in pal[0]))
    op = Image.new('L', (size, size), 0)
    dc, do = ImageDraw.Draw(color), ImageDraw.Draw(op)
    def jit(col, lo=0.7, hi=1.3):
        j = r.uniform(lo, hi)
        return tuple(min(255, int(c * j)) for c in col)
    if style == 'rosette':
        for _ in range(150):  # stiff blades fanning from base center
            ang = r.uniform(-1.25, 1.25)  # from vertical
            ln = r.uniform(0.45, 0.95) * size
            bx, by = size / 2 + r.normal(0, 18), size - 6
            tx, ty = bx + math.sin(ang) * ln, by - math.cos(ang) * ln
            col = jit(pal[r.integers(0, len(pal))])
            wdt = int(r.uniform(4, 8))
            dc.line([bx, by, tx, ty], fill=col, width=wdt)
            do.line([bx, by, tx, ty], fill=255, width=wdt)
        return color, op
    # branches: recursive fan from base; leaves cluster along outer segments
    tips = []
    def branch(x, y, ang, ln, wdt, depth):
        tx, ty = x + math.sin(ang) * ln, y - math.cos(ang) * ln
        col = jit(stem, 0.75, 1.2)
        dc.line([x, y, tx, ty], fill=col, width=max(1, int(wdt)))
        do.line([x, y, tx, ty], fill=255, width=max(1, int(wdt)))
        tips.append((tx, ty, depth))
        if depth <= 0:
            return
        for _ in range(2 if depth > 1 else int(r.integers(2, 4))):
            branch(tx, ty, ang + r.normal(0, 0.42), ln * r.uniform(0.55, 0.8),
                   wdt * 0.62, depth - 1)
    for k in range(5):
        branch(size / 2 + r.normal(0, 26), size - 4, r.normal(0, 0.38),
               size * r.uniform(0.30, 0.42), 8 if name in ('manzanita', 'snag') else 5, 4 if style == 'snag' else 3)
    if style == 'snag':
        return color, op
    def in_canopy(cx, cy):
        # soft-edged ellipse: no stray blobs outside the crown silhouette
        e = ((cx - size/2) / (0.44 * size)) ** 2 + ((cy - 0.46 * size) / (0.46 * size)) ** 2
        return e < 1.0 and r.random() < 1.15 - e
    # leaf blobs: gaussian around branch tips/outer points, denser low-center
    pts = np.array([(x, y) for x, y, d in tips if d <= 1], dtype=float)
    for _ in range(density):
        if len(pts) and r.random() < 0.82:
            cx, cy = pts[r.integers(0, len(pts))] + r.normal(0, 14, 2)
        else:
            cx = size / 2 + r.normal(0, 0.30 * size)
            cy = size - abs(r.normal(0.42, 0.24)) * size
        if not in_canopy(cx, cy):
            continue
        w = r.uniform(*blob); h = w * r.uniform(0.55, 0.95)
        col = jit(pal[r.integers(0, len(pal))])
        dc.ellipse([cx - w/2, cy - h/2, cx + w/2, cy + h/2], fill=col)
        do.ellipse([cx - w/2, cy - h/2, cx + w/2, cy + h/2], fill=255)
    if name == 'toyon':  # red berry clusters
        for _ in range(150):
            cx = size / 2 + r.normal(0, 0.28 * size)
            cy = size - abs(r.normal(0.45, 0.22)) * size
            if not in_canopy(cx, cy):
                continue
            rad = r.uniform(2.5, 5)
            dc.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=jit((128, 36, 28)))
            do.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=255)
    if name == 'ceanothus':  # sparse pale-blue flower dots
        for _ in range(140):
            cx = size / 2 + r.normal(0, 0.28 * size)
            cy = size - abs(r.normal(0.5, 0.22)) * size
            if not in_canopy(cx, cy):
                continue
            rad = r.uniform(2, 4.5)
            dc.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=jit((110, 124, 168)))
            do.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=255)
    return color, op

def build_textures(materials):
    tex = f'{OUT}/art/textures'
    asp, asp_h = asphalt_texture()
    save_tex(asp, f'{tex}/gmr_asphalt.color.png')
    save_tex(normal_from_height(asp_h, 1.1), f'{tex}/gmr_asphalt.normal.png')
    rough = np.clip(225 - asp_h * 70, 150, 245).astype('uint8')
    save_tex(Image.fromarray(np.dstack([rough] * 3)), f'{tex}/gmr_asphalt.roughness.png')
    materials['gmr_asphalt'] = material('gmr_asphalt', f'{VP}/art/textures/gmr_asphalt.color.png',
                                        roughness=0.93, ground_type='ASPHALT',
                                        normal_path=f'{VP}/art/textures/gmr_asphalt.normal.png',
                                        roughness_path=f'{VP}/art/textures/gmr_asphalt.roughness.png')
    save_tex(noise_texture(512, (150, 148, 145), (36, 36, 36), seed=3, blotch=16, grain=8),
             f'{tex}/gmr_metal.color.png')
    materials['gmr_metal'] = material('gmr_metal', f'{VP}/art/textures/gmr_metal.color.png',
                                      roughness=0.55, metallic=0.6, ground_type='METAL', double_sided=True)
    save_tex(noise_texture(512, (92, 70, 50), (44, 34, 24), seed=5, blotch=6, grain=16),
             f'{tex}/gmr_bark.color.png')
    materials['gmr_bark'] = material('gmr_bark', f'{VP}/art/textures/gmr_bark.color.png', roughness=1.0)
    save_tex(chevron_texture(), f'{tex}/gmr_chevron.color.png')
    materials['gmr_chevron'] = material('gmr_chevron', f'{VP}/art/textures/gmr_chevron.color.png',
                                        roughness=0.6, double_sided=True)
    palettes = {  # darker than intuitive: game lighting brightens cards
        'gmr_bush': [(48, 58, 34), (60, 66, 40), (36, 46, 28), (74, 72, 46)],
        'gmr_oak': [(34, 50, 28), (46, 62, 34), (28, 42, 24), (58, 72, 40)],
        'gmr_pine': [(29, 47, 30), (38, 58, 35), (24, 40, 27), (48, 67, 41)],
    }
    for i, (name, pal) in enumerate(palettes.items()):
        color, op = foliage_texture(512, pal, seed=21 + i,
                                    density=1700 if name != 'gmr_pine' else 2600,
                                    blob=(5, 13) if name != 'gmr_pine' else (3, 8))
        save_tex(color, f'{tex}/{name}.color.png')
        save_tex(op.convert('RGB'), f'{tex}/{name}_o.data.png')
        materials[name] = material(name, f'{VP}/art/textures/{name}.color.png', roughness=1.0,
                                   alpha_test=True, double_sided=True,
                                   opacity_path=f'{VP}/art/textures/{name}_o.data.png')
    for i, name in enumerate(SPECIES):
        color, op = species_texture(name, seed=61 + i)
        save_tex(color, f'{tex}/gmr_sp_{name}.color.png')
        save_tex(op.convert('RGB'), f'{tex}/gmr_sp_{name}_o.data.png')
        materials[f'gmr_sp_{name}'] = material(
            f'gmr_sp_{name}', f'{VP}/art/textures/gmr_sp_{name}.color.png', roughness=1.0,
            alpha_test=True, double_sided=True,
            opacity_path=f'{VP}/art/textures/gmr_sp_{name}_o.data.png')
    # GroundCover atlas: 4 quadrants (dry tuft, green tuft, shrub sprig, dry shrub)
    atlas = Image.new('RGB', (1024, 1024), (40, 44, 28))
    aop = Image.new('L', (1024, 1024), 0)
    quads = [[(152, 130, 84), (170, 146, 96), (130, 110, 70)],
             [(74, 88, 50), (92, 104, 62), (58, 72, 42)],
             [(52, 62, 40), (64, 74, 48), (42, 52, 32)],
             [(84, 78, 54), (96, 88, 62), (70, 65, 44)]]
    r = np.random.default_rng(99)
    dc, do = ImageDraw.Draw(atlas), ImageDraw.Draw(aop)
    for qi, pal in enumerate(quads):
        ox, oy = (qi % 2) * 512, (qi // 2) * 512
        if qi >= 2:
            # shrub: dense canopy mass filling lower 85% of quadrant
            for _ in range(380):
                cx = ox + 256 + r.normal(0, 150)
                cy = oy + 512 - abs(r.normal(215, 120))
                rad = r.uniform(8, 19)
                col = pal[r.integers(0, len(pal))]
                jit = r.uniform(0.65, 1.3)
                col = tuple(min(255, int(c * jit)) for c in col)
                dc.ellipse([cx - rad, cy - rad * 0.72, cx + rad, cy + rad * 0.72], fill=col)
                do.ellipse([cx - rad, cy - rad * 0.72, cx + rad, cy + rad * 0.72], fill=255)
            continue
        for _ in range(420):
            # blades/sprigs fanning from bottom-center of quadrant
            bx = ox + 256 + r.normal(0, 60); by = oy + 512
            tx = bx + r.normal(0, 130); ty = oy + 512 - abs(r.normal(300, 110))
            col = pal[r.integers(0, len(pal))]
            jit = r.uniform(0.7, 1.25)
            col = tuple(min(255, int(c * jit)) for c in col)
            wdt = int(r.uniform(3, 6))
            dc.line([bx, by, tx, ty], fill=col, width=wdt)
            do.line([bx, by, tx, ty], fill=255, width=wdt)
    # erode alpha toward quadrant edges/top so cards have irregular
    # silhouettes with see-through gaps instead of solid rectangles
    aa = np.array(aop).astype('float32')
    yy, xx = np.mgrid[0:1024, 0:1024]
    lx = np.abs((xx % 512) - 256) / 256.0
    ly = (yy % 512) / 512.0  # 0 top, 1 bottom of quadrant
    env = np.clip(1.15 - lx ** 2 * 0.95, 0, 1) * np.clip(0.25 + ly * 0.95, 0, 1)
    keep = r.random((1024, 1024)) < env
    aop = Image.fromarray((aa * keep).astype('uint8'))
    atlas_rgba = atlas.convert('RGBA'); atlas_rgba.putalpha(aop)
    save_tex(atlas_rgba, f'{tex}/gmr_groundcover.color.png')
    save_tex(aop.convert('RGB'), f'{tex}/gmr_groundcover_o.data.png')
    materials['gmr_groundcover'] = material(
        'gmr_groundcover', f'{VP}/art/textures/gmr_groundcover.color.png', roughness=1.0,
        alpha_test=True, double_sided=True,
        opacity_path=f'{VP}/art/textures/gmr_groundcover_o.data.png')
    # road edge blend: dirt with dithered alpha fade (U: 0 at road, 1 outside)
    edge = noise_texture(256, (64, 56, 42), (40, 34, 26), seed=12, blotch=4, grain=30)
    save_tex(edge, f'{tex}/gmr_edge.color.png')
    r = np.random.default_rng(13)
    uu = np.tile(np.linspace(0, 1, 256), (256, 1))
    op = ((1 - uu) ** 1.9 > r.random((256, 256))) * 255
    save_tex(Image.fromarray(np.dstack([op] * 3).astype('uint8')), f'{tex}/gmr_edge_o.data.png')
    materials['gmr_edge'] = material('gmr_edge', f'{VP}/art/textures/gmr_edge.color.png',
                                     roughness=1.0, ground_type='DIRT', alpha_test=True,
                                     double_sided=True,
                                     opacity_path=f'{VP}/art/textures/gmr_edge_o.data.png')
    # corridor seam blend: dark-olive band, alpha peaks mid-strip (U across)
    seam = noise_texture(256, (58, 64, 44), (44, 42, 30), seed=15, blotch=4, grain=26)
    save_tex(seam, f'{tex}/gmr_seam.color.png')
    r2 = np.random.default_rng(16)
    uu2 = np.tile(np.linspace(0, 1, 256), (256, 1))
    op2 = ((np.sin(uu2 * 3.14159) ** 1.2) > r2.random((256, 256))) * 255
    save_tex(Image.fromarray(np.dstack([op2] * 3).astype('uint8')), f'{tex}/gmr_seam_o.data.png')
    materials['gmr_seam'] = material('gmr_seam', f'{VP}/art/textures/gmr_seam.color.png',
                                     roughness=1.0, ground_type='DIRT', alpha_test=True,
                                     double_sided=True,
                                     opacity_path=f'{VP}/art/textures/gmr_seam_o.data.png')
    save_tex(noise_texture(128, (225, 225, 218), (30, 30, 28), seed=14, blotch=3, grain=10),
             f'{tex}/gmr_post.color.png')
    materials['gmr_post'] = material('gmr_post', f'{VP}/art/textures/gmr_post.color.png',
                                     roughness=0.6)
    save_tex(Image.new('RGB', (64, 64), (255, 244, 200)), f'{tex}/gmr_reflector.color.png')
    materials['gmr_reflector'] = material('gmr_reflector',
                                          f'{VP}/art/textures/gmr_reflector.color.png',
                                          roughness=0.3, emissive=True, double_sided=True)
    # curve warning diamond
    img = Image.new('RGB', (256, 256), (240, 190, 20)); d = ImageDraw.Draw(img)
    d.polygon([(128, 8), (248, 128), (128, 248), (8, 128)], outline=(15, 15, 15), width=6)
    d.arc([58, 58, 198, 198], start=200, end=520, fill=(15, 15, 15), width=26)
    d.polygon([(170, 52), (214, 96), (150, 104)], fill=(15, 15, 15))
    save_tex(img, f'{tex}/gmr_curve_sign.color.png')
    materials['gmr_curve_sign'] = material('gmr_curve_sign',
                                           f'{VP}/art/textures/gmr_curve_sign.color.png',
                                           roughness=0.5, double_sided=True)
    # mile marker: green panel, white bars (numbers illegible at scale anyway)
    img = Image.new('RGB', (128, 256), (20, 92, 52)); d = ImageDraw.Draw(img)
    d.rectangle([6, 6, 122, 250], outline=(240, 240, 240), width=5)
    for yy in (60, 120, 180):
        d.rectangle([34, yy, 94, yy + 26], fill=(240, 240, 240))
    save_tex(img, f'{tex}/gmr_marker.color.png')
    materials['gmr_marker'] = material('gmr_marker', f'{VP}/art/textures/gmr_marker.color.png',
                                       roughness=0.5, double_sided=True)
    save_tex(noise_texture(512, (98, 90, 78), (46, 42, 36), seed=8, blotch=5, grain=20),
             f'{tex}/gmr_rock_prop.color.png')
    materials['gmr_rock_prop'] = material('gmr_rock_prop',
                                          f'{VP}/art/textures/gmr_rock_prop.color.png',
                                          roughness=1.0, ground_type='ROCK')
    # river-cobble wall: rows of rounded stones in mortar
    img = Image.new('RGB', (512, 256), (88, 82, 72)); d = ImageDraw.Draw(img)
    r3 = np.random.default_rng(21)
    for row in range(7):
        for col in range(12):
            cx = col * 44 + (22 if row % 2 else 0) + r3.normal(0, 3)
            cy = row * 37 + 18 + r3.normal(0, 2)
            w, h = r3.uniform(34, 43), r3.uniform(27, 34)
            base = int(r3.uniform(96, 130))
            d.ellipse([cx - w/2, cy - h/2, cx + w/2, cy + h/2],
                      fill=(base, int(base * 0.94), int(base * 0.84)),
                      outline=(70, 64, 56), width=3)
    save_tex(img, f'{tex}/gmr_cobble.color.png')
    materials['gmr_cobble'] = material('gmr_cobble', f'{VP}/art/textures/gmr_cobble.color.png',
                                       roughness=1.0, ground_type='ROCK', double_sided=True)
    save_tex(noise_texture(256, (104, 96, 82), (52, 48, 40), seed=23, blotch=5, grain=26),
             f'{tex}/gmr_cobble_top.color.png')
    materials['gmr_cobble_top'] = material('gmr_cobble_top',
                                           f'{VP}/art/textures/gmr_cobble_top.color.png',
                                           roughness=1.0, ground_type='DIRT', double_sided=True)
    save_tex(noise_texture(256, (92, 74, 56), (40, 32, 24), seed=9, blotch=4, grain=18),
             f'{tex}/gmr_pole.color.png')
    save_tex(Image.new('RGB', (16, 16), (28, 28, 30)), f'{tex}/gmr_wire.color.png')
    materials['gmr_wire'] = material('gmr_wire', f'{VP}/art/textures/gmr_wire.color.png',
                                     roughness=0.6, double_sided=True)
    materials['gmr_pole'] = material('gmr_pole', f'{VP}/art/textures/gmr_pole.color.png',
                                     roughness=1.0)

# ---------------- terrain ----------------
TERRAIN_MATS = [  # name, groundmodel, base rgb, variation, tile m
    ('gmr_chaparral', 'grass', (48, 47, 38), (34, 33, 28), 40),
    ('gmr_rock', 'rock', (102, 94, 82), (48, 44, 38), 48),
    ('gmr_golden', 'grass', (58, 53, 42), (34, 31, 27), 40),
    ('gmr_urban', 'dirt', (88, 82, 70), (36, 34, 30), 64),
]

def periodic_noise(size, seed, octaves=(2, 4, 8, 16, 32, 64)):
    """Tileable fractal noise in [0,1] via integer-frequency sinusoids."""
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype('float32') / size
    out = np.zeros((size, size), dtype='float32'); amp = 1.0; tot = 0.0
    for f in octaves:
        for _ in range(6):
            fx, fy = r.integers(-f, f + 1, 2)
            if fx == 0 and fy == 0:
                continue
            ph = r.uniform(0, 6.283)
            out += amp * np.sin(6.283 * (fx * xx + fy * yy) + ph)
            tot += amp
        amp *= 0.55
    out /= max(tot, 1e-9)
    return np.clip(0.5 + out * 1.4, 0, 1)

def normal_from_height(hgt, strength=2.2):
    gy, gx = np.gradient(hgt)
    n = np.dstack([-gx * strength * hgt.shape[0] / 64.0,
                   gy * strength * hgt.shape[0] / 64.0,
                   np.ones_like(hgt)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype('uint8'))

def build_terrain():
    elev = DEM2.copy()  # row0 north, 2m/px
    gy, gx = np.gradient(elev, 2.0)
    slope = np.hypot(gx, gy)
    # ortho at same 4096 grid: greenness
    r_, g_, b_ = ORTHO_A[:, :, 0], ORTHO_A[:, :, 1], ORTHO_A[:, :, 2]
    green = (g_ - 0.5 * (r_ + b_)) / 255.0
    bright = (r_ + g_ + b_) / 765.0
    # smooth decision fields so layer boundaries don't read as 2m patchwork
    from scipy.ndimage import gaussian_filter
    green = gaussian_filter(green, 6)
    bright = gaussian_filter(bright, 6)
    slope = gaussian_filter(slope, 3)
    layer = np.zeros(elev.shape, dtype='uint8')
    layer[(slope < 0.35) & (green < 0.02) & (elev < 700)] = 2   # golden grass
    layer[slope > 0.75] = 1                                     # rock
    layer[(elev < 420) & (slope < 0.18) & (bright > 0.34)] = 3  # urban/valley floor
    # .ter row0 = south: flip vertically. Terrain sits 0.8m under real elev
    # far from road (corridor mesh covers it), rising to -0.12m within 60m of
    # the centerline where terrain is the visible ground (GroundCover base).
    from scipy.spatial import cKDTree
    gxg, gyg = np.meshgrid(X0 + np.arange(4096) * 2.0, Y0 + (4095 - np.arange(4096)) * 2.0)
    pts = np.column_stack([CL['x'][::2], CL['y'][::2]])
    dist = cKDTree(pts).query(np.column_stack([gxg.ravel(), gyg.ravel()]),
                               workers=-1)[0].reshape(4096, 4096)
    # dist rows are north-first like elev (gyg row0 = max Y)
    layer[dist < 7.0] = 3  # road footprint: no GroundCover types on urban
    sink = 0.12 + 0.68 * np.clip((dist - 60) / 160, 0, 1)
    h = np.clip((elev[::-1] - sink[::-1] - BASE_Z) / MAX_H, 0, 1)
    heights = np.round(h * 65535).astype('uint16')
    write_ter(f'{OUT}/theTerrain.ter', heights, layer[::-1].copy(),
              [m[0] for m in TERRAIN_MATS])
    write_json(f'{OUT}/theTerrain.terrain.json',
               {'version': 9, 'datafile': f'{VP}/theTerrain.ter', 'size': 4096,
                'materials': [m[0] for m in TERRAIN_MATS]})
    # terrain material textures + PBR texture set (base1024/macro512/detail512)
    tdir = f'{OUT}/art/terrains'
    flats = {}
    for nm, rgb, sz, suffix in [('flat_normal', (128, 128, 255), 1024, '.normal.png'),
                                ('flat_normal_m', (128, 128, 255), 512, '.normal.png'),
                                ('flat_gray', (128, 128, 128), 512, '.color.png'),
                                ('flat_rough', (220, 220, 220), 1024, '.data.png'),
                                ('flat_rough_m', (220, 220, 220), 512, '.data.png'),
                                ('flat_white', (255, 255, 255), 1024, '.data.png'),
                                ('flat_white_m', (255, 255, 255), 512, '.data.png'),
                                ('flat_mid', (128, 128, 128), 1024, '.data.png'),
                                ('flat_mid_m', (128, 128, 128), 512, '.data.png')]:
        save_tex(Image.new('RGB', (sz, sz), rgb), f'{tdir}/{nm}{suffix}')
        flats[nm] = f'{VP}/art/terrains/{nm}{suffix}'
    tv = '_v10'  # bump on terrain palette change (cooked cache bust)
    save_tex(noise_texture(512, (106, 108, 92), (70, 70, 58), seed=97, blotch=4, grain=18),
             f'{tdir}/gmr_detail{tv}.color.png')
    detail_tex = f'{VP}/art/terrains/gmr_detail{tv}.color.png'
    # shared macro variation (large blotches) + detail normal/height
    macro_n = periodic_noise(512, 71, octaves=(1, 2, 3, 5, 8))
    # tinted dark-olive macro: gray macro at 0.75 strength was washing the
    # terrain to pale sage (rendered mean 141 vs West Coast 113)
    # macro multiplies base color: keep it near-white with an olive tint,
    # a mid-value tinted macro squares the darkness (black ground, r38-41)
    macro_img = Image.fromarray(np.dstack([
        macro_n * 56 + 98, macro_n * 56 + 97, macro_n * 56 + 94]).astype('uint8'))
    save_tex(macro_img, f'{tdir}/gmr_macro{tv}.color.png')
    macro_tex = f'{VP}/art/terrains/gmr_macro{tv}.color.png'
    det_h = periodic_noise(512, 73, octaves=(8, 16, 32, 64, 128))
    save_tex(normal_from_height(det_h, 1.6), f'{tdir}/gmr_detail.normal.png')
    detail_normal = f'{VP}/art/terrains/gmr_detail.normal.png'
    save_tex(Image.fromarray(np.dstack([det_h * 255] * 3).astype('uint8')),
             f'{tdir}/gmr_detail_h.data.png')
    detail_height = f'{VP}/art/terrains/gmr_detail_h.data.png'
    entries = {}
    ts_name = 'gmrTerrainMaterialTextureSet'
    entries[ts_name] = {'class': 'TerrainMaterialTextureSet', 'name': ts_name,
                        'internalName': ts_name, 'baseTexSize': [1024, 1024],
                        'macroTexSize': [512, 512], 'detailTexSize': [512, 512]}
    import hashlib, uuid
    for i, (name, gm, rgb, var, tile) in enumerate(TERRAIN_MATS):
        # base color from periodic noise so it tiles; height drives normal/AO/rough
        hgt = periodic_noise(1024, 31 + i)
        fine = periodic_noise(1024, 51 + i, octaves=(32, 64, 128, 256))
        mix = np.clip(hgt * 0.8 + fine * 0.22 - 0.06, 0, 1)
        arr = np.zeros((1024, 1024, 3), dtype='float32')
        for c in range(3):
            arr[:, :, c] = rgb[c] + (mix - 0.5) * var[c] * 1.25
        save_tex(Image.fromarray(np.clip(arr, 0, 255).astype('uint8')),
                 f'{tdir}/{name}{tv}.color.png')
        base = f'{VP}/art/terrains/{name}{tv}.color.png'
        save_tex(normal_from_height(hgt * 0.7 + fine * 0.3, 0.6 if name == 'gmr_rock' else 0.45),
                 f'{tdir}/{name}.normal.png')
        save_tex(Image.fromarray(np.dstack([(1 - hgt) * 70 + 170] * 3).astype('uint8')),
                 f'{tdir}/{name}_rough.data.png')
        save_tex(Image.fromarray(np.dstack([hgt * 90 + 165] * 3).astype('uint8')),
                 f'{tdir}/{name}_ao.data.png')
        save_tex(Image.fromarray(np.dstack([hgt * 255] * 3).astype('uint8')),
                 f'{tdir}/{name}_h.data.png')
        e = {'class': 'TerrainMaterial', 'name': name, 'internalName': name,
             'diffuseMap': base, 'diffuseSize': tile,
             'detailMap': detail_tex, 'detailSize': 6, 'detailStrength': 0.22,
             'persistentId': str(uuid.UUID(hashlib.md5(name.encode()).hexdigest())),
             'annotation': 'NATURE', 'groundmodelName': gm,
             'macroDistances': [0, 20, 200, 4000], 'detailDistances': [0, 0, 18, 40],
             'macroDistAtten': [1, 1], 'detailDistAtten': [1, 1]}
        for group, texbase, texmacro, texdetail, mstr, dstr in [
                ('baseColor', base, macro_tex, detail_tex, [0.75, 0.75], [0.28, 0.28]),
                ('normal', f'{VP}/art/terrains/{name}.normal.png',
                 flats['flat_normal_m'], detail_normal, [0, 0], [0.5, 0.5]),
                ('roughness', f'{VP}/art/terrains/{name}_rough.data.png',
                 flats['flat_rough_m'], flats['flat_rough_m'], [0, 0], [0, 0]),
                ('ao', f'{VP}/art/terrains/{name}_ao.data.png',
                 flats['flat_white_m'], flats['flat_white_m'], [0, 0], [0, 0]),
                ('height', f'{VP}/art/terrains/{name}_h.data.png',
                 flats['flat_mid_m'], detail_height, [0, 0], [0.12, 0.12])]:
            e[f'{group}BaseTex'] = texbase; e[f'{group}BaseTexSize'] = tile
            e[f'{group}MacroTex'] = texmacro; e[f'{group}MacroTexSize'] = 620
            e[f'{group}MacroStrength'] = mstr
            e[f'{group}DetailTex'] = texdetail; e[f'{group}DetailTexSize'] = 6
            e[f'{group}DetailStrength'] = dstr
        entries[name] = e
    write_json(f'{tdir}/main.materials.json', entries)
    counts = {TERRAIN_MATS[i][0]: int((layer == i).sum()) for i in range(4)}
    print('terrain layers', counts)
    return ts_name

# ---------------- chunks: road + corridor + rails + signs ----------------
CHUNK_M = 1000.0
# corridor only beyond 45m: near-road ground is terrain + GroundCover
CORR_OFFS = np.array([-320, -240, -180, -135, -100, -75, -58, -45, 45, 58, 75, 100, 135, 180, 240, 320], dtype='float64')

def fetch_ortho_chunk(idx, bbox):
    path = f'{DATA}/ortho_chunk_{idx:02d}.jpg'
    meta = f'{DATA}/ortho_chunk_{idx:02d}.json'
    if os.path.exists(path) and os.path.exists(meta):
        return Image.open(path).convert('RGB'), json.load(open(meta))
    p = dict(bbox=','.join(f'{v:.1f}' for v in bbox), bboxSR=26911, imageSR=26911,
             size='1024,1024', format='jpg', f='image')
    url = 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/export?' + urllib.parse.urlencode(p)
    req = urllib.request.Request(url, headers={'User-Agent': 'muse-beamng-gmr/0.1'})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    open(path, 'wb').write(data)
    json.dump(bbox, open(meta, 'w'))
    return Image.open(path).convert('RGB'), bbox

def strip_mesh(idxs, offs, zs, uvs_u, mat, v_scale=0.1):
    """Ribbon mesh along centerline stations idxs at lateral offsets."""
    m = Mesh()
    s, x, y, nx, ny = CL['s'], CL['x'], CL['y'], CL['nx'], CL['ny']
    offs = np.asarray(offs, dtype='float64')
    if offs.ndim == 1:
        offs = np.tile(offs, (len(idxs), 1))
    rows = []
    for r, i in enumerate(idxs):
        row = []
        for c, o in enumerate(offs[r]):
            px, py = local(x[i] + nx[i] * o, y[i] + ny[i] * o)
            # normal approx: up, tilted by cross slope
            dz = 0.0
            if 0 < c < offs.shape[1] - 1:
                dz = (zs[r, c+1] - zs[r, c-1]) / (offs[r, c+1] - offs[r, c-1])
            n = np.array([-nx[i] * dz, -ny[i] * dz, 1.0]); n /= np.linalg.norm(n)
            row.append(m.add_vert((px, py, float(zs[r, c])), tuple(n),
                                  (float(uvs_u[r, c]), float(s[i] * v_scale))))
        rows.append(row)
    for r in range(len(idxs) - 1):
        for c in range(offs.shape[1] - 1):
            a, b = rows[r][c], rows[r][c+1]
            cc, d = rows[r+1][c+1], rows[r+1][c]
            m.quad(mat, a, d, cc, b)  # CCW from above: left x forward is down
    return m

def guardrail_runs():
    """Rail where outside of curve drops away. Returns list of (side, i0, i1)."""
    x, y, z, nx, ny, curv = CL['x'], CL['y'], CL['z'], CL['nx'], CL['ny'], CL['curv']
    runs = []
    for side in (-1, 1):  # side = sign of offset; outside when curv*side < 0
        drop = z - sample_dem(x + nx * side * 14, y + ny * side * 14)
        want = ((curv * side < -1/200) & (drop > 3.0)) | (drop > 8)
        want = gauss_smooth(want.astype('float64'), 4) > 0.35
        i = 0
        while i < len(want):
            if want[i]:
                j = i
                while j < len(want) and want[j]:
                    j += 1
                if (j - i) * 3 >= 24:
                    runs.append((side, i, j - 1))
                i = j
            else:
                i += 1
    total = sum((j - i) * 3 for _, i, j in runs)
    print(f'guardrail: {len(runs)} runs, {total/1000:.1f} km')
    return runs

def add_guardrail(mesh, side, i0, i1):
    x, y, z, nx, ny = CL['x'], CL['y'], CL['z'], CL['nx'], CL['ny']
    off = side * 4.15
    prev = None
    for i in range(i0, i1 + 1):
        px, py = local(x[i] + nx[i] * off, y[i] + ny[i] * off)
        gz = float(sample_dem(np.array([x[i] + nx[i] * off]), np.array([y[i] + ny[i] * off]))[0])
        top = max(z[i] + 0.72, gz + 0.45)
        n = (nx[i] * -side, ny[i] * -side, 0.0)
        a = mesh.add_vert((px, py, top - 0.32), n, (CL['s'][i] * 0.25, 0))
        b = mesh.add_vert((px, py, top), n, (CL['s'][i] * 0.25, 1))
        if prev is not None:
            mesh.quad('gmr_metal', prev[0], a, b, prev[1])
        prev = (a, b)
        if i % 1 == 0 and (i - i0) % 1 == 0:
            pass
    # posts every ~3 m (each station), small boxes
    for i in range(i0, i1 + 1):
        px, py = local(x[i] + nx[i] * off, y[i] + ny[i] * off)
        gz = float(sample_dem(np.array([x[i] + nx[i] * off]), np.array([y[i] + ny[i] * off]))[0])
        top = max(z[i] + 0.68, gz + 0.42)
        add_box(mesh, 'gmr_metal', px, py, gz - 0.1, top, 0.09,
                math.atan2(CL['dy'][i], CL['dx'][i]))

def add_box(mesh, mat, cx, cy, z0, z1, half, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    corners = []
    for dz in (z0, z1):
        for lx, ly in [(-half, -half), (half, -half), (half, half), (-half, half)]:
            corners.append(mesh.add_vert((cx + lx * c - ly * s, cy + lx * s + ly * c, dz),
                                         (0, 0, 1), ((lx / half + 1) / 2, (ly / half + 1) / 2)))
    for k in range(4):
        a, b = corners[k], corners[(k + 1) % 4]
        mesh.quad(mat, a, b, corners[(k + 1) % 4 + 4], corners[k + 4])
    mesh.quad(mat, corners[4], corners[5], corners[6], corners[7])

def sign_locations():
    """Chevron signs at sharp curve apexes."""
    curv = CL['curv']
    locs = []
    i = 20
    while i < len(curv) - 20:
        if abs(curv[i]) > 1/48 and abs(curv[i]) == np.abs(curv[i-15:i+16]).max():
            locs.append(i)
            i += 40  # >=120 m apart
        else:
            i += 1
    print(f'chevron signs: {len(locs)}')
    return locs

def add_sign(mesh, i):
    x, y, z, nx, ny, dx, dy, curv = (CL[k][i] for k in ('x', 'y', 'z', 'nx', 'ny', 'dx', 'dy', 'curv'))
    side = -1 if curv > 0 else 1  # outside of curve (curv>0 = turning left, outside = right = -offset)
    off = side * 5.2
    px, py = local(x + nx * off, y + ny * off)
    gz = float(sample_dem(np.array([x + nx * off]), np.array([y + ny * off]))[0])
    base = min(gz, z)
    add_box(mesh, 'gmr_metal', px, py, base - 0.1, z + 1.35, 0.05, math.atan2(dy, dx))
    # panel facing oncoming traffic (normal = -direction of travel), chevrons
    # point in direction of turn: flip U if turning left
    w, h = 0.95, 0.48
    cz = z + 1.35
    # panel right vector (from driver's view) = -left normal
    rx, ry = -nx, -ny
    flip = 1 if curv < 0 else -1
    corners = []
    for dz, du in [(-h/2, -w/2), (-h/2, w/2), (h/2, w/2), (h/2, -w/2)]:
        corners.append(mesh.add_vert((px + rx * du, py + ry * du, cz + dz),
                                     (-dx, -dy, 0), (0.5 + flip * du / w, 0.5 + dz / h)))
    mesh.quad('gmr_chevron', *corners)

def merge_mesh(dst, src):
    base = len(dst.v)
    dst.v += src.v; dst.n += src.n; dst.uv += src.uv
    for mat, tris in src.groups.items():
        dst.groups.setdefault(mat, []).extend(
            (a + base, b + base, c + base) for a, b, c in tris)
    return dst

def panel(mesh, mat, px, py, cz, w, h, dx, dy, nx, ny):
    """Vertical panel facing -travel direction."""
    rx, ry = -nx, -ny
    corners = []
    for dz, du in [(-h/2, -w/2), (-h/2, w/2), (h/2, w/2), (h/2, -w/2)]:
        corners.append(mesh.add_vert((px + rx * du, py + ry * du, cz + dz),
                                     (-dx, -dy, 0), (0.5 + du / w, 0.5 + dz / h)))
    mesh.quad(mat, *corners)

def add_guide_post(mesh, i, side):
    x, y, z, nx, ny, dx, dy = (CL[k][i] for k in ('x', 'y', 'z', 'nx', 'ny', 'dx', 'dy'))
    off = side * 4.6
    px, py = local(x + nx * off, y + ny * off)
    gz = float(sample_dem(np.array([x + nx * off]), np.array([y + ny * off]))[0])
    top = max(z + 0.85, gz + 0.7)
    add_box(mesh, 'gmr_post', px, py, gz - 0.15, top, 0.045, math.atan2(dy, dx))
    # reflector facing uphill traffic, and one facing downhill
    panel(mesh, 'gmr_reflector', px, py, top - 0.12, 0.09, 0.16, dx, dy, nx, ny)
    panel(mesh, 'gmr_reflector', px, py, top - 0.12, 0.09, 0.16, -dx, -dy, -nx, -ny)

def add_curve_sign(mesh, i):
    # ~60 m before apex, right side for uphill traffic
    j = max(0, i - 20)
    x, y, z, nx, ny, dx, dy = (CL[k][j] for k in ('x', 'y', 'z', 'nx', 'ny', 'dx', 'dy'))
    off = -5.0
    px, py = local(x + nx * off, y + ny * off)
    gz = float(sample_dem(np.array([x + nx * off]), np.array([y + ny * off]))[0])
    add_box(mesh, 'gmr_metal', px, py, min(gz, z) - 0.1, z + 1.9, 0.05, math.atan2(dy, dx))
    panel(mesh, 'gmr_curve_sign', px, py, z + 1.9, 0.75, 0.75, dx, dy, nx, ny)

def add_mile_marker(mesh, i):
    x, y, z, nx, ny, dx, dy = (CL[k][i] for k in ('x', 'y', 'z', 'nx', 'ny', 'dx', 'dy'))
    off = -4.9
    px, py = local(x + nx * off, y + ny * off)
    gz = float(sample_dem(np.array([x + nx * off]), np.array([y + ny * off]))[0])
    add_box(mesh, 'gmr_metal', px, py, min(gz, z) - 0.1, z + 1.15, 0.04, math.atan2(dy, dx))
    panel(mesh, 'gmr_marker', px, py, z + 1.15, 0.3, 0.6, dx, dy, nx, ny)

POLE_TOPS = []

def add_power_pole(mesh, i):
    x, y, z, nx, ny, dx, dy = (CL[k][i] for k in ('x', 'y', 'z', 'nx', 'ny', 'dx', 'dy'))
    off = -7.5
    px, py = local(x + nx * off, y + ny * off)
    gz = float(sample_dem(np.array([x + nx * off]), np.array([y + ny * off]))[0])
    if abs(gz - z) > 6:
        return
    top = gz + 9.5
    POLE_TOPS.append((px, py, top - 0.45, nx, ny))
    add_box(mesh, 'gmr_pole', px, py, gz - 0.3, top, 0.14, math.atan2(dy, dx))
    # crossarm perpendicular to road
    for du in (-1.1, 1.1):
        add_box(mesh, 'gmr_pole', px + nx * du, py + ny * du, top - 0.55, top - 0.4,
                0.07, math.atan2(ny, nx))

def add_rock(mesh, cx, cy, gz, h, r):
    # jittered octahedron: angular boulder, half-buried
    yaw = r.uniform(0, 6.28); c, s = math.cos(yaw), math.sin(yaw)
    ring = []
    for k in range(6):
        ang = k * 1.047 + r.normal(0, 0.2); rad = h * r.uniform(0.55, 0.95)
        lx, ly = math.cos(ang) * rad, math.sin(ang) * rad * 0.8
        ring.append(mesh.add_vert((cx + lx * c - ly * s, cy + lx * s + ly * c,
                                   gz + h * r.uniform(-0.05, 0.2)),
                                  (math.cos(ang), math.sin(ang), 0.4),
                                  (r.random(), r.random())))
    top = mesh.add_vert((cx + r.normal(0, h * 0.15), cy + r.normal(0, h * 0.15),
                         gz + h * r.uniform(0.45, 0.7)), (0, 0, 1), (0.5, 0.5))
    bot = mesh.add_vert((cx, cy, gz - h * 0.5), (0, 0, -1), (0.5, 0.5))
    for k in range(6):
        mesh.tri('gmr_rock_prop', ring[k], ring[(k + 1) % 6], top)
        mesh.tri('gmr_rock_prop', ring[(k + 1) % 6], ring[k], bot)

def add_rockfall(mesh, i, side, r):
    x, y, z, nx, ny = (CL[k][i] for k in ('x', 'y', 'z', 'nx', 'ny'))
    for _ in range(r.integers(2, 6)):
        off = side * r.uniform(4.8, 9.5)
        along = r.uniform(-6, 6)
        px, py = local(x + nx * off - ny * along, y + ny * off + nx * along)
        gz = float(sample_dem(np.array([x + nx * off]), np.array([y + ny * off]))[0])
        if abs(gz - z) > 5:
            continue
        h = r.uniform(0.18, 0.65)
        add_rock(mesh, px, py, gz, h, r)

def build_chunks(materials):
    s, x, y, z, nx, ny = CL['s'], CL['x'], CL['y'], CL['z'], CL['nx'], CL['ny']
    offs = CL['road_offs']
    statics = []  # (name, shape_rel)
    rails = guardrail_runs()
    signs = sign_locations()
    n_chunks = int(math.ceil(s[-1] / CHUNK_M))
    for ch in range(n_chunks):
        i0 = int(np.searchsorted(s, ch * CHUNK_M))
        i1 = int(np.searchsorted(s, (ch + 1) * CHUNK_M))
        i1 = min(i1 + 1, len(s))  # overlap one station to avoid gaps
        idxs = list(range(i0, i1))
        # --- road ribbon ---
        zs = z[idxs][:, None] + CL['camber'][idxs]
        # shoulder skirt: outer offsets drop toward ground
        zs[:, 0] -= 0.18; zs[:, -1] -= 0.18
        u = np.tile((offs + 5) / 10, (len(idxs), 1))
        road = strip_mesh(idxs, offs, zs, u, 'gmr_asphalt', v_scale=0.1)
        # edge blend strips: dirt fading into terrain on both sides
        for side in (-1, 1):
            rng_e = np.random.default_rng(500 + ch * 2 + (side > 0))
            wob = gauss_smooth(rng_e.normal(0, 1, len(idxs)), 6)
            wob = np.clip(wob / max(np.abs(wob).max(), 1e-6), -1, 1) * 0.9
            eoffs = side * np.column_stack([np.full(len(idxs), 4.4),
                                            5.4 + wob, 7.0 + 2.2 * wob])
            ex = x[idxs][:, None] + nx[idxs][:, None] * eoffs
            ey = y[idxs][:, None] + ny[idxs][:, None] * eoffs
            ez = sample_dem(ex, ey) - 0.05  # just above raised terrain (-0.12)
            ez[:, 1] -= 0.10  # shallow drain dip
            ez[:, 0] = np.maximum(ez[:, 0], zs[:, 0 if side < 0 else -1] - 0.06)
            eu = np.tile(np.array([0.0, 0.45, 1.0]), (len(idxs), 1))
            if side < 0:  # keep offsets ascending for winding
                eoffs, ez, eu = eoffs[:, ::-1], ez[:, ::-1], eu[:, ::-1]
            merge_mesh(road, strip_mesh(idxs, eoffs, ez, eu, 'gmr_edge', v_scale=0.25))
        write_dae(f'{OUT}/art/shapes/road_{ch:02d}.dae', f'road_{ch:02d}', road)
        statics.append((f'road_{ch:02d}', f'art/shapes/road_{ch:02d}.dae', 'Visible Mesh Final'))
        # --- corridor ---
        cidx = idxs[::3]  # every 9 m
        if cidx[-1] != idxs[-1]:
            cidx.append(idxs[-1])
        xs = x[cidx][:, None] + nx[cidx][:, None] * CORR_OFFS[None, :]
        ys = y[cidx][:, None] + ny[cidx][:, None] * CORR_OFFS[None, :]
        cz = sample_dem(xs, ys)
        # blend: near road at real elev, edges feather to terrain (-0.8)
        feather = np.clip((np.abs(CORR_OFFS) - 60) / 200, 0, 1)
        cz = cz + 0.04 - 0.8 * feather[None, :]
        # inner edge meets raised terrain (-0.12) instead of floating +0.04
        inner = np.clip((np.abs(CORR_OFFS) - 45) / 25, 0, 1)
        cz = cz - 0.16 * (1 - inner)[None, :]
        # ortho texture for chunk bbox
        pad = 340
        bbox = [float(xs.min() - pad), float(ys.min() - pad), float(xs.max() + pad), float(ys.max() + pad)]
        # square bbox
        side = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
        bbox[2] = bbox[0] + side; bbox[3] = bbox[1] + side
        img, bbox = fetch_ortho_chunk(ch, bbox)
        img = ImageEnhance.Brightness(img).enhance(0.80)
        img = ImageEnhance.Color(img).enhance(1.08)
        img = ImageEnhance.Contrast(img).enhance(1.18)
        # detail grain multiply
        grain = np.asarray(noise_texture(1024, (128, 128, 128), (70, 70, 70), seed=41 + ch, blotch=5, grain=22)).astype('float32')[:, :, 0] / 255
        arr = np.asarray(img).astype('float32') * (0.80 + 0.40 * grain)[:, :, None]
        img = Image.fromarray(np.clip(arr, 0, 255).astype('uint8'))
        save_tex(img, f'{OUT}/art/textures/corridor_{ch:02d}.color.png')
        mat_name = f'gmr_corridor_{ch:02d}'
        materials[mat_name] = material(mat_name, f'{VP}/art/textures/corridor_{ch:02d}.color.png',
                                       roughness=1.0, ground_type='DIRT')
        uu = (xs - bbox[0]) / (bbox[2] - bbox[0])
        # v: texture row0 = north; BeamNG UV v=0 at bottom of image as loaded?
        # Collada/BeamNG convention: v=1 top. Set v from south.
        corr = Mesh()
        rows = []
        for r, i in enumerate(cidx):
            row = []
            for c, o in enumerate(CORR_OFFS):
                px, py = local(xs[r, c], ys[r, c])
                dz = 0.0
                if 0 < c < len(CORR_OFFS) - 1:
                    dz = (cz[r, c+1] - cz[r, c-1]) / (CORR_OFFS[c+1] - CORR_OFFS[c-1])
                n = np.array([-nx[i] * dz, -ny[i] * dz, 1.0]); n /= np.linalg.norm(n)
                vv = (ys[r, c] - bbox[1]) / (bbox[3] - bbox[1])
                row.append(corr.add_vert((px, py, float(cz[r, c])), tuple(n), (float(uu[r, c]), float(vv))))
            rows.append(row)
        for r in range(len(cidx) - 1):
            for c in range(len(CORR_OFFS) - 1):
                if CORR_OFFS[c] < 0 < CORR_OFFS[c + 1]:
                    continue  # gap over road: terrain + GroundCover show here
                corr.quad(mat_name, rows[r][c], rows[r+1][c], rows[r+1][c+1], rows[r][c+1])
        for side in (-1, 1):
            soffs = side * np.array([36.0, 42.0, 48.0, 56.0])
            sx = x[idxs][:, None] + nx[idxs][:, None] * soffs[None, :]
            sy = y[idxs][:, None] + ny[idxs][:, None] * soffs[None, :]
            sz = sample_dem(sx, sy) - 0.02
            su = np.tile(np.array([0.0, 0.35, 0.65, 1.0]), (len(idxs), 1))
            if side < 0:
                soffs, sz, su = soffs[::-1], sz[:, ::-1], su[:, ::-1]
            merge_mesh(corr, strip_mesh(idxs, soffs, sz, su, 'gmr_seam', v_scale=0.12))
        write_dae(f'{OUT}/art/shapes/corridor_{ch:02d}.dae', f'corridor_{ch:02d}', corr)
        statics.append((f'corridor_{ch:02d}', f'art/shapes/corridor_{ch:02d}.dae', 'Visible Mesh Final'))
        # --- guardrail + signs in chunk ---
        props = Mesh()
        for side, a, b in rails:
            lo, hi = max(a, i0), min(b, i1 - 1)
            if hi - lo >= 2:
                add_guardrail(props, side, lo, hi)
        for i in signs:
            if i0 <= i < i1:
                add_sign(props, i)
                add_curve_sign(props, i)
        # guide posts every ~48 m both sides; mile markers every 1609 m
        for i in range(i0, i1):
            if i % 16 == 0:
                add_guide_post(props, i, -1)
                add_guide_post(props, i + 8 if i + 8 < len(s) else i, 1)
            if i > 0 and int(s[i] // 1609) != int(s[i - 1] // 1609):
                add_mile_marker(props, i)
            if i % 19 == 0:  # power poles ~57 m, left side
                add_power_pole(props, i)
            if (i * 2654435761 >> 8) % 7 == 0:  # rockfall, jittered, uphill side
                rr = np.random.default_rng(1000 + i)
                gl = float(sample_dem(np.array([x[i] - nx[i] * 14]), np.array([y[i] - ny[i] * 14]))[0])
                gr = float(sample_dem(np.array([x[i] + nx[i] * 14]), np.array([y[i] + ny[i] * 14]))[0])
                add_rockfall(props, i, 1 if gr > gl else -1, rr)
        # cobble retaining wall segments on drop side (Showdown has ~6 km)
        for side in (-1, 1):
            run = []
            for i in idxs:
                gx = x[i] + nx[i] * side * 14; gy = y[i] + ny[i] * side * 14
                gz = float(sample_dem(np.array([gx]), np.array([gy]))[0])
                drop = z[i] - gz
                on_rail = any(sd == side and a <= i <= b for sd, a, b in rails)
                if drop > 3.5 and not on_rail:
                    run.append(i)
                else:
                    if len(run) >= 8:
                        offs_w = side * np.array([4.55, 4.95])
                        wx = x[run][:, None] + nx[run][:, None] * offs_w[None, :]
                        wy = y[run][:, None] + ny[run][:, None] * offs_w[None, :]
                        wz = np.dstack([z[run] - 0.25, z[run] + 0.55])[0]
                        # vertical ribbon: reuse strip with z as height profile
                        wall = Mesh(); rows = []
                        for k, ii in enumerate(run):
                            # duplicated verts per face: flat normals, cap UVs
                            row = []
                            fn = (-nx[ii] * side, -ny[ii] * side, 0)
                            bn = (nx[ii] * side, ny[ii] * side, 0)
                            specs = [(4.7, z[ii] - 0.25, fn, (s[ii] / 2.2, 0.0)),
                                     (4.7, z[ii] + 0.42, fn, (s[ii] / 2.2, 0.84)),
                                     (4.7, z[ii] + 0.42, (0, 0, 1), (s[ii] / 2.2, 0.0)),
                                     (5.0, z[ii] + 0.42, (0, 0, 1), (s[ii] / 2.2, 0.38)),
                                     (5.0, z[ii] + 0.42, bn, (s[ii] / 2.2, 0.84)),
                                     (5.0, z[ii] - 0.25, bn, (s[ii] / 2.2, 0.0))]
                            for oo, zz, nn, uv in specs:
                                px, py = local(x[ii] + nx[ii] * side * oo,
                                               y[ii] + ny[ii] * side * oo)
                                row.append(wall.add_vert((px, py, float(zz)), nn, uv))
                            rows.append(row)
                        for k in range(len(run) - 1):
                            for c, mat in ((0, 'gmr_cobble'), (2, 'gmr_cobble_top'),
                                           (4, 'gmr_cobble')):
                                wall.quad(mat, rows[k][c], rows[k+1][c],
                                          rows[k+1][c+1], rows[k][c+1])
                        merge_mesh(props, wall)
                    run = []
        if props.v:
            write_dae(f'{OUT}/art/shapes/props_{ch:02d}.dae', f'props_{ch:02d}', props)
            statics.append((f'props_{ch:02d}', f'art/shapes/props_{ch:02d}.dae', 'Visible Mesh Final'))
        print(f'chunk {ch}: stations {i0}-{i1}, road verts {len(road.v)}, corridor verts {len(corr.v)}, props verts {len(props.v)}')
    # catenary wires between consecutive poles (3 conductors on crossarm)
    wm = Mesh()
    for (x0, y0, z0, nx0, ny0), (x1, y1, z1, nx1, ny1) in zip(POLE_TOPS, POLE_TOPS[1:]):
        if math.hypot(x1 - x0, y1 - y0) > 90:
            continue
        for du in (-1.1, 0.0, 1.1):
            ax, ay, bx, by = x0 + nx0 * du, y0 + ny0 * du, x1 + nx1 * du, y1 + ny1 * du
            prev = None
            for k in range(9):
                t = k / 8
                sag = 1.1 * 4 * t * (1 - t)
                cx, cy = ax + (bx - ax) * t, ay + (by - ay) * t
                cz = z0 + (z1 - z0) * t - sag
                a = wm.add_vert((cx, cy, cz - 0.02), (0, 0, 1), (0, 0))
                b = wm.add_vert((cx, cy, cz + 0.02), (0, 0, 1), (0, 1))
                if prev:
                    wm.quad('gmr_wire', prev[0], a, b, prev[1])
                prev = (a, b)
    write_dae(f'{OUT}/art/shapes/wires.dae', 'wires', wm)
    statics.append(('wires', 'art/shapes/wires.dae', 'None'))
    return statics

# ---------------- vegetation ----------------
def card(mesh, mat, cx, cy, z0, w, h, yaw, lean=0.0):
    c, s = math.cos(yaw), math.sin(yaw)
    corners = []
    for dz, du in [(0, -w/2), (0, w/2), (h, w/2), (h, -w/2)]:
        # lean: top edge shifts along card normal, giving the shell volume
        off = lean * dz / h
        corners.append(mesh.add_vert((cx + du * c - s * off, cy + du * s + c * off, z0 + dz),
                                     (-s, c, 0.35), (0.5 + du / w, dz / h)))
    mesh.quad(mat, *corners)

def trunk(mesh, r0, r1, h, sides=6):
    rows = []
    for zz, rr in [(0, r0), (h, r1)]:
        row = []
        for k in range(sides):
            a = k / sides * 2 * math.pi
            row.append(mesh.add_vert((math.cos(a) * rr, math.sin(a) * rr, zz),
                                     (math.cos(a), math.sin(a), 0), (k / sides, zz / h)))
        rows.append(row)
    for k in range(sides):
        mesh.quad('gmr_bark', rows[0][k], rows[0][(k+1) % sides],
                  rows[1][(k+1) % sides], rows[1][k])

def prism_colmesh(radius, h, sides=6):
    m = Mesh()
    rows = []
    for zz in (-0.2, h):
        row = []
        for k in range(sides):
            a = k / sides * 2 * math.pi
            row.append(m.add_vert((math.cos(a) * radius, math.sin(a) * radius, zz), (0, 0, 1), (0, 0)))
        rows.append(row)
    for k in range(sides):
        m.quad('gmr_bark', rows[0][k], rows[0][(k+1) % sides], rows[1][(k+1) % sides], rows[1][k])
    return m

def build_veg_shapes():
    # bush: 5 leaning cards in two shells, no collision
    m = Mesh()
    for k in range(3):
        card(m, 'gmr_bush', 0, 0, 0, 3.3, 2.4, k * math.pi / 3, lean=0.5)
    for k in range(2):
        card(m, 'gmr_bush', 0.4, -0.3, 0.5, 2.4, 1.8, k * math.pi / 2 + 0.5, lean=-0.4)
    write_dae(f'{OUT}/art/shapes/veg_bush.dae', 'veg_bush', m,
              lod_pixels=150, billboard_pixels=70, null_pixels=5)
    # oak: trunk + 3 offset canopy clusters
    m = Mesh(); trunk(m, 0.28, 0.16, 3.2)
    for cx, cy, z0, w, h in [(0, 0, 2.4, 7.4, 5.4), (1.6, 0.8, 3.4, 4.6, 3.8),
                             (-1.5, -0.9, 3.1, 4.2, 3.6)]:
        for k in range(3):
            card(m, 'gmr_oak', cx, cy, z0, w, h, k * math.pi / 3 + cx, lean=0.6)
    write_dae(f'{OUT}/art/shapes/veg_oak.dae', 'veg_oak', m,
              colmesh=prism_colmesh(0.3, 3.0), lod_pixels=190, billboard_pixels=90, null_pixels=5)
    # pine: trunk + stacked leaning cards
    m = Mesh(); trunk(m, 0.24, 0.12, 4.5)
    for lvl, (z0, w, h) in enumerate([(2.6, 4.6, 4.2), (5.2, 3.4, 3.6), (7.6, 2.2, 3.2)]):
        for k in range(3):
            card(m, 'gmr_pine', 0, 0, z0, w, h, k * math.pi / 3 + lvl * 0.4, lean=0.35)
    write_dae(f'{OUT}/art/shapes/veg_pine.dae', 'veg_pine', m,
              colmesh=prism_colmesh(0.26, 4.2), lod_pixels=190, billboard_pixels=90, null_pixels=5)
    # chaparral species: multi-shell leaning cards, sized per species habit
    sp_dims = {'chamise': (3.0, 2.2), 'manzanita': (3.2, 2.4), 'ceanothus': (3.0, 2.2),
               'scrub_oak': (3.6, 2.8), 'toyon': (3.2, 2.6), 'sage': (2.2, 1.5),
               'yucca': (1.7, 1.3), 'snag': (2.4, 3.0)}
    for name, (w, h) in sp_dims.items():
        m = Mesh()
        for k in range(3):
            card(m, f'gmr_sp_{name}', 0, 0, 0, w, h, k * math.pi / 3, lean=0.45)
        for k in range(2):
            card(m, f'gmr_sp_{name}', 0.35, -0.25, h * 0.18, w * 0.72, h * 0.75,
                 k * math.pi / 2 + 0.5, lean=-0.35)
        write_dae(f'{OUT}/art/shapes/sp_{name}.dae', f'sp_{name}', m,
                  lod_pixels=150, billboard_pixels=70, null_pixels=5)
    # small rock for GroundCover shape type: displaced icosahedron-ish blob
    m = Mesh(); r = np.random.default_rng(7)
    rings = [(0.0, 0.02), (0.42, 0.18), (0.5, 0.42), (0.3, 0.68), (0.0, 0.85)]
    rows = []
    for rad, zz in rings:
        row = []
        for k in range(7):
            a = k / 7 * 2 * math.pi
            rr = rad * r.uniform(0.8, 1.2)
            row.append(m.add_vert((math.cos(a) * rr, math.sin(a) * rr, zz * r.uniform(0.85, 1.15)),
                                  (math.cos(a), math.sin(a), 0.5), (k / 7, zz)))
        rows.append(row)
    for i in range(len(rings) - 1):
        for k in range(7):
            m.quad('gmr_rock_prop', rows[i][k], rows[i][(k + 1) % 7],
                   rows[i + 1][(k + 1) % 7], rows[i + 1][k])
    write_dae(f'{OUT}/art/shapes/gc_rock.dae', 'gc_rock', m,
              lod_pixels=60, billboard_pixels=30, null_pixels=4)

def build_vegetation(target=215000):
    s, x, y, z, nx, ny = CL['s'], CL['x'], CL['y'], CL['z'], CL['nx'], CL['ny']
    placed = {'gmr_bush': [], 'gmr_oak': [], 'gmr_pine': []}
    tries = 0
    # slope/aspect from DEM2 gradient sampled via finite diff on DEM1
    while sum(len(v) for v in placed.values()) < target and tries < target * 6:
        tries += 1
        i = rng.integers(0, len(s))
        # bias toward the road corridor where vegetation is actually seen
        sigma = 22 if rng.random() < 0.55 else 165
        off = np.clip(rng.normal(0, sigma), -460, 460)
        if abs(off) < 5.2:
            continue
        px, py = x[i] + nx[i] * off, y[i] + ny[i] * off
        gz = float(sample_dem(np.array([px]), np.array([py]))[0])
        if not np.isfinite(gz):
            continue
        # local slope
        e = 4.0
        dzdx = float(sample_dem(np.array([px + e]), np.array([py]))[0] - sample_dem(np.array([px - e]), np.array([py]))[0]) / (2 * e)
        dzdy = float(sample_dem(np.array([px]), np.array([py + e]))[0] - sample_dem(np.array([px]), np.array([py - e]))[0]) / (2 * e)
        slope = math.hypot(dzdx, dzdy)
        if slope > 1.35:
            continue
        rgb = ortho_sample(np.array([px]), np.array([py]))[0]
        green = (rgb[1] - 0.5 * (rgb[0] + rgb[2])) / 255.0
        bright = rgb.sum() / 765.0
        # acceptance by greenness; dry golden areas get sparse bush only
        p = np.clip(0.72 + green * 4.5, 0.20, 0.98)
        if bright > 0.52 and green < 0.01:
            p *= 0.75  # roads/dirt/urban: sparse, not bare
        clump = 0.5 + 0.5 * math.sin(px * 0.021 + math.sin(py * 0.017) * 2.1) * \
            math.sin(py * 0.019 + math.sin(px * 0.013) * 2.3)
        p *= 0.35 + 1.15 * clump
        if rng.random() > p:
            continue
        north_facing = dzdy > 0.15  # ground rises to south -> slope faces north
        if gz > 760 and north_facing and rng.random() < 0.45:
            kind, scale = 'gmr_pine', rng.uniform(0.75, 1.35)
        elif green > 0.018 and slope < 0.7 and rng.random() < 0.10 and \
                gz < float(np.mean([sample_dem(np.array([px + dx]), np.array([py + dy]))[0]
                                    for dx, dy in ((18, 0), (-18, 0), (0, 18), (0, -18))])) - 1.5:
            kind, scale = 'gmr_oak', rng.uniform(0.55, 1.05)
        else:
            kind, scale = 'gmr_bush', rng.uniform(1.1, 2.6) * (1.25 if abs(off) > 120 else 1.0)
        lx, ly = local(px, py)
        placed[kind].append({'type': kind, 'pos': [round(lx, 2), round(ly, 2), round(gz - 0.25, 2)],
                             'rotationMatrix': [round(v, 4) for v in yaw_matrix_angle(rng.uniform(0, 6.28))],
                             'scale': round(float(scale), 3)})
    # Vanilla vegetation by reference (personal build, user-approved 2026-12-19).
    # Shape paths/heights from BeamNG.Earth catalog (trees.lua, read 2026-12-19);
    # placements stay procedural. Materials live in the source level; alias its
    # main.materials.json into our tree with .link stubs (verified 2026-12-19:
    # zero NO-MATERIAL errors). No vanilla files are copied into the zip.
    ECA = '/levels/east_coast_usa/art/shapes/'
    WCA = '/levels/west_coast_usa/art/shapes/'
    UT = '/levels/Utah/art/shapes/'
    JV = '/levels/johnson_valley/art/shapes/'
    # kind -> [(type name, shapeFile, weight, scale factor vs placed scale, collidable, radius)]
    variants = {
        'gmr_bush': [
            # procedural chaparral species (2026-12-20 asset pass)
            ('sp_chamise', VP + '/art/shapes/sp_chamise.dae', 5, 0.85, False, 1.2),
            ('sp_scrub_oak', VP + '/art/shapes/sp_scrub_oak.dae', 4, 0.85, False, 1.4),
            ('sp_ceanothus', VP + '/art/shapes/sp_ceanothus.dae', 3, 0.85, False, 1.2),
            ('sp_manzanita', VP + '/art/shapes/sp_manzanita.dae', 3, 0.85, False, 1.3),
            ('sp_toyon', VP + '/art/shapes/sp_toyon.dae', 2, 0.85, False, 1.3),
            ('sp_sage', VP + '/art/shapes/sp_sage.dae', 3, 0.9, False, 0.9),
            ('sp_yucca', VP + '/art/shapes/sp_yucca.dae', 1, 1.0, False, 0.8),
            ('sp_snag', VP + '/art/shapes/sp_snag.dae', 1, 0.9, False, 1.0),
            # biome-plausible vanilla by reference; beech/aspen/fir dropped
            ('van_generibush', ECA + 'trees/ECA_coast_bush/generibush.dae', 3, 0.9, False, 1.0),
            ('van_oak_bush_c', ECA + 'trees/trees_oak/tree_oak_bush_c.dae', 3, 0.72, False, 1.4),
            ('van_oak_bush_b', ECA + 'trees/trees_oak/tree_oak_bush_b.dae', 2, 0.6, False, 1.6),
            ('van_juniper_bush', UT + 'trees/Juniper/Juniper_bush_large_01.dae', 3, 0.8, False, 1.2),
            ('van_jv_bush', JV + 'trees/deserttrees/deserttree_bush_medium.dae', 2, 0.72, False, 1.3),
        ],
        'gmr_oak': [
            ('van_wc_oak_a', WCA + 'trees/trees_oak/oak_a.dae', 3, 0.7, True, 2.2),
            ('van_wc_oak_b', WCA + 'trees/trees_oak/oak_b.dae', 3, 0.74, True, 2.0),
            ('van_wc_oak_c', WCA + 'trees/trees_oak/oak_c.dae', 3, 0.74, True, 2.0),
            ('van_wc_oak_d', WCA + 'trees/trees_oak/oak_d.dae', 2, 0.78, True, 1.8),
            ('van_ec_oak_sml_a', ECA + 'trees/trees_oak/tree_oak_sml_a.dae', 1, 0.66, True, 2.0),
            ('van_ec_oak_sml_b', ECA + 'trees/trees_oak/tree_oak_sml_b.dae', 1, 0.62, True, 2.0),
        ],
        'gmr_pine': [
            ('van_pine_radiata_small', WCA + 'trees/trees_conifer/pine_radiata_small.dae', 3, 0.85, True, 1.6),
            ('van_pine_radiata_forest', WCA + 'trees/trees_conifer/pine_radiata_forest.dae', 2, 0.62, True, 1.8),
            ('van_pine_radiata_large', WCA + 'trees/trees_conifer/pine_radiata_large.dae', 2, 0.62, True, 1.8),
            ('van_juniper_02', UT + 'trees/Juniper/Juniper_tree_02.dae', 2, 1.05, True, 1.4),
            ('van_juniper_01', UT + 'trees/Juniper/Juniper_tree_01.dae', 1, 1.15, True, 1.3),
            ('van_fir_small_b', ECA + 'trees/trees_douglasfir/tree_douglasfir_small_b.dae', 1, 0.7, True, 1.6),
        ],
    }
    for src in ['east_coast_usa/art/shapes/trees/trees_oak',
                'east_coast_usa/art/shapes/trees/trees_beech',
                'east_coast_usa/art/shapes/trees/trees_aspen',
                'east_coast_usa/art/shapes/trees/trees_douglasfir',
                'east_coast_usa/art/shapes/trees/ECA_coast_bush',
                'east_coast_usa/art/shapes/trees/common',
                'east_coast_usa/art/shapes/trees',
                'west_coast_usa/art/shapes/trees/trees_oak',
                'west_coast_usa/art/shapes/trees/trees_conifer',
                'west_coast_usa/art/shapes/trees',
                'Utah/art/shapes/trees/Juniper',
                'Utah/art/shapes/trees',
                'johnson_valley/art/shapes/trees/deserttrees',
                'johnson_valley/art/shapes/trees']:
        d = f'{OUT}/art/shapes/vanilla/{src}'
        os.makedirs(d, exist_ok=True)
        write_json(f'{d}/main.materials.json.link',
                   {'path': f'/levels/{src}/main.materials.json', 'type': 'normal'})
    managed = {}
    counts = {}
    for kind, items in placed.items():
        vs = variants[kind]
        weights = np.array([v[2] for v in vs], dtype=float)
        weights /= weights.sum()
        buckets = {v[0]: [] for v in vs}
        for it in items:
            v = vs[rng.choice(len(vs), p=weights)]
            buckets[v[0]].append({'type': v[0], 'pos': it['pos'],
                                  'rotationMatrix': it['rotationMatrix'],
                                  'scale': round(it['scale'] * v[3], 3)})
        for name, shape, _w, _sf, coll, radius in vs:
            write_lines(f'{OUT}/forest/{name}.forest4.json', buckets[name])
            counts[name] = len(buckets[name])
            print(name, len(buckets[name]))
            managed[name] = {'class': 'TSForestItemData', 'internalName': name,
                             'shapeFile': shape, 'collidable': coll, 'radius': radius,
                             'snapRotationToTerrain': False, 'windScale': 1,
                             'trunkBendScale': 0.4, 'branchAmp': 1, 'detailAmp': 0.25,
                             'detailFreq': 1, 'mass': 5, 'rigidity': 10,
                             'tightnessCoefficient': 0.4, 'dampingCoefficient': 0.7}
    write_json(f'{OUT}/art/forest/managedItemData.json', managed)
    return counts

# ---------------- level assembly ----------------
def build_level(statics, ts_name, veg_counts):
    s, x, y, z, dx, dy = CL['s'], CL['x'], CL['y'], CL['z'], CL['dx'], CL['dy']
    write_lines(f'{OUT}/main/items.level.json',
                [{'name': 'MissionGroup', 'class': 'SimGroup', 'enabled': '1'}])
    groups = [{'class': 'SimGroup', 'name': g, '__parent': 'MissionGroup'}
              for g in ['Environment', 'Terrain', 'Buildings', 'Roads', 'Vegetation', 'Gameplay']]
    write_lines(f'{OUT}/main/MissionGroup/items.level.json', groups)
    env = [
        {'name': 'theLevelInfo', 'class': 'LevelInfo', '__parent': 'Environment',
         'nearClip': 0.1, 'visibleDistance': 14000, 'fogDensity': 0.00055,
         'fogAtmosphereHeight': 900, 'gravity': -9.80665,
         'globalEnviromentMap': 'BNG_Sky_02_cubemap'},
        {'name': 'tod', 'class': 'TimeOfDay', '__parent': 'Environment',
         'startTime': 0.38, 'time': 0.38, 'play': False, 'axisTilt': 23.44,
         'dayLength': 1800, 'latitude': 34.19, 'longitude': -117.83,
         'year': 2026, 'month': 6, 'day': 20, 'utcOffset': '-7',
         'celestialProfile': 'earth'},
        {'name': 'sunsky', 'class': 'ScatterSky', '__parent': 'Environment',
         'rayleighScattering': 0.0035, 'mieScattering': 0.004,
         'skyBrightness': 18, 'ambientScale': [0.55, 0.6, 0.7],
         'sunScale': [1.1, 1.05, 0.95], 'exposure': 1.0},
    ]
    write_lines(f'{OUT}/main/MissionGroup/Environment/items.level.json', env)
    write_lines(f'{OUT}/main/MissionGroup/Terrain/items.level.json', [
        {'class': 'TerrainBlock', 'name': 'theTerrain', '__parent': 'Terrain',
         'terrainFile': f'{VP}/theTerrain.ter',
         'position': [-S // 2, -S // 2, BASE_Z],
         'rotationMatrix': [1, 0, 0, 0, 1, 0, 0, 0, 1],
         'squareSize': 2, 'maxHeight': MAX_H, 'castShadows': True,
         'materialTextureSet': ts_name,
         'minimapImage': f'levels/{LEVEL_NAME}/minimap/terrain.png'}])
    write_lines(f'{OUT}/main/MissionGroup/Buildings/items.level.json', [
        {'class': 'TSStatic', 'name': name, '__parent': 'Buildings',
         'shapeName': f'{VP}/{rel}', 'position': [0, 0, 0],
         'rotationMatrix': [1, 0, 0, 0, 1, 0, 0, 0, 1],
         'scale': [1, 1, 1], 'collisionType': col}
        for name, rel, col in statics])
    gc_types = [  # layer, uv quadrant, prob, sizeMin, sizeMax, slope, wind, shape
        ('gmr_golden', [0.0, 0.0, 0.5, 0.5], 0.55, 0.45, 1.0, 50, 0.7, ''),
        ('gmr_chaparral', [0.5, 0.0, 0.5, 0.5], 0.65, 0.45, 1.05, 50, 0.7, ''),
        ('gmr_chaparral', [0.0, 0.5, 0.5, 0.5], 0.5, 1.4, 2.8, 50, 0.25, ''),
        ('gmr_golden', [0.5, 0.5, 0.5, 0.5], 0.45, 1.4, 2.8, 50, 0.25, ''),
        ('gmr_rock', [0.0, 0.0, 1.0, 1.0], 0.06, 0.35, 1.7, 60, 0.0,
         f'{VP}/art/shapes/gc_rock.dae'),
    ]
    write_lines(f'{OUT}/main/MissionGroup/Vegetation/items.level.json', [
        {'class': 'Forest', 'name': 'theForest', '__parent': 'Vegetation',
         'position': [0, 0, 0], 'rotationMatrix': [1, 0, 0, 0, 1, 0, 0, 0, 1],
         'scale': [1, 1, 1], 'lodReflectScalar': 2},
        {'class': 'GroundCover', 'name': 'gmr_groundcover_obj', '__parent': 'Vegetation',
         'position': [0, 0, 0], 'rotationMatrix': [1, 0, 0, 0, 1, 0, 0, 0, 1],
         'scale': [1, 1, 1],
         'material': 'gmr_groundcover', 'radius': 110, 'dissolveRadius': 95,
         'gridSize': 15, 'maxElements': 1200000, 'zOffset': -0.02, 'seed': 4242,
         'shapeCullRadius': 44, 'shapesCastShadows': True,
         'Types': [{'billboardUVs': t[1], 'layer': t[0], 'probability': t[2],
                    'sizeMin': t[3], 'sizeMax': t[4], 'sizeExponent': 0.7,
                    'maxSlope': t[5], 'windScale': t[6], 'shapeFilename': t[7],
                    'minElevation': -99999, 'maxElevation': 99999,
                    'invertLayer': False, 'useWorldRandomYaw': True,
                    'minClumpCount': mc, 'maxClumpCount': xc,
                    'clumpExponent': 1.5, 'clumpRadius': cr}
                   for t, mc, xc, cr in zip(gc_types, [4, 4, 3, 3, 1],
                                            [30, 30, 10, 10, 5],
                                            [2.2, 2.2, 5.5, 5.5, 2.4])],
         'windDirection': [1, 0], 'windGustLength': 22, 'windGustFrequency': 0.14,
         'windGustStrength': 0.18, 'windTurbulenceFrequency': 1.3,
         'windTurbulenceStrength': 0.04}])
    # invisible DecalRoad for AI/nav/minimap, nodes every ~15 m
    nodes = []
    for i in range(0, len(s), 5):
        lx, ly = local(x[i], y[i])
        nodes.append([round(lx, 2), round(ly, 2), round(float(z[i]), 2), 7.2])
    write_lines(f'{OUT}/main/MissionGroup/Roads/items.level.json', [
        {'class': 'DecalRoad', 'name': 'road_gmr_frontside', '__parent': 'Roads',
         'material': 'road_invisible', 'textureLength': 5, 'drivability': 1,
         'improvedSpline': True, 'overObjects': True, 'oneWay': False,
         'looped': False, 'autoLanes': False, 'lanesLeft': 1, 'lanesRight': 1,
         'nodes': nodes}])
    # spawns: start (facing up-road), junction (facing down-road), mid
    spawns = []
    for name, i, flip in [('spawns_default', 8, 1), ('spawn_junction', len(s) - 9, -1),
                          ('spawn_mid', len(s) // 2, 1)]:
        lx, ly = local(x[i], y[i])
        spawns.append({'class': 'SpawnSphere', 'name': name, '__parent': 'Gameplay',
                       'position': [round(lx, 2), round(ly, 2), round(float(z[i]) + 0.3, 2)],
                       'rotationMatrix': [round(v, 4) for v in yaw_matrix((dx[i] * flip, dy[i] * flip))],
                       'scale': [1, 1, 1], 'dataBlock': 'SpawnSphereMarker'})
    write_lines(f'{OUT}/main/MissionGroup/Gameplay/items.level.json', spawns)
    # minimap + preview from ortho
    os.makedirs(f'{OUT}/minimap', exist_ok=True)
    mm = ORTHO.resize((2048, 2048))
    mm = ImageEnhance.Brightness(mm).enhance(2.1)
    mm = ImageEnhance.Contrast(mm).enhance(1.15)
    md = ImageDraw.Draw(mm)
    pts = []
    for i in range(0, len(s), 3):
        lx, ly = local(x[i], y[i])
        pts.append(((lx + S / 2) / S * 2048, (S / 2 - ly) / S * 2048))
    md.line(pts, fill=(255, 255, 255), width=5)
    mm.save(f'{OUT}/minimap/terrain.png')
    prev = ORTHO.crop((900, 700, 900 + 2048, 700 + 1152)).resize((1280, 720))
    prev = ImageEnhance.Brightness(prev).enhance(1.15)
    d = ImageDraw.Draw(prev)
    d.rectangle([0, 640, 1280, 720], fill=(18, 22, 18))
    d.text((28, 662), 'GMR FRONTSIDE — proof slice (lidar DEM + ortho, BeamNG)', fill=(240, 240, 230))
    prev.save(f'{OUT}/preview.png')
    info = {'title': 'GMR Frontside (proof slice)',
            'description': 'Glendora Mountain Road frontside, foothills to Ridge Road junction. '
                           'Built from USGS 3DEP lidar DEM + orthoimagery + OpenStreetMap. '
                           'Proof slice for a full GMR + Ridge Road BeamNG build.',
            'authors': 'Chen Ye / Muse pipeline', 'version': '0.1',
            'defaultSpawnPointName': 'spawns_default',
            'defaultDate': {'year': 2026, 'month': 6, 'day': 20},
            'size': [S, S], 'previews': ['preview.png'],
            'spawnPoints': [
                {'translationId': 'Foothills (start)', 'description': 'Foothills (start)',
                 'objectname': 'spawns_default', 'preview': 'preview.png'},
                {'translationId': 'Ridge junction', 'description': 'Ridge junction',
                 'objectname': 'spawn_junction', 'preview': 'preview.png'},
                {'translationId': 'Mid frontside', 'description': 'Mid frontside',
                 'objectname': 'spawn_mid', 'preview': 'preview.png'}],
            'minimap': [{'file': 'minimap/terrain.png', 'size': [S, S],
                         'offset': [-S // 2, -S // 2]}]}
    write_json(f'{OUT}/info.json', info)

def main():
    if os.path.exists(f'{ROOT}/build/level'):
        shutil.rmtree(f'{ROOT}/build/level')
    os.makedirs(OUT, exist_ok=True)
    materials = {}
    build_textures(materials)
    ts_name = build_terrain()
    statics = build_chunks(materials)
    build_veg_shapes()
    veg_counts = build_vegetation()
    # materials next to shapes and at level root
    write_json(f'{OUT}/art/shapes/main.materials.json', materials)
    os.makedirs(f'{OUT}/art/groundcover', exist_ok=True)
    write_json(f'{OUT}/art/groundcover/main.materials.json',
               {'gmr_groundcover': materials['gmr_groundcover']})
    write_json(f'{OUT}/main.materials.json', materials)
    build_level(statics, ts_name, veg_counts)
    with open(f'{OUT}/ATTRIBUTION.txt', 'w') as f:
        f.write('GMR Frontside proof slice v0.1\n'
                'Road centerline: OpenStreetMap contributors (ODbL)\n'
                'Elevation: USGS 3DEP lidar DEM (public domain), CA_LosAngeles_B23 collection\n'
                'Imagery: USGS National Map orthoimagery (public domain)\n'
                'All meshes/textures generated by the gmr pipeline; no third-party game assets.\n')
    # zip
    zip_path = f'{ROOT}/build/gmr_frontside.zip'
    total = 0
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dirpath, _, files in os.walk(f'{ROOT}/build/level'):
            for fn in files:
                full = os.path.join(dirpath, fn)
                arc = os.path.relpath(full, f'{ROOT}/build/level')
                zf.write(full, arc)
                total += os.path.getsize(full)
    report = {'level': LEVEL_NAME, 'zip': zip_path,
              'zip_mb': round(os.path.getsize(zip_path) / 1e6, 1),
              'unpacked_mb': round(total / 1e6, 1),
              'road_km': round(float(CL['s'][-1]) / 1000, 2),
              'vegetation': veg_counts, 'statics': len(statics)}
    write_json(f'{ROOT}/build/report.json', report)
    print(json.dumps(report, indent=1))

if __name__ == '__main__':
    main()
