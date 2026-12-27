#!/usr/bin/env node
'use strict';
// Read one completed OHLC bar per line. All execution is simulated.
const readline = require('node:readline');
const { PaperBot } = require('./dashboard/engine.js');

function validateBar(value, previousTime = -Infinity) {
  if (!value || typeof value !== 'object' ||
      typeof value.time !== 'string' ||
      !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value.time)) {
    throw Error('time must be an ISO timestamp with a timezone');
  }
  const ms = Date.parse(value.time);
  const { open, high, low, close } = value;
  if (!Number.isFinite(ms) || ms <= previousTime)
    throw Error('timestamps must increase');
  if (![open, high, low, close].every(n => Number.isFinite(n) && n > 0) ||
      high < Math.max(open, close) || low > Math.min(open, close))
    throw Error('invalid OHLC prices');
  return { time: new Date(ms).toISOString(), open, high, low, close };
}

function main() {
  const bars = [];
  const bot = new PaperBot(bars);
  const input = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  let previousTime = -Infinity, emitted = 0, finished = false;
  const emit = value => process.stdout.write(JSON.stringify(value) + '\n');
  function publishFills() {
    const events = bot.account.events;
    while (emitted < events.length) emit({ type: 'paper_fill', ...events[emitted++] });
  }
  function finish(reason, failed = false) {
    if (finished) return;
    finished = true;
    bot.stop(reason);
    publishFills();
    emit({ type: 'stopped', reason: bot.reason, realizedPoints: bot.account.realized,
      position: bot.account.entry ? 'long' : 'flat' });
    if (failed) process.exitCode = 1;
    input.close();
    process.stdin.pause();
  }
  input.on('line', line => {
    if (finished || !line.trim()) return;
    try {
      if (bars.length >= 100000) { finish('Session bar limit'); return; }
      const bar = validateBar(JSON.parse(line), previousTime);
      previousTime = Date.parse(bar.time);
      bars.push(bar);
      bot.step();
      publishFills();
      emit({ type: 'bar', time: bar.time, close: bar.close, score: bot.score,
        validated: bot.gate().ready, position: bot.account.entry ? 'long' : 'flat',
        realizedPoints: bot.account.realized, drawdownPoints: bot.account.drawdown, reason: bot.reason });
      if (bot.stopped) finish(bot.reason);
    } catch (error) {
      emit({ type: 'input_error', message: error.message });
      finish('Invalid input', true);
    }
  });
  input.on('close', () => finish('Input closed'));
  process.on('SIGINT', () => finish('Interrupted'));
  process.on('SIGTERM', () => finish('Terminated'));
}
if (require.main === module) main();
module.exports = { validateBar };
