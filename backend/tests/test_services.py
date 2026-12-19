from collections.abc import Generator
from io import BytesIO
from typing import Any

from botocore.exceptions import ClientError
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.enums import (
    LinkStatus,
    QuestionType,
    RecommendationStatus,
    TextInputEventType,
    UserRole,
)
from app.db.base import Base
import app.models
from app.models import PsychologistClientLinkBase
from app.schemas.relation import (
    PsychologistClientLinkUpdate,
    PsychologistClientNoteCreate,
    TestRecommendationCreate,
    TestRecommendationUpdate,
)
from app.schemas.telemetry import (
    AttemptAnswerUpsert,
    TextInputEventBatchCreate,
    TextInputEventCreate,
)
from app.schemas.test import (
    QuestionAnswerSubmitItem,
    QuestionCreate,
    QuestionOptionCreate,
    QuestionUpdate,
    TestCreate,
    TestInterpretationCreate,
    TestSubmitRequest,
)
from app.schemas.user import UserCreate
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
from app.services.relation import (
    create_note,
    create_recommendation,
    update_client_link_status,
    update_recommendation_status,
)
from app.services.telemetry import (
    build_client_test_report,
    get_my_test_answers,
    record_text_input_event,
    record_text_input_events_batch,
    upsert_attempt_answer,
)
from app.services.test import (
    create_question,
    create_test,
    create_test_interpretation,
    delete_question,
    delete_question_image,
    delete_test,
    get_question_image_bytes,
    get_test_detail,
    list_tests,
    submit_test_answers,
    update_question,
    upload_question_image,
)
from app.services.user import (
    create_user,
    delete_user_avatar,
    get_user_avatar_bytes,
    upsert_user_avatar,
)

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xf6\x178U"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)
JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
WEBP_BYTES = b"RIFF\x1a\x00\x00\x00WEBPVP8 " + b"\x00" * 14


class InMemoryS3Client:
    """Тестовый S3-клиент для проверки работы S3MediaStorage без внешнего сервера."""

    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], dict[str, Any]] = {}
        self.force_error_code: str | None = None

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        ContentType: str,
    ) -> None:
        if self.force_error_code:
            raise ClientError(
                {"Error": {"Code": self.force_error_code, "Message": "S3 error"}},
                "PutObject",
            )
        self.objects[(Bucket, Key)] = {"body": Body, "content_type": ContentType}

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        if self.force_error_code:
            raise ClientError(
                {"Error": {"Code": self.force_error_code, "Message": "S3 error"}},
                "GetObject",
            )
        item = self.objects.get((Bucket, Key))
        if item is None:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not found"}},
                "GetObject",
            )
        return {"Body": BytesIO(item["body"])}

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        if self.force_error_code and self.force_error_code not in {"NoSuchKey", "404"}:
            raise ClientError(
                {"Error": {"Code": self.force_error_code, "Message": "S3 error"}},
                "DeleteObject",
            )
        self.objects.pop((Bucket, Key), None)


def _test_settings(max_bytes: int = 1024 * 1024) -> Settings:
    return Settings(
        database_url="postgresql+psycopg://postgres:postgres@localhost:5432/testoria",
        jwt_secret_key="test-secret-key-at-least-32-characters-long",
        max_image_size_bytes=max_bytes,
        s3_endpoint_url="http://localhost:8333",
        s3_region="us-east-1",
        s3_bucket="testoria-media",
        s3_access_key_id="seaweedadmin",
        s3_secret_access_key="seaweedsecret123",
        s3_key_prefix="media",
    )


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as session:
        yield session
    Base.metadata.drop_all(engine)


@pytest.fixture()
def s3_env(monkeypatch: pytest.MonkeyPatch) -> tuple[S3MediaStorage, InMemoryS3Client]:
    client = InMemoryS3Client()
    monkeypatch.setattr("app.services.media_storage.boto3.client", lambda *args, **kwargs: client)
    return S3MediaStorage(_test_settings()), client


