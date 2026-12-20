# Procedural landscape research – Mediterranean / chaparral mountain road (GMR)

Date: 2026-12-19. Scope: dry California chaparral + oak woodland + golden annual
grass + rock cuts (San Gabriel Mountains), plus valley-floor/agricultural
techniques where relevant. Target: Python builder, BeamNG.drive, 8.2 km terrain
from USGS lidar DEM + ortho + OSM, GroundCover billboards, vanilla forest
instances, PBR terrain layers. Current flaws addressed: bare felt ground,
invisible GroundCover, isolated park trees, smooth washed hills, tan shoulder
frame.

## TL;DR – the five highest-leverage changes

1. **Treat vegetation as cover fraction, not instance count.** Mature cismontane
   mixed chaparral is >80% absolute shrub cover, canopy 1–4 m; poor/transmontane
   sites 30–60%, 0.5–3 m. Shrub density measured ~1.0 shrubs/m² in mature
   southern California chaparral. If the ground reads bare, cover is an order of
   magnitude low regardless of instance totals elsewhere.
2. **Use the lidar canopy, not just the DEM.** DSM−DTM (canopy height model,
   CHM) at 0.5–1 m: <0.3 m ground/grass, 0.3–2.5 m shrubs, >2.5 m trees. Place
   tree instances at CHM local maxima, shrub density proportional to CHM shrub
   fraction. This is the single biggest realism jump available and the data is
   already public-domain USGS.
3. **Density fields (ecotopes), not uniform scatter.** Every layer gets a
   suitability field = f(slope, aspect, elevation, curvature/concavity, flow
   accumulation/TWI, ortho greenness, distance-to-road, noise patches), then
   Poisson/blue-noise thinning with species footprint radius. Horizon Zero Dawn's
   system is exactly this: painted density maps + ecotope rule sets responding
   to slope/height/moisture, ~1 m placement maps, 2 m variance maps.
4. **Bake terrain analysis into textures.** Slope, curvature, flow/wetness,
   concavity AO, and ortho-derived color variation as macro maps (whole-map,
   4096² = 2 m/px) multiplied over tiled detail. Gaea/World Creator workflows
   are mask factories: flow, deposits, wear, curvature, slope drive both
   texturing and scatter. Reimplement the masks in numpy; skip the tools.
5. **Road corridor as its own ecotope.** Cut slope (steep, rocky, sparse,
   talus at base), fill slope (grass/shrub encroachment), ditch line (dark,
   moist, denser), shoulder breakup with dirt tongues. The tan frame dies when
   shoulder color/width/alpha vary by station and vegetation crosses the edge.

---

## 1. Chaparral / oak / grassland structure – numbers to hit

### Mixed chaparral (the dominant GMR hillside)
- Mature cismontane: **>80% shrub cover**, canopy **1–4 m** (occasionally 6 m),
  nearly impenetrable thicket. Poor soils / transmontane / south aspects:
  **30–60% cover**, 0.5–3 m. (CA Wildlife Habitat Relationships, Mixed
  Chaparral.)
- Stand density: **~1.01 shrubs/m²** pre-burn in 54-yr southern CA chaparral
  (chamise 0.42/m², ceanothus 0.40/m²). Manzanita sprouts ~0.2/m².
- San Dimas Experimental Forest (San Gabriels): shrubs+subshrubs **114% cover**
  (overlap) in native chaparral watersheds; grass only **6–8%** under mature
  chaparral. Translation: under shrub canopy there is litter/shadow, not lawn.
- Post-fire trajectory: herbs yr 1–3; shrubs not touching yr 3–15; canopies
  overlap yr 10–30+. For a mature look, crowns must touch/overlap – spacing
  ≤ crown diameter.
- Species by aspect: scrub oak / ceanothus / manzanita / toyon / mountain
  mahogany on north/east (mesic); chamise + black sage + buckwheat (soft
  chaparral, grayer, lower, more open) on south/west (xeric). Coast live oak
  in ravines/washes, not on open slopes.
