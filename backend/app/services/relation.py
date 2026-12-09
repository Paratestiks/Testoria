from datetime import datetime, timezone
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.enums import LinkStatus, RecommendationStatus, UserRole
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
from app.services.exceptions import DomainValidationError, ForbiddenError, NotFoundError
from app.services.user import get_user_by_id


def _ensure_psychologist(user: UserBase) -> None:
    if user.role != UserRole.PSYCHOLOGIST:
        raise ForbiddenError("Действие доступно только пользователю с ролью психолога")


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


def create_client_link(
    db: Session,
    psychologist_id: int,
    payload: PsychologistClientLinkCreate,
) -> PsychologistClientLinkBase:
    psychologist = get_user_by_id(db, psychologist_id)
    _ensure_psychologist(psychologist)

    client = get_user_by_id(db, payload.client_id)
    if client.role != UserRole.CLIENT:
        raise DomainValidationError("Связать можно только пользователя с ролью клиента")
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
        raise DomainValidationError("Активная связь с этим клиентом уже существует")

    disconnected_at = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        if payload.status == LinkStatus.DISCONNECTED
        else None
    )
    link = PsychologistClientLinkBase(
        psychologist_id=psychologist.id,
        client_id=client.id,
        status=payload.status,
        disconnected_at=disconnected_at,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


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

    link.status = payload.status
    if payload.status == LinkStatus.DISCONNECTED:
        link.disconnected_at = datetime.now(timezone.utc).replace(tzinfo=None)
    elif payload.status == LinkStatus.ACTIVE:
        link.disconnected_at = None

    db.commit()
    db.refresh(link)
    return link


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

    completed_at = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        if payload.status == RecommendationStatus.COMPLETED
        else None
    )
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
        recommendation.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    elif payload.status == RecommendationStatus.PENDING:
        recommendation.completed_at = None

    db.commit()
    db.refresh(recommendation)
    return recommendation