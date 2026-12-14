import unittest
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from app import create_app
from engine import Library
from models import Models


class TestIsolation(unittest.TestCase):
    def test_16_concurrent_upload_search_remove_cycles(self):
        shared = Library(Models())
        app = create_app(shared)

        def exercise(n):
            name = f"winter{n}.txt"
            client = app.test_client()
            client.environ_base["HTTP_X_TRAILDESK"] = "1"
            blob = f"Snowshoes can be rented for ${n + 10} per day.".encode()
            self.assertEqual(
                client.post(
                    "/api/upload", data={"file": (BytesIO(blob), name)}
                ).status_code,
                201,
            )
            response = client.post(
                "/api/search",
                json={
                    "query": "How much does it cost to rent snowshoes?",
                    "scope": name,
                },
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["summary"], blob.decode())
            self.assertEqual(
                client.post("/api/remove", json={"name": name}).status_code, 200
            )

        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(exercise, range(16)))
        self.assertEqual(len(shared.docs), 6)
        self.assertEqual(len(shared.parts), 24)
        self.assertEqual(shared.index.ntotal, 24)
