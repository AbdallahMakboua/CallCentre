"""Authentication API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.schemas import (
    LoginRequest,
    LoginResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenRefreshResponse,
    UserResponse,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(db)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    auth: AuthService = Depends(_get_auth_service),
) -> UserResponse:
    """Register a new user under an existing tenant."""
    user = await auth.register(
        email=body.email,
        password=body.password,
        first_name=body.first_name,
        last_name=body.last_name,
        tenant_slug=body.tenant_slug,
    )
    return UserResponse.model_validate(user)


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequest,
    request: Request,
    auth: AuthService = Depends(_get_auth_service),
) -> LoginResponse:
    """Login with email/password, returns JWT token pair."""
    # tenant_slug comes from X-Tenant-Slug header
    tenant_slug = request.headers.get("X-Tenant-Slug", "")
    if not tenant_slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Tenant-Slug header is required",
        )
    return await auth.login(
        email=body.email,
        password=body.password,
        tenant_slug=tenant_slug,
    )


@router.post("/refresh", response_model=TokenRefreshResponse)
async def refresh_token(
    body: RefreshRequest,
    auth: AuthService = Depends(_get_auth_service),
) -> TokenRefreshResponse:
    """Rotate refresh token and return new token pair."""
    return await auth.refresh(body.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    body: RefreshRequest,
    auth: AuthService = Depends(_get_auth_service),
) -> None:
    """Revoke refresh token (logout)."""
    await auth.logout(body.refresh_token)


@router.get("/me", response_model=UserResponse)
async def get_me(
    request: Request,
    auth: AuthService = Depends(_get_auth_service),
) -> UserResponse:
    """Return currently authenticated user."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header required",
        )
    token = auth_header.removeprefix("Bearer ")
    user = await auth.get_current_user(token)
    return UserResponse.model_validate(user)


@router.post("/password-reset", status_code=status.HTTP_202_ACCEPTED)
async def request_password_reset(body: PasswordResetRequest) -> dict:
    """Send password reset email (stub — implemented in TASK 2.3)."""
    # TODO: implement in TASK 2.3 — Notifications
    return {"message": "If that email exists, a reset link has been sent."}


@router.post("/password-reset/confirm")
async def confirm_password_reset(body: PasswordResetConfirm) -> dict:
    """Reset password using token (stub — implemented in TASK 2.3)."""
    # TODO: implement in TASK 2.3
    return {"message": "Password reset successful."}
