from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.auth import LoginRequest, RefreshTokenRequest, TokenPairResponse
from app.services.auth import authenticate_user, refresh_user_tokens

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Вход по email и паролю (выдача JWT-пары)",
)
def login(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenPairResponse:
    return authenticate_user(db=db, email=str(payload.email), password=payload.password)


@router.post(
    "/refresh",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Обновление пары JWT-токенов по refresh_token",
)
def refresh_tokens(
    payload: RefreshTokenRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenPairResponse:
    return refresh_user_tokens(db=db, refresh_token=payload.refresh_token)