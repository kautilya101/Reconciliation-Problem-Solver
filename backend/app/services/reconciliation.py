"""Running the morning reconciliation.

A run looks at what we currently believe, minus anything a person has already
resolved, and records what it found. Nothing that a run writes is an input to
the next one, so a run is repeatable: correct a file, run again, get the new
answer.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.domain.adapters import LedgerAdapter, StatementAdapter
from app.domain.comparator import MatchStatus
from app.domain.matcher import reconcile
from app.models import (
    MatchFieldDiff,
    MatchRecord,
    ReconciliationRun,
    Resolution,
    Transaction,
    utcnow,
)
from app.services.mapping import to_domain


def start_run(session: Session) -> ReconciliationRun:
    run = ReconciliationRun()
    session.add(run)
    session.flush()

    resolved = resolved_transaction_ids(session)
    rows = session.exec(select(Transaction)).all()
    open_rows = [row for row in rows if row.id not in resolved]

    ledger = [to_domain(r) for r in open_rows if r.source_code == LedgerAdapter.code]
    statement = [
        to_domain(r) for r in open_rows if r.source_code == StatementAdapter.code
    ]
    ledger_ids = _reference_index(open_rows, LedgerAdapter.code)
    statement_ids = _reference_index(open_rows, StatementAdapter.code)

    outcome = reconcile(ledger, statement)

    for pair in outcome.pairs:
        match = MatchRecord(
            run_id=run.id,
            status=pair.status.value,
            ledger_transaction_id=(
                ledger_ids.get(pair.ledger.reference) if pair.ledger else None
            ),
            statement_transaction_id=(
                statement_ids.get(pair.statement.reference) if pair.statement else None
            ),
            note=pair.note,
        )
        session.add(match)
        session.flush()
        for difference in pair.differences:
            session.add(
                MatchFieldDiff(
                    match_id=match.id,
                    field=difference.field,
                    ledger_value=difference.ledger_value,
                    statement_value=difference.statement_value,
                    delta=difference.delta,
                    within_tolerance=difference.within_tolerance,
                )
            )

    counts = outcome.counts()
    run.matched_count = counts[MatchStatus.MATCHED.value]
    run.diff_count = counts[MatchStatus.DIFF.value]
    run.ledger_only_count = counts[MatchStatus.LEDGER_ONLY.value]
    run.statement_only_count = counts[MatchStatus.STATEMENT_ONLY.value]
    run.cancelled_excluded = len(outcome.cancelled_ledger) + len(
        outcome.cancelled_statement
    )
    run.resolved_excluded = len(rows) - len(open_rows)
    run.finished_at = utcnow()

    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def resolved_transaction_ids(session: Session) -> set[int]:
    """Every transaction a person has already dealt with, on either side."""
    resolved: set[int] = set()
    for resolution in session.exec(select(Resolution)).all():
        resolved.update(
            id_
            for id_ in (
                resolution.ledger_transaction_id,
                resolution.statement_transaction_id,
            )
            if id_ is not None
        )
    return resolved


def _reference_index(rows: list[Transaction], source_code: str) -> dict[str, int]:
    return {r.reference: r.id for r in rows if r.source_code == source_code}
