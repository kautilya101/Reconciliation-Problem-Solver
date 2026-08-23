from decimal import Decimal

import pytest
from sqlmodel import select

from app.domain.adapters import AdapterError
from app.models import Transaction, TransactionVersion, UploadedFile
from app.services.ingestion import ingest_file

LEDGER = "ledger_2025-07.csv"
LEDGER_CORRECTED = "ledger_2025-07_corrected.csv"
STATEMENT = "statement_2025-07.csv"


def find(session, source_code, reference) -> Transaction:
    return session.exec(
        select(Transaction).where(
            Transaction.source_code == source_code,
            Transaction.reference == reference,
        )
    ).one()


def versions_of(session, transaction_id) -> list[TransactionVersion]:
    return session.exec(
        select(TransactionVersion)
        .where(TransactionVersion.transaction_id == transaction_id)
        .order_by(TransactionVersion.version)
    ).all()


def test_a_first_upload_creates_every_row_and_its_first_version(session, sample):
    result = ingest_file(session, "LEDGER", LEDGER, sample(LEDGER))

    assert result.created == 15
    assert result.updated == 0
    assert len(session.exec(select(Transaction)).all()) == 15
    assert len(session.exec(select(TransactionVersion)).all()) == 15


def test_sending_the_same_file_twice_changes_nothing(session, sample):
    ingest_file(session, "LEDGER", LEDGER, sample(LEDGER))
    before = [
        (t.id, t.version, t.amount) for t in session.exec(select(Transaction)).all()
    ]

    second = ingest_file(session, "LEDGER", LEDGER, sample(LEDGER))

    assert second.duplicate is True
    assert second.created == second.updated == 0
    assert len(session.exec(select(UploadedFile)).all()) == 1
    after = [
        (t.id, t.version, t.amount) for t in session.exec(select(Transaction)).all()
    ]
    assert after == before


def test_a_correction_file_updates_only_the_rows_that_actually_changed(
    session, sample
):
    ingest_file(session, "LEDGER", LEDGER, sample(LEDGER))

    result = ingest_file(session, "LEDGER", LEDGER_CORRECTED, sample(LEDGER_CORRECTED))

    assert result.duplicate is False
    assert result.created == 0
    assert result.updated == 2
    assert result.unchanged == 13
    assert sorted(result.changed_references) == ["T-1004", "T-1011"]


def test_a_correction_keeps_what_the_row_used_to_say(session, sample):
    ingest_file(session, "LEDGER", LEDGER, sample(LEDGER))
    ingest_file(session, "LEDGER", LEDGER_CORRECTED, sample(LEDGER_CORRECTED))

    corrected = find(session, "LEDGER", "T-1011")
    history = versions_of(session, corrected.id)

    assert corrected.version == 2
    assert corrected.amount == Decimal("34170.00")
    assert [v.version for v in history] == [1, 2]
    assert history[0].amount == Decimal("34000.00")
    assert history[0].changed_fields == ""
    assert sorted(history[1].changed_fields.split(",")) == ["amount", "price"]


def test_an_untouched_row_gains_no_extra_version(session, sample):
    ingest_file(session, "LEDGER", LEDGER, sample(LEDGER))
    ingest_file(session, "LEDGER", LEDGER_CORRECTED, sample(LEDGER_CORRECTED))

    untouched = find(session, "LEDGER", "T-1001")

    assert untouched.version == 1
    assert len(versions_of(session, untouched.id)) == 1


def test_the_two_sides_are_kept_apart_even_under_the_same_reference(session, sample):
    ingest_file(session, "LEDGER", LEDGER, sample(LEDGER))
    ingest_file(session, "STATEMENT", STATEMENT, sample(STATEMENT))

    ledger_row = find(session, "LEDGER", "T-1011")
    statement_row = find(session, "STATEMENT", "T-1011")

    assert ledger_row.id != statement_row.id
    assert ledger_row.amount == Decimal("34000.00")
    assert statement_row.amount == Decimal("34170.00")


def test_a_file_sent_to_the_wrong_source_is_rejected_and_stored_nowhere(
    session, sample
):
    with pytest.raises(AdapterError):
        ingest_file(session, "LEDGER", STATEMENT, sample(STATEMENT))

    session.rollback()
    assert session.exec(select(UploadedFile)).all() == []
    assert session.exec(select(Transaction)).all() == []
