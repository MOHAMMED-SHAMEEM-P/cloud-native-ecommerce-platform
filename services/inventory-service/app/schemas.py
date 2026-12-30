
from pydantic import BaseModel, Field
from datetime import datetime


class InventoryCreate(BaseModel):
    product_id: int = Field(gt=0)
    stock_quantity: int = Field(ge=0)


class InventoryUpdate(BaseModel):
    stock_quantity: int = Field(ge=0)


class InventoryResponse(BaseModel):
    id: int
    product_id: int
    stock_quantity: int
    reserved_quantity: int
    updated_at: datetime

    model_config = {"from_attributes": True}
