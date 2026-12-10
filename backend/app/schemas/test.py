from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.enums import QuestionType


def _validate_scale_pair(scale_min: int | None, scale_max: int | None) -> None:
    if scale_min is not None and scale_max is not None and scale_min >= scale_max:
        raise ValueError("scale_min должен быть меньше scale_max")


class QuestionBaseSchema(BaseModel):
    question_type: QuestionType
    points: int = Field(default=0, ge=0)
    prompt: str = Field(min_length=1)
    image_url: str | None = Field(default=None, max_length=512)
    position: int = Field(ge=1)
    scale_min: int | None = None
    scale_max: int | None = None

    @model_validator(mode="after")
    def validate_scale_bounds(self) -> "QuestionBaseSchema":
        _validate_scale_pair(self.scale_min, self.scale_max)
        return self


class QuestionCreate(QuestionBaseSchema):
    test_id: int = Field(gt=0)


class QuestionUpdate(BaseModel):
    question_type: QuestionType | None = None
    points: int | None = Field(default=None, ge=0)
    prompt: str | None = Field(default=None, min_length=1)
    image_url: str | None = Field(default=None, max_length=512)
    position: int | None = Field(default=None, ge=1)
    scale_min: int | None = None
    scale_max: int | None = None

    @model_validator(mode="after")
    def validate_scale_bounds(self) -> "QuestionUpdate":
        _validate_scale_pair(self.scale_min, self.scale_max)
        return self


class QuestionRead(QuestionBaseSchema):
    model_config = ConfigDict(from_attributes=True)

    id: int
    test_id: int


class QuestionImageUploadResponse(BaseModel):
    question_id: int
    image_url: str


class TestBaseSchema(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None


class TestCreate(TestBaseSchema):
    pass


class TestUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None


class TestRead(TestBaseSchema):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author_id: int
    created_at: datetime


class TestDetailRead(TestRead):
    questions: list[QuestionRead] = []


class QuestionAnswerSubmitItem(BaseModel):
    question_id: int = Field(gt=0)
    selected_option_ids_json: str | None = None
    scale_value: int | None = None
    text_value: str | None = None
    time_spent_sec: int = Field(default=0, ge=0)
    back_returns_count: int = Field(default=0, ge=0)
    answer_changes_count: int = Field(default=0, ge=0)
    answer_history_json: str | None = None


class TestSubmitRequest(BaseModel):
    answers: list[QuestionAnswerSubmitItem] = []


class TestSubmitResponse(BaseModel):
    test_id: int
    completed_recommendations_count: int
    completed_at: datetime