const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');

test('buffered playback survives stalled and recovers after waiting without playing event',()=>{
  const listeners={},messages=[];let tick;
  const media={paused:false,ended:false,readyState:4,currentTime:5,playbackRate:1,
    addEventListener:(name,fn)=>listeners[name]=fn,removeEventListener:()=>{}};
  const window={__lyricflowAdapters:{read:()=>({title:'Fixture',artist:'Test'})},postMessage:data=>messages.push(data.event)};
  vm.runInNewContext(fs.readFileSync('extension/main.js','utf8'),{
    window,document:{querySelectorAll:()=>[media]},location:{hostname:'fixture.test'},Date,
    MutationObserver:class {observe(){}},setInterval:fn=>tick=fn,setTimeout:()=>{},addEventListener:()=>{}
  });
  tick();assert.equal(messages.at(-1).playing,true);
  listeners.stalled({type:'stalled'});assert.equal(messages.at(-1).playing,true);
  media.currentTime=6;listeners.waiting({type:'waiting'});assert.equal(messages.at(-1).playing,false);
  tick();assert.equal(messages.at(-1).playing,false);
  media.currentTime=7;tick();assert.equal(messages.at(-1).playing,true);
  media.paused=true;listeners.pause({type:'pause'});tick();assert.equal(messages.at(-1).playing,false);
});
