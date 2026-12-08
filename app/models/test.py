from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import QuestionType
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.relation import TestRecommendation
    from app.models.telemetry import AttemptAnswer, TextInputEvent
    from app.models.user import User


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

    author: Mapped["User"] = relationship(back_populates="tests_authored")
    questions: Mapped[list["Question"]] = relationship(
        back_populates="test",
        cascade="all, delete-orphan",
    )
    recommendations: Mapped[list["TestRecommendation"]] = relationship(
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

    test: Mapped["Test"] = relationship(back_populates="questions")
    answers: Mapped[list["AttemptAnswer"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )
    text_input_events: Mapped[list["TextInputEvent"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )