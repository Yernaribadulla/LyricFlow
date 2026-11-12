const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');

test('an old background worker is not reported as a server connection failure',async()=>{
  const localize=await import('data:text/javascript;base64,'+Buffer.from(fs.readFileSync('extension/localize.js')).toString('base64'));
  for(const [response,expected] of [[undefined,'Фоновая часть'],[{status:'disconnected'},'Нет соединения'],[{status:'connected'},'Подключено к LyricFlow.']]) {
    const elements=new Map();
    const document={querySelector(selector){
      if(!elements.has(selector))elements.set(selector,{value:'',textContent:'',addEventListener(){}});
      return elements.get(selector);
    }};
    const chrome={runtime:{sendMessage:async()=>response,getURL:p=>p},storage:{
      local:{get:async()=>({})},session:{get:async()=>({})},onChanged:{addListener(){}}}};
    vm.runInNewContext(fs.readFileSync('extension/options.js','utf8').replace(/^import .*\n/,''),{document,chrome,...localize,fetch:async()=>({json:async()=>({})})});
    await new Promise(resolve=>setImmediate(resolve));
    assert.ok(elements.get('#status').textContent.startsWith(expected));
    assert.equal(elements.get('#capture-start').disabled,response?.status!=='connected');
  }
});
