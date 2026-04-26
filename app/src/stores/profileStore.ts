import { create } from "zustand";
import type { Profile, Track, Playlist, CustomGame } from "@/ipc/types";

interface ProfileState {
  liked: Track[];
  playlists: Playlist[];
  history: Track[];
  customGames: CustomGame[];
  profile: Profile;
  profileLoaded: boolean;
  setLiked: (liked: Track[]) => void;
  setPlaylists: (playlists: Playlist[]) => void;
  setHistory: (history: Track[]) => void;
  setCustomGames: (customGames: CustomGame[]) => void;
  setProfile: (profile: Profile) => void;
}

const emptyProfile: Profile = { artists: {}, tags: {}, tracks_played: 0, last_updated: 0 };

export const useProfileStore = create<ProfileState>((set) => ({
  liked: [],
  playlists: [],
  history: [],
  customGames: [],
  profile: emptyProfile,
  profileLoaded: false,
  setLiked: (liked) => set({ liked }),
  setPlaylists: (playlists) => set({ playlists }),
  setHistory: (history) => set({ history }),
  setCustomGames: (customGames) => set({ customGames }),
  setProfile: (profile) => set({ profile, profileLoaded: true }),
}));
