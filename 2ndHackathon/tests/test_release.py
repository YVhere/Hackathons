"""End-to-end consistency checks with local models, no network or browser needed."""

import json
import unittest
from html.parser import HTMLParser
from pathlib import Path

from app import create_app
from engine import Library, rank_key
from models import HASHES, MODELS, Models, verified

ROOT = Path(__file__).resolve().parents[1]


class Resources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()
        self.ids = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag in ("script", "link"):
            self.urls.add(attrs.get("src") or attrs.get("href"))


class TestRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = Library(Models())
        cls.client = create_app(cls.library).test_client()
        cls.client.environ_base["HTTP_X_TRAILDESK"] = "1"

    def test_model_checksums(self):
        for name, digest in HASHES.items():
            with self.subTest(name=name):
                self.assertTrue(verified(MODELS / name, digest))

    def test_offline_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        page = Resources()
        page.feed(response.get_data(as_text=True))
        self.assertEqual(len(page.ids), len(set(page.ids)))
        self.assertTrue(page.urls)
        for url in page.urls | {"/static/alpine.svg"}:
            self.assertTrue(url.startswith("/static/"))
            with self.client.get(url) as response:
                self.assertEqual(response.status_code, 200)
                self.assertGreater(len(response.get_data()), 0)

    def test_evaluation_inputs(self):
        metrics = self.client.get("/api/metrics").get_json()
        cases = json.loads((ROOT / "evaluation/cases.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases), metrics["queries"])
        self.assertEqual(len(self.library.parts), metrics["passages"])
        self.assertCountEqual(
            (gold for q, gold, ref in cases), (p["title"] for p in self.library.parts)
        )
        for q, gold, ref in cases:
            with self.subTest(query=q):
                response = self.client.post(
                    "/api/search", json={"query": q, "scope": "all"}
                )
                self.assertEqual(response.status_code, 200)
                answer = response.get_json()
                self.assertTrue(answer["hits"])
                scores = [rank_key(hit) for hit in answer["hits"]]
                self.assertEqual(scores, sorted(scores, reverse=True))
                if answer["summary"]:
                    self.assertIn(answer["summary"], answer["hits"][0]["text"])

    def test_scope_excludes_other_documents(self):
        for item in self.client.get("/api/library").get_json():
            query = {"query": "Can I send back a wet tent?", "scope": item["name"]}
            with self.subTest(name=item["name"]):
                answer = self.client.post("/api/search", json=query).get_json()
                self.assertEqual(
                    {hit["file"] for hit in answer["hits"]}, {item["name"]}
                )

    def test_missing_price_is_not_a_confident_answer(self):
        a = self.library.answer("How much does a new tent cost?")
        self.assertTrue(a["review"] or not a["summary"])

    def test_supplemental_labels(self):
        seen = set()
        lookup = {p["title"]: p["text"].lower() for p in self.library.parts}
        for dataset in ("challenge", "details", "holdout"):
            for q, title, *fact in json.loads(
                (ROOT / "evaluation" / (dataset + ".json")).read_text()
            ):
                self.assertNotIn(q, seen)
                seen.add(q)
                if title:
                    self.assertIn(title, lookup)
                    if fact:
                        self.assertIn(fact[0].lower(), lookup[title])
        self.assertEqual(len(seen), 78)
