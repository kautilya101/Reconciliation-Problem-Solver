"""What the API sends back.

Amounts leave as strings on purpose: a JSON number would be read as a float by
the browser and the trailing digits are the whole point here.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.models import (
    MatchFieldDiff,
    MatchRecord,
    ReconciliationRun,
    Resolution,
    Transaction,
    TransactionVersion,
    UploadedFile,
    from_storage,
)


class SourceOut(BaseModel):
    code: str
    name: str


class TransactionOut(BaseModel):
    id: int
    source_code: str
    reference: str
    occurred_at: datetime
    instrument: str
    side: str
    quantity: str
    price: str
    amount: str
    status: str
    version: int
    updated_at: datetime

    @classmethod
    def of(cls, row: Transaction | None) -> "TransactionOut | None":
        if row is None:
            return None
        return cls(
            id=row.id,
            source_code=row.source_code,
            reference=row.reference,
            occurred_at=from_storage(row.occurred_at),
            instrument=row.instrument,
            side=row.side,
            quantity=str(row.quantity),
            price=str(row.price),
            amount=str(row.amount),
            status=row.status,
            version=row.version,
            updated_at=from_storage(row.updated_at),
        )


class FieldDiffOut(BaseModel):
    field: str
    ledger_value: str
    statement_value: str
    delta: str | None
    within_tolerance: bool

    @classmethod
    def of(cls, row: MatchFieldDiff) -> "FieldDiffOut":
        return cls(
            field=row.field,
            ledger_value=row.ledger_value,
            statement_value=row.statement_value,
            delta=row.delta,
            within_tolerance=row.within_tolerance,
        )


class MatchOut(BaseModel):
    id: int
    run_id: int
    status: str
    note: str | None
    ledger: TransactionOut | None
    statement: TransactionOut | None
    differences: list[FieldDiffOut]

    @classmethod
    def of(
        cls,
        match: MatchRecord,
        ledger: Transaction | None,
        statement: Transaction | None,
        differences: list[MatchFieldDiff],
    ) -> "MatchOut":
        return cls(
            id=match.id,
            run_id=match.run_id,
            status=match.status,
            note=match.note,
            ledger=TransactionOut.of(ledger),
            statement=TransactionOut.of(statement),
            differences=[FieldDiffOut.of(d) for d in differences],
        )


class RunOut(BaseModel):
    id: int
    started_at: datetime
    finished_at: datetime | None
    matched_count: int
    diff_count: int
    ledger_only_count: int
    statement_only_count: int
    cancelled_excluded: int
    resolved_excluded: int

    @classmethod
    def of(cls, run: ReconciliationRun) -> "RunOut":
        return cls(
            id=run.id,
            started_at=from_storage(run.started_at),
            finished_at=from_storage(run.finished_at) if run.finished_at else None,
            matched_count=run.matched_count,
            diff_count=run.diff_count,
            ledger_only_count=run.ledger_only_count,
            statement_only_count=run.statement_only_count,
            cancelled_excluded=run.cancelled_excluded,
            resolved_excluded=run.resolved_excluded,
        )


class FileOut(BaseModel):
    id: int
    source_code: str
    filename: str
    uploaded_at: datetime
    row_count: int
    rows_created: int
    rows_updated: int
    rows_unchanged: int

    @classmethod
    def of(cls, row: UploadedFile) -> "FileOut":
        return cls(
            id=row.id,
            source_code=row.source_code,
            filename=row.filename,
            uploaded_at=from_storage(row.uploaded_at),
            row_count=row.row_count,
            rows_created=row.rows_created,
            rows_updated=row.rows_updated,
            rows_unchanged=row.rows_unchanged,
        )


class UploadOut(BaseModel):
    duplicate: bool
    message: str
    created: int
    updated: int
    unchanged: int
    changed_references: list[str]
    file: FileOut


class VersionOut(BaseModel):
    version: int
    occurred_at: datetime
    instrument: str
    side: str
    quantity: str
    price: str
    amount: str
    status: str
    recorded_at: datetime
    changed_fields: list[str]
    file_id: int | None

    @classmethod
    def of(cls, row: TransactionVersion) -> "VersionOut":
        return cls(
            version=row.version,
            occurred_at=from_storage(row.occurred_at),
            instrument=row.instrument,
            side=row.side,
            quantity=str(row.quantity),
            price=str(row.price),
            amount=str(row.amount),
            status=row.status,
            recorded_at=from_storage(row.recorded_at),
            changed_fields=[f for f in row.changed_fields.split(",") if f],
            file_id=row.file_id,
        )


class HistoryOut(BaseModel):
    transaction: TransactionOut
    versions: list[VersionOut]


class ResolutionOut(BaseModel):
    id: int
    kind: str
    note: str | None
    resolved_by: str
    created_at: datetime
    ledger: TransactionOut | None
    statement: TransactionOut | None

    @classmethod
    def of(
        cls,
        resolution: Resolution,
        ledger: Transaction | None,
        statement: Transaction | None,
    ) -> "ResolutionOut":
        return cls(
            id=resolution.id,
            kind=resolution.kind,
            note=resolution.note,
            resolved_by=resolution.resolved_by,
            created_at=from_storage(resolution.created_at),
            ledger=TransactionOut.of(ledger),
            statement=TransactionOut.of(statement),
        )


class ManualMatchIn(BaseModel):
    ledger_transaction_id: int
    statement_transaction_id: int
    note: str | None = None


class NoPairIn(BaseModel):
    transaction_id: int
    note: str | None = None
