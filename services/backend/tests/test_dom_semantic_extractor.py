"""
Unit tests for Semantic DOM Decomposer & Visual Layout Extractor (Phase 55-02).
Verifies:
1. Boilerplate and clutter stripping (cookie banners, headers, footers, scripts).
2. Semantic HTML-to-Markdown conversion (headings, lists, tables, links, blockquotes).
3. In-browser interactive element mapping with bounding boxes and selectors.
4. Latency benchmark (< 100ms).
5. Safety tool registrations and Tier 0 read-only classifications.
"""

import time
import pytest

from services.backend.browser.dom_semantic_extractor import dom_extractor, DOMSemanticExtractor
from services.backend.browser.playwright_session_manager import session_manager
from services.backend.schemas.browser_copilot import BrowserConfig, BrowserLaunchMode
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.tools.browser_extraction_tools import (
    extract_page_content_markdown,
    extract_interactive_dom_elements,
)


@pytest.fixture(autouse=True)
async def cleanup_sessions():
    """Ensure clean browser state before and after each test."""
    guardian._halted = False
    yield
    guardian._halted = False
    try:
        await session_manager.close_all_sessions()
    except Exception:
        pass


def test_clutter_stripping():
    """Verify that ads, cookie banners, navigation, and scripts are stripped."""
    raw_html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Article with Clutter</title>
        <script>console.log("tracker");</script>
        <style>body { color: red; }</style>
    </head>
    <body>
        <header><nav><a href="/home">Home</a></nav></header>
        <div class="cookie-banner">Please accept all cookies! <button>Accept</button></div>
        <div id="ad-sidebar" class="advertisement">Buy our product now!</div>
        <article>
            <h1>Quantum Computing Breakthrough</h1>
            <p>Researchers have announced a fault-tolerant logical qubit system.</p>
        </article>
        <aside class="sidebar">Related links...</aside>
        <footer><p>Copyright 2026. All rights reserved.</p></footer>
    </body>
    </html>
    """

    extracted = dom_extractor.extract_content(raw_html=raw_html, url="https://example.com/quantum", title="Article with Clutter")

    # Clutter nodes must have been stripped
    assert extracted.clutter_removed_nodes >= 5
    assert "Please accept all cookies" not in extracted.markdown
    assert "Buy our product now" not in extracted.markdown
    assert "Copyright 2026" not in extracted.markdown
    assert "console.log" not in extracted.markdown

    # Core content must be preserved
    assert "# Quantum Computing Breakthrough" in extracted.markdown
    assert "fault-tolerant logical qubit system" in extracted.markdown
    assert "H1: Quantum Computing Breakthrough" in extracted.headings


def test_html_to_markdown_conversion():
    """Verify conversion of headings, lists, tables, blockquotes, code, and links."""
    html = """
    <div>
        <h1>Phenom Operating System</h1>
        <h2>Architecture Overview</h2>
        <p>Phenom is an autonomous sovereign desktop assistant.</p>
        <blockquote>Jarvis-style interactive intelligence.</blockquote>
        <ul>
            <li>Sub-25ms Guardian Kill Switch</li>
            <li>Local 8B Model Execution</li>
        </ul>
        <ol>
            <li>Initialize backend</li>
            <li>Start frontend</li>
        </ol>
        <table>
            <tr><th>Feature</th><th>SLA</th></tr>
            <tr><td>Guardian Halt</td><td>&lt; 25ms</td></tr>
            <tr><td>Hybrid Search</td><td>&lt; 50ms</td></tr>
        </table>
        <p>Visit the <a href="https://github.com/phenom">Official Repository</a> for source code.</p>
        <pre><code>def activate_phenom():\n    return True</code></pre>
    </div>
    """

    extracted = dom_extractor.extract_content(raw_html=html, url="https://phenom.local", title="Phenom OS")
    md = extracted.markdown

    assert "# Phenom Operating System" in md
    assert "## Architecture Overview" in md
    assert "autonomous sovereign desktop assistant" in md
    assert "> Jarvis-style interactive intelligence." in md
    assert "- Sub-25ms Guardian Kill Switch" in md
    assert "- Local 8B Model Execution" in md
    assert "1. Initialize backend" in md
    assert "2. Start frontend" in md
    assert "| Feature | SLA |" in md
    assert "| --- | --- |" in md
    assert "| Guardian Halt | < 25ms |" in md
    assert "[Official Repository](https://github.com/phenom)" in md
    assert "def activate_phenom():" in md


@pytest.mark.asyncio
async def test_interactive_element_mapping_on_live_page():
    """Verify browser-side interactive element mapping and bounding box extraction."""
    summary = await session_manager.launch_session(
        BrowserConfig(mode=BrowserLaunchMode.HEADLESS, viewport_width=1280, viewport_height=800)
    )
    session_id = summary.session_id

    html = """
    <!DOCTYPE html>
    <html>
    <head><title>Interactive Test Portal</title></head>
    <body style="margin: 0; padding: 20px;">
        <button id="submit-btn" style="width: 100px; height: 40px;">Submit Query</button>
        <a href="https://phenom.ai" class="nav-link" style="display: inline-block; margin-left: 20px;">Phenom AI</a>
        <input type="text" name="search_term" placeholder="Type search..." style="display: block; margin-top: 20px; width: 200px; height: 30px;" />
        <button id="hidden-btn" style="display: none;">Invisible Button</button>
    </body>
    </html>
    """
    data_url = f"data:text/html;charset=utf-8,{html}"

    nav_res = await session_manager.navigate(session_id, data_url)
    assert nav_res.success is True

    session = session_manager._sessions[session_id]
    extracted = await dom_extractor.extract_interactive_elements(session.page)

    assert extracted.total_elements >= 3

    # Check button mapping
    btn = next((e for e in extracted.elements if e.selector == "#submit-btn"), None)
    assert btn is not None
    assert btn.tag_name == "button"
    assert btn.element_type == "button"
    assert "Submit Query" in btn.text_label
    assert btn.bounding_box.width > 0
    assert btn.bounding_box.height > 0
    assert btn.is_visible is True

    # Check input mapping
    inp = next((e for e in extracted.elements if "search_term" in e.selector), None)
    assert inp is not None
    assert inp.tag_name == "input"
    assert inp.placeholder == "Type search..."

    # Check hidden button is NOT mapped
    hidden_btn = next((e for e in extracted.elements if e.selector == "#hidden-btn"), None)
    assert hidden_btn is None

    await session_manager.close_session(session_id)


@pytest.mark.asyncio
async def test_extraction_latency_benchmark():
    """Benchmark DOM extraction speed confirming < 100ms SLA."""
    html_sample = """
    <article>
        <h1>Performance Benchmark Page</h1>
        <p>Large paragraph testing extraction speed across multiple complex DOM elements.</p>
        <ul>""" + "".join([f"<li>Item number {i} in the long list</li>" for i in range(100)]) + """</ul>
        <table>""" + "".join([f"<tr><td>Col A {i}</td><td>Col B {i}</td></tr>" for i in range(50)]) + """</table>
    </article>
    """

    t0 = time.perf_counter()
    extracted = dom_extractor.extract_content(html_sample, url="https://bench.local", title="Benchmark")
    duration_ms = (time.perf_counter() - t0) * 1000.0

    print(f"\n[BENCHMARK] DOM Extraction Latency: {duration_ms:.2f}ms (SLA: < 100ms)")
    assert duration_ms < 100.0
    assert len(extracted.markdown) > 500


@pytest.mark.asyncio
async def test_registered_browser_extraction_tools():
    """Test Safety Engine tool definitions and Tier 0 classification for extraction tools."""
    tool_md = registry.get("extract_page_content_markdown")
    assert tool_md is not None
    assert tool_md.tier == 0

    tool_elem = registry.get("extract_interactive_dom_elements")
    assert tool_elem is not None
    assert tool_elem.tier == 0

    summary = await session_manager.launch_session(BrowserConfig(mode=BrowserLaunchMode.HEADLESS))
    session_id = summary.session_id

    html = "<article><h1>Tool Extraction Test</h1><p>Testing registered tool execution.</p><button id='test-btn'>Action</button></article>"
    await session_manager.navigate(session_id, f"data:text/html;charset=utf-8,{html}")

    # Invoke tool functions
    res_md = await extract_page_content_markdown(session_id=session_id)
    assert "markdown" in res_md
    assert "Tool Extraction Test" in res_md["markdown"]

    res_elem = await extract_interactive_dom_elements(session_id=session_id)
    assert res_elem["total_elements"] >= 1
    assert any(e["selector"] == "#test-btn" for e in res_elem["elements"])

    await session_manager.close_session(session_id)
