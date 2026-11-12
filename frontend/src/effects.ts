import type {AudioFrame, Settings} from './types';

interface Particle {x: number; y: number; vx: number; vy: number; age: number; life: number; radius: number}
interface Ring {age: number; energy: number}

/** Audio-driven decoration. No audio, persistent timers, or lyric timing changes. */
export class BeatEffects {
  readonly canvas = document.createElement('canvas');
  private context: CanvasRenderingContext2D;
  private audio: AudioFrame|null = null;
  private received = -Infinity;
  private seenBeat: number|null = null;
  private pendingBeat = false;
  private impulse = 0;
  private smoothImpulse = 0;
  private smoothEnergy = 0;
  private lastTime = 0;
  private lastDraw = -Infinity;
  private particles: Particle[] = [];
  private rings: Ring[] = [];
  private width = 0; private height = 0;
  private active = false;
  private baseShadow = '';
  private lastShadow = '';
  private edgeX!: CanvasGradient;
  private edgeY!: CanvasGradient;

  constructor(root: HTMLElement, private stage: HTMLElement) {
    this.canvas.className = 'beat-canvas';
    this.canvas.setAttribute('aria-hidden','true');
    root.prepend(this.canvas);
    this.context = this.canvas.getContext('2d')!;
    const resize = () => {
      this.width = Math.max(1,innerWidth); this.height = Math.max(1,innerHeight);
      // Decorations have their own pixel budget; lyric text stays at native resolution.
      const density = Math.min(devicePixelRatio || 1, 1, Math.sqrt(1280*720/(this.width*this.height)));
      this.canvas.width = Math.round(this.width * density);
      this.canvas.height = Math.round(this.height * density);
      this.context.setTransform(density,0,0,density,0,0);
      const edgeFade = (length: number, vertical: boolean) => {
        const gradient = this.context.createLinearGradient(0,0,vertical ? 0 : length,vertical ? length : 0);
        const margin = Math.min(64,length*.25) / length;
        const clearEdge = Math.min(2,length*.02) / length;
        for (const [position,color] of [[0,'#fff0'],[clearEdge,'#fff0'],[margin,'#fff'],[1-margin,'#fff'],[1-clearEdge,'#fff0'],[1,'#fff0']] as const) gradient.addColorStop(position,color);
        return gradient;
      };
      this.edgeX=edgeFade(this.width,false);this.edgeY=edgeFade(this.height,true);
    };
    addEventListener('resize', resize); resize();
  }

  receive(frame: AudioFrame) {
    if (this.seenBeat !== null && frame.beat > this.seenBeat && frame.available) this.pendingBeat = true;
    this.seenBeat = frame.beat;
    this.audio = frame; this.received = performance.now();
  }

  reset() {this.received = -Infinity; this.pendingBeat = false;}

