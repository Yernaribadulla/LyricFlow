import {describe, expect, it} from 'vitest';
import {lyricsPresentation} from './lyrics-status';
import type {State} from './types';

const detected: Pick<State, 'source_id'|'track'|'lyrics'|'status'> = {
  source_id: 'test-tab',
  track: {title: 'Пятый нэп', artist: 'BAKR', duration: 157, media_id: 'test', album: ''},
  lyrics: {mode: 'plain', plain: 'Original fixture', lines: [], provider: 'LRCLIB'},
  status: 'Plain lyrics — no timestamps'
};

describe('lyrics availability in preview', () => {
  it('explains plain lyrics for a detected track and offers to read them', () => {
    const result = lyricsPresentation(detected);
    expect(result.title).toBe('Текст найден, но без таймкодов');
    expect(result.hidden).toBe(false);
    expect(result.action).toBe('text');
    expect(result.description).not.toContain('Включите');
  });
  it('distinguishes a disconnected source from missing lyrics', () => {
    expect(lyricsPresentation({...detected, source_id: null}).title).toBe('Включите свою музыку');
    const missing = lyricsPresentation({...detected, lyrics: {...detected.lyrics, mode:'unavailable'}, status:'No confident match'});
    expect(missing.title).toBe('Синхронизированный текст не найден');
    expect(missing.action).toBe('search');
  });
  it('distinguishes loading, provider failure, and synchronized lyrics', () => {
    expect(lyricsPresentation({...detected, status:'Searching lyrics'}).action).toBe(null);
    expect(lyricsPresentation({...detected, lyrics:{...detected.lyrics,mode:'unavailable'},status:'Lyrics service unavailable — retry with manual search'}).title).toBe('Сервис текстов недоступен');
    expect(lyricsPresentation({...detected, lyrics:{...detected.lyrics,mode:'synced'}}).hidden).toBe(true);
  });
});
