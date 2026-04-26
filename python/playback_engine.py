"""
vibe'n — playback_engine.py

Per-track fresh player model
============================
A brand-new VLC MediaPlayer is created for EVERY track switch.
The old player is faded out, then stopped and released in the background.
This guarantees we never reuse a stopped player (which silently breaks VLC).

SETUP:
    pip install yt-dlp python-vlc
    VLC must be installed: https://www.videolan.org/vlc/
"""

import os
import time
import threading
import random as _random

_vlc_paths = [
    r"C:\Program Files\VideoLAN\VLC",
    r"C:\Program Files (x86)\VideoLAN\VLC",
]
for _path in _vlc_paths:
    if os.path.exists(os.path.join(_path, "libvlc.dll")):
        os.add_dll_directory(_path)
        os.environ["PYTHON_VLC_LIB_PATH"] = os.path.join(_path, "libvlc.dll")
        break

import yt_dlp
import vlc


# -----------------------------------------------------------------------
# SETTINGS
# -----------------------------------------------------------------------

NORMAL_VOLUME  = 80
FADE_OUT_MS    = 200   # fade-out duration when leaving a track
FADE_IN_MS     = 150   # fade-in duration when entering a track
FADE_STEPS     = 12    # steps for each fade (out or in)

# Network / buffering
VLC_NETWORK_CACHE_MS = 3000  # VLC buffer ahead of playhead for network streams
BUFFER_WAIT_TIMEOUT  = 20.0  # max seconds to wait for a fresh player to start
STALL_GRACE_SECS     = 18.0  # mid-play: reload track if position frozen this long
MAX_PLAY_ATTEMPTS    = 3     # candidate URLs to try before skipping a track


# -----------------------------------------------------------------------
# YOUTUBE HELPERS
# -----------------------------------------------------------------------

