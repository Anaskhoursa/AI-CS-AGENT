from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select, func, and_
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
    BulkApprovalDecisionIn,
    BulkApprovalDecisionOut,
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
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    stmt = select(RefundApproval).order_by(desc(RefundApproval.created_at))
    if status_filter is not None:
        stmt = stmt.where(RefundApproval.status == status_filter)
    stmt = stmt.limit(limit).offset(offset)
    result = await db.scalars(stmt)
    return list(result.all())


@router.post("/approvals/{approval_id}/decision", response_model=ApprovalDecisionOut)
async def decide_approval(
    approval_id: int,
    payload: ApprovalDecisionIn,
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    # Lock the row to prevent concurrent decisions (optimistic concurrency)
    approval = await db.scalar(
        select(RefundApproval)
        .where(RefundApproval.id == approval_id)
        .with_for_update()
    )
    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval not found.",
        )
    if approval.status != ApprovalStatusEnum.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval #{approval_id} is already {approval.status.value}. "
                   f"Cannot decide on a non-pending approval.",
        )

    actor_id = current_user.username
    reviewer = payload.reviewed_by or actor_id
    approval.reviewed_by = reviewer

    order = await db.scalar(
        select(Order)
        .where(Order.order_code == approval.order_code)
        .with_for_update()
    )
    resulting_order_status: OrderStatusEnum | None = order.status if order else None

    if payload.decision == "approve":
        approval.status = ApprovalStatusEnum.APPROVED
        if order is not None:
            # Guard: cannot re-refund an already refunded order
            if order.status == OrderStatusEnum.REFUNDED:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Order {order.order_code} is already refunded.",
                )
            order.status = OrderStatusEnum.REFUNDED
            resulting_order_status = order.status

        await _log_audit(
            db,
            actor_id=actor_id,
            action="refund_approval_approved",
            target_resource=f"approval:{approval.id}/order:{approval.order_code}",
            details=(
                f"Reviewer={reviewer}; approved {approval.amount_mad} MAD refund/return; "
                f"order status -> "
                f"{resulting_order_status.value if resulting_order_status else 'none'}. "
                f"Note: {payload.note or 'N/A'}"
            ),
        )
        msg = (
            f"Approval #{approval.id} approved and order "
            f"{approval.order_code} marked refunded."
        )
    else:
        approval.status = ApprovalStatusEnum.REJECTED
        await _log_audit(
            db,
            actor_id=actor_id,
            action="refund_approval_rejected",
            target_resource=f"approval:{approval.id}/order:{approval.order_code}",
            details=(
                f"Reviewer={reviewer}; rejected request. "
                f"Note: {payload.note or 'N/A'}"
            ),
        )
        msg = f"Approval #{approval.id} rejected."

    await db.commit()
    await db.refresh(approval)

    return ApprovalDecisionOut(
        approval=ApprovalItemOut.model_validate(approval),
        order_status=resulting_order_status,
        message=msg,
    )


