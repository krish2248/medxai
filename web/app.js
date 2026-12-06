// Static MedXAI demo: the exported logistic-regression model runs in the browser.
const M = await (await fetch('model.json')).json();
const $ = (s) => document.querySelector(s);
const F = M.features;
const nice = (f) => f.charAt(0).toUpperCase() + f.slice(1);
const fmt = (v) => (Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 1 ? v.toFixed(2) : v.toFixed(3));
const sigmoid = (z) => 1 / (1 + Math.exp(-z));
const zOf = (x, m = M.model) => x.map((v, j) => (v - m.mean[j]) / m.scale[j]);
const logit = (x, m = M.model) => zOf(x, m).reduce((s, z, j) => s + z * m.coef[j], m.intercept);
// the ten measurements with the largest average effect get sliders
const IMPORTANT = M.model.coef.map((c, j) => [Math.abs(c), j]).sort((a, b) => b[0] - a[0]).slice(0, 10).map(([, j]) => j);

let x = [];
const cases = M.cases;
$('#case').innerHTML = cases.map((c, i) => `<option value="${i}">Test case ${i + 1} (${c.label} on biopsy)</option>`).join('');

function sliders() {
  $('#sliders').innerHTML = IMPORTANT.map((j) => {
    const [lo, hi] = M.ranges[F[j]];
    return `<div class="slider"><div class="lab"><span>${nice(F[j])}</span><span id="v${j}">${fmt(x[j])}</span></div><input type="range" min="${lo}" max="${hi}" step="${(hi - lo) / 200}" value="${x[j]}" data-j="${j}" aria-label="${nice(F[j])}"></div>`;
  }).join('');
}

function render() {
  const p = sigmoid(logit(x));
  const ens = M.ensemble.map((m) => sigmoid(logit(x, m))).sort((a, b) => a - b);
  const lo = ens[Math.floor(0.05 * ens.length)], hi = ens[Math.ceil(0.95 * ens.length) - 1];
  const t = M.threshold;
  $('#prob').textContent = p.toFixed(3);
  $('#mark').style.left = `${p * 100}%`;
  $('#band').style.left = `${lo * 100}%`;
  $('#band').style.width = `${Math.max(0.5, (hi - lo) * 100)}%`;
  $('#thr').style.left = `${t * 100}%`;
  $('#interval').textContent = `Uncertainty (5th–95th percentile of 200 bootstrap models): ${lo.toFixed(3)} – ${hi.toFixed(3)}.`;
  const mal = p >= t;
  const d = $('#decision');
  d.className = `decision ${mal ? 'mal' : 'ben'}`;
  d.textContent = mal ? `Above the threshold (${t.toFixed(3)}): the model flags this sample as suspicious for malignancy.` : `Below the threshold (${t.toFixed(3)}): the model would not flag this sample.`;
  // SHAP waterfall
  const z = zOf(x);
  const phi = z.map((zj, j) => M.model.coef[j] * (zj - M.model.background_z_mean[j]));
  const order = phi.map((v, j) => [v, j]).sort((a, b) => Math.abs(b[0]) - Math.abs(a[0]));
  const top = order.slice(0, 8);
  const rest = order.slice(8).reduce((s, [v]) => s + v, 0);
  const max = Math.max(...top.map(([v]) => Math.abs(v)), Math.abs(rest), 0.5);
  const row = (label, v) => `<div class="wf"><span>${label}</span><div class="bar"><i class="${v >= 0 ? 'up' : 'down'}" style="${v >= 0 ? `left:50%;width:${(v / max) * 50}%` : `right:50%;width:${(-v / max) * 50}%`}"></i></div><span class="v">${v >= 0 ? '+' : ''}${v.toFixed(2)}</span></div>`;
  $('#waterfall').innerHTML = top.map(([v, j]) => row(`${nice(F[j])} = ${fmt(x[j])}`, v)).join('') + row(`${F.length - 8} other measurements`, rest);
  const up = top.filter(([v]) => v > 0).slice(0, 2).map(([, j]) => nice(F[j]).toLowerCase());
  const down = top.filter(([v]) => v < 0).slice(0, 2).map(([, j]) => nice(F[j]).toLowerCase());
  $('#why').textContent = `${up.length ? `Pushing towards malignant: ${up.join(' and ')}.` : ''} ${down.length ? `Pushing towards benign: ${down.join(' and ')}.` : ''}`;
  // counterfactual (closed form for a linear model)
  const target = Math.log(t / (1 - t));
  const cur = logit(x);
  const goal = cur >= target ? target - 0.05 : target + 0.05;
  const w = M.model.coef.map((c, j) => (M.mutable.includes(j) ? c : 0));
  const norm = w.reduce((s, v) => s + v * v, 0);
  const dz = w.map((wj) => ((goal - cur) / norm) * wj);
  const changes = dz.map((d, j) => [Math.abs(d), j, x[j] + d * M.model.scale[j]]).sort((a, b) => b[0] - a[0]).slice(0, 3);
  $('#cf').textContent = `For the model to ${mal ? 'not flag' : 'flag'} this sample, the measurements would need to shift roughly like this: ${changes.map(([, j, nv]) => `${nice(F[j]).toLowerCase()} from ${fmt(x[j])} to ${fmt(nv)}`).join('; ')} (with smaller shifts elsewhere).`;
}

