from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models import PsychologistClientNoteBase, UserBase
from app.schemas.relation import (
    PsychologistClientNoteCreate,
    PsychologistClientNoteRead,
    PsychologistClientNoteUpdate,
)
from app.services.relation import (
    create_note,
    get_note_for_psychologist,
    list_notes,
    update_note,
)

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post(
    "",
    response_model=PsychologistClientNoteRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать заметку к клиенту (только психолог)",
)
def post_note(
    payload: PsychologistClientNoteCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PsychologistClientNoteBase:
    return create_note(db=db, actor=current_user, payload=payload)


@router.get(
    "",
    response_model=list[PsychologistClientNoteRead],
    summary="Список заметок текущего психолога",
)
def get_my_notes(
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client_id: Annotated[int | None, Query(gt=0)] = None,
) -> list[PsychologistClientNoteBase]:
    return list_notes(db=db, actor=current_user, client_id=client_id)


@router.get(
    "/{note_id}",
    response_model=PsychologistClientNoteRead,
    summary="Получить заметку (только создавший её психолог)",
)
def get_note(
    note_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PsychologistClientNoteBase:
    return get_note_for_psychologist(db=db, note_id=note_id, actor=current_user)


@router.patch(
    "/{note_id}",
    response_model=PsychologistClientNoteRead,
    summary="Обновить заметку (только создавший её психолог)",
)
def patch_note(
    note_id: int,
    payload: PsychologistClientNoteUpdate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PsychologistClientNoteBase:
    return update_note(db=db, note_id=note_id, actor=current_user, payload=payload)