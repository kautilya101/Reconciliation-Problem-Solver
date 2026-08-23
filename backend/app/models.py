"""Persistence layer.

Four groups of tables: what came in (sources, files), what we currently
believe (transactions, with a version row per change), what a run found
(runs, matches, differences), and what a person decided (resolutions).
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import Column, String, TypeDecorator, UniqueConstraint
from sqlmodel import Field, SQLModel


class DecimalText(TypeDecorator):
    """Store money and quantities as text so no digits are lost to a float."""

    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else str(value)

    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value)


def money_field(**kwargs) -> Decimal:
    return Field(sa_column=Column(DecimalText, nullable=False), **kwargs)


def utcnow() -> datetime:
    """Naive UTC. SQLite does not keep offsets, so we keep one convention."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_storage(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def from_storage(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc)


class SourceSystem(SQLModel, table=True):
    """A system that sends us files. One row per adapter."""

    code: str = Field(primary_key=True)
    name: str


class UploadedFile(SQLModel, table=True):
    """Every file we accepted. The hash is how a byte-identical resend is spotted."""

    id: int | None = Field(default=None, primary_key=True)
    source_code: str = Field(foreign_key="sourcesystem.code", index=True)
    filename: str
    content_hash: str = Field(unique=True, index=True)
    uploaded_at: datetime = Field(default_factory=utcnow)
    row_count: int = 0
    rows_created: int = 0
    rows_updated: int = 0
    rows_unchanged: int = 0


class Transaction(SQLModel, table=True):
    """What we currently believe about one transaction on one side."""

    __table_args__ = (UniqueConstraint("source_code", "reference"),)

    id: int | None = Field(default=None, primary_key=True)
    source_code: str = Field(foreign_key="sourcesystem.code", index=True)
    reference: str = Field(index=True)
    occurred_at: datetime
    instrument: str
    side: str
    quantity: Decimal = money_field()
    price: Decimal = money_field()
    amount: Decimal = money_field()
    status: str
    version: int = 1
    first_seen_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    last_file_id: int | None = Field(default=None, foreign_key="uploadedfile.id")


class TransactionVersion(SQLModel, table=True):
    """Every value a transaction has ever held, including the one it holds now."""

    id: int | None = Field(default=None, primary_key=True)
    transaction_id: int = Field(foreign_key="transaction.id", index=True)
    version: int
    occurred_at: datetime
    instrument: str
    side: str
    quantity: Decimal = money_field()
    price: Decimal = money_field()
    amount: Decimal = money_field()
    status: str
    recorded_at: datetime = Field(default_factory=utcnow)
    file_id: int | None = Field(default=None, foreign_key="uploadedfile.id")
    changed_fields: str = ""  # empty on the first version


class ReconciliationRun(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    matched_count: int = 0
    diff_count: int = 0
    ledger_only_count: int = 0
    statement_only_count: int = 0
    cancelled_excluded: int = 0
    resolved_excluded: int = 0


class MatchRecord(SQLModel, table=True):
    """One outcome of a run: a pair, or a row that stood alone."""

    id: int | None = Field(default=None, primary_key=True)
    run_id: int = Field(foreign_key="reconciliationrun.id", index=True)
    status: str = Field(index=True)
    ledger_transaction_id: int | None = Field(default=None, foreign_key="transaction.id")
    statement_transaction_id: int | None = Field(
        default=None, foreign_key="transaction.id"
    )
    note: str | None = None


class MatchFieldDiff(SQLModel, table=True):
    """One field on which a pair did not agree, tolerated or not."""

    id: int | None = Field(default=None, primary_key=True)
    match_id: int = Field(foreign_key="matchrecord.id", index=True)
    field: str
    ledger_value: str
    statement_value: str
    delta: str | None = None
    within_tolerance: bool = False


class Resolution(SQLModel, table=True):
    """A decision a person made. Permanent, and honoured by every later run."""

    id: int | None = Field(default=None, primary_key=True)
    kind: str  # MANUAL_MATCH or NO_PAIR
    ledger_transaction_id: int | None = Field(default=None, foreign_key="transaction.id")
    statement_transaction_id: int | None = Field(
        default=None, foreign_key="transaction.id"
    )
    note: str | None = None
    resolved_by: str = "operator"
    created_at: datetime = Field(default_factory=utcnow)
