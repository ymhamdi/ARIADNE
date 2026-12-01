"""Architecture enforcement tests preventing cross-module ORM coupling."""

import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2] / "app"

OWNED_DOMAINS = {
    "security": "app.security",
    "organizations": "app.modules.organizations",
    "audit": "app.modules.audit",
    "patient_core": "app.modules.patient_core",
    "documents": "app.modules.documents",
    "medication": "app.modules.medication",
    "caregivers": "app.modules.caregivers",
    "coordination": "app.modules.coordination",
    "workspaces": "app.modules.workspaces",
    "condition_registry": "app.modules.condition_registry",
    "cancer": "app.modules.cancer",
    "diabetes": "app.modules.diabetes",
    "ai": "app.ai",
}


def _owner_for_file(py_file: Path) -> str | None:
    rel = py_file.relative_to(APP_ROOT).as_posix()
    for name, pkg in OWNED_DOMAINS.items():
        pkg_dir = pkg.removeprefix("app.").replace(".", "/")
        if rel.startswith(f"{pkg_dir}/"):
            return name
    return None


def test_no_cross_module_orm_model_imports() -> None:
    """Module A MUST NEVER import Module B's `.models` (docs/architecture/module-boundaries.md)."""
    violations: list[str] = []

    for py_file in APP_ROOT.rglob("*.py"):
        owner = _owner_for_file(py_file)
        if owner is None:
            # Composition roots (alembic/env.py, core/dependencies.py) sit outside modules.
            continue

        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            imported_modules: list[str] = []
            if isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.append(node.module)
            elif isinstance(node, ast.Import):
                imported_modules.extend(alias.name for alias in node.names)

            for mod in imported_modules:
                for other_name, other_pkg in OWNED_DOMAINS.items():
                    if other_name == owner:
                        continue
                    if mod == f"{other_pkg}.models" or mod.startswith(f"{other_pkg}.models."):
                        rel_path = py_file.relative_to(APP_ROOT)
                        violations.append(
                            f"{rel_path} ({owner}) imports forbidden ORM module {mod}"
                        )

    assert not violations, "\n".join(violations)
