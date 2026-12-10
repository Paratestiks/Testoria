import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models import QuestionBase, TestBase, UserBase
from app.schemas.test import (
    QuestionCreate,
    QuestionImageUploadResponse,
    QuestionRead,
    QuestionUpdate,
    TestCreate,
    TestDetailRead,
    TestRead,
    TestSubmitRequest,
    TestSubmitResponse,
    TestUpdate,
)
from app.services.media_storage import question_image_storage
from app.services.test import (
    create_question,
    create_test,
    delete_question,
    delete_question_image,
    delete_test,
    get_test_detail,
    list_tests,
    submit_test_answers,
    update_question,
    update_test,
    upload_question_image,
)

router = APIRouter(prefix="/tests", tags=["tests"])


@router.get(
    "/media/{filename}",
    summary="Получить картинку вопроса из внутреннего хранилища",
)
def get_question_media(filename: str) -> FileResponse:
    file_path, media_type = question_image_storage.get_file_for_serving(filename)
    return FileResponse(path=file_path, media_type=media_type)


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
    summary="Список тестов",
)
def get_tests(
    _current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    author_id: Annotated[int | None, Query(gt=0)] = None,
) -> list[TestBase]:
    return list_tests(db=db, author_id=author_id)


@router.get(
    "/{test_id}",
    response_model=TestDetailRead,
    summary="Получить тест с вопросами",
)
def get_test(
    test_id: int,
    _current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TestBase:
    return get_test_detail(db=db, test_id=test_id)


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
) -> None:
    delete_test(db=db, test_id=test_id, actor_id=current_user.id)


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
) -> None:
    delete_question(db=db, question_id=question_id, actor_id=current_user.id)


@router.post(
    "/questions/{question_id}/image",
    response_model=QuestionImageUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Загрузить картинку к вопросу во внутреннее хранилище",
)
async def upload_image_for_question(
    question_id: int,
    file: Annotated[UploadFile, File(...)],
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> QuestionImageUploadResponse:
    content = await file.read()
    question = await asyncio.to_thread(
        upload_question_image,
        db=db,
        question_id=question_id,
        actor_id=current_user.id,
        file_content=content,
    )
    return QuestionImageUploadResponse(
        question_id=question.id,
        image_url=question.image_url or "",
    )


@router.delete(
    "/questions/{question_id}/image",
    response_model=QuestionRead,
    summary="Удалить картинку у вопроса",
)
def remove_image_from_question(
    question_id: int,
    current_user: Annotated[UserBase, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> QuestionBase:
    return delete_question_image(db=db, question_id=question_id, actor_id=current_user.id)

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
    completed_count, completed_at = submit_test_answers(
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