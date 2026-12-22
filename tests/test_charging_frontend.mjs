import assert from 'node:assert/strict';
import fs from 'node:fs';
const path=new URL('../custom_components/mg_vehicle_manager/frontend/charging.js',import.meta.url);
const chartUrl='data:text/javascript;base64,'+Buffer.from(fs.readFileSync(new URL('./chart-interaction.js',path))).toString('base64');
const ocrUrl='data:text/javascript;base64,'+Buffer.from(fs.readFileSync(new URL('./receipt-ocr.js',path))).toString('base64');
const {chargeMetrics,chargeCSV,chargingPanel,curvePoints,curvePanel,socAxis,sessionEnergyCards}=await import('data:text/javascript;base64,'+Buffer.from(fs.readFileSync(path,'utf8').replace(/\.\/chart-interaction\.js\?v=[\d.]+/,chartUrl).replace(/\.\/receipt-ocr\.js\?v=[\d.]+/,ocrUrl)).toString('base64'));
let m=chargeMetrics({kind:'home',wall_kwh:30,wall_quality:'estimated',pack_kwh:27,pack_quality:'measured',grid_kwh:10,solar_kwh:10,battery_kwh:10,grid_rate:1,solar_rate:0,battery_rate:.5,currency:'RON'},54);
assert.equal(m.cost,15);assert.equal(m.loss,3);assert.equal(m.eff,90);assert.equal(m.exact,false);
assert.equal(chargeMetrics({kind:'home',wall_kwh:20,grid_kwh:10,currency:'RON',tariff:1},54).cost,null);
assert.equal(chargeMetrics({kind:'public',wall_kwh:24.2,tariff:2.3,currency:'RON'},54).cost,24.2*2.3);
assert.equal(chargeMetrics({kind:'public',wall_kwh:20,paid_cost:0,currency:'RON'},54).cost,0);
assert.equal(chargeMetrics({wall_kwh:0,pack_kwh:0},54).eff,null);
assert.equal(chargeMetrics({wall_kwh:20,pack_kwh:21},54).loss,null);
m=chargeMetrics({soc_start_pct:30,soc_end_pct:80,capacity_kwh:52.8},54);assert.equal(m.pack,26.4);assert.equal(m.packQuality,'estimated');
assert.equal(chargeMetrics({energy_added_kWh:18,method:'soc'},54).packQuality,'estimated');
assert.match(chargeCSV([{notes:'=foo',station:'a,b'}],null),/"'=foo"/);
for(const language of ['ro','en','de']){
 const c={language,locale:'en-GB',carId:'x',_hass:{config:{time_zone:'UTC'},states:{}},data:{charges:[{id:'one',car:'x',end_ts:new Date().toISOString(),station:'<script>',kind:'public',wall_kwh:20,currency:'EUR',paid_cost:10}],capacities:{x:52.8}},localTime:s=>s||'—',section:(t,b)=>t+b};
 assert.match(chargingPanel(c),/&lt;script&gt;/);assert.match(chargingPanel(c),/EUR/);
 c.edit={chargeSession:{id:'one',kind:'public'}};assert.match(chargingPanel(c),/charge-session-form/);assert.match(chargingPanel(c),/id="charge-ocr-language"/);for(const code of ['auto','ron','eng','deu','fra','spa'])assert.match(chargingPanel(c),new RegExp('value="'+code+'"'));
 c.edit={chargeConfig:true};assert.match(chargingPanel(c),/charge-config-form/);
}
console.log('PASS charge metrics, cost coverage, SOC provenance, CSV, localized ledger/editor/settings');

const demo=[{at:'2026-12-19T10:00:00Z',power_kw:7,soc:30},{at:'2026-12-19T10:01:00Z',power_kw:6.8,soc:31},{at:'2026-12-19T10:10:00Z',power_kw:3,soc:36},{at:'bad',power_kw:99,soc:50},{at:'2026-12-19T10:11:00Z',power_kw:null,soc:40}];
const card={language:'ro',locale:'ro-RO',localTime:s=>s};
assert.equal(curvePoints(demo).length,3);
const svg=curvePanel(card,demo);assert.match(svg,/Putere \/ SOC/);assert.match(svg,/Putere \/ timp/);assert.match(svg,/M[^"]+L[^"]+M/);assert.doesNotMatch(svg,/NaN/);
assert.match(curvePanel(card,[]),/Nu există/);
console.log('PASS charging curve coordinates, gaps, invalid samples and empty state');

