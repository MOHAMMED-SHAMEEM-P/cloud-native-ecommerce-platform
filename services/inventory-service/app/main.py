

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import Inventory, ProcessedEvent
from app.schemas import (
    InventoryCreate,
    InventoryUpdate,
    InventoryResponse
)
from app.consumer import consume_order_events


# Create database tables
Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start RabbitMQ consumer in the background
    consumer_task = asyncio.create_task(consume_order_events())

    yield

    # Stop consumer gracefully during shutdown
    consumer_task.cancel()

    try:
        await consumer_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Inventory Service",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "inventory-service"
    }


# Create inventory
@app.post(
    "/inventory",
    response_model=InventoryResponse,
    status_code=status.HTTP_201_CREATED
)
def create_inventory(
    inventory_data: InventoryCreate,
    db: Session = Depends(get_db)
):
    existing_inventory = db.query(Inventory).filter(
        Inventory.product_id == inventory_data.product_id
    ).first()

    if existing_inventory:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inventory already exists for this product"
        )

    new_inventory = Inventory(
        product_id=inventory_data.product_id,
        stock_quantity=inventory_data.stock_quantity
    )

    db.add(new_inventory)
    db.commit()
    db.refresh(new_inventory)

    return new_inventory


# Get all inventory records
@app.get("/inventory", response_model=list[InventoryResponse])
def get_all_inventory(db: Session = Depends(get_db)):
    return db.query(Inventory).all()


# Get inventory by product ID
@app.get(
    "/inventory/{product_id}",
    response_model=InventoryResponse
)
def get_inventory(
    product_id: int,
    db: Session = Depends(get_db)
):
    inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id
    ).first()

    if not inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory not found"
        )

    return inventory


# Update stock quantity
@app.put(
    "/inventory/{product_id}",
    response_model=InventoryResponse
)
def update_inventory(
    product_id: int,
    inventory_data: InventoryUpdate,
    db: Session = Depends(get_db)
):
    inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id
    ).first()

    if not inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory not found"
        )

    if inventory_data.stock_quantity < inventory.reserved_quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stock cannot be lower than reserved quantity"
        )

    inventory.stock_quantity = inventory_data.stock_quantity

    db.commit()
    db.refresh(inventory)

    return inventory
