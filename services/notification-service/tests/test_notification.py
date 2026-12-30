import asyncio
import json

from app.consumer import consume_messages


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "notification-service",
    }


# Mock RabbitMQ message and connection objects.

class FakeMessage:
    def __init__(self, event):
        self.body = json.dumps(event).encode()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def process(self):
        return self


class FakeQueueIterator:
    def __init__(self, messages):
        self.messages = messages

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def __aiter__(self):
        return self.iterate_messages()

    async def iterate_messages(self):
        for message in self.messages:
            yield message


class FakeQueue:
    def __init__(self, messages):
        self.messages = messages
        self.bound_exchange = None

    def iterator(self):
        return FakeQueueIterator(self.messages)

    async def bind(self, exchange):
        self.bound_exchange = exchange


class FakeChannel:
    def __init__(self, queue):
        self.queue = queue
        self.exchange = object()

    async def declare_exchange(self, name, exchange_type, durable):
        assert name == "order_events_exchange"
        assert durable is True
        return self.exchange

    async def declare_queue(self, name, durable):
        assert name == "order_events"
        assert durable is True
        return self.queue


class FakeConnection:
    def __init__(self, channel):
        self.fake_channel = channel

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def channel(self):
        return self.fake_channel


def run_consumer_test(monkeypatch, events):
    messages = [FakeMessage(event) for event in events]

    queue = FakeQueue(messages)
    channel = FakeChannel(queue)
    connection = FakeConnection(channel)

    async def fake_connect_robust(url):
        assert url
        return connection

    monkeypatch.setattr(
        "app.consumer.aio_pika.connect_robust",
        fake_connect_robust,
    )

    asyncio.run(consume_messages())

    assert queue.bound_exchange is channel.exchange


def test_consumer_processes_order_created_event(monkeypatch, capsys):
    event = {
        "event_type": "OrderCreated",
        "event_id": "test-order-event-1",
        "order_id": 101,
        "user_id": 5,
        "product_id": 2,
        "quantity": 2,
        "total_price": 130000,
    }

    run_consumer_test(monkeypatch, [event])

    output = capsys.readouterr().out

    assert "New Order Event Received!" in output
    assert "Order ID: 101" in output
    assert "User ID: 5" in output
    assert "Your order has been placed successfully!" in output


def test_consumer_ignores_unrelated_event(monkeypatch, capsys):
    event = {
        "event_type": "ProductUpdated",
        "event_id": "test-product-event-1",
        "product_id": 2,
    }

    run_consumer_test(monkeypatch, [event])

    output = capsys.readouterr().out

    assert "New Order Event Received!" not in output
    assert "Notification:" not in output