const liveCard={language:'ro',locale:'ro-RO',carId:'x',_hass:{config:{time_zone:'UTC'},states:{}},data:{charges:[],charge_live:{x:{mode:'active',power_kw:7,soc:45,points:demo}}},localTime:s=>s||'—',section:(t,b)=>t+b};
const liveMarkup=chargingPanel(liveCard);assert.match(liveMarkup,/Încărcare în desfășurare/);assert.match(liveMarkup,/charge-summary/);assert.match(liveMarkup,/charge-sources/);assert.match(liveMarkup,/charge_period/);assert.match(liveMarkup,/Putere \/ SOC/);assert.doesNotMatch(liveMarkup,/0\/0/);
console.log('PASS active charging display and metric grouping');

assert.match(liveMarkup,/charge-overflow/);assert.match(liveMarkup,/data-charge-filters/);assert.doesNotMatch(liveMarkup,/name="charge_type_filter"/);assert.doesNotMatch(liveMarkup,/data-charge-period=/);assert.doesNotMatch(liveMarkup,/name="charge_month"/);
liveCard.chargeFiltersOpen=true;liveCard.chargeTypeFilter='DC';const expanded=chargingPanel(liveCard);assert.match(expanded,/name="charge_type_filter"/);assert.match(expanded,/data-charge-filter-reset/);assert.match(expanded,/Filtre · 1/);assert.match(expanded,/aria-expanded="true"/);
console.log('PASS compact period selector, overflow menu and collapsible filters');
const {voltageChart,bindInteractiveCharts}=await import(chartUrl);
const vrows=[{at:'2026-12-19T10:00:00Z',v:12.31},{at:'2026-12-19T10:02:00Z',v:14.1},{at:'2026-12-19T10:20:00Z',v:12.56}];
const vplot=voltageChart({...card,_hass:{config:{time_zone:'Europe/Bucharest'}}},vrows,1);
assert.match(vplot,/data-interactive-chart="voltage-1"/);assert.match(vplot,/stroke-dasharray="5 4"/);assert.doesNotMatch(vplot,/NaN/);
const json=vplot.match(/data-chart-points="([^"]+)"/)[1].replaceAll('&quot;','"');
const vpoints=JSON.parse(json);assert.ok(vpoints[1].x-vpoints[0].x<(vpoints[2].x-vpoints[1].x)/5);
const node=()=>({attrs:{},events:{},setAttribute(k,v){this.attrs[k]=v},addEventListener(k,fn){this.events[k]=fn}});
const svgNode=node(),dot=node(),cross=node(),marker=node(),info=node();
const host={dataset:{chartPoints:json,chartUnit:'V',interactiveChart:'voltage-1'},querySelector:s=>({'svg':svgNode,'[data-chart-dot]':dot,'[data-chart-cross]':cross,'[data-chart-marker]':marker,'[data-chart-info]':info})[s]};
const interactive={...card,carId:'x',shadowRoot:{querySelectorAll:()=>[host]}};
bindInteractiveCharts(interactive);svgNode.events.keydown({key:'End',preventDefault(){}});
assert.match(info.textContent,/12,56 V/);assert.match(info.textContent,/10:20:00/);
assert.equal(chargeMetrics({observed_only:true,observed_energy_kwh:.327,soc_start_pct:51.5,soc_end_pct:52.2},54).pack,null);
assert.match(chargeCSV([{observed_only:true,observed_energy_kwh:.327}],54),/observed_energy_kwh/);
console.log('PASS voltage timestamps and keyboard interaction, observed energy provenance and CSV');

