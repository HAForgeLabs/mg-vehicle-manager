/** Offline regression tests against the actual card methods; no real car services. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const base=new URL('../custom_components/mg_vehicle_manager/frontend/',import.meta.url);
const read=n=>fs.readFileSync(new URL(n,base),'utf8');
const classes={};
let now=Date.now(), waitHook=null, confirmCalls=0, confirmAnswer=true;
class Clock extends Date{static now(){return now;}}
const ctx=vm.createContext({HTMLElement:class{},customElements:{get:k=>classes[k],define:(k,v)=>classes[k]=v},window:{},Date:Clock,setTimeout:(fn,ms)=>{now+=ms;waitHook?.();queueMicrotask(fn);return 1;},clearTimeout:()=>{},confirm:()=>{confirmCalls++;return confirmAnswer;}});
vm.runInContext(read('i18n.js').replaceAll('export const','const')+'\n'+read('mg-vehicle-card.js').replace(/^import .*$/gm,''),ctx);
const proto=classes['mg-vehicle-card'].prototype;
const catalog=JSON.parse(read('../catalog.json'));const keys=catalog.map(i=>i.key);
function makeCard(lang='ro'){
 const card=Object.create(proto);
 card.data={preferences:{language:lang},catalog,cars:[{id:'test',entities:Object.fromEntries(keys.map(k=>[k,k]))}]};card.carId='test';card.busy=false;card.isConnected=true;card.mode='heat';card.tab='home';card.render=()=>{};card.sync=()=>{};
 card._hass={states:{},callWS:async()=>{}};
 const set=(key,state,attributes={})=>card._hass.states[key]={state,attributes,last_updated:new Date(now).toISOString()};
 set('sensor.last_update_time',new Date(now-3000).toISOString());set('sensor.data_freshness','live');set('sensor.charging_data_last_updated',new Date(now-3000).toISOString());set('sensor.charging_data_freshness','live');
 set('lock.lock','locked');set('binary_sensor.lock_status','off');set('binary_sensor.hvac_status','off');set('climate.climate','off',{hvac_modes:['off','heat'],temperature:22});
 return {card,set};
}
for(const [lang,unlock,lock,on,off,unknown] of [['ro','Descuie','Încuie','Activează','Dezactivează','Stare necunoscută'],['en','Unlock','Lock','Enable','Disable','State unknown'],['de','Entriegeln','Verriegeln','Aktivieren','Deaktivieren','Status unbekannt']]){
 const {card,set}=makeCard(lang);
 let m=card.toggleModel('lock.lock');assert.equal(m.action,unlock);assert.equal(m.service,'unlock');assert.equal(m.tone,'good');
 assert.match(card.entity('lock.lock'),/data-control-status/);assert.match(card.entity('lock.lock'),/mdi:lock/);
 set('lock.lock','unlocked');m=card.toggleModel('lock.lock');assert.equal(m.action,lock);assert.equal(m.service,'lock');assert.equal(m.tone,'warning');
 for(const state of ['unknown','unavailable','locking','unlocking','jammed']){set('lock.lock',state);m=card.toggleModel('lock.lock');assert.equal(m.disabled,true);assert.equal(m.service,'');}
 for(const key of keys.filter(k=>k.startsWith('switch.'))){
  set(key,'on');m=card.toggleModel(key);assert.equal(m.service,'turn_off');assert.equal(m.disabled,false);assert.ok(m.action);
  set(key,'off');m=card.toggleModel(key);assert.equal(m.service,'turn_on');assert.equal(m.disabled,false);
  set(key,'unknown');m=card.toggleModel(key);assert.equal(m.service,'');assert.equal(m.disabled,true);assert.equal(m.status,unknown);
  set(key,'unavailable');assert.equal(card.toggleModel(key).disabled,true);
 }
 set('switch.battery_heating','off');assert.equal(card.toggleModel('switch.battery_heating').action,on);set('switch.battery_heating','on');assert.equal(card.toggleModel('switch.battery_heating').action,off);
 set('switch.charging_port_lock','on');assert.equal(card.toggleModel('switch.charging_port_lock').service,'turn_off');assert.match(card.toggleModel('switch.charging_port_lock').icon,/mdi:lock$/);
 set('binary_sensor.hvac_status','on');assert.equal(card.climateModel().service,'off');assert.equal(card.climateModel().apply,true);
 set('binary_sensor.hvac_status','off');assert.equal(card.climateModel().service,'start');assert.equal(card.climateModel().apply,false);
 set('binary_sensor.hvac_status','unknown');assert.equal(card.climateModel().disabled,true);
 set('sensor.data_freshness','cached');set('lock.lock','locked');assert.equal(card.toggleModel('lock.lock').tone,'neutral');
 set('button.open_boot','unknown');assert.match(card.entity('button.open_boot'),/data-action="press"/);assert.ok(!card.entity('button.open_boot').includes(' disabled>'));
}
console.log('PASS all catalog switches and lock states, climate, stale and unknown handling, RO/EN/DE');

// In-place label changes while the lock button owns focus.
{
 const {card,set}=makeCard();
 const btn={dataset:{id:'lock.lock'},textContent:'',disabled:false,tagName:'BUTTON'};
 const text={textContent:''},status={querySelector:()=>text},iconEl={getAttribute:()=>'',setAttribute(){}},icon={querySelector:()=>iconEl};
 const row={dataset:{id:'lock.lock',key:'lock.lock'},querySelector:s=>({'[data-control-icon]':icon,'[data-control-status]':status,'[data-action]':btn})[s]};
 card.shadowRoot={querySelectorAll:s=>s==='[data-toggle-row]'?[row]:[],activeElement:btn};
 card.refreshControlStates();assert.equal(btn.textContent,'Descuie');
 set('lock.lock','unlocked');card.refreshControlStates();assert.equal(btn.textContent,'Încuie');assert.equal(btn.dataset.service,'lock');assert.equal(btn.disabled,false);assert.match(text.textContent,/Descuiată/);
 set('lock.lock','unknown');card.refreshControlStates();assert.equal(btn.disabled,true);assert.equal(btn.dataset.service,'');
}
console.log('PASS focused button in-place refresh');

// Bind actual handlers and ensure a stale/opposite intent never makes a WS call.
{
 const {card,set}=makeCard();
 const requests=[];
 card._hass.callWS=async p=>requests.push(p);
 let info=0;card.stateMismatch=()=>info++;
 card.perform=async(fn,plan)=>{assert.ok(plan);await fn();};
 const button={dataset:{id:'lock.lock',action:'lock',service:'unlock',reportedState:'locked'},disabled:false,tagName:'BUTTON'};
 card.shadowRoot={querySelectorAll:s=>s==='button[data-action],select[data-action]'?[button]:[]};
 card.bindVehicleCommands();
 set('lock.lock','unlocked');await button.onclick();assert.equal(info,1);assert.equal(requests.length,0);
 set('lock.lock','locked');await button.onclick();assert.equal(requests.length,1);assert.equal(requests[0].service,'unlock');assert.equal(requests[0].expected_state,'locked');assert.equal(requests[0].entity,'lock.lock');
 confirmAnswer=false;await button.onclick();assert.equal(requests.length,1);confirmAnswer=true;
}
console.log('PASS fixed intended service, stale action and declined confirmation');
{
 const {card,set}=makeCard();const p=card.confirmationPlan('lock.lock','unlock');
 set('lock.lock','unlocked');assert.equal(p.match(),false);set('binary_sensor.lock_status','on');assert.equal(p.match(),true);
 const charging=card.confirmationPlan('switch.charging','turn_on');assert.equal(charging.stampKey,'sensor.charging_data_last_updated');set('switch.charging','on');assert.equal(charging.match(),true);
 const sel=card.confirmationPlan('select.charging_current_limit','select_option',{option:'16a'});assert.equal(sel.kind,'setting');set('select.charging_current_limit','16a');assert.equal(sel.match(),true);
 const num=card.confirmationPlan('number.target_soc','set_value',{value:80});set('number.target_soc','80.0');assert.equal(num.match(),true);
 const time=card.confirmationPlan('time.scheduled_charging_start','set_value',{time:'08:30:00'});set('time.scheduled_charging_start','08:30:00');assert.equal(time.match(),true);
 assert.equal(card.confirmationPlan('button.trigger_alarm','press'),null);assert.equal(card.confirmationPlan('button.ventilate_windows','press'),null);
 const boot=(() => {set('binary_sensor.boot_status','off');return card.confirmationPlan('button.open_boot','press');})();assert.equal(boot.match(),false);set('binary_sensor.boot_status','on');assert.equal(boot.match(),true);
}
console.log('PASS confirmation plans; independent lock sensor, charge timestamp, settings, one-shot checks');

// Simulate new, stale, and failed telemetry; no service retry.
{
 const {card,set}=makeCard();let calls=0;
 const plan=card.confirmationPlan('lock.lock','unlock');
 waitHook=()=>{set('lock.lock','unlocked');set('binary_sensor.lock_status','on');set('sensor.last_update_time',new Date(now).toISOString());};
 await card.perform(async()=>{calls++},plan);assert.equal(card.noticeKind,'success');assert.equal(calls,1);assert.equal(card.busy,false);
}
{
 const {card,set}=makeCard();let calls=0;
 waitHook=()=>{set('lock.lock','unlocked');set('binary_sensor.lock_status','on');}; // no new vehicle stamp
 await card.perform(async()=>{calls++},card.confirmationPlan('lock.lock','unlock'));assert.equal(card.noticeKind,'info');assert.match(card.msg,/fără confirmare/);assert.equal(calls,1);assert.equal(card.busy,false);
}
{
 const {card,set}=makeCard();let calls=0;waitHook=null;
 await card.perform(async()=>{calls++;throw Error('rejected')},card.confirmationPlan('lock.lock','unlock'));assert.equal(card.noticeKind,'error');assert.equal(calls,1);assert.equal(card.busy,false);
}
{
 const {card,set}=makeCard();let calls=0;set('number.target_soc','70');
 await card.perform(async()=>{calls++;set('number.target_soc','80')},card.confirmationPlan('number.target_soc','set_value',{value:80}));assert.equal(card.noticeKind,'success');assert.match(card.msg,/Home Assistant/);assert.equal(calls,1);
}
console.log('PASS reported state confirmation, timeout, rejection, HA settings and no retry');

// A real scheduled summary must distinguish a start from a departure time,
// match the server's 10-minute cycle semantics and honor defrost priority.
{
 const {card,set}=makeCard();
 set('sensor.model','MG4 EV URBAN');
 set('select.heated_seat_front_left_level','high',{options:['off','low','medium','high']});
 set('switch.heated_seat_front_left','off');
 assert.equal(card.entity('select.heated_seat_front_left_level'),'');
 assert.equal(card.toggleModel('switch.heated_seat_front_left').action,'Pornește');
 assert.equal(card.toggleModel('switch.heated_seat_front_left').disabled,false);
 assert.match(card.seatScheduleOptions('high'),/value="low" selected/);
 assert.doesNotMatch(card.seatScheduleOptions('high'),/medium|high/);
 const p={id:'p',name:'Plecarea la serviciu',days:[0,1,2,3,4],enabled:true,departure:false,time:'07:00',cycles:'double',mode:'high',temperature:22,climate_enabled:true,seat_left:'high',seat_right:'off',steering:true,rear_defrost:true,min_soc:30,max_outside:8};
 let html=card.scheduleCard(p);
 for(const label of ['Pornire','07:00 + 07:10','2 × 10 min','HIGH','Scaun șofer','Pornit','Volan','Lunetă','SOC minim','30%','8°C'])assert.ok(html.includes(label),label);
 assert.doesNotMatch(html,/22°C/);
 html=card.scheduleCard({...p,departure:true,time:'00:05'});assert.ok(html.includes('23:45 (−1 zi) + 23:55 (−1 zi)'));
 html=card.scheduleCard({...p,cycles:'auto',double_below:-2,departure:true});assert.ok(html.includes('−2')||html.includes('-2'));assert.ok(html.includes('1: 06:50 · 2: 06:40 + 06:50'));
 html=card.scheduleCard({...p,front_defrost:true});assert.ok(html.includes('Dezaburire parbriz'));assert.doesNotMatch(html,/HIGH/);
 html=card.scheduleCard({...p,climate_enabled:false});assert.doesNotMatch(html,/2 × 10 min|HIGH|07:10/);
 set('select.heated_seat_front_left_level','unavailable');assert.equal(card.toggleModel('switch.heated_seat_front_left').disabled,true);
 set('switch.heated_seat_front_left','on');assert.equal(card.toggleModel('switch.heated_seat_front_left').disabled,false);
 set('sensor.model','MG4 Electric');set('select.heated_seat_front_left_level','medium',{options:['off','low','medium','high']});assert.match(card.entity('select.heated_seat_front_left_level'),/medium/);
 assert.match(card.seatScheduleOptions('high'),/value="high" selected/);
 for(const lang of ['en','de']){card.data.preferences.language=lang;assert.ok(card.scheduleCard(p).includes('2 × 10 min'));}
}
console.log('PASS Urban single-level UI and schedule summaries for start, departure, auto, midnight, defrost and comfort-only');

// Manual temperature is a server preference, not the MG SAIC target.
{
 const {card,set}=makeCard();
 card.tempRevision=0;
 set('climate.climate','off',{hvac_modes:['off','heat'],preset_modes:['high'],temperature:33,min_temp:17,max_temp:33});
 assert.equal(card.manualTemperature(),22);
 let requests=[],server={};
 card._hass.callWS=async p=>{requests.push(p);server[p.car]=p.temperature;return {temperature:p.temperature};};
 await card.changeManualTemperature(-1);
 assert.equal(card.manualTemperature(),21);
 assert.equal(requests.length,1);assert.match(requests[0].type,/manual_temperature$/);assert.equal(requests[0].temperature,21);
 assert.equal(card.manualTemperatureStatus().tone,'success');
 const fresh=makeCard().card;fresh.data.manual_temperatures=JSON.parse(JSON.stringify(server));
 fresh._hass.states['climate.climate'].attributes.temperature=33;
 assert.equal(fresh.manualTemperature(),21);
 fresh.mode='high';assert.match(fresh.manualTemperatureStatus().text,/21°C/);
 const n=requests.length;card.mode='high';await card.changeManualTemperature(1);assert.equal(requests.length,n);
 card.mode='heat';card.carId='other';assert.equal(card.manualTemperature(),22);
 card.carId='test';assert.equal(card.manualTemperature(),21);
 // Failed save preserves the last acknowledged value.
 card._hass.callWS=async()=>{throw Error('offline');};
 await card.changeManualTemperature(1);
 assert.equal(card.manualTemperature(),21);assert.equal(card.manualTemperatureStatus().tone,'error');
 // Last acknowledgement wins over a stale response from a pre-save sync.
 let finishGet;
 card._hass.callWS=async p=>p.type.endsWith('/get')?await new Promise(r=>finishGet=r):{temperature:p.temperature};
 delete card.sync;const sync=card.sync();await card.changeManualTemperature(1);
 finishGet({...card.data,manual_temperatures:{test:21}});await sync;
 assert.equal(card.manualTemperature(),22);
}
// Single save in flight: the UI immediately reflects pending state and no extra calls.
{
 const {card}=makeCard();card.tempRevision=0;let finish,calls=0;
 card._hass.callWS=async()=>{calls++;return await new Promise(r=>finish=r);};
 const save=card.changeManualTemperature(-1);
 assert.equal(card.manualTemperature(),21);assert.equal(card.manualTemperatureStatus().tone,'pending');
 assert.equal(card.climateModel().disabled,true);
 await card.changeManualTemperature(-1);assert.equal(calls,1);
 finish({temperature:21});await save;assert.equal(card.manualTemperatureStatus().tone,'success');
}
console.log('PASS saved manual temperature: reset/restart, HIGH independent, per-car values, failed storage, no car calls and stale sync');
{
 const {card,set}=makeCard();
 card.data.manual_temperatures={test:21};
 set('climate.climate','off',{hvac_modes:['off','heat'],temperature:33,min_temp:17,max_temp:33});
 const button={dataset:{climate:'start',reportedState:'off'},disabled:false};
 card.shadowRoot={querySelectorAll:s=>s==='[data-climate]'?[button]:[]};
 let sent;
 card._hass.callWS=async p=>{sent=p};
 card.perform=async fn=>fn();
 card.bindVehicleCommands();
 await button.onclick();
 assert.equal(sent.mode,'heat');assert.equal(sent.temperature,21);
}
console.log('PASS actual manual start sends the saved preference, not the HIGH temperature');

// Production year is explicitly user-supplied; do not infer it from model year.
{
 const {card,set}=makeCard();
 set('sensor.model_year','2025');
 assert.equal(card.label('sensor.model_year'),'An model (MG SAIC)');
 assert.equal(card.productionYear(),null);
 assert.match(card.productionYearRow(),/Necunoscut/);
 assert.doesNotMatch(card.productionYearRow(),/2025/);
 let requests=[];
 card._hass.callWS=async p=>{requests.push(p);return {year:p.year};};
 await card.saveProductionYear(2026);
 assert.equal(card.productionYear(),2026);
 assert.match(card.vehicleDetailsPanel(),/2025/);
 assert.match(card.vehicleDetailsPanel(),/2026/);
 assert.equal(card.state('sensor.model_year').state,'2025');
 assert.match(requests[0].type,/production_year$/);
 const fresh=makeCard().card;fresh.data.production_years={...card.data.production_years};
 assert.equal(fresh.productionYear(),2026);
 card.carId='other';assert.equal(card.productionYear(),null);
 card.carId='test';
 card._hass.callWS=async()=>{throw Error('offline');};
 await card.saveProductionYear(null);assert.equal(card.productionYear(),2026);assert.equal(card.noticeKind,'error');
 card._hass.callWS=async p=>({year:p.year});
 await card.saveProductionYear(null);assert.equal(card.productionYear(),null);
 card.data.preferences.language='de';assert.match(card.productionYearRow(),/Baujahr/);
}
console.log('PASS distinct model year and document-based production year, save/clear, restart, per-car and failed save');
// The cabinet visual is a local, non-interactive cutaway with truthful
// ventilation feedback, not an optimistic animation triggered by a click.
{
 const {card,set}=makeCard();
 assert.match(card.cabinVisual(),/climate-cabin\.webp\?v=1\.0\.0/);
 assert.match(card.cabinVisual(),/mdi:fan/);
 assert.equal(card.cabinAirflowRunning(),false);
 set('binary_sensor.hvac_status','on');
 assert.equal(card.cabinAirflowRunning(),true);
 assert.match(card.cabinVisual(),/cabin-visual running/);
 set('sensor.last_update_time',new Date(now-301000).toISOString());
 assert.equal(card.cabinAirflowRunning(),false);
 set('sensor.last_update_time',new Date(now-1000).toISOString());
 set('sensor.data_freshness','cached');
 assert.equal(card.cabinAirflowRunning(),false);
 set('sensor.data_freshness','live');
 set('binary_sensor.hvac_status','unknown');
 assert.equal(card.cabinAirflowRunning(),false);
 assert.match(read('premium.js'),/prefers-reduced-motion:reduce/);
 const asset=fs.readFileSync(new URL('climate-cabin.webp',base));
 assert.equal(asset.subarray(0,4).toString(),'RIFF');
 assert.equal(asset.subarray(8,12).toString(),'WEBP');
 assert.ok(asset.length<200000);
}
console.log('PASS local cabin image, fan and animated airflow only for fresh confirmed on; reduced-motion support');

// Urban has an approved top-down cutaway and downward airflow paths. Other models
// retain the generic overhead illustration.
{
 const {card,set}=makeCard();
 assert.match(card.cabinVisual(),/climate-cabin\.webp/);
 assert.doesNotMatch(card.cabinVisual(),/urban-cabin|airflow-track center/);
 set('sensor.model','MG4 EV URBAN');
 let markup=card.cabinVisual();
 assert.match(markup,/urban-cabin/);
 assert.match(markup,/climate-cabin-urban-overhead\.png\?v=1\.0\.0/);
 assert.match(markup,/width="1024" height="1536"/);
 assert.match(markup,/airflow-track center/);
 assert.doesNotMatch(markup,/cabin-visual running/);
 set('binary_sensor.hvac_status','on');
 assert.match(card.cabinVisual(),/cabin-visual running urban-cabin/);
 set('sensor.data_freshness','cached');
 assert.doesNotMatch(card.cabinVisual(),/cabin-visual running/);
 assert.match(read('premium.js'),/mg-urban-air-particle/);
 assert.doesNotMatch(read('premium.js'),/--cabin-rotation|rotate\(145deg\)/);
 assert.match(read('premium.js'),/urban-cabin\{[^}]*aspect-ratio:2\/3/);
 assert.match(read('premium.js'),/urban-cabin \.cabin-photo,\.premium \.urban-cabin \.airflow\{[^}]*transform:none/);
 assert.match(read('premium.js'),/urban-cabin \.cabin-fan\{left:0%;top:40%/);
 assert.match(read('premium.js'),/airflow-track\.center\{left:50%;top:34%;width:25%;transform:rotate\(90deg\)/);

 assert.match(read('premium.js'),/prefers-reduced-motion:reduce[^}]*animation:none/);
 const asset=fs.readFileSync(new URL('climate-cabin-urban-overhead.png',base));
 assert.equal(asset.subarray(1,4).toString(),'PNG');
 assert.equal(asset.readUInt32BE(16),1024);
 assert.equal(asset.readUInt32BE(20),1536);
 assert.equal(asset[25],6); // RGBA PNG: real alpha, not a solid background.
 assert.ok(asset.length<2500000);
}
console.log('PASS approved Urban portrait, left fan, downward live-only airflow, generic fallback');

{
 const {card,set}=makeCard();
 const cycle={name:'climate / manual',started:new Date(now-30000).toISOString(),seen_on:false,initial_inside:11};
 card.data.active_cycles={test:cycle};
 assert.match(card.cycleStatus(),/Climatizare manuală/);
 assert.doesNotMatch(card.cycleStatus(),/Timp estimat rămas|class="bar"/);
 cycle.request_error=true;
 assert.match(card.cycleStatus(),/a raportat o eroare/);
 assert.doesNotMatch(card.cycleStatus(),/Timp estimat rămas|class="bar"/);
 set('binary_sensor.hvac_status','on');cycle.seen_on=true;
 assert.match(card.cycleStatus(),/setările nu sunt confirmate/);
 assert.match(card.cycleStatus(),/Timp estimat rămas/);
 set('sensor.data_freshness','cached');
 assert.doesNotMatch(card.cycleStatus(),/Timp estimat rămas|class="bar"/);
}
console.log('PASS ambiguous manual climate and fresh reported start');

{
 const {card,set}=makeCard();
 set('sensor.model','MG4 EV URBAN');
 const sides=['front_left','front_right','rear_left','rear_right'];
 for(const side of sides){set('binary_sensor.door_'+side,'off');set('binary_sensor.window_'+side,'off');}
 set('binary_sensor.bonnet_status','off');set('binary_sensor.boot_status','off');set('sensor.power_mode','off');
 const by=id=>card.homeSafetyModel().cards.find(c=>c.id===id);
 set('lock.lock','unlocked');assert.equal(by('lock').status,'Descuiată');assert.equal(by('lock').tone,'attention');assert.equal(card.stateLabel('charging_stopped'),'Încărcare oprită');assert.equal(by('doors').status,'4/4 închise');assert.equal(by('windows').tone,'ok');assert.equal(by('power').status,'Oprit');
 set('binary_sensor.door_front_left','on');set('binary_sensor.door_rear_right','on');set('binary_sensor.window_front_right','on');set('binary_sensor.boot_status','on');set('sensor.power_mode','on');
 assert.equal(by('doors').status,'2/4 deschise');assert.match(by('doors').detail,/Față stânga, Spate dreapta/);assert.equal(by('doors').tone,'alert');
 assert.match(by('windows').detail,/Față dreapta/);assert.match(by('openings').detail,/Portbagaj/);assert.equal(by('power').tone,'alert');
 set('sensor.power_mode','accessory');assert.equal(by('power').status,'Accesorii active');assert.equal(by('power').tone,'attention');
 set('sensor.power_mode','start');assert.equal(by('power').tone,'alert');
 set('binary_sensor.window_front_right','unavailable');assert.equal(by('windows').status,'Stare incompletă');assert.notEqual(by('windows').tone,'ok');
 delete card.car.entities['binary_sensor.window_rear_left'];assert.match(by('windows').detail,/Spate stânga/);
 set('sensor.power_mode','unknown');assert.equal(by('power').status,'Stare necunoscută');
 set('sensor.data_freshness','cached');assert.equal(by('doors').tone,'attention');assert.match(card.homeSafetyPanel(),/Ultima stare cunoscută/);
 for(const side of sides)set('binary_sensor.door_'+side,'off');
 assert.equal(by('doors').tone,'neutral');
 set('sensor.data_freshness','live');set('sensor.last_update_time',new Date(now-360001).toISOString());
 assert.equal(by('doors').tone,'neutral');
 assert.match(card.homeSafetyPanel(),/data-home-safety/);
}
{
 const {card,set}=makeCard('de');set('sensor.model','MG4 EV URBAN');set('sensor.power_mode','on');
 assert.match(card.homeSafetyPanel(),/Zündung/);
 const {card:other,set:otherSet}=makeCard('en');otherSet('sensor.model','MG Cyberster');
 for(const k of Object.keys(other.car.entities))if(/(?:door|window)_rear/.test(k))delete other.car.entities[k];
 otherSet('binary_sensor.door_front_left','off');otherSet('binary_sensor.door_front_right','off');
 assert.equal(other.homeSafetyModel().cards[0].status,'2/2 closed');
}
console.log('PASS home status: all closures, exact open locations, ignition/accesory, stale/unknown/missing and model-specific sensors');

// Cache confirmation while the upstream service is still running; later SAIC
// error must not erase the new MG report. No HA state is overwritten.
{
 const {card,set}=makeCard();
 set('binary_sensor.hvac_status','on');
 set('switch.air_conditioning','on');
 let commands=0, reads=0, early=false;
 const receipt={id:'receipt',kind:'climate',target:'off',state:'confirmed',source:'cache',sent_at:new Date(now-1000).toISOString(),observed_at:new Date(now).toISOString(),seconds:10,service_done:false,finished:false,error_reported:false,ha_synced:false};
 card.render=()=>{if(card.noticeKind==='success'&&card.busy&&card.msg.includes('încă rulează'))early=true;};
 card._hass.callWS=async p=>{assert.equal(p.type,'mg_vehicle_manager/command_status');assert.equal(p.command_id,'receipt');reads++;return reads===1?receipt:{...receipt,service_done:true,finished:true,error_reported:true};};
 await card.perform(async()=>{commands++;return {status:'queued',command_id:'receipt'};});
 assert.equal(commands,1);assert.equal(reads,2);assert.ok(early);
 assert.equal(card.noticeKind,'success');assert.match(card.msg,/cache/);assert.match(card.msg,/eroare/);
 assert.equal(card.state('binary_sensor.hvac_status').state,'on');
 assert.equal(card.climateModel().disabled,true);assert.match(card.climateModel().status,/Oprită.*cache/);
 assert.equal(card.toggleModel('switch.air_conditioning').disabled,true);
 set('binary_sensor.hvac_status','off');set('sensor.last_update_time',new Date(now+1000).toISOString());
 assert.equal(card.climateModel().disabled,false);assert.equal(card.climateModel().service,'start');
}
{
 const {card}=makeCard();let calls=0;
 card._hass.callWS=async()=>({id:'missing',kind:'climate',target:'on',state:'unconfirmed',finished:true,service_done:true,error_reported:true});
 await card.perform(async()=>{calls++;return {status:'queued',command_id:'missing'};});
 assert.equal(calls,1);assert.equal(card.noticeKind,'info');assert.match(card.msg,/neconfirmat/);
}
console.log('PASS command receipt: early cache proof, late SAIC error, stale HA controls, no retry');
{
 const {card,set}=makeCard();
 set('sensor.model','MG4 EV URBAN');set('binary_sensor.hvac_status','on');
 set('sensor.climate_mode','heat');
 assert.match(card.cabinVisual(),/thermal-heat/);
 set('sensor.climate_mode','cool');
 assert.match(card.cabinVisual(),/thermal-cool/);
 set('sensor.climate_mode','auto');set('sensor.interior_temperature','12');card.data.manual_temperatures={test:21};
 assert.match(card.cabinVisual(),/thermal-heat/);assert.match(card.thermalHint(),/estimată/);
 set('sensor.interior_temperature','30');
 assert.match(card.cabinVisual(),/thermal-cool/);assert.match(card.thermalHint(),/Răcire estimată/);
 set('sensor.climate_mode','unknown');assert.match(card.cabinVisual(),/thermal-neutral/);
 card.data.active_cycles={test:{started:new Date(now-3000).toISOString(),seen_on:true,name:'climate / manual'}};
 card.data.climate_cache_receipts={test:{state:'confirmed',source:'cache',target:'off',sent_at:new Date(now-1000).toISOString(),observed_at:new Date(now).toISOString()}};
 set('sensor.last_update_time',new Date(now-3000).toISOString());
 assert.equal(card.cycleStatus(),'');assert.equal(card.cabinAirflowRunning(),false);
}
{
 const {card}=makeCard();
 card.data.alert_notify_services=['notify.mobile_app_test_phone'];
 const markup=card.safetyAlertsPanel();
 assert.match(markup,/name="delay_ignition"[^>]+value="2"/);
 assert.match(markup,/name="delay_unlocked"[^>]+value="5"/);
 assert.match(markup,/notify.mobile_app_test_phone/);
 assert.match(markup,/Fără GPS/);
 assert.match(markup,/name="enabled"\s*>/);
}
console.log('PASS vertical airflow thermal modes, cache-stop timer and time-first safety settings');

// Original catalogue rendering uses one approved local illustration,
// preserves old colour keys and the non-Urban generic fallback.
{
 const {card,set}=makeCard('en');
 set('sensor.model','MG4 EV URBAN');
 card.data.appearance={test:{image_mode:'catalog',color:'stone_green',theme:'light'}};
 const colors=vm.runInContext('COLORS.map(c=>c[0])',ctx);
 for(const color of colors){
   card.data.appearance.test.color=color;
   const markup=card.vehicleImage();
   assert.match(markup,/urban-original\.png\?v=1\.0\.0/);
   assert.ok(markup.includes('data-paint="'+color+'"'));
   assert.ok(!markup.includes('/colors/'));
 }
 assert.match(card.brandLogo(),/mdi:car-electric-outline/);
 assert.ok(!card.coffeeLink().includes('<img'));
 set('sensor.model','MG Cyberster');
 assert.match(card.vehicleImage(),/car-silhouette/);
}
console.log('PASS original exterior catalogue, preserved colour identifiers, local branding and generic fallback');
