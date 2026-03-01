from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from typing import List, Optional

from . import models, schemas, database, auth
from .config import settings

# Инициализация БД
models.Base.metadata.create_all(bind=database.engine)


class LimitRequestSizeMiddleware(BaseHTTPMiddleware):
    """Простое ограничение размера запроса по заголовку Content-Length."""

    def __init__(self, app: FastAPI, max_request_size: int = 1 * 1024 * 1024):
        super().__init__(app)
        self.max_request_size = max_request_size

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                size = int(content_length)
            except ValueError:
                size = 0
            if size > self.max_request_size:
                raise HTTPException(status_code=413, detail="Request too large")
        return await call_next(request)


app = FastAPI(title="Music Band API")

# CORS для фронтенда (произвольные origin'ы для разработки, сузьте в проде)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ограничиваем размер входящих запросов (по Content-Length)
app.add_middleware(LimitRequestSizeMiddleware, max_request_size=1 * 1024 * 1024)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# --- Зависимости ---


def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def get_current_user(
    db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = schemas.TokenData(username=username)
    except JWTError:
        raise credentials_exception

    user = (
        db.query(models.User)
        .filter(models.User.username == token_data.username)
        .first()
    )
    if user is None:
        raise credentials_exception
    return user


# --- Авторизация ---


@app.post("/users/", response_model=schemas.UserOut)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = (
        db.query(models.User).filter(models.User.username == user.username).first()
    )
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    hashed_pass = auth.get_password_hash(user.password)
    new_user = models.User(username=user.username, hashed_password=hashed_pass)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@app.post("/token", response_model=schemas.Token)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
):
    user = (
        db.query(models.User).filter(models.User.username == form_data.username).first()
    )
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    access_token = auth.create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}


# --- Эндпоинты Альбомов ---


@app.get("/albums/", response_model=List[schemas.Album])
def read_albums(db: Session = Depends(get_db)):
    return db.query(models.Album).all()


@app.get("/albums/{album_id}", response_model=schemas.Album)
def read_album(album_id: int, db: Session = Depends(get_db)):
    db_album = db.query(models.Album).filter(models.Album.id == album_id).first()
    if not db_album:
        raise HTTPException(status_code=404, detail="Album not found")
    return db_album


@app.get("/albums/search/title", response_model=List[schemas.Album])
def search_albums_by_title(title: str, db: Session = Depends(get_db)):
    """Поиск альбомов по названию (частичное совпадение)."""
    albums = db.query(models.Album).filter(models.Album.title.contains(title)).all()
    return albums


@app.get("/albums/search/year", response_model=List[schemas.Album])
def search_albums_by_year(year: int, db: Session = Depends(get_db)):
    """Поиск альбомов по году выпуска."""
    albums = db.query(models.Album).filter(models.Album.release_year == year).all()
    return albums


@app.post("/albums/", response_model=schemas.Album)
def create_album(
    album: schemas.AlbumCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    db_album = models.Album(**album.model_dump(), owner_id=current_user.id)
    db.add(db_album)
    db.commit()
    db.refresh(db_album)
    return db_album


@app.put("/albums/{album_id}", response_model=schemas.Album)
def update_album(
    album_id: int,
    album_update: schemas.AlbumCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    db_album = db.query(models.Album).filter(models.Album.id == album_id).first()
    if not db_album:
        raise HTTPException(status_code=404, detail="Album not found")
    if db_album.owner_id != current_user.id:
        raise HTTPException(
            status_code=403, detail="You don't have permission to edit this album"
        )
    for key, value in album_update.model_dump().items():
        setattr(db_album, key, value)
    db.commit()
    db.refresh(db_album)
    return db_album


@app.delete("/albums/{album_id}")
def delete_album(
    album_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Удаление альбома. Только для владельца."""
    db_album = db.query(models.Album).filter(models.Album.id == album_id).first()
    if not db_album:
        raise HTTPException(status_code=404, detail="Album not found")

    if db_album.owner_id != current_user.id:
        raise HTTPException(
            status_code=403, detail="You don't have permission to delete this album"
        )

    db.delete(db_album)
    db.commit()
    return {"message": f"Album {db_album.title} deleted successfully"}


# --- Эндпоинты Песен ---


@app.get("/songs/", response_model=List[schemas.Song])
def read_songs(db: Session = Depends(get_db)):
    return db.query(models.Song).all()


@app.get("/albums/{album_id}/songs/", response_model=List[schemas.Song])
def read_songs_by_album(album_id: int, db: Session = Depends(get_db)):
    """Получение списка песен по конкретному альбому."""
    return db.query(models.Song).filter(models.Song.album_id == album_id).all()


@app.get("/songs/{song_id}", response_model=schemas.Song)
def read_song_by_id(song_id: int, db: Session = Depends(get_db)):
    """Получение песни по ID."""
    song = db.query(models.Song).filter(models.Song.id == song_id).first()
    if not song:
        raise HTTPException(status_code=404, detail="Song not found")
    return song


@app.get("/songs/search/title", response_model=List[schemas.Song])
def search_songs_by_title(title: str, db: Session = Depends(get_db)):
    """Получение списка песен по названию."""
    songs = db.query(models.Song).filter(models.Song.title.contains(title)).all()
    return songs


@app.post("/albums/{album_id}/songs/", response_model=schemas.Song)
def create_song(
    album_id: int,
    song: schemas.SongCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    db_album = db.query(models.Album).filter(models.Album.id == album_id).first()
    if not db_album or db_album.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden")
    # Преобразуем данные в JSON‑совместимый формат (HttpUrl -> str и т.д.)
    song_data = song.model_dump(mode="json")
    db_song = models.Song(**song_data, album_id=album_id)
    db.add(db_song)
    db.commit()
    db.refresh(db_song)
    return db_song


@app.patch("/songs/update", response_model=schemas.Song)
def update_song_flexible(
    song_update: schemas.SongCreate,
    song_id: Optional[int] = None,
    title: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Изменение песни по ID или названию."""
    query = db.query(models.Song)
    if song_id:
        db_song = query.filter(models.Song.id == song_id).first()
    elif title:
        db_song = query.filter(models.Song.title == title).first()
    else:
        raise HTTPException(status_code=400, detail="Provide song_id or title")

    if not db_song:
        raise HTTPException(status_code=404, detail="Song not found")

    # Проверка прав через владельца альбома
    if db_song.owner_album.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your song")

    # Используем JSON‑дамп, чтобы youtube_url был обычной строкой для SQLite
    for key, value in song_update.model_dump(mode="json").items():
        setattr(db_song, key, value)

    db.commit()
    db.refresh(db_song)
    return db_song


@app.delete("/songs/{song_id}")
def delete_song(
    song_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)
):
    db_song = db.query(models.Song).filter(models.Song.id == song_id).first()
    if not db_song or db_song.owner_album.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden")
    db.delete(db_song)
    db.commit()
    return {"message": "Deleted"}
