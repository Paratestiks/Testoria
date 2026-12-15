from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import QuestionType
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.relation import TestRecommendationBase
    from app.models.telemetry import AttemptAnswerBase, TextInputEventBase
    from app.models.user import UserBase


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
    interpretations: Mapped[list["TestInterpretationBase"]] = relationship(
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
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        )
    )
    prompt: Mapped[str] = mapped_column(Text)
    image_key: Mapped[str | None] = mapped_column(String(512), nullable=True, default=None)
    position: Mapped[int] = mapped_column(Integer)
    scale_min: Mapped[int | None] = mapped_column(Integer)
    scale_max: Mapped[int | None] = mapped_column(Integer)

    test: Mapped["TestBase"] = relationship(back_populates="questions")
    options: Mapped[list["QuestionOptionBase"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )
    answers: Mapped[list["AttemptAnswerBase"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )
    text_input_events: Mapped[list["TextInputEventBase"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )


class QuestionOptionBase(Base):
    __tablename__ = "question_options"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    text: Mapped[str] = mapped_column(Text)
    points: Mapped[int] = mapped_column(Integer, default=0)
    position: Mapped[int] = mapped_column(Integer)

    question: Mapped["QuestionBase"] = relationship(back_populates="options")


class TestInterpretationBase(Base):
    __tablename__ = "test_interpretations"

    id: Mapped[int] = mapped_column(primary_key=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id"))
    min_score: Mapped[int] = mapped_column(Integer)
    max_score: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)

    test: Mapped["TestBase"] = relationship(back_populates="interpretations")