let stream = null, context = null, timer = null, gain = null, muted = false;
let sourceId = '', generation = 0;
async function stop() {
  generation++;
  clearInterval(timer); timer=null;
  if(stream) {stream.getTracks().forEach(track => track.stop());stream=null;}
  if(context) {await context.close().catch(() => {});context=null;}
  if(sourceId) chrome.runtime.sendMessage({type:'audio-levels',sourceId,available:false,level:0,bass:0}).catch(() => {});
  sourceId='';gain=null;
}
async function start(message) {
  await stop();
  const run = generation;
  const captured = await navigator.mediaDevices.getUserMedia({audio:{mandatory:{chromeMediaSource:'tab',chromeMediaSourceId:message.streamId}},video:false});
  if(run!==generation) {captured.getTracks().forEach(track=>track.stop());return;}
  stream=captured; sourceId=message.sourceId;muted=message.muted;
  context=new AudioContext();
  const source=context.createMediaStreamSource(stream), analyser=context.createAnalyser();
  analyser.fftSize=2048;analyser.smoothingTimeConstant=0;
  gain=context.createGain();gain.gain.value=muted?0:1;
  source.connect(analyser);source.connect(gain);gain.connect(context.destination);
  await context.resume();
  const wave=new Float32Array(analyser.fftSize), spectrum=new Float32Array(analyser.frequencyBinCount);
  const resolution=context.sampleRate/analyser.fftSize;
  const low=Math.ceil(40/resolution), high=Math.floor(220/resolution);
  stream.getAudioTracks()[0].addEventListener('ended',()=>{if(run===generation) stop();});
  timer=setInterval(()=>{
    analyser.getFloatTimeDomainData(wave);analyser.getFloatFrequencyData(spectrum);
    let sum=0, bass=0;
    for(const sample of wave) sum+=sample*sample;
    for(let i=low;i<=high;i++) bass+=10**(spectrum[i]/10);
    chrome.runtime.sendMessage({type:'audio-levels',sourceId,available:true,
      level:muted?0:Math.min(1,Math.sqrt(sum/wave.length)*5),bass:muted?0:Math.min(1,Math.sqrt(bass)*8)}).catch(()=>{});
  },50);
}
chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  if(message.target!=='offscreen')return;
  if(message.type==='capture-mute') {muted=message.muted;if(gain)gain.gain.value=muted?0:1;reply({ok:true});return;}
  const operation=message.type==='capture-start'?start(message):stop();
  operation.then(()=>reply({ok:true})).catch(async error=>{await stop();reply({ok:false,error:error.message});});
  return true;
});
