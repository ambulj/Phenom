"""
test_clipboard_transforms.py
Unit tests for Phase 63-03: Smart Transformation Engine & Semantic Paste Synthesizer.
Verifies URL tracker stripping, Markdown table conversion to JSON/CSV, code formatting,
Tier 1 tool registration, and Guardian kill switch halt.
"""

import json
import pytest
from services.backend.clipboard.clipboard_transformer import ClipboardTransformer
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.tools.clipboard_transform_tool import synthesize_clipboard_transform


def test_strip_url_tracking_parameters():
    url_with_tracking = (
        "https://www.amazon.com/dp/B08N5WRWNW?"
        "utm_source=newsletter&utm_medium=email&utm_campaign=summer_sale&fbclid=IwAR2xyz&ref=product_page"
    )
    clean = ClipboardTransformer.strip_url_tracking(url_with_tracking)
    assert "utm_source" not in clean
    assert "utm_medium" not in clean
    assert "utm_campaign" not in clean
    assert "fbclid" not in clean
    assert "ref=product_page" in clean
    assert clean.startswith("https://www.amazon.com/dp/B08N5WRWNW?")


def test_markdown_table_to_json_and_csv():
    md_table = """
    | Product | Price | InStock |
    | :--- | :---: | ---: |
    | Laptop | $1200 | True |
    | Mouse | $25 | False |
    """
    json_out = ClipboardTransformer.markdown_table_to_json(md_table)
    data = json.loads(json_out)
    assert len(data) == 2
    assert data[0]["Product"] == "Laptop"
    assert data[0]["Price"] == "$1200"
    assert data[1]["InStock"] == "False"

    csv_out = ClipboardTransformer.markdown_table_to_csv(md_table)
    assert "Product,Price,InStock" in csv_out
    assert "Laptop,$1200,True" in csv_out


def test_json_and_csv_to_markdown_table():
    sample_data = [
        {"Server": "web-01", "CPU": "15%", "Status": "ONLINE"},
        {"Server": "db-01", "CPU": "45%", "Status": "ONLINE"},
    ]
    md_from_json = ClipboardTransformer.json_to_markdown_table(json.dumps(sample_data))
    assert "| Server | CPU | Status |" in md_from_json
    assert "| --- | --- | --- |" in md_from_json
    assert "| web-01 | 15% | ONLINE |" in md_from_json

    sample_csv = "Host,Port,Protocol\nlocalhost,8000,HTTP\n127.0.0.1,5432,Postgres"
    md_from_csv = ClipboardTransformer.csv_to_markdown_table(sample_csv)
    assert "| Host | Port | Protocol |" in md_from_csv
    assert "| localhost | 8000 | HTTP |" in md_from_csv


def test_format_code_block_and_extraction():
    raw_code = "def greet(name):\n    return f'Hello, {name}'"
    fenced = ClipboardTransformer.format_code_block(raw_code, language="python")
    assert fenced.startswith("```python\n")
    assert fenced.endswith("\n```")
    assert "def greet(name):" in fenced

    extracted = ClipboardTransformer.extract_raw_code(fenced)
    assert extracted == raw_code


@pytest.mark.asyncio
async def test_synthesize_clipboard_transform_tool_success():
    tool = registry.get("synthesize_clipboard_transform")
    assert tool is not None
    assert tool.tier == 1

    # Test preview generator
    preview = tool.preview_fn({"operation": "markdown_to_json", "content": "| A | B |\n|---|---|\n| 1 | 2 |"})
    assert "markdown_to_json" in preview

    # Execute tool
    result = await synthesize_clipboard_transform(
        operation="markdown_to_json",
        content="| City | Country |\n|---|---|\n| Tokyo | Japan |",
    )
    assert result["status"] == "success"
    assert "Tokyo" in result["transformed_content"]
    assert "Japan" in result["transformed_content"]


@pytest.mark.asyncio
async def test_synthesize_clipboard_transform_tool_guardian_halt():
    guardian.trigger()
    try:
        assert guardian.is_halted is True
        result = await synthesize_clipboard_transform(
            operation="strip_url_tracking",
            content="https://example.com/?utm_source=test",
        )
        assert result["status"] == "halted"
        assert result["error"] == "GUARDIAN_HALTED"
    finally:
        guardian.resume()
