from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: Optional[str] = Field(default=None, max_length=150)
    device_id: str = Field(min_length=1, max_length=255)
    device_name: Optional[str] = Field(default=None, max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    device_id: str = Field(min_length=1, max_length=255)
    device_name: Optional[str] = Field(default=None, max_length=255)


class RefreshRequest(BaseModel):
    refresh_token: str
    device_id: str = Field(min_length=1, max_length=255)


class LogoutRequest(BaseModel):
    refresh_token: str
    device_id: str = Field(min_length=1, max_length=255)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    device_id: str
    expires_in: int  # access token lifetime, seconds


class DeviceSessionResponse(BaseModel):
    device_id: str
    device_name: Optional[str] = None
    created_at: datetime
    last_used_at: datetime
    expires_at: datetime

    class Config:
        from_attributes = True


class MessageResponse(BaseModel):
    message: str
