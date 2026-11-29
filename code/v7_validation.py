#!/usr/bin/env python3
"""
v7 in-scope validation runner (MODEL_AUDIT_v7.md is the protocol).

Scope (Kenny, 2026-11-27): TM bypass / canaloplasty-type procedures only.
Focal-stent arms are excluded. In-scope held-out arms: scaffold (6),
canaloplasty combo (6), trabeculotomy arc (1), phaco alone (2) = 15, plus
the 2 phaco calibration arms (reported separately, in neither subset).

Split (pre-declared in MODEL_AUDIT_v7.md Section 4): within class, sort by
(months, arm_id), alternate Development/Confirmatory from Development;
singleton class (trabeculotomy) goes to Confirmatory.

Protocol per arm identical to expanded_validation.py: 24 collector maps
(seeds 500-523), per-map TM factor fit to the arm's baseline, procedure
applied, steady-state IOP from goldmann_iop; prediction = median of maps.

v6 comparator predictions are read from expanded_validation_results.json
(same arms, same protocol, v6 model) - v6 is not re-run.

Attribution: a second v7 pass with PHACO_TM_MULT reset to the v6 value
1.18 isolates change C2; C1 affects scaffold arms only, so the scaffold
difference between v6 and the C2-off pass isolates C1; C3 is
metric-neutral by construction (verified via calibration reproduction).
"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import v7_outflow_model as m  # noqa: E402

N_MAPS = 24
SEEDS = [500 + s for s in range(N_MAPS)]
IN_SCOPE_CLASSES = {"scaffold", "canaloplasty combo", "trabeculotomy arc",
                    "phaco alone"}


def load_arms():
    arms = []
    with open(os.path.join(HERE, "validation_arms_expanded.csv")) as f:
        for row in csv.DictReader(f):
            if row["class_primary"] not in IN_SCOPE_CLASSES:
                continue
            meds = [x for x in row["meds_postop"].split(";") if x]
            arms.append({
                "arm_id": row["arm_id"], "name": row["name"],
                "n": int(row["n"]) if row["n"] else None,
                "base": float(row["baseline_iop"]),
                "post": float(row["followup_iop"]),
                "months": int(row["timepoint_months"]),
                "class": row["class_primary"], "set": row["set"],
                "_proc": {"proc": row["proc"], "arc": float(row["arc_deg"]),
                          "visco": float(row["visco_deg"]),
                          "stents": int(row["stents"]),
                          "phaco": int(row["phaco"]), "meds": meds},
            })
    return arms


def assign_split(arms):
    """Pre-declared rule, MODEL_AUDIT_v7.md Section 4."""
    held = [a for a in arms if a["set"] != "calibration"]
    split = {}
    for cls in sorted({a["class"] for a in held}):
        sub = sorted([a for a in held if a["class"] == cls],
                     key=lambda a: (a["months"], a["arm_id"]))
        if len(sub) == 1:
            split[sub[0]["arm_id"]] = "confirmatory"
            continue
        for i, a in enumerate(sub):
            split[a["arm_id"]] = "development" if i % 2 == 0 else "confirmatory"
    return split


def stats(pairs):
    if not pairs:
        return None
    e = np.array([p - o for p, o in pairs])
    return {"n": len(e), "bias": float(e.mean()),
            "rmse": float(np.sqrt((e ** 2).mean())),
            "sd": float(e.std(ddof=1)) if len(e) > 1 else 0.0}


def run_predictions(arms, eyes):
    preds = {}
    for arm in arms:
        proc = arm["_proc"]
        vals = []
        for eye in eyes:
            tf = m.tm_factor_for_baseline(eye, arm["base"], meds=proc["meds"])
            kw = dict(m.CALKW(), tm_factor=tf)
            kw.update(m.procedure_kwargs(eye, proc))
            vals.append(m.goldmann_iop(eye, meds=proc["meds"], **kw))
        preds[arm["arm_id"]] = float(np.median(vals))
        print(f"  {arm['arm_id']:>4} {arm['name'][:42]:<42} obs {arm['post']:5.1f} "
              f"pred {preds[arm['arm_id']]:6.2f}", flush=True)
    return preds


def summarise(arms, split, pred_map, label):
    held = [a for a in arms if a["set"] != "calibration"]
    cal = [a for a in arms if a["set"] == "calibration"]
    def pairs(sub):
        return [(pred_map[a["arm_id"]], a["post"]) for a in sub]
    out = {"all_inscope": stats(pairs(held)),
           "development": stats(pairs([a for a in held
                                       if split[a["arm_id"]] == "development"])),
           "confirmatory": stats(pairs([a for a in held
                                        if split[a["arm_id"]] == "confirmatory"])),
           "calibration_arms": stats(pairs(cal)),
           "by_class": {}}
    for cls in sorted({a["class"] for a in held}):
        sub = [a for a in held if a["class"] == cls]
        out["by_class"][cls] = {
            "all": stats(pairs(sub)),
            "development": stats(pairs([a for a in sub
                                        if split[a["arm_id"]] == "development"])),
            "confirmatory": stats(pairs([a for a in sub
                                         if split[a["arm_id"]] == "confirmatory"])),
        }
    print(label, json.dumps({k: out[k] for k in
                             ("all_inscope", "development", "confirmatory")}),
          flush=True)
    return out


def main():
    kt, kd = m.calibrate()
    print(f"v7 calibration: KT={kt:.4f} KD={kd:.4f} "
          f"(v6: KT=1.0873 KD=0.2903)", flush=True)

    with open(os.path.join(HERE, "expanded_validation_results.json")) as f:
        v6res = json.load(f)
    v6_pred = {r["arm_id"]: r["predicted"] for r in v6res["rows"]}

    arms = load_arms()
    split = assign_split(arms)
    print("Split:", json.dumps(split, indent=0), flush=True)
    eyes = [m.Eye(n=180, seed=s) for s in SEEDS]

    print("v7 predictions (C1+C2+C3):", flush=True)
    pred_v7 = run_predictions(arms, eyes)

    print("v7 predictions with C2 reverted (PHACO_TM_MULT=1.18) "
          "for C1/C2 attribution:", flush=True)
    m.PHACO_TM_MULT = 1.18
    pred_v7_noC2 = run_predictions(arms, eyes)
    m.PHACO_TM_MULT = 1.21

    out = {
        "scope": "TM bypass / canaloplasty-type only (Kenny 2026-11-27); "
                 "focal stent arms excluded",
        "calibration": {"kt": kt, "kd": kd,
                        "v6_kt": 1.0872937462957295, "v6_kd": 0.2903238831856165},
        "split": split,
        "rows": [{"arm_id": a["arm_id"], "name": a["name"],
                  "class": a["class"], "set": a["set"],
                  "subset": split.get(a["arm_id"], "calibration"),
                  "months": a["months"], "baseline": a["base"],
                  "observed": a["post"],
                  "pred_v6": v6_pred[a["arm_id"]],
                  "pred_v7": pred_v7[a["arm_id"]],
                  "pred_v7_noC2": pred_v7_noC2[a["arm_id"]],
                  "err_v6": v6_pred[a["arm_id"]] - a["post"],
                  "err_v7": pred_v7[a["arm_id"]] - a["post"]}
                 for a in arms],
        "v6": summarise(arms, split, v6_pred, "v6 summary:"),
        "v7": summarise(arms, split, pred_v7, "v7 summary:"),
        "v7_noC2": summarise(arms, split, pred_v7_noC2, "v7-noC2 summary:"),
    }

    print("Ex vivo (v7): Rosenquist...", flush=True)
    out["rosenquist_v7"] = m.rosenquist()
    print("Ex vivo (v7): Toris...", flush=True)
    out["toris_v7"] = m.toris()
    # Correct-scale absolute facility in the Toris configuration (C3 check)
    eye = m.Eye(n=180, seed=400, patchy=False)
    kw = dict(m.CALKW(), evp_override=np.zeros(eye.n))
    out["toris_config_facilities_v7"] = {
        "baseline": m.facility_at(eye, 25.0, **kw),
        "hydrus": m.facility_at(eye, 25.0, scaffold_arcs=[(270.0, 90.0)], **kw),
    }
    print("Toris-config facilities:", out["toris_config_facilities_v7"],
          flush=True)

    with open(os.path.join(HERE, "v7_validation_results.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("Saved v7_validation_results.json", flush=True)


if __name__ == "__main__":
    main()
