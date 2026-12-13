from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import QuestionType, TextInputEventType
from app.schemas.test import TestInterpretationRead


class AttemptAnswerUpsert(BaseModel):
    question_id: int = Field(gt=0)
    selected_option_ids_json: str | None = None
    scale_value: int | None = None
    text_value: str | None = None
    time_spent_sec: int = Field(default=0, ge=0)
    back_returns_count: int = Field(default=0, ge=0)
    answer_changes_count: int = Field(default=0, ge=0)
    answer_history_json: str | None = None


class AttemptAnswerRead(AttemptAnswerUpsert):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    updated_at: datetime


class TextInputEventCreate(BaseModel):
    question_id: int = Field(gt=0)
    t_ms: int = Field(ge=0)
    event_type: TextInputEventType
    pos: int = Field(ge=0)
    value: str | None = Field(default=None, max_length=255)
    count: int = Field(default=0, ge=0)


class TextInputEventBatchCreate(BaseModel):
    events: list[TextInputEventCreate] = Field(min_length=1, max_length=500)


class TextInputEventRead(TextInputEventCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int


class ClientTestTelemetryRead(BaseModel):
    test_id: int
    client_id: int
    answers: list[AttemptAnswerRead]


class MyQuestionAnswerItem(BaseModel):
    question_id: int
    position: int
    question_type: QuestionType
    prompt: str
    selected_option_ids: list[int] = []
    selected_option_texts: list[str] = []
    scale_value: int | None = None
    text_value: str | None = None


class MyTestAnswersRead(BaseModel):
    test_id: int
    test_title: str
    answers: list[MyQuestionAnswerItem]


class QuestionReportItem(BaseModel):
    question_id: int
    position: int
    question_type: QuestionType
    prompt: str
    score_earned: int
    selected_option_ids: list[int] = []
    selected_option_texts: list[str] = []
    scale_value: int | None = None
    text_value: str | None = None
    time_spent_sec: int
    back_returns_count: int
    answer_changes_count: int
    answer_history_json: str | None = None


class ClientTestReportRead(BaseModel):
    test_id: int
    test_title: str
    client_id: int
    total_score: int
    interpretation: TestInterpretationRead | None = None
    questions: list[QuestionReportItem]