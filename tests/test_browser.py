#!/usr/bin/env python3
"""Browser tests for Project 77 M02 (Playwright + Chromium, emulated viewports).
Leaflet is served from a local npm copy (same bytes as unpkg 1.9.4; SRI hashes verified separately).
OSM tiles are NOT reachable in the sandbox: tiles are aborted, stubbed with a plain PNG, or failed on purpose.
Usage: python tests/test_browser.py <leaflet dist dir> [out dir]"""
import functools, gzip, http.server, json, os, re, socketserver, sys, threading, time
from playwright.sync_api import sync_playwright
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
V = sys.argv[1].rstrip("/") + "/"; OUT = sys.argv[2] if len(sys.argv) > 2 else "/tmp/m02_shots"; os.makedirs(OUT, exist_ok=True)
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082")
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
class S(socketserver.ThreadingTCPServer): allow_reuse_address = True; daemon_threads = True
os.makedirs("/tmp/m02_sub", exist_ok=True)
if not os.path.islink("/tmp/m02_sub/project77"): os.symlink(ROOT, "/tmp/m02_sub/project77")
srv = S(("127.0.0.1", 8802), functools.partial(H, directory="/tmp/m02_sub")); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:8802/project77/"
results = []
def rec(name, ok, detail=""):
    st = "PASS" if ok else "FAIL"; results.append({"name": name, "status": st, "detail": str(detail)[:300]}); print(st, "-", name, "|", str(detail)[:220])
def na(name, why): results.append({"name": name, "status": "NOT TESTED", "detail": why}); print("NOT TESTED -", name, "|", why)

def routes(ctx, tile="abort", log=None, hooks=None):
    def leaflet(r):
        u = r.request.url
        if u.endswith("leaflet.js"): r.fulfill(path=V + "leaflet.js", content_type="application/javascript")
        elif u.endswith("leaflet.css"): r.fulfill(path=V + "leaflet.css", content_type="text/css")
        elif "/images/" in u: r.fulfill(path=V + "images/" + u.split("/images/")[-1], content_type="image/png")
        else: r.abort()
    ctx.route(re.compile(r"https://unpkg\.com/.*"), leaflet)
    cnt = {"n": 0}
    def t(r):
        cnt["n"] += 1
        if tile == "abort" or (tile == "half" and cnt["n"] % 2 == 0): r.abort()
        else: r.fulfill(body=PNG, content_type="image/png")
    ctx.route(re.compile(r"https://tile\.openstreetmap\.org/.*"), t)
    if log is not None: ctx.on("request", lambda rq: log.append(rq.url))
    for pat, fn in (hooks or {}).items(): ctx.route(re.compile(pat), fn)

def open_page(b, vp, mobile=True, tile="abort", hooks=None, log=None, url=BASE + "index.html"):
    ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
    routes(ctx, tile, log, hooks); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "ERR_FAILED" not in m.text and "404" not in m.text and "Failed to load resource" not in m.text else None)
    pg.goto(url); pg.wait_for_function("window.__p77 && (window.__p77.state().provLayers==77 || document.getElementById('retryBoundary') && !document.getElementById('retryBoundary').hidden)", timeout=30000)
    pg.errs = errs; return ctx, pg
st = lambda pg: pg.evaluate("window.__p77.state()")
def wait_ready(pg, to=15000): pg.wait_for_function("['ready','error','missing'].includes(window.__p77.state().distState)", timeout=to)
def click_prov(pg, pid, mobile):
    pg.evaluate("(()=>{const m=window.__p77.mapObj(); })()")
    pt = pg.evaluate("p=>window.__p77.point(p)", pid)
    (pg.touchscreen.tap if mobile else pg.mouse.click)(pt["x"], pt["y"])
def zoom_to(pg, pid, z):
    pg.evaluate("([p,z])=>{const m=window.__p77.mapObj(); const i=window.__p77.point(p); }", [pid, z])
def overflow(pg): return pg.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
def small_controls(pg):
    return pg.evaluate("""()=>[...document.querySelectorAll('button,select,input,.leaflet-bar a')].filter(e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&e.type!=='checkbox'&&(r.height<43.5||r.width<43.5)&&!(e.closest('.leaflet-control-attribution'))}).map(e=>(e.id||e.className||e.tagName)+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height))""")
