// Tesseract.js 7 browser worker, loaded lazily from this integration only.
const RECEIPT_LANGS=Object.freeze(["eng","ron","deu","fra","spa"]);
// The worker protocol is version-pinned; owning the worker lets us terminate it
// even if initialization or a slow device times out.
export async function recognizeReceiptBytes(bytes, onProgress=()=>{}, {base=new URL('./ocr-v7/',import.meta.url),timeout=90000,WorkerClass=globalThis.Worker,language="auto",mode=6,geometry=false}={}){
 if(!WorkerClass||typeof WebAssembly==='undefined')throw Error('Local OCR unavailable in this browser');
 const langs=RECEIPT_LANGS.includes(language)?[language]:[...RECEIPT_LANGS];
 const root=new URL(base);
 if(!root.pathname.endsWith('/'))throw Error('Invalid OCR asset path');
 const worker=new WorkerClass(new URL('worker.min.js',root).href);
 let pending=null,seq=0,stopped=false;
 const abort=message=>{if(pending){const p=pending;pending=null;p.reject(new Error(String(message||'OCR worker failed')));}};
 worker.onmessage=({data})=>{
  if(stopped||!pending||!data||data.jobId!==pending.id)return;
  if(data.status==='progress'){onProgress(data.data||{});return;}
  const p=pending;pending=null;
  if(data.status==='resolve')p.resolve(data.data);
  else p.reject(new Error(String(data.data||'OCR worker failed')));
 };
 worker.onerror=e=>abort(e.message);
 worker.onmessageerror=()=>abort('OCR worker communication failed');
 const job=(action,payload)=>new Promise((resolve,reject)=>{
  const id='receipt-'+(++seq);pending={id,resolve,reject};
  try{worker.postMessage({workerId:'mg-receipt',jobId:id,action,payload});}
  catch(e){pending=null;reject(e);}
 });
 const timer=setTimeout(()=>{stopped=true;abort('OCR timeout');worker.terminate();},timeout);
 try{
  await job('load',{options:{lstmOnly:true,corePath:root.href,logging:false}});
  await job('loadLanguage',{langs,options:{langPath:root.href,cacheMethod:'none',gzip:true,lstmOnly:true}});
  await job('initialize',{langs,oem:1,config:{}});
  await job('setParameters',{params:{tessedit_pageseg_mode:String(mode===11?11:6),user_defined_dpi:'150'}});
  const result=await job('recognize',{image:bytes,options:{},output:{text:true,tsv:geometry}});
  return {text:String(result?.text||'').slice(0,8000),confidence:typeof result?.confidence==='number'?result.confidence:null,...(geometry?{rows:receiptRows(result?.tsv)}:{})};
 }finally{clearTimeout(timer);stopped=true;worker.terminate();}
}

async function prepareReceiptImage(source){
 // Use the original receipt instead of the smaller WebP used for storage.
 // Normalize to an opaque, bounded PNG for small type on long receipts.
 const url=typeof source==='string'?source:URL.createObjectURL(source);
 try{
  const img=new Image();img.src=url;await img.decode();
  const w=img.naturalWidth,h=img.naturalHeight;
  if(!w||!h||w*h>40000000)throw Error('Invalid receipt image dimensions');
  const scale=Math.min(2400/Math.max(w,h),Math.sqrt(6000000/(w*h)),Math.max(1,1400/Math.max(w,h)));
  const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(w*scale));canvas.height=Math.max(1,Math.round(h*scale));
  const ctx=canvas.getContext('2d',{alpha:false});
  ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.imageSmoothingQuality='high';ctx.drawImage(img,0,0,canvas.width,canvas.height);
  const blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Could not prepare receipt')),'image/png'));
  const bytes=new Uint8Array(await blob.arrayBuffer());
  canvas.width=1;canvas.height=1;
  return bytes;
 }finally{if(typeof source!=='string')URL.revokeObjectURL(url);}
}

