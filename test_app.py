import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app
from sales import report


class DeskTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.enterContext(
            patch.dict(os.environ, MEMORY_FILE=directory.name + "/test.db")
        )

    def ask(self, q, session="a"):
        return (
            TestClient(app).post("/ask", json=dict(session=session, question=q)).json()
        )

    def test_retrieval(self):
        for q, key in [
            ("delivery", "shipping"),
            ("returns", "returns"),
            ("refund", "refunds"),
            ("damaged", "damage"),
            ("exchange", "exchange"),
        ]:
            self.assertEqual(self.ask(q)["sources"], [key + ".md"])

    def test_follow_up(self):
        response = self.ask("returns and revenue east")
        self.assertIn("30 days", response["answer"])
        self.assertIn("200.00", response["answer"])
        self.assertIn("310.00", self.ask("and west?")["answer"])
        self.assertEqual(self.ask("west", "other")["sources"], [])

    def test_bound_values(self):
        self.assertEqual(report("orders", "east' OR 1=1")["rows"], {})
        with self.assertRaises(KeyError):
            report("delete", "")

    def test_unknown(self):
        self.assertFalse(self.ask("weather")["sources"])

    @patch.dict(os.environ, GATEWAY_URL="http://localhost")
    @patch("generation.generate", return_value="Everything costs 2.")
    def test_reject_invented_answer(self, generate):
        self.assertIn("200.00", self.ask("east revenue")["answer"])
        generate.assert_called_once()
