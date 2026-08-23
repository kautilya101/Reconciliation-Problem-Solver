from decimal import Decimal

from app.domain.comparator import (
    MONEY_ABS_TOLERANCE,
    TIME_TOLERANCE_SECONDS,
    MatchStatus,
    compare,
    status_for,
)
from app.domain.transactions import Side, TxStatus
from tests.factories import seconds_later, tx


def diff_for(field, ledger, statement):
    return next((d for d in compare(ledger, statement) if d.field == field), None)


def test_identical_rows_produce_no_differences_at_all():
    assert compare(tx(), tx(source="STATEMENT")) == []
    assert status_for([]) is MatchStatus.MATCHED


def test_clock_drift_inside_the_tolerance_is_reported_but_tolerated():
    drifted = tx(source="STATEMENT", occurred_at=seconds_later(TIME_TOLERANCE_SECONDS))

    difference = diff_for("occurred_at", tx(), drifted)

    assert difference.within_tolerance is True
    assert difference.delta == "+5m 0s"
    assert status_for(compare(tx(), drifted)) is MatchStatus.MATCHED


def test_clock_drift_one_second_outside_the_tolerance_is_a_break():
    drifted = tx(
        source="STATEMENT", occurred_at=seconds_later(TIME_TOLERANCE_SECONDS + 1)
    )

    difference = diff_for("occurred_at", tx(), drifted)

    assert difference.within_tolerance is False
    assert status_for(compare(tx(), drifted)) is MatchStatus.DIFF


def test_drift_backwards_is_measured_the_same_way():
    difference = diff_for(
        "occurred_at", tx(), tx(source="STATEMENT", occurred_at=seconds_later(-90))
    )

    assert difference.delta == "-1m 30s"
    assert difference.within_tolerance is True


def test_rounding_on_a_small_amount_falls_under_the_absolute_tolerance():
    statement = tx(source="STATEMENT", amount="31000.05")

    difference = diff_for("amount", tx(), statement)

    assert Decimal(difference.delta) == MONEY_ABS_TOLERANCE
    assert difference.within_tolerance is True


def test_a_fee_sized_gap_on_a_large_amount_falls_under_the_relative_tolerance():
    # 0.1% of 31000 is 31.00, so a 30.00 gap is still ordinary.
    statement = tx(source="STATEMENT", amount="31030.00")

    difference = diff_for("amount", tx(), statement)

    assert difference.delta == "+30"
    assert difference.within_tolerance is True


def test_the_same_gap_just_past_the_relative_tolerance_is_a_break():
    statement = tx(source="STATEMENT", amount="31031.05")

    difference = diff_for("amount", tx(), statement)

    assert difference.within_tolerance is False


def test_a_price_that_moved_is_a_break_and_so_is_the_amount_it_produced():
    ledger = tx(reference="T-1011", price="3400.00", quantity="10", amount="34000.00")
    statement = tx(
        source="STATEMENT",
        reference="T-1011",
        price="3417.00",
        quantity="10",
        amount="34170.00",
    )

    differences = {d.field: d for d in compare(ledger, statement)}

    assert set(differences) == {"price", "amount"}
    assert differences["price"].delta == "+17"
    assert differences["amount"].delta == "+170"
    assert not any(d.within_tolerance for d in differences.values())


def test_quantity_has_no_tolerance_at_all():
    difference = diff_for("quantity", tx(), tx(source="STATEMENT", quantity="0.51"))

    assert difference.within_tolerance is False


def test_trailing_zeros_are_not_a_difference():
    assert diff_for("quantity", tx(quantity="0.50"), tx(quantity="0.5")) is None


def test_side_and_instrument_and_status_must_agree_exactly():
    ledger = tx(side=Side.SELL)
    statement = tx(
        source="STATEMENT",
        side=Side.BUY,
        instrument="ETH-USD",
        status=TxStatus.PENDING,
    )

    differences = {d.field: d for d in compare(ledger, statement)}

    assert differences["side"].ledger_value == "SELL"
    assert differences["side"].statement_value == "BUY"
    assert differences["instrument"].delta is None
    assert differences["status"].within_tolerance is False


def test_one_break_among_tolerated_differences_still_makes_it_a_break():
    statement = tx(
        source="STATEMENT",
        occurred_at=seconds_later(30),
        amount="31000.02",
        side=Side.SELL,
    )

    assert status_for(compare(tx(), statement)) is MatchStatus.DIFF
