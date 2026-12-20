from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from io import BytesIO
from typing import Any

from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.deps import get_media_storage
from app.core.config import Settings, settings
from app.core.enums import QuestionType, RecommendationStatus, TextInputEventType, UserRole
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
import app.models
from app.services.media_storage import S3MediaStorage

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xf6\x178U"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)
JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


class FakeS3Client:
    """In-memory клиент S3 для E2E-тестов без поднятого SeaweedFS."""

    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], dict[str, Any]] = {}

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        ContentType: str,
    ) -> None:
        self.objects[(Bucket, Key)] = {"body": Body, "content_type": ContentType}

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        item = self.objects[(Bucket, Key)]
        return {"Body": BytesIO(item["body"])}

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.objects.pop((Bucket, Key), None)


def _test_s3_settings() -> Settings:
    return Settings(
        database_url="postgresql+psycopg://postgres:postgres@localhost:5432/testoria",
        jwt_secret_key="test-secret-key-at-least-32-characters-long",
        max_image_size_bytes=settings.max_image_size_bytes,
        s3_endpoint_url="http://localhost:8333",
        s3_region="us-east-1",
        s3_bucket="testoria-media",
        s3_access_key_id="seaweedadmin",
        s3_secret_access_key="seaweedsecret123",
        s3_key_prefix="media",
    )


@pytest.fixture()
def api_client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    fake_s3 = FakeS3Client()
    monkeypatch.setattr("app.services.media_storage.boto3.client", lambda *args, **kwargs: fake_s3)
    storage = S3MediaStorage(_test_s3_settings())

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_media_storage] = lambda: storage

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_and_login(
    client: TestClient,
    *,
    email: str,
    password: str,
    full_name: str,
    role: UserRole,
    invite_token: str | None = None,
) -> tuple[dict[str, Any], dict[str, str]]:
    payload: dict[str, Any] = {
        "email": email,
        "password": password,
        "full_name": full_name,
        "role": role.value,
    }
    if invite_token is not None:
        payload["invite_token"] = invite_token

    reg_resp = client.post("/api/v1/users", json=payload)
    assert reg_resp.status_code == 201, reg_resp.text
    user_data = reg_resp.json()

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200, login_resp.text
    tokens = login_resp.json()
    return user_data, _auth_headers(tokens["access_token"])


