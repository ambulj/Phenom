"""
Unit & Integration Tests for Universal Polyglot Data Transformer (Phase 57-02).
Tests syntax auto-detection, lossless bidirectional conversions, sub-50ms latency SLA, and Tier 0 tools.
"""

import time
import json
import pytest

from services.backend.schemas.context_interop import (
    DataFormat,
    TransformRequest,
    TransformResult,
)
from services.backend.interop.polyglot_data_transformer import PolyglotDataTransformer
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
import services.backend.tools.data_transform_tools  # Ensure registered


def test_format_auto_detection():
    """Verify syntax inference across supported data formats."""
    # JSON
    assert PolyglotDataTransformer.detect_format('{"service": "phenom", "port": 8000}') == DataFormat.JSON
    assert PolyglotDataTransformer.detect_format('[{"id": 1}, {"id": 2}]') == DataFormat.JSON

    # Markdown Table
    md = "| Name | Status |\n| :--- | :--- |\n| Core | Active |\n| Vision | Online |"
    assert PolyglotDataTransformer.detect_format(md) == DataFormat.MARKDOWN_TABLE

    # CSV
    csv_str = "user,role,active\nalice,admin,true\nbob,user,false"
    assert PolyglotDataTransformer.detect_format(csv_str) == DataFormat.CSV

    # Python Literal
    py_literal = "{'endpoint': '/api/v1/status', 'timeout': 30}"
    assert PolyglotDataTransformer.detect_format(py_literal) == DataFormat.PYTHON_LITERAL

    # YAML
    yaml_str = "app: phenom\nversion: 57.0\nmodules:\n  - vision\n  - interop"
    assert PolyglotDataTransformer.detect_format(yaml_str) == DataFormat.YAML

    # Plain text
    assert PolyglotDataTransformer.detect_format("Just an ordinary log sentence.") == DataFormat.PLAIN_TEXT


def test_json_to_markdown_table_and_back():
    """Verify lossless conversion between JSON and Markdown tables."""
    source_json = json.dumps([
        {"id": "A101", "name": "Quantum Ledger", "value": 4500},
        {"id": "A102", "name": "Neural Synapse", "value": 9200},
    ])

    # Convert to Markdown Table
    req1 = TransformRequest(source_text=source_json, target_format=DataFormat.MARKDOWN_TABLE)
    res1 = PolyglotDataTransformer.transform(req1)

    assert res1.success is True
    assert res1.detected_format == DataFormat.JSON
    assert res1.target_format == DataFormat.MARKDOWN_TABLE
    assert "| id | name | value |" in res1.transformed_text
    assert "| A101 | Quantum Ledger | 4500 |" in res1.transformed_text

    # Convert back to JSON
    req2 = TransformRequest(source_text=res1.transformed_text, target_format=DataFormat.JSON)
    res2 = PolyglotDataTransformer.transform(req2)

    assert res2.success is True
    assert res2.target_format == DataFormat.JSON
    parsed_back = json.loads(res2.transformed_text)
    assert len(parsed_back) == 2
    assert parsed_back[0]["id"] == "A101"
    assert parsed_back[0]["name"] == "Quantum Ledger"
    assert parsed_back[0]["value"] == "4500" or parsed_back[0]["value"] == 4500


def test_csv_to_yaml_and_python():
    """Verify conversion from CSV to YAML and Python literals."""
    source_csv = "service,tier,state\nFastAPI,0,running\nPlaywright,1,idle\nOCR,0,standby"

    # Convert CSV to YAML
    req_yaml = TransformRequest(source_text=source_csv, target_format=DataFormat.YAML)
    res_yaml = PolyglotDataTransformer.transform(req_yaml)
    assert res_yaml.success is True
    assert "service: FastAPI" in res_yaml.transformed_text
    assert "tier: '0'" in res_yaml.transformed_text or "tier: 0" in res_yaml.transformed_text

    # Convert CSV to Python Literal
    req_py = TransformRequest(source_text=source_csv, target_format=DataFormat.PYTHON_LITERAL)
    res_py = PolyglotDataTransformer.transform(req_py)
    assert res_py.success is True
    assert "FastAPI" in res_py.transformed_text
    assert "[" in res_py.transformed_text and "{" in res_py.transformed_text


def test_sub_50ms_performance_sla():
    """Verify transformation of multi-row dataset strictly meets < 50ms SLA."""
    # Generate 50-row structured dataset
    data = [{"row_id": i, "label": f"Entity_{i}", "metric": i * 1.5} for i in range(50)]
    source_json = json.dumps(data)

    start_time = time.perf_counter()
    req = TransformRequest(source_text=source_json, target_format=DataFormat.MARKDOWN_TABLE)
    res = PolyglotDataTransformer.transform(req)
    elapsed_ms = (time.perf_counter() - start_time) * 1000.0

    assert res.success is True
    assert res.row_count == 50
    assert elapsed_ms < 50.0, f"Transformation latency {elapsed_ms:.2f}ms exceeded 50ms SLA"


def test_registered_transform_tools():
    """Verify data transform tools are registered as Tier 0."""
    expected_tools = [
        ("convert_clipboard_format", 0),
        ("transform_text_structure", 0),
    ]

    for tool_name, expected_tier in expected_tools:
        tool_def = registry.get(tool_name)
        assert tool_def is not None, f"Tool {tool_name} not found"
        assert tool_def.tier == expected_tier
        assert tool_def.preview_fn is not None


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution succeeds and respects Guardian halt."""
    transform_tool = registry.get("transform_text_structure")
    assert transform_tool is not None

    sample_json = '{"system": "phenom", "ready": true}'
    res = await transform_tool.handler_fn(text=sample_json, target_format="YAML")
    assert res["status"] == "success"
    assert "system: phenom" in res["result"]["transformed_text"]

    # Guardian halted state
    guardian._halted = True
    try:
        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await transform_tool.handler_fn(text=sample_json, target_format="YAML")
    finally:
        guardian.resume()
