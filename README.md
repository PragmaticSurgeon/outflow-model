# Outflow Decision Explorer — Lin Lab Research Tool

A static, single-page web platform built from the two-ring model of human
conventional outflow (model of record: v7). It is a **regime-and-ordering
explorer** for trabecular ablation and canaloplasty planning. It is not a
medical device, it does not predict any individual patient's pressure, and it
must not be used for patient-specific decisions or counselling.

© 2026 Ken Y. Lin, MD, PhD. All rights reserved. The model, its content, and
this tool may not be reproduced or redistributed without permission.

## Contents

| File | Purpose |
|---|---|
| `index.html` | The page: disclaimer gate, declined state, and the tool. |
| `app.js` | All logic: embedded published model tables, interpolation, regime classification, gate handling. Vanilla JavaScript, no dependencies. |
| `styles.css` | Styling. No external fonts, images, or requests of any kind. |
| `test_platform.js` | Node verification suite (gate logic, published check points, sector-grade isolation). Run: `node test_platform.js`. |
| `README.md` | This file. |
| `PLATFORM_NOTES.md` | Mapping of each manuscript platform claim to what the built platform actually does. |

The platform functions fully offline. It makes no network requests, loads no
external resources, sets no cookies, and collects no user data.

## How to open it locally

Open `index.html` in any modern browser (double-click the file, or serve the
folder, e.g. `python3 -m http.server` inside this folder and visit
`http://localhost:8000`). Keep `index.html`, `app.js`, and `styles.css`
together in the same folder.

You will land on the disclaimer gate first (see below). Click **I Agree** to
enter the tool.

## The disclaimer gate

The page always opens on a legal disclaimer screen before any tool access.
The disclaimer states that the tool is a research and educational tool based
on a published mathematical model; that it is not a medical device; that it
does not provide medical advice and is not a substitute for clinical judgment;
that its outputs are model estimates with stated error bounds (exploratory
validation: bias −2.73 mmHg, RMSE 5.16 mmHg, in-scope) and must not be used
for patient-specific decisions or counselling; that no patient data should be
entered; and that use is at the clinician's own professional discretion.

- **I Agree** records the agreement in `sessionStorage` only and reveals the
  tool. The record lasts for the browser session (tab) only: closing the tab
  or starting a new session re-presents the gate. Nothing is written to
  `localStorage`, no cookie is set, and nothing is transmitted anywhere.
- **Decline** leaves the tool inaccessible and shows a brief closed message
  with an option to return to the disclaimer. Nothing is recorded.
- A **Review Disclaimer** button in the tool footer re-displays the gate text
  without clearing the session agreement.

The copyright notice (© 2026 Ken Y. Lin, MD, PhD. All rights reserved, with a
no-reproduction line) appears on the gate, on the declined screen, and in the
tool footer.

## What the tool does

Inputs: baseline IOP, target IOP, an assumed distal resistance share (a model
variable with no direct preoperative measurement, explored as a range),
combined phacoemulsification, the planned in-scope procedure (ablation arc,
contiguous or split, canaloplasty/viscodilation toggle and arc), and sector
grades by quadrant.

Outputs: the regime classification (TM-sufficient / distal regime / futility
zone) for the reference-eye framing, a futility warning when the target is
unreachable in scope, a side-by-side comparison of six plans (the chosen plan,
180°, 270°, split 3×60°, 180° + viscodilation, and the maximal in-scope
option) as model estimates with plausible ranges derived from the validation
error, the five clinical pearls that survived validation, and the sector
hypothesis text.

Design rules enforced in code and covered by tests:

- **No single-number patient prediction.** Every estimate is shown with its
  validation-error range and labelled a model estimate.
- **Sector grades never touch the numbers.** Hyperemia/reflux grades change
  only the hypothesis text, which is labelled "Hypothesis only (unvalidated)"
  throughout. The sector sign was not tested by the trial-arm validation.
- **Scope.** Only ablation arcs and canaloplasty appear. Focal stents are out
  of scope; the canal scaffold is deliberately not offered as a plan because
  it is the model's weakest class (bias about −6 mmHg).

## Data provenance

All numbers are interpolated from the published model-of-record (v7) result
tables in `~/workspace/outflow-model/v6/HEURISTICS_v14.md` (v7 headline values
are numerically identical to the v6 run except the scaffold facility gain):

- the distal-share sweep (Heuristic 1 table: emergent distal share vs median
  post-treatment IOP over five collector maps, reference eye at 24 mmHg);
- the arc-saturation curve at 18.6% distal share (Heuristic 3);
- the split-arc advantage at 180 total degrees (0.33 mmHg, 3×60 vs
  contiguous);
- the phaco facility multiplier ×1.21 (Alaghband 2018 tonographic ratio, as
  used in model v7), applied as EVP + (IOP − EVP)/1.21;
- validation error: bias −2.73 mmHg, RMSE 5.16 mmHg (`v7_validation_results.json`,
  15 held-out in-scope arms, exploratory).

Two labelled approximations: estimates are rescaled in proportion to the
baseline IOP entered (the model runs are for the reference eye at 24 mmHg),
and intermediate arcs/shares are linearly interpolated between published
table points. Both are stated on the page.

## Verification

`node test_platform.js` — 24 checks, all passing: gate state machine with a
session-storage stub (fresh session gated, agree persists for the session
only, new session re-gated, decline records nothing); the three published
check points (sufficiency crossing near 31–32% and the printed "up to about
32%" rule for the 15 mmHg target; futility crossing 37.6% ≈ 37%; arc marginal
gains 1.74 > 0.69 > 0.31 mmHg); exact reproduction of published table anchors
through the plan estimator; viscodilation benefit below the 1.5 mmHg threshold
at every swept share; and byte-identical numeric outputs regardless of sector
grades.

Browser wiring was additionally exercised with a DOM-stub smoke test
(16 checks: gate → decline → reconsider → agree → tool render → futility
warning at 50% share → grade changes alter text only → review disclaimer).
Headless screenshots could not be produced in the build environment (the
available Chromium is policy-restricted and refuses headless startup), so
visual proofing should be done on first open in a regular browser.

## Deployment to the Lin Lab site (later, approval-gated)

**Do not deploy without Kenny's explicit approval.** The Lin Lab site
(lin.hs.uci.edu) is approval-gated: audit first, no changes without approval.
When approval is given:

1. Copy `index.html`, `app.js`, and `styles.css` to the approved location on
   the site (a dedicated page/subdirectory for the tool, e.g.
   `lin.hs.uci.edu/outflow-explorer/`). No server-side components are needed;
   the site only has to serve three static files.
2. Verify on the **public** page, not in the editor preview: the Lin Lab
   front end is known to strip some elements from Custom HTML blocks, so
   confirm the gate, both buttons, the sliders, and the results table all
   render and respond on the live page. If the platform strips the markup,
   host the three files as plain static files outside the CMS block system
   instead.
3. Replace the manuscript's platform URL placeholder with the live URL only
   after the public page is verified working.
4. Re-run `node test_platform.js` against the deployed copies if any file was
   edited during deployment.
