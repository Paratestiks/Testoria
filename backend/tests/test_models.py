import pytest
from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.db.base import Base
from backend.app.models import (
    AttemptAnswerBase,
    PsychologistClientLinkBase,
    PsychologistClientNoteBase,
    QuestionBase,
    TestBase,
    TestRecommendationBase,
    TextInputEventBase,
    UserBase,
)
from backend.app.core.enums import QuestionType, TextInputEventType, UserRole


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as session:
        yield session
    Base.metadata.drop_all(engine)


def test_create_users_link_note_and_recommendation(db_session: Session) -> None:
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
        status="active",
    )
    note = PsychologistClientNoteBase(
        psychologist_id=psychologist.id,
        client_id=client.id,
        note_text="На первой встрече отмечал высокую утомляемость",
    )
    test = TestBase(
        author_id=psychologist.id,
        title="Оценка уровня стресса",
        description="Отвечайте честно",
    )
    db_session.add_all([link, note, test])
    db_session.flush()

    recommendation = TestRecommendationBase(
        psychologist_id=psychologist.id,
        client_id=client.id,
        test_id=test.id,
        status="pending",
    )
    db_session.add(recommendation)
    db_session.commit()

    raw_roles = db_session.execute(text("SELECT role FROM users ORDER BY id")).scalars().all()
    assert raw_roles == ["psychologist", "client"]
    assert psychologist.role == UserRole.PSYCHOLOGIST
    assert client.role == UserRole.CLIENT
    assert link.status == "active"
    assert note.note_text.startswith("На первой встрече")
    assert recommendation.status == "pending"


def test_question_defaults_answer_and_text_events_with_client(db_session: Session) -> None:
    author = UserBase(
        email="doc@example.com",
        full_name="Психолог Тест",
        role=UserRole.PSYCHOLOGIST,
        referral_token="ref_doc",
    )
    client = UserBase(
        email="client1@example.com",
        full_name="Клиент Один",
        role=UserRole.CLIENT,
    )
    db_session.add_all([author, client])
    db_session.flush()

    test = TestBase(author_id=author.id, title="Тест с картинкой")
    db_session.add(test)
    db_session.flush()

    question = QuestionBase(
        test_id=test.id,
        question_type=QuestionType.FREE_TEXT,
        prompt="Что лишнее на картинке?",
        image_url="/media/q1.png",
        position=1,
    )
    db_session.add(question)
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

    raw_q_type = db_session.execute(text("SELECT question_type FROM questions")).scalar_one()
    raw_event_types = (
        db_session.execute(text("SELECT event_type FROM text_input_events ORDER BY id"))
        .scalars()
        .all()
    )

    assert raw_q_type == "free_text"
    assert raw_event_types == ["insert", "delete"]
    assert question.question_type == QuestionType.FREE_TEXT
    assert question.points == 0
    assert question.image_url == "/media/q1.png"
    assert answer.client_id == client.id
    assert answer.time_spent_sec == 0
    assert answer.back_returns_count == 0
    assert answer.answer_changes_count == 0
    assert event_delete.client_id == client.id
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