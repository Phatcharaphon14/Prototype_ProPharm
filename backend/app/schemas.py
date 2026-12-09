"""Request bodies for the HTTP API."""
from pydantic import BaseModel, Field


class BasketItem(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1)


class BasketCheckIn(BaseModel):
    member_id: str | None = None
    items: list[BasketItem] = Field(min_length=1, max_length=30)


class DispenseIn(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1)
    member_id: str | None = None
    dispensed_by: str | None = Field(default=None, max_length=80)
    searched_ingredient_id: str | None = None
    mode: str = "profit"
    unit: str = "all"
    exp: str = "all"
    rank: int | None = None
    score: float | None = None
    note: str | None = Field(default=None, max_length=500)


class BatchItem(BasketItem):
    role: str = Field(default="main", pattern="^(main|addon|manual)$")
    rank: int | None = None
    score: float | None = None
    searched_ingredient_id: str | None = None
    mode: str = "profit"
    unit: str = "all"
    exp: str = "all"


class BatchDispenseIn(BaseModel):
    member_id: str | None = None
    dispensed_by: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=500)
    items: list[BatchItem] = Field(min_length=1, max_length=30)
