import time
import pytest
from unittest.mock import MagicMock

def test_rolling_energy_empty_returns_zero(monkeypatch):
    from audio_monitor import AudioMonitor
    m = AudioMonitor()
    assert m.rolling_energy() == 0.0

def test_rolling_energy_reflects_recent_peaks():
    from audio_monitor import AudioMonitor
    m = AudioMonitor(window_seconds=2.0)
    for peak in [0.9, 0.8, 0.85]:
        m._record_peak(peak, time.time())
    e = m.rolling_energy()
    assert 0.7 < e < 1.0

def test_rolling_energy_ignores_old_peaks():
    from audio_monitor import AudioMonitor
    m = AudioMonitor(window_seconds=1.0)
    m._record_peak(0.95, time.time() - 3.0)
    m._record_peak(0.05, time.time())
    assert m.rolling_energy() < 0.2

def test_rolling_energy_weights_recent_higher():
    from audio_monitor import AudioMonitor
    m_recent_high = AudioMonitor(window_seconds=60.0)
    m_recent_low  = AudioMonitor(window_seconds=60.0)
    now = time.time()
    for m, peaks in [(m_recent_high, [0.1, 0.1, 0.9]),
                     (m_recent_low,  [0.9, 0.1, 0.1])]:
        for i, p in enumerate(peaks):
            m._record_peak(p, now + i)
    assert m_recent_high.rolling_energy() > m_recent_low.rolling_energy()
