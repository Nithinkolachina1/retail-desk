import asyncio
import json
import os
import sqlite3
import sys
from typing import TypedDict

from fastapi import FastAPI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

import olist
from generation import grounded_answer, interpret
from sales import report
from search import POLICIES, search, tokens


class Question(BaseModel):
    session: str = Field(min_length=1, max_length=64)
    question: str = Field(min_length=1, max_length=500)


class State(TypedDict, total=False):
    question: str
    session: str
    metric: str
    region: str
    source: str | None
    result: dict
    response: dict


def memory(key, value=None):
    if os.getenv("REDIS_URL"):
        from redis import Redis

        cache = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
        if value:
            cache.setex("metric:" + key, 86400, value)
        return cache.get("metric:" + key)
    db = sqlite3.connect(os.getenv("MEMORY_FILE", "memory.db"))
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS history(session TEXT PRIMARY KEY, metric TEXT)"
            )
            if value:
                db.execute("INSERT OR REPLACE INTO history VALUES (?,?)", (key, value))
            row = db.execute(
                "SELECT metric FROM history WHERE session=?", (key,)
            ).fetchone()
            return row[0] if row else None
    finally:
        db.close()


def plan(state):
    words = set(tokens(state["question"]))
    metric = next(
        (m for m in ("average", "revenue", "sales", "orders") if m in words), ""
    )
    if not metric and os.getenv("GATEWAY_URL"):
        parsed = interpret(state["question"])
        if parsed:
            return parsed
    regions = words & {"east", "west"}
    if regions and not metric:
        metric = memory(state["session"]) or ""
    return {
        "metric": "revenue" if metric == "sales" else metric,
        "region": next(iter(regions)) if len(regions) == 1 else "",
    }


async def remote(metric, region):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async with stdio_client(
        StdioServerParameters(
            command=sys.executable,
            args=["server.py"],
            env={k: os.environ[k] for k in ("DATABASE_URL",) if k in os.environ},
        )
    ) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            result = await client.call_tool(
                "sales_report", {"metric": metric, "region": region}
            )
            if result.isError:
                raise RuntimeError("Sales tool failed")
            return result.structuredContent or json.loads(result.content[0].text)


def query(state):
    args = state["metric"], state["region"]
    return {
        "result": asyncio.run(remote(*args))
        if os.getenv("USE_MCP") == "1"
        else report(*args)
    }


def finish(state):
    parts = []
    sources = []
    if state.get("source"):
        key = state["source"]
        parts.append(POLICIES[key])
        sources.append(key)
    if state.get("result"):
        result = state["result"]
        rows = result["rows"]
        if not rows or any(type(v) not in (int, float) for v in rows.values()):
            raise ValueError("Expected numeric sales data")
        parts.append(
            state["metric"].capitalize()
            + " by region: "
            + ", ".join(f"{k} {v:,.2f}" for k, v in rows.items())
        )
        sources.append({"table": "orders", **result})
        memory(state["session"], state["metric"])
    return {
        "response": {
            "answer": grounded_answer(state["question"], parts)
            or "I couldn't find a matching policy or report.",
            "sources": sources,
        }
    }


graph = StateGraph(State)
graph.add_node("plan", plan)
graph.add_node("lookup", lambda state: {"source": search(state["question"])})
graph.add_node("query", query)
graph.add_node("finish", finish)
graph.add_edge(START, "plan")
graph.add_edge("plan", "lookup")
graph.add_conditional_edges("lookup", lambda s: "query" if s["metric"] else "finish")
graph.add_edge("query", "finish")
graph.add_edge("finish", END)
agent = graph.compile()
app = FastAPI()


@app.post("/ask")
def ask(request: Question):
    if "olist" in tokens(request.question):
        return olist.answer(request.question)
    callbacks = []
    if os.getenv("LANGFUSE_PUBLIC_KEY"):
        from langfuse.langchain import CallbackHandler

        callbacks.append(CallbackHandler())
    return agent.invoke(request.model_dump(), config={"callbacks": callbacks})[
        "response"
    ]
