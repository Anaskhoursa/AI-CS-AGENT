from uuid import uuid4
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from sqlalchemy import desc, select
from app.agent.state import AgentState, IntentDecision
from app.core.config import settings
from app.db.postgres import AsyncSessionLocal
from app.models.domain import (
    ApprovalStatusEnum,
    AuditLog,
    Order,
    RefundApproval,
    Ticket,
)
from app.rag.generator import generate_cited_answer
from app.rag.qdrant_rag import QdrantHybridRAG
import logging
logger = logging.getLogger(__name__)

_rag_instance: QdrantHybridRAG | None = None

def _qdrant_reachable() -> bool:
    """Lightweight liveness probe for Qdrant."""
    try:
        import urllib.request
        with urllib.request.urlopen(f"{settings.QDRANT_URL}/healthz", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def get_rag() -> QdrantHybridRAG:
    global _rag_instance
    if _rag_instance is None:
        if not _qdrant_reachable():
            raise RuntimeError(f"Qdrant not reachable at {settings.QDRANT_URL}")
        _rag_instance = QdrantHybridRAG()
        _rag_instance.ensure_collection()
    return _rag_instance


def get_llm(temperature: float = 0.1) -> ChatGroq:
    return ChatGroq(
        api_key=settings.GROQ_API_KEY,
        model=settings.GROQ_MODEL_NAME,
        temperature=temperature,
    )


def _reset_rag() -> None:
    global _rag_instance
    _rag_instance = None


def _run_rrf_rag(query: str, language: str, top_k: int = 4) -> tuple[str, list[dict]]:
    try:
        rag = get_rag()
        evidence = rag.hybrid_search_rrf(query=query, top_k=top_k)
        cited = generate_cited_answer(question=query, evidence=evidence, language=language)
        citations_payload = [c.model_dump() for c in cited.citations]
        rag_summary = (
            f"has_sufficient_evidence={cited.has_sufficient_evidence}\n"
            f"grounded_policy_answer={cited.answer}"
        )
        return rag_summary, citations_payload
    except Exception as e:
        logger.warning("RAG failed (%s); resetting client and degrading gracefully", e)
        _reset_rag()
        return (
            "has_sufficient_evidence=False\n"
            "grounded_policy_answer=(retrieval unavailable; answering without KB evidence)",
            [],
        )


async def _write_audit_log(
    session, actor_id: str, action: str, target_resource: str, details: str
) -> None:
    session.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            target_resource=target_resource,
            details=details,
        )
    )


async def _find_authorized_order(
    session, user_id: int, user_role: str, order_code: str | None
) -> tuple[Order | None, str | None]:
    """Returns (order, error_reason). Enforces owner isolation unless admin."""
    if order_code and order_code.strip():
        normalized = order_code.strip().upper()
        order = await session.scalar(select(Order).where(Order.order_code == normalized))
        if order is None:
            return None, f"order_not_found:{normalized}"
        if order.user_id != user_id and user_role != "admin":
            return None, f"unauthorized_order_access:{normalized}"
        return order, None

    latest_order = await session.scalar(
        select(Order).where(Order.user_id == user_id).order_by(desc(Order.created_at))
    )
    if latest_order is None:
        return None, "no_orders_for_user"
    return latest_order, None


async def classify_intent(state: AgentState) -> dict:
    llm = get_llm(temperature=0.0).with_structured_output(IntentDecision)
    system_prompt = (
        "You are an intent, resolution-type, and language classifier for an e-commerce support agent.\n"
        "Classify the user message into ONE intent:\n"
        "- general_info: policy questions, shipping, privacy, terms, general info.\n"
        "- order_tracking: checking order status, delivery progress, city, or items.\n"
        "- return_refund_request: returning an item, requesting a refund, or both.\n"
        "- product_complaint: complaints about product quality, defect, or damage.\n"
        "- create_ticket: explicitly asking to open/create a support ticket.\n"
        "- human_escalation: asking for a human agent, manager, or supervisor.\n"
        "- unknown_unsupported: off-topic, unsupported, or unauthorized actions.\n\n"
        "Set resolution_type to 'return', 'refund', 'both' when intent is return_refund_request; else 'none'.\n"
        "Detect language as 'en', 'fr', or 'darija' (Moroccan Darija in Latin/Arabizi or Arabic script).\n"
        "Extract order_code (e.g. ORD-1001) if present. If no order code is mentioned, return an empty string \"\" (never null)."
    )
    decision: IntentDecision = await llm.ainvoke(
        [SystemMessage(content=system_prompt), HumanMessage(content=state["message"])]
    )
    return {"intent_decision": decision}


