"""HTTP load test:  locust -f tests/load/locustfile.py --host http://localhost:8000
Note: raise AUTH_RATE_LIMIT in .env while load testing, or all users share one IP and hit 429."""
import secrets

from locust import HttpUser, between, task


class Visitor(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        self.email = f"load-{secrets.token_hex(5)}@example.com"
        pw = "Load-Test-Passw0rd!"
        self.client.post("/auth/register", json={"email": self.email, "password": pw})
        self.client.post("/auth/login", data={"username": self.email, "password": pw})

    @task(5)
    def conversations(self):
        self.client.get("/conversations")

    @task(2)
    def documents(self):
        self.client.get("/documents")

    @task(1)
    def me(self):
        self.client.get("/users/me")

    @task(1)
    def health(self):
        self.client.get("/health")
