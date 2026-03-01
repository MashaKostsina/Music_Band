import pytest
from datetime import datetime
from app.schemas import AlbumCreate, SongCreate
from pydantic import ValidationError


def test_album_shema_valid():
    data = {"title": "Greatest Hits", "release_year": 2024}
    album = AlbumCreate(**data)
    assert album.title == "Greatest Hits"
    assert album.release_year == 2024

def test_album_shema_invalid_year():
    data = {"title": "Greatest Hits", "release_year": "not-a-year"}
    with pytest.raises(ValidationError):
        AlbumCreate(**data)

def test_album_shema_year_too_old():
    """Проверка валидации: год < 1900 должен быть отклонен."""
    data = {"title": "Old Album", "release_year": 1899}
    with pytest.raises(ValidationError) as exc_info:
        AlbumCreate(**data)
    assert "release_year" in str(exc_info.value)

def test_album_shema_year_too_future():
    """Проверка валидации: год > текущего должен быть отклонен."""
    current_year = datetime.now().year
    data = {"title": "Future Album", "release_year": current_year + 1}
    with pytest.raises(ValidationError) as exc_info:
        AlbumCreate(**data)
    assert "release_year" in str(exc_info.value)

def test_song_shema_youtube_url_valid():
    """Проверка валидации: валидный YouTube URL должен проходить."""
    data = {"title": "Song", "youtube_url": "https://youtube.com/watch?v=test"}
    song = SongCreate(**data)
    assert song.youtube_url is not None

def test_song_shema_youtube_url_invalid_domain():
    """Проверка валидации: не-YouTube URL должен быть отклонен."""
    data = {"title": "Song", "youtube_url": "https://vimeo.com/video/123"}
    with pytest.raises(ValidationError) as exc_info:
        SongCreate(**data)
    assert "youtube_url" in str(exc_info.value) or "YouTube" in str(exc_info.value)

def test_song_shema_youtube_url_none():
    """Проверка: None для youtube_url должен быть допустим."""
    data = {"title": "Song", "youtube_url": None}
    song = SongCreate(**data)
    assert song.youtube_url is None