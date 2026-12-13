from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.enums import RecommendationStatus
from app.db.session import get_db
from app.models import TestRecommendationBase, UserBase
from app.schemas.relation import TestRecommendationCreate, TestRecommendationRead
from app.services.relation import create_recommendation, list_recommendations

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post(
    "",
    response_model=TestRecommendationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Открыть/назначить тест клиенту (только психолог)",
)
def post_recommendation(
    payload: TestRecommendationCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TestRecommendationBase:
    return create_recommendation(db=db, actor=current_user, payload=payload)


@router.get(
    "",
    response_model=list[TestRecommendationRead],
    summary="Список рекомендаций тестов",
)
def get_my_recommendations(
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client_id: Annotated[int | None, Query(gt=0)] = None,
    recommendation_status: Annotated[RecommendationStatus | None, Query(alias="status")] = None,
) -> list[TestRecommendationBase]:
    return list_recommendations(
        db=db,
        actor=current_user,
        client_id=client_id,
        status_filter=recommendation_status,
    )