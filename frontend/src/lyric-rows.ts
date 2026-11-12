import type {Line, Settings} from './types';

type Visual = {rect: DOMRect; opacity: string; color: string; fontSize: number; scaleX: number; scaleY: number};
const visual = (element: HTMLElement): Visual => {
  const style = getComputedStyle(element);
  const matrix = new DOMMatrixReadOnly(style.transform === 'none' ? undefined : style.transform);
  return {rect: element.getBoundingClientRect(), opacity: style.opacity, color: style.color,
    fontSize: parseFloat(style.fontSize), scaleX: matrix.a, scaleY: matrix.d};
};

/** Keep the same lyric node as it moves from next to current to previous. */
export class LyricRows {
  private rows = new Map<number, HTMLElement>();
  private outgoing = new Set<HTMLElement>();
  private currentIndex = -1;

  constructor(private stage: HTMLElement, private setText: (element: HTMLElement, line: Line|undefined, karaoke: boolean) => void) {}

  get current() {return this.rows.get(this.currentIndex);}

  render(lines: Line[], index: number, mode: Settings['mode'], duration: number, reset = false, intensity = 1) {
    const before = new Map<HTMLElement, Visual>();
    for (const element of this.rows.values()) before.set(element, visual(element));
    // Finish interrupted transitions from their actual on-screen position, with no queue.
    for (const element of this.outgoing) element.remove();
    this.outgoing.clear();
    for (const element of this.rows.values()) element.getAnimations().forEach(animation => animation.cancel());
    if (reset) {
      for (const element of this.rows.values()) element.remove();
      this.rows.clear(); before.clear(); duration = 0;
    }
    const prior = this.currentIndex;
    this.currentIndex = index;
    const direction = index < prior ? -1 : 1;
    const wanted = mode === 'cinematic' ? [index - 1, index, index + 1] : [index];
    const nextRows = new Map<number, HTMLElement>();
    for (const key of wanted) {
      if (!lines[key]) continue;
      let element = this.rows.get(key);
      if (!element) {
        element = document.createElement('div');
        element.dataset.lineIndex = String(key);
        this.setText(element, lines[key], mode === 'karaoke');
      }
      element.className = `lyric-line ${key === index ? 'current' : 'inactive'}`;
      this.stage.append(element);
      nextRows.set(key, element);
    }
    const removed = [...this.rows].filter(([key]) => !nextRows.has(key)).map(([,element]) => element);
    for (const element of removed) element.remove();
    this.rows = nextRows;
    if (!duration) return;

    const stageRect = this.stage.getBoundingClientRect();
    // Beat scaling belongs to the parent, not to the line transition.
    const scaleX = stageRect.width / (this.stage.offsetWidth || 1) || 1;
    const scaleY = this.stage.offsetHeight ? stageRect.height / this.stage.offsetHeight : scaleX;
    const targets = new Map([...this.rows.values()].map(element => [element, visual(element)]));
    const options: KeyframeAnimationOptions = {duration, easing: 'cubic-bezier(.4,0,.2,1)'};
    for (const [element, target] of targets) {
      const old = before.get(element);
      if (!target.rect.height || !target.rect.width) continue;
      const align = getComputedStyle(element).textAlign;
      const anchor = align === 'left' ? 0 : align === 'right' ? 1 : .5;
      element.style.transformOrigin = `${anchor * 100}% 50%`;
      const dx = old ? (old.rect.x + old.rect.width * anchor - target.rect.x - target.rect.width * anchor) / scaleX : 0;
      const dy = old ? (old.rect.y + old.rect.height / 2 - target.rect.y - target.rect.height / 2) / scaleY : direction * target.rect.height / scaleY * intensity;
      const sx = old ? old.fontSize / target.fontSize * old.scaleX : 1;
      const sy = old ? old.rect.height / target.rect.height : 1;
      element.animate([
        {transform: `translate(${dx}px,${dy}px) scale(${sx},${sy})`, opacity: old?.opacity || target.opacity, color: old?.color || target.color},
        {transform: 'translate(0,0) scale(1,1)', opacity: target.opacity, color: target.color}
      ], options);
    }
    for (const element of removed) {
      const old = before.get(element);
      if (!old || !old.rect.height) continue;
      // Only the departing edge leaves the scene; the incoming current line never fades to zero.
      element.className = 'lyric-line outgoing';
      element.style.cssText = `position:absolute;pointer-events:none;left:${(old.rect.x-stageRect.x)/scaleX}px;top:${(old.rect.y-stageRect.y)/scaleY}px;width:${old.rect.width/scaleX}px;font-size:${old.fontSize * old.scaleY}px;color:${old.color};opacity:${old.opacity}`;
      this.stage.append(element); this.outgoing.add(element);
      const animation = element.animate([
        {transform: 'translateY(0)', opacity: old.opacity},
        {transform: `translateY(${-direction * old.rect.height / scaleY * intensity}px)`, opacity: 0}
      ], {...options, fill: 'forwards'});
      animation.onfinish = () => {element.remove(); this.outgoing.delete(element);};
    }
  }
}
