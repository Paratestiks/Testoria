from datetime import datetime

from pydantic import ValidationError
import pytest

from app.core.enums import QuestionType, TextInputEventType, UserRole
from app.models import (
    AttemptAnswerBase,
    QuestionBase,
    QuestionOptionBase,
    TestInterpretationBase,
    TextInputEventBase,
    UserBase,
)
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
from app.schemas.relation import TestRecommendationCreate
from app.schemas.telemetry import (
    ClientTestReportRead,
    MyQuestionAnswerItem,
    MyTestAnswersRead,
    QuestionReportItem,
    TextInputEventBatchCreate,
)
from app.schemas.test import (
    QuestionOptionCreate,
    TestInterpretationCreate,
    TestInterpretationRead,
    TestSubmitRequest,
    TestSubmitResponse,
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
        avatar_key="media/avatars/1/avatar.png",
        created_at=datetime(2026, 12, 9, 12, 0, 0),
    )
    read_schema = UserRead.model_validate(orm_user)

    assert read_schema.id == 1
    assert read_schema.email == "anna.psy@example.com"
    assert read_schema.role == UserRole.PSYCHOLOGIST
    assert read_schema.referral_token == "ref_anna_01"
    assert read_schema.avatar_key == "media/avatars/1/avatar.png"
    assert not hasattr(read_schema, "password_hash")


def test_question_schemas_without_points_and_with_options() -> None:
    assert "points" not in QuestionCreate.model_fields
    assert "points" not in QuestionUpdate.model_fields
    assert "points" not in QuestionRead.model_fields
    assert "image_url" not in QuestionRead.model_fields
    assert "image_key" in QuestionRead.model_fields

    choice_question = QuestionCreate(
        test_id=1,
        question_type=QuestionType.SINGLE_CHOICE,
        prompt="Выберите вариант",
        position=1,
        options=[
            QuestionOptionCreate(text="Вариант 1", points=0, position=1),
            QuestionOptionCreate(text="Вариант 2", points=3, position=2),
        ],
    )
    assert len(choice_question.options) == 2

    valid_scale = QuestionCreate(
        test_id=1,
        question_type=QuestionType.SCALE,
        prompt="Оцените уровень стресса",
        position=2,
        scale_min=1,
        scale_max=10,
    )
    assert valid_scale.scale_min == 1
    assert valid_scale.scale_max == 10

    with pytest.raises(ValidationError):
        QuestionCreate(
            test_id=1,
            question_type=QuestionType.SCALE,
            prompt="Некорректная шкала",
            position=2,
            scale_min=10,
            scale_max=5,
        )

    valid_update = QuestionUpdate(scale_min=2, scale_max=8)
    assert valid_update.scale_min == 2
    assert valid_update.scale_max == 8

    with pytest.raises(ValidationError):
        QuestionUpdate(scale_min=10, scale_max=5)


def test_interpretation_recommendation_submit_and_telemetry_schemas() -> None:
    rec_create = TestRecommendationCreate(client_id=2, test_id=5)
    assert not hasattr(rec_create, "status")

    with pytest.raises(ValidationError):
        TestInterpretationCreate(
            min_score=10,
            max_score=5,
            title="Некорректный диапазон",
            description="min > max",
        )

    interp_orm = TestInterpretationBase(
        id=7,
        test_id=5,
        min_score=0,
        max_score=10,
        title="Низкий уровень",
        description="В пределах нормы",
    )
    interp_read = TestInterpretationRead.model_validate(interp_orm)
    assert interp_read.title == "Низкий уровень"

    submit_req = TestSubmitRequest(answers=[])
    assert submit_req.answers == []

    submit_resp = TestSubmitResponse(
        test_id=5,
        completed_recommendations_count=1,
        completed_at=datetime(2026, 12, 11, 12, 0, 0),
    )
    assert not hasattr(submit_resp, "total_score")
    assert not hasattr(submit_resp, "interpretation")

    my_answers = MyTestAnswersRead(
        test_id=5,
        test_title="Тест",
        answers=[
            MyQuestionAnswerItem(
                question_id=10,
                position=1,
                question_type=QuestionType.FREE_TEXT,
                prompt="Вопрос",
                text_value="Мой ответ",
            )
        ],
    )
    assert my_answers.answers[0].text_value == "Мой ответ"
    assert not hasattr(my_answers.answers[0], "score_earned")

    report = ClientTestReportRead(
        test_id=5,
        test_title="Тест",
        client_id=2,
        total_score=6,
        interpretation=interp_read,
        questions=[
            QuestionReportItem(
                question_id=10,
                position=1,
                question_type=QuestionType.SCALE,
                prompt="Шкала",
                score_earned=6,
                scale_value=6,
                time_spent_sec=14,
                back_returns_count=0,
                answer_changes_count=1,
            )
        ],
    )
    assert report.total_score == 6


def test_question_and_telemetry_read_from_orm() -> None:
    orm_option = QuestionOptionBase(
        id=3,
        question_id=10,
        text="Ответ A",
        points=2,
        position=1,
    )
    orm_question = QuestionBase(
        id=10,
        test_id=2,
        question_type=QuestionType.SINGLE_CHOICE,
        prompt="Выберите вариант",
        image_key="media/questions/2/q10.webp",
        position=2,
        scale_min=None,
        scale_max=None,
    )
    orm_question.options = [orm_option]

    question_read = QuestionRead.model_validate(orm_question)
    assert question_read.id == 10
    assert question_read.image_key == "media/questions/2/q10.webp"
    assert len(question_read.options) == 1
    assert question_read.options[0].points == 2

    answer_payload = AttemptAnswerUpsert(
        question_id=10,
        selected_option_ids_json="[3]",
        time_spent_sec=12,
        back_returns_count=1,
        answer_changes_count=2,
    )
    orm_answer = AttemptAnswerBase(
        id=50,
        question_id=answer_payload.question_id,
        client_id=3,
        selected_option_ids_json=answer_payload.selected_option_ids_json,
        scale_value=None,
        text_value=None,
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
    batch_payload = TextInputEventBatchCreate(events=[event_payload])
    assert len(batch_payload.events) == 1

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