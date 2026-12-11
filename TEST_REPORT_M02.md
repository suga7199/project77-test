# Project 77 — Milestone 02 test report (Thailand Foundation v0.2)
Date: 2026-12-11. **Result: automated tests pass in an emulated sandbox. Live-internet, GitHub Pages and real-device acceptance are NOT done. This is not a verified release; do not deploy over main without owner acceptance.**

## Environment (what "tested" means here)
- Chromium 158.0.8127.107 headless via Playwright (Python), Linux sandbox, pages served by a local Python HTTP server under `/project77/` (same relative-path layout as GitHub Pages). Mobile = Chromium emulation (390x844 touch, `is_mobile`); pinch and one-finger pan were sent as synthetic CDP touch events.
- Leaflet 1.9.4 was served from the npm package (same file as unpkg). The SRI hashes in index.html equal the SHA-256 of that package's leaflet.js and leaflet.css.
- `tile.openstreetmap.org`, `unpkg.com` and `github.io` are unreachable from the sandbox. Tiles were stubbed (1x1 PNG), aborted, or half-failed on purpose. Real roads and labels were never seen.
- Source data fetched with git from github.com: GeoThai/boundaries tag v2026.12.7 (commit ee8004c2…) and GeoThai/data commit 4c8338d7… (datapackage version 2026.12.7; no git tag exists there).
- Commands: `python3 tests/test_data.py <GeoThai/data checkout>` and `python3 tests/test_browser.py <leaflet/dist> <screenshots dir>`. Raw results: `tests/results_browser.json`.

## 1. Data (tests/test_data.py) — 16 PASS, 0 FAIL
| Check | Status | Evidence |
|---|---|---|
| Source tag, commit, districts.geojson and provinces.geojson SHA-256 equal the pinned values (build aborts otherwise) | PASS | commit ee8004c2…; districts 6c52e6c1…; provinces 26741e78… |
| 77 province IDs equal a hand-written list of the DOPA code scheme (10–27, 30–49, 50–58, 60–67, 70–77, 80–86, 90–96); no duplicates; strings | PASS | 77/77, none missing/extra. Limitation: I wrote the list from knowledge of the scheme; it is not an official document fetched today |
| Province names equal GeoThai/data | PASS | 77/77 |
| 928 districts: IDs unique, equal GeoThai/data list, parent province valid, ID starts with parent code, names equal | PASS | 928 = upstream manifest count; per-province counts equal the reference list (3 to 50 per province). Limitation: GeoThai/data and /boundaries share an author, so this is a same-release check, not an independent authority |
| Every district file exists; size, SHA-256 and code set equal province-index.json; manifest lists 79 files with matching hashes | PASS | |
| Geometry: Polygon/MultiPolygon only, rings closed, coordinates finite and inside lon 97–106 / lat 5–21, shapely valid and non-empty (77 + 928) | PASS | 0 failures; nothing repaired |
| District union equals its province shape in all 77 provinces | PASS | symmetric-difference area ratio 0 (worst 0.00e+00) |
| District bbox inside province bbox (0.02° tolerance) | PASS | |
| Phetchabun = 6701–6711 and features identical to the M01 fixture; data/districts-67.geojson identical to the fixture | PASS | |
| Bangkok has 50 districts, all names start with เขต | PASS | |
| Source discrepancy found | NOTE | Repo main's `data/districts-67.geojson` has SHA-256 95434c1f… (132,896 bytes); the M01 PROVENANCE records 1ad61cfb… (132,895 bytes, the handoff ZIP copy). The only difference is one trailing newline; parsed JSON is identical. Recorded in PROVENANCE.json, nothing silently changed |
Sizes: provinces.geojson 2,296,600 B (about 631,748 B with gzip -6, my estimate, not a measured GitHub Pages transfer); district files 10,170 B (province 75) to 230,272 B (Chiang Mai 50); Bangkok 51,621 B; Phetchabun 132,895 B; Songkhla 91,154 B; all 77 files total 6,451,440 B (never loaded together).

