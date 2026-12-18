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


PASSAGES = [
    f"{Path(name).stem.title()} policy. {body}" for name, body in POLICIES.items()
]
index = BM25Okapi([tokens(t) for t in PASSAGES])


@lru_cache
def models():
    from qdrant_client import QdrantClient, models
    from sentence_transformers import CrossEncoder, SentenceTransformer

    encoder = SentenceTransformer(
        os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    )
    ranker = CrossEncoder(
        os.getenv("RANK_MODEL", "cross-encoder/ms-marco-MiniLM-L6-v2")
    )
    url = os.environ["QDRANT_URL"]
    db = QdrantClient(":memory:") if url == ":memory:" else QdrantClient(url=url)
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
            for i, v in enumerate(encoder.encode(PASSAGES))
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
        matches = db.query_points(
            "policies", query=encoder.encode(question).tolist(), limit=len(ids)
        ).points
        dense = {
            p.id: (rank, p.score)
            for rank, p in enumerate(matches)
            if 0 <= p.id < len(ids)
        }

        # A zero BM25 score gives no evidence. Ties there used to favor filenames.
        def fusion(i):
            semantic = 1 / (60 + dense[i][0]) if i in dense else 0
            lexical = 1 / (60 + ids.index(i)) if scores[i] > 0 else 0
            return semantic + lexical

        candidates = sorted(ids, key=fusion, reverse=True)[:8]
        relevance = ranker.predict([(question, PASSAGES[i]) for i in candidates])
        best = candidates[relevance.argmax()]
        if scores[best] <= 0 and dense.get(best, (0, 0))[1] < 0.20:
            return None
        return list(POLICIES)[best]
    if scores[ids[0]] > 0:
        return list(POLICIES)[ids[0]]
