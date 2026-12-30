
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

# Configure an isolated SQLite database before importing the application.
fd, database_path = tempfile.mkstemp(suffix=".db")
os.close(fd)

os.environ["DATABASE_URL"] = URL.create(
    "sqlite",
    database=database_path
).render_as_string(hide_password=False)

from app.database import Base, engine, SessionLocal
from app.main import app, get_db


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    Base.metadata.create_all(bind=engine)

    yield

    Base.metadata.drop_all(bind=engine)
    engine.dispose()

    if Path(database_path).exists():
        Path(database_path).unlink()


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
