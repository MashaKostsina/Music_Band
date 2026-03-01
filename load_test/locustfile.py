from locust import HttpUser, task, between

class MusicBandUser(HttpUser):
    wait_time = between(1, 3)  # Пауза между запросами от 1 до 3 сек

    @task(3)  # Этот таск будет выполняться чаще (вес 3)
    def view_albums(self):
        self.client.get("/albums/")

    @task(1)
    def create_and_delete_album(self):
        # Создаем
        with self.client.post("/albums/", json={"title": "LoadTest", "release_year": 2024}, catch_response=True) as response:
            if response.status_code == 200:
                album_id = response.json()["id"]
                # Сразу удаляем, чтобы не забивать базу
                self.client.delete(f"/albums/{album_id}")
            elif response.status_code == 400:
                response.manual_result() # Игнорируем ошибку дубликата при нагрузке