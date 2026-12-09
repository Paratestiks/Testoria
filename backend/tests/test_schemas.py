from datetime import datetime

from pydantic import ValidationError
import pytest

from app.core.enums import QuestionType, TextInputEventType, UserRole
from app.models import AttemptAnswerBase, QuestionBase, TextInputEventBase, UserBase
from app.schemas import (
    AttemptAnswerRead,
    AttemptAnswerUpsert,
    QuestionCreate,
    QuestionRead,
    QuestionUpdate,
    TextInputEventCreate,
    TextInputEventRead,
    UserCreate,
    UserRead,
)


def test_user_create_and_read_from_orm() -> None:
    payload = UserCreate(
        email="anna.psy@example.com",
        password="secret_password",
        full_name="Анна Смирнова",
        role=UserRole.PSYCHOLOGIST,
        invite_token=None,
    )
    assert payload.role == UserRole.PSYCHOLOGIST
    assert not hasattr(payload, "referral_token")

    orm_user = UserBase(
        id=1,
        email=str(payload.email),
        password_hash="hashed_secret",
        full_name=payload.full_name,
        role=payload.role,
        referral_token="ref_anna_01",
        created_at=datetime(2026, 12, 9, 12, 0, 0),
    )
    read_schema = UserRead.model_validate(orm_user)

    assert read_schema.id == 1
    assert read_schema.email == "anna.psy@example.com"
    assert read_schema.role == UserRole.PSYCHOLOGIST
    assert read_schema.referral_token == "ref_anna_01"
    assert not hasattr(read_schema, "password_hash")


def test_question_scale_validation_on_create_and_update() -> None:
    valid_question = QuestionCreate(
        test_id=1,
        question_type=QuestionType.SCALE,
        prompt="Оцените уровень стресса",
        position=1,
        scale_min=1,
        scale_max=10,
    )
    assert valid_question.scale_min == 1
    assert valid_question.scale_max == 10

    with pytest.raises(ValidationError):
        QuestionCreate(
            test_id=1,
            question_type=QuestionType.SCALE,
            prompt="Некорректная шкала",
            position=1,
            scale_min=10,
            scale_max=5,
        )

    valid_update = QuestionUpdate(scale_min=2, scale_max=8)
    assert valid_update.scale_min == 2
    assert valid_update.scale_max == 8

    with pytest.raises(ValidationError):
        QuestionUpdate(scale_min=10, scale_max=5)


def test_question_and_telemetry_read_from_orm() -> None:
    orm_question = QuestionBase(
        id=10,
        test_id=2,
        question_type=QuestionType.FREE_TEXT,
        points=5,
        prompt="Опишите ситуацию",
        image_url=None,
        position=2,
        scale_min=None,
        scale_max=None,
    )
    question_read = QuestionRead.model_validate(orm_question)
    assert question_read.id == 10
    assert question_read.question_type == QuestionType.FREE_TEXT

    answer_payload = AttemptAnswerUpsert(
        question_id=10,
        text_value="Мой ответ",
        time_spent_sec=12,
        back_returns_count=1,
        answer_changes_count=2,
    )
    orm_answer = AttemptAnswerBase(
        id=50,
        question_id=answer_payload.question_id,
        client_id=3,
        selected_option_ids_json=None,
        scale_value=None,
        text_value=answer_payload.text_value,
        time_spent_sec=answer_payload.time_spent_sec,
        back_returns_count=answer_payload.back_returns_count,
        answer_changes_count=answer_payload.answer_changes_count,
        answer_history_json=None,
        updated_at=datetime(2026, 12, 9, 12, 5, 0),
    )
    answer_read = AttemptAnswerRead.model_validate(orm_answer)
    assert answer_read.id == 50
    assert answer_read.client_id == 3

    event_payload = TextInputEventCreate(
        question_id=10,
        t_ms=1500,
        event_type=TextInputEventType.INSERT,
        pos=0,
        value="а",
        count=0,
    )
    orm_event = TextInputEventBase(
        id=100,
        question_id=event_payload.question_id,
        client_id=3,
        t_ms=event_payload.t_ms,
        event_type=event_payload.event_type,
        pos=event_payload.pos,
        value=event_payload.value,
        count=event_payload.count,
    )
    event_read = TextInputEventRead.model_validate(orm_event)
    assert event_read.id == 100
    assert event_read.client_id == 3
    assert event_read.event_type == TextInputEventType.INSERT