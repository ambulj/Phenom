"""
Unit tests for Autonomous Deep Web Research & Obsidian Vault Distiller (Phase 55-04).
Verifies:
1. Multi-source web crawling with ephemeral Playwright session.
2. Local research distillation with YAML frontmatter and key takeaways (Rule 4).
3. Atomic note file generation in Obsidian vault (`vault/research/`).
4. Read-only note inspection and Safety Engine Tool Registry definitions.
"""

import os
import shutil
import tempfile
import pytest
import yaml

from services.backend.browser.research_vault_distiller import (
    ResearchVaultDistiller,
    sanitize_filename_slug,
    vault_distiller,
)
from services.backend.schemas.browser_copilot import ExtractedContent, DistilledResearchNote
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.browser.playwright_session_manager import session_manager
from services.backend.tools.browser_research_tools import (
    conduct_web_research_and_distill,
    inspect_vault_research_notes,
)


@pytest.fixture(autouse=True)
async def cleanup_sessions():
    """Ensure clean browser state and guardian reset before and after each test."""
    guardian._halted = False
    yield
    guardian._halted = False
    try:
        await session_manager.close_all_sessions()
    except Exception:
        pass


def test_sanitize_filename_slug():
    """Verify filename slugification removes dangerous characters and formats cleanly."""
    assert sanitize_filename_slug("Quantum Computing: What's New in 2026?") == "quantum-computing-whats-new-in-2026"
    assert sanitize_filename_slug("Phenom / OS -- Core & Features!") == "phenom-os-core-features"
    assert sanitize_filename_slug("   Spaces   Around   ") == "spaces-around"
    assert sanitize_filename_slug("???!!!") == "research_note"


def test_synthesize_research_note():
    """Verify local research synthesis generates valid YAML frontmatter and structured sections."""
    distiller = ResearchVaultDistiller()

    source1 = ExtractedContent(
        url="https://quantum.org/news",
        title="Fault-Tolerant Qubits",
        markdown="""
        # Fault-Tolerant Quantum Systems
        A team of physicists has demonstrated 1000 physical qubits operating at 99.9% fidelity.
        The breakthrough reduces gate error rate below 0.1%.
        """,
        headings=["H1: Fault-Tolerant Quantum Systems"],
    )

    source2 = ExtractedContent(
        url="https://nature.com/articles/quantum-sla",
        title="Cryogenic Benchmarks",
        markdown="""
        ## Latency and Cooling Requirements
        Cryogenic cooling stabilized system temperature at 15mK with 25ms error recovery cycles.
        Total power draw was measured at 12kW.
        """,
        headings=["H2: Latency and Cooling Requirements"],
    )

    note = distiller.synthesize_research(
        topic="Quantum Computing Qubit Breakthrough",
        sources=[source1, source2],
        tags=["quantum", "physics"],
    )

    assert note.topic == "Quantum Computing Qubit Breakthrough"
    assert note.title == "Quantum Computing Qubit Breakthrough"
    assert len(note.citations) == 2
    assert "Fault-Tolerant Quantum Systems" in note.key_findings or "Fault-Tolerant Qubits" in str(note.citations)
    assert any("99.9%" in dp or "25ms" in dp for dp in note.data_points)

    # Verify YAML frontmatter
    assert note.full_markdown.startswith("---\n")
    parts = note.full_markdown.split("---\n")
    assert len(parts) >= 3
    fm = yaml.safe_load(parts[1])
    assert fm["title"] == "Quantum Computing Qubit Breakthrough"
    assert fm["source_count"] == 2
    assert "quantum" in fm["tags"]
    assert fm["summary_model"] == "local_8b_offline"

    # Verify Markdown sections
    assert "## Executive Summary" in note.full_markdown
    assert "## Key Findings & Core Takeaways" in note.full_markdown
    assert "## Data Points & Technical Metrics" in note.full_markdown
    assert "## Source References & Citations" in note.full_markdown


