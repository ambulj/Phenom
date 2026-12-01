"""
Phase 66-04: Adaptive Biome Theming Engine
Maps foreground application context (Code/IDE, Gaming/Fullscreen, Writing/Vault)
to sovereign CyberHUD biome themes with Guardian <25ms halt override.
"""

from __future__ import annotations

from typing import Dict, Optional
from pydantic import BaseModel

from services.backend.safety.guardian import guardian


class BiomeThemePayload(BaseModel):
    type: str = "holo_workspace.theme_biome"
    biome_id: str  # "code_cyan" | "gaming_stealth" | "writing_slate" | "sovereign_default" | "halted_crimson"
    label: str
    accent_hex: str
    bg_rgba: str
    glow_intensity: float
    suppress_audio_fx: bool = False


_BIOMES: Dict[str, BiomeThemePayload] = {
    "code_cyan": BiomeThemePayload(
        biome_id="code_cyan",
        label="Obsidian / Cyan (IDE)",
        accent_hex="#00d4ff",
        bg_rgba="rgba(8, 14, 26, 0.92)",
        glow_intensity=0.85,
        suppress_audio_fx=False,
    ),
    "gaming_stealth": BiomeThemePayload(
        biome_id="gaming_stealth",
        label="Stealth (Gaming / Fullscreen)",
        accent_hex="#475569",
        bg_rgba="rgba(6, 8, 12, 0.96)",
        glow_intensity=0.0,
        suppress_audio_fx=True,
    ),
    "writing_slate": BiomeThemePayload(
        biome_id="writing_slate",
        label="Muted Slate (Writing / Vault)",
        accent_hex="#a78bfa",
        bg_rgba="rgba(17, 20, 30, 0.92)",
        glow_intensity=0.45,
        suppress_audio_fx=False,
    ),
    "sovereign_default": BiomeThemePayload(
        biome_id="sovereign_default",
        label="Sovereign Blue",
        accent_hex="#0052ff",
        bg_rgba="rgba(11, 15, 25, 0.92)",
        glow_intensity=0.75,
        suppress_audio_fx=False,
    ),
    "halted_crimson": BiomeThemePayload(
        biome_id="halted_crimson",
        label="Guardian Halted",
        accent_hex="#ef4444",
        bg_rgba="rgba(24, 8, 12, 0.95)",
        glow_intensity=0.25,
        suppress_audio_fx=True,
    ),
}

_IDE_HINTS = ("code", "cursor", "windsurf", "pycharm", "idea", "devenv", "vscode", "terminal", "powershell")
_WRITING_HINTS = ("obsidian", "winword", "word", "notion", "typora", "notepad", "docs")
_GAME_HINTS = ("steam", "valorant", "cs2", "cyberpunk", "elden", "minecraft", "fortnite", "league")


class BiomeEngine:
    """Resolves active CyberHUD biome theme from foreground window/process context."""

    def resolve_biome(
        self,
        process_name: str = "",
        window_title: str = "",
        gaming_mode_active: Optional[bool] = None,
    ) -> BiomeThemePayload:
        if guardian.is_halted:
            return _BIOMES["halted_crimson"]

        is_gaming = gaming_mode_active
        if is_gaming is None:
            try:
                from services.backend.resource.vram_manager import vram_manager
                is_gaming = bool(vram_manager.gaming_mode_active)
            except Exception:
                is_gaming = False

        ctx = f"{process_name} {window_title}".lower()
        if is_gaming or any(h in ctx for h in _GAME_HINTS):
            return _BIOMES["gaming_stealth"]
        if any(h in ctx for h in _IDE_HINTS):
            return _BIOMES["code_cyan"]
        if any(h in ctx for h in _WRITING_HINTS):
            return _BIOMES["writing_slate"]
        return _BIOMES["sovereign_default"]


biome_engine = BiomeEngine()
