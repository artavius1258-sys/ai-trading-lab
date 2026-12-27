/* MNQ research paper engine. No brokerage or network access. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object' && module.exports) module.exports=api;
  else root.MNQPaper=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  'use strict';
  const DEFAULTS={minTrain:60,window:180,refit:20,evalMin:30,evalWindow:60,
    entry:0.58,exit:0.48,cost:0.25,maxLoss:10,maxDrawdown:25};
  function options(input={}){
    const c={...DEFAULTS,...input};
    for(const k of ['minTrain','window','refit','evalMin','evalWindow'])
      if(!Number.isInteger(c[k])||c[k]<1) throw Error('Invalid '+k);
    if(c.window<c.minTrain||c.evalWindow<c.evalMin||
      !Number.isFinite(c.entry)||!Number.isFinite(c.exit)||
      c.exit<0||c.entry>1||c.exit>=c.entry||
      !Number.isFinite(c.cost)||c.cost<0||
      !Number.isFinite(c.maxLoss)||c.maxLoss<=0||
      !Number.isFinite(c.maxDrawdown)||c.maxDrawdown<=0) throw Error('Invalid bot settings');
    return c;
  }
  function parseCSV(text){
    const rows=[];let row=[],field='',quoted=false;
    text=text.replace(/^\uFEFF/,'');
    for(let i=0;i<text.length;i++){
      const ch=text[i];
      if(quoted){if(ch==='"'){if(text[i+1]==='"'){field+='"';i++;}else quoted=false;}else field+=ch;}
      else if(ch==='"'){if(field)throw Error('Invalid CSV quote');quoted=true;}
      else if(ch===','){row.push(field);field='';}
      else if(ch==='\r'||ch==='\n'){
        if(ch==='\r'&&text[i+1]==='\n')i++;
        row.push(field);if(row.some(x=>x.trim()))rows.push(row);row=[];field='';
      }else field+=ch;
    }
    if(quoted)throw Error('Unclosed CSV quote');
    row.push(field);if(row.some(x=>x.trim()))rows.push(row);
    if(rows.length<2)throw Error('CSV needs data rows');
    const h=rows.shift().map(x=>x.trim().toLowerCase());
    const ti=h.includes('timestamp')?h.indexOf('timestamp'):h.indexOf('date'),ci=h.indexOf('close');
    if(ti<0||ci<0)throw Error('CSV requires timestamp (or date) and close');
    const oi=h.indexOf('open'),hi=h.indexOf('high'),li=h.indexOf('low');
    let prev=-Infinity;
    return rows.map((r,i)=>{
      const time=r[ti],ms=Date.parse(time),close=Number(r[ci]);
      if(!time||!r[ci]?.trim()||!Number.isFinite(ms)||ms<=prev||!Number.isFinite(close)||close<=0)
        throw Error('Invalid or out-of-order bar at row '+(i+2));
      prev=ms;
      let open=oi>=0?Number(r[oi]):close,high=hi>=0?Number(r[hi]):Math.max(open,close),
        low=li>=0?Number(r[li]):Math.min(open,close);
      if(![open,high,low].every(x=>Number.isFinite(x)&&x>0)||high<Math.max(open,close)||low>Math.min(open,close))
        throw Error('Invalid OHLC at row '+(i+2));
      return {time:new Date(ms).toISOString(),open,high,low,close};
    });
  }
  function demoBars(n=1440){
    let p=20000,seed=42;const a=[];
    const rand=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/4294967296;};
    for(let i=0;i<n;i++){
      const open=p;p+=0.10*Math.cos(i/58)+0.07*Math.sin(i/13)+(rand()-.5)*2.2;
      a.push({time:new Date(Date.UTC(2026,0,5,0,i)).toISOString(),open,
        high:Math.max(open,p)+rand()*.8,low:Math.min(open,p)-rand()*.8,close:p});
    }return a;
  }
  function features(b,i){
    if(i<10||i>=b.length)throw Error('Insufficient history');
    let mean=0,ss=0;const r=[];
    for(let j=i-9;j<=i;j++){const x=b[j].close/b[j-1].close-1;r.push(x);mean+=x/10;}
    for(const x of r)ss+=(x-mean)**2/10;
    return [(b[i].close/b[i-1].close-1)*100,(b[i].close/b[i-5].close-1)*100,
      (b[i].close/b[i-10].close-1)*100,Math.sqrt(ss)*100];
  }
  const sigmoid=x=>1/(1+Math.exp(-Math.max(-35,Math.min(35,x))));
  function fit(samples){
    if(!samples.length)throw Error('Empty training set');
    const n=samples.length,m=[0,0,0,0],sd=[0,0,0,0];
    for(const s of samples)for(let k=0;k<4;k++)m[k]+=s.x[k]/n;
    for(const s of samples)for(let k=0;k<4;k++)sd[k]+=(s.x[k]-m[k])**2/n;
    for(let k=0;k<4;k++)sd[k]=Math.max(1e-8,Math.sqrt(sd[k]));
    const scale=x=>x.map((v,k)=>Math.max(-8,Math.min(8,(v-m[k])/sd[k])));
    const data=samples.map(s=>({x:scale(s.x),y:s.y}));
    const w=[0,0,0,0];let bias=0;
    for(let it=0;it<120;it++){
      const g=[0,0,0,0];let gb=0;
      for(const s of data){
        const e=sigmoid(bias+s.x.reduce((v,x,k)=>v+x*w[k],0))-s.y;
        gb+=e;for(let k=0;k<4;k++)g[k]+=e*s.x[k];
      }
      for(let k=0;k<4;k++)w[k]-=.05*(g[k]/n+.02*w[k]);
      bias-=.05*gb/n;
    }
    const baseline=samples.reduce((v,s)=>v+s.y,0)/n;
    return {baseline,predict:x=>sigmoid(bias+scale(x).reduce((v,z,k)=>v+z*w[k],0))};
  }
  class PaperAccount{
    constructor(cost){this.cost=cost;this.entry=null;this.realized=0;this.peak=0;this.drawdown=0;this.trades=[];this.events=[];}
    equity(bar){return this.realized+(this.entry?bar.close-this.entry.price-2*this.cost:0);}
    fill(target,bar,reason){
      if(target===1&&!this.entry){
        this.entry={time:bar.time,price:bar.close};this.events.push({time:bar.time,action:'BUY',price:bar.close,reason});
      }else if(target===0&&this.entry){
        const points=bar.close-this.entry.price-2*this.cost;
        this.trades.push({entryTime:this.entry.time,exitTime:bar.time,entry:this.entry.price,exit:bar.close,points});
        this.realized+=points;this.entry=null;
        this.events.push({time:bar.time,action:'SELL',price:bar.close,reason});
      }
    }
    mark(bar){const eq=this.equity(bar);this.peak=Math.max(this.peak,eq);this.drawdown=Math.max(this.drawdown,this.peak-eq);return eq;}
  }
  class PaperBot{
    constructor(bars,config={}){
      this.bars=bars;this.config=options(config);this.account=new PaperAccount(this.config.cost);
      this.index=-1;this.pending=null;this.model=null;this.lastFit=-Infinity;this.score=null;
      this.evaluation=[];this.lastPrediction=null;this.equity=[];this.stopped=false;this.reason='Ready';
    }
    gate(){
      const a=this.evaluation,n=a.length;
      if(!n)return {ready:false,n:0,model:null,baseline:null};
      const model=a.reduce((v,x)=>v+x.model,0)/n,baseline=a.reduce((v,x)=>v+x.baseline,0)/n;
      return {ready:n>=this.config.evalMin&&model<baseline,n,model,baseline};
    }
    stop(reason='Manual stop'){
      if(this.stopped)return;
      const b=this.bars[this.index];
      if(b){this.account.fill(0,b,reason);this.account.mark(b);this.equity[this.index]=this.account.equity(b);}
      this.pending=null;this.stopped=true;this.reason=reason;
    }
    risk(bar){
      const a=this.account,c=this.config;
      if(a.entry&&bar.close-a.entry.price-2*c.cost<=-c.maxLoss)return 'Trade loss limit';
      if(a.peak-a.equity(bar)>=c.maxDrawdown)return 'Drawdown limit';
      return null;
    }
    step(allowTrade=true){
      if(this.stopped||this.index+1>=this.bars.length)return false;
      const i=++this.index,b=this.bars[i],c=this.config,a=this.account;
      if(this.lastPrediction&&i>0){
        const y=Number(b.close>this.bars[i-1].close),p=this.lastPrediction;
        this.evaluation.push({model:(p.score-y)**2,baseline:(p.baseline-y)**2});
        if(this.evaluation.length>c.evalWindow)this.evaluation.shift();
        this.lastPrediction=null;
      }
      let risk=this.risk(b);
      if(risk){this.stop(risk);return true;}
      if(allowTrade&&this.pending!==null)a.fill(this.pending,b,'Prior bar model signal');
      this.pending=null;
      risk=this.risk(b);
      if(risk){this.stop(risk);return true;}
      const eq=a.mark(b);this.equity.push(eq);
      if(i>=10+c.minTrain){
        if(!this.model||i-this.lastFit>=c.refit){
          const samples=[];
          for(let j=Math.max(10,i-c.window);j<i;j++)
            samples.push({x:features(this.bars,j),y:Number(this.bars[j+1].close>this.bars[j].close)});
          this.model=fit(samples);this.lastFit=i;
        }
        this.score=this.model.predict(features(this.bars,i));
        this.lastPrediction={score:this.score,baseline:this.model.baseline};
        const gate=this.gate();
        if(allowTrade){
          if(a.entry)this.pending=this.score<=c.exit||!gate.ready?0:1;
          else this.pending=gate.ready&&this.score>=c.entry?1:0;
        }
        this.reason=!gate.ready?'Waiting for model validation':a.entry?'Managing paper long':'Monitoring entry threshold';
      }else this.reason='Model warm-up';
      return true;
    }
    snapshot({historyLimit=Infinity}={}){
      const equity=Number.isInteger(historyLimit)&&historyLimit>=0
        ? (historyLimit===0?[]:this.equity.slice(-historyLimit)) : this.equity.slice();
      return {index:this.index,bar:this.bars[this.index]||null,score:this.score,gate:this.gate(),
        position:this.account.entry?1:0,entry:this.account.entry,realized:this.account.realized,
        drawdown:this.account.drawdown,equity,trades:this.account.trades.slice(),
        events:this.account.events.slice(),stopped:this.stopped,reason:this.reason,
        ended:this.index>=this.bars.length-1};
    }
  }
  function aggregate(bars,minutes){
    const result=[];let last=null;
    for(const b of bars){
      const key=Math.floor(Date.parse(b.time)/(minutes*60000))*minutes*60000;
      if(key!==last){result.push({...b,time:new Date(key).toISOString()});last=key;}
      else{const x=result[result.length-1];x.close=b.close;x.high=Math.max(x.high,b.high);x.low=Math.min(x.low,b.low);}
    }return result;
  }
  return {DEFAULTS,options,parseCSV,demoBars,features,fit,PaperAccount,PaperBot,aggregate};
});
