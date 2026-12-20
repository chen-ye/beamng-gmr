# Visual review – for another harness

Open `docs/index.html` (self-contained, images embedded) or enable GitHub
Pages on /docs. This file is the text version.

## Reference bar
Real Glendora Mountain Road photos (`refs/`), vanilla West Coast USA + Italy
shot same truck/camera on the test PC, Mt Nebo – Mt Glorious as community
quality bar (~1M trees, signs checked from driver's seat, 430 MB).
Critique round 2 (subagent, progress/36): 4.5/10 vs vanilla West Coast,
3.5/10 vs real GMR photo. Road fixed; near-field ground integration is
the gap (speckle, shoulder frame, wall/rockfall props, washed hills).
Rebuild19 (progress/37) removed speckle but overshot: slopes dark/bare,
cobble top still patterned slab. Rebuild20-23 (progress/38-41): macro blotch, dense GC atlas, shoulder
variation, 190k near-road veg. Critique round 3: 5.0/10 vs vanilla,
4.0/10 vs real. Speckle gone, props tamed; near ground now smooth felt,
park oaks, tan shoulder frame, washed banded far hills, flat light.
Next: near-field ground+edge integration 0-40m (macro patchiness,
shrub clusters+litter, shoulder breakup, paint erosion, fewer oaks).

## What is proven
- 14.56 km lidar road ribbon (bumps RMS 3.6 cm), 4096 terrain @2 m, ortho
  corridor mesh, 150k vanilla vegetation instances by reference (.link
  material aliases, zero NO-MATERIAL errors), GroundCover, guide posts,
  guardrails (3.2 km detected), chevrons/curve signs/mile markers placed.
- Fully procedural: edit `tools/build_frontside.py`, rebuild, reinstall.

## Adversarial critique (subagent, 2026-12-19, on progress/30 vs refs)
Ranked flaws: (1) asphalt cracks cartoonish/high-contrast; (2) GroundCover
pale mint static; (3) vegetation band near road then bare slopes – no
continuity to ridge; (4) oaks park-like, wrong silhouette on exposed slopes;
(5) uniform tan shoulder picture-frame; (6) paint too bright/perfect/wide;
(7) hills smooth/washed/quilted, no rock/gully relief; (8) road too
wide/flat/clean visually; (9) flat pale atmosphere; (10) props absent in
typical frame. Plus: shrubs float on pale carpet (no contact shadow/litter),
right-hillside banding, skyline pin trees, minimap dark/low-info, no
evidence of maintenance/use.

## Passes queued (in order)
1. Road surface – DONE + verified progress/34 (rebuild16):
   aggregate speckle, wheel-track wear, soft patches, faint thin cracks,
   tar snakes, weathered paint, asphalt normal+roughness maps.
   Success: cracks not first thing noticed; 3 scales of variation; no
   obvious 10 m repeat; shoulder not a clean tan frame.
2. Roadside – PARTIAL verified progress/35-36 (rebuild17-18): power poles
   read well; rockfall slabs + dark cobble wall found in 35, fixes in
   rebuild18 (36) still imperfect – jittered-rock + cobble-normal +
   speckle fixes committed, awaiting rebuild19 screenshot. Remaining:
   rocks half-buried at cut bases, cut/fill asymmetry, drain
   line, gravel spill, cobble wall segments on drops, poles where real,
   shoulder width/material varying by station, vegetation encroachment.
   Success: road feels constrained; no continuous tan stripe; >=2 scale
   cues per frame.
3. Vegetation – PARTIAL (150k, wider sigma, oaks reduced, GC/terrain
   darkened twice; far hills denser in 35/36, near speckle still pale).
   Density must buy continuity to ridge (not a denser near band),
   far shrubs larger/darker, GroundCover darker olive/brown + bigger +
   patchier (30-50% bare dirt/litter), terrain darkened under canopy,
   oaks biased to drainages, fewer skyline trees.
   Success: continuous chaparral carpet, 3 overlapping layers, ground
   reads shadow/litter not mint speckle.

## Unverified / known gaps
Guardrail/chevron/curve-sign appearance (no screenshot frame yet), Ridge
junction spawn, GroundCover UV quadrant orientation, FPS with 150k vanilla
instances, D3D12 hang, minimap terrain darkness, bump feel (needs driving).
Deferred: pull-offs, gates/culverts,
night city lights, time trials, vegetation from lidar returns, full 42 km
(backside + Ridge Road) – extent only after slice fidelity, per user.

## Harness instructions
Judge screenshots, not descriptions. Same spawn (Mid frontside), same truck,
chase camera. Compare side-by-side vs `progress/32_ref_westcoast.jpg` and
`refs/ref3.jpg`. Rate honestly, ranked gaps, no "diminishing returns"
framing – user sets extent-vs-fidelity trade. Every change in builder,
regenerate; show progress picture + detail crop per pass.

## GroundCover breakthrough (rebuild30-35, progress/47-54)
Root cause of zero GroundCover: 0.41 expects per-type `Types` elements,
not the flat per-type arrays in the docs example. With `Types`, cards
render (progress/50, black rectangles). Alpha cutout needs the separate
opacityMap (base-color alpha is dropped by the cooker) plus a sparse
atlas: alpha coverage per quadrant now 0.26-0.42, was 0.98. Road
footprint terrain painted urban within 7 m of centerline so no cards
spawn on asphalt. Rebuild35: radius 90, dissolve 75, grid 15,
maxElements 600k, tufts 0.4-1.0 m, shrubs 1.2-2.4 m (progress/54).
Side-ground pixel stats vs West Coast reference (mean RGB 113,113,110;
lum sigma 60; dark<60 18%; bright>150 27%): ours lum sigma 58 (was 49),
dark 13.7% (was 8.7%), but mean RGB 141,135,121 and bright 53% – ground
still far too pale between cards. Next: darken terrain macro/detail
lightening and edge strip, straw/red-brown palette from user photos.

## Critique round 4 (progress/57, 2026-12-20)
5.0/10 vs vanilla West Coast, 4.0/10 vs real GMR — unchanged from round 3.
Species variety + GroundCover density gained; terrain-darkening overshoot
(near-black ash ground) gave it back. Ranked: (1) terrain overshoot —
mid-value brown-olive, macro patchiness, litter under shrubs; (2) straw
broom/haystack tufts dominate foreground — demote dry tufts to understory,
more dark shrub mass + clumping; (3) park oaks; (4) tan shoulder frame +
crisp paint + cobble slab; (5) asphalt too clean — transverse cracks;
(6) far hills smooth/pale, sky washed; (7) props regular, guardrail/
chevron still unverified; (8) flat lighting, black-blob shadows.
Diagnosis r38-41: tinted mid-value macro multiplies base color and squares
the darkness; macro must stay near-white with a tint. Cooked terrain cache
repacks on change (log-verified); texture filename versioning (tv) kept.

## External review (2026-12-20, via user)
Live Pages doc stale (through rebuild23/progress41); judged that frame
4.5 vanilla / 3.5 real. Verified code findings: eoffs[::-1] axis bug
line 950 (stations reversed, not lateral columns); baked tan shoulder
in asphalt_texture; GC tuft/shrub weight inversion + dead code +
white-noise alpha; default ScatterSky, startTime 0.30; veg bald
buffer abs(off)<7.5; oaks ungated by concavity; corridor ortho
stretch; cobble wall cap UV constant + smooth normals; prop spacing
rhythm; make_review SHOTS stale. Adopted as pass order.

## External review round 2 (2026-12-20)
GC billboardUVs top-left origin: tuft/shrub quadrants vertically
swapped (giant straw brooms = tuft atlas in 1.2-2.4m shrub slots;
tiny black blobs = shrub atlas in tuft slots). Macro achromatic
near-white. Species leaf sigma 34 -> 14. Remove baked shoulder.
Review CSS max-width match embed width. Rating 4.5 vanilla / 4.0 real.
Rebuild47 verified progress/66: encroachment works, brush at white
line; ScatterSky darker; terrain still yellow-green patches.

## Critique round 5 (rebuild50/progress69)
5.0 vanilla / 4.0 real, unchanged. Coverage+value structure, not hue:
bare yellow felt foreground, GC under-populated, foliage black
confetti, far hills bald/pale, asphalt pale/clean, props loaves,
park oaks persist. Next: GC density/size/shadow, fog, species scale.
