import time
import numpy as np
import pytest
from fastapi.testclient import TestClient
from backend import main
from backend.model import synthetic


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB", str(tmp_path / "fraud.db"))
    monkeypatch.delenv("API_KEY", raising=False)
    main.jobs.clear()
    main.queue = main.asyncio.Queue(maxsize=2000)
    with TestClient(main.app) as c:
        yield c


def test_synthetic_reproducibility_and_holdout():
    x, y = synthetic(50, 7)
    assert np.array_equal(x, synthetic(50, 7)[0])
    assert not np.array_equal(x, synthetic(50, 8)[0])
    m = main.model.evaluate(200, 2026)
    assert 0 <= m["f1"] <= 1
    assert sum(m["confusion"].values()) == 200
    assert m["throughput_per_second"] > 0


def test_queue_persistence_and_explanations(client):
    job = client.post("/api/simulate", json={"count": 5, "seed": 2026}).json()
    for _ in range(100):
        current = client.get("/api/jobs/" + job["id"]).json()
        if current["status"] == "completed":
            break
        time.sleep(0.03)
    assert current["processed"] == 5
    rows = client.get("/api/transactions").json()
    assert len(rows) == 5
    assert all(t["reasons"] and t["inference_ms"] > 0 for t in rows)


def test_rule_persistence_validation_and_auth(client, monkeypatch):
    assert client.put("/api/rules", json={"threshold": 1.2}).status_code == 422
    assert client.post("/api/simulate", json={"count": 1001}).status_code == 422
    assert client.post("/api/evaluate", json={"seed": 42}).status_code == 422
    assert (
        client.put(
            "/api/rules", json={"threshold": 0.8, "amount_limit": 500}
        ).status_code
        == 200
    )
    assert client.get("/api/rules").json()["amount_limit"] == 500
    monkeypatch.setenv("API_KEY", "test-only-key")
    assert client.get("/api/transactions").status_code == 401
    assert (
        client.get(
            "/api/transactions", headers={"X-API-Key": "test-only-key"}
        ).status_code
        == 200
    )


def test_websocket_delivers_processed_event(client):
    with client.websocket_connect("/api/stream") as ws:
        ws.send_text("")
        client.post("/api/simulate", json={"count": 1, "seed": 99})
        event = ws.receive_json()
        assert event["risk"] in ["low", "medium", "high"]
        assert "actual_fraud" in event


def test_amount_rule_is_distinct_from_model(client):
    client.put("/api/rules", json={"threshold": 0.99, "amount_limit": 1})
    row = main.score([50, 0, 12, 0, 0], 0, "unit", time.perf_counter())
    assert row["alert"]
    assert row["probability"] < 0.99
    assert any("configured review rule" in r for r in row["reasons"])


@pytest.mark.parametrize(
    "fail_all,expected_status", [(False, "partial"), (True, "failed")]
)
def test_job_reaches_terminal_state_after_processing_failure(
    client, monkeypatch, fail_all, expected_status
):
    import json

    original_score = main.score
    calls = 0
    log_messages = []

    def injected_score(*args):
        nonlocal calls
        calls += 1
        if calls == 1 or fail_all:
            raise RuntimeError("sensitive fixture content must not reach logs")
        return original_score(*args)

    monkeypatch.setattr(main, "score", injected_score)
    monkeypatch.setattr(main.JOB_LOGGER, "error", log_messages.append)
    job = client.post("/api/simulate", json={"count": 3, "seed": 2028}).json()
    for _ in range(150):
        state = client.get("/api/jobs/" + job["id"]).json()
        if state["status"] in main.TERMINAL_STATES:
            break
        time.sleep(0.02)
    assert state["status"] == expected_status
    assert state["finished"] == state["count"] == 3
    assert state["processed"] == (0 if fail_all else 2)
    assert state["failed_count"] == (3 if fail_all else 1)
    assert len(client.get("/api/transactions").json()) == state["processed"]
    assert all(
        json.loads(line)["error_type"] == "RuntimeError" for line in log_messages
    )
    assert "sensitive fixture" not in "".join(log_messages)
