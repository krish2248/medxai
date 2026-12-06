"""Honest evaluation: nested CV, held-out test metrics with bootstrap CIs, calibration."""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from medxai.fna.data import SEED, Dataset
from medxai.fna.model import tuned


def nested_cv(ds: Dataset, kind: str, outer_splits: int = 5) -> dict[str, float]:
    """Outer CV scores a model whose hyper-parameters are tuned only on each outer-training fold."""
    outer = StratifiedKFold(n_splits=outer_splits, shuffle=True, random_state=SEED + 1)
    p = np.asarray(
        cross_val_predict(tuned(kind), ds.X, ds.y, cv=outer, method="predict_proba")[:, 1],
        dtype=np.float64,
    )
    return {
        "roc_auc": float(roc_auc_score(ds.y, p)),
        "pr_auc": float(average_precision_score(ds.y, p)),
        "brier": float(brier_score_loss(ds.y, p)),
    }


def threshold_for_sensitivity(
    y: NDArray[np.int64], p: NDArray[np.float64], target: float = 0.95
) -> float:
    """Highest threshold that still catches at least `target` of malignant cases (missing cancer is the costly error)."""
    malignant = np.sort(p[y == 1])
    k = int(np.floor((1 - target) * len(malignant)))
    return float(malignant[k]) if len(malignant) else 0.5


def confusion(y: NDArray[np.int64], p: NDArray[np.float64], t: float) -> dict[str, float]:
    pred = p >= t
    tp = int(np.sum(pred & (y == 1)))
    fn = int(np.sum(~pred & (y == 1)))
    tn = int(np.sum(~pred & (y == 0)))
    fp = int(np.sum(pred & (y == 0)))
    return {
        "sensitivity": tp / max(1, tp + fn),
        "specificity": tn / max(1, tn + fp),
        "tp": tp,
        "fn": fn,
        "tn": tn,
        "fp": fp,
    }


def bootstrap_ci(
    y: NDArray[np.int64], p: NDArray[np.float64], t: float, n: int = 2000
) -> dict[str, list[float]]:
    """95 % percentile bootstrap intervals for test-set metrics."""
    rng = np.random.default_rng(SEED)
    out: dict[str, list[float]] = {
        k: [] for k in ("roc_auc", "pr_auc", "brier", "sensitivity", "specificity")
    }
    idx = np.arange(len(y))
    for _ in range(n):
        b = rng.choice(idx, size=len(idx), replace=True)
        yb, pb = y[b], p[b]
        if yb.min() == yb.max():
            continue
        out["roc_auc"].append(float(roc_auc_score(yb, pb)))
        out["pr_auc"].append(float(average_precision_score(yb, pb)))
        out["brier"].append(float(brier_score_loss(yb, pb)))
        c = confusion(yb, pb, t)
        out["sensitivity"].append(c["sensitivity"])
        out["specificity"].append(c["specificity"])
    return {
        k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in out.items()
    }


def reliability(
    y: NDArray[np.int64], p: NDArray[np.float64], bins: int = 5
) -> list[dict[str, float]]:
    edges = np.linspace(0, 1, bins + 1)
    rows = []
    for i in range(bins):
        m = (p >= edges[i]) & ((p < edges[i + 1]) if i < bins - 1 else (p <= edges[i + 1]))
        if m.sum():
            rows.append(
                {"predicted": float(p[m].mean()), "observed": float(y[m].mean()), "n": int(m.sum())}
            )
    return rows


def test_metrics(model: Any, train: Dataset, test: Dataset) -> dict[str, Any]:
    """Fit on train, choose the threshold on out-of-fold train predictions, report on test."""
    oof_cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED + 2)
    oof = np.asarray(
        cross_val_predict(model, train.X, train.y, cv=oof_cv, method="predict_proba")[:, 1],
        dtype=np.float64,
    )
    t = threshold_for_sensitivity(train.y, oof)
    model.fit(train.X, train.y)
    p = np.asarray(model.predict_proba(test.X)[:, 1], dtype=np.float64)
    c = confusion(test.y, p, t)
    return {
        "threshold": t,
        "roc_auc": float(roc_auc_score(test.y, p)),
        "pr_auc": float(average_precision_score(test.y, p)),
        "brier": float(brier_score_loss(test.y, p)),
        **c,
        "ci95": bootstrap_ci(test.y, p, t),
        "reliability": reliability(test.y, p),
        "n_test": len(test.y),
        "n_malignant_test": int(test.y.sum()),
    }
