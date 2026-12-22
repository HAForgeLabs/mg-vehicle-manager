import vm from 'node:vm';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const frontend=new URL('../custom_components/mg_vehicle_manager/frontend/',import.meta.url);
const read=n=>fs.readFileSync(new URL(n,frontend),'utf8');
const classes={};
let requests=[],activeRequests=0,peak=0,respond=200,tokenCalls=0,contentType='image/png';
const fetch=async (url,options)=>{
 requests.push({url,options});activeRequests++;peak=Math.max(peak,activeRequests);
 try {await new Promise(r=>setTimeout(r,5));if(options.signal.aborted)throw new DOMException('Canceled','AbortError');return new Response(new Uint8Array([1,2,3]),{status:respond,headers:{'Content-Type':contentType}});}
 finally {activeRequests--;}
};
const ctx=vm.createContext({HTMLElement:class{},customElements:{get:k=>classes[k],define:(k,v)=>classes[k]=v},document:{createElement:()=>({style:{},remove(){},set src(v){this.onload?.();}})},URL,DOMException,AbortController,Response,fetch,setTimeout,clearTimeout});
vm.runInContext(read('map-tiles.js').replaceAll('export function','function')+'\n'+read('route-map.js').replace(/^import .*$/gm,'').replaceAll('export function','function'),ctx);
const {resolveTileSource,loadTile,customTemplate}=ctx;
const ha={config:{version:'2026.12.2'},callWS:async req=>{assert.equal(req.type,'map_tiles/access_token');tokenCalls++;return {token:'test-token'};}};
const old={config:{version:'2026.8.0'}};
assert.equal(resolveTileSource(ha,{}).id,'ha');assert.equal(resolveTileSource(old,{}).id,'osm');
assert.equal(resolveTileSource(ha,{map_provider:'offline'}).id,'offline');
assert.equal(resolveTileSource(ha,{map_provider:'custom',map_url:'http://example.test/{z}/{x}/{y}',map_attribution:'Credit'}).id,'offline');
assert.throws(()=>customTemplate('https://example.test/{z}/{x}/{y}/{token}'));
assert.throws(()=>customTemplate('https://user:pass@example.test/{z}/{x}/{y}'));
const valid=resolveTileSource(ha,{map_provider:'custom',map_url:'https://example.test/{z}/{x}/{y}.png?key=public',map_attribution:'Credit'});
assert.equal(valid.id,'custom');
const signal=()=>new AbortController().signal;
await Promise.all(Array.from({length:12},(_,i)=>loadTile(resolveTileSource(ha,{}),ha,5,i,i,signal())));
assert.equal(tokenCalls,1);assert.equal(peak,4);assert.ok(requests.every(r=>r.url.startsWith('/api/map_tiles/raster/')&&r.options.headers['X-Map-Tiles-Token']==='test-token'&&r.options.redirect==='error'));
requests=[];
await loadTile(resolveTileSource(old,{}),old,2,1,1,signal());
await loadTile(valid,ha,2,1,1,signal());
assert.ok(requests.every(r=>r.options.credentials==='omit'&&!r.options.headers['X-Map-Tiles-Token']&&r.options.referrerPolicy==='strict-origin-when-cross-origin'&&r.options.cache==='default'));
respond=403;
await assert.rejects(loadTile(resolveTileSource(old,{}),old,2,1,1,signal()),/403/);
const count=requests.length;
await assert.rejects(loadTile(resolveTileSource(old,{}),old,2,1,1,signal()),/cooling down/);
assert.equal(requests.length,count);
respond=200;contentType='text/html';
await assert.rejects(loadTile(valid,ha,2,1,1,signal()),/Not a raster/);
contentType='image/png';
const proto=classes['mg-route-map'].prototype;
function mockMap(source,width){
 const card=Object.create(proto);
 card.isConnected=true;card.source=source;card.hass=ha;card.tiles=new Map();card.language='ro';card.failed=false;card.status={};card.retry={};card.credit={};card.layer={hidden:true,append(){}};
 const cls=new Set(['schematic']);
 card.map={clientWidth:width,clientHeight:250,classList:{add:v=>cls.add(v),remove:v=>cls.delete(v)}};
 card.svg={innerHTML:'',setAttribute(){}};
 card.points=[['2026-01-01T10:00:00Z',10,10],['2026-01-01T10:00:18Z',10.001,10.001]];
 card.fit();
 return card;
}
respond=200;
for(const width of [390,1100]){
 const card=mockMap(resolveTileSource(ha,{}),width);
 await new Promise(r=>setTimeout(r,120));
 assert.equal(card.failed,false);assert.equal(card.layer.hidden,false);assert.ok(card.svg.innerHTML.includes('<circle'));
 card.clearTiles();
}
respond=403;
const failed=mockMap(resolveTileSource(ha,{}),1100);
await new Promise(r=>setTimeout(r,120));
assert.equal(failed.failed,true);assert.equal(failed.layer.hidden,true);assert.equal(failed.tiles.size,0);assert.ok(failed.svg.innerHTML.includes('<circle'));assert.match(failed.status.textContent,/nu este disponibilă/);
const before=requests.length;
const offline=mockMap(resolveTileSource(ha,{map_provider:'offline'}),390);
await new Promise(r=>setTimeout(r,20));
assert.equal(requests.length,before);assert.ok(offline.svg.innerHTML.includes('<circle'));assert.equal(offline.layer.hidden,true);
console.log('PASS tile source, token, 4-request limit, referrer, status 403, non-image, cooldown, desktop/mobile simulated rendering, offline');
