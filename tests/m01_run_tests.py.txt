import sys, json, re, threading, http.server, socketserver, functools, os
from playwright.sync_api import sync_playwright

ROOT = sys.argv[1]            # directory holding index.html (served over http)
OUT  = sys.argv[2]            # screenshot dir
os.makedirs(OUT, exist_ok=True)
VENDOR = '/home/claude/vendor/package/dist/'
TAG = '/home/claude/boundaries/'   # checkout of GeoThai/boundaries @ v2026.12.7

class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
H = functools.partial(Q, directory=ROOT)
socketserver.TCPServer.allow_reuse_address=True
srv = socketserver.TCPServer(('127.0.0.1', 8791), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

results=[]
def rec(name, ok, detail=''):
    results.append((name, 'PASS' if ok else 'FAIL', detail)); print(('PASS' if ok else 'FAIL'), '-', name, '|', detail)

def setup_routes(ctx, mode='ok', counters=None):
    counters = counters if counters is not None else {}
    def leaflet(route):
        u = route.request.url
        if u.endswith('leaflet.js'): route.fulfill(path=VENDOR+'leaflet.js', content_type='application/javascript')
        elif u.endswith('leaflet.css'): route.fulfill(path=VENDOR+'leaflet.css', content_type='text/css')
        elif '/images/' in u: route.fulfill(path=VENDOR+'images/'+u.split('/images/')[-1], content_type='image/png')
        else: route.abort()
    ctx.route(re.compile(r'https://unpkg\.com/leaflet@1\.9\.4/.*'), leaflet)
    def geo(route):
        counters['geo'] = counters.get('geo',0)+1
        if mode=='geo_fail': route.abort()
        elif mode=='geo_404': route.fulfill(status=404, body='nf')
        else: route.fulfill(path=TAG+'districts.geojson', content_type='application/json')
    ctx.route(re.compile(r'https://cdn\.jsdelivr\.net/gh/GeoThai/boundaries@v2026\.12\.7/districts\.geojson'), geo)
    def tile(route):
        counters.setdefault('tiles',[]).append(route.request.url); route.abort()   # real OSM unreachable here
    ctx.route(re.compile(r'https://tile\.openstreetmap\.org/.*'), tile)
    return counters

URL='http://127.0.0.1:8791/index.html'
EXPECT=['6701','6702','6703','6704','6705','6706','6707','6708','6709','6710','6711']
NAMES_TH={'6701':'เมืองเพชรบูรณ์','6702':'ชนแดน','6703':'หล่มสัก','6704':'หล่มเก่า','6705':'วิเชียรบุรี','6706':'ศรีเทพ','6707':'หนองไผ่','6708':'บึงสามพัน','6709':'น้ำหนาว','6710':'วังโป่ง','6711':'เขาค้อ'}

with sync_playwright() as p:
    b = p.chromium.launch()
    for label, vp, mobile in [('desktop',{'width':1440,'height':900},False),('mobile',{'width':390,'height':844},True)]:
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
        cnt = setup_routes(ctx)
        pg = ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append('console.'+m.type+': '+m.text) if m.type=='error' and 'tile.openstreetmap' not in m.text and 'ERR_FAILED' not in m.text else None)
        pg.goto(URL); pg.wait_for_function("document.getElementById('status').textContent.includes('ครบ') || document.getElementById('status').textContent.includes('ไม่สำเร็จ')", timeout=30000)
        st = pg.inner_text('#status')
        rec(f'[{label}] load: status', 'ครบ 11 อำเภอ' in st, st)
        n_opt = pg.eval_on_selector_all('#district option','e=>e.map(x=>[x.value,x.textContent])')
        rec(f'[{label}] dropdown: 11 districts + "all"', len(n_opt)==12 and [o[0] for o in n_opt[1:]]==EXPECT and all(NAMES_TH[o[0]]==o[1] for o in n_opt[1:]), str(len(n_opt)))
        paths = pg.eval_on_selector_all('#map path.leaflet-interactive','e=>e.length')
        rec(f'[{label}] 11 polygons drawn as SVG paths with real geometry', paths==11, f'paths={paths}')
        dlen = pg.eval_on_selector_all('#map path.leaflet-interactive','e=>e.map(x=>x.getAttribute("d").length)')
        rec(f'[{label}] each path has non-trivial geometry', all(d>200 for d in dlen), f'min d length={min(dlen)}')
        rec(f'[{label}] OSM attribution visible', pg.is_visible('.leaflet-control-attribution') and 'OpenStreetMap' in pg.inner_text('.leaflet-control-attribution'))
        rec(f'[{label}] footer credits visible', pg.is_visible('footer'), pg.inner_text('footer')[:80])
        rec(f'[{label}] tile requests formed (z/x/y)', any(re.search(r'/\d+/\d+/\d+\.png',u) for u in cnt.get('tiles',[])), f"{len(cnt.get('tiles',[]))} requests (tiles aborted: real OSM unreachable)")
        pg.screenshot(path=f'{OUT}/{label}-01-load.png')
        # overflow
        ov = pg.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
        rec(f'[{label}] no horizontal overflow', ov<=0, f'overflow={ov}')
        # zoom
        z0 = pg.evaluate('document.querySelector("#map path.leaflet-interactive").getBoundingClientRect().width')
        pg.click('.leaflet-control-zoom-in'); pg.wait_for_timeout(600)
        z1 = pg.evaluate('document.querySelector("#map path.leaflet-interactive").getBoundingClientRect().width')
        rec(f'[{label}] zoom-in button doubles polygon size', z0 and abs(z1/z0-2)<0.15, f'{z0:.1f}px -> {z1:.1f}px (x{z1/z0:.2f})')
        pg.click('.leaflet-control-zoom-out'); pg.wait_for_timeout(600)
        # pan by drag
        box = pg.locator('#map').bounding_box()
        c0 = pg.evaluate('(()=>{const e=document.querySelector(".leaflet-map-pane").style.transform;return e})()')
        pg.mouse.move(box['x']+box['width']/2, box['y']+box['height']/2); pg.mouse.down(); pg.mouse.move(box['x']+box['width']/2-120, box['y']+box['height']/2-60, steps=8); pg.mouse.up(); pg.wait_for_timeout(500)
        c1 = pg.evaluate('document.querySelector(".leaflet-map-pane").style.transform')
        rec(f'[{label}] pan by drag', c0!=c1, f'{c0} -> {c1}')
        # dropdown select
        pg.select_option('#district','6711'); pg.wait_for_timeout(900)
        pop = pg.inner_text('.leaflet-popup-content') if pg.locator('.leaflet-popup-content').count() else ''
        rec(f'[{label}] dropdown 6711 -> popup name', pop.strip()==NAMES_TH['6711'], repr(pop))
        pg.screenshot(path=f'{OUT}/{label}-02-khaokho.png')
        # explore switch & back
        pg.click('#exploreBtn'); pg.wait_for_timeout(200)
        rec(f'[{label}] Explore mode: map hidden, list shown', (not pg.is_visible('#map')) and pg.is_visible('#explore') and pg.locator('#list button').count()==11)
        pg.screenshot(path=f'{OUT}/{label}-03-explore.png')
        pg.click('#list button:nth-of-type(3)'); pg.wait_for_timeout(900)   # หล่มสัก
        pop = pg.inner_text('.leaflet-popup-content')
        rec(f'[{label}] Explore list button -> back to map + popup', pg.is_visible('#map') and not pg.is_visible('#explore') and pop.strip()==NAMES_TH['6703'], repr(pop))
        sz = pg.evaluate('(()=>{const e=document.querySelector("#map");return [e.clientWidth,e.clientHeight,document.querySelector(".leaflet-container").clientWidth]})()')
        rec(f'[{label}] map size valid after returning from Explore', sz[0]>200 and sz[1]>200 and sz[0]==sz[2], str(sz))
        pg.click('#exploreBtn'); pg.click('#mapBtn'); pg.wait_for_timeout(300)
        rec(f'[{label}] Map button returns to map', pg.is_visible('#map') and not pg.is_visible('#explore'))
        # "all districts"
        pg.select_option('#district',''); pg.wait_for_timeout(700)
        pg.screenshot(path=f'{OUT}/{label}-04-all.png')
        # visible names on map without interaction?
        vis_labels = pg.evaluate('document.querySelectorAll(".leaflet-tooltip").length')
        rec(f'[{label}] district names visible on map without hover/tap', vis_labels>=11, f'tooltips in DOM={vis_labels}')
        # tap targets
        small = pg.evaluate('[...document.querySelectorAll("header button, header select")].filter(e=>e.getBoundingClientRect().height<44).length')
        rec(f'[{label}] header controls >=44px high', small==0, f'{small} controls under 44px')
        pg.click('#exploreBtn'); pg.wait_for_timeout(150)
        small2 = pg.evaluate('[...document.querySelectorAll("#list button")].filter(e=>e.getBoundingClientRect().height<44).length')
        rec(f'[{label}] Explore list buttons >=44px high', small2==0, f'{small2} under 44px'); pg.click('#mapBtn')
        # tile failure feedback
        warn = pg.inner_text('#status')
        pg.wait_for_timeout(500); tw=pg.is_visible('#tilewarn'); rec(f'[{label}] user told when base-map tiles fail to load', tw, f'tilewarn visible={tw}')
        rec(f'[{label}] no JS errors', not errs, '; '.join(errs)[:200])
        ctx.close()
    # failure modes
    for mode in ['geo_fail','geo_404']:
        ctx=b.new_context(viewport={'width':390,'height':844}); setup_routes(ctx, mode); ctx.route(re.compile(r'http://127\.0\.0\.1:8791/data/.*'), lambda r:r.fulfill(status=404,body='x')); pg=ctx.new_page()
        pg.goto(URL); pg.wait_for_timeout(2500); st=pg.inner_text('#status')
        rec(f'[error:{mode}] clear error message shown', 'ไม่สำเร็จ' in st, st)
        pg.select_option('#district','') ; pg.click('#exploreBtn'); pg.click('#mapBtn')
        rec(f'[error:{mode}] UI still toggles without crashing', pg.is_visible('#map'))
        ctx.close()

    # data-source fallback & validation tests (fixed version only; harmless on original)
    import json as _j
    full=_j.load(open(TAG+'districts.geojson'))
    def short(route):
        d=_j.loads(open('/home/claude/fixed/data/districts-67.geojson').read()); d['features']=d['features'][:10]; route.fulfill(body=_j.dumps(d), content_type='application/json')
    def outside(route):
        d=_j.loads(open('/home/claude/fixed/data/districts-67.geojson').read()); d['features'][0]['geometry']['coordinates']=[[[0,0],[1,0],[1,1],[0,0]]]; route.fulfill(body=_j.dumps(d), content_type='application/json')
    def empty(route):
        d=_j.loads(open('/home/claude/fixed/data/districts-67.geojson').read()); d['features'][0]['geometry']={'type':'Polygon','coordinates':[]}; route.fulfill(body=_j.dumps(d), content_type='application/json')
    LOCAL=re.compile(r'http://127\.0\.0\.1:8791/data/districts-67\.geojson')
    for name,handler,remote_ok,expect in [
        ('local 404 -> falls back to pinned CDN', lambda r:r.fulfill(status=404,body='x'), True, 'ครบ 11'),
        ('local has only 10 districts -> rejected, CDN fallback used', short, True, 'ครบ 11'),
        ('local polygon outside Thailand -> rejected, CDN fallback used', outside, True, 'ครบ 11'),
        ('local empty geometry -> rejected, CDN fallback used', empty, True, 'ครบ 11'),
        ('local 10 districts AND CDN down -> clear error, no partial map', short, False, 'ไม่สำเร็จ')]:
        ctx=b.new_context(viewport={'width':390,'height':844}); setup_routes(ctx, 'ok' if remote_ok else 'geo_fail'); ctx.route(LOCAL, handler); pg=ctx.new_page()
        pg.goto(URL); pg.wait_for_timeout(2500); st=pg.inner_text('#status'); npaths=pg.eval_on_selector_all('#map path.leaflet-interactive','e=>e.length')
        ok = (expect in st) and (npaths==11 if remote_ok else npaths==0)
        rec('[data] '+name, ok, f'{st} | paths={npaths}'); ctx.close()
    # Leaflet CDN failure
    ctx=b.new_context(); ctx.route(re.compile(r'https://unpkg\.com/.*'), lambda r:r.abort()); ctx.route(re.compile(r'https://(cdn\.jsdelivr|tile\.openstreetmap)\..*'), lambda r:r.abort()); pg=ctx.new_page(); pg.goto(URL); pg.wait_for_timeout(2000)
    rec('[error:leaflet CDN down] clear error message', 'ไม่สำเร็จ' in pg.inner_text('#status'), pg.inner_text('#status')); ctx.close()
    b.close()
print('\nSUMMARY', sum(1 for r in results if r[1]=='PASS'), 'pass,', sum(1 for r in results if r[1]=='FAIL'), 'fail')
json.dump(results, open(f'{OUT}/results.json','w'), ensure_ascii=False, indent=1)
srv.shutdown()