- Implementation targets (near road, 0–60 m):
  - Shrub instances (0.8–2.5 m crowns): **0.25–0.6 /m²** effective after
    overlap (visual cover 60–85%). With 1.5 m crown (1.77 m²), Poisson cover
    c = 1−exp(−λA): λ=0.5/m² → 59%; λ=0.9 → 80%. Use λ≈0.7–1.0/m² in
    chaparral ecotope, 0.25–0.45 on xeric south aspects.
  - Crown height 1–3 m, width 1–3 m, dark desaturated olive (value well below
    terrain), strong per-instance hue jitter toward gray-green (sage) and
    russet (buckwheat flower / dry chamise).
  - Gaps are not bare: litter/dirt/rock texture + dry tufts in gaps.

### Coastal sage scrub (foothills, lower GMR)
- Shrubs **0.5–1.5 m**, open, walk-through; cover commonly **30–60%**, rarely
  100%; interspaces grass/forbs. North aspects: taller (1.34 m) and ~1.8×
  aerial cover per shrub vs south (0.59 vs 1.04 m²/shrub for CA sagebrush).
- Target: λ≈0.15–0.35/m², gray-green palette, grass tufts filling interspace.

### Oak woodland / savanna (valley floor, drainages)
- Managed savanna/dehesa: **30–60 oaks/ha** (0.003–0.006/m²), spacing 8–15 m,
  canopy cover **40–60%**; dry end <10/ha. Dense coast live oak stands:
  100–700 trees/acre (250–1750/ha), spacing 2–6 m – that's closed woodland,
  only in ravines.
- GMR use: oaks clustered in drainages/concavities/north aspects at savanna
  density locally, near-zero on open chaparral slopes. Isolated evenly-spaced
  oaks = park; fix is clustering (parent–offspring point process) + understorey
  ring + litter disc, not just fewer oaks.
- Under oak canopy: grass cover stays high (~96% soil grass-covered at 40%
  canopy) – golden tufts under oaks, dark litter only at trunk.

### Annual grassland (golden)
- Herbaceous cover can approach 100% in season; dry summer = straw thatch,
  height 0.2–0.6 m (flowering 0.5–1 m). In chaparral matrix only 6–21%
  herbaceous cover; in grassland patches ~26%+ measured horizontal cover with
  thatch between.
- Target tufts: **2–8 tufts/m²** near camera (GroundCover), 0.3–0.8 m tall,
  straw (bright, ~150,130,85) mixed with olive; this is the West Coast carpet.
  Bare soil visible <10–20% in grass ecotope, mostly as dirt patches 0.5–3 m.

### Rock / talus
- Slope >~35–40°: rock dominant; 25–35°: shrub/rock mix; talus angle of
  repose 25–48° (use ~32–36° for San Gabriel granitic/metamorphic debris).
- Rockfall at cut bases: size distribution power-law, many 0.1–0.4 m, few
  0.8–1.5 m; embed 30–50%; cluster at concavities/drainage crossings, not
  uniform along road.

## 2. Vegetation placement system (Python-implementable)

### 2.1 Suitability fields (compute once at 2 m, sample bilinear)
For each ecotope e (chaparral-mesic, chaparral-xeric, sage scrub, grassland,
oak drainage, pine high/north, rock/talus, riparian, urban/ag):
```
S_e = w_slope * w_aspect * w_elev * w_curv * w_wet * w_ortho * w_road * patch
```
- slope: smoothstep bands. Shrubs full ≤30°, taper 30–45°, ~0 >50°. Trees
  ≤25–35°. Grass ≤35°. Rock inverse.
- aspect: northness = cos(aspect) (or −cos for south). Mesic ecotopes
  ×(0.55+0.45·northness01); xeric inverse. This one term creates the classic
  green-north / golden-south San Gabriel look. Aspect effect on cover is
  ~1.5–2×, so weights should span that range, not ±10%.
- elevation: Gaussian/logistic bands (sage <700 m, chaparral 300–1400 m,
  pine >900 m north, etc. – tune to slice 357–1050 m).
- curvature/concavity: Laplacian of DEM smoothed σ=3–8 m. Concave (drainages)
  → moisture +, oak/riparian/denser shrub; convex (ridges/spurs) → xeric,
  rock, sparse. Also drives AO darkening (below).
- wetness: D8 flow accumulation on filled DEM (numpy/scipy, 4096² feasible
  with priority-flood + topological order, or approximate with
  concavity × upslope-area proxy). TWI = ln(a / tan slope). Use log-scaled,
  clipped. Drainage lines get oak/sycamore/willow + dark ground; road ditch
  gets its own wetness boost.
