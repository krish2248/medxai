"""Models: a regularised logistic regression (deployed) and gradient boosting (comparison)."""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from medxai.fna.data import SEED

LR_GRID = {"clf__C": [0.01, 0.03, 0.1, 0.3, 1.0, 3.0]}
GBM_GRID = {"clf__learning_rate": [0.05, 0.1], "clf__max_depth": [2, 3], "clf__max_iter": [200]}


def logistic() -> Pipeline:
    return Pipeline([("scale", StandardScaler()), ("clf", LogisticRegression(max_iter=5000))])


def boosting() -> Pipeline:
    return Pipeline([("clf", HistGradientBoostingClassifier(random_state=SEED))])


def tuned(kind: str, inner_splits: int = 5) -> GridSearchCV:
    """Model with hyper-parameters chosen by an inner stratified CV on ROC-AUC."""
    est, grid = (logistic(), LR_GRID) if kind == "logistic" else (boosting(), GBM_GRID)
    cv = StratifiedKFold(n_splits=inner_splits, shuffle=True, random_state=SEED)
    return GridSearchCV(est, grid, scoring="roc_auc", cv=cv, n_jobs=1)


def proba(model: Any, X: NDArray[np.float64]) -> NDArray[np.float64]:
    """Probability of malignancy."""
    return np.asarray(model.predict_proba(X)[:, 1], dtype=np.float64)
