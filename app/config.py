from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Значения по умолчанию (для разработки)
    DATABASE_URL: str = "sqlite:///./sql_app.db"
    SECRET_KEY: str = "super_secret_key_change_me"  # Для JWT в будущем
    ALGORITHM: str = "HS256"

    # Автоматически подтянет значения из файла .env, если он есть
    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
