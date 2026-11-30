from __future__ import annotations

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.domain.errors import SchemaMismatch, UnsupportedFormat


@dataclass(frozen=True)
class ParsedRow:
    row_number: int
    values: dict[str, Any]
    malformed: bool = False


@dataclass(frozen=True)
class ParsedTable:
    sheet: str | None
    headers: list[str]
    rows: list[ParsedRow]


def _clean_headers(values: tuple[Any, ...] | list[Any]) -> list[str]:
    return [str(value).strip() if value is not None else "" for value in values]


def _validate_headers(dataset: str, headers: list[str], expected: list[str]) -> None:
    missing = sorted(set(expected) - set(headers))
    if missing:
        raise SchemaMismatch(dataset, missing, headers)
    duplicates = sorted({header for header in headers if header and headers.count(header) > 1})
    if duplicates:
        raise SchemaMismatch(dataset, [f"duplicate:{item}" for item in duplicates], headers)


def _read_csv(path: Path, dataset: str, expected: list[str]) -> ParsedTable:
    rows: list[ParsedRow] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, delimiter=",", quotechar='"')
        try:
            headers = _clean_headers(next(reader))
        except StopIteration:
            raise SchemaMismatch(dataset, expected, []) from None
        _validate_headers(dataset, headers, expected)
        for row_number, values in enumerate(reader, start=2):
            if not any(str(value).strip() for value in values if value is not None):
                continue
            malformed = len(values) != len(headers)
            padded = list(values[: len(headers)]) + [None] * max(0, len(headers) - len(values))
            record = dict(zip(headers, padded, strict=True))
            if len(values) > len(headers):
                record["_extra"] = values[len(headers) :]
            rows.append(ParsedRow(row_number=row_number, values=record, malformed=malformed))
    return ParsedTable(sheet=None, headers=headers, rows=rows)


def _candidate_sheets(path: Path) -> Iterator[tuple[str, list[str], list[tuple[Any, ...]]]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        for worksheet in workbook.worksheets:
            values = worksheet.iter_rows(values_only=True)
            try:
                first = next(values)
            except StopIteration:
                continue
            headers = _clean_headers(first)
            yield worksheet.title, headers, list(values)
    finally:
        workbook.close()


def _read_xlsx(path: Path, dataset: str, expected: list[str]) -> ParsedTable:
    available: list[str] = []
    for sheet, headers, values in _candidate_sheets(path):
        available.extend(header for header in headers if header)
        if not set(expected).issubset(set(headers)):
            continue
        _validate_headers(dataset, headers, expected)
        rows: list[ParsedRow] = []
        for row_number, row in enumerate(values, start=2):
            if not any(value is not None and str(value).strip() for value in row):
                continue
            malformed = len(row) > len(headers) and any(row[len(headers) :])
            values_list = list(row[: len(headers)]) + [None] * max(0, len(headers) - len(row))
            rows.append(
                ParsedRow(
                    row_number=row_number,
                    values=dict(zip(headers, values_list, strict=True)),
                    malformed=malformed,
                )
            )
        return ParsedTable(sheet=sheet, headers=headers, rows=rows)
    raise SchemaMismatch(dataset, expected, sorted(set(available)))


def read_table(path: Path, dataset: str, expected: list[str]) -> ParsedTable:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _read_csv(path, dataset, expected)
    if suffix == ".xlsx":
        return _read_xlsx(path, dataset, expected)
    raise UnsupportedFormat(path.name)
