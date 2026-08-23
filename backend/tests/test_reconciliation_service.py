from sqlmodel import select

from app.domain.comparator import MatchStatus
from app.models import MatchFieldDiff, MatchRecord, Transaction
from app.services.ingestion import ingest_file
from app.services.reconciliation import start_run
from app.services.resolution import accept_no_pair, manual_match

LEDGER = "ledger_2025-07.csv"
LEDGER_CORRECTED = "ledger_2025-07_corrected.csv"
STATEMENT = "statement_2025-07.csv"


def load_both_sides(session, sample, ledger_file=LEDGER):
    ingest_file(session, "LEDGER", ledger_file, sample(ledger_file))
    ingest_file(session, "STATEMENT", STATEMENT, sample(STATEMENT))


def matches_of(session, run, status: MatchStatus) -> list[MatchRecord]:
    return session.exec(
        select(MatchRecord).where(
            MatchRecord.run_id == run.id, MatchRecord.status == status.value
        )
    ).all()


def transaction(session, transaction_id) -> Transaction:
    return session.get(Transaction, transaction_id)


def find(session, source_code, reference) -> Transaction:
    return session.exec(
        select(Transaction).where(
            Transaction.source_code == source_code,
            Transaction.reference == reference,
        )
    ).one()


def test_a_run_over_the_sample_files_produces_the_expected_counts(session, sample):
    load_both_sides(session, sample)

    run = start_run(session)

    assert (run.matched_count, run.diff_count) == (4, 6)
    assert (run.ledger_only_count, run.statement_only_count) == (3, 2)
    assert run.cancelled_excluded == 4  # two on the ledger, two on the statement
    assert run.resolved_excluded == 0


def test_the_differences_a_run_found_are_stored_field_by_field(session, sample):
    load_both_sides(session, sample)
    run = start_run(session)

    ledger_row = find(session, "LEDGER", "T-1011")
    match = session.exec(
        select(MatchRecord).where(
            MatchRecord.run_id == run.id,
            MatchRecord.ledger_transaction_id == ledger_row.id,
        )
    ).one()
    differences = session.exec(
        select(MatchFieldDiff).where(MatchFieldDiff.match_id == match.id)
    ).all()

    assert match.status == MatchStatus.DIFF.value
    assert {d.field for d in differences} == {"price", "amount"}
    assert all(d.within_tolerance is False for d in differences)


def test_drift_inside_tolerance_is_recorded_but_the_pair_still_matches(
    session, sample
):
    load_both_sides(session, sample)
    run = start_run(session)

    ledger_row = find(session, "LEDGER", "T-1002")
    match = session.exec(
        select(MatchRecord).where(
            MatchRecord.run_id == run.id,
            MatchRecord.ledger_transaction_id == ledger_row.id,
        )
    ).one()
    differences = session.exec(
        select(MatchFieldDiff).where(MatchFieldDiff.match_id == match.id)
    ).all()

    assert match.status == MatchStatus.MATCHED.value
    assert [(d.field, d.within_tolerance) for d in differences] == [("amount", True)]


def test_a_lone_row_whose_counterpart_was_cancelled_carries_the_reason(
    session, sample
):
    load_both_sides(session, sample)
    run = start_run(session)

    ledger_row = find(session, "LEDGER", "T-1024")
    match = session.exec(
        select(MatchRecord).where(
            MatchRecord.run_id == run.id,
            MatchRecord.ledger_transaction_id == ledger_row.id,
        )
    ).one()

    assert match.status == MatchStatus.LEDGER_ONLY.value
    assert match.note == "counterpart exists on the statement but is cancelled"


def test_correcting_the_ledger_and_running_again_clears_the_breaks(session, sample):
    load_both_sides(session, sample)
    first = start_run(session)
    assert first.diff_count == 6

    ingest_file(session, "LEDGER", LEDGER_CORRECTED, sample(LEDGER_CORRECTED))
    second = start_run(session)

    assert second.diff_count == 4
    assert second.matched_count == 6
    assert (second.ledger_only_count, second.statement_only_count) == (3, 2)


def test_a_manual_match_removes_both_rows_from_every_later_run(session, sample):
    load_both_sides(session, sample)
    first = start_run(session)
    ledger_only = find(session, "LEDGER", "T-1023")
    statement_only = find(session, "STATEMENT", "S-7001")

    manual_match(session, ledger_only.id, statement_only.id, note="same trade")
    second = start_run(session)

    assert second.resolved_excluded == 2
    assert second.ledger_only_count == first.ledger_only_count - 1
    assert second.statement_only_count == first.statement_only_count - 1
    still_listed = {
        m.ledger_transaction_id for m in matches_of(session, second, MatchStatus.LEDGER_ONLY)
    }
    assert ledger_only.id not in still_listed


def test_accepting_that_a_row_has_no_pair_also_holds_tomorrow(session, sample):
    load_both_sides(session, sample)
    first = start_run(session)
    orphan = find(session, "LEDGER", "T-1016")

    accept_no_pair(session, orphan.id, note="counterparty never booked it")
    second = start_run(session)
    third = start_run(session)

    assert second.ledger_only_count == first.ledger_only_count - 1
    assert third.ledger_only_count == second.ledger_only_count
    assert third.resolved_excluded == 1


def test_a_resolved_row_stays_resolved_even_after_a_new_file_arrives(session, sample):
    load_both_sides(session, sample)
    start_run(session)
    orphan = find(session, "LEDGER", "T-1016")
    accept_no_pair(session, orphan.id)

    ingest_file(session, "LEDGER", LEDGER_CORRECTED, sample(LEDGER_CORRECTED))
    run = start_run(session)

    listed = {
        m.ledger_transaction_id
        for m in matches_of(session, run, MatchStatus.LEDGER_ONLY)
    }
    assert orphan.id not in listed


def test_every_run_re_examines_anything_still_unresolved(session, sample):
    load_both_sides(session, sample)

    first = start_run(session)
    second = start_run(session)

    assert (second.matched_count, second.diff_count) == (
        first.matched_count,
        first.diff_count,
    )
    assert len(matches_of(session, second, MatchStatus.DIFF)) == second.diff_count
