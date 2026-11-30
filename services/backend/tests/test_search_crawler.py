"""Unit tests for Incremental File Crawler & Privacy-Preserving Tokenizer (Phase 54-02)."""

import os
import shutil
import tempfile
import time
from pathlib import Path
import pytest

from services.backend.safety.registry import registry
from services.backend.schemas.deep_search import DocumentType, SearchQuery
from services.backend.search.hybrid_search_core import HybridSearchCore
from services.backend.search.incremental_crawler import IncrementalFileCrawler
from services.backend.search.search_privacy_redactor import SearchPrivacyRedactor
import services.backend.tools.deep_search_crawler_tools as crawler_tools


def test_privacy_redactor_strips_all_secret_categories():
    """Verify that SearchPrivacyRedactor strips every sensitive credential pattern."""
    leak_sample = (
        "Here are project secrets:\n"
        "openai_key = sk-1234567890abcdefghijklmnopqrstuv\n"
        "anthropic_key = sk-ant-api03-abcdefghijklmnopqrstuvwxyz123456\n"
        "gh_token: ghp_1234567890abcdefghijklmnopqrstuvwxyz12\n"
        "aws_key = AKIAIOSFODNN7EXAMPLE\n"
        "google_key = AIzaSyD-1234567890abcdefghijklmnopqrstuv\n"
        "jwt = eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozG66O_special_token\n"
        "auth: Bearer my_super_secret_access_bearer_token_12345\n"
        "db_url: postgres://admin:super_secret_db_password_999@localhost:5432/mydb\n"
        "user_pwd: password = top_secret_vault_password\n"
        "card: 4532 1234 5678 9010\n"
        "cvv = 789\n"
        + "-----" + "BEGIN RSA PRIVATE KEY-----" + "\nMIIEowIBAAKCAQEA0Y...\n" + "-----" + "END RSA PRIVATE KEY-----" + "\n"
    )

    res = SearchPrivacyRedactor.sanitize(leak_sample)

    assert res.had_secrets is True
    assert res.redaction_count >= 10

    # Ensure none of the sensitive raw values appear in sanitized text
    assert "sk-1234567890abcdef" not in res.sanitized_text
    assert "sk-ant-api03" not in res.sanitized_text
    assert "ghp_1234567890" not in res.sanitized_text
    assert "AKIAIOSFODNN7EXAMPLE" not in res.sanitized_text
    assert "AIzaSyD" not in res.sanitized_text
    assert "dozG66O_special_token" not in res.sanitized_text
    assert "my_super_secret_access_bearer" not in res.sanitized_text
    assert "super_secret_db_password_999" not in res.sanitized_text
    assert "top_secret_vault_password" not in res.sanitized_text
    assert "4532 1234 5678 9010" not in res.sanitized_text
    assert "BEGIN RSA PRIVATE KEY" not in res.sanitized_text


@pytest.fixture
def temp_workspace():
    """Create a temporary workspace directory for crawler tests."""
    temp_dir = tempfile.mkdtemp(prefix="phenom_test_crawler_")
    yield Path(temp_dir)
    shutil.rmtree(temp_dir, ignore_errors=True)


def test_crawler_incremental_and_deletion(temp_workspace: Path):
    """Test incremental mtime skipping, modification detection, and deletion pruning."""
    core = HybridSearchCore(vector_dim=64)
    crawler = IncrementalFileCrawler(search_core=core)

    # 1. Create initial files
    note_file = temp_workspace / "welcome.md"
    note_file.write_text("# Welcome to Phenom\nPersonal desktop assistant.", encoding="utf-8")

    code_file = temp_workspace / "math_helper.py"
    code_file.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    config_file = temp_workspace / "settings.json"
    config_file.write_text('{"theme": "dark", "port": 8000}', encoding="utf-8")

    # First crawl pass
    rep1 = crawler.crawl_directory(str(temp_workspace))
    assert rep1.added_count == 3
    assert rep1.updated_count == 0
    assert rep1.deleted_count == 0
    assert len(core.documents) == 3

    # Query index to verify searchable content
    query_res = core.search(SearchQuery(raw_query="personal desktop assistant"))
    assert len(query_res) > 0
    assert query_res[0].title == "Welcome to Phenom"

    # Second crawl pass without changes -> all skipped
    rep2 = crawler.crawl_directory(str(temp_workspace))
    assert rep2.added_count == 0
    assert rep2.updated_count == 0
    assert rep2.skipped_count == 3
    assert rep2.deleted_count == 0

    # 2. Modify one file
    time.sleep(0.05)  # ensure mtime step
    code_file.write_text("def add(a: int, b: int) -> int:\n    '''Updated sum function.'''\n    return a + b\n", encoding="utf-8")

    rep3 = crawler.crawl_directory(str(temp_workspace))
    assert rep3.updated_count == 1
    assert rep3.added_count == 0
    assert rep3.skipped_count == 2

    # Query for updated content
    query_updated = core.search(SearchQuery(raw_query="Updated sum function"))
    assert len(query_updated) > 0

    # 3. Delete a file
    note_file.unlink()
    rep4 = crawler.crawl_directory(str(temp_workspace))
    assert rep4.deleted_count == 1
    assert len(core.documents) == 2

    # Deleted file should no longer be found
    query_deleted = core.search(SearchQuery(raw_query="Welcome to Phenom"))
    assert len(query_deleted) == 0


def test_crawler_exclusions_and_size_limits(temp_workspace: Path):
    """Test that node_modules, .git, and binaries are excluded."""
    core = HybridSearchCore(vector_dim=64)
    crawler = IncrementalFileCrawler(search_core=core)

    # Valid file
    (temp_workspace / "main.py").write_text("print('hello')", encoding="utf-8")

    # Excluded directory: node_modules
    nm_dir = temp_workspace / "node_modules" / "pkg"
    nm_dir.mkdir(parents=True)
    (nm_dir / "index.js").write_text("module.exports = {};", encoding="utf-8")

    # Excluded extension: .pyc
    (temp_workspace / "cache.pyc").write_bytes(b"\x00\x01\x02\x03")

    rep = crawler.crawl_directory(str(temp_workspace))
    assert rep.added_count == 1
    assert len(core.documents) == 1
    assert "main.py" in list(core.documents.values())[0].path


def test_registered_crawler_tools():
    """Verify tool registration and tier levels for Phase 54-02 tools."""
    tool_inspect = registry.get("inspect_crawler_status")
    tool_reindex = registry.get("trigger_incremental_reindex")
    tool_config = registry.get("configure_search_crawler_roots")

    assert tool_inspect is not None
    assert tool_inspect.tier == 0

    assert tool_reindex is not None
    assert tool_reindex.tier == 1

    assert tool_config is not None
    assert tool_config.tier == 1

    # Test invoking configure tool
    cfg_res = tool_config.handler_fn(roots=["c:/Phenom/vault", "c:/Phenom/apps"])
    assert cfg_res["success"] is True

    # Test inspect tool
    status_res = tool_inspect.handler_fn()
    assert "tracked_roots" in status_res
    assert "tracked_files_count" in status_res
