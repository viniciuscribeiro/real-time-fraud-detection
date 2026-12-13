import json
import platform
import sys
import time
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from backend import main

report = {
    "python": platform.python_version(),
    "platform": platform.platform(),
    "model": main.model.evaluate(1000, 2026),
}
with tempfile.TemporaryDirectory() as temporary:
    main.DB = str(Path(temporary) / "bench.sqlite3")
    with TestClient(main.app) as client:
        start = time.perf_counter()
        job = client.post("/api/simulate", json={"count": 100, "seed": 2027}).json()
        while True:
            state = client.get("/api/jobs/" + job["id"]).json()
            if state["status"] in main.TERMINAL_STATES:
                break
            time.sleep(0.01)
        elapsed = time.perf_counter() - start
        rows = client.get("/api/transactions").json()
        report["pipeline"] = {
            "count": len(rows),
            "status": state["status"],
            "elapsed_seconds": elapsed,
            "events_per_second": len(rows) / elapsed,
            "queue_latency_p95_ms": sorted(t["queue_latency_ms"] for t in rows)[94],
            "scope": "TestClient ASGI queue, single worker, model and SQLite persistence; excludes physical network",
        }
Path("docs/benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
