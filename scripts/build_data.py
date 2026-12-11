#!/usr/bin/env python3
"""Project 77 M02 - build static province/district data from GeoThai releases.

Reproduce:
  git clone --depth 1 --branch v2026.12.7 https://github.com/GeoThai/boundaries.git ../gtb
  git clone https://github.com/GeoThai/data.git ../gtd && (cd ../gtd && git checkout 4c8338d7502aa25e160c705491a4ce6a87ef5b36)
  pip install shapely
  python scripts/build_data.py --boundaries ../gtb --names ../gtd

Rules: geometries and properties are copied verbatim (no simplification, no repair).
Any validation failure aborts the build and nothing is written.
"""
import argparse, collections, hashlib, json, os, subprocess, sys

EXPECT_TAG = "v2026.12.7"
EXPECT_BOUNDARIES_COMMIT = "ee8004c272f8586ebb95bd9c4eceaab56038c628"
EXPECT_DISTRICTS_SHA = "6c52e6c12bccdb7abeb67216f0dd28d3a6d4342b9d93e270e37b2f546def6d75"
EXPECT_PROVINCES_SHA = "26741e78228724f03f39c35648027034c75faaeb4fed6db0cb0b44e517a93eac"
EXPECT_NAMES_COMMIT = "4c8338d7502aa25e160c705491a4ce6a87ef5b36"
# Written by hand from the DOPA province-code scheme (not derived from the upstream files).
EXPECTED_PROVINCE_IDS = sorted(str(i) for i in (
    list(range(10, 28)) + list(range(30, 50)) + list(range(50, 59)) +
    list(range(60, 68)) + list(range(70, 78)) + list(range(80, 87)) + list(range(90, 97))))
M01_PHETCHABUN = ["67%02d" % i for i in range(1, 12)]
THAI_BBOX = (97.0, 5.0, 106.0, 21.0)  # lon/lat sanity bounds only

def sha(b): return hashlib.sha256(b).hexdigest()
def git(d, *a): return subprocess.check_output(["git", "-C", d, *a], text=True).strip()
def die(msg): sys.exit("BUILD ABORTED: " + msg)

def coords(g):
    polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    return polys

def bbox(g):
    xs, ys = [], []
    for poly in coords(g):
        for ring in poly:
            for x, y in ring: xs.append(x); ys.append(y)
    return [min(xs), min(ys), max(xs), max(ys)]

def check_geometry(f, problems, use_shapely):
    code = f["properties"]["code"]; g = f.get("geometry")
    if not g or g.get("type") not in ("Polygon", "MultiPolygon"): problems.append(f"{code}: bad geometry type"); return
    for poly in coords(g):
        for ring in poly:
            if len(ring) < 4 or ring[0] != ring[-1]: problems.append(f"{code}: ring not closed/too short")
            for x, y in ring:
                if not (isinstance(x, (int, float)) and isinstance(y, (int, float))) or x != x or y != y or abs(x) == float("inf"):
                    problems.append(f"{code}: non-finite coordinate"); return
                if not (THAI_BBOX[0] <= x <= THAI_BBOX[2] and THAI_BBOX[1] <= y <= THAI_BBOX[3]):
                    problems.append(f"{code}: coordinate outside Thailand sanity box"); return
    if use_shapely:
        from shapely.geometry import shape
        from shapely.validation import explain_validity
        s = shape(g)
        if s.is_empty: problems.append(f"{code}: empty")
        elif not s.is_valid: problems.append(f"{code}: invalid geometry: {explain_validity(s)}")

