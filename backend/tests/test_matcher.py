from app.domain.comparator import MatchStatus
from app.domain.matcher import reconcile
from app.domain.transactions import Side, TxStatus
from tests.factories import seconds_later, tx


def statement(**kwargs):
    return tx(source="STATEMENT", **kwargs)


def test_rows_are_paired_by_their_shared_reference():
    outcome = reconcile(
        [tx(reference="T-1"), tx(reference="T-2", instrument="ETH-USD")],
        [statement(reference="T-2", instrument="ETH-USD"), statement(reference="T-1")],
    )

    assert outcome.counts()[MatchStatus.MATCHED.value] == 2
    assert all(p.ledger.reference == p.statement.reference for p in outcome.pairs)


def test_a_row_with_no_counterpart_is_reported_from_whichever_side_has_it():
    outcome = reconcile(
        [tx(reference="T-1016")], [statement(reference="C-9001", instrument="BTC-USD")]
    )

    by_status = {p.status: p for p in outcome.pairs}
    assert by_status[MatchStatus.LEDGER_ONLY].ledger.reference == "T-1016"
    assert by_status[MatchStatus.LEDGER_ONLY].statement is None
    assert by_status[MatchStatus.STATEMENT_ONLY].statement.reference == "C-9001"
    assert by_status[MatchStatus.STATEMENT_ONLY].ledger is None


def test_cancelled_rows_are_set_aside_before_matching_on_both_sides():
    outcome = reconcile(
        [tx(reference="T-1018", status=TxStatus.CANCELLED)],
        [statement(reference="T-1018", status=TxStatus.CANCELLED)],
    )

    assert outcome.pairs == []
    assert [row.reference for row in outcome.cancelled_ledger] == ["T-1018"]
    assert [row.reference for row in outcome.cancelled_statement] == ["T-1018"]


def test_a_live_row_whose_counterpart_was_cancelled_says_so():
    outcome = reconcile(
        [tx(reference="T-1024")],
        [statement(reference="T-1024", status=TxStatus.CANCELLED)],
    )

    (pair,) = outcome.pairs
    assert pair.status is MatchStatus.LEDGER_ONLY
    assert pair.note == "counterpart exists on the statement but is cancelled"


def test_a_pair_that_differs_carries_its_differences():
    outcome = reconcile(
        [tx(reference="T-1020", side=Side.SELL)],
        [statement(reference="T-1020", side=Side.BUY)],
    )

    (pair,) = outcome.pairs
    assert pair.status is MatchStatus.DIFF
    assert [d.field for d in pair.differences] == ["side"]


def test_drift_inside_tolerance_still_counts_as_matched():
    outcome = reconcile(
        [tx(reference="T-1003")],
        [statement(reference="T-1003", occurred_at=seconds_later(90))],
    )

    (pair,) = outcome.pairs
    assert pair.status is MatchStatus.MATCHED
    assert pair.differences  # the drift is recorded even though it is tolerated


def test_counts_cover_every_outcome_of_a_realistic_batch():
    ledger = [
        tx(reference="T-1001"),
        tx(reference="T-1011", price="3400", amount="34000"),
        tx(reference="T-1016"),
        tx(reference="T-1018", status=TxStatus.CANCELLED),
    ]
    statements = [
        statement(reference="T-1001"),
        statement(reference="T-1011", price="3417", amount="34170"),
        statement(reference="C-9001"),
    ]

    counts = reconcile(ledger, statements).counts()

    assert counts == {
        MatchStatus.MATCHED.value: 1,
        MatchStatus.DIFF.value: 1,
        MatchStatus.LEDGER_ONLY.value: 1,
        MatchStatus.STATEMENT_ONLY.value: 1,
    }


def test_empty_input_reconciles_to_nothing():
    outcome = reconcile([], [])

    assert outcome.pairs == []
    assert set(outcome.counts().values()) == {0}