async def general_info_node(state: AgentState) -> dict:
    lang = (state.get("intent_decision") or {}).get("language", "en")
    rag_text, citations = _run_rrf_rag(state["message"], language=lang, top_k=4)
    async with AsyncSessionLocal() as session:
        await _write_audit_log(
            session,
            actor_id=f"user:{state['user_id']}",
            action="general_info_rag",
            target_resource="company_kb",
            details=f"Answered general policy question in lang={lang}.",
        )
        await session.commit()

    return {
        "rag_context": rag_text,
        "citations": citations,
        "tool_output": "Queried Qdrant hybrid RRF knowledge base.",
        "action_status": "answered_from_kb",
    }


async def order_tracking_node(state: AgentState) -> dict:
    decision = state.get("intent_decision") or {}
    lang = decision.get("language", "en")
    order_code = (decision.get("order_code") or "").strip() or None

    rag_text, citations = _run_rrf_rag(
        f"shipping delivery order tracking policy: {state['message']}",
        language=lang,
        top_k=3,
    )

    async with AsyncSessionLocal() as session:
        order, err = await _find_authorized_order(
            session, state["user_id"], state["user_role"], order_code
        )
        if err:
            await _write_audit_log(
                session,
                actor_id=f"user:{state['user_id']}",
                action="order_lookup_denied_or_missing",
                target_resource=order_code or "latest_order",
                details=f"Reason: {err}",
            )
            await session.commit()
            return {
                "rag_context": rag_text,
                "citations": citations,
                "tool_output": f"order_lookup_failed: {err}",
                "action_status": "order_not_accessible",
            }

        await _write_audit_log(
            session,
            actor_id=f"user:{state['user_id']}",
            action="order_lookup_success",
            target_resource=order.order_code,
            details=f"Status={order.status.value}, city={order.city}, amount={order.amount_mad} MAD.",
        )
        await session.commit()

        tool_info = (
            f"order_code={order.order_code}, item={order.item_summary}, "
            f"status={order.status.value}, city={order.city}, amount_mad={order.amount_mad}"
        )
        return {
            "rag_context": rag_text,
            "citations": citations,
            "tool_output": tool_info,
            "action_status": "order_found",
        }


async def return_refund_request_node(state: AgentState) -> dict:
    decision = state.get("intent_decision") or {}
    lang = decision.get("language", "en")
    res_type = decision.get("resolution_type", "both")
    order_code = (decision.get("order_code") or "").strip() or None

    rag_text, citations = _run_rrf_rag(
        f"return refund eligibility conditions window policy: {state['message']}",
        language=lang,
        top_k=4,
    )

    async with AsyncSessionLocal() as session:
        order, err = await _find_authorized_order(
            session, state["user_id"], state["user_role"], order_code
        )
        if err or order is None:
            await _write_audit_log(
                session,
                actor_id=f"user:{state['user_id']}",
                action="return_refund_rejected",
                target_resource=order_code or "unspecified",
                details=f"Reason: {err}",
            )
            await session.commit()
            return {
                "rag_context": rag_text,
                "citations": citations,
                "tool_output": f"return_refund_blocked: {err}",
                "action_status": "order_not_accessible",
            }

        approval = RefundApproval(
            order_code=order.order_code,
            user_id=state["user_id"],
            reason=f"[{res_type}] {state['message']}",
            amount_mad=order.amount_mad,
            status=ApprovalStatusEnum.PENDING,
            reviewed_by=None,
        )
        session.add(approval)
        await session.flush()

        await _write_audit_log(
            session,
            actor_id=f"user:{state['user_id']}",
            action="refund_approval_requested",
            target_resource=order.order_code,
            details=f"Created RefundApproval id={approval.id} for {order.amount_mad} MAD (type={res_type}).",
        )
        await session.commit()

        return {
            "rag_context": rag_text,
            "citations": citations,
            "tool_output": (
                f"Created pending approval #{approval.id} for order {order.order_code} "
                f"({order.amount_mad} MAD, type={res_type}, status=pending)."
            ),
            "pending_approval_id": approval.id,
            "action_status": "pending_human_approval",
        }


async def product_complaint_node(state: AgentState) -> dict:
    decision = state.get("intent_decision") or {}
    lang = decision.get("language", "en")
    order_code = (decision.get("order_code") or "").strip() or None

    rag_text, citations = _run_rrf_rag(
        f"product complaint quality defect damage warranty policy: {state['message']}",
        language=lang,
        top_k=4,
    )

    ticket_code = f"CMP-{uuid4().hex[:6].upper()}"
    async with AsyncSessionLocal() as session:
        order, _ = await _find_authorized_order(
            session, state["user_id"], state["user_role"], order_code
        )
        resolved_order_code = order.order_code if order else (order_code.upper() if order_code else None)

        ticket = Ticket(
            ticket_code=ticket_code,
            user_id=state["user_id"],
            order_code=resolved_order_code,
            subject=f"Product Complaint / Issue ({resolved_order_code or 'General'})",
            description=state["message"],
            status="open",
        )
        session.add(ticket)
        await _write_audit_log(
            session,
            actor_id=f"user:{state['user_id']}",
            action="complaint_ticket_created",
            target_resource=ticket_code,
            details=f"Order={resolved_order_code}, summary={decision.get('summary', '')}",
        )
        await session.commit()

    return {
        "rag_context": rag_text,
        "citations": citations,
        "tool_output": f"Opened complaint ticket {ticket_code} (order={resolved_order_code}, status=open).",
        "action_status": "complaint_ticket_created",
    }


