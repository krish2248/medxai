# CONTEXT — MedXAI

## What this is
Explainable medical ML portfolio project, rebuilt around finished slices. Slice 1 (done): breast FNA classifier on WDBC with honest metrics and three explanation methods; static demo on GitHub Pages; Gradio Space ready.

## History
- 2026-04/05: 56 files of scaffolding (docs, ADRs, CI, linters, config) for a huge plan (imaging + tabular + lab reports + Wellness Atlas + paper); the only Python code was an 11-line `__init__.py`; no HF Space.
- 2026-12-06 (brief 12): plan docs moved to `docs/archive/`, Wellness Atlas (linter + tests) archived and its CI step removed; slice 1 built: `src/medxai/fna/` (data, model, evaluate, explain, train), 8 new tests (22 total, CI-equivalent run green: ruff, ruff format, mypy strict, pytest, theme linter), executed notebook, MODEL_CARD.md, `web/` demo + Pages workflow, `space/` Gradio app. Deps added to `tabular`/`xai` extras; `uv.lock` updated (numba ≥ 0.60 pinned to avoid an ancient llvmlite).

## Results (from reports/fna_metrics.json)
Test ROC-AUC 0.985 [0.959, 1.000]; sensitivity 0.925 / specificity 0.989 at threshold 0.514; Brier 0.029. Nested CV ROC-AUC 0.995 for both models.

## Needs Krish
- Hugging Face account + token → create a Gradio Space from `space/` (+ `web/model.json`).
- Suggested CV line: "Built an explainable breast-cancer FNA classifier (logistic regression vs gradient boosting, nested CV; test ROC-AUC 0.985, sensitivity 0.93 at a 95 %-sensitivity-targeted threshold) with exact SHAP, counterfactuals and a feature-removal faithfulness check; deployed as a static web demo."
- Next slice: pneumonia chest X-ray + Grad-CAM (see README) — only after you OK it.
