from datetime import datetime
import json

from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload

from app.core.enums import LinkStatus, QuestionType, RecommendationStatus, UserRole
from app.core.utils import utc_now_naive
from app.models import (
    AttemptAnswerBase,
    PsychologistClientLinkBase,
    QuestionBase,
    QuestionOptionBase,
    TestBase,
    TestInterpretationBase,
    TestRecommendationBase,
    UserBase,
)
from app.schemas.test import (
    QuestionAnswerSubmitItem,
    QuestionCreate,
    QuestionOptionCreate,
    QuestionOptionUpdate,
    QuestionUpdate,
    TestCreate,
    TestInterpretationCreate,
    TestSubmitRequest,
    TestUpdate,
)
from app.services.exceptions import (
    DomainValidationError,
    ForbiddenError,
    IncompleteTestSubmissionError,
    NotFoundError,
)
from app.services.media_storage import (
    S3MediaStorage,
    detect_image_format,
    detect_image_format_from_key,
)

def _has_recommended_test_access(db: Session, test: TestBase, client_id: int) -> bool:
    has_recommendation_with_link = (
        db.scalar(
            select(TestRecommendationBase.id)
            .join(
                PsychologistClientLinkBase,
                and_(
                    PsychologistClientLinkBase.psychologist_id == TestRecommendationBase.psychologist_id,
                    PsychologistClientLinkBase.client_id == TestRecommendationBase.client_id,
                    PsychologistClientLinkBase.status == LinkStatus.ACTIVE,
                ),
            )
            .where(
                and_(
                    TestRecommendationBase.client_id == client_id,
                    TestRecommendationBase.test_id == test.id,
                    TestRecommendationBase.status.in_(
                        (RecommendationStatus.PENDING, RecommendationStatus.COMPLETED)
                    ),
                )
            )
            .limit(1)
        )
        is not None
    )
    return has_recommendation_with_link


def ensure_can_view_test(db: Session, test: TestBase, actor: UserBase) -> None:
    if actor.role == UserRole.PSYCHOLOGIST:
        return

    if actor.role == UserRole.CLIENT:
        if not _has_recommended_test_access(db, test=test, client_id=actor.id):
            raise ForbiddenError("Нет доступа к этому тесту")
        return

    raise ForbiddenError("Недостаточно прав для просмотра теста")


def _ensure_can_view_question_image(db: Session, test: TestBase, actor: UserBase) -> None:
    if actor.role == UserRole.PSYCHOLOGIST:
        return

    if actor.role == UserRole.CLIENT:
        if not _has_recommended_test_access(db, test=test, client_id=actor.id):
            raise ForbiddenError("Нет доступа к изображению этого теста")
        return

    raise ForbiddenError("Недостаточно прав для просмотра изображения")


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


def list_tests(
    db: Session,
    author_id: int | None = None,
    q: str | None = None,
    actor: UserBase | None = None,
) -> list[TestBase]:
    stmt = select(TestBase)

    if actor is not None and actor.role == UserRole.CLIENT:
        recommended_test_ids = (
            select(TestRecommendationBase.test_id)
            .join(
                PsychologistClientLinkBase,
                and_(
                    PsychologistClientLinkBase.psychologist_id == TestRecommendationBase.psychologist_id,
                    PsychologistClientLinkBase.client_id == TestRecommendationBase.client_id,
                    PsychologistClientLinkBase.status == LinkStatus.ACTIVE,
                ),
            )
            .where(
                and_(
                    TestRecommendationBase.client_id == actor.id,
                    TestRecommendationBase.status.in_(
                        (RecommendationStatus.PENDING, RecommendationStatus.COMPLETED)
                    ),
                )
            )
        )
        stmt = stmt.where(TestBase.id.in_(recommended_test_ids))

    if author_id is not None:
        stmt = stmt.where(TestBase.author_id == author_id)
    stmt = stmt.order_by(TestBase.id.desc())
    tests = list(db.scalars(stmt).all())

    if q is not None and q.strip():
        needle = q.strip().lower()
        tests = [item for item in tests if needle in item.title.lower()]

    return tests


def get_test_detail(db: Session, test_id: int, actor: UserBase | None = None) -> TestBase:
    stmt = (
        select(TestBase)
        .options(
            selectinload(TestBase.questions).selectinload(QuestionBase.options),
            selectinload(TestBase.interpretations),
        )
        .where(TestBase.id == test_id)
    )
    test = db.scalar(stmt)
    if test is None:
        raise NotFoundError(f"Тест с id={test_id} не найден")

    if actor is not None:
        ensure_can_view_test(db, test=test, actor=actor)

    test.questions.sort(key=lambda item: (item.position, item.id))
    for question in test.questions:
        question.options.sort(key=lambda opt: (opt.position, opt.id))
    test.interpretations.sort(key=lambda interp: (interp.min_score, interp.id))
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


