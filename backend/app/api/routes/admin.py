from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import TokenClaims, require_admin
from app.db.postgres import get_db_session
from app.models.domain import (
    ApprovalStatusEnum,
    AuditLog,
    Order,
    OrderStatusEnum,
    RefundApproval,
    Ticket,
)
from app.schemas.admin import (
    ApprovalDecisionIn,
    ApprovalDecisionOut,
    ApprovalItemOut,
    AuditLogOut,
    OrderOut,
    OrderUpdateIn,
    TicketOut,
    TicketUpdateIn,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


async def _log_audit(
    session: AsyncSession,
    actor_id: str,
    action: str,
    target_resource: str,
    details: str,
) -> None:
    session.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            target_resource=target_resource,
            details=details,
        )
    )


# ---------------------------------------------------------------------------
# 1. Return & Refund Approvals
# ---------------------------------------------------------------------------
@router.get("/approvals", response_model=list[ApprovalItemOut])
async def list_approvals(
    status_filter: ApprovalStatusEnum | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    stmt = select(RefundApproval).order_by(desc(RefundApproval.created_at))
    if status_filter is not None:
        stmt = stmt.where(RefundApproval.status == status_filter)
    result = await db.scalars(stmt)
    return list(result.all())


@router.post("/approvals/{approval_id}/decision", response_model=ApprovalDecisionOut)
async def decide_approval(
    approval_id: int,
    payload: ApprovalDecisionIn,
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    approval = await db.scalar(select(RefundApproval).where(RefundApproval.id == approval_id))
    if approval is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found.")
    if approval.status != ApprovalStatusEnum.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval #{approval_id} is already {approval.status.value}.",
        )

    actor_id = current_user.username
    reviewer = payload.reviewed_by or actor_id
    approval.reviewed_by = reviewer

    order = await db.scalar(select(Order).where(Order.order_code == approval.order_code))
    resulting_order_status: OrderStatusEnum | None = order.status if order else None

    if payload.decision == "approve":
        approval.status = ApprovalStatusEnum.APPROVED
        if order is not None:
            order.status = OrderStatusEnum.REFUNDED
            resulting_order_status = order.status

        await _log_audit(
            db,
            actor_id=actor_id,
            action="refund_approval_approved",
            target_resource=f"approval:{approval.id}/order:{approval.order_code}",
            details=(
                f"Reviewer={reviewer}; approved {approval.amount_mad} MAD refund/return; "
                f"order status -> {resulting_order_status.value if resulting_order_status else 'none'}. "
                f"Note: {payload.note or 'N/A'}"
            ),
        )
        msg = f"Approval #{approval.id} approved and order {approval.order_code} marked refunded."
    else:
        approval.status = ApprovalStatusEnum.REJECTED
        await _log_audit(
            db,
            actor_id=actor_id,
            action="refund_approval_rejected",
            target_resource=f"approval:{approval.id}/order:{approval.order_code}",
            details=f"Reviewer={reviewer}; rejected request. Note: {payload.note or 'N/A'}",
        )
        msg = f"Approval #{approval.id} rejected."

    await db.commit()
    await db.refresh(approval)

    return ApprovalDecisionOut(
        approval=ApprovalItemOut.model_validate(approval),
        order_status=resulting_order_status,
        message=msg,
    )


# ---------------------------------------------------------------------------
# 2. Ticket Handling
# ---------------------------------------------------------------------------
@router.get("/tickets", response_model=list[TicketOut])
async def list_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    stmt = select(Ticket).order_by(desc(Ticket.created_at))
    if status_filter:
        stmt = stmt.where(Ticket.status == status_filter)
    result = await db.scalars(stmt)
    return list(result.all())


@router.patch("/tickets/{ticket_code}", response_model=TicketOut)
async def update_ticket(
    ticket_code: str,
    payload: TicketUpdateIn,
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    actor_id = current_user.username
    normalized = ticket_code.strip().upper()
    ticket = await db.scalar(select(Ticket).where(Ticket.ticket_code == normalized))
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    old_status = ticket.status
    ticket.status = payload.status
    if payload.resolution_note:
        ticket.description = f"{ticket.description}\n[Admin Note - {actor_id}]: {payload.resolution_note}"

    await _log_audit(
        db,
        actor_id=actor_id,
        action="ticket_updated",
        target_resource=ticket.ticket_code,
        details=f"Status {old_status} -> {payload.status}. Note: {payload.resolution_note or 'N/A'}",
    )
    await db.commit()
    await db.refresh(ticket)
    return TicketOut.model_validate(ticket)


# ---------------------------------------------------------------------------
# 3. Order Manipulation
# ---------------------------------------------------------------------------
@router.get("/orders", response_model=list[OrderOut])
async def list_orders(
    status_filter: OrderStatusEnum | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    stmt = select(Order).order_by(desc(Order.created_at))
    if status_filter is not None:
        stmt = stmt.where(Order.status == status_filter)
    result = await db.scalars(stmt)
    return list(result.all())


@router.patch("/orders/{order_code}", response_model=OrderOut)
async def update_order(
    order_code: str,
    payload: OrderUpdateIn,
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    actor_id = current_user.username
    normalized = order_code.strip().upper()
    order = await db.scalar(select(Order).where(Order.order_code == normalized))
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    changes: list[str] = []
    if payload.status is not None and payload.status != order.status:
        changes.append(f"status: {order.status.value} -> {payload.status.value}")
        order.status = payload.status

    if payload.city is not None and payload.city.strip() != order.city:
        changes.append(f"city: {order.city} -> {payload.city.strip()}")
        order.city = payload.city.strip()

    if not changes:
        return OrderOut.model_validate(order)

    await _log_audit(
        db,
        actor_id=actor_id,
        action="order_updated",
        target_resource=order.order_code,
        details="; ".join(changes),
    )
    await db.commit()
    await db.refresh(order)
    return OrderOut.model_validate(order)


# ---------------------------------------------------------------------------
# 4. Audit Log Endpoints
# ---------------------------------------------------------------------------
@router.get("/audit-logs", response_model=list[AuditLogOut])
async def list_audit_logs(
    action: str | None = Query(default=None),
    target_resource: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    stmt = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if target_resource:
        stmt = stmt.where(AuditLog.target_resource.contains(target_resource))
    result = await db.scalars(stmt)
    return list(result.all())