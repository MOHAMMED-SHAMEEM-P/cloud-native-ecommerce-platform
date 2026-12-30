
import asyncio
import json
import os
import aio_pika


async def main():
    connection = await aio_pika.connect_robust(
        os.environ["RABBITMQ_URL"]
    )

    async with connection:
        channel = await connection.channel()

        queue = await channel.declare_queue(
            "order_events",
            durable=True
        )

        message = {
            "order_id": 102,
            "user_id": 1
        }

        await channel.default_exchange.publish(
            aio_pika.Message(
                body=json.dumps(message).encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT
            ),
            routing_key=queue.name
        )

        print("Test order event published successfully!")


asyncio.run(main())