def test_jwt_auth_and_refresh_flow(api_client: TestClient) -> None:
    unauth_resp = api_client.get("/api/v1/users/me")
    assert unauth_resp.status_code == 401
    assert unauth_resp.headers.get("www-authenticate", "").lower().startswith("bearer")

    user_data, _ = _register_and_login(
        api_client,
        email="psy.auth@example.com",
        password="strong_password_123",
        full_name="Психолог Тест",
        role=UserRole.PSYCHOLOGIST,
    )
    assert user_data["referral_token"]

    bad_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "psy.auth@example.com", "password": "wrong_password"},
    )
    assert bad_login.status_code == 401

    login_resp = api_client.post(
        "/api/v1/auth/login",
        json={"email": "psy.auth@example.com", "password": "strong_password_123"},
    )
    token_pair = login_resp.json()

    refresh_as_access = api_client.get(
        "/api/v1/users/me",
        headers=_auth_headers(token_pair["refresh_token"]),
    )
    assert refresh_as_access.status_code == 401

    refreshed = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": token_pair["refresh_token"]},
    )
    assert refreshed.status_code == 200
    new_pair = refreshed.json()
    assert "access_token" in new_pair
    assert "refresh_token" in new_pair

    expired_payload = {
        "sub": str(user_data["id"]),
        "role": UserRole.PSYCHOLOGIST.value,
        "type": "access",
        "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
        "nbf": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
        "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
    }
    expired_token = jwt.encode(
        expired_payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    expired_resp = api_client.get("/api/v1/users/me", headers=_auth_headers(expired_token))
    assert expired_resp.status_code == 401


def test_links_rules_and_many_to_many(api_client: TestClient) -> None:
    psy1, psy1_headers = _register_and_login(
        api_client,
        email="psy1@example.com",
        password="password123",
        full_name="Психолог 1",
        role=UserRole.PSYCHOLOGIST,
    )
    _, psy2_headers = _register_and_login(
        api_client,
        email="psy2@example.com",
        password="password123",
        full_name="Психолог 2",
        role=UserRole.PSYCHOLOGIST,
    )
    client1, client1_headers = _register_and_login(
        api_client,
        email="client1@example.com",
        password="password123",
        full_name="Клиент 1",
        role=UserRole.CLIENT,
    )

    client_ref_resp = api_client.post("/api/v1/links/referral", headers=client1_headers)
    assert client_ref_resp.status_code == 403

    ref1_resp = api_client.post("/api/v1/links/referral", headers=psy1_headers)
    assert ref1_resp.status_code == 201
    token1 = ref1_resp.json()["referral_token"]

    ref2_resp = api_client.post("/api/v1/links/referral", headers=psy2_headers)
    assert ref2_resp.status_code == 201
    token2 = ref2_resp.json()["referral_token"]

    psy_to_psy = api_client.post(
        "/api/v1/links",
        headers=psy1_headers,
        json={"client_id": psy1["id"] + 1},
    )
    assert psy_to_psy.status_code in (400, 403, 404)

    join1 = api_client.post(
        "/api/v1/links/join",
        headers=client1_headers,
        json={"referral_token": token1},
    )
    assert join1.status_code == 201
    link1_id = join1.json()["id"]

    join2 = api_client.post(
        "/api/v1/links/join",
        headers=client1_headers,
        json={"referral_token": token2},
    )
    assert join2.status_code == 201

    my_links = api_client.get("/api/v1/links?status=active", headers=client1_headers)
    assert my_links.status_code == 200
    assert len(my_links.json()) == 2

    disconnect_resp = api_client.delete(f"/api/v1/links/{link1_id}", headers=client1_headers)
    assert disconnect_resp.status_code == 200
    assert disconnect_resp.json()["status"] == "disconnected"
    assert disconnect_resp.json()["disconnected_at"] is not None

    active_after = api_client.get("/api/v1/links?status=active", headers=client1_headers)
    assert len(active_after.json()) == 1
    assert active_after.json()[0]["client_id"] == client1["id"]


def test_test_builder_options_interpretations_and_question_image_s3_storage(
    api_client: TestClient,
) -> None:
    psy, psy_headers = _register_and_login(
        api_client,
        email="builder.psy@example.com",
        password="password123",
        full_name="Конструктор Психолог",
        role=UserRole.PSYCHOLOGIST,
    )
    _, other_psy_headers = _register_and_login(
        api_client,
        email="builder.other.psy@example.com",
        password="password123",
        full_name="Другой Психолог",
        role=UserRole.PSYCHOLOGIST,
    )
    client_user, client_headers = _register_and_login(
        api_client,
        email="builder.client@example.com",
        password="password123",
        full_name="Клиент",
        role=UserRole.CLIENT,
        invite_token=psy["referral_token"],
    )

    forbidden_test = api_client.post(
        "/api/v1/tests",
        headers=client_headers,
        json={"title": "Запрещённый тест", "description": None},
    )
    assert forbidden_test.status_code == 403

    test_resp = api_client.post(
        "/api/v1/tests",
        headers=psy_headers,
        json={"title": "Оценка стресса", "description": "Еженедельный тест"},
    )
    assert test_resp.status_code == 201
    test_id = test_resp.json()["id"]

    empty_options_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.SINGLE_CHOICE.value,
            "prompt": "Некорректный вопрос без опций",
            "position": 1,
            "options": [],
        },
    )
    assert empty_options_resp.status_code == 400

    q_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.SCALE.value,
            "prompt": "Уровень напряжения",
            "position": 1,
            "scale_min": 1,
            "scale_max": 10,
        },
    )
    assert q_resp.status_code == 201
    assert "points" not in q_resp.json()
    question_id = q_resp.json()["id"]

    choice_q_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.MULTIPLE_CHOICE.value,
            "prompt": "Отметьте симптомы",
            "position": 2,
            "options": [
                {"text": "Усталость", "points": 2, "position": 1},
            ],
        },
    )
    assert choice_q_resp.status_code == 201
    choice_q_id = choice_q_resp.json()["id"]

    add_opt_resp = api_client.post(
        f"/api/v1/tests/questions/{choice_q_id}/options",
        headers=psy_headers,
        json={"text": "Раздражительность", "points": 3, "position": 2},
    )
    assert add_opt_resp.status_code == 201
    added_opt_id = add_opt_resp.json()["id"]

    patch_opt_resp = api_client.patch(
        f"/api/v1/tests/options/{added_opt_id}",
        headers=psy_headers,
        json={"points": 4},
    )
    assert patch_opt_resp.status_code == 200
    assert patch_opt_resp.json()["points"] == 4

    interp1_resp = api_client.post(
        f"/api/v1/tests/{test_id}/interpretations",
        headers=psy_headers,
        json={
            "min_score": 1,
            "max_score": 8,
            "title": "Норма",
            "description": "Показатели в пределах нормы",
        },
    )
    assert interp1_resp.status_code == 201
    interp1_id = interp1_resp.json()["id"]

    overlap_interp_resp = api_client.post(
        f"/api/v1/tests/{test_id}/interpretations",
        headers=psy_headers,
        json={
            "min_score": 8,
            "max_score": 16,
            "title": "Конфликтный диапазон",
            "description": "Пересекается по границе 8",
        },
    )
    assert overlap_interp_resp.status_code == 400

    del_interp_resp = api_client.delete(
        f"/api/v1/tests/interpretations/{interp1_id}",
        headers=psy_headers,
    )
    assert del_interp_resp.status_code == 204

    del_opt_resp = api_client.delete(
        f"/api/v1/tests/options/{added_opt_id}",
        headers=psy_headers,
    )
    assert del_opt_resp.status_code == 204

    bad_upload = api_client.put(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=psy_headers,
        files={"file": ("malware.png", b"not-an-image-bytes", "image/png")},
    )
    assert bad_upload.status_code == 400

    good_upload = api_client.put(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=psy_headers,
        files={"file": ("diagram.png", PNG_BYTES, "image/png")},
    )
    assert good_upload.status_code == 200
    first_image_key = good_upload.json()["image_key"]
    assert first_image_key is not None

    replaced_upload = api_client.put(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=psy_headers,
        files={"file": ("diagram.jpg", JPEG_BYTES, "image/jpeg")},
    )
    assert replaced_upload.status_code == 200
    second_image_key = replaced_upload.json()["image_key"]
    assert second_image_key is not None and second_image_key != first_image_key

    assert api_client.get(f"/api/v1/tests/{test_id}", headers=other_psy_headers).status_code == 200
    other_psy_img = api_client.get(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=other_psy_headers,
    )
    assert other_psy_img.status_code == 200
    assert other_psy_img.content == JPEG_BYTES

    assert api_client.get("/api/v1/tests", headers=client_headers).json() == []
    assert api_client.get(f"/api/v1/tests/{test_id}", headers=client_headers).status_code == 403
    denied_media_resp = api_client.get(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=client_headers,
    )
    assert denied_media_resp.status_code == 403

    denied_draft_resp = api_client.put(
        "/api/v1/telemetry/answers",
        headers=client_headers,
        json={"question_id": question_id, "scale_value": 5, "time_spent_sec": 3},
    )
    assert denied_draft_resp.status_code == 403

    denied_submit_resp = api_client.post(
        f"/api/v1/tests/{test_id}/submit",
        headers=client_headers,
        json={
            "answers": [
                {"question_id": question_id, "scale_value": 5, "time_spent_sec": 3},
                {
                    "question_id": choice_q_id,
                    "selected_option_ids_json": "[1]",
                    "time_spent_sec": 2,
                },
            ]
        },
    )
    assert denied_submit_resp.status_code == 403

    rec_resp = api_client.post(
        "/api/v1/recommendations",
        headers=psy_headers,
        json={"client_id": client_user["id"], "test_id": test_id},
    )
    assert rec_resp.status_code == 201

    assert [item["id"] for item in api_client.get("/api/v1/tests", headers=client_headers).json()] == [
        test_id
    ]
    assert api_client.get(f"/api/v1/tests/{test_id}", headers=client_headers).status_code == 200

    media_resp = api_client.get(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=client_headers,
    )
    assert media_resp.status_code == 200
    assert media_resp.content == JPEG_BYTES
    assert media_resp.headers["content-type"].startswith("image/jpeg")

    del_img_resp = api_client.delete(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=psy_headers,
    )
    assert del_img_resp.status_code == 200
    assert del_img_resp.json()["image_key"] is None

    avatar_put = api_client.put(
        "/api/v1/users/me/avatar",
        headers=psy_headers,
        files={"file": ("avatar.png", PNG_BYTES, "image/png")},
    )
    assert avatar_put.status_code == 200
    assert avatar_put.json()["avatar_key"] is not None

    avatar_get = api_client.get(
        f"/api/v1/users/{psy['id']}/avatar",
        headers=client_headers,
    )
    assert avatar_get.status_code == 200
    assert avatar_get.content == PNG_BYTES

    avatar_del = api_client.delete(
        "/api/v1/users/me/avatar",
        headers=psy_headers,
    )
    assert avatar_del.status_code == 200
    assert avatar_del.json()["avatar_key"] is None


