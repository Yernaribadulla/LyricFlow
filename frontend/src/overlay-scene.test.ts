import {describe,expect,it} from 'vitest';
import {effectiveMode,overlayScene,vocalParts} from './overlay-scene';
import type {Settings,State} from './types';

const settings = {mode:'cinematic',auto_karaoke:true,show_intro:true,show_music_gaps:true,show_lyrics_status:true} as Settings;
const state: State = {source_id:'tab',track:{title:'Own song',duration:60,artist:'Artist',album:'',media_id:''},settings,
  track_identity:'own',position:0,playing:true,rate:1,lyrics_revision:1,
  lyrics:{mode:'synced',provider:'Local file',plain:'',lines:[{time:5,text:'Own line',words:[]},{time:12,text:'',words:[]},{time:20,text:'Next line',words:[]}]},status:'Synchronized lyrics'};

describe('stream overlay scenes',()=>{
  it('distinguishes intro, explicit gap, normal line and end',()=>{
    expect(overlayScene(state,0,-1).text).toBe("Скоро начнётся вокал…");
    expect(overlayScene(state,6,0).kind).toBe('lyric');
    expect(overlayScene(state,13,1).text).toBe('♫');
    expect(overlayScene(state,61,2).kind).toBe('empty');
  });
  it('does not infer silence from an arbitrarily long LRC line',()=>{
    const long: State={...state,lyrics:{...state.lyrics,lines:[{time:0,text:'Sustained vocal',words:[]}]}};
    expect(overlayScene(long,40,0).kind).toBe('lyric');
    long.lyrics.lines=[{time:0,text:'Short vocal',words:[],end:5} as typeof state.lyrics.lines[number]];
    expect(overlayScene(long,6,0).text).toBe('♫');
  });
  it('uses independently switchable messages for plain, missing and errors',()=>{
    const missing={...state,lyrics:{...state.lyrics,mode:'unavailable' as const}};
    expect(overlayScene(missing,0,-1).text).toBe('Текст песни не найден');
    expect(overlayScene({...missing,status:'Searching lyrics',settings:{...settings,language:'en'}},0,-1).text).toBe('searching lyrics…');
    expect(overlayScene({...missing,settings:{...settings,show_lyrics_status:false}},0,-1).kind).toBe('empty');
    expect(overlayScene({...state,source_id:null},0,-1).kind).toBe('empty');
  });
  it('restores the selected mode when the next song lacks word timing',()=>{
    expect(effectiveMode(settings,[{time:0,text:'Own',words:[{time:0,text:'Own'}]}])).toBe('karaoke');
    expect(effectiveMode(settings,state.lyrics.lines)).toBe('cinematic');
    expect(effectiveMode({...settings,auto_karaoke:false},[{time:0,text:'Own',words:[{time:0,text:'Own'}]}])).toBe('cinematic');
  });
  it('preserves parentheses and their timing across word spans',()=>{
    const a=vocalParts('Main (ooh '),b=vocalParts('yeah) end',a.depth);
    expect(a.parts).toEqual([{text:'Main ',backing:false},{text:'(ooh ',backing:true}]);
    expect(b.parts).toEqual([{text:'yeah)',backing:true},{text:' end',backing:false}]);
    expect(a.parts.map(p=>p.text).join('')+b.parts.map(p=>p.text).join('')).toBe('Main (ooh yeah) end');
  });
});
