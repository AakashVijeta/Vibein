import { create } from "zustand";

interface ConnectionState {
  backendReady: boolean;
  setReady: (r: boolean) => void;
}

export const useConnectionStore = create<ConnectionState>((set) => ({
  backendReady: false,
  setReady: (backendReady) => set({ backendReady }),
}));
