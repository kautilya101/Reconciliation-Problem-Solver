"""Pairing rows from the two sides.

Matching is on the shared reference id only. Cancelled rows are dropped first,
on each side independently, because they were never meant to be compared.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.comparator import FieldDifference, MatchStatus, compare, status_for
from app.domain.transactions import CanonicalTransaction


@dataclass(frozen=True)
class PairResult:
    status: MatchStatus
    ledger: CanonicalTransaction | None
    statement: CanonicalTransaction | None
    differences: list[FieldDifference]
    note: str | None = None


@dataclass
class ReconciliationOutcome:
    pairs: list[PairResult] = field(default_factory=list)
    cancelled_ledger: list[CanonicalTransaction] = field(default_factory=list)
    cancelled_statement: list[CanonicalTransaction] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        counts = {status.value: 0 for status in MatchStatus}
        for pair in self.pairs:
            counts[pair.status.value] += 1
        return counts


def reconcile(
    ledger_rows: list[CanonicalTransaction],
    statement_rows: list[CanonicalTransaction],
) -> ReconciliationOutcome:
    """Pair the two sides by reference and diff every pair that is found.

    References are assumed unique within a side; the ingestion layer enforces
    that by upserting on (source, reference). If a file does repeat one, the
    last occurrence wins.
    """
    outcome = ReconciliationOutcome()

    live_ledger = _live(ledger_rows, outcome.cancelled_ledger)
    live_statement = _live(statement_rows, outcome.cancelled_statement)
    cancelled_statement_refs = {row.reference for row in outcome.cancelled_statement}
    cancelled_ledger_refs = {row.reference for row in outcome.cancelled_ledger}

    for reference, ledger_row in live_ledger.items():
        statement_row = live_statement.pop(reference, None)
        if statement_row is None:
            outcome.pairs.append(
                PairResult(
                    status=MatchStatus.LEDGER_ONLY,
                    ledger=ledger_row,
                    statement=None,
                    differences=[],
                    note=(
                        "counterpart exists on the statement but is cancelled"
                        if reference in cancelled_statement_refs
                        else None
                    ),
                )
            )
            continue
        differences = compare(ledger_row, statement_row)
        outcome.pairs.append(
            PairResult(
                status=status_for(differences),
                ledger=ledger_row,
                statement=statement_row,
                differences=differences,
            )
        )

    for reference, statement_row in live_statement.items():
        outcome.pairs.append(
            PairResult(
                status=MatchStatus.STATEMENT_ONLY,
                ledger=None,
                statement=statement_row,
                differences=[],
                note=(
                    "counterpart exists in the ledger but is cancelled"
                    if reference in cancelled_ledger_refs
                    else None
                ),
            )
        )

    return outcome


def _live(
    rows: list[CanonicalTransaction], cancelled: list[CanonicalTransaction]
) -> dict[str, CanonicalTransaction]:
    live: dict[str, CanonicalTransaction] = {}
    for row in rows:
        if row.is_cancelled:
            cancelled.append(row)
        else:
            live[row.reference] = row
    return live
