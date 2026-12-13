# Validation ledger · 2026-12-12

Local Windows 11 / Python 3.12.10 / Node 26.13.1. No paid services.

| Check | Evidence | Outcome |
|---|---|---|
| Unit/integration/security | `test-results.txt` | 8 passing tests, including grouped ASGI boundary cases |
| React/TypeScript build | `build-results.txt` | Passed |
| npm including dev | `npm-audit.json` | Zero advisories at check time |
| Reproducible holdout | `benchmark.json` | 1,000 samples, seed 2026 vs training seed 42 |
| Queue/model/SQLite benchmark | `benchmark.json` | 100 persisted events, observed throughput/queue latency |
| Actual Uvicorn WebSocket | `websocket-live-check.json` | TCP handshake, HTTP202 enqueue and event delivery succeeded |

Holdout result: precision 0.913669, recall 0.869863, F1 0.891228; TN842 FP12 FN19 TP127. Same synthetic generator family in training and test; these numbers cannot be advertised as real-world fraud performance. Timing results in the JSON are hardware/load dependent. Model batch throughput excludes queue/storage/network; pipeline timing includes ASGI/queue/storage but not physical network.

Tests cover seeded reproducibility, holdout confusion accounting, queue completion, persisted transactions, rule validation/persistence, shared-key auth, TestClient WebSocket event delivery and the distinction between model threshold and amount-rule alerts. Browser evidence is recorded separately by the coordinating reviewer.

Corrections: explicit SQLite connection closure fixed a Windows benchmark cleanup lock; Vite upgraded from vulnerable 6.4.1 to 6.4.6; FastAPI/pytest patched; websockets explicitly installed and pinned after identifying that TestClient alone did not verify Uvicorn's optional transport dependency. Real TCP test then passed.

Known unverified areas: Docker runtime, multi-process/distributed operation, real financial data, external validity, production hardening. Starlette emits a TestClient/httpx deprecation warning. No certification or production readiness claim.


Failure-recovery regression: injected first-item failure followed by two successful events now reaches terminal partial; all-item failures reach failed. Counters processed/failed_count/finished remain consistent. Structured errors include only job ID and exception type, never message or transaction content. Both cases are tested.
