"""
Phase 67-02: Daily-Driver Ergonomics Verification Suite
Tests:
1. Custom "Hey Phenom" openWakeWord ONNX training/export & inference + Guardian halt
2. 7-day SQLCipher/SQLite clipboard + OCR retention purge
3. Idle-only Documents + vault/ RAG indexing (skips when busy/gaming/halted)
4. Direct coding edit with automatic revert on test fail (and keep on pass)
5. 23:00-07:00 + Gaming Mode quiet hours policy
6. 50-cycle < 25 ms Guardian halt SLA
"""

from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from services.backend.clipboard.clipboard_storage import ClipboardStorage
from services.backend.ergonomics.daily_driver import (
    IdleRAGIndexer,
    QuietHoursPolicy,
    SafeCodeEditor,
    enforce_7_day_retention,
)
from services.backend.memory.visual_store import EncryptedVisualStore
from services.backend.safety.guardian import guardian
from services.backend.schemas.clipboard_schemas import ClipboardFormat, ClipboardItem
from services.backend.voice.wake_word_hey_phenom import (
    EMBEDDING_DIM,
    EMBEDDING_FRAMES,
    HeyPhenomConfig,
    HeyPhenomONNXScorer,
    train_and_export_hey_phenom_onnx,
)


def test_custom_hey_phenom_onnx_export_and_inference(tmp_path: Path):
    guardian.resume()
    onnx_path = train_and_export_hey_phenom_onnx(tmp_path / "hey_phenom.onnx", epochs=40)
    assert onnx_path.exists()
    assert onnx_path.stat().st_size > 1000

    scorer = HeyPhenomONNXScorer(HeyPhenomConfig(model_path=str(onnx_path), threshold=0.5))

    pos = np.zeros((EMBEDDING_FRAMES, EMBEDDING_DIM), dtype=np.float32)
    pos[:, :16] = 1.25
    res_pos = scorer.score_embedding(pos)
    assert res_pos["halted"] is False
    assert res_pos["detected"] is True
    assert res_pos["score"] >= 0.5

    neg = np.zeros((EMBEDDING_FRAMES, EMBEDDING_DIM), dtype=np.float32)
    res_neg = scorer.score_embedding(neg)
    assert res_neg["detected"] is False

    guardian.trigger("test_halt")
    try:
        res_halted = scorer.score_embedding(pos)
        assert res_halted["halted"] is True
        assert res_halted["detected"] is False
    finally:
        guardian.resume()


def test_7_day_clipboard_and_ocr_retention_purge(tmp_path: Path):
    guardian.resume()
    clip_store = ClipboardStorage(db_path=str(tmp_path / "clip.db"))
    ocr_store = EncryptedVisualStore(db_path=str(tmp_path / "ocr.db"))
    now = time.time()
    old_ts = now - (9 * 86400.0)

    clip_store.save_item(
        ClipboardItem(
            item_id="old-1",
            timestamp=old_ts,
            raw_format=ClipboardFormat.TEXT,
            content_text="old clipboard text",
            char_count=18,
            line_count=1,
            content_hash="hash-old-1",
        )
    )
    clip_store.save_item(
        ClipboardItem(
            item_id="new-1",
            timestamp=now,
            raw_format=ClipboardFormat.TEXT,
            content_text="fresh clipboard text",
            char_count=20,
            line_count=1,
            content_hash="hash-new-1",
        )
    )

    conn = ocr_store._get_connection()
    with conn:
        conn.execute(
            "INSERT INTO visual_timeline (timestamp, iso_time, process_name, window_title, text_content) VALUES (?, ?, ?, ?, ?)",
            (old_ts, "2026-01-01T00:00:00Z", "notepad.exe", "Old", "old ocr"),
        )
        conn.execute(
            "INSERT INTO visual_timeline (timestamp, iso_time, process_name, window_title, text_content) VALUES (?, ?, ?, ?, ?)",
            (now, "2026-12-01T00:00:00Z", "code.exe", "New", "new ocr"),
        )

    res = enforce_7_day_retention(clip_store, ocr_store, days=7)
    assert res.halted is False
    assert res.clipboard_deleted == 1
    assert res.ocr_deleted == 1
    assert clip_store.count_items() == 1
    assert ocr_store.get_timeline_stats()["total_records"] == 1
    ocr_store.close()