def test_psychologist_registration_and_client_invite_linking(db_session: Session) -> None:
    psy = create_user(
        db_session,
        UserCreate(
            email="psy@example.com",
            password="password123",
            full_name="Психолог Анна",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    assert psy.referral_token is not None
    assert psy.password_hash != "password123"

    client = create_user(
        db_session,
        UserCreate(
            email="client@example.com",
            password="password123",
            full_name="Клиент Иван",
            role=UserRole.CLIENT,
            invite_token=psy.referral_token,
        ),
    )
    assert client.referral_token is None

    note = create_note(
        db_session,
        actor=psy,
        payload=PsychologistClientNoteCreate(client_id=client.id, note_text="Первая сессия"),
    )
    assert note.psychologist_id == psy.id
    assert note.client_id == client.id


def test_question_options_validation_and_scale_bounds(db_session: Session) -> None:
    psy = create_user(
        db_session,
        UserCreate(
            email="psy2@example.com",
            password="password123",
            full_name="Психолог Олег",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    test_obj = create_test(
        db_session,
        actor=psy,
        payload=TestCreate(title="Шкала тревожности", description=None),
    )

    with pytest.raises(DomainValidationError):
        create_question(
            db_session,
            actor_id=psy.id,
            payload=QuestionCreate(
                test_id=test_obj.id,
                question_type=QuestionType.SINGLE_CHOICE,
                prompt="Вопрос без вариантов",
                position=1,
                options=[],
            ),
        )

    with pytest.raises(DomainValidationError):
        create_question(
            db_session,
            actor_id=psy.id,
            payload=QuestionCreate(
                test_id=test_obj.id,
                question_type=QuestionType.SCALE,
                prompt="Шкала с опциями",
                position=1,
                scale_min=1,
                scale_max=5,
                options=[QuestionOptionCreate(text="Опция", points=1, position=1)],
            ),
        )

    question = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.SCALE,
            prompt="Оцените состояние",
            position=1,
            scale_min=0,
            scale_max=10,
        ),
    )

    with pytest.raises(DomainValidationError):
        update_question(
            db_session,
            question_id=question.id,
            actor_id=psy.id,
            payload=QuestionUpdate(scale_min=15),
        )


def test_s3_media_storage_and_question_avatar_lifecycle(
    db_session: Session,
    s3_env: tuple[S3MediaStorage, InMemoryS3Client],
) -> None:
    storage, s3_client = s3_env

    assert detect_image_format(PNG_BYTES) == ("png", "image/png")
    assert detect_image_format(JPEG_BYTES) == ("jpg", "image/jpeg")
    assert detect_image_format(WEBP_BYTES) == ("webp", "image/webp")
    with pytest.raises(ValueError):
        detect_image_format(b"corrupted-bytes")

    assert detect_image_format_from_key("media/questions/1/abc.jpg") == ("jpg", "image/jpeg")
    assert detect_image_format_from_key("media/questions/1/abc.png") == ("png", "image/png")
    assert detect_image_format_from_key("media/questions/1/abc.webp") == ("webp", "image/webp")

    stored = storage.upload_image(
        folder="questions",
        owner_id=1,
        data=PNG_BYTES,
        content_type="image/png",
        ext="png",
    )
    assert storage.get_bytes(stored.key) == PNG_BYTES

    storage.delete_object(stored.key)
    with pytest.raises(NotFoundError):
        storage.get_bytes(stored.key)

    s3_client.force_error_code = "AccessDenied"
    with pytest.raises(ClientError):
        storage.get_bytes(stored.key)
    s3_client.force_error_code = None

    psy = create_user(
        db_session,
        UserCreate(
            email="psy.s3@example.com",
            password="password123",
            full_name="Психолог S3",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    other_psy = create_user(
        db_session,
        UserCreate(
            email="psy.other@example.com",
            password="password123",
            full_name="Другой Психолог",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    linked_client = create_user(
        db_session,
        UserCreate(
            email="client.linked@example.com",
            password="password123",
            full_name="Связанный Клиент",
            role=UserRole.CLIENT,
            invite_token=psy.referral_token,
        ),
    )
    outsider_client = create_user(
        db_session,
        UserCreate(
            email="client.outsider@example.com",
            password="password123",
            full_name="Чужой Клиент",
            role=UserRole.CLIENT,
        ),
    )

    test_obj = create_test(
        db_session,
        actor=psy,
        payload=TestCreate(title="Тест с S3 картинками", description=None),
    )
    q1 = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.FREE_TEXT,
            prompt="Вопрос с картинкой",
            position=1,
        ),
    )
    q2 = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.FREE_TEXT,
            prompt="Второй вопрос с картинкой",
            position=2,
        ),
    )

    with pytest.raises(DomainValidationError):
        upload_question_image(
            db_session,
            storage,
            question_id=q1.id,
            actor=psy,
            file_bytes=PNG_BYTES,
            max_size_bytes=10,
        )
    with pytest.raises(ForbiddenError):
        upload_question_image(
            db_session,
            storage,
            question_id=q1.id,
            actor=other_psy,
            file_bytes=PNG_BYTES,
            max_size_bytes=1024 * 1024,
        )

    q1 = upload_question_image(
        db_session,
        storage,
        question_id=q1.id,
        actor=psy,
        file_bytes=PNG_BYTES,
        max_size_bytes=1024 * 1024,
    )
    first_q_key = q1.image_key
    assert first_q_key is not None
    assert ("testoria-media", first_q_key) in s3_client.objects

    q1 = upload_question_image(
        db_session,
        storage,
        question_id=q1.id,
        actor=psy,
        file_bytes=JPEG_BYTES,
        max_size_bytes=1024 * 1024,
    )
    second_q_key = q1.image_key
    assert second_q_key is not None and second_q_key != first_q_key
    assert ("testoria-media", first_q_key) not in s3_client.objects
    assert ("testoria-media", second_q_key) in s3_client.objects

    other_img_bytes, other_img_mime = get_question_image_bytes(
        db_session,
        storage,
        question_id=q1.id,
        actor=other_psy,
    )
    assert other_img_bytes == JPEG_BYTES
    assert other_img_mime == "image/jpeg"

    assert list_tests(db_session, actor=linked_client) == []
    with pytest.raises(ForbiddenError):
        get_test_detail(db_session, test_obj.id, actor=linked_client)
    with pytest.raises(ForbiddenError):
        get_question_image_bytes(
            db_session,
            storage,
            question_id=q1.id,
            actor=linked_client,
        )
    with pytest.raises(ForbiddenError):
        upsert_attempt_answer(
            db_session,
            actor=linked_client,
            payload=AttemptAnswerUpsert(question_id=q1.id, text_value="черновик"),
        )
    with pytest.raises(ForbiddenError):
        submit_test_answers(
            db_session,
            test_id=test_obj.id,
            actor=linked_client,
            payload=TestSubmitRequest(
                answers=[
                    QuestionAnswerSubmitItem(question_id=q1.id, text_value="ответ 1"),
                    QuestionAnswerSubmitItem(question_id=q2.id, text_value="ответ 2"),
                ]
            ),
        )

    create_recommendation(
        db_session,
        actor=psy,
        payload=TestRecommendationCreate(client_id=linked_client.id, test_id=test_obj.id),
    )

    assert [item.id for item in list_tests(db_session, actor=linked_client)] == [test_obj.id]
    assert get_test_detail(db_session, test_obj.id, actor=linked_client).id == test_obj.id

    img_bytes, img_mime = get_question_image_bytes(
        db_session,
        storage,
        question_id=q1.id,
        actor=linked_client,
    )
    assert img_bytes == JPEG_BYTES
    assert img_mime == "image/jpeg"

    link = db_session.scalar(
        select(PsychologistClientLinkBase).where(
            PsychologistClientLinkBase.psychologist_id == psy.id,
            PsychologistClientLinkBase.client_id == linked_client.id,
        )
    )
    assert link is not None
    update_client_link_status(
        db_session,
        link_id=link.id,
        actor_id=psy.id,
        payload=PsychologistClientLinkUpdate(status=LinkStatus.DISCONNECTED),
    )
    with pytest.raises(ForbiddenError):
        upsert_attempt_answer(
            db_session,
            actor=linked_client,
            payload=AttemptAnswerUpsert(question_id=q1.id, text_value="после отвязки"),
        )
    with pytest.raises(ForbiddenError):
        get_user_avatar_bytes(
            db_session,
            storage,
            target_user_id=psy.id,
            actor=linked_client,
        )

    update_client_link_status(
        db_session,
        link_id=link.id,
        actor_id=psy.id,
        payload=PsychologistClientLinkUpdate(status=LinkStatus.ACTIVE),
    )

    with pytest.raises(ForbiddenError):
        get_question_image_bytes(
            db_session,
            storage,
            question_id=q1.id,
            actor=outsider_client,
        )

    q1 = delete_question_image(db_session, storage, question_id=q1.id, actor=psy)
    assert q1.image_key is None
    assert ("testoria-media", second_q_key) not in s3_client.objects

    q2 = upload_question_image(
        db_session,
        storage,
        question_id=q2.id,
        actor=psy,
        file_bytes=WEBP_BYTES,
        max_size_bytes=1024 * 1024,
    )
    q2_key = q2.image_key
    assert q2_key is not None
    delete_question(db_session, storage, question_id=q2.id, actor_id=psy.id)
    assert ("testoria-media", q2_key) not in s3_client.objects

    q3 = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.FREE_TEXT,
            prompt="Вопрос перед удалением теста",
            position=3,
        ),
    )
    q3 = upload_question_image(
        db_session,
        storage,
        question_id=q3.id,
        actor=psy,
        file_bytes=PNG_BYTES,
        max_size_bytes=1024 * 1024,
    )
    q3_key = q3.image_key
    assert q3_key is not None
    delete_test(db_session, storage, test_id=test_obj.id, actor_id=psy.id)
    assert ("testoria-media", q3_key) not in s3_client.objects

    psy = upsert_user_avatar(
        db_session,
        storage,
        user=psy,
        file_bytes=PNG_BYTES,
        max_size_bytes=1024 * 1024,
    )
    avatar_key_1 = psy.avatar_key
    assert avatar_key_1 is not None

    psy = upsert_user_avatar(
        db_session,
        storage,
        user=psy,
        file_bytes=WEBP_BYTES,
        max_size_bytes=1024 * 1024,
    )
    avatar_key_2 = psy.avatar_key
    assert avatar_key_2 is not None and avatar_key_2 != avatar_key_1
    assert ("testoria-media", avatar_key_1) not in s3_client.objects

    av_bytes, av_mime = get_user_avatar_bytes(
        db_session,
        storage,
        target_user_id=psy.id,
        actor=linked_client,
    )
    assert av_bytes == WEBP_BYTES
    assert av_mime == "image/webp"

    with pytest.raises(ForbiddenError):
        get_user_avatar_bytes(
            db_session,
            storage,
            target_user_id=psy.id,
            actor=outsider_client,
        )

    psy = delete_user_avatar(db_session, storage, user=psy)
    assert psy.avatar_key is None
    assert ("testoria-media", avatar_key_2) not in s3_client.objects


