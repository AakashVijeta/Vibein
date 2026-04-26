"""
The master list of supported games.
Add new games here — the detector will pick them up automatically.

HOW TO ADD A NEW GAME:
  1. Find the exact .exe name (Task Manager > Details tab while game is running)
  2. Add an entry below following the same format
  3. Save the file — no other changes needed anywhere
"""

# Each key is the exact .exe filename Windows shows in Task Manager.
# Each value is a dict with:
#   name    → human-readable name for the UI
#   genre   → used by the vibe matcher to select music style
#   bpm     → [min, max] BPM range that fits this game's energy
#   vocals  → True if songs with lyrics are fine, False for instrumental only

GAME_DATABASE = {

    # -------------------------------------------------------------------------
    # TACTICAL / COMPETITIVE SHOOTERS
    # Fast-paced, high-focus. Instrumentals only so callouts stay clear.
    # -------------------------------------------------------------------------
    "VALORANT-Win64-Shipping.exe": {
        "name": "Valorant",
        "genre": "tactical_shooter",
        "bpm": [100, 140],
        "vocals": False,
    },
    "csgo.exe": {
        "name": "CS:GO",
        "genre": "tactical_shooter",
        "bpm": [100, 140],
        "vocals": False,
    },
    "cs2.exe": {
        "name": "CS2",
        "genre": "tactical_shooter",
        "bpm": [100, 140],
        "vocals": False,
    },

    # -------------------------------------------------------------------------
    # BATTLE ROYALE
    # High energy, chaotic — vocals are fine since the pace carries the vibe.
    # -------------------------------------------------------------------------
    "r5apex.exe": {
        "name": "Apex Legends",
        "genre": "battle_royale",
        "bpm": [120, 160],
        "vocals": True,
    },
    "Fortnite.exe": {
        "name": "Fortnite",
        "genre": "battle_royale",
        "bpm": [110, 150],
        "vocals": True,
    },
    "PUBG.exe": {
        "name": "PUBG",
        "genre": "battle_royale",
        "bpm": [110, 145],
        "vocals": True,
    },

    # -------------------------------------------------------------------------
    # ACTION RPG
    # Epic, cinematic feel. No vocals — the game's own audio drama matters.
    # -------------------------------------------------------------------------
    "eldenring.exe": {
        "name": "Elden Ring",
        "genre": "action_rpg",
        "bpm": [80, 130],
        "vocals": False,
    },
    "DarkSoulsIII.exe": {
        "name": "Dark Souls III",
        "genre": "action_rpg",
        "bpm": [80, 120],
        "vocals": False,
    },
    "sekiro.exe": {
        "name": "Sekiro",
        "genre": "action_rpg",
        "bpm": [90, 130],
        "vocals": False,
    },
    "HogwartsLegacy.exe": {
        "name": "Hogwarts Legacy",
        "genre": "action_rpg",
        "bpm": [75, 115],
        "vocals": False,
    },

    # -------------------------------------------------------------------------
    # OPEN WORLD RPG
    # Exploration-heavy. Atmospheric, mid-tempo. Some vocals are fine.
    # -------------------------------------------------------------------------
    "witcher3.exe": {
        "name": "The Witcher 3",
        "genre": "open_world_rpg",
        "bpm": [70, 110],
        "vocals": False,
    },
    "Cyberpunk2077.exe": {
        "name": "Cyberpunk 2077",
        "genre": "open_world_rpg",
        "bpm": [90, 130],
        "vocals": True,
    },
    "RDR2.exe": {
        "name": "Red Dead Redemption 2",
        "genre": "open_world_rpg",
        "bpm": [65, 100],
        "vocals": False,
    },
    "SkyrimSE.exe": {
        "name": "Skyrim SE",
        "genre": "open_world_rpg",
        "bpm": [70, 105],
        "vocals": False,
    },

    # -------------------------------------------------------------------------
    # CHILL / SIMULATION
    # Relaxed pace. Lo-fi, ambient, soft pop. Vocals totally fine.
    # -------------------------------------------------------------------------
    "Stardew Valley.exe": {
        "name": "Stardew Valley",
        "genre": "chill_simulation",
        "bpm": [60, 90],
        "vocals": True,
    },
    "Cities.exe": {
        "name": "Cities: Skylines",
        "genre": "chill_simulation",
        "bpm": [65, 95],
        "vocals": False,
    },
    "Sims4.exe": {
        "name": "The Sims 4",
        "genre": "chill_simulation",
        "bpm": [70, 100],
        "vocals": True,
    },
    "AnimalCrossing.exe": {
        "name": "Animal Crossing",
        "genre": "chill_simulation",
        "bpm": [60, 85],
        "vocals": True,
    },

    # -------------------------------------------------------------------------
    # RACING
    # High BPM, adrenaline. EDM, hip-hop, drum & bass. Vocals welcome.
    # -------------------------------------------------------------------------
    "ForzaHorizon5.exe": {
        "name": "Forza Horizon 5",
        "genre": "racing",
        "bpm": [130, 175],
        "vocals": True,
    },
    "F1_25.exe": {
        "name": "F1 25",
        "genre": "racing",
        "bpm": [130, 175],
        "vocals": True,
    },
    "f1_25.exe": {
        # EA app sometimes uses this alternate process name
        "name": "F1 25",
        "genre": "racing",
        "bpm": [130, 175],
        "vocals": True,
    },
    "F12025.exe": {
        # Another alternate seen in Steam discussions
        "name": "F1 25",
        "genre": "racing",
        "bpm": [130, 175],
        "vocals": True,
    },
    "NeedForSpeedUnbound.exe": {
        "name": "NFS Unbound",
        "genre": "racing",
        "bpm": [125, 170],
        "vocals": True,
    },

    # -------------------------------------------------------------------------
    # HORROR
    # Tense, slow-burn. Ambient, dark instrumentals only.
    # -------------------------------------------------------------------------
    "re2.exe": {
        "name": "Resident Evil 2",
        "genre": "horror",
        "bpm": [60, 90],
        "vocals": False,
    },
    "Phasmophobia.exe": {
        "name": "Phasmophobia",
        "genre": "horror",
        "bpm": [55, 80],
        "vocals": False,
    },
    "AlanWake2.exe": {
        "name": "Alan Wake 2",
        "genre": "horror",
        "bpm": [60, 90],
        "vocals": False,
    },

    # -------------------------------------------------------------------------
    # SPORTS
    # Upbeat, energetic. Hip-hop, pop, EDM. Vocals very welcome.
    # -------------------------------------------------------------------------
    "FIFA24.exe": {
        "name": "EA FC 24",
        "genre": "sports",
        "bpm": [120, 160],
        "vocals": True,
    },
    "FC25.exe": {
        "name": "EA FC 25",
        "genre": "sports",
        "bpm": [120, 160],
        "vocals": True,
    },
    "NBA2K25.exe": {
        "name": "NBA 2K25",
        "genre": "sports",
        "bpm": [90, 140],
        "vocals": True,
    },

}