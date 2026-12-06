# Model card — MedXAI breast-cancer FNA classifier

**Research and education only. Not a medical device. Not validated for clinical use.**

## Model
- Logistic regression (L2, C = 0.3 chosen by inner 5-fold CV) on 30 standardised features. Gradient boosting (HistGradientBoosting) was evaluated as an alternative.
- Output: probability that the sample is malignant; decision threshold 0.514, chosen on out-of-fold training predictions to reach ≥ 95 % sensitivity.
- Uncertainty: 5th–95th percentile of a 200-model bootstrap ensemble (median interval width on the test set is reported in `reports/fna_metrics.json`).
- Code: `src/medxai/fna/`. Reproduce: `uv run python -m medxai.fna.train`.

## Data
Wisconsin Diagnostic Breast Cancer (WDBC), UCI Machine Learning Repository (Wolberg, Street, Mangasarian, 1995), via scikit-learn; CC BY 4.0. 569 fine-needle-aspirate samples (212 malignant, 357 benign) from one institution; 30 features describing cell nuclei (radius, texture, perimeter, area, smoothness, compactness, concavity, concave points, symmetry, fractal dimension — mean, standard error and worst value of each) computed from digitised images. Split: stratified 75/25 (426 train, 143 test), fixed seed.

## Intended use
Demonstrating honest evaluation and explanation of a tabular medical classifier: in teaching, portfolios and MSc contexts. **Out of scope:** any diagnosis, triage or treatment decision; use on data from other sites, devices or populations.

## Metrics
| | Nested CV (train, 5×5) | Held-out test (n = 143), 95 % bootstrap CI |
|---|---|---|
| ROC-AUC | 0.995 (logistic) · 0.995 (boosting) | 0.985 [0.959, 1.000] |
| PR-AUC | 0.990 · 0.993 | 0.985 [0.961, 1.000] |
| Brier | 0.021 · 0.024 | 0.029 [0.012, 0.052] |
| Sensitivity @ 0.514 | — | 0.925 [0.848, 0.983] (49 of 53) |
| Specificity @ 0.514 | — | 0.989 [0.965, 1.000] (89 of 90) |

## Explanations
- **Exact linear SHAP** (log-odds, relative to the average training patient). Most important on the test set: worst texture, worst radius, worst concave points, worst concavity, worst smoothness.
- **Agreement:** TreeSHAP on the boosting model shares 9 of its top-10 features with the logistic model.
- **Counterfactual:** smallest change (standardised units) to the mean/worst measurements that moves the prediction across the threshold — shows what the decision hinges on, not something a patient can change.
- **Faithfulness:** mean-imputing the 5 highest-|SHAP| features changes the predicted probability by 0.104 on average vs 0.028 for 5 random features.

## Limitations
- Small, old, single-centre dataset; features are measured by an operator from images, not learned from raw pixels.
- Test sensitivity (0.925) is below the 95 % target used to set the threshold; with 53 malignant test cases each miss moves sensitivity by ~1.9 points.
- No external validation, no subgroup or fairness analysis possible (no demographics in the data).
- Calibration was checked in five bins on 143 cases — coarse.