def test_end_to_end_journey_notes_submit_guard_scoring_and_telemetry(
    api_client: TestClient,
) -> None:
    psy, psy_headers = _register_and_login(
        api_client,
        email="e2e.psy@example.com",
        password="password123",
        full_name="Анна Психолог",
        role=UserRole.PSYCHOLOGIST,
    )
    _, other_psy_headers = _register_and_login(
        api_client,
        email="other.psy@example.com",
        password="password123",
        full_name="Чужой Психолог",
        role=UserRole.PSYCHOLOGIST,
    )
    client_user, client_headers = _register_and_login(
        api_client,
        email="e2e.client@example.com",
        password="password123",
        full_name="Клиент Алексей",
        role=UserRole.CLIENT,
        invite_token=psy["referral_token"],
    )
    
    client_profile_for_psy = api_client.get(
        f"/api/v1/users/{client_user['id']}",
        headers=psy_headers,
    )
    assert client_profile_for_psy.status_code == 200
    assert client_profile_for_psy.json()["full_name"] == "Клиент Алексей"

    client_profile_for_other_psy = api_client.get(
        f"/api/v1/users/{client_user['id']}",
        headers=other_psy_headers,
    )
    assert client_profile_for_other_psy.status_code == 403

    note_resp = api_client.post(
        "/api/v1/notes",
        headers=psy_headers,
        json={"client_id": client_user["id"], "note_text": "Конфиденциальная заметка"},
    )
    assert note_resp.status_code == 201
    note_id = note_resp.json()["id"]

    assert api_client.get(f"/api/v1/notes/{note_id}", headers=client_headers).status_code == 403
    assert api_client.get(f"/api/v1/notes/{note_id}", headers=other_psy_headers).status_code == 403
    assert api_client.get(f"/api/v1/notes/{note_id}", headers=psy_headers).status_code == 200

    test_resp = api_client.post(
        "/api/v1/tests",
        headers=psy_headers,
        json={"title": "Когнитивный опросник", "description": "Проверка внимания и состояния"},
    )
    assert test_resp.status_code == 201
    test_id = test_resp.json()["id"]

    q1_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.SINGLE_CHOICE.value,
            "prompt": "Как вы оцениваете концентрацию?",
            "position": 1,
            "options": [
                {"text": "Сложно сосредоточиться", "points": 6, "position": 1},
                {"text": "Концентрация стабильная", "points": 1, "position": 2},
            ],
        },
    )
    q2_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.SCALE.value,
            "prompt": "Уровень эмоционального напряжения",
            "position": 2,
            "scale_min": 1,
            "scale_max": 5,
        },
    )
    q3_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.FREE_TEXT.value,
            "prompt": "Опишите самочувствие",
            "position": 3,
        },
    )
    assert q1_resp.status_code == 201
    assert q2_resp.status_code == 201
    assert q3_resp.status_code == 201

    q1_data = q1_resp.json()
    q1_id = q1_data["id"]
    high_stress_opt_id = q1_data["options"][0]["id"]
    q2_id = q2_resp.json()["id"]
    q3_id = q3_resp.json()["id"]

    interp_low = api_client.post(
        f"/api/v1/tests/{test_id}/interpretations",
        headers=psy_headers,
        json={
            "min_score": 2,
            "max_score": 5,
            "title": "Низкий уровень нагрузки",
            "description": "Признаков переутомления не выявлено",
        },
    )
    interp_high = api_client.post(
        f"/api/v1/tests/{test_id}/interpretations",
        headers=psy_headers,
        json={
            "min_score": 6,
            "max_score": 11,
            "title": "Повышенный уровень нагрузки",
            "description": "Рекомендуется разбор факторов стресса на сессии",
        },
    )
    assert interp_low.status_code == 201
    assert interp_high.status_code == 201

    rec_resp = api_client.post(
        "/api/v1/recommendations",
        headers=psy_headers,
        json={"client_id": client_user["id"], "test_id": test_id},
    )
    assert rec_resp.status_code == 201
    rec_id = rec_resp.json()["id"]
    assert rec_resp.json()["status"] == RecommendationStatus.PENDING.value

    draft_resp = api_client.put(
        "/api/v1/telemetry/answers",
        headers=client_headers,
        json={
            "question_id": q2_id,
            "scale_value": 4,
            "time_spent_sec": 8,
            "answer_changes_count": 1,
        },
    )
    assert draft_resp.status_code == 200

    batch_events_resp = api_client.post(
        "/api/v1/telemetry/events/batch",
        headers=client_headers,
        json={
            "events": [
                {
                    "question_id": q3_id,
                    "t_ms": 100,
                    "event_type": TextInputEventType.INSERT.value,
                    "pos": 0,
                    "value": "С",
                    "count": 0,
                },
                {
                    "question_id": q3_id,
                    "t_ms": 250,
                    "event_type": TextInputEventType.INSERT.value,
                    "pos": 1,
                    "value": "п",
                    "count": 1,
                },
            ]
        },
    )
    assert batch_events_resp.status_code == 201
    assert len(batch_events_resp.json()) == 2

    incomplete_submit = api_client.post(
        f"/api/v1/tests/{test_id}/submit",
        headers=client_headers,
        json={
            "answers": [
                {
                    "question_id": q1_id,
                    "selected_option_ids_json": f"[{high_stress_opt_id}]",
                    "time_spent_sec": 5,
                },
                {"question_id": q2_id, "scale_value": 4, "time_spent_sec": 8},
                {"question_id": q3_id, "text_value": "   ", "time_spent_sec": 3},
            ]
        },
    )
    assert incomplete_submit.status_code == 422
    err_body = incomplete_submit.json()
    assert err_body["missing_question_positions"] == [3]
    assert err_body["missing_question_ids"] == [q3_id]

    recs_before = api_client.get("/api/v1/recommendations", headers=client_headers).json()
    target_rec_before = next(item for item in recs_before if item["id"] == rec_id)
    assert target_rec_before["status"] == RecommendationStatus.PENDING.value

    complete_submit = api_client.post(
        f"/api/v1/tests/{test_id}/submit",
        headers=client_headers,
        json={
            "answers": [
                {
                    "question_id": q1_id,
                    "selected_option_ids_json": f"[{high_stress_opt_id}]",
                    "time_spent_sec": 7,
                },
                {"question_id": q2_id, "scale_value": 4, "time_spent_sec": 10},
                {
                    "question_id": q3_id,
                    "text_value": "Спокойный сон и ровное настроение",
                    "time_spent_sec": 25,
                    "answer_changes_count": 2,
                },
            ]
        },
    )
    assert complete_submit.status_code == 200
    submit_body = complete_submit.json()
    assert submit_body["completed_recommendations_count"] == 1
    assert submit_body["completed_at"] is not None
    assert "total_score" not in submit_body
    assert "interpretation" not in submit_body

    recs_after = api_client.get("/api/v1/recommendations", headers=client_headers).json()
    target_rec_after = next(item for item in recs_after if item["id"] == rec_id)
    assert target_rec_after["status"] == RecommendationStatus.COMPLETED.value

    my_answers_resp = api_client.get(
        f"/api/v1/telemetry/tests/{test_id}/my-answers",
        headers=client_headers,
    )
    assert my_answers_resp.status_code == 200
    my_answers_body = my_answers_resp.json()
    assert "total_score" not in my_answers_body
    assert "interpretation" not in my_answers_body
    assert len(my_answers_body["answers"]) == 3
    assert my_answers_body["answers"][0]["selected_option_texts"] == ["Сложно сосредоточиться"]
    assert "score_earned" not in my_answers_body["answers"][0]

    client_report_forbidden = api_client.get(
        f"/api/v1/telemetry/tests/{test_id}/clients/{client_user['id']}/report",
        headers=client_headers,
    )
    assert client_report_forbidden.status_code == 403

    locked_draft = api_client.put(
        "/api/v1/telemetry/answers",
        headers=client_headers,
        json={"question_id": q2_id, "scale_value": 1, "time_spent_sec": 11},
    )
    assert locked_draft.status_code == 400

    psy_report_resp = api_client.get(
        f"/api/v1/telemetry/tests/{test_id}/clients/{client_user['id']}/report",
        headers=psy_headers,
    )
    assert psy_report_resp.status_code == 200
    report_body = psy_report_resp.json()
    assert report_body["total_score"] == 10
    assert report_body["interpretation"]["title"] == "Повышенный уровень нагрузки"
    assert len(report_body["questions"]) == 3
    assert report_body["questions"][0]["score_earned"] == 6
    assert report_body["questions"][1]["score_earned"] == 4
    assert report_body["questions"][2]["score_earned"] == 0

    psy_answers = api_client.get(
        f"/api/v1/telemetry/tests/{test_id}/clients/{client_user['id']}/answers",
        headers=psy_headers,
    )
    assert psy_answers.status_code == 200
    assert len(psy_answers.json()["answers"]) == 3

    psy_events = api_client.get(
        f"/api/v1/telemetry/questions/{q3_id}/clients/{client_user['id']}/events",
        headers=psy_headers,
    )
    assert psy_events.status_code == 200
    assert len(psy_events.json()) == 2

    other_psy_report = api_client.get(
        f"/api/v1/telemetry/tests/{test_id}/clients/{client_user['id']}/report",
        headers=other_psy_headers,
    )
    assert other_psy_report.status_code == 403


