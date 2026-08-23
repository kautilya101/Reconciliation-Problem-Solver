"""One pass over the endpoints the screen actually calls."""

import pytest
from fastapi.testclient import TestClient

from app import db
from app.db import get_session
from app.main import app

LEDGER = "ledger_2025-07.csv"
LEDGER_CORRECTED = "ledger_2025-07_corrected.csv"
STATEMENT = "statement_2025-07.csv"


@pytest.fixture()
def client(engine, session, monkeypatch):
    # Startup calls init_db; point it at the test database, not a real file.
    monkeypatch.setattr(db, "engine", engine)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def upload(client, sample, source_code, name):
    return client.post(
        "/api/files",
        data={"source_code": source_code},
        files={"file": (name, sample(name), "text/csv")},
    )


@pytest.fixture()
def loaded(client, sample):
    upload(client, sample, "LEDGER", LEDGER)
    upload(client, sample, "STATEMENT", STATEMENT)
    return client


def test_the_registered_adapters_are_offered_as_sources(client):
    codes = [source["code"] for source in client.get("/api/sources").json()]

    assert codes == ["LEDGER", "STATEMENT"]


def test_uploading_reports_what_it_did_and_a_resend_reports_that_it_did_nothing(
    client, sample
):
    first = upload(client, sample, "LEDGER", LEDGER).json()
    second = upload(client, sample, "LEDGER", LEDGER).json()

    assert first["duplicate"] is False and first["created"] == 15
    assert second["duplicate"] is True
    assert "Nothing changed" in second["message"]


def test_a_file_that_does_not_match_its_source_is_a_422_with_the_reason(
    client, sample
):
    response = upload(client, sample, "LEDGER", STATEMENT)

    assert response.status_code == 422
    assert "missing column" in response.json()["detail"]


def test_a_run_returns_its_summary_and_appears_in_the_list(loaded):
    run = loaded.post("/api/runs").json()

    assert run["diff_count"] == 6
    assert [r["id"] for r in loaded.get("/api/runs").json()] == [run["id"]]


def test_results_can_be_filtered_to_one_status(loaded):
    run_id = loaded.post("/api/runs").json()["id"]

    diffs = loaded.get(f"/api/runs/{run_id}/matches", params={"status": "DIFF"}).json()

    assert len(diffs) == 6
    assert {match["status"] for match in diffs} == {"DIFF"}
    assert all(match["differences"] for match in diffs)


def test_a_diff_carries_both_sides_and_the_size_of_the_gap(loaded):
    run_id = loaded.post("/api/runs").json()["id"]
    diffs = loaded.get(f"/api/runs/{run_id}/matches", params={"status": "DIFF"}).json()

    match = next(d for d in diffs if d["ledger"]["reference"] == "T-1011")
    detail = loaded.get(f"/api/matches/{match['id']}").json()
    by_field = {d["field"]: d for d in detail["differences"]}

    assert detail["ledger"]["amount"] == "34000.00"
    assert detail["statement"]["amount"] == "34170.00"
    assert by_field["amount"]["delta"] == "+170"
    assert by_field["amount"]["within_tolerance"] is False


def test_history_shows_what_a_corrected_row_used_to_say(loaded, sample):
    upload(loaded, sample, "LEDGER", LEDGER_CORRECTED)
    run_id = loaded.post("/api/runs").json()["id"]
    matches = loaded.get(f"/api/runs/{run_id}/matches").json()
    corrected = next(m for m in matches if m["ledger"]["reference"] == "T-1011")

    history = loaded.get(
        f"/api/transactions/{corrected['ledger']['id']}/history"
    ).json()

    assert history["transaction"]["amount"] == "34170.00"
    assert [v["version"] for v in history["versions"]] == [2, 1]
    assert history["versions"][1]["amount"] == "34000.00"
    assert sorted(history["versions"][0]["changed_fields"]) == ["amount", "price"]


def test_an_unmatched_row_can_be_paired_by_hand_and_stays_paired(loaded):
    run_id = loaded.post("/api/runs").json()["id"]
    ledger_only = loaded.get(
        f"/api/runs/{run_id}/matches", params={"status": "LEDGER_ONLY"}
    ).json()
    orphan = next(m for m in ledger_only if m["ledger"]["reference"] == "T-1023")
    candidates = loaded.get(
        "/api/transactions/candidates",
        params={"source_code": "STATEMENT", "search": "S-7001"},
    ).json()

    created = loaded.post(
        "/api/resolutions/manual-match",
        json={
            "ledger_transaction_id": orphan["ledger"]["id"],
            "statement_transaction_id": candidates[0]["id"],
            "note": "same trade, different reference",
        },
    )
    next_run = loaded.post("/api/runs").json()

    assert created.status_code == 200
    assert created.json()["statement"]["reference"] == "S-7001"
    assert next_run["resolved_excluded"] == 2
    assert next_run["ledger_only_count"] == 2
    assert len(loaded.get("/api/resolutions").json()) == 1


def test_resolving_the_same_row_twice_is_refused_with_a_conflict(loaded):
    loaded.post("/api/runs")
    candidates = loaded.get(
        "/api/transactions/candidates",
        params={"source_code": "LEDGER", "search": "T-1016"},
    ).json()

    first = loaded.post(
        "/api/resolutions/no-pair", json={"transaction_id": candidates[0]["id"]}
    )
    second = loaded.post(
        "/api/resolutions/no-pair", json={"transaction_id": candidates[0]["id"]}
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert "permanent" in second.json()["detail"]


def test_asking_for_a_run_that_does_not_exist_is_a_404(client):
    assert client.get("/api/runs/404").status_code == 404
