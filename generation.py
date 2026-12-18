import json
import os

import httpx


def generate(prompt):
    response = httpx.post(
        os.environ["GATEWAY_URL"] + "/generate",
        json={"prompt": prompt, "max_tokens": 128},
        timeout=65,
    )
    response.raise_for_status()
    return response.json()["text"].strip()


def interpret(question):
    instruction = "Return only JSON with metric (revenue, orders, average or empty string) and region (east, west or empty string). Use empty metric for unrelated questions. Question: "
    try:
        data = json.loads(generate(instruction + question))
        if data["metric"] in ("revenue", "orders", "average") and data["region"] in (
            "east",
            "west",
            "",
        ):
            return {"metric": data["metric"], "region": data["region"]}
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        pass


def grounded_answer(question, parts):
    evidence = "\n".join(parts)
    if not parts or not os.getenv("GATEWAY_URL"):
        return evidence
    try:
        draft = generate(
            "Answer by copying each relevant evidence line verbatim. Add nothing.\nQuestion: "
            + question
            + "\nEvidence:\n"
            + evidence
            + "\nAnswer:"
        )
        # Every reported fact must still appear, even if the model reorders them.
        if sorted(draft.splitlines()) == sorted(parts):
            return draft
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        pass
    return evidence
