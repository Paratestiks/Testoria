from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.enums import QuestionType, RecommendationStatus, TextInputEventType, UserRole
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
import app.models
from app.services.media_storage import question_image_storage

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xf6\x178U"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)
JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture()
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    media_dir = tmp_path / "question_images"
    monkeypatch.setattr(question_image_storage, "root_dir", media_dir)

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


def test_test_builder_and_question_image_storage(api_client: TestClient) -> None:
    _, psy_headers = _register_and_login(
        api_client,
        email="builder.psy@example.com",
        password="password123",
        full_name="Конструктор Психолог",
        role=UserRole.PSYCHOLOGIST,
    )
    _, client_headers = _register_and_login(
        api_client,
        email="builder.client@example.com",
        password="password123",
        full_name="Клиент",
        role=UserRole.CLIENT,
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

    q_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.SCALE.value,
            "points": 1,
            "prompt": "Уровень напряжения",
            "position": 1,
            "scale_min": 1,
            "scale_max": 10,
        },
    )
    assert q_resp.status_code == 201
    question_id = q_resp.json()["id"]

    bad_upload = api_client.post(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=psy_headers,
        files={"file": ("malware.png", b"not-an-image-bytes", "image/png")},
    )
    assert bad_upload.status_code == 400

    good_upload = api_client.post(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=psy_headers,
        files={"file": ("diagram.png", PNG_BYTES, "image/png")},
    )
    assert good_upload.status_code == 201
    image_url = good_upload.json()["image_url"]
    filename = image_url.rsplit("/", maxsplit=1)[-1]

    media_resp = api_client.get(f"/api/v1/tests/media/{filename}")
    assert media_resp.status_code == 200
    assert media_resp.content == PNG_BYTES

    del_img_resp = api_client.delete(
        f"/api/v1/tests/questions/{question_id}/image",
        headers=psy_headers,
    )
    assert del_img_resp.status_code == 200
    assert del_img_resp.json()["image_url"] is None


def test_end_to_end_journey_notes_submit_guard_and_telemetry(api_client: TestClient) -> None:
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
        json={"title": "Когнитивный опросник", "description": "Проверка внимания"},
    )
    assert test_resp.status_code == 201
    test_id = test_resp.json()["id"]

    q1_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.SCALE.value,
            "points": 1,
            "prompt": "Первый вопрос (шкала)",
            "position": 1,
            "scale_min": 1,
            "scale_max": 5,
        },
    )
    q2_resp = api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=psy_headers,
        json={
            "test_id": test_id,
            "question_type": QuestionType.FREE_TEXT.value,
            "points": 2,
            "prompt": "Второй вопрос (текст)",
            "position": 2,
        },
    )
    assert q1_resp.status_code == 201
    assert q2_resp.status_code == 201
    q1_id = q1_resp.json()["id"]
    q2_id = q2_resp.json()["id"]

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
            "question_id": q1_id,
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
                    "question_id": q2_id,
                    "t_ms": 100,
                    "event_type": TextInputEventType.INSERT.value,
                    "pos": 0,
                    "value": "С",
                    "count": 0,
                },
                {
                    "question_id": q2_id,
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
                {"question_id": q1_id, "scale_value": 4, "time_spent_sec": 8},
                {"question_id": q2_id, "text_value": "   ", "time_spent_sec": 3},
            ]
        },
    )
    assert incomplete_submit.status_code == 422
    err_body = incomplete_submit.json()
    assert err_body["missing_question_positions"] == [2]
    assert err_body["missing_question_ids"] == [q2_id]

    recs_before = api_client.get("/api/v1/recommendations", headers=client_headers).json()
    target_rec_before = next(item for item in recs_before if item["id"] == rec_id)
    assert target_rec_before["status"] == RecommendationStatus.PENDING.value

    complete_submit = api_client.post(
        f"/api/v1/tests/{test_id}/submit",
        headers=client_headers,
        json={
            "answers": [
                {"question_id": q1_id, "scale_value": 4, "time_spent_sec": 10},
                {
                    "question_id": q2_id,
                    "text_value": "Спокойный сон и ровное настроение",
                    "time_spent_sec": 25,
                    "answer_changes_count": 2,
                },
            ]
        },
    )
    assert complete_submit.status_code == 200
    assert complete_submit.json()["completed_recommendations_count"] == 1
    assert complete_submit.json()["completed_at"] is not None

    recs_after = api_client.get("/api/v1/recommendations", headers=client_headers).json()
    target_rec_after = next(item for item in recs_after if item["id"] == rec_id)
    assert target_rec_after["status"] == RecommendationStatus.COMPLETED.value

    locked_draft = api_client.put(
        "/api/v1/telemetry/answers",
        headers=client_headers,
        json={"question_id": q1_id, "scale_value": 1, "time_spent_sec": 11},
    )
    assert locked_draft.status_code == 400

    psy_answers = api_client.get(
        f"/api/v1/telemetry/tests/{test_id}/clients/{client_user['id']}/answers",
        headers=psy_headers,
    )
    assert psy_answers.status_code == 200
    assert len(psy_answers.json()["answers"]) == 2

    psy_events = api_client.get(
        f"/api/v1/telemetry/questions/{q2_id}/clients/{client_user['id']}/events",
        headers=psy_headers,
    )
    assert psy_events.status_code == 200
    assert len(psy_events.json()) == 2

    other_psy_answers = api_client.get(
        f"/api/v1/telemetry/tests/{test_id}/clients/{client_user['id']}/answers",
        headers=other_psy_headers,
    )
    assert other_psy_answers.status_code == 403