const narrow=[{at:'2026-12-19T10:00:00Z',power_kw:2.2,soc:49.5},{at:'2026-12-19T10:01:00Z',power_kw:2.2,soc:50.1}];
const narrowPoints=curvePoints(narrow),axis=socAxis(narrowPoints);
assert.ok(axis.max-axis.min<=5);assert.ok(axis.min<49.5&&axis.max>50.1);
for(const v of [0,0.2,49.5,99.9,100]){const a=socAxis([{soc:v}]);assert.ok(a.min>=0&&a.max<=100&&a.max>a.min&&a.min<=v&&a.max>=v);}
assert.deepEqual(socAxis(narrowPoints,true),{min:0,max:100,step:25});
const narrowPlot=curvePanel(card,narrow),fullPlot=curvePanel({...card,chargeSocMode:'full'},narrow);
assert.match(narrowPlot,/data-charge-soc-mode="session" aria-pressed="true"/);
assert.match(fullPlot,/data-charge-soc-mode="full" aria-pressed="true"/);
const socPayload=markup=>JSON.parse(markup.match(/data-interactive-chart="power-soc-[^"]+"[^>]*data-chart-points="([^"]+)"/)[1].replaceAll('&quot;','"'));
assert.ok(socPayload(narrowPlot)[1].x-socPayload(narrowPlot)[0].x>50);
assert.ok(socPayload(fullPlot)[1].x-socPayload(fullPlot)[0].x<3);
assert.doesNotMatch(narrowPlot,/NaN/);
console.log('PASS automatic SOC interval, complete range, flat power, endpoints and actual coordinates');

// A full session must identify the battery-side amount separately, even
// when the station-side measurement is missing; a partial trace is not a total.
{
 const c={language:'ro',locale:'ro-RO'};
 const auto={energy_added_kWh:5.4,method:'soc',soc_start_pct:40,soc_end_pct:50};
 let markup=sessionEnergyCards(c,auto,chargeMetrics(auto,54));
 assert.match(markup,/data-session-metric="pack"[\s\S]*?5,4 kWh[\s\S]*?Estimare MG/);
 assert.match(markup,/data-session-metric="wall"[\s\S]*?<strong>—<\/strong>[\s\S]*?Date indisponibile/);
 for(const language of ['ro','en','de']){
   const x={...c,language};const r={wall_kwh:15,wall_quality:'measured',pack_kwh:13.5,pack_quality:'measured',paid_cost:0,currency:'EUR'};
   markup=sessionEnergyCards(x,r,chargeMetrics(r,54));
   assert.match(markup,/data-session-metric="pack"[\s\S]*?13,5 kWh/);
   assert.match(markup,/data-session-metric="wall"[\s\S]*?15 kWh/);
   assert.match(markup,/data-session-metric="loss"[\s\S]*?1,5 kWh[\s\S]*?10%/);
   assert.match(markup,/data-session-metric="cost"[\s\S]*?0 EUR/);
 }
 const inferred={soc_start_pct:45,soc_end_pct:70};
 markup=sessionEnergyCards(c,inferred,chargeMetrics(inferred,52.8));
 assert.match(markup,/13,2 kWh[\s\S]*?Estimată din SOC/);
 const partial={observed_only:true,observed_energy_kwh:0.327,soc_start_pct:51.5,soc_end_pct:52.2};
 markup=sessionEnergyCards(c,partial,chargeMetrics(partial,54));
 assert.doesNotMatch(markup,/0,327|0,38 kWh/);
 assert.match(markup,/data-session-metric="pack"[\s\S]*?<strong>—<\/strong>/);
 const panel=chargingPanel({language:'ro',locale:'ro-RO',carId:'x',_hass:{config:{time_zone:'UTC'},states:{}},data:{charges:[{id:'one',car:'x',end_ts:new Date().toISOString(),kind:'home',...partial}]},localTime:s=>s||'—',section:(t,b)=>t+b});
 assert.match(panel,/Energie observată estimată: 0,327 kWh/);
 assert.match(panel,/charge-session-primary/);
 assert.equal(chargeMetrics({soc_start_pct:-1,soc_end_pct:20},54).pack,null);
 assert.equal(chargeMetrics({soc_start_pct:90,soc_end_pct:101},54).pack,null);
}
console.log('PASS session cards: separate battery and station kWh, provenance, partial traces, zero cost and losses');
