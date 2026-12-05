# UIVERSE_CREDITS.md

This project adapts visual interaction patterns inspired by [uiverse.io](https://uiverse.io/) into local, self-contained React + CSS-variable components (zero runtime hotlinks, zero external CDNs).

## Adapted Primitives

| Component | File | Adaptation Notes |
| --- | --- | --- |
| `HoloTooltip` | `apps/desktop/src/components/Redesign/HoloPrimitives.tsx` | Ported and re-skinned to Phenom CSS design tokens (`--phenom-surface-elevated`, `--phenom-accent-primary`, `--phenom-text-primary`), keyboard `onFocus`/`onBlur` accessible, `z-index: 550` (below Approvals Center `600`). |
| `HoloLoader` | `apps/desktop/src/components/Redesign/HoloPrimitives.tsx` | Dual-ring orbital pulse loader re-skinned to `--phenom-accent-primary` (`#0052ff`) for lazy `React.lazy()` `<Suspense>` boundaries, honoring `prefers-reduced-motion` and `data-animation-level="off"`. |
| `BootSequenceOverlay` | `apps/desktop/src/components/Redesign/BootSequenceOverlay.tsx` | Futuristic telemetry boot progress bar and orbital emblem implemented locally using `tokens.css` variables, skippable via `Esc` or click, and automatically skipped when `animationLevel === 'off'`. |
