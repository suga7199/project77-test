# Changelog

## v0.2.0-m02 (2026-12-11) — Thailand Foundation v0.2 (NOT yet live-accepted)
Added
- All 77 province boundaries (data/provinces.geojson), selectable on the map, from a province dropdown, from Explore, or by search (Thai and English).
- Per-province district files (data/districts/{id}.geojson, 928 districts total), fetched only when a province is selected; Bangkok uses "เขต".
- Search combobox (keyboard: type, Up/Down, Enter, Escape); no-result message.
- Province-level origin/destination selectors (independent of exploration; no route calculation, no GPS).
- Collision-managed labels: none at national zoom by default; province labels from zoom 7, district labels from zoom 8, optional toggle; selected name always shown.
- Separate base-tile and boundary status, partial/total tile failure messages, retry buttons, stale-request protection (AbortController + token), SHA-256 check of each district file.
- Data pipeline scripts/build_data.py with validation; data/manifest.json and province-index.json; tests (tests/).
Changed
- index.html split into index.html + css/style.css + js/app.js; M01 single-province page replaced (old version kept as tag v0.1.0).
- Leaflet zoom buttons enlarged to 44 px; header and layout reworked (side panel on desktop >= 900 px).
- NOTICE extended; PROVENANCE.json rewritten for M02 (M01 copy kept as PROVENANCE.m01.json).
Kept
- data/districts-67.geojson (M01 file, unchanged) and tests/fixtures/m01-districts-67.geojson for regression. TEST_REPORT.md (M01) is unchanged.
Known limits: see TEST_REPORT_M02.md (live tiles, real devices, GitHub Pages: not tested).
