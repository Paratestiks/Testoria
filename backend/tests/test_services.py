from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.enums import (
    LinkStatus,
    QuestionType,
    RecommendationStatus,
    TextInputEventType,
    UserRole,
)
from app.db.base import Base
import app.models
from app.models import PsychologistClientLinkBase
from app.schemas.relation import (
    PsychologistClientLinkUpdate,
    PsychologistClientNoteCreate,
    TestRecommendationCreate,
    TestRecommendationUpdate,
)
from app.schemas.telemetry import (
    AttemptAnswerUpsert,
    TextInputEventBatchCreate,
    TextInputEventCreate,
)
from app.schemas.test import (
    QuestionAnswerSubmitItem,
    QuestionCreate,
    QuestionOptionCreate,
    QuestionUpdate,
    TestCreate,
    TestInterpretationCreate,
    TestSubmitRequest,
)
from app.schemas.user import UserCreate
from app.services.exceptions import (
    DomainValidationError,
    ForbiddenError,
    IncompleteTestSubmissionError,
)
from app.services.relation import (
    create_note,
    create_recommendation,
    update_client_link_status,
    update_recommendation_status,
)
from app.services.telemetry import (
    build_client_test_report,
    get_my_test_answers,
    record_text_input_event,
    record_text_input_events_batch,
    upsert_attempt_answer,
)
from app.services.test import (
    create_question,
    create_test,
    create_test_interpretation,
    submit_test_answers,
    update_question,
)
from app.services.user import create_user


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
        actor=psy,
        payload=PsychologistClientNoteCreate(client_id=client.id, note_text="Первая сессия"),
    )
    assert note.psychologist_id == psy.id
    assert note.client_id == client.id


