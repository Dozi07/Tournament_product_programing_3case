from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

FILENAMES = {
    "fo1": "FO1",
    "fo2": "FO2",
    "bo1": "BO1",
    "bo2": "BO2",
    "bo1_portfolio": "BO1_portfolio",
    "bo2_cashflows": "BO2_cashflows",
}


def find_source(directory: Path, stem: str) -> Path:
    for suffix in (".xlsx", ".csv"):
        candidate = directory / f"{stem}{suffix}"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Не найден {stem}.xlsx или {stem}.csv в {directory}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Проверка полного набора без публикации файлов")
    parser.add_argument("input_dir", type=Path)
    args = parser.parse_args()

    handle, database_path = tempfile.mkstemp(prefix="reconciliation-", suffix=".db")
    os.close(handle)
    os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{database_path}"

    from sqlalchemy import select

    from app.db import models  # noqa: F401
    from app.db.base import Base
    from app.db.models import QualitySnapshot, Run, SourceFile
    from app.db.session import SessionLocal, engine
    from app.worker import process_run

    Base.metadata.create_all(engine)
    paths = {dataset: find_source(args.input_dir, stem) for dataset, stem in FILENAMES.items()}
    with SessionLocal.begin() as session:
        run = Run(
            status="processing",
            stage="import",
            rules_version="1.0.0",
            content_hash="local-acceptance",
        )
        session.add(run)
        session.flush()
        run_id = run.id
        for dataset, path in paths.items():
            session.add(
                SourceFile(
                    run_id=run.id,
                    dataset=dataset,
                    filename=path.name,
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    storage_path=str(path),
                )
            )
    process_run(run_id)
    with SessionLocal() as session:
        run = session.get(Run, run_id)
        current = session.scalar(
            select(QualitySnapshot).where(
                QualitySnapshot.run_id == run_id,
                QualitySnapshot.snapshot_kind == "current",
            )
        )
        payload = {
            "run_id": str(run_id),
            "status": run.status,
            "processing_ms": run.processing_ms,
            "error": run.error,
            "metrics": current.metrics if current else None,
            "input_rows_by_dataset": current.input_rows_by_dataset if current else None,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    engine.dispose()
    Path(database_path).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
