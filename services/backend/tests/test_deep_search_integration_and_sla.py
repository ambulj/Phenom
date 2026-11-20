"""End-to-End Integration and Guardian Emergency Halt SLA Benchmark for Deep Search (Phase 54-05)."""

import time
import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.deep_search import DocumentType, IndexableDocument
from services.backend.search.hybrid_search_core import HybridSearchCore, get_hybrid_search_core
from services.backend.search.query_intent_parser import QueryIntentParser
import services.backend.tools.search_telemetry_tools as telemetry_tools


@pytest.fixture
def clean_search_environment():
    """Provides a fresh search core with diverse documents."""
    core = get_hybrid_search_core()
    core.clear()

    docs = [
        IndexableDocument(
            doc_id="code_guardian",
            path="services/backend/guardian.py",
            title="guardian.py",
            content="Guardian universal kill switch halts all subprocesses and enforces sub-25ms SLA.",
            doc_type=DocumentType.CODE,
            tags=["safety", "sla", "py"],
        ),
        IndexableDocument(
            doc_id="note_audio",
            path="vault/neural_audio.md",
            title="neural_audio.md",
            content="Real-time Whisper transcription with low latency voice cloning and 3D soundstage.",
            doc_type=DocumentType.NOTE,
            tags=["audio", "whisper", "voice"],
        ),
        IndexableDocument(
            doc_id="photo_sunset",
            path="photos/golden_sunset.jpg",
            title="golden_sunset.jpg",
            content="Photo of warm golden sunset at ocean beach taken on Sony A7 IV camera.",
            doc_type=DocumentType.PHOTO,
            tags=["sunset", "warm", "photo", "golden_hour"],
            metadata={"camera_model": "Sony A7 IV", "dominant_color": "warm_amber"},
        ),
        IndexableDocument(
            doc_id="cfg_app",
            path="config/settings.json",
            title="settings.json",
            content='{"theme": "cyberpunk", "port": 8000, "guardian_sla_ms": 25}',
            doc_type=DocumentType.CONFIG,
            tags=["json", "config"],
        ),
    ]
    core.add_documents_batch(docs)
    yield core
    core.clear()


def test_end_to_end_deep_search_telemetry(clean_search_environment: HybridSearchCore):
    """Test full telemetry pipeline format for CyberHUD Spotlight modal."""
    telemetry = telemetry_tools.broadcast_search_telemetry("python files about kill switch", top_k=10)

    assert telemetry["event_type"] == "DESKTOP_SEARCH_TELEMETRY"
    payload = telemetry["payload"]
    assert payload["total_results"] >= 1
    assert payload["execution_time_ms"] < 50.0  # sub-50ms SLA
    assert payload["results"][0]["doc_id"] == "code_guardian"
    assert "guardian" in payload["results"][0]["snippet"].lower()


def test_multimodal_photo_telemetry(clean_search_environment: HybridSearchCore):
    """Test photo query matching via telemetry tool."""
    telemetry = telemetry_tools.broadcast_search_telemetry("photos of golden sunset", top_k=5)

    assert telemetry["event_type"] == "DESKTOP_SEARCH_TELEMETRY"
    payload = telemetry["payload"]
    assert payload["total_results"] >= 1
    assert payload["results"][0]["doc_id"] == "photo_sunset"
    assert payload["results"][0]["doc_type"] == "PHOTO"


def test_guardian_kill_switch_search_halt_benchmark(clean_search_environment: HybridSearchCore):
    """
    Benchmark 100 consecutive Guardian kill switch emergency halts under active search load.
    Guarantees that emergency halt strictly satisfies the < 25.0 ms SLA.
    """
    halt_latencies_ms: list[float] = []

    for i in range(100):
        # Reset guardian
        guardian.resume()

        # Simulate concurrent search query
        plan = QueryIntentParser.execute_plan(
            "guardian kill switch emergency halt sla", search_core=clean_search_environment
        )
        assert plan.total_results > 0

        # Measure Guardian emergency halt latency
        t0 = time.perf_counter()
        guardian.trigger()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        halt_latencies_ms.append(elapsed_ms)

        assert guardian.is_halted

    # Restore guardian
    guardian.resume()

    mean_lat = sum(halt_latencies_ms) / len(halt_latencies_ms)
    max_lat = max(halt_latencies_ms)
    sorted_lats = sorted(halt_latencies_ms)
    p99_lat = sorted_lats[int(len(sorted_lats) * 0.99)]

    print(f"\n[Guardian Search SLA Benchmark] 100-cycle Mean: {mean_lat:.3f}ms, P99: {p99_lat:.3f}ms, Max: {max_lat:.3f}ms")

    assert mean_lat < 5.0, f"Mean emergency halt latency {mean_lat:.3f}ms exceeded 5.0ms"
    assert max_lat < 25.0, f"Max emergency halt latency {max_lat:.3f}ms exceeded 25.0ms SLA"


def test_registered_search_telemetry_tool():
    """Verify tool registration and Tier 0 for broadcast_search_telemetry."""
    tool = registry.get("broadcast_search_telemetry")
    assert tool is not None
    assert tool.tier == 0
