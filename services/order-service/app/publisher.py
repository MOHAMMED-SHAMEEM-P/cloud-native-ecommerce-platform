

import json
import aio_pika

from app.config import settings


async def publish_order_created(order):
    connection = await aio_pika.connect_robust(
        settings.RABBITMQ_URL
    )

    async with connection:
        channel = await connection.channel()

        # Declare a durable fanout exchange
        exchange = await channel.declare_exchange(
            settings.EXCHANGE_NAME,
            aio_pika.ExchangeType.FANOUT,
            durable=True
        )

        # Create order event with a unique event ID
        event = {
            "event_id": f"order-created-{order.id}",
            "event_type": "OrderCreated",
            "order_id": order.id,
            "user_id": order.user_id,
            "product_id": order.product_id,
            "quantity": order.quantity,
            "total_price": order.total_price
        }

        # Create a persistent RabbitMQ message
        message = aio_pika.Message(
            body=json.dumps(event).encode(),
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT
        )

        # Publish event to fanout exchange
        await exchange.publish(
            message,
            routing_key=""
        )

        print(
            f"OrderCreated event published for order {order.id}",
            flush=True
        )
