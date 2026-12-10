from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.enums import UserRole
from app.models import QuestionBase, TestBase, UserBase
from app.schemas.test import QuestionCreate, QuestionUpdate, TestCreate, TestUpdate
from app.services.exceptions import DomainValidationError, ForbiddenError, NotFoundError
from app.services.media_storage import question_image_storage


def _validate_effective_scale_bounds(scale_min: int | None, scale_max: int | None) -> None:
    if scale_min is not None and scale_max is not None and scale_min >= scale_max:
        raise DomainValidationError("scale_min должен быть меньше scale_max")


def _ensure_psychologist(actor: UserBase) -> None:
    if actor.role != UserRole.PSYCHOLOGIST:
        raise ForbiddenError("Действие доступно только пользователю с ролью психолога")


def _get_test_or_raise(db: Session, test_id: int) -> TestBase:
    test = db.get(TestBase, test_id)
    if test is None:
        raise NotFoundError(f"Тест с id={test_id} не найден")
    return test


def _ensure_test_author(test: TestBase, actor_id: int) -> None:
    if test.author_id != actor_id:
        raise ForbiddenError("Управлять тестом и его вопросами может только автор теста")


def list_tests(db: Session, author_id: int | None = None) -> list[TestBase]:
    stmt = select(TestBase)
    if author_id is not None:
        stmt = stmt.where(TestBase.author_id == author_id)
    stmt = stmt.order_by(TestBase.id.desc())
    return list(db.scalars(stmt).all())


def get_test_detail(db: Session, test_id: int) -> TestBase:
    stmt = (
        select(TestBase)
        .options(selectinload(TestBase.questions))
        .where(TestBase.id == test_id)
    )
    test = db.scalar(stmt)
    if test is None:
        raise NotFoundError(f"Тест с id={test_id} не найден")
    test.questions.sort(key=lambda item: (item.position, item.id))
    return test


def create_test(db: Session, actor: UserBase, payload: TestCreate) -> TestBase:
    _ensure_psychologist(actor)

    test = TestBase(
        author_id=actor.id,
        title=payload.title.strip(),
        description=payload.description,
    )
    db.add(test)
    db.commit()
    db.refresh(test)
    return test


def update_test(
    db: Session,
    test_id: int,
    actor_id: int,
    payload: TestUpdate,
) -> TestBase:
    test = _get_test_or_raise(db, test_id)
    _ensure_test_author(test, actor_id)

    updates = payload.model_dump(exclude_unset=True)
    if "title" in updates and updates["title"] is not None:
        test.title = updates["title"].strip()
    if "description" in updates:
        test.description = updates["description"]

    db.commit()
    db.refresh(test)
    return test


def delete_test(db: Session, test_id: int, actor_id: int) -> None:
    test = get_test_detail(db, test_id)
    _ensure_test_author(test, actor_id)

    image_urls = [q.image_url for q in test.questions if q.image_url]
    db.delete(test)
    db.commit()

    for url in image_urls:
        question_image_storage.delete_by_url(url)


def create_question(db: Session, actor_id: int, payload: QuestionCreate) -> QuestionBase:
    test = _get_test_or_raise(db, payload.test_id)
    _ensure_test_author(test, actor_id)
    _validate_effective_scale_bounds(payload.scale_min, payload.scale_max)

    question = QuestionBase(
        test_id=test.id,
        question_type=payload.question_type,
        points=payload.points,
        prompt=payload.prompt.strip(),
        image_url=payload.image_url,
        position=payload.position,
        scale_min=payload.scale_min,
        scale_max=payload.scale_max,
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return question


def update_question(
    db: Session,
    question_id: int,
    actor_id: int,
    payload: QuestionUpdate,
) -> QuestionBase:
    question = db.get(QuestionBase, question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={question_id} не найден")

    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

    updates = payload.model_dump(exclude_unset=True)
    effective_min = updates["scale_min"] if "scale_min" in updates else question.scale_min
    effective_max = updates["scale_max"] if "scale_max" in updates else question.scale_max
    _validate_effective_scale_bounds(effective_min, effective_max)

    old_image_url = question.image_url
    for field_name, value in updates.items():
        if field_name == "prompt" and isinstance(value, str):
            setattr(question, field_name, value.strip())
        else:
            setattr(question, field_name, value)

    db.commit()
    db.refresh(question)

    if "image_url" in updates and old_image_url and old_image_url != question.image_url:
        question_image_storage.delete_by_url(old_image_url)

    return question


def delete_question(db: Session, question_id: int, actor_id: int) -> None:
    question = db.get(QuestionBase, question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={question_id} не найден")

    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

    old_image_url = question.image_url
    db.delete(question)
    db.commit()

    if old_image_url:
        question_image_storage.delete_by_url(old_image_url)


def upload_question_image(
    db: Session,
    question_id: int,
    actor_id: int,
    file_content: bytes,
) -> QuestionBase:
    question = db.get(QuestionBase, question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={question_id} не найден")

    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

    _, new_image_url = question_image_storage.save_image(file_content, question_id=question.id)
    old_image_url = question.image_url
    question.image_url = new_image_url

    db.commit()
    db.refresh(question)

    if old_image_url and old_image_url != new_image_url:
        question_image_storage.delete_by_url(old_image_url)

    return question


def delete_question_image(
    db: Session,
    question_id: int,
    actor_id: int,
) -> QuestionBase:
    question = db.get(QuestionBase, question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={question_id} не найден")

    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

    old_image_url = question.image_url
    question.image_url = None
    db.commit()
    db.refresh(question)

    if old_image_url:
        question_image_storage.delete_by_url(old_image_url)

    return question