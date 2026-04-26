import pytest
from unittest.mock import patch, MagicMock

@pytest.fixture(autouse=True)
def _fake_api_key(monkeypatch):
    monkeypatch.setenv("LFM_API_KEY", "testkey")
    import vibe_engine
    monkeypatch.setattr(vibe_engine, "LASTFM_API_KEY", "testkey")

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

def test_tier_from_energy_boundaries():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    assert engine.tier_from_energy(0.35) == "mid"   # exclusive upper bound for low
    assert engine.tier_from_energy(0.70) == "high"  # exclusive upper bound for mid

def test_tags_for_vibe_uses_tier():
    from vibe_engine import VibeEngine, VIBE_MAP
    engine = VibeEngine()
    tags = engine.tags_for("tactical_shooter", "high")
    assert tags == VIBE_MAP["tactical_shooter"]["high"]

def test_tags_for_vibe_falls_back_on_unknown_genre():
    from vibe_engine import VibeEngine, DEFAULT_TAGS
    engine = VibeEngine()
    tags = engine.tags_for("fake_genre", "mid")
    assert tags == DEFAULT_TAGS["mid"]

def test_vibe_lock_overrides_energy():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    engine.set_lock("low")
    assert engine.derive_tier(0.95) == "low"

def test_vibe_lock_cleared_restores_auto():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    engine.set_lock("high")
    engine.set_lock(None)
    assert engine.derive_tier(0.0) == "low"

def test_set_lock_rejects_invalid_tier():
    from vibe_engine import VibeEngine
    engine = VibeEngine()
    with pytest.raises(ValueError):
        engine.set_lock("ultra")
