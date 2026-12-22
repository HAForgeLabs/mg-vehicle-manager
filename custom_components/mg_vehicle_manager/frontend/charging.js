import {chartPayload,chartMarker,chartHint} from './chart-interaction.js?v=1.0.0';
import {recognizeReceipt} from './receipt-ocr.js?v=1.0.0';
// Charge ledger UI. Missing values are never converted to zero.
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n=v=>v==null||v===''||!Number.isFinite(Number(v))?null:Number(v);
const keys=['wall_kwh','grid_kwh','solar_kwh','battery_kwh','pack_kwh'];
const lang=(c,ro,en,de)=>c.language==='ro'?ro:c.language==='de'?de:en;
const localDate=v=>{if(!v)return '';const d=new Date(v);return Number.isFinite(+d)?new Date(+d-d.getTimezoneOffset()*60000).toISOString().slice(0,19):''};
const iso=v=>v?new Date(v).toISOString():null;
const num=(c,v,d=2)=>n(v)===null?'—':Number(v).toLocaleString(c.locale,{maximumFractionDigits:d});
const settings=c=>c.data.charge_settings?.[c.carId]||{};
export function chargeMetrics(r,capacity){
 capacity=n(r.capacity_kwh)??capacity;
 const wall=n(r.wall_kwh),a=n(r.soc_start_pct),b=n(r.soc_end_pct);
 const explicitPack=n(r.pack_kwh),mgPack=n(r.energy_added_kWh);
 const socPack=!r.observed_only&&a!==null&&b!==null&&a>=0&&b<=100&&b>=a&&n(capacity)>0?(b-a)*capacity/100:null;
 const pack=explicitPack??mgPack??socPack;
 const packSource=explicitPack!==null?'entered':mgPack!==null?'mg':socPack!==null?'soc':'none';
 const packQuality=packSource==='entered'?(r.pack_quality||'unknown'):packSource==='mg'?(/soc|estimat/i.test(r.method||'')?'estimated':'reported'):packSource==='soc'?'estimated':'unknown';
 const source=['grid_kwh','solar_kwh','battery_kwh'].map(k=>n(r[k]));
 const split=r.kind==='home'&&wall!==null&&source.every(v=>v!==null)&&Math.abs(source.reduce((a,b)=>a+b,0)-wall)<=Math.max(.05,wall*.015);
 const fee=n(r.fixed_fee)??0;
 let cost=n(r.paid_cost);
 if(cost===null&&wall!==null){
   if(r.kind==='home'&&split&&['grid_rate','solar_rate','battery_rate'].every((k,i)=>source[i]===0||n(r[k])!==null))cost=source.reduce((sum,v,i)=>sum+v*(n(r[['grid_rate','solar_rate','battery_rate'][i]])??0),fee);
   else if(r.kind!=='home'&&n(r.tariff)!==null)cost=wall*n(r.tariff)+fee;
 }
 if(!r.currency)cost=null;
 const loss=(!r.observed_only||n(r.pack_kwh)!==null)&&wall!==null&&pack!==null&&wall>=pack&&wall>0?wall-pack:null;
 return {wall,pack,packQuality,packSource,split,source,cost,loss,eff:loss===null?null:100*pack/wall,exact:r.wall_quality==='measured'&&packQuality==='measured'};
}
export function sessionEnergyCards(c,r,m){
 const t=(...x)=>lang(c,...x);
 const missing=t('Date indisponibile','Data unavailable','Keine Daten');
 const unit=v=>v===null?'—':num(c,v)+' kWh';
 const quality=(value,q)=>value===null?missing:q==='measured'?t('Măsurată','Measured','Gemessen'):q==='estimated'?t('Estimată','Estimated','Geschätzt'):q==='reported'?t('Raportată','Reported','Gemeldet'):t('Calitate necunoscută','Quality unknown','Qualität unbekannt');
 const packDetail=m.pack===null?missing:m.packSource==='soc'?t('Estimată din SOC și capacitatea utilă','Estimated from SOC and usable capacity','Aus SOC und nutzbarer Kapazität geschätzt'):m.packSource==='mg'?m.packQuality==='estimated'?t('Estimare MG','MG estimate','MG-Schätzung'):t('Raportată de MG','Reported by MG','Von MG gemeldet'):quality(m.pack,m.packQuality);
 const lossDetail=m.loss===null?missing:num(c,100-m.eff,1)+'% · '+(m.exact?t('Diferență măsurată','Measured difference','Gemessene Differenz'):t('Estimare','Estimate','Schätzung'));
 const costDetail=m.cost===null?missing:n(r.paid_cost)!==null?t('Cost înregistrat','Recorded cost','Erfasste Kosten'):t('Calculat din tarife','Calculated from rates','Aus Tarifen berechnet');
 const metric=(key,label,value,detail,primary='')=>`<div class="charge-session-metric ${primary}" data-session-metric="${key}"><small>${esc(label)}</small><strong>${esc(value)}</strong><small>${esc(detail)}</small></div>`;
 return '<div class="charge-session-metrics">'+[
  metric('pack',t('Energie acumulată în baterie','Energy added to battery','Energie in Fahrzeugbatterie'),unit(m.pack),packDetail,'charge-session-primary'),
  metric('wall',t('Energie furnizată de stație','Energy supplied by charger','Von Ladestation gelieferte Energie'),unit(m.wall),quality(m.wall,r.wall_quality)),
  metric('loss',t('Pierderi / consum auxiliar','Losses / auxiliary use','Verluste / Nebenverbrauch'),unit(m.loss),lossDetail),
  metric('cost',t('Cost total','Total cost','Gesamtkosten'),m.cost===null?'—':num(c,m.cost)+' '+r.currency,costDetail)
 ].join('')+'</div>';
}
function fields(c) {
 const t=(...x)=>lang(c,...x);
 return {
 wall_kwh:t('Energie furnizată (kWh)','Energy supplied (kWh)','Gelieferte Energie (kWh)'),
 grid_kwh:t('Din rețea (kWh)','Grid (kWh)','Netz (kWh)'),
 solar_kwh:t('Din panouri (kWh)','Solar (kWh)','Solar (kWh)'),
 battery_kwh:t('Din bateria casei (kWh)','Home battery (kWh)','Hausspeicher (kWh)'),
 pack_kwh:t('Energie acumulată în bateria EV (kWh)','Energy added to EV battery (kWh)','Energie in Fahrzeugbatterie (kWh)'),
 soc_start_pct:t('SOC inițial (%)','Initial SOC (%)','SOC zu Beginn (%)'),
 soc_end_pct:t('SOC final (%)','Final SOC (%)','SOC am Ende (%)'),
 tariff:t('Tarif stație / kWh','Station tariff / kWh','Ladetarif / kWh'),
 grid_rate:t('Cost rețea / kWh','Grid cost / kWh','Netzkosten / kWh'),
 solar_rate:t('Cost solar / kWh','Solar cost / kWh','Solarkosten / kWh'),
 battery_rate:t('Cost baterie casă / kWh','Home battery cost / kWh','Speicherkosten / kWh'),
 fixed_fee:t('Taxe suplimentare','Additional fees','Zusatzgebühren'),
 paid_cost:t('Cost total facturat (inclusiv taxe)','Total billed cost (including fees)','Rechnungsbetrag (inkl. Gebühren)'),
 station:t('Stație','Station','Ladestation'),operator:t('Operator','Operator','Betreiber'),
 location:t('Locație','Location','Ort'),notes:t('Observații','Notes','Notizen'),receipt_average_power_kw:t('Putere medie (kW)','Average power (kW)','Durchschnittsleistung (kW)'),receipt_peak_power_kw:t('Putere maximă (kW)','Peak power (kW)','Spitzenleistung (kW)'),receipt_duration_s:t('Durată raportată (secunde)','Reported duration (seconds)','Gemeldete Dauer (Sekunden)')
 };
}
function choices(c){
 const t=(...x)=>lang(c,...x);
 return {unknown:t('Neclasificată','Unclassified','Nicht zugeordnet'),home:t('Acasă','Home','Zuhause'),public:t('Stație publică','Public station','Öffentliche Ladestation'),work:t('Serviciu','Work','Arbeit'),other:t('Altă locație','Other location','Anderer Ort')};
}
function input(label,k,v,typ='text',extra=''){return '<label>'+esc(label)+'<input name="'+k+'" type="'+typ+'" value="'+esc(v)+'" '+extra+'></label>'}
function select(label,k,v,opts){return '<label>'+esc(label)+'<select name="'+k+'">'+Object.entries(opts).map(([id,name])=>'<option value="'+esc(id)+'" '+(id===v?'selected':'')+'>'+esc(name)+'</option>').join('')+'</select></label>'}
function button(name,attr,cls=''){return '<button type="button" class="'+cls+'" '+attr+'>'+esc(name)+'</button>'}
function sessionForm(c,r){
 const t=(...x)=>lang(c,...x),f=fields(c),cfg=settings(c);
 const numeric=k=>input(f[k],k,r[k], 'number', 'min="0" max="'+(k.startsWith('soc_')?100:1000000)+'" step="any"');
 const quality={unknown:t('Necunoscută','Unknown','Unbekannt'),measured:t('Măsurată','Measured','Gemessen'),estimated:t('Estimată','Estimated','Geschätzt')};
 const presets=(c.data.charges||[]).filter(x=>x.car===c.carId&&x.station);
 const unique=[...new Map(presets.map(x=>[x.station,x])).values()];
 return c.section(t('Detalii sesiune','Session details','Sitzungsdetails'),`<form id="charge-session-form"> <div class="prep-box charge-receipt-first"><b>${t('Adaugă bonul sau captura încărcării','Add receipt or charging screenshot','Beleg oder Lade-Screenshot hinzufügen')}</b>
 <label class="charge-upload"><ha-icon icon="mdi:camera-plus-outline"></ha-icon><span>${t('Alege fotografia','Choose image','Bild auswählen')}</span><input id="charge-receipt" type="file" accept="image/png,image/jpeg,image/webp"></label>
 <div class="actions"><label class="ocr-language"><span>${t('Limba bonului','Receipt language','Belegsprache')}</span> <select id="charge-ocr-language" aria-label="${t('Limba bonului','Receipt language','Belegsprache')}"><option value="auto">${t('Automat','Automatic','Automatisch')}</option><option value="ron">Română</option><option value="eng">English</option><option value="deu">Deutsch</option><option value="fra">Français</option><option value="spa">Español</option></select></label>${button(t('Reîncearcă citirea','Retry reading','Lesen wiederholen'),'data-charge-ocr')}${button(t('Completează manual','Enter manually','Manuell ausfüllen'),'data-charge-manual')}${r.has_receipt?button(t('Vezi bonul','View receipt','Beleg anzeigen'),'data-charge-view')+button(t('Șterge bonul','Remove receipt','Beleg entfernen'),'data-charge-remove'):''}</div>
 <img id="charge-preview" hidden style="max-width:100%;max-height:300px;object-fit:contain" alt="Receipt"><details id="charge-ocr-details" hidden><summary>${t('Text recunoscut','Recognized text','Erkannter Text')}</summary><pre id="charge-ocr-text" hidden style="white-space:pre-wrap;overflow-wrap:anywhere;max-height:180px;overflow:auto"></pre></details>
 <div id="charge-ocr-status" role="status"></div><small>${t('Imaginea este citită în browser, fără servicii externe. Verifică toate valorile înainte de salvare.','The image is read in your browser, without external services. Verify all values before saving.','Das Bild wird ohne externe Dienste im Browser gelesen. Alle Werte vor dem Speichern prüfen.')}</small></div>

 <div class="charge-fields charge-time-fields">
 ${(!r.id||['manual','observed'].includes(r.origin))?input(t('Început','Start','Beginn'),'start_ts',localDate(r.start_ts),'datetime-local','required step="1"')+input(t('Sfârșit','End','Ende'),'end_ts',localDate(r.end_ts),'datetime-local','required step="1"'):`<small class="charge-full-field">${esc(c.localTime(r.start_ts))} — ${esc(c.localTime(r.end_ts))}</small>`}
 ${select(t('Loc încărcare','Charging location','Ladeort'),'kind',r.kind||'unknown',choices(c))}
 ${unique.length?select(t('Stații memorate','Saved stations','Gespeicherte Stationen'),'preset','',{'':t('Alege opțional','Optional selection','Optional auswählen'),...Object.fromEntries(unique.map(x=>[x.station,x.station]))}):''}
 ${select(t('Tip încărcare','Charging type','Ladeart'),'charge_type',r.charge_type||'unknown',{unknown:'—',AC:'AC',DC:'DC'})}</div>
 <small class="receipt-time-hint">${t('Orele din bon sunt cele locale afișate. Verifică fusul orar înainte de salvare; orele introduse se interpretează în fusul dispozitivului.','Receipt times are the printed local times. Check the time zone before saving; entered times use your device time zone.','Belegzeiten sind die aufgedruckten Ortszeiten. Zeitzone vor dem Speichern prüfen; Eingaben nutzen die Gerätezeitzone.')}</small>
 <div class="charge-fields charge-station-fields">${['station','operator','location'].map(k=>input(f[k],k,r[k],'text','maxlength="150"')).join('')}</div>
 <div class="charge-fields">${numeric('soc_start_pct')+numeric('soc_end_pct')}</div>
 <details id="receipt-observations" ${['receipt_average_power_kw','receipt_peak_power_kw','receipt_duration_s'].some(k=>r[k]!=null)?'open':''}><summary>${t('Alte valori raportate pe bon','Other receipt readings','Weitere Belegwerte')}</summary><div class="charge-fields">${['receipt_average_power_kw','receipt_peak_power_kw','receipt_duration_s'].map(numeric).join('')}</div></details>
 <div class="charge-fields">${numeric('wall_kwh')+select(t('Calitate energie furnizată','Supplied energy quality','Qualität gelieferter Energie'),'wall_quality',r.wall_quality||'unknown',quality)+numeric('pack_kwh')+select(t('Calitate energie acumulată','Battery energy quality','Qualität Batterieenergie'),'pack_quality',r.pack_quality||'unknown',quality)}</div>
 ${r.energy_added_kWh!=null?`<small>MG: ${num(c,r.energy_added_kWh)} kWh · ${esc(r.method||'')}</small>`:''}
 <details ${r.kind==='home'?'open':''}><summary>${t('Surse acasă și tarife','Home sources and rates','Stromquellen und Tarife zuhause')}</summary><div class="charge-fields">${['grid_kwh','solar_kwh','battery_kwh','grid_rate','solar_rate','battery_rate'].map(numeric).join('')}</div>${r.id?button(t('Citește contoarele configurate','Read configured meters','Konfigurierte Zähler lesen'),'data-charge-meters'):''}<small>${t('Numai contoare dedicate EV. Nu utiliza consumul întregii case. Citirea din istoric este o aproximare a limitelor sesiunii.','Dedicated EV meters only, not whole-home usage. Recorder readings approximate session boundaries.','Nur eigene EV-Zähler, kein Hausverbrauch. Historienwerte sind zeitlich angenähert.')}</small></details>
 <div class="charge-fields">${input(t('Monedă (ISO)','Currency (ISO)','Währung (ISO)'),'currency',r.currency||cfg.currency||c._hass?.config?.currency||'','text','maxlength="3" pattern="[A-Za-z]{3}"')+['tariff','fixed_fee','paid_cost'].map(numeric).join('')}</div>
 <small>${t('Costul facturat are prioritate; acasă folosim tarifele pe surse doar dacă distribuția este completă.','Billed cost takes precedence; home source rates require a complete split.','Rechnungsbetrag hat Vorrang; zuhause sind vollständige Quellenwerte nötig.')}</small>
 <div class="charge-fields charge-extra">${input(f.notes,'notes',r.notes,'text','maxlength="1000"')}</div>
 <div id="charge-form-status" role="status"></div><div class="actions"><button type="submit" class="primary">${t('Salvează','Save','Speichern')}</button>${button(t('Renunță','Cancel','Abbrechen'),'data-charge-cancel')}</div></form>`);
}
function configForm(c){
 const t=(...x)=>lang(c,...x),f=fields(c),cfg=settings(c);
 const opts={'':t('Niciun senzor','No sensor','Kein Sensor'),...Object.fromEntries(Object.entries(c._hass.states).filter(([id,s])=>id.startsWith('sensor.')&&['Wh','kWh'].includes(s.attributes.unit_of_measurement)&&['total','total_increasing'].includes(s.attributes.state_class)).map(([id,s])=>[id,(s.attributes.friendly_name||id)+' · '+id]))};
 return c.section(t('Configurare încărcări','Charging settings','Ladeeinstellungen'),`<form id="charge-config-form"><small>${t('Opțional: selectează contoare cumulative dedicate încărcării EV, nu consumul total al casei.','Optional: choose cumulative meters dedicated to EV charging, not total house consumption.','Optional: kumulative EV-Zähler auswählen, nicht den Hausverbrauch.')}</small>
 ${keys.map(k=>select(f[k],k,cfg.meters?.[k]||'',opts)).join('')}
 <div class="charge-fields">${input(t('Monedă implicită','Default currency','Standardwährung'),'currency',cfg.currency||c._hass?.config?.currency||'','text','maxlength="3" pattern="[A-Za-z]{3}"')}${['grid_rate','solar_rate','battery_rate'].map(k=>input(f[k],k,cfg[k],'number','min="0" step="any"')).join('')}</div>
 <label><input type="checkbox" name="notify" ${cfg.notify!==false?'checked':''}>${t('Notificare la finalizare','Completion notification','Benachrichtigung nach Laden')}</label>
 <label><input type="checkbox" name="auto_home_meter" ${cfg.auto_home_meter?'checked':''}>${t('Detectează și completează automat încărcările acasă (contor dedicat exclusiv acestei mașini)','Automatically detect and fill home charging (meter exclusive to this car)','Heimladungen automatisch erfassen (Zähler ausschließlich für dieses Fahrzeug)')}</label>
 <label><input type="checkbox" name="energy_import" ${cfg.energy_import?'checked':''}>${t('Acceptă importul opțional din Energy Manager','Accept optional Energy Manager import','Optionalen Energy Manager Import erlauben')}</label>
 <small>${t('Importul necesită ca Energy Manager să trimită evenimentul compatibil cu ID-ul acestei mașini.','Import requires Energy Manager to send the compatible event with this vehicle ID.','Import benötigt ein kompatibles Event mit dieser Fahrzeug-ID.')}</small><small>${esc(c.carId)}</small>
 <div id="charge-form-status" role="status"></div><div class="actions"><button type="submit" class="primary">${t('Salvează','Save','Speichern')}</button>${button(t('Renunță','Cancel','Abbrechen'),'data-charge-cancel')}</div></form>`);
}
// Observed values only: do not interpolate through telemetry gaps.
export function curvePoints(points){
 return (Array.isArray(points)?points:[]).filter(p=>p&&Number.isFinite(Date.parse(p.at))&&n(p.power_kw)!==null&&n(p.power_kw)>=0&&n(p.power_kw)<=1000).map(p=>({at:p.at,ts:Date.parse(p.at),kw:n(p.power_kw),soc:n(p.soc)!==null&&n(p.soc)>=0&&n(p.soc)<=100?n(p.soc):null})).sort((a,b)=>a.ts-b.ts);
}
// Four evenly spaced ticks using an intuitive step, including constant SOC
// and edge values (0% / 100%). Never extrapolate data beyond observations.
export function socAxis(points,full=false){
 const v=points.filter(p=>p.soc!==null&&Number.isFinite(p.soc)).map(p=>p.soc);
 if(full||!v.length)return {min:0,max:100,step:25};
 const lo=Math.min(...v),hi=Math.max(...v),span=Math.max(2,(hi-lo)*1.25);
 const step=[.5,1,2,2.5,5,10,20,25].find(x=>4*x>=span)||25;
 const width=4*step,mid=(lo+hi)/2;
 let min=Math.floor((mid-width/2)/step)*step;
 if(min+width<hi)min=Math.ceil((hi-width)/step)*step;
 min=Math.max(0,Math.min(100-width,min));
 return {min,max:min+width,step};
}
function powerPlot(c,points,bySoc,top){
 const t=(...x)=>lang(c,...x),v=bySoc?points.filter(p=>p.soc!==null):points;
 const title=bySoc?t('Putere / SOC','Power / SOC','Leistung / SOC'):t('Putere / timp','Power / time','Leistung / Zeit');
 if(!v.length)return '<div class="charge-plot"><b>'+title+'</b><small>'+t('Date insuficiente','Not enough data','Nicht genügend Daten')+'</small></div>';
 const W=440,H=205,L=48,R=14,T=16,B=36,plotW=W-L-R,plotH=H-T-B;
 const start=points[0].ts,duration=Math.max(1,(points.at(-1).ts-start)/60000);
 const fullSoc=c.chargeSocMode==='full',axis=socAxis(v,fullSoc);
 const x=p=>L+(bySoc?(p.soc-axis.min)/(axis.max-axis.min):(p.ts-start)/60000/duration)*plotW;
 const y=p=>T+plotH*(1-p.kw/top);
 const format=(v,d=1)=>Number(v.toFixed(d)).toLocaleString(c.locale,{maximumFractionDigits:d});
 const ticks=Array.from({length:5},(_,i)=>i/4);
 const rangeButtons=bySoc?`<div class="soc-range-control" role="group" aria-label="${t('Interval SOC','SOC range','SOC-Bereich')}"><button type="button" data-charge-soc-mode="session" aria-pressed="${!fullSoc}" ${c.edit?'disabled':''}>${t('Sesiune','Session','Sitzung')}</button><button type="button" data-charge-soc-mode="full" aria-pressed="${fullSoc}" ${c.edit?'disabled':''}>0–100%</button></div>`:'';
 const path=[];let prev=null;
 for(const p of v){const connect=prev&&p.ts-prev.ts<=300000&&(!bySoc||p.soc>=prev.soc);path.push((connect?'L':'M')+x(p).toFixed(2)+' '+y(p).toFixed(2));prev=p;}
 const step=Math.max(1,Math.ceil(v.length/220));
 const dots=v.filter((_,i)=>i%step===0||i===v.length-1).map(p=>'<circle cx="'+x(p).toFixed(2)+'" cy="'+y(p).toFixed(2)+'" r="2.6" fill="currentColor"><title>'+esc(c.localTime(p.at))+' · '+format(p.kw)+' kW'+(p.soc===null?'':' · '+format(p.soc)+'%')+'</title></circle>').join('');
 return `<div class="charge-plot mg-chart" data-interactive-chart="power-${bySoc?'soc':'time'}-${points[0].at}" data-chart-unit="kW" data-chart-top="${T}" data-chart-bottom="${H-B}" data-chart-points="${chartPayload(v.map(p=>({at:p.at,value:p.kw,soc:p.soc,x:x(p),y:y(p)})))}"><div class="charge-plot-heading"><b>${title}</b>${rangeButtons}</div><svg class="charge-chart" viewBox="0 0 ${W} ${H}" tabindex="0" role="img" aria-label="${esc(title)}">
 <g class="charge-chart-grid">${ticks.map(k=>`<line x1="${L}" y1="${T+plotH*(1-k)}" x2="${W-R}" y2="${T+plotH*(1-k)}"/><line x1="${L+k*plotW}" y1="${T}" x2="${L+k*plotW}" y2="${T+plotH}"/>`).join('')}</g>
 <g class="charge-chart-labels">${ticks.map(k=>`<text x="${L-6}" y="${T+plotH*(1-k)+4}" text-anchor="end">${format(top*k)}</text><text x="${L+k*plotW}" y="${H-18}" text-anchor="${k===0?'start':k===1?'end':'middle'}">${format(bySoc?axis.min+(axis.max-axis.min)*k:duration*k,bySoc?(axis.step%1?1:0):1)}${bySoc?'%':''}</text>`).join('')}<text x="${L-6}" y="10" text-anchor="end">kW</text>${bySoc?'':`<text x="${W-R}" y="${H-4}" text-anchor="end">min</text>`}</g>
 <g class="charge-curve-line"><path d="${path.join(' ')}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>${dots}${chartMarker()}</g></svg><div class="mg-chart-info" data-chart-info role="status">${chartHint(c)}</div></div>`;
}
export function curvePanel(c,raw){
 const t=(...x)=>lang(c,...x),points=curvePoints(raw);
 if(!points.length)return `<div class="charge-curve-empty"><small>${t('Nu există încă puncte de curbă înregistrate pentru această sesiune.','No recorded curve samples for this session yet.','Noch keine Kurvenmesswerte für diese Sitzung.')}</small></div>`;
 const peak=Math.max(...points.map(p=>p.kw)),top=Math.max(1,Math.ceil(peak/(peak>20?10:peak>5?5:1))*(peak>20?10:peak>5?5:1));
 return `<div class="charge-curve"><div class="charge-curve-meta"><span>${t('Putere maximă observată','Maximum observed power','Maximal beobachtete Leistung')}: <b>${num(c,peak,2)} kW</b></span><small>${points.length} ${t('puncte','samples','Messpunkte')} · ${esc(c.localTime(points[0].at))} – ${esc(c.localTime(points.at(-1).at))}</small></div><div class="charge-plots">${powerPlot(c,points,false,top)+powerPlot(c,points,true,top)}</div><small>${t('Date MG observate, nu puterea de la priză. Întreruperile de peste 5 minute nu sunt unite. Timpul pornește de la prima citire, nu neapărat de la conectare.','Observed MG data, not wall power. Gaps over 5 minutes are not connected. Time starts at the first reading, not necessarily plug-in.','Beobachtete MG-Daten, keine Netzleistung. Lücken über 5 Minuten werden nicht verbunden. Zeit ab erster Messung, nicht zwingend ab Anschluss.')}</small></div>`;
}
function liveChargingPanel(c){
 const t=(...x)=>lang(c,...x),live=c.data.charge_live?.[c.carId]||{},points=live.points||[],active=live.mode==='active',inactive=live.mode==='inactive';
 const heading=active?t('Încărcare în desfășurare','Charging in progress','Ladevorgang läuft'):inactive?t('Nu se încarcă în prezent','Not currently charging','Aktuell kein Ladevorgang'):t('Starea încărcării neconfirmată','Charging state unconfirmed','Ladestatus nicht bestätigt');
 return `<div class="charge-live ${active?'is-charging':''}"><div class="charge-live-header"><span class="charge-live-dot"></span><div><b>${heading}</b>${active?`<small>${t('Sesiunea se salvează automat la finalizare.','The session is recorded automatically on completion.','Die Sitzung wird bei Abschluss automatisch gespeichert.')}</small>`:''}</div>${active?`<strong>${live.power_kw!=null?num(c,live.power_kw)+' kW':'—'}${live.soc!=null?' · '+num(c,live.soc,1)+'%':''}</strong>`:''}</div>${active||points.length?curvePanel(c,points):''}</div>`;
}
export function chargingPanel(c){
 const t=(...x)=>lang(c,...x),f=fields(c),types=choices(c),capacity=c.data.capacities?.[c.carId],period=c.chargePeriod||'month';
 const all=(c.data.charges||[]).filter(r=>r.car===c.carId).sort((a,b)=>Date.parse(b.end_ts)-Date.parse(a.end_ts));
 const date=d=>new Intl.DateTimeFormat('sv-SE',{timeZone:c._hass?.config?.time_zone,year:'numeric',month:'2-digit',day:'2-digit'}).format(d);
 const today=date(new Date()),selectedMonth=c.chargeMonth||today.slice(0,7),rows=all.filter(r=>{if(c.chargeTypeFilter&&c.chargeTypeFilter!=='all'&&(r.charge_type||'unknown')!==c.chargeTypeFilter)return false;if(c.chargeKindFilter&&c.chargeKindFilter!=='all'&&(r.kind||'unknown')!==c.chargeKindFilter)return false;const d=new Date(r.end_ts);if(!Number.isFinite(+d))return false;const day=date(d);return period==='all'||(period==='month'?day.slice(0,7)===selectedMonth:day.slice(0,4)===today.slice(0,4));});
 const monthKeys=new Set([selectedMonth,...all.map(r=>{const d=new Date(r.end_ts);return Number.isFinite(+d)?date(d).slice(0,7):null}).filter(Boolean)]);
 for(let i=0;i<24;i++){const [year,month]=today.split('-').map(Number);const d=new Date(Date.UTC(year,month-1-i,1));monthKeys.add(d.toISOString().slice(0,7));}
 const monthOptions=Object.fromEntries([...monthKeys].filter(k=>/^\d{4}-\d{2}$/.test(k)).sort().reverse().map(k=>[k,new Intl.DateTimeFormat(c.locale,{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(k+'-01T00:00:00Z'))]));
 const metrics=rows.map(r=>chargeMetrics(r,capacity)),sum=k=>{const v=metrics.map(m=>m[k]).filter(x=>x!==null);return v.length?v.reduce((a,b)=>a+b,0):null};
 const costs={};rows.forEach((r,i)=>{const m=metrics[i];if(m.cost!==null){const x=costs[r.currency]||={cost:0,energy:0,complete:true,count:0};x.cost+=m.cost;x.count++;if(m.wall===null)x.complete=false;else x.energy+=m.wall;}});
 const card=(label,value,detail='')=>`<div class="metric"><small>${esc(label)}</small><strong>${esc(value)}</strong>${detail?`<small>${esc(detail)}</small>`:''}</div>`;
 const covered=k=>rows.length?metrics.filter(m=>m[k]!==null).length+'/'+rows.length:'';
 const summary=card(t('Sesiuni','Sessions','Sitzungen'),rows.length)+card(f.wall_kwh,num(c,sum('wall'))+' kWh',covered('wall'))+card(f.pack_kwh,num(c,sum('pack'))+' kWh',(rows.length?covered('pack')+' · ':'')+t('raportat / estimat','reported / estimated','gemeldet / geschätzt'))+card(t('Pierderi / consum auxiliar estimat','Estimated losses / auxiliary use','Geschätzte Verluste / Nebenverbrauch'),num(c,sum('loss'))+' kWh',covered('loss'))+
 card(t('Cost cunoscut / calculat','Known / calculated cost','Bekannte / berechnete Kosten'),Object.entries(costs).map(([cur,x])=>num(c,x.cost)+' '+cur+' ('+x.count+'/'+rows.length+')').join(' · ')||'—')+card(t('Cost mediu / kWh','Average cost / kWh','Ø Kosten / kWh'),Object.entries(costs).filter(([cur,x])=>x.complete&&x.energy>0).map(([cur,x])=>num(c,x.cost/x.energy,3)+' '+cur).join(' · ')||'—');
 const tripKm=(c.data.trips||[]).filter(r=>r.car===c.carId).filter(r=>{const d=new Date(r.end_ts);if(!Number.isFinite(+d))return false;const day=date(d);return period==='all'||(period==='month'?day.slice(0,7)===selectedMonth:day.slice(0,4)===today.slice(0,4))}).reduce((a,r)=>a+Math.max(0,n(r.distance_km)||0),0);
 const per100=Object.entries(costs).filter(([cur,x])=>x.count===rows.length&&tripKm>0&&(!c.chargeTypeFilter||c.chargeTypeFilter==='all')&&(!c.chargeKindFilter||c.chargeKindFilter==='all')).map(([cur,x])=>num(c,100*x.cost/tripKm)+' '+cur+'/100 km').join(' · ');
 const sourceTotals=[0,1,2].map(i=>{const valid=metrics.filter(x=>x.split);return valid.length?num(c,valid.reduce((s,x)=>s+x.source[i],0))+' kWh':'—'});
 const receiptExtra=r=>{const parts=[];if(n(r.receipt_duration_s)!==null){const seconds=Math.round(r.receipt_duration_s);parts.push(t('Durată bon','Receipt duration','Belegdauer')+': '+Math.floor(seconds/60)+' min '+seconds%60+' s')}if(n(r.receipt_average_power_kw)!==null)parts.push(t('Medie','Average','Durchschnitt')+': '+num(c,r.receipt_average_power_kw)+' kW');if(n(r.receipt_peak_power_kw)!==null)parts.push(t('Maxim','Peak','Spitze')+': '+num(c,r.receipt_peak_power_kw)+' kW');return parts.length?`<small>${esc(parts.join(' · '))}</small>`:''};
 const formatRow=(r,i)=>{const m=metrics[i];const split=m.split&&m.wall>0?`<div class="charge-split">${m.source.map((v,j)=>`<i style="width:${100*v/m.source.reduce((a,b)=>a+b,0)}%;background:${['#64748b','#eab308','#16a34a'][j]}"></i>`).join('')}</div><small>${f.grid_kwh}: ${num(c,m.source[0])} · ${f.solar_kwh}: ${num(c,m.source[1])} · ${f.battery_kwh}: ${num(c,m.source[2])}</small>`:'';
 return `<div class="charge-row"><div class="charge-session-head"><div class="charge-session-info"><b>${esc(r.station||types[r.kind]||types.unknown)}</b><small>${esc(c.localTime(r.end_ts))} · ${esc(r.charge_type||'—')} · ${num(c,r.duration_s!=null?r.duration_s/60:null,0)} min${r.timing_approximate?' · '+t('aprox.','approx.','ca.'):''}</small>${r.operator||r.location?`<small>${esc(r.operator||'')} ${esc(r.location||'')}</small>`:''}</div><div class="charge-session-soc"><small>SOC</small><b>${num(c,r.soc_start_pct)}% → ${num(c,r.soc_end_pct)}%</b></div></div>${sessionEnergyCards(c,r,m)}${receiptExtra(r)}${r.observed_only?`<div class="charge-observed"><b>${t('Sesiune recuperată din citiri MG','Recovered from MG readings','Aus MG-Messwerten wiederhergestellt')}</b><small>${r.timing_approximate?t('Interval observat, începutul și sfârșitul pot fi aproximative.','Observed interval; start and end may be approximate.','Beobachtetes Intervall; Beginn und Ende können ungefähr sein.'):t('Citirile MG acoperă doar o parte din sesiune.','MG readings cover only part of the session.','MG-Messwerte decken nur einen Teil des Ladevorgangs ab.')}</small>${r.observed_energy_kwh!=null?`<small>${t('Energie observată estimată','Estimated observed energy','Geschätzte beobachtete Energie')}: ${num(c,r.observed_energy_kwh,3)} kWh</small>`:''}</div>`:''}${m.wall!==null&&m.pack!==null&&m.pack>m.wall?`<small class="notice error">${t('Verifică valorile: energia acumulată depășește energia furnizată.','Check values: stored energy exceeds supplied energy.','Werte prüfen: gespeicherte Energie übersteigt gelieferte Energie.')}</small>`:''}${m.cost!==null&&m.wall>0?`<small>${t('Cost efectiv / kWh','Effective cost / kWh','Effektive Kosten / kWh')}: ${num(c,m.cost/m.wall,3)} ${esc(r.currency)}</small>`:''}${r.tariff!=null?`<small>${f.tariff}: ${num(c,r.tariff,3)} ${esc(r.currency||'')}</small>`:''}${split}<div class="actions">${button(t('Curba de încărcare','Charging curve','Ladekurve'),'data-charge-curve="'+esc(r.id)+'"')}
 ${button(t('Detalii / editează','Details / edit','Details / bearbeiten'),'data-charge-edit="'+esc(r.id)+'"')}${button(t('Șterge','Delete','Löschen'),'data-charge-delete="'+esc(r.id)+'"')}</div>${c.chargeCurveSelection?.car===c.carId&&c.chargeCurveSelection?.id===r.id?curvePanel(c,c.chargeCurveSelection.points):''}</div>`};
 const filterCount=Number(!!c.chargeTypeFilter&&c.chargeTypeFilter!=='all')+Number(!!c.chargeKindFilter&&c.chargeKindFilter!=='all');
 const currentMonth=today.slice(0,7);
 const periods={['month:'+currentMonth]:monthOptions[currentMonth],'year':t('Anul acesta','This year','Dieses Jahr'),'all':t('Tot istoricul','All history','Gesamter Verlauf'),...Object.fromEntries(Object.entries(monthOptions).filter(([k])=>k!==currentMonth).map(([k,label])=>['month:'+k,label]))};
 const periodValue=period==='month'?'month:'+selectedMonth:period;
 const filterLabel=t('Filtre','Filters','Filter')+(filterCount?' · '+filterCount:'');
 const compactHeader=`<header class="charge-dashboard-header">
 <h3>${t('Încărcări','Charging sessions','Ladevorgänge')}</h3>
 <div class="charge-header-actions">
 ${button(t('+ Sesiune','+ Session','+ Sitzung'),'data-charge-new aria-label="'+esc(t('Adaugă sesiune nouă','Add new session','Neue Sitzung hinzufügen'))+'"','primary')}
 <details class="charge-overflow"><summary aria-label="${esc(t('Mai multe acțiuni','More actions','Weitere Aktionen'))}" title="${esc(t('Mai multe acțiuni','More actions','Weitere Aktionen'))}"><ha-icon icon="mdi:dots-horizontal"></ha-icon></summary><div class="charge-overflow-panel">
 <button type="button" data-charge-config><ha-icon icon="mdi:cog-outline"></ha-icon>${t('Configurare','Settings','Einstellungen')}</button>
 <button type="button" data-charge-export><ha-icon icon="mdi:download"></ha-icon>${t('Export CSV','Export CSV','CSV exportieren')}</button>
 </div></details>
 </div>
 <div class="charge-period-bar"><div class="charge-period-select"><select name="charge_period" aria-label="${esc(t('Perioada analizată','Selected period','Ausgewählter Zeitraum'))}">${Object.entries(periods).map(([key,label])=>`<option value="${esc(key)}" ${key===periodValue?'selected':''}>${esc(label)}</option>`).join('')}</select></div>
 <button type="button" data-charge-filters class="${filterCount?'charge-filter-active':''}" aria-expanded="${!!c.chargeFiltersOpen}" aria-controls="charge-filter-panel"><ha-icon icon="mdi:filter-variant"></ha-icon><span>${esc(filterLabel)}</span></button></div></header>
 ${c.chargeFiltersOpen?`<div id="charge-filter-panel" class="charge-fields charge-filters">${select(t('Tip încărcare','Charging type','Ladeart'),'charge_type_filter',c.chargeTypeFilter||'all',{all:t('Toate','All','Alle'),AC:'AC',DC:'DC',unknown:'—'})+select(t('Loc încărcare','Charging location','Ladeort'),'charge_kind_filter',c.chargeKindFilter||'all',{all:t('Toate','All','Alle'),...types})}${filterCount?button(t('Resetează filtrele','Reset filters','Filter zurücksetzen'),'data-charge-filter-reset','charge-filter-reset'):''}</div>`:''}`;
 return `<section class="charge-dashboard">${compactHeader}${liveChargingPanel(c)}<div class="charge-fields charge-summary">${summary}</div><div class="charge-source-title"><b>${t('Surse de energie acasă','Home energy sources','Energiequellen zuhause')}</b></div><div class="charge-fields charge-sources">${['grid_kwh','solar_kwh','battery_kwh'].map((k,i)=>card(f[k],sourceTotals[i])).join('')}</div>${per100?`<div class="charge-fields charge-extra">${card(t('Cheltuieli de încărcare / 100 km în perioadă','Charging spend / 100 km in period','Ladeausgaben / 100 km im Zeitraum'),per100,t('Orientativ: costuri sesiuni / km înregistrați; nu reprezintă consumul real.','Indicative: session costs / recorded km; not actual consumption.','Orientierung: Sitzungskosten / erfasste km; kein tatsächlicher Verbrauch.'))}</div>`:''}<small>${t('Totalurile includ doar sesiunile cu date disponibile; sursele sunt însumate doar când distribuția este completă.','Totals include available data only; source totals require a complete split.','Summen nur aus vorhandenen Daten; Quellen nur bei vollständiger Aufteilung.')}</small></section>`+
 (c.edit?.chargeConfig?configForm(c):c.edit?.chargeSession?sessionForm(c,c.edit.chargeSession):'')+
 c.section(t('Sesiuni','Sessions','Sitzungen'),rows.length?rows.slice(0,c.chargeLimit||50).map(formatRow).join('')+(rows.length>(c.chargeLimit||50)?button(t('Mai multe','Show more','Mehr anzeigen'),'data-charge-more'):''):`<p>${t('Nicio sesiune în perioada selectată.','No sessions in this period.','Keine Ladevorgänge im Zeitraum.')}</p>`);
}
export function chargeCSV(rows,capacity){
 const header=['start_ts','end_ts','kind','station','operator','location','charge_type','soc_start_pct','soc_end_pct','wall_kwh','wall_quality','pack_kwh','pack_quality','grid_kwh','solar_kwh','battery_kwh','loss_kwh','quality','cost','currency','notes','origin','observed_energy_kwh','observed_coverage_s','observed_start_ts','observed_end_ts','timing_approximate','receipt_average_power_kw','receipt_peak_power_kw','receipt_duration_s'];
 const cell=v=>{let s=String(v??'');if(/^[=+\-@\t\r\n]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
 return [header.join(','),...rows.map(r=>{const m=chargeMetrics(r,capacity);return header.map(k=>{const computed={pack_kwh:m.pack,pack_quality:m.packQuality,loss_kwh:m.loss,quality:m.exact?'measured':'estimated_or_unknown',cost:m.cost};return cell(Object.hasOwn(computed,k)?computed[k]:r[k])}).join(',')})].join('\r\n');
}
export function bindCharging(c){
 if(c.tab!=='charging')return;
 const t=(...x)=>lang(c,...x),root=c.shadowRoot,q=s=>root.querySelector(s),all=s=>[...root.querySelectorAll(s)];
 const rows=()=> (c.data.charges||[]).filter(r=>r.car===c.carId);
 const ws=(operation,session={},photo)=>c._hass.callWS({type:'mg_vehicle_manager/charge_session',car:c.carId,operation,session,...(photo?{photo}:{})});
 const status=msg=>{const e=q('#charge-form-status');if(e)e.textContent=msg;};
 const open=(edit)=>{c.edit=edit;c.render();q('form')?.scrollIntoView({block:'start',behavior:'smooth'});};
 const done=async()=>{c.edit=null;c.noticeKind='success';await c.load();c.msg=t('Salvat.','Saved.','Gespeichert.');c.render();};
 const busy=async fn=>{if(c.chargeWorking)return;c.chargeWorking=true;c.busy=true;const buttons=all('button,input[type=file]').filter(x=>!x.disabled);buttons.forEach(x=>x.disabled=true);try{await fn();}catch(e){if(q('#charge-form-status'))status(e.message||String(e));else{c.msg=e.message||String(e);c.noticeKind='error';c.render();}}finally{c.chargeWorking=false;c.busy=false;buttons.forEach(x=>x.disabled=false);all('nav button,#car,[data-refresh]').forEach(x=>x.disabled=false);}};
 const draft=r=>{const cfg=settings(c);return {...Object.fromEntries(['currency','grid_rate','solar_rate','battery_rate'].map(k=>[k,cfg[k]])),...r}};
 q('[data-charge-new]')?.addEventListener('click',()=>open({chargeSession:draft({start_ts:'',end_ts:'',kind:'unknown'})}));
 q('[data-charge-config]')?.addEventListener('click',()=>open({chargeConfig:true}));
 q('[data-charge-cancel]')?.addEventListener('click',()=>{c.edit=null;c.render()});
 all('[data-charge-edit]').forEach(e=>e.onclick=()=>open({chargeSession:draft(rows().find(r=>r.id===e.dataset.chargeEdit))}));
 all('[data-charge-delete]').forEach(e=>e.onclick=()=>{if(confirm(t('Ștergi această sesiune și bonul?','Delete this session and its receipt?','Sitzung und Beleg löschen?')))busy(async()=>{await ws('delete',{id:e.dataset.chargeDelete});await done()})});
 q('[name="charge_period"]')?.addEventListener('change',e=>{
   const value=e.target.value;
   if(value.startsWith('month:')){c.chargePeriod='month';c.chargeMonth=value.slice(6)}
   else if(value==='all'||value==='year'){c.chargePeriod=value}
   c.edit=null;c.chargeLimit=50;c.render();
 });
 q('[data-charge-filters]')?.addEventListener('click',()=>{c.chargeFiltersOpen=!c.chargeFiltersOpen;c.render()});
 q('[data-charge-filter-reset]')?.addEventListener('click',()=>{c.chargeTypeFilter='all';c.chargeKindFilter='all';c.chargeLimit=50;c.render()});
 q('[name="charge_type_filter"]')?.addEventListener('change',e=>{c.chargeTypeFilter=e.target.value;c.edit=null;c.render()});q('[name="charge_kind_filter"]')?.addEventListener('change',e=>{c.chargeKindFilter=e.target.value;c.edit=null;c.render()});
 q('[data-charge-more]')?.addEventListener('click',()=>{c.chargeLimit=(c.chargeLimit||50)+50;c.render()});
 q('[data-charge-export]')?.addEventListener('click',()=>{const menu=q('.charge-overflow');if(menu)menu.open=false;const url=URL.createObjectURL(new Blob(['\ufeff',chargeCSV(rows(),c.data.capacities?.[c.carId])],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='mg-charging-sessions.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)});
 all('[data-charge-soc-mode]').forEach(e=>e.onclick=()=>{if(c.edit||c.chargeWorking)return;c.chargeSocMode=e.dataset.chargeSocMode;c.render();});
 all('[data-charge-curve]').forEach(e=>e.onclick=()=>busy(async()=>{
   const id=e.dataset.chargeCurve;
   if(c.chargeCurveSelection?.car===c.carId&&c.chargeCurveSelection?.id===id)c.chargeCurveSelection=null;
   else c.chargeCurveSelection={car:c.carId,id,points:await ws('curve',{id})};
   c.render();
 }));
 const cfg=q('#charge-config-form');
 if(cfg)cfg.onsubmit=e=>{e.preventDefault();busy(async()=>{const fd=new FormData(cfg),data=Object.fromEntries(fd);data.meters=Object.fromEntries(keys.map(k=>[k,data[k]]));data.notify=fd.has('notify');data.energy_import=fd.has('energy_import');data.auto_home_meter=fd.has('auto_home_meter');await c._hass.callWS({type:'mg_vehicle_manager/charge_settings',car:c.carId,settings:data});await done()})};
 const form=q('#charge-session-form');if(!form)return;
 const r=c.edit.chargeSession;
 const fill=(data,onlyEmpty=false)=>Object.entries(data).forEach(([k,v])=>{if(form.elements[k]&&v!=null&&(!onlyEmpty||!form.elements[k].value))form.elements[k].value=v});
 if(form.elements.preset)form.elements.preset.onchange=()=>{const prev=rows().find(x=>x.station===form.elements.preset.value);if(prev){const keys=['station','operator','location','kind','charge_type','tariff','currency'];fill(Object.fromEntries(keys.map(k=>[k,prev[k]])));for(const k of keys){dirty.add(k);proposed.delete(k);form.elements[k]?.classList.remove('ocr-found','ocr-missing')}}};
 const preview=photo=>{const img=q('#charge-preview');img.src='data:image/webp;base64,'+photo;img.hidden=false};
 const file=q('#charge-receipt');let photo=null,originalFile=null;
 const dirty=new Set(),proposed=new Map();
 form.addEventListener('input',e=>{if(e.target.name){dirty.add(e.target.name);e.target.classList.remove('ocr-found','ocr-missing');proposed.delete(e.target.name)}});
 const ocrStatus=(msg,kind='info')=>{const el=q('#charge-ocr-status');if(el){el.textContent=msg;el.className='charge-ocr-status '+kind;}};
 const clearProposed=()=>{for(const [key,initial] of proposed){const el=form.elements[key];if(el&&!dirty.has(key)){el.value=initial;el.classList.remove('ocr-found')}}proposed.clear();};
 const readPhoto=async image=>{
  if(!image){ocrStatus(t('Selectează mai întâi o imagine.','Select an image first.','Zuerst ein Bild auswählen.'),'warning');return;}
  const priorText=q('#charge-ocr-text');priorText.textContent='';priorText.hidden=true;q('#charge-ocr-details').hidden=true;
  ocrStatus(t('Se citește automat imaginea…','Reading image automatically…','Bild wird automatisch gelesen…'));
  try{
   const recognized=await recognizeReceipt(originalFile||'data:image/webp;base64,'+image,progress=>{
    if(progress.status==='recognizing text'){
      const percent=Math.max(0,Math.min(100,Math.round((progress.progress||0)*100)));
      ocrStatus(t('Se citește imaginea… ','Reading image… ','Bild wird gelesen… ')+(progress.attempt?progress.attempt+'/'+progress.total+' · ':'')+percent+'%');
    }else ocrStatus(t('Se pregătește motorul OCR local…','Preparing local OCR engine…','Lokale OCR wird vorbereitet…'));
   },{language:q('#charge-ocr-language')?.value||'auto'});
   const node=q('#charge-ocr-text');node.textContent=(recognized.passes||[]).length>1?recognized.passes.map((p,i)=>'['+(i+1)+' · '+p.language+' · '+p.mode+']\n'+p.text).join('\n\n'):recognized.text||'';node.hidden=!recognized.text;q('#charge-ocr-details').hidden=!recognized.text;
   if(!recognized.text.trim()||(recognized.confidence!==null&&recognized.confidence<35)){
    ocrStatus(t('Textul nu poate fi citit suficient de clar. Reîncearcă cu o imagine mai bună sau completează manual.','Text could not be read clearly enough. Retry with a better image or enter manually.','Text ist nicht ausreichend lesbar. Ein besseres Bild versuchen oder manuell ausfüllen.'),'warning');return;
   }
   const result=await ws('ocr_text',{text:recognized.text,passes:recognized.passes});
   const suggestions=result.suggestions||{};
   if(result.document_kind==='multiple'){
    ocrStatus(t('Imaginea conține un istoric sau un total agregat. Alege detaliile unei singure sesiuni.','The image contains history or an aggregate total. Select one session’s details.','Das Bild enthält mehrere Ladevorgänge oder eine Gesamtabrechnung. Wähle einen einzelnen Ladevorgang.'),'warning');return;
   }
   const live=result.document_kind==='live';
   const conflicts=Array.isArray(result.conflicts)?result.conflicts:[];
   const caution=(live?t(' Încărcare în curs sau cost estimat: suma plătită nu a fost completată.',' Charging in progress or estimated cost: amount paid was not filled.',' Ladevorgang läuft oder Kosten geschätzt: bezahlter Betrag nicht übernommen.'):'')+(conflicts.length?t(' Valori contradictorii sau incerte: '+conflicts.length+' câmpuri rămân de verificat.',' Conflicting or uncertain readings: '+conflicts.length+' fields need review.',' Widersprüchliche oder unsichere Werte: '+conflicts.length+' Felder prüfen.'):'');
   if(result.status!=='ok'||!Object.keys(suggestions).length){
    ocrStatus(t('Nu am putut citi datele. Reîncearcă cu o fotografie clară sau completează manual.','Could not read the data. Retry with a clear image or enter manually.','Daten konnten nicht gelesen werden. Erneut versuchen oder manuell eingeben.')+caution,'warning');
    return;
   }
   let count=0;
   for(const [key,value] of Object.entries(suggestions)){
    const el=form.elements[key];if(!el||value==null||dirty.has(key))continue;
    if(el.value&&!(key==='currency'&&!r.id)&&!(key==='kind'&&el.value==='unknown')&&!(key==='charge_type'&&el.value==='unknown'))continue;
    const initial=el.value;el.value=value;if(el.value==='')continue;el.classList.add('ocr-found');el.classList.remove('ocr-missing');proposed.set(key,initial);if(key.startsWith('receipt_'))q('#receipt-observations').open=true;count++;
   }
   const missing=['start_ts','end_ts','wall_kwh','paid_cost','tariff','soc_start_pct','soc_end_pct'].filter(k=>form.elements[k]&&!form.elements[k].value);
   for(const k of missing)form.elements[k].classList.add('ocr-missing');
   ocrStatus((count?t('Am completat automat ','Automatically filled ','Automatisch ausgefüllt: ')+count+t(' câmpuri. Verifică valorile și completează ce lipsește.',' fields. Check values and fill missing data.',' Felder. Werte prüfen und fehlende ergänzen.'):t('Date citite, dar câmpurile au deja valori sau necesită completare manuală.','Data read; fields already contain values or need manual entry.','Daten gelesen; Felder bereits belegt oder manuell ergänzen.'))+caution,count&&!live&&!conflicts.length?'success':'warning');
  }catch(e){ocrStatus(t('Citirea a eșuat. Poți reîncerca sau completa manual.','Reading failed. Retry or enter manually.','Lesen fehlgeschlagen. Erneut versuchen oder manuell eingeben.'),'warning');}
 };
 file.onchange=()=>busy(async()=>{if(!file.files[0])return;photo=null;originalFile=file.files[0];clearProposed();try{photo=await c.encodePhoto(originalFile);preview(photo);await readPhoto(photo)}catch(e){ocrStatus(t('Imaginea nu a putut fi deschisă. Reîncearcă sau completează manual.','Image could not be opened. Retry or enter manually.','Bild konnte nicht geöffnet werden. Erneut versuchen oder manuell eingeben.'),'warning')}});
 q('[data-charge-manual]')?.addEventListener('click',()=>{const el=form.elements.start_ts||form.elements.wall_kwh;el?.scrollIntoView({block:'center',behavior:'smooth'});el?.focus()});
 q('[data-charge-view]')?.addEventListener('click',()=>busy(async()=>{const img=await ws('receipt_get',{id:r.id});if(img)preview(img)}));
 q('[data-charge-remove]')?.addEventListener('click',()=>busy(async()=>{if(!confirm(t('Ștergi bonul?','Remove receipt?','Beleg entfernen?')))return;await ws('receipt_delete',{id:r.id});r.has_receipt=false;photo=null;originalFile=null;file.value='';q('#charge-preview').hidden=true;status(t('Bon șters.','Receipt removed.','Beleg entfernt.'))}));
 q('[data-charge-ocr]')?.addEventListener('click',()=>busy(async()=>{const image=photo||(r.has_receipt?await ws('receipt_get',{id:r.id}):null);clearProposed();await readPhoto(image)}));
 q('[data-charge-meters]')?.addEventListener('click',()=>busy(async()=>{const data=await ws('meters',{id:r.id,kind:form.elements.kind.value});const wallEmpty=!form.elements.wall_kwh.value,packEmpty=!form.elements.pack_kwh.value;fill(data,true);if(wallEmpty&&data.wall_kwh!=null)form.elements.wall_quality.value='estimated';if(packEmpty&&data.pack_kwh!=null)form.elements.pack_quality.value='estimated';status(Object.keys(data).length?t('Citiri aproximative propuse. Verifică și salvează.','Approximate readings suggested. Verify and save.','Angenäherte Werte vorgeschlagen. Prüfen und speichern.'):t('Nu există citiri valide la ambele limite ale sesiunii.','No valid readings at both session boundaries.','Keine gültigen Werte an beiden Sitzungsgrenzen.'))}));
 form.onsubmit=e=>{e.preventDefault();busy(async()=>{const data=Object.fromEntries(new FormData(form));if(!r.id||['manual','observed'].includes(r.origin)){data.start_ts=iso(data.start_ts);data.end_ts=iso(data.end_ts)}if(r.id)data.id=r.id;
 const saved=await ws('save',data);Object.assign(r,saved);
 if(photo)await ws('receipt_save',{id:saved.id},photo);
 await done()})};
}
