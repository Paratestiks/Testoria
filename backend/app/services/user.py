import secrets

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.enums import LinkStatus, UserRole
from app.core.security import hash_password
from app.models import PsychologistClientLinkBase, UserBase
from app.schemas.user import UserCreate, UserUpdate
from app.services.exceptions import (
    ConflictError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
)
from app.services.media_storage import (
    S3MediaStorage,
    detect_image_format,
    detect_image_format_from_key
)


def _generate_referral_token(db: Session) -> str:
    for _ in range(10):
        token = secrets.token_urlsafe(16)
        exists = db.scalar(select(UserBase.id).where(UserBase.referral_token == token))
        if exists is None:
            return token
    raise ConflictError("Не удалось сгенерировать уникальный referral_token")


def _link_client_by_invite_token(db: Session, client: UserBase, invite_token: str) -> None:
    psychologist = db.scalar(
        select(UserBase).where(
            UserBase.referral_token == invite_token,
            UserBase.role == UserRole.PSYCHOLOGIST,
        )
    )
    if psychologist is None:
        raise NotFoundError("Психолог с указанным invite_token не найден")
    if psychologist.id == client.id:
        raise DomainValidationError("Пользователь не может привязаться сам к себе")

    link = PsychologistClientLinkBase(
        psychologist_id=psychologist.id,
        client_id=client.id,
        status=LinkStatus.ACTIVE,
    )
    db.add(link)


def _has_active_link(db: Session, *, user_a_id: int, user_b_id: int) -> bool:
    return (
        db.scalar(
            select(PsychologistClientLinkBase.id).where(
                and_(
                    PsychologistClientLinkBase.status == LinkStatus.ACTIVE,
                    or_(
                        and_(
                            PsychologistClientLinkBase.psychologist_id == user_a_id,
                            PsychologistClientLinkBase.client_id == user_b_id,
                        ),
                        and_(
                            PsychologistClientLinkBase.psychologist_id == user_b_id,
                            PsychologistClientLinkBase.client_id == user_a_id,
                        ),
                    ),
                )
            )
        )
        is not None
    )


def get_user_by_id(db: Session, user_id: int) -> UserBase:
    user = db.get(UserBase, user_id)
    if user is None:
        raise NotFoundError(f"Пользователь с id={user_id} не найден")
    return user


def get_user_profile(
    db: Session,
    *,
    target_user_id: int,
    actor: UserBase,
) -> UserBase:
    target_user = get_user_by_id(db, target_user_id)
    if actor.id != target_user.id and not _has_active_link(
        db,
        user_a_id=actor.id,
        user_b_id=target_user.id,
    ):
        raise ForbiddenError("Можно просматривать только собственный профиль или профиль связанного пользователя")
    return target_user


def create_user(db: Session, payload: UserCreate) -> UserBase:
    normalized_email = str(payload.email).strip().lower()
    existing = db.scalar(select(UserBase.id).where(UserBase.email == normalized_email))
    if existing is not None:
        raise ConflictError("Пользователь с таким email уже зарегистрирован")

    if payload.role == UserRole.PSYCHOLOGIST and payload.invite_token:
        raise DomainValidationError("Психолог не регистрируется по клиентскому invite_token")

    referral_token = _generate_referral_token(db) if payload.role == UserRole.PSYCHOLOGIST else None

    user = UserBase(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role,
        referral_token=referral_token,
    )
    db.add(user)
    db.flush()

    if payload.role == UserRole.CLIENT and payload.invite_token:
        _link_client_by_invite_token(db, client=user, invite_token=payload.invite_token)

    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, payload: UserUpdate) -> UserBase:
    user = get_user_by_id(db, user_id)
    updates = payload.model_dump(exclude_unset=True)

    if "email" in updates and updates["email"] is not None:
        normalized_email = str(updates["email"]).strip().lower()
        duplicate_id = db.scalar(
            select(UserBase.id).where(UserBase.email == normalized_email, UserBase.id != user_id)
        )
        if duplicate_id is not None:
            raise ConflictError("Этот email уже используется другим пользователем")
        user.email = normalized_email

    if "full_name" in updates and updates["full_name"] is not None:
        user.full_name = updates["full_name"].strip()

    db.commit()
    db.refresh(user)
    return user


def upsert_user_avatar(
    db: Session,
    storage: S3MediaStorage,
    *,
    user: UserBase,
    file_bytes: bytes,
    max_size_bytes: int,
) -> UserBase:
    if not file_bytes:
        raise DomainValidationError("Загруженный файл пуст")
    if len(file_bytes) > max_size_bytes:
        raise DomainValidationError("Размер файла превышает максимально допустимый")

    try:
        ext, content_type = detect_image_format(file_bytes)
    except ValueError as exc:
        raise DomainValidationError(str(exc)) from exc

    old_key = user.avatar_key
    stored = storage.upload_image(
        folder="avatars",
        owner_id=user.id,
        data=file_bytes,
        content_type=content_type,
        ext=ext,
    )

    user.avatar_key = stored.key
    db.commit()
    db.refresh(user)

    if old_key and old_key != stored.key:
        storage.delete_object(old_key)

    return user


def delete_user_avatar(
    db: Session,
    storage: S3MediaStorage,
    *,
    user: UserBase,
) -> UserBase:
    old_key = user.avatar_key
    user.avatar_key = None
    db.commit()
    db.refresh(user)

    storage.delete_object(old_key)
    return user


def get_user_avatar_bytes(
    db: Session,
    storage: S3MediaStorage,
    *,
    target_user_id: int,
    actor: UserBase,
) -> tuple[bytes, str]:
    target_user = get_user_by_id(db, target_user_id)

    if actor.id != target_user.id and not _has_active_link(
        db,
        user_a_id=actor.id,
        user_b_id=target_user.id,
    ):
        raise ForbiddenError("Нет доступа к аватару этого пользователя")

    if not target_user.avatar_key:
        raise NotFoundError("Аватар пользователя не найден")

    _, content_type = detect_image_format_from_key(target_user.avatar_key)
    data = storage.get_bytes(target_user.avatar_key)
    return data, content_type