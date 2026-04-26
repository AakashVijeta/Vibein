import { create } from "zustand";
import type { Track } from "@/ipc/types";

interface QueueState {
  tracks: Track[];
  currentIndex: number;
  setQueue: (tracks: Track[]) => void;
  setIndex: (i: number) => void;
}

export const useQueueStore = create<QueueState>((set) => ({
  tracks: [],
  currentIndex: 0,
  setQueue: (tracks) => set({ tracks }),
  setIndex: (currentIndex) => set({ currentIndex }),
}));
