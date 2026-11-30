from __future__ import annotations

import csv
import hashlib
import io
import shutil
import uuid
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Header, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1 import schemas
from app.config import get_settings
from app.corrections.service import apply_correction
from app.db.models import (
    Anomaly as AnomalyModel,
)
from app.db.models import (
    Correction,
    Deal,
    DealCheck,
    DealMember,
    QualitySnapshot,
    RecordLink,
    SourceFile,
)
from app.db.models import (
    Run as RunModel,
)
from app.db.models import (
    SourceRow as SourceRowModel,
)
from app.db.session import get_session
from app.domain.errors import DomainError, UnsupportedFormat
from app.ingest.normalization import decimal_string

COMMON_RESPONSES = {
    code: {"model": schemas.ErrorEnvelope} for code in (404, 409, 413, 415, 422)
}
router = APIRouter(prefix="/api/v1", responses=COMMON_RESPONSES)
SessionDep = Annotated[Session, Depends(get_session)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]


def _file_summary(item: SourceFile) -> schemas.FileSummary:
    return schemas.FileSummary(
        id=item.id,
        dataset=item.dataset,
        filename=item.filename,
        rows_read=item.rows_read,
        rows_rejected=item.rows_rejected,
    )


def _run(item: RunModel) -> schemas.Run:
    error = schemas.Error(**item.error) if item.error else None
    return schemas.Run(
        id=item.id,
        status=item.status,
        stage=item.stage,
        created_at=item.created_at,
        finished_at=item.finished_at,
        processing_ms=item.processing_ms,
        rules_version=item.rules_version,
        revision=item.revision,
        files=[_file_summary(file) for file in item.files],
        error=error,
    )


def _amount(value: Any) -> str | None:
    return decimal_string(value) if value is not None else None


def _deal(item: Deal) -> schemas.DealSummary:
    return schemas.DealSummary(
        id=item.id,
        global_id=item.global_id,
        deal_no=item.deal_no,
        product_type=item.product_type,
        currency=item.currency,
        canonical_amount=_amount(item.canonical_amount),
        route_status=item.route_status,
        amount_check_status=item.amount_check_status,
        systems=item.systems,
        open_anomaly_count=item.open_anomaly_count,
    )


def _source_row(item: SourceRowModel, filename: str) -> schemas.SourceRow:
    return schemas.SourceRow(
        id=item.id,
        dataset=item.dataset,
        local_id=item.local_id,
        file_id=item.file_id,
        filename=filename,
        sheet=item.sheet,
        row_number=item.row_number,
        raw=item.raw,
        normalized=item.current,
    )


def _anomaly(item: AnomalyModel) -> schemas.Anomaly:
    return schemas.Anomaly(
        id=item.id,
        code=item.code,
        severity=item.severity,
        status=item.status,
        message=item.message,
        row_ids=[uuid.UUID(row_id) for row_id in item.row_ids],
        deal_id=item.deal_id,
        details=item.details,
    )


def _correction(item: Correction) -> schemas.CorrectionEvent:
    return schemas.CorrectionEvent(
        id=item.id,
        action=item.action,
        reason=item.reason,
        actor=item.actor,
        created_at=item.created_at,
        before=item.before,
        after=item.after,
    )


def _get_run(session: Session, run_id: uuid.UUID, *, completed: bool = False) -> RunModel:
    run = session.get(RunModel, run_id)
    if run is None:
        raise DomainError("not_found", "Запуск не найден", status_code=404)
    if completed and run.status != "completed":
        raise DomainError(
            "run_not_ready",
            "Витрина доступна только после успешного завершения обработки",
            status_code=409,
            details={"status": run.status, "stage": run.stage},
        )
    return run


