# Project 77 — Milestone 02 / Thailand Foundation v0.2
Static GitHub Pages site: 77 provinces, per-province districts, province search, province-level origin/destination (no routing).

Run locally (serve over http; do not open index.html from file://):
    python3 -m http.server 8000      # from this folder, then open http://localhost:8000/
Needs internet for Leaflet (unpkg) and OSM tiles.

Rebuild data (optional, reproducible): see header of scripts/build_data.py
    pip install shapely
    python3 scripts/build_data.py --boundaries ../gtb --names ../gtd
Tests:
    python3 tests/test_data.py ../gtd
    pip install playwright && playwright install chromium
    npm pack leaflet@1.9.4 && tar xzf leaflet-1.9.4.tgz     # gives package/dist
    python3 tests/test_browser.py ./package/dist /tmp/shots
Status: NOT released. Owner live acceptance is pending (see TEST_REPORT_M02.md). Deployment/rollback: docs/DEPLOY.md.
OSM tile policy: https://operations.osmfoundation.org/policies/tiles/ — standard OSM tiles are not meant for heavy traffic; review before scaling.
`window.__p77` is a read-only test hook used by tests/test_browser.py.
