import asyncio

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(monkeypatch):
    # Prevent the real RabbitMQ consumer from starting.
    async def fake_consumer():
        await asyncio.Event().wait()

    monkeypatch.setattr(
        "app.main.consume_messages",
        fake_consumer,
    )

    with TestClient(app) as test_client:
        yield test_client
