from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.enums import QuestionType
from backend.app.db.base import Base

if TYPE_CHECKING:
    from backend.app.models.relation import TestRecommendationBase
    from backend.app.models.telemetry import AttemptAnswerBase, TextInputEventBase
    from backend.app.models.user import UserBase


class TestBase(Base):
    __tablename__ = "tests"

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
    )

    author: Mapped["UserBase"] = relationship(back_populates="tests_authored")
    questions: Mapped[list["QuestionBase"]] = relationship(
        back_populates="test",
        cascade="all, delete-orphan",
    )
    recommendations: Mapped[list["TestRecommendationBase"]] = relationship(
        back_populates="test",
        cascade="all, delete-orphan",
    )


class QuestionBase(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id"))
    question_type: Mapped[QuestionType] = mapped_column(
        Enum(
            QuestionType,
            name="question_type",
            values_callable=lambda enum_cls: [item.value for item in enum_cls]
        )
    )
    points: Mapped[int] = mapped_column(Integer, default=0)
    prompt: Mapped[str] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(512))
    position: Mapped[int] = mapped_column(Integer)
    scale_min: Mapped[int | None] = mapped_column(Integer)
    scale_max: Mapped[int | None] = mapped_column(Integer)

    test: Mapped["TestBase"] = relationship(back_populates="questions")
    answers: Mapped[list["AttemptAnswerBase"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )
    text_input_events: Mapped[list["TextInputEventBase"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )