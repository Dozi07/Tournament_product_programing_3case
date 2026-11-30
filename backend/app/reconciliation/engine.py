from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.config import reconciliation_config, source_config
from app.db.models import (
    Anomaly,
    Deal,
    DealCheck,
    DealMember,
    QualitySnapshot,
    RecordLink,
    SourceRow,
)
from app.ingest.normalization import decimal_string, parse_decimal

TRADE_DATASETS = {"fo1", "fo2", "bo1", "bo2"}
DYNAMIC_ANOMALY_CODES = {"missing_back_office", "currency_conflict", "amount_mismatch"}


def _add_anomaly(
    session: Session,
    *,
    run_id: uuid.UUID,
    code: str,
    message: str,
    rows: Iterable[SourceRow] = (),
    deal_id: uuid.UUID | None = None,
    severity: str = "warning",
    details: dict[str, Any] | None = None,
) -> Anomaly:
    anomaly = Anomaly(
        run_id=run_id,
        deal_id=deal_id,
        code=code,
        severity=severity,
        status="open",
        message=message,
        row_ids=[str(row.id) for row in rows],
        details=details or {},
    )
    session.add(anomaly)
    return anomaly


def _relation(child_dataset: str) -> str:
    return {
        "fo2": "fo2_to_fo1",
        "bo1": "bo1_to_fo2",
        "bo2": "bo2_to_fo2",
        "bo1_portfolio": "portfolio_to_bo1",
        "bo2_cashflows": "cashflow_to_bo2",
    }[child_dataset]


def _field_value(row: SourceRow, field: str) -> Any:
    current = row.current
    if field == "amount" and row.dataset == "bo2":
        return current.get("volume_amount")
    return current.get(field)


def _candidates(
    source: SourceRow,
    possible: list[SourceRow],
    row_deal: dict[uuid.UUID, uuid.UUID],
) -> list[dict[str, Any]]:
    fields = reconciliation_config()["candidate_fields"]
    ranked: list[tuple[int, dict[str, Any]]] = []
    for candidate in possible:
        matching: list[str] = []
        conflicting: list[str] = []
        for field in fields:
            left = _field_value(source, field)
            right = _field_value(candidate, field)
            if left is None or right is None:
                continue
            if left == right:
                matching.append(field)
            else:
                conflicting.append(field)
        strong = "global_id" in matching or ("deal_no" in matching and len(matching) >= 2)
        if not strong:
            continue
        payload = {
            "row_id": str(candidate.id),
            "deal_id": str(row_deal[candidate.id]) if candidate.id in row_deal else None,
            "rule_code": "candidate_evidence_v1",
            "matching_fields": matching,
            "conflicting_fields": conflicting,
        }
        ranked.append((len(matching) * 10 - len(conflicting), payload))
    ranked.sort(key=lambda item: (-item[0], item[1]["row_id"]))
    return [payload for _, payload in ranked[:10]]


def _create_link(
    session: Session,
    child: SourceRow,
    parent: SourceRow,
    *,
    rule_code: str,
    decision: str = "auto",
) -> None:
    session.add(
        RecordLink(
            run_id=child.run_id,
            child_row_id=child.id,
            parent_row_id=parent.id,
            relation=_relation(child.dataset),
            rule_code=rule_code,
            status="confirmed",
            active=True,
            decision=decision,
            evidence={"child_field": source_config()["datasets"][child.dataset]["parent_field"]},
        )
    )


def _create_member(
    session: Session,
    row: SourceRow,
    deal_id: uuid.UUID,
    row_deal: dict[uuid.UUID, uuid.UUID],
    *,
    rule_code: str,
    decision: str = "auto",
) -> None:
    session.add(
        DealMember(
            run_id=row.run_id,
            deal_id=deal_id,
            source_row_id=row.id,
            active=True,
            decision=decision,
            rule_code=rule_code,
        )
    )
    row_deal[row.id] = deal_id


