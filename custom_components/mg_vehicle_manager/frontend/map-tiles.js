// Raster requests are on demand. Only the official HA tile endpoint receives its
// short-lived tile token; external services never receive HA credentials.
const OSM='https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const HA='/api/map_tiles/raster/{z}/{x}/{y}.png';
const MAX_ACTIVE=4, COOLDOWN=60_000;
const tokens=new WeakMap(), blocked=new Map(), queue=[];
let active=0;
const canceled=()=>new DOMException('Canceled','AbortError');
export function supportsHATiles(hass){
 const components=hass?.config?.components;
 if(Array.isArray(components)&&components.includes('map_tiles'))return true;
 const m=String(hass?.config?.version||'').match(/^(\d+)\.(\d+)/);
 return !!m&&(Number(m[1])>2026||(Number(m[1])===2026&&Number(m[2])>=9));
}
export function customTemplate(value){
 const t=String(value||'').trim();
 if(!['{z}','{x}','{y}'].every(p=>t.includes(p)))throw Error('Invalid template');
 const example=t.replaceAll('{z}','0').replaceAll('{x}','0').replaceAll('{y}','0');
 if(/[{}]/.test(example))throw Error('Unsupported placeholder');
 const u=new URL(example);
 if(u.protocol!=='https:'||u.username||u.password||u.hash)throw Error('HTTPS required');
 return t;
}
export function resolveTileSource(hass,prefs={}){
 let provider=prefs.map_provider||'auto';
 if(provider==='auto')provider=supportsHATiles(hass)?'ha':'osm';
 if(provider==='ha')return {id:'ha',template:HA,credit:'OpenStreetMap'};
 if(provider==='osm')return {id:'osm',template:OSM,credit:'OpenStreetMap'};
 if(provider==='custom'){
  try {
   const template=customTemplate(prefs.map_url);
   const credit=String(prefs.map_attribution||'').trim();
   if(!credit)throw Error('Attribution required');
   return {id:'custom',template,credit};
  }catch{return {id:'offline',invalid:true};}
 }
 return {id:'offline'};
}
export function tileURL(source,z,x,y){
 return source.template.replaceAll('{z}',String(z)).replaceAll('{x}',String(x)).replaceAll('{y}',String(y));
}
function timeout(promise,ms){
 let timer;
 return Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Timeout')),ms);})]).finally(()=>clearTimeout(timer));
}
async function tileToken(hass){
 if(!hass?.callWS)throw Error('HA tile authentication unavailable');
 const key=hass.connection||hass;
 let entry=tokens.get(key);
 if(entry&&Date.now()<entry.expires)return entry.promise;
 entry={expires:Date.now()+10*60_000};
 entry.promise=timeout(Promise.resolve().then(()=>hass.callWS({type:'map_tiles/access_token'})),10000).then(result=>{
  const token=typeof result==='string'?result:result?.token||result?.access_token;
  if(typeof token!=='string'||!token)throw Error('Invalid HA tile token');
  return token;
 }).catch(error=>{if(tokens.get(key)===entry)tokens.delete(key);throw error;});
 tokens.set(key,entry);
 return entry.promise;
}
function sourceKey(source){return source.id==='custom'?source.template:source.id;}
function pump(){
 while(active<MAX_ACTIVE&&queue.length){
  const job=queue.shift();
  if(job.signal.aborted){job.reject(canceled());continue;}
  active++;
  Promise.resolve().then(job.run).then(job.resolve,job.reject).finally(()=>{active--;pump();});
 }
}
// Keep the default HTTP cache policy. Do not fetch ahead or bypass cache.
export function loadTile(source,hass,z,x,y,signal){
 if(signal.aborted)return Promise.reject(canceled());
 const name=sourceKey(source);
 return new Promise((resolve,reject)=>{
  const run=async()=>{
   if(signal.aborted)throw canceled();
   if((blocked.get(name)||0)>Date.now())throw Error('Tile provider cooling down');
   const controller=new AbortController();
   const abort=()=>controller.abort();
   signal.addEventListener('abort',abort,{once:true});
   const timer=setTimeout(abort,12000);
   try {
    const headers={};
    if(source.id==='ha')headers['X-Map-Tiles-Token']=await tileToken(hass);
    if(signal.aborted||controller.signal.aborted)throw canceled();
    const response=await fetch(tileURL(source,z,x,y),{
     headers,signal:controller.signal,cache:'default',redirect:'error',
     credentials:source.id==='ha'?'same-origin':'omit',
     referrerPolicy:'strict-origin-when-cross-origin',
     mode:source.id==='ha'?'same-origin':'cors'
    });
    if(!response.ok)throw Error('Tile HTTP '+response.status);
    if(!/^image\/(png|jpeg|webp)(?:;|$)/i.test(response.headers.get('content-type')||''))throw Error('Not a raster tile');
    const blob=await response.blob();
    if(!blob.size||blob.size>4*1024*1024)throw Error('Invalid raster tile');
    return blob;
   }catch(error){
    if(!signal.aborted)blocked.set(name,Date.now()+COOLDOWN);
    throw error;
   }finally{
    clearTimeout(timer);signal.removeEventListener('abort',abort);
   }
  };
  queue.push({run,resolve,reject,signal});pump();
 });
}
