# PHASE_TIER_C: Post-UI-Redesign Tier C Features (Items 25–34)

## Safety Preconditions (SAFETY.md Section 167)
- **#25 Pre-fetching**: Strictly Tier 0 read-only (`tier == 0` enforced; `tier > 0` rejected).
- **#26 Ghost cursor preview**: Non-auto-dismiss (`auto_dismiss=False` enforced); explicit `confirm`/`cancel` required.
- **#30/#31 Focus density**: Biometric-free (typing cadence + app-switch rate only; zero camera).

## Items
25. Pre-fetching / anticipatory prep (Tier 0-only read-only cache)
26. "Ghost cursor" preview animation (explicit approval required)
27. Multi-monitor awareness (display descriptor & active screen target)
28. Room-aware audio output switching (safe profile selector)
29. AR-style on-screen annotations (consolidated with `ScreenBorderOverlay`)
30. Dynamic UI density based on inferred focus
31. Biometric-free focus detection (typing cadence + app-switch rate)
32. Holographic data globe widget telemetry (consolidated, no third 3D canvas)
33. Voice-to-visual live sketching (Mermaid/SVG diagram generator)
34. "Full HUD mode" easter egg (cosmetic toggle)
