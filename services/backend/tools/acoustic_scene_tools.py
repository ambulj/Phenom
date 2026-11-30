"""
Phenom Acoustic Scene Classification Tools (Milestone 58.0 - Phase 3).
Registers Safety Engine ToolDefinitions for classifying ambient audio environments:
- classify_acoustic_environment (Tier 0): Classify ambient sound scene (Speech, Music, Notification, Silence, Noise) and compute interruption risk score.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.acoustic.acoustic_scene_classifier import AcousticSceneClassifier


class ClassifyAcousticEnvironmentArgs(BaseModel):
    pass


def preview_classify_acoustic_environment(args: Dict[str, Any]) -> str:
    return "[Tier 0] Classify Acoustic Environment: Inspect ambient audio scene and interruption risk score"


@registry.register(
    name="classify_acoustic_environment",
    tier=0,
    description="Analyze volatile in-memory ambient acoustic environment to classify scene and assess interruption risk (0.0 to 1.0)",
    args_schema=ClassifyAcousticEnvironmentArgs,
    preview_fn=preview_classify_acoustic_environment,
)
async def classify_acoustic_environment() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    snapshot = AcousticSceneClassifier.classify_ambient_environment()
    return {
        "status": "success",
        "result": snapshot.model_dump(),
    }
