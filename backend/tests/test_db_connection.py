from sqlalchemy import text
from sqlalchemy.exc import OperationalError
import pytest

from app.core.config import settings
from app.db.session import engine, get_db


def test_database_engine_connection() -> None:
    """Проверка подключения SQLAlchemy из настроек."""
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()
            assert result == 1
    except OperationalError as exc:
        pytest.fail(
            f"Не удалось подключиться к БД ({settings.database_url}). "
            f"Проверьте, запущен ли PostgreSQL и верны ли данные в .env.\nОшибка: {exc}"
        )


def test_get_db_session_dependency() -> None:
    """Проверка get_db()"""
    db_gen = get_db()
    session = next(db_gen)

    try:
        result = session.execute(text("SELECT 1")).scalar_one()
        assert result == 1
    finally:
        with pytest.raises(StopIteration):
            next(db_gen)
        assert session.close