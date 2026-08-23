"""One adapter per source format.

Each source uses its own column names, date format and vocabulary. An adapter
declares those three things and the shared CSV reader does the rest, so adding
a third company tomorrow means adding a subclass, not editing the matcher.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from app.domain.transactions import CanonicalTransaction, Side, TxStatus

# Canonical field -> the value we need from each row.
CANONICAL_FIELDS = (
    "reference",
    "occurred_at",
    "instrument",
    "side",
    "quantity",
    "price",
    "amount",
    "status",
)


class AdapterError(ValueError):
    """Raised when a file cannot be read as the format it claims to be."""


class CsvAdapter:
    """Base class. Subclasses declare the mapping, not the parsing."""

    code: str
    label: str
    columns: dict[str, str]  # canonical field -> column name in the file
    date_formats: tuple[str, ...]
    side_values: dict[str, Side]
    status_values: dict[str, TxStatus]

    @classmethod
    def parse(cls, content: str) -> list[CanonicalTransaction]:
        reader = csv.DictReader(io.StringIO(content))
        if reader.fieldnames is None:
            raise AdapterError("file is empty")

        present = {name.strip() for name in reader.fieldnames}
        missing = [col for col in cls.columns.values() if col not in present]
        if missing:
            raise AdapterError(
                f"{cls.label} file is missing column(s): {', '.join(missing)}"
            )

        rows: list[CanonicalTransaction] = []
        for line_no, row in enumerate(reader, start=2):
            rows.append(cls._to_canonical(row, line_no))
        if not rows:
            raise AdapterError("file has a header but no rows")
        return rows

    @classmethod
    def _to_canonical(cls, row: dict[str, str], line_no: int) -> CanonicalTransaction:
        def raw(field: str) -> str:
            value = row.get(cls.columns[field])
            if value is None or not value.strip():
                raise AdapterError(f"line {line_no}: missing value for {field}")
            return value.strip()

        return CanonicalTransaction(
            source=cls.code,
            reference=raw("reference"),
            occurred_at=cls._parse_datetime(raw("occurred_at"), line_no),
            instrument=raw("instrument").upper(),
            side=cls._lookup(cls.side_values, raw("side"), "side", line_no),
            quantity=cls._parse_decimal(raw("quantity"), "quantity", line_no),
            price=cls._parse_decimal(raw("price"), "price", line_no),
            amount=cls._parse_decimal(raw("amount"), "amount", line_no),
            status=cls._lookup(cls.status_values, raw("status"), "status", line_no),
        )

    @classmethod
    def _parse_datetime(cls, value: str, line_no: int) -> datetime:
        for fmt in cls.date_formats:
            try:
                parsed = datetime.strptime(value, fmt)
            except ValueError:
                continue
            # A source without a zone offset is documented as reporting UTC.
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        raise AdapterError(f"line {line_no}: cannot read date {value!r}")

    @staticmethod
    def _parse_decimal(value: str, field: str, line_no: int) -> Decimal:
        try:
            return Decimal(value.replace(",", ""))
        except InvalidOperation:
            raise AdapterError(f"line {line_no}: {field} {value!r} is not a number")

    @staticmethod
    def _lookup(table, value: str, field: str, line_no: int):
        try:
            return table[value.strip().upper()]
        except KeyError:
            raise AdapterError(f"line {line_no}: unknown {field} {value!r}")


class LedgerAdapter(CsvAdapter):
    """Our own ledger export."""

    code = "LEDGER"
    label = "Ledger"
    columns = {
        "reference": "trade_id",
        "occurred_at": "traded_at",
        "instrument": "instrument",
        "side": "side",
        "quantity": "quantity",
        "price": "price",
        "amount": "gross_amount",
        "status": "state",
    }
    date_formats = ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ")
    side_values = {"BUY": Side.BUY, "SELL": Side.SELL}
    status_values = {
        "SETTLED": TxStatus.SETTLED,
        "PENDING": TxStatus.PENDING,
        "CANCELLED": TxStatus.CANCELLED,
    }


class StatementAdapter(CsvAdapter):
    """The counterparty's statement."""

    code = "STATEMENT"
    label = "Statement"
    columns = {
        "reference": "reference",
        "occurred_at": "executed_at",
        "instrument": "symbol",
        "side": "direction",
        "quantity": "qty",
        "price": "unit_price",
        "amount": "total",
        "status": "status",
    }
    date_formats = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S")
    side_values = {"B": Side.BUY, "S": Side.SELL}
    status_values = {
        "SETTLED": TxStatus.SETTLED,
        "PENDING": TxStatus.PENDING,
        "VOID": TxStatus.CANCELLED,
    }


ADAPTERS: dict[str, type[CsvAdapter]] = {
    LedgerAdapter.code: LedgerAdapter,
    StatementAdapter.code: StatementAdapter,
}


def get_adapter(source_code: str) -> type[CsvAdapter]:
    try:
        return ADAPTERS[source_code.upper()]
    except KeyError:
        raise AdapterError(f"no adapter registered for source {source_code!r}")
