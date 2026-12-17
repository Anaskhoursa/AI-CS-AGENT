from datetime import datetime
from uuid import uuid4
from fastapi import Depends, FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.agent.graph import build_support_graph
from app.api.deps import TokenClaims, get_current_user
from app.api.routes.admin import router as admin_router
from app.api.routes.auth import router as auth_router
from app.db.postgres import get_db_session
from app.models.domain import Message, MessageSenderEnum
from app.schemas.chat import ChatMessageOut, ConversationSummaryOut
from app.api.rate_limit import rate_limit_chat

app = FastAPI(title="Atlas E-Commerce Support Agent API", version="0.6.0")
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(admin_router)
support_graph = build_support_graph()


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=64)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/chat/conversations", response_model=list[ConversationSummaryOut])
async def list_conversations(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: TokenClaims = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(
            Message.conversation_id,
            func.min(Message.user_id).label("user_id"),
            func.max(Message.created_at).label("last_message_at"),
            func.count(Message.id).label("message_count"),
        )
        .group_by(Message.conversation_id)
        .order_by(desc("last_message_at"))
        .limit(limit)
    )
    if current_user.role.lower() != "admin":
        stmt = stmt.where(Message.user_id == current_user.user_id)

    rows = (await db.execute(stmt)).all()
    return [
        ConversationSummaryOut(
            conversation_id=r.conversation_id,
            user_id=r.user_id,
            last_message_at=r.last_message_at,
            message_count=r.message_count,
        )
        for r in rows
    ]


@app.get("/chat/history/{conversation_id}", response_model=list[ChatMessageOut])
async def get_chat_history(
    conversation_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: TokenClaims = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    cleaned_id = conversation_id.strip()
    if not cleaned_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid conversation_id.",
        )

    # First verify whether the conversation exists at all
    owner_user_id = await db.scalar(
        select(Message.user_id)
        .where(Message.conversation_id == cleaned_id)
        .order_by(asc(Message.id))
        .limit(1)
    )
    if owner_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    if current_user.role.lower() != "admin" and owner_user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this conversation.",
        )

    stmt = (
        select(Message)
        .where(Message.conversation_id == cleaned_id)
        .order_by(asc(Message.created_at), asc(Message.id))
        .limit(limit)
    )
    messages = list((await db.scalars(stmt)).all())
    return [ChatMessageOut.model_validate(m) for m in messages]


@app.post("/chat")
async def chat(
    req: ChatRequest,
    current_user: TokenClaims = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    _: None = Depends(rate_limit_chat),
):
    conv_id = (
        req.conversation_id.strip()
        if req.conversation_id and req.conversation_id.strip()
        else str(uuid4())
    )

    user_msg = Message(
        conversation_id=conv_id,
        user_id=current_user.user_id,
        sender=MessageSenderEnum.USER,
        content=req.message,
    )
    db.add(user_msg)
    await db.commit()
    await db.refresh(user_msg)

    result = await support_graph.ainvoke(
        {
            "user_id": current_user.user_id,
            "user_role": current_user.role,
            "message": req.message,
            "intent_decision": None,
            "rag_context": None,
            "citations": [],
            "tool_output": None,
            "action_status": None,
            "pending_approval_id": None,
            "escalated_to_human": False,
            "final_response": "",
        }
    )

    intent_info = result.get("intent_decision") or {}
    final_text = result.get("final_response") or ""
    action_status = result.get("action_status")
    pending_approval_id = result.get("pending_approval_id")
    escalated = bool(result.get("escalated_to_human", False))

    assistant_msg = Message(
        conversation_id=conv_id,
        user_id=current_user.user_id,
        sender=MessageSenderEnum.ASSISTANT,
        content=final_text,
        language=intent_info.get("language"),
        intent=intent_info.get("intent"),
        action_status=action_status,
        pending_approval_id=pending_approval_id,
        escalated_to_human=escalated,
    )
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(assistant_msg)

    return {
        "conversation_id": conv_id,
        "user_message_id": user_msg.id,
        "assistant_message_id": assistant_msg.id,
        "intent": intent_info,
        "action_status": action_status,
        "pending_approval_id": pending_approval_id,
        "escalated_to_human": escalated,
        "citations": result.get("citations", []),
        "response": final_text,
    }