- ortho: greenness (ExG = 2G−R−B) and brightness, smoothed σ=2–5 m, as prior
  – but ortho shadows bake in; use as multiplier 0.6–1.4, not gate.
- CHM (if fetched): shrub fraction and tree maxima override ortho where
  available (see §3).
- patch noise: fBm value noise at 12 m, 35 m, 90 m scales, domain-warped.
  Multiply, then power curve (S^1.5) to create real gaps and dense cores.
  Ecotone width: blend ecotopes over 5–20 m (softmax over S_e with
  temperature), never hard class boundaries.
- road distance: clearance <4.5 m zero (except encroachment tufts),
  4.5–8 m disturbed/grass/rockfall, full beyond; cut/fill sign from
  (terrain − road) elevation difference.

### 2.2 Point processes per layer (large → small)
Order: trees → large shrubs → small shrubs/subshrubs → tufts (GroundCover) →
rocks/debris. Each layer respects previous footprints where ecology says so
(no tufts needed under closed shrub; grass yes under oak).
- **Blue-noise / Poisson-disk** with variable radius r(x)=r0/sqrt(S(x)):
  Bridson with spatial hash, or jittered-grid + dart throwing with KD-tree
  (scipy cKDTree query_pairs). Variable radius is key: dense cores touching,
  gaps empty. Fixed-radius Poisson reads as orchard.
- **Cluster process for oaks/shrubs**: Thomas process – parents from
  suitability, offspring Gaussian σ=4–12 m (oak groves), σ=2–5 m (shrub
  thickets), mean cluster size 3–10. Chaparral is clonal/thicket-forming;
  clustering + overlap is what makes a continuous mass vs polka dots.
- **Cover-targeted density**: choose λ from target cover via
  λ = −ln(1−c)/A_crown. State c per ecotope in code; assert realized cover
  in build report (rasterize crowns at 1 m, report % per ecotope and within
  60 m of road). This makes "bare felt" a failing test, not a vibe.
- Size/age structure: lognormal scale, σ≈0.35; mix 15% juveniles (0.4×),
  70% mature, 15% large/emergent (1.4×). Uniform scale = plantation.
- Per-instance color jitter: hue ±0.02, value ×0.75–1.15, saturation
  ×0.8–1.2, correlated by patch noise (whole thicket shifts together).
  BeamNG forest items: if per-instance color unsupported, encode via 3–4
  material variants per species and assign by patch.
- Sink/tilt: sink 5–15% of height; tilt toward slope normal ≤30% for shrubs
  on steep ground; footprint fit (sample DEM at crown edge) for rocks.

### 2.3 Distance falloff / LOD budget
- Full density 0–80 m from road; 50% 80–200 m with 1.3× scale; 20%
  200–500 m with 1.8× scale impostor-ish crowns; beyond, terrain texture +
  ortho carry it. Keep instance count ~constant while cover fraction stays
  constant – scale up as density drops (cover-preserving thinning).
- GroundCover radius 60–90 m is the near carpet; forest shrubs must already
  read as mass at 60 m so GC dissolve doesn't reveal felt. Match GC tuft
  color to terrain detail color so dissolve is invisible.

## 3. Lidar canopy – highest-value data upgrade

USGS LA County lidar (already sourced): classified LAS, 0.35 m pulse spacing.
- Build DSM (max return / first return) and DTM (ground) at 0.5–1 m over
  corridor (±300 m of road), CHM = DSM−DTM.
- Classes: CHM <0.3 ground/grass; 0.3–2.5 shrub; >2.5 tree. (Same thresholds
  used in open-data Mediterranean island reconstruction work.)
- Trees: local maxima of CHM (maximum_filter footprint ~ crown size 5–9 m),
  height = CHM value → instance scale; species by elevation/aspect/ortho.
  This puts oaks/pines exactly where real ones are, in drainages, at real
  spacing – kills "park trees" outright.
- Shrubs: density field = shrub-class fraction in 5 m window; sample λ from
  it. Where CHM says closed chaparral, force cover ≥70%.
- Ground truth check: compare realized cover vs CHM cover per 100 m road
  segment; report delta. Also use CHM to mask GC (no tufts under closed
  canopy – litter instead).
- Caveats: winter acquisition (deciduous oaks bare – CHM underestimates),
  powerline returns (filter thin linear high returns near poles), buildings
  in foothills (mask by footprint/ortho).

