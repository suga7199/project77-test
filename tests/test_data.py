#!/usr/bin/env python3
"""Data integrity tests for Project 77 M02 (stdlib + optional shapely).
Usage: python tests/test_data.py [path/to/GeoThai-data-checkout]
Exit code 1 on any FAIL. Prints PASS/FAIL/SKIP lines."""
import collections, gzip, hashlib, json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
D = os.path.join(ROOT, "data")
res = []
def rec(name, ok, detail=""):
    res.append((name, "PASS" if ok else "FAIL", detail)); print(("PASS" if ok else "FAIL"), "-", name, "|", detail)
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
EXPECT = sorted(str(i) for i in (list(range(10,28))+list(range(30,50))+list(range(50,59))+list(range(60,68))+list(range(70,78))+list(range(80,87))+list(range(90,97))))
man = json.load(open(os.path.join(D, "manifest.json"))); idx = json.load(open(os.path.join(D, "province-index.json")))["provinces"]
prov = json.load(open(os.path.join(D, "provinces.geojson")))["features"]
rec("77 province ids exactly equal the hand-written DOPA list", sorted(p["id"] for p in idx) == EXPECT and sorted(f["properties"]["code"] for f in prov) == EXPECT, f"index={len(idx)} geojson={len(prov)}")
rec("province ids are unique strings", len({p['id'] for p in idx}) == 77 and all(isinstance(p['id'], str) for p in idx))
tot = 0; bad = []; dup = []; seen = set()
for p in idx:
    path = os.path.join(D, p["district_path"])
    if not os.path.exists(path): bad.append((p["id"], "missing file")); continue
    if sha(path) != p["district_sha256"] or os.path.getsize(path) != p["district_bytes"]: bad.append((p["id"], "hash/size mismatch"))
    fc = json.load(open(path)); codes = [f["properties"]["code"] for f in fc["features"]]
    if codes != p["district_codes"] or len(codes) != p["district_count"]: bad.append((p["id"], "codes != index"))
    if any(f["properties"]["province_code"] != p["id"] or not f["properties"]["code"].startswith(p["id"]) for f in fc["features"]): bad.append((p["id"], "parent link"))
    for c in codes:
        if c in seen: dup.append(c)
        seen.add(c)
    tot += len(codes)
rec("every district file exists, matches index hash/size/code set/parent", not bad, str(bad[:5]))
rec("no district id appears in two files", not dup, str(dup[:5]))
rec("total districts equals manifest count", tot == man["counts"]["districts"], f"{tot} vs {man['counts']['districts']}")
mf = {k: v for k, v in man["files"].items()}
okm = all(os.path.exists(os.path.join(D, k)) and sha(os.path.join(D, k)) == v["sha256"] and os.path.getsize(os.path.join(D, k)) == v["bytes"] for k, v in mf.items())
rec("manifest lists every generated file with matching sha256/bytes", okm and len(mf) == 79, f"{len(mf)} entries")
rec("manifest source pins tag+commit", man["sources"]["boundaries"]["tag"] == "v2026.12.7" and man["sources"]["boundaries"]["commit"] == "ee8004c272f8586ebb95bd9c4eceaab56038c628")
m01 = json.load(open(os.path.join(ROOT, "tests/fixtures/m01-districts-67.geojson")))
p67 = json.load(open(os.path.join(D, "districts/67.geojson")))
rec("Phetchabun: exact codes 6701-6711", [f["properties"]["code"] for f in p67["features"]] == ["67%02d" % i for i in range(1, 12)])
rec("Phetchabun features identical to M01 fixture (geometry+properties)", p67["features"] == sorted(m01["features"], key=lambda f: f["properties"]["code"]))
rec("data/districts-67.geojson (M01 file) identical to M01 fixture", json.load(open(os.path.join(D, "districts-67.geojson"))) == m01)
rec("Bangkok (10) has 50 districts and Thai names start with เขต", [p for p in idx if p["id"] == "10"][0]["district_count"] == 50 and all(f["properties"]["name_th"].startswith("เขต") for f in json.load(open(os.path.join(D, "districts/10.geojson")))["features"]))
def pts(g):
    for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
        for r in poly:
            yield r
