# BeamNG map quality research (2026-12-19)

## Reference maps

- **Mt Nebo – Mt Glorious v2.0** (real Queensland mountain road, closest analogue to GMR):
  ~1.8M individually placed trees/plants, >1M GroundCover elements with far layer to 240 m,
  terrain blending "following their own texture (tufts, clods, stones), the way BeamNG's own
  maps do it, so the 4 m terrain grid no longer shows", half-buried stones, shipped custom
  imposters (0.40 drew black rectangles otherwise), full-detail LOD ~2x farther with an extra
  intermediate LOD, road mesh 21,000 cross-sections spaced by curvature (0.4 m in hairpins),
  gravel shoulders falling away with table drains, reflective signs/cat's eyes, 386 MB.
  https://www.beamng.com/resources/mt-nebo-%E2%80%93-mt-glorious.40254/update?update=75152
- **Pikes Peak – LIDAR Edition**: USGS 1 m lidar near road + 10 m DEM far + low-poly surround
  mesh; mesh roads (not decal) for banking/contours; Street View survey for guardrails, boulders,
  logs, signs, drainage; ~90% vanilla assets; ground-cover rocks/boulders tuned by size/spacing.
  https://www.beamng.com/resources/pikes-peak-lidar-edition.4986/
- **Polish Roads 3.3**: 2.1 GB, custom assets, remastered terrain materials + ground cover,
  PBR textures, better LODs/collisions; quality = asset count + iteration years.
- **Caldera Bay / American Road / Autobahn 57k**: dev-quality bar in community lists is detail
  density + diversity, not terrain resolution.
- **Official maps**: Italy 4.1x4.1 km (1.6 GB zip), West Coast USA 2.05 km (3.1 GB),
  Johnson Valley 3.1 km. Small extents, enormous asset budgets. Our slice is 8.2x8.2 km at 80 MB.
- **BeamNG.Earth**: procedural real-world; land-cover ground materials + 3D grass/bushes,
  canopy-height-model trees, stock tree clumps for far forest, ortho shadow/seam removal and
  color grading. https://github.com/TecnaGamer/BeamNG.Earth/blob/main/README.md

## Techniques that matter, ranked by visual payoff for GMR

1. **GroundCover system** (we use none): runtime cells around camera, billboard atlas or
   instanced shapes, filtered by terrain layer/elevation/slope, clumping, wind, dissolve radius.
   This is the grass/undergrowth layer every good map has; Mt Nebo runs >1M elements, far layer
   240 m. Docs: https://documentation.beamng.com/modding/levels/level_classes/groundcover/
   Caveat: places on TerrainBlock only — our corridor mesh sits above terrain near road, so
   ground cover would spawn on terrain under corridor (hidden) unless terrain is raised to match
   corridor near road, or corridor removed and terrain carries near-road ground.
2. **Terrain material blending**: vanilla look comes from base+macro+detail PBR terrain materials
   where layer transitions follow texture detail (height-based blending), hiding the terrain
   grid. We ship flat normal/roughness/AO/height and macro strength 0 — i.e. none of this.
   Real normal + height maps per layer and non-zero macro are the fix.
3. **Vegetation volume**: good maps use modeled trees/bushes (trunk + multiple foliage shells,
   vertex-color wind, custom imposters shipped, intermediate LODs), placed in canopy/understory/
   clutter layers with slope/altitude rules, counts in the millions for a full map.
   Docs: https://documentation.beamng.com/modding/levels/level_classes/vegetation/ (section4)
4. **Road edge treatment**: edge-blending decal layers (asphalt→dirt/grass), shoulders that fall
   away, table drains/ditches, curbs/rock walls modeled into road mesh. Hard ribbon edge is a
   giveaway. Docs: https://documentation.beamng.com/world_editor/tools/road_architect/road_editing/
5. **Road mesh density by curvature**: cross-sections down to 0.4 m in hairpins, camber eased,
   kink metrics checked. We use uniform 3 m stations.
6. **Survey-grade props**: signs (reflective sheeting material), guide posts, cat's eyes,
   guardrail with correct heights, boulders/logs/drainage from Street View. Count matters:
   Mt Nebo 1,021 signs.
7. **Atmosphere**: fog/mist tuned to time of day, night lighting, reflective materials.
   Flat midday + stock sky reads as "mod".
8. **Asset budget honesty**: top maps are 386 MB–2.1 GB with years of iteration; vanilla maps
   0.5–3.1 GB for 2–4 km extents. An 80 MB procedural slice will not match them; the wins above
   are the cheapest large steps.

## What we do now vs. that bar

- Terrain: 4096 @ 2 m, 4 procedural layers, flat PBR maps, macro off, detail 0.35 noise.
- Corridor ortho mesh ±320 m (unique to us; good maps instead paint terrain + ground cover).
- Vegetation: 78k crossed-card items, 3 species, no GroundCover, no wind, auto imposters.
- Road: uniform 3 m ribbon, painted lines in texture, hard shoulder edge, no drains/curbs.
- Props: detected guardrail 3.2 km, 43 chevrons, no posts/reflectors/signs survey.
- Atmosphere: stock sky, fixed 0.36 time, fog 0.00035.

## Recommended order for GMR

1. GroundCover grass/shrub/rock layers + raise terrain to corridor height near road (or drop
   corridor inside ~40 m) so cover sits on visible ground.
2. Real terrain PBR: procedural normal/height per layer, macro variation on, height-blend feel
   via stronger detail + closer layer colors.
3. Bush/tree geometry upgrade: multi-shell foliage, darker albedo, shipped imposters, LODs.
4. Road edge blending decals + shoulder falloff + drains; curvature-spaced stations.
5. Props pass: guide posts, reflectors, sign survey, cobble walls, boulders.
6. Atmosphere: fog/time tuning, night lights later.