@router.post("/approvals/bulk-decision", response_model=BulkApprovalDecisionOut)
async def bulk_decide_approvals(
    payload: BulkApprovalDecisionIn,
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    """Bulk approve/reject multiple pending approvals in a single transaction."""
    if not payload.approval_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="approval_ids must not be empty.",
        )
    if len(payload.approval_ids) > 50:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot process more than 50 approvals at once.",
        )

    actor_id = current_user.username
    results: list[ApprovalDecisionOut] = []
    errors: list[dict] = []

    for aid in payload.approval_ids:
        approval = await db.scalar(
            select(RefundApproval)
            .where(RefundApproval.id == aid)
            .with_for_update()
        )
        if approval is None:
            errors.append({"approval_id": aid, "error": "not_found"})
            continue
        if approval.status != ApprovalStatusEnum.PENDING:
            errors.append({
                "approval_id": aid,
                "error": f"already_{approval.status.value}",
            })
            continue

        approval.reviewed_by = payload.reviewed_by or actor_id
        order = await db.scalar(
            select(Order)
            .where(Order.order_code == approval.order_code)
            .with_for_update()
        )
        resulting_order_status = order.status if order else None

        if payload.decision == "approve":
            approval.status = ApprovalStatusEnum.APPROVED
            if order is not None and order.status != OrderStatusEnum.REFUNDED:
                order.status = OrderStatusEnum.REFUNDED
                resulting_order_status = order.status
            await _log_audit(
                db,
                actor_id=actor_id,
                action="refund_approval_approved",
                target_resource=f"approval:{approval.id}/order:{approval.order_code}",
                details=(
                    f"Bulk approve by {actor_id}; amount={approval.amount_mad} MAD; "
                    f"note={payload.note or 'N/A'}"
                ),
            )
        else:
            approval.status = ApprovalStatusEnum.REJECTED
            await _log_audit(
                db,
                actor_id=actor_id,
                action="refund_approval_rejected",
                target_resource=f"approval:{approval.id}/order:{approval.order_code}",
                details=f"Bulk reject by {actor_id}; note={payload.note or 'N/A'}",
            )

        await db.flush()
        results.append(
            ApprovalDecisionOut(
                approval=ApprovalItemOut.model_validate(approval),
                order_status=resulting_order_status,
                message=f"Approval #{approval.id} {approval.status.value}.",
            )
        )

    await db.commit()
    return BulkApprovalDecisionOut(
        processed=results,
        errors=errors,
        total_requested=len(payload.approval_ids),
        total_succeeded=len(results),
        total_failed=len(errors),
    )


# ---------------------------------------------------------------------------
# 2. Ticket Handling
# ---------------------------------------------------------------------------
@router.get("/tickets", response_model=list[TicketOut])
async def list_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    stmt = select(Ticket).order_by(desc(Ticket.created_at))
    if status_filter:
        stmt = stmt.where(Ticket.status == status_filter)
    stmt = stmt.limit(limit).offset(offset)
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
    ticket = await db.scalar(
        select(Ticket)
        .where(Ticket.ticket_code == normalized)
        .with_for_update()
    )
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found.",
        )

    old_status = ticket.status
    ticket.status = payload.status
    if payload.resolution_note:
        ticket.description = (
            f"{ticket.description}\n"
            f"[Admin Note - {actor_id}]: {payload.resolution_note}"
        )

    await _log_audit(
        db,
        actor_id=actor_id,
        action="ticket_updated",
        target_resource=ticket.ticket_code,
        details=(
            f"Status {old_status} -> {payload.status}. "
            f"Note: {payload.resolution_note or 'N/A'}"
        ),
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
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    stmt = select(Order).order_by(desc(Order.created_at))
    if status_filter is not None:
        stmt = stmt.where(Order.status == status_filter)
    stmt = stmt.limit(limit).offset(offset)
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
    order = await db.scalar(
        select(Order)
        .where(Order.order_code == normalized)
        .with_for_update()
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    changes: list[str] = []
    if payload.status is not None and payload.status != order.status:
        # Guard: cannot un-refund a refunded order
        if (
            order.status == OrderStatusEnum.REFUNDED
            and payload.status != OrderStatusEnum.REFUNDED
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Order {order.order_code} is refunded and cannot be "
                    f"changed to {payload.status.value}."
                ),
            )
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
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    stmt = select(AuditLog).order_by(desc(AuditLog.created_at))
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if target_resource:
        stmt = stmt.where(AuditLog.target_resource.contains(target_resource))
    stmt = stmt.limit(limit).offset(offset)
    result = await db.scalars(stmt)
    return list(result.all())


# ---------------------------------------------------------------------------
# 5. Dashboard Stats
# ---------------------------------------------------------------------------
@router.get("/stats")
async def admin_stats(
    db: AsyncSession = Depends(get_db_session),
    current_user: TokenClaims = Depends(require_admin),
):
    """Lightweight counts for the admin dashboard header."""
    pending_approvals = await db.scalar(
        select(func.count(RefundApproval.id)).where(
            RefundApproval.status == ApprovalStatusEnum.PENDING
        )
    )
    open_tickets = await db.scalar(
        select(func.count(Ticket.id)).where(
            Ticket.status.in_(["open", "in_progress", "escalated"])
        )
    )
    total_orders = await db.scalar(select(func.count(Order.id)))

    return {
        "pending_approvals": pending_approvals or 0,
        "open_tickets": open_tickets or 0,
        "total_orders": total_orders or 0,
    }
