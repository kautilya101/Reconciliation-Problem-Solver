"""Loading a file.

Three things happen here, in order: a byte-identical resend is dropped, the
file is translated by its adapter, and each row is upserted on its reference.
A correction needs no flag of its own -- it is simply a known reference whose
values changed, and the previous values are kept as an earlier version.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from sqlmodel import Session, select

from app.domain.adapters import get_adapter
from app.domain.transactions import CanonicalTransaction
from app.models import Transaction, TransactionVersion, UploadedFile, to_storage, utcnow
from app.services.mapping import VALUE_FIELDS


@dataclass
class IngestResult:
    file: UploadedFile
    duplicate: bool = False
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    changed_references: list[str] = field(default_factory=list)


def ingest_file(
    session: Session, source_code: str, filename: str, content: bytes
) -> IngestResult:
    adapter = get_adapter(source_code)
    content_hash = hashlib.sha256(content).hexdigest()

    already_seen = session.exec(
        select(UploadedFile).where(UploadedFile.content_hash == content_hash)
    ).first()
    if already_seen is not None:
        return IngestResult(file=already_seen, duplicate=True)

    rows = adapter.parse(content.decode("utf-8-sig"))

    uploaded = UploadedFile(
        source_code=adapter.code,
        filename=filename,
        content_hash=content_hash,
        row_count=len(rows),
    )
    session.add(uploaded)
    session.flush()

    result = IngestResult(file=uploaded)
    for row in rows:
        _upsert(session, row, uploaded, result)

    uploaded.rows_created = result.created
    uploaded.rows_updated = result.updated
    uploaded.rows_unchanged = result.unchanged
    session.commit()
    session.refresh(uploaded)
    return result


def _upsert(
    session: Session,
    row: CanonicalTransaction,
    uploaded: UploadedFile,
    result: IngestResult,
) -> None:
    existing = session.exec(
        select(Transaction).where(
            Transaction.source_code == row.source,
            Transaction.reference == row.reference,
        )
    ).first()

    if existing is None:
        created = Transaction(
            source_code=row.source,
            reference=row.reference,
            last_file_id=uploaded.id,
            **_values(row),
        )
        session.add(created)
        session.flush()
        session.add(_version(created, uploaded.id, changed=[]))
        result.created += 1
        return

    changed = [
        name
        for name, value in _values(row).items()
        if getattr(existing, name) != value
    ]
    if not changed:
        existing.last_file_id = uploaded.id
        result.unchanged += 1
        return

    for name, value in _values(row).items():
        setattr(existing, name, value)
    existing.version += 1
    existing.updated_at = utcnow()
    existing.last_file_id = uploaded.id
    session.add(existing)
    session.add(_version(existing, uploaded.id, changed=changed))
    result.updated += 1
    result.changed_references.append(row.reference)


def _values(row: CanonicalTransaction) -> dict:
    return {
        "occurred_at": to_storage(row.occurred_at),
        "instrument": row.instrument,
        "side": row.side.value,
        "quantity": row.quantity,
        "price": row.price,
        "amount": row.amount,
        "status": row.status.value,
    }


def _version(
    transaction: Transaction, file_id: int | None, changed: list[str]
) -> TransactionVersion:
    return TransactionVersion(
        transaction_id=transaction.id,
        version=transaction.version,
        file_id=file_id,
        changed_fields=",".join(changed),
        **{name: getattr(transaction, name) for name in VALUE_FIELDS},
    )
