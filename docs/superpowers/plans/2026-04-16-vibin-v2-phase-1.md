# Vibin v2 — Phase 1 Implementation Plan (Frontend Migration + Auto-Vibe Core)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Migrate the Vibin frontend from vanilla JS to React + Vite + TypeScript with a new warm dark UI, while simultaneously replacing the manual mood picker with an auto-derived vibe tier (low/mid/high) driven by game genre and realtime gameplay energy. Backend stays as v1's Python child process for this phase; Phase 2 migrates to FastAPI.

**Architecture:** React + Vite + TypeScript renderer lives in a new `app/` directory. Electron main loads the Vite dev server in development and the built bundle in production. Python is unchanged except for (a) restructuring `VIBE_MAP` from `{genre: {mood: [tags]}}` to `{genre: {low/mid/high: [tags]}}`, (b) replacing the mood concept with an auto-derived vibe tier computed from `AudioMonitor` smoothed energy, and (c) a new `vibe_lock` command for manually pinning the tier. Communication between renderer and Python still flows through Electron main via stdin/stdout JSON, exposed to React via a typed preload API.

**Tech Stack:** React 18, TypeScript, Vite 5, Tailwind CSS, Zustand, GSAP, Electron (existing), Python (existing), pytest, Vitest, Playwright.

---

## File Structure

**New files:**
- `app/package.json` — renderer deps (React, Vite, Tailwind, Zustand, GSAP)
- `app/vite.config.ts`, `app/tsconfig.json`, `app/tailwind.config.js`, `app/postcss.config.js`, `app/index.html`
- `app/src/main.tsx`, `app/src/App.tsx`
- `app/src/styles/tokens.css` — warm dark design tokens (CSS variables)
- `app/src/ipc/vibin-client.ts` — typed wrapper around preload bridge
- `app/src/ipc/types.ts` — shared event / command type definitions
- `app/src/stores/*.ts` — 6 Zustand stores
- `app/src/components/ui/*.tsx` — Button, Card, Chip, Slider, Icon primitives
- `app/src/components/*.tsx` — TitleBar, Sidebar, PlayerBar, GameCard, VibeCard, NowPlaying, SearchBar, TrackList, VibeLockPicker
- `app/src/pages/*.tsx` — HomePage, QueuePage, PlaylistsPage, SettingsPage
- `python/vibe_engine.py` — replaces `vibe_matcher.py` (kept under old name during transition; removed at Task 22)
- `tests/python/test_vibe_engine.py` — pytest unit tests
- `tests/e2e/smoke.spec.ts` — Playwright boot smoke test
- `tests/e2e/playwright.config.ts`

**Modified files:**
- `package.json` (root) — add React/Vite/Tailwind/Playwright devDeps + new scripts
- `electron/main.js` — load Vite dev server in dev, built app/dist in prod; handle `set_vibe_lock` persistence
- `electron/preload.js` — expose typed `window.vibin` bridge
- `python/main.py` — remove mood picker logic; add vibe tier emission + `set_vibe_lock` handler
- `python/audio_monitor.py` — expose smoothed energy as a 0..1 scalar with a rolling window
- `python/game_database.py` — unchanged (keep existing genres)

**Removed (at Task 22 cleanup):**
- `renderer/` directory (old vanilla JS UI)
- `python/vibe_matcher.py` (replaced by `vibe_engine.py`)

---

## Tasks

### Task 1: Scaffold the `app/` directory and root Vite config

**Files:**
- Create: `app/package.json`
- Create: `app/vite.config.ts`
- Create: `app/tsconfig.json`
- Create: `app/index.html`
- Create: `app/src/main.tsx`
- Create: `app/src/App.tsx`
- Modify: `package.json` (root)
- Modify: `.gitignore`

- [ ] **Step 1: Create `app/package.json`**

```json
{
  "name": "vibin-app",
  "private": true,
  "version": "0.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "gsap": "^3.12.5",
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "zustand": "^4.5.2"
  },
  "devDependencies": {
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.1",
    "autoprefixer": "^10.4.19",
    "postcss": "^8.4.39",
    "tailwindcss": "^3.4.4",
    "typescript": "^5.4.5",
    "vite": "^5.3.1"
  }
}
```

- [ ] **Step 2: Create `app/vite.config.ts`**

```ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],
  base: "./",
  server: { port: 5173, strictPort: true },
  resolve: { alias: { "@": path.resolve(__dirname, "./src") } },
  build: { outDir: "dist", emptyOutDir: true },
});
```

- [ ] **Step 3: Create `app/tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,
    "paths": { "@/*": ["./src/*"] }
  },
  "include": ["src"]
}
```

- [ ] **Step 4: Create `app/index.html`**

```html
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; script-src 'self' 'unsafe-inline'; img-src 'self' https: data:;">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <title>vibin</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 5: Create `app/src/main.tsx`**

```tsx
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles/tokens.css";
import "./styles/index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

- [ ] **Step 6: Create `app/src/App.tsx` (placeholder)**

```tsx
export default function App() {
  return <div className="p-8 text-text-primary">vibin — scaffolding OK</div>;
}
```

- [ ] **Step 7: Update root `package.json` — add scripts and devDeps**

Add to root `package.json`:

```json
"scripts": {
  "start": "electron .",
  "dev": "concurrently -k \"npm run dev:app\" \"npm run dev:electron\"",
  "dev:app": "cd app && npm run dev",
  "dev:electron": "wait-on http://localhost:5173 && cross-env VIBIN_DEV=1 electron .",
  "build:app": "cd app && npm run build",
  "build:python": "python build_python.py",
  "build:electron": "electron-builder --win",
  "build": "npm run build:app && npm run build:python && npm run build:electron",
  "test:e2e": "playwright test"
},
"devDependencies": {
  "concurrently": "^8.2.2",
  "cross-env": "^7.0.3",
  "electron": "^34.5.8",
  "electron-builder": "^26.8.1",
  "wait-on": "^7.2.0",
  "@playwright/test": "^1.44.1"
}
```

Update the `"build"` block's `files` key:

```json
"files": [
  "electron/**/*",
  "app/dist/**/*",
  "package.json"
]
```

- [ ] **Step 8: Add `.gitignore` entries**

Append to `.gitignore`:

```
app/dist/
app/node_modules/
.superpowers/
```

- [ ] **Step 9: Install app deps**

Run: `cd app && npm install`
Expected: Deps installed, no errors.

- [ ] **Step 10: Install new root deps**

Run: `cd .. && npm install`
Expected: `concurrently`, `cross-env`, `wait-on`, `@playwright/test` installed.

- [ ] **Step 11: Verify Vite dev server starts**

Run: `cd app && npm run dev`
Expected: Server on `http://localhost:5173`, no errors.
Stop the server with Ctrl+C after confirming.

- [ ] **Step 12: Commit**

```bash
git add app/ package.json .gitignore
git commit -m "feat(phase-1): scaffold React + Vite + TS in app/ directory"
```

---

### Task 2: Tailwind + design tokens

**Files:**
- Create: `app/tailwind.config.js`
- Create: `app/postcss.config.js`
- Create: `app/src/styles/tokens.css`
- Create: `app/src/styles/index.css`

- [ ] **Step 1: Create `app/postcss.config.js`**

```js
export default {
  plugins: { tailwindcss: {}, autoprefixer: {} },
};
```

- [ ] **Step 2: Create `app/tailwind.config.js`**

```js
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        "bg-base":      "var(--bg-base)",
        "bg-surface":   "var(--bg-surface)",
        "bg-elevated":  "var(--bg-elevated)",
        "accent":       "var(--accent-primary)",
        "accent-warm":  "var(--accent-warm)",
        "text-primary": "var(--text-primary)",
        "text-secondary":"var(--text-secondary)",
        "text-muted":   "var(--text-muted)",
        "border-subtle":"var(--border-subtle)",
        "border-active":"var(--border-active)",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
      },
      borderRadius: { card: "12px", btn: "8px", chip: "6px" },
      boxShadow: {
        glow: "0 0 0 1px var(--border-active), 0 0 24px 0 var(--glow)",
      },
    },
  },
  plugins: [],
};
```

- [ ] **Step 3: Create `app/src/styles/tokens.css`**

```css
:root {
  --bg-base:        #121212;
  --bg-surface:     #1a1a1a;
  --bg-elevated:    #242424;
  --accent-primary: #ff6b35;
  --accent-warm:    #f7c948;
  --text-primary:   #e8e8e8;
  --text-secondary: #888888;
  --text-muted:     #555555;
  --glow:           rgba(255, 107, 53, 0.12);
  --border-subtle:  rgba(255, 255, 255, 0.06);
  --border-active:  rgba(255, 107, 53, 0.30);
}
```

- [ ] **Step 4: Create `app/src/styles/index.css`**

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

html, body, #root { height: 100%; margin: 0; }

body {
  font-family: "Inter", system-ui, sans-serif;
  background: var(--bg-base);
  color: var(--text-primary);
  -webkit-font-smoothing: antialiased;
  user-select: none;
  overflow: hidden;
}