async def _upload_bytes(upload: UploadFile, max_size: int) -> bytes:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise UnsupportedFormat(upload.filename or "")
    chunks: list[bytes] = []
    size = 0
    while chunk := await upload.read(1024 * 1024):
        size += len(chunk)
        if size > max_size:
            raise DomainError(
                "file_too_large",
                "Размер файла превышает настроенный лимит",
                status_code=413,
                details={"filename": upload.filename, "limit": max_size},
            )
        chunks.append(chunk)
    content = b"".join(chunks)
    if suffix == ".xlsx" and not content.startswith(b"PK"):
        raise UnsupportedFormat(upload.filename or "")
    if suffix == ".csv":
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DomainError(
                "invalid_encoding",
                "CSV должен быть в UTF-8 или UTF-8 BOM",
                status_code=422,
                details={"filename": upload.filename},
            ) from exc
    return content


@router.post(
    "/runs",
    response_model=schemas.Run,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        202: {
            "headers": {
                "Location": {
                    "description": "URL созданного или ранее существовавшего запуска",
                    "schema": {"type": "string"},
                }
            }
        }
    },
)
async def create_run(
    response: Response,
    session: SessionDep,
    fo1: Annotated[UploadFile, File()],
    fo2: Annotated[UploadFile, File()],
    bo1: Annotated[UploadFile, File()],
    bo2: Annotated[UploadFile, File()],
    bo1_portfolio: Annotated[UploadFile | None, File()] = None,
    bo2_cashflows: Annotated[UploadFile | None, File()] = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)] = None,
) -> schemas.Run:
    settings = get_settings()
    uploads = {
        "fo1": fo1,
        "fo2": fo2,
        "bo1": bo1,
        "bo2": bo2,
        "bo1_portfolio": bo1_portfolio,
        "bo2_cashflows": bo2_cashflows,
    }
    contents: dict[str, bytes] = {}
    digests: dict[str, str] = {}
    for dataset, upload in uploads.items():
        if upload is None:
            continue
        contents[dataset] = await _upload_bytes(upload, settings.max_upload_bytes)
        digests[dataset] = hashlib.sha256(contents[dataset]).hexdigest()
    combined = hashlib.sha256(
        "|".join(f"{dataset}:{digests[dataset]}" for dataset in sorted(digests)).encode()
    ).hexdigest()
    if idempotency_key:
        existing = session.scalar(
            select(RunModel).where(RunModel.idempotency_key == idempotency_key)
        )
        if existing:
            if existing.content_hash != combined:
                raise DomainError(
                    "idempotency_conflict",
                    "Idempotency-Key уже использован для другого набора файлов",
                    status_code=409,
                )
            response.headers["Location"] = f"/api/v1/runs/{existing.id}"
            return _run(existing)

    run = RunModel(
        status="queued",
        stage="queued",
        rules_version=settings.rules_version,
        revision=0,
        idempotency_key=idempotency_key,
        content_hash=combined,
    )
    session.add(run)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        if not idempotency_key:
            raise
        existing = session.scalar(
            select(RunModel).where(RunModel.idempotency_key == idempotency_key)
        )
        if existing is None or existing.content_hash != combined:
            raise DomainError(
                "idempotency_conflict",
                "Idempotency-Key уже использован для другого набора файлов",
                status_code=409,
            )
        response.headers["Location"] = f"/api/v1/runs/{existing.id}"
        return _run(existing)
    run_dir = settings.upload_dir / str(run.id)
    try:
        run_dir.mkdir(parents=True, exist_ok=False)
        for dataset, content in contents.items():
            upload = uploads[dataset]
            assert upload is not None
            suffix = Path(upload.filename or "").suffix.lower()
            storage_path = run_dir / f"{dataset}{suffix}"
            storage_path.write_bytes(content)
            session.add(
                SourceFile(
                    run_id=run.id,
                    dataset=dataset,
                    filename=upload.filename or storage_path.name,
                    sha256=digests[dataset],
                    storage_path=str(storage_path),
                )
            )
        session.commit()
    except (OSError, SQLAlchemyError):
        session.rollback()
        shutil.rmtree(run_dir, ignore_errors=True)
        raise
    session.refresh(run)
    response.headers["Location"] = f"/api/v1/runs/{run.id}"
    return _run(run)


