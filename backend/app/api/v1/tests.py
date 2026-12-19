from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, get_media_storage
from app.core.config import settings
from app.db.session import get_db
from app.models import QuestionBase, TestBase, UserBase
from app.models.test import QuestionOptionBase, TestInterpretationBase
from app.schemas.test import (
    QuestionCreate,
    QuestionOptionCreate,
    QuestionOptionRead,
    QuestionOptionUpdate,
    QuestionRead,
    QuestionUpdate,
    TestCreate,
    TestDetailRead,
    TestInterpretationCreate,
    TestInterpretationRead,
    TestRead,
    TestSubmitRequest,
    TestSubmitResponse,
    TestUpdate,
)
from app.services.media_storage import S3MediaStorage
from app.services.test import (
    add_question_option,
    create_question,
    create_test,
    create_test_interpretation,
    delete_question,
    delete_question_image,
    delete_question_option,
    delete_test,
    delete_test_interpretation,
    get_question_image_bytes,
    get_test_detail,
    list_tests,
    submit_test_answers,
    update_question,
    update_question_option,
    update_test,
    upload_question_image,
)

router = APIRouter(prefix="/tests", tags=["tests"])


@router.post(
    "",
    response_model=TestRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать тест (только психолог)",
)
def post_test(
    payload: TestCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TestBase:
    return create_test(db=db, actor=current_user, payload=payload)


@router.get(
    "",
    response_model=list[TestRead],
    summary="Список и поиск тестов по названию",
)
def get_tests(
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    author_id: Annotated[int | None, Query(gt=0)] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=255, description="Поиск по названию теста")] = None,
) -> list[TestBase]:
    return list_tests(db=db, author_id=author_id, q=q, actor=current_user)


@router.get(
    "/{test_id}",
    response_model=TestDetailRead,
    summary="Получить тест с вопросами",
)
def get_test(
    test_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TestBase:
    return get_test_detail(db=db, test_id=test_id, actor=current_user)


@router.patch(
    "/{test_id}",
    response_model=TestRead,
    summary="Обновить метаданные теста (только автор)",
)
def patch_test(
    test_id: int,
    payload: TestUpdate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TestBase:
    return update_test(db=db, test_id=test_id, actor_id=current_user.id, payload=payload)


@router.delete(
    "/{test_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить тест (только автор)",
)
def remove_test(
    test_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[S3MediaStorage, Depends(get_media_storage)],
) -> None:
    delete_test(db=db, storage=storage, test_id=test_id, actor_id=current_user.id)


@router.post(
    "/{test_id}/questions",
    response_model=QuestionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить вопрос в тест (только автор теста)",
)
def post_question(
    test_id: int,
    payload: QuestionCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> QuestionBase:
    normalized_payload = payload.model_copy(update={"test_id": test_id})
    return create_question(db=db, actor_id=current_user.id, payload=normalized_payload)


@router.patch(
    "/questions/{question_id}",
    response_model=QuestionRead,
    summary="Обновить вопрос теста (только автор теста)",
)
def patch_question(
    question_id: int,
    payload: QuestionUpdate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> QuestionBase:
    return update_question(
        db=db,
        question_id=question_id,
        actor_id=current_user.id,
        payload=payload,
    )


@router.delete(
    "/questions/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить вопрос теста (только автор теста)",
)
def remove_question(
    question_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[S3MediaStorage, Depends(get_media_storage)],
) -> None:
    delete_question(db=db, storage=storage, question_id=question_id, actor_id=current_user.id)


@router.put(
    "/questions/{question_id}/image",
    response_model=QuestionRead,
    summary="Загрузить или обновить картинку вопроса",
)
def put_question_image(
    question_id: int,
    file: Annotated[UploadFile, File(...)],
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[S3MediaStorage, Depends(get_media_storage)],
) -> QuestionRead:
    content = file.file.read()
    question = upload_question_image(
        db,
        storage,
        question_id=question_id,
        actor=current_user,
        file_bytes=content,
        max_size_bytes=settings.max_image_size_bytes,
    )
    return QuestionRead.model_validate(question)


@router.delete(
    "/questions/{question_id}/image",
    response_model=QuestionRead,
    summary="Удалить картинку у вопроса",
)
def remove_image_from_question(
    question_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[S3MediaStorage, Depends(get_media_storage)],
) -> QuestionRead:
    question = delete_question_image(
        db,
        storage,
        question_id=question_id,
        actor=current_user,
    )
    return QuestionRead.model_validate(question)


@router.get(
    "/questions/{question_id}/image",
    summary="Получить картинку вопроса",
)
def read_question_image(
    question_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[S3MediaStorage, Depends(get_media_storage)],
) -> Response:
    data, content_type = get_question_image_bytes(
        db,
        storage,
        question_id=question_id,
        actor=current_user,
    )
    return Response(content=data, media_type=content_type)


@router.post(
    "/questions/{question_id}/options",
    response_model=QuestionOptionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить вариант ответа с баллами к вопросу",
)
def post_question_option(
    question_id: int,
    payload: QuestionOptionCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> QuestionOptionBase:
    return add_question_option(
        db=db,
        question_id=question_id,
        actor_id=current_user.id,
        payload=payload,
    )


@router.patch(
    "/options/{option_id}",
    response_model=QuestionOptionRead,
    summary="Обновить вариант ответа",
)
def patch_question_option(
    option_id: int,
    payload: QuestionOptionUpdate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> QuestionOptionBase:
    return update_question_option(
        db=db,
        option_id=option_id,
        actor_id=current_user.id,
        payload=payload,
    )


@router.delete(
    "/options/{option_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить вариант ответа",
)
def remove_question_option(
    option_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    delete_question_option(db=db, option_id=option_id, actor_id=current_user.id)


@router.post(
    "/{test_id}/interpretations",
    response_model=TestInterpretationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить диапазон интерпретации баллов к тесту",
)
def post_test_interpretation(
    test_id: int,
    payload: TestInterpretationCreate,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TestInterpretationBase:
    return create_test_interpretation(
        db=db,
        test_id=test_id,
        actor_id=current_user.id,
        payload=payload,
    )


@router.delete(
    "/interpretations/{interpretation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить диапазон интерпретации баллов",
)
def remove_test_interpretation(
    interpretation_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    delete_test_interpretation(
        db=db,
        interpretation_id=interpretation_id,
        actor_id=current_user.id,
    )


@router.post(
    "/{test_id}/submit",
    response_model=TestSubmitResponse,
    status_code=status.HTTP_200_OK,
    summary="Отправить ответы по всему тесту и автоматически завершить рекомендацию",
)
def submit_test(
    test_id: int,
    payload: TestSubmitRequest,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TestSubmitResponse:
    _, _, completed_count, completed_at = submit_test_answers(
        db=db,
        test_id=test_id,
        actor=current_user,
        payload=payload,
    )
    return TestSubmitResponse(
        test_id=test_id,
        completed_recommendations_count=completed_count,
        completed_at=completed_at,
    )