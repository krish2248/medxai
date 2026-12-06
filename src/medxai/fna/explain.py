"""Explanations for the logistic-regression model.

* Linear SHAP: for a linear model on standardised features with independent features, the
  SHAP value of feature j is exactly w_j * (z_j - mean(z_j)); they sum to the log-odds
  difference from the average patient.
* Counterfactual: the smallest change (in standardised units) to a chosen set of features
  that moves the prediction to the other side of the decision threshold — closed form for a
  linear model.
* Faithfulness: removing (mean-imputing) the top-k SHAP features should move the prediction
  much more than removing k random features. If it doesn't, the explanation is unfaithful.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from sklearn.pipeline import Pipeline


@dataclass(frozen=True)
class LinearModel:
    mean: NDArray[np.float64]
    scale: NDArray[np.float64]
    coef: NDArray[np.float64]
    intercept: float

    @staticmethod
    def from_pipeline(p: Pipeline) -> LinearModel:
        sc, clf = p.named_steps["scale"], p.named_steps["clf"]
        return LinearModel(
            mean=np.asarray(sc.mean_, dtype=np.float64),
            scale=np.asarray(sc.scale_, dtype=np.float64),
            coef=np.asarray(clf.coef_[0], dtype=np.float64),
            intercept=float(clf.intercept_[0]),
        )

    def z(self, x: NDArray[np.float64]) -> NDArray[np.float64]:
        return (x - self.mean) / self.scale

    def logit(self, x: NDArray[np.float64]) -> float:
        return float(self.z(x) @ self.coef + self.intercept)

    def prob(self, x: NDArray[np.float64]) -> float:
        return float(1 / (1 + np.exp(-self.logit(x))))


def shap_values(
    m: LinearModel, x: NDArray[np.float64], background_z_mean: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Exact SHAP values (log-odds) relative to the background mean."""
    return np.asarray(m.coef * (m.z(x) - background_z_mean), dtype=np.float64)


def counterfactual(
    m: LinearModel,
    x: NDArray[np.float64],
    threshold: float,
    mutable: list[int],
    margin: float = 0.05,
) -> NDArray[np.float64]:
    """Minimal L2 change in standardised space over `mutable` features that crosses the threshold (with a small margin)."""
    target_logit = float(np.log(threshold / (1 - threshold)))
    cur = m.logit(x)
    goal = target_logit - margin if cur >= target_logit else target_logit + margin
    w = np.zeros_like(m.coef)
    w[mutable] = m.coef[mutable]
    norm = float(w @ w)
    if norm == 0:
        return x.copy()
    dz = (goal - cur) / norm * w
    return np.asarray(x + dz * m.scale, dtype=np.float64)


def faithfulness(
    m: LinearModel, X: NDArray[np.float64], k: int = 5, seed: int = 0
) -> dict[str, float]:
    """Mean |Δ probability| when mean-imputing the top-k SHAP features vs k random features."""
    rng = np.random.default_rng(seed)
    bg = m.z(X).mean(axis=0)
    top_d: list[float] = []
    rnd_d: list[float] = []
    for x in X:
        p0 = m.prob(x)
        phi = shap_values(m, x, bg)
        top = np.argsort(-np.abs(phi))[:k]
        rnd = rng.choice(len(x), size=k, replace=False)
        for idx, sink in ((top, top_d), (rnd, rnd_d)):
            xr = x.copy()
            xr[idx] = m.mean[idx]
            sink.append(abs(m.prob(xr) - p0))
    return {
        "top_k_mean_change": float(np.mean(top_d)),
        "random_k_mean_change": float(np.mean(rnd_d)),
        "k": float(k),
    }
