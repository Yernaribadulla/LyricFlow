let socket = null, ready = false, reconnectTimer = null, delay = 500, config = {}, connecting = false;
let sessionId = '';
let captureBusy = false;
const pending = new Map();
let epoch = 0, connectionStatus = 'disconnected', lastReceived = 0;
function reportConnection(status) {
  connectionStatus=status;
  chrome.storage.session.set({connectionStatus:status}).catch(()=>{});
  chrome.action.setBadgeText({text:status==='connected'?'ON':status==='connecting'?'…':'!'});
  if(status==='connected') chrome.action.setBadgeBackgroundColor({color:'#7958ed'});
}
function reconnect() {
  epoch++; connecting=false; ready=false; clearTimeout(reconnectTimer);
  const previous=socket;socket=null;previous?.close();
  return connect();
}
async function connect() {
  if (connecting || socket?.readyState === WebSocket.OPEN || socket?.readyState === WebSocket.CONNECTING) return;
  if (connectionStatus==='unauthorized') return;
  connecting = true;
  const attempt=epoch;
  reportConnection('connecting');
  try {
  const saved = await chrome.storage.local.get(['token', 'port', 'clientId']);
  if(attempt!==epoch)return;
  config=saved;
  if (!config.clientId) { config.clientId = crypto.randomUUID(); await chrome.storage.local.set({clientId: config.clientId}); }
  const session = await chrome.storage.session.get('sessionId');
  if(attempt!==epoch)return;
  sessionId = session.sessionId || crypto.randomUUID();
  if (!session.sessionId) await chrome.storage.session.set({sessionId});
  if(attempt!==epoch)return;
  connecting = false;
  if (!config.token) {reportConnection('missing_token');return;}
  const port = Math.max(1024, Math.min(65535, Number(config.port) || 8765));
  const current = new WebSocket(`ws://127.0.0.1:${port}/ws/browser`);
  socket=current;
  const token=config.token;
  const handshake=setTimeout(()=>{if(socket===current && !ready)current.close();},8000);
  current.onopen = () => {if(socket===current)current.send(JSON.stringify({type: 'auth', token}));};
  current.onmessage = event => {
    if(socket!==current)return;
    lastReceived=Date.now();
    const message = JSON.parse(event.data);
    if (message.type === 'ready') {
      clearTimeout(handshake);
      ready = true; delay = 500;
      reportConnection('connected');
      for (const [id, data] of pending) {
        if (Date.now() / 1000 - (data.sent_at || 0) < 3) current.send(JSON.stringify(data));
        pending.delete(id);
      }
    }
  };
  current.onerror = () => current.close();
  current.onclose = event => {
    clearTimeout(handshake);
    if(socket!==current)return;
    ready = false; socket = null;
    reportConnection(event.code===4401?'unauthorized':'disconnected');
    clearTimeout(reconnectTimer);
    if(event.code===4401)return;
    reconnectTimer = setTimeout(connect, delay + Math.random() * 300);
    delay = Math.min(15000, delay * 2);
  };
  } catch {
    if(attempt!==epoch)return;
    reportConnection('disconnected');
    clearTimeout(reconnectTimer);reconnectTimer=setTimeout(connect,2000);
  } finally {if(attempt===epoch)connecting=false;}
}
chrome.runtime.onMessage.addListener((message, sender) => {
  if (message.type !== 'media' || sender.tab?.id === undefined) return;
  if (!config.clientId || !sessionId) {connect(); return;}
  const source_id = `${config.clientId}:${sessionId}:${sender.tab.id}:${sender.frameId || 0}`;
  const data = {...message.event, source_id, kind: 'browser'};
  if (ready && socket?.readyState === WebSocket.OPEN && socket.bufferedAmount<65536) socket.send(JSON.stringify(data));
  else { if (pending.size < 64 || pending.has(source_id)) pending.set(source_id, data); connect(); }
});
chrome.tabs.onRemoved.addListener(tabId => {
  if (ready) socket.send(JSON.stringify({type: 'removed', source_id: `${config.clientId}:${sessionId}:${tabId}:0`}));
});
async function captureMusic() {
  if(captureBusy) throw new Error('Подключение уже выполняется.');
  captureBusy=true;
  try {
    if(!ready || !sessionId) throw new Error('Сначала подключите расширение к LyricFlow.');
    const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
    if(!tab?.id || !/^https?:/.test(tab.url || '')) throw new Error('Откройте меню расширения на вкладке с музыкой.');
    if(!await chrome.offscreen.hasDocument()) await chrome.offscreen.createDocument({url:'offscreen.html',reasons:['USER_MEDIA'],justification:'Analyse only the selected music tab and preserve its audible playback.'});
    await chrome.runtime.sendMessage({target:'offscreen',type:'capture-stop'});
    const streamId=await chrome.tabCapture.getMediaStreamId({targetTabId:tab.id});
    const sourceId=`${config.clientId}:${sessionId}:${tab.id}:0`;
    const result=await chrome.runtime.sendMessage({target:'offscreen',type:'capture-start',streamId,sourceId,muted:!!tab.mutedInfo?.muted});
    if(!result?.ok) throw new Error(result?.error || 'Не удалось получить звук вкладки.');
    await chrome.storage.session.set({capturedSource:sourceId,capturedTab:tab.id,captureStatus:'Музыкальная вкладка подключена'});
    return {ok:true};
  } finally {captureBusy=false;}
}
async function stopCapture() {
  if(captureBusy) throw new Error('Дождитесь завершения подключения вкладки.');
  if(await chrome.offscreen.hasDocument()) await chrome.runtime.sendMessage({target:'offscreen',type:'capture-stop'});
  await chrome.storage.session.remove(['capturedSource','capturedTab']);
  await chrome.storage.session.set({captureStatus:'Захват остановлен'});
  return {ok:true};
}
chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  if(sender.url===chrome.runtime.getURL('offscreen.html') && message.type==='audio-levels') {
    if(ready && socket?.readyState===WebSocket.OPEN && socket.bufferedAmount<65536) socket.send(JSON.stringify({type:'audio_sample',source_id:message.sourceId,available:message.available,level:message.level,bass:message.bass}));
    return;
  }
  if(sender.url!==chrome.runtime.getURL('options.html') || message.target) return;
  if(message.type==='bridge-status') {reply({status:connectionStatus});return;}
  if(message.type==='bridge-connect') {connectionStatus='disconnected';reconnect().then(()=>reply({ok:true}));return true;}
  if(!['capture-start','capture-stop'].includes(message.type))return;
  (message.type==='capture-start'?captureMusic():stopCapture()).then(reply).catch(error=>reply({ok:false,error:error.message}));
  return true;
});
chrome.commands.onCommand.addListener(command=>{
  if(command==='capture-music') captureMusic().catch(error=>chrome.storage.session.set({captureStatus:error.message}));
});
chrome.tabs.onUpdated.addListener(async (tabId,change)=>{
  if(!change.mutedInfo)return;
  const data=await chrome.storage.session.get('capturedTab');
  if(data.capturedTab===tabId && await chrome.offscreen.hasDocument()) chrome.runtime.sendMessage({target:'offscreen',type:'capture-mute',muted:change.mutedInfo.muted}).catch(()=>{});
});
chrome.storage.onChanged.addListener((changes, area) => {
  if (area === 'local' && (changes.token || changes.port)) {connectionStatus='disconnected';reconnect();}
});
chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(() => { chrome.alarms.create('reconnect', {periodInMinutes: .5}); connect(); });
chrome.alarms.onAlarm.addListener(connect);
setInterval(() => {
  if (ready && socket?.readyState === WebSocket.OPEN) {
    if(Date.now()-lastReceived>45000) {socket.close();return;}
    if(socket.bufferedAmount<65536)socket.send(JSON.stringify({type: 'ping', sent: Date.now()}));
  }
}, 20000);
connect();
