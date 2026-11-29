# MODEL AUDIT v7 — Diagnosis, Scope Decision, Split Declaration, Pre-Declared Changes

Study opened 2026-11-27. Status at this writing: diagnosis complete, changes
PRE-DECLARED (Section 5, timestamped 2026-11-27T08:38Z) BEFORE any v7 code was
run. Results and verdict are appended in Section 7 after the run.

---

## 1. Kenny's scope decision (2026-11-27) — governs this study

Kenny decided the scope question explicitly on 2026-11-27:

- **The model is specific to trabecular meshwork bypass / canaloplasty-type
  procedures. Focal eye stents are dropped entirely.**
- OUT OF SCOPE (removed from the model's claims and from the validation set):
  focal trabecular bypass stents (iStent, iStent inject, iStent infinite) and
  their trial arms, including stent arms inside registry/combination studies.
- IN SCOPE: trabeculotomy / goniotomy / TM ablation arcs (KDB, GATT, OMNI
  trabeculotomy, Trabectome-type); canaloplasty and viscodilation (OMNI
  canaloplasty, STREAMLINE-type); the Hydrus canal scaffold (a canal procedure
  that splints and dilates Schlemm's canal over ~90 degrees, not a focal
  stent; Kenny explicitly expects the model to suit Hydrus); phaco-only arms
  (combination baseline).
- The stent operator may remain in the code for completeness but is declared
  out of scope. The ex vivo Toris stent comparison is reported as an
  out-of-scope diagnostic, not a validation target. Toris scaffold data stay
  in scope.
- Split-sample discipline (Kenny, 2026-11-27): some clinical data may inform
  model improvement (development subset); the rest stays untouched
  (confirmatory subset) as the honest test. Declared in Section 4 before use.

Consequence for the validation set: of the 31 held-out arms in
`validation_arms_expanded.csv`, 16 focal-stent arms are excluded
(V3, V5, V6, V7, V8, N6, N8, N9, N12, N13, N14, N16, N17, N18, N19, N20).
**15 in-scope held-out arms remain** (6 scaffold, 6 canaloplasty combo,
1 trabeculotomy arc, 2 phaco alone), plus the 2 phaco calibration arms, which
remain calibration arms and are in neither subset.

---

## 2. Diagnosis (v6, before any change)

### 2.1 In-scope error structure (from expanded_validation_results.json)

| Class | n | v6 bias (mmHg) | v6 RMSE |
|---|---|---|---|
| Scaffold (Hydrus) | 6 | **−6.06** (SD 0.61) | 6.09 |
| Phaco alone (held-out) | 2 | **+6.00** | 6.06 |
| Canaloplasty combo | 6 | −2.15 (−3.76 excl. coding-limited STREAMLINE arm) | 4.25 |
| Trabeculotomy arc | 1 | −3.07 | 3.07 |
| **In-scope total** | **15** | **−2.69** | **5.25** |

Two-sign structure: every surgical operator overshoots (predictions too low);
the phaco operator undershoots (predictions too high). Scaffold is the worst
in-scope class and the most systematic (SD 0.61 mmHg): the v6 model predicts
11.2 mmHg for every scaffold arm regardless of baseline (25.5–27.5) or
timepoint, against observed 16.6–18.1. A prediction that does not move when
its inputs move is an operator mis-specification, not noise.

### 2.2 The scaffold operator is mis-specified against the device's anatomy

In v6 `solve_network`, a scaffold arc does three things: (i) adds one stent
conductance at the arc-centre node (the inlet), (ii) imposes a canal height
floor of 28 µm over the arc, and (iii) **multiplies TM conductance by 10 over
the whole 90° span**. Item (iii) has no anatomical basis. The Hydrus device
admits aqueous through a single inlet (~260 µm diameter; Toris et al.,
Ophthalmol Glaucoma 2020 device description) into an intracanalicular
scaffold; its windows open into the canal lumen, not into the anterior
chamber. The trabecular meshwork over the scaffolded span is not bypassed.
Item (iii) double-counts the bypass and is the prime suspect for the class's
uniform −6 mmHg overshoot.

### 2.3 Time / healing (candidate: effect decay) — diagnosis says no

Across all 31 v6 held-out arms, error vs follow-up month correlates at
r = −0.11. Bias by timepoint bucket: 12 mo −3.94 (n=16), 13–18 mo −4.61,
24 mo −4.91, 36–48 mo −3.98. The overshoot is fully present at 12 months, the
earliest dense timepoint; there is no monotone growth of error with time for
a decay term to explain. Within in-scope paired arms, 12→24 month error
drift is small and inconsistent (scaffold pairs worsen by 0.3–1.2 mmHg;
GEMINI 24→36 mo improves by 0.4). **No global healing/decay term is
justified**: there is also no published decay constant separable from disease
progression and medication reintroduction to anchor one to. Rejected in
Section 5.

### 2.4 Phaco — the fitted scalar is physiologically right; the arm errors are not a facility problem

`PHACO_TM_MULT = 1.18` in v6. Published tonography (Alaghband et al., Br J
Ophthalmol 2018;102:1520–1526) measured tonographic outflow facility rising
from 0.14 to 0.17 µL/min/mmHg at 12 months after phacoemulsification, a ratio
of 1.21, with the facility rise fully accounting for the IOP fall in that
cohort. The v6 scalar sits inside the published tonographic range, so it is
not physiologically "off". But no facility multiplier consistent with
tonography can reproduce the phaco-only trial arms' 5–7 mmHg washed-out IOP
drops (which would need roughly ×1.9); washed-out RCT phaco reductions of
4.1–8.5 mmHg (systematic-review range) exceed what a facility mechanism
delivers and likely carry washout / regression-to-mean / protocol effects a
steady-state facility model cannot represent. Predicted consequence, stated
in advance: re-anchoring the scalar to the tonographic value will NOT repair
the phaco class error (+6.00), and is not intended to; it converts a constant
of unverifiable provenance into a literature measurement.

### 2.5 Canaloplasty / viscodilation and ablation operators — no literature basis to change

Viscodilation (height ×1.55, collector recruitment ×1.28 over the visco arc)
and ablation (TM ×50 in-arc) rest on declared assumptions. The v9 sensitivity
sweep already showed the canaloplasty conclusion (added benefit < 1.5 mmHg)
survives the full factor grid. Canaloplasty combo is the best in-scope
surgical class (−2.15). No published parameter value exists that would
justify changing either operator; changing them toward the residuals would
be exactly the per-class tuning this study forbids. No change.

### 2.6 Out-of-scope diagnostic: focal stents (for the record)

Stent arms (now excluded) biased −5.26 (n=16); 12 of 31 v6 predictions sat
at ≤10.5 mmHg, i.e. at the Goldmann bisection's venous floor (EVP + 0.3),
meaning the stent path's facility was effectively unbounded in the solve.
Diagnostics run during this audit: the stent lumen geometry in v6
(80 µm × 360 µm) is CORRECT for iStent inject per the FDA SSED for P170043
(central lumen 80 µm, height 360 µm, four 50 µm side outlets), so geometry is
not the error; stent placement (collector-seeking vs fixed nasal vs offset)
changed Toris gains by ≤3.7 points; septal baffles changed them by ≤3.7
points and slightly worsened Rosenquist capture. The incremental
collector-exit distribution of a stent is in fact segmental (64% within 15°,
84% within 45°), so the overshoot is not circumferential recruitment either;
it is that one idealized focal bypass draining a fully patent local segment
yields ΔC ≈ +0.17–0.29 µL/min/mmHg against Toris's measured +0.10 (one
first-generation stent). No principled global fix was identified. This is
consistent with Kenny's scope decision: focal stents are declared out of
scope rather than tuned into compliance.

