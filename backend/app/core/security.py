from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.enums import UserRole

_password_hasher = PasswordHash.recommended()

_DUMMY_PASSWORD_HASH = _password_hasher.hash("invalid-password-timing-guard")


class TokenError(Exception):
    """Ошибка создания, декодирования или валидации JWT"""


def hash_password(plain_password: str) -> str:
    if not plain_password or len(plain_password.encode("utf-8")) > 1024:
        raise ValueError("Некорректная длина пароля")
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except Exception:
        return False


def verify_password_constant_time(plain_password: str, password_hash: str | None) -> bool:
    """Проверка пароля при отсутствии хеша"""
    target_hash = password_hash if password_hash else _DUMMY_PASSWORD_HASH
    is_valid = verify_password(plain_password, target_hash)
    return bool(password_hash and is_valid)


def _create_token(
    subject_id: int,
    role: UserRole,
    token_type: str,
    expires_delta: timedelta,
) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(subject_id),
        "role": role.value,
        "type": token_type,
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: int, role: UserRole) -> str:
    return _create_token(
        subject_id=user_id,
        role=role,
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(user_id: int, role: UserRole) -> str:
    return _create_token(
        subject_id=user_id,
        role=role,
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_and_validate_token(token: str, expected_type: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "type", "exp", "iat", "nbf"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Срок действия токена истёк") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Некорректный токен") from exc

    token_type = payload.get("type")
    if token_type != expected_type:
        raise TokenError("Неверный тип токена")

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdigit() or int(subject) <= 0:
        raise TokenError("Некорректный субъект токена")

    role_raw = payload.get("role")
    try:
        UserRole(role_raw)
    except ValueError as exc:
        raise TokenError("Некорректная роль в токене") from exc

    return payload