def test_save_to_vault():
    """Verify note writing persists file into specified directory cleanly."""
    with tempfile.TemporaryDirectory() as temp_dir:
        distiller = ResearchVaultDistiller(vault_dir=temp_dir)

        note = DistilledResearchNote(
            topic="Autonomous AI Agents",
            title="Autonomous AI Agents",
            frontmatter={"title": "Autonomous AI Agents"},
            executive_summary="Summary of autonomous agents.",
            key_findings=["Self-healing workflows", "Task decomposition"],
            data_points=["100% offline SLA"],
            citations=[{"title": "Agent Arch", "url": "https://phenom.ai"}],
            full_markdown="# Autonomous AI Agents\n\nContent here.",
        )

        saved_path = distiller.save_to_vault(note)
        assert os.path.exists(saved_path)
        assert saved_path.endswith("autonomous-ai-agents.md")
        assert note.saved_to_vault is True

        with open(saved_path, "r", encoding="utf-8") as f:
            disk_content = f.read()
        assert disk_content == note.full_markdown


@pytest.mark.asyncio
async def test_end_to_end_conduct_research_and_vault_distill():
    """Verify full research pipeline: ephemeral crawl, local synthesis, and note creation."""
    with tempfile.TemporaryDirectory() as temp_vault:
        custom_distiller = ResearchVaultDistiller(vault_dir=temp_vault)

        # Mock target pages via data URLs
        page1_html = """
        <!DOCTYPE html>
        <html>
        <head><title>Edge AI Architectures</title></head>
        <body>
            <article>
                <h1>Edge AI Model Deployment</h1>
                <p>Deploying 8B parameter models locally on consumer GPUs achieves sub-50ms token latency.</p>
                <p>Quantization techniques reduce memory footprint to 5.5GB VRAM.</p>
            </article>
        </body>
        </html>
        """
        page2_html = """
        <!DOCTYPE html>
        <html>
        <head><title>Sovereign Desktop AI</title></head>
        <body>
            <article>
                <h2>Offline Safety Guarantees</h2>
                <p>Privacy is preserved by guaranteeing zero external network transmissions for private user data.</p>
                <p>Guardian emergency stop satisfies a strict 25ms SLA.</p>
            </article>
        </body>
        </html>
        """
        url1 = f"data:text/html;charset=utf-8,{page1_html}"
        url2 = f"data:text/html;charset=utf-8,{page2_html}"

        # Perform research
        note = await custom_distiller.conduct_research(
            topic="Edge AI Deployments and Safety",
            urls=[url1, url2],
            tags=["edge-ai", "desktop"],
            save=True,
        )

        assert note.saved_to_vault is True
        assert note.file_path is not None
        assert os.path.exists(note.file_path)

        # Read back saved note
        with open(note.file_path, "r", encoding="utf-8") as f:
            saved_text = f.read()

        assert "Edge AI Deployments and Safety" in saved_text
        assert "## Executive Summary" in saved_text
        assert "## Key Findings & Core Takeaways" in saved_text
        assert any("5.5GB" in dp or "25ms" in dp or "sub-50ms" in dp for dp in note.data_points)

        # Inspect note via list function
        listed = custom_distiller.list_vault_research_notes()
        assert len(listed) >= 1
        assert listed[0]["title"] == "Edge AI Deployments and Safety"


@pytest.mark.asyncio
async def test_registered_browser_research_tools():
    """Test Safety Engine tool definitions and classifications for research tools."""
    crawl_tool = registry.get("conduct_web_research_and_distill")
    assert crawl_tool is not None
    assert crawl_tool.tier == 1

    inspect_tool = registry.get("inspect_vault_research_notes")
    assert inspect_tool is not None
    assert inspect_tool.tier == 0

    # Test inspect tool execution
    inspect_res = await inspect_vault_research_notes(limit=10)
    assert "total_notes" in inspect_res
    assert isinstance(inspect_res["notes"], list)
