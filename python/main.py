import sys
import json
import io

# Force UTF-8 output so special characters don't crash on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
import time
import threading

from game_detector   import GameDetector
from vibe_engine     import VibeEngine
from audio_monitor   import AudioMonitor
from playback_engine import PlaybackEngine
from recommender     import Recommender

UI_MODE = "--ui-mode" in sys.argv

# -----------------------------------------------------------------------
# CONVERSATION AWARENESS SETTINGS
# -----------------------------------------------------------------------

# How long the music must stay ducked before we auto-pause it entirely.
# 8 seconds feels natural — a short explosion won't pause, but sustained
# dialogue or a cutscene will.
PAUSE_AFTER_SECS = 8.0

# How long to wait after game audio quiets before resuming playback.
# A small gap avoids an abrupt resume right in the middle of a sentence.
RESUME_DELAY_SECS = 1.5


# -----------------------------------------------------------------------
# JSON MESSAGING (UI mode only)
# -----------------------------------------------------------------------

def send(event: str, **kwargs):
    """Sends a JSON event to Electron via stdout."""
    if not UI_MODE:
        return
    msg = {"event": event, **kwargs}
    print(json.dumps(msg), flush=True)


# -----------------------------------------------------------------------
# MAIN APP
# -----------------------------------------------------------------------

