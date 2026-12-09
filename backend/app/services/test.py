from sqlalchemy.orm import Session

from app.core.enums import UserRole
from app.models import QuestionBase, TestBase
from app.schemas.test import QuestionCreate, QuestionUpdate, TestCreate, TestUpdate
from app.services.exceptions import DomainValidationError, ForbiddenError, NotFoundError
from app.services.user import get_user_by_id


def _validate_effective_scale_bounds(scale_min: int | None, scale_max: int | None) -> None:
    if scale_min is not None and scale_max is not None and scale_min >= scale_max:
        raise DomainValidationError("scale_min должен быть меньше scale_max")


def create_test(db: Session, author_id: int, payload: TestCreate) -> TestBase:
    author = get_user_by_id(db, author_id)
    if author.role != UserRole.PSYCHOLOGIST:
        raise ForbiddenError("Создавать тесты может только психолог")

    test = TestBase(
        author_id=author.id,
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
    test = db.get(TestBase, test_id)
    if test is None:
        raise NotFoundError(f"Тест с id={test_id} не найден")
    if test.author_id != actor_id:
        raise ForbiddenError("Изменять тест может только его автор")

    updates = payload.model_dump(exclude_unset=True)
    if "title" in updates and updates["title"] is not None:
        test.title = updates["title"].strip()
    if "description" in updates:
        test.description = updates["description"]

    db.commit()
    db.refresh(test)
    return test


def create_question(db: Session, actor_id: int, payload: QuestionCreate) -> QuestionBase:
    test = db.get(TestBase, payload.test_id)
    if test is None:
        raise NotFoundError(f"Тест с id={payload.test_id} не найден")
    if test.author_id != actor_id:
        raise ForbiddenError("Добавлять вопросы можно только в собственный тест")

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

    test = db.get(TestBase, question.test_id)
    if test is None or test.author_id != actor_id:
        raise ForbiddenError("Изменять вопрос может только автор теста")

    updates = payload.model_dump(exclude_unset=True)
    effective_min = updates["scale_min"] if "scale_min" in updates else question.scale_min
    effective_max = updates["scale_max"] if "scale_max" in updates else question.scale_max
    _validate_effective_scale_bounds(effective_min, effective_max)

    for field_name, value in updates.items():
        if field_name == "prompt" and isinstance(value, str):
            setattr(question, field_name, value.strip())
        else:
            setattr(question, field_name, value)

    db.commit()
    db.refresh(question)
    return question