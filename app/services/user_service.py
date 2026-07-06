from sqlalchemy.orm import Session

from app.auth.security import hash_password, verify_password
from app.models.user import User
from app.schemas.user import UserUpdateRequest, ChangePasswordRequest
from app.services.sync_service import emit_sync_event
from app.utils.exceptions import InvalidCredentialsError


async def update_profile(
    db: Session, user: User, payload: UserUpdateRequest, source_device_id: str | None
) -> User:
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)

    await emit_sync_event(
        db=db,
        user_id=user.id,
        event_type="profile.updated",
        payload={
            "id": str(user.id),
            "full_name": user.full_name,
            "avatar_url": user.avatar_url,
            "bio": user.bio,
            "phone": user.phone,
        },
        entity_id=str(user.id),
        source_device_id=source_device_id,
    )
    return user


async def change_password(
    db: Session, user: User, payload: ChangePasswordRequest, source_device_id: str | None
) -> None:
    if not verify_password(payload.current_password, user.hashed_password):
        raise InvalidCredentialsError("Current password is incorrect")

    user.hashed_password = hash_password(payload.new_password)
    db.commit()

    await emit_sync_event(
        db=db,
        user_id=user.id,
        event_type="security.password_changed",
        payload={"id": str(user.id)},
        entity_id=str(user.id),
        source_device_id=source_device_id,
    )
