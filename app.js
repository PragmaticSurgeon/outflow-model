"use strict";
/* Outflow Decision Explorer — Lin Lab research tool.
   A regime-and-ordering explorer only. It interpolates the published
   model-of-record (v7) result tables; it does not run the solver and it
   does not predict any individual patient's pressure.
   (c) 2026 Ken Y. Lin, MD, PhD. All rights reserved. */

/* ================= Embedded verified model data ================= */
/* Distal-share sweep, reference surgical eye (untreated IOP 24 mmHg,
   EVP 9 mmHg), medians over 5 collector maps.
   Source: HEURISTICS_v14.md, Heuristic 1 table (v7 headline re-run;
   numerically identical to v6_results.json q2_distal_sweep). */
const DISTAL_SWEEP = [
  { share: 18.6, abl180: 12.40, abl360: 11.55, abl180visco: 12.16, maximal: 11.46 },
  { share: 27.1, abl180: 14.11, abl360: 12.97, abl180visco: 13.70, maximal: 12.85 },
  { share: 32.9, abl180: 15.48, abl360: 14.11, abl180visco: 14.90, maximal: 13.96 },
  { share: 40.6, abl180: 17.61, abl360: 15.87, abl180visco: 16.84, maximal: 15.68 },
  { share: 49.7, abl180: 20.57, abl360: 18.43, abl180visco: 19.80, maximal: 18.20 },
  { share: 59.0, abl180: 24.67, abl360: 21.87, abl180visco: 23.95, maximal: 21.59 }
];
/* Arc-saturation curve, low-distal regime (share 18.6%), contiguous arc.
   Source: HEURISTICS_v14.md, Heuristic 3. */
const ARC_POINTS = [
  { arc: 90, iop: 14.24 }, { arc: 180, iop: 12.50 },
  { arc: 270, iop: 11.80 }, { arc: 360, iop: 11.49 }
];
const SPLIT3_BONUS_180 = 0.33; /* mmHg, 3x60 vs contiguous 180, at 18.6% share */
const REFERENCE_BASELINE = 24;
const EVP = 9;
const PHACO_FACILITY_MULT = 1.21; /* Alaghband 2018 tonographic ratio, as in model v7 */
const VALIDATION = { bias: -2.73, rmse: 5.16 }; /* v7, in-scope, exploratory */
const AGREEMENT_KEY = "outflowExplorerAgreement.v1";

/* ================= Pure logic (also exercised by tests) ================= */
function lerp(x, x0, x1, y0, y1) {
  if (x1 === x0) return y0;
  return y0 + (y1 - y0) * ((x - x0) / (x1 - x0));
}
function interpSweep(share, key) {
  const t = DISTAL_SWEEP;
  if (share <= t[0].share) return t[0][key];
  for (let i = 1; i < t.length; i++) {
    if (share <= t[i].share) return lerp(share, t[i - 1].share, t[i].share, t[i - 1][key], t[i][key]);
  }
  return t[t.length - 1][key];
}
function interpArcLow(arc) {
  const t = ARC_POINTS;
  if (arc <= 0) return REFERENCE_BASELINE;
  if (arc < t[0].arc) return lerp(arc, 0, t[0].arc, REFERENCE_BASELINE, t[0].iop);
  for (let i = 1; i < t.length; i++) {
    if (arc <= t[i].arc) return lerp(arc, t[i - 1].arc, t[i].arc, t[i - 1].iop, t[i].iop);
  }
  return t[t.length - 1].iop;
}
/* Fraction of the low-distal 180->360 gain achieved by a given arc (arc-curve shape). */
function arcGainFraction(arc) {
  const total = ARC_POINTS[1].iop - ARC_POINTS[3].iop; /* 180->360 gain at low distal */
  if (arc <= 180) return 0;
  return (ARC_POINTS[1].iop - interpArcLow(arc)) / total;
}
/* Model estimate (reference framing, baseline 24) for an arbitrary plan at a
   given distal share, built only from the two published tables. */
