# Project 77 — Milestone 01 test report (Phetchabun base map)
Date: 2026-12-11. Result: **automated tests pass in an emulated environment; live-browser acceptance is NOT complete. Not a verified release; do not deploy yet.**

## How it was tested (and what that means)
- Chromium (Playwright) with a local HTTP server; viewports 1440x900 (desktop) and 390x844 touch (mobile emulation).
- Boundary data: real `districts.geojson` from `GeoThai/boundaries` tag `v2026.12.7` (commit `ee8004c2…`), fetched with git from github.com. Served to the page by a test route standing in for jsDelivr (same bytes; the CDN itself was unreachable from here).
- Leaflet 1.9.4: real package from npm, served by a test route standing in for unpkg. SRI hashes in index.html were computed from that package and match the published Leaflet 1.9.4 hashes.
- OSM tiles: tile.openstreetmap.org was unreachable, so tile requests were aborted. Roads/labels from the base map were therefore never seen.

## Data checks (real data)
| Check | Result |
|---|---|
| Tag v2026.12.7 exists | Yes |
| Features with province_code 67 | 11, codes 6701–6711, all unique |
| Geometry | All Polygon, 357–1082 points each, inside Thailand bounds |
| Names (name_th) | Mueang Phetchabun, Chon Daen, Lom Sak, Lom Kao, Wichian Buri, Si Thep, Nong Phai, Bueng Sam Phan, Nam Nao, Wang Pong, Khao Kho (these match the districts I know; not independently checked against a second source) |
| `data/districts-67.geojson` vs source | Identical features (verified by equality); nothing generated or edited |
| Licence | Shapes CC BY 3.0 IGO; codes/names CC BY 4.0 (per upstream NOTICE). GitHub shows the repo licence as "NOASSERTION", but LICENSE and NOTICE in the tag state CC BY 3.0 IGO |

## Acceptance results
| Item | Status |
|---|---|
| 11 districts load and draw as real polygons | PASS (desktop + mobile emulation) |
| Zoom (button doubles polygon size), pan (drag) | PASS |
| District dropdown → zoom + popup with name | PASS |
| Permanent district names on map | PASS (added; checked visually at fit view on mobile) |
| Map ↔ Explore switch, Explore list → map + popup, map size correct after return | PASS |
| Layout: no horizontal overflow; header and Explore controls ≥44 px | PASS |
| Errors: data unreachable, bad data (10 districts, outside Thailand, empty geometry), Leaflet CDN down | PASS (clear message, UI keeps working) |
| Base-map tile failure shown to user | PASS (all tiles failing) |
| OSM + boundary attribution visible | PASS |
| **Base-map roads and labels actually load** | **NOT TESTED** (OSM unreachable) |
| **Real Android / iOS devices; Safari, Firefox** | **NOT TESTED** (Chromium emulation only) |
| **Live CDN delivery (unpkg SRI, jsDelivr)** | **NOT TESTED** |
| **Boundaries aligned with real roads/towns** | **NOT TESTED** (no tiles) |
| Deployment | NOT DONE (README: only after tests pass) |

Original index.html baseline (same harness): 37 pass / 6 fail. The failures were no visible names, controls under 44 px, and no warning when tiles fail (each counted on desktop and mobile). Its zoom check was not measuring anything at that point; I corrected the check afterwards and did not re-run the original.

## Changes made to index.html
1. Province settings moved into one `PROVINCES` config (name, centre, zoom, codes, data file) so another province is one new entry plus its data.
2. Loads a 133 KB verified extract from `data/` first (was a 6.4 MB download of all 928 districts), with the pinned jsDelivr tag as fallback. Status shows which source was used.
3. Stronger validation: exact code set, shape type, non-empty coordinates, inside Thailand bounds; bad data is rejected, never partly drawn.
4. Permanent district name labels (previously desktop-hover only; invisible on touch).
5. Warning banner when base-map tiles fail (previously silent grey map while status claimed roads were loaded).
6. Credits now follow upstream NOTICE: GeoThai / OCHA COD-AB / Royal Thai Survey Department, CC BY 3.0 IGO, changes indicated (simplified to 5%, filtered by Project 77), CC BY 4.0 for codes/names, OSM.
7. SRI + crossorigin on Leaflet; 44 px control heights; popup closed when choosing "all districts"; explicit `<head>`/`<body>`.
Scope unchanged: no routing, accounts, places or safety rating.

## Remaining issues / risks
1. Run the README acceptance tests in a real browser with internet before release; this is the main gap.
2. **README says to open index.html directly. Don't:** from `file://` the browser blocks the local data file (it falls back to the CDN, so the map still works) and OSM may refuse tiles that arrive without a Referer. Serve over http(s). Not tested; README should be updated.
3. Boundaries are simplified (5% of points): fine for a base map, not for precise boundary work.
4. Labels sit at each shape's centre; for narrow or concave districts a label may fall near an edge. Overlap at zoomed-out levels was not checked.
5. OSM standard tiles: usage policy limits heavy use; review hosting capacity before public launch.
6. Licensing: attribution implemented per NOTICE, but this is not legal review.
7. Accessibility beyond control size not audited; polygons are not keyboard-focusable (the dropdown and Explore list are).
8. Only the all-tiles-fail case was tested, not partial tile failure.
9. Checksums: `data/PROVENANCE.json` records source file and extract SHA-256. Upstream archive (shapefile zip with NOTICE) was not downloaded.

Re-run: `python3 tests/run_tests.py <folder with index.html> <screenshot dir>` (paths for Leaflet and the source checkout are hard-coded at the top and must be adjusted).
