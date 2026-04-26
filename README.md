# Vibein

Vibein detects what game you're playing and queues up music that matches the vibe — automatically. High-energy fight? Drum and bass. Chill farming game? Lo-fi. Cutscene with dialogue? Music ducks and pauses itself, then resumes when it's clear.

Recommendations pull from your Last.fm listening history, so the more you've scrobbled, the more personal it gets.

> **Windows only.** Uses Windows audio APIs to monitor game volume in real time.

---

## What you need before starting

- **Windows 10 or 11**
- **[VLC](https://www.videolan.org/vlc/)** installed at the default location (`C:\Program Files\VideoLAN\VLC\`)
- **[Node.js](https://nodejs.org/)** 18 or newer
- **[Python](https://www.python.org/downloads/)** 3.11 or newer
- **[yt-dlp](https://github.com/yt-dlp/yt-dlp#installation)** — add it to your PATH after installing
- A **[Last.fm](https://www.last.fm/)** account + a free API key (takes 2 minutes, see below)

---

## 1. Get a Last.fm API key

1. Log in at [last.fm/api/account/create](https://www.last.fm/api/account/create)
2. Fill in any app name (e.g. `vibin`) and click **Submit**
3. Copy the **API key** — you'll need it in step 4

---

## 2. Install dependencies

```bash
# From the root of this repo:
npm install
cd app && npm install && cd ..

# Python packages:
pip install requests python-dotenv yt-dlp python-vlc psutil pycaw comtypes
```

---

## 3. Add your Last.fm API key

Create a file at `python/.env` with this content:

```
LFM_API_KEY=your_api_key_here
```

Replace `your_api_key_here` with the key you copied in step 1.

---

## 4. Run the app

```bash
npm run dev
```

That's it. The app opens. Start a supported game and Vibein will detect it and start queuing music within a few seconds.

---

## Supported games

| Game | Genre |
|---|---|
| Valorant, CS:GO, CS2 | Tactical shooter |
| Apex Legends, Fortnite, PUBG | Battle royale |
| Elden Ring, Dark Souls III, Sekiro, Hogwarts Legacy | Action RPG |
| Cyberpunk 2077, The Witcher 3, RDR2, Skyrim SE | Open world RPG |
| Stardew Valley, Cities: Skylines, The Sims 4, Animal Crossing | Chill / simulation |
| Forza Horizon 5, F1 25, NFS Unbound | Racing |
| Resident Evil 2, Phasmophobia, Alan Wake 2 | Horror |
| EA FC 24/25, NBA 2K25 | Sports |

**Your game isn't listed?** See [Adding a game](#adding-a-game) below.

---

## How it works

- **Game detection** — scans running processes every 5 seconds and matches `.exe` names against the game database
- **Vibe tiers** — monitors real-time game audio volume (via Windows audio APIs). Low audio → chill tier. High audio → high-energy tier. Music genre tags shift accordingly
- **Conversation awareness** — if game audio stays loud for 8+ seconds (dialogue, cutscene), music auto-pauses. Resumes 1.5s after the audio quiets
- **Recommendations** — fetches similar artists and tags from Last.fm, scores them against your play history, shuffles within tiers for variety
- **Playback** — streams audio via YouTube (yt-dlp + VLC). Pre-fetches the next few tracks in the background so skipping is instant

---

## Adding a game

If your game isn't detected, run this to find its exact `.exe` name:

```bash
cd python
python check.py
```

Start your game first, then run the script and type part of the game name to filter. Once you have the `.exe` name, open `python/game_database.py` and add an entry following the existing format:

```python
"YourGame.exe": {
    "name": "Your Game",
    "genre": "battle_royale",   # pick the closest genre from the list above
    "bpm": [110, 150],
    "vocals": True,
},
```

No other changes needed — the detector picks it up automatically.

**Available genres:** `tactical_shooter`, `battle_royale`, `action_rpg`, `open_world_rpg`, `chill_simulation`, `racing`, `horror`, `sports`

---

## Building for distribution

```bash
npm run build
```

Produces a Windows installer at `dist/app/`. The Python backend gets bundled via PyInstaller — no Python install needed on the target machine.

---

## Troubleshooting

**Music doesn't start** — make sure VLC is installed at `C:\Program Files\VideoLAN\VLC\` and `yt-dlp` is on your PATH. Run `yt-dlp --version` in a terminal to verify.

**Game not detected** — check that the game is actually running, then use `python/check.py` to find its exact `.exe` name.

**No recommendations / Last.fm errors** — double-check your `python/.env` file has the correct `LFM_API_KEY`. The key goes on one line with no spaces around the `=`.

**Audio ducking not working** — Vibein reads the game's audio output via Windows Core Audio. Make sure your game's audio is going through the default Windows audio device.
