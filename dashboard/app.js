/* Browser dashboard for the local-only paper engine. */
(function(){
  'use strict';
  const E=MNQPaper,$=id=>document.getElementById(id);
  const num=n=>Number(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
  const short=t=>t?new Date(t).toISOString().slice(11,19):'—';
  const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;};
  let bars=E.demoBars(),source='Synthetic demo',config={...E.DEFAULTS},bot,frame=1,timer=null,state='ready',chartBars=[],hover=-1;
  function message(s){$('notice').textContent=s;}
  function pause(){if(timer!==null){clearInterval(timer);timer=null;}if(state==='running')state='paused';}
  function reset(){
    pause();bot=new E.PaperBot(bars,config);
    const warm=Math.min(160,Math.max(0,bars.length-1));
    for(let i=0;i<warm;i++)bot.step(false);
    state='ready';hover=-1;render();
  }
  function start(){
    if(timer!==null||bot.stopped||bot.index>=bars.length-1)return;
    state='running';message('Running simulated fills on replay data.');
    timer=setInterval(()=>{
      const speed=Number($('speed').value);
      for(let i=0;i<speed;i++){
        if(!bot.step()){break;}
        if(bot.stopped)break;
      }
      if(bot.stopped){pause();state='stopped';message('Bot stopped · '+bot.reason);}
      else if(bot.index>=bars.length-1){bot.stop('End of replay');pause();state='complete';message('Replay complete. Any paper position was flattened.');}
      render();
    },1000);render();
  }
  function avg(a,n,i){if(i<n-1)return null;let s=0;for(let j=i-n+1;j<=i;j++)s+=a[j].close;return s/n;}
  function canvasSize(c){
    const r=c.getBoundingClientRect(),d=window.devicePixelRatio||1;
    const w=Math.max(1,r.width),h=Math.max(1,r.height);
    c.width=Math.round(w*d);c.height=Math.round(h*d);
    const ctx=c.getContext('2d');ctx.setTransform(d,0,0,d,0,0);return {ctx,w,h};
  }
  function drawPrice(){
    const c=$('priceChart'),{ctx,w,h}=canvasSize(c);
    if(!chartBars.length)return;
    const all=chartBars,first=Math.max(0,all.length-75),a=all.slice(first);
    const L=8,R=Math.max(L+30,w-63),T=12,B=h-25;
    let lo=Math.min(...a.map(x=>x.low)),hi=Math.max(...a.map(x=>x.high));
    const pad=Math.max((hi-lo)*.12,.5);lo-=pad;hi+=pad;
    const Y=v=>B-(v-lo)/(hi-lo)*(B-T),dx=(R-L)/a.length,X=i=>L+(i+.5)*dx;
    ctx.font='10px system-ui';ctx.lineWidth=1;ctx.strokeStyle='#203148';ctx.fillStyle='#8ea3b9';
    for(let i=0;i<=4;i++){const v=lo+(hi-lo)*i/4,y=Y(v);ctx.beginPath();ctx.moveTo(L,y);ctx.lineTo(R,y);ctx.stroke();ctx.fillText(num(v),R+4,y+3);}
    for(let i=0;i<a.length;i+=Math.max(1,Math.floor(a.length/5))){
      const x=X(i);ctx.beginPath();ctx.moveTo(x,T);ctx.lineTo(x,B);ctx.stroke();
      ctx.fillText(short(a[i].time).slice(0,5),Math.min(x,R-28),h-7);
    }
    // Moving-average ribbon is calculated only from bars already replayed.
    const fast=all.map((_,i)=>avg(all,8,i)),slow=all.map((_,i)=>avg(all,21,i));
    for(let i=1;i<a.length;i++){
      const j=first+i;if(slow[j]===null||slow[j-1]===null)continue;
      ctx.fillStyle=fast[j]>=slow[j]?'#31d6a129':'#ff637e29';
      ctx.beginPath();ctx.moveTo(X(i-1),Y(fast[j-1]));ctx.lineTo(X(i),Y(fast[j]));
      ctx.lineTo(X(i),Y(slow[j]));ctx.lineTo(X(i-1),Y(slow[j-1]));ctx.closePath();ctx.fill();
    }
    a.forEach((b,i)=>{
      const col=b.close>=b.open?'#31d6a1':'#ff637e',x=X(i),width=Math.max(1,Math.min(8,dx*.65));
      ctx.strokeStyle=col;ctx.fillStyle=col;ctx.beginPath();ctx.moveTo(x,Y(b.high));ctx.lineTo(x,Y(b.low));ctx.stroke();
      ctx.fillRect(x-width/2,Math.min(Y(b.open),Y(b.close)),width,Math.max(1,Math.abs(Y(b.open)-Y(b.close))));
    });
    const last=a[a.length-1];ctx.fillStyle='#143c45';ctx.fillRect(R,Y(last.close)-8,63,16);
    ctx.fillStyle='#2ed8ed';ctx.fillText(num(last.close),R+3,Y(last.close)+3);
    if(hover>=0&&hover<a.length){
      ctx.strokeStyle='#a7b6cc';ctx.setLineDash([3,3]);ctx.beginPath();ctx.moveTo(X(hover),T);ctx.lineTo(X(hover),B);ctx.stroke();ctx.setLineDash([]);
      const b=a[hover];$('ohlc').textContent='O '+num(b.open)+'  H '+num(b.high)+'  L '+num(b.low)+'  C '+num(b.close);
    }else $('ohlc').textContent='O '+num(last.open)+'  H '+num(last.high)+'  L '+num(last.low)+'  C '+num(last.close);
  }
  function lineChart(c,values,color){
    const {ctx,w,h}=canvasSize(c);if(!values.length)return;
    let lo=0,hi=0;for(const v of values){lo=Math.min(lo,v);hi=Math.max(hi,v);}if(hi===lo)hi=lo+1;
    const y=v=>h-4-(v-lo)/(hi-lo)*(h-8);
    ctx.strokeStyle='#263b51';ctx.beginPath();ctx.moveTo(0,y(0));ctx.lineTo(w,y(0));ctx.stroke();
    ctx.strokeStyle=color;ctx.lineWidth=1.7;ctx.beginPath();
    values.forEach((v,i)=>{const x=w*i/Math.max(1,values.length-1);i?ctx.lineTo(x,y(v)):ctx.moveTo(x,y(v));});ctx.stroke();
  }
  function profile(rows){
    const root=$('profile');root.replaceChildren();if(!rows.length)return;
    const v=rows.slice(-100).map(x=>x.close),lo=Math.min(...v),hi=Math.max(...v),span=Math.max(hi-lo,.01);
    const bins=Array(12).fill(0);for(const p of v)bins[Math.min(11,Math.floor((p-lo)/span*12))]++;
    const max=Math.max(...bins);
    for(let i=11;i>=0;i--){
      const row=el('div','profile-row'),bar=el('div','profile-bar');
      bar.style.width=(bins[i]/max*100)+'%';bar.style.background=i>6?'#ffb846':'#b68aff';
      row.append(el('span','',num(lo+(i+.5)*span/12)),bar);root.append(row);
    }
  }
  function bias(rows){
    const root=$('biasRows');root.replaceChildren();
    for(const [n,name] of [[1,'1m'],[5,'5m'],[15,'15m'],[60,'1h']]){
      const a=E.aggregate(rows,n),last=a.length-1,f=avg(a,8,last),s=avg(a,21,last);
      const dir=f===null||s===null?0:f>s?1:f<s?-1:0;
      const row=el('div','bias-row'),c=el('canvas','spark');
      row.append(el('b','',name),c,el('span','tag '+(dir>0?'positive':dir<0?'negative':'neutral'),f===null?'N/A':dir>0?'Bull':dir<0?'Bear':'Flat'));
      root.append(row);
      const values=a.slice(-25).map(x=>x.close);
      // Center sparklines around their own range.
      requestAnimationFrame(()=>{
        const {ctx,w,h}=canvasSize(c);if(values.length<2)return;
        const lo=Math.min(...values),hi=Math.max(...values),span=hi-lo||1;
        ctx.strokeStyle=dir<0?'#ff637e':'#31d6a1';ctx.lineWidth=1.5;ctx.beginPath();
        values.forEach((v,i)=>{const x=w*i/(values.length-1),y=h-3-(v-lo)/span*(h-6);i?ctx.lineTo(x,y):ctx.moveTo(x,y);});ctx.stroke();
      });
    }
  }
  function render(){
    const s=bot.snapshot({historyLimit:1200}),seen=bars.slice(Math.max(0,s.index+1-1800),s.index+1),b=s.bar;
    $('mode').textContent='PAPER · '+state.toUpperCase();
    $('source').textContent=source;
    $('price').textContent=b?num(b.close):'—';
    const prev=seen.length>1?seen[seen.length-2].close:null;
    const change=prev===null?null:b.close-prev;
    $('change').textContent=change===null?'—':(change>=0?'+':'')+num(change)+' pts last bar';
    $('change').className=change===null?'muted':change>=0?'positive-text':'negative-text';
    const sig=$('signal'),ready=s.gate.ready&&s.score!==null&&!s.stopped;
    const long=ready&&(s.position?s.score>config.exit:s.score>=config.entry);
    sig.textContent=!ready?'WAIT':long?'LONG':'FLAT';sig.className='signal-ring '+(!ready?'':long?'long':'flat');
    $('signalText').textContent=s.stopped?'Stopped':!ready?'Validation pending':long?'Long candidate':'Stay flat';
    $('signalDetail').textContent='Next-bar paper execution';
    $('score').textContent=s.score===null?'—':(s.score*100).toFixed(1)+'%';
    $('scoreBar').style.width=(s.score===null?0:s.score*100)+'%';
    $('gate').textContent=s.gate.ready?'Passed':'Waiting';
    $('gate').className=s.gate.ready?'positive-text':'muted';
    const reasons=$('reasons');reasons.replaceChildren();
    const rows=[
      ['Model score',s.score===null?'Warm-up':(100*s.score).toFixed(1)+'%',s.score!==null&&s.score>=config.entry?'positive':'neutral'],
      ['Entry threshold',(100*config.entry).toFixed(0)+'%','neutral'],
      ['Validation',s.gate.ready?'Passed':'Waiting',s.gate.ready?'positive':'neutral'],
      ['Brier / baseline',s.gate.n?(s.gate.model*1000).toFixed(0)+' / '+(s.gate.baseline*1000).toFixed(0)+' ×10⁻³':'—','neutral'],
      ['Risk state',s.stopped?'Stopped':'Active',s.stopped?'negative':'positive']
    ];
    for(const [name,value,cls] of rows){const r=el('div','reason-row');r.append(el('span','',name),el('b','tag '+cls,value));reasons.append(r);}
    chartBars=E.aggregate(seen,frame);hover=-1;drawPrice();profile(seen);bias(seen);
    $('realized').textContent=num(s.realized)+' pts';$('drawdown').textContent=num(s.drawdown)+' pts';
    $('position').textContent=s.position?'Long · 1 paper unit':'Flat';$('count').textContent=s.trades.length;
    lineChart($('equityChart'),s.equity,'#2ed8ed');
    const fills=$('fills');fills.replaceChildren();
    for(const f of s.events.slice(-60).reverse()){
      const tr=el('tr');for(const v of [short(f.time),f.action,num(f.price),f.reason])tr.append(el('td','',v));
      tr.children[1].className=f.action==='BUY'?'positive-text':'negative-text';fills.append(tr);
    }
    $('noFills').hidden=s.events.length>0;
    $('start').disabled=state==='running'||bot.stopped||bot.index>=bars.length-1;
    $('pause').disabled=state!=='running';$('stop').disabled=bot.stopped;
    $('export').disabled=!s.events.length;
  }
  $('researchFile').addEventListener('change',async e=>{
    const f=e.target.files[0];if(!f)return;
    try{
      if(f.size>800000)throw Error('Report file is too large');
      const report=MNQResearch.parseReport(await f.text(),f.name);
      $('researchBody').textContent=report.body;$('researchBody').hidden=false;
      $('researchStatus').textContent=report.title+' · '+report.filename+' · imported '+new Date().toLocaleString();
      $('clearResearch').disabled=false;
    }catch(err){$('researchStatus').textContent='Import failed · '+err.message;}
    finally{e.target.value='';}
  });
  $('clearResearch').addEventListener('click',()=>{
    $('researchBody').textContent='';$('researchBody').hidden=true;
    $('researchStatus').textContent='No report loaded.';$('clearResearch').disabled=true;
  });
  $('start').addEventListener('click',start);
  $('pause').addEventListener('click',()=>{pause();message('Paused. Resume continues from the current bar.');render();});
  $('stop').addEventListener('click',()=>{pause();bot.stop('Manual stop');state='stopped';message('Stopped and flattened the paper position. Reset to restart.');render();});
  $('reset').addEventListener('click',()=>{reset();message('Replay reset. Previous paper fills cleared.');});
  $('demo').addEventListener('click',()=>{bars=E.demoBars();source='Synthetic demo';reset();message('Synthetic replay loaded.');});
  $('file').addEventListener('change',async e=>{
    const f=e.target.files[0];if(!f)return;
    try{if(f.size>20*1024*1024)throw Error('CSV must be 20 MB or smaller');
      const data=E.parseCSV(await f.text());if(data.length>100000)throw Error('CSV exceeds 100,000 bars');
      bars=data;source=f.name;reset();message('CSV replay loaded. Start the bot to advance.');
    }catch(err){message('Import failed · '+err.message);}finally{e.target.value='';}
  });
  $('frames').addEventListener('click',e=>{
    const btn=e.target.closest('[data-frame]');if(!btn)return;
    frame=Number(btn.dataset.frame);for(const b of $('frames').querySelectorAll('button'))b.classList.toggle('selected',b===btn);
    chartBars=E.aggregate(bars.slice(Math.max(0,bot.index+1-1800),bot.index+1),frame);hover=-1;drawPrice();
  });
  $('priceChart').addEventListener('pointermove',e=>{
    const r=e.currentTarget.getBoundingClientRect(),n=Math.min(75,chartBars.length),right=r.width-63;
    hover=Math.max(0,Math.min(n-1,Math.floor((e.clientX-r.left-8)/Math.max(1,right-8)*n)));drawPrice();
  });
  $('priceChart').addEventListener('pointerleave',()=>{hover=-1;drawPrice();});
  $('apply').addEventListener('click',()=>{
    try{const c=E.options({...config,entry:Number($('entry').value),exit:Number($('exit').value),
      cost:Number($('cost').value),maxLoss:Number($('loss').value),maxDrawdown:Number($('ddLimit').value)});
      config=c;reset();message('Settings applied. Replay reset.');
    }catch(err){message(err.message);}
  });
  $('export').addEventListener('click',()=>{
    const rows=bot.snapshot().events;
    const csv=['time,action,price,reason',...rows.map(f=>[f.time,f.action,f.price,f.reason].map(x=>'"'+String(x).replace(/"/g,'""')+'"').join(','))].join('\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv'})),a=el('a');a.href=url;a.download='mnq-paper-fills.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  let resizeTimer;
  window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{drawPrice();lineChart($('equityChart'),bot.snapshot({historyLimit:1200}).equity,'#2ed8ed');bias(bars.slice(Math.max(0,bot.index+1-1800),bot.index+1));},120);});
  reset();message('Synthetic replay loaded. Start the bot to advance. No live feed connected.');
})();