## 2. Browser (tests/test_browser.py) — 109 PASS, 0 FAIL, 4 NOT TESTED
Run on desktop 1440x900 and mobile 390x844 touch unless stated.
| Item | Status | Evidence / note |
|---|---|---|
| Initial view shows all of Thailand, fills ≥60% of width or height; 77 provinces drawn; nothing selected | PASS | desktop fill 84% of height, mobile 71% of height |
| Initial load requests only index.html, css, js, province-index.json, provinces.geojson (no district file) | PASS | request log |
| National labels off by default; province labels from zoom 7; district labels from zoom 8; toggle shows national labels | PASS | 0 labels at national zoom; no label rectangles overlap at zooms 7, 8, 9, 10, 11 (Chiang Mai) and in the toggled national view (measured from DOM boxes) |
| Select province by clicking the map (mouse / touch tap), dropdown, search, Explore | PASS | |
| Phetchabun: exactly 6701–6711 with the M01 district names; Bangkok 50 เขต with "เขต" wording; Chiang Mai 25 and Songkhla 16 match the index | PASS | |
| Switching province clears selected district, popup and old layers | PASS | popup removal takes about 0.2 s (Leaflet fade); my first test run checked too early and reported FAIL on mobile. This was a test timing error, not an app bug |
| Reset returns to national view (zoom equal to initial); O/D is kept | PASS | |
| Search: Thai partial, English, "กรุงเทพ", no result, keyboard only (type, ArrowDown, Enter), Escape, districts of the selected province | PASS | |
| Map/Explore consistency (77 provinces list, 11 districts, district pick returns to map with same selection) | PASS | |
| O/D default unset; Bangkok→Phetchabun; reverse (swap); third pair 67→50; independent of exploration; clear; "no route calculation" stated | PASS | no routing/GPS code exists |
| Rapid switching (Bangkok response delayed 1.2 s, Phetchabun chosen immediately; triple switch) | PASS | only the last choice's districts render |
| District file missing (404), network abort, truncated file, same-length corrupted file | PASS | clear message, retry button, 0 districts drawn, district selector disabled, no fallback to another province; retry then loads 11 districts |
| National data failure | PASS | error + retry; map still usable |
| Tiles: all fail, half fail (stub), recover on retry; boundary status shown separately | PASS | stub tiles only — proves the status logic, not real tile loading |
| Pan (mouse 134 px → moved 165 px; touch 70 px → moved 70 px) and zoom button | PASS | |
| Pinch zoom (two-finger synthetic touch) | PASS (emulated) | zoom 10 → 12; real fingers on a real phone not tested |
| No horizontal overflow, all controls ≥44 px (Leaflet zoom buttons enlarged; attribution links excluded) at 360x740, 390x844, 412x915, 844x390 landscape, 1440x900, in Map and Explore | PASS | |
| Viewport resize portrait→landscape keeps Thailand fully visible in national view | PASS (emulated) | resize event, not a physical rotation |
| Keyboard Tab order reaches buttons, search, reset, selects; focus outline present | PASS | map polygons themselves are not keyboard-focusable (see issues) |
| Works under `/project77/` subpath with relative paths; no uncaught page errors | PASS | localhost only |
| Transfer and timing (localhost, headless Chromium, desktop) | INFO | first load: html+css+js+index+provinces = 2,369,453 B uncompressed (~655,588 B gzip -6 estimate), 1.0 s; Bangkok districts 51,621 B in 0.26 s. These are not internet or phone measurements |
| Live OSM tiles; boundaries aligned with real roads/towns | **NOT TESTED** | OSM unreachable |
| Live unpkg (Leaflet SRI in a real browser), real GitHub Pages deployment | **NOT TESTED** | unreachable; SRI values only verified against the npm file |
| Real Android / iOS devices; Safari, Firefox | **NOT TESTED** | Chromium only |
| Screen-reader behaviour (TalkBack / VoiceOver) | **NOT TESTED** | ARIA combobox/live regions implemented, never used with assistive tech |
Test-method notes from development: the first full run had 4 FAIL — 3 were test mistakes (popup fade timing; page scrolled so the touch landed outside the map; desktop width rule written for full-width maps) and 1 was a weak pan threshold that would have passed falsely. After fixing, a touch drag that started on an open popup moved the map 0 px (normal Leaflet behaviour); the test now starts away from the popup.

## Known issues and risks
1. Live acceptance is the main gap: real tiles, real phones, GitHub Pages, SRI/CDN.
2. First load is about 2.3 MB of province geometry (~0.63 MB gzip estimate). On mobile data this may feel slow. Reducing it needs further simplification, which the handoff says needs your approval.
3. Boundaries are GeoThai's 5% simplification, 4-decimal coordinates: fine for a base map, not for precise or legal boundary work.
4. English names are GeoThai/data (DOPA-based) romanisations; not independently verified. Province ID list is hand-written (see Data).
5. Province polygons are drawn on canvas and are not keyboard-focusable; the search, dropdowns and Explore lists are the keyboard path.
6. Label anchors are the centre of the largest part's bounding box (moved inside the shape if needed), so a label can sit off-centre in narrow districts. Labels that don't fit are hidden, not shrunk.
7. District-file SHA-256 check needs a secure context (https or localhost); otherwise it is skipped and the status says so.
8. OSM standard tiles have a usage policy; review before scaling. Attribution is visible. Licensing is implemented per NOTICE but this is not a legal review.
9. The M01 `TEST_REPORT.md` and `run_tests.py` in repo main are untouched (copies included as TEST_REPORT_M01.md and tests/m01_run_tests.py.txt); the old script still needs path edits.
10. M02 is complete only after your live mobile acceptance.
