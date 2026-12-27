/* Local TradingAgents Markdown report reader. Reports do not change paper signals. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports) module.exports=api;
  else root.MNQResearch=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  'use strict';
  const MAX_CHARS=200000;
  function parseReport(text,filename='Research report'){
    if(typeof text!=='string'||!text.trim())throw Error('Report is empty');
    if(text.length>MAX_CHARS)throw Error('Report exceeds 200,000 characters');
    const body=text.replace(/^\uFEFF/,'').trim();
    if(!body)throw Error('Report is empty');
    const heading=body.match(/^#{1,6}\s+(.+)$/m);
    return {filename:String(filename),title:heading?heading[1].trim():String(filename),body};
  }
  return {MAX_CHARS,parseReport};
});
