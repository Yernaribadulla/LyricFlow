export interface Word {time: number; text: string}
export interface Line {time: number; end?: number|null; text: string; words: Word[]}
export interface Lyrics {mode: 'synced'|'plain'|'unavailable'|'instrumental'; lines: Line[]; plain: string; provider: string; metadata?: Record<string,string>}
export interface Track {title: string; artist: string; album: string; duration: number; media_id: string}
export interface Settings {
  language: 'ru'|'en';
  auto_karaoke: boolean; backing_vocals: 'subtle'|'normal'|'hide'; show_lyrics_status: boolean; show_intro: boolean; show_music_gaps: boolean;
  compare_sources: boolean; compare_catalogs: boolean; duration_filter: boolean; duration_tolerance_seconds: number;
  mode: 'cinematic'|'minimal'|'karaoke'|'compact'; font_family: string; font_size: number; font_weight: number;
  color: string; inactive_color: string; outline: number; shadow: number; glow: number; line_spacing: number;
  max_width: number; alignment: 'left'|'center'|'right'; animation_ms: number; intensity: number;
  offset_ms: number; latency_ms: number; auto_detection: boolean; auto_hide: boolean; hide_on_pause: boolean;
  selected_source: string|null; width: number; height: number; position_x: number; position_y: number;
  start_with_windows: boolean; minimize_to_tray: boolean; launch_overlay: boolean; lan_binding: boolean;
  fx_enabled: boolean; fx_pulse: boolean; fx_glow: boolean; fx_waves: boolean; fx_particles: boolean;
  fx_intensity: number; fx_sensitivity: number; fx_color: string;
  fx_halo: boolean; fx_spark_rays: boolean;
}
export interface AudioFrame {type: 'audio'; available: boolean; status: 'disabled'|'waiting'|'waiting_tab'|'starting'|'capturing'|'unavailable'|'error'|'stalled'; device: string; level: number; bass: number; beat: number}
export interface State {track: Track|null; track_identity: string; source_id: string|null; position: number; playing: boolean; rate: number; lyrics: Lyrics; lyrics_revision: number; settings: Settings; status: string; source_agreement?: number; source_note?: string}
export interface StateEvent {type: string; revision: number; server_time: number; state: State}