def build_reconciliation(session: Session, run_id: uuid.UUID) -> None:
    rows = list(
        session.scalars(
            select(SourceRow)
            .where(SourceRow.run_id == run_id)
            .order_by(SourceRow.dataset, SourceRow.row_number, SourceRow.id)
        )
    )
    by_dataset: dict[str, list[SourceRow]] = defaultdict(list)
    for row in rows:
        by_dataset[row.dataset].append(row)

    by_local: dict[str, dict[str, list[SourceRow]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row.local_id:
            by_local[row.dataset][row.local_id].append(row)

    duplicate_ids: set[uuid.UUID] = set()
    for dataset, groups in by_local.items():
        for local_id, grouped in groups.items():
            if len(grouped) <= 1:
                continue
            duplicate_ids.update(row.id for row in grouped)
            _add_anomaly(
                session,
                run_id=run_id,
                code="duplicate_local_id",
                severity="error",
                message=f"Локальный идентификатор {local_id} неоднозначен в {dataset}",
                rows=grouped,
                details={"dataset": dataset, "local_id": local_id},
            )

    for row in rows:
        for issue in (row.normalization or {}).get("issues", []):
            _add_anomaly(
                session,
                run_id=run_id,
                code=issue["code"],
                severity=issue.get("severity", "warning"),
                message=f"{row.dataset}: поле {issue['field']} — {issue['reason']}",
                rows=[row],
                details=issue,
            )

    gid_groups: dict[str, list[SourceRow]] = defaultdict(list)
    for row in by_dataset["fo1"]:
        if row.global_id:
            gid_groups[row.global_id].append(row)
    conflicting_fo1: set[uuid.UUID] = set()
    for global_id, grouped in gid_groups.items():
        if len(grouped) > 1:
            conflicting_fo1.update(row.id for row in grouped)
            _add_anomaly(
                session,
                run_id=run_id,
                code="conflicting_global_id",
                severity="error",
                message=f"Global ID {global_id} повторяется в FO1",
                rows=grouped,
                details={"global_id": global_id},
            )

    row_deal: dict[uuid.UUID, uuid.UUID] = {}
    for root in by_dataset["fo1"]:
        if root.id in duplicate_ids or root.id in conflicting_fo1 or not root.global_id:
            continue
        deal = Deal(
            run_id=run_id,
            global_id=root.global_id,
            deal_no=root.current.get("deal_no"),
            product_type=root.current.get("deal_type"),
            currency=root.current.get("currency"),
            canonical_amount=parse_decimal(root.current.get("amount")),
            route_status="unknown",
            amount_check_status="not_checkable",
            systems={},
            attributes={},
        )
        session.add(deal)
        session.flush()
        _create_member(session, root, deal.id, row_deal, rule_code="fo1_canonical_global_id")

    def attach(child: SourceRow, parent_dataset: str, parent_field: str, rule_code: str) -> None:
        parent_local_id = child.current.get(parent_field)
        parent_group = by_local[parent_dataset].get(parent_local_id, []) if parent_local_id else []
        valid_parents = [parent for parent in parent_group if parent.id not in duplicate_ids]
        if len(valid_parents) != 1:
            candidates = _candidates(child, by_dataset[parent_dataset], row_deal)
            _add_anomaly(
                session,
                run_id=run_id,
                code="missing_reference" if not valid_parents else "ambiguous_match",
                severity="error",
                message=f"{child.dataset}: родитель {parent_local_id or 'не указан'} не найден однозначно",
                rows=[child],
                deal_id=row_deal.get(child.id),
                details={
                    "parent_dataset": parent_dataset,
                    "parent_local_id": parent_local_id,
                    "candidates": candidates,
                },
            )
            return
        parent = valid_parents[0]
        target_deal_id = row_deal.get(parent.id)
        target_deal = session.get(Deal, target_deal_id) if target_deal_id else None
        if child.global_id and target_deal and child.global_id != target_deal.global_id:
            _add_anomaly(
                session,
                run_id=run_id,
                code="conflicting_global_id",
                severity="error",
                message=f"{child.dataset}: Global ID противоречит явной родительской ссылке",
                rows=[child, parent],
                deal_id=target_deal.id,
                details={
                    "source_global_id": child.global_id,
                    "target_global_id": target_deal.global_id,
                    "blocked_relation": _relation(child.dataset),
                },
            )
            return
        _create_link(session, child, parent, rule_code=rule_code)
        if target_deal_id:
            _create_member(session, child, target_deal_id, row_deal, rule_code=rule_code)

    for row in by_dataset["fo2"]:
        attach(row, "fo1", "fo1_deal_id", "explicit_fo1_deal_id")
    for root in by_dataset["fo1"]:
        back_reference = root.current.get("fo2_ref_id")
        if not back_reference:
            continue
        referenced = [
            row
            for row in by_local["fo2"].get(back_reference, [])
            if row.id not in duplicate_ids
        ]
        if len(referenced) != 1 or referenced[0].current.get("fo1_deal_id") != root.local_id:
            _add_anomaly(
                session,
                run_id=run_id,
                code="missing_reference" if not referenced else "ambiguous_match",
                severity="warning",
                message="FO1.fo2_ref_id не подтверждает дочерний компонент",
                rows=[root, *referenced],
                deal_id=row_deal.get(root.id),
                details={
                    "verification_only": True,
                    "fo2_ref_id": back_reference,
                    "rule_code": "fo1_back_reference_check",
                },
            )
    for dataset in ("bo1", "bo2"):
        for row in by_dataset[dataset]:
            attach(row, "fo2", "fo2_deal_id", "explicit_fo2_deal_id")
    for dataset, parent_dataset, parent_field, rule in (
        ("bo1_portfolio", "bo1", "bo1_deal_id", "explicit_bo1_deal_id"),
        ("bo2_cashflows", "bo2", "bo2_deal_id", "explicit_bo2_deal_id"),
    ):
        for row in by_dataset[dataset]:
            attach(row, parent_dataset, parent_field, rule)

    session.flush()
    anomalies = list(session.scalars(select(Anomaly).where(Anomaly.run_id == run_id)))
    for anomaly in anomalies:
        mapped = {row_deal.get(uuid.UUID(row_id)) for row_id in anomaly.row_ids}
        mapped.discard(None)
        if len(mapped) == 1:
            anomaly.deal_id = mapped.pop()

    refresh_aggregates(session, run_id, create_automatic=True)


def _system_status(
    *,
    status: str,
    rows: list[SourceRow],
    expected_count: int | None,
    amount_field: str | None,
    currency: str | None,
) -> dict[str, Any]:
    amount: str | None = None
    if rows and status == "present" and amount_field:
        values = [parse_decimal(row.current.get(amount_field)) for row in rows]
        if all(value is not None for value in values):
            amount = decimal_string(sum((value for value in values if value is not None), Decimal(0)))
    return {
        "status": status,
        "component_count": len(rows),
        "expected_count": expected_count,
        "amount": amount,
        "currency": currency,
    }


def _route_for(product_type: str | None) -> str | None:
    routes = reconciliation_config()["routes"]
    if product_type in routes["bo1"]:
        return "bo1"
    if product_type in routes["bo2"]:
        return "bo2"
    return None


def _check(
    session: Session,
    *,
    run_id: uuid.UUID,
    deal_id: uuid.UUID,
    source_row_id: uuid.UUID | None,
    rule_code: str,
    left: Decimal | None,
    right: Decimal | None,
    tolerance: Decimal | None,
    currency: str | None,
    checkable: bool,
    details: dict[str, Any],
) -> DealCheck:
    delta = right - left if left is not None and right is not None else None
    if not checkable or delta is None or tolerance is None or currency is None:
        status = "not_checkable"
    else:
        status = "pass" if abs(delta) <= tolerance else "fail"
    result = DealCheck(
        run_id=run_id,
        deal_id=deal_id,
        source_row_id=source_row_id,
        rule_code=rule_code,
        status=status,
        delta=delta,
        tolerance=tolerance,
        currency=currency,
        details=details,
    )
    session.add(result)
    return result


def refresh_aggregates(session: Session, run_id: uuid.UUID, *, create_automatic: bool = False) -> None:
    session.execute(delete(DealCheck).where(DealCheck.run_id == run_id))
    session.execute(
        update(Anomaly)
        .where(
            Anomaly.run_id == run_id,
            Anomaly.status == "open",
            Anomaly.code.in_(DYNAMIC_ANOMALY_CODES),
        )
        .values(status="resolved", resolved_at=datetime.now(UTC))
    )
    rows = {
        row.id: row
        for row in session.scalars(select(SourceRow).where(SourceRow.run_id == run_id))
    }
    members_by_deal: dict[uuid.UUID, list[SourceRow]] = defaultdict(list)
    for member in session.scalars(
        select(DealMember).where(DealMember.run_id == run_id, DealMember.active.is_(True))
    ):
        if member.source_row_id in rows:
            members_by_deal[member.deal_id].append(rows[member.source_row_id])

    parent_of = {
        link.child_row_id: link.parent_row_id
        for link in session.scalars(
            select(RecordLink).where(
                RecordLink.run_id == run_id,
                RecordLink.active.is_(True),
                RecordLink.status == "confirmed",
            )
        )
    }
    rules = reconciliation_config()
    for deal in session.scalars(select(Deal).where(Deal.run_id == run_id).order_by(Deal.id)):
        grouped: dict[str, list[SourceRow]] = defaultdict(list)
        for row in members_by_deal.get(deal.id, []):
            grouped[row.dataset].append(row)
        for dataset_rows in grouped.values():
            dataset_rows.sort(key=lambda row: (row.row_number, str(row.id)))
        roots = grouped["fo1"]
        root = roots[0] if roots else None
        fo2 = grouped["fo2"]
        bo1 = grouped["bo1"]
        bo2 = grouped["bo2"]
        deal.deal_no = root.current.get("deal_no") if root else None
        deal.product_type = root.current.get("deal_type") if root else None
        deal.currency = root.current.get("currency") if root else None
        deal.canonical_amount = parse_decimal(root.current.get("amount")) if root else None

        bo_currencies = {
            row.current.get("currency") for row in bo1 + bo2 if row.current.get("currency")
        }
        if not deal.currency and len(bo_currencies) == 1:
            deal.currency = next(iter(bo_currencies))
            currency_source = "unambiguous_back_office"
        else:
            currency_source = "fo1" if deal.currency else None
        conflict_rows = [
            row
            for row in bo1 + bo2
            if deal.currency and row.current.get("currency") and row.current.get("currency") != deal.currency
        ]
        if conflict_rows or (not deal.currency and len(bo_currencies) > 1):
            _add_anomaly(
                session,
                run_id=run_id,
                code="currency_conflict",
                severity="error",
                message=f"{deal.global_id}: валютный контекст неоднозначен",
                rows=conflict_rows or bo1 + bo2,
                deal_id=deal.id,
                details={"fo1_currency": root.current.get("currency") if root else None, "bo_currencies": sorted(bo_currencies)},
            )

        expected_by_component: dict[uuid.UUID, str | None] = {}
        for component in fo2:
            product_type = component.current.get("deal_type") or deal.product_type
            expected_by_component[component.id] = _route_for(product_type)
        bo1_by_component: dict[uuid.UUID, list[SourceRow]] = defaultdict(list)
        bo2_by_component: dict[uuid.UUID, list[SourceRow]] = defaultdict(list)
        for row in bo1:
            if parent_of.get(row.id):
                bo1_by_component[parent_of[row.id]].append(row)
        for row in bo2:
            if parent_of.get(row.id):
                bo2_by_component[parent_of[row.id]].append(row)

        unknown_route = any(route is None for route in expected_by_component.values()) or not fo2
        route_conflict = False
        missing_components: list[SourceRow] = []
        for component in fo2:
            route = expected_by_component[component.id]
            expected_rows = bo1_by_component[component.id] if route == "bo1" else bo2_by_component[component.id]
            wrong_rows = bo2_by_component[component.id] if route == "bo1" else bo1_by_component[component.id]
            if route and not expected_rows:
                missing_components.append(component)
                _add_anomaly(
                    session,
                    run_id=run_id,
                    code="missing_back_office",
                    severity="error",
                    message=f"Для компонента {component.local_id} отсутствует применимый {route.upper()}",
                    rows=[component],
                    deal_id=deal.id,
                    details={"expected_route": route},
                )
            if route and wrong_rows:
                route_conflict = True
            if len(expected_rows) > 1:
                route_conflict = True
        if route_conflict:
            route_status = "conflict"
        elif unknown_route:
            route_status = "unknown"
        elif missing_components:
            route_status = "incomplete"
        else:
            route_status = "complete"
        deal.route_status = route_status

        expected_bo1 = sum(route == "bo1" for route in expected_by_component.values())
        expected_bo2 = sum(route == "bo2" for route in expected_by_component.values())

        def bo_status(
            actual: list[SourceRow], expected: int, *, route_is_unknown: bool = unknown_route
        ) -> str:
            if route_is_unknown and expected == 0:
                return "unknown" if not actual else "partial"
            if expected == 0:
                return "not_applicable" if not actual else "partial"
            if not actual:
                return "missing"
            return "present" if len(actual) == expected else "partial"

        fo2_amounts = [parse_decimal(row.current.get("amount")) for row in fo2]
        fo2_complete = bool(fo2) and all(value is not None for value in fo2_amounts)
        systems = {
            "fo1": _system_status(
                status="present" if root else "missing",
                rows=roots,
                expected_count=1,
                amount_field="amount",
                currency=deal.currency,
            ),
            "fo2": _system_status(
                status="present" if fo2 else "missing",
                rows=fo2,
                expected_count=len(fo2) if fo2 else None,
                amount_field="amount" if fo2_complete and not conflict_rows else None,
                currency=deal.currency,
            ),
            "bo1": _system_status(
                status=bo_status(bo1, expected_bo1),
                rows=bo1,
                expected_count=expected_bo1,
                amount_field="amount",
                currency=deal.currency if bo1 else None,
            ),
            "bo2": _system_status(
                status=bo_status(bo2, expected_bo2),
                rows=bo2,
                expected_count=expected_bo2,
                amount_field="volume_amount",
                currency=deal.currency if bo2 else None,
            ),
        }
        deal.systems = systems
        deal.attributes = {
            "currency_source": currency_source,
            "product_type_source": "fo1",
            "fo2_product_type_inheritance": [
                str(row.id) for row in fo2 if not row.current.get("deal_type") and deal.product_type
            ],
            "portfolio_count": len(grouped["bo1_portfolio"]),
            "cashflow_count": len(grouped["bo2_cashflows"]),
        }

        checks: list[DealCheck] = []
        root_amount = parse_decimal(root.current.get("amount")) if root else None
        fo2_sum = (
            sum((value for value in fo2_amounts if value is not None), Decimal(0))
            if fo2_complete
            else None
        )
        tolerance = (
            Decimal(rules["tolerances"]["fo1_to_fo2_two_components"])
            if len(fo2) == 2
            else Decimal(rules["tolerances"]["default"])
        )
        checks.append(
            _check(
                session,
                run_id=run_id,
                deal_id=deal.id,
                source_row_id=root.id if root else None,
                rule_code="fo1_amount_vs_fo2_sum",
                left=root_amount,
                right=fo2_sum,
                tolerance=tolerance,
                currency=deal.currency,
                checkable=not conflict_rows and root_amount is not None and fo2_sum is not None,
                details={"component_count": len(fo2)},
            )
        )
        for component in fo2:
            route = expected_by_component[component.id]
            applicable = (
                bo1_by_component[component.id]
                if route == "bo1"
                else bo2_by_component[component.id]
                if route == "bo2"
                else []
            )
            target = applicable[0] if len(applicable) == 1 else None
            component_amount = parse_decimal(component.current.get("amount"))
            target_amount = None
            if target:
                target_amount = parse_decimal(
                    target.current.get("amount" if target.dataset == "bo1" else "volume_amount")
                )
            target_currency = target.current.get("currency") if target else None
            currency_ok = not target_currency or not deal.currency or target_currency == deal.currency
            check = _check(
                session,
                run_id=run_id,
                deal_id=deal.id,
                source_row_id=component.id,
                rule_code=f"fo2_amount_vs_{route or 'unknown'}",
                left=component_amount,
                right=target_amount,
                tolerance=Decimal(rules["tolerances"]["default"]),
                currency=deal.currency,
                checkable=len(applicable) == 1 and currency_ok,
                details={"back_office_row_id": str(target.id) if target else None},
            )
            checks.append(check)
        session.flush()
        for check in checks:
            if check.status == "fail":
                related = [rows[check.source_row_id]] if check.source_row_id in rows else []
                _add_anomaly(
                    session,
                    run_id=run_id,
                    code="amount_mismatch",
                    severity="error",
                    message=f"{deal.global_id}: сумма превышает допустимое отклонение",
                    rows=related,
                    deal_id=deal.id,
                    details={
                        "rule_code": check.rule_code,
                        "delta": decimal_string(check.delta) if check.delta is not None else None,
                        "tolerance": decimal_string(check.tolerance) if check.tolerance is not None else None,
                        "currency": check.currency,
                    },
                )
        statuses = [check.status for check in checks]
        deal.amount_check_status = (
            "fail" if "fail" in statuses else "pass" if statuses and all(item == "pass" for item in statuses) else "not_checkable"
        )

    session.flush()
    open_counts = dict(
        session.execute(
            select(Anomaly.deal_id, func.count(Anomaly.id))
            .where(Anomaly.run_id == run_id, Anomaly.status == "open", Anomaly.deal_id.is_not(None))
            .group_by(Anomaly.deal_id)
        ).all()
    )
    for deal in session.scalars(select(Deal).where(Deal.run_id == run_id)):
        deal.open_anomaly_count = int(open_counts.get(deal.id, 0))
    session.flush()
    save_quality_snapshots(session, run_id, create_automatic=create_automatic)


def _ratio(numerator: int, denominator: int) -> dict[str, Any]:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "rate": numerator / denominator if denominator else None,
    }


def calculate_quality(session: Session, run_id: uuid.UUID) -> dict[str, Any]:
    all_rows = list(session.scalars(select(SourceRow).where(SourceRow.run_id == run_id)))
    input_rows = Counter(row.dataset for row in all_rows)
    trade_total = sum(input_rows[dataset] for dataset in TRADE_DATASETS)
    linked_trade_row_ids = set(
        session.scalars(
            select(DealMember.source_row_id).where(
                DealMember.run_id == run_id,
                DealMember.active.is_(True),
                DealMember.source_row_id.in_([row.id for row in all_rows if row.dataset in TRADE_DATASETS]),
            )
        )
    )
    deals = list(session.scalars(select(Deal).where(Deal.run_id == run_id)))
    member_counts: dict[uuid.UUID, Counter] = defaultdict(Counter)
    row_by_id = {row.id: row for row in all_rows}
    for deal_id, row_id in session.execute(
        select(DealMember.deal_id, DealMember.source_row_id).where(
            DealMember.run_id == run_id, DealMember.active.is_(True)
        )
    ):
        member_counts[deal_id][row_by_id[row_id].dataset] += 1
    strict_deals = 0
    raw_split = 0
    consolidated_split = 0
    unresolved_split = 0
    for deal in deals:
        counts = member_counts[deal.id]
        if counts["fo2"] > 1:
            raw_split += 1
            if deal.route_status == "complete":
                consolidated_split += 1
            else:
                unresolved_split += 1
        if (
            counts["fo1"] == 1
            and counts["fo2"] == 1
            and counts["bo1"] + counts["bo2"] == 1
            and deal.route_status == "complete"
        ):
            strict_deals += 1
    open_anomalies = list(
        session.scalars(
            select(Anomaly).where(Anomaly.run_id == run_id, Anomaly.status == "open")
        )
    )
    affected_rows = {row_id for anomaly in open_anomalies for row_id in anomaly.row_ids}
    metrics = {
        "linked_trade_rows": _ratio(len(linked_trade_row_ids), trade_total),
        "route_complete_deals": _ratio(sum(deal.route_status == "complete" for deal in deals), len(deals)),
        "strict_raw_one_to_one_deals": _ratio(strict_deals, len(deals)),
        "strict_raw_one_to_one_rows": _ratio(strict_deals * 3, trade_total),
        "raw_split_deals": raw_split,
        "consolidated_split_deals": consolidated_split,
        "unresolved_split_deals": unresolved_split,
        "open_anomalies": len(open_anomalies),
        "affected_rows": len(affected_rows),
    }
    missing: dict[str, dict[str, int]] = {}
    configs = source_config()["datasets"]
    for dataset, dataset_rows in _group_rows(all_rows).items():
        counts: dict[str, int] = {}
        for field in configs[dataset]["required_columns"]:
            count = sum(row.current.get(field) is None for row in dataset_rows)
            if count:
                counts[field] = count
        missing[dataset] = counts
    check_counts = Counter(
        session.scalars(select(DealCheck.status).where(DealCheck.run_id == run_id))
    )
    return {
        "metrics": metrics,
        "input_rows_by_dataset": dict(sorted(input_rows.items())),
        "open_anomalies_by_code": dict(sorted(Counter(a.code for a in open_anomalies).items())),
        "missing_fields_by_dataset": missing,
        "amount_checks_by_status": dict(sorted(check_counts.items())),
    }


def _group_rows(rows: list[SourceRow]) -> dict[str, list[SourceRow]]:
    result: dict[str, list[SourceRow]] = defaultdict(list)
    for row in rows:
        result[row.dataset].append(row)
    return result


def save_quality_snapshots(session: Session, run_id: uuid.UUID, *, create_automatic: bool) -> None:
    from app.db.models import Run

    run = session.get(Run, run_id)
    assert run is not None
    payload = calculate_quality(session, run_id)
    automatic = session.scalar(
        select(QualitySnapshot).where(
            QualitySnapshot.run_id == run_id, QualitySnapshot.snapshot_kind == "automatic"
        )
    )
    if create_automatic and automatic is None:
        session.add(
            QualitySnapshot(
                run_id=run_id,
                snapshot_kind="automatic",
                revision=run.revision,
                **payload,
            )
        )
    current = session.scalar(
        select(QualitySnapshot).where(
            QualitySnapshot.run_id == run_id, QualitySnapshot.snapshot_kind == "current"
        )
    )
    if current is None:
        session.add(
            QualitySnapshot(
                run_id=run_id,
                snapshot_kind="current",
                revision=run.revision,
                **payload,
            )
        )
    else:
        current.revision = run.revision
        for field, value in payload.items():
            setattr(current, field, value)
