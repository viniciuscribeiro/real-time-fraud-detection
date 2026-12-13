from contextlib import contextmanager
import asyncio
import hmac
import json
import logging
import os
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .model import RiskModel, synthetic, explain
from .http_guard import HttpGuard

DB = os.getenv("DATABASE_PATH", "data/fraud.sqlite3")
model = RiskModel()
clients: set[WebSocket] = set()
queue: asyncio.Queue = asyncio.Queue(maxsize=2000)
jobs: dict[str, dict] = {}
TERMINAL_STATES = ("completed", "partial", "failed")
JOB_LOGGER = logging.getLogger("portfolio.http")


@contextmanager
def db():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=15)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS transactions (id TEXT PRIMARY KEY, created TEXT NOT NULL, result TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)"
    )
    conn.execute("PRAGMA user_version=1")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


class Rules(BaseModel):
    threshold: float = Field(default=0.65, ge=0.05, le=0.99)
    amount_limit: float = Field(default=1000, gt=0, le=1_000_000)


def get_rules():
    with db() as conn:
        row = conn.execute("SELECT payload FROM settings WHERE id=1").fetchone()
    return Rules(**json.loads(row[0])) if row else Rules()


def authorize(x_api_key: str = Header(default="")):
    expected = os.getenv("API_KEY", "")
    if expected and not hmac.compare_digest(expected, x_api_key):
        raise HTTPException(401, "Invalid API key")


def score(values, label, job_id, queued_at):
    start = time.perf_counter()
    rules = get_rules()
    probabilities, anomalies = model.predict([values])
    probability = float(probabilities[0])
    anomaly = bool(anomalies[0] == -1)
    alert = probability >= rules.threshold or values[0] > rules.amount_limit
    result = {
        "id": uuid.uuid4().hex[:12],
        "created": datetime.now(timezone.utc).isoformat(),
        "job_id": job_id,
        "amount": round(float(values[0]), 2),
        "distance_km": round(float(values[1]), 1),
        "hour": int(values[2]),
        "velocity": int(values[3]),
        "new_device": bool(values[4]),
        "probability": round(probability, 4),
        "anomaly": anomaly,
        "alert": alert,
        "risk": "high" if alert else "medium" if probability > 0.25 else "low",
        "actual_fraud": bool(label),
        "reasons": explain(values, probability, anomaly, rules.amount_limit),
        "inference_ms": round((time.perf_counter() - start) * 1000, 3),
        "queue_latency_ms": round((start - queued_at) * 1000, 3),
        "rules": rules.model_dump(),
    }
    with db() as conn:
        conn.execute(
            "INSERT INTO transactions VALUES (?, ?, ?)",
            (result["id"], result["created"], json.dumps(result)),
        )
    return result


async def worker():
    while True:
        values, label, job_id, queued = await queue.get()
        state = jobs[job_id]
        state["status"] = "running"
        try:
            result = await asyncio.to_thread(score, values, label, job_id, queued)
            state["processed"] += 1
            for client in list(clients):
                try:
                    await asyncio.wait_for(client.send_json(result), timeout=1)
                except Exception:
                    clients.discard(client)
        except Exception as exc:
            state["failed_count"] += 1
            JOB_LOGGER.error(
                json.dumps(
                    {
                        "event": "transaction_processing_failed",
                        "job_id": job_id,
                        "error_type": type(exc).__name__,
                    },
                    separators=(",", ":"),
                )
            )
        finally:
            state["finished"] += 1
            if state["finished"] == state["count"]:
                state["status"] = (
                    "completed"
                    if state["failed_count"] == 0
                    else "partial"
                    if state["processed"] > 0
                    else "failed"
                )
            queue.task_done()


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(worker())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Real-time Fraud Detection",
    version="0.1.0",
    lifespan=lifespan,
    description="Synthetic educational data only. Not financial decision software.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5104", "http://127.0.0.1:5104"],
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type", "X-API-Key"],
)
app.add_middleware(HttpGuard, max_body_bytes=100_000)


class Simulation(BaseModel):
    count: int = Field(default=100, ge=1, le=1000)
    seed: int = Field(default=2026, ge=0, le=2**32 - 1)


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "synthetic", "queue_depth": queue.qsize()}


@app.post("/api/simulate", dependencies=[Depends(authorize)], status_code=202)
async def simulate(payload: Simulation):
    if queue.qsize() + payload.count > queue.maxsize:
        raise HTTPException(429, "Queue capacity reached; retry after current run")
    if len(jobs) >= 200:
        for key in list(jobs):
            if jobs[key]["status"] in TERMINAL_STATES:
                del jobs[key]
    x, y = synthetic(payload.count, payload.seed)
    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {
        "id": job_id,
        "count": payload.count,
        "processed": 0,
        "failed_count": 0,
        "finished": 0,
        "status": "queued",
        "seed": payload.seed,
    }
    for values, label in zip(x, y):
        queue.put_nowait((values.tolist(), int(label), job_id, time.perf_counter()))
    return jobs[job_id]


@app.get("/api/jobs/{job_id}", dependencies=[Depends(authorize)])
def job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Job not found; job metadata is process-local")
    return jobs[job_id]


@app.get("/api/transactions", dependencies=[Depends(authorize)])
def transactions():
    with db() as conn:
        return [
            json.loads(x[0])
            for x in conn.execute(
                "SELECT result FROM transactions ORDER BY created DESC LIMIT 1000"
            )
        ]


@app.get("/api/rules", dependencies=[Depends(authorize)])
def rules():
    return get_rules()


@app.put("/api/rules", dependencies=[Depends(authorize)])
def update_rules(payload: Rules):
    with db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings VALUES (1, ?)",
            (payload.model_dump_json(),),
        )
    return payload


@app.post("/api/evaluate", dependencies=[Depends(authorize)])
async def evaluate(payload: Simulation):
    if payload.seed == 42:
        raise HTTPException(422, "Use a test seed different from training seed 42")
    return await asyncio.to_thread(
        model.evaluate, payload.count, payload.seed, get_rules().threshold
    )


@app.websocket("/api/stream")
async def stream(ws: WebSocket):
    # Authenticate using first frame, keeping the key out of URLs and access logs.
    origin = ws.headers.get("origin")
    if origin and origin not in (
        "http://localhost:5104",
        "http://127.0.0.1:5104",
        "http://localhost:8104",
        "http://127.0.0.1:8104",
    ):
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        supplied = await asyncio.wait_for(ws.receive_text(), timeout=5)
        expected = os.getenv("API_KEY", "")
        if expected and not hmac.compare_digest(supplied, expected):
            await ws.close(code=1008)
            return
        clients.add(ws)
        while True:
            await ws.receive_text()
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        clients.discard(ws)


# Serve a real built frontend from the same origin when available.
from fastapi.staticfiles import StaticFiles

frontend_dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
