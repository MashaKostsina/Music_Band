## Music Band API

REST API для управления музыкальной группой (пользователи, альбомы, песни) на базе **FastAPI + SQLAlchemy + JWT**, с тестами на **pytest + Allure**.

### Установка и запуск (локально)

1. **Клонировать и установить зависимости**:

```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

2. **Создать `.env` (секреты и БД)**:

```bash
copy .env.example .env  # если добавите пример
```

Минимально в `.env`:

```bash
DATABASE_URL=sqlite:///./prod_music.db
SECRET_KEY=super_long_random_secret_here
ALGORITHM=HS256
```

3. **Запуск API**:

```bash
uvicorn app.main:app --reload
```

По умолчанию сервер будет на `http://127.0.0.1:8000`. Документация Swagger: `http://127.0.0.1:8000/docs`.

### Быстрый сценарий использования

1. **Регистрация пользователя**:

```bash
curl -X POST http://127.0.0.1:8000/users/ -H "Content-Type: application/json" -d "{\"username\": \"user1\", \"password\": \"secret123\"}"
```

2. **Логин и получение токена**:

```bash
curl -X POST http://127.0.0.1:8000/token -H "Content-Type: application/x-www-form-urlencoded" -d "username=user1&password=secret123"
```

В ответе будет `access_token`.

3. **Создание альбома (авторизованный запрос)**:

```bash
curl -X POST http://127.0.0.1:8000/albums/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d "{\"title\": \"My Album\", \"release_year\": 2024}"
```

4. **Создание песни в альбоме**:

```bash
curl -X POST http://127.0.0.1:8000/albums/1/songs/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d "{\"title\": \"Track 1\", \"youtube_url\": \"https://youtube.com/watch?v=XXXX\"}"
```

### Тесты

```bash
pytest
```

Результаты Allure (если нужно HTML-отчёт):

```bash
pytest --alluredir=allure-results
allure serve allure-results
```

### Docker

1. **Сборка образа**:

```bash
docker build -t music-band-api .
```

2. **Запуск контейнера** (SQLite-файл во внешнем volume):

```bash
docker run -d --name music-band-api -p 8000:8000 ^
  -e DATABASE_URL=sqlite:///./prod_music.db ^
  -e SECRET_KEY=super_long_random_secret_here ^
  -e ALGORITHM=HS256 ^
  -v %cd%/prod_music.db:/app/prod_music.db ^
  music-band-api
```

После этого API будет доступен на `http://localhost:8000`.

