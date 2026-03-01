import pytest
import allure
import logging
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app, get_db
from app.models import Base
from app.auth import get_password_hash, create_access_token
from app.models import User

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# Используем StaticPool для сохранения данных в памяти между подключениями
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,  # Гарантирует использование одного соединения
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture
def test_user(db_session):
    """Создает тестового пользователя в БД"""
    user = User(
        username="testuser",
        hashed_password=get_password_hash("testpassword")
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user

@pytest.fixture
def auth_headers(test_user):
    """Генерирует JWT заголовок для тестов"""
    access_token = create_access_token(data={"sub": test_user.username})
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture(scope="function")
def db_session():
    # Создаем таблицы перед каждым тестом
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        # Удаляем таблицы после теста, чтобы не было конфликтов ID и данных
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session):
    # ПЕРЕОПРЕДЕЛЯЕМ зависимость
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    # Используем контекстный менеджер для клиента
    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture
def api_request(client):
    def _make_request(method, url, **kwargs):
        method_upper = method.upper()
        with allure.step(f"{method_upper} {url}"):
            logger.info(f"Sending {method_upper} to {url}")

            # Вызываем метод (get, post, put, delete)
            response = getattr(client, method.lower())(url, **kwargs)

            # Логируем в Allure
            if kwargs.get('json'):
                allure.attach(str(kwargs.get('json')), "Request Body", allure.attachment_type.JSON)

            allure.attach(str(response.status_code), "Response Status", allure.attachment_type.TEXT)
            allure.attach(response.text, "Response Body", allure.attachment_type.JSON)

            return response

    return _make_request