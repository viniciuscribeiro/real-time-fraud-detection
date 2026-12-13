# Flux · Real-time Fraud Detection

![Banner](docs/portfolio-banner.svg)

[Português](README.md)

An independent AI-assisted portfolio laboratory for asynchronous synthetic transaction scoring. It is not financial decision software and uses no real customer data.

## Run

Python 3.12 and Node 24+:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
cd frontend && npm ci && npm run build && cd ..
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8104
```

Open http://127.0.0.1:8104 (OpenAPI `/docs`). Windows uses `py -3.12` and `.venv\Scripts\python`. Frontend development runs on 5104. Docker Compose binds to loopback and uses a non-root image and isolated volume; container execution is unverified because Docker was absent on the development host.

## Implemented

Seeded synthetic generation; 1–1,000 events per request; a bounded 2,000-item async queue with backpressure; Random Forest classification and Isolation Forest anomaly detection; persisted configurable threshold/amount rules; live authenticated WebSocket; SQLite event history; interactive risk visualization, filters, rule explanations, dark/light theme and JSON exports.

The model trains on 2,400 synthetic samples with seed 42. Evaluation rejects seed 42 and reports actual precision, recall, F1, confusion matrix, false-positive rate, inference latency and throughput. Independent seeds still use the same generator family and do not demonstrate generalization to real fraud. Model evaluation uses the model threshold only. Stream alerts combine model threshold and the amount rule, so their false positives are a distinct measure.

Set environment `API_KEY` to enable shared-key authentication. The WebSocket key is sent in its first frame, never the URL. Without a key, use loopback only. `.env.example` is documentation, not automatically loaded. This local demo lacks production TLS, multiuser RBAC, quotas and rate limiting.

## Architecture and verification

React/TypeScript → FastAPI → seeded generator → bounded asyncio queue → single worker → Random Forest/Isolation Forest → rules → SQLite + WebSocket. Run **one Uvicorn worker**. Queue/jobs are process-local and pending events are lost on restart; transactions and rules persist. SQLite schema version 1 initializes idempotently. Kafka/Redis/PostgreSQL are intentionally omitted for a free reproducible local deployment.

Run `python -m pytest -q`, `python scripts/benchmark.py`, then frontend `npm run build` and `npm audit`. See [validation](docs/VALIDATION.md), [test output](docs/test-results.txt) and [actual benchmark](docs/benchmark.json). The benchmark separates model-only batch inference from ASGI/queue/persistence performance, excluding physical network. Explanations are descriptive rules, not causal feature attributions. No paid services were purchased. Original code is MIT; generated data is synthetic; dependencies retain their own licenses.

Job counters distinguish persisted successes (processed), failed items (failed_count), and all attempted items (finished). Terminal states are completed, partial, or failed. One failed event does not prevent later events from completing; failed items are not automatically retried.


## Demonstração visual / Visual demonstration

![Recorded local API results, rendered offline](docs/site/demo.gif)

Visualização offline de chamadas reais à API local, não captura de tela nem backend público. / Offline rendering of recorded local API calls, not a frontend screenshot or hosted backend. See [coordinator review](docs/coordinator-review.md).
