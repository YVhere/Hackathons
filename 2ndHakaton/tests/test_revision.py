"""Version 2 acceptance checks. No exact-score requirement on unseen questions."""

import unittest
from unittest.mock import patch

from app import create_app
from compare import check_sets, read
from engine import Library, select_sentences
from models import Models


class Revision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Models()
        cls.lib = Library(cls.model)

    def test_four_original_misses(self):
        titles = {
            "Refund timing",
            "Business invoices",
            "Changing an address",
            "Split shipments",
        }
        for q, t, f in read("holdout"):
            if t in titles:
                with self.subTest(title=t):
                    a = self.lib.answer(q)
                    self.assertEqual(a["hits"][0]["title"], t)
                    self.assertIn(f.casefold(), a["summary"].casefold())
                    self.assertLessEqual(len(a["selected"]), 2)
                    self.assertIn(a["summary"], a["hits"][0]["text"])

    def test_k_consistency(self):
        q = "When is it too late to correct the destination on my shipping order?"
        one = self.lib.search(q, k=1)
        three = self.lib.search(q, k=3)
        self.assertEqual(one, three[:1])
        self.assertGreater(three[0]["rank_score"], three[1]["rank_score"])
        self.assertLess(three[0]["score"], three[1]["score"])
        self.assertTrue(self.lib.answer(q)["review"])

    def test_echo_compares_complete_words(self):
        h = {"text": "Choose a payment method. A refund follows.", "title": "Payments"}
        self.assertTrue(select_sentences(self.model, "Cash or card?", "cash", h)[1])
        self.assertFalse(
            select_sentences(self.model, "Cashier or customer?", "cash", h)[1]
        )
        self.assertFalse(
            select_sentences(self.model, "Can I get a refund?", "refund", h)[1]
        )

    def test_batch_with_no_match(self):
        qs = [
            "What is the WiFi password?",
            "Can I return a wet tent?",
            "When do my loyalty points expire?",
        ]
        with patch.object(
            self.model, "generate_batch", wraps=self.model.generate_batch
        ) as spy:
            results = self.lib.answer_batch(qs, top_k=3)
            self.assertEqual([a["query"] for a in results], qs)
            self.assertEqual([a["context_count"] for a in results], [0, 3, 3])
            self.assertEqual(
                spy.call_args.args[0]["encoder_attention_mask"].shape[0], 2
            )
            for a in results:
                self.assertIn(a["summary"], a["hits"][0]["text"])
        for n in (0, 5):
            with self.assertRaises(ValueError):
                self.lib.answer_batch(["Question"] * n)

    def test_encoder_reserves_all_passages(self):
        ids = self.model.prompt_ids(
            "Where is the store?", ["alpha " * 480, "beta " * 480, "gamma " * 480]
        )
        text = self.model.t5.decode(ids)
        self.assertLessEqual(len(ids), 512)
        for phrase in ["alpha", "beta", "gamma", "Where is the store?"]:
            self.assertIn(phrase, text)

    def test_api_fixed_k(self):
        client = create_app(self.lib).test_client()
        for k in (1, 2, 3, 0, True, "3", 4):
            res = client.post(
                "/api/search",
                json={"query": "Can I return a wet tent?", "top_k": k},
                headers={"X-TrailDesk": "1"},
            )
            if type(k) is int and 1 <= k <= 3:
                self.assertEqual(res.json["context_count"], k)
                self.assertNotIn("draft", res.json)
            else:
                self.assertEqual(res.status_code, 400)

    def test_question_sets(self):
        self.assertEqual(check_sets(self.lib), 162)
        self.assertEqual(len(read("absent")), 12)
