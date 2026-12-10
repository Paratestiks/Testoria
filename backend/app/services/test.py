from datetime import datetime
import json

from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload

from app.core.enums import QuestionType, RecommendationStatus, UserRole
from app.core.utils import utc_now_naive
from app.models import (
    AttemptAnswerBase,
    QuestionBase,
    TestBase,
    TestRecommendationBase,
    UserBase,
)
from app.schemas.test import (
    QuestionAnswerSubmitItem,
    QuestionCreate,
    QuestionUpdate,
    TestCreate,
    TestSubmitRequest,
    TestUpdate,
)
from app.services.exceptions import (
    DomainValidationError,
    ForbiddenError,
    IncompleteTestSubmissionError,
    NotFoundError,
)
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

def _has_valid_option_selection(raw_json: str | None) -> bool:
    if not raw_json or not raw_json.strip():
        return False
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError:
        return False
    return isinstance(parsed, list) and len(parsed) > 0


def _is_question_answered(question: QuestionBase, answer: QuestionAnswerSubmitItem | AttemptAnswerBase | None) -> bool:
    if answer is None:
        return False

    if question.question_type == QuestionType.SCALE:
        if answer.scale_value is None:
            return False
        if question.scale_min is not None and answer.scale_value < question.scale_min:
            return False
        if question.scale_max is not None and answer.scale_value > question.scale_max:
            return False
        return True

    if question.question_type == QuestionType.FREE_TEXT:
        return bool(answer.text_value and answer.text_value.strip())

    return _has_valid_option_selection(answer.selected_option_ids_json)


def submit_test_answers(
    db: Session,
    test_id: int,
    actor: UserBase,
    payload: TestSubmitRequest,
) -> tuple[int, datetime]:
    if actor.role != UserRole.CLIENT:
        raise ForbiddenError("Проходить и отправлять тест может только клиент")

    test = get_test_detail(db, test_id)
    if not test.questions:
        raise DomainValidationError("В тесте отсутствуют вопросы")

    questions_by_id = {q.id: q for q in test.questions}
    submitted_by_qid: dict[int, QuestionAnswerSubmitItem] = {}
    for item in payload.answers:
        if item.question_id not in questions_by_id:
            raise DomainValidationError(
                f"Вопрос id={item.question_id} не принадлежит тесту id={test_id}"
            )
        if item.question_id in submitted_by_qid:
            raise DomainValidationError(
                f"Передано несколько ответов для вопроса id={item.question_id}"
            )
        submitted_by_qid[item.question_id] = item

    existing_answers_list = list(
        db.scalars(
            select(AttemptAnswerBase).where(
                and_(
                    AttemptAnswerBase.client_id == actor.id,
                    AttemptAnswerBase.question_id.in_(questions_by_id.keys()),
                )
            )
        ).all()
    )
    existing_by_qid = {ans.question_id: ans for ans in existing_answers_list}

    missing_positions: list[int] = []
    missing_question_ids: list[int] = []
    for question in test.questions:
        candidate = submitted_by_qid.get(question.id) or existing_by_qid.get(question.id)
        if not _is_question_answered(question, candidate):
            missing_positions.append(question.position)
            missing_question_ids.append(question.id)

    if missing_positions:
        raise IncompleteTestSubmissionError(
            missing_positions=missing_positions,
            missing_question_ids=missing_question_ids,
        )

    for question_id, item in submitted_by_qid.items():
        existing = existing_by_qid.get(question_id)
        if existing is None:
            db.add(
                AttemptAnswerBase(
                    question_id=question_id,
                    client_id=actor.id,
                    selected_option_ids_json=item.selected_option_ids_json,
                    scale_value=item.scale_value,
                    text_value=item.text_value,
                    time_spent_sec=item.time_spent_sec,
                    back_returns_count=item.back_returns_count,
                    answer_changes_count=item.answer_changes_count,
                    answer_history_json=item.answer_history_json,
                )
            )
        else:
            existing.selected_option_ids_json = item.selected_option_ids_json
            existing.scale_value = item.scale_value
            existing.text_value = item.text_value
            existing.time_spent_sec = item.time_spent_sec
            existing.back_returns_count = item.back_returns_count
            existing.answer_changes_count = item.answer_changes_count
            existing.answer_history_json = item.answer_history_json

    completed_at = utc_now_naive()
    pending_recommendations = list(
        db.scalars(
            select(TestRecommendationBase).where(
                and_(
                    TestRecommendationBase.client_id == actor.id,
                    TestRecommendationBase.test_id == test.id,
                    TestRecommendationBase.status == RecommendationStatus.PENDING,
                )
            )
        ).all()
    )
    for rec in pending_recommendations:
        rec.status = RecommendationStatus.COMPLETED
        rec.completed_at = completed_at

    db.commit()
    return len(pending_recommendations), completed_at