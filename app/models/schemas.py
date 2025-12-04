"""Pydantic schemas for API requests and responses"""
from pydantic import BaseModel
from typing import Optional


class ItemCreate(BaseModel):
    """Schema for creating an item"""
    name: str
    description: Optional[str] = None
    value: int


class ItemResponse(BaseModel):
    """Schema for item response"""
    id: int
    name: str
    description: Optional[str]
    value: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True

