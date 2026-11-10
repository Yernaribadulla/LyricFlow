(() => {
  let last = 0;
  addEventListener('message', event => {
    if (event.source !== window || event.data?.channel !== 'lyricflow:media:v1') return;
    if (!event.data.event || typeof event.data.event !== 'object') return;
    const now = performance.now();
    if (now - last < 30 && event.data.event.type === 'checkpoint') return;
    last = now;
    // The token remains in extension storage; the page receives no secrets.
    try { chrome.runtime.sendMessage({type: 'media', event: event.data.event}).catch(() => {}); } catch { /* Reload extension -> reload tab. */ }
  });
})();
