from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.enums import TextInputEventType
from backend.app.db.base import Base

if TYPE_CHECKING:
    from backend.app.models.test import QuestionBase
    from backend.app.models.user import UserBase


class AttemptAnswerBase(Base):
    __tablename__ = "attempt_answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    selected_option_ids_json: Mapped[str | None] = mapped_column(Text)
    scale_value: Mapped[int | None] = mapped_column(Integer)
    text_value: Mapped[str | None] = mapped_column(Text)
    time_spent_sec: Mapped[int] = mapped_column(Integer, default=0)
    back_returns_count: Mapped[int] = mapped_column(Integer, default=0)
    answer_changes_count: Mapped[int] = mapped_column(Integer, default=0)
    answer_history_json: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    question: Mapped["QuestionBase"] = relationship(back_populates="answers")
    client: Mapped["UserBase"] = relationship(back_populates="attempt_answers")


class TextInputEventBase(Base):
    __tablename__ = "text_input_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    t_ms: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[TextInputEventType] = mapped_column(
        Enum(
            TextInputEventType,
            name="text_input_event_type",
            values_callable=lambda enum_cls: [item.value for item in enum_cls]
        )
    )
    pos: Mapped[int] = mapped_column(Integer)
    value: Mapped[str | None] = mapped_column(String(255))
    count: Mapped[int] = mapped_column(Integer, default=0)

    question: Mapped["QuestionBase"] = relationship(back_populates="text_input_events")
    client: Mapped["UserBase"] = relationship(back_populates="text_input_events")