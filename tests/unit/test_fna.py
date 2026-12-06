"""Tests for the FNA slice: data, preprocessing, prediction, explanations."""

from __future__ import annotations

import numpy as np
import pytest

from medxai.fna.data import load, split
from medxai.fna.evaluate import confusion, threshold_for_sensitivity
from medxai.fna.explain import LinearModel, counterfactual, faithfulness, shap_values
from medxai.fna.model import logistic


@pytest.fixture(scope="module")
def fitted() -> tuple[LinearModel, np.ndarray, np.ndarray]:
    ds = load()
    tr, te = split(ds)
    m = logistic().set_params(clf__C=0.3).fit(tr.X, tr.y)
    return LinearModel.from_pipeline(m), te.X, te.y


def test_dataset_shape_and_label_direction() -> None:
    ds = load()
    assert ds.X.shape == (569, 30)
    assert int(ds.y.sum()) == 212  # 212 malignant, 357 benign in WDBC
    assert ds.features[0] == "mean radius"


def test_split_is_stratified_and_reproducible() -> None:
    ds = load()
    a, b = split(ds)
    a2, _ = split(ds)
    assert len(a.y) + len(b.y) == len(ds.y)
    assert abs(a.y.mean() - b.y.mean()) < 0.02
    assert np.array_equal(a.X, a2.X)


def test_pipeline_matches_manual_linear_model(
    fitted: tuple[LinearModel, np.ndarray, np.ndarray],
) -> None:
    lm, X, _ = fitted
    ds = load()
    tr, _ = split(ds)
    pipe = logistic().set_params(clf__C=0.3).fit(tr.X, tr.y)
    expected = pipe.predict_proba(X[:10])[:, 1]
    got = np.array([lm.prob(x) for x in X[:10]])
    assert np.allclose(expected, got, atol=1e-9)


def test_predictions_are_probabilities_and_discriminate(
    fitted: tuple[LinearModel, np.ndarray, np.ndarray],
) -> None:
    lm, X, y = fitted
    p = np.array([lm.prob(x) for x in X])
    assert np.all((p >= 0) & (p <= 1))
    assert p[y == 1].mean() > 0.8
    assert p[y == 0].mean() < 0.2


def test_linear_shap_sums_to_logit_difference(
    fitted: tuple[LinearModel, np.ndarray, np.ndarray],
) -> None:
    lm, X, _ = fitted
    bg = lm.z(X).mean(axis=0)
    x = X[0]
    phi = shap_values(lm, x, bg)
    base = float(bg @ lm.coef + lm.intercept)
    assert phi.sum() == pytest.approx(lm.logit(x) - base, abs=1e-9)


def test_counterfactual_crosses_threshold_and_changes_only_mutable(
    fitted: tuple[LinearModel, np.ndarray, np.ndarray],
) -> None:
    lm, X, _ = fitted
    mutable = list(range(10))
    for x in X[:20]:
        before = lm.prob(x) >= 0.5
        cf = counterfactual(lm, x, 0.5, mutable)
        assert (lm.prob(cf) >= 0.5) != before
        assert np.allclose(cf[10:], x[10:])


def test_faithfulness_top_features_matter_more(
    fitted: tuple[LinearModel, np.ndarray, np.ndarray],
) -> None:
    lm, X, _ = fitted
    f = faithfulness(lm, X, k=5)
    assert f["top_k_mean_change"] > 2 * f["random_k_mean_change"]


def test_threshold_for_sensitivity_and_confusion() -> None:
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0], dtype=np.int64)
    p = np.array([0.9, 0.8, 0.7, 0.2, 0.6, 0.1, 0.1, 0.05])
    t = threshold_for_sensitivity(y, p, target=0.75)
    c = confusion(y, p, t)
    assert c["sensitivity"] >= 0.75
    assert c["tp"] + c["fn"] == 4