def find_youtube_page_urls(title: str, artist: str, n: int = 3) -> list:
    query    = f"{artist} {title} audio"
    ydl_opts = {
        "quiet": True, "no_warnings": True,
        "extract_flat": True, "noplaylist": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch{n}:{query}", download=False)
            if not info or "entries" not in info or not info["entries"]:
                return []
            urls = []
            for entry in info["entries"]:
                vid = entry.get("id")
                if vid:
                    urls.append(f"https://www.youtube.com/watch?v={vid}")
                elif entry.get("url") or entry.get("webpage_url"):
                    urls.append(entry.get("url") or entry.get("webpage_url"))
            return urls
    except Exception as e:
        print(f"[vibe'n] yt-dlp search error: {e}", flush=True)
        return []


def get_stream_url(page_url: str) -> tuple:
    """Returns (stream_url, duration_ms, thumbnail_url) or (None, 0, '')."""
    ydl_opts = {
        "format": "bestaudio/best", "quiet": True,
        "no_warnings": True, "noplaylist": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(page_url, download=False)
            if not info:
                return None, 0, ""
            # Try top-level url first, then first requested format
            url = info.get("url")
            if not url and info.get("requested_formats"):
                url = info["requested_formats"][0].get("url")
            dur = int(info.get("duration", 0) * 1000)
            thumb = info.get("thumbnail", "")
            return url, dur, thumb
    except Exception as e:
        print(f"[vibe'n] stream extraction error: {e}", flush=True)
        return None, 0, ""


# -----------------------------------------------------------------------
# CORE CLASS
# -----------------------------------------------------------------------

class PlaybackEngine:

    def __init__(self):
        # --network-caching raises the buffer depth so transient network
        # hiccups don't produce mid-track silence; waveout avoids WASAPI
        # session-init clicks/pops when two streams are opened simultaneously.
        self._vlc = vlc.Instance(
            f"--quiet --aout=waveout --network-caching={VLC_NETWORK_CACHE_MS}"
        )

        # The currently audible player.  Every track switch creates a FRESH
        # player — we never call play() on a player that has been stop()ed.
        self._active_player = self._vlc.media_player_new()

        # Guards crossfade so _apply_volume never fights the volume ramp.
        self._transitioning = False

        self._queue        = []
        self._queue_index  = 0
        self._is_playing   = False
        self._lock         = threading.Lock()

        self._normal_volume = NORMAL_VOLUME
        self._duck_scalar   = 1.0

        # Caches
        self._prefetch_cache  = {}   # index → [page_url, ...]
        self._stream_cache    = {}   # index → (url, duration_ms, timestamp)
        self._STREAM_TTL      = 1200
        self._failed_indices  = set()
        self._loading_index   = -1

        # Limit concurrent yt-dlp searches (keep low to avoid rate-limiting)
        self._prefetch_sem = threading.Semaphore(2)

        # Shuffle + repeat
        self._shuffle       = False
        self._repeat        = "off"
        self._shuffle_order = []

        self._watchdog_thread = None
        self._running         = False
        self._play_gen        = 0    # incremented each _play_current call

        # Mid-play stall detection — watchdog compares position snapshots.
        self._last_pos_frac   = -1.0
        self._last_pos_time   = 0.0
        self._stall_reloading = False

        # Callbacks
        self.on_track_change    = None   # (track, duration_ms, thumbnail)
        self.on_position_update = None   # (position, duration_ms)

    # -------------------------------------------------------------------
    # PUBLIC CONTROLS
    # -------------------------------------------------------------------

    def load_queue(self, queue: list, autoplay: bool = True):
        with self._lock:
            self._queue             = queue
            self._queue_index       = 0
            self._loading_index     = -1
            self._prefetch_cache.clear()
            self._stream_cache.clear()
            self._failed_indices.clear()
            self._shuffle_order     = list(range(len(queue)))
            _random.shuffle(self._shuffle_order)

        print(f"[vibe'n] Queue loaded — {len(queue)} tracks", flush=True)

        # Prefetch page URLs for first 8 tracks only; the rest are prefetched
        # on-demand as playback advances, avoiding yt-dlp rate-limiting.
        for i in range(min(8, len(queue))):
            self._prefetch(i)

        if autoplay:
            self._play_current()

    def set_shuffle(self, enabled: bool):
        self._shuffle = enabled
        if enabled:
            order = list(range(len(self._queue)))
            _random.shuffle(order)
            if self._queue_index in order:
                order.remove(self._queue_index)
            self._shuffle_order = [self._queue_index] + order

    def set_repeat(self, mode: str):
        if mode in ("off", "all", "one"):
            self._repeat = mode

    def play(self):
        self._active_player.play()
        self._is_playing = True

    def pause(self):
        self._active_player.pause()
        self._is_playing = False

    def next_track(self):
        n = max(len(self._queue), 1)
        with self._lock:
            if self._shuffle and self._shuffle_order:
                try:
                    pos = self._shuffle_order.index(self._queue_index)
                except ValueError:
                    pos = -1
                for _ in range(n):
                    pos = (pos + 1) % len(self._shuffle_order)
                    if self._shuffle_order[pos] not in self._failed_indices:
                        self._queue_index = self._shuffle_order[pos]
                        break
                else:
                    return
            else:
                for _ in range(n):
                    self._queue_index = (self._queue_index + 1) % n
                    if self._queue_index not in self._failed_indices:
                        break
                else:
                    return
            self._loading_index = -1
        self._play_current()
        self._prefetch_ahead()

    def prev_track(self):
        n = max(len(self._queue), 1)
        with self._lock:
            if self._shuffle and self._shuffle_order:
                try:
                    pos = self._shuffle_order.index(self._queue_index)
                except ValueError:
                    pos = 0
                for _ in range(n):
                    pos = (pos - 1) % len(self._shuffle_order)
                    if self._shuffle_order[pos] not in self._failed_indices:
                        self._queue_index = self._shuffle_order[pos]
                        break
                else:
                    return
            else:
                for _ in range(n):
                    self._queue_index = (self._queue_index - 1) % n
                    if self._queue_index not in self._failed_indices:
                        break
                else:
                    return
            self._loading_index = -1
        self._play_current()

    def play_index(self, index: int):
        with self._lock:
            if not self._queue or index < 0 or index >= len(self._queue):
                return
            if index in self._failed_indices:
                return
            self._queue_index = index
        self._play_current()

    def reorder_queue(self, from_idx: int, to_idx: int):
        with self._lock:
            if from_idx < 0 or from_idx >= len(self._queue):
                return
            if to_idx < 0 or to_idx >= len(self._queue):
                return
            track = self._queue.pop(from_idx)
            self._queue.insert(to_idx, track)
            # Keep _queue_index pointing at the currently playing track
            if self._queue_index == from_idx:
                self._queue_index = to_idx
            elif from_idx < self._queue_index <= to_idx:
                self._queue_index -= 1
            elif to_idx <= self._queue_index < from_idx:
                self._queue_index += 1

    def seek(self, position: float):
        self._active_player.set_position(max(0.0, min(1.0, position)))

    def set_volume(self, volume: int):
        self._normal_volume = max(0, min(100, volume))
        self._apply_volume()

    def set_duck_level(self, scalar: float):
        self._duck_scalar = max(0.0, min(1.0, scalar))
        self._apply_volume()

    def _apply_volume(self):
        # During crossfade the ramp loop owns volume; don't interfere.
        if self._transitioning:
            return
        vol = int(self._duck_scalar * self._normal_volume)
        self._active_player.audio_set_volume(max(0, min(100, vol)))

    def stop(self):
        self._running = False
        try:
            self._active_player.stop()
            self._active_player.release()
        except Exception:
            pass
        self._is_playing = False

    @property
    def current_track(self):
        if not self._queue:
            return None
        return self._queue[self._queue_index]

    # -------------------------------------------------------------------
    # INTERNAL — PLAYER LIFECYCLE
    # -------------------------------------------------------------------

    def _retire_player(self, player):
        """Release an old player in the background (caller already called stop())."""
        def _do():
            time.sleep(0.2)
            try:
                player.release()
            except Exception:
                pass
        threading.Thread(target=_do, daemon=True).start()

    # -------------------------------------------------------------------
    # INTERNAL — PREFETCH
    # -------------------------------------------------------------------

    def _prefetch(self, index: int):
        """Start a background thread to fetch page URLs for a queue index."""
        if not self._queue or index >= len(self._queue):
            return
        if index in self._prefetch_cache:
            return

        track = self._queue[index]

        def _do():
            with self._prefetch_sem:
                if index in self._prefetch_cache:
                    return
                print(f"[vibe'n] Prefetching page URLs [{index}]", flush=True)
                urls = find_youtube_page_urls(track["title"], track["artist"])
                if urls:
                    self._prefetch_cache[index] = urls
                    print(f"[vibe'n] Prefetch done [{index}]: {len(urls)} urls", flush=True)

        threading.Thread(target=_do, daemon=True).start()

    def _prefetch_stream(self, index: int):
        """Pre-resolve the stream URL for a queue index into the stream cache."""
        if not self._queue or index >= len(self._queue):
            return
        if index in self._failed_indices:
            return
        cached = self._stream_cache.get(index)
        if cached:
            _, _, _, ts = cached
            if time.time() - ts < self._STREAM_TTL:
                return

        track = self._queue[index]

        def _do():
            with self._prefetch_sem:
                # page URLs
                if index not in self._prefetch_cache:
                    urls = find_youtube_page_urls(track["title"], track["artist"])
                    if urls:
                        self._prefetch_cache[index] = urls
                for page_url in list(self._prefetch_cache.get(index, [])):
                    url, dur_ms, thumb = get_stream_url(page_url)
                    if url:
                        self._stream_cache[index] = (url, dur_ms, thumb, time.time())
                        print(f"[vibe'n] Stream pre-cached [{index}]", flush=True)
                        return

        threading.Thread(target=_do, daemon=True).start()

    def _prefetch_ahead(self):
        """Prefetch page URLs + stream for the next few tracks."""
        n = len(self._queue)
        if not n:
            return
        for offset in range(1, 4):
            ni = (self._queue_index + offset) % n
            self._prefetch(ni)
        for offset in range(1, 3):
            ni = (self._queue_index + offset) % n
            if ni not in self._failed_indices:
                self._prefetch_stream(ni)

    # -------------------------------------------------------------------
    # INTERNAL — RESOLVE STREAM URL (blocking, call in background thread)
    # -------------------------------------------------------------------

    def _resolve_stream(self, idx: int, track: dict):
        """
        Returns (stream_url, duration_ms, thumbnail_url).  Tries cache first,
        then does a live fetch.  Returns (None, 0, '') on failure.
        """
        # Stream cache hit
        cached = self._stream_cache.get(idx)
        if cached:
            url, dur_ms, thumb, ts = cached
            if time.time() - ts < self._STREAM_TTL:
                print(f"[vibe'n] Stream cache hit [{idx}]", flush=True)
                return url, dur_ms, thumb
            self._stream_cache.pop(idx, None)

        # Page URL cache
        candidates = list(self._prefetch_cache.get(idx, []))
        if not candidates:
            print(f"[vibe'n] Page URL miss [{idx}] — searching…", flush=True)
            candidates = find_youtube_page_urls(track["title"], track["artist"])
            if candidates:
                self._prefetch_cache[idx] = candidates

        if not candidates:
            print(f"[vibe'n] No candidates found for [{idx}]", flush=True)
            return None, 0, ""

        for page_url in candidates:
            print(f"[vibe'n] Extracting stream [{idx}]: {page_url}", flush=True)
            url, dur_ms, thumb = get_stream_url(page_url)
            if url:
                self._stream_cache[idx] = (url, dur_ms, thumb, time.time())
                print(f"[vibe'n] Stream resolved [{idx}] dur={dur_ms}ms", flush=True)
                return url, dur_ms, thumb
            # Bad page URL — remove from cache
            self._prefetch_cache[idx] = [
                u for u in self._prefetch_cache.get(idx, []) if u != page_url
            ]

        return None, 0, ""

    # -------------------------------------------------------------------
    # INTERNAL — PLAYBACK
    # -------------------------------------------------------------------

    def _play_current(self):
        if not self._queue:
            return
        idx   = self._queue_index
        track = self._queue[idx]

        # Increment generation — any in-flight thread with an older gen will abort
        self._play_gen += 1
        gen = self._play_gen
        self._loading_index = idx

        print(f"[vibe'n] _play_current [{idx}] gen={gen}: {track['artist']} - {track['title']}", flush=True)

        threading.Thread(
            target=self._load_and_play,
            args=(track, idx, gen),
            daemon=True
        ).start()

        if not self._running:
            self._running         = True
            self._watchdog_thread = threading.Thread(
                target=self._watchdog_loop, daemon=True
            )
            self._watchdog_thread.start()

    def _load_and_play(self, track: dict, idx: int, gen: int):
        try:
            self._load_and_play_inner(track, idx, gen)
        except Exception as e:
            print(f"[vibe'n] _load_and_play error [{idx}]: {e}", flush=True)
            import traceback; traceback.print_exc()
            self._loading_index = -1

    def _wait_until_playing(self, player, idx: int, gen: int) -> str:
        """
        Block until the fresh player reaches Playing, hits a fail state, or
        times out.  While the state is Buffering we keep waiting — that's
        VLC filling its network cache, exactly what we want.

        Returns 'ok' | 'fail' | 'stale'.
        """
        FAIL_STATES = (vlc.State.Error, vlc.State.Ended, vlc.State.Stopped)

        deadline      = time.time() + BUFFER_WAIT_TIMEOUT
        last_state    = None
        buffering_since = None

        while time.time() < deadline:
            if gen != self._play_gen:
                return "stale"

            # Keep re-enforcing silence: VLC can reset volume when the media
            # finishes opening, and we must not leak audio before the fade.
            player.audio_set_volume(0)
            time.sleep(0.05)

            st = player.get_state()
            if st != last_state:
                print(f"[vibe'n] Player state [{idx}]: {st}", flush=True)
                last_state = st
                if st == vlc.State.Buffering:
                    buffering_since = time.time()

            if st == vlc.State.Playing:
                return "ok"

            if st in FAIL_STATES:
                print(f"[vibe'n] Player fail state [{idx}]: {st}", flush=True)
                return "fail"

            # If we've been stuck in Buffering for most of the timeout
            # without ever transitioning to Playing, treat as failure so
            # the caller tries the next candidate URL.
            if (buffering_since is not None
                    and time.time() - buffering_since > BUFFER_WAIT_TIMEOUT * 0.75
                    and st != vlc.State.Playing):
                print(f"[vibe'n] Buffering stalled [{idx}] — giving up on this URL", flush=True)
                return "fail"

        print(f"[vibe'n] Timed out waiting for player [{idx}]", flush=True)
        return "fail"

    def _load_and_play_inner(self, track: dict, idx: int, gen: int):

        for attempt in range(MAX_PLAY_ATTEMPTS):
            # ── 1. Resolve stream URL ────────────────────────────────────
            stream_url, duration_ms, thumbnail = self._resolve_stream(idx, track)

            if not stream_url:
                print(f"[vibe'n] Stream URL failed [{idx}] attempt={attempt+1}", flush=True)
                break

            if gen != self._play_gen:
                print(f"[vibe'n] [{idx}] stale gen={gen} (current={self._play_gen}), aborting", flush=True)
                return

            # ── 2. Create a fresh player, start silent ───────────────────
            print(f"[vibe'n] Creating fresh player for [{idx}] attempt={attempt+1}", flush=True)
            new_player = self._vlc.media_player_new()
            new_player.set_media(self._vlc.media_new(stream_url))
            new_player.play()
            new_player.audio_set_volume(0)

            # ── 3. Wait for Playing (keep waiting while Buffering) ───────
            result = self._wait_until_playing(new_player, idx, gen)

            if result == "stale":
                new_player.stop(); new_player.release()
                return

            if result == "ok":
                # Hand off to the crossfade/commit path below
                self._commit_new_player(new_player, idx, gen, track,
                                        duration_ms, thumbnail)
                return

            # Failure — discard this candidate and retry with the next URL
            print(f"[vibe'n] Discarding candidate [{idx}]: {stream_url[:80]}…", flush=True)
            try:
                new_player.stop(); new_player.release()
            except Exception:
                pass
            self._stream_cache.pop(idx, None)
            remaining = self._prefetch_cache.get(idx, [])
            if remaining:
                self._prefetch_cache[idx] = remaining[1:]

        # All attempts exhausted
        print(f"[vibe'n] All {MAX_PLAY_ATTEMPTS} attempts failed [{idx}] — skipping", flush=True)
        self._failed_indices.add(idx)
        self._prefetch_cache.pop(idx, None)
        self._stream_cache.pop(idx, None)
        self._loading_index = -1
        if self._queue_index == idx:
            self.next_track()

    def _commit_new_player(self, new_player, idx: int, gen: int,
                           track: dict, duration_ms: int, thumbnail: str):

        if gen != self._play_gen:
            print(f"[vibe'n] [{idx}] stale pre-commit gen={gen}", flush=True)
            new_player.stop(); new_player.release()
            return

        # ── Sequential fade: out then in (no simultaneous overlap) ────
        # Running both players audible at the same time causes WASAPI to
        # produce clicks and "cluttery" artefacts on Windows.  Instead we
        # fade the old player to silence, then fade the new one in.
        self._transitioning = True
        old_player = self._active_player
        target_vol = int(self._normal_volume * self._duck_scalar)

        # — 4a. Fade OUT old player —
        out_step = (FADE_OUT_MS / 1000.0) / FADE_STEPS
        for i in range(FADE_STEPS, -1, -1):
            old_player.audio_set_volume(max(0, int(target_vol * i / FADE_STEPS)))
            time.sleep(out_step)

        # — 4b. HARD-STOP old player so it can never leak audio again —
        old_player.stop()
        self._retire_player(old_player)          # release() in background

        # — 4c. Commit swap —
        self._active_player   = new_player
        self._is_playing      = True
        self._loading_index   = -1
        self._last_pos_frac   = -1.0
        self._last_pos_time   = time.time()
        self._stall_reloading = False

        # — 4d. Fade IN new player —
        in_step = (FADE_IN_MS / 1000.0) / FADE_STEPS
        for i in range(FADE_STEPS + 1):
            new_player.audio_set_volume(max(0, int(target_vol * i / FADE_STEPS)))
            time.sleep(in_step)

        self._transitioning = False
        self._apply_volume()   # snap to exact target in case of rounding

        print(f"[vibe'n] Transitioned to [{idx}]", flush=True)

        # Accurate duration from VLC if yt-dlp didn't give one
        if duration_ms == 0:
            for _ in range(10):
                duration_ms = self._active_player.get_length()
                if duration_ms > 0:
                    break
                time.sleep(0.1)

        print(f"[vibe'n] Now playing: {track['artist']} - {track['title']} ({duration_ms}ms)", flush=True)

        if self.on_track_change:
            self.on_track_change(track, duration_ms, thumbnail)

        # Pre-cache stream URLs for next 2 tracks
        self._prefetch_ahead()

    # -------------------------------------------------------------------
    # WATCHDOG
    # -------------------------------------------------------------------

    def _watchdog_loop(self):
        while self._running:
            try:
                state = self._active_player.get_state()

                if state == vlc.State.Ended and self._is_playing and not self._transitioning:
                    self._loading_index = -1
                    if self._repeat == "one":
                        self._play_current()
                    elif self._repeat == "all" and self._queue_index == len(self._queue) - 1:
                        with self._lock:
                            self._queue_index = 0
                        self._play_current()
                    else:
                        self.next_track()

                elif state == vlc.State.Error and not self._transitioning:
                    self._loading_index = -1
                    self.next_track()

                elif state == vlc.State.Playing and not self._transitioning:
                    pos = self._active_player.get_position()
                    dur = self._active_player.get_length()
                    if pos >= 0 and dur > 0 and self.on_position_update:
                        self.on_position_update(pos, dur)
                    self._check_stall(pos)

                elif state == vlc.State.Buffering and not self._transitioning:
                    # Mid-play buffering is normal briefly; only act if the
                    # position has been frozen past the grace period.
                    pos = self._active_player.get_position()
                    self._check_stall(pos)

            except Exception as e:
                print(f"[vibe'n] Watchdog error: {e}", flush=True)

            time.sleep(1)

    def _check_stall(self, pos: float):
        """
        Detect a frozen playhead while is_playing is True.  When the
        network drops mid-track VLC often sits in Playing/Buffering with
        position unchanged; reload the current track to recover.
        """
        if not self._is_playing or self._transitioning or self._stall_reloading:
            return
        if self._loading_index != -1:
            return  # still loading — watchdog should not interfere

        now = time.time()
        if pos is None or pos < 0:
            return

        # Reset tracker on progress (>0.1% movement counts as forward motion)
        if self._last_pos_frac < 0 or pos - self._last_pos_frac > 0.001:
            self._last_pos_frac = pos
            self._last_pos_time = now
            return

        if now - self._last_pos_time > STALL_GRACE_SECS:
            print(f"[vibe'n] Playback stalled (pos={pos:.4f}) — reloading current track", flush=True)
            self._stall_reloading = True
            self._last_pos_frac   = -1.0
            self._last_pos_time   = now
            # Drop the stale stream URL so _resolve_stream re-fetches it
            self._stream_cache.pop(self._queue_index, None)
            self._play_current()
