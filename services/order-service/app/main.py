
from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    status
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
import httpx

from app.database import Base, engine, get_db
from app.models import Order
from app.schemas import OrderCreate, OrderResponse
from app.publisher import publish_order_created
from app.config import settings


# Create database tables
Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="Order Service",
    version="2.0.0"
)


# Extract Bearer token from incoming requests
bearer_scheme = HTTPBearer(auto_error=False)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "order-service"
    }


# Validate customer through User Service
async def get_customer_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)
):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is required"
        )

    token = credentials.credentials

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{settings.USER_SERVICE_URL}/users/me",
                headers={
                    "Authorization": f"Bearer {token}"
                }
            )

    except httpx.RequestError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="User Service is unavailable"
        )

    if response.status_code == 401:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token"
        )

    if response.status_code == 403:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not authorized"
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to validate customer with User Service"
        )

    try:
        customer = response.json()
        return int(customer["id"])

    except (ValueError, TypeError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid customer information received"
        )


# Retrieve actual product information from Product Service
async def get_product_price(product_id: int) -> float:

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{settings.PRODUCT_SERVICE_URL}/products/{product_id}"
            )

    except httpx.RequestError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Product Service is unavailable"
        )

    if response.status_code == 404:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found"
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve product information"
        )

    try:
        product = response.json()
        return float(product["price"])

    except (ValueError, TypeError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid product information received"
        )


# Create a new order
@app.post(
    "/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_order(
    order_data: OrderCreate,
    customer_id: int = Depends(get_customer_id),
    db: Session = Depends(get_db)
):

    # Get actual product price
    product_price = await get_product_price(
        order_data.product_id
    )

    # Calculate total price
    total_price = product_price * order_data.quantity

    # Create order
    new_order = Order(
        user_id=customer_id,
        product_id=order_data.product_id,
        quantity=order_data.quantity,
        total_price=total_price,
        status="pending"
    )

    db.add(new_order)
    db.commit()
    db.refresh(new_order)

    # Publish OrderCreated event to RabbitMQ
    await publish_order_created(new_order)

    return new_order


# Get orders belonging to the authenticated customer
@app.get(
    "/orders",
    response_model=list[OrderResponse]
)
async def get_orders(
    customer_id: int = Depends(get_customer_id),
    db: Session = Depends(get_db)
):
    return db.query(Order).filter(
        Order.user_id == customer_id
    ).all()


# Get a specific order belonging to the authenticated customer
@app.get(
    "/orders/{order_id}",
    response_model=OrderResponse
)
async def get_order(
    order_id: int,
    customer_id: int = Depends(get_customer_id),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == customer_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )

    return order
