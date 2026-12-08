from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.core.enums import UserRole

if TYPE_CHECKING:
    from app.models.relation import PsychologistClientLink, PsychologistClientNote, TestRecommendation
    from app.models.telemetry import AttemptAnswer, TextInputEvent
    from app.models.test import Test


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
    referral_token: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
        nullable=False,
    )

    tests_authored: Mapped[list["Test"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan",
    )
    psychologist_links: Mapped[list["PsychologistClientLink"]] = relationship(
        foreign_keys="PsychologistClientLink.psychologist_id",
        back_populates="psychologist",
    )
    client_links: Mapped[list["PsychologistClientLink"]] = relationship(
        foreign_keys="PsychologistClientLink.client_id",
        back_populates="client",
    )
    notes_written: Mapped[list["PsychologistClientNote"]] = relationship(
        foreign_keys="PsychologistClientNote.psychologist_id",
        back_populates="psychologist",
    )
    notes_about_client: Mapped[list["PsychologistClientNote"]] = relationship(
        foreign_keys="PsychologistClientNote.client_id",
        back_populates="client",
    )
    recommendations_sent: Mapped[list["TestRecommendation"]] = relationship(
        foreign_keys="TestRecommendation.psychologist_id",
        back_populates="psychologist",
    )
    recommendations_received: Mapped[list["TestRecommendation"]] = relationship(
        foreign_keys="TestRecommendation.client_id",
        back_populates="client",
    )
    attempt_answers: Mapped[list["AttemptAnswer"]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan",
    )
    text_input_events: Mapped[list["TextInputEvent"]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan",
    )