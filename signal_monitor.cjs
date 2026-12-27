'use strict';
const {PaperBot}=require('./dashboard/engine.js');
const {validateBar}=require('./stream_paper.cjs');
const MAX_AGE=180000;
class SignalMonitor{
  constructor(history=[],mode='live'){
    this.mode=mode;this.bars=[];this.bot=new PaperBot(this.bars);
    this.connected=false;this.lastAccepted=null;this.error='';this.signals=[];this.previous='';
    for(const bar of history){
      const prev=this.bars.at(-1);
      const b=validateBar(bar,prev?Date.parse(prev.time):-Infinity);
      this.bars.push(b);this.bot.step(false);
    }
  }
  disconnect(reason='Input disconnected'){
    this.connected=false;this.error=reason;
    this.bot.pending=null;this.bot.lastPrediction=null;this.bot.evaluation=[];
    this.previous='';
  }
  push(value,now=Date.now()){
    if(this.bot.stopped)throw Error('Paper session stopped');
    if(this.bars.length>=100000){this.bot.stop('Session bar limit');throw Error('Session bar limit');}
    const previous=this.bars.at(-1);
    const b=validateBar(value,previous?Date.parse(previous.time):-Infinity);
    const ms=Date.parse(b.time);
    if(this.mode==='live'&&(now-ms<60000||now-ms>MAX_AGE))
      throw Error('Expected a completed one-minute bar within the last 3 minutes');
    if(this.mode==='live'&&previous&&ms-Date.parse(previous.time)>60000){
      this.bot.pending=null;this.bot.lastPrediction=null;this.bot.evaluation=[];this.previous='';
    }
    this.bars.push(b);this.bot.step(true);
    this.connected=true;this.lastAccepted=b.time;this.error='';
    const decision=this.decision();
    if(decision!==this.previous){
      if(decision==='BUY'||decision==='SELL'){
        this.signals.push({time:b.time,signal:decision,price:b.close,reason:this.decisionReason(decision)});
        if(this.signals.length>100)this.signals.shift();
      }
      this.previous=decision;
    }
    return this.snapshot(now);
  }
  decisionReason(signal){
    if(signal==='BUY')return 'Validation passed and score meets the entry threshold. Paper fill is scheduled for the next bar.';
    if(signal==='SELL')return 'Exit threshold or validation rule triggered. Paper exit is scheduled for the next bar.';
    return this.bot.reason;
  }
  decision(){
    if(this.bot.stopped)return 'WAIT';
    const long=!!this.bot.account.entry;
    if(this.bot.pending===1&&!long)return 'BUY';
    if(this.bot.pending===0&&long)return 'SELL';
    return this.bot.gate().ready?'HOLD':'WAIT';
  }
  stop(reason='Manual paper stop'){this.bot.stop(reason);this.connected=false;this.error=reason;}
  snapshot(now=Date.now(),paused=false){
    const b=this.bars.at(-1)||null,age=this.lastAccepted?now-Date.parse(this.lastAccepted):null;
    const stale=this.mode==='live'&&(age===null||age>MAX_AGE||age<0);
    const status=this.bot.stopped?'STOPPED':this.mode==='replay'?(paused?'REPLAY PAUSED':'REPLAY'):
      !this.connected?(this.error?'DISCONNECTED':'WAITING FOR INPUT'):stale?'STALE':'EXTERNAL INPUT';
    const usable=!this.bot.stopped&&this.connected&&!stale&&!paused;
    const signal=usable?this.decision():'WAIT';
    return {app:'MNQ paper signal feed',mode:this.mode,status,signal,bar:b,score:this.bot.score,gate:this.bot.gate(),
      position:this.bot.account.entry?'long':'flat',realizedPoints:this.bot.account.realized,
      drawdownPoints:this.bot.account.drawdown,reason:this.error||this.decisionReason(signal),
      signals:this.signals.slice(-40),fills:this.bot.account.events.slice(-40),
      bars:this.bars.slice(-100),lastAccepted:this.lastAccepted};
  }
}
module.exports={SignalMonitor,MAX_AGE};
