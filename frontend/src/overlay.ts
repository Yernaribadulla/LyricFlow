import {connect} from './socket';
import {activeLine, SyncClock} from './sync';
import {BeatEffects} from './effects';
import {effectiveMode, instrumental, overlayScene, vocalParts} from './overlay-scene';
import type {Line, Settings, State} from './types';
import {t} from './i18n';

export function mountOverlay(root: HTMLElement, token: string) {
  document.body.className = 'overlay-page';
  const personal = new URLSearchParams(location.search).get('personal') === '1';
  if (personal) document.body.classList.add('personal-overlay');
  const idle = document.createElement('aside'); idle.className='personal-idle';
  const idleTitle = document.createElement('strong'), idleHint = document.createElement('small');
  idleHint.textContent='Кнопки под текстом появятся при наведении. Потяните «Размер», чтобы увеличить или уменьшить окно и текст.';
  idle.append(idleTitle,idleHint); if (personal) root.append(idle);
  if (new URLSearchParams(location.search).get('chroma') === '1') {
    document.body.classList.add('chroma');
    document.documentElement.classList.add('chroma');
  }
  const stage = document.createElement('div'); stage.className = 'lyric-stage'; root.append(stage);
  const notice = document.createElement('div'); notice.className = 'overlay-notice'; notice.hidden = true; stage.append(notice);
  const effects = new BeatEffects(root, stage);
  let closeAudio: (() => void)|null = null;
  const slots = [-1, 0, 1].map(offset => {
    const element = document.createElement('div'); element.className = `lyric-line ${offset === 0 ? 'current' : 'inactive'}`;
    stage.append(element); return element;
  });
  let state: State|null = null, settings: Settings, index = -99, version = -1, lines: Line[] = [], times: number[] = [];
  let connected = false, lastEvent = 0, wordIndex = -1, lastSettings = '', wordTimes: number[] = [];
  const clock = new SyncClock(), reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let mode: Settings['mode'] = 'cinematic', sceneKey = '';
  let firstVocal: Line|null = null, effectSettings: Settings, lastFrame = -Infinity;
  const personalScale = () => Math.max(.5, Math.min(2.5, innerWidth / 960));
  const personalFont = (s: Settings) => Math.min(36, s.font_size) * personalScale();
  function updateEffectSettings(s: Settings) {
    effectSettings=personal ? {...s,position_x:50,position_y:60,font_size:personalFont(s),fx_intensity:s.fx_intensity*.65} : s;
  }
  function applySettings(s: Settings) {
    const key = JSON.stringify(s); if (key === lastSettings) return; lastSettings = key;
    updateEffectSettings(s);
    document.documentElement.lang=s.language || 'ru';
    idleHint.textContent=t('Кнопки под текстом появятся при наведении. Потяните «Размер», чтобы увеличить или уменьшить окно и текст.',s.language || 'ru');
    stage.style.fontFamily = s.font_family;
    stage.style.fontSize = `${personal ? personalFont(s) : s.mode === 'compact' ? Math.min(36, s.font_size) : s.font_size}px`;
    stage.style.fontWeight = String(s.font_weight);
    stage.style.width = `min(${s.max_width}px, 92vw)`;
    stage.style.left = `${personal ? 50 : s.position_x}%`; stage.style.top = `${personal ? 60 : s.position_y}%`;
    stage.style.textAlign = s.alignment; stage.style.lineHeight = String(s.line_spacing);
    stage.style.setProperty('--active', s.color); stage.style.setProperty('--inactive', s.inactive_color);
    stage.style.setProperty('--outline', `${s.outline}px`);
    stage.style.textShadow = `0 3px ${s.shadow}px #000, 0 0 ${s.glow}px ${s.color}55`;
    stage.dataset.mode = s.mode; index = -99;
    stage.dataset.backing = s.backing_vocals;
  }
  if (personal) addEventListener('resize', () => {if (settings) {stage.style.fontSize=`${personalFont(settings)}px`;updateEffectSettings(settings);}});
  connect('overlay', token, (event, latency) => {
    state = event.state; settings = state.settings; connected = true; lastEvent = performance.now();
    const snap = ['state', 'track_changed', 'source_changed', 'playback_seeked'].includes(event.type);
    clock.update(state.position + (state.playing ? latency * state.rate : 0), state.playing, state.rate, snap, state.track?.duration || 0);
    if (state.lyrics_revision !== version || event.type === 'state') {
      version = state.lyrics_revision; lines = state.lyrics.lines; times = lines.map(line => line.time); index = -99;
      firstVocal=lines.find(line=>line.text.trim() && !instrumental(line.text)) ?? null;
    }
    applySettings(settings);
    const currentMode=effectiveMode(settings,lines);
    if(mode!==currentMode) {mode=currentMode;index=-99;}
    stage.dataset.mode=mode;
    if (settings.fx_enabled && !closeAudio) closeAudio = connect('audio', token, () => {}, status => {if(status !== 'connected') effects.reset();}, frame => effects.receive(frame));
    if (!settings.fx_enabled && closeAudio) {closeAudio(); closeAudio=null;effects.reset();}
  }, status => {connected = status === 'connected'; if (!connected) stage.style.opacity = '0';});
  function setText(element: HTMLElement, line: Line|undefined, karaoke: boolean) {
    element.replaceChildren();
    if (!line) return;
    const lead = document.createElement('div'); lead.className='lead-vocal';
    const backing = document.createElement('div'); backing.className='backing-line';
    let depth = 0;
    const appendVocal = (text: string, timingIndex?: number) => {
      const result = vocalParts(text, depth); depth = result.depth;
      for (const part of result.parts) {
        const target = part.backing ? backing : lead;
        if (part.backing && backing.textContent?.endsWith(')') && part.text.startsWith('(')) backing.append(' ');
        const span = document.createElement('span'); span.textContent=part.text;
        if (part.backing) span.classList.add('backing-vocal');
        if (timingIndex !== undefined && part.text.trim()) {span.classList.add('word');span.dataset.wordIndex=String(timingIndex);}
        target.append(span);
      }
    };
    if (karaoke && line.words.length) {
      // Preserve prefix text before the first timed word, if present.
      const joined = line.words.map(word => word.text).join('').trim();
      if (line.text.endsWith(joined)) appendVocal(line.text.slice(0, line.text.length - joined.length));
      line.words.forEach((word,i) => appendVocal(word.text,i));
    } else appendVocal(line.text);
    if (lead.textContent?.trim()) element.append(lead);
    if (backing.textContent?.trim()) element.append(backing);
  }
  function frame(now: number) {
    requestAnimationFrame(frame);
    if (now-lastFrame<1000/60-1) return;
    lastFrame=now;
    const stale = !!state?.playing && performance.now() - lastEvent > 12000;
    if (personal) {
      const title = !connected ? 'LyricFlow · подключение к серверу…'
        : !state?.source_id ? 'LyricFlow · ожидание музыки'
        : stale ? 'LyricFlow · ждём данные музыкальной вкладки'
        : !state.playing ? 'LyricFlow · на паузе'
        : state.track?.duration && clock.value() >= state.track.duration ? 'LyricFlow · песня завершилась' : '';
      idleTitle.textContent=t(title,settings?.language || 'ru'); idle.classList.toggle('visible',!!title);
    }
    if (!state || !settings) return;
    const position = clock.value() + (settings.offset_ms + settings.latency_ms) / 1000;
    const next = activeLine(times, position);
    const scene = overlayScene(state,position,next,firstVocal);
    const nextSceneKey = scene.kind + ':' + scene.text;
    if (sceneKey !== nextSceneKey) {
      sceneKey=nextSceneKey;notice.textContent=scene.text;notice.hidden=scene.kind!=='notice';
      stage.classList.toggle('is-notice',scene.kind==='notice');
      notice.setAttribute('aria-label',scene.text==='♫'?t('Музыкальный проигрыш',settings.language || 'ru'):scene.text);
      notice.classList.toggle('music-symbol',scene.text==='♫');
    }
    const hidden = !connected || stale || (settings.hide_on_pause && !state.playing) ||
      scene.kind === 'empty';
    const opacity = hidden ? '0' : '1'; if (stage.style.opacity !== opacity) stage.style.opacity = opacity;
    effects.render(effectSettings, !hidden && state.playing, reduced.matches,now);
    if (next !== index) {
      const prior = index; index = next; wordIndex = -1;
      wordTimes = lines[index]?.words.map(word => word.time) || [];
      slots.forEach((element, i) => {
        const line = lines[index + i - 1]; setText(element, line, i === 1 && mode === 'karaoke');
        element.getAnimations().forEach(animation => animation.cancel());
        if (!reduced.matches && settings.animation_ms && connected) {
          const direction = index < prior ? -1 : 1;
          const motion = settings.intensity * (personal ? .3 : 1);
          // Keep each slot visible when replacing its text; opacity resets cause a blink on every line.
          element.animate([
            {transform: `translateY(${direction * 28 * motion}px) scale(${i === 1 && !personal ? 1 - .05 * motion : 1})`},
            {transform: 'translateY(0) scale(1)'}
          ], {duration: personal ? Math.max(550,settings.animation_ms) : settings.animation_ms, easing: 'cubic-bezier(.22,.61,.36,1)'});
        }
      });
    }
    if (mode === 'karaoke' && lines[index]?.words.length) {
      const active = activeLine(wordTimes, position);
      if (active !== wordIndex) {wordIndex = active; slots[1].querySelectorAll<HTMLElement>('.word').forEach(el => el.classList.toggle('sung', Number(el.dataset.wordIndex) <= active));}
    }
  }
  requestAnimationFrame(frame);
}
