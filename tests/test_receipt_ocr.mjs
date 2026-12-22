import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
const dir=fileURLToPath(new URL('../custom_components/mg_vehicle_manager/frontend/ocr-v7/',import.meta.url));
const src=fs.readFileSync(new URL('../custom_components/mg_vehicle_manager/frontend/receipt-ocr.js',import.meta.url),'utf8');
const {recognizeReceiptBytes,recognizeReceiptCandidates,receiptRows,receiptLanguage}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
// Emulate the browser's worker scope (not the Node Tesseract.js adapter).
// Every resource is resolved to the actual packaged static asset.
const requests=[];
class BrowserWorker {
 constructor(url){
  const base='https://ha.test/mg_vehicle_manager_static/ocr-v7/';
  const read=(u)=>{const a=new URL(u,base);assert.equal(a.origin,'https://ha.test');assert.ok(a.pathname.startsWith('/mg_vehicle_manager_static/ocr-v7/'));const name=a.pathname.split('/').at(-1);requests.push(name);return fs.readFileSync(path.join(dir,name));};
  const context=vm.createContext({
   console,URL,TextEncoder,TextDecoder,WebAssembly,ArrayBuffer,Uint8Array,Int8Array,Uint16Array,Uint32Array,Int16Array,Int32Array,Float32Array,Float64Array,DataView,BigInt64Array,BigUint64Array,SharedArrayBuffer,
   setTimeout,clearTimeout,performance,WorkerGlobalScope:class {},location:{href:url,origin:'https://ha.test'},navigator:{userAgent:'test browser'},
   fetch:async u=>{const bytes=read(u);return new Response(bytes,{headers:{'Content-Type':String(u).endsWith('.wasm')?'application/wasm':'application/octet-stream'}});},
   postMessage:d=>queueMicrotask(()=>this.onmessage?.({data:d})),
   addEventListener:(type,fn)=>{if(type==='message')this.handle=fn;},
   importScripts:u=>vm.runInContext(read(u).toString(),context,{filename:u}),
  });
  vm.runInContext('self = globalThis; globalThis.location = self.location; Object.setPrototypeOf(self, WorkerGlobalScope.prototype);',context);
  // instanceof is used to distinguish worker environments.
  vm.runInContext(read(url).toString(),context,{filename:url});
 }
 postMessage(data){queueMicrotask(()=>{try{this.handle({data});}catch(e){this.onerror?.(e)}})}
 terminate(){this.terminated=true;}
}
const result=await recognizeReceiptBytes(new Uint8Array(fs.readFileSync(new URL('./fixtures/synthetic_receipt.png',import.meta.url))),p=>{}, {base:new URL('https://ha.test/mg_vehicle_manager_static/ocr-v7/'),WorkerClass:BrowserWorker,timeout:20000});
for(const lang of ["eng","ron","deu","fra","spa"])assert.ok(requests.includes(lang+".traineddata.gz"));assert.ok(requests.some(n=>n.endsWith(".wasm")));
console.log("PASS actual bundled browser-worker OCR, no external requests, synthetic receipt",result.confidence);
assert.match(result.text,/24\.20 kWh/i);assert.match(result.text,/55\.66 RON/i);

// A clean generated image for each new language exercises the complete
// local browser-WASM -> Python semantic parser path.
const fixtures=JSON.parse(fs.readFileSync(new URL('./fixtures/multilingual_receipts.json',import.meta.url)));
const moduleDir=fileURLToPath(new URL('../custom_components/mg_vehicle_manager',import.meta.url));
const parser=(text)=>JSON.parse(execFileSync('python3',['-c',
 'import sys,json;sys.path.insert(0,sys.argv[1]);from receipt_parser import fields;print(json.dumps(fields(sys.stdin.read())))',moduleDir],{input:text,encoding:'utf8'}));