  render(settings: Settings, visible: boolean, reducedMotion: boolean, now = performance.now()) {
    const audible = (this.audio?.level || 0) > .004 || this.impulse > .005 || this.particles.length > 0;
    const enabled = settings.fx_enabled && visible && audible && !reducedMotion && this.audio?.available && now - this.received < 400;
    this.baseShadow = `0 3px ${settings.shadow}px #000, 0 0 ${settings.glow}px ${settings.color}55`;
    if (!enabled) {
      if (this.active) {
        this.context.clearRect(0,0,this.width,this.height);
        this.stage.style.transform = 'translate(-50%,-50%)'; this.stage.style.textShadow = this.baseShadow;
        this.lastShadow='';
      }
      this.active = false; this.impulse = 0; this.smoothImpulse = 0; this.smoothEnergy = 0; this.pendingBeat = false;
      this.particles.length = 0; this.rings.length = 0;
      if (this.canvas.dataset.active !== 'false') {
        this.canvas.dataset.active = 'false'; this.canvas.dataset.particles = '0';
      }
      this.lastTime=now; this.lastDraw=-Infinity;
      return;
    }
    // Skip work, not playback time: never replay missed effect frames after a stall.
    if (now-this.lastDraw < 1000/30-1) return;
    this.lastDraw=now;
    const dt = Math.min(.05, Math.max(0, (now - this.lastTime) / 1000)); this.lastTime = now;
    this.active = true;
    if (this.canvas.dataset.active!=='true') this.canvas.dataset.active = 'true';
    const force = settings.fx_intensity;
    const rawEnergy = Math.min(1, (this.audio!.bass * .8 + this.audio!.level * .2));
    this.smoothEnergy += (rawEnergy - this.smoothEnergy) * (1 - Math.exp(-dt * 10));
    const energy = this.smoothEnergy;
    const x = this.width * settings.position_x / 100, y = this.height * settings.position_y / 100;
    if (this.pendingBeat) {
      this.pendingBeat = false; this.impulse = Math.max(this.impulse, .35, rawEnergy);
      if (settings.fx_waves) this.rings.push({age:0, energy:Math.max(.3,energy)});
      if (settings.fx_particles) {
        const count = Math.round(7 + 12 * energy * force);
        for (let i=0;i<count;i++) {
          const angle = Math.random() * Math.PI * 2;
          const speed = (30 + Math.random()*100) * force;
          this.particles.push({x:x+(Math.random()-.5)*Math.min(500,this.width*.5), y:y+(Math.random()-.5)*50,
            vx:Math.cos(angle)*speed, vy:Math.sin(angle)*speed-20, age:0, life:.7+Math.random()*.7, radius:1+Math.random()*2.5});
        }
      }
    }
    this.particles = this.particles.slice(-90); this.rings = this.rings.slice(-5);
    this.impulse *= Math.exp(-dt*7);
    this.smoothImpulse += (this.impulse - this.smoothImpulse) * (1 - Math.exp(-dt * 16));
    const pulse = this.smoothImpulse;
    const scale = settings.fx_pulse ? 1 + pulse * .045 * force : 1;
    const transform = `translate(-50%,-50%) scale(${scale.toFixed(4)})`;
    if (this.stage.style.transform !== transform) this.stage.style.transform=transform;
    const shadow = settings.fx_glow
      ? `${this.baseShadow}, 0 0 ${Math.round((8+pulse*38)*force/2)*2}px ${settings.fx_color}` : this.baseShadow;
    if (this.lastShadow !== shadow) {this.stage.style.textShadow=shadow;this.lastShadow=shadow;}
    const ctx = this.context; ctx.clearRect(0,0,this.width,this.height);
    ctx.strokeStyle = settings.fx_color; ctx.fillStyle = settings.fx_color;
    const span = Math.min(settings.max_width*.55, this.width*.42);
    if (settings.fx_halo && force > 0) {
      // Fit the halo inside short personal windows instead of cropping a large circle into a rectangle.
      const room=Math.max(1,Math.min(x,this.width-x,y,this.height-y)-4);
      const radius=Math.min(room,Math.max(60,Math.min(span,240))*(1+pulse*.2));
      const halo=ctx.createRadialGradient(x,y,0,x,y,radius);
      halo.addColorStop(0,settings.fx_color+'55');halo.addColorStop(.45,settings.fx_color+'18');
      halo.addColorStop(.8,settings.fx_color+'04');halo.addColorStop(1,settings.fx_color+'00');
      ctx.globalAlpha=(.15+pulse*.6)*force;ctx.fillStyle=halo;
      ctx.beginPath();ctx.arc(x,y,radius,0,Math.PI*2);ctx.fill();ctx.fillStyle=settings.fx_color;
    }
    if (settings.fx_spark_rays && pulse > .01) {
      ctx.globalAlpha=Math.min(1,pulse*.5*force);ctx.lineWidth=1.5;
      const radius=Math.max(40,settings.font_size*.9), length=pulse*70*force;
      for(let i=0;i<12;i++) {const angle=i*Math.PI/6;
        ctx.beginPath();ctx.moveTo(x+Math.cos(angle)*radius,y+Math.sin(angle)*radius);
        ctx.lineTo(x+Math.cos(angle)*(radius+length),y+Math.sin(angle)*(radius+length));ctx.stroke();}
    }
    if (settings.fx_waves) {
      for (let layer=0;layer<2;layer++) {
        ctx.beginPath(); ctx.lineWidth = 1.2+layer*.5; ctx.globalAlpha = (.12+energy*.28)*force;
        for (let i=0;i<=60;i++) {
          const t = i/60, taper = Math.sin(t*Math.PI);
          const wave = Math.sin(t*Math.PI*6-now*.002+layer*1.5)*(4+energy*24)*force*taper;
          const px = x+(t-.5)*span*2, py = y+settings.font_size*1.1+wave+layer*9;
          if (!i) ctx.moveTo(px,py); else ctx.lineTo(px,py);
        }
        ctx.stroke();
      }
      this.rings = this.rings.filter(ring => (ring.age+=dt)<.9);
      for (const ring of this.rings) {
        ctx.globalAlpha = Math.max(0,(1-ring.age/.9)*.28*force); ctx.lineWidth=1.5;
        ctx.beginPath();ctx.ellipse(x,y,span*(.3+ring.age*.7),25+ring.age*100*ring.energy,0,0,Math.PI*2);ctx.stroke();
      }
    } else this.rings.length=0;
    if (settings.fx_particles) {
      this.particles = this.particles.filter(particle => (particle.age+=dt)<particle.life);
      for (const p of this.particles) {
        p.x+=p.vx*dt;p.y+=p.vy*dt;p.vy-=10*dt;
        ctx.globalAlpha = Math.max(0,(1-p.age/p.life)*.65*force);
        ctx.beginPath();ctx.arc(p.x,p.y,p.radius,0,Math.PI*2);ctx.fill();
      }
    } else this.particles.length=0;
    // Particles, waves and rays fade before reaching the physical window boundary.
    ctx.globalAlpha=1;ctx.save();ctx.globalCompositeOperation='destination-in';
    ctx.fillStyle=this.edgeX;ctx.fillRect(0,0,this.width,this.height);
    ctx.fillStyle=this.edgeY;ctx.fillRect(0,0,this.width,this.height);ctx.restore();
    this.canvas.dataset.particles=String(this.particles.length);
  }
}
