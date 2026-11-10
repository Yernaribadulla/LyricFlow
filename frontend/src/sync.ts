export function activeLine(times: number[], position: number): number {
  let low = 0, high = times.length;
  while (low < high) {const mid = (low + high) >>> 1; if (times[mid] <= position) low = mid + 1; else high = mid;}
  return low - 1;
}

/** Client monotonic clock. Small corrections settle in 250 ms; seeks snap immediately. */
export class SyncClock {
  private anchor = 0; private position = 0; private playing = false; private rate = 1;
  private correction = 0; private duration = 0;
  value(now = performance.now()): number {
    const elapsed = Math.max(0, (now - this.anchor) / 1000);
    const value = this.position + (this.playing ? elapsed * this.rate : 0) + this.correction * Math.min(1, elapsed / .25);
    return Math.max(0, this.duration ? Math.min(this.duration, value) : value);
  }
  update(position: number, playing: boolean, rate: number, snap = false, duration = 0, now = performance.now()) {
    const predicted = this.value(now), error = position - predicted;
    const hard = snap || !playing || playing !== this.playing || rate !== this.rate || Math.abs(error) > .15;
    this.position = hard ? position : predicted;
    this.correction = hard ? 0 : error;
    this.anchor = now; this.playing = playing; this.rate = rate; this.duration = duration;
  }
}
