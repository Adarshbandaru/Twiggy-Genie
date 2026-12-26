import os
from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import settings


class Base(DeclarativeBase):
    pass


_db_url = settings.effective_database_url()
_is_serverless = os.getenv("VERCEL") == "1"

if _is_serverless:
    # In serverless (Vercel + Neon pooler), avoid holding idle pooled sockets across frozen invocations.
    engine = create_engine(_db_url, poolclass=NullPool, pool_pre_ping=True, future=True)
else:
    engine = create_engine(_db_url, pool_pre_ping=True, future=True)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
