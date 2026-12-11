from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.enums import LinkStatus, RecommendationStatus, UserRole
from app.models import (
    AttemptAnswerBase,
    PsychologistClientLinkBase,
    QuestionBase,
    TestBase,
    TestRecommendationBase,
    TextInputEventBase,
    UserBase,
)
from app.schemas.telemetry import (
    AttemptAnswerUpsert,
    ClientTestReportRead,
    MyQuestionAnswerItem,
    MyTestAnswersRead,
    QuestionReportItem,
    TextInputEventBatchCreate,
    TextInputEventCreate,
)
from app.schemas.test import TestInterpretationRead
from app.services.test import (
    calculate_question_score,
    get_test_detail,
    parse_selected_option_ids,
    resolve_test_interpretation,
)
from app.services.exceptions import DomainValidationError, ForbiddenError, NotFoundError
from app.services.user import get_user_by_id


def _ensure_client(actor: UserBase) -> None:
    if actor.role != UserRole.CLIENT:
        raise ForbiddenError("Отправлять ответы и телеметрию прохождения может только клиент")


def _ensure_psychologist(actor: UserBase) -> None:
    if actor.role != UserRole.PSYCHOLOGIST:
        raise ForbiddenError("Просматривать телеметрию клиента может только психолог")


def _ensure_active_link(db: Session, psychologist_id: int, client_id: int) -> None:
    active_link = db.scalar(
        select(PsychologistClientLinkBase.id).where(
            PsychologistClientLinkBase.psychologist_id == psychologist_id,
            PsychologistClientLinkBase.client_id == client_id,
            PsychologistClientLinkBase.status == LinkStatus.ACTIVE,
        )
    )
    if active_link is None:
        raise ForbiddenError("Нет активной связи между психологом и клиентом")


