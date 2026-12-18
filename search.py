import os
import re
from functools import lru_cache
from pathlib import Path

from rank_bm25 import BM25Okapi

POLICIES = {
    p.name: p.read_text().strip() for p in sorted(Path("policies").glob("*.md"))
}


def tokens(text):
    return re.findall("[a-z]+", text.lower())


index = BM25Okapi([tokens(t) for t in POLICIES.values()])


@lru_cache
def models():
    from qdrant_client import QdrantClient, models
    from sentence_transformers import CrossEncoder, SentenceTransformer

    encoder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    ranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    db = QdrantClient(url=os.environ["QDRANT_URL"])
    if not db.collection_exists("policies"):
        db.create_collection(
            "policies",
            vectors_config=models.VectorParams(
                size=384, distance=models.Distance.COSINE
            ),
        )
    db.upsert(
        "policies",
        points=[
            models.PointStruct(id=i, vector=v.tolist())
            for i, v in enumerate(encoder.encode(list(POLICIES.values())))
        ],
    )
    return encoder, ranker, db


def search(question):
    words = [
        w
        for w in tokens(question)
        if w not in "i can the a with and in for to what how are is do".split()
    ]
    words.extend(
        {
            "returns": "return",
            "refund": "refunds",
            "delivery": "shipping",
            "exchange": "exchanges",
            "damage": "damaged",
        }.get(w, "")
        for w in words.copy()
    )
    scores = index.get_scores(words)
    ids = sorted(range(len(scores)), key=lambda i: -scores[i])
    if os.getenv("QDRANT_URL"):
        encoder, ranker, db = models()
        dense = [
            p.id
            for p in db.query_points(
                "policies", query=encoder.encode(question).tolist(), limit=len(ids)
            ).points
        ]
        # Reciprocal ranks keep the two score scales independent.
        candidates = sorted(
            ids,
            key=lambda i: 1 / (60 + ids.index(i)) + 1 / (60 + dense.index(i)),
            reverse=True,
        )[:3]
        relevance = ranker.predict(
            [(question, list(POLICIES.values())[i]) for i in candidates]
        )
        if max(relevance) < 0:
            return None
        return list(POLICIES)[candidates[relevance.argmax()]]
    if scores[ids[0]] > 0:
        return list(POLICIES)[ids[0]]
