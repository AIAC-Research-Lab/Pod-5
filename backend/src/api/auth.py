"""JWT authentication and Role-Based Access Control (RBAC) for FastAPI."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import User
from src.database.seed import verify_password
from src.database.session import get_session
from src.database.tools import _serialize_user, get_user_by_id

from .schemas import LoginRequest, TokenResponse, UserResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])

_bearer_scheme = HTTPBearer(auto_error=False)

_DEFAULT_DEV_SECRET = "dev-insecure-jwt-secret-change-in-production"


def _get_jwt_secret() -> str:
    return os.getenv("JWT_SECRET", "").strip() or _DEFAULT_DEV_SECRET


def _get_jwt_algorithm() -> str:
    return os.getenv("JWT_ALGORITHM", "HS256").strip() or "HS256"


def _get_jwt_expire_minutes() -> int:
    raw = os.getenv("JWT_EXPIRE_MINUTES", "1440").strip()
    try:
        minutes = int(raw)
        return minutes if minutes > 0 else 1440
    except ValueError:
        return 1440


def create_access_token(user: dict[str, Any]) -> str:
    """Create a signed JWT access token for an authenticated user dictionary."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=_get_jwt_expire_minutes())
    payload = {
        "sub": str(user["user_id"]),
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "linked_policy_number": user.get("linked_policy_number"),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=_get_jwt_algorithm())


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            _get_jwt_secret(),
            algorithms=[_get_jwt_algorithm()],
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if not payload.get("sub") or not payload.get("role"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


async def authenticate_user(
    email: str,
    password: str,
    *,
    session: AsyncSession | None = None,
) -> dict[str, Any] | None:
    """Verify email and password against the ``users`` table."""
    normalized_email = email.strip().lower()
    if not normalized_email or not password:
        return None

    if session is not None:
        result = await session.execute(
            select(User).where(User.email == normalized_email)
        )
        user = result.scalar_one_or_none()
    else:
        async with get_session() as managed_session:
            result = await managed_session.execute(
                select(User).where(User.email == normalized_email)
            )
            user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.password_hash):
        return None
    return _serialize_user(user)


async def require_authenticated(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    token: str | None = Query(default=None, include_in_schema=False),
) -> UserResponse:
    """Validate Bearer JWT (or query token for SSE) and return the current user."""
    raw_token = credentials.credentials if credentials is not None else token
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(raw_token)
    user_record = await get_user_by_id(payload["sub"])
    if user_record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return UserResponse(**user_record)


async def require_customer(
    current_user: UserResponse = Depends(require_authenticated),
) -> UserResponse:
    """Ensure the authenticated user has the ``CUSTOMER`` role."""
    if current_user.role != "CUSTOMER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer role required for this endpoint.",
        )
    return current_user


async def require_manager(
    current_user: UserResponse = Depends(require_authenticated),
) -> UserResponse:
    """Ensure the authenticated user has the ``MANAGER`` role."""
    if current_user.role != "MANAGER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager role required for this endpoint.",
        )
    return current_user


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest) -> TokenResponse:
    """Authenticate a user with email and password and issue a JWT."""
    user = await authenticate_user(payload.email, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(user)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse(**user),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: UserResponse = Depends(require_authenticated),
) -> UserResponse:
    """Return the currently authenticated user's profile."""
    return current_user
