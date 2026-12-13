from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models import UserBase
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.exceptions import ForbiddenError
from app.services.user import create_user, get_user_by_id, update_user

router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация пользователя",
)
def register_user(
    payload: UserCreate,
    db: Annotated[Session, Depends(get_db)],
) -> UserBase:
    return create_user(db, payload)


@router.get(
    "/me",
    response_model=UserRead,
    summary="Получение профиля текущего авторизованного пользователя",
)
def read_current_user(
    current_user: Annotated[UserBase, Depends(get_current_user)],
) -> UserBase:
    return current_user


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Получение профиля пользователя",
)
def read_user(
    user_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserBase:
    if current_user.id != user_id:
        raise ForbiddenError("Можно просматривать только собственный профиль")
    return get_user_by_id(db, user_id)


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    summary="Обновление профиля пользователя",
)
def patch_user(
    user_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    payload: UserUpdate,
    db: Annotated[Session, Depends(get_db)],
) -> UserBase:
    if current_user.id != user_id:
        raise ForbiddenError("Можно изменять только собственный профиль")
    return update_user(db, user_id, payload)