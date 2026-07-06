from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from app.auth.jwt_handler import create_access_token, create_refresh_token, decode_token
from app.auth.security import hash_password, verify_password, hash_token, verify_token_hash
from app.core.config import settings
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import RegisterRequest, LoginRequest, TokenResponse
from app.utils.exceptions import (
    AlreadyExistsError,
    InvalidCredentialsError,
    TokenError,
    NotFoundError,
)


def _issue_tokens(db: Session, user: User, device_id: str, device_name: str | None) -> TokenResponse:
    access_token, _ = create_access_token(str(user.id))
    refresh_token, jti, expires_at = create_refresh_token(str(user.id), device_id)

    # One row per device: update if it already exists (re-login on same
    # device), otherwise create a new one. Other devices are never touched.
    existing = (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == user.id, RefreshToken.device_id == device_id)
        .first()
    )
    now = datetime.now(timezone.utc)

    if existing:
        existing.token_hash = hash_token(refresh_token)
        existing.revoked = False
        existing.expires_at = expires_at
        existing.last_used_at = now
        if device_name:
            existing.device_name = device_name
    else:
        existing = RefreshToken(
            user_id=user.id,
            device_id=device_id,
            device_name=device_name,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
            last_used_at=now,
        )
        db.add(existing)

    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        device_id=device_id,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def register_user(db: Session, payload: RegisterRequest) -> TokenResponse:
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise AlreadyExistsError("An account with this email already exists")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return _issue_tokens(db, user, payload.device_id, payload.device_name)


def login_user(db: Session, payload: LoginRequest) -> TokenResponse:
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise InvalidCredentialsError()
    if not user.is_active:
        raise InvalidCredentialsError("This account has been disabled")

    return _issue_tokens(db, user, payload.device_id, payload.device_name)


def refresh_tokens(db: Session, refresh_token: str, device_id: str) -> TokenResponse:
    payload = decode_token(refresh_token, expected_type="refresh")

    user_id = payload.get("sub")
    token_device_id = payload.get("device_id")
    if not user_id or token_device_id != device_id:
        raise TokenError("Token does not match device")

    row = (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == UUID(user_id), RefreshToken.device_id == device_id)
        .first()
    )
    if not row or row.revoked:
        raise TokenError("Session has been revoked, please log in again")

    now = datetime.now(timezone.utc)
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise TokenError("Refresh token expired, please log in again")

    if not verify_token_hash(refresh_token, row.token_hash):
        # Token doesn't match the latest issued one for this device — most
        # likely reuse of an already-rotated-out token. Revoke defensively.
        row.revoked = True
        db.commit()
        raise TokenError("Token has already been used or is invalid")

    user = db.query(User).filter(User.id == row.user_id).first()
    if not user or not user.is_active:
        raise NotFoundError("User not found")

    # Rotation happens inside _issue_tokens (updates the same row in place).
    return _issue_tokens(db, user, device_id, row.device_name)


def logout_device(db: Session, refresh_token: str, device_id: str) -> None:
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
        user_id = payload.get("sub")
    except TokenError:
        # Even if the token is already expired/invalid, still try to revoke
        # by device_id so the client can always successfully "log out".
        user_id = None

    query = db.query(RefreshToken).filter(RefreshToken.device_id == device_id)
    if user_id:
        query = query.filter(RefreshToken.user_id == UUID(user_id))
    row = query.first()
    if row:
        db.delete(row)
        db.commit()


def logout_all_devices(db: Session, user_id: UUID) -> int:
    count = (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == user_id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return count


def list_active_devices(db: Session, user_id: UUID) -> list[RefreshToken]:
    now = datetime.now(timezone.utc)
    return (
        db.query(RefreshToken)
        .filter(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked.is_(False),
            RefreshToken.expires_at > now,
        )
        .order_by(RefreshToken.last_used_at.desc())
        .all()
    )
