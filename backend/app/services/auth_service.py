import re
import uuid
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    needs_password_rehash,
    verify_password,
)
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.services.audit_service import record_audit_log


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def register_user(
    db: Session,
    payload: RegisterRequest,
    ip_address: Optional[str] = None,
) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    workspace_title = (payload.workspace_name or f"{user.full_name}'s Workspace").strip()
    workspace = Workspace(
        name=workspace_title,
        slug=_slugify(workspace_title),
        description="Default engineering workspace",
        owner_id=user.id,
    )
    db.add(workspace)
    db.flush()

    membership = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=user.id,
        role="owner",
    )
    db.add(membership)
    record_audit_log(
        db=db,
        action="user.registered",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        workspace_id=workspace.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(str(user.id), {"email": user.email}),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    ip_address: Optional[str] = None,
) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    record_audit_log(
        db=db,
        action="user.login",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(str(user.id), {"email": user.email}),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


def refresh_access_token(db: Session, refresh_token: str) -> TokenResponse:
    try:
        claims = decode_token(refresh_token, expected_type="refresh")
        user_id = uuid.UUID(claims["sub"])
    except (TokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        ) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not available",
        )

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(str(user.id), {"email": user.email}),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )
