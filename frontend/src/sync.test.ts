import {describe, expect, it} from 'vitest';
import {activeLine, SyncClock} from './sync';

describe('monotonic playback clock', () => {
  it('plays, pauses, seeks both ways and changes rate', () => {
    const c = new SyncClock(); c.update(10, true, 1, true, 100, 0);
    expect(c.value(1000)).toBe(11);
    c.update(11, false, 1, false, 100, 1000); expect(c.value(5000)).toBe(11);
    c.update(50, true, 2, true, 100, 5000); expect(c.value(6000)).toBe(52);
    c.update(2, true, .5, true, 100, 6000); expect(c.value(7000)).toBe(2.5);
  });
  it('corrects small drift smoothly within the 150 ms target', () => {
    const c = new SyncClock(); c.update(0, true, 1, true, 0, 0);
    c.update(1.1, true, 1, false, 0, 1000);
    expect(c.value(1000)).toBe(1);
    expect(c.value(1250)).toBeCloseTo(1.35);
    let maxError = 0;
    for (let ms=2000; ms<600000; ms+=1000) {
      const jitter = Math.sin(ms) * .035;
      c.update(ms/1000+jitter,true,1,false,0,ms);
      for (let frame=0;frame<1000;frame+=16.667) maxError=Math.max(maxError,Math.abs(c.value(ms+frame)-(ms+frame)/1000));
    }
    expect(maxError).toBeLessThan(.15);
  });
  it('selects line at boundary and handles offsets, empty and reverse seeks', () => {
    expect(activeLine([],2)).toBe(-1); expect(activeLine([1,2,3],0)).toBe(-1);
    expect(activeLine([1,2,3],2)).toBe(1); expect(activeLine([1,2,3],1.9+.1)).toBe(1);
    expect(activeLine([1,2,3],1.5)).toBe(0);
  });
});
