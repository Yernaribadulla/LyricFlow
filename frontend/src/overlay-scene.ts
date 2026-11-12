import type {Line, Settings, State} from './types';
import {t} from './i18n';

export function effectiveMode(settings: Settings, lines: Line[]): Settings['mode'] {
  return settings.auto_karaoke && lines.some(line => line.words.length > 0) ? 'karaoke' : settings.mode;
}

export function instrumental(text: string): boolean {
  return /^(?:[♪♫]+|[\[(]?(?:instrumental|interlude|intro|outro|инструментал|проигрыш)[\])]?)$/i.test(text.trim());
}

export function overlayScene(state: State, position: number, index: number, first: Line|null = state.lyrics.lines.find(item => item.text.trim() && !instrumental(item.text)) ?? null): {kind:'lyric'|'notice'|'empty'; text:string} {
  const s = state.settings;
  const notice = (text: string) => ({kind:'notice' as const, text:t(text,s.language || 'ru')});
  const empty = {kind:'empty' as const, text:''};
  if (!state.source_id || !state.track?.title) return empty;
  if (state.track.duration > 0 && position >= state.track.duration) return empty;
  if (state.lyrics.mode === 'synced') {
    const line = state.lyrics.lines[index];
    if (first && position < first.time) return s.show_intro ? notice("music's coming...") : empty;
    if (!line?.text.trim() || instrumental(line.text) || (line.end != null && position >= line.end)) {
      return s.show_music_gaps ? notice('♫') : empty;
    }
    return {kind:'lyric',text:''};
  }
  if (state.lyrics.mode === 'instrumental') return s.show_music_gaps ? notice('♫') : empty;
  if (!s.show_lyrics_status) return empty;
  if (state.status === 'Searching lyrics') return notice('Ищем текст…');
  if (state.status.includes('service unavailable')) return notice('Текст временно недоступен');
  if (state.lyrics.mode === 'plain') return notice('Текст без синхронизации');
  return notice('Текст песни не найден');
}

/** Keep parentheses and their original timing; spans can cross timed word boundaries. */
export function vocalParts(text: string, initialDepth = 0): {parts:{text:string;backing:boolean}[]; depth:number} {
  let depth = initialDepth;
  const parts: {text:string;backing:boolean}[] = [];
  for (const char of text) {
    if (char === '(') depth++;
    const backing = depth > 0;
    const previous = parts[parts.length-1];
    if (previous && previous.backing === backing) previous.text += char;
    else parts.push({text:char,backing});
    if (char === ')') depth = Math.max(0,depth-1);
  }
  return {parts,depth};
}
