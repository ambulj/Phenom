"""
Phenom Macro Template & Variable Parameterization Engine
Interpolates runtime arguments into macro step templates (e.g. {{query}}, {{file_path}}),
validates parameter schemas, and applies default fallbacks.
"""

from __future__ import annotations

import re
import copy
import uuid
import logging
from typing import Dict, Any, List, Optional

from services.backend.schemas.macro_schemas import (
    MacroDefinition,
    SemanticMacroStep,
    MacroParameterDefinition,
    ElementSelectorFingerprint
)

logger = logging.getLogger(__name__)

PARAM_REGEX = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


class MacroParameterError(ValueError):
    """Raised when required macro arguments are missing or malformed."""
    pass


class MacroTemplateEngine:
    """Validates parameters and binds dynamic variables to macro step definitions."""

    def validate_and_resolve_params(
        self,
        param_defs: List[MacroParameterDefinition],
        provided_args: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Validates provided parameters against declared parameter definitions.
        Fills defaults for missing optional parameters and raises error for missing required ones.
        """
        args = dict(provided_args) if provided_args else {}
        resolved: Dict[str, Any] = {}

        for pdef in param_defs:
            if pdef.name in args and args[pdef.name] is not None:
                val = args[pdef.name]
                # Basic type coercion
                if pdef.type == "int":
                    try:
                        val = int(val)
                    except (ValueError, TypeError):
                        raise MacroParameterError(f"Parameter '{pdef.name}' must be an integer.")
                elif pdef.type == "float":
                    try:
                        val = float(val)
                    except (ValueError, TypeError):
                        raise MacroParameterError(f"Parameter '{pdef.name}' must be a float.")
                elif pdef.type == "bool":
                    val = bool(val)
                resolved[pdef.name] = val
            elif pdef.default_value is not None:
                resolved[pdef.name] = pdef.default_value
            elif pdef.required:
                raise MacroParameterError(f"Missing required parameter '{pdef.name}' for macro.")
            else:
                resolved[pdef.name] = ""

        # Include any extra args passed that weren't strictly defined
        for k, v in args.items():
            if k not in resolved:
                resolved[k] = v

        return resolved

    def interpolate_step(
        self,
        step: SemanticMacroStep,
        params: Dict[str, Any]
    ) -> SemanticMacroStep:
        """Substitutes {{variable}} placeholders in step fields."""
        step_copy = copy.deepcopy(step)

        def _sub(val: Optional[str]) -> Optional[str]:
            if not val or not isinstance(val, str):
                return val
            return PARAM_REGEX.sub(lambda m: str(params.get(m.group(1), m.group(0))), val)

        if step_copy.input_text:
            step_copy.input_text = _sub(step_copy.input_text)

        if step_copy.key_combo:
            step_copy.key_combo = _sub(step_copy.key_combo)

        if step_copy.step_label:
            step_copy.step_label = _sub(step_copy.step_label)

        if step_copy.expected_value:
            step_copy.expected_value = _sub(step_copy.expected_value)

        if step_copy.selector:
            if step_copy.selector.name:
                step_copy.selector.name = _sub(step_copy.selector.name)
            if step_copy.selector.automation_id:
                step_copy.selector.automation_id = _sub(step_copy.selector.automation_id)

        return step_copy

    def instantiate_macro(
        self,
        macro: MacroDefinition,
        provided_args: Optional[Dict[str, Any]] = None
    ) -> MacroDefinition:
        """Creates an instantiated copy of MacroDefinition with all variables resolved."""
        resolved_params = self.validate_and_resolve_params(macro.parameters, provided_args)
        interpolated_steps = [
            self.interpolate_step(step, resolved_params)
            for step in macro.steps
        ]

        inst = copy.deepcopy(macro)
        inst.macro_id = f"macro-inst-{uuid.uuid4().hex[:8]}"
        inst.steps = interpolated_steps
        return inst


macro_template_engine = MacroTemplateEngine()
