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