## 4. Terrain texturing

### 4.1 Layer stack (what top maps do)
1. **Macro color** (whole map, 2 m/px): ortho-derived, shadow-reduced
   (divide by hillshade approx / use ortho only for hue, set value from
   ecotope), plus baked concavity AO and flow darkening. Macro variation at
   30–300 m scale is what stops hills reading as one flat color.
2. **Splat/layer weights** from analysis masks (slope/curvature/wetness/
   ecotope), smooth transitions 2–10 m, height-blended (rock pokes through
   dirt on convexities; dirt/litter collects in concavities).
3. **Detail tiles** 4–16 m repeat for near field: litter, dry grass thatch,
   gravel, fractured rock. Detail must have strong value contrast
   (σ≈25–40/255) or it reads as felt; current detail is too smooth.
4. **Micro normal/roughness** 0.5–2 m: pebbles, twigs, cracks. Normal
   strength high near, fade by 40 m (already done – keep, maybe raise).
- Anti-tiling without custom shaders: two detail scales (e.g. 6 m and 23 m,
  irrational ratio) blended by macro noise; rotate second sample 90° in
  texture space by pre-baking a rotated variant layer. Stochastic/hex tiling
  (Heitz–Neyret) needs shader access BeamNG terrain doesn't expose – bake
  the equivalent into macro variation instead.
- Triplanar matters on rock cuts (slope >45° stretches top-down UVs 1.4–3×).
  If terrain shader lacks it, rock cuts as separate mesh ribbons with
  triplanar-ish world UVs (already have corridor mesh machinery) – assign
  steep near-road faces to mesh, terrain keeps gentle ground.

### 4.2 Baked analysis maps (numpy, from DEM)
- **Concavity AO**: AO ≈ clamp(0.75 + k·laplacian_smoothed) plus horizon
  AO in 8 directions at 5–30 m radius (cheap ray march on 2 m grid,
  corridor only). Darken drainages/gullies 15–35%. This is the "hills have
  structure" fix – smooth washed hills = no AO + no macro contrast.
- **Flow/wetness darkening**: TWI high → darker, greener-brown; flow lines
  → dirt/rock streaks downhill (anisotropic: stretch noise along gradient).
- **Erosion/deposition masks**: droplet hydraulic erosion on a copy of DEM
  (50–200k droplets, corridor) only to generate wear/deposit masks, not to
  change heights (lidar heights are truth). Wear = rock/dirt exposure on
  steep convex; deposit = pale sediment fans at gully mouths, talus aprons.
  Thermal erosion mask: where slope > repose, scree texture + rock scatter.
- **Aspect tint**: north slopes cooler/darker/greener, south warmer/paler –
  bake into macro (in addition to real lighting; double-counting is what
  painters do and it reads correctly).
- **Litter discs**: darken + brown terrain under every tree/shrub instance
  (stamp radial gradient r=crown radius into macro/AO map). Contact shadow
  substitute; also under guardrail/posts/poles. Cheap, huge grounding effect.
- **Road dust/deposition**: pale dust gradient 0–6 m from edge on fill side,
  darker damp line in ditch, gravel spill tongues at pull-offs/curves.

### 4.3 Palette (dry-season midday, linear-ish targets)
- Chaparral canopy: dark olive, value 45–75/255 in texture (lighting lifts).
- Sage scrub: gray-green, value 70–95, low saturation.
- Golden grass thatch: 140–170, warm; green grass patches 80–110 olive.
- Litter/dirt under shrubs: 55–80 brown-gray.
- Rock cut: 95–125 gray-brown, warm strata bands; talus slightly paler.
- Asphalt: pale weathered gray 100–120 (already close).
- Sky/fog: hazy blue-gray; fog color should match distant hill value so
  far terrain melts into atmosphere instead of banding. Aerial perspective:
  distant hills lighter + bluer + lower contrast – fog density tuned so
  1.5 km hills lose ~40% contrast.

## 5. Road corridor integration

- Classify each station/side: cut (terrain above road), fill (below), at-grade.
  - Cut: slope face mesh/terrain steepened to 35–55°, rock texture with
    strata + fracture normal, sparse shrubs in pockets (λ×0.15), talus cone
    strip at base (rocks 0.1–0.6 m, density decaying from face), ditch
    0.3–0.5 m deep at toe, dark damp + tufts.
  - Fill: slope 25–35°, grass/shrub encroachment up to edge, erosion rills
    (dark streaks) every 8–25 m, cobble wall or guardrail where drop >3 m.
  - At-grade: vegetation to 4.5 m, dirt tongues crossing shoulder.
