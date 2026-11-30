from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings, reconciliation_config, source_config
from app.db.models import (
    Anomaly,
    Correction,
    Deal,
    DealMember,
    RecordLink,
    Run,
    SourceRow,
)
from app.domain.errors import DomainError
from app.ingest.normalization import normalize_record
from app.reconciliation.engine import refresh_aggregates

PARENT_DATASET = {
    "fo2": "fo1",
    "bo1": "fo2",
    "bo2": "fo2",
    "bo1_portfolio": "bo1",
    "bo2_cashflows": "bo2",
}


def _active_member(session: Session, row_id: uuid.UUID) -> DealMember | None:
    return session.scalar(
        select(DealMember).where(DealMember.source_row_id == row_id, DealMember.active.is_(True))
    )


def _assign_member(
    session: Session, run_id: uuid.UUID, row_id: uuid.UUID, deal_id: uuid.UUID
) -> None:
    current = _active_member(session, row_id)
    if current and current.deal_id == deal_id:
        current.decision = "manual"
        current.rule_code = "manual_set_parent"
        return
    if current:
        current.active = False
    existing = session.scalar(
        select(DealMember).where(
            DealMember.source_row_id == row_id, DealMember.deal_id == deal_id
        )
    )
    if existing:
        existing.active = True
        existing.decision = "manual"
        existing.rule_code = "manual_set_parent"
    else:
        session.add(
            DealMember(
                run_id=run_id,
                deal_id=deal_id,
                source_row_id=row_id,
                active=True,
                decision="manual",
                rule_code="manual_set_parent",
            )
        )


def _move_descendants(
    session: Session, run_id: uuid.UUID, parent_row_id: uuid.UUID, deal_id: uuid.UUID
) -> set[uuid.UUID]:
    moved: set[uuid.UUID] = set()
    frontier = [parent_row_id]
    while frontier:
        parent = frontier.pop()
        children = list(
            session.scalars(
                select(RecordLink.child_row_id).where(
                    RecordLink.run_id == run_id,
                    RecordLink.parent_row_id == parent,
                    RecordLink.active.is_(True),
                    RecordLink.status == "confirmed",
                )
            )
        )
        for child_id in children:
            if child_id in moved:
                continue
            moved.add(child_id)
            _assign_member(session, run_id, child_id, deal_id)
            frontier.append(child_id)
    return moved


