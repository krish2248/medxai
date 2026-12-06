"""Train, evaluate and export the FNA classifier.

    uv run python -m medxai.fna.train

Writes reports/fna_metrics.json (all numbers quoted in the README and model card),
models/fna_logistic.joblib and web/model.json (for the static demo and the HF Space).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.utils import resample

from medxai.fna.data import SEED, load, split
from medxai.fna.evaluate import nested_cv, test_metrics
from medxai.fna.explain import LinearModel, faithfulness, shap_values
from medxai.fna.model import logistic, tuned

ROOT = Path(__file__).resolve().parents[3]

# Features a counterfactual may change: size/shape/texture measurements of the nuclei.
# (In reality nothing about a biopsy is "changeable" — the counterfactual is a way to show which
# measurements the decision hinges on, not advice.)
CF_MUTABLE_PREFIXES = ("mean ", "worst ")


def run() -> dict[str, Any]:
    ds = load()
    train, test = split(ds)
    report: dict[str, Any] = {
        "dataset": {
            "name": "Wisconsin Diagnostic Breast Cancer (UCI)",
            "n": len(ds.y),
            "n_malignant": int(ds.y.sum()),
            "n_features": len(ds.features),
            "n_train": len(train.y),
            "n_test": len(test.y),
        },
        "nested_cv": {
            "logistic": nested_cv(train, "logistic"),
            "gradient_boosting": nested_cv(train, "boosting"),
        },
    }
    # Deployed model: logistic regression (comparable discrimination, better calibrated, exactly explainable).
    lr_search = tuned("logistic")
    lr_search.fit(train.X, train.y)
    best_c = float(lr_search.best_params_["clf__C"])
    model = logistic().set_params(clf__C=best_c)
    report["chosen"] = {"model": "logistic regression (standardised features)", "C": best_c}
    report["test"] = test_metrics(model, train, test)
    report["test_gradient_boosting"] = {
        k: v
        for k, v in test_metrics(tuned("boosting"), train, test).items()
        if k in ("roc_auc", "pr_auc", "brier", "sensitivity", "specificity")
    }

    lm = LinearModel.from_pipeline(model)
    bg = lm.z(train.X).mean(axis=0)
    phis = np.array([shap_values(lm, x, bg) for x in test.X])
    importance = np.abs(phis).mean(axis=0)
    order = np.argsort(-importance)
    report["global_importance"] = [
        {"feature": ds.features[i], "mean_abs_shap": float(importance[i])} for i in order[:10]
    ]
    report["faithfulness"] = faithfulness(lm, test.X, k=5)

    # Bootstrap ensemble → per-patient uncertainty interval for the predicted probability.
    rng_state = np.random.RandomState(SEED)
    ens = []
    for _ in range(200):
        Xb, yb = resample(train.X, train.y, stratify=train.y, random_state=rng_state)
        m = logistic().set_params(clf__C=best_c).fit(Xb, yb)
        b = LinearModel.from_pipeline(m)
        ens.append(
            {
                "mean": b.mean.round(6).tolist(),
                "scale": b.scale.round(6).tolist(),
                "coef": b.coef.round(6).tolist(),
                "intercept": round(b.intercept, 6),
            }
        )
    widths = []
    for x in test.X:
        ps = [
            1
            / (
                1
                + np.exp(
                    -(
                        ((x - np.array(e["mean"])) / np.array(e["scale"])) @ np.array(e["coef"])
                        + e["intercept"]
                    )
                )
            )
            for e in ens
        ]
        widths.append(float(np.percentile(ps, 95) - np.percentile(ps, 5)))
    report["interval"] = {
        "method": "200-model bootstrap ensemble, 5th-95th percentile",
        "median_width_test": float(np.median(widths)),
    }

    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "fna_metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    (ROOT / "models").mkdir(exist_ok=True)
    joblib.dump(model, ROOT / "models" / "fna_logistic.joblib")

    mutable = [i for i, f in enumerate(ds.features) if f.startswith(CF_MUTABLE_PREFIXES)]
    cases = []
    for label, idxs in (
        ("benign", np.where(test.y == 0)[0][:4]),
        ("malignant", np.where(test.y == 1)[0][:4]),
    ):
        for i in idxs:
            cases.append({"label": label, "values": test.X[i].round(5).tolist()})
    web = {
        "features": ds.features,
        "ranges": {
            f: [float(ds.X[:, j].min()), float(ds.X[:, j].max())] for j, f in enumerate(ds.features)
        },
        "model": {
            "mean": lm.mean.round(6).tolist(),
            "scale": lm.scale.round(6).tolist(),
            "coef": lm.coef.round(6).tolist(),
            "intercept": round(lm.intercept, 6),
            "background_z_mean": bg.round(6).tolist(),
        },
        "threshold": report["test"]["threshold"],
        "ensemble": ens,
        "mutable": mutable,
        "cases": cases,
        "metrics": {
            k: report["test"][k]
            for k in (
                "roc_auc",
                "pr_auc",
                "brier",
                "sensitivity",
                "specificity",
                "threshold",
                "ci95",
                "reliability",
                "n_test",
            )
        },
        "nested_cv": report["nested_cv"],
        "faithfulness": report["faithfulness"],
    }
    (ROOT / "web").mkdir(exist_ok=True)
    (ROOT / "web" / "model.json").write_text(json.dumps(web, separators=(",", ":")))
    return report


if __name__ == "__main__":
    r = run()
    t = r["test"]
    print(
        f"nested CV ROC-AUC  logistic {r['nested_cv']['logistic']['roc_auc']:.4f} · boosting {r['nested_cv']['gradient_boosting']['roc_auc']:.4f}"
    )
    print(
        f"test ROC-AUC {t['roc_auc']:.4f} {t['ci95']['roc_auc']} · PR-AUC {t['pr_auc']:.4f} · Brier {t['brier']:.4f}"
    )
    print(
        f"threshold {t['threshold']:.3f}: sensitivity {t['sensitivity']:.3f} · specificity {t['specificity']:.3f} (n={t['n_test']})"
    )
    print(
        f"faithfulness: top-5 {r['faithfulness']['top_k_mean_change']:.3f} vs random-5 {r['faithfulness']['random_k_mean_change']:.3f}"
    )
