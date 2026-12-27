const test=require('node:test');
const assert=require('node:assert/strict');
const {parseReport,MAX_CHARS}=require('../dashboard/research.js');
test('reads a Markdown export with its title and sources intact',()=>{
  const r=parseReport('# MNQ research\n\nObservation [1]\n\nSources\n[1] example','report.md');
  assert.equal(r.title,'MNQ research');
  assert.equal(r.filename,'report.md');
  assert.match(r.body,/\[1\] example/);
});
test('accepts reports without a heading and rejects empty or oversized files',()=>{
  assert.equal(parseReport('Notes','notes.md').title,'notes.md');
  assert.throws(()=>parseReport('  '));
  assert.throws(()=>parseReport('x'.repeat(MAX_CHARS+1)));
});
test('keeps report text literal',()=>{
  assert.equal(parseReport('<b>note</b>').body,'<b>note</b>');
});