- Shoulder: width varies 0.3–1.2 m by station (noise + curvature: wider on
  outside of curves/pull-offs), color gray-brown not tan, alpha dither edge,
  gravel speckle density higher at curve apexes (tire throw).
- Encroachment: tufts/shrub sprigs overhanging edge line every few metres;
  occasional branch overhang from cut-side shrubs at 2.5–4 m height.
- Props as system: poles with wires (done), signs weathered, guide posts,
  culvert headwalls at drainage crossings (from flow accumulation ∩ road),
  mile markers, reflectors. Culverts especially: they explain the ditch.
- Pull-offs: widened gravel aprons at viewpoint stations (outside curves,
  high points), tire-track darkening, trash/rock scatter minimal.

## 6. GroundCover specifics (BeamNG)

- Docs example: radius 80, dissolve 65, grid 7, maxElements 12000
  (~0.6/m²) for grass – but that's one type on one layer with big cards.
  Vanilla carpet look = small bright tufts + terrain detail agreeing in
  color. Our 280k/75 m (15.8/m²) showing zero cards proves placement
  rejection, not density. Debug checklist from official docs: TerrainBlock
  exists; material valid; layer matches terrain material internalName;
  global density scale ≠ 0. Also verify: billboardUVs aspect, alphaRef vs
  opacity map, shapeFilename empty-string handling, min/maxElevation,
  maxSlope units (degrees), object not colliding with material name.
- Once working: tufts 0.35–0.9 m, prob-weighted straw:olive 2:1 in grass,
  inverse in chaparral gaps; shrub sprigs 0.8–1.6 m dark; clump counts
  4–30, clump radius 1.5–3 m (tufts), sizeExponent ~1.2 (bias small).
  Two GC objects (near tufts radius 60; shrub sprigs radius 100, sparser)
  beats one compromise. Seed differs per object.
- GrassFX (AC) lesson: spawn masked by surface color (green saturation +
  luminance thresholds) with occluding materials for road. BeamNG analog:
  layer filter + terrain color agreement; paint terrain detail so GC
  dissolve zone matches.

## 7. Agricultural / valley-floor techniques (foothills south end)

- Parcels: Voronoi/rectangular subdivision aligned to roads/contours;
  field size 0.5–5 ha foothill plots; each parcel one treatment: orchard
  (grid spacing 5–7 m citrus/avocado, crown 3–5 m, dark green, irrigation
  lines), vineyard rows (2.5–3.5 m row spacing, posts+wires, along contour),
  dry grass pasture (golden, oak savanna 10–30/ha), bare dirt (pale, furrow
  normal stripes 0.75 m), suburban (roofs/driveways from OSM footprints).
- Row crops read via texture anisotropy: furrow stripes in detail normal +
  row-aligned tuft instances only within 80 m; beyond, striped macro.
- Field borders: hedgerow shrubs, dirt tracks (pale lines), fence posts
  3–4 m spacing, irrigation ditches dark/wet. Borders sell agriculture more
  than crops.
- Use OSM landuse + ortho segmentation for real parcel boundaries where
  visible; procedural fill inside.

## 8. Tools – what to steal, what to skip

- **Gaea**: erosion + data maps (flow, deposits, wear, curvature, biome
  supermask from rainfall/temp/moisture/altitude). Steal the mask list;
  implement in numpy. Don't add tool dependency for a lidar-true map.
- **World Creator**: real-time biome/texture rules by height/slope; same
  mask logic, faster iteration. Skip.
- **Houdini**: scatter with density attributes, road cut/fill grading,
  instancing – the reference for corridor grading logic. Reimplement
  grading math in builder.
- **BeamNG.Earth / MapNG**: land-cover materials, canopy-height trees,
  ortho shadow/seam removal + grading, flavour asset sets. Already using
  its tree catalog; adopt shadow-reduced ortho macro + CHM placement.
- **Horizon ecotopes**: density maps ~1 m, variance maps 1–2 m (color
  jitter fields), footprint-aware discretization. Adopt variance fields:
  foliage color variance map sampled per instance.