fails = []
for p in idx:
    for f in json.load(open(os.path.join(D, p["district_path"])))["features"]:
        g = f["geometry"]
        if g["type"] not in ("Polygon", "MultiPolygon"): fails.append((f["properties"]["code"], "type"))
        for r in pts(g):
            if r[0] != r[-1] or len(r) < 4: fails.append((f["properties"]["code"], "ring"))
            if any(not (97 <= x <= 106 and 5 <= y <= 21) for x, y in r): fails.append((f["properties"]["code"], "range"))
for f in prov:
    for r in pts(f["geometry"]):
        if r[0] != r[-1] or len(r) < 4: fails.append((f["properties"]["code"], "ring"))
rec("all rings closed, finite, inside Thailand sanity box; Polygon/MultiPolygon only", not fails, str(fails[:5]))
try:
    from shapely.geometry import shape
    inv = [f["properties"]["code"] for p in idx for f in json.load(open(os.path.join(D, p["district_path"])))["features"] if not shape(f["geometry"]).is_valid or shape(f["geometry"]).is_empty] + [f["properties"]["code"] for f in prov if not shape(f["geometry"]).is_valid]
    rec("shapely: all 77 provinces and 928 districts valid and non-empty", not inv, str(inv[:5]))
except ImportError:
    print("SKIP - shapely not installed (geometry validity not checked)")
try:
    from shapely.ops import unary_union
    Pg = {f["properties"]["code"]: shape(f["geometry"]) for f in prov}; worst = (0, None)
    for p in idx:
        ds = [shape(f["geometry"]) for f in json.load(open(os.path.join(D, p["district_path"])))["features"]]
        r = unary_union(ds).symmetric_difference(Pg[p["id"]]).area / Pg[p["id"]].area
        if r > worst[0]: worst = (r, p["id"])
    rec("district union equals province shape in every province (symmetric-difference area < 1e-4 of province)", worst[0] < 1e-4, f"worst={worst[0]:.2e} province {worst[1]}")
except ImportError:
    pass
# bbox sanity: every district centroid-ish bbox lies within its province bbox (+0.02 deg)
out = []
for p in idx:
    w, s, e, n = p["bbox"]
    for f in json.load(open(os.path.join(D, p["district_path"])))["features"]:
        xs = [x for r in pts(f["geometry"]) for x, _ in r]; ys = [y for r in pts(f["geometry"]) for _, y in r]
        if min(xs) < w - .02 or max(xs) > e + .02 or min(ys) < s - .02 or max(ys) > n + .02: out.append(f["properties"]["code"])
rec("every district bbox lies within its province bbox (tolerance 0.02 deg)", not out, str(out[:8]))
if len(sys.argv) > 1:
    ref = json.load(open(os.path.join(sys.argv[1], "json/districts.json")))
    cnt = collections.Counter(r["province_code"] for r in ref)
    rec("district counts per province equal GeoThai/data reference list", all(cnt[p["id"]] == p["district_count"] for p in idx), f"{sum(cnt.values())} reference districts")
else:
    print("SKIP - pass GeoThai/data checkout path to compare against the reference list")
sizes = [(p["id"], p["district_bytes"]) for p in idx]
print("INFO provinces.geojson bytes", os.path.getsize(os.path.join(D, "provinces.geojson")), "gzip~", len(gzip.compress(open(os.path.join(D, "provinces.geojson"), "rb").read(), 6)), "| largest district file", max(sizes, key=lambda x: x[1]))
fail = [r for r in res if r[1] == "FAIL"]; print(f"\n{len(res)-len(fail)} PASS, {len(fail)} FAIL"); sys.exit(1 if fail else 0)
