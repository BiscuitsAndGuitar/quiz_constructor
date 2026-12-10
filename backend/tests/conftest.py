import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from database_safety import is_test_database_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
# Проверяем до импорта приложения: оно создаёт общий engine для всех тестов.
# Пустая переменная окружения тоже имеет приоритет и не включает запасной адрес.
if "TEST_DATABASE_URL" in os.environ:
    test_database_url = os.environ["TEST_DATABASE_URL"]
else:
    test_database_url = dotenv_values(BACKEND_DIR / ".env.test", interpolate=False).get("TEST_DATABASE_URL")

if not test_database_url:
    raise pytest.UsageError(
        "Тесты не запущены: TEST_DATABASE_URL не задан. "
        "Задайте $env:TEST_DATABASE_URL в PowerShell или TEST_DATABASE_URL в backend/.env.test. "
        "Имя отдельной тестовой базы должно оканчиваться на _test. DATABASE_URL не используется."
    )
if not is_test_database_url(test_database_url):
    raise pytest.UsageError(
        "Тесты не запущены: TEST_DATABASE_URL должен указывать на PostgreSQL-базу "
        "с именем, оканчивающимся на _test, без подмены базы через dbname или service. "
        "Это защита рабочей базы. Подключение к данным не выполнялось."
    )

# Приложение и Alembic получают только проверенный тестовый адрес.
# Исходное значение DATABASE_URL (в окружении или .env) не используется.
os.environ["DATABASE_URL"] = test_database_url
# Подпись тестовых токенов не зависит от секрета рабочего приложения.
os.environ["SECRET_KEY"] = "test-only-secret-key-not-for-production-123456"
os.environ["ALGORITHM"] = "HS256"

from app.database import engine, get_db
from app.main import app


def pytest_sessionstart(session):
    # На новой тестовой базе схема и справочники создаются автоматически.
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")


@pytest.fixture
def db_session():
    # commit() внутри сервиса завершает только SAVEPOINT, а не внешнюю транзакцию.
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            try:
                yield session
            finally:
                session.close()
                transaction.rollback()


@pytest.fixture
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True)
def disable_real_ai(monkeypatch):
    from app.config import settings
    import httpx
    monkeypatch.setattr(settings, "AI_ENABLED", False)
    def no_network(*args, **kwargs):
        raise AssertionError("Тесты не должны обращаться к сети")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", no_network)
