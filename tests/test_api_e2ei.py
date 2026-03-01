import pytest
import allure
from app import schemas  # Импортируем ваши схемы


@allure.epic("Music Band API: Total Security & Logic Suite")
class TestMusicAPI:

    @allure.feature("Auth & Users")
    @allure.story("User Registration and Login")
    def test_user_lifecycle(self, client):
        # 1. Регистрация
        reg_payload = {"username": "newuser", "password": "secretpassword"}
        res_reg = client.post("/users/", json=reg_payload)
        assert res_reg.status_code == 200
        assert res_reg.json()["username"] == "newuser"

        # 2. Логин (получение токена)
        login_data = {"username": "newuser", "password": "secretpassword"}
        res_log = client.post("/token", data=login_data)  # OAuth2 использует form-data
        assert res_log.status_code == 200
        assert "access_token" in res_log.json()

    @allure.feature("Albums")
    @allure.story("Search by Year and Title")
    def test_album_searching(self, api_request, auth_headers):
        # Создаем альбом для поиска
        api_request("POST", "/albums/", json={"title": "SearchMe", "release_year": 1995}, headers=auth_headers)

        # Поиск по году
        res_year = api_request("GET", "/albums/search/year?year=1995")
        assert len(res_year.json()) >= 1
        assert res_year.json()[0]["title"] == "SearchMe"

        # Поиск по названию
        res_title = api_request("GET", "/albums/search/title?title=Search")
        assert len(res_title.json()) >= 1

    @allure.feature("Security")
    @allure.story("Forbidden: Ownership validation")
    def test_ownership_protection(self, api_request, db_session, auth_headers):
        """
        Проверяет, что пользователь не может изменить чужой альбом.
        auth_headers содержит токен 'testuser' (из conftest.py)
        """
        from app.models import User, Album

        # 1. Создаем 'Жертву' вручную в БД
        victim = User(username="victim", hashed_password="hashed_stuff")
        db_session.add(victim)
        db_session.commit()

        # 2. Создаем альбом, принадлежащий Жертве
        v_album = Album(title="Victim's Secret", release_year=2010, owner_id=victim.id)
        db_session.add(v_album)
        db_session.commit()

        # 3. 'testuser' пытается изменить альбом 'victim'
        # Используем текущий год вместо будущего, чтобы пройти валидацию
        from datetime import datetime
        current_year = datetime.now().year
        payload = {"title": "Hacked Title", "release_year": current_year}
        response = api_request("PUT", f"/albums/{v_album.id}", json=payload, headers=auth_headers)

        # ОЖИДАЕМ 403 FORBIDDEN
        assert response.status_code == 403
        assert response.json()["detail"] == "You don't have permission to edit this album"

    @allure.feature("Integrity")
    @allure.story("Cascade Delete: Album -> Songs")
    def test_cascade_delete_logic(self, api_request, auth_headers):
        # 1. Создаем альбом
        alb_res = api_request("POST", "/albums/", json={"title": "To Be Deleted", "release_year": 2024},
                              headers=auth_headers)
        a_id = alb_res.json()["id"]

        # 2. Добавляем песню в этот альбом
        api_request("POST", f"/albums/{a_id}/songs/", json={"title": "Ghost Song"}, headers=auth_headers)

        # 3. Удаляем альбом
        api_request("DELETE", f"/albums/{a_id}", headers=auth_headers)

        # 4. Проверяем, что песни больше нет в общем списке
        songs_res = api_request("GET", "/songs/")
        all_titles = [s["title"] for s in songs_res.json()]
        assert "Ghost Song" not in all_titles

    @allure.feature("Songs")
    @allure.story("Flexible Song Update (ID or Title)")
    def test_flexible_song_update(self, api_request, auth_headers):
        # 1. Создаем альбом и песню
        alb = api_request("POST", "/albums/", json={"title": "Flex Album", "release_year": 2024}, headers=auth_headers)
        a_id = alb.json()["id"]
        api_request("POST", f"/albums/{a_id}/songs/", json={"title": "OldTitle"}, headers=auth_headers)

        # 2. Обновляем по названию
        update_payload = {"title": "NewTitle", "youtube_url": "https://youtube.com/updated"}
        res = api_request("PATCH", "/songs/update?title=OldTitle", json=update_payload, headers=auth_headers)

        assert res.status_code == 200
        assert res.json()["title"] == "NewTitle"

    @allure.feature("Albums")
    @allure.story("Positive: Create and Update")
    @pytest.mark.parametrize("album_payload", [
        {"title": "5-STAR", "release_year": 2023},
        {"title": "Rock-Star", "release_year": 2023},
        {"title": "ATE", "release_year": 2024}
    ])
    def test_create_albums_parameterized(self, api_request, album_payload, auth_headers):
        response = api_request("POST", "/albums/", json=album_payload, headers=auth_headers)
        assert response.status_code == 200

        # ВАЛИДАЦИЯ СХЕМЫ
        data = response.json()
        validated_album = schemas.Album.model_validate(data)

        assert validated_album.title == album_payload["title"]
        assert validated_album.id is not None  # Проверяем наличие ID

    @allure.feature("Albums")
    @allure.story("CRUD Operations")
    def test_album_full_crud(self, api_request, auth_headers):
        # 1. CREATE
        payload = {"title": "Original", "release_year": 2000}
        res = api_request("POST", "/albums/", json=payload, headers=auth_headers)
        album_id = res.json()["id"]

        # 2. UPDATE
        update_payload = {"title": "Updated", "release_year": 2021}
        api_request("PUT", f"/albums/{album_id}", json=update_payload, headers=auth_headers)

        # 3. GET & VERIFY SCHEMA
        get_res = api_request("GET", f"/albums/{album_id}")
        assert get_res.status_code == 200

        # Проверяем, что вернулся именно альбом нужной структуры
        album = schemas.Album.model_validate(get_res.json())
        assert album.title == "Updated"
        assert album.id == album_id

        # 4. DELETE
        api_request("DELETE", f"/albums/{album_id}", headers=auth_headers)

    @allure.feature("Songs")
    @allure.story("Integration: Songs with Albums")
    def test_song_creation_integrity(self, api_request, auth_headers):
        # Создаем альбом
        album_res = api_request("POST", "/albums/", json={"title": "Song Album", "release_year": 2024},
                                headers=auth_headers)
        a_id = album_res.json()["id"]

        # Создаем песню
        song_data = {"title": "LALALALA", "youtube_url": "https://youtube.com/watch?v=dtArpEbc-mI"}
        song_res = api_request("POST", f"/albums/{a_id}/songs/", json=song_data, headers=auth_headers)

        assert song_res.status_code == 200

        # ВАЛИДАЦИЯ СХЕМЫ ПЕСНИ
        song = schemas.Song.model_validate(song_res.json())
        assert song.album_id == a_id
        assert str(song.youtube_url) == song_data["youtube_url"]


    @allure.feature("Infrastructure")
    @allure.story("Check Response Headers")
    def test_response_headers(self, api_request):
        response = api_request("GET", "/albums/")

        # Проверяем, что API всегда говорит, что возвращает JSON
        assert "application/json" in response.headers["content-type"]


    @allure.feature("Security")
    @allure.story("Forbidden: Update someone else's album")
    def test_update_foreign_album(self, api_request, db_session, auth_headers):
        # 1. Создаем пользователя "Злоумышленник" (автоматически через auth_headers)
        # 2. Создаем в БД "Жертву" и её альбом вручную через db_session
        from app.models import User, Album
        victim = User(username="victim", hashed_password="...")
        db_session.add(victim)
        db_session.commit()

        foreign_album = Album(title="Victim Album", release_year=2020, owner_id=victim.id)
        db_session.add(foreign_album)
        db_session.commit()

        # 3. Пытаемся обновить чужой альбом, используя токен "Злоумышленника"
        # Используем текущий год вместо будущего, чтобы пройти валидацию
        from datetime import datetime
        current_year = datetime.now().year
        payload = {"title": "Hacked", "release_year": current_year}
        response = api_request(
            "PUT",
            f"/albums/{foreign_album.id}",
            json=payload,
            headers=auth_headers  # Токен testuser
        )

        # 4. ОЖИДАЕМ 403 FORBIDDEN
        assert response.status_code == 403
        assert response.json()["detail"] == "You don't have permission to edit this album"