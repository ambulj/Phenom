"""
Phenom Tier B Feature Services (Items 11-20, 22-24).
All operations are Tier 0 read-only, pure helpers, or metadata-only summaries.
"""

from __future__ import annotations

import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from services.backend.safety.action_log import action_log


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class GraphNode(BaseModel):
    id: str
    label: str
    kind: Literal["note", "decision", "tool"] = "note"


class GraphEdge(BaseModel):
    source: str
    target: str
    relation: str = "links_to"


class RelationshipGraphResponse(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]


class PastDecisionHit(BaseModel):
    id: str
    timestamp: str
    tool: str
    decision: str
    summary: str


class CommuteNudgeResponse(BaseModel):
    leave_by: str
    status: Literal["on_time", "leave_soon", "urgent"]
    note: str


class PackageStatusItem(BaseModel):
    carrier: str
    tracking_id: str
    status: str


class SelfCritiqueResponse(BaseModel):
    passed: bool
    issues: List[str]
    suggestions: List[str]


class PRRiskSummary(BaseModel):
    files_changed: int
    additions: int
    deletions: int
    risk_flags: List[str]
    summary: str


class DependencyHealthItem(BaseModel):
    ecosystem: Literal["python", "node"]
    name: str
    spec: str
    pinned: bool


class DependencyHealthResponse(BaseModel):
    total: int
    unpinned_count: int
    items: List[DependencyHealthItem]


class DeadlineRiskResponse(BaseModel):
    task: str
    hours_remaining: float
    progress_pct: float
    risk_score: float
    level: Literal["low", "medium", "high"]


class CitationRequest(BaseModel):
    title: str
    author: str
    year: int
    venue: Optional[str] = "Technical Report"
    doi: Optional[str] = None


class CitationResponse(BaseModel):
    bibtex: str
    apa: str


class AgentLogCue(BaseModel):
    role: Literal["researcher", "coder", "system-op", "verifier"]
    badge: str
    tone_prefix: str
    message: str


class WhileYouWereOutResponse(BaseModel):
    since_hours: int
    event_count: int
    highlights: List[str]


class VoiceCorrectionResponse(BaseModel):
    raw_transcript: str
    resolved_command: str
    corrections_applied: int


# ---------------------------------------------------------------------------
# 11. Relationship Graph View (Vault + ActionLog links)
# ---------------------------------------------------------------------------

def get_relationship_graph(vault_dir: Optional[str] = None) -> RelationshipGraphResponse:
    root = Path(vault_dir) if vault_dir else Path("vault")
    nodes: Dict[str, GraphNode] = {}
    edges: List[GraphEdge] = []

    if root.exists():
        for md_file in sorted(root.rglob("*.md"))[:30]:
            src_id = md_file.stem
            nodes[src_id] = GraphNode(id=src_id, label=src_id, kind="note")
            try:
                text = md_file.read_text(encoding="utf-8", errors="ignore")
                for target in re.findall(r"\[\[([^\]]+)\]\]", text):
                    tgt_id = target.split("|")[0].strip()
                    if tgt_id:
                        nodes.setdefault(tgt_id, GraphNode(id=tgt_id, label=tgt_id, kind="note"))
                        edges.append(GraphEdge(source=src_id, target=tgt_id, relation="wikilink"))
            except Exception:
                pass

    if not nodes:
        nodes["phenom-core"] = GraphNode(id="phenom-core", label="Phenom Core", kind="decision")
        nodes["safety-engine"] = GraphNode(id="safety-engine", label="Safety Engine", kind="tool")
        edges.append(GraphEdge(source="phenom-core", target="safety-engine", relation="enforces"))

    return RelationshipGraphResponse(nodes=list(nodes.values()), edges=edges[:60])


# ---------------------------------------------------------------------------
# 12. "Ask my past self" (Search past decisions & reasoning)
# ---------------------------------------------------------------------------

def ask_past_self(query: str, limit: int = 10) -> List[PastDecisionHit]:
    q = (query or "").strip().lower()
    rows = action_log.list_entries(limit=250)
    hits: List[PastDecisionHit] = []
    for row in rows:
        tool = str(row.get("tool") or "")
        args = str(row.get("arguments_redacted") or "")
        decision = str(row.get("decision") or "")
        blob = f"{tool} {args} {decision}".lower()
        if not q or q in blob:
            hits.append(
                PastDecisionHit(
                    id=str(row.get("id") or ""),
                    timestamp=str(row.get("timestamp") or ""),
                    tool=tool,
                    decision=decision,
                    summary=f"{tool} ({decision}, status={row.get('result_status')})",
                )
            )
            if len(hits) >= limit:
                break
    return hits


