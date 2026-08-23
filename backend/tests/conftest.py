from pathlib import Path

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import seed_sources

SAMPLE_DATA = Path(__file__).resolve().parents[1] / "sample_data"


@pytest.fixture()
def engine():
    # StaticPool keeps the one in-memory database alive across threads, which
    # the API tests need because the test client serves requests on its own.
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


@pytest.fixture()
def session(engine):
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        seed_sources(session)
        session.commit()
        yield session


@pytest.fixture()
def sample():
    def read(name: str) -> bytes:
        return (SAMPLE_DATA / name).read_bytes()

    return read
