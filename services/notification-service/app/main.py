from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.consumer import consume_messages


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio

    consumer_task = asyncio.create_task(consume_messages())

    yield

    consumer_task.cancel()


app = FastAPI(
    title="Notification Service",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "notification-service"
    }