# ---------------------------------------------------------------------------
# 13. Commute / Leave-Now Nudge
# ---------------------------------------------------------------------------

def compute_commute_nudge(minutes_to_event: int = 45, est_travel_minutes: int = 25) -> CommuteNudgeResponse:
    buffer_mins = minutes_to_event - est_travel_minutes
    if buffer_mins <= 5:
        return CommuteNudgeResponse(
            leave_by="Now",
            status="urgent",
            note=f"Travel ~{est_travel_minutes}m, event in {minutes_to_event}m — leave immediately.",
        )
    if buffer_mins <= 15:
        return CommuteNudgeResponse(
            leave_by=f"In {buffer_mins} min",
            status="leave_soon",
            note=f"Wrap up current task; leave in {buffer_mins}m.",
        )
    return CommuteNudgeResponse(
        leave_by=f"In {buffer_mins} min",
        status="on_time",
        note=f"{buffer_mins}m buffer before departure ({est_travel_minutes}m est. travel).",
    )


# ---------------------------------------------------------------------------
# 14. Package / Delivery Tracking Parser
# ---------------------------------------------------------------------------

def parse_package_tracking(text: str) -> List[PackageStatusItem]:
    items: List[PackageStatusItem] = []
    patterns = [
        ("UPS", r"\b(1Z[0-9A-Z]{16})\b"),
        ("FedEx", r"\b(\d{12,15})\b"),
        ("BlueDart", r"\b(BD\d{9,12})\b"),
        ("Amazon", r"\b(TBA\d{12})\b"),
    ]
    lower = (text or "").lower()
    status = "Delivered" if "delivered" in lower else "Out for delivery" if "out for delivery" in lower else "In transit"
    for carrier, pat in patterns:
        for match in re.findall(pat, text or ""):
            items.append(PackageStatusItem(carrier=carrier, tracking_id=match, status=status))
    return items


# ---------------------------------------------------------------------------
# 15. Self-Critique Pass
# ---------------------------------------------------------------------------

def run_self_critique(content: str, kind: Literal["code", "document"] = "code") -> SelfCritiqueResponse:
    issues: List[str] = []
    suggestions: List[str] = []
    text = content or ""
    if not text.strip():
        issues.append("Output is empty.")
    if "TODO" in text or "FIXME" in text:
        issues.append("Contains unresolved TODO/FIXME markers.")
    if kind == "code":
        if "print(" in text:
            suggestions.append("Replace debug print() calls with structured logging.")
        if "except:" in text:
            issues.append("Bare except: clause detected; catch explicit exception types.")
    if len(text) > 0 and len(issues) == 0:
        suggestions.append("Passes baseline self-critique checks.")
    return SelfCritiqueResponse(passed=len(issues) == 0, issues=issues, suggestions=suggestions)


# ---------------------------------------------------------------------------
# 16. PR Review Assistant & 17. Local Changelog / Commit Generator
# ---------------------------------------------------------------------------

def analyze_diff_risk(diff_text: str) -> PRRiskSummary:
    files = 0
    adds = 0
    dels = 0
    flags: List[str] = []
    for line in (diff_text or "").splitlines():
        if line.startswith("diff --git"):
            files += 1
        elif line.startswith("+") and not line.startswith("+++"):
            adds += 1
        elif line.startswith("-") and not line.startswith("---"):
            dels += 1
        if "services/backend/safety/" in line:
            flags.append("Touches safety layer (AGENTS.md Rule 13 review required)")
        if "password" in line.lower() or "api_key" in line.lower():
            flags.append("Mentions credential/secret identifier — verify no plaintext secrets")
    flags = list(dict.fromkeys(flags))
    return PRRiskSummary(
        files_changed=files,
        additions=adds,
        deletions=dels,
        risk_flags=flags,
        summary=f"{files} file(s) changed (+{adds}/-{dels}).",
    )


def generate_commit_message(diff_summary: str, scope: str = "core") -> str:
    clean = re.sub(r"\s+", " ", (diff_summary or "update implementation").strip())[:72]
    return f"feat({scope}): {clean}"


# ---------------------------------------------------------------------------
# 18. Dependency Health Check (Read-only scan)
# ---------------------------------------------------------------------------

