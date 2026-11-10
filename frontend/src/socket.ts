import type {StateEvent, AudioFrame} from './types';

export function connect(role: 'overlay'|'control'|'audio', token: string, onState: (event: StateEvent, latency: number) => void, onStatus: (status: string) => void, onAudio?: (event: AudioFrame) => void) {
  let stopped = false, delay = 500, socket: WebSocket, retry: ReturnType<typeof setTimeout>;
  let heartbeat: ReturnType<typeof setInterval>, lastReceived = 0, latency = 0;
  function open() {
    if (stopped) return;
    socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/${role}`);
    socket.onopen = () => {
      lastReceived = performance.now();
      socket.send(JSON.stringify({type: 'auth', token}));
      heartbeat = setInterval(() => {
        if (performance.now() - lastReceived > 30000) {socket.close(); return;}
        socket.send(JSON.stringify({type: 'ping', sent: performance.now()}));
      }, 10000);
      socket.send(JSON.stringify({type: 'ping', sent: performance.now()}));
    };
    socket.onmessage = message => {
      lastReceived = performance.now();
      const data = JSON.parse(message.data);
      if (data.type === 'pong') {latency = Math.min(.3, (performance.now() - data.sent) / 2000); return;}
      if (data.type === 'audio') {delay = 500; onStatus('connected'); onAudio?.(data); return;}
      if (data.state) {delay = 500; onStatus('connected'); onState(data, latency);}
    };
    socket.onerror = () => socket.close();
    socket.onclose = event => {
      clearInterval(heartbeat);
      if (event.code === 4401) {onStatus('unauthorized'); return;}
      onStatus('disconnected');
      retry = setTimeout(open, delay + Math.random() * 200); delay = Math.min(15000, delay * 2);
    };
  }
  open();
  return () => {stopped = true; clearTimeout(retry); clearInterval(heartbeat); socket?.close();};
}
