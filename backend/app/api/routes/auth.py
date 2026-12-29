from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.rate_limit import rate_limit_login
from app.core.config import settings
from app.core.security import create_access_token, verify_password
from app.db.postgres import get_db_session
from app.models.domain import AuditLog, User

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=255)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user_id: int
    username: str
    role: str


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
    _: None = Depends(rate_limit_login),
):
    normalized_username = payload.username.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_username))

    if user is None or not verify_password(payload.password, user.password_hash):
        db.add(
            AuditLog(
                actor_id=normalized_username,
                action="login_failed",
                target_resource="auth_login",
                details="Invalid username or password.",
            )
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(
        user_id=user.id,
        username=user.email,
        role=user.role.value,
    )

    db.add(
        AuditLog(
            actor_id=f"user:{user.id}",
            action="login_succeeded",
            target_resource="auth_login",
            details=f"username={user.email}, role={user.role.value}",
        )
    )
    await db.commit()

    return LoginResponse(
        access_token=token,
        token_type="bearer",
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user_id=user.id,
        username=user.email,
        role=user.role.value,
    )
