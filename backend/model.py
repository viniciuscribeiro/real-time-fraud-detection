"""Synthetic benchmark only: no claim about real-world financial fraud."""

import time
import numpy as np
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.metrics import precision_score, recall_score, f1_score, confusion_matrix

FEATURES = ["amount", "distance_km", "hour", "velocity", "new_device"]


def synthetic(count: int, seed: int):
    rng = np.random.default_rng(seed)
    y = rng.binomial(1, 0.13, count)
    amount = rng.lognormal(4.3 + y * 1.25, 1.1, count)
    distance = np.maximum(0, rng.normal(20 + y * 220, 110, count))
    hour = rng.integers(0, 24, count)
    velocity = rng.poisson(1 + y * 3, count)
    device = rng.binomial(1, 0.10 + y * 0.50, count)
    return np.column_stack([amount, distance, hour, velocity, device]), y


class RiskModel:
    def __init__(self):
        x, y = synthetic(2400, 42)
        self.classifier = RandomForestClassifier(
            n_estimators=60,
            max_depth=7,
            random_state=42,
            n_jobs=1,
            class_weight="balanced",
        )
        self.classifier.fit(x, y)
        self.anomaly = IsolationForest(
            n_estimators=50, contamination=0.13, random_state=42, n_jobs=1
        ).fit(x[y == 0])

    def predict(self, rows):
        x = np.asarray(rows, dtype=float)
        return self.classifier.predict_proba(x)[:, 1], self.anomaly.predict(x)

    def evaluate(self, count=1000, seed=2026, threshold=0.65):
        x, y = synthetic(count, seed)
        start = time.perf_counter()
        scores, anomalies = self.predict(x)
        elapsed = time.perf_counter() - start
        pred = scores >= threshold
        tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
        return {
            "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred, zero_division=0)),
            "f1": float(f1_score(y, pred, zero_division=0)),
            "false_positive_rate": float(fp / max(1, fp + tn)),
            "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
            "samples": count,
            "seed": seed,
            "threshold": threshold,
            "batch_ms": round(elapsed * 1000, 3),
            "throughput_per_second": round(count / elapsed, 2),
            "mean_inference_ms": round(elapsed * 1000 / count, 4),
            "dataset": "Independent synthetic test seed; same generator family as training. Not external validation.",
            "scope": "Model-only batch benchmark; excludes queue, persistence and network.",
        }


def explain(
    values: list[float], probability: float, anomaly: bool, amount_limit: float
):
    amount, distance, hour, velocity, device = values
    reasons = []
    if amount > amount_limit:
        reasons.append("Amount exceeds configured review rule")
    if distance > 200:
        reasons.append("High synthetic location displacement")
    if velocity > 3:
        reasons.append("Several recent synthetic transactions")
    if device:
        reasons.append("New device indicator")
    if anomaly:
        reasons.append("Isolation Forest flagged atypical features")
    if not reasons:
        reasons.append("No explanatory rule triggered; model uses combined features")
    return reasons
