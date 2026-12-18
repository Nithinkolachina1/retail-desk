# Retail Desk

A store manager asks, “What was east revenue, and how long do customers have for returns?” Retail Desk looks up the policy and runs a sales report. The reply includes the policy filename, the query and the numbers behind the answer.

## Try it locally

Use Python 3.12 and run these commands from this folder.

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest
python evaluate.py
uvicorn app:app --port 8080
```

In another terminal, try these two requests.

```sh
curl localhost:8080/ask -H 'Content-Type: application/json' -d '{"session":"demo","question":"East revenue and returns"}'
curl localhost:8080/ask -H 'Content-Type: application/json' -d '{"session":"demo","question":"And west?"}'
```

Expect a 30-day return window and 200.00 for the east. The second question reuses the last metric and returns 310.00 for the west.

## Follow a request

1. LangGraph calls the planner in app.py. It maps common words to revenue, order count or average order value. Only east and west are supported. A missing region means both regions.
2. search.py uses BM25 to find a short policy in policies/. Each file holds one passage. The local version uses SQLite for sample orders and saves the last metric per session in memory.db.
3. sales.py builds SQL from a fixed set of expressions and binds the region separately. Set USE_MCP=1 to call the same tool over MCP using a local child process.
4. The last step checks that the report contains numbers and attaches the evidence. For optional model assistance, start Inference Gate and set GATEWAY_URL=http://localhost:8000 before starting this API. It can interpret unfamiliar wording and draft an answer. The app accepts only supported report options and checks every line of the draft against the evidence. If the model changes a fact, the original lines go back to the user.

## Run the services

Run `docker compose up --build` for PostgreSQL, Redis, Qdrant and MCP on the sample data. The API listens on port 8000. The first search downloads two Hugging Face models. MiniLM embeds each passage. Reciprocal rank fusion combines semantic and keyword results, then a cross-encoder ranks the best three. Restart after editing a policy. Rebuild the image if running in Docker. Use a fresh collection if you remove files.

Redis keeps the last metric for 24 hours. For optional traces, set LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_BASE_URL before starting Compose. Traces can include questions and sales results.

## What the tests cover

The local run passed all eight checks in evaluate.py. Each checks a source and part of the answer. The unit tests also check session isolation, SQL parameters and invented answers. Run `USE_MCP=1 python -m unittest` to exercise the tool server. The full Compose setup still needs an integration run.

This demo has no login. Session names are supplied by the caller. Use sample data only. A real installation needs authenticated sessions, document permissions and a separate read-only database role. The planner can misunderstand unsupported filters, such as a city or date range.
