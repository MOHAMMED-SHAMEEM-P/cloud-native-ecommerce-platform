


from sqlalchemy import Column, Integer, DateTime, String
from sqlalchemy.sql import func

from app.database import Base


class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(Integer, unique=True, nullable=False, index=True)

    stock_quantity = Column(Integer, nullable=False, default=0)

    reserved_quantity = Column(Integer, nullable=False, default=0)

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )


class ProcessedEvent(Base):
    __tablename__ = "processed_events"

    id = Column(Integer, primary_key=True, index=True)

    event_id = Column(String(100), unique=True, nullable=False, index=True)

    processed_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
