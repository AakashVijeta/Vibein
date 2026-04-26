// Events pushed from Python → renderer
export type ServerEvent =
  | { event: "game_change"; name: string; genre: string }
  | { event: "game_stop" }
  | { event: "duck"; scalar?: number }
  | { event: "restore"; volume: number }
  | { event: "auto_pause" }
  | { event: "playing_state"; is_playing: boolean }
  | { event: "track_change"; title: string; artist: string; tag: string; queue_index: number; duration_ms: number; thumbnail: string }
  | { event: "position"; position: number; duration: number }
  | { event: "queue_update"; queue: Track[] }
  | { event: "shuffle_state"; enabled: boolean }
  | { event: "repeat_state"; mode: "off" | "all" | "one" }
  | { event: "recommendations"; tracks: RecTrack[]; is_fallback: boolean }
  | { event: "search_results"; results: SearchResult[]; query: string }
  | { event: "vibe_changed"; tier: VibeTier; energy: number; locked: boolean }
  | { event: "energy_update"; level: number }
  | { event: "volume"; value: number }
  | { event: "mood_set"; mood: string }; // v1 legacy — removed when Task 13 rewrites python/main.py

// Commands renderer → Python (forwarded via Electron main stdin)
export type ClientCommand =
  | { cmd: "set_vibe_lock"; tier: VibeTier | null }
  | { cmd: "next_track" }
  | { cmd: "prev_track" }
  | { cmd: "play_index"; index: number }
  | { cmd: "play_pause" }
  | { cmd: "seek"; position: number }
  | { cmd: "set_volume"; volume: number }
  | { cmd: "toggle_shuffle" }
  | { cmd: "set_repeat"; mode: "off" | "all" | "one" }
  | { cmd: "search"; query: string }
  | { cmd: "add_to_queue"; title: string; artist: string; tag: string; play: boolean }
  | { cmd: "play_playlist"; tracks: Track[] }
  | { cmd: "reorder_queue"; from: number; to: number }
  | { cmd: "add_custom_game"; exe: string; name: string; genre: string }
  | { cmd: "get_recommendations"; profile: Profile; history_titles: string[] }
  | { cmd: "get_state" };

export type VibeTier = "low" | "mid" | "high";

export interface Track { title: string; artist: string; tag: string; }

export interface RecTrack extends Track { score: number; reason: string; }

export interface SearchResult { title: string; artist: string; thumb: string; url: string; }

export interface Profile {
  artists: Record<string, { count: number; last_played: number }>;
  tags: Record<string, number>;
  tracks_played: number;
  last_updated: number;
}

export interface Playlist { id: string; name: string; tracks: Track[]; }

export interface CustomGame { exe: string; name: string; genre: string; }

export interface Settings {
  volume: number;
  vibe_lock: VibeTier | null;
  shuffle: boolean;
  repeat: "off" | "all" | "one";
}

// The shape of window.vibin exposed by preload
export interface VibinBridge {
  send: (cmd: ClientCommand) => void;
  onEvent: (listener: (e: ServerEvent) => void) => () => void;
  windowControl: (action: "minimize" | "maximize" | "close") => void;
  loadPersisted: <T>(key: "liked" | "playlists" | "history" | "custom-games" | "profile") => Promise<T>;
  savePersisted: <T>(key: "liked" | "playlists" | "history" | "custom-games" | "profile", value: T) => void;
}

declare global {
  interface Window { vibin: VibinBridge; }
}
