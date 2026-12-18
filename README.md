# Retail Desk

A store manager asks, “What was east revenue, and how long do customers have for returns?” Retail Desk looks up the policy and runs a sales report. The reply includes the policy filename, the query and the numbers behind the answer.

## Explore 99,441 Brazilian orders

Which category led sales? In [Olist's public dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), health and beauty accounted for R$1,233,131.72 of the R$13,221,498.11 in delivered item sales. The import checks both the monthly and category breakdowns against an independent sum of the raw item prices.

```mermaid
flowchart LR
  API[FastAPI] -->|Olist question| Reports[Five SQL reports]
  ZIP[Olist CSV files] --> Import[Validate and join] --> SQLite[(SQLite)]
  Reports --> SQLite
  API -->|Store demo| Graph[LangGraph]
  Graph --> Search[Policy retrieval]
  Graph --> MCP[Sales tool]
  Search --> Evidence[Answer and sources]
  MCP --> Evidence
  SQLite --> Evidence
```

After installing the dependencies below, run the following commands from the repository root.

```sh
python olist.py
python check_reports.py
uvicorn app:app --port 8080
```

```sh
curl localhost:8080/ask -H 'Content-Type: application/json' -d '{"session":"demo","question":"Olist sales by category"}'
```

Include the word **Olist** to use the imported data. Try “Olist monthly sales”, “Olist late deliveries”, “Olist review score” or “Olist order status”. The API returns the full report, its SQL and the archive checksum. Ask for one report at a time. Extra filters such as dates and states are ignored.

The importer reads six CSVs, keeps only reporting fields and stores prices as integer cents. Sales exclude freight and orders without delivered status. Months refer to purchase dates. Late means delivered after the estimated calendar date. São Paulo had the most late deliveries by count (1,820). Review scores average over reviews, including repeat reviews of an order.

The [import results](olist-results.json) record source counts and checks. If Kaggle asks you to sign in, download the original ZIP and run `python olist.py /path/to/archive.zip`. The checksum protects against silently changing the benchmark. Data credit goes to Olist under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The public repository contains aggregate results. The 15 store policies below are fictional and separate from Olist.

## Try the small store demo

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

The local run passed all 18 checks in evaluate.py. Each checks a source and part of the answer. The unit tests also check session isolation, SQL parameters and invented answers. Run `USE_MCP=1 python -m unittest` to exercise the tool server. The full Compose setup still needs an integration run.

This demo has no login. Session names are supplied by the caller. Use sample data only. A real installation needs authenticated sessions, document permissions and a separate read-only database role. The planner can misunderstand unsupported filters, such as a city or date range.

## How well does search handle paraphrases?

The 18 functional checks use straightforward wording. A separate experiment asks one indirect question for each policy and checks the first source returned. For example, “Can I stack two coupons?” should find discounts.md.

| Search method | Correct policy out of 15 |
| --- | ---: |
| BM25 with simple synonyms | 6 |
| Original hybrid search | 3 |
| Revised hybrid search | 9 |

The [original run](retrieval-before.json) let documents with no matching keywords gain points from their filename order. It also rejected many candidates based on a raw reranker score. The [revised run](retrieval-results.json) indexes titles, only rewards positive lexical matches, reranks eight candidates and uses a cosine similarity floor for answers without keyword matches. Six questions still failed, including one that confused a refund with a return.

These questions guided the changes. Treat them as development checks. For a fresh test, collect independently written questions and include cases where no policy applies.

Run `pip install -r hybrid-requirements.txt` and `python retrieval_eval.py`. This uses in-memory Qdrant with the same embedding model and cross-encoder as the service. Set EMBED_MODEL and RANK_MODEL to local model directories for offline runs. The full Docker stack still needs a separate integration test.
