"""Tests for Phase 66-04 Adaptive BiomeEngine."""

import time
from services.backend.ui.biome_engine import BiomeEngine
from services.backend.safety.guardian import guardian


def test_biome_engine_resolves_ide_writing_gaming_and_default():
    guardian.resume()
    eng = BiomeEngine()

    assert eng.resolve_biome(process_name="Code.exe", window_title="Phenom - VS Code", gaming_mode_active=False).biome_id == "code_cyan"
    assert eng.resolve_biome(process_name="Obsidian.exe", window_title="Daily Notes", gaming_mode_active=False).biome_id == "writing_slate"
    g = eng.resolve_biome(process_name="explorer.exe", gaming_mode_active=True)
    assert g.biome_id == "gaming_stealth"
    assert g.suppress_audio_fx is True
    assert g.glow_intensity == 0.0
    assert eng.resolve_biome(process_name="chrome.exe", gaming_mode_active=False).biome_id == "sovereign_default"


def test_biome_engine_guardian_halt_override_under_sla():
    eng = BiomeEngine()
    guardian.trigger("Test halt")
    try:
        t0 = time.perf_counter()
        b = eng.resolve_biome(process_name="Code.exe", gaming_mode_active=False)
        assert (time.perf_counter() - t0) * 1000 < 25.0
        assert b.biome_id == "halted_crimson"
        assert b.suppress_audio_fx is True
    finally:
        guardian.resume()
