"""Builds and executes notebooks/01_fna_classifier.ipynb (so its outputs are real)."""

import nbformat as nbf
from nbclient import NotebookClient

md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell
nb = nbf.v4.new_notebook()
nb.cells = [
    md(
        "# Breast-cancer FNA classifier — evaluation and explanations\n\nWisconsin Diagnostic Breast Cancer data. **Research and education only — not a medical device.**\n\nEverything here is computed by `medxai.fna`; the numbers in the README and model card come from `reports/fna_metrics.json`, written by `python -m medxai.fna.train`."
    ),
    code(
        "import json, numpy as np, matplotlib\nget_ipython().run_line_magic('matplotlib', 'inline')\nimport matplotlib.pyplot as plt\nfrom sklearn.metrics import roc_curve, precision_recall_curve\nfrom medxai.fna.data import load, split\nfrom medxai.fna.model import logistic, tuned\nfrom medxai.fna.explain import LinearModel, shap_values, counterfactual, faithfulness\nfrom medxai.fna.train import run\nreport = run()\nds = load(); train, test = split(ds)\nprint(report['dataset'])"
    ),
    md(
        "## 1. Model comparison with nested cross-validation\nHyper-parameters are tuned inside each outer training fold only, so the outer scores are honest."
    ),
    code(
        "for k, v in report['nested_cv'].items():\n    print(f\"{k:18s} ROC-AUC {v['roc_auc']:.4f}  PR-AUC {v['pr_auc']:.4f}  Brier {v['brier']:.4f}\")\nprint('chosen:', report['chosen'])"
    ),
    md(
        "Both models discriminate almost identically. The logistic regression is deployed: it is exactly explainable (linear SHAP is exact) and its probabilities are well calibrated."
    ),
    md(
        "## 2. Held-out test set\nThe decision threshold is chosen on out-of-fold *training* predictions to reach ≥ 95 % sensitivity (missing a cancer is the costly error), then applied unchanged to the test set."
    ),
    code(
        "t = report['test']\nfor k in ['roc_auc','pr_auc','brier','sensitivity','specificity']:\n    lo, hi = t['ci95'][k]\n    print(f\"{k:12s} {t[k]:.3f}   95% CI [{lo:.3f}, {hi:.3f}]\")\nprint('threshold', round(t['threshold'], 3), '| confusion: TP', t['tp'], 'FN', t['fn'], 'TN', t['tn'], 'FP', t['fp'])"
    ),
    code(
        "m = logistic().set_params(clf__C=report['chosen']['C']).fit(train.X, train.y)\np = m.predict_proba(test.X)[:, 1]\nfig, ax = plt.subplots(1, 3, figsize=(14, 4))\nfpr, tpr, _ = roc_curve(test.y, p); ax[0].plot(fpr, tpr); ax[0].plot([0,1],[0,1],'--',c='grey'); ax[0].set_title(f\"ROC (AUC {t['roc_auc']:.3f})\"); ax[0].set_xlabel('1 - specificity'); ax[0].set_ylabel('sensitivity')\npr, rc, _ = precision_recall_curve(test.y, p); ax[1].plot(rc, pr); ax[1].set_title(f\"Precision-recall (AP {t['pr_auc']:.3f})\"); ax[1].set_xlabel('recall'); ax[1].set_ylabel('precision')\nrel = t['reliability']; ax[2].plot([r['predicted'] for r in rel], [r['observed'] for r in rel], 'o-'); ax[2].plot([0,1],[0,1],'--',c='grey'); ax[2].set_title(f\"Calibration (Brier {t['brier']:.3f})\"); ax[2].set_xlabel('predicted'); ax[2].set_ylabel('observed')\nplt.tight_layout(); plt.savefig('../reports/fna_curves.png', dpi=120); plt.show()"
    ),
    md("## 3. Explanations\n### Global: which measurements matter (mean |SHAP|, log-odds)"),
    code(
        "for r in report['global_importance']:\n    print(f\"{r['feature']:28s} {r['mean_abs_shap']:.3f}\")"
    ),
    md(
        "Cross-check with the `shap` library on the gradient-boosting model: do the two models rely on similar features?"
    ),
    code(
        "import shap\ngb = tuned('boosting').fit(train.X, train.y).best_estimator_\nexp = shap.TreeExplainer(gb.named_steps['clf'])\nsv = exp.shap_values(test.X)\nimp = np.abs(sv).mean(axis=0)\ntop_gb = [ds.features[i] for i in np.argsort(-imp)[:10]]\ntop_lr = [r['feature'] for r in report['global_importance']]\nprint('top-10 overlap:', len(set(top_gb) & set(top_lr)), '/ 10')\nprint('boosting top-5:', top_gb[:5])"
    ),
    md("### Local: one test case, and the smallest change that would flip the decision"),
    code(
        "lm = LinearModel.from_pipeline(m)\nbg = lm.z(train.X).mean(axis=0)\ni = int(np.where(test.y == 1)[0][0]); x = test.X[i]\nphi = shap_values(lm, x, bg)\nprint(f'P(malignant) = {lm.prob(x):.3f}')\nfor j in np.argsort(-np.abs(phi))[:5]:\n    print(f\"  {ds.features[j]:28s} value {x[j]:9.3f}  SHAP {phi[j]:+.2f}\")\nmut = [j for j, f in enumerate(ds.features) if f.startswith(('mean ', 'worst '))]\ncf = counterfactual(lm, x, t['threshold'], mut)\nprint(f'counterfactual P = {lm.prob(cf):.3f}; largest changes:')\nfor j in np.argsort(-np.abs((cf - x) / lm.scale))[:3]:\n    print(f\"  {ds.features[j]:28s} {x[j]:.3f} -> {cf[j]:.3f}\")"
    ),
    md(
        "### Faithfulness check\nIf the explanation is faithful, mean-imputing the 5 features it ranks highest should change predictions far more than mean-imputing 5 random features."
    ),
    code("print(report['faithfulness'])"),
    md(
        "## 4. Limitations\n* 569 cases from one institution (University of Wisconsin, 1990s); features are hand-measured nuclear characteristics from digitised FNA images, not raw images.\n* Test-set sensitivity at the chosen threshold is below the 95 % target set on training folds; with ~50 malignant test cases a single miss moves sensitivity by ~2 points.\n* Not validated on any external population. Not for clinical use."
    ),
]
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
NotebookClient(
    nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": "notebooks"}}
).execute()
nbf.write(nb, "notebooks/01_fna_classifier.ipynb")
print("notebook executed and written")