function planEstimateReference(plan, share) {
  if (plan.arc >= 360 && plan.visco && plan.viscoArc >= 360 && !plan.split) {
    return interpSweep(share, "maximal"); /* published column, exact */
  }
  const abl180 = interpSweep(share, "abl180");
  const abl360 = interpSweep(share, "abl360");
  const gain180to360 = abl180 - abl360;
  let est;
  if (plan.arc <= 180) {
    /* Below 180: scale the low-distal arc curve's shortfall from 180 by the
       ratio of this share's total ablation effect to the low-distal one. */
    const lowShortfall = interpArcLow(plan.arc) - ARC_POINTS[1].iop;
    const lowEffect = REFERENCE_BASELINE - ARC_POINTS[1].iop;
    const thisEffect = REFERENCE_BASELINE - abl180;
    est = abl180 + lowShortfall * (thisEffect / lowEffect);
  } else {
    est = abl180 - gain180to360 * arcGainFraction(plan.arc);
  }
  if (plan.split && plan.arc > 0) {
    /* Split bonus is published only for 3x60 at 180 total degrees, low distal;
       apply it scaled by the treated fraction, as an ordering adjustment. */
    est -= SPLIT3_BONUS_180 * Math.min(1, plan.arc / 180);
  }
  if (plan.visco && plan.arc > 0) {
    /* Viscodilation benefit over ablation alone at 360 visco arc, from the
       sweep (maximal vs abl360 embeds 360 ablation; use abl180visco-abl180
       as the published added benefit at matched ablation). */
    const benefitAt180 = interpSweep(share, "abl180") - interpSweep(share, "abl180visco");
    est -= benefitAt180 * Math.min(1, plan.viscoArc / 360);
  }
  return est;
}
/* Rescale to the entered baseline (proportional approximation, labelled in
   the UI) and apply the model's phaco facility mechanism. */
function adjustEstimate(estRef, baseline, phaco) {
  let est = estRef * (baseline / REFERENCE_BASELINE);
  if (phaco) est = EVP + (est - EVP) / PHACO_FACILITY_MULT;
  return est;
}
/* Plausible range from validation error: centre shifted by -bias (the model
   overpredicts surgical effect, so observed values centre above estimates),
   half-width = RMSE. */
function plausibleRange(est) {
  const centre = est - VALIDATION.bias;
  return [centre - VALIDATION.rmse, centre + VALIDATION.rmse];
}
/* Crossings, in the reference framing (baseline 24, no phaco): the distal
   share at which a sweep column reaches the target. */
function crossingShare(key, target) {
  const t = DISTAL_SWEEP;
  for (let i = 1; i < t.length; i++) {
    const a = t[i - 1], b = t[i];
    if ((a[key] - target) * (b[key] - target) <= 0 && a[key] !== b[key]) {
      return lerp(target, a[key], b[key], a.share, b.share);
    }
  }
  return null;
}
function classifyRegime(share, target) {
  const suff = crossingShare("abl180", target);
  const fut = crossingShare("maximal", target);
  if (fut !== null && share > fut) return "futility";
  if (suff !== null && share <= suff) return "tm-sufficient";
  return "distal";
}
/* Sector hypothesis text. Grades NEVER enter any numeric function above. */
function sectorHypothesisText(grades) {
  const bad = grades.filter(g => g.hyperemia >= 2 && g.reflux >= 2);
  const anyHigh = grades.some(g => g.hyperemia >= 2);
  if (bad.length >= 2) {
    return "Hypothesis only (unvalidated): " + bad.length + " quadrants show the grade pattern the model associates with distal flow failure (non-clearing, non-refluxing sectors in several quadrants). In the model this is the practical trigger pattern for the futility regime: if it is seen intraoperatively across several quadrants, the model predicts that no in-scope MIGS option reaches target and the plan should move to a non-MIGS option. This pattern has not been tested prospectively.";
  }
  if (anyHigh) {
    return "Hypothesis only (unvalidated): at least one quadrant is graded as non-clearing. In the model, a non-clearing sector localises distally only when reflux is also lost in that sector; a non-clearing sector that still refluxes points upstream or to a whole-circumference TM problem. Use the graded ordering of reflux, not a binary call. This sign was not tested by the trial-arm validation.";
  }
  return "Hypothesis only (unvalidated): no quadrant is graded as non-clearing. In the model, sector-level TM block alone produces no hyperemia sign (clearing stays near 0.92 of control), so an absence of the sign does not exclude upstream disease. The sector score is a proposal for prospective testing, not a validated instrument.";
}

/* ================= Gate logic ================= */
function gateState(storage) {
  try { return storage.getItem(AGREEMENT_KEY) === "agreed" ? "agreed" : "pending"; }
  catch (e) { return "pending"; }
}
function recordAgreement(storage) {
  try { storage.setItem(AGREEMENT_KEY, "agreed"); } catch (e) { /* session-only by design */ }
}

/* ================= Theme (dark mode) ================= */
/* A local display preference only: kept on this device, never sent
   anywhere. Defaults to light; the toggle is manual and does not
   follow the operating-system preference. */
