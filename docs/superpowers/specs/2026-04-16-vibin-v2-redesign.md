# Vibin v2 — Design Spec

**Status:** Draft
**Date:** 2026-04-16
**Owner:** Aakash

## 1. Overview

Vibin is an adaptive desktop music companion for gamers. It detects the game currently being played and matches music to the game's genre and the user's **realtime gameplay intensity** — no manual mood picking required. It also adjusts playback in real-time based on in-game audio events (ducking music during gunfights, auto-pausing during extended conversations, resuming when quiet).

**Zero-friction promise:** The user never has to tell Vibin what they feel like listening to. The game genre, the smoothed energy of game audio, and the user's learned preferences together determine the vibe.

A working v1 exists (Electron + vanilla JS renderer, Python backend as child process, VLC playback). v2 is a phased rebuild that migrates the frontend to React + Vite, the backend to FastAPI + WebSocket, and playback to HTML5 `<audio>` — while adding new adaptive intelligence, a deeper preference model, and a fresh visual identity.

**Quality-first:** We take time to get the architecture, design system, and code quality right. Each phase ends with a working, shippable app.

## 2. Goals

- **Preserve** what works in v1: game detection, audio ducking, conversation awareness, Last.fm tag-based queue building, personalized Last.fm recommendations, crossfades, prefetch/cache.
- **Remove** the manual mood picker. Vibe is derived automatically from `(game_genre, realtime_energy, preferences)`. A "Lock vibe" override exists in Settings for users who want to pin a specific tier.
- **Modernize** the stack: React + Vite frontend, FastAPI + WebSocket backend, HTML5 `<audio>` playback, Web Audio GainNodes for volume control.
- **Replace** the existing visual identity (sci-fi terminal / lime-green) with a warm dark theme (amber/orange accents, cozy, long-session friendly).
- **Add** a deeper per-game preference model and unique features (voice DJ, squad sync, game-moment soundtracks, streaming overlay).
- **Keep** the door open for future monetization (freemium, subscription) without over-engineering for it now.

## 3. Non-Goals

