"""Field-by-field comparison of a matched pair.

A difference is not automatically a problem. Amounts drift by rounding and
fees, clocks drift by seconds. Each field carries its own tolerance; anything
inside it is reported but marked tolerated, anything outside it is a break.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum

from app.domain.transactions import CanonicalTransaction

# Tolerances are fixed constants in this version, not per-counterparty config.
TIME_TOLERANCE_SECONDS = 300  # two clocks are never quite the same
MONEY_ABS_TOLERANCE = Decimal("0.05")  # rounding on a small trade
MONEY_REL_TOLERANCE = Decimal("0.001")  # 0.1% covers ordinary fees
QUANTITY_TOLERANCE = Decimal("0")  # a quantity either agrees or it does not


class MatchStatus(str, Enum):
    MATCHED = "MATCHED"
    DIFF = "DIFF"
    LEDGER_ONLY = "LEDGER_ONLY"
    STATEMENT_ONLY = "STATEMENT_ONLY"


@dataclass(frozen=True)
class FieldDifference:
    field: str
    ledger_value: str
    statement_value: str
    delta: str | None  # human-readable size of the gap, where it has a size
    within_tolerance: bool


def compare(
    ledger: CanonicalTransaction, statement: CanonicalTransaction
) -> list[FieldDifference]:
    """Return one entry per field whose values are not identical."""
    diffs: list[FieldDifference] = []
    for field, comparer in _FIELD_RULES:
        diff = comparer(field, getattr(ledger, field), getattr(statement, field))
        if diff is not None:
            diffs.append(diff)
    return diffs


def status_for(diffs: list[FieldDifference]) -> MatchStatus:
    if any(not d.within_tolerance for d in diffs):
        return MatchStatus.DIFF
    return MatchStatus.MATCHED


def _exact(field: str, left, right) -> FieldDifference | None:
    left_value = getattr(left, "value", left)
    right_value = getattr(right, "value", right)
    if left_value == right_value:
        return None
    return FieldDifference(
        field=field,
        ledger_value=str(left_value),
        statement_value=str(right_value),
        delta=None,
        within_tolerance=False,
    )


def _timestamp(field: str, left: datetime, right: datetime) -> FieldDifference | None:
    drift = abs((right - left).total_seconds())
    if drift == 0:
        return None
    return FieldDifference(
        field=field,
        ledger_value=left.isoformat(),
        statement_value=right.isoformat(),
        delta=_format_drift(right - left),
        within_tolerance=drift <= TIME_TOLERANCE_SECONDS,
    )


def _numeric(abs_tolerance: Decimal, rel_tolerance: Decimal):
    def comparer(field: str, left: Decimal, right: Decimal) -> FieldDifference | None:
        if left == right:
            return None
        gap = abs(right - left)
        allowed = max(abs_tolerance, rel_tolerance * max(abs(left), abs(right)))
        signed = right - left
        return FieldDifference(
            field=field,
            ledger_value=_plain(left),
            statement_value=_plain(right),
            delta=f"{'+' if signed > 0 else ''}{_plain(signed)}",
            within_tolerance=gap <= allowed,
        )

    return comparer


def _plain(value: Decimal) -> str:
    """Render without exponent notation, keeping the digits we were given."""
    return format(value.normalize(), "f")


def _format_drift(delta) -> str:
    seconds = int(delta.total_seconds())
    sign = "+" if seconds >= 0 else "-"
    seconds = abs(seconds)
    if seconds < 60:
        return f"{sign}{seconds}s"
    minutes, rest = divmod(seconds, 60)
    if minutes < 60:
        return f"{sign}{minutes}m {rest}s"
    hours, minutes = divmod(minutes, 60)
    return f"{sign}{hours}h {minutes}m"


# Order here is the order the UI shows the fields in.
_FIELD_RULES = (
    ("occurred_at", _timestamp),
    ("instrument", _exact),
    ("side", _exact),
    ("quantity", _numeric(QUANTITY_TOLERANCE, Decimal("0"))),
    ("price", _numeric(MONEY_ABS_TOLERANCE, MONEY_REL_TOLERANCE)),
    ("amount", _numeric(MONEY_ABS_TOLERANCE, MONEY_REL_TOLERANCE)),
    ("status", _exact),
)
