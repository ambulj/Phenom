# Phenom CyberHUD Consolidation Backlog (`DEFER` & `MERGE` Log)

> Components listed here are deferred/archived from `App.tsx`'s eager bundle per the Stage 1 Consolidation Map. Files remain in `src/components/CyberHUD/` for owner review before any physical deletion.

## Deferred Orb Duplicates (Canonical: `src/components/Orb.tsx`)
- `ParticleOrb.tsx` — Replaced by `Orb.tsx` (which carries the full `QUALITY_LOD_CONFIGS` governor and extended 9-state `STATE_CONFIGS`).
- `ParticleOrbHUD.tsx` — Removed from `App.tsx` eager imports/renders.
- `KnowledgeOrbOverlay.tsx` — Deferred to backlog.