- Web app / mobile app. Desktop Windows first; macOS/Linux are out of scope for v2.
- Account system, cloud sync, or payments in this phase.
- Beat-matched transitions (requires BPM analysis; deferred as a future enhancement).
- Spotify integration (Spotify's recommendation API is deprecated).

## 4. Architecture

### 4.1 System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                       Electron Shell                             │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │             React + Vite (Renderer)                         │ │
│  │  ┌──────────┐   ┌──────────────┐   ┌─────────────────────┐ │ │
│  │  │ UI Layer │   │ AudioEngine  │   │  Zustand Stores     │ │ │
│  │  │ (GSAP)   │   │ (HTML5+Web   │   │  (player, queue,    │ │ │
│  │  │          │   │  Audio)      │   │   game, ui, etc.)   │ │ │
│  │  └──────────┘   └──────────────┘   └─────────────────────┘ │ │
│  └───────────────────────────┬────────────────────────────────┘ │
│                              │ HTTP + WebSocket                  │
│  ┌───────────────────────────▼────────────────────────────────┐ │
│  │              Electron Main Process                          │ │
│  │  - Window management (frameless, custom controls)           │ │
│  │  - Settings / data persistence (userData JSON files)        │ │
│  │  - Spawns FastAPI backend child process                     │ │
│  │  - Forwards media keys to renderer via IPC                  │ │
│  └───────────────────────────┬────────────────────────────────┘ │
└──────────────────────────────┼──────────────────────────────────┘
                               │ spawns
┌──────────────────────────────▼──────────────────────────────────┐
│                   FastAPI Backend (Python)                       │
│                                                                  │
│  ┌───────────────┐  ┌──────────────┐  ┌─────────────────┐      │
│  │ GameDetector  │  │ VibeEngine   │  │  Recommender    │      │
│  │ (psutil poll) │  │ (tag map +   │  │  (Last.fm)      │      │
│  │               │  │  energy)     │  │                 │      │
│  └───────────────┘  └──────────────┘  └─────────────────┘      │
│  ┌───────────────┐  ┌──────────────┐  ┌─────────────────┐      │
│  │ AudioMonitor  │  │ StreamResolvr│  │ PreferenceModel │      │
│  │ (soundcard    │  │ (yt-dlp)     │  │ (weighted taste │      │
│  │  loopback)    │  │              │  │  over time)     │      │
│  └───────────────┘  └──────────────┘  └─────────────────┘      │
│                                                                  │
│  ┌────────────────────────────────────────────────────────┐    │
│  │   App orchestrator — routes events, WebSocket manager  │    │
│  └────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────┘
```

### 4.2 Communication Protocol

| Transport | Use | Example |
|---|---|---|
| HTTP REST | Request/response actions where the caller needs a response (config changes, searches, data fetches) | `POST /api/vibe-lock`, `GET /api/stream-url` |
| WebSocket | Bidirectional real-time events: server-pushed (duck, game change) and fire-and-forget commands (play/pause, skip) | `duck`, `game_change`, `play_pause` |
| Electron IPC | Renderer ↔ Main only | media keys, settings persistence |

**Why the split:** REST is for actions where the renderer needs a returned value (search results, stream URL, recommendations). WebSocket is for low-latency transport commands that only need state echo (play_pause echoes via `playing_state` event) and for server-initiated events. This mirrors v1's stdin-commands-plus-event-stream model cleanly.

Backend binds to `127.0.0.1` on a port chosen at startup (requested from OS to avoid conflicts). Main process captures the port from FastAPI's startup output and passes it to the renderer via environment variable or IPC handshake. Never exposed externally.

### 4.3 Module Responsibilities

**Frontend (React):**

| Module | Responsibility |
|---|---|
| `App` | Root, providers, router |
| `TitleBar` | Frameless window controls (minimize/maximize/close) |
| `Sidebar` | Navigation: Home, Queue, Playlists, Settings |
| `PlayerBar` | Bottom bar: track info, play controls, seek, volume |
| `AudioEngine` | Headless. Two `<audio>` elements + Web Audio GainNodes for crossfade and ducking |
| `HomePage` | Search, game card, auto-derived vibe card (display-only), now playing, recommendations, history |
| `QueuePage` | Draggable track list |
| `PlaylistsPage` | Liked songs + user playlists |
| `SettingsPage` | Volume, shuffle/repeat, vibe lock (pin tier), genre mapping, custom games |

**State (Zustand):**

| Store | State |
|---|---|
| `playerStore` | isPlaying, currentTrack, position, duration, volume, shuffle, repeat |
| `queueStore` | tracks[], currentIndex, failedIndices |
| `gameStore` | detectedGame, currentVibe (auto-derived: low/mid/high), energyLevel, duckLevel, vibeLock (nullable tier override) |
| `connectionStore` | wsConnected, backendReady |
| `uiStore` | activePage, searchQuery, searchResults |
| `profileStore` | likedTracks, playlists, history, preferences |

**Backend (Python):**

| Module | Responsibility | Change from v1 |
|---|---|---|
| `game_detector.py` | psutil process scanning, game identification | Events routed to FastAPI event bus instead of Python callbacks |
| `vibe_engine.py` | `(genre, energy_level, preferences)` → Last.fm tag selection, queue building. Energy drives vibe tier (low/mid/high). | Renamed from `vibe_matcher.py`. Mood dimension removed. `VIBE_MAP` restructured to `genre → { low, mid, high }`. |
| `audio_monitor.py` | `soundcard` loopback capture, smoothed peak → duck scalar | Same logic. Emits events to WebSocket manager |
| `stream_resolver.py` | `yt-dlp` search + stream URL extraction, prefetch cache | Extracted from `playback_engine.py`. Exposed via REST endpoints |
| `recommender.py` | Last.fm `artist.getSimilar`, `track.getSimilar`, `tag.getTopTracks` | Same logic, exposed via REST |
| `preference_model.py` (NEW) | Weighted like/dislike/skip tracking, per-game profiles | New module |
| `app.py` | FastAPI app, WebSocket manager, module orchestration | Replaces `main.py`'s `VibnApp` class |

## 5. API Contract

### 5.1 REST Endpoints

```
POST /api/vibe-lock         { tier: "high" | "mid" | "low" | null }   # null clears the lock
POST /api/search            { query: "string" }          → { results: [...] }
POST /api/custom-game       { exe, name, genre }
POST /api/like              { title, artist }
POST /api/dislike           { title, artist }
GET  /api/recommendations                                → { tracks, is_fallback }
GET  /api/stream-url?title=&artist=                      → { url, duration_ms, thumbnail }
GET  /api/state                                          → full state snapshot
POST /api/restore-prefs     { vibe_lock, shuffle, repeat, volume, custom_games }
```

### 5.2 WebSocket Events (server → client)

```
game_change      { name, genre }
game_stop        { }
duck             { scalar: 0.3 }               (~20 Hz during ducking)
restore          { volume: 100 }
auto_pause       { }
auto_resume      { }
queue_update     { queue: [...] }
recommendations  { tracks: [...], is_fallback }
vibe_changed     { tier: "low" | "mid" | "high", energy: 0.72, locked: false }
energy_update    { level: 0.0 - 1.0 }          (~1 Hz sampled energy signal)
```

### 5.3 WebSocket Events (client → server)

```
play_pause       { }
next_track       { }
prev_track       { }
play_index       { index }
seek             { position }
set_volume       { volume }
toggle_shuffle   { }
set_repeat       { mode }
reorder_queue    { from, to }
add_to_queue     { title, artist, tag, play }
play_playlist    { tracks }
```

## 6. Audio Engine (Browser-Side)

### 6.1 Architecture

Two HTML5 `<audio>` elements, `playerA` and `playerB`, alternate across track boundaries. Each feeds into a Web Audio API `GainNode` for volume control. All gains multiply into a master gain that connects to `destination`.

```
playerA ──► GainNode(fadeGainA) ─┐
                                  ├──► GainNode(master = volume × duck) ──► destination
playerB ──► GainNode(fadeGainB) ─┘
```

**Final audible volume:**
```
volume = masterVolume * duckScalar * fadeGain
```

### 6.2 Track Transition

1. User plays track or track ends → request stream URL for next track via `GET /api/stream-url`.
2. Assign URL to inactive `<audio>.src` → browser buffers.
3. Fade active element's `fadeGain` from 1.0 → 0.0 over 200ms.
4. Stop active element, swap `activePlayer` pointer.
5. Call `play()` on new active element.
6. Fade new element's `fadeGain` from 0.0 → 1.0 over 150ms.

### 6.3 Prefetching

When track N starts playing:
- Request stream URL for N+1 (set on inactive `<audio>.src` immediately → browser pre-buffers).
- Request stream URL for N+2 (kept in JS cache for instant `<audio>.src` assignment at transition time).

Because N+1 is already loaded on the inactive `<audio>` by the time the transition begins, step 2 of the track transition (6.2) is effectively a no-op when prefetching succeeded; on prefetch miss, the renderer fetches the stream URL synchronously at transition time and accepts a small buffering delay.

Python's `StreamResolver` has its own prefetch/cache (page URLs + stream URLs), so repeated requests hit memory, not yt-dlp.

### 6.4 Ducking

Python's `AudioMonitor` emits `duck { scalar }` events over WebSocket at ~20 Hz. Renderer smooths incoming scalar with a one-pole IIR filter (same technique as v1) and applies it to the master gain.

### 6.5 Conversation Awareness

Entirely driven by backend state machine (preserved from v1):
- Sustained duck for ≥ 8 seconds → server sends `auto_pause`.
- Renderer pauses `<audio>`, shows non-intrusive indicator.
- Duck ends → server waits 1.5s grace, sends `auto_resume`.
- Renderer resumes playback with fade-in.

## 7. Design System

### 7.1 Color Tokens

| Token | Value | Usage |
|---|---|---|
| `--bg-base` | `#121212` | App background |
| `--bg-surface` | `#1a1a1a` | Cards, panels |
| `--bg-elevated` | `#242424` | Hover states, modals |
| `--accent-primary` | `#ff6b35` | Buttons, active states, progress bars |
| `--accent-warm` | `#f7c948` | Secondary highlights, gradients |
| `--text-primary` | `#e8e8e8` | Headings, important text |
| `--text-secondary` | `#888888` | Labels, descriptions |
| `--text-muted` | `#555555` | Disabled, very low emphasis |
| `--glow` | `rgba(255,107,53,0.12)` | Hover backgrounds, ambient lighting |
| `--border-subtle` | `rgba(255,255,255,0.06)` | Card edges |
| `--border-active` | `rgba(255,107,53,0.3)` | Active state edges |

### 7.2 Typography

- Font family: Inter (fallback: system-ui, -apple-system, Segoe UI)
- Base size: 14px
- Headings: 600 / 700 weight
- Body: 400 / 500 weight
- Labels: 10-11px, uppercase, 1.5px letter-spacing

### 7.3 Radii & Spacing

- Cards: 12px radius
- Buttons: 8px radius
- Chips/tags: 6px radius
- Base spacing unit: 4px (gaps 4/8/12/16/20/24/32)

### 7.4 Visual Principles

- Soft radial glows behind focal elements (no hard neon)
- Minimal borders — depth comes from surface hierarchy
- Orange→gold gradient reserved for progress bars and key active elements
- Native emoji for vibe tier icons (cross-platform, zero deps)
- GSAP for entrance animations and micro-interactions only (not continuous animation)

## 8. Phased Roadmap

Each phase produces a working, shippable app.

### Phase 1 — Frontend Migration + Auto-Vibe Core
**Goal:** Vanilla JS → React + Vite with new warm dark UI. Auto-vibe derivation (game + energy → tier) ships from day one since there's no mood picker to fall back on. Backend stays as v1 child process for now.

- Scaffold React + Vite + Tailwind inside Electron
- Build design system primitives (tokens, Button, Card, Chip, Slider, Icon)
- Port pages: Home, Queue, Playlists, Settings (no MoodPicker)
- Restructure `VIBE_MAP` in existing Python: `genre → { low, mid, high }`. Drop mood dimension.
- `VibeEngine` derives tier from `AudioMonitor` smoothed energy (60s rolling window) + game genre. Tier changes rebuild the future portion of the queue, not the currently playing track.
- Add `VibeLock` control on Settings page (pin a tier; disables auto-adaptation)
- Zustand stores, GSAP entrance animations
- Temporary adapter: renderer talks to existing Python protocol via a thin IPC wrapper in Electron main

**Exit criteria:** Feature-parity with v1 (minus mood picker), new visual identity, auto-vibe works, vibe lock works, no functional regressions.

### Phase 2 — Backend Migration
**Goal:** Child process → FastAPI + WebSocket.

- Create FastAPI app, WebSocket manager, Pydantic models for validation
- Extract `stream_resolver.py` from `playback_engine.py`
- Port all stdin commands to REST/WebSocket
- Electron main spawns FastAPI, waits for health endpoint, passes port to renderer
- Renderer replaces Electron-IPC adapter with direct HTTP + WebSocket client

**Exit criteria:** No more stdin/stdout JSON; clean API boundaries; all Phase 1 features work over new transport.

### Phase 3 — Playback Migration
**Goal:** VLC → HTML5 `<audio>` with Web Audio GainNodes.

- Build `AudioEngine` React component (dual `<audio>` + GainNodes)
- Python's `/api/stream-url` endpoint for on-demand resolution
- Ducking via WebSocket `duck` events → GainNode scalar
- Remove `python-vlc` dep; `playback_engine.py` shrinks to pure logic (no VLC state)

**Exit criteria:** No VLC dependency, smooth crossfades, ducking still works, conversation awareness still works.

### Phase 4 — Vibe Adaptation Refinement
**Goal:** Polish the auto-vibe logic with smarter transitions.

- Smoothed energy feeds a hysteresis layer to avoid oscillation between tiers (e.g., 10-second dwell requirement before switching)
- Per-game-genre energy calibration (intense racing ≠ intense RPG)
- Vibe tier change triggers a graceful partial queue rebuild rather than an instant full swap
- Expose tier-change history in the UI ("Shifted to INTENSE at 14:32") for transparency

**Exit criteria:** Vibe transitions feel smooth, not twitchy. User can see why the vibe changed.

### Phase 5 — Deeper Preference Model
**Goal:** Feedback actually shapes recommendations.

- New `preference_model.py` tracks implicit (skip-rate, listen-through) and explicit (like, dislike) signals per (artist, tag, game)
- Explicit dislike button in PlayerBar
- Per-game preference profiles: the user's FPS vibe ≠ RPG vibe
- Weighted scoring integrated into `recommender.py`

**Exit criteria:** Recommendations visibly personalize over time; per-game profiles differ.

### Phase 6 — Unique Features
**Goal:** Hooks competitors don't have.

- **Voice DJ mode** (opt-in): short TTS-generated transitions between tracks tied to game state
- **Squad sync**: LAN-based vibe/playlist sharing for friends playing the same game
- **Game-moment soundtracks**: save the last N minutes of playback as a playlist tied to a clipped match moment
- **Twitch/OBS overlay**: local HTTP endpoint renderer exposes as a browser source for streamers

**Exit criteria:** At least 2 of the 4 features shipped and usable.

## 9. Testing Strategy

- **Python:** pytest. Unit tests for pure logic (`VibeEngine`, `Recommender`, `PreferenceModel`). Mock Last.fm and yt-dlp. Integration tests for FastAPI endpoints using `httpx`.
- **React:** Vitest + React Testing Library. Component tests for `PlayerBar`, `AudioEngine`. Design system snapshot tests.
- **E2E:** Playwright driving the packaged Electron app. Golden path: boot → detect game → play queue → skip → like → vibe tier shifts from mid → high → ducking triggers → conversation awareness.
- **Manual verification:** network-dependent code (yt-dlp, Last.fm).

## 10. Error Handling

Non-negotiable: **nothing crashes the UI.**

| Boundary | Strategy |
|---|---|
| Last.fm API | Graceful fallback to defaults; never blocks UI |
| yt-dlp failure | Mark track index failed, skip to next (v1 behavior preserved) |
| WebSocket disconnect | Exponential backoff reconnect; "reconnecting" indicator |
| Python crash | Main process detects exit, restarts backend, renderer shows "backend restarting" state |
| `<audio>` element error | AudioEngine requests next stream URL, retries once, then skips |
| Invalid input | Pydantic models validate at FastAPI boundary |

Backend errors surface as non-intrusive toast notifications; never modal blocks.

## 11. Open Questions

- **Telemetry / analytics:** Not planned for v2, but anonymous usage stats might inform future roadmap. Deferred decision.
- **Auto-update:** Electron-updater can be added when there's a first real release to update from. Not in scope for v2 build-out.

## 12. Out of Scope (Captured for Later)

- Beat-matched transitions (requires BPM detection)
- User accounts / cloud sync
- Payments / subscription
- macOS / Linux builds
- Mobile companion
- Twitch/OBS overlay beyond a local HTTP endpoint (no Twitch OAuth, no stream chat integration)
