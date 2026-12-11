# Deploy and rollback (needs owner approval at every repository step)
No step below has been performed by Claude.

1. Preserve current main (record SHA, tag, branch):
   git clone https://github.com/suga7199/project77.git && cd project77
   git rev-parse HEAD                      # write this SHA down (was bafbb3c798928b9a77c379a655becf336ebd0aea when checked on 2026-12-11)
   git tag v0.1.0 && git push origin v0.1.0
   git checkout -b m02-thailand
2. Copy the contents of this ZIP over the working tree (keep folders: css/ js/ data/ scripts/ tests/ docs/). Do NOT delete data/districts-67.geojson, TEST_REPORT.md, run_tests.py.
3. git add -A && git commit -m "M02 Thailand Foundation v0.2" && git push -u origin m02-thailand
4. Preview without touching main: GitHub > Settings > Pages > temporarily use branch m02-thailand, or test locally (python3 -m http.server). Run the owner checklist below on the preview.
5. Only after acceptance: merge m02-thailand into main (or fast-forward) — this publishes it.
Rollback: git revert the merge, or point Pages back to tag v0.1.0 (git checkout main && git reset --hard v0.1.0 && git push --force-with-lease only with explicit owner approval).

Owner live checklist (real phone, after step 4): national view fits Thailand; tap a province (e.g. เพชรบูรณ์) -> 11 districts; Bangkok -> 50 เขต; search "เชียงใหม่" and "Chiang Mai"; choose origin/destination; pinch/pan; Map/Explore; rotate; OSM attribution visible; roads/labels actually load.