**Citation flag for the manuscript (not fixed here):** the "published Toris"
values used in v6/v13 (+31.5 / +39.3 / +75.1%) could not be verified against
Toris et al. 2020's published abstract, which reports Hydrus +79±21%
(0.23→0.38 µL/min/mmHg), two iStent inject +11±16% (not significant), and one
first-generation iStent 0.28→0.38 (+36%, ΔC +0.10). The +31.5/+39.3/+75.1
triple appears to descend from the Gemini-era literature summary. [verify
against full text before any manuscript use.] Against Toris 2020 itself, the
v6 overshoot factors are ≈1.9× (one stent, %), ≈1.4× (Hydrus, %), and the
two-inject comparison is not meaningful (published value not significant).

### 2.7 Code-correctness bug found (metric-neutral)

`solve_network` computes facility as `q_conv / (IOP − EVP0)` using the fixed
constant EVP0 = 9 mmHg even when the solve's venous pressure is overridden
(ex vivo runs use EVP = 0). All percentage gains, resistance captures, and
distal shares are ratios in which the wrong denominator cancels, and the
Goldmann IOP solve uses q_conv directly, so **no published number changes**;
but absolute facility values in ex vivo configurations are inflated by
(IOP−0)/(IOP−9) (at 25 mmHg, ×1.56). Corrected, the model's ex vivo baseline
facility is ≈0.28 µL/min/mmHg, matching Toris's measured baseline range
(0.23–0.28) — a consistency check the bug was hiding.

