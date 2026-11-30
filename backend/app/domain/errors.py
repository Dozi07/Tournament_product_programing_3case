from __future__ import annotations

from typing import Any


class DomainError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 422,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class SchemaMismatch(DomainError):
    def __init__(self, dataset: str, missing: list[str], available: list[str]) -> None:
        super().__init__(
            "schema_mismatch",
            f"Файл {dataset} не содержит обязательные столбцы",
            details={"dataset": dataset, "missing": missing, "available": available},
        )


class UnsupportedFormat(DomainError):
    def __init__(self, filename: str) -> None:
        super().__init__(
            "unsupported_format",
            "Поддерживаются только CSV и XLSX",
            status_code=415,
            details={"filename": filename},
        )
