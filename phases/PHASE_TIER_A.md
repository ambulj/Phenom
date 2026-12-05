# PHASE_TIER_A: Post-UI-Redesign Tier A Features

## Scope
Implements Tier A (items 1–10) from the Post-UI-Redesign Feature Backlog without adding any new safety-tier bypasses or modifying `services/backend/safety/`.

## Items
1. **Privacy ledger** (Tier 0): Metadata-only running list of cloud provider routing decisions (`provider`, `privacy_label`, `redacted_count`, `timestamp` — never raw content).
2. **Approval analytics** (Tier 1 read-only suggestion): Aggregates approval patterns and surfaces high-approval-rate (`>= 90%`) candidates.
3. **Weekly digest note** (Tier 0): Sunday / on-demand markdown summary extending the nightly journal.
4. **"Did you mean to..." follow-ups** (Tier 0): Read-only nudges on abandoned/incomplete tasks.
5. **Confidence meter** (Router/UI): Confidence indicator (`0.0–1.0`) with ask-first downgrade below `0.60`.
6. **Visible reasoning trace** (Tier 0): Collapsible live thought/step stream in chat/insights.
7. **Rewind view** (Tier 0): Chronological timeline scrubber of a completed task's execution steps.
8. **Future-self conditional reminders** (Tier 1): Conditional trigger reminders (e.g., when opening a project).
9. **Stats/uptime view** (Cosmetic): Backend uptime, tool counts, and session stats.
10. **Seasonal/contextual greeting tone** (Personality): Time-of-day & seasonal English/Hinglish greeting.

## Verification
- Dedicated unit/API tests in `services/backend/tests/test_tier_a_insights.py`
- `npm run build --prefix apps/desktop` (`tsc && vite build`)
- Playwright E2E (`test_ui_e2e_playwright.py`)
