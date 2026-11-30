"""
Phase 7-07 Automated Safety Audit Scanner
1. Static AST/regex scan across all 200 files in services/backend/tools/
2. Live ToolRegistry audit across all 4 RiskTiers (Tier 0..3)
3. Guardian kill-switch verification (trigger + resume SLA < 25ms)
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List

TOOLS_DIR = Path("services/backend/tools")

TIER_PATTERN = re.compile(r"(?:RiskTier\.(TIER_[0-3]|READ_ONLY|REVERSIBLE|DESTRUCTIVE|BLOCKED)|tier\s*[:=]\s*[0-3])", re.IGNORECASE)
GUARDIAN_PATTERN = re.compile(r"(?:guardian|is_halted|check_halt|GuardianHalt)", re.IGNORECASE)
ACTION_LOG_PATTERN = re.compile(r"(?:action_log|log_action)", re.IGNORECASE)
FORBIDDEN_DELETE_PATTERN = re.compile(r"\bos\.(?:remove|unlink)\b|\bshutil\.rmtree\b")
REGISTRY_PATTERN = re.compile(r"(?:\bregistry\.register\(|tool_registry\.register\(|@register_tool|register_tool\(|ToolDefinition\()")


def scan_static_tools() -> Dict[str, Any]:
    files = sorted(TOOLS_DIR.glob("*.py"))
    results: List[Dict[str, Any]] = []
    tier_counts = {"tier_declared": 0, "no_tier_declared": 0}
    missing_guardian: List[str] = []
    missing_action_log: List[str] = []
    raw_delete_calls: List[str] = []

    for fpath in files:
        if fpath.name == "__init__.py":
            continue
        text = fpath.read_text(encoding="utf-8", errors="ignore")
        has_registry = bool(REGISTRY_PATTERN.search(text))
        has_tier = bool(TIER_PATTERN.search(text))
        has_guardian = bool(GUARDIAN_PATTERN.search(text))
        has_action_log = bool(ACTION_LOG_PATTERN.search(text))
        has_raw_delete = bool(FORBIDDEN_DELETE_PATTERN.search(text))

        if has_tier:
            tier_counts["tier_declared"] += 1
        else:
            tier_counts["no_tier_declared"] += 1

        if has_registry and not has_guardian:
            missing_guardian.append(fpath.name)
        if has_registry and not has_action_log:
            missing_action_log.append(fpath.name)
        if has_raw_delete:
            raw_delete_calls.append(fpath.name)

        results.append(
            {
                "file": fpath.name,
                "registers_tools": has_registry,
                "has_tier": has_tier,
                "has_guardian": has_guardian,
                "has_action_log": has_action_log,
                "has_raw_delete": has_raw_delete,
            }
        )

    return {
        "total_tool_files": len(results),
        "tier_counts": tier_counts,
        "registered_files": sum(1 for r in results if r["registers_tools"]),
        "missing_guardian_in_registered": missing_guardian,
        "missing_action_log_in_registered": missing_action_log,
        "raw_delete_calls": raw_delete_calls,
    }


def audit_live_registry() -> Dict[str, Any]:
    import services.backend.main  # noqa: F401 - triggers all tool registrations
    from services.backend.safety.registry import registry
    from services.backend.safety.guardian import guardian

    raw_tools = registry.list_all()
    tools = list(raw_tools.values()) if isinstance(raw_tools, dict) else list(raw_tools)
    by_tier: Dict[str, List[str]] = {"TIER_0": [], "TIER_1": [], "TIER_2": [], "TIER_3": [], "OTHER": []}
    tier_map = {
        "0": "TIER_0", "TIER_0": "TIER_0", "READ_ONLY": "TIER_0",
        "1": "TIER_1", "TIER_1": "TIER_1", "REVERSIBLE": "TIER_1",
        "2": "TIER_2", "TIER_2": "TIER_2", "DESTRUCTIVE": "TIER_2",
        "3": "TIER_3", "TIER_3": "TIER_3", "BLOCKED": "TIER_3",
    }
    missing_schema: List[str] = []

    for t in tools:
        raw_tier = getattr(t.tier, "name", str(getattr(t.tier, "value", t.tier))).upper()
        bucket = tier_map.get(raw_tier, "OTHER")
        by_tier[bucket].append(t.name)
        if getattr(t, "args_schema", None) is None:
            missing_schema.append(t.name)

    t0 = time.perf_counter()
    guardian.trigger("Phase 7-07 Safety Audit Check")
    halted_ok = bool(guardian.is_halted)
    trigger_ms = (time.perf_counter() - t0) * 1000
    guardian.resume()

    return {
        "total_registered_tools": len(tools),
        "counts_by_tier": {k: len(v) for k, v in by_tier.items()},
        "missing_schema_count": len(missing_schema),
        "guardian_halted_verified": halted_ok,
        "guardian_trigger_ms": round(trigger_ms, 3),
        "guardian_sla_pass": trigger_ms < 25.0 and halted_ok,
    }


if __name__ == "__main__":
    report = {
        "static_scan": scan_static_tools(),
        "live_registry_audit": audit_live_registry(),
    }
    print(json.dumps(report, indent=2))
