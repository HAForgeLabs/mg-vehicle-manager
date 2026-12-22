// Local Web Mercator viewer; no remote executable code.
import {resolveTileSource,loadTile} from './map-tiles.js?v=1.0.0';
const project=(lat,lon,z)=>{const n=256*2**z;const a=Math.max(-85.05112878,Math.min(85.05112878,lat))*Math.PI/180;return [(lon+180)/360*n,(1-Math.asinh(Math.tan(a))/Math.PI)/2*n];};
export function routePoints(points){return (points||[]).filter(p=>Array.isArray(p)&&Number.isFinite(p[1])&&Number.isFinite(p[2])&&Math.abs(p[1])<=85.05112878&&Math.abs(p[2])<=180&&Number.isFinite(Date.parse(p[0])));}
export function fitRoute(points,w,h){for(let z=18;z>=2;z--){const a=points.map(p=>project(p[1],p[2],z));const xs=a.map(p=>p[0]),ys=a.map(p=>p[1]);const l=Math.min(...xs),r=Math.max(...xs),t=Math.min(...ys),b=Math.max(...ys);if((r-l<=w-60&&b-t<=h-60)||z===2)return {z,x:(l+r)/2,y:(t+b)/2};}}
class MGRouteMap extends HTMLElement{
 constructor(){super();this.attachShadow({mode:'open'});this.tiles=new Map();this.pointers=new Map();}
 t(ro,en,de){return this.language==='ro'?ro:this.language==='de'?de:en;}
 connectedCallback(){
  this.source=resolveTileSource(this.hass,this.preferences);
  this.failed=false;this.view=null;
  this.shadowRoot.innerHTML=`<style>:host{display:block;margin:8px 0}
 .map{height:340px;position:relative;overflow:hidden;background:var(--secondary-background-color,#e4ebe7);touch-action:none;overscroll-behavior:contain;user-select:none;cursor:grab;border-radius:12px}
 .map.inline{height:240px;touch-action:pan-y}.map.expanded{height:70vh;min-height:340px}
 .map.schematic{background-image:linear-gradient(90deg,#82928a23 1px,transparent 1px),linear-gradient(#82928a23 1px,transparent 1px);background-size:24px 24px}
 .tiles,svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.tiles img{position:absolute;width:256px;height:256px;max-width:none}
 .controls{display:flex;gap:8px;margin:8px 0;flex-wrap:wrap}button{font:inherit;padding:8px 13px;border:1px solid #999;border-radius:8px;background:var(--card-background-color,#fff);color:var(--primary-text-color,#222)}
 .credit{position:absolute;bottom:0;right:0;background:#fff;color:#222;font:11px sans-serif;padding:4px;z-index:2;max-width:90%;overflow-wrap:anywhere}.credit a{color:#174c72}.hint,.status{font-size:12px;margin:8px 0;display:block}.status:empty{display:none}[hidden]{display:none!important}</style>
 <div class="controls"><button id="plus" aria-label="${this.t('Mărește','Zoom in','Vergrößern')}">+</button><button id="minus" aria-label="${this.t('Micșorează','Zoom out','Verkleinern')}">−</button><button id="fit">${this.t('Încadrează traseul','Fit route','Route einpassen')}</button><button id="expand">${this.t('Extinde harta','Expand map','Karte erweitern')}</button><button id="retry" hidden>${this.t('Reîncearcă harta','Retry map','Karte erneut laden')}</button></div>
 <div class="map schematic"><div class="tiles" hidden></div><svg xmlns="http://www.w3.org/2000/svg"></svg><div class="credit" hidden></div></div>
 <small class="status" role="status"></small><small class="hint">${this.t('Verde: primul punct GPS · roșu: ultimul punct GPS. Golurile GPS nu sunt completate.','Green: first GPS point · red: last GPS point. GPS gaps are not filled.','Grün: erster GPS-Punkt · Rot: letzter GPS-Punkt. GPS-Lücken werden nicht ergänzt.')}</small>`;
  const q=s=>this.shadowRoot.querySelector(s);
  this.map=q('.map');if(this.inline)this.map.classList.add('inline');this.layer=q('.tiles');this.svg=q('svg');this.status=q('.status');this.credit=q('.credit');this.retry=q('#retry');
  if(this.source.id==='custom'){this.credit.textContent=this.source.credit;}
  else{this.credit.innerHTML='© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a> · <a href="https://www.openstreetmap.org/fixthemap" target="_blank" rel="noopener noreferrer">'+this.t('Raportează o eroare','Report a map issue','Kartenfehler melden')+'</a>';}
  this.setStatus();
  q('#plus').onclick=()=>this.zoom(1);q('#minus').onclick=()=>this.zoom(-1);q('#fit').onclick=()=>this.fit();q('#expand').onclick=()=>{this.map.classList.toggle('expanded');this.map.style.touchAction=this.map.classList.contains('expanded')?'none':(this.inline?'pan-y':'none');this.fit();};
  this.retry.onclick=()=>{this.failed=false;this.retry.hidden=true;this.setStatus();this.draw();};
  const point=e=>{const r=this.map.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top];};
  this.map.onpointerdown=e=>{if(e.target.closest('a')||!this.view||(this.inline&&!this.map.classList.contains('expanded')&&e.pointerType==='touch'))return;e.preventDefault();e.stopPropagation();this.pointers.set(e.pointerId,point(e));this.map.setPointerCapture(e.pointerId);};
  this.map.onpointermove=e=>{if(!this.pointers.has(e.pointerId)||!this.view)return;e.preventDefault();e.stopPropagation();const before=[...this.pointers.values()];const old=this.pointers.get(e.pointerId);const next=point(e);this.pointers.set(e.pointerId,next);if(this.pointers.size===1){this.view.x+=old[0]-next[0];this.view.y+=old[1]-next[1];this.draw();}else if(this.pointers.size===2){const [a,b]=before,[c,d]=[...this.pointers.values()];const prev=Math.hypot(a[0]-b[0],a[1]-b[1]),dist=Math.hypot(c[0]-d[0],c[1]-d[1]);if(prev>4&&dist>4)this.zoom(Math.log2(dist/prev),[(a[0]+b[0])/2,(a[1]+b[1])/2],[(c[0]+d[0])/2,(c[1]+d[1])/2]);}};
  const release=e=>this.pointers.delete(e.pointerId);this.map.onpointerup=this.map.onpointercancel=this.map.onlostpointercapture=release;
  for(const name of ['touchstart','touchmove'])this.map.addEventListener(name,e=>{if(!e.target.closest('a')&&(!this.inline||this.map.classList.contains('expanded'))){if(e.cancelable)e.preventDefault();e.stopPropagation();}},{passive:false});
  this.resize=new ResizeObserver(()=>{if(!this.view)this.fit();else this.draw();});this.resize.observe(this.map);this.fit();
 }
 disconnectedCallback(){this.resize?.disconnect();this.clearTiles();this.pointers.clear();}
 setStatus(){
  if(this.failed){this.status.textContent=this.t('Harta stradală nu este disponibilă. Traseul GPS rămâne vizibil. Verifică sursa în Setări → Hărți; poți reîncerca după un minut.','Street map unavailable. The GPS route remains visible. Check Settings → Maps; retry after a minute.','Straßenkarte nicht verfügbar. Die GPS-Route bleibt sichtbar. Einstellungen → Karten prüfen; nach einer Minute erneut versuchen.');this.retry.hidden=false;}
  else if(this.source.id==='offline'){this.status.textContent=this.source.invalid?this.t('Sursă de hartă nevalidă; verifică Setări → Hărți.','Invalid map source; check Settings → Maps.','Ungültige Kartenquelle; Einstellungen → Karten prüfen.'):this.t('Schiță GPS locală · fără solicitări de hartă.','Local GPS outline · no map requests.','Lokale GPS-Skizze · keine Kartenanfragen.');}
  else this.status.textContent=this.t('Se încarcă harta…','Loading map…','Karte wird geladen…');
 }
 removeTile(key,tile){tile.controller.abort();tile.im.remove();if(tile.url)URL.revokeObjectURL(tile.url);this.tiles.delete(key);}
 clearTiles(){for(const [key,tile] of this.tiles)this.removeTile(key,tile);if(this.layer)this.layer.hidden=true;if(this.credit)this.credit.hidden=true;if(this.map)this.map.classList.add('schematic');}
 fail(){if(!this.isConnected||this.failed)return;this.failed=true;this.clearTiles();this.setStatus();}
 ready(){
  if(this.failed||!this.tiles.size||[...this.tiles.values()].some(t=>!t.ready))return;
  this.map.classList.remove('schematic');this.layer.hidden=false;this.credit.hidden=false;this.status.textContent='';
 }
 fit(){if(!this.map||!this.points?.length||this.map.clientWidth<1)return;this.view=fitRoute(this.points,this.map.clientWidth,this.map.clientHeight);this.draw();}
 zoom(d,from,to){if(!this.view)return;const cx=this.map.clientWidth/2,cy=this.map.clientHeight/2;from=from||[cx,cy];to=to||from;const z=Math.max(2,Math.min(19,this.view.z+d));const f=2**(z-this.view.z);this.view={z,x:(this.view.x+from[0]-cx)*f-to[0]+cx,y:(this.view.y+from[1]-cy)*f-to[1]+cy};this.draw();}
 draw(){
  if(!this.isConnected||!this.view||!this.points?.length)return;
  const {z,x,y}=this.view,w=this.map.clientWidth,h=this.map.clientHeight,ox=x-w/2,oy=y-h/2,tz=Math.floor(z),size=256*2**(z-tz),n=2**tz;
  if(!w||!h)return;
  const p=this.points.map(v=>{const a=project(v[1],v[2],z);return [a[0]-ox,a[1]-oy];});
  const d=p.map((v,i)=>`${i&&Date.parse(this.points[i][0])-Date.parse(this.points[i-1][0])<=120000?'L':'M'}${v[0]} ${v[1]}`).join(' ');
  this.svg.setAttribute('viewBox',`0 0 ${w} ${h}`);
  this.svg.innerHTML=`<path d="${d}" stroke="white" stroke-width="8" fill="none" stroke-linejoin="round"/><path d="${d}" stroke="#087e69" stroke-width="5" fill="none" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${p[0][0]}" cy="${p[0][1]}" r="7" fill="#169b65" stroke="white" stroke-width="2"/><circle cx="${p.at(-1)[0]}" cy="${p.at(-1)[1]}" r="7" fill="#d94343" stroke="white" stroke-width="2"/>`;
  if(this.failed||this.source.id==='offline')return;
  const needed=new Map();
  for(let i=Math.floor(ox/size);i<=Math.floor((ox+w-0.01)/size);i++)for(let j=Math.floor(oy/size);j<=Math.floor((oy+h-0.01)/size);j++){if(j<0||j>=n)continue;needed.set(`${tz}/${i}/${j}`,[i,j]);}
  for(const [key,tile] of this.tiles)if(!needed.has(key))this.removeTile(key,tile);
  for(const [key,[i,j]] of needed){
   let tile=this.tiles.get(key);
   if(!tile){
    const im=document.createElement('img');im.alt='';im.draggable=false;
    const controller=new AbortController();tile={im,controller,ready:false};this.tiles.set(key,tile);this.layer.append(im);
    loadTile(this.source,this.hass,tz,((i%n)+n)%n,j,controller.signal).then(blob=>{
     if(controller.signal.aborted||!this.isConnected)return;
     tile.url=URL.createObjectURL(blob);im.onload=()=>{if(controller.signal.aborted)return;tile.ready=true;this.ready();};im.onerror=()=>{if(!controller.signal.aborted)this.fail();};im.src=tile.url;
    }).catch(()=>{if(!controller.signal.aborted)this.fail();});
   }
   tile.im.style.width=`${size}px`;tile.im.style.height=`${size}px`;tile.im.style.left=`${i*size-ox}px`;tile.im.style.top=`${j*size-oy}px`;
  }
  if([...this.tiles.values()].some(t=>!t.ready)){this.layer.hidden=true;this.credit.hidden=true;this.map.classList.add('schematic');this.setStatus();}
  this.ready();
 }
}
if(!customElements.get('mg-route-map'))customElements.define('mg-route-map',MGRouteMap);
