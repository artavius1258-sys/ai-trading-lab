const test=require('node:test');
const assert=require('node:assert/strict');
const {demoBars}=require('../dashboard/engine.js');
const {evaluate}=require('../evaluate_replay.cjs');
test('holdout starts after warm-up and finishes flat',()=>{
  const r=evaluate(demoBars(300));
  assert.equal(r.trainingBars,210);
  assert.equal(r.finalPosition,'flat');
  assert.ok(r.holdoutBars<=90);
  assert.ok(r.maxDrawdownPoints>=0);
});
test('rejects insufficient data and invalid splits',()=>{
  assert.throws(()=>evaluate(demoBars(50)));
  assert.throws(()=>evaluate(demoBars(300),1));
});
