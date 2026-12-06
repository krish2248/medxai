"""Hugging Face Space for the MedXAI FNA classifier (same exported model as the web demo).

Deploy: create a Gradio Space, copy this folder plus ../web/model.json into it.
Research and education only — not a medical device.
"""

import json
from pathlib import Path

import gradio as gr
import numpy as np

M = json.loads((Path(__file__).parent / "model.json").read_text())
F = M["features"]
mean, scale, coef = (np.array(M["model"][k]) for k in ("mean", "scale", "coef"))
b0, bg, thr = M["model"]["intercept"], np.array(M["model"]["background_z_mean"]), M["threshold"]
TOP = list(np.argsort(-np.abs(coef))[:10])


def predict(case_idx: int, *top_values: float) -> tuple[str, str, str]:
    x = np.array(M["cases"][int(case_idx)]["values"], dtype=float)
    for j, v in zip(TOP, top_values, strict=True):
        x[j] = v
    z = (x - mean) / scale
    p = 1 / (1 + np.exp(-(z @ coef + b0)))
    ens = sorted(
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
        for e in M["ensemble"]
    )
    lo, hi = ens[10], ens[189]
    phi = coef * (z - bg)
    order = np.argsort(-np.abs(phi))[:8]
    shap_md = "\n".join(f"| {F[j]} | {x[j]:.3f} | {phi[j]:+.2f} |" for j in order)
    verdict = (
        "**above** the threshold — flagged as suspicious"
        if p >= thr
        else "**below** the threshold — not flagged"
    )
    return (
        f"### P(malignant) = {p:.3f}\nUncertainty (5th-95th pct of 200 bootstrap models): {lo:.3f} - {hi:.3f}\n\nThe result is {verdict} (threshold {thr:.3f}).",
        "| Measurement | Value | SHAP (log-odds) |\n|---|---|---|\n" + shap_md,
        "Research and education only. Not a medical device. Do not use for any health decision.",
    )


with gr.Blocks(title="MedXAI — breast FNA classifier") as demo:
    gr.Markdown(
        "# MedXAI — explainable breast FNA classifier\n**Research and education only — not a medical device.**"
    )
    case = gr.Dropdown(
        choices=[
            (f"Test case {i + 1} ({c['label']} on biopsy)", i) for i, c in enumerate(M["cases"])
        ],
        value=4,
        label="Test case",
    )
    sliders = [
        gr.Slider(*M["ranges"][F[j]], value=M["cases"][4]["values"][j], label=F[j]) for j in TOP
    ]
    out = [gr.Markdown(), gr.Markdown(), gr.Markdown()]
    for c in [case, *sliders]:
        c.change(predict, [case, *sliders], out)
    demo.load(predict, [case, *sliders], out)

if __name__ == "__main__":
    demo.launch()
