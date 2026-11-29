"""Run v7 headline stages (all except the arm validation, already done in
v7_validation.py) and save v7_headline_results.json. Used to check which
manuscript headline numbers move under v7."""
import json, time
import v7_outflow_model as m

res = {}
kt, kd = m.calibrate()
eye = m.Eye(n=180, seed=1, patchy=False)
res["calibration"] = {"KT": kt, "KD": kd,
                      "healthy_facility_15": m.facility_at(eye, 15.0, kt=kt, kd=kd),
                      "healthy_distal_share": m.emergent_distal_share(eye, 15.0, kt=kt, kd=kd)}
print("calibration", res["calibration"], flush=True)
for name, fn in [("rosenquist", m.rosenquist), ("toris", m.toris),
                 ("mesh_convergence_abl180_iop", m.mesh_convergence),
                 ("lambda_sc", m.lambda_sc),
                 ("q1_sector_classification", m.q1_sector_classification),
                 ("q2_distal_sweep", m.q2_distal_sweep),
                 ("staged_vs_maximal", m.staged_vs_maximal),
                 ("q3_arc_width", m.q3_arc_width)]:
    t = time.time()
    res[name] = fn()
    print("done", name, round(time.time() - t, 1), flush=True)
    with open("v7_headline_results.json", "w") as f:
        json.dump(res, f, indent=2, default=float)
print("ALL DONE", flush=True)
