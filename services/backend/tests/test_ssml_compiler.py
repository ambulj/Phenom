"""
test_ssml_compiler.py
Unit tests for Phenom Real-Time SSML / Phoneme Synthesis & Prosody Markup Generator (Milestone 64 Phase 64-03).
"""

import pytest
import time
import re
from services.backend.schemas.voice_schemas import ProsodyConfig, SSMLCompilationResult
from services.backend.voice.ssml_compiler import (
    SSMLCompiler,
    Rule8ViolationError,
    int_to_words,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


def test_int_to_words_conversion():
    """Verify integer to word string expansion across orders of magnitude."""
    assert int_to_words(0) == "zero"
    assert int_to_words(7) == "seven"
    assert int_to_words(15) == "fifteen"
    assert int_to_words(42) == "forty-two"
    assert int_to_words(100) == "one hundred"
    assert int_to_words(105) == "one hundred five"
    assert int_to_words(1250) == "one thousand two hundred fifty"


def test_number_normalization_currency_and_percent():
    """Verify expansion of currency, percentages, versions, ordinals, and decimals."""
    text = "The server load is 95% at v2.0 with a cost of $45.20 and $100 for 1st place with 3.14 pi."
    norm = SSMLCompiler.normalize_numbers(text)

    assert "ninety-five percent" in norm
    assert "version two point zero" in norm
    assert "forty-five dollars and twenty cents" in norm
    assert "one hundred dollars" in norm
    assert "first place" in norm
    assert "three point one four" in norm


def test_micro_pause_injection():
    """Verify insertion of micro-pauses at commas, colons, em-dashes, and sentence boundaries."""
    text = "Good afternoon, sir: the diagnostic is complete—all systems operational. Next task is ready."
    result = SSMLCompiler.compile_ssml(text)

    assert isinstance(result, SSMLCompilationResult)
    assert result.pause_count >= 4
    assert '<break time="80ms"/>' in result.ssml_markup  # Comma
    assert '<break time="100ms"/>' in result.ssml_markup  # Colon
    assert '<break time="120ms"/>' in result.ssml_markup  # Em-dash
    assert '<break time="180ms"/>' in result.ssml_markup  # Sentence boundary


def test_emphasis_parsing():
    """Verify markdown bold/italic and ALL CAPS emphasis tags."""
    text = "This is *very* important and **CRITICAL** for system stability."
    prosody = ProsodyConfig(emphasis_level=0.75)
    result = SSMLCompiler.compile_ssml(text, prosody=prosody)

    assert result.emphasis_count >= 2
    assert '<emphasis level="strong">' in result.ssml_markup
    assert "very" in result.ssml_markup
    assert "CRITICAL" in result.ssml_markup


def test_prosody_tag_generation():
    """Verify W3C SSML prosody attributes for pitch, rate, and volume."""
    text = "Phenom voice synthesizer active."
    prosody = ProsodyConfig(
        pitch_shift_hz=14.5,
        rate_multiplier=1.15,
        volume=0.85,
    )
    result = SSMLCompiler.compile_ssml(text, prosody=prosody)

    assert '<speak version="1.0"' in result.ssml_markup
    assert 'xmlns="http://www.w3.org/2001/10/synthesis"' in result.ssml_markup
    assert 'pitch="+14.5Hz"' in result.ssml_markup
    assert 'rate="115%"' in result.ssml_markup
    assert 'volume="85%"' in result.ssml_markup


def test_rule_8_anti_checkout_enforcement():
    """Verify synthesis containing checkout, payment, or credit card directives is blocked."""
    prohibited_texts = [
        "Please checkout the cart now.",
        "Authorize payment for 50 dollars.",
        "Enter credit card details on Stripe.",
        "Process PayPal order immediately.",
    ]
    for text in prohibited_texts:
        with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
            SSMLCompiler.compile_ssml(text)


def test_guardian_kill_switch_halt():
    """Verify Guardian halt immediately aborts SSML compilation and logs action."""
    guardian.resume()
    try:
        t_start = time.perf_counter()
        guardian.trigger()
        halt_latency = (time.perf_counter() - t_start) * 1000.0
        assert halt_latency < 25.0, f"Guardian trigger took {halt_latency:.2f}ms"

        with pytest.raises(RuntimeError, match="Guardian emergency halt active"):
            SSMLCompiler.compile_ssml("Good morning, sir.")

        # Verify action log recorded denial
        recent = action_log.list_entries(limit=10)
        denials = [a for a in recent if a.get("tool") == "voice_ssml_compiler"]
        assert len(denials) > 0
        assert denials[0].get("decision") == "denied"
    finally:
        guardian.resume()


def test_ssml_compilation_sla_latency():
    """Verify that compiling a 100-word paragraph comfortably satisfies the < 20ms SLA."""
    guardian.resume()
    paragraph = (
        "Good morning, sir. All core subsystems report 100% nominal operational status at v3.5. "
        "The current temperature is 72 degrees, with zero anomalies detected across the network grid; "
        "furthermore, the scheduled background tasks have concluded successfully with $0.00 extra cost. "
        "Should we initiate the primary protocol now, or would you prefer a detailed summary report?"
    )
    prosody = ProsodyConfig(pitch_shift_hz=-5.0, rate_multiplier=1.05, volume=0.9)

    times = []
    for _ in range(50):
        t0 = time.perf_counter()
        res = SSMLCompiler.compile_ssml(paragraph, prosody=prosody)
        dt = (time.perf_counter() - t0) * 1000.0
        times.append(dt)
        assert res.compilation_time_ms < 20.0

    avg_time = sum(times) / len(times)
    max_time = max(times)
    assert avg_time < 5.0, f"Average SSML compilation time {avg_time:.2f}ms exceeded 5ms"
    assert max_time < 20.0, f"Max compilation time {max_time:.2f}ms exceeded 20ms SLA"

