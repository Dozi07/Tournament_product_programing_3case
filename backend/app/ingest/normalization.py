from __future__ import annotations

import math
import re
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from openpyxl.utils.datetime import from_excel

from app.config import reconciliation_config, source_config

GLOBAL_ID_RE = re.compile(r"^(?:GID-|gid:)?([0-9a-fA-F]{8})$")
DEAL_NO_RE = re.compile(r"^[dD]-?(\d+)$")


def json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, Decimal):
        return decimal_string(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, float):
        if not math.isfinite(value):
            return str(value)
        return str(value)
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return str(value)


def text(value: Any) -> str | None:
    if value is None:
        return None
    result = str(value).strip()
    return result or None


def normalize_global_id(value: Any) -> tuple[str | None, str]:
    raw = text(value)
    if raw is None:
        return None, "missing"
    match = GLOBAL_ID_RE.fullmatch(raw)
    if not match:
        return None, "invalid"
    return f"GID-{match.group(1).lower()}", "normalized_global_id"


def normalize_deal_no(value: Any) -> tuple[str | None, str | None]:
    raw = text(value)
    if raw is None:
        return None, None
    match = DEAL_NO_RE.fullmatch(raw)
    if match:
        return f"D{match.group(1)}", "normalize_deal_no"
    return raw.upper(), "trim_upper"


def decimal_string(value: Decimal) -> str:
    if value.is_zero():
        return "0"
    result = format(value, "f")
    if "." in result:
        result = result.rstrip("0").rstrip(".")
    return result


def parse_decimal(value: Any) -> Decimal | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, Decimal):
        return value
    raw = str(value).strip().replace(" ", "")
    if "," in raw and "." not in raw:
        raw = raw.replace(",", ".")
    try:
        result = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"Некорректное десятичное значение: {value}") from exc
    if not result.is_finite():
        raise ValueError(f"Неконечное десятичное значение: {value}")
    return result


def parse_date(value: Any) -> date | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float, Decimal)):
        parsed = from_excel(float(value))
        return parsed.date() if isinstance(parsed, datetime) else parsed
    raw = str(value).strip()
    for candidate in (raw, raw[:10]):
        try:
            return date.fromisoformat(candidate)
        except ValueError:
            pass
    for pattern in ("%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, pattern).date()
        except ValueError:
            pass
    raise ValueError(f"Некорректная дата: {value}")


def _issue(code: str, field: str, value: Any, reason: str, severity: str = "warning") -> dict:
    return {
        "code": code,
        "field": field,
        "raw_value": json_safe(value),
        "reason": reason,
        "severity": severity,
    }


def normalize_record(dataset: str, values: dict[str, Any], *, malformed: bool = False) -> tuple[dict, dict]:
    dataset_config = source_config()["datasets"][dataset]
    rules = reconciliation_config()
    decimal_fields = set(dataset_config.get("decimal_fields", []))
    date_fields = set(dataset_config.get("date_fields", []))
    normalized: dict[str, Any] = {}
    applied: dict[str, str] = {}
    issues: list[dict] = []

    if malformed:
        issues.append(_issue("missing_required_value", "_row", values, "column_count_mismatch", "error"))

    for field, value in values.items():
        if field.startswith("_"):
            continue
        if field == "global_id":
            result, rule = normalize_global_id(value)
            normalized[field] = result
            applied[field] = rule
            if rule == "invalid":
                issues.append(_issue("invalid_global_id", field, value, "unsupported_global_id_format"))
            elif rule == "missing" and dataset in {"fo1", "fo2", "bo1", "bo2"}:
                severity = "error" if dataset == "fo1" else "warning"
                issues.append(_issue("missing_required_value", field, value, "global_id_missing", severity))
            continue
        if field == "deal_no":
            normalized[field], rule = normalize_deal_no(value)
            if rule:
                applied[field] = rule
            continue
        if field in decimal_fields:
            try:
                parsed = parse_decimal(value)
                normalized[field] = decimal_string(parsed) if parsed is not None else None
                applied[field] = "decimal_exact"
            except ValueError:
                normalized[field] = None
                issues.append(_issue("missing_required_value", field, value, "invalid_decimal", "error"))
            continue
        if field in date_fields:
            try:
                parsed_date = parse_date(value)
                normalized[field] = parsed_date.isoformat() if parsed_date else None
                applied[field] = "date_iso"
            except ValueError:
                normalized[field] = None
                issues.append(_issue("missing_required_value", field, value, "invalid_date"))
            continue
        normalized[field] = text(value)
        applied[field] = "trim_string"
        if field in {"currency", "deal_type", "leg", "position_type", "cashflow_type"} and normalized[field]:
            normalized[field] = normalized[field].upper()
            applied[field] = "trim_upper"

    local_id_field = dataset_config.get("local_id")
    if local_id_field and not normalized.get(local_id_field):
        issues.append(_issue("missing_required_value", local_id_field, values.get(local_id_field), "local_id_missing", "error"))

    currency = normalized.get("currency")
    if currency and currency not in set(rules["currencies"]):
        issues.append(_issue("missing_required_value", "currency", currency, "unknown_currency"))
    deal_type = normalized.get("deal_type")
    known_types = set(rules["routes"]["bo1"]) | set(rules["routes"]["bo2"])
    if deal_type and deal_type not in known_types:
        issues.append(_issue("missing_required_value", "deal_type", deal_type, "unknown_deal_type"))
    leg = normalized.get("leg")
    if leg and leg not in set(rules["legs"]):
        issues.append(_issue("missing_required_value", "leg", leg, "unknown_leg"))

    return normalized, {"rules": applied, "issues": issues, "normalized_at": datetime.now(UTC).isoformat()}
