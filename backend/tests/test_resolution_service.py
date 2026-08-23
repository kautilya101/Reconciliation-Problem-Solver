import pytest
from sqlmodel import select

from app.models import Transaction
from app.services.ingestion import ingest_file
from app.services.reconciliation import start_run
from app.services.resolution import (
    ResolutionError,
    accept_no_pair,
    manual_match,
    unresolved_candidates,
)

LEDGER = "ledger_2025-07.csv"
STATEMENT = "statement_2025-07.csv"


@pytest.fixture()
def loaded(session, sample):
    ingest_file(session, "LEDGER", LEDGER, sample(LEDGER))
    ingest_file(session, "STATEMENT", STATEMENT, sample(STATEMENT))
    return session


def find(session, source_code, reference) -> Transaction:
    return session.exec(
        select(Transaction).where(
            Transaction.source_code == source_code,
            Transaction.reference == reference,
        )
    ).one()


def test_two_rows_can_be_paired_by_hand_across_different_references(loaded):
    ledger_row = find(loaded, "LEDGER", "T-1023")
    statement_row = find(loaded, "STATEMENT", "S-7001")

    resolution = manual_match(loaded, ledger_row.id, statement_row.id, note="same trade")

    assert resolution.kind == "MANUAL_MATCH"
    assert resolution.ledger_transaction_id == ledger_row.id
    assert resolution.statement_transaction_id == statement_row.id
    assert resolution.note == "same trade"


def test_a_decision_cannot_be_made_twice_about_the_same_row(loaded):
    ledger_row = find(loaded, "LEDGER", "T-1023")
    statement_row = find(loaded, "STATEMENT", "S-7001")
    manual_match(loaded, ledger_row.id, statement_row.id)

    with pytest.raises(ResolutionError, match="already been resolved"):
        accept_no_pair(loaded, ledger_row.id)


def test_pairing_two_rows_from_the_same_side_is_refused(loaded):
    one = find(loaded, "LEDGER", "T-1023")
    other = find(loaded, "LEDGER", "T-1016")

    with pytest.raises(ResolutionError, match="not a statement row"):
        manual_match(loaded, one.id, other.id)


def test_accepting_no_pair_records_the_side_the_row_came_from(loaded):
    statement_row = find(loaded, "STATEMENT", "C-9001")

    resolution = accept_no_pair(loaded, statement_row.id, note="fee posting, not a trade")

    assert resolution.kind == "NO_PAIR"
    assert resolution.statement_transaction_id == statement_row.id
    assert resolution.ledger_transaction_id is None


def test_a_missing_transaction_is_reported_rather_than_guessed(loaded):
    with pytest.raises(ResolutionError, match="does not exist"):
        accept_no_pair(loaded, 9999)


def test_candidates_come_from_one_side_and_drop_anything_resolved(loaded):
    statement_row = find(loaded, "STATEMENT", "S-7001")
    before = unresolved_candidates(loaded, "STATEMENT")

    accept_no_pair(loaded, statement_row.id)
    after = unresolved_candidates(loaded, "STATEMENT")

    assert all(row.source_code == "STATEMENT" for row in before)
    assert statement_row.id in {row.id for row in before}
    assert statement_row.id not in {row.id for row in after}


def test_candidates_can_be_narrowed_by_reference_or_instrument(loaded):
    by_reference = unresolved_candidates(loaded, "STATEMENT", search="s-7001")
    by_instrument = unresolved_candidates(loaded, "STATEMENT", search="sol")

    assert [row.reference for row in by_reference] == ["S-7001"]
    assert {row.instrument for row in by_instrument} == {"SOL-USD"}


def test_a_cancelled_row_is_never_offered_as_a_counterpart(loaded):
    references = {row.reference for row in unresolved_candidates(loaded, "LEDGER")}

    assert "T-1018" not in references  # cancelled in the ledger
    assert "T-1019" not in references


def test_given_a_run_only_the_rows_it_could_not_match_are_offered(loaded):
    run = start_run(loaded)

    references = [
        row.reference for row in unresolved_candidates(loaded, "STATEMENT", run_id=run.id)
    ]

    assert sorted(references) == ["C-9001", "S-7001"]
