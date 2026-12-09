from collections.abc import Generator
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.enums import LinkStatus, QuestionType, RecommendationStatus, TextInputEventType, UserRole
from app.db.base import Base
import app.models
from app.schemas.relation import (
    PsychologistClientLinkUpdate,
    PsychologistClientNoteCreate,
    TestRecommendationCreate,
    TestRecommendationUpdate,
)
from app.schemas.telemetry import AttemptAnswerUpsert, TextInputEventCreate
from app.schemas.test import QuestionCreate, QuestionUpdate, TestCreate
from app.schemas.user import UserCreate
from app.services import (
    DomainValidationError,
    ForbiddenError,
    create_note,
    create_question,
    create_recommendation,
    create_test,
    create_user,
    record_text_input_event,
    update_client_link_status,
    update_question,
    update_recommendation_status,
    upsert_attempt_answer,
)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as session:
        yield session
    Base.metadata.drop_all(engine)


def test_psychologist_registration_and_client_invite_linking(db_session: Session) -> None:
    psy = create_user(
        db_session,
        UserCreate(
            email="psy@example.com",
            password="password123",
            full_name="Психолог Анна",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    assert psy.referral_token is not None
    assert psy.password_hash != "password123"

    client = create_user(
        db_session,
        UserCreate(
            email="client@example.com",
            password="password123",
            full_name="Клиент Иван",
            role=UserRole.CLIENT,
            invite_token=psy.referral_token,
        ),
    )
    assert client.referral_token is None

    note = create_note(
        db_session,
        psychologist_id=psy.id,
        payload=PsychologistClientNoteCreate(client_id=client.id, note_text="Первая сессия"),
    )
    assert note.psychologist_id == psy.id
    assert note.client_id == client.id


def test_question_partial_update_checks_existing_db_bounds(db_session: Session) -> None:
    psy = create_user(
        db_session,
        UserCreate(
            email="psy2@example.com",
            password="password123",
            full_name="Психолог Олег",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    test_obj = create_test(
        db_session,
        author_id=psy.id,
        payload=TestCreate(title="Шкала тревожности", description=None),
    )
    question = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.SCALE,
            prompt="Оцените состояние",
            position=1,
            scale_min=0,
            scale_max=10,
        ),
    )

    with pytest.raises(DomainValidationError):
        update_question(
            db_session,
            question_id=question.id,
            actor_id=psy.id,
            payload=QuestionUpdate(scale_min=15),
        )


def test_disconnect_link_and_recommendation_sets_timestamps(db_session: Session) -> None:
    psy = create_user(
        db_session,
        UserCreate(
            email="psy3@example.com",
            password="password123",
            full_name="Психолог Мария",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    client = create_user(
        db_session,
        UserCreate(
            email="client3@example.com",
            password="password123",
            full_name="Клиент Дарья",
            role=UserRole.CLIENT,
            invite_token=psy.referral_token,
        ),
    )
    test_obj = create_test(
        db_session,
        author_id=psy.id,
        payload=TestCreate(title="Тест внимания", description="Базовый"),
    )
    rec = create_recommendation(
        db_session,
        psychologist_id=psy.id,
        payload=TestRecommendationCreate(client_id=client.id, test_id=test_obj.id),
    )
    assert rec.completed_at is None

    completed_rec = update_recommendation_status(
        db_session,
        recommendation_id=rec.id,
        actor_id=client.id,
        payload=TestRecommendationUpdate(status=RecommendationStatus.COMPLETED),
    )
    assert completed_rec.status == RecommendationStatus.COMPLETED
    assert completed_rec.completed_at is not None

    with pytest.raises(ForbiddenError):
        update_recommendation_status(
            db_session,
            recommendation_id=rec.id,
            actor_id=psy.id,
            payload=TestRecommendationUpdate(status=RecommendationStatus.COMPLETED),
        )

    from sqlalchemy import select
    from app.models import PsychologistClientLinkBase

    link = db_session.scalar(select(PsychologistClientLinkBase))
    assert link is not None
    disconnected = update_client_link_status(
        db_session,
        link_id=link.id,
        actor_id=psy.id,
        payload=PsychologistClientLinkUpdate(status=LinkStatus.DISCONNECTED),
    )
    assert disconnected.status == LinkStatus.DISCONNECTED
    assert disconnected.disconnected_at is not None


def test_answer_upsert_and_telemetry_event(db_session: Session) -> None:
    psy = create_user(
        db_session,
        UserCreate(
            email="psy4@example.com",
            password="password123",
            full_name="Психолог Елена",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    client = create_user(
        db_session,
        UserCreate(
            email="client4@example.com",
            password="password123",
            full_name="Клиент Павел",
            role=UserRole.CLIENT,
        ),
    )
    test_obj = create_test(
        db_session,
        author_id=psy.id,
        payload=TestCreate(title="Опросник", description=None),
    )
    question = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.FREE_TEXT,
            prompt="Как прошёл день?",
            position=1,
        ),
    )

    first = upsert_attempt_answer(
        db_session,
        client_id=client.id,
        payload=AttemptAnswerUpsert(
            question_id=question.id,
            text_value="Черновик",
            time_spent_sec=5,
            answer_changes_count=1,
        ),
    )
    second = upsert_attempt_answer(
        db_session,
        client_id=client.id,
        payload=AttemptAnswerUpsert(
            question_id=question.id,
            text_value="Итоговый текст",
            time_spent_sec=20,
            back_returns_count=1,
            answer_changes_count=2,
        ),
    )
    assert second.id == first.id
    assert second.text_value == "Итоговый текст"
    assert second.time_spent_sec == 20

    event = record_text_input_event(
        db_session,
        client_id=client.id,
        payload=TextInputEventCreate(
            question_id=question.id,
            t_ms=420,
            event_type=TextInputEventType.INSERT,
            pos=3,
            value="а",
            count=1,
        ),
    )
    assert event.client_id == client.id
    assert event.question_id == question.id