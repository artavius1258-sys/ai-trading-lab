#!/usr/bin/env node
'use strict';
const http=require('node:http');
const fs=require('node:fs');
const path=require('node:path');
const readline=require('node:readline');
const {spawn}=require('node:child_process');
const {StringDecoder}=require('node:string_decoder');
const {parseCSV}=require('./dashboard/engine.js');
const {SignalMonitor}=require('./signal_monitor.cjs');

function parseArgs(args){
  const opts={port:8766,open:false};
  for(let i=0;i<args.length;i++){
    const k=args[i];
    if(k==='--open'||k==='--stdin')opts[k.slice(2)]=true;
    else if(['--port','--input','--history','--replay'].includes(k)){
      if(!args[i+1]||args[i+1].startsWith('--'))throw Error('Missing value for '+k);
      opts[k.slice(2)]=args[++i];
    }else throw Error('Unknown option '+k);
  }
  opts.port=Number(opts.port);
  if(!Number.isInteger(opts.port)||opts.port<0||opts.port>65535)throw Error('Invalid port');
  if([!!opts.input,!!opts.stdin,!!opts.replay].filter(Boolean).length>1)throw Error('Choose one input mode');
  if(opts.history&&opts.replay)throw Error('Replay supplies its own history');
  return opts;
}
// Refuse other host names and requests sent by other websites.
function isLocal(headers,port){
  const hosts=['127.0.0.1:'+port,'localhost:'+port];
  return hosts.includes(headers.host)&&
    (headers.origin===undefined||hosts.some(h=>headers.origin==='http://'+h));
}
function readBars(file){return parseCSV(fs.readFileSync(file,'utf8'));}
function start(opts){
  const replay=opts.replay?readBars(opts.replay):null;
  if(replay&&replay.length<2)throw Error('Replay requires at least two bars');
  const warm=replay?Math.min(160,replay.length-1):0;
  const history=opts.history?readBars(opts.history).slice(-240):[];
  if(history.length&&Date.now()-Date.parse(history.at(-1).time)<60000)
    throw Error('History must contain completed bars');
  let monitor=new SignalMonitor(replay?replay.slice(0,warm):history,replay?'replay':'live');
  let cursor=warm,running=false;
  const clients=new Set();
  const state=()=>monitor.snapshot(Date.now(),!!replay&&!running);
  const publish=()=>{
    const msg='data: '+JSON.stringify(state())+'\n\n';
    for(const res of clients){if(res.destroyed)clients.delete(res);else res.write(msg);}
  };
  const fail=reason=>{monitor.disconnect(reason);publish();};
  function ingest(line){
    try{monitor.push(JSON.parse(line));publish();}
    catch(e){fail(e.message);}
  }
  function control(action){
    if(action==='shutdown'){running=false;monitor.stop('Display closed');setTimeout(close,100);return;}
    if(action==='stop'){running=false;monitor.stop();return;}
    if(!replay)throw Error('Replay controls are unavailable for external input');
    if(action==='pause'){running=false;return;}
    if(action==='reset'){
      monitor=new SignalMonitor(replay.slice(0,warm),'replay');cursor=warm;running=false;return;
    }
    if(action==='play'&&!monitor.bot.stopped){running=true;return;}
    throw Error('Unknown or unavailable action');
  }
  const files={'/':['live/index.html','text/html; charset=utf-8'],
    '/live.js':['live/live.js','text/javascript; charset=utf-8'],
    '/live.css':['live/live.css','text/css; charset=utf-8']};
  const server=http.createServer((req,res)=>{
    if(!isLocal(req.headers,server.address().port)){
      res.writeHead(403);res.end('Only local requests are allowed');return;
    }
    const url=new URL(req.url,'http://127.0.0.1');
    if(req.method==='GET'&&url.pathname==='/api/events'){
      res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-cache','Connection':'keep-alive'});
      clients.add(res);res.write('data: '+JSON.stringify(state())+'\n\n');
      req.on('close',()=>clients.delete(res));return;
    }
    if(req.method==='GET'&&url.pathname==='/api/state'){
      res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(state()));return;
    }
    if(req.method==='POST'&&url.pathname==='/api/control'){
      let body='';
      req.on('data',chunk=>{body+=chunk;if(body.length>1024)req.destroy();});
      req.on('end',()=>{
        try{control(JSON.parse(body).action);publish();res.writeHead(200);res.end('OK');}
        catch(e){res.writeHead(400);res.end(e.message);}
      });return;
    }
    if(req.method==='GET'&&files[url.pathname]){
      const [file,type]=files[url.pathname];
      fs.readFile(path.join(__dirname,file),(err,data)=>{
        if(err){res.writeHead(500);res.end('Page unavailable');return;}
        res.writeHead(200,{'Content-Type':type});res.end(data);
      });return;
    }
    res.writeHead(404);res.end('Not found');
  });
  let inputTimer=null,replayTimer=null,heartbeat=null,rl=null;
  if(replay){
    replayTimer=setInterval(()=>{
      if(!running)return;
      for(let n=0;n<20&&cursor<replay.length&&!monitor.bot.stopped;n++){
        monitor.push(replay[cursor++]);
      }
      if(cursor>=replay.length&&!monitor.bot.stopped){monitor.stop('End of replay');running=false;}
      if(monitor.bot.stopped)running=false;
      publish();
    },1000);
  }else if(opts.stdin){
    rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
    rl.on('line',line=>{if(line.trim())ingest(line);});
    rl.on('close',()=>fail('Input closed'));
  }else if(opts.input){
    fs.closeSync(fs.openSync(opts.input,'a'));
    let offset=fs.statSync(opts.input).size,partial='';
    const decoder=new StringDecoder('utf8');
    inputTimer=setInterval(()=>{
      try{
        const size=fs.statSync(opts.input).size;
        if(size<offset){clearInterval(inputTimer);fail('Input file was truncated; restart the session');return;}
        if(size===offset)return;
        const count=Math.min(size-offset,1024*1024),buf=Buffer.alloc(count);
        const fd=fs.openSync(opts.input,'r');let n;
        try{n=fs.readSync(fd,buf,0,count,offset);}finally{fs.closeSync(fd);}
        offset+=n;partial+=decoder.write(buf.subarray(0,n));
        if(partial.length>2*1024*1024){partial='';fail('Input line exceeds size limit');return;}
        const lines=partial.split('\n');partial=lines.pop();
        for(const line of lines)if(line.trim())ingest(line);
      }catch(e){fail('Input unavailable: '+e.message);}
    },1000);
  }
  heartbeat=setInterval(publish,5000);
  server.listen(opts.port,'127.0.0.1',()=>{
    const url='http://127.0.0.1:'+server.address().port+'/';
    console.log('MNQ paper signal feed: '+url);
    if(opts.open&&process.platform==='win32'){
      const child=spawn('rundll32.exe',['url.dll,FileProtocolHandler',url],{detached:true,stdio:'ignore'});
      child.on('error',()=>{});child.unref();
    }
  });
  function close(){
    clearInterval(inputTimer);clearInterval(replayTimer);clearInterval(heartbeat);
    if(rl)rl.close();for(const res of clients)res.end();server.close();
  }
  return {server,close,monitor:()=>monitor};
}
if(require.main===module){
  try{
    const app=start(parseArgs(process.argv.slice(2)));
    process.on('SIGINT',()=>{app.close();process.exitCode=0;});
    process.on('SIGTERM',()=>{app.close();process.exitCode=0;});
    app.server.on('error',e=>{console.error(e.message);app.close();process.exitCode=1;});
  }catch(e){console.error(e.message);process.exitCode=1;}
}
module.exports={parseArgs,start,isLocal};
