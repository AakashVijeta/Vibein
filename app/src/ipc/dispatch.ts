import type { ServerEvent } from "./types";
import {
  usePlayerStore, useQueueStore, useGameStore,
  useUiStore, useConnectionStore,
} from "@/stores";

export function handleEvent(e: ServerEvent): void {
  switch (e.event) {
    case "game_change":
      useGameStore.getState().setGame({ name: e.name, genre: e.genre });
      return;

    case "game_stop":
      useGameStore.getState().setGame(null);
      return;

    case "duck":
      useGameStore.getState().setDuck(e.scalar ?? 0.3);
      return;

    case "restore":
      useGameStore.getState().setDuck(1.0);
      return;

    case "auto_pause":
      usePlayerStore.getState().set({ isPlaying: false });
      return;

    case "playing_state":
      usePlayerStore.getState().set({ isPlaying: e.is_playing });
      return;

    case "track_change":
      usePlayerStore.getState().set({
        currentTrack: { title: e.title, artist: e.artist, tag: e.tag },
        thumbnail: e.thumbnail,
        durationMs: e.duration_ms,
      });
      useQueueStore.getState().setIndex(e.queue_index);
      useConnectionStore.getState().setReady(true);
      return;

    case "position":
      usePlayerStore.getState().set({ position: e.position, durationMs: e.duration });
      return;

    case "queue_update":
      useQueueStore.getState().setQueue(e.queue);
      useConnectionStore.getState().setReady(true);
      return;

    case "shuffle_state":
      usePlayerStore.getState().set({ shuffle: e.enabled });
      return;

    case "repeat_state":
      usePlayerStore.getState().set({ repeat: e.mode });
      return;

    case "search_results":
      useUiStore.getState().setSearch(e.query, e.results);
      useUiStore.getState().setSearching(false);
      return;

    case "vibe_changed":
      useGameStore.getState().setVibe(e.tier, e.energy, e.locked);
      return;

    case "energy_update":
      useGameStore.getState().setEnergy(e.level);
      return;

    case "volume":
      usePlayerStore.getState().set({ volume: e.value });
      return;

    case "recommendations":
      // Handled inline by HomePage — not a global store concern.
      return;

    case "mood_set":
      // v1 legacy event — ignored in v2, removed when Task 13 rewrites python/main.py
      return;

    default: {
      const _exhaustive: never = e;
      return _exhaustive;
    }
  }
}