def _get_question_or_raise(db: Session, question_id: int) -> QuestionBase:
    question = db.get(QuestionBase, question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={question_id} не найден")
    return question


def _ensure_test_editable_for_client(db: Session, client_id: int, test_id: int) -> None:
    has_pending = (
        db.scalar(
            select(TestRecommendationBase.id).where(
                and_(
                    TestRecommendationBase.client_id == client_id,
                    TestRecommendationBase.test_id == test_id,
                    TestRecommendationBase.status == RecommendationStatus.PENDING,
                )
            )
        )
        is not None
    )
    if has_pending:
        return

    has_completed = (
        db.scalar(
            select(TestRecommendationBase.id).where(
                and_(
                    TestRecommendationBase.client_id == client_id,
                    TestRecommendationBase.test_id == test_id,
                    TestRecommendationBase.status == RecommendationStatus.COMPLETED,
                )
            )
        )
        is not None
    )
    if has_completed:
        raise DomainValidationError("Тест уже завершён, изменение ответов и телеметрии запрещено")


def upsert_attempt_answer(
    db: Session,
    actor: UserBase,
    payload: AttemptAnswerUpsert,
) -> AttemptAnswerBase:
    _ensure_client(actor)
    question = _get_question_or_raise(db, payload.question_id)
    _ensure_test_editable_for_client(db, client_id=actor.id, test_id=question.test_id)

    existing_answer = db.scalar(
        select(AttemptAnswerBase).where(
            and_(
                AttemptAnswerBase.question_id == payload.question_id,
                AttemptAnswerBase.client_id == actor.id,
            )
        )
    )

    if existing_answer is None:
        answer = AttemptAnswerBase(
            question_id=payload.question_id,
            client_id=actor.id,
            selected_option_ids_json=payload.selected_option_ids_json,
            scale_value=payload.scale_value,
            text_value=payload.text_value,
            time_spent_sec=payload.time_spent_sec,
            back_returns_count=payload.back_returns_count,
            answer_changes_count=payload.answer_changes_count,
            answer_history_json=payload.answer_history_json,
        )
        db.add(answer)
        db.commit()
        db.refresh(answer)
        return answer

    existing_answer.selected_option_ids_json = payload.selected_option_ids_json
    existing_answer.scale_value = payload.scale_value
    existing_answer.text_value = payload.text_value
    existing_answer.time_spent_sec = payload.time_spent_sec
    existing_answer.back_returns_count = payload.back_returns_count
    existing_answer.answer_changes_count = payload.answer_changes_count
    existing_answer.answer_history_json = payload.answer_history_json

    db.commit()
    db.refresh(existing_answer)
    return existing_answer


def record_text_input_event(
    db: Session,
    actor: UserBase,
    payload: TextInputEventCreate,
) -> TextInputEventBase:
    _ensure_client(actor)
    question = _get_question_or_raise(db, payload.question_id)
    _ensure_test_editable_for_client(db, client_id=actor.id, test_id=question.test_id)

    event = TextInputEventBase(
        question_id=payload.question_id,
        client_id=actor.id,
        t_ms=payload.t_ms,
        event_type=payload.event_type,
        pos=payload.pos,
        value=payload.value,
        count=payload.count,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def record_text_input_events_batch(
    db: Session,
    actor: UserBase,
    payload: TextInputEventBatchCreate,
) -> list[TextInputEventBase]:
    _ensure_client(actor)

    question_ids = {item.question_id for item in payload.events}
    questions = list(
        db.scalars(select(QuestionBase).where(QuestionBase.id.in_(question_ids))).all()
    )
    questions_by_id = {q.id: q for q in questions}

    missing_ids = sorted(question_ids - questions_by_id.keys())
    if missing_ids:
        raise NotFoundError(f"Вопросы с id={missing_ids} не найдены")

    test_ids = {q.test_id for q in questions}
    for test_id in test_ids:
        _ensure_test_editable_for_client(db, client_id=actor.id, test_id=test_id)

    created_events = [
        TextInputEventBase(
            question_id=item.question_id,
            client_id=actor.id,
            t_ms=item.t_ms,
            event_type=item.event_type,
            pos=item.pos,
            value=item.value,
            count=item.count,
        )
        for item in payload.events
    ]
    db.add_all(created_events)
    db.commit()
    return created_events


def get_client_test_answers_for_psychologist(
    db: Session,
    actor: UserBase,
    test_id: int,
    client_id: int,
) -> list[AttemptAnswerBase]:
    _ensure_psychologist(actor)
    get_user_by_id(db, client_id)
    _ensure_active_link(db, psychologist_id=actor.id, client_id=client_id)

    test = db.get(TestBase, test_id)
    if test is None:
        raise NotFoundError(f"Тест с id={test_id} не найден")

    stmt = (
        select(AttemptAnswerBase)
        .join(QuestionBase, AttemptAnswerBase.question_id == QuestionBase.id)
        .where(
            and_(
                AttemptAnswerBase.client_id == client_id,
                QuestionBase.test_id == test_id,
            )
        )
        .order_by(QuestionBase.position.asc(), AttemptAnswerBase.id.asc())
    )
    return list(db.scalars(stmt).all())


def get_question_text_events_for_psychologist(
    db: Session,
    actor: UserBase,
    question_id: int,
    client_id: int,
) -> list[TextInputEventBase]:
    _ensure_psychologist(actor)
    get_user_by_id(db, client_id)
    _ensure_active_link(db, psychologist_id=actor.id, client_id=client_id)
    _get_question_or_raise(db, question_id)

    stmt = (
        select(TextInputEventBase)
        .where(
            and_(
                TextInputEventBase.question_id == question_id,
                TextInputEventBase.client_id == client_id,
            )
        )
        .order_by(TextInputEventBase.t_ms.asc(), TextInputEventBase.id.asc())
    )
    return list(db.scalars(stmt).all())

def build_client_test_report(
    db: Session,
    actor: UserBase,
    test_id: int,
    client_id: int,
) -> ClientTestReportRead:
    if actor.role == UserRole.CLIENT:
        if actor.id != client_id:
            raise ForbiddenError("Клиент может просматривать только свой отчёт")
    elif actor.role == UserRole.PSYCHOLOGIST:
        get_user_by_id(db, client_id)
        _ensure_active_link(db, psychologist_id=actor.id, client_id=client_id)
    else:
        raise ForbiddenError("Недопустимая роль пользователя")

    test = get_test_detail(db, test_id)
    answers = list(
        db.scalars(
            select(AttemptAnswerBase)
            .join(QuestionBase, AttemptAnswerBase.question_id == QuestionBase.id)
            .where(
                and_(
                    AttemptAnswerBase.client_id == client_id,
                    QuestionBase.test_id == test_id,
                )
            )
        ).all()
    )
    if not answers:
        raise NotFoundError("Результаты прохождения данного теста не найдены")

    answers_by_qid = {ans.question_id: ans for ans in answers}
    report_items: list[QuestionReportItem] = []
    total_score = 0

    for question in test.questions:
        ans = answers_by_qid.get(question.id)
        score_earned = calculate_question_score(question, ans)
        total_score += score_earned

        selected_ids = parse_selected_option_ids(ans.selected_option_ids_json) if ans else []
        options_by_id = {opt.id: opt for opt in question.options}
        selected_texts = [
            options_by_id[opt_id].text for opt_id in selected_ids if opt_id in options_by_id
        ]

        report_items.append(
            QuestionReportItem(
                question_id=question.id,
                position=question.position,
                question_type=question.question_type,
                prompt=question.prompt,
                score_earned=score_earned,
                selected_option_ids=selected_ids,
                selected_option_texts=selected_texts,
                scale_value=ans.scale_value if ans else None,
                text_value=ans.text_value if ans else None,
                time_spent_sec=ans.time_spent_sec if ans else 0,
                back_returns_count=ans.back_returns_count if ans else 0,
                answer_changes_count=ans.answer_changes_count if ans else 0,
                answer_history_json=ans.answer_history_json if ans else None,
            )
        )

    interpretation_obj = resolve_test_interpretation(test, total_score)
    interpretation_read = (
        TestInterpretationRead.model_validate(interpretation_obj)
        if interpretation_obj is not None
        else None
    )

    return ClientTestReportRead(
        test_id=test.id,
        test_title=test.title,
        client_id=client_id,
        total_score=total_score,
        interpretation=interpretation_read,
        questions=report_items,
    )

def get_my_test_answers(
    db: Session,
    actor: UserBase,
    test_id: int,
) -> MyTestAnswersRead:
    _ensure_client(actor)
    test = get_test_detail(db, test_id)

    answers = list(
        db.scalars(
            select(AttemptAnswerBase)
            .join(QuestionBase, AttemptAnswerBase.question_id == QuestionBase.id)
            .where(
                and_(
                    AttemptAnswerBase.client_id == actor.id,
                    QuestionBase.test_id == test_id,
                )
            )
        ).all()
    )
    if not answers:
        raise NotFoundError("Ответы по данному тесту не найдены")

    answers_by_qid = {ans.question_id: ans for ans in answers}
    items: list[MyQuestionAnswerItem] = []

    for question in test.questions:
        ans = answers_by_qid.get(question.id)
        selected_ids = parse_selected_option_ids(ans.selected_option_ids_json) if ans else []
        options_by_id = {opt.id: opt for opt in question.options}
        selected_texts = [
            options_by_id[opt_id].text for opt_id in selected_ids if opt_id in options_by_id
        ]

        items.append(
            MyQuestionAnswerItem(
                question_id=question.id,
                position=question.position,
                question_type=question.question_type,
                prompt=question.prompt,
                selected_option_ids=selected_ids,
                selected_option_texts=selected_texts,
                scale_value=ans.scale_value if ans else None,
                text_value=ans.text_value if ans else None,
            )
        )

    return MyTestAnswersRead(
        test_id=test.id,
        test_title=test.title,
        answers=items,
    )