const THEME_KEY = "outflowExplorerTheme";
function storedTheme(storage) {
  try { return storage.getItem(THEME_KEY) === "dark" ? "dark" : "light"; }
  catch (e) { return "light"; }
}
function nextTheme(current) { return current === "dark" ? "light" : "dark"; }
function recordTheme(storage, theme) {
  try { storage.setItem(THEME_KEY, theme); } catch (e) { /* display still switches for this page view */ }
}
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  const btn = document.getElementById("themeToggle");
  if (btn) {
    btn.textContent = theme === "dark" ? "Light mode" : "Dark mode";
    btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
  }
}
function initTheme() {
  let theme = storedTheme(window.localStorage);
  applyTheme(theme);
  const btn = document.getElementById("themeToggle");
  if (btn) {
    btn.addEventListener("click", () => {
      theme = nextTheme(theme);
      recordTheme(window.localStorage, theme);
      applyTheme(theme);
    });
  }
}

/* ================= Browser wiring ================= */
const PEARLS = [
  "Distal share sets the ceiling: 180 degrees of ablation reaches a 15 mmHg target up to a distal share of about 32 percent, and an 18 mmHg target up to about 42 percent. These are ordering boundaries and upper bounds, not promises for an individual eye.",
  "Do not buy viscodilation for pressure: in the model it never added 1.5 mmHg at any distal level (maximum 0.77 mmHg). The lever that grows with distal share is arc extension, which recruits stenotic collectors in parallel.",
  "Futility is a regime, not a failure of technique: above a distal share of roughly 37 percent (target 15) or 49 percent (target 18), no in-scope MIGS option reaches target. Change the operation rather than widening the MIGS procedure.",
  "Saturation is at 270 degrees, not 180: marginal gains fall from 1.74 to 0.69 to 0.31 mmHg across successive 90-degree steps, and the re-closure penalty erases the 270-to-360 gain. Split arcs (three 60-degree arcs) beat a contiguous 180 in the model at half the circumference.",
  "Stage the operation: ablate 180 degrees first; escalate only if the response demands it. In the low-distal regime the staged policy costs 1.21 mmHg against upfront maximal treatment and saves 540 treated degrees; where distal disease dominates it converges to the maximal treatment at no extra cost."
];
const QUADRANTS = ["Superior", "Nasal", "Inferior", "Temporal"];

function fmt(x, d) { return (Math.round(x * Math.pow(10, d)) / Math.pow(10, d)).toFixed(d); }

