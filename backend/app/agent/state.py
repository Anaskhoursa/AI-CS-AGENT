# backend/app/agent/state.py
from typing import Literal, TypedDict


IntentName = Literal[
    "greeting_smalltalk",
    "general_info",
    "order_tracking",
    "return_refund_request",
    "product_complaint",
    "create_ticket",
    "human_escalation",
    "unknown_unsupported",
]


class IntentDecision(TypedDict):
    intent: IntentName
    resolution_type: Literal["return", "refund", "both", "none"]
    language: Literal["en", "fr", "darija"]
    confidence: float
    order_code: str
    summary: str


class AgentState(TypedDict):
    user_id: int
    user_role: str
    message: str
    intent_decision: IntentDecision | None
    rag_context: str | None
    citations: list[dict]
    tool_output: str | None
    action_status: str | None
    pending_approval_id: int | None
    escalated_to_human: bool
    final_response: str