class VibnApp:

    def __init__(self):
        self.engine_vibe  = VibeEngine()
        self.current_tier = "mid"
        self.vibe_lock: str | None = None
        self._vibe_check_interval = 5.0
        self.current_game = None
        self._paused      = True   # starts paused — no autoplay in UI mode

        self.detector    = GameDetector(poll_interval=5.0)
        self.monitor     = AudioMonitor()
        self.engine      = PlaybackEngine()
        self.recommender = Recommender()

        # ── Conversation awareness state ──────────────────────────────────
        self._ducked         = False   # currently in a duck episode
        self._duck_since     = None    # time.time() when this duck started
        self._paused_by_duck = False   # True if WE auto-paused (not the user)
        self._resume_timer   = None    # threading.Timer for delayed resume
        self._app_lock        = threading.Lock()
        self._stop_vibe_loop  = threading.Event()

        self.detector.on_game_start    = self._on_game_start
        self.detector.on_game_stop     = self._on_game_stop
        self.monitor.on_duck_level     = self._on_duck_level
        self.engine.on_track_change    = self._on_track_change
        self.engine.on_position_update = self._on_position_update

    # -------------------------------------------------------------------
    # CALLBACKS
    # -------------------------------------------------------------------

    def _on_game_start(self, game: dict, autoplay: bool = True):
        self.current_game = game
        print(f"[vibe'n] Game: {game['name']}", file=sys.stderr)
        send("game_change", name=game["name"], genre=game["genre"])
        self.monitor.set_game_exe(game["exe"])
        self._rebuild_queue(autoplay=autoplay)

    def _on_game_stop(self, autoplay: bool = True):
        self.current_game = None
        print("[vibe'n] No game", file=sys.stderr)
        send("game_stop")
        self.monitor.set_game_exe(None)
        self._rebuild_queue(autoplay=autoplay)

    def _on_duck_level(self, scalar: float):
        """
        Called ~20 times/sec by AudioMonitor with the exponentially
        smoothed duck scalar (1.0 = full vol, MIN_DUCK = ducked).

        Conversation awareness state machine:
          PLAYING → [duck starts]       → DUCKED
          DUCKED  → [PAUSE_AFTER_SECS]  → AUTO_PAUSED (VLC paused)
          DUCKED  → [duck ends]         → PLAYING
          AUTO_PAUSED → [duck ends]     → (timer) → PLAYING
        """
        self.engine.set_duck_level(scalar)

        now        = time.time()
        now_ducked = scalar < 0.5

        if now_ducked and not self._ducked:
            # ── Duck episode begins ────────────────────────────────────
            self._ducked     = True
            self._duck_since = now
            self._cancel_resume()     # abort any in-flight resume
            send("duck")

        elif now_ducked and self._ducked:
            # ── Still ducked — check conversation-awareness threshold ──
            if (not self._paused_by_duck
                    and not self._paused
                    and self._duck_since is not None
                    and now - self._duck_since >= PAUSE_AFTER_SECS):
                self._paused_by_duck = True
                self._paused         = True
                self.engine.pause()
                send("auto_pause")
                send("playing_state", is_playing=False)
                print("[vibe'n] Conversation awareness → auto-paused", file=sys.stderr)

        elif not now_ducked and self._ducked:
            # ── Duck episode ends ──────────────────────────────────────
            self._ducked     = False
            self._duck_since = None
            send("restore", volume=int(scalar * 100))

            if self._paused_by_duck:
                # Resume playback after a short grace delay
                self._resume_timer = threading.Timer(
                    RESUME_DELAY_SECS, self._resume_from_duck
                )
                self._resume_timer.daemon = True
                self._resume_timer.start()

    def _resume_from_duck(self):
        """Fires after RESUME_DELAY_SECS when a conversation-awareness pause ends."""
        self._paused_by_duck = False
        self._paused         = False
        self._resume_timer   = None
        self.engine.play()
        send("playing_state", is_playing=True)
        print("[vibe'n] Conversation awareness → auto-resumed", file=sys.stderr)

    def _cancel_resume(self):
        """Cancel a pending auto-resume (e.g. game audio spiked again mid-resume)."""
        if self._resume_timer is not None:
            self._resume_timer.cancel()
            self._resume_timer   = None
            # If we cancelled a resume it means we went duck → quiet → duck again
            # before the resume fired. Stay paused and reset the paused_by_duck flag
            # so the next duck→quiet cycle will trigger a fresh resume.
            self._paused_by_duck = False

    def _emit_vibe(self, reason: str = "periodic"):
        energy = self.monitor.rolling_energy()
        tier   = self.engine_vibe.derive_tier(energy)

        with self._app_lock:
            locked      = self.vibe_lock is not None
            tier_changed = tier != self.current_tier
            if tier_changed:
                print(f"[vibin] Vibe shift: {self.current_tier} -> {tier} (energy={energy:.2f}, reason={reason})",
                      file=sys.stderr)
                self.current_tier = tier

        if tier_changed:
            send("vibe_changed", tier=tier, energy=round(energy, 3), locked=locked)
            # On periodic auto-shifts, rebuild the future portion of the queue.
            # get_state and lock_change callers handle rebuilds themselves.
            if not locked and reason == "periodic":
                self._rebuild_queue(autoplay=False, preserve_current=True)

        send("energy_update", level=round(energy, 3))

    def _vibe_loop(self):
        while not self._stop_vibe_loop.is_set():
            try:
                self._emit_vibe(reason="periodic")
            except Exception as e:
                print(f"[vibin] vibe loop error: {e}", file=sys.stderr)
            interval = max(0.5, self._vibe_check_interval)
            self._stop_vibe_loop.wait(timeout=interval)

    def _on_track_change(self, track: dict, duration_ms: int = 0, thumbnail: str = ""):
        self._paused = False   # track started — sync paused state
        print(f"[vibe'n] Now playing: {track['artist']} - {track['title']}", file=sys.stderr)
        send("track_change",
             title=track["title"],
             artist=track["artist"],
             tag=track.get("tag", ""),
             queue_index=self.engine._queue_index,
             duration_ms=duration_ms,
             thumbnail=thumbnail)
        send("playing_state", is_playing=True)

    def _on_position_update(self, position: float, duration: int):
        """Sends playback position to UI for the seek bar (max once/sec)."""
        send("position", position=round(position, 4), duration=duration)

    # -------------------------------------------------------------------
    # HELPERS
    # -------------------------------------------------------------------

    def _do_recommendations(self, profile, history_keys, queue_keys):
        """Fetch personalized recommendations and send to UI."""
        try:
            tracks, is_fallback = self.recommender.get_recommendations(
                profile, history_keys, queue_keys
            )
            send("recommendations", tracks=tracks, is_fallback=is_fallback)
        except Exception as e:
            print(f"[vibe'n] Recommendations error: {e}", file=sys.stderr)
            send("recommendations", tracks=[], is_fallback=True)

    def _do_search(self, query: str):
        """Search YouTube and send results back to UI."""
        try:
            ydl_opts = {
                "quiet": True, "no_warnings": True,
                "extract_flat": True, "noplaylist": True,
            }
            import yt_dlp
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch5:{query}", download=False)
            results = []
            if info and info.get("entries"):
                for entry in info["entries"]:
                    results.append({
                        "title":  entry.get("title", ""),
                        "artist": entry.get("uploader", entry.get("channel", "")),
                        "thumb":  entry.get("thumbnails", [{}])[-1].get("url", "") if entry.get("thumbnails") else "",
                        "url":    f"https://www.youtube.com/watch?v={entry['id']}" if entry.get("id") else "",
                    })
            send("search_results", results=results, query=query)
        except Exception as e:
            print(f"[vibe'n] Search error: {e}", file=sys.stderr)
            send("search_results", results=[], query=query)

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

        if preserve_current:
            with self.engine._lock:
                if self.engine._queue:
                    current_track = self.engine._queue[self.engine._queue_index]
                    new_queue = [current_track] + queue
                else:
                    new_queue = queue
            self.engine.load_queue(new_queue, autoplay=False)
            send("queue_update", queue=new_queue)
        else:
            self.engine.load_queue(queue, autoplay=autoplay)
            send("queue_update", queue=queue)

    def handle_command(self, cmd: dict):
        """Handles a JSON command from Electron."""
        action = cmd.get("cmd")

        if action == "set_vibe_lock":
            tier = cmd.get("tier")
            if tier in ("low", "mid", "high", None):
                with self._app_lock:
                    self.vibe_lock = tier
                self.engine_vibe.set_lock(tier)
                self._emit_vibe(reason="lock_change")
                if tier is not None:
                    self._rebuild_queue(autoplay=False, preserve_current=True)

        elif action == "next_track":
            self.engine.next_track()

        elif action == "prev_track":
            self.engine.prev_track()

        elif action == "play_index":
            self.engine.play_index(int(cmd.get("index", 0)))

        elif action == "play_pause":
            # User took manual control — cancel any pending auto-resume
            # and clear the auto-pause flag so we never fight the user.
            self._cancel_resume()
            self._paused_by_duck = False
            if self._paused:
                # If nothing has played yet, start the first track
                if not self.engine._is_playing and self.engine._queue:
                    self.engine.play_index(self.engine._queue_index)
                else:
                    self.engine.play()
            else:
                self.engine.pause()
            self._paused = not self._paused
            # Always echo back the state so media keys update the UI too
            send("playing_state", is_playing=not self._paused)

        elif action == "seek":
            self.engine.seek(cmd.get("position", 0.0))

        elif action == "set_volume":
            vol = int(cmd.get("volume", 80))
            self.engine.set_volume(vol)

        elif action == "toggle_shuffle":
            new_state = not self.engine._shuffle
            self.engine.set_shuffle(new_state)
            send("shuffle_state", enabled=new_state)

        elif action == "set_repeat":
            mode = cmd.get("mode", "off")
            self.engine.set_repeat(mode)
            send("repeat_state", mode=mode)

        elif action == "search":
            query = cmd.get("query", "").strip()
            if query:
                threading.Thread(target=self._do_search, args=(query,), daemon=True).start()

        elif action == "add_to_queue":
            title  = cmd.get("title", "")
            artist = cmd.get("artist", "")
            tag    = cmd.get("tag", "")
            play   = cmd.get("play", False)
            if title:
                track = {"title": title, "artist": artist, "tag": tag}
                self.engine._queue.append(track)
                new_idx = len(self.engine._queue) - 1
                send("queue_update", queue=self.engine._queue)
                if play:
                    self._paused = False
                    self.engine.play_index(new_idx)

        elif action == "play_playlist":
            tracks = cmd.get("tracks", [])
            if tracks:
                self._paused = False
                self.engine.load_queue(tracks, autoplay=True)
                send("queue_update", queue=self.engine._queue)

        elif action == "reorder_queue":
            from_idx = cmd.get("from", 0)
            to_idx   = cmd.get("to", 0)
            self.engine.reorder_queue(from_idx, to_idx)
            send("queue_update", queue=self.engine._queue)

        elif action == "add_custom_game":
            from game_database import GAME_DATABASE
            exe   = cmd.get("exe", "").strip()
            name  = cmd.get("name", exe.replace(".exe", ""))
            genre = cmd.get("genre", "chill_simulation")
            if exe:
                GAME_DATABASE[exe] = {
                    "name": name, "genre": genre,
                    "bpm": [80, 140], "vocals": True,
                }
                print(f"[vibe'n] Custom game added: {exe} → {genre}", file=sys.stderr)

        elif action == "restore_prefs":
            if "vibe_lock" in cmd:
                tier = cmd["vibe_lock"]
                if tier in ("low", "mid", "high", None):
                    with self._app_lock:
                        self.vibe_lock = tier
                    self.engine_vibe.set_lock(tier)
            if "shuffle" in cmd:
                self.engine.set_shuffle(bool(cmd["shuffle"]))
                send("shuffle_state", enabled=bool(cmd["shuffle"]))
            if "repeat" in cmd:
                self.engine.set_repeat(cmd["repeat"])
                send("repeat_state", mode=cmd["repeat"])

        elif action == "get_recommendations":
            profile = cmd.get("profile", {})
            history_keys = cmd.get("history_titles", [])
            queue_keys = [f"{t['artist']}||{t['title']}".lower() for t in self.engine._queue]
            threading.Thread(
                target=self._do_recommendations,
                args=(profile, history_keys, queue_keys),
                daemon=True
            ).start()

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

    # -------------------------------------------------------------------
    # STARTUP
    # -------------------------------------------------------------------

    def start(self):
        self.monitor.start()
        threading.Thread(target=self.detector.run_loop, daemon=True).start()
        threading.Thread(target=self._vibe_loop, daemon=True).start()

        current = self.detector.check_once()
        if current:
            self._on_game_start(current, autoplay=not UI_MODE)
        else:
            self._on_game_stop(autoplay=not UI_MODE)

    def stop(self):
        self._stop_vibe_loop.set()
        self.engine.stop()
        self.monitor.stop()

if __name__ == "__main__":

    app = VibnApp()
    app.start()

    if UI_MODE:
        # Read JSON commands from Electron via stdin
        print("[vibe'n] UI mode — reading commands from stdin", file=sys.stderr)
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                cmd = json.loads(line)
                app.handle_command(cmd)
            except json.JSONDecodeError:
                pass

    else:
        # Terminal command loop
        print("\nCommands: n=next  p=prev  s=current  q=quit\n")
        while True:
            try:
                cmd = input("> ").strip().lower()
                if cmd == "q":
                    app.stop()
                    break
                elif cmd == "n":
                    app.engine.next_track()
                elif cmd == "p":
                    app.engine.prev_track()
                elif cmd == "s":
                    track = app.engine.current_track
                    if track:
                        print(f"  {track['artist']} — {track['title']}")
            except KeyboardInterrupt:
                app.stop()
                break