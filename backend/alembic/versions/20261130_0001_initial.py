"""Начальная схема, ограничения и SQL-витрины.

Revision ID: 20261130_0001
Revises: None
"""

from alembic import op

from app.db.base import Base
from app.db import models  # noqa: F401


revision = "20261130_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    if bind.dialect.name == "postgresql":
        op.execute(
            """
            CREATE UNIQUE INDEX uq_record_links_active_parent
            ON record_links (child_row_id, relation)
            WHERE active IS TRUE AND status = 'confirmed'
            """
        )
        op.execute(
            """
            CREATE UNIQUE INDEX uq_deal_members_active_row
            ON deal_members (source_row_id)
            WHERE active IS TRUE
            """
        )
        op.execute(
            """
            CREATE OR REPLACE FUNCTION prevent_source_snapshot_update()
            RETURNS trigger AS $$
            BEGIN
              IF NEW.raw IS DISTINCT FROM OLD.raw
                 OR NEW.normalized IS DISTINCT FROM OLD.normalized
                 OR NEW.normalization IS DISTINCT FROM OLD.normalization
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
            CREATE TRIGGER trg_source_snapshot_immutable
            BEFORE UPDATE ON source_rows
            FOR EACH ROW EXECUTE FUNCTION prevent_source_snapshot_update();
            """
        )

    op.execute(
        """
        CREATE VIEW v_deal_matrix AS
        SELECT d.run_id,
               d.id AS deal_id,
               d.global_id,
               d.deal_no,
               d.product_type,
               d.currency,
               d.canonical_amount,
               d.route_status,
               d.amount_check_status,
               d.systems,
               d.open_anomaly_count,
               COALESCE((d.systems -> 'fo2' ->> 'component_count')::integer, 0) AS fo2_component_count,
               COALESCE((d.systems -> 'bo1' ->> 'component_count')::integer, 0) AS bo1_component_count,
               COALESCE((d.systems -> 'bo2' ->> 'component_count')::integer, 0) AS bo2_component_count
        FROM deals d
        """
    )
    op.execute(
        """
        CREATE VIEW v_lineage AS
        SELECT dm.run_id,
               dm.deal_id,
               sr.id AS source_row_id,
               sr.dataset,
               sf.filename AS source_file,
               sr.sheet,
               sr.row_number,
               rl.parent_row_id,
               COALESCE(rl.rule_code, dm.rule_code) AS rule_code,
               COALESCE(rl.decision, dm.decision) AS decision
        FROM deal_members dm
        JOIN source_rows sr ON sr.id = dm.source_row_id
        JOIN source_files sf ON sf.id = sr.file_id
        LEFT JOIN record_links rl
          ON rl.child_row_id = sr.id AND rl.active IS TRUE AND rl.status = 'confirmed'
        WHERE dm.active IS TRUE
        """
    )
    op.execute(
        """
        CREATE VIEW v_quality_report AS
        SELECT qs.run_id,
               qs.snapshot_kind,
               qs.revision,
               qs.metrics,
               qs.input_rows_by_dataset,
               qs.open_anomalies_by_code,
               qs.missing_fields_by_dataset,
               qs.amount_checks_by_status,
               json_build_object(
                 'linked_trade_rows', 'Строки FO1/FO2/BO, достижимые от FO1',
                 'route_complete_deals', 'Сделки, у которых каждый FO2-компонент имеет применимый BO',
                 'strict_raw_one_to_one_deals', 'Одна FO1, одна FO2 и одна применимая BO-строка',
                 'strict_raw_one_to_one_rows', 'Строки трёх систем в строгих 1:1 сделках'
               ) AS definitions
        FROM quality_snapshots qs
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    op.execute("DROP VIEW IF EXISTS v_quality_report")
    op.execute("DROP VIEW IF EXISTS v_lineage")
    op.execute("DROP VIEW IF EXISTS v_deal_matrix")
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_source_snapshot_immutable ON source_rows")
        op.execute("DROP FUNCTION IF EXISTS prevent_source_snapshot_update")
    Base.metadata.drop_all(bind=bind)
