from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.rate_limit import limit_auth_requests
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
)
from app.schemas.common import MessageResponse
from app.services.audit_service import record_audit_log
from app.services.auth_service import authenticate_user, refresh_access_token, register_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    _: None = Depends(limit_auth_requests),
    db: Session = Depends(get_db),
) -> TokenResponse:
    ip = request.client.host if request.client else None
    return register_user(db, payload, ip_address=ip)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    _: None = Depends(limit_auth_requests),
    db: Session = Depends(get_db),
) -> TokenResponse:
    ip = request.client.host if request.client else None
    return authenticate_user(db, payload, ip_address=ip)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    payload: RefreshRequest,
    _: None = Depends(limit_auth_requests),
    db: Session = Depends(get_db),
) -> TokenResponse:
    return refresh_access_token(db, payload.refresh_token)


@router.post("/logout", response_model=MessageResponse)
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    record_audit_log(
        db=db,
        action="user.logout",
        resource_type="user",
        resource_id=str(current_user.id),
        user_id=current_user.id,
    )
    db.commit()
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    current_user.full_name = payload.full_name.strip()
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)
