
import json
import aio_pika

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Inventory, ProcessedEvent


async def consume_order_events():
    connection = await aio_pika.connect_robust(
        settings.RABBITMQ_URL
    )

    async with connection:
        channel = await connection.channel()

        # Main fanout exchange
        exchange = await channel.declare_exchange(
            settings.EXCHANGE_NAME,
            aio_pika.ExchangeType.FANOUT,
            durable=True
        )

        # Main Inventory queue
        queue = await channel.declare_queue(
            settings.QUEUE_NAME,
            durable=True
        )

        await queue.bind(exchange)

        # Dedicated exchange for retry messages
        retry_exchange = await channel.declare_exchange(
            "inventory_retry_exchange",
            aio_pika.ExchangeType.DIRECT,
            durable=True
        )

        # Exchange that returns expired retry messages
        retry_return_exchange = await channel.declare_exchange(
            "inventory_retry_return",
            aio_pika.ExchangeType.DIRECT,
            durable=True
        )

        # Bind only the Inventory queue to the retry return exchange
        await queue.bind(
            retry_return_exchange,
            routing_key="inventory_events"
        )

        # Dead Letter Exchange
        dlx = await channel.declare_exchange(
            "inventory_dlx",
            aio_pika.ExchangeType.DIRECT,
            durable=True
        )

        # Dead Letter Queue
        dead_queue = await channel.declare_queue(
            "inventory_dead_letter",
            durable=True
        )

        await dead_queue.bind(
            dlx,
            routing_key="inventory_dead"
        )

        # Retry queue: wait 10 seconds, then return to Inventory
        retry_queue = await channel.declare_queue(
            "inventory_retry",
            durable=True,
            arguments={
                "x-message-ttl": 10000,
                "x-dead-letter-exchange": "inventory_retry_return",
                "x-dead-letter-routing-key": "inventory_events"
            }
        )

        await retry_queue.bind(
            retry_exchange,
            routing_key="inventory_retry"
        )

        print(
            "Inventory Service is waiting for order events...",
            flush=True
        )

        async with queue.iterator() as queue_iter:
            async for message in queue_iter:

                # Requeue the original if publishing a retry fails
                async with message.process(requeue=True):

                    db: Session | None = None
                    event_id = "unknown"

                    try:
                        event = json.loads(message.body.decode())

                        if not isinstance(event, dict):
                            raise ValueError("Invalid event format")

                        if event.get("event_type") != "OrderCreated":
                            continue

                        event_id = event.get("event_id", "unknown")

                        if event_id == "unknown":
                            raise ValueError("Missing event_id")

                        db = SessionLocal()

                        # Idempotency check
                        existing_event = db.query(
                            ProcessedEvent
                        ).filter(
                            ProcessedEvent.event_id == event_id
                        ).first()

                        if existing_event:
                            print(
                                f"Duplicate event ignored: {event_id}",
                                flush=True
                            )
                            continue

                        product_id = event["product_id"]
                        quantity = event["quantity"]

                        inventory = db.query(Inventory).filter(
                            Inventory.product_id == product_id
                        ).first()

                        if not inventory:
                            raise ValueError(
                                f"Inventory not found for product {product_id}"
                            )

                        available_stock = (
                            inventory.stock_quantity -
                            inventory.reserved_quantity
                        )

                        if available_stock < quantity:
                            raise ValueError(
                                f"Insufficient stock for product {product_id}"
                            )

                        # Reserve stock
                        inventory.reserved_quantity += quantity

                        # Record processed event
                        db.add(
                            ProcessedEvent(event_id=event_id)
                        )

                        # Save both changes in one transaction
                        db.commit()

                        print(
                            f"Stock reserved for product {product_id}: "
                            f"{quantity} units. Order ID: {event['order_id']}",
                            flush=True
                        )

                    except Exception as error:
                        if db:
                            db.rollback()

                        headers = dict(message.headers or {})

                        try:
                            retry_count = int(
                                headers.get("x-retry-count", 0)
                            )
                        except (TypeError, ValueError):
                            retry_count = 0

                        print(
                            f"Processing failed for {event_id}: {error}",
                            flush=True
                        )

                        if retry_count < 3:

                            headers["x-retry-count"] = retry_count + 1

                            retry_message = aio_pika.Message(
                                body=message.body,
                                headers=headers,
                                content_type="application/json",
                                delivery_mode=(
                                    aio_pika.DeliveryMode.PERSISTENT
                                )
                            )

                            await retry_exchange.publish(
                                retry_message,
                                routing_key="inventory_retry"
                            )

                            print(
                                f"Event {event_id} sent for retry "
                                f"{retry_count + 1}/3",
                                flush=True
                            )

                        else:
                            dead_message = aio_pika.Message(
                                body=message.body,
                                headers=headers,
                                content_type="application/json",
                                delivery_mode=(
                                    aio_pika.DeliveryMode.PERSISTENT
                                )
                            )

                            await dlx.publish(
                                dead_message,
                                routing_key="inventory_dead"
                            )

                            print(
                                f"Event {event_id} moved to Dead Letter Queue",
                                flush=True
                            )

                    finally:
                        if db:
                            db.close()
