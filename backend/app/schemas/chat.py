from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.domain import MessageSenderEnum


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: str
    user_id: int
    sender: MessageSenderEnum
    content: str
    language: str | None
    intent: str | None
    action_status: str | None
    pending_approval_id: int | None
    escalated_to_human: bool
    created_at: datetime


class ConversationSummaryOut(BaseModel):
    conversation_id: str
    user_id: int
    last_message_at: datetime
    message_count: int
