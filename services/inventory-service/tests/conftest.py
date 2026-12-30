import asyncio
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

# Use a separate temporary SQLite database for tests.
fd, database_path = tempfile.mkstemp(suffix=".db")
os.close(fd)

os.environ["DATABASE_URL"] = f"sqlite:///{database_path}"

# Import application only after setting the test database URL.
from app.database import Base, engine, get_db
from app.main import app


TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


@pytest.fixture
def client(monkeypatch):
    # Start each test with an empty database.
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    # Prevent the real RabbitMQ consumer from starting.
    async def fake_consumer():
        await asyncio.Event().wait()

    monkeypatch.setattr(
        "app.main.consume_order_events",
        fake_consumer,
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_database():
    yield

    Base.metadata.drop_all(bind=engine)
    engine.dispose()

    if Path(database_path).exists():
        Path(database_path).unlink()