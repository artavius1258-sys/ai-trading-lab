const test=require('node:test');
const assert=require('node:assert/strict');
const {SignalMonitor,MAX_AGE}=require('../signal_monitor.cjs');
const {parseArgs}=require('../live_paper_dashboard.cjs');
const bar={time:'2026-12-27T22:00:00Z',open:100,high:102,low:99,close:101};
const now=Date.parse(bar.time)+60000;
test('live input requires completed, fresh bars',()=>{
  const m=new SignalMonitor();
  assert.throws(()=>m.push(bar,now-1));
  assert.throws(()=>m.push(bar,Date.parse(bar.time)+MAX_AGE+1));
  const s=m.push(bar,now);
  assert.equal(s.status,'EXTERNAL INPUT');
  assert.equal(s.signal,'WAIT');
  assert.equal(m.snapshot(Date.parse(bar.time)+MAX_AGE+1).status,'STALE');
});
test('disconnect clears pending decisions and stale input never signals',()=>{
  const m=new SignalMonitor();
  m.push(bar,now);m.bot.pending=1;
  assert.equal(m.snapshot(now).signal,'BUY');
  m.disconnect('Input closed');
  assert.equal(m.snapshot(now).signal,'WAIT');
  assert.equal(m.bot.pending,null);
});
test('replay signals are explicitly labeled and stop flattens',()=>{
  const m=new SignalMonitor([],'replay');
  m.push(bar,now);m.bot.pending=1;
  assert.equal(m.snapshot(now).status,'REPLAY');
  assert.equal(m.snapshot(now,true).signal,'WAIT');
  m.bot.account.fill(1,bar,'test');m.stop();
  assert.equal(m.snapshot(now).position,'flat');
  assert.equal(m.snapshot(now).signal,'WAIT');
});
test('rejects conflicting input modes',()=>{
  assert.throws(()=>parseArgs(['--stdin','--replay','bars.csv']));
  assert.throws(()=>parseArgs(['--port','-1']));
  assert.equal(parseArgs(['--port','0']).port,0);
});

test('local display starts waiting and stops without orders',async()=>{
  const {once}=require('node:events');
  const {start}=require('../live_paper_dashboard.cjs');
  const app=start({port:0});
  try{
    await once(app.server,'listening');
    const base='http://127.0.0.1:'+app.server.address().port;
    const page=await fetch(base+'/');
    assert.equal(page.status,200);
    assert.match(await page.text(),/Signal feed/);
    const initial=await (await fetch(base+'/api/state')).json();
    assert.equal(initial.status,'WAITING FOR INPUT');
    assert.equal(initial.signal,'WAIT');
    const stopped=await fetch(base+'/api/control',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'stop'})});
    assert.equal(stopped.status,200);
    assert.equal((await (await fetch(base+'/api/state')).json()).status,'STOPPED');
  }finally{app.close();}
});

test('missing minutes discard pending paper entries',()=>{
  const m=new SignalMonitor();
  m.push(bar,now);m.bot.pending=1;
  const next={...bar,time:'2026-12-27T22:02:00Z'};
  m.push(next,Date.parse(next.time)+60000);
  assert.equal(m.bot.account.entry,null);
  assert.equal(m.bot.account.events.length,0);
});