def dump(obj):  # compact, UTF-8, stable
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boundaries", required=True); ap.add_argument("--names", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "data"))
    a = ap.parse_args(); out = os.path.abspath(a.out)
    try:
        import shapely  # noqa
        use_shapely = True
    except ImportError:
        use_shapely = False; print("WARNING: shapely not installed - geometry validity NOT checked")

    # --- source identity -------------------------------------------------
    commit = git(a.boundaries, "rev-parse", "HEAD")
    if commit != EXPECT_BOUNDARIES_COMMIT: die(f"boundaries commit {commit} != {EXPECT_BOUNDARIES_COMMIT}")
    tags = git(a.boundaries, "tag", "--points-at", "HEAD").split()
    if EXPECT_TAG not in tags: die(f"HEAD is not tagged {EXPECT_TAG} (tags: {tags})")
    ncommit = git(a.names, "rev-parse", "HEAD")
    if ncommit != EXPECT_NAMES_COMMIT: die(f"names commit {ncommit} != {EXPECT_NAMES_COMMIT}")
    praw = open(os.path.join(a.boundaries, "provinces.geojson"), "rb").read()
    draw = open(os.path.join(a.boundaries, "districts.geojson"), "rb").read()
    if sha(draw) != EXPECT_DISTRICTS_SHA: die("districts.geojson sha256 mismatch")
    if sha(praw) != EXPECT_PROVINCES_SHA: die("provinces.geojson sha256 mismatch")
    up_manifest = json.load(open(os.path.join(a.boundaries, "manifest.json")))
    if up_manifest["version"] != "2026.12.7": die("upstream manifest version")
    P = json.loads(praw)["features"]; D = json.loads(draw)["features"]
    ref_p = json.load(open(os.path.join(a.names, "json", "provinces.json")))
    ref_d = json.load(open(os.path.join(a.names, "json", "districts.json")))
    names_pkg = json.load(open(os.path.join(a.names, "datapackage.json")))
    if names_pkg.get("version") != "2026.12.7": die("GeoThai/data datapackage version != 2026.12.7")

    # --- validation (report all, abort if any) ----------------------------
    problems = []
    pids = [f["properties"]["code"] for f in P]
    if sorted(pids) != EXPECTED_PROVINCE_IDS:
        problems.append(f"province id set differs: missing={sorted(set(EXPECTED_PROVINCE_IDS)-set(pids))} extra={sorted(set(pids)-set(EXPECTED_PROVINCE_IDS))}")
    if len(set(pids)) != len(pids): problems.append("duplicate province ids")
    if not all(isinstance(x, str) for x in pids): problems.append("province id not string")
    if {r["code"] for r in ref_p} != set(EXPECTED_PROVINCE_IDS): problems.append("GeoThai/data province set differs from expected list")
    ref_pn = {r["code"]: (r["name_th"], r["name_en"]) for r in ref_p}
    for f in P:
        p = f["properties"]
        if ref_pn.get(p["code"]) != (p["name_th"], p["name_en"]): problems.append(f"province {p['code']} name differs from GeoThai/data")
        check_geometry(f, problems, use_shapely)
    dids = [f["properties"]["code"] for f in D]
    if len(set(dids)) != len(dids): problems.append("duplicate district ids")
    ref_dm = {r["code"]: r for r in ref_d}
    if set(dids) != set(ref_dm): problems.append(f"district id set differs from GeoThai/data: missing={sorted(set(ref_dm)-set(dids))[:5]} extra={sorted(set(dids)-set(ref_dm))[:5]}")
    for f in D:
        p = f["properties"]; r = ref_dm.get(p["code"])
        if p["province_code"] not in EXPECTED_PROVINCE_IDS: problems.append(f"district {p['code']}: parent {p['province_code']} not a province")
        if r and (r["province_code"] != p["province_code"] or r["name_th"] != p["name_th"] or r["name_en"] != p["name_en"]): problems.append(f"district {p['code']}: differs from GeoThai/data")
        if not p["code"].startswith(p["province_code"]): problems.append(f"district {p['code']}: code does not start with parent {p['province_code']}")
        check_geometry(f, problems, use_shapely)
    by_prov = collections.defaultdict(list)
    for f in D: by_prov[f["properties"]["province_code"]].append(f)
    if sorted(by_prov) != EXPECTED_PROVINCE_IDS: problems.append("some province has no districts")
    if len(D) != up_manifest["counts"]["districts"]: problems.append("district count != upstream manifest count")
    if len(P) != up_manifest["counts"]["provinces"]: problems.append("province count != upstream manifest count")
    if sorted(f["properties"]["code"] for f in by_prov.get("67", [])) != M01_PHETCHABUN: problems.append("Phetchabun codes != 6701-6711")
    m01 = json.load(open(os.path.join(os.path.dirname(__file__), "..", "tests", "fixtures", "m01-districts-67.geojson")))
    if sorted(by_prov.get("67", []), key=lambda f: f["properties"]["code"]) != sorted(m01["features"], key=lambda f: f["properties"]["code"]):
        problems.append("Phetchabun features differ from M01 fixture")
    if problems:
        print("\n".join("PROBLEM: " + p for p in problems)); die(f"{len(problems)} validation problem(s); nothing written")

    # --- write ---------------------------------------------------------------
    os.makedirs(os.path.join(out, "districts"), exist_ok=True)
    for old in os.listdir(os.path.join(out, "districts")): os.remove(os.path.join(out, "districts", old))
    P.sort(key=lambda f: f["properties"]["code"])
    pbytes = dump({"type": "FeatureCollection", "features": P})
    open(os.path.join(out, "provinces.geojson"), "wb").write(pbytes)
    index, files = [], {"provinces.geojson": {"bytes": len(pbytes), "sha256": sha(pbytes)}}
    for f in P:
        pid = f["properties"]["code"]
        feats = sorted(by_prov[pid], key=lambda x: x["properties"]["code"])
        b = dump({"type": "FeatureCollection", "features": feats}); rel = f"districts/{pid}.geojson"
        open(os.path.join(out, rel), "wb").write(b)
        index.append({"id": pid, "name_th": f["properties"]["name_th"], "name_en": f["properties"]["name_en"],
                      "bbox": [round(v, 4) for v in bbox(f["geometry"])], "district_count": len(feats),
                      "district_codes": [x["properties"]["code"] for x in feats],
                      "district_path": rel, "district_bytes": len(b), "district_sha256": sha(b)})
        files[rel] = {"bytes": len(b), "sha256": sha(b)}
    ibytes = dump({"schema": 1, "source_tag": EXPECT_TAG, "provinces": index})
    open(os.path.join(out, "province-index.json"), "wb").write(ibytes)
    manifest = {
        "schema": 1, "generated_by": "scripts/build_data.py", "feature_edits": "none (features copied verbatim; only file grouping and compact JSON serialisation)",
        "sources": {
            "boundaries": {"repo": "https://github.com/GeoThai/boundaries", "tag": EXPECT_TAG, "commit": commit,
                           "provinces_sha256": sha(praw), "districts_sha256": sha(draw), "upstream_generated_at": up_manifest["generated_at"],
                           "upstream_simplify": up_manifest["simplify"], "upstream_original": up_manifest["sources"]},
            "names_codes": {"repo": "https://github.com/GeoThai/data", "commit": ncommit, "datapackage_version": names_pkg["version"], "note": "no git tag on this commit; pinned by commit"}},
        "counts": {"provinces": len(P), "districts": len(D)},
        "validation": {"province_id_set": "equals hand-written DOPA-scheme list of 77", "district_id_set": "equals GeoThai/data districts.json (same version) and upstream manifest count",
                       "geometry": "closed rings, finite lon/lat inside [97,5,106,21], shapely is_valid" if use_shapely else "closed rings, finite lon/lat (shapely NOT run)"},
        "files": {**files, "province-index.json": {"bytes": len(ibytes), "sha256": sha(ibytes)}}}
    open(os.path.join(out, "manifest.json"), "wb").write(json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"))
    print(f"OK: {len(P)} provinces, {len(D)} districts; provinces.geojson {len(pbytes)} bytes; largest district file {max(v['bytes'] for k,v in files.items() if k.startswith('districts/'))} bytes")

if __name__ == "__main__": main()