// TSV contains local word geometry. Compress into small line fragments,
// splitting large horizontal gaps between unrelated card/table columns.
// Coordinates use a single scale so aspect ratio and relative gaps survive.
export function receiptRows(tsv){
 if(typeof tsv!=='string')return [];
 let width=0,height=0;const groups=new Map();
 for(const line of tsv.split(/\r?\n/)){
  const a=line.split('\t');if(a.length<12)continue;
  const [level,page,block,paragraph,row,,x,y,w,h,conf]=a.slice(0,11).map(Number);
  if(level===1){width=Math.max(width,w);height=Math.max(height,h);continue;}
  if(level!==5||!Number.isFinite(conf)||conf<12||![x,y,w,h].every(Number.isFinite)||w<=0||h<=0)continue;
  const text=a.slice(11).join(' ').trim();if(!text)continue;
  const key=[page,block,paragraph,row].join(':');
  if(!groups.has(key))groups.set(key,[]);
  groups.get(key).push({text,x,y,w,h});
  width=Math.max(width,x+w);height=Math.max(height,y+h);
 }
 const scale=1000/Math.max(width,height);if(!Number.isFinite(scale))return [];
 const fragments=[];
 for(const words of groups.values()){
  words.sort((a,b)=>a.x-b.x);let acc=[];
  const flush=()=>{if(!acc.length)return;
   const x=Math.min(...acc.map(a=>a.x)),y=Math.min(...acc.map(a=>a.y)),r=Math.max(...acc.map(a=>a.x+a.w)),b=Math.max(...acc.map(a=>a.y+a.h));
   const text=acc.map(a=>a.text).join(' ').slice(0,180);
   const coords=[Math.round(x*scale),Math.round(y*scale),Math.max(1,Math.round((r-x)*scale)),Math.max(1,Math.round((b-y)*scale))].map(n=>Math.max(0,Math.min(1000,n)));
   fragments.push([text,...coords]);acc=[];
  };
  for(const word of words){
   const prev=acc.at(-1);
   // Columns and card values have significantly more separation than words.
   if(prev&&word.x-prev.x-prev.w>Math.max(12,1.35*Math.min(prev.h,word.h)))flush();
   acc.push(word);
  }
  flush();
 }
 return fragments.sort((a,b)=>a[2]-b[2]||a[1]-b[1]).slice(0,200);
}

// Language hints come from words actually recognized on the receipt. The
// manual language selector continues to restrict all passes to its model.
export function receiptLanguage(text){
 const f=String(text||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const patterns={
  deu:/\b(?:lade\w+|gesamt\w*|kosten\w*|rechnung\w*|betrag|energie\w*|zahlung\w*|strasse|dauer|danke|geschatzte|strom\w*|beginn|fahrzeug|abstecken|beendet|trennen)\b/g,
  fra:/\b(?:recharge\w*|facture\w*|montant|duree|debut|borne|fournie|merci|heure|prix|livree)\b/g,
  spa:/\b(?:recarga\w*|carga\w*|importe|duracion|inicio|factura|gracias|energia|precio|hasta|suministrada)\b/g,
  ron:/\b(?:incarcare\w*|incarcata|chitanta|factura|durata|sesiune|platit|suma|furnizata|inceput|sfarsit|lei)\b/g,
  eng:/\b(?:charging|charged|charge|receipt|amount|paid|duration|operator|consumption|delivered|energy|thanks|session|payment)\b/g
 };
 const scores=Object.entries(patterns).map(([lang,re])=>[lang,new Set(f.match(re)||[]).size]).sort((a,b)=>b[1]-a[1]);
 return scores[0][1]>=2&&scores[0][1]>scores[1][1]?scores[0][0]:null;
}

// A bounded set of independent readings: multiline receipt, sparse cards,
// then one targeted model when the text provides enough language evidence.
export async function recognizeReceiptCandidates(bytes,onProgress=()=>{},options={}){
 const language=options.language||'auto',auto=!RECEIPT_LANGS.includes(language);
 const total=auto?3:2,passes=[],deadline=Date.now()+(options.timeout??90000);
 let error=null,attempt=0;
 const read=async(lang,mode)=>{
  const left=deadline-Date.now();if(left<=0)return;
  attempt++;
  try{
   const result=await recognizeReceiptBytes(bytes,p=>onProgress({...p,attempt,total}),{...options,language:lang,mode,geometry:true,timeout:left});
   if(result.text.trim()&&(result.confidence===null||result.confidence>=35))passes.push({...result,mode,language:lang});
  }catch(e){error=e;}
 };
 await read(language,6);
 await read(language,11);
 if(auto){
  const targeted=receiptLanguage(passes.map(p=>p.text).join('\n'));
  if(targeted)await read(targeted,6);
 }
 if(!passes.length){if(error)throw error;return {text:'',confidence:null,passes:[],attempts:attempt};}
 return {...passes[0],passes,attempts:attempt};
}

export async function recognizeReceipt(source,onProgress,options){
 return recognizeReceiptCandidates(await prepareReceiptImage(source),onProgress,options);
}
