#!/usr/bin/env python3
"""
Expanded held-out validation for the v6 two-ring outflow model.

Single reproduction file for the expanded validation reported in
manuscript v13. Imports v6_outflow_model.py UNMODIFIED. Calibration is
exactly the v6 calibration (same two solved scalars, same healthy-eye
targets, same phaco multiplier from the same two phaco-only arms).

Inputs : validation_arms_expanded.csv (every arm traceable to a source)
Outputs: expanded_validation_results.json, figures/parity_expanded.png

Protocol per arm (identical to v6 validate_arms, with more maps):
  for each collector map (Eye, seeds 500..500+N_MAPS-1):
      fit a per-map TM factor by bisection so the untreated steady
      state equals the arm's published baseline IOP;
      apply the published procedure via procedure_kwargs;
      read the steady-state IOP from goldmann_iop.
  Headline prediction = median across maps. Responder proportions are
  read from the same per-map distribution. N_MAPS = 24 (v6 used 6;
  the first 6 seeds reproduce the v6 map set, and a 6-map median is
  also reported for every arm for direct comparability).
"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import v6_outflow_model as m  # noqa: E402

N_MAPS = 24
SEEDS = [500 + s for s in range(N_MAPS)]


def load_arms():
    arms = []
    with open(os.path.join(HERE, "validation_arms_expanded.csv")) as f:
        for row in csv.DictReader(f):
            meds = [x for x in row["meds_postop"].split(";") if x]
            arms.append({
                "arm_id": row["arm_id"],
                "name": row["name"],
                "cohort": row["cohort"],
                "source": row["source"],
                "n": int(row["n"]) if row["n"] else None,
                "base": float(row["baseline_iop"]),
                "post": float(row["followup_iop"]),
                "months": int(row["timepoint_months"]),
                "class": row["class_primary"],
                "set": row["set"],
                "responder_type": row["responder_type"] or None,
                "responder_published": (float(row["responder_published_pct"])
                                        if row["responder_published_pct"] else None),
                "responder_definition": row["responder_definition"],
                "_proc": {"proc": row["proc"],
                          "arc": float(row["arc_deg"]),
                          "visco": float(row["visco_deg"]),
                          "stents": int(row["stents"]),
                          "phaco": int(row["phaco"]),
                          "meds": meds},
            })
    return arms


def responder_fraction(preds, base, rtype):
    p = np.asarray(preds)
    if rtype == "ge20":
        hit = p <= 0.8 * base
    elif rtype == "le18":
        hit = p <= 18.0
    elif rtype == "range5_18":
        hit = (p >= 5.0) & (p <= 18.0)
    else:
        raise ValueError(rtype)
    return float(np.mean(hit) * 100.0)


def stats(rows):
    if not rows:
        return None
    r = np.array([x["predicted"] - x["observed"] for x in rows])
    sd = float(np.std(r, ddof=1)) if len(r) > 1 else 0.0
    bias = float(np.mean(r))
    return {"n": len(rows),
            "rmse": float(np.sqrt(np.mean(r ** 2))),
            "bias": bias,
            "sd": sd,
            "loa_lo": bias - 1.96 * sd,
            "loa_hi": bias + 1.96 * sd}


def main():
    kt, kd = m.calibrate()
    print(f"Calibration (unchanged v6): KT={kt:.4f} KD={kd:.4f}", flush=True)
    with open(os.path.join(HERE, "v6_results.json")) as f:
        v6res = json.load(f)
    print("v6_results.json top-level keys:", list(v6res.keys()), flush=True)

    arms = load_arms()
    eyes = [m.Eye(n=180, seed=s) for s in SEEDS]

    rows = []
    for arm in arms:
        proc = arm["_proc"]
        preds = []
        for eye in eyes:
            tf = m.tm_factor_for_baseline(eye, arm["base"], meds=proc["meds"])
            kw = dict(m.CALKW(), tm_factor=tf)
            kw.update(m.procedure_kwargs(eye, proc))
            preds.append(m.goldmann_iop(eye, meds=proc["meds"], **kw))
        row = {
            "arm_id": arm["arm_id"], "name": arm["name"],
            "cohort": arm["cohort"], "source": arm["source"],
            "n": arm["n"], "class": arm["class"], "set": arm["set"],
            "months": arm["months"],
            "baseline": arm["base"], "observed": arm["post"],
            "predicted": float(np.median(preds)),
            "predicted_6map": float(np.median(preds[:6])),
            "pi_lo": float(np.percentile(preds, 2.5)),
            "pi_hi": float(np.percentile(preds, 97.5)),
            "per_map_predictions": [float(x) for x in preds],
        }
        if arm["responder_type"]:
            row["responder_type"] = arm["responder_type"]
            row["responder_definition"] = arm["responder_definition"]
            row["responder_published_pct"] = arm["responder_published"]
            row["responder_predicted_pct"] = responder_fraction(
                preds, arm["base"], arm["responder_type"])
            row["responder_error_pp"] = (row["responder_predicted_pct"]
                                         - arm["responder_published"])
        rows.append(row)
        print(f"{arm['arm_id']:>4} {arm['name'][:44]:<44} obs {arm['post']:5.1f} "
              f"pred {row['predicted']:6.2f}", flush=True)

    held = [r for r in rows if r["set"] in ("validation_original", "validation_new")]
    orig = [r for r in rows if r["set"] == "validation_original"]
    new = [r for r in rows if r["set"] == "validation_new"]
    cal = [r for r in rows if r["set"] == "calibration"]

    by_class = {}
    for cls in sorted({r["class"] for r in held}):
        by_class[cls] = stats([r for r in held if r["class"] == cls])
    by_phaco = {
        "with_phaco": stats([r for r in held if r["arm_id"] in
                             {a["arm_id"] for a in arms if a["_proc"]["phaco"]} and r]),
        "standalone": stats([r for r in held if r["arm_id"] in
                             {a["arm_id"] for a in arms if not a["_proc"]["phaco"]} and r]),
    }

    resp = [r for r in held if "responder_error_pp" in r]
    resp_summary = {
        "n_arms": len(resp),
        "mean_signed_error_pp": float(np.mean([r["responder_error_pp"] for r in resp])),
        "mean_abs_error_pp": float(np.mean([abs(r["responder_error_pp"]) for r in resp])),
        "rmse_pp": float(np.sqrt(np.mean([r["responder_error_pp"] ** 2 for r in resp]))),
    }

    out = {
        "calibration": {"kt": kt, "kd": kd,
                        "note": "v6 calibration, solved by v6_outflow_model.calibrate(); no recalibration."},
        "n_maps": N_MAPS, "seeds": SEEDS,
        "rows": rows,
        "heldout_all": stats(held),
        "heldout_original11": stats(orig),
        "heldout_new20": stats(new),
        "calibration_arms": stats(cal),
        "by_class": by_class,
        "by_phaco": by_phaco,
        "responder_summary": resp_summary,
        "responder_rows": [{k: r[k] for k in
                            ("arm_id", "name", "responder_type",
                             "responder_definition", "responder_published_pct",
                             "responder_predicted_pct", "responder_error_pp")}
                           for r in resp],
    }
    with open(os.path.join(HERE, "expanded_validation_results.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: out[k] for k in
                      ("heldout_all", "heldout_original11", "heldout_new20",
                       "calibration_arms", "by_class", "by_phaco",
                       "responder_summary")}, indent=1), flush=True)

    # ---- parity figure ----
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    markers = {"stents": "o", "scaffold": "s", "canaloplasty combo": "^",
               "trabeculotomy arc": "D", "phaco alone": "v"}
    fig, ax = plt.subplots(figsize=(6.2, 6.2))
    for cls, mk in markers.items():
        sub = [r for r in held if r["class"] == cls]
        if not sub:
            continue
        ax.scatter([r["observed"] for r in sub], [r["predicted"] for r in sub],
                   marker=mk, s=55, label=f"{cls} (n={len(sub)})",
                   edgecolors="k", linewidths=0.5)
    sub = [r for r in held if r["class"] not in markers]
    if sub:
        ax.scatter([r["observed"] for r in sub], [r["predicted"] for r in sub],
                   marker="x", s=55, label="other")
    lo = min([r["observed"] for r in held] + [r["predicted"] for r in held]) - 2
    hi = max([r["observed"] for r in held] + [r["predicted"] for r in held]) + 2
    ax.plot([lo, hi], [lo, hi], "k--", lw=1, label="identity")
    s_all = out["heldout_all"]
    ax.plot([lo, hi], [lo + s_all["bias"], hi + s_all["bias"]], "r:", lw=1,
            label=f"bias {s_all['bias']:+.2f} mmHg")
    ax.set_xlabel("Observed mean follow-up IOP (mmHg)")
    ax.set_ylabel("Model predicted IOP (mmHg), median of 24 collector maps")
    ax.set_title(f"Held-out validation, expanded set (n={len(held)} arms)\n"
                 f"RMSE {s_all['rmse']:.2f} mmHg, bias {s_all['bias']:+.2f} mmHg")
    ax.legend(fontsize=8, loc="upper left")
    ax.set_aspect("equal")
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "figures", "parity_expanded.png"), dpi=200)
    print("Figure saved: figures/parity_expanded.png", flush=True)


if __name__ == "__main__":
    main()
