"""Small helpers so the domain tests read as the case they describe."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.domain.transactions import CanonicalTransaction, Side, TxStatus

BASE_TIME = datetime(2025, 7, 1, 9, 15, tzinfo=timezone.utc)


def tx(
    source: str = "LEDGER",
    reference: str = "T-1001",
    occurred_at: datetime | None = None,
    instrument: str = "BTC-USD",
    side: Side = Side.BUY,
    quantity: str = "0.50",
    price: str = "62000.00",
    amount: str = "31000.00",
    status: TxStatus = TxStatus.SETTLED,
) -> CanonicalTransaction:
    return CanonicalTransaction(
        source=source,
        reference=reference,
        occurred_at=occurred_at or BASE_TIME,
        instrument=instrument,
        side=side,
        quantity=Decimal(quantity),
        price=Decimal(price),
        amount=Decimal(amount),
        status=status,
    )


def seconds_later(seconds: int) -> datetime:
    return BASE_TIME + timedelta(seconds=seconds)
