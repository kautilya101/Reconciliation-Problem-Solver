"""Translation between the stored row and the domain shape."""

from app.domain.transactions import CanonicalTransaction, Side, TxStatus
from app.models import Transaction, from_storage

VALUE_FIELDS = (
    "occurred_at",
    "instrument",
    "side",
    "quantity",
    "price",
    "amount",
    "status",
)


def to_domain(row: Transaction) -> CanonicalTransaction:
    return CanonicalTransaction(
        source=row.source_code,
        reference=row.reference,
        occurred_at=from_storage(row.occurred_at),
        instrument=row.instrument,
        side=Side(row.side),
        quantity=row.quantity,
        price=row.price,
        amount=row.amount,
        status=TxStatus(row.status),
    )
