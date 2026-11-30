from __future__ import annotations

import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models import Anomaly, QualitySnapshot, SourceRow
from app.db.session import SessionLocal
from app.main import app
from app.worker import claim_next_run, process_run

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures"


def upload(
    client: TestClient, *, key: str = "test-key", overrides: dict[str, bytes] | None = None
):
    overrides = overrides or {}
    files = {}
    for dataset, filename in {
        "fo1": "FO1.csv",
        "fo2": "FO2.csv",
        "bo1": "BO1.csv",
        "bo2": "BO2.csv",
        "bo1_portfolio": "BO1_portfolio.csv",
        "bo2_cashflows": "BO2_cashflows.csv",
    }.items():
        files[dataset] = (
            filename,
            overrides.get(dataset, (FIXTURES / filename).read_bytes()),
            "text/csv",
        )
    return client.post("/api/v1/runs", files=files, headers={"Idempotency-Key": key})


def complete_run(client: TestClient) -> str:
    response = upload(client)
    assert response.status_code == 202, response.text
    run_id = response.json()["id"]
    claimed = claim_next_run()
    assert str(claimed) == run_id
    process_run(claimed)
    return run_id


def test_end_to_end_import_reconciliation_lineage_report_and_export():
    client = TestClient(app)
    run_id = complete_run(client)

    status = client.get(f"/api/v1/runs/{run_id}")
    assert status.status_code == 200
    assert status.json()["status"] == "completed"

    deals = client.get(f"/api/v1/runs/{run_id}/deals", params={"limit": 2})
    assert deals.status_code == 200
    assert deals.json()["total"] == 5
    assert len(deals.json()["items"]) == 2

    exact = client.get(f"/api/v1/runs/{run_id}/deals", params={"q": "11111111"}).json()["items"][0]
    assert exact["canonical_amount"] == "100"
    assert exact["systems"]["bo1"]["amount"] == "100"
    assert exact["route_status"] == "complete"
    assert exact["amount_check_status"] == "pass"

    lineage = client.get(
        f"/api/v1/runs/{run_id}/deals/{exact['id']}/lineage", params={"limit": 50}
    ).json()
    assert lineage["total"] == 5
    assert sum(item["row"]["dataset"] == "bo1_portfolio" for item in lineage["items"]) == 2

    report = client.get(f"/api/v1/runs/{run_id}/report").json()
    assert report["current"]["raw_split_deals"] == 2
    assert report["current"]["consolidated_split_deals"] == 2
    assert report["amount_checks_by_status"]["fail"] == 1

    exported = client.get(f"/api/v1/runs/{run_id}/exports/matrix.csv")
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    assert "GID-11111111" in exported.text


def test_rounding_failure_missing_route_and_zero_amount():
    client = TestClient(app)
    run_id = complete_run(client)
    items = client.get(f"/api/v1/runs/{run_id}/deals", params={"limit": 50}).json()["items"]
    by_gid = {item["global_id"]: item for item in items}
    assert by_gid["GID-22222222"]["amount_check_status"] == "pass"
    assert by_gid["GID-33333333"]["amount_check_status"] == "fail"
    assert by_gid["GID-44444444"]["canonical_amount"] == "0"
    assert by_gid["GID-44444444"]["amount_check_status"] == "pass"
    assert by_gid["GID-55555555"]["route_status"] == "incomplete"
    assert by_gid["GID-55555555"]["amount_check_status"] == "not_checkable"


def test_idempotency_and_conflict():
    client = TestClient(app)
    first = upload(client, key="same-key")
    second = upload(client, key="same-key")
    assert first.status_code == second.status_code == 202
    assert first.json()["id"] == second.json()["id"]

    changed = (FIXTURES / "FO1.csv").read_bytes() + b"\n"
    files = {
        "fo1": ("FO1.csv", changed, "text/csv"),
        "fo2": ("FO2.csv", (FIXTURES / "FO2.csv").read_bytes(), "text/csv"),
        "bo1": ("BO1.csv", (FIXTURES / "BO1.csv").read_bytes(), "text/csv"),
        "bo2": ("BO2.csv", (FIXTURES / "BO2.csv").read_bytes(), "text/csv"),
    }
    conflict = client.post("/api/v1/runs", files=files, headers={"Idempotency-Key": "same-key"})
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "idempotency_conflict"


def test_manual_parent_correction_updates_current_not_automatic_snapshot():
    client = TestClient(app)
    run_id = complete_run(client)
    run_uuid = uuid.UUID(run_id)
    with SessionLocal() as session:
        anomaly = session.scalar(
            select(Anomaly).where(
                Anomaly.run_id == run_uuid,
                Anomaly.code == "missing_reference",
                Anomaly.status == "open",
            )
        )
        assert anomaly is not None
        source = session.get(SourceRow, uuid.UUID(anomaly.row_ids[0]))
        component = session.scalar(
            select(SourceRow).where(
                SourceRow.run_id == run_uuid, SourceRow.local_id == "f2_missing_bo"
            )
        )
        assert source is not None
        assert component is not None
        before = session.scalar(
            select(QualitySnapshot).where(
                QualitySnapshot.run_id == run_uuid,
                QualitySnapshot.snapshot_kind == "automatic",
            )
        ).metrics

    correction = client.post(
        f"/api/v1/runs/{run_id}/anomalies/{anomaly.id}/corrections",
        json={
            "action": "set_parent",
            "source_row_id": str(source.id),
            "parent_row_id": str(component.id),
            "expected_revision": 0,
            "reason": "Контрольная ручная привязка",
        },
    )
    assert correction.status_code == 201, correction.text
    assert correction.json()["revision"] == 1
    report = client.get(f"/api/v1/runs/{run_id}/report").json()
    assert report["automatic"] == before
    assert report["current"]["route_complete_deals"]["numerator"] == 5
    stale = client.post(
        f"/api/v1/runs/{run_id}/anomalies/{anomaly.id}/corrections",
        json={
            "action": "set_parent",
            "source_row_id": str(source.id),
            "parent_row_id": str(component.id),
            "expected_revision": 0,
            "reason": "Повтор со старой версией",
        },
    )
    assert stale.status_code == 409