::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.08); border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: rgba(255,255,255,0.16); }
```

- [ ] **Step 5: Verify styles load**

Run: `cd app && npm run dev` and open `http://localhost:5173`.
Expected: Dark background (#121212), "vibin — scaffolding OK" in light gray.

- [ ] **Step 6: Commit**

```bash
git add app/
git commit -m "feat(phase-1): add Tailwind config and warm dark design tokens"
```

---

### Task 3: IPC bridge — typed preload API

**Files:**
- Create: `app/src/ipc/types.ts`
- Create: `app/src/ipc/vibin-client.ts`
- Modify: `electron/preload.js`

- [ ] **Step 1: Create `app/src/ipc/types.ts`**

Define every event name and payload. This is the single source of truth — both the preload bridge and the React code reference these types.

```ts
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
  | { event: "volume"; value: number };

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
  onEvent: (listener: (e: ServerEvent) => void) => () => void;   // returns unsubscribe
  windowControl: (action: "minimize" | "maximize" | "close") => void;
  loadPersisted: <T>(key: "liked" | "playlists" | "history" | "custom-games" | "profile") => Promise<T>;
  savePersisted: <T>(key: "liked" | "playlists" | "history" | "custom-games" | "profile", value: T) => void;
}

declare global {
  interface Window { vibin: VibinBridge; }
}
```

- [ ] **Step 2: Create `app/src/ipc/vibin-client.ts`**

Thin helper used by React code — bridges window.vibin for typed usage and assertion on dev mode.

```ts
import type { ClientCommand, ServerEvent, VibinBridge } from "./types";

function getBridge(): VibinBridge {
  if (typeof window === "undefined" || !window.vibin) {
    throw new Error("window.vibin not available — preload did not run");
  }
  return window.vibin;
}

export function send(cmd: ClientCommand): void {
  getBridge().send(cmd);
}

export function subscribe(listener: (e: ServerEvent) => void): () => void {
  return getBridge().onEvent(listener);
}

export const windowControl = (a: "minimize" | "maximize" | "close") =>
  getBridge().windowControl(a);

export const loadPersisted = <T>(key: "liked" | "playlists" | "history" | "custom-games" | "profile") =>
  getBridge().loadPersisted<T>(key);

export const savePersisted = <T>(key: "liked" | "playlists" | "history" | "custom-games" | "profile", value: T) =>
  getBridge().savePersisted<T>(key, value);
```

- [ ] **Step 3: Rewrite `electron/preload.js`**

Replace the entire file:

```js
const { contextBridge, ipcRenderer } = require("electron");

const bridge = {
  send(cmd) { ipcRenderer.send("to-python", cmd); },

  onEvent(listener) {
    const wrapped = (_event, payload) => {
      try { listener(payload); } catch (e) { console.error("[vibin] listener error:", e); }
    };
    ipcRenderer.on("from-python", wrapped);
    return () => ipcRenderer.removeListener("from-python", wrapped);
  },

  windowControl(action) {
    ipcRenderer.send(`window-${action}`);
  },

  loadPersisted(key) { return ipcRenderer.invoke(`load-${key}`); },
  savePersisted(key, value) { ipcRenderer.send(`save-${key}`, value); },
};

contextBridge.exposeInMainWorld("vibin", bridge);
```

- [ ] **Step 4: Commit**

```bash
git add app/src/ipc/ electron/preload.js
git commit -m "feat(phase-1): add typed IPC bridge between renderer and Python"
```

---

### Task 4: Update `electron/main.js` to serve React + pass environment

**Files:**
- Modify: `electron/main.js`

- [ ] **Step 1: Rewrite `createWindow()` and related helpers**

Find the `createWindow` function in `electron/main.js` and replace it with:

```js
function createWindow() {
  mainWindow = new BrowserWindow({
    width:           980,
    height:          640,
    minWidth:        780,
    minHeight:       520,
    resizable:       true,
    frame:           false,
    backgroundColor: "#121212",
    webPreferences: {
      preload:          path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration:  false,
    },
  });

  if (process.env.VIBIN_DEV === "1") {
    mainWindow.loadURL("http://localhost:5173");
    mainWindow.webContents.openDevTools({ mode: "detach" });
  } else {
    mainWindow.loadFile(path.join(__dirname, "../app/dist/index.html"));
  }

  mainWindow.on("closed", () => { mainWindow = null; });
}
```

- [ ] **Step 2: Update settings defaults (drop `mood`, add `vibe_lock`)**

Find `SETTINGS_DEFAULTS` and replace:

```js
const SETTINGS_DEFAULTS = { volume: 80, vibe_lock: null, shuffle: false, repeat: "off" };
```

- [ ] **Step 3: Update the `to-python` IPC handler**

Find the `ipcMain.on("to-python", ...)` block and replace:

```js
ipcMain.on("to-python", (_, msg) => {
  sendToPython(msg);

  if (msg.cmd === "set_volume")     saveSettings({ volume:  msg.volume });
  if (msg.cmd === "set_vibe_lock")  saveSettings({ vibe_lock: msg.tier });
  if (msg.cmd === "toggle_shuffle") {
    const s = loadSettings();
    saveSettings({ shuffle: !s.shuffle });
  }
  if (msg.cmd === "set_repeat")     saveSettings({ repeat:  msg.mode });

  if (msg.cmd === "get_state") {
    const s = loadSettings();
    if (mainWindow) {
      mainWindow.webContents.send("from-python", { event: "volume", value: s.volume });
    }
    setTimeout(() => {
      sendToPython({ cmd: "set_volume",    volume: s.volume  });
      sendToPython({ cmd: "restore_prefs", vibe_lock: s.vibe_lock, shuffle: s.shuffle, repeat: s.repeat });
      const games = loadJSON("custom-games", []);
      for (const g of games) {
        sendToPython({ cmd: "add_custom_game", exe: g.exe, name: g.name, genre: g.genre });
      }
    }, 300);
  }
});
```

- [ ] **Step 4: Run dev mode to verify the Electron + Vite pipeline**

Run: `npm run dev` (from root).
Expected: Electron window opens, shows the "vibin — scaffolding OK" text, DevTools opens, no errors in console. Stop with Ctrl+C.

- [ ] **Step 5: Commit**

```bash
git add electron/main.js
git commit -m "feat(phase-1): wire Electron to load Vite dev server and drop mood from settings"
```

---

### Task 5: Zustand stores

**Files:**
- Create: `app/src/stores/playerStore.ts`
- Create: `app/src/stores/queueStore.ts`
- Create: `app/src/stores/gameStore.ts`
- Create: `app/src/stores/connectionStore.ts`
- Create: `app/src/stores/uiStore.ts`
- Create: `app/src/stores/profileStore.ts`
- Create: `app/src/stores/index.ts`

- [ ] **Step 1: Create `app/src/stores/playerStore.ts`**

```ts
import { create } from "zustand";
import type { Track } from "@/ipc/types";

interface PlayerState {
  isPlaying: boolean;
  currentTrack: Track | null;
  thumbnail: string;
  position: number;       // 0..1
  durationMs: number;
  volume: number;         // 0..100
  shuffle: boolean;
  repeat: "off" | "all" | "one";
  set: (patch: Partial<PlayerState>) => void;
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
```

- [ ] **Step 2: Create `app/src/stores/queueStore.ts`**

```ts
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
```

- [ ] **Step 3: Create `app/src/stores/gameStore.ts`**

```ts
import { create } from "zustand";
import type { VibeTier } from "@/ipc/types";

interface GameState {
  detectedGame: { name: string; genre: string } | null;
  currentVibe: VibeTier;
  energyLevel: number;          // 0..1, smoothed
  duckLevel: number;            // 1.0 = full vol, 0.15 = max duck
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
```

- [ ] **Step 4: Create `app/src/stores/connectionStore.ts`**

```ts
import { create } from "zustand";

interface ConnectionState {
  backendReady: boolean;
  setReady: (r: boolean) => void;
}

export const useConnectionStore = create<ConnectionState>((set) => ({
  backendReady: false,
  setReady: (backendReady) => set({ backendReady }),
}));
```

- [ ] **Step 5: Create `app/src/stores/uiStore.ts`**

```ts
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
```

- [ ] **Step 6: Create `app/src/stores/profileStore.ts`**

```ts
import { create } from "zustand";
import type { Profile, Track, Playlist, CustomGame } from "@/ipc/types";

interface ProfileState {
  liked: Track[];
  playlists: Playlist[];
  history: Track[];
  customGames: CustomGame[];
  profile: Profile;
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
  setLiked: (liked) => set({ liked }),
  setPlaylists: (playlists) => set({ playlists }),
  setHistory: (history) => set({ history }),
  setCustomGames: (customGames) => set({ customGames }),
  setProfile: (profile) => set({ profile }),
}));
```

- [ ] **Step 7: Create `app/src/stores/index.ts` (barrel)**

```ts
export * from "./playerStore";
export * from "./queueStore";
export * from "./gameStore";
export * from "./connectionStore";
export * from "./uiStore";
export * from "./profileStore";
```

- [ ] **Step 8: Verify TypeScript compiles**

Run: `cd app && npx tsc --noEmit`
Expected: Exit code 0, no errors.

- [ ] **Step 9: Commit**

```bash
git add app/src/stores/
git commit -m "feat(phase-1): add Zustand stores for player, queue, game, ui, profile"
```

---

### Task 6: Event dispatcher — wire Python events to stores

**Files:**
- Create: `app/src/ipc/dispatch.ts`

- [ ] **Step 1: Create `app/src/ipc/dispatch.ts`**

This single file owns the event-to-store fanout. Keeping it in one place means debugging event flow is trivial.

```ts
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

    default: {
      const _exhaustive: never = e;
      return _exhaustive;
    }
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/ipc/dispatch.ts
git commit -m "feat(phase-1): add event dispatcher that fans out Python events to stores"
```

---

### Task 7: UI primitives (Button, Card, Chip, Slider, Icon)

**Files:**
- Create: `app/src/components/ui/Button.tsx`
- Create: `app/src/components/ui/Card.tsx`
- Create: `app/src/components/ui/Chip.tsx`
- Create: `app/src/components/ui/Slider.tsx`
- Create: `app/src/components/ui/Icon.tsx`

- [ ] **Step 1: Create `app/src/components/ui/Button.tsx`**

```tsx
import { ButtonHTMLAttributes, forwardRef } from "react";

type Variant = "primary" | "ghost" | "outline";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
}

const CLS: Record<Variant, string> = {
  primary:
    "bg-accent hover:brightness-110 text-bg-base font-semibold",
  ghost:
    "bg-transparent hover:bg-bg-elevated text-text-secondary hover:text-text-primary",
  outline:
    "bg-transparent border border-border-subtle hover:border-border-active text-text-primary",
};

export const Button = forwardRef<HTMLButtonElement, Props>(
  ({ variant = "ghost", className = "", children, ...rest }, ref) => (
    <button
      ref={ref}
      className={`rounded-btn px-3 py-2 text-sm transition-colors ${CLS[variant]} ${className}`}
      {...rest}
    >
      {children}
    </button>
  )
);
Button.displayName = "Button";
```

- [ ] **Step 2: Create `app/src/components/ui/Card.tsx`**

```tsx
import { HTMLAttributes } from "react";

interface Props extends HTMLAttributes<HTMLDivElement> {
  glow?: boolean;
}

export function Card({ glow = false, className = "", children, ...rest }: Props) {
  return (
    <div
      className={`
        bg-bg-surface
        border border-border-subtle
        rounded-card
        ${glow ? "shadow-glow" : ""}
        ${className}
      `}
      {...rest}
    >
      {children}
    </div>
  );
}
```

- [ ] **Step 3: Create `app/src/components/ui/Chip.tsx`**

```tsx
import { HTMLAttributes } from "react";

interface Props extends HTMLAttributes<HTMLSpanElement> {
  active?: boolean;
}

export function Chip({ active = false, className = "", children, ...rest }: Props) {
  return (
    <span
      className={`
        inline-flex items-center px-2 py-1 rounded-chip text-[10px] uppercase tracking-[0.15em]
        ${active
          ? "bg-[color:var(--glow)] text-accent border border-border-active"
          : "bg-bg-elevated text-text-secondary border border-border-subtle"}
        ${className}
      `}
      {...rest}
    >
      {children}
    </span>
  );
}
```

- [ ] **Step 4: Create `app/src/components/ui/Slider.tsx`**

```tsx
import { useCallback, useEffect, useRef } from "react";

interface Props {
  value: number;                         // 0..1
  onChange: (value: number) => void;     // continuous during drag
  onCommit?: (value: number) => void;    // on mouse-up (for persistence / network)
  className?: string;
}

export function Slider({ value, onChange, onCommit, className = "" }: Props) {
  const trackRef = useRef<HTMLDivElement>(null);
  const draggingRef = useRef(false);

  const valueFromEvent = useCallback((e: MouseEvent | React.MouseEvent) => {
    const el = trackRef.current;
    if (!el) return 0;
    const rect = el.getBoundingClientRect();
    const pct = (e.clientX - rect.left) / rect.width;
    return Math.min(1, Math.max(0, pct));
  }, []);

  const handleDown = (e: React.MouseEvent) => {
    draggingRef.current = true;
    onChange(valueFromEvent(e));
  };

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (!draggingRef.current) return;
      onChange(valueFromEvent(e));
    };
    const onUp = (e: MouseEvent) => {
      if (!draggingRef.current) return;
      draggingRef.current = false;
      onCommit?.(valueFromEvent(e));
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, [onChange, onCommit, valueFromEvent]);

  return (
    <div
      ref={trackRef}
      onMouseDown={handleDown}
      className={`relative h-[3px] bg-[rgba(255,255,255,0.08)] rounded-full cursor-pointer ${className}`}
    >
      <div
        className="absolute top-0 left-0 h-full rounded-full"
        style={{
          width: `${value * 100}%`,
          background: "linear-gradient(90deg, var(--accent-primary), var(--accent-warm))",
        }}
      />
      <div
        className="absolute top-1/2 w-3 h-3 bg-accent rounded-full -translate-y-1/2 -translate-x-1/2"
        style={{ left: `${value * 100}%` }}
      />
    </div>
  );
}
```

- [ ] **Step 5: Create `app/src/components/ui/Icon.tsx`**

Tiny wrapper so swapping icon libraries later is a one-file change.

```tsx
interface Props {
  name: string;
  className?: string;
  filled?: boolean;
}

export function Icon({ name, className = "", filled = false }: Props) {
  return (
    <span
      className={`material-symbols-outlined ${className}`}
      style={{
        fontVariationSettings: filled ? `"FILL" 1` : undefined,
        fontSize: "inherit",
      }}
    >
      {name}
    </span>
  );
}
```

- [ ] **Step 6: Link Material Symbols font**

Modify `app/index.html`. Find the existing `<link>` for Inter and add immediately after:

```html
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@20..48,100..700,0..1,-50..200" />
```

- [ ] **Step 7: Commit**

```bash
git add app/src/components/ui/ app/index.html
git commit -m "feat(phase-1): add Button, Card, Chip, Slider, Icon primitives"
```

---

### Task 8: TitleBar component

**Files:**
- Create: `app/src/components/TitleBar.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { Icon } from "./ui/Icon";
import { useGameStore } from "@/stores";
import { windowControl } from "@/ipc/vibin-client";

export function TitleBar() {
  const game = useGameStore((s) => s.detectedGame);

  return (
    <header
      className="h-9 bg-[#0e0e0e] border-b border-border-subtle flex items-center justify-between px-4 select-none"
      style={{ WebkitAppRegion: "drag" } as React.CSSProperties}
    >
      <div className="flex items-center gap-2">
        <span
          className={`w-1.5 h-1.5 rounded-full ${game ? "bg-green-400" : "bg-text-muted"}`}
        />
        <span className="text-[11px] text-text-secondary tracking-wider">
          {game ? `${game.name.toUpperCase()} DETECTED` : "IDLE"}
        </span>
      </div>

      <div
        className="flex gap-1"
        style={{ WebkitAppRegion: "no-drag" } as React.CSSProperties}
      >
        <button
          onClick={() => windowControl("minimize")}
          className="w-7 h-7 flex items-center justify-center hover:bg-bg-elevated rounded text-text-secondary"
        >
          <Icon name="remove" />
        </button>
        <button
          onClick={() => windowControl("maximize")}
          className="w-7 h-7 flex items-center justify-center hover:bg-bg-elevated rounded text-text-secondary"
        >
          <Icon name="crop_square" />
        </button>
        <button
          onClick={() => windowControl("close")}
          className="w-7 h-7 flex items-center justify-center hover:bg-red-500/20 hover:text-red-400 rounded text-text-secondary"
        >
          <Icon name="close" />
        </button>
      </div>
    </header>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/components/TitleBar.tsx
git commit -m "feat(phase-1): add TitleBar with window controls and game-detected indicator"
```

---

### Task 9: Sidebar component

**Files:**
- Create: `app/src/components/Sidebar.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { Icon } from "./ui/Icon";
import { useUiStore } from "@/stores";

const ITEMS: { id: "home" | "queue" | "playlists" | "settings"; icon: string; label: string }[] = [
  { id: "home",      icon: "home",            label: "HOME" },
  { id: "queue",     icon: "queue_music",     label: "QUEUE" },
  { id: "playlists", icon: "library_music",   label: "PLAYLISTS" },
  { id: "settings",  icon: "settings",        label: "SETTINGS" },
];

export function Sidebar() {
  const activePage = useUiStore((s) => s.activePage);
  const setPage    = useUiStore((s) => s.setPage);

  return (
    <nav className="w-16 bg-[#0e0e0e] border-r border-border-subtle flex flex-col items-center py-4 gap-6">
      <div className="w-9 h-9 rounded-btn flex items-center justify-center font-bold text-bg-base"
        style={{ background: "linear-gradient(135deg, var(--accent-primary), var(--accent-warm))" }}>
        V
      </div>
      <div className="flex flex-col gap-4 mt-2">
        {ITEMS.map(({ id, icon, label }) => (
          <button
            key={id}
            onClick={() => setPage(id)}
            title={label}
            className={`
              w-10 h-10 flex items-center justify-center rounded-btn transition-colors
              ${activePage === id
                ? "bg-[color:var(--glow)] text-accent border border-border-active"
                : "text-text-secondary hover:text-text-primary hover:bg-bg-elevated"}
            `}
          >
            <Icon name={icon} />
          </button>
        ))}
      </div>
    </nav>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/components/Sidebar.tsx
git commit -m "feat(phase-1): add Sidebar navigation"
```

---

### Task 10: PlayerBar component

**Files:**
- Create: `app/src/components/PlayerBar.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { Icon } from "./ui/Icon";
import { Slider } from "./ui/Slider";
import { usePlayerStore, useProfileStore } from "@/stores";
import { send, savePersisted } from "@/ipc/vibin-client";

function formatTime(sec: number): string {
  if (!isFinite(sec) || sec < 0) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function PlayerBar() {
  const { isPlaying, currentTrack, position, durationMs, volume, shuffle, repeat } =
    usePlayerStore();
  const { liked, setLiked } = useProfileStore((s) => ({
    liked: s.liked,
    setLiked: s.setLiked,
  }));

  const isLiked = currentTrack
    ? liked.some((t) => t.title === currentTrack.title && t.artist === currentTrack.artist)
    : false;

  const toggleLike = () => {
    if (!currentTrack) return;
    const next = isLiked
      ? liked.filter((t) => !(t.title === currentTrack.title && t.artist === currentTrack.artist))
      : [...liked, currentTrack];
    setLiked(next);
    savePersisted("liked", next);
  };

  const cycleRepeat = () => {
    const next = repeat === "off" ? "all" : repeat === "all" ? "one" : "off";
    send({ cmd: "set_repeat", mode: next });
  };

  const curSec = (durationMs / 1000) * position;
  const totSec = durationMs / 1000;

  return (
    <footer className="h-18 bg-[#0e0e0e] border-t border-border-subtle flex items-center px-4 gap-4 py-2">
      {/* LEFT — track info */}
      <div className="flex items-center gap-3 flex-1 min-w-0">
        <div className="w-10 h-10 rounded-md flex-shrink-0 flex items-center justify-center"
          style={{ background: "linear-gradient(135deg, #2a2018, #1a1210)" }}>
          <Icon name="music_note" className="text-text-muted" />
        </div>
        <div className="min-w-0">
          <div className="text-[13px] text-text-primary font-medium truncate">
            {currentTrack?.title ?? "—"}
          </div>
          <div className="text-[11px] text-text-secondary truncate">
            {currentTrack?.artist ?? ""}
          </div>
        </div>
        <button onClick={toggleLike} className="text-accent hover:brightness-110">
          <Icon name="favorite" filled={isLiked} />
        </button>
      </div>

      {/* CENTER — controls + seek */}
      <div className="flex flex-col items-center gap-1.5 flex-[1.5]">
        <div className="flex items-center gap-5">
          <button
            onClick={() => send({ cmd: "toggle_shuffle" })}
            className={shuffle ? "text-accent" : "text-text-muted"}
          >
            <Icon name="shuffle" />
          </button>
          <button
            onClick={() => send({ cmd: "prev_track" })}
            className="text-text-secondary hover:text-text-primary"
          >
            <Icon name="skip_previous" />
          </button>
          <button
            onClick={() => send({ cmd: "play_pause" })}
            className="w-9 h-9 rounded-full bg-accent flex items-center justify-center text-bg-base"
          >
            <Icon name={isPlaying ? "pause" : "play_arrow"} filled />
          </button>
          <button
            onClick={() => send({ cmd: "next_track" })}
            className="text-text-secondary hover:text-text-primary"
          >
            <Icon name="skip_next" />
          </button>
          <button onClick={cycleRepeat} className={repeat !== "off" ? "text-accent" : "text-text-muted"}>
            <Icon name={repeat === "one" ? "repeat_one" : "repeat"} />
          </button>
        </div>

        <div className="flex items-center gap-2 w-full">
          <span className="text-[10px] text-text-muted w-8 text-right">{formatTime(curSec)}</span>
          <Slider
            value={position}
            onChange={() => {}}
            onCommit={(pos) => send({ cmd: "seek", position: pos })}
            className="flex-1"
          />
          <span className="text-[10px] text-text-muted w-8">{formatTime(totSec)}</span>
        </div>
      </div>

      {/* RIGHT — volume */}
      <div className="flex items-center justify-end gap-2 flex-[0.8]">
        <Icon
          name={volume === 0 ? "volume_off" : "volume_up"}
          className="text-text-muted"
        />
        <Slider
          value={volume / 100}
          onChange={(v) => usePlayerStore.getState().set({ volume: Math.round(v * 100) })}
          onCommit={(v) => send({ cmd: "set_volume", volume: Math.round(v * 100) })}
          className="w-20"
        />
        <span className="text-[10px] text-text-muted w-8">{volume}%</span>
      </div>
    </footer>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/components/PlayerBar.tsx
git commit -m "feat(phase-1): add PlayerBar with track info, controls, seek, volume"
```

---

### Task 11: Python — restructure `VIBE_MAP` and add `VibeEngine`

**Files:**
- Create: `python/vibe_engine.py`
- Create: `tests/python/test_vibe_engine.py`
- Create: `tests/python/conftest.py` (for import path)

**Context:** v1's `vibe_matcher.py` keyed tag lookup on `(genre, mood)`. For Phase 1 we drop the mood axis and introduce three energy tiers per genre: `low`, `mid`, `high`. The `VibeEngine` will later (Task 14) consume a smoothed energy scalar from `AudioMonitor` to pick a tier; here we just build the pure logic with explicit inputs.

- [ ] **Step 1: Write failing test for tier-based tag lookup**

Create `tests/python/conftest.py`:

```python
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "python"))
```

Create `tests/python/test_vibe_engine.py`:

```python
import pytest
from unittest.mock import patch, MagicMock

@pytest.fixture(autouse=True)
def _fake_api_key(monkeypatch):
    monkeypatch.setenv("LFM_API_KEY", "testkey")

def test_tier_from_energy_low():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    assert engine.tier_from_energy(0.0) == "low"
    assert engine.tier_from_energy(0.30) == "low"

def test_tier_from_energy_mid():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    assert engine.tier_from_energy(0.50) == "mid"
    assert engine.tier_from_energy(0.69) == "mid"

def test_tier_from_energy_high():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    assert engine.tier_from_energy(0.75) == "high"
    assert engine.tier_from_energy(1.0) == "high"

def test_tags_for_vibe_uses_tier():
    from vibe_engine import VibeEngine, VIBE_MAP
    engine = VibeEngine()
    tags = engine.tags_for("tactical_shooter", "high")
    assert tags == VIBE_MAP["tactical_shooter"]["high"]

def test_tags_for_vibe_falls_back_on_unknown_genre():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    tags = engine.tags_for("fake_genre", "mid")
    assert tags, "fallback tags must not be empty"

def test_vibe_lock_overrides_energy():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    engine.set_lock("low")
    assert engine.derive_tier(0.95) == "low"   # energy is high but lock is low

def test_vibe_lock_cleared_restores_auto():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    engine.set_lock("high")
    engine.set_lock(None)
    assert engine.derive_tier(0.0) == "low"
```

- [ ] **Step 2: Run tests — they should fail with ImportError**

Run: `pytest tests/python/test_vibe_engine.py -v`
Expected: ImportError: No module named `vibe_engine`.

- [ ] **Step 3: Write `python/vibe_engine.py`**

```python
"""
vibin — vibe_engine.py

Replaces v1's vibe_matcher.py. Drops the manual mood axis in favour of
an automatic tier (low/mid/high) derived from realtime gameplay energy.

A VibeLock lets the user pin a tier from the Settings UI; when set,
the lock overrides energy-derived selection until cleared.
"""

import os
import sys
import random
import requests
from dotenv import load_dotenv

_base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_base, ".env"))

LASTFM_API_KEY = os.getenv("LFM_API_KEY")
LASTFM_BASE    = "https://ws.audioscrobbler.com/2.0/"

VibeTier = str   # "low" | "mid" | "high"

# Tier thresholds on the smoothed energy scalar (0..1).
# Empirically tuned starting point — Phase 4 refines with hysteresis.
TIER_LOW_MAX  = 0.35
TIER_MID_MAX  = 0.70


# ----------------------------------------------------------------------
# VIBE MAP — per genre, three tiers of Last.fm tags.
# Tier semantics:
#   low  = menu time, chill play, low game intensity
#   mid  = normal gameplay
#   high = sustained intense action (gunfights, boss fights, races at peak)
# ----------------------------------------------------------------------

VIBE_MAP: dict[str, dict[VibeTier, list[str]]] = {

    "tactical_shooter": {
        "low":  ["dark ambient", "ambient electronic", "drone"],
        "mid":  ["dark electronic", "cyberpunk", "synthwave", "minimal techno"],
        "high": ["drum and bass", "neurofunk", "industrial", "hard techno"],
    },

    "battle_royale": {
        "low":  ["lo-fi hip hop", "chillhop", "instrumental hip hop"],
        "mid":  ["trap", "electronic", "hip hop instrumental"],
        "high": ["trap", "hip hop", "edm", "bass music"],
    },

    "action_rpg": {
        "low":  ["neoclassical", "ambient orchestral", "piano"],
        "mid":  ["orchestral", "cinematic"],
        "high": ["epic metal", "power metal", "epic orchestral"],
    },

    "open_world_rpg": {
        "low":  ["folk", "acoustic", "indie folk"],
        "mid":  ["ambient", "cinematic", "neoclassical"],
        "high": ["epic orchestral", "folk rock", "adventure"],
    },

    "chill_simulation": {
        "low":  ["lo-fi", "chillhop", "ambient pop"],
        "mid":  ["indie pop", "synth pop", "dream pop"],
        "high": ["indie rock", "alternative"],
    },

    "racing": {
        "low":  ["electronic", "downtempo", "chillwave"],
        "mid":  ["electronic", "techno", "drum and bass"],
        "high": ["edm", "drum and bass", "trap", "hard techno"],
    },

    "horror": {
        "low":  ["dark ambient", "ambient", "drone"],
        "mid":  ["dark ambient", "atmospheric black metal"],
        "high": ["industrial", "dark electronic", "death metal"],
    },

    "sports": {
        "low":  ["lo-fi hip hop", "r&b", "soul"],
        "mid":  ["hip hop", "trap", "electronic"],
        "high": ["hip hop", "edm", "trap", "dance"],
    },
}

DEFAULT_TAGS: dict[VibeTier, list[str]] = {
    "low":  ["ambient", "lo-fi"],
    "mid":  ["electronic", "indie"],
    "high": ["edm", "electronic"],
}


class VibeEngine:

    def __init__(self):
        if not LASTFM_API_KEY:
            raise ValueError(
                "[vibin] No LFM_API_KEY — set it in python/.env"
            )
        self._vibe_lock: VibeTier | None = None

    # ---- Tier selection -------------------------------------------------

    def tier_from_energy(self, energy: float) -> VibeTier:
        energy = max(0.0, min(1.0, energy))
        if energy < TIER_LOW_MAX:
            return "low"
        if energy < TIER_MID_MAX:
            return "mid"
        return "high"

    def set_lock(self, tier: VibeTier | None) -> None:
        if tier is not None and tier not in ("low", "mid", "high"):
            raise ValueError(f"Invalid tier: {tier}")
        self._vibe_lock = tier

    @property
    def locked_tier(self) -> VibeTier | None:
        return self._vibe_lock

    def derive_tier(self, energy: float) -> VibeTier:
        """Returns the lock if set, else the tier from energy."""
        if self._vibe_lock is not None:
            return self._vibe_lock
        return self.tier_from_energy(energy)

    # ---- Tag lookup -----------------------------------------------------

    def tags_for(self, genre: str, tier: VibeTier) -> list[str]:
        genre_map = VIBE_MAP.get(genre)
        if genre_map is None:
            return DEFAULT_TAGS[tier]
        tags = genre_map.get(tier)
        return tags if tags else DEFAULT_TAGS[tier]

    # ---- Last.fm fetch (same as v1, kept here for locality) -------------

    def _fetch_tracks_for_tag(self, tag: str, limit: int = 50) -> list[dict]:
        params = {
            "method":  "tag.getTopTracks",
            "tag":     tag,
            "api_key": LASTFM_API_KEY,
            "format":  "json",
            "limit":   limit,
        }
        try:
            response = requests.get(LASTFM_BASE, params=params, timeout=8)
            response.raise_for_status()
            data = response.json()
            tracks_raw = data.get("tracks", {}).get("track", [])
            return [
                {
                    "title":  t.get("name", ""),
                    "artist": t.get("artist", {}).get("name", ""),
                    "tag":    tag,
                }
                for t in tracks_raw
            ]
        except requests.exceptions.Timeout:
            print(f"[vibin] Last.fm timed out for tag '{tag}'", file=sys.stderr)
            return []
        except Exception as e:
            print(f"[vibin] Last.fm error for tag '{tag}': {e}", file=sys.stderr)
            return []

    def build_queue(self, game_info: dict, energy: float, queue_size: int = 30) -> list[dict]:
        genre = game_info.get("genre", "chill_simulation")
        tier  = self.derive_tier(energy)
        tags  = self.tags_for(genre, tier)

        print(f"[vibin] Vibe: {genre} + {tier} (energy={energy:.2f}) -> tags: {tags}", file=sys.stderr)

        all_tracks: list[dict] = []
        for tag in tags:
            tracks = self._fetch_tracks_for_tag(tag, limit=50)
            all_tracks.extend(tracks)

        if not all_tracks:
            print("[vibin] No tracks found — check API key or network", file=sys.stderr)
            return []

        seen: set[tuple[str, str]] = set()
        unique = []
        for t in all_tracks:
            key = (t["title"].lower(), t["artist"].lower())
            if key not in seen:
                seen.add(key)
                unique.append(t)

        random.shuffle(unique)
        return unique[:queue_size]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/python/test_vibe_engine.py -v`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
git add python/vibe_engine.py tests/python/
git commit -m "feat(phase-1): add VibeEngine with tier-based vibe derivation (low/mid/high)"
```

---

### Task 12: Python — expose smoothed energy on `AudioMonitor`

**Files:**
- Modify: `python/audio_monitor.py`
- Create: `tests/python/test_audio_monitor_energy.py`

**Context:** v1's `AudioMonitor` computes a smoothed duck scalar (`1.0 = full vol`, `MIN_DUCK ≈ 0.15 = fully ducked`). For vibe derivation we need a **loudness-up** scalar (`0 = silent, 1 = peak`). Instead of duplicating the peak-tracking loop, expose a `rolling_energy()` method that returns the smoothed peak over a configurable window.

- [ ] **Step 1: Write failing test**

Create `tests/python/test_audio_monitor_energy.py`:

```python
import time
import pytest
from unittest.mock import MagicMock

def test_rolling_energy_empty_returns_zero(monkeypatch):
    from audio_monitor import AudioMonitor
    m = AudioMonitor()
    assert m.rolling_energy() == 0.0

def test_rolling_energy_reflects_recent_peaks():
    from audio_monitor import AudioMonitor
    m = AudioMonitor(window_seconds=2.0)
    # simulate peaks arriving
    for peak in [0.9, 0.8, 0.85]:
        m._record_peak(peak, time.time())
    e = m.rolling_energy()
    assert 0.7 < e < 1.0

def test_rolling_energy_ignores_old_peaks():
    from audio_monitor import AudioMonitor
    m = AudioMonitor(window_seconds=1.0)
    # old peak (3 seconds ago)
    m._record_peak(0.95, time.time() - 3.0)
    # recent quiet
    m._record_peak(0.05, time.time())
    assert m.rolling_energy() < 0.2
```

- [ ] **Step 2: Run tests — expect failures**

Run: `pytest tests/python/test_audio_monitor_energy.py -v`
Expected: AttributeError or ImportError — `_record_peak`/`rolling_energy` don't exist.

- [ ] **Step 3: Add `_record_peak` and `rolling_energy` to `AudioMonitor`**

Open `python/audio_monitor.py`. Near the top of `AudioMonitor.__init__`, add:

```python
# Rolling peak window for vibe energy derivation (Phase 1).
# Each entry: (timestamp, peak_0_to_1).
self._energy_window: list[tuple[float, float]] = []
self._energy_window_seconds: float = window_seconds
```

Update the `__init__` signature to accept the window:

```python
def __init__(self, ..., window_seconds: float = 60.0):
```

(keep existing params; add `window_seconds=60.0` as a kwarg default)

Add these methods inside `AudioMonitor` (placement: after the existing callbacks):

```python
def _record_peak(self, peak: float, ts: float) -> None:
    self._energy_window.append((ts, max(0.0, min(1.0, peak))))

def rolling_energy(self) -> float:
    """Returns the smoothed peak energy (0..1) over `window_seconds`.
    Purges entries older than the window each call."""
    import time
    cutoff = time.time() - self._energy_window_seconds
    self._energy_window = [e for e in self._energy_window if e[0] >= cutoff]
    if not self._energy_window:
        return 0.0
    peaks = [p for _, p in self._energy_window]
    # Use a weighted average that favors the recent past (tail bias)
    weighted_sum = sum(p * (i + 1) for i, p in enumerate(peaks))
    weight_total = sum(i + 1 for i in range(len(peaks)))
    return weighted_sum / weight_total
```

Finally, in the audio monitoring loop (wherever the existing code computes the live peak), add one call:

```python
self._record_peak(peak_linear, time.time())
```

This goes right next to the existing duck-scalar computation. Do not remove existing behavior.

- [ ] **Step 4: Run tests to verify**

Run: `pytest tests/python/test_audio_monitor_energy.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add python/audio_monitor.py tests/python/test_audio_monitor_energy.py
git commit -m "feat(phase-1): expose rolling_energy() on AudioMonitor for vibe derivation"
```

---

### Task 13: Python — rewrite `main.py` to remove mood picker and emit vibe tier

**Files:**
- Modify: `python/main.py`

**Context:** v1's `VibnApp` owns a `self.mood` field and a terminal mood picker. We remove both, replace `VibeMatcher` with `VibeEngine`, add an `_emit_vibe()` method that sends `vibe_changed` events, and add a periodic vibe-check thread.

- [ ] **Step 1: Replace imports**

In `python/main.py`, change:

```python
from vibe_matcher    import VibeMatcher, MOODS
```

to:

```python
from vibe_engine     import VibeEngine
```

- [ ] **Step 2: Remove `ask_mood_terminal()` and `MOODS` references**

Delete the entire `ask_mood_terminal()` function. Delete the terminal command-loop mood branch (the `elif cmd == "m"` block at the bottom).

- [ ] **Step 3: Update `VibnApp.__init__`**

Replace the mood-related init:

```python
self.mood = "chill"
```

with:

```python
self.engine_vibe  = VibeEngine()
self.current_tier = "mid"
self.vibe_lock: str | None = None
self._vibe_check_interval = 5.0   # seconds between automatic tier re-evaluations
```

And change:

```python
self.matcher     = VibeMatcher()
```

to remove that line entirely (replaced by `self.engine_vibe`).

- [ ] **Step 4: Add `_emit_vibe()` and `_vibe_loop()` methods**

Add these methods to `VibnApp`:

```python
def _emit_vibe(self, reason: str = "periodic"):
    energy = self.monitor.rolling_energy()
    tier   = self.engine_vibe.derive_tier(energy)
    locked = self.vibe_lock is not None

    if tier != self.current_tier:
        print(f"[vibin] Vibe shift: {self.current_tier} -> {tier} (energy={energy:.2f}, reason={reason})",
              file=sys.stderr)
        self.current_tier = tier
        # On auto-shifts, rebuild the future portion of the queue.
        if not locked and reason == "periodic":
            self._rebuild_queue(autoplay=False, preserve_current=True)

    send("vibe_changed", tier=tier, energy=round(energy, 3), locked=locked)
    send("energy_update", level=round(energy, 3))

def _vibe_loop(self):
    while True:
        try:
            self._emit_vibe(reason="periodic")
        except Exception as e:
            print(f"[vibin] vibe loop error: {e}", file=sys.stderr)
        time.sleep(self._vibe_check_interval)
```

- [ ] **Step 5: Update `_rebuild_queue()`**

Replace the existing `_rebuild_queue` with:

```python
def _rebuild_queue(self, autoplay: bool = True, preserve_current: bool = False):
    game = self.current_game or {
        "name": "idle", "genre": "chill_simulation",
        "bpm": [60, 90], "vocals": True,
    }
    energy = self.monitor.rolling_energy()
    tier   = self.engine_vibe.derive_tier(energy)
    print(f"[vibin] Building queue: {game['name']} + {tier} (energy={energy:.2f})",
          file=sys.stderr)

    queue = self.engine_vibe.build_queue(game, energy, queue_size=30)
    if not queue:
        return

    if preserve_current and self.engine._queue:
        # Keep the currently playing track; replace everything after it.
        current = self.engine._queue[self.engine._queue_index]
        new_queue = [current] + queue
        self.engine._queue = new_queue
        self.engine._queue_index = 0
        send("queue_update", queue=new_queue)
    else:
        self.engine.load_queue(queue, autoplay=autoplay)
        send("queue_update", queue=queue)
```

- [ ] **Step 6: Update `handle_command()` — replace `set_mood` with `set_vibe_lock`**

Find the `if action == "set_mood":` block and replace the entire branch with:

```python
if action == "set_vibe_lock":
    tier = cmd.get("tier")
    if tier in ("low", "mid", "high", None):
        self.vibe_lock = tier
        self.engine_vibe.set_lock(tier)
        self._emit_vibe(reason="lock_change")
        if tier is not None:
            # Locking = user wants a specific vibe now — rebuild immediately
            self._rebuild_queue(autoplay=False, preserve_current=True)
```

Also update the `restore_prefs` handler — remove the `mood` restore, add a `vibe_lock` restore:

```python
elif action == "restore_prefs":
    if "vibe_lock" in cmd:
        tier = cmd["vibe_lock"]
        if tier in ("low", "mid", "high", None):
            self.vibe_lock = tier
            self.engine_vibe.set_lock(tier)
    if "shuffle" in cmd:
        self.engine.set_shuffle(bool(cmd["shuffle"]))
        send("shuffle_state", enabled=bool(cmd["shuffle"]))
    if "repeat" in cmd:
        self.engine.set_repeat(cmd["repeat"])
        send("repeat_state", mode=cmd["repeat"])
```

Update the `get_state` response — remove `mood_set`, add `vibe_changed`:

```python
elif action == "get_state":
    send("shuffle_state", enabled=self.engine._shuffle)
    send("repeat_state",  mode=self.engine._repeat)
    if self.current_game:
        send("game_change",
             name=self.current_game["name"],
             genre=self.current_game["genre"])
    if self.engine._queue:
        send("queue_update", queue=self.engine._queue)
    self._emit_vibe(reason="get_state")
    send("playing_state", is_playing=self.engine._is_playing)
```

- [ ] **Step 7: Update `start()` — remove mood picker, start vibe loop**

Replace the entire `start()` method with:

```python
def start(self):
    self.monitor.start()
    threading.Thread(target=self.detector.run_loop, daemon=True).start()
    threading.Thread(target=self._vibe_loop, daemon=True).start()

    current = self.detector.check_once()
    if current:
        self._on_game_start(current, autoplay=not UI_MODE)
    else:
        self._on_game_stop(autoplay=not UI_MODE)
```

- [ ] **Step 8: Update terminal command loop**

At the bottom of `main.py`, replace:

```python
print("\nCommands: m=mood  n=next  p=prev  s=current  q=quit\n")
```

with:

```python
print("\nCommands: n=next  p=prev  s=current  q=quit\n")
```

And delete the `elif cmd == "m":` branch inside the loop.

- [ ] **Step 9: Run the backend manually to smoke-test**

Run: `cd python && python main.py --ui-mode`
Type `{"cmd":"get_state"}` and press Enter.
Expected: JSON stream including `vibe_changed` and `energy_update` events on stdout. Stop with Ctrl+C.

- [ ] **Step 10: Commit**

```bash
git add python/main.py
git commit -m "refactor(phase-1): remove mood picker, emit vibe_changed from VibnApp"
```

---

### Task 14: GameCard component

**Files:**
- Create: `app/src/components/GameCard.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { Card } from "./ui/Card";
import { Icon } from "./ui/Icon";
import { Chip } from "./ui/Chip";
import { useGameStore } from "@/stores";

const GENRE_LABEL: Record<string, string> = {
  tactical_shooter: "Tactical Shooter",
  battle_royale:    "Battle Royale",
  action_rpg:       "Action RPG",
  open_world_rpg:   "Open-World RPG",
  chill_simulation: "Chill Sim",
  racing:           "Racing",
  horror:           "Horror",
  sports:           "Sports",
};

export function GameCard() {
  const game = useGameStore((s) => s.detectedGame);

  return (
    <Card className="p-4">
      <div className="flex items-center justify-between mb-3">
        <Chip active={!!game}>Active Game</Chip>
        <Icon name="sports_esports" className="text-text-muted" />
      </div>
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-lg flex items-center justify-center"
          style={{ background: "linear-gradient(135deg, rgba(255,107,53,0.2), rgba(247,201,72,0.1))" }}>
          <Icon name="sports_esports" />
        </div>
        <div>
          <div className="text-text-primary text-[15px] font-semibold">
            {game?.name ?? "No Game"}
          </div>
          <div className="text-text-muted text-[11px]">
            {game ? (GENRE_LABEL[game.genre] ?? game.genre) : "Waiting for process…"}
          </div>
        </div>
      </div>
    </Card>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/components/GameCard.tsx
git commit -m "feat(phase-1): add GameCard showing detected game + genre"
```

---

### Task 15: VibeCard component (display-only, auto-derived)

**Files:**
- Create: `app/src/components/VibeCard.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { Card } from "./ui/Card";
import { Icon } from "./ui/Icon";
import { useGameStore } from "@/stores";
import type { VibeTier } from "@/ipc/types";

const TIER_LABEL:  Record<VibeTier, string> = { low: "AMBIENT",  mid: "FOCUSED", high: "INTENSE" };
const TIER_DESC:   Record<VibeTier, string> = {
  low:  "Chill backdrop for menus and low-intensity play",
  mid:  "Balanced energy for normal gameplay",
  high: "High-octane beats matched to intense action",
};
const TIER_ICON:   Record<VibeTier, string> = { low: "nights_stay", mid: "psychology", high: "bolt" };
const TIER_BARS:   Record<VibeTier, number> = { low: 2, mid: 3, high: 5 };

export function VibeCard() {
  const { currentVibe, vibeLock } = useGameStore();
  const label = TIER_LABEL[currentVibe];

  return (
    <Card className="p-4 relative overflow-hidden"
      style={{ background: "linear-gradient(135deg, #1a1a1a, #1f1810)" }}>
      <div className="absolute -top-8 -right-8 w-24 h-24 rounded-full"
        style={{ background: "radial-gradient(circle, rgba(255,107,53,0.08) 0%, transparent 70%)" }} />
      <div className="relative">
        <div className="flex items-center justify-between mb-2">
          <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary">Current Vibe</div>
          {vibeLock && (
            <div className="flex items-center gap-1 text-[10px] text-accent">
              <Icon name="lock" /> LOCKED
            </div>
          )}
        </div>
        <div className="flex items-center gap-2 mb-1.5">
          <Icon name={TIER_ICON[currentVibe]} filled className="text-accent-warm text-xl" />
          <span className="text-text-primary text-[18px] font-bold tracking-wide">{label}</span>
        </div>
        <div className="text-text-muted text-[11px] mb-2.5">{TIER_DESC[currentVibe]}</div>
        <div className="flex gap-1">
          {[0,1,2,3,4].map((i) => (
            <div key={i}
              className="flex-1 h-[3px] rounded-sm"
              style={{ background: i < TIER_BARS[currentVibe] ? "var(--accent-primary)" : "rgba(255,255,255,0.06)" }}
            />
          ))}
        </div>
      </div>
    </Card>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/components/VibeCard.tsx
git commit -m "feat(phase-1): add VibeCard display-only with tier label, icon, energy bars"
```

---

### Task 16: NowPlaying component

**Files:**
- Create: `app/src/components/NowPlaying.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { Card } from "./ui/Card";
import { Icon } from "./ui/Icon";
import { usePlayerStore } from "@/stores";

export function NowPlaying() {
  const { currentTrack, thumbnail } = usePlayerStore();

  return (
    <Card className="p-5 flex flex-col items-center relative overflow-hidden min-h-[240px]">
      <div className="absolute inset-0"
        style={{ background: "radial-gradient(circle at 50% 40%, rgba(255,107,53,0.06) 0%, transparent 60%)" }} />
      <div className="relative flex flex-col items-center">
        <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-3">Now Playing</div>
        <div className="w-28 h-28 rounded-lg flex items-center justify-center mb-3"
          style={{
            background: thumbnail
              ? `center / cover no-repeat url(${thumbnail})`
              : "linear-gradient(135deg, #2a2018, #1a1210)",
            border: "1px solid var(--border-active)",
          }}>
          {!thumbnail && <Icon name="music_note" className="text-4xl text-text-muted" />}
        </div>
        <div className="text-text-primary text-[15px] font-semibold text-center max-w-full truncate">
          {currentTrack?.title ?? "—"}
        </div>
        <div className="text-text-muted text-[12px] mt-0.5">{currentTrack?.artist ?? "Open a game to start"}</div>
      </div>
    </Card>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/components/NowPlaying.tsx
git commit -m "feat(phase-1): add NowPlaying card with track art and info"
```

---

### Task 17: SearchBar component

**Files:**
- Create: `app/src/components/SearchBar.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { useEffect, useRef, useState } from "react";
import { Icon } from "./ui/Icon";
import { useUiStore } from "@/stores";
import { send } from "@/ipc/vibin-client";

export function SearchBar() {
  const [local, setLocal] = useState("");
  const { searchResults, isSearching, setSearching } = useUiStore();
  const debounce = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (debounce.current) clearTimeout(debounce.current);
    if (!local.trim()) return;
    setSearching(true);
    debounce.current = setTimeout(() => {
      send({ cmd: "search", query: local.trim() });
    }, 450);
    return () => { if (debounce.current) clearTimeout(debounce.current); };
  }, [local, setSearching]);

  return (
    <div className="relative">
      <div className="bg-bg-surface border border-border-subtle rounded-card px-4 py-2.5 flex items-center gap-3">
        <Icon name="search" className="text-text-muted" />
        <input
          type="text"
          value={local}
          onChange={(e) => setLocal(e.target.value)}
          placeholder="Search YouTube..."
          className="flex-1 bg-transparent outline-none text-text-primary text-[13px] placeholder:text-text-muted"
        />
        {local && (
          <button onClick={() => setLocal("")} className="text-text-muted hover:text-text-primary">
            <Icon name="close" />
          </button>
        )}
      </div>

      {local && (searchResults.length > 0 || isSearching) && (
        <div className="absolute left-0 right-0 top-full mt-2 bg-bg-surface border border-border-subtle rounded-card max-h-80 overflow-y-auto z-10">
          {isSearching && <div className="p-3 text-[12px] text-text-muted">Searching…</div>}
          {searchResults.map((r, i) => (
            <button
              key={i}
              onClick={() => {
                send({ cmd: "add_to_queue", title: r.title, artist: r.artist, tag: "search", play: true });
                setLocal("");
              }}
              className="w-full text-left px-3 py-2 flex items-center gap-3 hover:bg-bg-elevated"
            >
              <img src={r.thumb} className="w-10 h-10 rounded object-cover flex-shrink-0" />
              <div className="min-w-0">
                <div className="text-[13px] text-text-primary truncate">{r.title}</div>
                <div className="text-[11px] text-text-muted truncate">{r.artist}</div>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/components/SearchBar.tsx
git commit -m "feat(phase-1): add SearchBar with debounced YouTube search"
```

---

### Task 18: TrackList component (reused by Queue + Playlists)

**Files:**
- Create: `app/src/components/TrackList.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { Chip } from "./ui/Chip";
import type { Track } from "@/ipc/types";

interface Props {
  tracks: Track[];
  activeIndex?: number;
  onPlay: (index: number) => void;
  onRemove?: (index: number) => void;
  draggable?: boolean;
  onReorder?: (from: number, to: number) => void;
}

export function TrackList({ tracks, activeIndex, onPlay, onRemove, draggable, onReorder }: Props) {
  return (
    <div className="flex flex-col">
      <div className="grid grid-cols-[32px_1.3fr_1fr_0.7fr_48px] gap-3 px-3 py-2 text-[10px] uppercase tracking-[0.15em] text-text-muted border-b border-border-subtle">
        <span>#</span>
        <span>Title</span>
        <span>Artist</span>
        <span>Tag</span>
        <span></span>
      </div>
      {tracks.map((t, i) => (
        <div
          key={`${t.title}-${t.artist}-${i}`}
          draggable={draggable}
          onDragStart={(e) => e.dataTransfer.setData("text/plain", String(i))}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            const from = Number(e.dataTransfer.getData("text/plain"));
            onReorder?.(from, i);
          }}
          onDoubleClick={() => onPlay(i)}
          className={`
            grid grid-cols-[32px_1.3fr_1fr_0.7fr_48px] gap-3 px-3 py-2.5 items-center
            cursor-pointer border-b border-border-subtle hover:bg-bg-elevated
            ${i === activeIndex ? "bg-[color:var(--glow)]" : ""}
          `}
        >
          <span className="text-[11px] text-text-muted">{i + 1}</span>
          <span className={`text-[13px] truncate ${i === activeIndex ? "text-accent" : "text-text-primary"}`}>
            {t.title}
          </span>
          <span className="text-[12px] text-text-secondary truncate">{t.artist}</span>
          <span className="text-[11px]">
            {t.tag && <Chip>{t.tag}</Chip>}
          </span>
          {onRemove ? (
            <button
              onClick={(e) => { e.stopPropagation(); onRemove(i); }}
              className="text-text-muted hover:text-text-primary text-[14px]"
            >×</button>
          ) : <span />}
        </div>
      ))}
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/components/TrackList.tsx
git commit -m "feat(phase-1): add TrackList component with drag-to-reorder"
```

---

### Task 19: HomePage

**Files:**
- Create: `app/src/pages/HomePage.tsx`

- [ ] **Step 1: Create the page**

```tsx
import { useEffect, useState } from "react";
import { SearchBar }  from "@/components/SearchBar";
import { GameCard }   from "@/components/GameCard";
import { VibeCard }   from "@/components/VibeCard";
import { NowPlaying } from "@/components/NowPlaying";
import { Card }       from "@/components/ui/Card";
import { Icon }       from "@/components/ui/Icon";
import { send, subscribe } from "@/ipc/vibin-client";
import { useProfileStore } from "@/stores";
import type { RecTrack } from "@/ipc/types";

export function HomePage() {
  const { profile, history } = useProfileStore();
  const [recs, setRecs] = useState<RecTrack[]>([]);

  useEffect(() => {
    const unsub = subscribe((e) => {
      if (e.event === "recommendations") setRecs(e.tracks);
    });
    return unsub;
  }, []);

  const refreshRecs = () => {
    send({
      cmd: "get_recommendations",
      profile,
      history_titles: history.map((t) => `${t.artist}||${t.title}`.toLowerCase()),
    });
  };

  useEffect(() => {
    if (profile.tracks_played >= 3) refreshRecs();
    // Intentional empty deps: refresh only on mount
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="flex flex-col gap-4 p-5 overflow-y-auto">
      <SearchBar />

      <div className="grid grid-cols-[1fr_1.2fr] gap-4">
        <div className="flex flex-col gap-3">
          <GameCard />
          <VibeCard />
        </div>
        <NowPlaying />
      </div>

      {recs.length > 0 && (
        <section>
          <div className="flex items-center justify-between mb-2">
            <span className="text-[10px] uppercase tracking-[0.15em] text-text-secondary">For You</span>
            <button onClick={refreshRecs} className="text-text-muted hover:text-text-primary">
              <Icon name="refresh" />
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {recs.slice(0, 8).map((r, i) => (
              <Card
                key={i}
                onClick={() => send({ cmd: "add_to_queue", title: r.title, artist: r.artist, tag: r.tag, play: true })}
                className="p-3 cursor-pointer hover:border-border-active"
              >
                <div className="text-[13px] text-text-primary truncate">{r.title}</div>
                <div className="text-[11px] text-text-muted truncate">{r.artist}</div>
                <div className="text-[10px] text-accent mt-1 truncate">{r.reason}</div>
              </Card>
            ))}
          </div>
        </section>
      )}

      {history.length > 0 && (
        <section>
          <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-2">Recently Played</div>
          <div className="flex flex-col gap-1">
            {history.slice(0, 10).map((t, i) => (
              <div key={i}
                onClick={() => send({ cmd: "add_to_queue", title: t.title, artist: t.artist, tag: t.tag, play: true })}
                className="px-3 py-2 rounded hover:bg-bg-elevated cursor-pointer flex items-center gap-3">
                <Icon name="history" className="text-text-muted" />
                <div className="min-w-0">
                  <div className="text-[13px] text-text-primary truncate">{t.title}</div>
                  <div className="text-[11px] text-text-muted truncate">{t.artist}</div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/pages/HomePage.tsx
git commit -m "feat(phase-1): add HomePage with search, game/vibe/nowplaying, recs, history"
```

---

### Task 20: QueuePage

**Files:**
- Create: `app/src/pages/QueuePage.tsx`

- [ ] **Step 1: Create the page**

```tsx
import { TrackList } from "@/components/TrackList";
import { useQueueStore, useGameStore } from "@/stores";
import { send } from "@/ipc/vibin-client";

export function QueuePage() {
  const { tracks, currentIndex } = useQueueStore();
  const duckLevel = useGameStore((s) => s.duckLevel);
  const isDucked  = duckLevel < 0.5;

  return (
    <div className="flex flex-col p-5 overflow-y-auto">
      <header className="mb-4">
        <h1 className="text-[22px] font-bold tracking-wide text-text-primary">QUEUE</h1>
        <div className="h-[1px] bg-accent/40 my-2" />
        <div className="flex items-center justify-between">
          <span className="text-[10px] uppercase tracking-[0.15em] text-text-secondary">
            {tracks.length} tracks
          </span>
          {isDucked && (
            <div className="flex items-center gap-2 text-[10px] text-accent">
              <span className="w-1.5 h-1.5 rounded-full bg-accent animate-pulse" />
              DUCKING
            </div>
          )}
        </div>
      </header>

      <TrackList
        tracks={tracks}
        activeIndex={currentIndex}
        draggable
        onPlay={(i)         => send({ cmd: "play_index", index: i })}
        onReorder={(from,to)=> send({ cmd: "reorder_queue", from, to })}
      />
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/pages/QueuePage.tsx
git commit -m "feat(phase-1): add QueuePage with track list and ducking indicator"
```

---

### Task 21: PlaylistsPage

**Files:**
- Create: `app/src/pages/PlaylistsPage.tsx`

- [ ] **Step 1: Create the page**

```tsx
import { useState } from "react";
import { TrackList } from "@/components/TrackList";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useProfileStore } from "@/stores";
import { send, savePersisted } from "@/ipc/vibin-client";

export function PlaylistsPage() {
  const { liked, playlists, setPlaylists, setLiked } = useProfileStore();
  const [selected, setSelected] = useState<string>("liked");
  const [creating, setCreating] = useState(false);
  const [newName, setNewName]   = useState("");

  const createPlaylist = () => {
    if (!newName.trim()) return;
    const next = [...playlists, { id: crypto.randomUUID(), name: newName.trim(), tracks: [] }];
    setPlaylists(next);
    savePersisted("playlists", next);
    setNewName("");
    setCreating(false);
  };

  const current = selected === "liked"
    ? liked
    : playlists.find((p) => p.id === selected)?.tracks ?? [];

  const play = (i: number) => {
    send({ cmd: "play_playlist", tracks: current.slice(i).concat(current.slice(0, i)) });
  };

  return (
    <div className="flex flex-col p-5 overflow-y-auto">
      <header className="mb-4">
        <h1 className="text-[22px] font-bold tracking-wide text-text-primary">PLAYLISTS</h1>
        <div className="h-[1px] bg-accent/40 my-2" />
      </header>

      <div className="flex flex-wrap items-center gap-2 mb-4">
        <button
          onClick={() => setSelected("liked")}
          className={`px-3 py-1.5 rounded-chip text-[11px] uppercase tracking-[0.15em] border
            ${selected === "liked" ? "bg-[color:var(--glow)] text-accent border-border-active" : "border-border-subtle text-text-secondary"}`}
        >
          ♥ Liked ({liked.length})
        </button>
        {playlists.map((p) => (
          <button
            key={p.id}
            onClick={() => setSelected(p.id)}
            className={`px-3 py-1.5 rounded-chip text-[11px] uppercase tracking-[0.15em] border
              ${selected === p.id ? "bg-[color:var(--glow)] text-accent border-border-active" : "border-border-subtle text-text-secondary"}`}
          >
            {p.name} ({p.tracks.length})
          </button>
        ))}
        <Button variant="outline" onClick={() => setCreating(true)}>
          <Icon name="add" /> NEW
        </Button>
      </div>

      {creating && (
        <div className="flex items-center gap-2 mb-4">
          <input
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Playlist name..."
            className="bg-bg-surface border border-border-subtle rounded px-3 py-2 text-[13px] text-text-primary flex-1"
          />
          <Button variant="primary" onClick={createPlaylist}>Create</Button>
        </div>
      )}

      <TrackList
        tracks={current}
        onPlay={play}
        onRemove={(i) => {
          if (selected === "liked") {
            const next = liked.filter((_, j) => j !== i);
            setLiked(next);
            savePersisted("liked", next);
          } else {
            const next = playlists.map((p) =>
              p.id === selected ? { ...p, tracks: p.tracks.filter((_, j) => j !== i) } : p);
            setPlaylists(next);
            savePersisted("playlists", next);
          }
        }}
      />
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add app/src/pages/PlaylistsPage.tsx
git commit -m "feat(phase-1): add PlaylistsPage with liked + user playlists and track removal"
```

---

### Task 22: SettingsPage with VibeLockPicker

**Files:**
- Create: `app/src/components/VibeLockPicker.tsx`
- Create: `app/src/pages/SettingsPage.tsx`

- [ ] **Step 1: Create `VibeLockPicker.tsx`**

```tsx
import { Icon } from "./ui/Icon";
import { Card } from "./ui/Card";
import { useGameStore } from "@/stores";
import { send } from "@/ipc/vibin-client";
import type { VibeTier } from "@/ipc/types";

const OPTIONS: { tier: VibeTier; label: string; icon: string; desc: string }[] = [
  { tier: "low",  label: "AMBIENT",  icon: "nights_stay", desc: "Chill, low-energy" },
  { tier: "mid",  label: "FOCUSED",  icon: "psychology",  desc: "Balanced gameplay" },
  { tier: "high", label: "INTENSE",  icon: "bolt",        desc: "High-octane beats" },
];

export function VibeLockPicker() {
  const { vibeLock, setLock } = useGameStore();

  const pick = (tier: VibeTier | null) => {
    setLock(tier);
    send({ cmd: "set_vibe_lock", tier });
  };

  return (
    <Card className="p-4">
      <div className="flex items-center justify-between mb-3">
        <div>
          <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary">Vibe Lock</div>
          <div className="text-[11px] text-text-muted mt-1">
            Pin a vibe tier to disable auto-adaptation.
          </div>
        </div>
        {vibeLock && (
          <button onClick={() => pick(null)} className="text-[11px] text-accent hover:brightness-110">
            CLEAR
          </button>
        )}
      </div>
      <div className="grid grid-cols-3 gap-2">
        {OPTIONS.map((o) => (
          <button
            key={o.tier}
            onClick={() => pick(o.tier)}
            className={`
              p-3 rounded-card border transition-all flex flex-col items-center gap-1
              ${vibeLock === o.tier
                ? "bg-[color:var(--glow)] border-border-active"
                : "border-border-subtle hover:border-border-active"}
            `}
          >
            <Icon name={o.icon} filled className={vibeLock === o.tier ? "text-accent" : "text-text-secondary"} />
            <div className={`text-[11px] font-semibold tracking-wide ${vibeLock === o.tier ? "text-accent" : "text-text-primary"}`}>
              {o.label}
            </div>
            <div className="text-[10px] text-text-muted text-center">{o.desc}</div>
          </button>
        ))}
      </div>
    </Card>
  );
}
```

- [ ] **Step 2: Create `SettingsPage.tsx`**

```tsx
import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Slider } from "@/components/ui/Slider";
import { VibeLockPicker } from "@/components/VibeLockPicker";
import { usePlayerStore, useProfileStore } from "@/stores";
import { send, savePersisted } from "@/ipc/vibin-client";

const GENRES = [
  "tactical_shooter", "battle_royale", "action_rpg", "open_world_rpg",
  "chill_simulation", "racing", "horror", "sports",
];

export function SettingsPage() {
  const { volume, shuffle, repeat } = usePlayerStore();
  const { customGames, setCustomGames } = useProfileStore();
  const [exe, setExe]     = useState("");
  const [genre, setGenre] = useState(GENRES[0]);

  const addGame = () => {
    if (!exe.trim()) return;
    const clean = exe.trim();
    const name  = clean.replace(/\.exe$/i, "");
    const next  = [...customGames, { exe: clean, name, genre }];
    setCustomGames(next);
    savePersisted("custom-games", next);
    send({ cmd: "add_custom_game", exe: clean, name, genre });
    setExe("");
  };

  return (
    <div className="flex flex-col p-5 overflow-y-auto gap-4">
      <header>
        <h1 className="text-[22px] font-bold tracking-wide text-text-primary">SETTINGS</h1>
        <div className="h-[1px] bg-accent/40 my-2" />
      </header>

      <div className="grid grid-cols-2 gap-4">

        {/* LEFT */}
        <div className="flex flex-col gap-4">
          <Card className="p-4">
            <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-3">Audio Control</div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-[12px] text-text-primary">Master Volume</span>
              <span className="text-[12px] text-accent">{volume}%</span>
            </div>
            <Slider
              value={volume / 100}
              onChange={(v) => usePlayerStore.getState().set({ volume: Math.round(v * 100) })}
              onCommit={(v) => send({ cmd: "set_volume", volume: Math.round(v * 100) })}
            />
          </Card>

          <Card className="p-4">
            <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-3">Playback Modes</div>
            <div className="flex items-center justify-between mb-3">
              <div>
                <div className="text-[13px] text-text-primary font-medium">Shuffle</div>
                <div className="text-[11px] text-text-muted">Randomize queue order</div>
              </div>
              <button
                onClick={() => send({ cmd: "toggle_shuffle" })}
                className={`w-10 h-10 rounded-btn flex items-center justify-center border ${shuffle ? "border-border-active text-accent bg-[color:var(--glow)]" : "border-border-subtle text-text-muted"}`}
              >
                <Icon name="shuffle" />
              </button>
            </div>
            <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-2">Repeat Mode</div>
            <div className="flex gap-2">
              {(["off", "all", "one"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => send({ cmd: "set_repeat", mode: m })}
                  className={`flex-1 py-2 rounded-btn text-[11px] uppercase tracking-[0.15em] border
                    ${repeat === m ? "bg-[color:var(--glow)] border-border-active text-accent" : "border-border-subtle text-text-secondary"}`}
                >
                  {m}
                </button>
              ))}
            </div>
          </Card>

          <VibeLockPicker />
        </div>

        {/* RIGHT */}
        <div className="flex flex-col gap-4">
          <Card className="p-4">
            <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-3">Add Custom Game</div>
            <div className="flex flex-col gap-2">
              <input
                value={exe}
                onChange={(e) => setExe(e.target.value)}
                placeholder="process_name.exe"
                className="bg-bg-elevated border border-border-subtle rounded px-3 py-2 text-[13px] text-text-primary"
              />
              <select
                value={genre}
                onChange={(e) => setGenre(e.target.value)}
                className="bg-bg-elevated border border-border-subtle rounded px-3 py-2 text-[13px] text-text-primary"
              >
                {GENRES.map((g) => (
                  <option key={g} value={g}>{g.replaceAll("_", " ").toUpperCase()}</option>
                ))}
              </select>
              <Button variant="primary" onClick={addGame}>Add Game</Button>
            </div>
            {customGames.length > 0 && (
              <div className="mt-3 flex flex-col gap-1">
                {customGames.map((g, i) => (
                  <div key={i} className="flex items-center justify-between text-[12px] text-text-secondary">
                    <span>{g.exe}</span>
                    <span className="text-text-muted text-[10px]">{g.genre}</span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add app/src/components/VibeLockPicker.tsx app/src/pages/SettingsPage.tsx
git commit -m "feat(phase-1): add SettingsPage with VibeLockPicker, volume, modes, custom games"
```

---

### Task 23: Wire `App.tsx` — bootstrap, event subscription, routing

**Files:**
- Modify: `app/src/App.tsx`

- [ ] **Step 1: Replace `App.tsx`**

```tsx
import { useEffect } from "react";
import { TitleBar }  from "./components/TitleBar";
import { Sidebar }   from "./components/Sidebar";
import { PlayerBar } from "./components/PlayerBar";
import { HomePage }       from "./pages/HomePage";
import { QueuePage }      from "./pages/QueuePage";
import { PlaylistsPage }  from "./pages/PlaylistsPage";
import { SettingsPage }   from "./pages/SettingsPage";
import { subscribe, send, loadPersisted } from "./ipc/vibin-client";
import { handleEvent } from "./ipc/dispatch";
import { useUiStore, useProfileStore } from "./stores";
import type { Track, Playlist, CustomGame, Profile } from "./ipc/types";

export default function App() {
  const activePage = useUiStore((s) => s.activePage);
  const { setLiked, setPlaylists, setHistory, setCustomGames, setProfile } = useProfileStore();

  useEffect(() => {
    // Subscribe to Python events
    const unsub = subscribe(handleEvent);

    // Load persisted data, then request backend state
    (async () => {
      const [liked, playlists, history, customGames, profile] = await Promise.all([
        loadPersisted<Track[]>("liked"),
        loadPersisted<Playlist[]>("playlists"),
        loadPersisted<Track[]>("history"),
        loadPersisted<CustomGame[]>("custom-games"),
        loadPersisted<Profile>("profile"),
      ]);
      setLiked(liked ?? []);
      setPlaylists(playlists ?? []);
      setHistory(history ?? []);
      setCustomGames(customGames ?? []);
      setProfile(profile ?? { artists: {}, tags: {}, tracks_played: 0, last_updated: 0 });

      send({ cmd: "get_state" });
    })();

    return unsub;
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="h-screen w-screen flex flex-col bg-bg-base">
      <TitleBar />
      <div className="flex-1 flex min-h-0">
        <Sidebar />
        <main className="flex-1 min-w-0 flex flex-col">
          {activePage === "home"      && <HomePage />}
          {activePage === "queue"     && <QueuePage />}
          {activePage === "playlists" && <PlaylistsPage />}
          {activePage === "settings"  && <SettingsPage />}
        </main>
      </div>
      <PlayerBar />
    </div>
  );
}
```

- [ ] **Step 2: Run the app end-to-end**

Run: `npm run dev` (from root).
Expected: Electron window opens, Python backend starts, UI shows all 4 pages accessible via sidebar. Open a known game (or send a test command via DevTools) to see game_change propagate. No console errors.

- [ ] **Step 3: Commit**

```bash
git add app/src/App.tsx
git commit -m "feat(phase-1): wire App with routing, event subscription, persisted data load"
```

---

### Task 24: GSAP entrance animations

**Files:**
- Create: `app/src/hooks/useFadeIn.ts`
- Modify: `app/src/pages/HomePage.tsx`
- Modify: `app/src/pages/QueuePage.tsx`
- Modify: `app/src/pages/PlaylistsPage.tsx`
- Modify: `app/src/pages/SettingsPage.tsx`

- [ ] **Step 1: Create the hook**

```ts
import { useEffect, useRef } from "react";
import { gsap } from "gsap";

export function useFadeIn<T extends HTMLElement = HTMLDivElement>(delay = 0) {
  const ref = useRef<T | null>(null);
  useEffect(() => {
    if (!ref.current) return;
    gsap.fromTo(
      ref.current,
      { opacity: 0, y: 10 },
      { opacity: 1, y: 0, duration: 0.35, ease: "power2.out", delay }
    );
  }, [delay]);
  return ref;
}
```

- [ ] **Step 2: Apply to HomePage**

In `HomePage.tsx`, replace the outer `<div>` with:

```tsx
import { useFadeIn } from "@/hooks/useFadeIn";
// …
const ref = useFadeIn();
return (
  <div ref={ref} className="flex flex-col gap-4 p-5 overflow-y-auto">
    {/* …existing children… */}
  </div>
);
```

Do the same for `QueuePage.tsx`, `PlaylistsPage.tsx`, `SettingsPage.tsx` — add `const ref = useFadeIn();` and `<div ref={ref} …>` on the outer wrapper.

- [ ] **Step 3: Verify animations**

Run: `npm run dev`. Click between pages in the sidebar.
Expected: Each page fades in with a small upward slide.

- [ ] **Step 4: Commit**

```bash
git add app/src/hooks/ app/src/pages/
git commit -m "feat(phase-1): add GSAP fade-in entrance animation on page transitions"
```

---

### Task 25: E2E smoke test (Playwright)

**Files:**
- Create: `tests/e2e/playwright.config.ts`
- Create: `tests/e2e/smoke.spec.ts`

**Context:** Playwright can drive an Electron app via `electron.launch`. We verify the app boots, all 4 pages are reachable, and no console errors are logged.

- [ ] **Step 1: Create `tests/e2e/playwright.config.ts`**

```ts
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  timeout: 60_000,
  retries: 0,
  reporter: "list",
  use: { trace: "retain-on-failure" },
});
```

- [ ] **Step 2: Create `tests/e2e/smoke.spec.ts`**

```ts
import { test, expect, _electron as electron } from "@playwright/test";
import path from "path";

test("Vibin boots and sidebar navigation works", async () => {
  const app = await electron.launch({
    args: [path.join(__dirname, "..", "..")],
    env: { ...process.env, VIBIN_DEV: "" },
  });

  const window = await app.firstWindow();
  await window.waitForLoadState("domcontentloaded");

  // Wait for React root
  await window.waitForSelector("#root");

  // Sidebar has 4 nav buttons
  const navs = await window.locator("nav button").count();
  expect(navs).toBeGreaterThanOrEqual(4);

  // Switch to queue
  await window.locator('nav button[title="QUEUE"]').click();
  await expect(window.locator("h1")).toHaveText("QUEUE");

  // Switch to playlists
  await window.locator('nav button[title="PLAYLISTS"]').click();
  await expect(window.locator("h1")).toHaveText("PLAYLISTS");

  // Switch to settings
  await window.locator('nav button[title="SETTINGS"]').click();
  await expect(window.locator("h1")).toHaveText("SETTINGS");

  await app.close();
});
```

- [ ] **Step 3: Build the app first so Playwright can run against production bundle**

Run: `npm run build:app`
Expected: Vite produces `app/dist/` with `index.html` and JS assets.

- [ ] **Step 4: Run the smoke test**

Run: `npx playwright test -c tests/e2e/playwright.config.ts`
Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add tests/e2e/
git commit -m "test(phase-1): add Playwright smoke test for app boot and navigation"
```

---

### Task 26: Cleanup — delete v1 vanilla JS UI and `vibe_matcher.py`

**Files:**
- Delete: `renderer/`
- Delete: `python/vibe_matcher.py`

**Context:** The new React renderer is the only UI. The old vanilla JS files are unused now and will cause confusion if left behind.

- [ ] **Step 1: Confirm the new app is working**

Run `npm run dev` one more time. Verify:
- App boots, React UI appears.
- All 4 sidebar pages are reachable.
- A running game is detected → `game_change` propagates to GameCard.
- VibeCard shows the auto-derived tier and updates when energy rises.

- [ ] **Step 2: Delete old renderer and vibe_matcher**

Run:
```bash
rm -rf renderer
rm python/vibe_matcher.py
rm -rf python/__pycache__
```

- [ ] **Step 3: Verify no references remain**

Run: Grep for `vibe_matcher` and `renderer/`.
Expected: no matches in `electron/`, `app/`, or `python/` sources (aside from docs).

- [ ] **Step 4: Run the full build to confirm packaging still works**

Run: `npm run build`
Expected: Installer produced in `dist/app/`, no errors.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore(phase-1): remove legacy vanilla JS renderer and vibe_matcher.py"
```

---

## Phase 1 Exit Criteria

- [ ] React + Vite + TS scaffold runs inside Electron (dev + prod).
- [ ] Warm dark design tokens applied via Tailwind.
- [ ] All 4 pages (Home, Queue, Playlists, Settings) render and navigate.
- [ ] No manual mood picker in the UI.
- [ ] `VibeEngine.derive_tier(energy)` produces a low/mid/high tier. VibeLock overrides energy.
- [ ] `VibeCard` displays the current tier; updates when `vibe_changed` events fire.
- [ ] `VibeLockPicker` in Settings pins/unpins the tier.
- [ ] Game detection, ducking, conversation awareness, Last.fm tag queue building, Last.fm recommendations, VLC playback via old protocol — all still work.
- [ ] pytest passes for `test_vibe_engine.py` and `test_audio_monitor_energy.py`.
- [ ] Playwright smoke test passes.
- [ ] No references to `vibe_matcher.py` or the old `renderer/` directory remain.

---

## Notes for Future Phases

- **Phase 2** will replace the stdin/stdout protocol with FastAPI + WebSocket, leaving the React code largely unchanged (only `vibin-client.ts` is rewritten to speak HTTP/WebSocket instead of `ipcRenderer`).
- **Phase 3** will introduce the `AudioEngine` React component and move VLC playback to the browser. At that point `playback_engine.py` shrinks to pure scheduling logic.
- **Phase 4** adds hysteresis to `VibeEngine.derive_tier()` so tier transitions are smooth (10-second dwell), and surfaces tier-change history in the UI.
