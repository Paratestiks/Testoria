from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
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
from app.models import (
    AttemptAnswerBase,
    PsychologistClientLinkBase,
    PsychologistClientNoteBase,
    QuestionBase,
    QuestionOptionBase,
    TestBase,
    TestInterpretationBase,
    TestRecommendationBase,
    TextInputEventBase,
    UserBase,
)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as session:
        yield session
    Base.metadata.drop_all(engine)


def test_question_has_no_points_column_and_supports_options_and_interpretations(
    db_session: Session,
) -> None:
    assert not hasattr(QuestionBase, "points")
    assert not hasattr(QuestionBase, "image_url")
    question_columns = {col.name for col in QuestionBase.__table__.columns}
    assert "points" not in question_columns
    assert "image_url" not in question_columns
    assert "image_key" in question_columns

    user_columns = {col.name for col in UserBase.__table__.columns}
    assert "avatar_key" in user_columns

    author = UserBase(
        email="doc@example.com",
        password_hash="hashed_pw",
        full_name="Психолог Тест",
        role=UserRole.PSYCHOLOGIST,
        referral_token="ref_doc",
        avatar_key="media/avatars/1/doc.png",
    )
    client = UserBase(
        email="client1@example.com",
        password_hash="hashed_pw",
        full_name="Клиент Один",
        role=UserRole.CLIENT,
    )
    db_session.add_all([author, client])
    db_session.flush()

    test_obj = TestBase(
        author_id=author.id,
        title="Тест с вариантами и интерпретацией",
        description="Проверка моделей",
    )
    db_session.add(test_obj)
    db_session.flush()

    choice_question = QuestionBase(
        test_id=test_obj.id,
        question_type=QuestionType.SINGLE_CHOICE,
        prompt="Выберите один вариант",
        image_key="media/questions/1/q1.png",
        position=1,
    )
    db_session.add(choice_question)
    db_session.flush()

    opt_low = QuestionOptionBase(
        question_id=choice_question.id,
        text="Низкий уровень",
        points=1,
        position=1,
    )
    opt_high = QuestionOptionBase(
        question_id=choice_question.id,
        text="Высокий уровень",
        points=5,
        position=2,
    )
    interp = TestInterpretationBase(
        test_id=test_obj.id,
        min_score=1,
        max_score=5,
        title="Базовый уровень",
        description="Интерпретация в диапазоне 1..5",
    )
    db_session.add_all([opt_low, opt_high, interp])
    db_session.commit()

    assert author.avatar_key == "media/avatars/1/doc.png"
    assert choice_question.image_key == "media/questions/1/q1.png"
    assert len(choice_question.options) == 2
    assert {opt.points for opt in choice_question.options} == {1, 5}
    assert len(test_obj.interpretations) == 1
    assert test_obj.interpretations[0].title == "Базовый уровень"


def test_create_users_link_note_recommendation_and_telemetry(db_session: Session) -> None:
    psychologist = UserBase(
        email="anna.psy@example.com",
        password_hash="hashed_pw",
        full_name="Анна Смирнова",
        role=UserRole.PSYCHOLOGIST,
        referral_token="ref_anna_01",
    )
    client = UserBase(
        email="ivan.client@example.com",
        password_hash="hashed_pw",
        full_name="Иван Петров",
        role=UserRole.CLIENT,
    )
    db_session.add_all([psychologist, client])
    db_session.flush()

    link = PsychologistClientLinkBase(
        psychologist_id=psychologist.id,
        client_id=client.id,
        status=LinkStatus.ACTIVE,
    )
    note = PsychologistClientNoteBase(
        psychologist_id=psychologist.id,
        client_id=client.id,
        note_text="На первой встрече отмечал высокую утомляемость",
    )
    test_obj = TestBase(
        author_id=psychologist.id,
        title="Оценка уровня стресса",
        description="Отвечайте честно",
    )
    db_session.add_all([link, note, test_obj])
    db_session.flush()

    recommendation = TestRecommendationBase(
        psychologist_id=psychologist.id,
        client_id=client.id,
        test_id=test_obj.id,
        status=RecommendationStatus.PENDING,
    )
    question = QuestionBase(
        test_id=test_obj.id,
        question_type=QuestionType.FREE_TEXT,
        prompt="Что лишнее на картинке?",
        image_key="media/questions/1/q1.png",
        position=1,
    )
    db_session.add_all([recommendation, question])
    db_session.flush()

    answer = AttemptAnswerBase(
        question_id=question.id,
        client_id=client.id,
        text_value="пр",
    )
    event_insert = TextInputEventBase(
        question_id=question.id,
        client_id=client.id,
        t_ms=10000,
        event_type=TextInputEventType.INSERT,
        pos=0,
        value="п",
    )
    event_delete = TextInputEventBase(
        question_id=question.id,
        client_id=client.id,
        t_ms=20300,
        event_type=TextInputEventType.DELETE,
        pos=1,
        count=1,
    )
    db_session.add_all([answer, event_insert, event_delete])
    db_session.commit()

    raw_roles = db_session.execute(text("SELECT role FROM users ORDER BY id")).scalars().all()
    raw_q_type = db_session.execute(text("SELECT question_type FROM questions")).scalar_one()
    raw_event_types = (
        db_session.execute(text("SELECT event_type FROM text_input_events ORDER BY id"))
        .scalars()
        .all()
    )

    assert raw_roles == ["psychologist", "client"]
    assert raw_q_type == "free_text"
    assert raw_event_types == ["insert", "delete"]
    assert link.status == LinkStatus.ACTIVE
    assert recommendation.status == RecommendationStatus.PENDING
    assert answer.time_spent_sec == 0
    assert answer.back_returns_count == 0
    assert answer.answer_changes_count == 0
    assert event_delete.count == 1
    assert len(question.text_input_events) == 2
    assert len(client.text_input_events) == 2


def test_unique_email_constraint(db_session: Session) -> None:
    user1 = UserBase(email="dup@example.com", full_name="Первый", role=UserRole.CLIENT)
    user2 = UserBase(email="dup@example.com", full_name="Второй", role=UserRole.CLIENT)
    db_session.add(user1)
    db_session.commit()

    db_session.add(user2)
    with pytest.raises(IntegrityError):
        db_session.commit()