@router.get("/runs", response_model=schemas.RunList)
def list_runs(
    session: SessionDep,
    limit: Limit = 50,
    offset: Offset = 0,
    status_filter: Annotated[schemas.RunStatus | None, Query(alias="status")] = None,
) -> schemas.RunList:
    query = select(RunModel)
    count_query = select(func.count(RunModel.id))
    if status_filter:
        query = query.where(RunModel.status == status_filter)
        count_query = count_query.where(RunModel.status == status_filter)
    total = session.scalar(count_query) or 0
    items = list(
        session.scalars(
            query.order_by(RunModel.created_at.desc(), RunModel.id).offset(offset).limit(limit)
        )
    )
    return schemas.RunList(
        items=[_run(item) for item in items], total=total, limit=limit, offset=offset
    )


@router.get("/runs/{run_id}", response_model=schemas.Run)
def get_run(run_id: uuid.UUID, session: SessionDep) -> schemas.Run:
    return _run(_get_run(session, run_id))


@router.get("/runs/{run_id}/deals", response_model=schemas.DealList)
def list_deals(
    run_id: uuid.UUID,
    session: SessionDep,
    limit: Limit = 50,
    offset: Offset = 0,
    q: str | None = None,
    product_type: str | None = None,
    route_status: schemas.RouteStatus | None = None,
    amount_check_status: schemas.CheckStatus | None = None,
) -> schemas.DealList:
    run = _get_run(session, run_id, completed=True)
    filters = [Deal.run_id == run_id]
    if q:
        filters.append(or_(Deal.global_id.ilike(f"%{q}%"), Deal.deal_no.ilike(f"%{q}%")))
    if product_type:
        filters.append(Deal.product_type == product_type)
    if route_status:
        filters.append(Deal.route_status == route_status)
    if amount_check_status:
        filters.append(Deal.amount_check_status == amount_check_status)
    total = session.scalar(select(func.count(Deal.id)).where(*filters)) or 0
    items = list(
        session.scalars(
            select(Deal)
            .where(*filters)
            .order_by(Deal.global_id, Deal.id)
            .offset(offset)
            .limit(limit)
        )
    )
    return schemas.DealList(
        items=[_deal(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        revision=run.revision,
    )


def _lineage_rows(
    session: Session,
    run_id: uuid.UUID,
    deal_id: uuid.UUID,
    *,
    dataset: str | None = None,
) -> list[schemas.LineageRow]:
    query = (
        select(DealMember, SourceRowModel, SourceFile)
        .join(SourceRowModel, SourceRowModel.id == DealMember.source_row_id)
        .join(SourceFile, SourceFile.id == SourceRowModel.file_id)
        .where(
            DealMember.run_id == run_id,
            DealMember.deal_id == deal_id,
            DealMember.active.is_(True),
        )
    )
    if dataset:
        query = query.where(SourceRowModel.dataset == dataset)
    result: list[schemas.LineageRow] = []
    for member, row, source_file in session.execute(
        query.order_by(SourceRowModel.dataset, SourceRowModel.row_number, SourceRowModel.id)
    ):
        link = session.scalar(
            select(RecordLink).where(
                RecordLink.child_row_id == row.id,
                RecordLink.active.is_(True),
                RecordLink.status == "confirmed",
            )
        )
        result.append(
            schemas.LineageRow(
                row=_source_row(row, source_file.filename),
                parent_row_id=link.parent_row_id if link else None,
                rule_code=link.rule_code if link else member.rule_code,
                decision=link.decision if link else member.decision,
            )
        )
    return result


@router.get("/runs/{run_id}/deals/{deal_id}", response_model=schemas.DealDetail)
def get_deal(run_id: uuid.UUID, deal_id: uuid.UUID, session: SessionDep) -> schemas.DealDetail:
    _get_run(session, run_id, completed=True)
    deal = session.scalar(select(Deal).where(Deal.id == deal_id, Deal.run_id == run_id))
    if deal is None:
        raise DomainError("not_found", "Сделка не найдена", status_code=404)
    members = [
        item
        for item in _lineage_rows(session, run_id, deal_id)
        if item.row.dataset in {"fo1", "fo2", "bo1", "bo2"}
    ]
    checks = [
        schemas.Check(
            rule_code=item.rule_code,
            status=item.status,
            delta=_amount(item.delta),
            tolerance=_amount(item.tolerance),
            currency=item.currency,
        )
        for item in session.scalars(
            select(DealCheck)
            .where(DealCheck.deal_id == deal_id)
            .order_by(DealCheck.rule_code, DealCheck.id)
        )
    ]
    anomaly_ids = list(
        session.scalars(
            select(AnomalyModel.id)
            .where(AnomalyModel.deal_id == deal_id, AnomalyModel.status == "open")
            .order_by(AnomalyModel.id)
        )
    )
    summary = _deal(deal).model_dump()
    return schemas.DealDetail(
        **summary,
        attributes=deal.attributes,
        members=members,
        checks=checks,
        anomaly_ids=anomaly_ids,
    )


@router.get("/runs/{run_id}/deals/{deal_id}/lineage", response_model=schemas.LineageList)
def get_lineage(
    run_id: uuid.UUID,
    deal_id: uuid.UUID,
    session: SessionDep,
    limit: Limit = 50,
    offset: Offset = 0,
    dataset: str | None = None,
) -> schemas.LineageList:
    run = _get_run(session, run_id, completed=True)
    if session.scalar(select(Deal.id).where(Deal.id == deal_id, Deal.run_id == run_id)) is None:
        raise DomainError("not_found", "Сделка не найдена", status_code=404)
    all_items = _lineage_rows(session, run_id, deal_id, dataset=dataset)
    return schemas.LineageList(
        items=all_items[offset : offset + limit],
        total=len(all_items),
        limit=limit,
        offset=offset,
        revision=run.revision,
    )


@router.get("/runs/{run_id}/rows/{row_id}", response_model=schemas.SourceRow)
def get_source_row(
    run_id: uuid.UUID, row_id: uuid.UUID, session: SessionDep
) -> schemas.SourceRow:
    _get_run(session, run_id, completed=True)
    result = session.execute(
        select(SourceRowModel, SourceFile)
        .join(SourceFile, SourceFile.id == SourceRowModel.file_id)
        .where(SourceRowModel.id == row_id, SourceRowModel.run_id == run_id)
    ).one_or_none()
    if result is None:
        raise DomainError("not_found", "Исходная строка не найдена", status_code=404)
    return _source_row(result[0], result[1].filename)


@router.get("/runs/{run_id}/anomalies", response_model=schemas.AnomalyList)
def list_anomalies(
    run_id: uuid.UUID,
    session: SessionDep,
    limit: Limit = 50,
    offset: Offset = 0,
    status_filter: Annotated[Literal["open", "resolved"] | None, Query(alias="status")] = None,
    code: str | None = None,
    severity: Literal["warning", "error"] | None = None,
    source: schemas.Dataset | None = None,
) -> schemas.AnomalyList:
    run = _get_run(session, run_id, completed=True)
    query = select(AnomalyModel).where(AnomalyModel.run_id == run_id)
    if status_filter:
        query = query.where(AnomalyModel.status == status_filter)
    if code:
        query = query.where(AnomalyModel.code == code)
    if severity:
        query = query.where(AnomalyModel.severity == severity)
    items = list(session.scalars(query.order_by(AnomalyModel.code, AnomalyModel.id)))
    if source:
        source_ids = {
            str(item)
            for item in session.scalars(
                select(SourceRowModel.id).where(
                    SourceRowModel.run_id == run_id, SourceRowModel.dataset == source
                )
            )
        }
        items = [item for item in items if source_ids.intersection(item.row_ids)]
    return schemas.AnomalyList(
        items=[_anomaly(item) for item in items[offset : offset + limit]],
        total=len(items),
        limit=limit,
        offset=offset,
        revision=run.revision,
    )


@router.get("/runs/{run_id}/anomalies/{anomaly_id}", response_model=schemas.AnomalyDetail)
def get_anomaly(
    run_id: uuid.UUID, anomaly_id: uuid.UUID, session: SessionDep
) -> schemas.AnomalyDetail:
    _get_run(session, run_id, completed=True)
    item = session.scalar(
        select(AnomalyModel).where(
            AnomalyModel.id == anomaly_id, AnomalyModel.run_id == run_id
        )
    )
    if item is None:
        raise DomainError("not_found", "Аномалия не найдена", status_code=404)
    candidates = [schemas.Candidate(**candidate) for candidate in item.details.get("candidates", [])]
    history = [
        _correction(correction)
        for correction in session.scalars(
            select(Correction)
            .where(Correction.anomaly_id == item.id)
            .order_by(Correction.created_at, Correction.id)
        )
    ]
    return schemas.AnomalyDetail(**_anomaly(item).model_dump(), candidates=candidates, history=history)


@router.post(
    "/runs/{run_id}/anomalies/{anomaly_id}/corrections",
    response_model=schemas.CorrectionResult,
    status_code=status.HTTP_201_CREATED,
)
def correct_anomaly(
    run_id: uuid.UUID,
    anomaly_id: uuid.UUID,
    command: schemas.CorrectionCommand,
    session: SessionDep,
) -> schemas.CorrectionResult:
    correction, anomaly, affected = apply_correction(
        session,
        run_id=run_id,
        anomaly_id=anomaly_id,
        command=command.model_dump(),
    )
    session.commit()
    run = session.get(RunModel, run_id)
    assert run is not None
    return schemas.CorrectionResult(
        correction=_correction(correction),
        anomaly=_anomaly(anomaly),
        affected_deal_ids=affected,
        revision=run.revision,
    )


@router.get("/runs/{run_id}/report", response_model=schemas.QualityReport)
def get_report(run_id: uuid.UUID, session: SessionDep) -> schemas.QualityReport:
    run = _get_run(session, run_id, completed=True)
    snapshots = {
        item.snapshot_kind: item
        for item in session.scalars(
            select(QualitySnapshot).where(QualitySnapshot.run_id == run_id)
        )
    }
    if "automatic" not in snapshots or "current" not in snapshots:
        raise DomainError("report_not_ready", "Отчёт ещё не опубликован", status_code=409)
    current = snapshots["current"]
    return schemas.QualityReport(
        run_id=run.id,
        revision=run.revision,
        rules_version=run.rules_version,
        processing_ms=run.processing_ms or 0,
        input_rows_by_dataset=current.input_rows_by_dataset,
        automatic=snapshots["automatic"].metrics,
        current=current.metrics,
        open_anomalies_by_code=current.open_anomalies_by_code,
        missing_fields_by_dataset=current.missing_fields_by_dataset,
        amount_checks_by_status=current.amount_checks_by_status,
    )


@router.get(
    "/runs/{run_id}/exports/matrix.csv",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {"text/csv": {"schema": {"type": "string"}}},
            "description": "Актуальная матрица сделок в UTF-8 CSV",
        }
    },
)
def export_matrix(run_id: uuid.UUID, session: SessionDep) -> StreamingResponse:
    _get_run(session, run_id, completed=True)
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "global_id",
            "deal_no",
            "product_type",
            "currency",
            "canonical_amount",
            "route_status",
            "amount_check_status",
            "fo1_status",
            "fo2_status",
            "bo1_status",
            "bo2_status",
            "open_anomaly_count",
        ]
    )
    for deal in session.scalars(
        select(Deal).where(Deal.run_id == run_id).order_by(Deal.global_id, Deal.id)
    ):
        writer.writerow(
            [
                deal.global_id,
                deal.deal_no,
                deal.product_type,
                deal.currency,
                _amount(deal.canonical_amount),
                deal.route_status,
                deal.amount_check_status,
                deal.systems["fo1"]["status"],
                deal.systems["fo2"]["status"],
                deal.systems["bo1"]["status"],
                deal.systems["bo2"]["status"],
                deal.open_anomaly_count,
            ]
        )
    content = buffer.getvalue().encode("utf-8")
    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="matrix-{run_id}.csv"'},
    )


@router.get("/health", response_model=schemas.Health)
def api_health(session: SessionDep, response: Response) -> schemas.Health:
    try:
        session.execute(text("SELECT 1"))
        return schemas.Health(status="ok", database="available")
    except SQLAlchemyError:
        response.status_code = 503
        return schemas.Health(status="error", database="unavailable")
