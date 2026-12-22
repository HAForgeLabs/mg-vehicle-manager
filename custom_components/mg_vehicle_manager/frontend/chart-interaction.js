// Lightweight local chart interaction, usable by mouse, touch and keyboard.
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export function chartPayload(points){return esc(JSON.stringify(points));}
export function chartMarker(){return '<g data-chart-marker visibility="hidden" pointer-events="none"><line data-chart-cross stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/><circle data-chart-dot r="4.5" fill="var(--card-background-color)" stroke="currentColor" stroke-width="2.5"/></g>';}
export function chartHint(c){return c.language==='ro'?'Selectează un punct':c.language==='de'?'Messpunkt auswählen':'Select a point';}
export function bindInteractiveCharts(c){
 for(const host of c.shadowRoot.querySelectorAll('[data-interactive-chart]')){
  let points;try{points=JSON.parse(host.dataset.chartPoints)}catch{continue}
  const svg=host.querySelector('svg'),dot=host.querySelector('[data-chart-dot]'),cross=host.querySelector('[data-chart-cross]'),marker=host.querySelector('[data-chart-marker]'),info=host.querySelector('[data-chart-info]');
  if(!svg||!dot||!cross||!marker||!info||!points?.length)continue;
  const unit=host.dataset.chartUnit||'',key=c.carId+'|'+host.dataset.interactiveChart;
  c.chartSelections??={};let index=-1;
  const select=i=>{index=Math.max(0,Math.min(points.length-1,i));const p=points[index];if(!p)return;
   dot.setAttribute('cx',p.x);dot.setAttribute('cy',p.y);cross.setAttribute('x1',p.x);cross.setAttribute('x2',p.x);cross.setAttribute('y1',host.dataset.chartTop||16);cross.setAttribute('y2',host.dataset.chartBottom||169);marker.setAttribute('visibility','visible');
   c.chartSelections[key]=p.at;
   const value=Number(p.value).toLocaleString(c.locale,{maximumFractionDigits:2});info.textContent=c.localTime(p.at)+' · '+value+' '+unit+(p.soc!=null?' · SOC '+Number(p.soc).toLocaleString(c.locale,{maximumFractionDigits:1})+'%':'');
  };
  const pick=e=>{const matrix=svg.getScreenCTM();if(!matrix)return;const p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;const xy=p.matrixTransform(matrix.inverse());let best=0,dist=Infinity;
   // Nearest actual marker in two dimensions; x dominates for time series.
   points.forEach((v,i)=>{const d=(xy.x-v.x)**2+(.35*(xy.y-v.y))**2;if(d<dist){dist=d;best=i}});select(best);
  };
  svg.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')pick(e)});
  svg.addEventListener('click',pick);
  svg.addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight','Home','End','Enter',' '].includes(e.key))return;e.preventDefault();select(e.key==='Home'?0:e.key==='End'?points.length-1:e.key==='ArrowLeft'?index-1:e.key==='ArrowRight'?index+1:Math.max(0,index));});
  if(c.chartSelections[key]){const i=points.findIndex(p=>p.at===c.chartSelections[key]);if(i>=0)select(i)}
 }
}
export function voltageChart(c,rows,days){
 const v=rows.filter(p=>p&&Number.isFinite(Date.parse(p.at))&&typeof p.v==='number'&&Number.isFinite(p.v)&&p.v>0).sort((a,b)=>Date.parse(a.at)-Date.parse(b.at));
 if(!v.length)return '';
 const W=600,H=235,L=48,R=16,T=18,B=38,plotW=W-L-R,plotH=H-T-B;
 const a=Date.parse(v[0].at),span=Math.max(60000,Date.parse(v.at(-1).at)-a);
 const low=Math.floor((Math.min(...v.map(p=>p.v),12.3)-.1)*5)/5,high=Math.ceil((Math.max(...v.map(p=>p.v),12.3)+.1)*5)/5;
 const x=p=>L+(Date.parse(p.at)-a)/span*plotW,y=p=>T+(high-p.v)/(high-low)*plotH;
 const pts=v.map(p=>({at:p.at,value:p.v,x:x(p),y:y(p)}));
 const maxGap=days===1?2*3600000:6*3600000;
 const path=pts.map((p,i)=>(i&&Date.parse(p.at)-Date.parse(pts[i-1].at)<=maxGap?'L':'M')+p.x.toFixed(2)+' '+p.y.toFixed(2)).join(' ');
 const ticks=[0,.25,.5,.75,1],fmt=n=>n.toLocaleString(c.locale,{maximumFractionDigits:2});
 const fmtTime=new Intl.DateTimeFormat(c.locale,{timeZone:c._hass?.config?.time_zone, ...(days===1?{hour:'2-digit',minute:'2-digit'}:{day:'2-digit',month:'2-digit'})});
 const sy=y({v:12.3});
 return `<div class="mg-chart" data-interactive-chart="voltage-${days}" data-chart-unit="V" data-chart-top="${T}" data-chart-bottom="${H-B}" data-chart-points="${chartPayload(pts)}"><svg class="charge-chart" viewBox="0 0 ${W} ${H}" tabindex="0" role="img" aria-label="${esc(chartHint(c))}">
 <g class="charge-chart-grid">${ticks.map(k=>`<line x1="${L}" y1="${T+plotH*(1-k)}" x2="${W-R}" y2="${T+plotH*(1-k)}"/><line x1="${L+k*plotW}" y1="${T}" x2="${L+k*plotW}" y2="${T+plotH}"/>`).join('')}</g>
 <g class="charge-chart-labels"><text x="${L-6}" y="12" text-anchor="end">V</text>${ticks.map(k=>`<text x="${L-6}" y="${T+plotH*(1-k)+4}" text-anchor="end">${fmt(low+k*(high-low))}</text><text x="${L+k*plotW}" y="${H-15}" text-anchor="${k===0?'start':k===1?'end':'middle'}">${esc(fmtTime.format(new Date(a+span*k)))}</text>`).join('')}</g>
 <line x1="${L}" x2="${W-R}" y1="${sy}" y2="${sy}" stroke="#e9a23b" stroke-dasharray="5 4" opacity=".8"/>
 <g class="charge-curve-line"><path d="${path}" fill="none" stroke="currentColor" stroke-width="2.4"/>${pts.length===1?`<circle cx="${pts[0].x}" cy="${pts[0].y}" r="3" fill="currentColor"/>`:''}${chartMarker()}</g></svg><div class="mg-chart-info" data-chart-info role="status">${chartHint(c)}</div></div>`;
}
