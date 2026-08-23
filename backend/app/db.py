from collections.abc import Iterator

from sqlmodel import Session, SQLModel, create_engine, select

from app.config import settings
from app.domain.adapters import ADAPTERS
from app.models import SourceSystem

connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)
engine = create_engine(settings.database_url, connect_args=connect_args)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        seed_sources(session)
        session.commit()


def seed_sources(session: Session) -> None:
    """The registered adapters are the source systems we accept files from."""
    known = set(session.exec(select(SourceSystem.code)).all())
    for code, adapter in ADAPTERS.items():
        if code not in known:
            session.add(SourceSystem(code=code, name=adapter.label))


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