### 2.8 EVP / pressure floor

EVP is fixed at 9 mmHg for all arms (published range 8–12). No per-arm EVP
data exist; no change. The floor saturation seen in stent arms is a stent
operator property (Section 2.6), not an EVP error; in-scope predictions do
not sit at the floor (lowest in-scope prediction: 11.2, scaffold).

---

## 3. Applicability tolerance (declared for the scope verdict)

A class **predicts within tolerance** if |bias| ≤ 2.0 mmHg AND RMSE ≤ 3.0
mmHg. Justification: ~2 mmHg is the scale of Goldmann measurement
repeatability and short-term diurnal fluctuation; a systematic error inside
measurement noise rarely changes a surgical decision, which is the use this
model claims. **Marginal**: |bias| ≤ 4.0 and RMSE ≤ 5.5. **Not at all**:
beyond marginal. Verdicts are read on the confirmatory subset primarily, with
full-set values for context, and carry small-n caveats per class.

Kenny's prior (2026-11-27) was that the model would suit larger-area
procedures (scaffold, wide-arc ablation) better than focal stents. The v6
data partly contradict the prior as stated — scaffold was the WORST class —
but for an identified reason (Section 2.2) that is an operator
mis-specification, not evidence about the scaffold concept. The verdict in
Section 7 reports what the data show after the anatomy correction, not what
the prior expects.

---

## 4. Split declaration (declared 2026-11-27T08:38Z, BEFORE any v7 run or any data-informed adjustment)

Population: the 15 in-scope held-out arms. The 2 phaco calibration arms are
excluded from both subsets (they remain calibration arms).

**Rule (deterministic, no seed):** within each procedure class, sort arms by
(follow-up months ascending, arm_id ascending as a string); assign
alternately Development, Confirmatory, Development, … starting with
Development. A class with a single arm cannot be split; its arm is assigned
to Confirmatory (test-only; it can never inform a change).

| Class | Development | Confirmatory |
|---|---|---|
| Scaffold (6) | N1, V4, N7 | N5, N3, V2 |
| Canaloplasty combo (6) | N15, V10, N10 | V1, V9, N11 |
| Phaco alone (2) | N2 | N4 |
| Trabeculotomy arc (1) | — | V11 |
| **Total** | **7** | **8** |

Discipline: mechanism-based changes from literature need no data and are
assessed on the full in-scope set, labelled exploratory. Any change whose
parameter value is informed by clinical data at all may only be informed by
the Development subset, and its honest test is the Confirmatory subset
alone. (The change set in Section 5 contains no data-informed parameter
values; the split is nonetheless applied and reported throughout, so the
confirmatory readout exists if adoption is later questioned.)

Thin-class warning, stated plainly: confirmatory n is 3 (scaffold),
3 (canaloplasty), 1 (phaco), 1 (trabeculotomy). No class has enough
confirmatory arms for a tight statistical judgment; per-class confirmatory
verdicts are directional, and the trabeculotomy and phaco classes cannot be
judged on confirmatory data alone at all.

v6 baselines on the split (from expanded_validation_results.json, no re-run):

| Subset | n | v6 bias | v6 RMSE |
|---|---|---|---|
| Development | 7 | −1.83 | 5.66 |
| Confirmatory | 8 | −3.44 | 4.86 |
| In-scope all | 15 | −2.69 | 5.25 |

---

