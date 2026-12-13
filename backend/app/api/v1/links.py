from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.enums import LinkStatus
from app.db.session import get_db
from app.models import PsychologistClientLinkBase, UserBase
from app.schemas.relation import (
    LinkByTokenRequest,
    PsychologistClientLinkCreate,
    PsychologistClientLinkRead,
    PsychologistClientLinkUpdate,
    ReferralLinkResponse,
)
from app.services.relation import (
    create_client_link,
    create_or_rotate_referral_token,
    disconnect_client_link,
    link_client_by_referral_token,
    list_user_links,
    update_client_link_status,
)

router = APIRouter(prefix="/links", tags=["links"])


@router.post(
    "/referral",
    response_model=ReferralLinkResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создать или получить реферальную ссылку психолога",
)
def create_referral_link(
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    rotate: Annotated[bool, Query(description="Перевыпустить существующий токен")] = False,
) -> ReferralLinkResponse:
    psychologist = create_or_rotate_referral_token(db=db, actor=current_user, force_rotate=rotate)
    return ReferralLinkResponse(
        referral_token=psychologist.referral_token or "",
        psychologist_id=psychologist.id,
    )


@router.post(
    "/join",
    response_model=PsychologistClientLinkRead,
    status_code=status.HTTP_201_CREATED,
    summary="Привязаться к психологу по реферальному токену",
)
def join_by_referral_token(
    payload: LinkByTokenRequest,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PsychologistClientLinkBase:
    return link_client_by_referral_token(
        db=db,
        actor=current_user,
        referral_token=payload.referral_token,
    )


@router.post(
    "",
    response_model=PsychologistClientLinkRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать связь с клиентом",
)
def create_link(
    payload: PsychologistClientLinkCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PsychologistClientLinkBase:
    return create_client_link(db=db, actor=current_user, payload=payload)


@router.get(
    "",
    response_model=list[PsychologistClientLinkRead],
    summary="Список связей текущего пользователя",
)
def get_my_links(
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    link_status: Annotated[LinkStatus | None, Query(alias="status")] = None,
) -> list[PsychologistClientLinkBase]:
    return list_user_links(db=db, actor=current_user, status_filter=link_status)


@router.patch(
    "/{link_id}",
    response_model=PsychologistClientLinkRead,
    summary="Изменить статус связи",
)
def patch_link_status(
    link_id: int,
    payload: PsychologistClientLinkUpdate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PsychologistClientLinkBase:
    return update_client_link_status(
        db=db,
        link_id=link_id,
        actor_id=current_user.id,
        payload=payload,
    )


@router.delete(
    "/{link_id}",
    response_model=PsychologistClientLinkRead,
    summary="Отвязать клиента от психолога",
)
def delete_link(
    link_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PsychologistClientLinkBase:
    return disconnect_client_link(db=db, link_id=link_id, actor_id=current_user.id)