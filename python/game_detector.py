import psutil
import time
from game_database import GAME_DATABASE


class GameDetector:
    def __init__(self, poll_interval: float = 5.0):
        """
        poll_interval: seconds between each process scan.
        5 seconds is responsive enough without wasting CPU.
        """
        self.poll_interval = poll_interval
        self._last_detected = None

        # Plug these in from outside to react to game events.
        # on_game_start(game_info) → fires when a game is detected
        # on_game_stop()           → fires when the game process closes
        self.on_game_start = None
        self.on_game_stop = None

    def _scan_processes(self) -> dict | None:
        """
        Scans every running Windows process and checks if any
        .exe name matches something in GAME_DATABASE.
        Returns the matching game dict, or None.
        """
        try:
            for proc in psutil.process_iter(attrs=["name"]):
                exe_name = proc.info["name"]
                if exe_name in GAME_DATABASE:
                    return {
                        "exe": exe_name,
                        **GAME_DATABASE[exe_name],
                    }
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            # Normal on Windows — some processes vanish mid-scan
            # or block access. Safe to skip.
            pass

        return None

    def check_once(self) -> dict | None:
        """
        Single scan. Fires callbacks if a game started or stopped.
        Call this repeatedly (see run_loop) or hook into a scheduler.
        """
        detected = self._scan_processes()

        if detected and detected != self._last_detected:
            print(f"[vibe'n] Game detected: {detected['name']} ({detected['genre']})")
            if self.on_game_start:
                self.on_game_start(detected)

        elif not detected and self._last_detected:
            print(f"[vibe'n] Game exited: {self._last_detected['name']}")
            if self.on_game_stop:
                self.on_game_stop()

        self._last_detected = detected
        return detected

    def run_loop(self):
        """
        Runs the detector forever in a blocking loop.
        In the full app, run this in a background thread:

            import threading
            t = threading.Thread(target=detector.run_loop, daemon=True)
            t.start()
        """
        print(f"[vibe'n] Game detector started (polling every {self.poll_interval}s)")
        while True:
            self.check_once()
            time.sleep(self.poll_interval)

    @property
    def current_game(self) -> dict | None:
        """Returns the currently active game, or None."""
        return self._last_detected

if __name__ == "__main__":

    detector = GameDetector(poll_interval=3.0)

    def on_start(game):
        print(f"  >>> Play {game['genre']} music")
        print(f"  >>> BPM range: {game['bpm'][0]}–{game['bpm'][1]}")
        print(f"  >>> Vocals ok: {game['vocals']}")

    def on_stop():
        print("  >>> No game running — switching to ambient/idle mode")

    detector.on_game_start = on_start
    detector.on_game_stop = on_stop

    print(f"Tracking {len(GAME_DATABASE)} games. Open one to test.\n")

    for i in range(10):
        result = detector.check_once()
        if not result:
            print(f"[scan {i+1}] No game detected")
        time.sleep(3)