## 5. PRE-DECLARED CHANGE SET for v7 (declared 2026-11-27T08:38Z, before implementation)

All changes are global (identical for every arm), mechanism- or
anatomy-based, with parameter values from published sources or device
anatomy — none from validation residuals. Predicted directions are stated
before running.

**C1 — Scaffold operator anatomy correction (device anatomy).**
Remove the TM conductance ×10 multiplier over the scaffold arc in
`solve_network`. Aqueous entry to the scaffolded segment is then only
through the single inlet node (existing stent conductance, retained as a
declared conservative inlet value) plus the retained canal height floor
(28 µm) over the arc. Source: Hydrus device anatomy as described in Toris
et al., Ophthalmol Glaucoma 2020 (single inlet ~260 µm; intracanalicular
scaffold spanning ~90°; windows face the canal lumen). Predicted direction:
scaffold predictions rise toward observed (bias −6.06 shrinks toward 0);
Toris Hydrus facility gain falls from +112.7% toward the published +79%;
no other class is touched by this change.

**C2 — Phaco multiplier re-anchored to published tonography (literature).**
PHACO_TM_MULT 1.18 → 1.21, the 12-month tonographic facility ratio of
Alaghband et al., Br J Ophthalmol 2018 (0.14 → 0.17 µL/min/mmHg).
Predicted direction: negligible change in all metrics (pre-declared
expectation: phaco class bias stays ≈ +6; this change is provenance, not
repair — see Section 2.4).

**C3 — Facility denominator correctness fix (code correctness).**
Facility is computed against the solve's actual venous pressure (mean of
the EVP field used) instead of the fixed EVP0 constant. Predicted
direction: zero change to any IOP prediction, percentage gain, capture, or
share (the factor cancels or is identical at default EVP — to be verified
empirically: v7 calibration must reproduce KT = 1.0873, KD = 0.2903);
absolute ex vivo facility values fall to their correct scale (baseline
≈0.28 µL/min/mmHg at 25 mmHg perfusion).

**Evaluated and REJECTED before running:**
- (a) Healing / time-decay term — no time trend in the residuals (r = −0.11;
  bias present at 12 months) and no published global decay constant
  (Section 2.3).
- (d) EVP modification — no per-arm basis; EVP 9 mmHg is mid-range
  published (Section 2.8).
- Septal baffles on by default — tested during diagnosis: Toris stent gain
  65.2% vs 68.9% (inert for the problem), Rosenquist 30° capture worsened
  (44.3→41.9 at 7 mmHg). Not adopted.
- Stent placement / geometry changes — out of scope per Section 1, and
  geometry was verified correct anyway (Section 2.6).
- Viscodilation / ablation factor changes — no published values to anchor
  to; would be residual-chasing (Section 2.5).
- Device-specific stent coding (first-generation 120 µm bore for Katz/Toris
  arms) — out of scope; noted for the record.

**Recalibration rule for v7:** none beyond the changes themselves. The two
healthy-eye calibration scalars (KT, KD) are re-solved by the identical
procedure; C1–C3 do not alter the healthy untreated eye, so they are
expected to reproduce the v6 values exactly (checked in the run).

**Ex vivo protocol for v7:** Rosenquist capture (in scope, unchanged
protocol) and Toris facility gains, with the Hydrus/scaffold figure as the
in-scope target (published +79±21%, Toris 2020) and the stent figures
reported as out-of-scope diagnostics only.

---

## 6. Files

- `v7_outflow_model.py` — copy of v6 with C1–C3 only, plus a scope header.
- `v7_validation.py` — reproduction runner (in-scope arms, 24 collector
  maps, seeds 500–523, identical protocol to expanded_validation.py).
- `v7_validation_results.json` — v6 vs v7, development / confirmatory /
  full in-scope, overall and by class, plus ex vivo results.

## 7. RESULTS AND VERDICT (appended after the pre-declared run, 2026-11-27)

Run note: the first v7 validation run was killed by a service restart after
9 of 17 arms; it was relaunched unchanged and completed. All numbers below
are from the completed run (`v7_validation_results.json`,
`v7_validation.py`). Calibration reproduced exactly: KT = 1.0873,
KD = 0.2903, identical to v6 — C3 is metric-neutral as predicted, and C1/C2
do not touch the healthy untreated eye.