async def create_ticket_node(state: AgentState) -> dict:
    decision = state.get("intent_decision") or {}
    order_code = (decision.get("order_code") or "").strip() or None
    ticket_code = f"TCK-{uuid4().hex[:6].upper()}"

    async with AsyncSessionLocal() as session:
        order, _ = await _find_authorized_order(
            session, state["user_id"], state["user_role"], order_code
        )
        resolved_order = order.order_code if order else (order_code.upper() if order_code else None)

        ticket = Ticket(
            ticket_code=ticket_code,
            user_id=state["user_id"],
            order_code=resolved_order,
            subject=decision.get("summary") or "Customer Support Request",
            description=state["message"],
            status="open",
        )
        session.add(ticket)
        await _write_audit_log(
            session,
            actor_id=f"user:{state['user_id']}",
            action="support_ticket_created",
            target_resource=ticket_code,
            details=f"Order={resolved_order}",
        )
        await session.commit()

    return {
        "rag_context": None,
        "citations": [],
        "tool_output": f"Created support ticket {ticket_code} (order={resolved_order}, status=open).",
        "action_status": "ticket_created",
    }


async def human_escalation_node(state: AgentState) -> dict:
    esc_code = f"ESC-{uuid4().hex[:6].upper()}"
    async with AsyncSessionLocal() as session:
        ticket = Ticket(
            ticket_code=esc_code,
            user_id=state["user_id"],
            order_code=(state.get("intent_decision") or {}).get("order_code"),
            subject="Escalation to Human Support Agent",
            description=state["message"],
            status="escalated",
        )
        session.add(ticket)
        await _write_audit_log(
            session,
            actor_id=f"user:{state['user_id']}",
            action="escalated_to_human",
            target_resource=esc_code,
            details="Conversation routed to human support queue.",
        )
        await session.commit()

    return {
        "rag_context": None,
        "citations": [],
        "tool_output": f"Escalated to human queue under reference {esc_code}.",
        "escalated_to_human": True,
        "action_status": "escalated_to_human",
    }


async def unknown_unsupported_node(state: AgentState) -> dict:
    async with AsyncSessionLocal() as session:
        await _write_audit_log(
            session,
            actor_id=f"user:{state['user_id']}",
            action="unsupported_request_declined",
            target_resource="agent_boundary",
            details=f"Declined request: {state['message'][:160]}",
        )
        await session.commit()

    return {
        "rag_context": None,
        "citations": [],
        "tool_output": "Request outside supported operations or customer permissions.",
        "action_status": "declined_unsupported",
    }


async def generate_final_response(state: AgentState) -> dict:
    llm = get_llm(temperature=0.2)
    decision = state.get("intent_decision") or {
        "intent": "unknown_unsupported",
        "language": "en",
    }
    lang = decision.get("language", "en")
    intent = decision.get("intent", "unknown_unsupported")

    system_prompt = (
        "You are a customer support operations assistant for an e-commerce platform.\n"
        f"Respond ONLY in language '{lang}' ('en' = English, 'fr' = French, "
        "'darija' = natural Moroccan Darija matching the user's script).\n"
        "Strict rules:\n"
        "1. Rely ONLY on the provided RAG context and tool output. Never invent order details, prices, or policies.\n"
        "2. Preserve inline citations like [SRC-1] whenever quoting or summarizing policy evidence.\n"
        "3. If action_status is 'pending_human_approval', clearly confirm the approval request ID and that a human admin must review it.\n"
        "4. If action_status is 'order_not_accessible', state clearly that the order was not found or belongs to another account.\n"
        "5. If intent is 'unknown_unsupported', politely explain your boundaries and state what you can help with."
    )

    payload = (
        f"Customer message: {state['message']}\n"
        f"Intent: {intent}\n"
        f"Action status: {state.get('action_status')}\n"
        f"Tool output: {state.get('tool_output')}\n"
        f"RAG context: {state.get('rag_context')}\n"
        f"Pending approval ID: {state.get('pending_approval_id')}\n"
        f"Escalated to human: {state.get('escalated_to_human')}"
    )

    reply = await llm.ainvoke([SystemMessage(content=system_prompt), HumanMessage(content=payload)])
    return {"final_response": reply.content}