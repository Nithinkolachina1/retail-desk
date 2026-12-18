"""Compare retrieval methods on one paraphrase per store policy."""

import json
import os
from unittest.mock import patch

from search import search

QUESTIONS = {
    "address": "Can I update where my parcel goes?",
    "cancellation": "Can I cancel before it gets packed?",
    "damage": "The box arrived broken. When should I tell you?",
    "discounts": "Can I stack two coupons?",
    "electronics": "Do I have to send the cables back with my laptop?",
    "exchange": "Can I swap this for a bigger size?",
    "gifts": "How long does a gift card stay valid?",
    "invoices": "Where can I get a copy of my tax invoice?",
    "missing": "Part of the order wasn't in my box.",
    "pickup": "How long will you hold my order at the shop?",
    "refunds": "When will I get my money back?",
    "returns": "How many days do I have to return a purchase?",
    "shipping": "How long until my parcel arrives?",
    "subscriptions": "Can I pause my recurring order?",
    "warranty": "What do I need if my product has a factory defect?",
}


def evaluate(url):
    with patch.dict(os.environ, QDRANT_URL=url):
        predictions = {key: search(q) for key, q in QUESTIONS.items()}
    misses = {k: v for k, v in predictions.items() if v != k + ".md"}
    return {
        "correct": len(predictions) - len(misses),
        "total": len(predictions),
        "misses": misses,
    }


if __name__ == "__main__":
    print(json.dumps({"bm25": evaluate(""), "hybrid": evaluate(":memory:")}, indent=2))