### 7.1 Headline: v7 ≈ v6 within scope. The corrections are right; they are not a repair.

| Subset | n | v6 bias | v6 RMSE | v7 bias | v7 RMSE |
|---|---|---|---|---|---|
| Development | 7 | −1.83 | 5.66 | −1.90 | 5.55 |
| Confirmatory | 8 | −3.44 | 4.86 | −3.46 | 4.80 |
| In-scope all | 15 | −2.69 | 5.25 | −2.73 | 5.16 |

Per class (full in-scope set; confirmatory in brackets):

| Class | n | v6 bias / RMSE | v7 bias / RMSE |
|---|---|---|---|
| Canaloplasty combo | 6 | −2.15 / 4.25 [conf −3.82 / 3.83] | −2.20 / 4.20 [conf −3.83 / 3.84] |
| Trabeculotomy arc | 1 | −3.07 / 3.07 [conf, n=1] | −3.07 / 3.07 (unchanged) |
| Scaffold | 6 | −6.06 / 6.09 [conf −6.03 / 6.04] | −6.01 / 6.04 [conf −5.97 / 5.99] |
| Phaco alone | 2 | +6.00 / 6.06 [conf +5.10, n=1] | +5.68 / 5.75 [conf +4.78, n=1] |

### 7.2 Per-change attribution

