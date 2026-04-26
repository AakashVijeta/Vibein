import { create } from "zustand";
import type { Track } from "@/ipc/types";

interface PlayerData {
  isPlaying: boolean;
  currentTrack: Track | null;
  thumbnail: string;
  position: number;
  durationMs: number;
  volume: number;
  shuffle: boolean;
  repeat: "off" | "all" | "one";
}

interface PlayerState extends PlayerData {
  set: (patch: Partial<PlayerData>) => void;
}

export const usePlayerStore = create<PlayerState>((set) => ({
  isPlaying: false,
  currentTrack: null,
  thumbnail: "",
  position: 0,
  durationMs: 0,
  volume: 80,
  shuffle: false,
  repeat: "off",
  set: (patch) => set(patch),
}));
