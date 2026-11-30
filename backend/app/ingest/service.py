from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.config import source_config
from app.db.models import SourceFile, SourceRow
from app.ingest.formats import read_table
from app.ingest.normalization import json_safe, normalize_record


def ingest_file(session: Session, source_file: SourceFile) -> list[SourceRow]:
    dataset_config = source_config()["datasets"][source_file.dataset]
    table = read_table(
        Path(source_file.storage_path),
        source_file.dataset,
        dataset_config["required_columns"],
    )
    source_file.sheet = table.sheet
    source_file.rows_read = len(table.rows)
    source_file.rows_rejected = sum(row.malformed for row in table.rows)
    local_id_field = dataset_config.get("local_id")
    created: list[SourceRow] = []
    for parsed in table.rows:
        normalized, provenance = normalize_record(
            source_file.dataset, parsed.values, malformed=parsed.malformed
        )
        row = SourceRow(
            run_id=source_file.run_id,
            file_id=source_file.id,
            dataset=source_file.dataset,
            sheet=table.sheet,
            row_number=parsed.row_number,
            local_id=normalized.get(local_id_field) if local_id_field else None,
            global_id=normalized.get("global_id"),
            raw=json_safe(parsed.values),
            normalized=normalized,
            normalization=provenance,
            corrected={},
        )
        session.add(row)
        created.append(row)
    session.flush()
    return created
