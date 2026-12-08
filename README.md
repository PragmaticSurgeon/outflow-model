# Two-ring outflow model v8

Analysis archive accompanying manuscript v21 by Kyrillos Gendy and Ken Y. Lin. Both authors reviewed and approved the manuscript, the supplement and the archive `Outflow_v8_v21.zip` on December 5, 2026. Model v8 is the version that belongs to the approved manuscript. The public v7 snapshot underlying this revision is `f2ffc639512020e2d1d35b7a2ba60d14d579f47d` in [PragmaticSurgeon/outflow-model](https://github.com/PragmaticSurgeon/outflow-model/tree/f2ffc639512020e2d1d35b7a2ba60d14d579f47d/code).

## Licenses

The model and explorer source code are released under the [MIT License](LICENSE). Copyright © 2026 Ken Y. Lin, MD, PhD.

The authors release the following supporting data under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Cite Kyrillos Gendy and Ken Y. Lin, the model version, and the source studies identified in the ledger.

- `input/clinical_arms.csv` (S1 Dataset)
- `output/benchmark.csv` (S2 Dataset)
- `output/results.json` (S3 Dataset)

These grants also apply to the corresponding files in the approved archive. The source publications retain their own terms.

## What this repository holds

- `Outflow_v8_v21.zip` is the approved archive, unchanged. Its SHA-256 is `6DE7DFEF4555ED5A3DF77847D3A51EB47D57050D16E0984C51C80CE5A87DF7F4`. `manuscript_v21.docx` and `supplement_v21.docx` are the same files as the ones inside it.
- The v8 files (`analysis/`, `figures/`, `input/`, `output/`, `paper/`, `website/`, `index.html`, `reproduce.py`, `requirements.txt` and the two Word documents) are the extracted contents of that ZIP. Seven files differ from it. `website/index.html` and `index.html` open on the disclaimer gate and carry the dark-mode toggle of the v7 site. `website/gate.css` and `website/gate.js` are new. `analysis/render.py` writes the two new asset paths into the root page. `analysis/verify.py` checks the gate on both pages. `README.md` is this file. Every other v8 file is byte-identical to its ZIP entry.
- `app.js`, `styles.css` and `code/` are the v7 release, unchanged from the commit above. They are kept for reference and the v8 pages do not load them. The v7 page and the v7 README, which `index.html` and `README.md` replace, remain available at that commit.

## Open the results

- `manuscript_v21.docx` is the revised English paper and includes four regenerated figures. `supplement_v21.docx` contains the clinical comparison rows, responder results, default scenarios, matched calibration test and dilation sensitivity.
- Open `index.html` at the repository root or `website/index.html` in a browser. All assets are local. Both pages show the Disclaimer and Terms of Use first. I Agree opens the explorer for the current tab session and Decline keeps it closed. Unknown distal index shows all six scenarios. Selecting a scenario compares seven procedures for the chosen target and phaco setting. The tool does not accept patient identifiers. The pages inside the ZIP are the same explorer without the gate.
- `input/clinical_arms.csv` contains all 33 original record identifiers with their status and source notes. `output/benchmark.csv` contains the 14 evaluated records and two historical controls. The `maps` arrays in `output/results.json` give each individual run used for the pressure benchmark. Related arms and repeat visits share study families.
- `figures/` contains four PNGs. `output/results.json` is the common numerical source for the figures, both Word documents and `website/scenarios.js`. Figure 4 distinguishes the historical controls from the pressure benchmark.

## Reproduce

Use Python 3.12 in a fresh virtual environment. In a terminal at the repository root, or at the root of the extracted ZIP, run the following commands with that interpreter.

~~~shell
python -m pip install -r requirements.txt
python reproduce.py
~~~

The full build recalculates the hydraulic solutions and rewrites the output tables, figures, website data and Word documents. The scripts resolve paths relative to themselves. The original submission files and GitHub access are unnecessary. To recheck the existing outputs, run `python analysis/verify.py`. An optional additional check, `node analysis/verify_site.js`, exercises the actual explorer decision logic.

Test environment: Python 3.12.14, NumPy 2.3.5, SciPy 1.16.3, Matplotlib 3.10.7 and python-docx 1.2.0. Fixed seeds identify synthetic maps. Compare numerical results with a floating-point tolerance across platforms. Word package timestamps can differ. The full build was also repeated on Python 3.15.2 with NumPy 2.5.5, SciPy 1.18.1, Matplotlib 3.11.2 and python-docx 1.2.0, because the pinned versions in `requirements.txt` are not published for Python 3.15. All 1,805 numerical values in `output/results.json` agreed within 2 × 10⁻¹³.

## Changes affecting interpretation

1. The hydraulic solver now enforces nodal and whole-network flow balance along with the imposed inflow condition. The healthy calibration fits both targets simultaneously. Baseline fits require a bracketed solution. An independent fixed-point absolute-pressure calculation checks an ablation case using the same anatomy.
2. Ablation uses fractional coverage at angular cell boundaries, including overlapping or split arcs. The equivalent total angle is exact under mesh refinement. This affects comparisons with earlier numerical audits using binary masks.
3. All clinical summaries are recomputed from the revised ledger. Two historical controls and 16 focal-stent records remain separate. V11 retains its inherited numbers solely as a source-tracing record and is excluded from every scored result. Reinstate it only after identifying the exact cohort, procedure, medication state, time point and primary table or figure.
4. The manuscript reports the six-level interpolation, map-specific ranges, within-map differences, and sensitivity to the assumed dilation operator. Both the reference sweep and a sweep refitted to matched actual preoperative IOP are available. The two sweeps answer different questions. A separate same-target experiment changes canal stiffness while refitting both healthy targets and each preoperative IOP. This can reverse target attainment near 15 mmHg.
5. For the clinical benchmark, the error convention is predicted minus observed. The 14 observations yield RMSE 4.00620 mmHg and mean error −1.45061 mmHg. In the randomized HYDRUS II comparison the direction is correct but the modeled pressure contrast is substantially larger than observed. The clinical data do not determine a personalized threshold.
6. The explorer uses unrounded per-map results for both target indicators. The figure interpolates between snapshots. The explorer displays only solved reference snapshots. Neither workflow estimates an individual patient's distal index.

## Analysis files

| File | Purpose |
| --- | --- |
| analysis/model.py | Anatomy, conductances, pressure and flow boundaries, solver, calibration, procedures and original perturbation designs |
| analysis/run.py | Reference and matched-baseline sweeps, same-target calibration, adapted mesh, clinical scoring and orchestration |
| analysis/sensitivity.py | Dilation grid, reduced canal coupling and one-at-a-time perturbations |
| analysis/render.py | Regenerate all four figures, the benchmark CSV, the explorer data and the root page from saved results |
| analysis/verify.py | Independently solve one hydraulic witness, recalculate a crossing and the benchmark errors, compare embedded figures and website data, check the disclaimer gate on both pages |
| analysis/verify_site.js | Exercise the JavaScript target classification across 504 combinations |
| paper/ | Manuscript and supplement build scripts, retained author metadata, prior equations and reference strings |
| website/ | Explorer page and logic (`index.html`, `explorer.js`, `style.css`), scenario data written by `analysis/render.py` (`scenarios.js`), disclaimer gate and dark-mode toggle (`gate.css`, `gate.js`) |

## Website

The root `index.html` and `website/index.html` both open the v8 explorer and use the same unrounded scenario arrays. `analysis/render.py` writes the root page from `website/index.html`, so edit only the latter. For the existing GitHub Pages site served from the repository root, the root `index.html` and its `website/` assets belong in the same commit as the analysis, inputs and reproduction materials.

The disclaimer gate, the declined notice, the Review Disclaimer button and the dark-mode toggle are carried over from the v7 site. The gate paragraph on model estimates now describes v8: the comparison covered 14 clinical observations, with RMSE 4.01 mmHg and bias −1.45 mmHg, and the paragraph states that these figures summarize the comparison between the model and published data. `analysis/verify.py` checks those three figures against `output/results.json`. Agreement is kept in `sessionStorage` for the tab session and the theme choice in `localStorage`. Nothing is transmitted.

Record the new public commit permalink in the paper once that revision exists. After the site is deployed, check there that the header shows v8 and that the median maximal-procedure pressure in the third standalone scenario is above a 15.02-mmHg target and below a 15.03-mmHg target.

## Changes since manuscript v20

The hydraulic parameters and clinical observations are unchanged from v8-rc1. Figure 2 labels and defines the septal-baffle sensitivity. Table S3 lists all four Figure 1 curves. The sector experiment retains edge-level diagnostic summaries in output/results.json under sector_partition. The code checks hydraulic power balance across the distal network and verifies the conductance-weighted pressure gradients that account for the effect of the nasal collector lesion. The manuscript and supplement cite all supplementary tables and distinguish the within-map arc contrast from subtracting two across-map medians.

## Changes since v8-rc2

The hydraulic code, parameters, clinical observations, figures and numerical results are unchanged from v8-rc2. The version label in `output/results.json` and `website/scenarios.js` is now v8. `input/v7_matched_predictions.csv` now holds the v7 predictions. The rc2 package held the v6-calibration predictions from `code/expanded_validation_results.json` under the v7 label and reported 5.37326 and −2.66160 mmHg. The manuscript and supplement build scripts now produce the current author text. This includes the description of the historical controls and the HORIZON comparison record, the limitation on the distal resistance partition, a Clinical pearls section and an abstract sentence whose figures are read from `output/results.json`, citation ranges, and the reordered supplement sections. `analysis/verify.py` accepts citation ranges.

## Checks performed for this release

These checks were run on December 5, 2026 on Windows 11 with Python 3.15.2, NumPy 2.5.5, SciPy 1.18.1, Matplotlib 3.11.2 and python-docx 1.2.0.

1. `python analysis/verify.py` passed on the repository files and on a fresh extraction of `Outflow_v8_v21.zip`.
2. `python reproduce.py` in a clean copy of the repository files completed with 8,433 hydraulic solves. All 1,805 numerical values in `output/results.json` agreed with the shipped file within 2 × 10⁻¹³. The text of both rebuilt Word documents equalled the shipped documents, and the rebuilt root `index.html` equalled the shipped page.
3. `python analysis/compare_versions.py` gave RMSE 5.28115 mmHg and mean error −2.70720 mmHg for v7, and 4.00620 mmHg and −1.45061 mmHg for v8.
4. Every v8 file other than the seven listed above was compared byte for byte with its entry in `Outflow_v8_v21.zip`. The v7 files were compared with their git blob hashes at the parent commit.
5. Both entry pages were served locally and opened in a browser in a fresh session. Decline showed the closed notice. Return to Disclaimer returned to the gate. I Agree opened the explorer, with v8 in the header and six scenarios. Review Disclaimer returned to the gate. The dark-mode toggle switched the gate and the explorer.
6. The 504 procedure and target combinations of `analysis/verify_site.js` were evaluated inside both loaded pages with the explorer's own functions, not with Node.js. All agreed, and the median maximal-procedure result in the third standalone scenario switched between the 15.02-mmHg and 15.03-mmHg targets.

## Same-observation comparison with v7

Run `python analysis/compare_versions.py` to compare unweighted errors on the same 14 aggregate observations. The three columns in `input/v7_matched_predictions.csv` retain the arm ID, observed pressure and full 24-map v7 prediction (`pred_v7`) from `code/v7_validation_results.json` at the public parent commit cited above. The check joins the rows by ID and requires the observed pressure to match exactly. RMSE changed from 5.28115 to 4.00620 mmHg and mean predicted-minus-observed error from −2.70720 to −1.45061 mmHg. The originally reported 15-row error (RMSE 5.16 mmHg, mean error −2.73 mmHg) used these 14 observations plus V11. This comparison includes all numerical changes between versions.
