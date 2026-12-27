const test=require('node:test');
const assert=require('node:assert/strict');
const {once}=require('node:events');
const {parseArgs,start,isLocal}=require('../live_paper_dashboard.cjs');

test('default port does not clash with the screen tool',()=>{
  assert.equal(parseArgs([]).port,8766);
});

test('only local hosts and origins are accepted',()=>{
  const host='127.0.0.1:8766';
  assert.ok(isLocal({host},8766));
  assert.ok(isLocal({host,origin:'http://localhost:8766'},8766));
  assert.ok(!isLocal({host,origin:'https://other.example'},8766));
  assert.ok(!isLocal({host,origin:'null'},8766));
  assert.ok(!isLocal({host:'other.example:8766'},8766));
});

test('another website cannot stop the feed',async()=>{
  const app=start({port:0});
  await once(app.server,'listening');
  const url='http://127.0.0.1:'+app.server.address().port+'/api/control';
  const send=origin=>fetch(url,{method:'POST',headers:origin?{Origin:origin}:{},
    body:JSON.stringify({action:'stop'})});
  try{
    assert.equal((await send('https://other.example')).status,403);
    assert.equal(app.monitor().bot.stopped,false);
    assert.equal((await send()).status,200);
    assert.equal(app.monitor().bot.stopped,true);
  }finally{app.close();}
});
