# BeamNG GMR — build plan (2026-12-19)

Target: Showdown's Assetto Corsa GMR v0.1 equivalent in BeamNG.drive —
Glendora Mountain Road + Glendora Ridge Road, 42 km, lidar road surface,
surveyed signs/guardrails/walls, dense vegetation, night city lights.
Built from public data only; no Showdown/SimTraxx assets.

## Verified inputs (probed 2026-12-19)
- OSM centerlines: GMR main way 22.44 km, Glendora Ridge Road 19.14 km
  (Showdown: 22.5 / 19.0 km timed/full). Bbox extent 17.5 x 10.5 km;
  with margin 20.5 x 13.4 km. Data: data/osm_gmr.json, gmr_preview.png.
- USGS 3DEP ImageServer serves 1 m float32 DEM tiles for this area
  (junction tile: 835-1084 m, median adjacent-pixel |dz| 0.44 m at 1 m —
  real lidar detail, not upsampled 10 m). Also verified at foothills,
  East Fork, Mt Baldy end. Source lidar: CA_LosAngeles_B23, flown
  winter 2023-24, 0.35 m NPS, classified LAS, 0.5 m bare-earth DEM —
  same 2023 lidar Showdown cites. Public domain.
- USGS orthoimagery serves at 0.5 m/px request (soft; macro texture
  grade, not near-road detail). NAIP endpoint refused connection;
  retry / use staged NAIP or LA County ortho for corridor texture.

## Why not terrain-only
BeamNG terrain maxes at 4096x4096 samples. Covering 20.5 km means
squareSize ~5 m: a ~7 m road is 1-2 samples wide, hairpins and bumps
are destroyed. So, like Johnson Valley's DAE terrain chunks:
- Far terrain: 4096 heightmap, squareSize 5 m, aerial macro texture,
  detail materials (grass/rock/dirt) by slope. Collision = backdrop.
- Corridor mesh: ~400 m wide strip along both roads, triangulated
  from 1 m DEM with adaptive decimation (dense near road, sparse at
  edges), split into ~1 km DAE chunks for culling/LOD, textured with
  ortho tiles + detail blend. This carries rock faces and pull-offs.
- Road ribbon mesh: separate DAE, stations every ~2 m, cross-section
  sampled across width from lidar DEM (camber + bumps, smoothed to
  BeamNG collision tolerance), width from imagery/lidar intensity,
  procedural asphalt (cracks, patching, edge/center lines where the
  real road has them — Ridge Road mostly has no centerline).
  DecalRoad overlay for AI/nav + time-trial waypoints.

## Fidelity items, honestly graded
- Geometry/bumps: matchable. Same lidar, mesh road at 2 m stations.
  BeamNG tire model will feel sharp mesh more than AC; bump amplitude
  may need scaling <100% to avoid spiky collision. Tune by driving.
- Vegetation: lidar vegetation returns -> Forest items at real
  positions/heights, species from height + imagery color, using
  stock BeamNG chaparral/oak/pine shapes (Italy/Johnson Valley/West
  Coast). 450k AC items is not the target; BeamNG forest impostors
  should handle 150-300k, perf must be tested on the user's PC.
  No GrassFX equivalent; GroundCover for golden grass, sparser.
- Signs/guardrails/cobble walls/power poles: no public survey.
  Guardrail/wall runs detected from imagery + lidar intensity,
  extruded as ribbon meshes (stone texture for the ~6 km of cobble
  wall on the frontside); signs procedural from curvature (chevrons,
  advisory speeds) + OSM, real MUTCD art generated. This is the
  least automatable part and where "same fidelity" costs manual QA
  against Street View / dashcam reference.
- City lights: emissive point/quad field from OSM building/road data
  on the valley floor + far-terrain night texture. BeamNG has no CSP
  far-plane issue; draw distance is the limit instead.
- Layouts: spawn points + time trials mirroring Showdown's nine
  (full both ways, frontside/backside/ridge both ways, free roam).

## Phases
1. Proof slice: Frontside (foothills->junction, ~6.2 km timed in AC
   terms; ~10 km OSM) through the full pipeline, packaged as a mod
   zip. User installs, drives, reports load errors/perf/bump feel.
   This de-risks format, asset references, and collision tuning
   before generating 42 km of everything.
2. Full extent v0.1: both roads, corridor+far terrain, vegetation,
   spawns/time trials. Rough edges expected, like Showdown's beta.
3. Fidelity passes: guardrails/walls/signs QA, vegetation species,
   night lights, performance LOD tuning.

## Blockers / needs from user
- No BeamNG install in this VM: cannot load-test. Each build needs a
  test drive on the user's PC (BeamNG version + GPU/RAM matter for
  vegetation density targets).
- Stock asset shapes must be referenced/copied from the user's game
  install (version-specific paths; 0.39+ moved tree materials).
  Either the user zips the relevant art folders, or builds reference
  vanilla paths and we fix breakage from test reports.
- Personal use vs publishing: publishing needs original textures/
  shapes only (no copied vanilla assets in the zip) and OSM/USGS
  attribution. Personal build can copy vanilla assets freely.
- Existing alternative: SimTraxx lists GMR+ laser-scanned as WIP/
  early-access for AC with BeamNG updates promised; no BeamNG GMR
  release found 2026-12-19. If they ship, that may beat building.

## Effort estimate
Pipeline + proof slice: days of agent compute/iteration, gated on
user test drives. Full 42 km v0.1: ~1-2 weeks of iteration.
Showdown-grade dressing QA: open-ended; that part is survey labor,
not compute.
