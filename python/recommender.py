"""
vibe'n — recommender.py

Personalized song recommendations based on listening history.
Uses Last.fm API (artist.getSimilar, track.getSimilar, tag.getTopTracks)
to find music the user is likely to enjoy.
"""

import os
import sys
import time
import random
import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from dotenv import load_dotenv

_base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_base, '.env'))

LASTFM_API_KEY = os.getenv("LFM_API_KEY")
LASTFM_BASE    = "https://ws.audioscrobbler.com/2.0/"

CACHE_TTL = 1800  # 30 minutes


def _lastfm(method, **params):
    """Generic Last.fm API call. Returns parsed JSON or empty dict on error."""
    params.update({"method": method, "api_key": LASTFM_API_KEY, "format": "json"})
    try:
        r = requests.get(LASTFM_BASE, params=params, timeout=8)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"[vibe'n] Last.fm {method} error: {e}", file=sys.stderr)
        return {}


class Recommender:

    def __init__(self):
        self._cache = None
        self._cache_ts = 0
        self._cache_key = ""

    def get_recommendations(self, profile, history_keys, queue_keys=None):
        """
        Main entry point. Returns (tracks_list, is_fallback).
        profile:       { artists: {name: {count, last_played}}, tags: {tag: count}, tracks_played: int }
        history_keys:  list of "artist||title" strings for novelty scoring
        queue_keys:    list of "artist||title" strings for the current queue
        """
        if not LASTFM_API_KEY:
            return [], True

        artists = profile.get("artists", {})
        tags = profile.get("tags", {})
        tracks_played = profile.get("tracks_played", 0)

        # Cold start — not enough data
        if tracks_played < 3 or len(artists) < 1:
            return [], True

        # Check cache
        cache_key = self._profile_hash(artists, tags)
        if (self._cache is not None
                and cache_key == self._cache_key
                and time.time() - self._cache_ts < CACHE_TTL):
            print("[vibe'n] Recommendations cache hit", file=sys.stderr)
            return self._cache, False

        # Extract top signals
        top_artists = self._top_artists(artists, limit=5)
        top_tags = self._top_tags(tags, limit=3)

        print(f"[vibe'n] Recommending from artists={[a for a,_ in top_artists]}, tags={top_tags}", file=sys.stderr)

        history_set = set(k.lower() for k in history_keys) if history_keys else set()
        queue_set = set(k.lower() for k in (queue_keys or []))
        artist_set = set(artists.keys())

        # Gather candidates from 3 strategies (parallel)
        candidates = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = []

            # Strategy 1: similar artists → their top tracks
            for artist_name, _ in top_artists[:3]:
                futures.append(pool.submit(self._similar_artist_tracks, artist_name))

            # Strategy 2: track.getSimilar for recent tracks
            recent = self._recent_tracks_from_history(history_keys, limit=3)
            for artist_name, title in recent:
                futures.append(pool.submit(self._similar_tracks, artist_name, title))

            # Strategy 3: tag-based top tracks
            for tag in top_tags:
                futures.append(pool.submit(self._tag_top_tracks, tag))

            for future in as_completed(futures):
                try:
                    candidates.extend(future.result())
                except Exception as e:
                    print(f"[vibe'n] Recommendation fetch error: {e}", file=sys.stderr)

        if not candidates:
            return [], True

        # Score each candidate
        tag_max = max(tags.values()) if tags else 1
        scored = []
        for c in candidates:
            key = f"{c['artist']}||{c['title']}".lower()

            # Skip tracks already in queue
            if key in queue_set:
                continue

            # Artist affinity (0.0 - 1.0)
            a_key = c["artist"].lower()
            if a_key in artist_set:
                artist_aff = min(1.0, (artists[a_key]["count"] / max(tracks_played, 1)) * 5)
            elif c.get("_similar_to") and c["_similar_to"].lower() in artist_set:
                artist_aff = 0.5
            else:
                artist_aff = 0.0

            # Tag affinity (0.0 - 1.0)
            c_tag = c.get("tag", "").lower()
            tag_aff = (tags.get(c_tag, 0) / tag_max) if c_tag and tag_max > 0 else 0.0

            # Source bonus
            src = c.get("_source", "tag")
            source_bonus = {"track_similar": 1.0, "artist_similar": 0.7, "tag": 0.4}.get(src, 0.3)

            # Novelty
            novelty = 1.0 if key not in history_set else 0.2

            score = (artist_aff * 0.4) + (tag_aff * 0.35) + (source_bonus * 0.15) + (novelty * 0.10)
            c["_score"] = score
            c["_key"] = key
            scored.append(c)

        # Deduplicate
        seen = set()
        unique = []
        for c in scored:
            if c["_key"] not in seen:
                seen.add(c["_key"])
                unique.append(c)

        # Sort by score, take top 20
        unique.sort(key=lambda x: x["_score"], reverse=True)
        top = unique[:20]

        # Light shuffle within score tiers for variety
        self._tier_shuffle(top, tier_width=0.1)

        # Build final output (strip internal fields)
        results = []
        for c in top:
            reason = c.get("_reason", c.get("tag", ""))
            results.append({
                "title":  c["title"],
                "artist": c["artist"],
                "tag":    c.get("tag", ""),
                "score":  round(c["_score"], 2),
                "reason": reason,
            })

        # Cache
        self._cache = results
        self._cache_ts = time.time()
        self._cache_key = cache_key

        print(f"[vibe'n] Recommendations ready: {len(results)} tracks", file=sys.stderr)
        return results, False

    # ------------------------------------------------------------------
    # Signal extraction
    # ------------------------------------------------------------------

    def _top_artists(self, artists, limit=5):
        """Returns [(name, weighted_score), ...] sorted descending."""
        now = time.time() * 1000  # ms
        scored = []
        for name, data in artists.items():
            count = data.get("count", 1)
            last_played = data.get("last_played", 0)
            days_ago = max(0, (now - last_played) / 86400000)
            recency = max(0.3, 0.9 ** days_ago)
            scored.append((name, count * recency))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:limit]

    def _top_tags(self, tags, limit=3):
        """Returns [tag_name, ...] sorted by count descending."""
        sorted_tags = sorted(tags.items(), key=lambda x: x[1], reverse=True)
        return [t for t, _ in sorted_tags[:limit]]

    def _recent_tracks_from_history(self, history_keys, limit=3):
        """Extract (artist, title) pairs from history key strings."""
        pairs = []
        for key in (history_keys or [])[:limit]:
            parts = key.split("||", 1)
            if len(parts) == 2:
                pairs.append((parts[0], parts[1]))
        return pairs

    # ------------------------------------------------------------------
    # Last.fm fetch strategies
    # ------------------------------------------------------------------

    def _similar_artist_tracks(self, artist_name):
        """Fetch similar artists → their top tracks."""
        data = _lastfm("artist.getSimilar", artist=artist_name, limit=8)
        similar = data.get("similarartists", {}).get("artist", [])
        if not similar:
            return []

        tracks = []
        for sa in similar[:5]:
            sa_name = sa.get("name", "")
            if not sa_name:
                continue
            top = _lastfm("artist.getTopTracks", artist=sa_name, limit=5)
            for t in top.get("toptracks", {}).get("track", []):
                tracks.append({
                    "title":      t.get("name", ""),
                    "artist":     t.get("artist", {}).get("name", sa_name),
                    "tag":        "",
                    "_source":    "artist_similar",
                    "_similar_to": artist_name,
                    "_reason":    f"Similar to {artist_name.title()}",
                })
        return tracks

    def _similar_tracks(self, artist_name, title):
        """Fetch tracks similar to a specific track."""
        data = _lastfm("track.getSimilar", artist=artist_name, track=title, limit=12)
        similar = data.get("similartracks", {}).get("track", [])
        tracks = []
        for t in similar:
            tracks.append({
                "title":   t.get("name", ""),
                "artist":  t.get("artist", {}).get("name", ""),
                "tag":     "",
                "_source": "track_similar",
                "_reason": f"Because you played {title.title()[:30]}",
            })
        return tracks

    def _tag_top_tracks(self, tag):
        """Fetch top tracks for a tag."""
        data = _lastfm("tag.getTopTracks", tag=tag, limit=20)
        raw = data.get("tracks", {}).get("track", [])
        tracks = []
        for t in raw:
            tracks.append({
                "title":   t.get("name", ""),
                "artist":  t.get("artist", {}).get("name", ""),
                "tag":     tag,
                "_source": "tag",
                "_reason": f"Because you like {tag}",
            })
        return tracks

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _profile_hash(self, artists, tags):
        """Quick hash of top artists + tags for cache invalidation."""
        top_a = sorted(artists.keys(), key=lambda k: artists[k].get("count", 0), reverse=True)[:5]
        top_t = sorted(tags.keys(), key=lambda k: tags[k], reverse=True)[:3]
        raw = "|".join(top_a + top_t)
        return hashlib.md5(raw.encode()).hexdigest()

    def _tier_shuffle(self, items, tier_width=0.1):
        """Shuffle items within score tiers for variety."""
        if len(items) <= 2:
            return
        i = 0
        while i < len(items):
            base_score = items[i].get("_score", 0)
            j = i
            while j < len(items) and items[j].get("_score", 0) >= base_score - tier_width:
                j += 1
            tier = items[i:j]
            random.shuffle(tier)
            items[i:j] = tier
            i = j
