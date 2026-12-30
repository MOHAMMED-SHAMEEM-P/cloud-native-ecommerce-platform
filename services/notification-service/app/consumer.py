
import json
import aio_pika

from app.config import settings


async def consume_messages():
    connection = await aio_pika.connect_robust(
        settings.RABBITMQ_URL
    )

    async with connection:
        channel = await connection.channel()

        # Declare the fanout exchange
        exchange = await channel.declare_exchange(
            settings.EXCHANGE_NAME,
            aio_pika.ExchangeType.FANOUT,
            durable=True
        )

        # Create Notification Service's own queue
        queue = await channel.declare_queue(
            settings.QUEUE_NAME,
            durable=True
        )

        # Bind queue to the exchange
        await queue.bind(exchange)

        print(
            "Notification Service is waiting for order events...",
            flush=True
        )

        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                async with message.process():
                    event = json.loads(message.body.decode())

                    if event.get("event_type") != "OrderCreated":
                        continue

                    print("New Order Event Received!", flush=True)
                    print(f"Order ID: {event['order_id']}", flush=True)
                    print(f"User ID: {event['user_id']}", flush=True)
                    print(
                        "Notification: Your order has been placed successfully!",
                        flush=True
                    )
