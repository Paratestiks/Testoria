from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_and_validate_token,
    verify_password_constant_time,
)
from app.models import UserBase
from app.schemas.auth import TokenPairResponse
from app.services.exceptions import AuthenticationError


def _build_token_pair(user: UserBase) -> TokenPairResponse:
    return TokenPairResponse(
        access_token=create_access_token(user_id=user.id, role=user.role),
        refresh_token=create_refresh_token(user_id=user.id, role=user.role),
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
    )


def authenticate_user(db: Session, email: str, password: str) -> TokenPairResponse:
    normalized_email = email.strip().lower()
    user = db.scalar(select(UserBase).where(UserBase.email == normalized_email))

    password_ok = verify_password_constant_time(
        plain_password=password,
        password_hash=user.password_hash if user is not None else None,
    )
    if user is None or not password_ok:
        raise AuthenticationError("Неверный email или пароль")

    return _build_token_pair(user)


def refresh_user_tokens(db: Session, refresh_token: str) -> TokenPairResponse:
    try:
        payload = decode_and_validate_token(refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise AuthenticationError(str(exc)) from exc

    user_id = int(payload["sub"])
    user = db.get(UserBase, user_id)
    if user is None:
        raise AuthenticationError("Пользователь не найден")

    if user.role.value != payload["role"]:
        raise AuthenticationError("Данные токена устарели")

    return _build_token_pair(user)