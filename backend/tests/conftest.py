from collections.abc import Generator
import pytest
from sqlalchemy.orm import Session

from app.db import SessionLocal


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