def _get_question_or_raise(db: Session, question_id: int) -> QuestionBase:
    question = db.get(QuestionBase, question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={question_id} не найден")
    return question

def delete_test(
    db: Session,
    storage: S3MediaStorage,
    test_id: int,
    actor_id: int,
) -> None:
    test = get_test_detail(db, test_id)
    _ensure_test_author(test, actor_id)

    image_keys = [q.image_key for q in test.questions if q.image_key]
    db.delete(test)
    db.commit()

    for key in image_keys:
        storage.delete_object(key)


def create_question(db: Session, actor_id: int, payload: QuestionCreate) -> QuestionBase:
    test = _get_test_or_raise(db, payload.test_id)
    _ensure_test_author(test, actor_id)
    _validate_effective_scale_bounds(payload.scale_min, payload.scale_max)

    is_choice_question = payload.question_type in (
        QuestionType.SINGLE_CHOICE,
        QuestionType.MULTIPLE_CHOICE,
    )
    if payload.options and not is_choice_question:
        raise DomainValidationError(
            "Варианты ответа можно добавлять только для вопросов с выбором варианта"
        )
    if is_choice_question and not payload.options:
        raise DomainValidationError(
            "Для вопросов с выбором варианта необходимо указать хотя бы один вариант ответа"
        )

    question = QuestionBase(
        test_id=test.id,
        question_type=payload.question_type,
        prompt=payload.prompt.strip(),
        position=payload.position,
        scale_min=payload.scale_min,
        scale_max=payload.scale_max,
    )
    db.add(question)
    db.flush()

    for opt in payload.options:
        db.add(
            QuestionOptionBase(
                question_id=question.id,
                text=opt.text.strip(),
                points=opt.points,
                position=opt.position,
            )
        )

    db.commit()
    db.refresh(question)
    question.options.sort(key=lambda item: (item.position, item.id))
    return question


def add_question_option(
    db: Session,
    question_id: int,
    actor_id: int,
    payload: QuestionOptionCreate,
) -> QuestionOptionBase:
    question = db.get(QuestionBase, question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={question_id} не найден")

    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

    if question.question_type not in (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_CHOICE):
        raise DomainValidationError(
            "Варианты ответа можно добавлять только для вопросов с выбором варианта"
        )

    option = QuestionOptionBase(
        question_id=question.id,
        text=payload.text.strip(),
        points=payload.points,
        position=payload.position,
    )
    db.add(option)
    db.commit()
    db.refresh(option)
    return option


def update_question_option(
    db: Session,
    option_id: int,
    actor_id: int,
    payload: QuestionOptionUpdate,
) -> QuestionOptionBase:
    option = db.get(QuestionOptionBase, option_id)
    if option is None:
        raise NotFoundError(f"Вариант ответа с id={option_id} не найден")

    question = db.get(QuestionBase, option.question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={option.question_id} не найден")

    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

    updates = payload.model_dump(exclude_unset=True)
    if "text" in updates and updates["text"] is not None:
        option.text = updates["text"].strip()
    if "points" in updates and updates["points"] is not None:
        option.points = updates["points"]
    if "position" in updates and updates["position"] is not None:
        option.position = updates["position"]

    db.commit()
    db.refresh(option)
    return option


def delete_question_option(db: Session, option_id: int, actor_id: int) -> None:
    option = db.get(QuestionOptionBase, option_id)
    if option is None:
        raise NotFoundError(f"Вариант ответа с id={option_id} не найден")

    question = db.get(QuestionBase, option.question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={option.question_id} не найден")

    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

    db.delete(option)
    db.commit()


def create_test_interpretation(
    db: Session,
    test_id: int,
    actor_id: int,
    payload: TestInterpretationCreate,
) -> TestInterpretationBase:
    test = _get_test_or_raise(db, test_id)
    _ensure_test_author(test, actor_id)

    existing_ranges = list(
        db.scalars(
            select(TestInterpretationBase).where(TestInterpretationBase.test_id == test.id)
        ).all()
    )
    for item in existing_ranges:
        if payload.min_score <= item.max_score and payload.max_score >= item.min_score:
            raise DomainValidationError(
                f"Диапазон баллов [{payload.min_score}, {payload.max_score}] пересекается с существующим [{item.min_score}, {item.max_score}]"
            )

    interpretation = TestInterpretationBase(
        test_id=test.id,
        min_score=payload.min_score,
        max_score=payload.max_score,
        title=payload.title.strip(),
        description=payload.description.strip(),
    )
    db.add(interpretation)
    db.commit()
    db.refresh(interpretation)
    return interpretation


def delete_test_interpretation(
    db: Session,
    interpretation_id: int,
    actor_id: int,
) -> None:
    interpretation = db.get(TestInterpretationBase, interpretation_id)
    if interpretation is None:
        raise NotFoundError(f"Интерпретация с id={interpretation_id} не найдена")

    test = _get_test_or_raise(db, interpretation.test_id)
    _ensure_test_author(test, actor_id)

    db.delete(interpretation)
    db.commit()


def update_question(
    db: Session,
    question_id: int,
    actor_id: int,
    payload: QuestionUpdate,
) -> QuestionBase:
    question = _get_question_or_raise(db, question_id)
    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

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


def delete_question(
    db: Session,
    storage: S3MediaStorage,
    question_id: int,
    actor_id: int,
) -> None:
    question = _get_question_or_raise(db, question_id)
    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor_id)

    old_image_key = question.image_key
    db.delete(question)
    db.commit()

    if old_image_key:
        storage.delete_object(old_image_key)


def upload_question_image(
    db: Session,
    storage: S3MediaStorage,
    *,
    question_id: int,
    actor: UserBase,
    file_bytes: bytes,
    max_size_bytes: int,
) -> QuestionBase:
    question = _get_question_or_raise(db, question_id)
    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor.id)

    if not file_bytes:
        raise DomainValidationError("Загруженный файл пуст")
    if len(file_bytes) > max_size_bytes:
        raise DomainValidationError("Размер файла превышает максимально допустимый")

    try:
        ext, content_type = detect_image_format(file_bytes)
    except ValueError as exc:
        raise DomainValidationError(str(exc)) from exc

    old_key = question.image_key
    stored = storage.upload_image(
        folder="questions",
        owner_id=question.id,
        data=file_bytes,
        content_type=content_type,
        ext=ext,
    )

    question.image_key = stored.key
    db.commit()
    db.refresh(question)

    if old_key and old_key != stored.key:
        storage.delete_object(old_key)

    return question


def delete_question_image(
    db: Session,
    storage: S3MediaStorage,
    *,
    question_id: int,
    actor: UserBase,
) -> QuestionBase:
    question = _get_question_or_raise(db, question_id)
    test = _get_test_or_raise(db, question.test_id)
    _ensure_test_author(test, actor.id)

    old_key = question.image_key
    question.image_key = None
    db.commit()
    db.refresh(question)

    storage.delete_object(old_key)
    return question


def get_question_image_bytes(
    db: Session,
    storage: S3MediaStorage,
    *,
    question_id: int,
    actor: UserBase,
) -> tuple[bytes, str]:
    question = _get_question_or_raise(db, question_id)
    test = _get_test_or_raise(db, question.test_id)
    _ensure_can_view_question_image(db, test, actor)

    if not question.image_key:
        raise NotFoundError("Изображение вопроса не найдено")

    _, content_type = detect_image_format_from_key(question.image_key)
    data = storage.get_bytes(question.image_key)
    return data, content_type


def parse_selected_option_ids(raw_json: str | None) -> list[int]:
    if not raw_json or not raw_json.strip():
        return []
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    result: list[int] = []
    for item in parsed:
        if isinstance(item, int) and not isinstance(item, bool):
            result.append(item)
        else:
            return []
    return result


def _is_question_answered(
    question: QuestionBase,
    answer: QuestionAnswerSubmitItem | AttemptAnswerBase | None,
) -> bool:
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

    selected_ids = parse_selected_option_ids(answer.selected_option_ids_json)
    if not selected_ids:
        return False
    if question.question_type == QuestionType.SINGLE_CHOICE and len(selected_ids) != 1:
        return False
    if len(set(selected_ids)) != len(selected_ids):
        return False

    valid_option_ids = {opt.id for opt in question.options}
    if valid_option_ids and not set(selected_ids).issubset(valid_option_ids):
        return False
    return True


def calculate_question_score(
    question: QuestionBase,
    answer: QuestionAnswerSubmitItem | AttemptAnswerBase | None,
) -> int:
    if answer is None:
        return 0

    if question.question_type == QuestionType.SCALE:
        return answer.scale_value if answer.scale_value is not None else 0

    if question.question_type in (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_CHOICE):
        selected_ids = set(parse_selected_option_ids(answer.selected_option_ids_json))
        options_by_id = {opt.id: opt for opt in question.options}
        return sum(options_by_id[opt_id].points for opt_id in selected_ids if opt_id in options_by_id)

    return 0


def resolve_test_interpretation(
    test: TestBase,
    total_score: int,
) -> TestInterpretationBase | None:
    for item in test.interpretations:
        if item.min_score <= total_score <= item.max_score:
            return item
    return None


def submit_test_answers(
    db: Session,
    test_id: int,
    actor: UserBase,
    payload: TestSubmitRequest,
) -> tuple[int, TestInterpretationBase | None, int, datetime]:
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
    effective_answers: dict[int, QuestionAnswerSubmitItem | AttemptAnswerBase] = {}

    for question in test.questions:
        candidate = submitted_by_qid.get(question.id) or existing_by_qid.get(question.id)
        if not _is_question_answered(question, candidate):
            missing_positions.append(question.position)
            missing_question_ids.append(question.id)
        elif candidate is not None:
            effective_answers[question.id] = candidate

    if missing_positions:
        raise IncompleteTestSubmissionError(
            missing_positions=missing_positions,
            missing_question_ids=missing_question_ids,
        )

    total_score = sum(
        calculate_question_score(question, effective_answers.get(question.id))
        for question in test.questions
    )
    interpretation = resolve_test_interpretation(test, total_score)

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
    return total_score, interpretation, len(pending_recommendations), completed_at