def test_submit_guard_scoring_interpretation_reassignment_and_client_visibility(
    db_session: Session,
) -> None:
    psy = create_user(
        db_session,
        UserCreate(
            email="psy3@example.com",
            password="password123",
            full_name="Психолог Мария",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    client = create_user(
        db_session,
        UserCreate(
            email="client3@example.com",
            password="password123",
            full_name="Клиент Дарья",
            role=UserRole.CLIENT,
            invite_token=psy.referral_token,
        ),
    )
    test_obj = create_test(
        db_session,
        actor=psy,
        payload=TestCreate(title="Диагностика", description="Тест с баллами"),
    )

    q1 = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.SINGLE_CHOICE,
            prompt="Первый вопрос",
            position=1,
            options=[
                QuestionOptionCreate(text="Вариант А", points=2, position=1),
                QuestionOptionCreate(text="Вариант Б", points=7, position=2),
            ],
        ),
    )
    q2 = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.SCALE,
            prompt="Второй вопрос",
            position=2,
            scale_min=1,
            scale_max=5,
        ),
    )

    interp_low = create_test_interpretation(
        db_session,
        test_id=test_obj.id,
        actor_id=psy.id,
        payload=TestInterpretationCreate(
            min_score=1,
            max_score=6,
            title="Низкий суммарный балл",
            description="Минимальная выраженность",
        ),
    )
    create_test_interpretation(
        db_session,
        test_id=test_obj.id,
        actor_id=psy.id,
        payload=TestInterpretationCreate(
            min_score=7,
            max_score=12,
            title="Высокий суммарный балл",
            description="Повышенная выраженность",
        ),
    )

    with pytest.raises(DomainValidationError):
        create_test_interpretation(
            db_session,
            test_id=test_obj.id,
            actor_id=psy.id,
            payload=TestInterpretationCreate(
                min_score=5,
                max_score=8,
                title="Пересекающийся диапазон",
                description="Конфликт",
            ),
        )

    rec = create_recommendation(
        db_session,
        actor=psy,
        payload=TestRecommendationCreate(client_id=client.id, test_id=test_obj.id),
    )
    assert rec.status == RecommendationStatus.PENDING
    assert rec.completed_at is None

    with pytest.raises(DomainValidationError):
        update_recommendation_status(
            db_session,
            recommendation_id=rec.id,
            actor=client,
            payload=TestRecommendationUpdate(status=RecommendationStatus.COMPLETED),
        )

    opt_b_id = q1.options[1].id
    with pytest.raises(IncompleteTestSubmissionError) as exc_info:
        submit_test_answers(
            db_session,
            test_id=test_obj.id,
            actor=client,
            payload=TestSubmitRequest(
                answers=[
                    QuestionAnswerSubmitItem(
                        question_id=q1.id,
                        selected_option_ids_json=f"[{opt_b_id}]",
                        time_spent_sec=6,
                    ),
                ]
            ),
        )
    assert exc_info.value.missing_positions == [2]
    assert exc_info.value.missing_question_ids == [q2.id]

    total_score, interpretation, completed_count, completed_at = submit_test_answers(
        db_session,
        test_id=test_obj.id,
        actor=client,
        payload=TestSubmitRequest(
            answers=[
                QuestionAnswerSubmitItem(
                    question_id=q1.id,
                    selected_option_ids_json=f"[{opt_b_id}]",
                    time_spent_sec=6,
                ),
                QuestionAnswerSubmitItem(
                    question_id=q2.id,
                    scale_value=4,
                    time_spent_sec=9,
                ),
            ]
        ),
    )
    assert total_score == 11
    assert interpretation is not None
    assert interpretation.title == "Высокий суммарный балл"
    assert interpretation.id != interp_low.id
    assert completed_count == 1
    assert completed_at is not None
    assert rec.status == RecommendationStatus.COMPLETED
    assert rec.completed_at is not None

    my_answers = get_my_test_answers(db_session, actor=client, test_id=test_obj.id)
    assert my_answers.test_id == test_obj.id
    assert len(my_answers.answers) == 2
    assert my_answers.answers[0].selected_option_texts == ["Вариант Б"]
    assert not hasattr(my_answers, "total_score")
    assert not hasattr(my_answers, "interpretation")

    report = build_client_test_report(
        db_session,
        actor=psy,
        test_id=test_obj.id,
        client_id=client.id,
    )
    assert report.total_score == 11
    assert report.interpretation is not None
    assert report.interpretation.title == "Высокий суммарный балл"

    with pytest.raises(DomainValidationError):
        upsert_attempt_answer(
            db_session,
            actor=client,
            payload=AttemptAnswerUpsert(question_id=q2.id, scale_value=2),
        )

    new_rec = create_recommendation(
        db_session,
        actor=psy,
        payload=TestRecommendationCreate(client_id=client.id, test_id=test_obj.id),
    )
    assert new_rec.status == RecommendationStatus.PENDING

    updated_draft = upsert_attempt_answer(
        db_session,
        actor=client,
        payload=AttemptAnswerUpsert(question_id=q2.id, scale_value=2, time_spent_sec=4),
    )
    assert updated_draft.scale_value == 2


