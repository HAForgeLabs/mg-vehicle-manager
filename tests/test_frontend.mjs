import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const base=new URL('../custom_components/mg_vehicle_manager/frontend/',import.meta.url);
const read=n=>fs.readFileSync(new URL(n,base),'utf8');
const classes={};const ctx=vm.createContext({HTMLElement:class{},customElements:{get:k=>classes[k],define:(k,v)=>classes[k]=v},window:{}});
vm.runInContext(read('i18n.js').replaceAll('export const','const')+'\n'+read('mg-vehicle-card.js').replace(/^import .*$/gm,''),ctx);
const proto=classes['mg-vehicle-card'].prototype;
const catalog=JSON.parse(read('../catalog.json'));
for(const lang of ['ro','en','de']){const card=Object.create(proto);card.data={preferences:{language:lang},catalog};for(const item of catalog){const label=card.label(item.key);assert.ok(label);if(lang!=='en'&&!['VIN','Model','Normal','Ventilation'].includes(item.name))assert.ok(label!==item.name||['model','speed','brand'].includes(item.key.split('.')[1]),`${lang}: ${item.key}`);}const expected={ro:['Deschis','Închis','Descuiată','Încuiată','Necunoscut','Indisponibil'],en:['Open','Closed','Unlocked','Locked','unknown','unavailable'],de:['Offen','Geschlossen','Entriegelt','Verriegelt','Unbekannt','Nicht verfügbar']}[lang];for(const [i,[device_class,state]] of [['door','on'],['window','off'],['lock','on'],['lock','off'],['lock','unknown'],['lock','unavailable']].entries())assert.equal(card.binaryLabel({state,attributes:{device_class}}),expected[i]);}
console.log('Frontend localization tests passed');
for(const [lang,label] of [['ro','Sursă hartă'],['en','Map source'],['de','Kartenquelle']]){
 const card=Object.create(proto);
 card.data={preferences:{language:lang,map_provider:'offline'},catalog};
 const html=card.mapSettingsPanel();
 assert.ok(html.includes(label));
 assert.ok(html.includes('value="offline" selected'));
 assert.ok(html.includes('id="custom-map-fields" hidden'));
}
console.log('Map settings localization tests passed');
