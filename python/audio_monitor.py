import math
import time
import threading

try:
    import comtypes
    from comtypes import CoInitialize, CoUninitialize
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
except ImportError:
    raise ImportError(
        "\n[vibe'n] pycaw is not installed.\n"
        "Run: pip install pycaw comtypes"
    )


# -----------------------------------------------------------------------
# TUNABLE SETTINGS
# -----------------------------------------------------------------------

# dBFS level above which the game audio is considered "loud".
# -20 dBFS means only genuinely loud game moments trigger ducking —
# quiet ambient audio, menu music, and soft SFX won't cause false ducks.
# Lower this (e.g. -30) if you want ducking to trigger more easily.
THRESHOLD_DB = -20.0

# How far music volume drops at maximum duck (0.0–1.0).
# 0.35 = music drops to 35 % of normal — audible but clearly in background.
MIN_DUCK = 0.35

# Exponential time constants (milliseconds).
# Attack is fast so the duck keeps up with sudden SFX.
# Release is slow so there's no audible "pumping" between short sounds.
ATTACK_MS  = 50.0
RELEASE_MS = 800.0

# How often we read the game's peak meter.
SAMPLE_INTERVAL = 0.05   # seconds (50 ms)

# How often to re-enumerate Windows audio sessions (in seconds).
# Handles games that open / close sessions dynamically.
SESSION_REFRESH_SECS = 1.5

# Back-off when session enumeration repeatedly fails (e.g. Windows audio
# service is restarting).  Avoids hammering WASAPI with failing calls.
ENUM_BACKOFF_MAX_SECS = 10.0

# Max consecutive errors in the monitor loop before we fully reset COM
# and rebuild state.  Protects against pycaw/WASAPI getting into a bad
# state that simple try/except can't recover from.
MAX_CONSECUTIVE_ERRORS = 20


# -----------------------------------------------------------------------
# HELPERS
# -----------------------------------------------------------------------

def _peak_to_db(peak: float) -> float:
    """Convert a linear 0.0–1.0 peak value to dBFS."""
    if peak <= 0.0:
        return -100.0
    return 20.0 * math.log10(peak)


def _exp_alpha(dt_seconds: float, tau_ms: float) -> float:
    """
    One-pole IIR smoothing coefficient for a given sample interval and
    time constant.  alpha → 1 means instant response; alpha → 0 is frozen.
    """
    return 1.0 - math.exp(-dt_seconds / (tau_ms / 1000.0))


# -----------------------------------------------------------------------
# CORE CLASS
# -----------------------------------------------------------------------

