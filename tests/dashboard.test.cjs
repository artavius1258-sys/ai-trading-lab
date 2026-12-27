const test = require('node:test');
const assert = require('node:assert/strict');
const E = require('../dashboard/engine.js');

test('CSV validates chronology and OHLC', () => {
  assert.equal(E.parseCSV('timestamp,open,high,low,close\n2026-01-01T00:00:00Z,10,12,9,11')[0].close, 11);
  assert.throws(() => E.parseCSV('date,close\n2026-01-02,10\n2026-01-01,11'));
  assert.throws(() => E.parseCSV('date,open,high,low,close\n2026-01-01,10,9,8,11'));
});
test('fills account for both sides of costs', () => {
  const a = new E.PaperAccount(.25);
  a.fill(1,{time:'a',close:100},'test');
  a.fill(0,{time:'b',close:102},'test');
  assert.equal(a.realized,1.5);
  assert.equal(a.entry,null);
});
test('future bars do not change earlier predictions or fills', () => {
  const a=E.demoBars(300), b=a.map((x,i)=>i<220?x:{...x,close:x.close+200});
  const run=bars=>{const bot=new E.PaperBot(bars);for(let i=0;i<220;i++)bot.step();return bot.snapshot();};
  assert.deepEqual(run(a),run(b));
});
test('stop flattens positions and blocks further steps', () => {
  const bot=new E.PaperBot(E.demoBars(200));bot.step(false);
  bot.account.fill(1,bot.bars[0],'test');bot.stop();
  assert.equal(bot.snapshot().position,0);
  assert.equal(bot.step(),false);
  assert.equal(bot.snapshot().events.at(-1).action,'SELL');
});
test('invalid risk settings are rejected', () => {
  assert.throws(()=>E.options({maxLoss:0}));
  assert.throws(()=>E.options({entry:.4,exit:.6}));
});

test('open equity includes both sides of estimated costs', () => {
  const a=new E.PaperAccount(.25);
  const bar={time:'a',close:100};
  a.fill(1,bar,'test');
  assert.equal(a.equity(bar),-.5);
  a.fill(0,bar,'test');
  assert.equal(a.realized,-.5);
});
test('loss limit closes the position and prevents further steps', () => {
  const bars=[{time:'a',close:100},{time:'b',close:89},{time:'c',close:90}];
  const bot=new E.PaperBot(bars,{maxLoss:10});
  bot.step(false);bot.account.fill(1,bars[0],'test');
  bot.step();
  assert.equal(bot.reason,'Trade loss limit');
  assert.equal(bot.snapshot().position,0);
  assert.equal(bot.account.realized,-11.5);
  assert.equal(bot.step(),false);
});
test('drawdown limit closes a profitable position after a reversal', () => {
  const bars=[{time:'a',close:100},{time:'b',close:110},{time:'c',close:104}];
  const bot=new E.PaperBot(bars,{maxLoss:20,maxDrawdown:5});
  bot.step(false);bot.account.fill(1,bars[0],'test');
  bot.step(false);bot.step(false);
  assert.equal(bot.reason,'Drawdown limit');
  assert.equal(bot.snapshot().position,0);
});
test('bounded snapshots preserve total performance', () => {
  const bot=new E.PaperBot(E.demoBars(100));
  while(bot.step(false)) {}
  assert.equal(bot.snapshot({historyLimit:5}).equity.length,5);
  assert.equal(bot.snapshot({historyLimit:0}).equity.length,0);
  assert.equal(bot.snapshot().equity.length,100);
});
test('aggregation preserves OHLC across a timeframe', () => {
  const bars=[
    {time:'2026-01-01T00:00:00Z',open:10,high:12,low:9,close:11},
    {time:'2026-01-01T00:01:00Z',open:11,high:14,low:10,close:13}
  ];
  const [b]=E.aggregate(bars,5);
  assert.deepEqual([b.open,b.high,b.low,b.close],[10,14,9,13]);
});
