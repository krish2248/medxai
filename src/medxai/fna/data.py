"""Data loading for the Wisconsin Diagnostic Breast Cancer (WDBC) dataset."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import train_test_split

SEED = 2026


@dataclass(frozen=True)
class Dataset:
    X: NDArray[np.float64]
    y: NDArray[np.int64]  # 1 = malignant, 0 = benign
    features: list[str]


def load() -> Dataset:
    """Load WDBC with the label flipped so that 1 means malignant (scikit-learn uses 0)."""
    raw = load_breast_cancer()
    X = np.asarray(raw.data, dtype=np.float64)
    y = (np.asarray(raw.target) == 0).astype(np.int64)
    return Dataset(X=X, y=y, features=[str(f) for f in raw.feature_names])


def split(ds: Dataset, test_size: float = 0.25) -> tuple[Dataset, Dataset]:
    """Stratified train/test split, fixed seed."""
    Xtr, Xte, ytr, yte = train_test_split(
        ds.X, ds.y, test_size=test_size, stratify=ds.y, random_state=SEED
    )
    return (
        Dataset(np.asarray(Xtr, dtype=np.float64), np.asarray(ytr, dtype=np.int64), ds.features),
        Dataset(np.asarray(Xte, dtype=np.float64), np.asarray(yte, dtype=np.int64), ds.features),
    )
