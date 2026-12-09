import hashlib
import secrets
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import LinkStatus, UserRole
from app.models import PsychologistClientLinkBase, UserBase
from app.schemas.user import UserCreate, UserUpdate
from app.services.exceptions import ConflictError, DomainValidationError, NotFoundError


def hash_password(raw_password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(raw_password.encode("utf-8"), salt=salt.encode("utf-8"), n=16384, r=8, p=1)
    return f"{salt}${digest.hex()}"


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


def get_user_by_id(db: Session, user_id: int) -> UserBase:
    user = db.get(UserBase, user_id)
    if user is None:
        raise NotFoundError(f"Пользователь с id={user_id} не найден")
    return user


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