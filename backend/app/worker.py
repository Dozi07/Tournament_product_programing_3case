from __future__ import annotations

import logging
import time
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.config import get_settings
from app.db.models import Run
from app.db.session import SessionLocal
from app.ingest.service import ingest_file
from app.reconciliation.engine import build_reconciliation

logging.basicConfig(
    level=get_settings().log_level,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def claim_next_run() -> uuid.UUID | None:
    with SessionLocal.begin() as session:
        stale_before = datetime.now(UTC) - timedelta(minutes=10)
        for stale in session.scalars(
            select(Run).where(Run.status == "processing", Run.started_at < stale_before)
        ):
            stale.status = "queued"
            stale.stage = "requeued_after_stale_worker"
            stale.started_at = None
        run = session.scalar(
            select(Run)
            .where(Run.status == "queued")
            .order_by(Run.created_at, Run.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if run is None:
            return None
        run.status = "processing"
        run.stage = "import"
        run.started_at = datetime.now(UTC)
        run.error = None
        return run.id


def process_run(run_id: uuid.UUID) -> None:
    started = time.perf_counter()
    try:
        with SessionLocal.begin() as session:
            run = session.scalar(select(Run).where(Run.id == run_id).with_for_update())
            if run is None or run.status != "processing":
                return
            run.stage = "import"
            for source_file in sorted(run.files, key=lambda item: item.dataset):
                ingest_file(session, source_file)
            run.stage = "reconciliation"
            session.flush()
            build_reconciliation(session, run.id)
            run.stage = "publish"
            run.processing_ms = round((time.perf_counter() - started) * 1000)
            run.finished_at = datetime.now(UTC)
            run.status = "completed"
            run.stage = "completed"
        logger.info("run_completed run_id=%s", run_id)
    except Exception as exc:
        request_id = str(uuid.uuid4())
        logger.exception("run_failed run_id=%s request_id=%s", run_id, request_id)
        with SessionLocal.begin() as session:
            run = session.get(Run, run_id)
            if run is not None:
                run.status = "failed"
                run.stage = "failed"
                run.finished_at = datetime.now(UTC)
                run.processing_ms = round((time.perf_counter() - started) * 1000)
                run.error = {
                    "code": getattr(exc, "code", "processing_failed"),
                    "message": getattr(exc, "message", "Не удалось обработать набор файлов"),
                    "details": getattr(exc, "details", {"exception": type(exc).__name__}),
                    "request_id": request_id,
                }


def run_forever() -> None:
    logger.info("worker_started")
    while True:
        run_id = claim_next_run()
        if run_id is None:
            time.sleep(get_settings().worker_poll_seconds)
            continue
        process_run(run_id)


if __name__ == "__main__":
    run_forever()
