#!/usr/bin/env node
'use strict';
// Chronological holdout evaluation. No brokerage connection.
const fs=require('node:fs');
const {parseCSV,PaperBot}=require('./dashboard/engine.js');
function evaluate(bars,fraction=.7){
  if(!Number.isFinite(fraction)||fraction<=0||fraction>=1)throw Error('Invalid split');
  const split=Math.floor(bars.length*fraction);
  if(split<120||bars.length-split<2)throw Error('Need at least 120 training bars and 2 holdout bars');
  const bot=new PaperBot(bars);
  for(let i=0;i<split;i++)bot.step(false);
  while(bot.step(true)){}
  if(!bot.stopped)bot.stop('End of holdout');
  const s=bot.snapshot();
  const wins=s.trades.filter(t=>t.points>0).length;
  return {source:'historical replay',bars:bars.length,trainingBars:split,
    holdoutBars:Math.max(0,s.index+1-split),holdoutStart:bars[split].time,
    lastProcessed:bars[s.index]?.time,closedTrades:s.trades.length,
    winRate:s.trades.length?wins/s.trades.length:null,
    realizedPoints:s.realized,maxDrawdownPoints:s.drawdown,stopReason:s.reason,
    finalPosition:s.position?'long':'flat',validation:s.gate,
    costPerSidePoints:bot.config.cost};
}
if(require.main===module){
  try{
    if(!process.argv[2])throw Error('Usage: node evaluate_replay.cjs path/to/bars.csv');
    const bars=parseCSV(fs.readFileSync(process.argv[2],'utf8').replace(/^\uFEFF/,''));
    process.stdout.write(JSON.stringify(evaluate(bars),null,2)+'\n');
  }catch(err){console.error(err.message);process.exitCode=1;}
}
module.exports={evaluate};
