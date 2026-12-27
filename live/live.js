'use strict';
const $=id=>document.getElementById(id);
const fmt=n=>Number(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
let latest=null,connected=false;
function draw(bars){
  const c=$('chart'),r=c.getBoundingClientRect(),d=window.devicePixelRatio||1;
  c.width=Math.max(1,Math.round(r.width*d));c.height=Math.max(1,Math.round(r.height*d));
  const ctx=c.getContext('2d');ctx.setTransform(d,0,0,d,0,0);
  if(bars.length<2)return;
  const v=bars.map(b=>b.close),lo=Math.min(...v),hi=Math.max(...v),span=hi-lo||1;
  ctx.strokeStyle='#34cde2';ctx.lineWidth=2;ctx.beginPath();
  v.forEach((p,i)=>{const x=8+i*(r.width-16)/(v.length-1),y=r.height-8-(p-lo)/span*(r.height-16);
    i?ctx.lineTo(x,y):ctx.moveTo(x,y);});ctx.stroke();
}
function render(s){
  latest=s;$('status').textContent=connected?s.status:'DISPLAY DISCONNECTED';
  const sig=connected?s.signal:'WAIT';
  $('signal').textContent=sig;$('signal').parentElement.className='hero '+sig.toLowerCase();
  $('reason').textContent=connected?s.reason:'Waiting for the local signal server.';
  $('stamp').textContent=s.bar?'Bar open (UTC) · '+s.bar.time:'No bar received';
  $('price').textContent=s.bar?fmt(s.bar.close):'—';
  $('score').textContent=s.score===null?'—':(100*s.score).toFixed(1)+'%';
  $('position').textContent=s.position==='long'?'Long · paper':'Flat';
  $('pnl').textContent=fmt(s.realizedPoints)+' pts';
  const replay=s.mode==='replay',paused=s.status==='REPLAY PAUSED',stopped=s.status==='STOPPED';
  $('play').hidden=!replay;$('pause').hidden=!replay;$('reset').hidden=!replay;
  $('play').disabled=!paused||stopped;$('pause').disabled=paused||stopped;
  $('stop').disabled=stopped;
  const rows=$('rows');rows.replaceChildren();
  for(const e of [...s.signals].reverse()){
    const tr=document.createElement('tr');
    for(const value of [e.time,e.signal,fmt(e.price)]){
      const td=document.createElement('td');td.textContent=value;tr.append(td);
    }rows.append(tr);
  }
  $('empty').hidden=s.signals.length>0;draw(s.bars);
}
const events=new EventSource('/api/events');
events.onmessage=e=>{connected=true;render(JSON.parse(e.data));};
events.onerror=()=>{connected=false;if(latest)render(latest);else $('status').textContent='DISPLAY DISCONNECTED';};
async function control(action){
  try{
    const r=await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
    if(!r.ok)throw Error(await r.text());
  }catch(e){$('reason').textContent='Control failed · '+e.message;}
}
for(const action of ['play','pause','reset','stop'])$(action).addEventListener('click',()=>control(action));
$('exit').addEventListener('click',()=>control('shutdown'));
window.addEventListener('resize',()=>{if(latest)draw(latest.bars);});
