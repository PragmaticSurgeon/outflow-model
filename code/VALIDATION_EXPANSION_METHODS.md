# Expanded held-out validation: inclusion rules and analysis plan

Written before the expanded run, 2026-11-27. This note fixes the rules in
advance. The run that follows it is `expanded_validation.py`; its inputs are
`validation_arms_expanded.csv`; its outputs are
`expanded_validation_results.json` and `figures/parity_expanded.png`.

## Purpose

The v6 validation compared model predictions against 11 held-out published
trial arms (root mean square error 5.42 mmHg, bias -4.92 mmHg) plus 2
phaco-only calibration arms. This expansion tests the same frozen model
against a larger held-out set assembled only from sources that need no
institutional review board approval and no new data collection:
ClinicalTrials.gov posted results, FDA pivotal-trial publications and
summary documents, and open-access published trial and cohort reports.

## Inclusion rules (fixed before the run)

An arm enters the headline analysis only if all of the following hold.

1. **Baseline.** A washed-out (unmedicated) mean baseline IOP is published,
   or the baseline type is stated exactly in the source and recorded in the
   CSV. Two NCT02024464 baselines are recovered by labelled arithmetic from
   the posted month-12 mean and the posted mean change; the CSV flags them.
2. **Follow-up.** A mean follow-up IOP at a stated timepoint is published.
   Twelve months is preferred; the actual timepoint is recorded for every
   arm and ranges from 6 to 48 months in the final set. Two NCT02024464
   month-24 means are recovered by labelled arithmetic from the posted
   baseline and the posted mean change; the CSV flags them.
3. **Codability.** The procedure maps onto the model's existing operators
   without new mechanisms: trabeculotomy or goniotomy arc, canaloplasty
   (viscodilation) arc, trabecular bypass stent count, canal scaffold,
   phacoemulsification status, and postoperative medication status as
   published. Procedures with no corresponding operator (selective laser
   trabeculoplasty, suprachoroidal stents, subconjunctival devices,
   cyclodestruction) are excluded.
4. **Traceability.** Every value is traceable to a verifiable source named
   in the CSV source column (trial name, NCT number, or full citation).
   Any value that could not be verified is excluded, not estimated.

## Fixed analysis choices (no recalibration)

- Calibration is exactly the v6 calibration: the same two solved scalars
  (KT, KD) against the same two healthy-eye targets, and the same phaco
  multiplier taken from the same 2 phaco-only arms. `v6_outflow_model.py`
  is imported unmodified.
- Per arm and per collector map, a trabecular meshwork factor is fitted by
  bisection so the untreated steady state equals the arm's published
  baseline, the published procedure is applied, and the steady-state IOP is
  read off. This is the v6 validation protocol, unchanged.
- The v6 protocol used 6 collector maps (seeds 500-505). The expanded run
  uses 24 maps (seeds 500-523) so that responder proportions can be read
  from the same map distribution. The headline prediction for each arm is
  the median across maps. The original 11 arms are re-run under the same
  protocol and reported both ways: the v6 figures as published, and the
  expanded-run figures for the identical subset.
- Responder proportions: for each arm whose source publishes a responder
  proportion with an exact definition, the predicted proportion is the
  fraction of the 24 maps whose predicted IOP meets the published
  criterion (at least 20% reduction from the arm's baseline, IOP at or
  below 18 mmHg, or unmedicated diurnal IOP between 5 and 18 mmHg).
  Arms whose published proportion or definition could not be verified are
  left out of the responder analysis and the reason is recorded.
- Summary statistics: root mean square error, bias (mean of predicted
  minus observed), and 95% limits of agreement (bias plus or minus 1.96
  times the standard deviation of the residuals), overall, for the
  original 11-arm subset, for the 20 new arms, and by procedure class.

## Exclusions recorded during harvesting

- Samuelson 2011 (US iStent pivotal): follow-up IOP was protocol-managed
  with medication toward a target, so the arm mean is not a clean
  procedure outcome; no washed-out follow-up mean is published.
- iStent infinite pivotal (Sarkisian 2023, NCT03639870): medicated
  baseline (23.5 mmHg on about 3 medication classes) in a population with
  failed prior surgery; no washed-out baseline.
- INTEGRITY (Ahmed 2025, iStent infinite vs Hydrus standalone): washed-out
  baselines are published, but no month-12 mean IOP is published, only
  responder proportions; an arm cannot enter a parity analysis without a
  follow-up mean.
- Fea 2017 (Hydrus vs selective laser trabeculoplasty): medicated baseline
  and medicated follow-up; the laser arm is also outside the model's
  operators.
- Trabectome series (Minckler 2008; Mosaed 2017): medicated baselines.
- Kahook Dual Blade series (Dorairaj 2019; ElMallah 2019; phaco-KDB
  cohort reports): medicated baselines; the Dorairaj cohort is
  angle-closure anatomy with goniosynechialysis.
- GATT cohorts (Grover 2018; 2022 mixed standalone and phaco cohort):
  medicated baselines, or pooled means only with no per-arm values.
- HORIZON 36-month report: no washout was performed after month 24, so
  the 36-month IOP is medicated.
- NCT01456390 refractory cohort: the procedure combines trabecular stents
  with a suprachoroidal stent, which has no operator in the model, in
  post-trabeculectomy refractory eyes.
- STREAMLINE real-world series (2025) and the standalone iStent infinite
  real-world series (2026): medicated baselines.
- GEMINI 2 responder proportions: the extension report's proportional
  table gives medication-free proportions, not responder proportions, and
  no exact responder percentage could be verified; the arm means are
  included, the responder comparison is not.
