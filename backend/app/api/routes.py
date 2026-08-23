from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlmodel import Session, select

from app.db import get_session
from app.domain.adapters import AdapterError
from app.domain.comparator import MatchStatus
from app.models import (
    MatchFieldDiff,
    MatchRecord,
    ReconciliationRun,
    Resolution,
    SourceSystem,
    Transaction,
    TransactionVersion,
    UploadedFile,
)
from app.schemas import (
    FileOut,
    HistoryOut,
    ManualMatchIn,
    MatchOut,
    NoPairIn,
    ResolutionOut,
    RunOut,
    SourceOut,
    TransactionOut,
    UploadOut,
    VersionOut,
)
from app.services import ingestion, reconciliation, resolution

router = APIRouter(prefix="/api")


@router.get("/sources", response_model=list[SourceOut])
def list_sources(session: Session = Depends(get_session)):
    rows = session.exec(select(SourceSystem).order_by(SourceSystem.code)).all()
    return [SourceOut(code=r.code, name=r.name) for r in rows]


@router.post("/files", response_model=UploadOut)
async def upload_file(
    source_code: str = Form(...),
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
):
    content = await file.read()
    try:
        result = ingestion.ingest_file(
            session, source_code, file.filename or "upload.csv", content
        )
    except AdapterError as error:
        raise HTTPException(status_code=422, detail=str(error))

    if result.duplicate:
        seen_at = result.file.uploaded_at.strftime("%d %b %Y %H:%M")
        message = (
            f"Identical to {result.file.filename}, uploaded {seen_at} UTC. "
            "Nothing changed."
        )
    else:
        message = (
            f"{result.created} new, {result.updated} corrected, "
            f"{result.unchanged} unchanged."
        )
    return UploadOut(
        duplicate=result.duplicate,
        message=message,
        created=result.created,
        updated=result.updated,
        unchanged=result.unchanged,
        changed_references=result.changed_references,
        file=FileOut.of(result.file),
    )


@router.get("/files", response_model=list[FileOut])
def list_files(session: Session = Depends(get_session)):
    rows = session.exec(
        select(UploadedFile).order_by(UploadedFile.uploaded_at.desc())
    ).all()
    return [FileOut.of(row) for row in rows]


@router.post("/runs", response_model=RunOut)
def create_run(session: Session = Depends(get_session)):
    return RunOut.of(reconciliation.start_run(session))


@router.get("/runs", response_model=list[RunOut])
def list_runs(session: Session = Depends(get_session)):
    rows = session.exec(
        select(ReconciliationRun).order_by(ReconciliationRun.id.desc())
    ).all()
    return [RunOut.of(row) for row in rows]


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: int, session: Session = Depends(get_session)):
    return RunOut.of(_require(session.get(ReconciliationRun, run_id), "run", run_id))


@router.get("/runs/{run_id}/matches", response_model=list[MatchOut])
def list_matches(
    run_id: int,
    status: MatchStatus | None = Query(default=None),
    session: Session = Depends(get_session),
):
    _require(session.get(ReconciliationRun, run_id), "run", run_id)
    statement = select(MatchRecord).where(MatchRecord.run_id == run_id)
    if status is not None:
        statement = statement.where(MatchRecord.status == status.value)
    matches = session.exec(statement.order_by(MatchRecord.id)).all()
    return [_match_out(session, match) for match in matches]


@router.get("/matches/{match_id}", response_model=MatchOut)
def get_match(match_id: int, session: Session = Depends(get_session)):
    match = _require(session.get(MatchRecord, match_id), "match", match_id)
    return _match_out(session, match)


@router.get("/transactions/candidates", response_model=list[TransactionOut])
def list_candidates(
    source_code: str = Query(...),
    search: str | None = Query(default=None),
    run_id: int | None = Query(default=None),
    session: Session = Depends(get_session),
):
    rows = resolution.unresolved_candidates(
        session, source_code.upper(), search, run_id
    )
    return [TransactionOut.of(row) for row in rows]


@router.get("/transactions/{transaction_id}/history", response_model=HistoryOut)
def get_history(transaction_id: int, session: Session = Depends(get_session)):
    transaction = _require(
        session.get(Transaction, transaction_id), "transaction", transaction_id
    )
    versions = session.exec(
        select(TransactionVersion)
        .where(TransactionVersion.transaction_id == transaction_id)
        .order_by(TransactionVersion.version.desc())
    ).all()
    return HistoryOut(
        transaction=TransactionOut.of(transaction),
        versions=[VersionOut.of(v) for v in versions],
    )


@router.get("/resolutions", response_model=list[ResolutionOut])
def list_resolutions(session: Session = Depends(get_session)):
    rows = session.exec(select(Resolution).order_by(Resolution.id.desc())).all()
    return [
        ResolutionOut.of(
            row,
            _optional(session, row.ledger_transaction_id),
            _optional(session, row.statement_transaction_id),
        )
        for row in rows
    ]


@router.post("/resolutions/manual-match", response_model=ResolutionOut)
def create_manual_match(body: ManualMatchIn, session: Session = Depends(get_session)):
    try:
        record = resolution.manual_match(
            session,
            body.ledger_transaction_id,
            body.statement_transaction_id,
            body.note,
        )
    except resolution.ResolutionError as error:
        raise HTTPException(status_code=409, detail=str(error))
    return ResolutionOut.of(
        record,
        _optional(session, record.ledger_transaction_id),
        _optional(session, record.statement_transaction_id),
    )


@router.post("/resolutions/no-pair", response_model=ResolutionOut)
def create_no_pair(body: NoPairIn, session: Session = Depends(get_session)):
    try:
        record = resolution.accept_no_pair(session, body.transaction_id, body.note)
    except resolution.ResolutionError as error:
        raise HTTPException(status_code=409, detail=str(error))
    return ResolutionOut.of(
        record,
        _optional(session, record.ledger_transaction_id),
        _optional(session, record.statement_transaction_id),
    )


def _match_out(session: Session, match: MatchRecord) -> MatchOut:
    differences = session.exec(
        select(MatchFieldDiff)
        .where(MatchFieldDiff.match_id == match.id)
        .order_by(MatchFieldDiff.id)
    ).all()
    return MatchOut.of(
        match,
        _optional(session, match.ledger_transaction_id),
        _optional(session, match.statement_transaction_id),
        differences,
    )


def _optional(session: Session, transaction_id: int | None) -> Transaction | None:
    return session.get(Transaction, transaction_id) if transaction_id else None


def _require(row, what: str, identifier: int):
    if row is None:
        raise HTTPException(status_code=404, detail=f"{what} {identifier} not found")
    return row
