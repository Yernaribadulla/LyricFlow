(() => {
  let current = null, identity = '', sequence = 0, stalled = false, pending = false;
  let lastPosition = 0, lastWall = 0, lastPlaying = false, lastRate = 1;
  const events = ['play', 'playing', 'pause', 'seeked', 'ended', 'ratechange', 'loadedmetadata', 'waiting', 'stalled', 'emptied'];
  function emit(type = 'checkpoint') {
    if (!current || !window.__lyricflowAdapters) return;
    const track = window.__lyricflowAdapters.read(current);
    const key = [track.media_id, track.title, track.artist].join('|');
    if (key !== identity) { type = 'track_changed'; identity = key; }
    const now = Date.now() / 1000;
    // A loading stall can occur while buffered audio keeps playing. Recover from
    // a missed `playing` event when the media clock demonstrably advances.
    if (type === 'checkpoint' && stalled && !current.paused && !current.ended && current.readyState >= 2 && current.currentTime > lastPosition + .01) stalled=false;
    const playing = !current.paused && !current.ended && !stalled && current.readyState >= 2;
    const position = Math.max(0, current.currentTime || 0);
    // Timers can be throttled in hidden tabs. Estimate a discontinuity on the next checkpoint.
    const predicted = lastPosition + (lastPlaying ? (now - lastWall) * lastRate : 0);
    if (type === 'checkpoint' && lastWall && Math.abs(position - predicted) > .6) type = 'seeked';
    window.postMessage({channel: 'lyricflow:media:v1', event: {
      type, track, position, playing, rate: Math.max(.05, Math.min(16, current.playbackRate || 1)),
      source_name: location.hostname, sent_at: now, sequence: ++sequence
    }}, '*');
    lastPosition = position; lastWall = now; lastPlaying = playing; lastRate = current.playbackRate || 1;
  }
  function onMedia(event) {
    if (event.type === 'waiting' || event.type === 'emptied') stalled = true;
    if (['playing', 'seeked', 'loadedmetadata'].includes(event.type)) stalled = false;
    const mapping = {playing: 'play', loadedmetadata: 'checkpoint', stalled: 'checkpoint', emptied: 'waiting'};
    emit(mapping[event.type] || event.type);
  }
  function discover() {
    pending = false;
    const media = [...document.querySelectorAll('video,audio')];
    const playing = media.filter(el => !el.paused && !el.ended);
    const next = playing.includes(current) ? current : playing[0] || (media.includes(current) ? current : media[0]);
    if (next !== current) {
      if (current) events.forEach(event => current.removeEventListener(event, onMedia));
      current = next || null; stalled = false; identity = ''; lastWall = 0;
      if (current) { events.forEach(event => current.addEventListener(event, onMedia)); emit(); }
      else window.postMessage({channel: 'lyricflow:media:v1', event: {type: 'removed'}}, '*');
    }
  }
  const observer = new MutationObserver(() => {
    if (!pending) { pending = true; setTimeout(discover, 250); }
  });
  observer.observe(document, {childList: true, subtree: true});
  // 1 Hz checkpoints, immediate transport events; overlay animates independently.
  setInterval(() => { discover(); emit(); }, 1000);
  addEventListener('yt-navigate-finish', () => { discover(); emit('track_changed'); });
  addEventListener('popstate', () => { discover(); emit(); });
})();
