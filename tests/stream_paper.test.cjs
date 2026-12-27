const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { validateBar } = require('../stream_paper.cjs');
const bar = { time: '2026-01-05T00:00:00Z', open: 100, high: 102, low: 99, close: 101 };
test('validates chronological OHLC input', () => {
  assert.equal(validateBar(bar).close, 101);
  assert.throws(() => validateBar(bar, Date.parse(bar.time)));
  assert.throws(() => validateBar({ ...bar, time: '2026-01-05T00:00:00' }));
  assert.throws(() => validateBar({ ...bar, high: 99 }));
});
test('runner publishes bars and stops when input closes', () => {
  const p = spawnSync(process.execPath, ['stream_paper.cjs'], {
    input: JSON.stringify(bar) + '\n', encoding: 'utf8'
  });
  assert.equal(p.status, 0);
  const rows = p.stdout.trim().split('\n').map(JSON.parse);
  assert.equal(rows[0].type, 'bar');
  assert.equal(rows.at(-1).type, 'stopped');
  assert.equal(rows.at(-1).position, 'flat');
});
test('runner stops on malformed input', () => {
  const p = spawnSync(process.execPath, ['stream_paper.cjs'], { input: '{bad\n', encoding: 'utf8' });
  assert.equal(p.status, 1);
  assert.match(p.stdout, /input_error/);
});
