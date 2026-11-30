"""Исправление сравнения JSON в триггере исходных строк.

Revision ID: 20261130_0002
Revises: 20261130_0001
"""

from alembic import op


revision = "20261130_0002"
down_revision = "20261130_0001"
branch_labels = None
depends_on = None


def _replace_snapshot_guard(*, compare_as_jsonb: bool) -> None:
    if op.get_bind().dialect.name != "postgresql":
        return

    # PostgreSQL supports equality for jsonb, but not for json.
    cast = "::jsonb" if compare_as_jsonb else ""
    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION prevent_source_snapshot_update()
        RETURNS trigger AS $$
        BEGIN
          IF NEW.raw{cast} IS DISTINCT FROM OLD.raw{cast}
             OR NEW.normalized{cast} IS DISTINCT FROM OLD.normalized{cast}
             OR NEW.normalization{cast} IS DISTINCT FROM OLD.normalization{cast}
             OR NEW.file_id IS DISTINCT FROM OLD.file_id
             OR NEW.sheet IS DISTINCT FROM OLD.sheet
             OR NEW.row_number IS DISTINCT FROM OLD.row_number
             OR NEW.dataset IS DISTINCT FROM OLD.dataset
             OR NEW.run_id IS DISTINCT FROM OLD.run_id THEN
            RAISE EXCEPTION 'raw source snapshot is immutable';
          END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )


def upgrade() -> None:
    _replace_snapshot_guard(compare_as_jsonb=True)


def downgrade() -> None:
    _replace_snapshot_guard(compare_as_jsonb=False)