function initTool() {
  const $ = id => document.getElementById(id);
  const sectorGrid = $("sectorGrid");
  QUADRANTS.forEach((q, i) => {
    const row = document.createElement("div");
    row.className = "sector-row";
    row.innerHTML =
      '<span class="q-name">' + q + '</span>' +
      '<label>Hyperemia <select id="hyp' + i + '">' +
      [0, 1, 2, 3].map(v => '<option value="' + v + '"' + (v === 0 ? " selected" : "") + ">" + v + "</option>").join("") +
      "</select></label>" +
      '<label>Reflux loss <select id="ref' + i + '">' +
      [0, 1, 2, 3].map(v => '<option value="' + v + '"' + (v === 0 ? " selected" : "") + ">" + v + "</option>").join("") +
      "</select></label>";
    sectorGrid.appendChild(row);
  });
  $("pearls").innerHTML = PEARLS.map(p => "<li>" + p + "</li>").join("");

  function readGrades() {
    return QUADRANTS.map((_, i) => ({
      hyperemia: parseInt($("hyp" + i).value, 10),
      reflux: parseInt($("ref" + i).value, 10)
    }));
  }
  function render() {
    const baseline = parseFloat($("baseline").value) || REFERENCE_BASELINE;
    const target = parseFloat($("target").value) || 15;
    const share = parseFloat($("share").value);
    const phaco = $("phaco").checked;
    $("shareOut").textContent = fmt(share, 1) + "%";
    $("arcOut").textContent = $("arc").value + "°";
    $("viscoArcOut").textContent = $("viscoArc").value + "°";

    const regime = classifyRegime(share, target);
    const suff = crossingShare("abl180", target);
    const fut = crossingShare("maximal", target);
    const rb = $("regimeBox");
    if (regime === "tm-sufficient") {
      rb.className = "regime ok";
      rb.textContent = "TM-sufficient regime. At an assumed distal share of " + fmt(share, 1) +
        "%, 180 degrees of ablation reaches the " + fmt(target, 1) + " mmHg target in the model" +
        (suff ? " (sufficiency boundary near " + fmt(suff, 1) + "% for this target)" : "") +
        ". Additional arc or viscodilation buys little; tissue-sparing and split geometries are favoured.";
    } else if (regime === "distal") {
      rb.className = "regime mid";
      rb.textContent = "Distal regime. At an assumed distal share of " + fmt(share, 1) +
        "%, 180 degrees of ablation alone does not reach the " + fmt(target, 1) +
        " mmHg target in the model, but the maximal in-scope option does" +
        (fut ? " (futility boundary near " + fmt(fut, 1) + "% for this target)" : "") +
        ". The lever that grows here is arc extension, not viscodilation.";
    } else {
      rb.className = "regime bad";
      rb.textContent = "Futility zone. At an assumed distal share of " + fmt(share, 1) +
        "%, even the most extensive in-scope treatment (360 degrees of ablation plus 360 degrees of viscodilation) does not reach the " +
        fmt(target, 1) + " mmHg target in the model. Escalating within MIGS is not the supported move.";
    }
    const fb = $("futilityBox");
    if (regime === "futility") {
      fb.hidden = false;
      fb.textContent = "Futility warning: for this target, the model places the futility boundary near " +
        (fut ? fmt(fut, 1) + "% distal share" : "the top of the swept range") +
        ". Above it, plan a non-MIGS option rather than a wider or viscodilated MIGS procedure. Boundary positions are upper bounds under the model's exploratory validation.";
    } else { fb.hidden = true; }

    const chosen = {
      arc: parseInt($("arc").value, 10), split: $("split").checked,
      visco: $("visco").checked, viscoArc: parseInt($("viscoArc").value, 10)
    };
    const plans = [
      { name: "Your plan (" + chosen.arc + "° ablation" + (chosen.split ? ", split x3" : "") + (chosen.visco ? ", + viscodilation " + chosen.viscoArc + "°" : "") + ")", plan: chosen },
      { name: "180° ablation", plan: { arc: 180, split: false, visco: false, viscoArc: 0 } },
      { name: "270° ablation", plan: { arc: 270, split: false, visco: false, viscoArc: 0 } },
      { name: "Split 3 x 60° ablation (180° total)", plan: { arc: 180, split: true, visco: false, viscoArc: 0 } },
      { name: "180° ablation + 360° viscodilation", plan: { arc: 180, split: false, visco: true, viscoArc: 360 } },
      { name: "Maximal in scope (360° ablation + 360° viscodilation)", plan: { arc: 360, split: false, visco: true, viscoArc: 360 } }
    ];
    const tbody = document.querySelector("#planTable tbody");
    tbody.innerHTML = plans.map(row => {
      const est = adjustEstimate(planEstimateReference(row.plan, share), baseline, phaco);
      const r = plausibleRange(est);
      return "<tr><td>" + row.name + "</td><td>" + fmt(est, 1) + "</td><td>" +
        fmt(Math.max(0, r[0]), 1) + " – " + fmt(r[1], 1) + "</td><td>" +
        (est <= target ? "Yes (estimate)" : "No") + "</td></tr>";
    }).join("");

    /* Grades affect this text only — never the numbers above. */
    $("sectorText").textContent = sectorHypothesisText(readGrades());
  }
  document.querySelectorAll("#inputs input, #inputs select").forEach(el => {
    el.addEventListener("input", render);
    el.addEventListener("change", render);
  });
  render();
}

function initGate() {
  const gate = document.getElementById("gate");
  const declined = document.getElementById("declined");
  const tool = document.getElementById("tool");
  function show(el) {
    [gate, declined, tool].forEach(x => { x.hidden = x !== el; });
    window.scrollTo(0, 0);
  }
  let toolInit = false;
  function openTool() {
    if (!toolInit) { initTool(); toolInit = true; }
    show(tool);
  }
  if (gateState(window.sessionStorage) === "agreed") openTool(); else show(gate);
  document.getElementById("agreeBtn").addEventListener("click", () => {
    recordAgreement(window.sessionStorage);
    openTool();
  });
  document.getElementById("declineBtn").addEventListener("click", () => show(declined));
  document.getElementById("reconsiderBtn").addEventListener("click", () => show(gate));
  document.getElementById("reviewBtn").addEventListener("click", () => show(gate));
}
if (typeof document !== "undefined") {
  document.addEventListener("DOMContentLoaded", () => { initTheme(); initGate(); });
}
if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    DISTAL_SWEEP, ARC_POINTS, VALIDATION, AGREEMENT_KEY, THEME_KEY,
    interpSweep, interpArcLow, planEstimateReference, adjustEstimate,
    plausibleRange, crossingShare, classifyRegime, sectorHypothesisText,
    gateState, recordAgreement, storedTheme, nextTheme, recordTheme
  };
}