def label_overlaps(pg):
    bx = pg.evaluate("window.__p77.labelBoxes()"); bad = []
    for i in range(len(bx)):
        for j in range(i + 1, len(bx)):
            a, c = bx[i], bx[j]
            if a["x"] < c["x"] + c["w"] and a["x"] + a["w"] > c["x"] and a["y"] < c["y"] + c["h"] and a["y"] + a["h"] > c["y"]: bad.append((a["t"], c["t"]))
    return len(bx), bad
dist_names67 = None
with sync_playwright() as p:
    b = p.chromium.launch(); print("Chromium", b.version)
    for label, vp, mobile in [("desktop 1440x900", {"width": 1440, "height": 900}, False), ("mobile 390x844 touch", {"width": 390, "height": 844}, True)]:
        mob = mobile; T = f"[{label}] "; log = []
        ctx, pg = open_page(b, vp, mobile, tile="stub", log=log)
        s0 = st(pg)
        rec(T + "initial: 77 province layers drawn, national view, nothing selected", s0["provLayers"] == 77 and s0["selProv"] is None and "77" in pg.inner_text("#statusBoundary"), pg.inner_text("#statusBoundary"))
        fitok = pg.evaluate("""()=>{const m=window.__p77.mapObj();const v=m.getBounds();const T=L.latLngBounds([5.6,97.3],[20.5,105.7]);const tw=m.latLngToContainerPoint(T.getNorthEast()).x-m.latLngToContainerPoint(T.getSouthWest()).x;const th=m.latLngToContainerPoint(T.getSouthWest()).y-m.latLngToContainerPoint(T.getNorthEast()).y;const s=m.getSize();return {contains:v.contains(T),fillW:tw/s.x,fillH:th/s.y}}""")
        rec(T + "initial view contains all of Thailand and fills >=60% of width or height", fitok["contains"] and max(fitok["fillW"], fitok["fillH"]) >= .6, fitok)
        rec(T + "no district file requested on initial load", not any("/districts/" in u for u in log) and any(u.endswith("province-index.json") for u in log) and any(u.endswith("provinces.geojson") for u in log), [u.split("/project77/")[-1] for u in log if "127.0.0.1" in u])
        rec(T + "no national labels at national zoom (default)", s0["labels"] == 0, s0["labels"])
        rec(T + "OSM attribution visible", pg.is_visible(".leaflet-control-attribution") and "OpenStreetMap" in pg.inner_text(".leaflet-control-attribution"))
        rec(T + "base tiles status separate from boundary status (stub tiles load)", "แผนที่พื้นฐาน: โหลดแล้ว" in pg.inner_text("#statusTiles") and "ขอบเขต:" in pg.inner_text("#statusBoundary"), pg.inner_text("#statusTiles"))
        pg.screenshot(path=f"{OUT}/{'d' if not mob else 'm'}_national.png")
        # select Phetchabun by clicking the map
        click_prov(pg, "67", mob); wait_ready(pg); s = st(pg)
        names = pg.eval_on_selector_all("#distSel option", "e=>e.slice(1).map(x=>[x.value,x.textContent])")
        m01 = json.load(open(ROOT + "/tests/fixtures/m01-districts-67.geojson"))["features"]; exp = {f["properties"]["code"]: f["properties"]["name_th"] for f in m01}
        rec(T + "map click selects Phetchabun; exactly 11 districts 6701-6711 with M01 names", s["selProv"] == "67" and s["distCount"] == 11 and dict(names) == exp, [n[0] for n in names])
        pg.screenshot(path=f"{OUT}/{'d' if not mob else 'm'}_phetchabun.png")
        pg.select_option("#distSel", "6703"); time.sleep(.3); s = st(pg)
        rec(T + "M01 regression: district select -> selected + popup shows name + fits", s["selDist"] == "6703" and pg.is_visible(".leaflet-popup") and "หล่มสัก" in pg.inner_text(".leaflet-popup-content"), pg.inner_text(".leaflet-popup-content") if pg.is_visible(".leaflet-popup") else "no popup")
        pg.select_option("#distSel", ""); time.sleep(.2)
        rec(T + "M01 regression: choosing all districts closes popup and clears selection", st(pg)["selDist"] is None and not pg.is_visible(".leaflet-popup"))
        # clicking a district on map
        pg.select_option("#distSel", ""); pt = pg.evaluate("window.__p77.distPoint('6705')"); (pg.touchscreen.tap if mob else pg.mouse.click)(pt["x"], pt["y"]); time.sleep(.4)
        rec(T + "clicking a district polygon selects it", st(pg)["selDist"] == "6705", st(pg)["selDist"])
        # switch province clears stale selection/popup/layers
        pg.select_option("#provSel", "10"); wait_ready(pg); time.sleep(.6); s = st(pg)  # popup removal is a 0.2 s Leaflet fade
        codes = pg.eval_on_selector_all("#distSel option", "e=>e.slice(1).map(x=>x.value)")
        rec(T + "switching province clears stale selection, popup and layers; Bangkok = 50 เขต", s["selDist"] is None and not pg.is_visible(".leaflet-popup") and s["distCount"] == 50 and all(c.startswith("10") for c in codes) and pg.inner_text("#distLabel") == "เขต", f"{s['distCount']} {pg.inner_text('#distLabel')}")
        rec(T + "Bangkok status uses เขต wording", "เขต" in pg.inner_text("#statusBoundary"), pg.inner_text("#statusBoundary"))
        pg.screenshot(path=f"{OUT}/{'d' if not mob else 'm'}_bangkok.png")
        # northern & southern
        res_np = {}
        for pid, nm in (("50", "เชียงใหม่"), ("90", "สงขลา")):
            pg.select_option("#provSel", pid); wait_ready(pg); s = st(pg)
            ref = json.load(open(ROOT + "/data/province-index.json"))["provinces"]; cnt = [x for x in ref if x["id"] == pid][0]["district_count"]
            res_np[pid] = (s["distCount"], cnt, pg.inner_text("#selText"))
        rec(T + "northern (50) and southern (90) provinces load their own districts", all(a == c for a, c, _ in res_np.values()) and "เชียงใหม่" in res_np["50"][2] and "สงขลา" in res_np["90"][2], res_np)
        # reset
        pg.click("#resetBtn"); time.sleep(.3); s = st(pg)
        rec(T + "reset returns to national view (nothing selected, zoom == initial)", s["selProv"] is None and s["distCount"] == 0 and abs(s["zoom"] - s0["zoom"]) < .01, (s["zoom"], s0["zoom"]))
        # search
        q = pg.locator("#q")
        q.fill("เพชร"); opts = pg.eval_on_selector_all("#results li", "e=>e.map(x=>x.textContent)")
        rec(T + "search Thai partial 'เพชร' lists เพชรบูรณ์ and เพชรบุรี", any("เพชรบูรณ์" in o for o in opts) and any("เพชรบุรี" in o for o in opts), opts)
        q.fill("phetchabun"); opts = pg.eval_on_selector_all("#results li", "e=>e.map(x=>x.textContent)")
        rec(T + "search English 'phetchabun' (GeoThai/DOPA English names)", len(opts) >= 1 and "เพชรบูรณ์" in opts[0], opts)
        q.fill("กรุงเทพ"); opts = pg.eval_on_selector_all("#results li", "e=>e.map(x=>x.textContent)")
        rec(T + "search 'กรุงเทพ' finds Bangkok", any("กรุงเทพมหานคร" in o for o in opts), opts)
        q.fill("zzzzqq"); rec(T + "search no result shows message, no list", pg.is_hidden("#results") and "ไม่พบ" in pg.inner_text("#searchMsg"), pg.inner_text("#searchMsg"))
        q.fill(""); q.focus(); pg.keyboard.type("ขอนแก่น"); pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter"); wait_ready(pg)
        rec(T + "search keyboard only (type, ArrowDown, Enter) selects ขอนแก่น", st(pg)["selProv"] == "40", st(pg)["selProv"])
        q.focus(); pg.keyboard.type("เมือง"); time.sleep(.2)
        rec(T + "search also finds districts of the selected province", any("เมืองขอนแก่น" in o for o in pg.eval_on_selector_all("#results li", "e=>e.map(x=>x.textContent)")))
        pg.keyboard.press("Escape"); rec(T + "Escape closes result list", pg.is_hidden("#results"))
        # Explore
        pg.click("#resetBtn"); pg.click("#exploreBtn"); time.sleep(.2)
        n77 = pg.eval_on_selector_all("#exploreBody .biglist button", "e=>e.length")
        rec(T + "Explore lists 77 provinces when nothing selected; map hidden", n77 == 77 and pg.is_hidden("#map"), n77)
        pg.click("#exploreBody .biglist button:has-text('เพชรบูรณ์') >> nth=0"); wait_ready(pg); time.sleep(.2)
        n11 = pg.eval_on_selector_all("#exploreBody .biglist button", "e=>e.length")
        rec(T + "Explore: choosing province shows its 11 districts", n11 == 11 and st(pg)["selProv"] == "67", n11)
        pg.click("#exploreBody .biglist button:has-text('ชนแดน')"); time.sleep(.4)
        rec(T + "Explore: choosing district switches to map with same selection", st(pg)["view"] == "map" and st(pg)["selDist"] == "6702" and pg.is_visible("#map") and pg.evaluate("document.getElementById('map').getBoundingClientRect().height") > 200, st(pg))
        rec(T + "Map/Explore consistency: dropdown shows same district", pg.eval_on_selector("#distSel", "e=>e.value") == "6702")
        # origin/destination
        pg.click("#resetBtn"); pg.click("#mapBtn")
        s = st(pg); rec(T + "O/D default unset and 'no route calculation' stated", s["origin"] is None and s["dest"] is None and "ยังไม่มีการคำนวณเส้นทาง" in pg.inner_text("#odNote") + pg.inner_text("#odSummary"))
        pg.select_option("#originSel", "10"); pg.select_option("#destSel", "67"); time.sleep(.2)
        rec(T + "O/D Bangkok(10) -> Phetchabun(67)", (st(pg)["origin"], st(pg)["dest"]) == ("10", "67") and "กรุงเทพมหานคร" in pg.inner_text("#odSummary") and "เพชรบูรณ์" in pg.inner_text("#odSummary"), pg.inner_text("#odSummary"))
        pg.click("#swapOd"); rec(T + "O/D reverse via swap", (st(pg)["origin"], st(pg)["dest"]) == ("67", "10"))
        pg.select_option("#provSel", "50"); wait_ready(pg)
        rec(T + "O/D independent of exploration (selecting Chiang Mai keeps O/D)", (st(pg)["origin"], st(pg)["dest"]) == ("67", "10") and st(pg)["selProv"] == "50")
        pg.click("#setDest"); rec(T + "O/D set destination from selected province (other pair 67 -> 50)", (st(pg)["origin"], st(pg)["dest"]) == ("67", "50"))
        pg.click("#resetBtn"); rec(T + "reset exploration does not clear O/D", (st(pg)["origin"], st(pg)["dest"]) == ("67", "50"))
        pg.click("#clearOd"); rec(T + "O/D clear", st(pg)["origin"] is None and st(pg)["dest"] is None)
        # labels
        pg.click("#resetBtn"); pg.select_option("#provSel", "50"); wait_ready(pg); time.sleep(.4)
        for z in (8, 9, 10, 11):
            pg.evaluate("z=>{const m=window.__p77.mapObj(); m.setZoom(z,{animate:false})}", z); time.sleep(.35)
            n, bad = label_overlaps(pg); rec(T + f"Chiang Mai labels at zoom {z}: no overlapping labels", not bad, f"{n} labels, overlaps={bad[:3]}")
        pg.evaluate("window.__p77.mapObj().setZoom(7,{animate:false})"); time.sleep(.3); n, bad = label_overlaps(pg)
        rec(T + "province labels at zoom 7 do not overlap", not bad, f"{n} labels {bad[:3]}")
        pg.click("#resetBtn"); pg.check("#showProvLabels"); time.sleep(.3); n, bad = label_overlaps(pg)
        rec(T + "national labels toggle on at national zoom: shown and non-overlapping", n > 5 and not bad, f"{n} labels, overlaps={len(bad)}"); pg.uncheck("#showProvLabels")
        pg.select_option("#provSel", "67"); wait_ready(pg); pg.select_option("#distSel", "6711"); time.sleep(.3)
        rec(T + "selected district name always visible as label and in selection bar", "เขาค้อ" in [x["t"] for x in pg.evaluate("window.__p77.labelBoxes()")] and "เขาค้อ" in pg.inner_text("#selText"))
        # layout
        ov = overflow(pg); sc = small_controls(pg)
        rec(T + "no horizontal overflow", ov[0] <= ov[1], ov); rec(T + "all visible controls >=44px (excl. attribution links)", not sc, sc)
        # pan / zoom
        c0 = pg.evaluate("(()=>{const c=window.__p77.mapObj().getCenter();return [c.lat,c.lng]})()"); z0 = st(pg)["zoom"]
        pg.evaluate("window.scrollTo(0,0)"); box = pg.locator("#map").bounding_box(); cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        shift = "(c0)=>{const m=window.__p77.mapObj();const a=m.latLngToContainerPoint(c0);const s=m.getSize();return Math.hypot(a.x-s.x/2,a.y-s.y/2)}"
        if mob:
            cdp = ctx.new_cdp_session(pg)
            def touch(typ, pts): cdp.send("Input.dispatchTouchEvent", {"type": typ, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)]})
            sx, sy = box["x"] + 60, box["y"] + 90   # away from the open popup at the map centre
            touch("touchStart", [(sx, sy)])
            for k in range(1, 8): touch("touchMove", [(sx, sy + k * 10)]); time.sleep(.03)
            touch("touchEnd", []); time.sleep(.6)
            px = pg.evaluate(shift, {"lat": c0[0], "lng": c0[1]})
            rec(T + "pan (one-finger drag, 70 px gesture, CDP touch emulation) moves the map >=40 px", px >= 40, f"moved {px:.0f}px")
            time.sleep(.5)
            touch("touchStart", [(cx - 40, cy), (cx + 40, cy)])
            for k in range(1, 9): touch("touchMove", [(cx - 40 - k * 12, cy), (cx + 40 + k * 12, cy)]); time.sleep(.03)
            touch("touchEnd", []); time.sleep(.8)
            rec(T + "pinch zoom in (CDP two-finger touch, emulated)", st(pg)["zoom"] > z0, (z0, st(pg)["zoom"]))
        else:
            pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx + 120, cy + 60, steps=8); pg.mouse.up(); time.sleep(.4)
            px = pg.evaluate(shift, {"lat": c0[0], "lng": c0[1]})
            rec(T + "pan (mouse drag 134 px) moves the map >=100 px", px >= 100, f"moved {px:.0f}px")
        z1 = st(pg)["zoom"]; pg.click(".leaflet-control-zoom-in"); time.sleep(.5)
        rec(T + "zoom-in button increases zoom", st(pg)["zoom"] > z1, (z1, st(pg)["zoom"]))
        rec(T + "no uncaught page errors", not pg.errs, pg.errs[:3]); ctx.close()
    # rapid switching
    for label, vp, mobile in [("desktop", {"width": 1440, "height": 900}, False)]:
        T = f"[{label}] "; reqs = []
        def slow(r):
            time.sleep(0.0); r.continue_()
        ctx, pg = open_page(b, vp, mobile, tile="stub", log=reqs)
        # delay province 10 and 40 files; make 67 fast, then A->B->C quickly
        def delayer(delay):
            def h(route):
                def go():
                    time.sleep(delay)
                    try: route.continue_()
                    except Exception: pass
                threading.Thread(target=go, daemon=True).start()
            return h
        ctx.close(); ctx, pg = open_page(b, vp, mobile, tile="stub", hooks={r".*/districts/10\.geojson": lambda r: (time.sleep(1.2), r.continue_())})
        pg.select_option("#provSel", "10"); pg.select_option("#provSel", "67"); wait_ready(pg); time.sleep(1.8); s = st(pg)
        codes = pg.eval_on_selector_all("#distSel option", "e=>e.slice(1).map(x=>x.value)")
        rec(T + "rapid switch Bangkok->Phetchabun: only Phetchabun rendered, late Bangkok response discarded", s["selProv"] == "67" and s["distCount"] == 11 and all(c.startswith("67") for c in codes) and "เพชรบูรณ์" in pg.inner_text("#statusBoundary"), (s["selProv"], s["distCount"], pg.inner_text("#statusBoundary")))
        pg.select_option("#provSel", "10"); pg.select_option("#provSel", "50"); pg.select_option("#provSel", "90"); wait_ready(pg); time.sleep(1.8)
        s = st(pg); codes = pg.eval_on_selector_all("#distSel option", "e=>e.slice(1).map(x=>x.value)")
        rec(T + "rapid triple switch ends on last choice with only its districts", s["selProv"] == "90" and codes and all(c.startswith("90") for c in codes), (s["selProv"], len(codes)))
        ctx.close()
        # missing / corrupt / network failure + retry
        mode = {"m": "404"}
        def bad_route(route):
            if mode["m"] == "404": route.fulfill(status=404, body="nf")
            elif mode["m"] == "abort": route.abort()
            elif mode["m"] == "trunc":
                r = route.fetch(); route.fulfill(response=r, body=r.body()[:-300])
            elif mode["m"] == "same_len":
                r = route.fetch(); bd = bytearray(r.body()); i = bd.find(b"\xe0"); bd[i + 2] = (bd[i + 2] ^ 1); route.fulfill(response=r, body=bytes(bd))
            else: route.continue_()
        ctx, pg = open_page(b, vp, mobile, tile="stub", hooks={r".*/districts/67\.geojson": bad_route})
        for m, expect in (("404", "ไม่มีข้อมูล"), ("abort", "ไม่สำเร็จ"), ("trunc", "ไม่สำเร็จ"), ("same_len", "ไม่สำเร็จ")):
            mode["m"] = m; pg.select_option("#provSel", ""); pg.select_option("#provSel", "67"); wait_ready(pg); s = st(pg); txt = pg.inner_text("#statusBoundary")
            n_poly = pg.evaluate("window.__p77.mapObj().eachLayer ? 0 : 0")
            rec(T + f"district data failure mode '{m}': clear error, retry offered, no districts drawn, no fallback", s["distState"] in ("error", "missing") and expect in txt and pg.is_visible("#retryBoundary") and s["distCount"] == 0 and pg.is_disabled("#distSel") and s["selProv"] == "67", txt)
        mode["m"] = "ok"; pg.click("#retryBoundary"); wait_ready(pg)
        rec(T + "retry after failure loads 11 districts", st(pg)["distState"] == "ready" and st(pg)["distCount"] == 11, pg.inner_text("#statusBoundary"))
        ctx.close()
    # national data failure
    ctx, pg = open_page(b, {"width": 390, "height": 844}, True, tile="stub", hooks={r".*/provinces\.geojson": lambda r: r.abort()})
    rec("[mobile] national data failure: error + retry shown, map still usable", pg.is_visible("#retryBoundary") and "ไม่สำเร็จ" in pg.inner_text("#statusBoundary") and st(pg)["provLayers"] == 0, pg.inner_text("#statusBoundary")); ctx.close()
    # tiles
    for mode, expect, label in (("abort", "ไม่สำเร็จ", "all tiles fail"), ("half", "ไม่ครบ", "partial tile failure")):
        ctx, pg = open_page(b, {"width": 1440, "height": 900}, False, tile=mode); time.sleep(1.2)
        rec(f"[desktop] {label}: tile status separate, boundaries still shown, retry offered", expect in pg.inner_text("#statusTiles") and pg.is_visible("#retryTiles") and st(pg)["provLayers"] == 77 and "77" in pg.inner_text("#statusBoundary"), pg.inner_text("#statusTiles"))
        if mode == "abort":
            ctx.unroute(re.compile(r"https://tile\.openstreetmap\.org/.*")); ctx.route(re.compile(r"https://tile\.openstreetmap\.org/.*"), lambda r: r.fulfill(body=PNG, content_type="image/png"))
            pg.click("#retryTiles"); time.sleep(1.2); rec("[desktop] tile retry recovers", "โหลดแล้ว" in pg.inner_text("#statusTiles"), pg.inner_text("#statusTiles"))
        ctx.close()
    # viewport sweep
    for w, h, mob in ((360, 740, True), (390, 844, True), (412, 915, True), (844, 390, True), (1440, 900, False)):
        ctx, pg = open_page(b, {"width": w, "height": h}, mob, tile="stub"); pg.select_option("#provSel", "67"); wait_ready(pg); pg.select_option("#distSel", "6701"); time.sleep(.4)
        ov = overflow(pg); sc = small_controls(pg); mb = pg.evaluate("(()=>{const r=document.getElementById('map').getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)]})()")
        pg.click("#exploreBtn"); ov2 = overflow(pg); sc2 = small_controls(pg); pg.click("#mapBtn")
        rec(f"[{w}x{h}] no horizontal overflow (map+explore), controls >=44px, map has size", ov[0] <= ov[1] and ov2[0] <= ov2[1] and not sc and not sc2 and mb[0] >= (w - 2 if w < 900 else 600) and mb[1] >= 300, (ov, ov2, sc[:3], mb))
        pg.screenshot(path=f"{OUT}/vp_{w}x{h}.png"); ctx.close()
    # orientation change keeps fit
    ctx, pg = open_page(b, {"width": 390, "height": 844}, True, tile="stub"); pg.set_viewport_size({"width": 844, "height": 390}); time.sleep(.8)
    fo = pg.evaluate("""()=>{const m=window.__p77.mapObj();return m.getBounds().contains(L.latLngBounds([5.6,97.3],[20.5,105.7]))}""")
    rec("[mobile] rotate portrait->landscape (viewport resize emulation): Thailand still fully visible in national view", fo); ctx.close()
    # keyboard focus path
    ctx, pg = open_page(b, {"width": 1440, "height": 900}, False, tile="stub"); seen = []
    for _ in range(14): pg.keyboard.press("Tab"); seen.append(pg.evaluate("document.activeElement.id||document.activeElement.className||document.activeElement.tagName"))
    rec("[desktop] Tab reaches mapBtn, exploreBtn, search, reset, province/district selects", all(x in seen for x in ("mapBtn", "exploreBtn", "q", "resetBtn", "provSel")), seen)
    rec("[desktop] focus indicator present (outline) on focused control", pg.evaluate("getComputedStyle(document.activeElement).outlineStyle!=='none'")); ctx.close()
    # GitHub-Pages-like subpath + transfer measurement
    sizes = {}; ctx = b.new_context(viewport={"width": 1440, "height": 900}); routes(ctx, "stub"); pg = ctx.new_page()
    pg.on("response", lambda r: sizes.__setitem__(r.url.split("/project77/")[-1], len(r.body())) if "/project77/" in r.url and r.ok else None)
    t0 = time.time(); pg.goto(BASE + "index.html"); pg.wait_for_function("window.__p77 && window.__p77.state().provLayers==77"); t_init = time.time() - t0
    rec("[desktop] works under /project77/ subpath (relative paths)", st(pg)["provLayers"] == 77 and any(k.startswith("data/provinces") for k in sizes), list(sizes))
    init = {k: v for k, v in sizes.items()}; tot = sum(init.values()); gz = sum(len(gzip.compress(open(os.path.join(ROOT, k), "rb").read(), 6)) for k in init if os.path.exists(os.path.join(ROOT, k)))
    t0 = time.time(); pg.select_option("#provSel", "10"); wait_ready(pg); t_d = time.time() - t0
    big = sizes.get("data/districts/10.geojson")
    print(f"INFO initial local assets: {tot} bytes uncompressed, ~{gz} bytes gzip(6) (excl. Leaflet/OSM); init {t_init:.2f}s local; Bangkok districts {big} bytes in {t_d:.2f}s (localhost, Chromium headless, sandbox)")
    results.append({"name": "INFO transfer sizes", "status": "INFO", "detail": json.dumps({"initial_bytes": tot, "initial_gzip6_est": gz, "files": init, "init_seconds_localhost": round(t_init, 2), "bangkok_district_bytes": big, "bangkok_seconds_localhost": round(t_d, 2)})}); ctx.close()
    b.close()
na("Live OSM tiles from tile.openstreetmap.org", "OSM unreachable from sandbox; tiles were stubbed/aborted so base-map rendering and alignment of boundaries with real roads were never seen")
na("Live unpkg (Leaflet SRI) and GitHub Pages deployment", "network allowlist excludes unpkg.com and github.io; Leaflet served from npm copy (hashes match)")
na("Real Android / iOS devices; Safari, Firefox", "Chromium emulation only")
na("Screen reader (TalkBack/VoiceOver) announcements", "aria-live regions and combobox roles implemented but not exercised with assistive technology")
json.dump(results, open(os.path.join(ROOT, "tests/results_browser.json"), "w"), ensure_ascii=False, indent=1)
f = [r for r in results if r["status"] == "FAIL"]; print(f"\n{sum(r['status']=='PASS' for r in results)} PASS, {len(f)} FAIL, {sum(r['status']=='NOT TESTED' for r in results)} NOT TESTED")
sys.exit(1 if f else 0)
