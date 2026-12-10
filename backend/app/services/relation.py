import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import LinkStatus, RecommendationStatus, UserRole
from app.core.utils import utc_now_naive
from app.models import (
    PsychologistClientLinkBase,
    PsychologistClientNoteBase,
    TestBase,
    TestRecommendationBase,
    UserBase,
)
from app.schemas.relation import (
    PsychologistClientLinkCreate,
    PsychologistClientLinkUpdate,
    PsychologistClientNoteCreate,
    PsychologistClientNoteUpdate,
    TestRecommendationCreate,
    TestRecommendationUpdate,
)
from app.services.exceptions import (
    ConflictError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
)
from app.services.user import get_user_by_id


def _ensure_psychologist(user: UserBase) -> None:
    if user.role != UserRole.PSYCHOLOGIST:
        raise ForbiddenError("Действие доступно только пользователю с ролью психолога")


def _ensure_client(user: UserBase) -> None:
    if user.role != UserRole.CLIENT:
        raise ForbiddenError("Действие доступно только пользователю с ролью клиента")


def _ensure_active_link(db: Session, psychologist_id: int, client_id: int) -> None:
    active_link = db.scalar(
        select(PsychologistClientLinkBase.id).where(
            PsychologistClientLinkBase.psychologist_id == psychologist_id,
            PsychologistClientLinkBase.client_id == client_id,
            PsychologistClientLinkBase.status == LinkStatus.ACTIVE,
        )
    )
    if active_link is None:
        raise ForbiddenError("Нет активной связи между психологом и клиентом")


def _generate_unique_referral_token(db: Session) -> str:
    for _ in range(10):
        token = secrets.token_urlsafe(16)
        exists = db.scalar(select(UserBase.id).where(UserBase.referral_token == token))
        if exists is None:
            return token
    raise ConflictError("Не удалось сгенерировать уникальный реферальный токен")


def create_or_rotate_referral_token(
    db: Session,
    actor: UserBase,
    *,
    force_rotate: bool = False,
) -> UserBase:
    _ensure_psychologist(actor)
    psychologist = get_user_by_id(db, actor.id)

    if psychologist.referral_token is None or force_rotate:
        psychologist.referral_token = _generate_unique_referral_token(db)
        db.commit()
        db.refresh(psychologist)

    return psychologist


