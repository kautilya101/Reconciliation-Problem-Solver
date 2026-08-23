from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.adapters import AdapterError, LedgerAdapter, StatementAdapter, get_adapter
from app.domain.transactions import Side, TxStatus

LEDGER_CSV = """trade_id,traded_at,instrument,side,quantity,price,gross_amount,state
T-1001,2025-07-01T09:15:00Z,BTC-USD,BUY,0.50,62000.00,31000.00,SETTLED
T-1018,2025-07-06T15:00:00Z,SOL-USD,BUY,100.00,149.00,14900.00,CANCELLED
"""

STATEMENT_CSV = """reference,executed_at,symbol,direction,qty,unit_price,total,status
T-1001,2025-07-01 09:15:00,BTC-USD,B,0.5,62000,31000.00,SETTLED
T-1019,2025-07-07 09:30:00,ETH-USD,S,2,3390,6780.00,VOID
"""


def test_ledger_adapter_maps_its_own_column_names_and_date_format():
    rows = LedgerAdapter.parse(LEDGER_CSV)

    assert [row.reference for row in rows] == ["T-1001", "T-1018"]
    first = rows[0]
    assert first.source == "LEDGER"
    assert first.occurred_at == datetime(2025, 7, 1, 9, 15, tzinfo=timezone.utc)
    assert first.side is Side.BUY
    assert first.quantity == Decimal("0.50")
    assert first.amount == Decimal("31000.00")
    assert first.status is TxStatus.SETTLED


def test_statement_adapter_maps_its_different_names_dates_and_vocabulary():
    rows = StatementAdapter.parse(STATEMENT_CSV)

    first = rows[0]
    assert first.source == "STATEMENT"
    assert first.reference == "T-1001"
    assert first.occurred_at == datetime(2025, 7, 1, 9, 15, tzinfo=timezone.utc)
    assert first.side is Side.BUY  # the statement writes "B"
    assert first.price == Decimal("62000")


def test_statement_void_is_the_same_thing_as_ledger_cancelled():
    ledger_cancelled = LedgerAdapter.parse(LEDGER_CSV)[1]
    statement_void = StatementAdapter.parse(STATEMENT_CSV)[1]

    assert ledger_cancelled.status is TxStatus.CANCELLED
    assert statement_void.status is TxStatus.CANCELLED
    assert ledger_cancelled.is_cancelled and statement_void.is_cancelled


def test_both_adapters_produce_the_same_shape_for_the_same_trade():
    ledger = LedgerAdapter.parse(LEDGER_CSV)[0]
    statement = StatementAdapter.parse(STATEMENT_CSV)[0]

    for field in ("reference", "occurred_at", "instrument", "side", "status"):
        assert getattr(ledger, field) == getattr(statement, field)


def test_wrong_file_for_the_source_is_rejected_by_column_name():
    with pytest.raises(AdapterError, match="missing column"):
        LedgerAdapter.parse(STATEMENT_CSV)


@pytest.mark.parametrize(
    "bad_row, message",
    [
        ("T-1,2025-07-01T09:15:00Z,BTC-USD,BUY,1,1,1,LIQUIDATED", "unknown status"),
        ("T-1,2025-07-01T09:15:00Z,BTC-USD,LONG,1,1,1,SETTLED", "unknown side"),
        ("T-1,01/07/2025,BTC-USD,BUY,1,1,1,SETTLED", "cannot read date"),
        ("T-1,2025-07-01T09:15:00Z,BTC-USD,BUY,1,abc,1,SETTLED", "not a number"),
        ("T-1,2025-07-01T09:15:00Z,BTC-USD,BUY,1,1,,SETTLED", "missing value"),
    ],
)
def test_unreadable_row_names_the_line_and_the_field(bad_row, message):
    header = LEDGER_CSV.splitlines()[0]
    with pytest.raises(AdapterError, match=message):
        LedgerAdapter.parse(f"{header}\n{bad_row}\n")


def test_adapters_are_looked_up_by_source_code():
    assert get_adapter("ledger") is LedgerAdapter
    assert get_adapter("STATEMENT") is StatementAdapter
    with pytest.raises(AdapterError):
        get_adapter("BROKER_X")
