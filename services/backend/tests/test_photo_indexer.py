"""Unit tests for Read-Only Offline Multimodal Visual Asset & Photo Indexer (Phase 54-03)."""

import os
import shutil
import tempfile
from pathlib import Path
from PIL import Image
import pytest

from services.backend.safety.registry import registry
from services.backend.schemas.photo_search import AspectRatioType
from services.backend.search.hybrid_search_core import HybridSearchCore
from services.backend.search.multimodal_photo_indexer import MultimodalPhotoIndexer
import services.backend.tools.photo_search_tools as photo_tools


@pytest.fixture
def temp_photo_dir():
    """Create a temporary directory for synthetic test photos."""
    temp_dir = tempfile.mkdtemp(prefix="phenom_test_photos_")
    yield Path(temp_dir)
    shutil.rmtree(temp_dir, ignore_errors=True)


def test_rule_6_compliance_and_zero_mutations():
    """Verify strict AGENTS.md Rule 6 invariant: zero mutation methods exist on indexer."""
    indexer = MultimodalPhotoIndexer()
    assert indexer.is_rule_6_compliant is True

    # Assert no mutation methods exist on class
    forbidden_names = [
        "delete", "remove_from_disk", "rename", "move",
        "edit", "write_image", "delete_file", "trash"
    ]
    for name in forbidden_names:
        assert not hasattr(indexer, name), f"Rule 6 violation: indexer contains '{name}' method"


def test_photo_indexer_color_and_scene_classification(temp_photo_dir: Path):
    """Test visual scene heuristics: warm sunset, ocean blue, nature green, and document."""
    core = HybridSearchCore(vector_dim=128)
    indexer = MultimodalPhotoIndexer(search_core=core)

    # 1. Warm Sunset Image
    sunset_path = temp_photo_dir / "sunset_at_beach.jpg"
    img_sunset = Image.new("RGB", (800, 600), color=(255, 120, 20))
    img_sunset.save(str(sunset_path), "JPEG")

    meta_sunset = indexer.index_photo(str(sunset_path))
    assert meta_sunset is not None
    assert meta_sunset.dominant_color == "warm_amber"
    assert "sunset" in meta_sunset.visual_tags
    assert meta_sunset.aspect_ratio_type == AspectRatioType.LANDSCAPE

    # 2. Ocean Blue Image
    ocean_path = temp_photo_dir / "deep_sea.jpg"
    img_ocean = Image.new("RGB", (600, 800), color=(20, 90, 240))
    img_ocean.save(str(ocean_path), "JPEG")

    meta_ocean = indexer.index_photo(str(ocean_path))
    assert meta_ocean is not None
    assert meta_ocean.dominant_color == "ocean_blue"
    assert "ocean" in meta_ocean.visual_tags or "water" in meta_ocean.visual_tags
    assert meta_ocean.aspect_ratio_type == AspectRatioType.PORTRAIT

    # 3. Nature Green Image
    forest_path = temp_photo_dir / "forest_hike.png"
    img_forest = Image.new("RGB", (600, 600), color=(25, 210, 45))
    img_forest.save(str(forest_path), "PNG")

    meta_forest = indexer.index_photo(str(forest_path))
    assert meta_forest is not None
    assert meta_forest.dominant_color == "nature_green"
    assert "nature" in meta_forest.visual_tags
    assert meta_forest.aspect_ratio_type == AspectRatioType.SQUARE

    # 4. Light Document / Receipt Image
    receipt_path = temp_photo_dir / "grocery_receipt.png"
    img_receipt = Image.new("RGB", (400, 700), color=(245, 245, 245))
    img_receipt.save(str(receipt_path), "PNG")

    meta_receipt = indexer.index_photo(str(receipt_path))
    assert meta_receipt is not None
    assert meta_receipt.dominant_color == "mono_light"
    assert "receipt" in meta_receipt.visual_tags or "document" in meta_receipt.visual_tags

    # 5. Screenshot (1920x1080)
    screen_path = temp_photo_dir / "screenshot_browser.png"
    img_screen = Image.new("RGB", (1920, 1080), color=(30, 30, 30))
    img_screen.save(str(screen_path), "PNG")

    meta_screen = indexer.index_photo(str(screen_path))
    assert meta_screen is not None
    assert meta_screen.is_screenshot is True
    assert "screenshot" in meta_screen.visual_tags


def test_multimodal_photo_search_queries(temp_photo_dir: Path):
    """Test natural language visual search queries."""
    core = HybridSearchCore(vector_dim=128)
    indexer = MultimodalPhotoIndexer(search_core=core)

    sunset_path = temp_photo_dir / "vacation_sunset.jpg"
    Image.new("RGB", (1000, 600), color=(250, 130, 30)).save(str(sunset_path), "JPEG")
    indexer.index_photo(str(sunset_path))

    screen_path = temp_photo_dir / "screenshot_terminal.png"
    Image.new("RGB", (1920, 1080), color=(10, 10, 10)).save(str(screen_path), "PNG")
    indexer.index_photo(str(screen_path))

    doc_path = temp_photo_dir / "tax_receipt.png"
    Image.new("RGB", (500, 800), color=(240, 240, 240)).save(str(doc_path), "PNG")
    indexer.index_photo(str(doc_path))

    # Query 1: "sunset"
    res_sunset = indexer.search_photos("sunset evening golden hour")
    assert len(res_sunset) > 0
    assert res_sunset[0].filename == "vacation_sunset.jpg"

    # Query 2: "screenshot"
    res_screen = indexer.search_photos("screenshot desktop capture")
    assert len(res_screen) > 0
    assert res_screen[0].filename == "screenshot_terminal.png"

    # Query 3: "receipt"
    res_receipt = indexer.search_photos("receipt document paper")
    assert len(res_receipt) > 0
    assert res_receipt[0].filename == "tax_receipt.png"


def test_registered_photo_tools(temp_photo_dir: Path):
    """Verify tool registration and Tier levels for Phase 54-03 tools."""
    tool_search = registry.get("search_photos_multimodal")
    tool_inspect = registry.get("inspect_photo_index_stats")
    tool_index = registry.get("index_photo_file")

    assert tool_search is not None
    assert tool_search.tier == 0

    assert tool_inspect is not None
    assert tool_inspect.tier == 0

    assert tool_index is not None
    assert tool_index.tier == 1

    # Test indexing a photo via tool
    sample_img = temp_photo_dir / "tool_test_photo.jpg"
    Image.new("RGB", (640, 480), color=(200, 100, 50)).save(str(sample_img), "JPEG")

    idx_res = tool_index.handler_fn(path=str(sample_img))
    assert idx_res["success"] is True
    assert idx_res["rule_6_verified"] is True

    # Test search via tool
    search_res = tool_search.handler_fn(query="photo")
    assert search_res["total_results"] >= 1
    assert "Rule 6" in search_res["rule_6_guarantee"]

    # Test inspect stats via tool
    stats_res = tool_inspect.handler_fn()
    assert stats_res["total_photos"] >= 1
    assert stats_res["rule_6_compliant"] is True
