from locust import HttpUser, task, between
import re
import time

class DjangoTester(HttpUser):
    # Пауза между выполнением полного цикла (если он вернется на главную)
    wait_time = between(2, 5)

    def on_start(self):
        response = self.client.get("/login/", name="1. Страница авторизации")
        match = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', response.text)
        
        if match:
            csrf_token = match.group(1)
            response = self.client.post("/login/", data={
                "username": "Admin",
                "password": "password123",
                "csrfmiddlewaretoken": csrf_token
            }, headers={"Referer": "/login/"}, name="2. Вход")
            
            if response.status_code != 302:
                print(f"Ошибка логина! Код ответа: {response.status_code}")

    @task
    def user_scenario(self):
        self.client.get("/", name="3. Главная страница")
        time.sleep(2)
    
        self.client.get("/children/", name="4. Вкладка Дети")
        time.sleep(3) 
        
        self.client.get("/attendance/", name="5. Вкладка Посещаемость")
        time.sleep(4) 
        
        self.client.get("/dashboard/", name="6. Вкладка Дашборд")
        time.sleep(3) 