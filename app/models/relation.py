from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import LinkStatus, RecommendationStatus
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.test import Test
    from app.models.user import User


class PsychologistClientLinkBase(Base):
    __tablename__ = "psychologist_client_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    psychologist_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[LinkStatus] = mapped_column(
        Enum(
            LinkStatus,
            name="link_status",
            values_callable=lambda enum_cls: [item.value for item in enum_cls]
        )
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now()
    )
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False))

    psychologist: Mapped["User"] = relationship(
        foreign_keys=[psychologist_id],
        back_populates="psychologist_links"
    )
    client: Mapped["User"] = relationship(
        foreign_keys=[client_id],
        back_populates="client_links"
    )


class PsychologistClientNoteBase(Base):
    __tablename__ = "psychologist_client_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    psychologist_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    note_text: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
        onupdate=func.now()
    )

    psychologist: Mapped["User"] = relationship(
        foreign_keys=[psychologist_id],
        back_populates="notes_written"
    )
    client: Mapped["User"] = relationship(
        foreign_keys=[client_id],
        back_populates="notes_about_client"
    )


class TestRecommendationBase(Base):
    __tablename__ = "test_recommendations"

    id: Mapped[int] = mapped_column(primary_key=True)
    psychologist_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id"))
    status: Mapped[RecommendationStatus] = mapped_column(
        Enum(
            RecommendationStatus,
            name="recommendation_status",
            values_callable=lambda enum_cls: [item.value for item in enum_cls]
        )
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False))

    psychologist: Mapped["User"] = relationship(
        foreign_keys=[psychologist_id],
        back_populates="recommendations_sent"
    )
    client: Mapped["User"] = relationship(
        foreign_keys=[client_id],
        back_populates="recommendations_received"
    )
    test: Mapped["Test"] = relationship(back_populates="recommendations")