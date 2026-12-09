from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from core.config import settings
from core.base import Base


database_url = make_url(settings.DATABASE_URL)
if database_url.drivername in {"postgres", "postgresql"}:
    database_url = database_url.set(drivername="postgresql+psycopg")
else:
    raise RuntimeError("DATABASE_URL must use PostgreSQL.")

engine = create_engine(database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def initialize_database() -> None:
    from app.models.model import ChatMessageRecord, ChatThread, User

    _ = (ChatMessageRecord, ChatThread, User)
    Base.metadata.create_all(bind=engine)