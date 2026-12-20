# beamng-gmr

Procedural BeamNG.drive map of Glendora Mountain Road (frontside proof slice,
14.56 km, foothills to Glendora Ridge Road junction), built from public data:
USGS 3DEP 2023-24 LA lidar DEM, USGS National Map orthoimagery, OpenStreetMap
centerline (ODbL). Goal: visual fidelity comparable to Showdown's Assetto Corsa
GMR beta, judged against real GMR photos and the highest-quality BeamNG maps
(vanilla West Coast USA / Italy shot same truck/camera; Mt Nebo as community bar).

Personal build. Vegetation/props use vanilla BeamNG assets **by reference only**
(shapeFile paths + `.link` material aliases; no vanilla files in the zip).
Do not redistribute as-is.

## Layout
- `tools/build_frontside.py` – full builder (DEM/ortho/OSM -> level zip). All
  changes go here; regenerate, never hand-edit generated output.
- `tools/beamng_lib.py` – DAE/material/.ter writers. `tools/validate.py` – structural check.
- `tools/fetch_frontside.py` – data fetch (data/ is gitignored, ~500 MB).
- `PLAN.md`, `RESEARCH.md` – plan and map-quality research.
- `progress/` – screenshot per pass. `refs/` – real GMR photos (tuning reference only).
- `docs/index.html` – self-contained visual review page (images embedded).
  Regenerate with `python3 tools/make_review.py`. Serve via GitHub Pages
  (Settings > Pages > branch main, /docs) or open the file directly.
- `REVIEW.md` – state, ranked visual gaps, queued passes, harness instructions.

## Build / test
```
python3 tools/fetch_frontside.py   # once
python3 tools/build_frontside.py   # -> build/gmr_frontside.zip (~2.5 min)
python3 tools/validate.py          # expect only 21 'missing shape' (vanilla refs)
```
Install: drop zip in BeamNG `current/mods/`, Freeroam -> "GMR Frontside
(proof slice)" -> Mid frontside. Use the **Vulkan** renderer; D3D12 hangs
after level load (unexplained). Split-zip install also works (VFS merges).

## State (2026-12-19)
Road/terrain/corridor/vegetation/props all procedural and regenerable.
Verified in game at Mid spawn through rebuild15 (~6/10 vs Showdown 10).
Rebuild16 (road surface: aggregate, wear tracks, soft patches, faint cracks,
weathered paint, normal/roughness maps) built, not yet screenshot-verified.
Queued: roadside pass (rocks/cuts/drains/poles/walls), vegetation density
pass (continuity to ridge, understory, darker GroundCover). See REVIEW.md.
