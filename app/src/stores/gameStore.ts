import { create } from "zustand";
import type { VibeTier } from "@/ipc/types";

interface GameState {
  detectedGame: { name: string; genre: string } | null;
  currentVibe: VibeTier;
  energyLevel: number;
  duckLevel: number;
  vibeLock: VibeTier | null;
  setGame: (g: { name: string; genre: string } | null) => void;
  setVibe: (tier: VibeTier, energy: number, locked: boolean) => void;
  setEnergy: (level: number) => void;
  setDuck: (scalar: number) => void;
  setLock: (tier: VibeTier | null) => void;
}

export const useGameStore = create<GameState>((set) => ({
  detectedGame: null,
  currentVibe: "mid",
  energyLevel: 0.3,
  duckLevel: 1.0,
  vibeLock: null,
  setGame: (detectedGame) => set({ detectedGame }),
  setVibe: (currentVibe, energyLevel, locked) =>
    set({ currentVibe, energyLevel, vibeLock: locked ? currentVibe : null }),
  setEnergy: (energyLevel) => set({ energyLevel }),
  setDuck: (duckLevel) => set({ duckLevel }),
  setLock: (vibeLock) => set({ vibeLock }),
}));
