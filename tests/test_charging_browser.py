"""Opt-in real Chromium UI test using a fake HA connection."""
import http.server, threading, functools, pathlib, os, shutil
ROOT=pathlib.Path(__file__).resolve().parents[1]
FRONTEND=ROOT/'custom_components/mg_vehicle_manager/frontend'
HTML="""<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:0}mg-vehicle-card{display:block;width:100%}</style><mg-vehicle-card></mg-vehicle-card><script type=module>
import './mg-vehicle-card.js';
const t=new Date().toISOString();
window.data={preferences:{language:'ro',setup_complete:true},cars:[{id:'car',name:'MG4 Urban',model:'MG4 EV URBAN',entities:{}}],catalog:[],health:{status:'ready'},programs:[],capacities:{car:52.8},charges:[{id:'first',car:'car',origin:'mg',kind:'home',start_ts:new Date(Date.now()-3600000).toISOString(),end_ts:t,soc_start_pct:30,soc_end_pct:80,energy_added_kWh:26.4,method:'soc',wall_kwh:29.7,grid_kwh:9.7,solar_kwh:10,battery_kwh:10,currency:'RON',paid_cost:9.8}]};
window.calls=[];
const c=document.querySelector('mg-vehicle-card');c.setConfig({});c.tab='charging';c.hass={language:'ro',config:{time_zone:'Europe/Bucharest',currency:'RON'},states:{},callWS:async req=>{
 calls.push(req);
 if(req.type.endsWith('/get'))return structuredClone(data);
 if(req.type.endsWith('/charge_session')){
  if(req.operation==='save'){let row=data.charges.find(x=>x.id===req.session.id);if(!row){row={id:'manual',car:'car',origin:'manual'};data.charges.push(row)}Object.assign(row,req.session);return structuredClone(row)}
  if(req.operation==='ocr_text')return {status:'ok',suggestions:{wall_kwh:20.5,paid_cost:9.4,currency:'EUR',start_ts:'2026-08-07T10:00',end_ts:'2026-08-07T10:30'}};
  if(req.operation==='receipt_save')return {id:req.session.id,has_receipt:true};
 }
 if(req.type.endsWith('/charge_settings')){data.charge_settings={car:req.settings};return req.settings}
 return {};
}};
</script>"""
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=='/':
            b=HTML.encode();self.send_response(200);self.send_header('Content-type','text/html');self.end_headers();self.wfile.write(b)
        else:super().do_GET()
def main():
    from playwright.sync_api import sync_playwright
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(FRONTEND)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM') or shutil.which('chromium'),args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':390,'height':844})
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(f'http://127.0.0.1:{server.server_port}')
        page.locator('[data-charge-new]').wait_for()
        assert '29,7' in page.locator('mg-vehicle-card').evaluate('(e)=>e.shadowRoot.textContent')
        page.locator('[data-charge-new]').click()
        # Actual browser worker loads local Spanish data and sends recognized
        # text to the fake HA connection. No remote endpoints are required.
        assert page.locator('#charge-ocr-language').input_value()=='auto'
        page.locator('#charge-ocr-language').select_option('spa')
        page.locator('#charge-receipt').set_input_files(str(ROOT/'tests/fixtures/synthetic_receipt_spa.png'))
        page.wait_for_function("calls.some(c=>c.operation==='ocr_text')",timeout=60000)
        page.wait_for_function("document.querySelector('mg-vehicle-card').shadowRoot.querySelector('[name=wall_kwh]').value==='20.5'",timeout=60000)
        assert page.evaluate("calls.find(c=>c.operation==='ocr_text').text.includes('Energía')")
        assert page.locator('#charge-session-form [name=currency]').input_value()=='EUR'
        page.locator('#charge-session-form [name=start_ts]').fill('2026-12-19T08:00')
        page.locator('#charge-session-form [name=end_ts]').fill('2026-12-19T09:00')
        page.locator('#charge-session-form [name=station]').fill('Stație test')
        page.locator('#charge-session-form [name=kind]').select_option('public')
        page.locator('#charge-session-form [name=wall_kwh]').fill('20')
        page.locator('#charge-session-form [name=paid_cost]').fill('0')
        page.locator('#charge-session-form [name=currency]').fill('RON')
        page.locator('#charge-session-form button[type=submit]').click()
        page.locator('#charge-session-form').wait_for(state='detached')
        assert page.get_by_text('Stație test',exact=True).count()==1
        assert page.evaluate('data.charges.find(r=>r.id==="manual").paid_cost')=='0'
        page.locator('.charge-overflow summary').click()
        page.locator('[data-charge-config]').click()
        page.locator('#charge-config-form [name=notify]').uncheck()
        page.locator('#charge-config-form button[type=submit]').click()
        page.locator('#charge-config-form').wait_for(state='detached')
        assert page.evaluate('data.charge_settings.car.notify')==False
        # Filters are collapsed by default and reset without losing history.
        page.locator('[data-charge-filters]').click()
        page.locator('[name=charge_type_filter]').select_option('DC')
        assert page.locator('[data-charge-filters]').inner_text().endswith('1')
        page.locator('[data-charge-filter-reset]').click()
        page.locator('[data-charge-filters]').click()
        assert page.locator('#charge-filter-panel').count()==0
        page.locator('[name=charge_period]').select_option('all')
        assert page.locator('[name=charge_period]').input_value()=='all'
        # Both mobile and desktop retain all controls within the card.
        for width in (390,1200):
            page.set_viewport_size({'width':width,'height':850})
            page.locator('[data-charge-new]').wait_for()
            dims=page.locator('mg-vehicle-card').evaluate('(e)=>({width:e.clientWidth,scroll:e.scrollWidth})')
            assert dims['scroll']<=dims['width']+2,dims
            boxes=page.locator('.charge-dashboard-header').evaluate('e=>[...e.children].map(c=>c.getBoundingClientRect().toJSON())')
            assert len(boxes)==3
            if width>=740:assert abs(boxes[1]['y']-boxes[2]['y'])<8,boxes
            else:assert boxes[2]['top']>=boxes[1]['bottom'],boxes
            if os.environ.get('CHARGE_SCREENSHOTS'):page.screenshot(path=f'/tmp/mg-charge-{width}.png')
        assert not errors,errors
        browser.close()
    server.shutdown()
    print('PASS charging browser mobile/desktop, manual entry and preferences')
if __name__=='__main__':main()