function load(i) {
  x = [...cases[i].values];
  sliders();
  render();
}
$('#case').addEventListener('change', (e) => load(Number(e.target.value)));
$('#reset').addEventListener('click', () => load(Number($('#case').value)));
$('#sliders').addEventListener('input', (e) => {
  const j = Number(e.target.dataset.j);
  x[j] = Number(e.target.value);
  $(`#v${j}`).textContent = fmt(x[j]);
  render();
});
document.querySelectorAll('[role="tab"]').forEach((b) =>
  b.addEventListener('click', () => {
    document.querySelectorAll('[role="tab"]').forEach((t) => t.setAttribute('aria-selected', String(t === b)));
    $('#tab-report').hidden = b.dataset.tab !== 'report';
    $('#tab-card').hidden = b.dataset.tab !== 'card';
  }),
);

const m = M.metrics;
const ci = (k) => `${m[k].toFixed(3)} [${m.ci95[k][0].toFixed(3)}, ${m.ci95[k][1].toFixed(3)}]`;
$('#card').innerHTML = `
  <h2>Model card</h2>
  <p><b>Model:</b> logistic regression on 30 standardised measurements of cell nuclei from fine-needle-aspirate images (Wisconsin Diagnostic Breast Cancer data, 569 samples, one institution). Chosen over gradient boosting because discrimination was the same under nested cross-validation (ROC-AUC ${M.nested_cv.logistic.roc_auc.toFixed(4)} vs ${M.nested_cv.gradient_boosting.roc_auc.toFixed(4)}) and a linear model can be explained exactly.</p>
  <table><thead><tr><th>Held-out test set (n = ${m.n_test})</th><th>Value [95 % bootstrap CI]</th></tr></thead><tbody>
    <tr><td>ROC-AUC</td><td>${ci('roc_auc')}</td></tr><tr><td>PR-AUC</td><td>${ci('pr_auc')}</td></tr><tr><td>Brier score</td><td>${ci('brier')}</td></tr>
    <tr><td>Sensitivity at ${m.threshold.toFixed(3)}</td><td>${ci('sensitivity')}</td></tr><tr><td>Specificity at ${m.threshold.toFixed(3)}</td><td>${ci('specificity')}</td></tr></tbody></table>
  <p><b>Threshold:</b> chosen on out-of-fold training predictions for ≥ 95 % sensitivity; on the test set sensitivity came out at ${(m.sensitivity * 100).toFixed(1)} % — below the target, which a ~50-case malignant test set can easily produce.</p>
  <p><b>Faithfulness check:</b> removing the 5 features the explanation ranks highest changes predictions by ${M.faithfulness.top_k_mean_change.toFixed(3)} on average, vs ${M.faithfulness.random_k_mean_change.toFixed(3)} for 5 random features.</p>
  <p><b>Limitations:</b> small, single-centre, 1990s data; hand-measured features rather than raw images; no external validation; no demographic data, so no subgroup analysis is possible. <b>Not for clinical use.</b></p>
  <img src="fna_curves.png" alt="ROC curve, precision-recall curve and calibration plot on the test set" loading="lazy">`;
load(cases.findIndex((c) => c.label === 'malignant'));
$('#case').value = String(cases.findIndex((c) => c.label === 'malignant'));
