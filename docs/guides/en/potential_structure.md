# Continuation worms and source-depth robustness

[English](../en/potential_structure.md) · [Español](../es/potential_structure.md) · [Português](../pt/potential_structure.md)

## Download the data and start

To reproduce the **field figures**, download **bushveld-gravity.csv.xz** from the [Bushveld release](https://github.com/fatiando-data/bushveld-gravity/releases/tag/v1) and **britain-magnetic.csv.xz** from the [Britain release](https://github.com/fatiando-data/britain-magnetic/releases/tag/v1). Keep both archives compressed together. Run [validate_potential_structure.py](../../../scripts/validate_potential_structure.py) with **--cache** pointing to that folder, **--output** pointing to a new folder and **--mirage-wheel** pointing to the MIRAGE 1.4.1 wheel. The interactive exercises below use the included synthetic files.

## Purpose and scientific limits

Connect existing GRAV/MAG multiscale edges from MIRAGE 1.4.1 inside TerraWorkbench. Continuation height is a positive-up processing coordinate, never source depth. Euler, Werner and SPI estimates depend on geometry, derivatives and hypotheses; even stable groups are not observations of basement. An equation-fit error omits correlated derivative errors and model inadequacy.

Euler uses the scaled design SVD condition number; Werner uses its scaled linear fit condition. SPI is a local wavenumber method and has no equivalent design condition number. Rejection counters for Euler/Werner describe windows. SPI reports samples, segments and peaks separately: adding those counters does not produce a rejected-window count.

## QGIS workflow

1. Use a projected metre CRS with an explicitly known datum and zone. Run MIRAGE worming with all intended continuation heights. Preserve the original 2D GeoPackage. This feature does not modify MIRAGE or infer its missing levels.
2. Open Processing → TerraWorkbench → Potential structure → Connect GRAV/MAG continuation worms. Select the lineaments layer and height field. Declare ALL heights, including empty levels, and the height reference frame. Heights must be nonnegative metres relative to the same observation plane. An optional 0/1 support field excludes unsupported lines; NULL is rejected. Split lines at NoData before connecting. The existing MIRAGE FFT extractor requires complete finite input; this connector never fills missing raster cells.
3. Set distance, sampling step, reciprocal overlap and direction limits. Illustrative defaults: distance 100 m, step 25 m, overlap 0.5, angle 30 degrees. These are engineering controls, not geological calibration. Choose distance relative to cell size and positional uncertainty; step must be at most half that distance. Check sensitivity by halving/doubling distance and changing overlap/angle. Curved or isotropic lines can have an unreliable global principal direction.
4. The output GeoPackage has lines, candidates and audit layers. Source provider feature IDs plus multipart indices identify nodes; selected MIRAGE attributes survive. Every passing adjacent-level pair retains overlap, median distance, angle, accepted and ambiguous flags. Reciprocal overlap is the smaller fraction of regularly sampled line positions within distance of the other polyline. Direction compares undirected principal axes. Multiple candidates at either endpoint are ambiguous; none are forced. Crossing centroid connectors are also ambiguous. Connectors describe association of whole lines, not vertex-matched geological surfaces.
5. Persistence counts distinct levels connected only by unique accepted links and reports their height span. Unsupported and explicitly empty levels block links. No extrapolation beyond declared levels occurs. Load lines/candidates into QGIS 3D using absolute geometry Z: that Z remains continuation height relative to the declared frame. Do not drape it onto terrain or interpret it as absolute elevation without the appropriate reference offset. Core/Desktop also export 3D GeoJSON with CRS/frame metadata; projected GeoJSON is an explicit local interchange, not RFC 7946 geographic GeoJSON.

For source depth, open the existing Euler, Werner or SPI Processing algorithm. Keep its quality thresholds, then provide Robustness runs as JSON overrides. For Euler, for example:

    [{"window_size":9,"structural_index":1},{"window_size":15,"structural_index":1}]

Werner permits window size, stride and background degree. SPI permits source model, edge exclusion, peak distance/prominence, amplitude threshold, direction and FFT padding; it does not have a moving fit window. Padding sensitivity recomputes derivatives and cannot be requested with externally supplied derivative grids. Euler also permits FFT padding; Werner permits direction. Unlisted controls and duplicate effective runs are rejected. At least two runs are required.

Set grouping XY/Z tolerances and minimum supporting runs explicitly. Grouping uses deterministic greedy complete linkage: every pair in a group must satisfy both distances, avoiding chains of distant solutions. Different Euler structural indices, Werner background degrees, SPI source models and profile directions stay separate. If a solution could join several groups, all alternative groups are flagged ambiguous and cannot be stable. Groups are a reproducible partition, not a unique geological clustering.

Output points retain every individual solution, run ID, group ID, support count, run fraction and stable flag. SUMMARY retains all run recipes, accepted/rejected counters, accepted-solution condition summaries and group members. Per-feature provenance retains run metadata; solution_id and group_id reconstruct membership. Coverage counts distinct supporting runs over all compatible runs, including runs with no accepted solutions. Repeated windows cannot inflate the run count. A stable flag means the requested minimum runs passed within the tolerances; inspect run fraction too. Depth and position spreads are descriptive, not confidence intervals. Export SUMMARY for a zero-solution run because an empty point layer cannot carry per-feature metadata.

## Core and Desktop

Public aliases are terraworkbench_core.api.connect_worms and robust_depth_grid. The existing interpret_grid facade accepts robustness_runs, horizontal_tolerance, vertical_tolerance and minimum_runs; without robustness_runs, its original results remain unchanged. The operation registry exposes structure.connect_worms and depth.interpret_grid. Worm connections require the coordinates extra (pyproj). Direct array depth calls assume all coordinates and heights use the same length unit.

Desktop: Depth & 3D Inversion → Potential structure and robustness. Worm input is a JSON list of records with id, height and coordinates, or an object with a lines list. Supply CRS, frame, GRAV/MAG and tolerances as explicit JSON controls. Depth input is a projected metre GeoTIFF; supply observation elevation and robustness_runs. The dedicated panel runs in a cancellable task, displays candidate/group diagnostics and exports the complete review without overwriting existing files. It does not use or modify the inversion viewer. Load 3D worm exports in an external compatible scene; this panel has no interactive 3D renderer.

## Desktop walkthrough: accepted, ambiguous and empty levels

1. Open **Depth & 3D Inversion → Potential structure and robustness**. Choose **Continuation worms** and open [walkthrough-lines.json](../assets/potential_structure/walkthrough-lines.json), five synthetic lines in EPSG:32718.
2. Replace the explicit controls with the JSON below and run. The 0 and 100 m levels are adjacent in this first recipe. A0 → A100 is accepted at 2 m separation. B0 → B100a and B0 → B100b both pass with full overlap at 2 and 4 m. Both are ambiguous because they share B0.

   ~~~json
   {"crs":"EPSG:32718","height_frame":"relative_observation_plane","field_kind":"MAG","distance_tolerance":10,"sampling_step":2,"minimum_overlap":0.5,"maximum_angle":30,"continuation_heights":[0,100]}
   ~~~

   ![Three candidates in the Desktop review, with one accepted and two ambiguous](../assets/potential_structure/walkthrough-links-en.png)

3. Use **Export complete review** and save as links.geojson. In lines, A0 and A100 have persistence_levels = 2 and height_span = 100 m. The B lines each have persistence_levels = 1.
4. Keep the same file and tolerances. Change continuation_heights to [0,50,100] and run again. There are no lines at 50 m. The table becomes empty, tested_pairs drops from 6 to 0, and every line now has persistence_levels = 1. Export to empty.geojson to compare both recipes and line records.

   ![Empty candidate table with the declared 50 m level](../assets/potential_structure/walkthrough-empty-en.png)

### Open a MIRAGE GeoPackage directly

With the Desktop physics extra installed, select the original .gpkg in **Continuation worms**. The reader uses the lineaments layer, its projected metre CRS and its height field. Remove crs from the controls to use the layer CRS, or enter a matching CRS as a check. Keep the full list of levels from MIRAGE, including empty levels, and declare the reference frame. Exported line IDs use the provider feature ID followed by a colon and the zero-based part index. The review retains each part's XY, the feature attributes and the original layer CRS WKT. The optional MIRAGE worms point layer is for vertices. The JSON input above remains available and takes an explicit CRS.

## Desktop walkthrough: Werner groups and original solutions

1. Choose **Werner** and open [walkthrough-werner.tif](../assets/potential_structure/walkthrough-werner.tif). The three parallel synthetic profiles sample the same ideal thin-sheet response at 10 m intervals. Paste the following controls and run.

   ~~~json
   {"elevation":0,"stride":10,"horizontal_tolerance":1,"vertical_tolerance":1,"minimum_runs":2,"robustness_runs":[{"window_size":21},{"window_size":31}]}
   ~~~

2. In the table, group 0 has two supporting runs out of two, a run fraction of 1 and a median depth of 125 m. Save the complete review as depth.json.

   ![Werner group table in the Desktop review](../assets/potential_structure/walkthrough-depth-en.png)

3. Compare the 17 original solutions in group 0 using the code below. The group refers to individual solution IDs in members. Each individual retains its run ID, window start and original fit diagnostics. For example, compare 0:0 (21 samples) with 1:0 (31 samples) and then compare all member depths with the group median. They recover 125 m to the displayed precision even though the original windows and fit conditions differ. The group depth span of about 8.4 × 10⁻⁸ m reflects numerical spread on these ideal data.

~~~python
import json
from pathlib import Path

review = json.loads(Path("depth.json").read_text(encoding="utf-8"))
group = next(g for g in review["groups"] if g["group_id"] == 0)
print(group["depth_median"], group["depth_span"], group["run_ids"])
for row in review["individuals"]:
    if row["solution_id"] in group["members"]:
        fit = row["solution"]
        print(row["solution_id"], fit["samples"], fit["window_start"],
              fit["depth"], fit["condition"])
~~~

The Desktop io extra provides GeoTIFF and CRS support. To regenerate both inputs and all nine captures, run **python scripts/check_potential_structure_walkthrough.py OUTPUT** with QT_QPA_PLATFORM=offscreen and a new output directory.

## Reproducible validation

tests/test_potential_structure.py uses independent analytic dipole, thin-sheet and wavenumber sources, missing support, ambiguity, input-order invariance and noise. tests/qgis_potential_structure_smoke.py executes the extracted ZIP through QGIS Processing and checks GeoPackage Z and audit records with MIRAGE 1.4.1. tests/desktop_potential_structure_smoke.py exercises installed Qt tasks and exports in EN/ES/PT. scripts/validate_potential_structure.py reuses cached Bushveld gravity and Britain magnetic data, verifies the registered source hash and records projection/interpolation choices. The Bushveld horizontal datum is unspecified: WGS84 is an explicit teaching assumption. Public irregular observations are linearly gridded without height equalization; their depth outputs validate software flow only. They do not validate geological depths or a common observation plane. Synthetic recovery provides the numerical accuracy checks.

Primary background: [Reid et al. (1990), Euler deconvolution](https://www.reid-geophys.co.uk/wp-content/uploads/2017/11/Reid-et-al-1990.pdf), [Boschetti et al., wavelet-based multiscale analysis](https://www.per.marine.csiro.au/staff/Fabio.Boschetti/papers/Wavelet%20based%20inversion%20of%20gravity%20data.pdf), [Fatiando gravity processing tutorial](https://www.fatiando.org/tutorials/notebooks/gravity-processing.html). The conservative connection and grouping policies described here are TerraWorkbench implementation choices.

## Captures and data attribution

The layers receive native 2D and absolute-Z 3D renderers. Accepted links are green; ambiguous candidates are orange. Native renderer setup and geometry export were checked offscreen; an interactive GPU scene was not tested.

![QGIS connection controls](../assets/potential_structure/qgis-en.png)

![Installed Desktop robustness review](../assets/potential_structure/desktop-en.png)

![Public GRAV continuation diagnostic](../assets/potential_structure/GRAV-worms-3d.png)

![Public MAG continuation diagnostic](../assets/potential_structure/MAG-worms-3d.png)

Derived illustrations use [Bushveld gravity](https://github.com/fatiando-data/bushveld-gravity) by Santiago R. Soler and Leonardo Uieda, CC BY 4.0, original NOAA/ETOPO1 public-domain data; and [Britain magnetic data](https://github.com/fatiando-data/britain-magnetic), Fatiando a Terra, CC BY 4.0, containing British Geological Survey materials © UKRI 2021 under the Open Government Licence. The Britain compilation explicitly converts the datum to WGS84. These figures add cropping, projection, linear interpolation, continuation and conservative linking. They are processing examples and have no independently verified geological source depths.

[Troubleshooting · The FFT produces a false edge and ringing](troubleshooting.md#the-fft-produces-a-false-edge-and-ringing)