def test_deals_are_unavailable_before_completion():
    client = TestClient(app)
    response = upload(client)
    run_id = response.json()["id"]
    blocked = client.get(f"/api/v1/runs/{run_id}/deals")
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "run_not_ready"


def test_duplicate_id_and_conflicting_global_id_are_not_silenced():
    client = TestClient(app)
    original = (FIXTURES / "FO2.csv").read_text(encoding="utf-8")
    lines = original.strip().splitlines()
    conflicting = lines[-1].replace("gid:55555555", "gid:11111111")
    modified = "\n".join(lines[:-1] + [conflicting, lines[1]]) + "\n"
    response = upload(client, key="bad-identifiers", overrides={"fo2": modified.encode()})
    run_id = response.json()["id"]
    claimed = claim_next_run()
    process_run(claimed)
    anomalies = client.get(
        f"/api/v1/runs/{run_id}/anomalies", params={"limit": 200}
    ).json()["items"]
    codes = {item["code"] for item in anomalies}
    assert "duplicate_local_id" in codes
    assert "conflicting_global_id" in codes


def test_incompatible_required_schema_fails_without_publishing_matrix():
    client = TestClient(app)
    response = upload(client, key="bad-schema", overrides={"fo1": b"a,b\n1,2\n"})
    run_id = response.json()["id"]
    claimed = claim_next_run()
    process_run(claimed)
    run = client.get(f"/api/v1/runs/{run_id}").json()
    assert run["status"] == "failed"
    assert run["error"]["code"] == "schema_mismatch"
    assert client.get(f"/api/v1/runs/{run_id}/deals").status_code == 409


def test_fo1_back_reference_is_verification_only():
    client = TestClient(app)
    original = (FIXTURES / "FO1.csv").read_text(encoding="utf-8")
    modified = original.replace("f1_exact,GID-11111111,f2_exact", "f1_exact,GID-11111111,f2_unknown")
    response = upload(client, key="bad-back-reference", overrides={"fo1": modified.encode()})
    run_id = response.json()["id"]
    process_run(claim_next_run())
    deals = client.get(f"/api/v1/runs/{run_id}/deals", params={"q": "11111111"}).json()
    assert deals["items"][0]["route_status"] == "complete"
    anomalies = client.get(
        f"/api/v1/runs/{run_id}/anomalies",
        params={"code": "missing_reference", "limit": 50},
    ).json()["items"]
    assert any(item["details"].get("verification_only") for item in anomalies)


def test_edit_fields_recalculates_checks_and_keeps_history():
    client = TestClient(app)
    run_id = complete_run(client)
    anomalies = client.get(
        f"/api/v1/runs/{run_id}/anomalies",
        params={"code": "amount_mismatch", "limit": 50},
    ).json()["items"]
    assert len(anomalies) == 1
    anomaly = anomalies[0]
    result = client.post(
        f"/api/v1/runs/{run_id}/anomalies/{anomaly['id']}/corrections",
        json={
            "action": "edit_fields",
            "source_row_id": anomaly["row_ids"][0],
            "fields": {"amount": "100.02"},
            "expected_revision": 0,
            "reason": "Контрольное исправление суммы FO1",
        },
    )
    assert result.status_code == 201, result.text
    detail = client.get(
        f"/api/v1/runs/{run_id}/anomalies/{anomaly['id']}"
    ).json()
    assert detail["status"] == "resolved"
    assert len(detail["history"]) == 1
    report = client.get(f"/api/v1/runs/{run_id}/report").json()
    assert report["automatic"]["open_anomalies"] > report["current"]["open_anomalies"]
    assert report["amount_checks_by_status"].get("fail", 0) == 0


def test_reject_candidate_keeps_anomaly_open():
    client = TestClient(app)
    run_id = complete_run(client)
    anomalies = client.get(
        f"/api/v1/runs/{run_id}/anomalies",
        params={"code": "missing_reference", "limit": 50},
    ).json()["items"]
    anomaly_id = anomalies[0]["id"]
    detail = client.get(f"/api/v1/runs/{run_id}/anomalies/{anomaly_id}").json()
    assert detail["candidates"]
    candidate_id = detail["candidates"][0]["row_id"]
    result = client.post(
        f"/api/v1/runs/{run_id}/anomalies/{anomaly_id}/corrections",
        json={
            "action": "reject_candidate",
            "source_row_id": detail["row_ids"][0],
            "candidate_row_id": candidate_id,
            "expected_revision": 0,
            "reason": "Кандидат проверен и отклонён",
        },
    )
    assert result.status_code == 201, result.text
    assert result.json()["anomaly"]["status"] == "open"
    updated = client.get(f"/api/v1/runs/{run_id}/anomalies/{anomaly_id}").json()
    assert candidate_id not in {item["row_id"] for item in updated["candidates"]}
    assert len(updated["history"]) == 1
