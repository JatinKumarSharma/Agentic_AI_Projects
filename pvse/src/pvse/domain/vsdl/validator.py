"""VSDL document validator combining JSON Schema and semantic validation.

Provides structural validation (JSON Schema) and semantic validation
(SV-001 through SV-015) for VSDL scene documents.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import jsonschema  # type: ignore[import-untyped]

from pvse.domain.vsdl.rules import ValidationRules, ValidationResult


class VsdlValidator:
    """Validates VSDL documents against JSON Schema and semantic rules."""

    def __init__(self, schema_path: Optional[Path] = None, asset_registry: Optional[Any] = None) -> None:
        self.schema_path = schema_path or Path("schemas/vsdl/scene-1.0.0.json")
        self._schema: Optional[Dict[str, Any]] = None
        self._validator: Optional[jsonschema.Draft202012Validator] = None
        self._rules = ValidationRules(asset_registry)

    @property
    def schema(self) -> Dict[str, Any]:
        """Lazy-load the JSON Schema."""
        if self._schema is None:
            with open(self.schema_path, "r", encoding="utf-8") as f:
                self._schema = json.load(f)
            self._validator = jsonschema.Draft202012Validator(self._schema)
        return self._schema

    def validate_structure(self, document: Dict[str, Any]) -> List[str]:
        """Validate document structure against JSON Schema.

        Returns a list of error messages (empty if valid).
        """
        validator = self._validator or jsonschema.Draft202012Validator(self.schema)
        errors = []
        for error in validator.iter_errors(document):
            errors.append(
                f"{error.message} (path: {'/'.join(str(p) for p in error.absolute_path)})"
            )
        return errors

    def validate_semantics(
        self, document: Dict[str, Any], asset_registry: Optional[Any] = None
    ) -> ValidationResult:
        """Validate document semantics against business rules."""
        rules = ValidationRules(asset_registry) if asset_registry else self._rules
        if rules is None:
            # No rules available - only structural validation possible
            return ValidationResult(valid=True, errors=[])
        return rules.validate(document)

    def validate(
        self, document: Dict[str, Any], asset_registry: Optional[Any] = None
    ) -> tuple[bool, List[str]]:
        """Run both structural and semantic validation.

        Returns (is_valid, list_of_error_messages).
        """
        structural_errors = self.validate_structure(document)
        semantic_result = self.validate_semantics(document, asset_registry)

        all_errors = list(structural_errors)
        for err in semantic_result.errors:
            all_errors.append(f"{err.code}: {err.message} (path: {err.path})")

        return (len(all_errors) == 0, all_errors)


__all__ = ["VsdlValidator"]