- **Mt Nebo / Polish Roads / Pikes Peak**: quality = asset count + years +
  GroundCover to 240 m + terrain blending following texture detail +
  curvature-spaced road sections + survey props. Procedural equivalent:
  cover-fraction targets + CHM + masks + corridor system.

## 9. Ranked implementation list for the Python builder

| # | Technique | Effort | Payoff |
|---|-----------|--------|--------|
| 1 | Fix GroundCover placement (debug fields/material/layer); tufts 2–8/m² near, straw/olive | S | Carpet; bare ground gone near road |
| 2 | Cover-fraction targets + build-report assertion per ecotope/road band | S | Makes density measurable |
| 3 | Suitability fields: aspect, curvature, TWI/flow, patch noise, ecotone softmax | M | Hills stop being uniform; N/S contrast |
| 4 | Cluster (Thomas) shrub/oak placement, variable-radius Poisson, lognormal sizes | M | Continuous thicket, no park trees |
| 5 | Litter/contact discs + concavity AO + flow darkening baked into macro | M | Grounding; hill structure |
| 6 | Detail texture contrast ↑, two-scale anti-tiling, height-blended splat | M | Felt → litter/thatch/rock |
| 7 | Corridor cut/fill/ditch/talus/encroachment system, shoulder variation | M | Tan frame dies; road sits in terrain |
| 8 | Lidar CHM tree maxima + shrub density field | M–L | Real vegetation pattern; biggest realism jump |
| 9 | Rock-cut mesh ribbons w/ strata, culverts at drainage crossings | M | Near-field hero detail |
| 10 | Foothill parcels/orchard/vineyard/borders | M | South-end believability |
| 11 | Atmosphere: fog color/density matched to hill value, lower sun, sky | S | Depth, less wash |
| 12 | Variance color fields per instance/patch | S | Breaks clone look |

## Sources

- CA Wildlife Habitat Relationships – Mixed Chaparral (cover >80%, 1–4 m):
  https://nrm.dfg.ca.gov/FileHandler.ashx?DocumentID=67370&inline
- Kummerow et al. 1985, chaparral density 1.01 shrubs/m²:
  https://zenodo.org/records/16195228/files/bhlpart169259.pdf
- San Dimas chaparral cover 114%, grass 6–8%:
  https://www.fs.usda.gov/psw/publications/documents/psw_gtr265/psw_gtr265_019.pdf
- Coastal sage scrub structure/cover:
  https://www.fs.usda.gov/psw/publications/4403/Vegetative.pdf
- Oak savanna/dehesa density 30–60/ha, canopy 40–60%:
  https://www.academia.edu/12566396/Working_Woodlands_Public_Demand_Owner_Management_and_Government_Interaction_in_Conserving_Mediterranean_Ranches_and_Dehesas1
- Coast live oak stand density/spacing:
  https://research.fs.usda.gov/download/treesearch/23267.pdf
- Horizon Zero Dawn GPU procedural placement (ecotopes, density maps):
  https://fr.slideshare.net/slideshow/gpubased-procedural-placement-in-horizon-zero-dawn/72897079
- Procedural scattering rules/Poisson-disk:
  https://hypercho.com/dictionary/games/procedural-scattering
- BeamNG GroundCover docs (fields, debug checklist):
  https://documentation.beamng.com/modding/levels/level_classes/groundcover/
- AC GrassFX spawn masking:
  https://github.com/ac-custom-shaders-patch/acc-extension-config/wiki/Tracks-%E2%80%93-Grass-FX
- Gaea data maps / biome supermask:
  https://80.lv/articles/gaea-early-access-available
- Mask-driven placement workflow (flow/curvature/slope):
  https://www.trinhux.com/articles/open-world-terrain-creation-for-games-film-using-programs-like-gaea
- Lidar CHM classes (<0.3 / 0.3–2.5 / >2.5 m) for Mediterranean vegetation:
  https://github.com/AndreaAcanfora/sanpietro/issues/371
- Hex/stochastic tiling (Heitz–Neyret, Mikkelsen):
  https://raw.githubusercontent.com/mmikk/mmikk.github.io/master/papers3d/mm_hex_compressed.pdf
- MapNG/BeamNG flavour + foliage density:
  https://maptoplay.com/docs/beamng/foliage
