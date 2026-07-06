from typing import Optional

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.user import UserResponse, UserUpdateRequest, ChangePasswordRequest
from app.schemas.auth import MessageResponse
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_me(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    x_device_id: Optional[str] = Header(default=None),
):
    """
    Update profile fields. The change is broadcast over WebSocket to every
    other device logged into this account instantly.
    """
    return await user_service.update_profile(db, current_user, payload, x_device_id)


@router.post("/me/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    x_device_id: Optional[str] = Header(default=None),
):
    await user_service.change_password(db, current_user, payload, x_device_id)
    return MessageResponse(message="Password changed successfully")
