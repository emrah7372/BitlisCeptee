from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    skip: int
    limit: int


class StatusUpdateRequest(BaseModel):
    is_active: bool = Field(description="true = activate, false = deactivate")