def test_question_options_validation_and_scale_bounds(db_session: Session) -> None:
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
        actor=psy,
        payload=TestCreate(title="Шкала тревожности", description=None),
    )

    with pytest.raises(DomainValidationError):
        create_question(
            db_session,
            actor_id=psy.id,
            payload=QuestionCreate(
                test_id=test_obj.id,
                question_type=QuestionType.SINGLE_CHOICE,
                prompt="Вопрос без вариантов",
                position=1,
                options=[],
            ),
        )

    with pytest.raises(DomainValidationError):
        create_question(
            db_session,
            actor_id=psy.id,
            payload=QuestionCreate(
                test_id=test_obj.id,
                question_type=QuestionType.SCALE,
                prompt="Шкала с опциями",
                position=1,
                scale_min=1,
                scale_max=5,
                options=[QuestionOptionCreate(text="Опция", points=1, position=1)],
            ),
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


def test_submit_guard_scoring_interpretation_reassignment_and_client_visibility(
    db_session: Session,
) -> None:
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
        actor=psy,
        payload=TestCreate(title="Диагностика", description="Тест с баллами"),
    )

    q1 = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.SINGLE_CHOICE,
            prompt="Первый вопрос",
            position=1,
            options=[
                QuestionOptionCreate(text="Вариант А", points=2, position=1),
                QuestionOptionCreate(text="Вариант Б", points=7, position=2),
            ],
        ),
    )
    q2 = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.SCALE,
            prompt="Второй вопрос",
            position=2,
            scale_min=1,
            scale_max=5,
        ),
    )

    interp_low = create_test_interpretation(
        db_session,
        test_id=test_obj.id,
        actor_id=psy.id,
        payload=TestInterpretationCreate(
            min_score=1,
            max_score=6,
            title="Низкий суммарный балл",
            description="Минимальная выраженность",
        ),
    )
    create_test_interpretation(
        db_session,
        test_id=test_obj.id,
        actor_id=psy.id,
        payload=TestInterpretationCreate(
            min_score=7,
            max_score=12,
            title="Высокий суммарный балл",
            description="Повышенная выраженность",
        ),
    )

    with pytest.raises(DomainValidationError):
        create_test_interpretation(
            db_session,
            test_id=test_obj.id,
            actor_id=psy.id,
            payload=TestInterpretationCreate(
                min_score=5,
                max_score=8,
                title="Пересекающийся диапазон",
                description="Конфликт",
            ),
        )

    rec = create_recommendation(
        db_session,
        actor=psy,
        payload=TestRecommendationCreate(client_id=client.id, test_id=test_obj.id),
    )
    assert rec.status == RecommendationStatus.PENDING
    assert rec.completed_at is None

    with pytest.raises(DomainValidationError):
        update_recommendation_status(
            db_session,
            recommendation_id=rec.id,
            actor=client,
            payload=TestRecommendationUpdate(status=RecommendationStatus.COMPLETED),
        )

    opt_b_id = q1.options[1].id
    with pytest.raises(IncompleteTestSubmissionError) as exc_info:
        submit_test_answers(
            db_session,
            test_id=test_obj.id,
            actor=client,
            payload=TestSubmitRequest(
                answers=[
                    QuestionAnswerSubmitItem(
                        question_id=q1.id,
                        selected_option_ids_json=f"[{opt_b_id}]",
                        time_spent_sec=6,
                    ),
                ]
            ),
        )
    assert exc_info.value.missing_positions == [2]
    assert exc_info.value.missing_question_ids == [q2.id]

    total_score, interpretation, completed_count, completed_at = submit_test_answers(
        db_session,
        test_id=test_obj.id,
        actor=client,
        payload=TestSubmitRequest(
            answers=[
                QuestionAnswerSubmitItem(
                    question_id=q1.id,
                    selected_option_ids_json=f"[{opt_b_id}]",
                    time_spent_sec=6,
                ),
                QuestionAnswerSubmitItem(
                    question_id=q2.id,
                    scale_value=4,
                    time_spent_sec=9,
                ),
            ]
        ),
    )
    assert total_score == 11
    assert interpretation is not None
    assert interpretation.title == "Высокий суммарный балл"
    assert interpretation.id != interp_low.id
    assert completed_count == 1
    assert completed_at is not None
    assert rec.status == RecommendationStatus.COMPLETED
    assert rec.completed_at is not None

    my_answers = get_my_test_answers(db_session, actor=client, test_id=test_obj.id)
    assert my_answers.test_id == test_obj.id
    assert len(my_answers.answers) == 2
    assert my_answers.answers[0].selected_option_texts == ["Вариант Б"]
    assert not hasattr(my_answers, "total_score")
    assert not hasattr(my_answers, "interpretation")

    report = build_client_test_report(
        db_session,
        actor=psy,
        test_id=test_obj.id,
        client_id=client.id,
    )
    assert report.total_score == 11
    assert report.interpretation is not None
    assert report.interpretation.title == "Высокий суммарный балл"

    with pytest.raises(DomainValidationError):
        upsert_attempt_answer(
            db_session,
            actor=client,
            payload=AttemptAnswerUpsert(question_id=q2.id, scale_value=2),
        )

    new_rec = create_recommendation(
        db_session,
        actor=psy,
        payload=TestRecommendationCreate(client_id=client.id, test_id=test_obj.id),
    )
    assert new_rec.status == RecommendationStatus.PENDING

    updated_draft = upsert_attempt_answer(
        db_session,
        actor=client,
        payload=AttemptAnswerUpsert(question_id=q2.id, scale_value=2, time_spent_sec=4),
    )
    assert updated_draft.scale_value == 2


def test_disconnect_link_and_batch_telemetry_events(db_session: Session) -> None:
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
            invite_token=psy.referral_token,
        ),
    )
    test_obj = create_test(
        db_session,
        actor=psy,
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

    single_event = record_text_input_event(
        db_session,
        actor=client,
        payload=TextInputEventCreate(
            question_id=question.id,
            t_ms=420,
            event_type=TextInputEventType.INSERT,
            pos=0,
            value="О",
            count=0,
        ),
    )
    assert single_event.client_id == client.id

    batch_events = record_text_input_events_batch(
        db_session,
        actor=client,
        payload=TextInputEventBatchCreate(
            events=[
                TextInputEventCreate(
                    question_id=question.id,
                    t_ms=520,
                    event_type=TextInputEventType.INSERT,
                    pos=1,
                    value="к",
                    count=1,
                ),
                TextInputEventCreate(
                    question_id=question.id,
                    t_ms=700,
                    event_type=TextInputEventType.DELETE,
                    pos=2,
                    count=1,
                ),
            ]
        ),
    )
    assert len(batch_events) == 2

    with pytest.raises(ForbiddenError):
        build_client_test_report(
            db_session,
            actor=client,
            test_id=test_obj.id,
            client_id=client.id,
        )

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