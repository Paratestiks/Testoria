from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.core.enums import UserRole

if TYPE_CHECKING:
    from app.models.relation import PsychologistClientLinkBase, PsychologistClientNoteBase, TestRecommendationBase
    from app.models.telemetry import AttemptAnswerBase, TextInputEventBase
    from app.models.test import TestBase


class UserBase(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            name="user_role",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        nullable=False,
    )
    avatar_key: Mapped[str | None] = mapped_column(String(512), nullable=True, default=None)
    referral_token: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
        nullable=False,
    )

    tests_authored: Mapped[list["TestBase"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan",
    )
    psychologist_links: Mapped[list["PsychologistClientLinkBase"]] = relationship(
        foreign_keys="PsychologistClientLinkBase.psychologist_id",
        back_populates="psychologist",
    )
    client_links: Mapped[list["PsychologistClientLinkBase"]] = relationship(
        foreign_keys="PsychologistClientLinkBase.client_id",
        back_populates="client",
    )
    notes_written: Mapped[list["PsychologistClientNoteBase"]] = relationship(
        foreign_keys="PsychologistClientNoteBase.psychologist_id",
        back_populates="psychologist",
    )
    notes_about_client: Mapped[list["PsychologistClientNoteBase"]] = relationship(
        foreign_keys="PsychologistClientNoteBase.client_id",
        back_populates="client",
    )
    recommendations_sent: Mapped[list["TestRecommendationBase"]] = relationship(
        foreign_keys="TestRecommendationBase.psychologist_id",
        back_populates="psychologist",
    )
    recommendations_received: Mapped[list["TestRecommendationBase"]] = relationship(
        foreign_keys="TestRecommendationBase.client_id",
        back_populates="client",
    )
    attempt_answers: Mapped[list["AttemptAnswerBase"]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan",
    )
    text_input_events: Mapped[list["TextInputEventBase"]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan",
    )