<!-- markdownlint-disable MD041 -->
# MedXAI — explainable medical ML, one finished slice at a time

> **Research and educational tool only. Not a medical device, not clinically validated. Do not use it to make health decisions — consult a licensed clinician.**

![The demo](docs/screenshot.png)

**Live demo:** https://krish2248.github.io/medxai/ · **Notebook:** [`notebooks/01_fna_classifier.ipynb`](notebooks/01_fna_classifier.ipynb) · **Model card:** [`MODEL_CARD.md`](MODEL_CARD.md)

## Slice 1: breast fine-needle-aspirate classifier
Wisconsin Diagnostic Breast Cancer data (569 samples, 30 nuclear measurements). Logistic regression vs gradient boosting under nested cross-validation; the logistic model is deployed because discrimination is the same and it can be explained exactly.

| Held-out test set (n = 143) | Value [95 % bootstrap CI] |
|---|---|
| ROC-AUC | 0.985 [0.959, 1.000] |
| PR-AUC | 0.985 [0.961, 1.000] |
| Brier score | 0.029 [0.012, 0.052] |
| Sensitivity at threshold 0.514 | 0.925 [0.848, 0.983] |
| Specificity at threshold 0.514 | 0.989 [0.965, 1.000] |

Nested CV ROC-AUC: logistic 0.995, gradient boosting 0.995. The threshold was set on out-of-fold training predictions for ≥ 95 % sensitivity; on the test set it reached 92.5 % (4 of 53 malignant samples missed) — reported, not hidden.

**Explanations:** exact linear SHAP (global and per case; TreeSHAP on the boosting model agrees on 9 of the top-10 features), a closed-form counterfactual (smallest change in the measurements that flips the decision), a faithfulness test (removing the top-5 SHAP features moves predictions 0.104 on average vs 0.028 for 5 random features), and a 200-model bootstrap interval around every probability.

## Run
```bash
uv sync --all-extras
uv run python -m medxai.fna.train     # metrics → reports/fna_metrics.json, model → models/, demo data → web/model.json
uv run pytest -q                      # includes tests for preprocessing, prediction, SHAP additivity, counterfactuals
```
Hugging Face Space: `space/` (Gradio) — copy `web/model.json` next to `space/app.py` and push to a Space.

## Scope
The original plan (5 imaging + 8 tabular + 3 lab-report tasks, a Wellness Atlas, a paper) is archived in [`docs/archive/`](docs/archive/). The Wellness Atlas is dropped — health advice needs expert review and carries liability.

**Next slice (proposed, not started):** pneumonia detection on paediatric chest X-rays (Kermany et al., CC BY 4.0) with a small CNN fine-tuned from ImageNet weights, patient-level splits, and two explanation methods — Grad-CAM and occlusion sensitivity — compared with a deletion/insertion faithfulness metric, plus a sanity check that explanations change when model weights are randomised.

MIT licence.
