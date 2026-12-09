from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import AttemptAnswerBase, QuestionBase, TextInputEventBase
from app.schemas.telemetry import AttemptAnswerUpsert, TextInputEventCreate
from app.services.exceptions import NotFoundError
from app.services.user import get_user_by_id


def _get_question_or_raise(db: Session, question_id: int) -> QuestionBase:
    question = db.get(QuestionBase, question_id)
    if question is None:
        raise NotFoundError(f"Вопрос с id={question_id} не найден")
    return question


def upsert_attempt_answer(
    db: Session,
    client_id: int,
    payload: AttemptAnswerUpsert,
) -> AttemptAnswerBase:
    get_user_by_id(db, client_id)
    _get_question_or_raise(db, payload.question_id)

    existing_answer = db.scalar(
        select(AttemptAnswerBase).where(
            and_(
                AttemptAnswerBase.question_id == payload.question_id,
                AttemptAnswerBase.client_id == client_id,
            )
        )
    )

    if existing_answer is None:
        answer = AttemptAnswerBase(
            question_id=payload.question_id,
            client_id=client_id,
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
    client_id: int,
    payload: TextInputEventCreate,
) -> TextInputEventBase:
    get_user_by_id(db, client_id)
    _get_question_or_raise(db, payload.question_id)

    event = TextInputEventBase(
        question_id=payload.question_id,
        client_id=client_id,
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