class AudioMonitor:

    def __init__(self, window_seconds: float = 60.0):
        self._running  = False
        self._thread   = None
        self._game_exe = None

        # Cached IAudioMeterInformation handles (list, re-acquired periodically)
        self._meter          = None
        self._last_refresh   = 0.0
        self._enum_backoff   = 0.0   # grows after failed enumerations
        self._enum_next_try  = 0.0   # wall clock of next allowed enumeration

        # Current smoothed duck scalar (1.0 = full vol, MIN_DUCK = muted)
        self._duck_level = 1.0

        # Guard concurrent access to game_exe / meter list between the
        # monitor thread and the caller thread (VibnApp's event loop).
        self._state_lock = threading.Lock()
        self._energy_lock = threading.Lock()

        # on_duck_level(scalar: float) — called whenever the smoothed level
        # changes meaningfully.  Wire this to engine.set_duck_level().
        self.on_duck_level = None

        self._energy_window: list[tuple[float, float]] = []
        self._energy_window_seconds: float = window_seconds

    # -------------------------------------------------------------------
    # PUBLIC API
    # -------------------------------------------------------------------

    def set_game_exe(self, exe_name: str | None):
        """
        Tell the monitor which process to watch.
        Call this from VibnApp._on_game_start / _on_game_stop.
        """
        with self._state_lock:
            if exe_name == self._game_exe:
                return

            self._game_exe      = exe_name
            self._meter         = None
            self._last_refresh  = 0.0
            self._enum_backoff  = 0.0
            self._enum_next_try = 0.0

        if exe_name:
            print(f"[vibe'n] Audio monitor → {exe_name}")
        else:
            # No game — immediately restore full volume
            print("[vibe'n] Audio monitor → idle (full volume)")
            self._duck_level = 1.0
            self._safe_emit(1.0)

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread  = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        print("[vibe'n] Audio monitor started (continuous dB / exponential smoothing)")

    def stop(self):
        self._running = False
        t = self._thread
        if t and t.is_alive():
            # Give the loop a moment to exit cleanly (it uses 50ms ticks).
            t.join(timeout=1.0)
        self._thread = None
        with self._state_lock:
            self._meter = None
        # Always restore full volume on shutdown so the UI isn't left ducked.
        self._duck_level = 1.0
        self._safe_emit(1.0)
        print("[vibe'n] Audio monitor stopped")

    # -------------------------------------------------------------------
    # CALLBACK SAFETY
    # -------------------------------------------------------------------

    def _safe_emit(self, scalar: float):
        """Fire on_duck_level without letting a bad callback kill the loop."""
        cb = self.on_duck_level
        if not cb:
            return
        try:
            cb(scalar)
        except Exception as e:
            print(f"[vibe'n] on_duck_level callback error: {e}")

    def _record_peak(self, peak: float, ts: float) -> None:
        with self._energy_lock:
            self._energy_window.append((ts, max(0.0, min(1.0, peak))))

    def rolling_energy(self) -> float:
        with self._energy_lock:
            cutoff = time.time() - self._energy_window_seconds
            self._energy_window = [e for e in self._energy_window if e[0] >= cutoff]
            if not self._energy_window:
                return 0.0
            peaks = [p for _, p in self._energy_window]
        n = len(peaks)
        weighted_sum = sum(p * (i + 1) for i, p in enumerate(peaks))
        return weighted_sum / (n * (n + 1) // 2)

    # -------------------------------------------------------------------
    # SESSION DISCOVERY
    # -------------------------------------------------------------------

    def _refresh_session(self):
        now                 = time.time()
        self._last_refresh  = now

        with self._state_lock:
            exe = self._game_exe

        if not exe:
            self._meter        = []
            self._enum_backoff = 0.0
            return

        # Respect enumeration back-off — if the audio service is flapping
        # we don't want to spin calling GetAllSessions() 50×/sec.
        if now < self._enum_next_try:
            return

        found = []
        try:
            sessions = AudioUtilities.GetAllSessions()
            for session in sessions:
                if not session.Process:
                    continue
                try:
                    name = session.Process.name()
                except Exception:
                    # Process died between enumeration and name() — ignore.
                    continue

                if name.lower() != exe.lower():
                    continue

                try:
                    meter = session._ctl.QueryInterface(IAudioMeterInformation)
                    found.append(meter)
                except (comtypes.COMError, OSError):
                    # Session exists but meter interface isn't available;
                    # can happen briefly during session teardown.
                    pass

            self._meter        = found
            self._enum_backoff = 0.0
            self._enum_next_try = 0.0

            if found:
                print(f"[vibe'n] Found {len(found)} session(s) for {exe}")

        except Exception as e:
            # Back off exponentially so a wedged audio service doesn't
            # swamp the log or burn CPU.
            self._enum_backoff  = min(
                max(self._enum_backoff * 2.0, 0.5), ENUM_BACKOFF_MAX_SECS
            )
            self._enum_next_try = now + self._enum_backoff
            self._meter         = []
            print(
                f"[vibe'n] Session enumeration error: {e} "
                f"(retry in {self._enum_backoff:.1f}s)"
            )

    def _get_peak(self) -> float | None:
        """Returns max peak (0.0–1.0) across all game sessions, or None."""
        now = time.time()

        if self._meter is None or (now - self._last_refresh) >= SESSION_REFRESH_SECS:
            self._refresh_session()

        if not self._meter:
            return None

        peaks, dead = [], []
        for meter in self._meter:
            try:
                peaks.append(meter.GetPeakValue())
            except (comtypes.COMError, OSError):
                dead.append(meter)
            except Exception:
                # Treat any unexpected meter error as a dead handle too —
                # safer to drop it than let the loop crash.
                dead.append(meter)

        if dead:
            self._meter        = [m for m in self._meter if m not in dead]
            self._last_refresh = 0.0   # force re-enumerate next tick

        return max(peaks) if peaks else None

    # -------------------------------------------------------------------
    # MONITOR LOOP
    # -------------------------------------------------------------------

    def _monitor_loop(self):
        # pycaw/comtypes requires COM to be initialised on every thread
        # that touches WASAPI interfaces.  Without this, GetAllSessions()
        # can raise CoInitialize-has-not-been-called on some Windows builds.
        com_ok = False
        try:
            CoInitialize()
            com_ok = True
        except Exception as e:
            print(f"[vibe'n] CoInitialize failed (continuing): {e}")

        level            = 1.0   # current smoothed scalar
        consecutive_errs = 0
        last_emit_t      = 0.0

        try:
            while self._running:
                try:
                    peak = self._get_peak()

                    if peak is not None:
                        self._record_peak(peak, time.time())

                    if peak is None:
                        # Session not found — treat as silence so we
                        # smoothly return music to full volume.
                        target_db = -100.0
                    else:
                        target_db = _peak_to_db(peak)

                    # ── Target scalar ──────────────────────────────────
                    # Above threshold → duck to MIN_DUCK.
                    # Below threshold → full volume (1.0).
                    if target_db > THRESHOLD_DB:
                        target = MIN_DUCK
                    else:
                        target = 1.0

                    # ── Exponential smoothing ──────────────────────────
                    if target < level:
                        alpha = _exp_alpha(SAMPLE_INTERVAL, ATTACK_MS)
                    else:
                        alpha = _exp_alpha(SAMPLE_INTERVAL, RELEASE_MS)

                    new_level = level + alpha * (target - level)

                    # Only emit if the change is perceptible (>0.5 %) OR
                    # we haven't emitted in 2s (heartbeat so consumers
                    # can't get stuck on a stale duck value).
                    now = time.time()
                    if (abs(new_level - level) > 0.005
                            or (now - last_emit_t) > 2.0):
                        level            = new_level
                        self._duck_level = level
                        self._safe_emit(level)
                        last_emit_t      = now

                    consecutive_errs = 0
                    time.sleep(SAMPLE_INTERVAL)

                except Exception as e:
                    consecutive_errs += 1
                    print(f"[vibe'n] Monitor loop error ({consecutive_errs}): {e}")

                    # Hard-reset state if errors pile up — pycaw handles
                    # may be wedged after a Windows audio service restart.
                    if consecutive_errs >= MAX_CONSECUTIVE_ERRORS:
                        print("[vibe'n] Too many errors — resetting monitor state")
                        with self._state_lock:
                            self._meter        = None
                            self._last_refresh = 0.0
                            self._enum_backoff = 0.0
                        # Fail-safe: unduck so music isn't stuck quiet.
                        self._duck_level = 1.0
                        self._safe_emit(1.0)
                        level            = 1.0
                        consecutive_errs = 0
                        time.sleep(2.0)
                    else:
                        time.sleep(0.5)
        finally:
            if com_ok:
                try:
                    CoUninitialize()
                except Exception:
                    pass

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python audio_monitor.py <game.exe>")
        print("Example: python audio_monitor.py eldenring.exe")
        sys.exit(1)

    exe = sys.argv[1]
    monitor = AudioMonitor()
    monitor.set_game_exe(exe)

    def on_level(scalar):
        bar   = ("█" * int(scalar * 30)).ljust(30)
        pct   = int(scalar * 100)
        db    = _peak_to_db(monitor._get_peak() or 0.0)
        print(f"\r  music [{bar}] {pct:3d}%   game {db:+.1f} dBFS  ", end="", flush=True)

    monitor.on_duck_level = on_level
    monitor.start()

    print(f"Monitoring '{exe}'. Press Ctrl+C to stop.\n")
    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print()
        monitor.stop()
