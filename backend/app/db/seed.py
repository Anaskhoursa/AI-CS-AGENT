import asyncio

from sqlalchemy import select

from app.core.security import hash_password
from app.db.postgres import AsyncSessionLocal, engine
from app.models.domain import (
    ApprovalStatusEnum,
    AuditLog,
    Base,
    Order,
    OrderStatusEnum,
    RefundApproval,
    RoleEnum,
    Ticket,
    User,
)

DEFAULT_USER_PASSWORD = "AtlasPass123!"


async def init_and_seed() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    default_hash = hash_password(DEFAULT_USER_PASSWORD)

    async with AsyncSessionLocal() as session:
        # Backfill default bcrypt hash for any existing users missing one
        all_users = list((await session.scalars(select(User))).all())
        updated_existing = 0
        for u in all_users:
            if not u.password_hash:
                u.password_hash = default_hash
                updated_existing += 1

        existing_user = await session.scalar(
            select(User).where(User.email == "salma.bennani@example.ma")
        )
        if existing_user is not None:
            if updated_existing:
                await session.commit()
            print(
                f"Database already seeded. Backfilled {updated_existing} existing user(s) "
                f"with default password '{DEFAULT_USER_PASSWORD}'."
            )
            return

        salma = User(
            email="salma.bennani@example.ma",
            full_name="Salma Bennani",
            password_hash=default_hash,
            role=RoleEnum.CUSTOMER,
            preferred_lang="darija",
        )
        youssef = User(
            email="youssef.elamrani@example.ma",
            full_name="Youssef El Amrani",
            password_hash=default_hash,
            role=RoleEnum.CUSTOMER,
            preferred_lang="fr",
        )
        claire = User(
            email="claire.dubois@example.com",
            full_name="Claire Dubois",
            password_hash=default_hash,
            role=RoleEnum.CUSTOMER,
            preferred_lang="en",
        )
        admin_user = User(
            email="ops.admin@atlas-store.ma",
            full_name="Mehdi Tazi (Ops Lead)",
            password_hash=default_hash,
            role=RoleEnum.ADMIN,
            preferred_lang="en",
        )

        session.add_all([salma, youssef, claire, admin_user])
        await session.flush()

        orders = [
            Order(
                order_code="ORD-1001",
                user_id=salma.id,
                item_summary="Wireless ANC Headphones + USB-C Cable",
                amount_mad=890.0,
                status=OrderStatusEnum.SHIPPED,
                city="Casablanca",
            ),
            Order(
                order_code="ORD-1002",
                user_id=salma.id,
                item_summary="Ceramic Pour-Over Coffee Set",
                amount_mad=420.0,
                status=OrderStatusEnum.DELIVERED,
                city="Casablanca",
            ),
            Order(
                order_code="ORD-1003",
                user_id=youssef.id,
                item_summary="Mechanical TKL Keyboard",
                amount_mad=1150.0,
                status=OrderStatusEnum.SHIPPED,
                city="Rabat",
            ),
            Order(
                order_code="ORD-1004",
                user_id=claire.id,
                item_summary="Stainless Thermal Bottle 1L",
                amount_mad=260.0,
                status=OrderStatusEnum.PENDING,
                city="Marrakech",
            ),
            Order(
                order_code="ORD-1005",
                user_id=youssef.id,
                item_summary="Ergonomic Desk Lamp",
                amount_mad=540.0,
                status=OrderStatusEnum.DELIVERED,
                city="Tangier",
            ),
        ]
        session.add_all(orders)

        tickets = [
            Ticket(
                ticket_code="TCK-5001",
                user_id=salma.id,
                order_code="ORD-1002",
                subject="Lid chip on ceramic carafe",
                description="Small chip noticed near spout upon unboxing.",
                status="open",
            ),
        ]
        session.add_all(tickets)

        approvals = [
            RefundApproval(
                order_code="ORD-1005",
                user_id=youssef.id,
                reason="Flickering LED dimmer switch after 3 days",
                amount_mad=540.0,
                status=ApprovalStatusEnum.PENDING,
                reviewed_by=None,
            ),
        ]
        session.add_all(approvals)

        audit_entries = [
            AuditLog(
                actor_id="system",
                action="db_seed_completed",
                target_resource="all_tables",
                details="Seeded 4 users (with bcrypt password), 5 orders, 1 ticket, and 1 pending refund approval.",
            ),
        ]
        session.add_all(audit_entries)

        await session.commit()
        print(
            f"Tables created and seed data inserted. Default password for all seeded users: {DEFAULT_USER_PASSWORD}"
        )


if __name__ == "__main__":
    asyncio.run(init_and_seed())