def test_list_and_search_tests_api(api_client: TestClient) -> None:
    _, psy1_headers = _register_and_login(
        api_client,
        email="filter.psy1@example.com",
        password="password123",
        full_name="Психолог Фильтр 1",
        role=UserRole.PSYCHOLOGIST,
    )
    psy2, psy2_headers = _register_and_login(
        api_client,
        email="filter.psy2@example.com",
        password="password123",
        full_name="Психолог Фильтр 2",
        role=UserRole.PSYCHOLOGIST,
    )
    ref2_resp = api_client.post("/api/v1/links/referral", headers=psy2_headers)
    assert ref2_resp.status_code == 201
    token2 = ref2_resp.json()["referral_token"]

    client_user, client_headers = _register_and_login(
        api_client,
        email="filter.client@example.com",
        password="password123",
        full_name="Клиент Фильтр",
        role=UserRole.CLIENT,
        invite_token=token2,
    )

    r1 = api_client.post(
        "/api/v1/tests",
        headers=psy1_headers,
        json={"title": "Диагностика стресса", "description": None},
    )
    r2 = api_client.post(
        "/api/v1/tests",
        headers=psy2_headers,
        json={"title": "Диагностика сна", "description": None},
    )
    r3 = api_client.post(
        "/api/v1/tests",
        headers=psy2_headers,
        json={"title": "Опросник самооценки", "description": None},
    )
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r3.status_code == 201

    assert api_client.get("/api/v1/tests", headers=client_headers).json() == []
    assert api_client.get(f"/api/v1/tests/{r2.json()['id']}", headers=client_headers).status_code == 403

    empty_q_resp = api_client.get("/api/v1/tests", headers=psy1_headers, params={"q": ""})
    assert empty_q_resp.status_code == 200
    assert len(empty_q_resp.json()) == 3

    rec = api_client.post(
        "/api/v1/recommendations",
        headers=psy2_headers,
        json={"client_id": client_user["id"], "test_id": r2.json()["id"]},
    )
    assert rec.status_code == 201
    assert [item["title"] for item in api_client.get("/api/v1/tests", headers=client_headers).json()] == [
        "Диагностика сна"
    ]

    search_resp = api_client.get(
        "/api/v1/tests",
        headers=psy1_headers,
        params={"q": "диагностика"},
    )
    assert search_resp.status_code == 200
    assert {item["title"] for item in search_resp.json()} == {
        "Диагностика стресса",
        "Диагностика сна",
    }

    combined_resp = api_client.get(
        "/api/v1/tests",
        headers=psy1_headers,
        params={"q": "диагностика", "author_id": psy2["id"]},
    )
    assert combined_resp.status_code == 200
    assert [item["title"] for item in combined_resp.json()] == ["Диагностика сна"]

    empty_search_resp = api_client.get(
        "/api/v1/tests",
        headers=psy1_headers,
        params={"q": "несуществующий_заголовок_xyz"},
    )
    assert empty_search_resp.status_code == 200
    assert empty_search_resp.json() == []