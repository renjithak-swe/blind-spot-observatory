# Observation analysis (Screens 03, 03a, 04, 05): research and proposed plan

**Date:** 2026-12-10 · **Status:** PROPOSED, nothing implemented, awaiting owner approval.
**Brief:** "BSO — Comprehensive Observation Analysis and Blind Spot Intelligence". The text received ends at
"Do not invent a new scientific methodology" (section 1); later sections may be missing.

## 1. What the app can say today, and what it cannot

| Question | State | Source |
|---|---|---|
| Which scenes exist | shown | discovery (Earth Search) |
| Cloud over *this area*, per date | computed, shown only on Screen 04 | `POST /api/v1/coverage` |
| Which parts radar alone saw | computed, shown only on Screen 04 | same |
| Whether two chosen scenes can be subtracted | shown only after NDVI runs, per pair | `processing/compatibility.evaluate` |
| How much area two dates both saw clearly | derivable from the coverage masks, not computed | masks already read |
| NDVI mean, p10/p50/p90, usable share, class areas | in the manifest, mostly hidden | `statistics` in NDVI manifests (`scl_area_m2_in_aoi`) |
| Sun and viewing angles per scene | stored, not shown | snapshot `view:sun_elevation`, `view:incidence_angle`, `view:off_nadir` |
| Which questions no chosen sensor can answer | derivable | capability registry (`observable_properties`) |
| Elevation context | shown | Copernicus DEM |

Seen in the running app (Panamaram and Mananthavady, 2026-12-10):
- Screen 03 "Key Insights" says only how many acquisitions exist and the latest date.
- Screen 03a shows cloudy scenes as plain white pictures with only the scene-wide cloud figure.
- Two tiles of one Sentinel-2 pass appear as two observations on 03a.
- The saved studio is a column of processing panels; its "Key insights" box is fixed text.
- Mockup 03a parts not built: multi-source timeline rows, view-type switch with opacity, area comparison
  rings, difference map in place, right-hand insights column.

## 2. Research

| Topic | What it establishes | Use here |
|---|---|---|
| [HLS V2.0](https://hls.gsfc.nasa.gov/algorithm/) and its user guide | Atmospheric correction, BRDF and bandpass adjustment and a common 30 m grid make Landsat 8/9 and Sentinel-2 comparable; Fmask 4.7 with 150 m dilation; residual band difference under 2% | **Established path to compare the two sensors.** Both products are listed by Planetary Computer for the test area (8 L30, 16 S30 since 1 Nov) |
| [Sen2Cor L2A ATBD 2.10](https://step.esa.int/thirdparties/sen2cor/2.10.0/docs/S2-PDGS-MPC-L2A-ATBD-V2.10.0.pdf) | SCL classes 0–11; the map is an internal aid for atmospheric correction, not a land-cover map | Do not present SCL classes as land cover |
| [Statistical API](https://docs.sentinel-hub.com/api/latest/api/statistical/) | Reports sample count, no-data count and geometry pixel count beside statistics | Always give the denominator with a share |
| [AppEEARS area samples](https://www.earthdata.nasa.gov/data/tools/appeears) | Gives n, median, interquartile range and decoded quality classes per feature and date | Layout for per-scene results |
| [ASF introduction to SAR](https://hyp3-docs.asf.alaska.edu/guides/introduction_to_sar/) | Backscatter depends on roughness and scattering mechanism; calm water is dark; layover and shadow are not seen; speckle is inherent | Radar text stays qualitative; dark is not proof of water |
| [ESA–NASA quality framework](https://earth.esa.int/eogateway/documents/20142/37627/Mission-Quality-Assessment-Guidelines-v2.2.pdf) | Maturity matrix (Not assessed to Ideal) grades a mission or product from its documentation and validation | Never turn it into a per-scene grade |
| [Worldview comparison](https://www.earthdata.nasa.gov/news/blog/introducing-worldviews-comparison-feature) (search summary; page refused the fetch) | Swipe, opacity and spy modes over two chosen dates | Swipe and opacity for 03a |
| [Uncertainty visualisation review](https://pure.psu.edu/en/publications/how-to-assess-visual-communication-of-uncertainty-a-systematic-re/) (title and secondary summary only) | Few studies test whether encodings are intuitive | Keep legends in words; no claim that an encoding is proven |
| STAC | `datetime`, or a start and end pair | Group looks by acquisition, not by scene record |

Not established: Landsat QA bit table (the USGS page returned nothing; our bits come from the item's own
metadata), Giovanni (landing page only), STAC view-extension definitions.

## 3. Finding to decide separately
Our Sentinel-2 NDVI (`s2-l2a-ndvi-scl-strict/1`) excludes SCL 0, 1, 3, 8, 9, 10, and scene coverage excludes the
same plus 0 and 1. Both keep **class 2 (cast shadow)** and **class 7 (unclassified)**, so "seen clearly" can
include them. Changing this changes results, so it needs a new profile version and the owner's decision.
Recommendation: leave the NDVI method as it is; in coverage and analysis, report 2 and 7 as their own
"seen, quality doubtful" share.

## 4. Proposed plan

**Slice A: one analysis read model, shown where the mockups put it.**
`POST /api/v1/analysis` (stateless, same limits as coverage) returns findings. Each finding has the rule that
produced it, its numbers and denominator, the records read and an epistemic class. No score.
Inputs: coverage per pass, common-clear share per pair, predicted pair verdict from the existing
compatibility rules, viewing angles, gaps, registry properties no chosen sensor observes, NDVI statistics
when a saved investigation has them.
- **03:** Key Insights and Areas of Uncertainty from the findings.
- **03a:** right column (Key Insights, a possible blind spot, What next), "area comparison" rings with stated
  denominators, a which-pairs-can-be-compared table, per-card cloud over the area, one card per acquisition,
  swipe and opacity between two pictures.
- **05:** "What remains unanswered?" from the registry and the chosen scenes.
- **04:** reuse the model; add the doubtful-quality share and a "find a clearer date" action that checks
  older passes and says how far back it looked.

**Slice B: HLS V2.0** as a source and NDVI input, so Sentinel-2 and Landsat can be compared on one grid with
a published harmonisation. Needs its own method version, the Fmask bit table (bit 1 cloud, 2 adjacent,
3 shadow, 4 snow, 5 water, 6–7 aerosol) and a check that the mirror matches LP DAAC.

**Not built, and stated on screen instead:** water presence from radar (mockup "82%"), radar change detection,
any water-quality, biodiversity or use figure. There is no established product for these in this stack.

## 5. Constraints
- Planetary Computer's terms are unverified and this plan depends on it more. Blocks deployment.
- Interpretive sentences are labelled hypotheses and shown with their numbers.
- After each slice, compare with mockups 03, 03a, 04 and 05 and record deviations (G18).
