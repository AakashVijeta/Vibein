import { create } from "zustand";
import type { SearchResult } from "@/ipc/types";

type Page = "home" | "queue" | "playlists" | "settings";

interface UiState {
  activePage: Page;
  searchQuery: string;
  searchResults: SearchResult[];
  isSearching: boolean;
  setPage: (p: Page) => void;
  setSearch: (query: string, results: SearchResult[]) => void;
  setSearching: (isSearching: boolean) => void;
}

export const useUiStore = create<UiState>((set) => ({
  activePage: "home",
  searchQuery: "",
  searchResults: [],
  isSearching: false,
  setPage: (activePage) => set({ activePage }),
  setSearch: (searchQuery, searchResults) => set({ searchQuery, searchResults }),
  setSearching: (isSearching) => set({ isSearching }),
}));
