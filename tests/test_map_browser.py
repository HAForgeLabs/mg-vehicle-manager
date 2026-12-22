"""Opt-in browser integration test (python tests/test_map_browser.py).
Uses synthetic GPS and stub tile responses; never contacts a map provider.
Requires Playwright and Chromium (CHROMIUM env var or browser on PATH).
"""
import http.server
import json
import os
import pathlib
import shutil
import struct
import threading
import time
import zlib
from functools import partial

ROOT=pathlib.Path(__file__).resolve().parents[1]
FRONTEND=ROOT/'custom_components/mg_vehicle_manager/frontend'

def png():
    def chunk(tag, data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',256,256,8,2,0,0,0))+chunk(b'IDAT',zlib.compress((b'\0'+b'\xdd\xeb\xe2'*256)*256))+chunk(b'IEND',b'')

HTML="""<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:8px}mg-route-map{width:100%}</style><div id="mount"></div><script type=module>
import './route-map.js?v=1.0.0';
window.calls=[];
window.mount=(provider, inline=false, version='2026.12.2')=>{
 let map=document.createElement('mg-route-map');
 map.hass={config:{version},callWS:async req=>{calls.push(req);return {token:'test-tile-token'}}};
 map.preferences={map_provider:provider,map_url:'https://example.invalid/tiles/{z}/{x}/{y}.png',map_attribution:'Example tiles'};
 map.language='ro';map.inline=inline;
 map.points=[['2026-01-01T10:00:00Z',10,10],['2026-01-01T10:00:18Z',10.001,10.001],['2026-01-01T10:00:35Z',10.008,10.012]];
 document.querySelector('#mount').replaceChildren(map);
}
</script>"""
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        if self.path=='/':
            content=HTML.encode();self.send_response(200);self.send_header('Content-type','text/html');self.end_headers();self.wfile.write(content)
        else: super().do_GET()

def main():
    from playwright.sync_api import sync_playwright
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(FRONTEND)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{server.server_port}'
    cases=[
        ('auto', 200, False, 'ha', '2026.12.2'),
        ('auto', 200, True, 'ha', '2026.12.2'),
        ('ha', 403, False, 'ha', '2026.12.2'),
        ('auto', 200, False, 'osm', '2026.8.0'),
        ('osm', 403, False, 'osm', '2026.12.2'),
        ('custom', 200, False, 'custom', '2026.12.2'),
        ('offline', 200, True, None, '2026.12.2'),
    ]
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or shutil.which('chromium'),args=['--no-sandbox'])
            for provider,status,mobile,expected,version in cases:
                context=browser.new_context(viewport={'width':390 if mobile else 1100,'height':800},is_mobile=mobile,has_touch=mobile)
                page=context.new_page()
                requests=[];errors=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                def intercept(route):
                    req=route.request
                    headers=req.all_headers()
                    requests.append((req.url,headers))
                    route.fulfill(status=status,content_type='image/png',body=png(),headers={'access-control-allow-origin':'*','cache-control':'max-age=600'})
                page.route('**/api/map_tiles/raster/**',intercept)
                page.route('https://tile.openstreetmap.org/**',intercept)
                page.route('https://example.invalid/**',intercept)
                page.goto(origin)
                page.wait_for_function('typeof window.mount === "function"')
                page.evaluate('args=>window.mount(...args)',[provider,mobile,version])
                loc=page.locator('mg-route-map')
                page.wait_for_function('document.querySelector("mg-route-map").shadowRoot.querySelector("svg path")')
                if expected and status==200:
                    loc.locator('.tiles').wait_for(state='visible')
                    assert loc.locator('.credit').is_visible()
                    assert loc.locator('.status').inner_text()==''
                    assert requests
                    for url,headers in requests:
                        assert (('/api/map_tiles/raster/' in url)==(expected=='ha')),(expected,url)
                        if expected=='ha':assert headers.get('x-map-tiles-token')=='test-tile-token'
                        else:
                            assert 'x-map-tiles-token' not in headers
                            assert headers.get('referer','').startswith(origin)
                    assert len(page.evaluate('calls'))==(1 if expected=='ha' else 0)
                    # Zoom remains functional and the overlay never disappears.
                    loc.locator('#plus').click()
                    loc.locator('.tiles').wait_for(state='visible')
                elif expected:
                    loc.locator('#retry').wait_for(state='visible')
                    assert not loc.locator('.tiles').is_visible()
                    assert 'nu este disponibilă' in loc.locator('.status').inner_text()
                    assert len(requests)<=4, len(requests) # first error stops pending work
                    count=len(requests)
                    loc.locator('#plus').click()
                    page.wait_for_timeout(150)
                    assert len(requests)==count
                else:
                    page.wait_for_timeout(150)
                    assert not requests
                    assert 'fără solicitări' in loc.locator('.status').inner_text()
                assert loc.locator('svg circle').count()==2
                assert not errors,errors
                print(f'PASS {provider=} {status=} {mobile=} {len(requests)=}')
                context.close()
            browser.close()
    finally: server.shutdown()
if __name__=='__main__':main()
