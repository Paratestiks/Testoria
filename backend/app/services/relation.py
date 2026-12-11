import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import LinkStatus, RecommendationStatus, UserRole
from app.core.utils import utc_now_naive
from app.models import (
    AttemptAnswerBase,
    PsychologistClientLinkBase,
    PsychologistClientNoteBase,
    QuestionBase,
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


def _get_note_or_raise(db: Session, note_id: int) -> PsychologistClientNoteBase:
    note = db.get(PsychologistClientNoteBase, note_id)
    if note is None:
        raise NotFoundError(f"Заметка с id={note_id} не найдена")
    return note


def _get_recommendation_or_raise(db: Session, recommendation_id: int) -> TestRecommendationBase:
    recommendation = db.get(TestRecommendationBase, recommendation_id)
    if recommendation is None:
        raise NotFoundError(f"Рекомендация с id={recommendation_id} не найдена")
    return recommendation


def _has_completed_test_answers(db: Session, client_id: int, test_id: int) -> bool:
    answered_question_id = db.scalar(
        select(AttemptAnswerBase.id)
        .join(QuestionBase, AttemptAnswerBase.question_id == QuestionBase.id)
        .where(
            AttemptAnswerBase.client_id == client_id,
            QuestionBase.test_id == test_id,
        )
        .limit(1)
    )
    return answered_question_id is not None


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
            "Связь возможна только между психологом и клиентом (связь психолог-психолог запрещена)"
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
    return update_client_link_status(
        db=db,
        link_id=link_id,
        actor_id=actor_id,
        payload=PsychologistClientLinkUpdate(status=LinkStatus.DISCONNECTED),
    )


def create_note(
    db: Session,
    actor: UserBase,
    payload: PsychologistClientNoteCreate,
) -> PsychologistClientNoteBase:
    _ensure_psychologist(actor)
    client = get_user_by_id(db, payload.client_id)
    _ensure_active_link(db, actor.id, client.id)

    note = PsychologistClientNoteBase(
        psychologist_id=actor.id,
        client_id=client.id,
        note_text=payload.note_text.strip(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def list_notes(
    db: Session,
    actor: UserBase,
    client_id: int | None = None,
) -> list[PsychologistClientNoteBase]:
    _ensure_psychologist(actor)
    stmt = select(PsychologistClientNoteBase).where(
        PsychologistClientNoteBase.psychologist_id == actor.id
    )
    if client_id is not None:
        stmt = stmt.where(PsychologistClientNoteBase.client_id == client_id)
    stmt = stmt.order_by(PsychologistClientNoteBase.id.desc())
    return list(db.scalars(stmt).all())


def get_note_for_psychologist(
    db: Session,
    note_id: int,
    actor: UserBase,
) -> PsychologistClientNoteBase:
    _ensure_psychologist(actor)
    note = _get_note_or_raise(db, note_id)
    if note.psychologist_id != actor.id:
        raise ForbiddenError("Просматривать заметку может только создавший её психолог")
    return note


def update_note(
    db: Session,
    note_id: int,
    actor: UserBase,
    payload: PsychologistClientNoteUpdate,
) -> PsychologistClientNoteBase:
    _ensure_psychologist(actor)
    note = _get_note_or_raise(db, note_id)
    if note.psychologist_id != actor.id:
        raise ForbiddenError("Редактировать заметку может только создавший её психолог")

    note.note_text = payload.note_text.strip()
    db.commit()
    db.refresh(note)
    return note


def create_recommendation(
    db: Session,
    actor: UserBase,
    payload: TestRecommendationCreate,
) -> TestRecommendationBase:
    _ensure_psychologist(actor)
    client = get_user_by_id(db, payload.client_id)
    _ensure_active_link(db, actor.id, client.id)

    test = db.get(TestBase, payload.test_id)
    if test is None:
        raise NotFoundError(f"Тест с id={payload.test_id} не найден")

    recommendation = TestRecommendationBase(
        psychologist_id=actor.id,
        client_id=client.id,
        test_id=test.id,
        status=RecommendationStatus.PENDING,
        completed_at=None,
    )
    db.add(recommendation)
    db.commit()
    db.refresh(recommendation)
    return recommendation


def list_recommendations(
    db: Session,
    actor: UserBase,
    client_id: int | None = None,
    status_filter: RecommendationStatus | None = None,
) -> list[TestRecommendationBase]:
    if actor.role == UserRole.PSYCHOLOGIST:
        stmt = select(TestRecommendationBase).where(
            TestRecommendationBase.psychologist_id == actor.id
        )
        if client_id is not None:
            stmt = stmt.where(TestRecommendationBase.client_id == client_id)
    elif actor.role == UserRole.CLIENT:
        if client_id is not None and client_id != actor.id:
            raise ForbiddenError("Клиент может просматривать только свои рекомендации")
        stmt = select(TestRecommendationBase).where(
            TestRecommendationBase.client_id == actor.id
        )
    else:
        raise ForbiddenError("Недопустимая роль пользователя")

    if status_filter is not None:
        stmt = stmt.where(TestRecommendationBase.status == status_filter)

    stmt = stmt.order_by(TestRecommendationBase.id.desc())
    return list(db.scalars(stmt).all())


def update_recommendation_status(
    db: Session,
    recommendation_id: int,
    actor: UserBase,
    payload: TestRecommendationUpdate,
) -> TestRecommendationBase:
    recommendation = _get_recommendation_or_raise(db, recommendation_id)

    if payload.status == RecommendationStatus.COMPLETED:
        if actor.id != recommendation.client_id:
            raise ForbiddenError("Отметить рекомендацию выполненной может только назначенный клиент")
        if not _has_completed_test_answers(
            db, client_id=recommendation.client_id, test_id=recommendation.test_id
        ):
            raise DomainValidationError(
                "Нельзя завершить рекомендацию, пока клиент не отправил ответы по тесту"
            )
        recommendation.status = RecommendationStatus.COMPLETED
        if recommendation.completed_at is None:
            recommendation.completed_at = utc_now_naive()
    elif payload.status == RecommendationStatus.PENDING:
        if actor.id not in (recommendation.psychologist_id, recommendation.client_id):
            raise ForbiddenError("Нет прав на изменение статуса рекомендации")
        recommendation.status = RecommendationStatus.PENDING
        recommendation.completed_at = None

    db.commit()
    db.refresh(recommendation)
    return recommendation


def complete_recommendation_after_test(
    db: Session,
    recommendation_id: int,
    actor: UserBase,
) -> TestRecommendationBase:
    return update_recommendation_status(
        db=db,
        recommendation_id=recommendation_id,
        actor=actor,
        payload=TestRecommendationUpdate(status=RecommendationStatus.COMPLETED),
    )