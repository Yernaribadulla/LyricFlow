import {connect} from './socket';
import {activeLine, SyncClock} from './sync';
import {BeatEffects} from './effects';
import type {Line, Settings, State} from './types';

export function mountOverlay(root: HTMLElement, token: string) {
  document.body.className = 'overlay-page';
  if (new URLSearchParams(location.search).get('chroma') === '1') document.body.classList.add('chroma');
  const stage = document.createElement('div'); stage.className = 'lyric-stage'; root.append(stage);
  const effects = new BeatEffects(root, stage);
  let closeAudio: (() => void)|null = null;
  const slots = [-1, 0, 1].map(offset => {
    const element = document.createElement('div'); element.className = `lyric-line ${offset === 0 ? 'current' : 'inactive'}`;
    stage.append(element); return element;
  });
  let state: State|null = null, settings: Settings, index = -99, version = -1, lines: Line[] = [], times: number[] = [];
  let connected = false, lastEvent = 0, wordIndex = -1, lastSettings = '', wordTimes: number[] = [];
  const clock = new SyncClock(), reduced = matchMedia('(prefers-reduced-motion: reduce)');
  function applySettings(s: Settings) {
    const key = JSON.stringify(s); if (key === lastSettings) return; lastSettings = key;
    stage.style.fontFamily = s.font_family;
    stage.style.fontSize = `${s.mode === 'compact' ? Math.min(36, s.font_size) : s.font_size}px`;
    stage.style.fontWeight = String(s.font_weight);
    stage.style.width = `min(${s.max_width}px, 92vw)`;
    stage.style.left = `${s.position_x}%`; stage.style.top = `${s.position_y}%`;
    stage.style.textAlign = s.alignment; stage.style.lineHeight = String(s.line_spacing);
    stage.style.setProperty('--active', s.color); stage.style.setProperty('--inactive', s.inactive_color);
    stage.style.setProperty('--outline', `${s.outline}px`);
    stage.style.textShadow = `0 3px ${s.shadow}px #000, 0 0 ${s.glow}px ${s.color}55`;
    stage.dataset.mode = s.mode; index = -99;
  }
  connect('overlay', token, (event, latency) => {
    state = event.state; settings = state.settings; connected = true; lastEvent = performance.now();
    const snap = ['state', 'track_changed', 'source_changed', 'playback_seeked'].includes(event.type);
    clock.update(state.position + (state.playing ? latency * state.rate : 0), state.playing, state.rate, snap, state.track?.duration || 0);
    if (state.lyrics_revision !== version || event.type === 'state') {
      version = state.lyrics_revision; lines = state.lyrics.lines; times = lines.map(line => line.time); index = -99;
    }
    applySettings(settings);
    if (settings.fx_enabled && !closeAudio) closeAudio = connect('audio', token, () => {}, status => {if(status !== 'connected') effects.reset();}, frame => effects.receive(frame));
    if (!settings.fx_enabled && closeAudio) {closeAudio(); closeAudio=null;effects.reset();}
  }, status => {connected = status === 'connected'; if (!connected) stage.style.opacity = '0';});
  function setText(element: HTMLElement, line: Line|undefined, karaoke: boolean) {
    element.replaceChildren();
    if (!line) return;
    if (karaoke && line.words.length) {
      // Preserve prefix text before the first timed word, if present.
      const joined = line.words.map(word => word.text).join('').trim();
      if (line.text.endsWith(joined)) element.append(document.createTextNode(line.text.slice(0, line.text.length - joined.length)));
      for (const word of line.words) {const span = document.createElement('span'); span.textContent = word.text; span.className = 'word'; element.append(span);}
    } else element.textContent = line.text;
  }
  function frame() {
    requestAnimationFrame(frame);
    if (!state || !settings) return;
    const position = clock.value() + (settings.offset_ms + settings.latency_ms) / 1000;
    const next = activeLine(times, position);
    const stale = state.playing && performance.now() - lastEvent > 12000;
    const hidden = !connected || stale || (settings.hide_on_pause && !state.playing) ||
      (settings.auto_hide && (state.lyrics.mode !== 'synced' || next < 0 || !lines[next]?.text));
    const opacity = hidden ? '0' : '1'; if (stage.style.opacity !== opacity) stage.style.opacity = opacity;
    effects.render(settings, !hidden && state.playing, reduced.matches);
    if (next !== index) {
      const prior = index; index = next; wordIndex = -1;
      wordTimes = lines[index]?.words.map(word => word.time) || [];
      slots.forEach((element, i) => {
        const line = lines[index + i - 1]; setText(element, line, i === 1 && settings.mode === 'karaoke');
        element.getAnimations().forEach(animation => animation.cancel());
        if (!reduced.matches && settings.animation_ms && connected) {
          const direction = index < prior ? -1 : 1;
          element.animate([
            {transform: `translateY(${direction * 28 * settings.intensity}px) scale(${i === 1 ? 1 - .05 * settings.intensity : 1})`, opacity: 0},
            {transform: 'translateY(0) scale(1)', opacity: i === 1 ? 1 : .45}
          ], {duration: settings.animation_ms, easing: 'cubic-bezier(.2,.75,.25,1)'});
        }
      });
      if (state.lyrics.mode !== 'synced' && !settings.auto_hide) {
        slots[1].textContent = state.lyrics.mode === 'plain' ? 'Текст без синхронизации — см. панель' : state.status;
      }
    }
    if (settings.mode === 'karaoke' && lines[index]?.words.length) {
      const active = activeLine(wordTimes, position);
      if (active !== wordIndex) {wordIndex = active; slots[1].querySelectorAll('.word').forEach((el, i) => el.classList.toggle('sung', i <= active));}
    }
  }
  requestAnimationFrame(frame);
}