def test_idle_only_documents_and_vault_rag_indexing(tmp_path: Path):
    guardian.resume()
    docs_dir = tmp_path / "Documents"
    vault_dir = tmp_path / "vault"
    docs_dir.mkdir()
    vault_dir.mkdir()
    (docs_dir / "notes.md").write_text("# Phenom Notes\nLocal-first assistant.", encoding="utf-8")
    (vault_dir / "journal.txt").write_text("Daily log entry.", encoding="utf-8")

    indexer = IdleRAGIndexer(db_path=tmp_path / "rag.db")

    busy_res = indexer.index_if_idle([docs_dir, vault_dir], cpu_pct=85.0)
    assert busy_res.indexed_files == 0
    assert busy_res.skipped_reason and busy_res.skipped_reason.startswith("cpu_busy")

    gaming_res = indexer.index_if_idle([docs_dir, vault_dir], cpu_pct=5.0, active_process="valorant.exe")
    assert gaming_res.indexed_files == 0
    assert gaming_res.skipped_reason == "gaming_mode"

    idle_res = indexer.index_if_idle([docs_dir, vault_dir], cpu_pct=10.0, active_process="code.exe")
    assert idle_res.indexed_files == 2
    assert indexer.count_documents() == 2


def test_safe_code_editor_auto_reverts_on_test_fail(tmp_path: Path):
    guardian.resume()
    target = tmp_path / "sample_mod.py"
    original = "def add(a: int, b: int) -> int:\n    return a + b\n"
    target.write_text(original, encoding="utf-8")

    test_file = tmp_path / "test_sample_mod.py"
    test_file.write_text(
        "from sample_mod import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )

    bad_edit = "def add(a: int, b: int) -> int:\n    return a - b\n"
    fail_res = SafeCodeEditor.apply_edit_with_auto_revert(
        target,
        bad_edit,
        [sys.executable, "-m", "pytest", str(test_file), "-q"],
        cwd=tmp_path,
    )
    assert fail_res.applied is False
    assert fail_res.reverted is True
    assert target.read_text(encoding="utf-8") == original

    good_edit = "def add(a: int, b: int) -> int:\n    return int(a + b)\n"
    pass_res = SafeCodeEditor.apply_edit_with_auto_revert(
        target,
        good_edit,
        [sys.executable, "-m", "pytest", str(test_file), "-q"],
        cwd=tmp_path,
    )
    assert pass_res.applied is True
    assert pass_res.reverted is False
    assert target.read_text(encoding="utf-8") == good_edit


def test_quiet_hours_night_and_gaming_mode():
    policy = QuietHoursPolicy()
    late_night = policy.evaluate(now=datetime(2026, 12, 1, 23, 30), active_process="code.exe")
    assert late_night.quiet is True
    assert late_night.reason == "night_hours"

    early_morning = policy.evaluate(now=datetime(2026, 12, 1, 6, 15), active_process="code.exe")
    assert early_morning.quiet is True
    assert early_morning.reason == "night_hours"

    daytime_gaming = policy.evaluate(now=datetime(2026, 12, 1, 14, 0), active_process="eldenring.exe")
    assert daytime_gaming.quiet is True
    assert daytime_gaming.reason == "gaming_mode"

    daytime_coding = policy.evaluate(now=datetime(2026, 12, 1, 14, 0), active_process="code.exe")
    assert daytime_coding.quiet is False
    assert daytime_coding.reason == "none"


def test_50_cycle_guardian_halt_sla_for_ergonomics(tmp_path: Path):
    onnx_path = train_and_export_hey_phenom_onnx(tmp_path / "hey_phenom.onnx", epochs=15)
    scorer = HeyPhenomONNXScorer(HeyPhenomConfig(model_path=str(onnx_path)))
    indexer = IdleRAGIndexer(db_path=tmp_path / "rag.db")
    emb = np.zeros((EMBEDDING_FRAMES, EMBEDDING_DIM), dtype=np.float32)
    guardian.clear_callbacks()
    # Warm up first trigger/resume outside timed SLA loop
    guardian.trigger("sla_warmup")
    guardian.resume()

    latencies_ms = []
    for _ in range(50):
        t0 = time.perf_counter()
        guardian.trigger("sla_test")
        s_res = scorer.score_embedding(emb)
        r_res = indexer.index_if_idle([tmp_path], cpu_pct=5.0)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        guardian.resume()
        assert s_res["halted"] is True
        assert r_res.halted is True
        latencies_ms.append(elapsed_ms)
    assert (sum(latencies_ms) / len(latencies_ms)) < 25.0