def test_disconnect_link_and_batch_telemetry_events(db_session: Session) -> None:
    psy = create_user(
        db_session,
        UserCreate(
            email="psy4@example.com",
            password="password123",
            full_name="Психолог Елена",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    client = create_user(
        db_session,
        UserCreate(
            email="client4@example.com",
            password="password123",
            full_name="Клиент Павел",
            role=UserRole.CLIENT,
            invite_token=psy.referral_token,
        ),
    )
    test_obj = create_test(
        db_session,
        actor=psy,
        payload=TestCreate(title="Опросник", description=None),
    )
    question = create_question(
        db_session,
        actor_id=psy.id,
        payload=QuestionCreate(
            test_id=test_obj.id,
            question_type=QuestionType.FREE_TEXT,
            prompt="Как прошёл день?",
            position=1,
        ),
    )
    create_recommendation(
        db_session,
        actor=psy,
        payload=TestRecommendationCreate(client_id=client.id, test_id=test_obj.id),
    )

    single_event = record_text_input_event(
        db_session,
        actor=client,
        payload=TextInputEventCreate(
            question_id=question.id,
            t_ms=420,
            event_type=TextInputEventType.INSERT,
            pos=0,
            value="О",
            count=0,
        ),
    )
    assert single_event.client_id == client.id

    batch_events = record_text_input_events_batch(
        db_session,
        actor=client,
        payload=TextInputEventBatchCreate(
            events=[
                TextInputEventCreate(
                    question_id=question.id,
                    t_ms=520,
                    event_type=TextInputEventType.INSERT,
                    pos=1,
                    value="к",
                    count=1,
                ),
                TextInputEventCreate(
                    question_id=question.id,
                    t_ms=700,
                    event_type=TextInputEventType.DELETE,
                    pos=2,
                    count=1,
                ),
            ]
        ),
    )
    assert len(batch_events) == 2

    with pytest.raises(ForbiddenError):
        build_client_test_report(
            db_session,
            actor=client,
            test_id=test_obj.id,
            client_id=client.id,
        )

    link = db_session.scalar(select(PsychologistClientLinkBase))
    assert link is not None
    disconnected = update_client_link_status(
        db_session,
        link_id=link.id,
        actor_id=psy.id,
        payload=PsychologistClientLinkUpdate(status=LinkStatus.DISCONNECTED),
    )
    assert disconnected.status == LinkStatus.DISCONNECTED
    assert disconnected.disconnected_at is not None


def test_list_tests_search_and_author_filter(db_session: Session) -> None:
    psy_1 = create_user(
        db_session,
        UserCreate(
            email="search.psy1@example.com",
            password="password123",
            full_name="Психолог Поиск 1",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    psy_2 = create_user(
        db_session,
        UserCreate(
            email="search.psy2@example.com",
            password="password123",
            full_name="Психолог Поиск 2",
            role=UserRole.PSYCHOLOGIST,
        ),
    )
    client_user = create_user(
        db_session,
        UserCreate(
            email="search.client@example.com",
            password="password123",
            full_name="Клиент Поиск",
            role=UserRole.CLIENT,
            invite_token=psy_2.referral_token,
        ),
    )

    t1 = create_test(
        db_session,
        actor=psy_1,
        payload=TestCreate(title="Шкала тревожности Бека", description=None),
    )
    t2 = create_test(
        db_session,
        actor=psy_1,
        payload=TestCreate(title="Уровень выгорания 100%", description=None),
    )
    t3 = create_test(
        db_session,
        actor=psy_2,
        payload=TestCreate(title="Шкала тревожности детей", description=None),
    )

    all_titles = {item.title for item in list_tests(db_session, actor=psy_1)}
    assert all_titles == {t1.title, t2.title, t3.title}

    assert list_tests(db_session, actor=client_user) == []

    create_recommendation(
        db_session,
        actor=psy_2,
        payload=TestRecommendationCreate(client_id=client_user.id, test_id=t3.id),
    )
    assert [item.id for item in list_tests(db_session, actor=client_user)] == [t3.id]

    anxiety_titles = {item.title for item in list_tests(db_session, actor=psy_1, q="ТРЕВОЖНОСТ")}
    assert anxiety_titles == {t1.title, t3.title}

    psy1_anxiety = list_tests(db_session, actor=psy_1, author_id=psy_1.id, q="тревожности")
    assert [item.id for item in psy1_anxiety] == [t1.id]

    percent_match = list_tests(db_session, actor=psy_1, q="100%")
    assert [item.id for item in percent_match] == [t2.id]

    percent_symbol_match = list_tests(db_session, actor=psy_1, q="%")
    assert [item.id for item in percent_symbol_match] == [t2.id]

    no_match = list_tests(db_session, actor=psy_1, q="несуществующая_подстрока")
    assert no_match == []

    whitespace_q = list_tests(db_session, actor=psy_1, q="   ")
    assert len(whitespace_q) == 3