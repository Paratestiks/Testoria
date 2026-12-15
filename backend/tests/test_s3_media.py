from collections.abc import Generator
from io import BytesIO
from typing import Annotated, Any

from fastapi import Depends
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.deps import get_current_user, get_media_storage
from app.core.config import Settings
from app.core.enums import QuestionType, UserRole
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
import app.models
from app.models import QuestionBase, TestBase, UserBase
from app.services.media_storage import S3MediaStorage

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xf6\x178U"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)
JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


class FakeS3:
    def __init__(self) -> None:
        self.store: dict[tuple[str, str], bytes] = {}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.store[(Bucket, Key)] = Body

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        return {"Body": BytesIO(self.store[(Bucket, Key)])}

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.store.pop((Bucket, Key), None)


def test_question_image_and_avatar_api_with_s3(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_s3 = FakeS3()
    monkeypatch.setattr("app.services.media_storage.boto3.client", lambda *args, **kwargs: fake_s3)

    test_settings = Settings(
        database_url="postgresql+psycopg://postgres:postgres@localhost:5432/testoria",
        jwt_secret_key="test-secret-key-at-least-32-characters-long",
        max_image_size_bytes=1024 * 1024,
        s3_endpoint_url="http://localhost:8333",
        s3_region="us-east-1",
        s3_bucket="testoria-media",
        s3_access_key_id="seaweedadmin",
        s3_secret_access_key="seaweedsecret123",
        s3_key_prefix="media",
    )
    storage = S3MediaStorage(test_settings)

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with session_factory() as db:
        psy = UserBase(
            email="s3.api.psy@example.com",
            password_hash="hashed",
            full_name="Психолог API",
            role=UserRole.PSYCHOLOGIST,
            referral_token="ref-s3-api",
        )
        db.add(psy)
        db.flush()
        test_obj = TestBase(author_id=psy.id, title="Тест", description=None)
        db.add(test_obj)
        db.flush()
        question = QuestionBase(
            test_id=test_obj.id,
            question_type=QuestionType.FREE_TEXT,
            prompt="Вопрос",
            position=1,
        )
        db.add(question)
        db.commit()
        psy_id = psy.id
        question_id = question.id

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        with session_factory() as session:
            yield session

    def override_current_user(db: Annotated[Session, Depends(get_db)]) -> UserBase:
        user = db.get(UserBase, psy_id)
        assert user is not None
        return user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_media_storage] = lambda: storage
    app.dependency_overrides[get_current_user] = override_current_user

    with TestClient(app) as client:
        put_q = client.put(
            f"/api/v1/tests/questions/{question_id}/image",
            files={"file": ("q.png", PNG_BYTES, "image/png")},
        )
        assert put_q.status_code == 200
        q_key = put_q.json()["image_key"]
        assert q_key is not None

        get_q = client.get(f"/api/v1/tests/questions/{question_id}/image")
        assert get_q.status_code == 200
        assert get_q.content == PNG_BYTES

        del_q = client.delete(f"/api/v1/tests/questions/{question_id}/image")
        assert del_q.status_code == 200
        assert del_q.json()["image_key"] is None
        assert ("testoria-media", q_key) not in fake_s3.store

        put_av = client.put(
            "/api/v1/users/me/avatar",
            files={"file": ("av.jpg", JPEG_BYTES, "image/jpeg")},
        )
        assert put_av.status_code == 200
        av_key = put_av.json()["avatar_key"]
        assert av_key is not None

        get_av = client.get(f"/api/v1/users/{psy_id}/avatar")
        assert get_av.status_code == 200
        assert get_av.content == JPEG_BYTES

        del_av = client.delete("/api/v1/users/me/avatar")
        assert del_av.status_code == 200
        assert del_av.json()["avatar_key"] is None
        assert ("testoria-media", av_key) not in fake_s3.store

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)