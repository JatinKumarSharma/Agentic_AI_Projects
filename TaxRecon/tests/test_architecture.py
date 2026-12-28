"""Architecture guardrails: import boundaries, tenancy columns, registry integrity (plan 05 §3)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy import Table

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src" / "taxrecon"
REGISTRY_PATH = PROJECT_ROOT / "registry" / "models.yaml"

# The deterministic core (engine/, rules/) may use the standard library, rapidfuzz, PyYAML
# (PyYAML reads rules/*.yaml per ADR-0010) and openpyxl (reads register/2B XLSX per P1-04)
# — never db, models, api, agents, llm or FastAPI.
CORE_LOCAL_IMPORTS = frozenset({"taxrecon.engine", "taxrecon.rules"})
CORE_THIRD_PARTY = frozenset({"rapidfuzz", "yaml", "openpyxl"})
STDLIB = frozenset(sys.stdlib_module_names) | {"__future__"}
FRAMEWORKS = frozenset({"fastapi", "starlette", "sqlalchemy", "alembic"})
GLOBAL_TABLES = frozenset({"orgs", "app_meta"})

# Doc 03 §10: bars a model must meet before the registry may label it "supported".
GATE_BARS = {"schema_valid": 0.99, "accuracy": 0.85, "abstain": 0.80, "citation": 1.0}


def _module_files(package: str) -> list[Path]:
    directory = SRC / package
    if not directory.is_dir():
        return []
    return sorted(directory.rglob("*.py"))


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module)
    return found


def _matches_prefix(name: str, prefixes: frozenset[str] | set[str]) -> bool:
    return any(name == prefix or name.startswith(prefix + ".") for prefix in prefixes)


def _violations(files: list[Path], is_allowed: Any) -> list[str]:
    return sorted(
        f"{path.relative_to(PROJECT_ROOT).as_posix()}: {name}"
        for path in files
        for name in _imports(path)
        if not is_allowed(name)
    )


@pytest.mark.parametrize("package", ["engine", "rules"])
def test_core_import_boundaries(package: str) -> None:
    files = _module_files(package)
    assert files, f"src/taxrecon/{package} has no modules"

    def allowed(name: str) -> bool:
        top = name.split(".")[0]
        return top in STDLIB or top in CORE_THIRD_PARTY or _matches_prefix(name, CORE_LOCAL_IMPORTS)

    violations = _violations(files, allowed)
    message = f"{package}/ may import only stdlib, rapidfuzz, yaml and its core peers"
    assert violations == [], message


@pytest.mark.parametrize(
    ("package", "forbidden_local"),
    [
        ("llm", frozenset({"db", "models", "api", "agents", "services", "workers"})),
        ("agents", frozenset({"db", "models", "api"})),
    ],
)
def test_llm_and_agents_import_boundaries(package: str, forbidden_local: frozenset[str]) -> None:
    files = _module_files(package)
    barred = {f"taxrecon.{name}" for name in forbidden_local} | FRAMEWORKS
    violations = _violations(files, lambda name: not _matches_prefix(name, barred))
    assert violations == [], f"{package}/ may not import the DB, API, framework or upper layers"


def _foundation_tables() -> dict[str, Table]:
    from taxrecon import models  # noqa: F401  (registers every table on Base.metadata)
    from taxrecon.db.base import Base

    return dict(Base.metadata.tables)


def test_every_tenant_table_has_org_id_referencing_orgs() -> None:
    tables = _foundation_tables()
    assert set(tables) >= GLOBAL_TABLES
    for name, table in tables.items():
        if name in GLOBAL_TABLES:
            continue
        column = table.columns.get("org_id")
        assert column is not None, f"tenant table {name} has no org_id column"
        targets = {fk.target_fullname for fk in column.foreign_keys}
        assert targets == {"orgs.id"}, f"{name}.org_id must reference orgs.id, got {targets}"
        # Jobs may be instance-wide (backups, cleanup); every other tenant row belongs to an org.
        assert column.nullable is (name == "jobs"), f"{name}.org_id nullability"


def test_registry_integrity() -> None:
    if not REGISTRY_PATH.exists():
        return  # registry/models.yaml arrives with P2-01; the gate applies as soon as it exists
    data = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8"))
    entries: list[dict[str, Any]] = data["models"] if isinstance(data, dict) else data
    assert isinstance(entries, list) and entries
    by_id = {entry["id"]: entry for entry in entries}
    assert len(by_id) == len(entries), "duplicate model ids in registry/models.yaml"
    for entry in entries:
        model_id = entry.get("id")
        if entry.get("tier") == "supported":
            gate = entry.get("gate_result")
            assert gate, f"{model_id}: tier supported without a gate_result"
            for metric, bar in GATE_BARS.items():
                value = gate.get(metric)
                assert isinstance(value, int | float) and value >= bar, (
                    f"{model_id}: supported but gate {metric}={value} is below the bar {bar}"
                )
        if entry.get("status") == "retired":
            replacement = entry.get("replacement_id")
            assert replacement and replacement != model_id, (
                f"{model_id}: retired without a replacement_id"
            )
            assert replacement in by_id, (
                f"{model_id}: replacement {replacement} is not in the registry"
            )