def _create_active_link_between(
    db: Session,
    psychologist: UserBase,
    client: UserBase,
) -> PsychologistClientLinkBase:
    _ensure_psychologist(psychologist)
    if client.role != UserRole.CLIENT:
        raise DomainValidationError(
            "Связь возможна только между психологом и клиентом"
        )
    if psychologist.id == client.id:
        raise DomainValidationError("Нельзя создать связь с самим собой")

    existing_active = db.scalar(
        select(PsychologistClientLinkBase.id).where(
            PsychologistClientLinkBase.psychologist_id == psychologist.id,
            PsychologistClientLinkBase.client_id == client.id,
            PsychologistClientLinkBase.status == LinkStatus.ACTIVE,
        )
    )
    if existing_active is not None:
        raise ConflictError("Активная связь между этим психологом и клиентом уже существует")

    link = PsychologistClientLinkBase(
        psychologist_id=psychologist.id,
        client_id=client.id,
        status=LinkStatus.ACTIVE,
        disconnected_at=None,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def create_client_link(
    db: Session,
    actor: UserBase,
    payload: PsychologistClientLinkCreate,
) -> PsychologistClientLinkBase:
    _ensure_psychologist(actor)
    psychologist = get_user_by_id(db, actor.id)
    client = get_user_by_id(db, payload.client_id)
    return _create_active_link_between(db, psychologist=psychologist, client=client)


def link_client_by_referral_token(
    db: Session,
    actor: UserBase,
    referral_token: str,
) -> PsychologistClientLinkBase:
    _ensure_client(actor)
    client = get_user_by_id(db, actor.id)

    normalized_token = referral_token.strip()
    if not normalized_token:
        raise DomainValidationError("Реферальный токен не может быть пустым")

    psychologist = db.scalar(
        select(UserBase).where(
            UserBase.referral_token == normalized_token,
            UserBase.role == UserRole.PSYCHOLOGIST,
        )
    )
    if psychologist is None:
        raise NotFoundError("Психолог с указанным реферальным токеном не найден")

    return _create_active_link_between(db, psychologist=psychologist, client=client)


def list_user_links(
    db: Session,
    actor: UserBase,
    status_filter: LinkStatus | None = None,
) -> list[PsychologistClientLinkBase]:
    if actor.role == UserRole.PSYCHOLOGIST:
        stmt = select(PsychologistClientLinkBase).where(
            PsychologistClientLinkBase.psychologist_id == actor.id
        )
    elif actor.role == UserRole.CLIENT:
        stmt = select(PsychologistClientLinkBase).where(
            PsychologistClientLinkBase.client_id == actor.id
        )
    else:
        raise ForbiddenError("Недопустимая роль пользователя")

    if status_filter is not None:
        stmt = stmt.where(PsychologistClientLinkBase.status == status_filter)

    stmt = stmt.order_by(PsychologistClientLinkBase.id.desc())
    return list(db.scalars(stmt).all())


def update_client_link_status(
    db: Session,
    link_id: int,
    actor_id: int,
    payload: PsychologistClientLinkUpdate,
) -> PsychologistClientLinkBase:
    link = db.get(PsychologistClientLinkBase, link_id)
    if link is None:
        raise NotFoundError(f"Связь с id={link_id} не найдена")
    if actor_id not in (link.psychologist_id, link.client_id):
        raise ForbiddenError("Нет прав на изменение этой связи")

    if payload.status == LinkStatus.DISCONNECTED:
        link.status = LinkStatus.DISCONNECTED
        if link.disconnected_at is None:
            link.disconnected_at = utc_now_naive()
    elif payload.status == LinkStatus.ACTIVE:
        psychologist = get_user_by_id(db, link.psychologist_id)
        client = get_user_by_id(db, link.client_id)
        if psychologist.role != UserRole.PSYCHOLOGIST or client.role != UserRole.CLIENT:
            raise DomainValidationError("Связь психолог-психолог недопустима")

        duplicate_active = db.scalar(
            select(PsychologistClientLinkBase.id).where(
                PsychologistClientLinkBase.psychologist_id == link.psychologist_id,
                PsychologistClientLinkBase.client_id == link.client_id,
                PsychologistClientLinkBase.status == LinkStatus.ACTIVE,
                PsychologistClientLinkBase.id != link.id,
            )
        )
        if duplicate_active is not None:
            raise ConflictError("Уже существует другая активная связь между этими пользователями")

        link.status = LinkStatus.ACTIVE
        link.disconnected_at = None

    db.commit()
    db.refresh(link)
    return link


def disconnect_client_link(
    db: Session,
    link_id: int,
    actor_id: int,
) -> PsychologistClientLinkBase:
    """Отвязка клиента от психолога"""
    return update_client_link_status(
        db=db,
        link_id=link_id,
        actor_id=actor_id,
        payload=PsychologistClientLinkUpdate(status=LinkStatus.DISCONNECTED),
    )


def create_note(
    db: Session,
    psychologist_id: int,
    payload: PsychologistClientNoteCreate,
) -> PsychologistClientNoteBase:
    psychologist = get_user_by_id(db, psychologist_id)
    _ensure_psychologist(psychologist)
    get_user_by_id(db, payload.client_id)
    _ensure_active_link(db, psychologist.id, payload.client_id)

    note = PsychologistClientNoteBase(
        psychologist_id=psychologist.id,
        client_id=payload.client_id,
        note_text=payload.note_text.strip(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def update_note(
    db: Session,
    note_id: int,
    psychologist_id: int,
    payload: PsychologistClientNoteUpdate,
) -> PsychologistClientNoteBase:
    note = db.get(PsychologistClientNoteBase, note_id)
    if note is None:
        raise NotFoundError(f"Заметка с id={note_id} не найдена")
    if note.psychologist_id != psychologist_id:
        raise ForbiddenError("Редактировать заметку может только создавший её психолог")

    note.note_text = payload.note_text.strip()
    db.commit()
    db.refresh(note)
    return note


def create_recommendation(
    db: Session,
    psychologist_id: int,
    payload: TestRecommendationCreate,
) -> TestRecommendationBase:
    psychologist = get_user_by_id(db, psychologist_id)
    _ensure_psychologist(psychologist)
    get_user_by_id(db, payload.client_id)
    _ensure_active_link(db, psychologist.id, payload.client_id)

    test = db.get(TestBase, payload.test_id)
    if test is None:
        raise NotFoundError(f"Тест с id={payload.test_id} не найден")

    completed_at = utc_now_naive() if payload.status == RecommendationStatus.COMPLETED else None
    recommendation = TestRecommendationBase(
        psychologist_id=psychologist.id,
        client_id=payload.client_id,
        test_id=test.id,
        status=payload.status,
        completed_at=completed_at,
    )
    db.add(recommendation)
    db.commit()
    db.refresh(recommendation)
    return recommendation


def update_recommendation_status(
    db: Session,
    recommendation_id: int,
    actor_id: int,
    payload: TestRecommendationUpdate,
) -> TestRecommendationBase:
    recommendation = db.get(TestRecommendationBase, recommendation_id)
    if recommendation is None:
        raise NotFoundError(f"Рекомендация с id={recommendation_id} не найдена")

    if payload.status == RecommendationStatus.COMPLETED and actor_id != recommendation.client_id:
        raise ForbiddenError("Отметить рекомендацию выполненной может только назначенный клиент")
    if payload.status == RecommendationStatus.PENDING and actor_id not in (
        recommendation.psychologist_id,
        recommendation.client_id,
    ):
        raise ForbiddenError("Нет прав на изменение статуса рекомендации")

    recommendation.status = payload.status
    if payload.status == RecommendationStatus.COMPLETED:
        recommendation.completed_at = utc_now_naive()
    elif payload.status == RecommendationStatus.PENDING:
        recommendation.completed_at = None

    db.commit()
    db.refresh(recommendation)
    return recommendation