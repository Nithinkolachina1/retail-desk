"""Compare every Olist report with the recorded import checks."""

import json
from decimal import Decimal
from pathlib import Path

from app import Question, ask


def check():
    stats = json.loads(Path("olist-results.json").read_text())
    for name, (label, value) in stats["first_rows"].items():
        result = ask(Question(session="check", question=f"Olist {name}"))
        rows = result["sources"][0]["rows"]
        if next(iter(rows.items())) != (label, value):
            raise ValueError(name)
        if name in ("category", "monthly"):
            if sum(Decimal(str(v)) for v in rows.values()) != Decimal(
                stats["delivered_item_brl"]
            ):
                raise ValueError("Sales total mismatch")
        if name == "status" and sum(rows.values()) != stats["rows"]["orders"]:
            raise ValueError("Order count mismatch")
        print("PASS", name, len(rows), "rows")


if __name__ == "__main__":
    check()
