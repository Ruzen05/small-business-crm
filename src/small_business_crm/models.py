"""Pydantic domain models for CRM customers, orders, follow-ups, and notes."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, Field

CustomerStage = Literal["lead", "active", "vip", "inactive"]
OrderStatus = Literal["pending", "paid", "fulfilled", "cancelled"]
Priority = Literal["low", "medium", "high"]


class Customer(BaseModel):
    """Customer profile and computed lifetime spending metrics."""

    id: int | None = None
    name: str
    email: str
    phone: str = ""
    company: str = ""
    stage: CustomerStage = "lead"
    tags: list[str] = Field(default_factory=list)
    total_spent: float = 0.0
    order_count: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Order(BaseModel):
    """Customer order with item summary and payment status."""

    id: int | None = None
    customer_id: int
    order_number: str
    description: str
    amount: float = Field(gt=0.0)
    status: OrderStatus = "paid"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class FollowUp(BaseModel):
    """Scheduled sales/support reminder linked to a customer."""

    id: int | None = None
    customer_id: int
    title: str
    due_date: date
    priority: Priority = "medium"
    completed: bool = False


class CustomerNote(BaseModel):
    """Timestamped interaction note (call, email, meeting)."""

    id: int | None = None
    customer_id: int
    channel: Literal["call", "email", "meeting", "internal"] = "internal"
    body: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CustomerProfile360(BaseModel):
    """Full 360-degree view aggregating customer, orders, follow-ups, and notes."""

    customer: Customer
    orders: list[Order]
    followups: list[FollowUp]
    notes: list[CustomerNote]
