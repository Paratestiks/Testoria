from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, get_media_storage
from app.core.config import settings
from app.db.session import get_db
from app.models import UserBase
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.exceptions import ForbiddenError
from app.services.media_storage import S3MediaStorage
from app.services.user import (
    create_user,
    delete_user_avatar,
    get_user_avatar_bytes,
    get_user_by_id,
    update_user,
    upsert_user_avatar,
)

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


@router.put("/me/avatar", response_model=UserRead)
def set_or_update_my_avatar(
    file: Annotated[UploadFile, File(...)],
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[S3MediaStorage, Depends(get_media_storage)],
) -> UserRead:
    content = file.file.read()
    updated_user = upsert_user_avatar(
        db,
        storage,
        user=current_user,
        file_bytes=content,
        max_size_bytes=settings.max_image_size_bytes,
    )
    return UserRead.model_validate(updated_user)


@router.delete("/me/avatar", response_model=UserRead)
def remove_my_avatar(
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[S3MediaStorage, Depends(get_media_storage)],
) -> UserRead:
    updated_user = delete_user_avatar(
        db,
        storage,
        user=current_user,
    )
    return UserRead.model_validate(updated_user)


@router.get("/{user_id}/avatar")
def get_user_avatar(
    user_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[S3MediaStorage, Depends(get_media_storage)],
) -> Response:
    data, content_type = get_user_avatar_bytes(
        db,
        storage,
        target_user_id=user_id,
        actor=current_user,
    )
    return Response(content=data, media_type=content_type)