def check_dependency_health(repo_root: Optional[str] = None) -> DependencyHealthResponse:
    root = Path(repo_root) if repo_root else Path(".")
    items: List[DependencyHealthItem] = []

    req_file = root / "services" / "backend" / "requirements.txt"
    if req_file.exists():
        for raw in req_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            pinned = "==" in line
            name = re.split(r"[=<>!~]", line, maxsplit=1)[0].strip()
            items.append(DependencyHealthItem(ecosystem="python", name=name, spec=line, pinned=pinned))

    pkg_file = root / "apps" / "desktop" / "package.json"
    if pkg_file.exists():
        try:
            import json
            pkg = json.loads(pkg_file.read_text(encoding="utf-8"))
            for section in ("dependencies", "devDependencies"):
                for name, ver in (pkg.get(section) or {}).items():
                    pinned = not str(ver).startswith(("^", "~", "*"))
                    items.append(DependencyHealthItem(ecosystem="node", name=name, spec=str(ver), pinned=pinned))
        except Exception:
            pass

    unpinned = sum(1 for i in items if not i.pinned)
    return DependencyHealthResponse(total=len(items), unpinned_count=unpinned, items=items[:80])


# ---------------------------------------------------------------------------
# 19. Deadline Risk Score
# ---------------------------------------------------------------------------

def compute_deadline_risk(task: str, hours_remaining: float, progress_pct: float) -> DeadlineRiskResponse:
    remaining_work = max(0.0, 100.0 - max(0.0, min(100.0, progress_pct)))
    hrs = max(0.1, float(hours_remaining))
    pressure = min(1.0, (remaining_work / 100.0) / min(1.0, hrs / 24.0))
    score = round(pressure, 2)
    level: Literal["low", "medium", "high"] = "high" if score >= 0.7 else "medium" if score >= 0.35 else "low"
    return DeadlineRiskResponse(
        task=task,
        hours_remaining=round(hrs, 1),
        progress_pct=round(progress_pct, 1),
        risk_score=score,
        level=level,
    )


# ---------------------------------------------------------------------------
# 20. Citation Manager / Bibliography Builder
# ---------------------------------------------------------------------------

def build_citation(req: CitationRequest) -> CitationResponse:
    first_author = req.author.split(",")[0].split()[-1].lower() if req.author.strip() else "ref"
    key = f"{re.sub(r'[^a-z0-9]', '', first_author)}{req.year}"
    doi_line = f",\n  doi = {{{req.doi}}}" if req.doi else ""
    bibtex = (
        f"@article{{{key},\n"
        f"  author = {{{req.author}}},\n"
        f"  title = {{{req.title}}},\n"
        f"  journal = {{{req.venue or 'Technical Report'}}},\n"
        f"  year = {{{req.year}}}{doi_line}\n"
        f"}}"
    )
    doi_apa = f" https://doi.org/{req.doi}" if req.doi else ""
    apa = f"{req.author} ({req.year}). {req.title}. {req.venue or 'Technical Report'}.{doi_apa}"
    return CitationResponse(bibtex=bibtex, apa=apa)


# ---------------------------------------------------------------------------
# 22. Agent Personality Voice/Tone Cues in Logs
# ---------------------------------------------------------------------------

_ROLE_CUES = {
    "researcher": ("RESEARCH", "Digging through context:"),
    "coder": ("CODE", "Patching cleanly:"),
    "system-op": ("SYS-OP", "Runtime telemetry:"),
    "verifier": ("VERIFY", "Checking invariants:"),
}


def format_agent_log_cue(role: Literal["researcher", "coder", "system-op", "verifier"], message: str) -> AgentLogCue:
    badge, prefix = _ROLE_CUES.get(role, ("AGENT", "Note:"))
    return AgentLogCue(role=role, badge=badge, tone_prefix=prefix, message=message)


# ---------------------------------------------------------------------------
# 23. Ambient "While You Were Out" Digest
# ---------------------------------------------------------------------------

def get_while_you_were_out_digest(since_hours: int = 4) -> WhileYouWereOutResponse:
    rows = action_log.list_entries(limit=50)
    highlights = [
        f"{r.get('tool')} -> {r.get('result_status')} ({r.get('decision')})"
        for r in rows[:5]
    ]
    return WhileYouWereOutResponse(
        since_hours=since_hours,
        event_count=len(rows),
        highlights=highlights,
    )


# ---------------------------------------------------------------------------
# 24. Multi-step Voice Correction Mid-Command
# ---------------------------------------------------------------------------

def parse_voice_correction(transcript: str) -> VoiceCorrectionResponse:
    raw = (transcript or "").strip()
    parts = re.split(r"\b(?:wait no|no wait|actually|correction|scratch that|sorry)\b[,:\s]*", raw, flags=re.IGNORECASE)
    if len(parts) <= 1:
        return VoiceCorrectionResponse(raw_transcript=raw, resolved_command=raw, corrections_applied=0)
    resolved = parts[-1].strip() or parts[0].strip()
    return VoiceCorrectionResponse(
        raw_transcript=raw,
        resolved_command=resolved,
        corrections_applied=len(parts) - 1,
    )
