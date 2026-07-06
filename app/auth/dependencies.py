import uuid

from fastapi import Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.auth.jwt_handler import decode_token
from app.database.session import get_db
from app.models.user import User
from app.utils.exceptions import TokenError, NotFoundError

bearer_scheme = HTTPBearer(auto_error=True)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    token = credentials.credentials
    payload = decode_token(token, expected_type="access")

    user_id = payload.get("sub")
    if not user_id:
        raise TokenError("Malformed token")

    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError:
        raise TokenError("Malformed token")

    user = db.query(User).filter(User.id == user_uuid).first()
    if not user:
        raise NotFoundError("User not found")
    if not user.is_active:
        raise TokenError("User account is disabled")

    return user


def get_current_user_ws(token: str, db: Session) -> User:
    """Same as get_current_user but for WebSocket connections where the
    token arrives as a query parameter instead of an Authorization header."""
    payload = decode_token(token, expected_type="access")

    user_id = payload.get("sub")
    if not user_id:
        raise TokenError("Malformed token")

    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError:
        raise TokenError("Malformed token")

    user = db.query(User).filter(User.id == user_uuid).first()
    if not user or not user.is_active:
        raise TokenError("Invalid user")

    return user