for(const [language,c] of Object.entries(fixtures)){
 const image=new Uint8Array(fs.readFileSync(new URL('./fixtures/synthetic_receipt_'+language+'.png',import.meta.url)));
 const result=await recognizeReceiptBytes(image,()=>{}, {base:new URL('https://ha.test/mg_vehicle_manager_static/ocr-v7/'),WorkerClass:BrowserWorker,timeout:60000});
 const parsed=parser(result.text);
 for(const key of ['start_ts','end_ts','wall_kwh','paid_cost','currency','tariff','receipt_duration_s','soc_start_pct','soc_end_pct','receipt_average_power_kw','receipt_peak_power_kw']){
   assert.equal(parsed[key],c.expected[key],language+' '+key+'\n'+result.text);
 }
 console.log('PASS multilingual automatic OCR and parser',language,result.confidence);
}
// Independent passes are run on the packaged image and parsed together.
const compare=(result)=>JSON.parse(execFileSync('python3',['-c',
 'import sys,json;sys.path.insert(0,sys.argv[1]);from receipt_parser import compare_passes;v=json.load(sys.stdin);print(json.dumps(compare_passes(v["text"],v["passes"])))',moduleDir],{input:JSON.stringify(result),encoding:'utf8'}));
assert.equal(receiptLanguage('Geladene Energie Gesamtkosten Ladebeginn Ladedauer'),'deu');
assert.equal(receiptLanguage('Montant total Début de la recharge Durée'),'fra');
assert.equal(receiptLanguage('Energía entregada Importe total Duración de la sesión'),'spa');
const header='level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext';
const rows=receiptRows([header,'1\t1\t0\t0\t0\t0\t0\t0\t1000\t700\t-1\t','5\t1\t1\t1\t1\t1\t20\t30\t50\t16\t95\tGesamt','5\t1\t1\t1\t1\t2\t77\t30\t55\t16\t94\tKosten','5\t1\t1\t1\t1\t3\t300\t30\t60\t16\t93\tZeit'].join('\n'));
assert.deepEqual(rows,[['Gesamt Kosten',20,30,112,16],['Zeit',300,30,60,16]]);
for(const [language,c] of Object.entries(fixtures)){
 const image=new Uint8Array(fs.readFileSync(new URL('./fixtures/synthetic_receipt_'+language+'.png',import.meta.url)));
 const r=await recognizeReceiptCandidates(image,()=>{}, {base:new URL('https://ha.test/mg_vehicle_manager_static/ocr-v7/'),WorkerClass:BrowserWorker,timeout:60000});
 assert.ok(r.passes.some(x=>x.mode===11));assert.ok(r.passes.every(x=>x.rows.length>0&&x.rows.length<=200));
 assert.ok(r.passes.some(x=>x.language===language),JSON.stringify(r.passes.map(x=>x.language)));
 const result=compare(r);
 for(const key of ['start_ts','end_ts','wall_kwh','paid_cost','currency','tariff','receipt_duration_s','soc_start_pct','soc_end_pct','receipt_average_power_kw','receipt_peak_power_kw']){
   assert.equal(result.suggestions[key],c.expected[key],language+' '+key+'\n'+JSON.stringify(result));
 }
 console.log('PASS multimode OCR and conservative comparison',language,r.passes.length);
}
// An explicit language retry should load just that local trained model.
requests.length=0;
const selected=await recognizeReceiptBytes(new Uint8Array(fs.readFileSync(new URL('./fixtures/synthetic_receipt_fra.png',import.meta.url))),()=>{}, {base:new URL('https://ha.test/mg_vehicle_manager_static/ocr-v7/'),WorkerClass:BrowserWorker,language:'fra',timeout:60000});
assert.equal(parser(selected.text).wall_kwh,.685);
assert.deepEqual(requests.filter(x=>x.endsWith('.traineddata.gz')),['fra.traineddata.gz']);
console.log('PASS explicit local French OCR retry');
// Timeout must release the worker even if it never responds.
let dead=false;
class NeverReady{postMessage(){} terminate(){dead=true;}}
await assert.rejects(recognizeReceiptBytes(new Uint8Array([0]),()=>{}, {base:new URL('https://ha.test/mg_vehicle_manager_static/ocr-v7/'),WorkerClass:NeverReady,timeout:15}),/timeout/i);
assert.equal(dead,true);
console.log('PASS OCR timeout terminates unresponsive worker');
