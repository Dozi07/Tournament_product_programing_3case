from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued", index=True)
    stage: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processing_ms: Mapped[int | None] = mapped_column(Integer)
    rules_version: Mapped[str] = mapped_column(String(40), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    idempotency_key: Mapped[str | None] = mapped_column(String(200), unique=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    files: Mapped[list[SourceFile]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="SourceFile.dataset"
    )


class SourceFile(Base):
    __tablename__ = "source_files"
    __table_args__ = (UniqueConstraint("run_id", "dataset", name="uq_source_file_run_dataset"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dataset: Mapped[str] = mapped_column(String(40), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    sheet: Mapped[str | None] = mapped_column(String(255))
    rows_read: Mapped[int | None] = mapped_column(Integer)
    rows_rejected: Mapped[int | None] = mapped_column(Integer)

    run: Mapped[Run] = relationship(back_populates="files")
    rows: Mapped[list[SourceRow]] = relationship(back_populates="file", cascade="all, delete-orphan")


class SourceRow(Base):
    __tablename__ = "source_rows"
    __table_args__ = (
        UniqueConstraint("file_id", "sheet", "row_number", name="uq_source_row_origin"),
        Index("ix_source_rows_lookup", "run_id", "dataset", "local_id"),
        Index("ix_source_rows_gid", "run_id", "global_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("source_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dataset: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    sheet: Mapped[str | None] = mapped_column(String(255))
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    local_id: Mapped[str | None] = mapped_column(String(255))
    global_id: Mapped[str | None] = mapped_column(String(32))
    raw: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    normalized: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    normalization: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    corrected: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    file: Mapped[SourceFile] = relationship(back_populates="rows")

    @property
    def current(self) -> dict[str, Any]:
        return {**(self.normalized or {}), **(self.corrected or {})}


class RecordLink(Base):
    __tablename__ = "record_links"
    __table_args__ = (
        Index("ix_record_links_child_active", "child_row_id", "relation", "active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    child_row_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("source_rows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_row_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("source_rows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relation: Mapped[str] = mapped_column(String(60), nullable=False)
    rule_code: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="confirmed")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    decision: Mapped[str] = mapped_column(String(20), nullable=False, default="auto")
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class Deal(Base):
    __tablename__ = "deals"
    __table_args__ = (UniqueConstraint("run_id", "global_id", name="uq_deal_run_global_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    global_id: Mapped[str] = mapped_column(String(32), nullable=False)
    deal_no: Mapped[str | None] = mapped_column(String(255), index=True)
    product_type: Mapped[str | None] = mapped_column(String(80), index=True)
    currency: Mapped[str | None] = mapped_column(String(12))
    canonical_amount: Mapped[Decimal | None] = mapped_column(Numeric(38, 10))
    route_status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    amount_check_status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    systems: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    open_anomaly_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class DealMember(Base):
    __tablename__ = "deal_members"
    __table_args__ = (
        UniqueConstraint("deal_id", "source_row_id", name="uq_deal_member"),
        Index("ix_deal_members_active_row", "source_row_id", "active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    deal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_row_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("source_rows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    decision: Mapped[str] = mapped_column(String(20), nullable=False, default="auto")
    rule_code: Mapped[str] = mapped_column(String(100), nullable=False)


class DealCheck(Base):
    __tablename__ = "deal_checks"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    deal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_row_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("source_rows.id"))
    rule_code: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    delta: Mapped[Decimal | None] = mapped_column(Numeric(38, 10))
    tolerance: Mapped[Decimal | None] = mapped_column(Numeric(38, 10))
    currency: Mapped[str | None] = mapped_column(String(12))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class Anomaly(Base):
    __tablename__ = "anomalies"
    __table_args__ = (Index("ix_anomalies_filter", "run_id", "status", "code", "severity"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    deal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id", ondelete="SET NULL"))
    code: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    row_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Correction(Base):
    __tablename__ = "corrections"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    anomaly_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("anomalies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    before: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    after: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)


class QualitySnapshot(Base):
    __tablename__ = "quality_snapshots"
    __table_args__ = (UniqueConstraint("run_id", "snapshot_kind", name="uq_quality_snapshot_kind"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    snapshot_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    input_rows_by_dataset: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False)
    open_anomalies_by_code: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False)
    missing_fields_by_dataset: Mapped[dict[str, dict[str, int]]] = mapped_column(JSON, nullable=False)
    amount_checks_by_status: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False)
