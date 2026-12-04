"""Tests for leaked function-call JSON sanitization and model override persistence."""

from services.backend.conversation.stream_sanitizer import stream_sanitizer
from services.backend.router.dynamic_model_router import (
    MODEL_CODER,
    MODEL_FAST_CHAT,
    MODEL_REASONER,
    dynamic_model_router,
)


def test_stream_sanitizer_strips_leaked_function_json():
    leaks = [
        '{"type":"function","name":"git commit",}',
        '{"type": "function", "name": "inspect_system_status", "parameters": {}}',
        '{"name": "transform_text_structure", "arguments": {"text": "Paris"}}',
    ]
    for raw in leaks:
        res = stream_sanitizer.sanitize(raw)
        assert res.clean_text == ""
        assert res.has_stripped_telemetry is True

    mixed = 'The capital of France is Paris. {"type":"function","name":"transform_text_structure","parameters":{}}'
    res_mixed = stream_sanitizer.sanitize(mixed)
    assert res_mixed.clean_text == "The capital of France is Paris."
    assert res_mixed.has_stripped_telemetry is True

    assert stream_sanitizer.sanitize("}").clean_text == ""
    assert stream_sanitizer.sanitize("{}").clean_text == ""


def test_prompt_needs_tools_skips_casual_chat():
    from services.backend.conversation.stream_sanitizer import prompt_needs_tools

    assert prompt_needs_tools("Bhai lunch hua? 1 word.") is False
    assert prompt_needs_tools("Coffee or tea? 1 word.") is False
    assert prompt_needs_tools("What is 2+2?") is False
    assert prompt_needs_tools("open notepad") is True
    assert prompt_needs_tools("git status") is True
    assert prompt_needs_tools("What is 15 percent of 200?") is True


def test_manual_override_holds_across_coding_prompts():
    try:
        dynamic_model_router.set_override(MODEL_REASONER)
        model, _, _, _ = dynamic_model_router.resolve_target_model("def binary_search(arr, x): return -1")
        assert model == MODEL_REASONER

        dynamic_model_router.set_override(MODEL_FAST_CHAT)
        model2, _, _, _ = dynamic_model_router.resolve_target_model("SELECT * FROM users;")
        assert model2 == MODEL_FAST_CHAT

        dynamic_model_router.set_override(None)
        model3, task3, _, _ = dynamic_model_router.resolve_target_model("def binary_search(arr, x): return -1")
        assert model3 == MODEL_CODER
        assert task3 == "code"
    finally:
        dynamic_model_router.set_override(None)
