"""What a person decided between runs.

Two decisions are possible: these two rows are the same transaction, or this
row genuinely has no counterpart. Both are permanent -- every later run skips
the transactions involved, so the decision still holds tomorrow.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.domain.adapters import LedgerAdapter, StatementAdapter
from app.domain.comparator import MatchStatus
from app.domain.transactions import TxStatus
from app.models import MatchRecord, Resolution, Transaction
from app.services.reconciliation import resolved_transaction_ids


class ResolutionError(ValueError):
    """Raised when a decision cannot be recorded as asked."""


MANUAL_MATCH = "MANUAL_MATCH"
NO_PAIR = "NO_PAIR"


def manual_match(
    session: Session,
    ledger_transaction_id: int,
    statement_transaction_id: int,
    note: str | None = None,
    resolved_by: str = "operator",
) -> Resolution:
    ledger = _load(session, ledger_transaction_id, LedgerAdapter.code)
    statement = _load(session, statement_transaction_id, StatementAdapter.code)
    _reject_if_already_resolved(session, [ledger.id, statement.id])

    resolution = Resolution(
        kind=MANUAL_MATCH,
        ledger_transaction_id=ledger.id,
        statement_transaction_id=statement.id,
        note=note,
        resolved_by=resolved_by,
    )
    session.add(resolution)
    session.commit()
    session.refresh(resolution)
    return resolution


def accept_no_pair(
    session: Session,
    transaction_id: int,
    note: str | None = None,
    resolved_by: str = "operator",
) -> Resolution:
    transaction = session.get(Transaction, transaction_id)
    if transaction is None:
        raise ResolutionError(f"transaction {transaction_id} does not exist")
    _reject_if_already_resolved(session, [transaction.id])

    on_ledger = transaction.source_code == LedgerAdapter.code
    resolution = Resolution(
        kind=NO_PAIR,
        ledger_transaction_id=transaction.id if on_ledger else None,
        statement_transaction_id=None if on_ledger else transaction.id,
        note=note,
        resolved_by=resolved_by,
    )
    session.add(resolution)
    session.commit()
    session.refresh(resolution)
    return resolution


def unresolved_candidates(
    session: Session,
    source_code: str,
    search: str | None = None,
    run_id: int | None = None,
) -> list[Transaction]:
    """Rows on one side that could still be somebody's counterpart.

    Given a run, that means the rows that run found nothing for. Without one,
    it means everything unresolved that is not cancelled -- a cancelled row is
    never a candidate, because it was never meant to be compared.
    """
    resolved = resolved_transaction_ids(session)
    rows = session.exec(
        select(Transaction).where(Transaction.source_code == source_code)
    ).all()
    candidates = [row for row in rows if row.id not in resolved]

    if run_id is not None:
        candidates = [row for row in candidates if row.id in _lone_rows(session, run_id)]
    else:
        candidates = [
            row for row in candidates if row.status != TxStatus.CANCELLED.value
        ]

    if search:
        needle = search.strip().lower()
        candidates = [
            row
            for row in candidates
            if needle in row.reference.lower() or needle in row.instrument.lower()
        ]
    return sorted(candidates, key=lambda row: row.occurred_at)


def _lone_rows(session: Session, run_id: int) -> set[int]:
    """Transactions a given run could find no counterpart for."""
    matches = session.exec(
        select(MatchRecord).where(
            MatchRecord.run_id == run_id,
            MatchRecord.status.in_(
                [MatchStatus.LEDGER_ONLY.value, MatchStatus.STATEMENT_ONLY.value]
            ),
        )
    ).all()
    return {
        id_
        for match in matches
        for id_ in (match.ledger_transaction_id, match.statement_transaction_id)
        if id_ is not None
    }


def _load(session: Session, transaction_id: int, expected_source: str) -> Transaction:
    transaction = session.get(Transaction, transaction_id)
    if transaction is None:
        raise ResolutionError(f"transaction {transaction_id} does not exist")
    if transaction.source_code != expected_source:
        raise ResolutionError(
            f"transaction {transaction_id} is not a {expected_source.lower()} row"
        )
    return transaction


def _reject_if_already_resolved(session: Session, ids: list[int]) -> None:
    resolved = resolved_transaction_ids(session)
    clash = [id_ for id_ in ids if id_ in resolved]
    if clash:
        raise ResolutionError(
            f"transaction {clash[0]} has already been resolved; a decision is permanent"
        )
