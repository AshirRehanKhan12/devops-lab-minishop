import random

from locust import HttpUser, between, task


class ShopUser(HttpUser):
    wait_time = between(0.2, 1.0)

    @task(3)
    def browse_products(self):
        self.client.get("/api/products", name="/api/products")

    @task(1)
    def place_order(self):
        product_id = random.choice((1, 2, 3))
        with self.client.post(
            "/api/orders",
            json={"product_id": product_id, "quantity": 1},
            name="/api/orders",
            catch_response=True,
        ) as response:
            if response.status_code != 201:
                response.failure(
                    f"Order failed with HTTP {response.status_code}: {response.text}"
                )
