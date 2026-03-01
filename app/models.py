from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)

    # Каскад: если удаляется User -> удаляются все его Albums
    # cascade="all, delete-orphan" делает очистку автоматической
    albums = relationship("Album", back_populates="owner", cascade="all, delete-orphan")


class Album(Base):
    __tablename__ = "albums"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True, nullable=False)
    release_year = Column(Integer)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))

    # Обратные связи
    owner = relationship("User", back_populates="albums")

    # Каскад: если удаляется Album -> удаляются все входящие в него Songs
    songs = relationship(
        "Song", back_populates="owner_album", cascade="all, delete-orphan"
    )


class Song(Base):
    __tablename__ = "songs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True, nullable=False)
    youtube_url = Column(String, nullable=True)
    album_id = Column(Integer, ForeignKey("albums.id", ondelete="CASCADE"))

    # Обратная связь к альбому
    owner_album = relationship("Album", back_populates="songs")
