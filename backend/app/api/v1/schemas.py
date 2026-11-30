from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Dataset = Literal["fo1", "fo2", "bo1", "bo2", "bo1_portfolio", "bo2_cashflows"]
RunStatus = Literal["queued", "processing", "completed", "failed"]
SystemState = Literal["present", "missing", "partial", "not_applicable", "unknown"]
RouteStatus = Literal["complete", "incomplete", "unknown", "conflict"]
CheckStatus = Literal["pass", "fail", "not_checkable"]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Error(APIModel):
    code: str
    message: str
    details: dict[str, Any]
    request_id: str


class ErrorEnvelope(APIModel):
    error: Error


class FileSummary(APIModel):
    id: UUID
    dataset: Dataset
    filename: str
    rows_read: int | None
    rows_rejected: int | None


class Run(APIModel):
    id: UUID
    status: RunStatus
    stage: str | None
    created_at: datetime
    finished_at: datetime | None
    processing_ms: int | None
    rules_version: str
    revision: int
    files: list[FileSummary]
    error: Error | None


class SystemStatus(APIModel):
    status: SystemState
    component_count: int
    expected_count: int | None
    amount: str | None
    currency: str | None


class DealSummary(APIModel):
    id: UUID
    global_id: str
    deal_no: str | None
    product_type: str | None
    currency: str | None
    canonical_amount: str | None
    route_status: RouteStatus
    amount_check_status: CheckStatus
    systems: dict[str, SystemStatus]
    open_anomaly_count: int


class SourceRow(APIModel):
    id: UUID
    dataset: str
    local_id: str | None
    file_id: UUID
    filename: str
    sheet: str | None
    row_number: int
    raw: dict[str, Any]
    normalized: dict[str, Any]


class LineageRow(APIModel):
    row: SourceRow
    parent_row_id: UUID | None
    rule_code: str
    decision: Literal["auto", "manual"]


class Check(APIModel):
    rule_code: str
    status: CheckStatus
    delta: str | None
    tolerance: str | None
    currency: str | None


class DealDetail(DealSummary):
    attributes: dict[str, Any]
    members: list[LineageRow]
    checks: list[Check]
    anomaly_ids: list[UUID]


class Candidate(APIModel):
    row_id: UUID
    deal_id: UUID | None
    rule_code: str
    matching_fields: list[str]
    conflicting_fields: list[str]


class CorrectionEvent(APIModel):
    id: UUID
    action: str
    reason: str
    actor: str
    created_at: datetime
    before: dict[str, Any]
    after: dict[str, Any]


class Anomaly(APIModel):
    id: UUID
    code: str
    severity: Literal["warning", "error"]
    status: Literal["open", "resolved"]
    message: str
    row_ids: list[UUID]
    deal_id: UUID | None
    details: dict[str, Any]


class AnomalyDetail(Anomaly):
    candidates: list[Candidate]
    history: list[CorrectionEvent]


class CorrectionCommand(APIModel):
    action: Literal["set_parent", "edit_fields", "reject_candidate"]
    source_row_id: UUID
    parent_row_id: UUID | None = None
    candidate_row_id: UUID | None = None
    fields: dict[str, Any] | None = None
    expected_revision: int = Field(ge=0)
    reason: str = Field(min_length=3, max_length=2000)

    @model_validator(mode="after")
    def validate_action_fields(self) -> CorrectionCommand:
        if self.action == "set_parent" and self.parent_row_id is None:
            raise ValueError("parent_row_id обязателен для set_parent")
        if self.action == "edit_fields" and not self.fields:
            raise ValueError("fields обязателен для edit_fields")
        if self.action == "reject_candidate" and self.candidate_row_id is None:
            raise ValueError("candidate_row_id обязателен для reject_candidate")
        return self


class CorrectionResult(APIModel):
    correction: CorrectionEvent
    anomaly: Anomaly
    affected_deal_ids: list[UUID]
    revision: int


class CountRatio(APIModel):
    numerator: int
    denominator: int
    rate: float | None


class Metrics(APIModel):
    linked_trade_rows: CountRatio
    route_complete_deals: CountRatio
    strict_raw_one_to_one_deals: CountRatio
    strict_raw_one_to_one_rows: CountRatio
    raw_split_deals: int
    consolidated_split_deals: int
    unresolved_split_deals: int
    open_anomalies: int
    affected_rows: int


class QualityReport(APIModel):
    run_id: UUID
    revision: int
    rules_version: str
    processing_ms: int
    input_rows_by_dataset: dict[str, int]
    automatic: Metrics
    current: Metrics
    open_anomalies_by_code: dict[str, int]
    missing_fields_by_dataset: dict[str, dict[str, int]]
    amount_checks_by_status: dict[str, int]


class RunList(APIModel):
    items: list[Run]
    total: int
    limit: int
    offset: int


class DealList(APIModel):
    items: list[DealSummary]
    total: int
    limit: int
    offset: int
    revision: int


class LineageList(APIModel):
    items: list[LineageRow]
    total: int
    limit: int
    offset: int
    revision: int


class AnomalyList(APIModel):
    items: list[Anomaly]
    total: int
    limit: int
    offset: int
    revision: int


class Health(APIModel):
    status: Literal["ok", "error"]
    database: Literal["available", "unavailable"]
