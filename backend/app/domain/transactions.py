"""The canonical transaction shape every source is translated into.

Nothing in this package touches the database or the web layer; it is plain
Python so the matching and comparison logic can be tested on its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class TxStatus(str, Enum):
    SETTLED = "SETTLED"
    PENDING = "PENDING"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class CanonicalTransaction:
    """One transaction, in the vocabulary this application uses internally."""

    source: str
    reference: str
    occurred_at: datetime  # timezone-aware, UTC
    instrument: str
    side: Side
    quantity: Decimal
    price: Decimal
    amount: Decimal
    status: TxStatus

    @property
    def is_cancelled(self) -> bool:
        return self.status is TxStatus.CANCELLED
