from __future__ import annotations

from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parents[2] / "backend/app/db/models"
RLS_MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "backend/alembic/versions/0002_rls_and_audit_immutability.py"
)


def test_no_binary_float_columns_in_models() -> None:
    for py_file in MODELS_DIR.glob("*.py"):
        source = py_file.read_text(encoding="utf-8")
        assert "Float" not in source, f"Binary Float column forbidden in {py_file.name}"
        assert "REAL" not in source, f"Binary REAL column forbidden in {py_file.name}"


def test_rls_and_append_only_trigger_present() -> None:
    mig = RLS_MIGRATION.read_text(encoding="utf-8")
    assert "ENABLE ROW LEVEL SECURITY" in mig
    assert "FORCE ROW LEVEL SECURITY" in mig
    assert "prevent_audit_event_mutation" in mig
    assert "BEFORE UPDATE OR DELETE ON audit_events" in mig
