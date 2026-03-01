from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings


engine = create_engine(settings.DATABASE_URL, connect_args={"check_same_thread": False})

# Инструмент для создания сессий (транзакций) с БД
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Базовый класс, от которого унаследуем таблицы
Base = declarative_base()
