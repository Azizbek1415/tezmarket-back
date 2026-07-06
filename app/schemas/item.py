from datetime import datetime
from typing import Optional, Any
from uuid import UUID

from pydantic import BaseModel, Field


class ItemCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: Optional[str] = None
    status: str = Field(default="active", max_length=50)
    extra_data: Optional[dict[str, Any]] = None


class ItemUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    content: Optional[str] = None
    status: Optional[str] = Field(default=None, max_length=50)
    extra_data: Optional[dict[str, Any]] = None


class ItemResponse(BaseModel):
    id: UUID
    title: str
    content: Optional[str] = None
    status: str
    extra_data: Optional[dict[str, Any]] = None
    is_deleted: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
