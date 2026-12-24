from decimal import ROUND_HALF_UP, Decimal
from math import ceil
from typing import Annotated, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, PlainSerializer

T = TypeVar("T")

QUANT_2DP = Decimal("0.01")


def round_money(value: Decimal) -> Decimal:
    """Round monetary Decimal consistently using ROUND_HALF_UP to 2 decimal places."""
    return value.quantize(QUANT_2DP, rounding=ROUND_HALF_UP)


def serialize_decimal(value: Decimal) -> str:
    """Serialize monetary Decimal as a fixed-scale decimal string in JSON."""
    return f"{round_money(value):.2f}"


MoneyDecimal = Annotated[
    Decimal,
    PlainSerializer(serialize_decimal, return_type=str, when_used="json"),
]


class PaginationParams:
    """Standardised pagination query parameters (default 20, max 100)."""

    def __init__(
        self,
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def create(
        cls,
        *,
        items: list[T],
        total: int,
        page: int,
        page_size: int,
    ) -> "PaginatedResponse[T]":
        total_pages = ceil(total / page_size) if total > 0 else 0
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
