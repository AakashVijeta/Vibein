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

TIER_LOW_MAX  = 0.35
TIER_MID_MAX  = 0.70

VIBE_MAP: dict[str, dict[str, list[str]]] = {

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

DEFAULT_TAGS: dict[str, list[str]] = {
    "low":  ["ambient", "lo-fi"],
    "mid":  ["electronic", "indie"],
    "high": ["edm", "electronic"],
}


class VibeEngine:

    def __init__(self):
        if not LASTFM_API_KEY:
            raise ValueError("[vibin] No LFM_API_KEY — set it in python/.env")
        self._vibe_lock: str | None = None

    def tier_from_energy(self, energy: float) -> str:
        energy = max(0.0, min(1.0, energy))
        if energy < TIER_LOW_MAX:
            return "low"
        if energy < TIER_MID_MAX:
            return "mid"
        return "high"

    def set_lock(self, tier: str | None) -> None:
        if tier is not None and tier not in ("low", "mid", "high"):
            raise ValueError(f"Invalid tier: {tier}")
        self._vibe_lock = tier

    @property
    def locked_tier(self) -> str | None:
        return self._vibe_lock

    def derive_tier(self, energy: float) -> str:
        if self._vibe_lock is not None:
            return self._vibe_lock
        return self.tier_from_energy(energy)

    def tags_for(self, genre: str, tier: str) -> list[str]:
        genre_map = VIBE_MAP.get(genre)
        if genre_map is None:
            return DEFAULT_TAGS[tier]
        tags = genre_map.get(tier)
        return tags if tags else DEFAULT_TAGS[tier]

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
                {"title": t.get("name", ""), "artist": t.get("artist", {}).get("name", ""), "tag": tag}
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
