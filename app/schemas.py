from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, HttpUrl, ConfigDict, Field, field_validator


# --- Схемы для Пользователя ---
class UserBase(BaseModel):
    username: str


class UserCreate(UserBase):
    username: str
    password: str = Field(
        ..., min_length=6, description="Пароль должен быть не менее 6 символов"
    )


class UserOut(UserBase):
    id: int
    model_config = ConfigDict(
        from_attributes=True
    )  # Позволяет Pydantic читать данные из объектов SQLAlchemy


# --- Схемы для Авторизации ---
class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


# Схема для песни
class SongBase(BaseModel):
    title: str
    youtube_url: Optional[HttpUrl] = None


class SongCreate(SongBase):
    """Схема для создания песни - здесь применяются валидации."""

    @field_validator("youtube_url")
    @classmethod
    def validate_youtube_url(cls, v: Optional[HttpUrl]) -> Optional[HttpUrl]:
        """Разрешаем только ссылки на YouTube-домены (youtube.com / youtu.be)."""
        if v is None:
            return v
        host = (v.host or "").lower()
        if not (host.endswith("youtube.com") or host.endswith("youtu.be")):
            raise ValueError("youtube_url must point to YouTube")
        return v


class Song(SongBase):
    id: int
    album_id: int

    model_config = ConfigDict(from_attributes=True)


class AlbumBase(BaseModel):
    title: str
    release_year: int


class AlbumCreate(AlbumBase):
    """Схема для создания альбома - здесь применяются валидации."""

    @field_validator("release_year")
    @classmethod
    def validate_release_year(cls, v: int) -> int:
        current_year = datetime.now().year
        if v < 1900 or v > current_year:
            raise ValueError(f"release_year must be between 1900 and {current_year}")
        return v


class Album(AlbumBase):
    id: int
    owner_id: int  # Важно! Чтобы фронтенд/тесты знали, чей это альбом
    songs: List[Song] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)
