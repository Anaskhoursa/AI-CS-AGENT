from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.domain import ApprovalStatusEnum, OrderStatusEnum


class ApprovalItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_code: str
    user_id: int
    reason: str
    amount_mad: float
    status: ApprovalStatusEnum
    reviewed_by: str | None
    created_at: datetime


class ApprovalDecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    reviewed_by: str | None = Field(default=None, max_length=255)
    note: str | None = Field(default=None, max_length=500)


class ApprovalDecisionOut(BaseModel):
    approval: ApprovalItemOut
    order_status: OrderStatusEnum | None
    message: str


class BulkApprovalDecisionIn(BaseModel):
    approval_ids: list[int] = Field(..., min_length=1, max_length=50)
    decision: Literal["approve", "reject"]
    reviewed_by: str | None = Field(default=None, max_length=255)
    note: str | None = Field(default=None, max_length=500)


class BulkApprovalDecisionOut(BaseModel):
    processed: list[ApprovalDecisionOut]
    errors: list[dict]
    total_requested: int
    total_succeeded: int
    total_failed: int


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_code: str
    user_id: int
    order_code: str | None
    subject: str
    description: str
    status: str
    created_at: datetime


class TicketUpdateIn(BaseModel):
    status: Literal["open", "in_progress", "escalated", "resolved", "closed"]
    resolution_note: str | None = Field(default=None, max_length=1000)


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_code: str
    user_id: int
    item_summary: str
    amount_mad: float
    status: OrderStatusEnum
    city: str
    created_at: datetime


class OrderUpdateIn(BaseModel):
    status: OrderStatusEnum | None = None
    city: str | None = Field(default=None, min_length=2, max_length=100)


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: str
    action: str
    target_resource: str
    details: str
    created_at: datetime
