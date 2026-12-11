from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models import AttemptAnswerBase, TextInputEventBase, UserBase
from app.schemas.telemetry import (
    AttemptAnswerRead,
    AttemptAnswerUpsert,
    ClientTestReportRead,
    ClientTestTelemetryRead,
    MyTestAnswersRead,
    TextInputEventBatchCreate,
    TextInputEventCreate,
    TextInputEventRead,
)
from app.services.telemetry import (
    build_client_test_report,
    get_client_test_answers_for_psychologist,
    get_my_test_answers,
    get_question_text_events_for_psychologist,
    record_text_input_event,
    record_text_input_events_batch,
    upsert_attempt_answer,
)

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.put(
    "/answers",
    response_model=AttemptAnswerRead,
    summary="Сохранить или обновить черновик ответа клиента на вопрос",
)
def put_attempt_answer(
    payload: AttemptAnswerUpsert,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AttemptAnswerBase:
    return upsert_attempt_answer(db=db, actor=current_user, payload=payload)


@router.post(
    "/events",
    response_model=TextInputEventRead,
    status_code=status.HTTP_201_CREATED,
    summary="Записать одиночное событие ввода текста клиента",
)
def post_text_input_event(
    payload: TextInputEventCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TextInputEventBase:
    return record_text_input_event(db=db, actor=current_user, payload=payload)


@router.post(
    "/events/batch",
    response_model=list[TextInputEventRead],
    status_code=status.HTTP_201_CREATED,
    summary="Пакетная запись событий ввода текста клиента",
)
def post_text_input_events_batch(
    payload: TextInputEventBatchCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[TextInputEventBase]:
    return record_text_input_events_batch(db=db, actor=current_user, payload=payload)


@router.get(
    "/tests/{test_id}/clients/{client_id}/answers",
    response_model=ClientTestTelemetryRead,
    summary="Получить ответы и метрики клиента по тесту (только привязанный психолог)",
)
def read_client_test_telemetry(
    test_id: int,
    client_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ClientTestTelemetryRead:
    answers = get_client_test_answers_for_psychologist(
        db=db,
        actor=current_user,
        test_id=test_id,
        client_id=client_id,
    )
    return ClientTestTelemetryRead(
        test_id=test_id,
        client_id=client_id,
        answers=[AttemptAnswerRead.model_validate(item) for item in answers],
    )


@router.get(
    "/questions/{question_id}/clients/{client_id}/events",
    response_model=list[TextInputEventRead],
    summary="Получить события ввода текста клиента по вопросу (только привязанный психолог)",
)
def read_question_text_events(
    question_id: int,
    client_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[TextInputEventBase]:
    return get_question_text_events_for_psychologist(
        db=db,
        actor=current_user,
        question_id=question_id,
        client_id=client_id,
    )

@router.get(
    "/tests/{test_id}/my-answers",
    response_model=MyTestAnswersRead,
    summary="Получить свои отправленные ответы по тесту",
)
def read_my_test_answers(
    test_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MyTestAnswersRead:
    return get_my_test_answers(
        db=db,
        actor=current_user,
        test_id=test_id,
    )


@router.get(
    "/tests/{test_id}/clients/{client_id}/report",
    response_model=ClientTestReportRead,
    summary="Получить детализированный отчёт по клиенту",
)
def read_client_test_report(
    test_id: int,
    client_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ClientTestReportRead:
    return build_client_test_report(
        db=db,
        actor=current_user,
        test_id=test_id,
        client_id=client_id,
    )