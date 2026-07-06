from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    RefreshRequest,
    LogoutRequest,
    TokenResponse,
    DeviceSessionResponse,
    MessageResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Create a new account and immediately log in the requesting device."""
    return auth_service.register_user(db, payload)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """
    Log in on a device. This never touches sessions belonging to other
    devices already logged into the same account.
    """
    return auth_service.login_user(db, payload)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    """Rotate the refresh token for this device and issue a new access token."""
    return auth_service.refresh_tokens(db, payload.refresh_token, payload.device_id)


@router.post("/logout", response_model=MessageResponse)
def logout(payload: LogoutRequest, db: Session = Depends(get_db)):
    """Log out only the current device; all other devices stay logged in."""
    auth_service.logout_device(db, payload.refresh_token, payload.device_id)
    return MessageResponse(message="Logged out from this device")


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke every device's refresh token for the current account."""
    count = auth_service.logout_all_devices(db, current_user.id)
    return MessageResponse(message=f"Logged out from {count} device(s)")


@router.get("/devices", response_model=list[DeviceSessionResponse])
def list_devices(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List every currently active (non-expired, non-revoked) device session."""
    return auth_service.list_active_devices(db, current_user.id)
