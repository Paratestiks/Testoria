from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import TokenError, decode_and_validate_token
from app.core.config import settings
from app.db.session import get_db
from app.models import UserBase
from app.services.exceptions import AuthenticationError
from app.services.media_storage import S3MediaStorage

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> UserBase:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthenticationError("Требуется Bearer-токен авторизации")

    try:
        payload = decode_and_validate_token(credentials.credentials, expected_type="access")
    except TokenError as exc:
        raise AuthenticationError(str(exc)) from exc

    user_id = int(payload["sub"])
    user = db.get(UserBase, user_id)
    if user is None:
        raise AuthenticationError("Пользователь по токену не найден")

    if user.role.value != payload["role"]:
        raise AuthenticationError("Роль пользователя изменилась, выполните вход заново")

    return user

@lru_cache
def get_media_storage() -> S3MediaStorage:
    return S3MediaStorage(settings)