def apply_correction(
    session: Session,
    *,
    run_id: uuid.UUID,
    anomaly_id: uuid.UUID,
    command: dict[str, Any],
) -> tuple[Correction, Anomaly, list[uuid.UUID]]:
    run = session.scalar(select(Run).where(Run.id == run_id).with_for_update())
    if run is None:
        raise DomainError("not_found", "Запуск не найден", status_code=404)
    if run.status != "completed":
        raise DomainError("run_not_ready", "Исправления доступны после обработки", status_code=409)
    if run.revision != command["expected_revision"]:
        raise DomainError(
            "revision_conflict",
            "Ревизия запуска устарела",
            status_code=409,
            details={"expected": command["expected_revision"], "actual": run.revision},
        )
    anomaly = session.scalar(
        select(Anomaly).where(Anomaly.id == anomaly_id, Anomaly.run_id == run_id)
    )
    if anomaly is None:
        raise DomainError("not_found", "Аномалия не найдена", status_code=404)
    source = session.scalar(
        select(SourceRow).where(
            SourceRow.id == command["source_row_id"], SourceRow.run_id == run_id
        )
    )
    if source is None or str(source.id) not in anomaly.row_ids:
        raise DomainError("not_found", "Исходная строка не относится к аномалии", status_code=404)

    before: dict[str, Any]
    after: dict[str, Any]
    affected: set[uuid.UUID] = set()
    old_member = _active_member(session, source.id)
    if old_member:
        affected.add(old_member.deal_id)

    if command["action"] == "set_parent":
        parent = session.scalar(
            select(SourceRow).where(
                SourceRow.id == command["parent_row_id"], SourceRow.run_id == run_id
            )
        )
        if parent is None:
            raise DomainError("not_found", "Родительская строка не найдена", status_code=404)
        if PARENT_DATASET.get(source.dataset) != parent.dataset:
            raise DomainError(
                "invalid_parent_type",
                "Тип родительской строки несовместим",
                status_code=422,
                details={"source": source.dataset, "parent": parent.dataset},
            )
        parent_member = _active_member(session, parent.id)
        if parent_member is None:
            raise DomainError(
                "parent_not_linked", "Родитель не принадлежит канонической сделке", status_code=409
            )
        if source.dataset in {"bo1", "bo2"}:
            parent_deal = session.get(Deal, parent_member.deal_id)
            product_type = parent.current.get("deal_type") or (
                parent_deal.product_type if parent_deal else None
            )
            expected_route = next(
                (
                    route
                    for route, product_types in reconciliation_config()["routes"].items()
                    if product_type in product_types
                ),
                None,
            )
            if expected_route and expected_route != source.dataset:
                raise DomainError(
                    "route_conflict",
                    "Родительский компонент относится к другому BO-маршруту",
                    status_code=409,
                    details={
                        "product_type": product_type,
                        "expected_route": expected_route,
                        "source_dataset": source.dataset,
                    },
                )
        links = list(
            session.scalars(
                select(RecordLink).where(
                    RecordLink.child_row_id == source.id,
                    RecordLink.active.is_(True),
                    RecordLink.status == "confirmed",
                )
            )
        )
        before = {"parent_row_ids": [str(link.parent_row_id) for link in links]}
        for link in links:
            link.active = False
        session.add(
            RecordLink(
                run_id=run_id,
                child_row_id=source.id,
                parent_row_id=parent.id,
                relation={
                    "fo2": "fo2_to_fo1",
                    "bo1": "bo1_to_fo2",
                    "bo2": "bo2_to_fo2",
                    "bo1_portfolio": "portfolio_to_bo1",
                    "bo2_cashflows": "cashflow_to_bo2",
                }[source.dataset],
                rule_code="manual_set_parent",
                status="confirmed",
                active=True,
                decision="manual",
                evidence={"reason": command["reason"]},
            )
        )
        _assign_member(session, run_id, source.id, parent_member.deal_id)
        _move_descendants(session, run_id, source.id, parent_member.deal_id)
        affected.add(parent_member.deal_id)
        after = {"parent_row_id": str(parent.id), "deal_id": str(parent_member.deal_id)}
        anomaly.status = "resolved"
        anomaly.resolved_at = datetime.now(UTC)
    elif command["action"] == "edit_fields":
        dataset_config = source_config()["datasets"][source.dataset]
        protected = {dataset_config.get("local_id"), dataset_config.get("parent_field")}
        allowed = set(dataset_config["required_columns"]) - {field for field in protected if field}
        requested = command["fields"] or {}
        invalid = sorted(set(requested) - allowed)
        if invalid:
            raise DomainError(
                "field_not_editable",
                "Переданы недоступные для исправления поля",
                status_code=422,
                details={"fields": invalid},
            )
        merged = {**source.current, **requested}
        normalized, provenance = normalize_record(source.dataset, merged)
        invalid_updates = [
            issue for issue in provenance["issues"] if issue.get("field") in requested
        ]
        if invalid_updates:
            raise DomainError(
                "invalid_field_value",
                "Исправленное значение не прошло нормализацию",
                status_code=422,
                details={"issues": invalid_updates},
            )
        updates = {field: normalized[field] for field in requested}
        before = {field: source.current.get(field) for field in requested}
        source.corrected = {**(source.corrected or {}), **updates}
        if "global_id" in updates:
            source.global_id = updates["global_id"]
        after = updates
        issue_field = (anomaly.details or {}).get("field")
        if issue_field in updates or anomaly.code in {"amount_mismatch", "currency_conflict"}:
            anomaly.status = "resolved"
            anomaly.resolved_at = datetime.now(UTC)
    else:
        details = dict(anomaly.details or {})
        candidates = list(details.get("candidates", []))
        candidate_id = str(command["candidate_row_id"])
        if candidate_id not in {str(item.get("row_id")) for item in candidates}:
            raise DomainError("candidate_not_found", "Кандидат не найден", status_code=404)
        before = {"candidates": candidates}
        details["candidates"] = [
            item for item in candidates if str(item.get("row_id")) != candidate_id
        ]
        details["rejected_candidates"] = sorted(
            set(details.get("rejected_candidates", [])) | {candidate_id}
        )
        anomaly.details = details
        after = {"candidates": details["candidates"], "rejected_candidate": candidate_id}

    run.revision += 1
    correction = Correction(
        run_id=run_id,
        anomaly_id=anomaly.id,
        action=command["action"],
        reason=command["reason"],
        actor=get_settings().local_actor,
        before=before,
        after=after,
        revision=run.revision,
    )
    session.add(correction)
    session.flush()
    refresh_aggregates(session, run_id, create_automatic=False)
    return correction, anomaly, sorted(affected, key=str)
