const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const {webcrypto}=require('node:crypto');

async function bridge() {
  const event=()=>({listeners:[],addListener(fn){this.listeners.push(fn);}});
  const local={token:'initial-test-token',port:8765,clientId:'client'}, session={sessionId:'session'};
  const timers=new Map(), sockets=[];let timerId=0;
  const chrome={storage:{onChanged:event()},runtime:{onMessage:event(),onStartup:event(),onInstalled:event(),getURL:p=>'chrome-extension://test/'+p},
    action:{setBadgeText:()=>{},setBadgeBackgroundColor:()=>{}},tabs:{onRemoved:event(),onUpdated:event()},commands:{onCommand:event()},
    alarms:{onAlarm:event(),create:()=>{}}};
  for(const [area,data] of [['local',local],['session',session]])chrome.storage[area]={
    get:async()=>({...data}),set:async value=>Object.assign(data,value),remove:async()=>{}};
  class Socket {
    static OPEN=1;static CONNECTING=0;
    constructor(){this.readyState=0;this.bufferedAmount=0;this.sent=[];sockets.push(this);}
    send(value){this.sent.push(JSON.parse(value));}
    close(){this.readyState=2;}
    open(){this.readyState=1;this.onopen();this.onmessage({data:JSON.stringify({type:'ready'})});}
  }
  vm.runInNewContext(fs.readFileSync('extension/background.js','utf8'),{chrome,WebSocket:Socket,crypto:webcrypto,Date,Math,Map,JSON,
    setInterval:()=>{},setTimeout:fn=>{timers.set(++timerId,fn);return timerId;},clearTimeout:id=>timers.delete(id)});
  const settle=()=>new Promise(resolve=>setImmediate(resolve));await settle();
  const change=async token=>{local.token=token;for(const fn of chrome.storage.onChanged.listeners)fn({token:{newValue:token}},'local');await settle();};
  const message=(value,sender)=>{for(const fn of chrome.runtime.onMessage.listeners)fn(value,sender,()=>{});};
  return {chrome,sockets,session,timers,settle,change,message};
}

test('late close from replaced socket cannot disconnect the new connection',async()=>{
  const b=await bridge();const old=b.sockets[0];old.open();
  await b.change('replacement-test-token');const current=b.sockets[1];current.open();
  old.onclose({code:1000});
  assert.equal(b.session.connectionStatus,'connected');
  b.message({type:'media',event:{title:'fixture'}},{tab:{id:3},frameId:0});
  assert.equal(current.sent.at(-1).source_id,'client:session:3:0');
  assert.equal(current.sent[0].token,'replacement-test-token');
});

test('bad token is reported and retries wait for a corrected token',async()=>{
  const b=await bridge();b.sockets[0].onclose({code:4401});
  assert.equal(b.session.connectionStatus,'unauthorized');assert.equal(b.timers.size,0);
  for(const fn of b.chrome.alarms.onAlarm.listeners)await fn();
  assert.equal(b.sockets.length,1);
  await b.change('corrected-test-token');b.sockets[1].open();
  assert.equal(b.session.connectionStatus,'connected');
});

test('audio samples are dropped during transport congestion and resume afterwards',async()=>{
  const b=await bridge();const socket=b.sockets[0];socket.open();
  const sample={type:'audio-levels',sourceId:'music',available:true,level:.5,bass:.6};
  const sender={url:b.chrome.runtime.getURL('offscreen.html')};
  socket.bufferedAmount=100000;b.message(sample,sender);assert.equal(socket.sent.length,1);
  socket.bufferedAmount=0;b.message(sample,sender);assert.equal(socket.sent.at(-1).type,'audio_sample');
});