- **C1 (scaffold anatomy): predicted direction correct, predicted magnitude
  wrong — stated plainly.** Removing the TM ×10 span multiplier moved
  scaffold predictions by only +0.05 mmHg. A decomposition run (diagnostic,
  `/tmp` experiment on the v7 module) explains why: the canal height floor
  alone contributes ΔC ≈ +0.002 µL/min/mmHg (nothing — scaffolding a canal
  segment whose TM is intact does nothing in this model, which incidentally
  supports the paper's canaloplasty skepticism), and **the entire scaffold
  effect is the single inlet node**. In the model, "Hydrus" hydraulically
  behaves as one idealized focal bypass, the same structure that overshoots
  for stents. C1 remains correct anatomy (the ×10 multiplier described a
  device that does not exist) and is retained on correctness grounds, but it
  does not fix the scaffold class.
- **C2 (phaco tonography anchor): as pre-declared, negligible.** Isolated by
  the v7-noC2 pass: phaco-arm predictions move 0.26–0.32 mmHg; overall RMSE
  5.163 (with C2) vs 5.225 (without). Provenance improved; metrics
  unchanged, exactly as predicted in Section 5.
- **C3 (facility denominator): verified metric-neutral, and it surfaced a
  genuine consistency check.** With the corrected denominator, the model's
  ex vivo baseline facility in the Toris configuration is 0.279
  µL/min/mmHg, inside Toris's measured baseline range (0.23–0.28). The bug
  had been hiding a real agreement.

### 7.3 Ex vivo (in scope)

- Rosenquist capture: identical to v6 (30°: 44.3% at 7 mmHg, 41.6% at
  25 mmHg; 120°: 75.5% / 74.9%). The ablation operator was not changed.
- Toris scaffold: facility gain +112.7% (v6) → +106.4% (v7) against Toris
  2020's +79±21%. On the corrected absolute scale, model ΔC = +0.25
  µL/min/mmHg (0.279 → 0.530) against the measured +0.15 (0.23 → 0.38):
  overshoot ≈1.7× in ΔC. Improved, not resolved — same inlet-dominance
  structure as the clinical scaffold result.
- Toris stent figures (out-of-scope diagnostic only): +68.9% / +108.2%,
  unchanged from v6 (stent operator untouched).

### 7.4 Per-class applicability verdict (tolerance declared in Section 3)

- **Canaloplasty combo: MARGINAL** — the model's best in-scope class.
  Confirmatory bias −3.83, RMSE 3.84: outside the |bias| ≤ 2 tolerance,
  inside the marginal band. Usable for ordering and relative claims, not
  for absolute IOP.
- **Trabeculotomy arc: CANNOT JUDGE on confirmatory data (n=1, −3.07,
  marginal band).** Directionally consistent with canaloplasty; the class
  needs more arms before any verdict.
- **Scaffold: NOT within tolerance.** Confirmatory bias −5.97, RMSE 5.99 —
  the worst in-scope class even after the anatomy correction. **This
  contradicts Kenny's expectation that the model would suit Hydrus.** The
  reason is structural, not conceptual: as coded, the scaffold's effect is
  one idealized inlet bypassing into a fully patent segment, and that
  structure overshoots wherever it appears. The data, not the prior, are
  reported here.
- **Phaco alone: CANNOT JUDGE (confirmatory n=1, +4.78) and structurally
  out of reach** — washed-out phaco trial drops exceed what any
  tonography-consistent facility mechanism produces (Section 2.4). Phaco
  arms function as a combination baseline, not as a class the model
  predicts.

### 7.5 Verdict and options for Kenny

**Are we in a better spot within scope? Marginally, and mostly in honesty
rather than accuracy.** v7's three changes are each independently justified
(anatomy, literature, code correctness) and none was fitted to residuals;
adopting them makes the model more defensible without making it materially
more accurate (confirmatory RMSE 4.86 → 4.80). The study's real yield is
diagnostic: within the new scope, the remaining error has two named,
structural sources — (i) any single idealized bypass inlet (the scaffold
included) draining a fully patent segment overshoots by ~2× in ΔC, ex vivo
and clinically; (ii) phaco-only trial arms contain effects no facility
model can represent. Neither has a literature-anchored parameter fix. The
one remaining lever — calibrating the bypass-inlet path against ex vivo
Toris ΔC as an explicit ex vivo calibration step, then testing clinically —
was NOT taken: it changes the model's declared calibration structure and
needs Kenny's explicit approval, and Toris's two-inject value (+11%, NS) is
itself an outlier against Hays (+34%), so the anchor is shakier than it
looks.

Options:
- **A (recommended): adopt v7 as the model of record** (correctness and
  provenance), **scope the manuscript's quantitative claims to ablation
  arcs and canaloplasty** (the classes at marginal-or-better, and the
  classes every heuristic actually concerns), report the scaffold in
  validation with its bias stated and its absolute predictions declared
  unreliable, drop stents entirely per the scope decision.
- **B: adopt v7 + take the ex vivo inlet-calibration lever** above, with a
  fresh pre-declaration and the confirmatory subset held untouched for the
  re-test. Higher potential gain, higher methodological cost, anchor risk
  as noted.
- **C: keep v6 and only scope-restrict the manuscript.** Inferior to A:
  C1 and C3 are plain correctness and there is no reason to publish a
  model whose scaffold operator contains a component known to be
  anatomically false.

**Overfitting statement.** All v7 parameter values came from published
sources or device anatomy; none from validation residuals, and the change
set (with predicted directions) was timestamped before the run. One
prediction failed honestly (C1's magnitude). Nevertheless, the same 15
in-scope arms informed the diagnosis and the test; the split discipline
bounds but does not erase that, and the confirmatory subset is small
(n=8; ≤3 per class). v7's validation is therefore **exploratory, not
confirmatory**, and any manuscript version built on it should say so, or
hold out a fresh arm set for a confirmatory pass.

### 7.6 What the scope restriction does to the manuscript's claims

Very little is lost, and something is gained. Every heuristic in the paper
— the distal-share decision boundary, the futility boundary, arc
saturation, the staged policy, the sector signs — is an ablation /
canaloplasty construct; none rests on a stent arm. The stent content in
v13 was a net liability: the Katz and iStent arms contributed the deepest
residuals and the Toris overshoot paragraph was a standing apology.
Removing the 16 stent arms changes the validation headline from the
31-arm figures (RMSE 5.45, bias −4.01) to the in-scope v7 figures
(RMSE 5.16, bias −2.73; confirmatory RMSE 4.80, bias −3.46), and the
abstract/Methods would need: (i) a scope sentence declaring the model
addresses TM bypass / canaloplasty-type procedures and not focal stents;
(ii) the Toris comparison reduced to its scaffold row, with the corrected
published values (Section 2.6 flag: the +31.5/+39.3/+75.1 triple in v13
could not be verified against Toris 2020 and should be replaced);
(iii) the scaffold's −6 mmHg class bias stated where the scaffold is
discussed, per Option A. The manuscript was not edited in this study.
