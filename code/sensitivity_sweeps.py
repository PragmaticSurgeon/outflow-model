"""
sensitivity_sweeps.py
Sensitivity analyses for the v6 outflow model, commissioned by
AUDIT_v8.md, section D (open items 1 to 5). This file imports
v6_outflow_model.py and does not modify it. Model constants that the
audit identified as assumed values (VISCO_H_MULT, VISCO_CC_MULT,
DISTAL_TARGET_SHARE, H0, BAFFLE_FACE_FACTOR, ABLATION_TM_MULT, E_SC)
are varied by setting module attributes at run time and restoring
them afterwards; every such variation is recorded in the output.

Items:
  1  Viscodilation factor sensitivity (VISCO_H x VISCO_CC grid, plus a
     Yuan-style sustained-dilation variant: height factor 5.0 over
     7 mm and 15 mm arcs, implant-like sustained expansion).
  2  Calibration-target sensitivity (healthy distal share target
     0.25 and 0.50 against the 0.38 baseline; decision and futility
     boundaries re-read at each).
  3  Bias-shift boundary sensitivity (labelled arithmetic on
     v6_results.json: uniform +4.92 and +2.46 mmHg shifts).
  4  Sector classification under reduced canal coupling (septal
     baffles on; baffles with face factor 0.02; canal height scaled
     x0.65, which scales axial conductivity by about x0.27 and moves
     the fitted decay length toward the Farrar / Fellman range).
  5  One-at-a-time (tornado) sensitivity over the declared
     assumptions. A variance-based (Sobol) analysis was not run:
     the calibration scalars KT and KD are solved constants rather
     than free parameters, so a variance decomposition over the
     remaining assumptions would require re-solving the calibration
     at every sample (about 900 coupled solves per index set on this
     machine) and would mix calibration error with parameter
     variance. The tornado is reported as what it is.

Boundary read-offs use linear interpolation of postoperative IOP
against emergent distal share across the six sweep levels, the same
read-off method for every condition so that movements are comparable.

Run:  python3 sensitivity_sweeps.py   (banks sensitivity_results.json
      after each item; rerun skips completed items)
"""

import json
import os
import time

import numpy as np

import v6_outflow_model as m

OUT = "sensitivity_results.json"
LEVELS = [1.0, 0.6, 0.45, 0.32, 0.22, 0.15]
TARGETS = (15.0, 18.0)


def load():
    if os.path.exists(OUT):
        with open(OUT) as f:
            return json.load(f)
    return {}


def save(res):
    with open(OUT, "w") as f:
        json.dump(res, f, indent=2, default=float)


def crossing(shares, iops, target):
    """Share at which iop crosses target, linear interpolation.
    Returns None with a reason string in a dict."""
    pts = sorted(zip(shares, iops))
    for (s0, i0), (s1, i1) in zip(pts, pts[1:]):
        if (i0 - target) * (i1 - target) <= 0 and i1 != i0:
            return float(s0 + (target - i0) * (s1 - s0) / (i1 - i0))
    if pts[0][1] > target:
        return {"crossing": None, "note": f"above target at lowest share {pts[0][0]:.1f}"}
    return {"crossing": None, "note": f"below target at highest share {pts[-1][0]:.1f}"}


def boundaries_from_rows(rows):
    sh = [r["emergent_distal_share_pct"] for r in rows]
    out = {}
    for t in TARGETS:
        out[f"sufficiency_abl180_{t:.0f}"] = crossing(
            sh, [r["abl180"] for r in rows], t)
        out[f"futility_maximal_{t:.0f}"] = crossing(
            sh, [r["maximal_abl360_visco360"] for r in rows], t)
    return out


def sweep_rows(n_maps, seeds_base, treatments=("abl180", "maximal")):
    """Distal sweep at the current calibration. treatments subset of
    ('abl180', 'abl360', 'visco', 'maximal')."""
    rows = []
    for lev in LEVELS:
        shares, vals = [], {t: [] for t in treatments}
        for s in range(n_maps):
            eye = m.Eye(n=180, seed=seeds_base + s)
            tf = m.tm_factor_for_baseline(eye, 24.0)
            kw = dict(m.CALKW(), tm_factor=tf, distal_scale=lev)
            shares.append(m.emergent_distal_share(eye, 15.0, **kw))
            if "abl180" in treatments:
                vals["abl180"].append(m.goldmann_iop(
                    eye, ablation_arcs=[(270.0, 180.0)], **kw))
            if "abl360" in treatments:
                vals["abl360"].append(m.goldmann_iop(
                    eye, ablation_arcs=[(270.0, 360.0)], **kw))
            if "visco" in treatments:
                vals["visco"].append(m.goldmann_iop(
                    eye, ablation_arcs=[(270.0, 180.0)],
                    visco_arcs=[(270.0, 360.0)], **kw))
            if "maximal" in treatments:
                vals["maximal"].append(m.goldmann_iop(
                    eye, ablation_arcs=[(270.0, 360.0)],
                    visco_arcs=[(270.0, 360.0)], **kw))
        row = {"distal_stenosis_factor": lev,
               "emergent_distal_share_pct": float(np.median(shares) * 100.0)}
        keymap = {"abl180": "abl180", "abl360": "abl360",
                  "visco": "abl180_visco360",
                  "maximal": "maximal_abl360_visco360"}
        for t in treatments:
            row[keymap[t]] = float(np.median(vals[t]))
        rows.append(row)
    return rows


# ----------------------------------------------------------------------
# Item 1: viscodilation factor sensitivity
# ----------------------------------------------------------------------
def item1_visco(n_maps=3):
    levels = [1.0, 0.45, 0.22, 0.15]
    h_vals = [1.0, 1.25, 1.55, 2.0, 3.0, 5.0]
    cc_vals = [1.0, 1.28, 1.6, 2.0]
    yuan_widths = {"7mm": 7.0 / 38.0 * 360.0, "15mm": 15.0 / 38.0 * 360.0}
    out = {"h_vals": h_vals, "cc_vals": cc_vals, "levels": []}
    base_h, base_cc = m.VISCO_H_MULT, m.VISCO_CC_MULT
    for lev in levels:
        shares, abl = [], []
        benefits = {(h, c): [] for h in h_vals for c in cc_vals}
        yuan = {(w, c): [] for w in yuan_widths for c in (1.0, 1.28)}
        for s in range(n_maps):
            eye = m.Eye(n=180, seed=900 + s)
            tf = m.tm_factor_for_baseline(eye, 24.0)
            kw = dict(m.CALKW(), tm_factor=tf, distal_scale=lev)
            shares.append(m.emergent_distal_share(eye, 15.0, **kw))
            i_abl = m.goldmann_iop(eye, ablation_arcs=[(270.0, 180.0)], **kw)
            abl.append(i_abl)
            for h in h_vals:
                for c in cc_vals:
                    m.VISCO_H_MULT, m.VISCO_CC_MULT = h, c
                    iv = m.goldmann_iop(
                        eye, ablation_arcs=[(270.0, 180.0)],
                        visco_arcs=[(270.0, 360.0)], **kw)
                    benefits[(h, c)].append(i_abl - iv)
            m.VISCO_H_MULT = 5.0
            for wname, width in yuan_widths.items():
                for c in (1.0, 1.28):
                    m.VISCO_CC_MULT = c
                    iv = m.goldmann_iop(
                        eye, ablation_arcs=[(270.0, 180.0)],
                        visco_arcs=[(270.0, width)], **kw)
                    yuan[(wname, c)].append(i_abl - iv)
            m.VISCO_H_MULT, m.VISCO_CC_MULT = base_h, base_cc
        lvl = {"distal_stenosis_factor": lev,
               "emergent_distal_share_pct": float(np.median(shares) * 100.0),
               "abl180_median": float(np.median(abl)),
               "benefit_grid_mmHg": {
                   f"H{h}_CC{c}": float(np.median(benefits[(h, c)]))
                   for h in h_vals for c in cc_vals},
               "yuan_sustained_H5_benefit_mmHg": {
                   f"{w}_CC{c}": float(np.median(yuan[(w, c)]))
                   for w in yuan_widths for c in (1.0, 1.28)}}
        grid = lvl["benefit_grid_mmHg"]
        lvl["max_grid_benefit"] = max(grid.values())
        lvl["any_grid_ge_1.5"] = bool(lvl["max_grid_benefit"] >= 1.5)
        yb = lvl["yuan_sustained_H5_benefit_mmHg"]
        lvl["max_yuan_benefit"] = max(yb.values())
        lvl["any_yuan_ge_1.5"] = bool(lvl["max_yuan_benefit"] >= 1.5)
        out["levels"].append(lvl)
        print("item1 level", lev, "share", lvl["emergent_distal_share_pct"],
              "max grid", lvl["max_grid_benefit"],
              "max yuan", lvl["max_yuan_benefit"], flush=True)
    m.VISCO_H_MULT, m.VISCO_CC_MULT = base_h, base_cc
    return out


# ----------------------------------------------------------------------
# Item 2: calibration-target sensitivity
# ----------------------------------------------------------------------
def item2_calibration(n_maps=3):
    out = {}
    # baseline crossings recomputed from the saved v6 sweep (n_maps=5)
    with open("v6_results.json") as f:
        v6 = json.load(f)
    out["baseline_target_0.38_from_v6_results"] = {
        "KT": v6["calibration"]["KT"], "KD": v6["calibration"]["KD"],
        "boundaries": boundaries_from_rows(v6["q2_distal_sweep"])}
    base_target = m.DISTAL_TARGET_SHARE
    for target in (0.25, 0.50):
        m.DISTAL_TARGET_SHARE = target
        kt, kd = m.calibrate()
        rows = sweep_rows(n_maps, 900)
        out[f"target_{target}"] = {
            "KT": kt, "KD": kd, "rows": rows,
            "boundaries": boundaries_from_rows(rows)}
        print("item2 target", target, "KT", kt, "KD", kd,
              out[f"target_{target}"]["boundaries"], flush=True)
    m.DISTAL_TARGET_SHARE = base_target
    m.calibrate()  # restore baseline calibration in CAL
    return out


# ----------------------------------------------------------------------
# Item 3: bias-shift arithmetic on saved v6 results (no model runs)
# ----------------------------------------------------------------------
def item3_bias_shift():
    with open("v6_results.json") as f:
        v6 = json.load(f)
    rows0 = v6["q2_distal_sweep"]
    out = {"method": "uniform shift added to every postoperative IOP "
                     "in the saved v6 distal sweep; arithmetic only, "
                     "no model solves",
           "unshifted_boundaries": boundaries_from_rows(rows0)}
    for shift in (2.46, 4.92):
        rows = []
        for r in rows0:
            rr = dict(r)
            for k in ("abl180", "abl360", "abl180_visco360",
                      "maximal_abl360_visco360"):
                rr[k] = r[k] + shift
            rows.append(rr)
        out[f"shift_plus_{shift}"] = boundaries_from_rows(rows)
    return out


# ----------------------------------------------------------------------
# Item 4: sector classification under reduced canal coupling
# ----------------------------------------------------------------------
def sector_run(n_maps, baffles=False):
    """Copy of the v6 Q1 design (same seeds, same phenotypes) with an
    optional baffles flag passed to every network solve."""
    phenos = {
        "A_high_TM_patent_distal": {"tm": 0.15, "cc": 1.0, "av": 1.0, "evp_add": 0.0},
        "B_normal_reference":      {"tm": 1.0,  "cc": 1.0, "av": 1.0, "evp_add": 0.0},
        "C_stenotic_CC":           {"tm": 1.0,  "cc": 0.12, "av": 1.0, "evp_add": 0.0},
        "D_raised_distal_EVP":     {"tm": 1.0,  "cc": 1.0, "av": 0.30, "evp_add": 4.0},
    }
    table = {name: {"clear": [], "reflux": []} for name in phenos}
    for s in range(n_maps):
        eye = m.Eye(n=180, seed=800 + s)
        tf = m.tm_factor_for_baseline(eye, 24.0)
        mask = eye.sector_mask(270.0, 90.0)
        kw = dict(m.CALKW(), tm_factor=tf, baffles=baffles)
        ctrl = m.solve_network(eye, 24.0, **kw)
        ctrl_r = m.solve_network(eye, 10.0,
                                 evp_override=np.full(eye.n, 15.0), **kw)
        cf = float(np.sum(ctrl["q_cc"][mask]))
        rf = float(np.sum(np.minimum(ctrl_r["q_cc"][mask], 0.0)))
        for name, ph in phenos.items():
            if name == "B_normal_reference":
                table[name]["clear"].append(1.0)
                table[name]["reflux"].append(1.0)
                continue
            tm_s = np.where(mask, ph["tm"], 1.0)
            cc_s = np.where(mask, ph["cc"], 1.0)
            av_s = np.where(mask, ph["av"], 1.0)
            evp_arr = eye.evp_node + np.where(mask, ph["evp_add"], 0.0)
            test = m.solve_network(eye, 24.0, tm_sector=tm_s,
                                   cc_sector=cc_s, av_sector=av_s,
                                   evp_override=evp_arr, **kw)
            test_r = m.solve_network(
                eye, 10.0, tm_sector=tm_s, cc_sector=cc_s,
                av_sector=av_s,
                evp_override=np.full(eye.n, 15.0)
                + np.where(mask, ph["evp_add"], 0.0), **kw)
            cr = float(np.sum(test["q_cc"][mask]))
            rr = float(np.sum(np.minimum(test_r["q_cc"][mask], 0.0)))
            if cf > 0:
                table[name]["clear"].append(cr / cf)
            if rf < 0:
                table[name]["reflux"].append(rr / rf)
    out = {}
    for name, d in table.items():
        c = float(np.median(d["clear"])) if d["clear"] else None
        r = float(np.median(d["reflux"])) if d["reflux"] else None
        out[name] = {"clearing_vs_control": c, "reflux_vs_control": r,
                     "hyperemia_present": bool(c is not None and c < 0.70),
                     "reflux_present": bool(r is not None and r > 0.50)}
    return out


def lambda_fit(baffles=False, n_maps=5):
    """Copy of the v6 lambda_sc fit with an optional baffles flag."""
    lams = []
    for s in range(n_maps):
        eye = m.Eye(n=180, seed=700 + s, patchy=False)
        res = m.solve_network(eye, 24.0, ablation_arcs=[(270.0, 90.0)],
                              baffles=baffles, **m.CALKW())
        p = res["p_sc"]
        far = np.median(p[eye.sector_mask(90.0, 90.0)])
        dist = np.abs(((eye.deg - 315.0 + 180.0) % 360.0) - 180.0)
        sel = (dist >= 2) & (dist <= 80)
        y = p[sel] - far
        ok = y > 0.05
        if ok.sum() >= 5:
            slope = np.polyfit(dist[sel][ok], np.log(y[ok]), 1)[0]
            if slope < 0:
                lams.append(float(-1.0 / slope))
    return {"lambda_deg_median": float(np.median(lams)) if lams else None,
            "n_fittable": len(lams)}


def item4_sector(n_maps=3):
    out = {}
    out["baffles_on_factor_0.12"] = {
        "lambda": lambda_fit(baffles=True),
        "sector": sector_run(n_maps, baffles=True)}
    print("item4 baffles done", out["baffles_on_factor_0.12"]["lambda"], flush=True)
    base_face = m.BAFFLE_FACE_FACTOR
    m.BAFFLE_FACE_FACTOR = 0.02
    out["baffles_on_factor_0.02"] = {
        "lambda": lambda_fit(baffles=True),
        "sector": sector_run(n_maps, baffles=True)}
    m.BAFFLE_FACE_FACTOR = base_face
    print("item4 strong baffles done", out["baffles_on_factor_0.02"]["lambda"], flush=True)
    base_h0 = m.H0
    m.H0 = base_h0 * 0.65
    out["canal_height_x0.65"] = {
        "lambda": lambda_fit(baffles=False),
        "sector": sector_run(n_maps, baffles=False)}
    m.H0 = base_h0
    print("item4 h0 scaled done", out["canal_height_x0.65"]["lambda"], flush=True)
    return out


# ----------------------------------------------------------------------
# Item 5: one-at-a-time tornado at the reference distal level
# ----------------------------------------------------------------------
def item5_tornado():
    lev = 0.45
    eye = m.Eye(n=180, seed=900)
    tf = m.tm_factor_for_baseline(eye, 24.0)
    kw0 = dict(m.CALKW(), tm_factor=tf, distal_scale=lev)

    def outputs(kw, gold_kw=None):
        gk = dict(gold_kw or {})
        a = m.goldmann_iop(eye, ablation_arcs=[(270.0, 180.0)], **kw, **gk)
        v = m.goldmann_iop(eye, ablation_arcs=[(270.0, 180.0)],
                           visco_arcs=[(270.0, 360.0)], **kw, **gk)
        x = m.goldmann_iop(eye, ablation_arcs=[(270.0, 360.0)],
                           visco_arcs=[(270.0, 360.0)], **kw, **gk)
        return {"abl180": a, "visco_benefit": a - v, "maximal": x}

    base = outputs(kw0)
    variants = []
    def add(param, low_desc, low_fn, high_desc, high_fn):
        lo = low_fn(); hi = high_fn()
        variants.append({"parameter": param, "low_setting": low_desc,
                         "high_setting": high_desc, "low": lo, "high": hi,
                         "range_abl180": abs(hi["abl180"] - lo["abl180"]),
                         "range_visco_benefit": abs(hi["visco_benefit"] - lo["visco_benefit"]),
                         "range_maximal": abs(hi["maximal"] - lo["maximal"])})
        print("item5", param, "done", flush=True)

    def patched(attr, val, fn):
        old = getattr(m, attr)
        setattr(m, attr, val)
        try:
            return fn()
        finally:
            setattr(m, attr, old)

    add("ablation_tm_mult", "25",
        lambda: patched("ABLATION_TM_MULT", 25.0, lambda: outputs(kw0)),
        "100",
        lambda: patched("ABLATION_TM_MULT", 100.0, lambda: outputs(kw0)))
    add("visco_h_mult", "1.25",
        lambda: patched("VISCO_H_MULT", 1.25, lambda: outputs(kw0)),
        "2.0",
        lambda: patched("VISCO_H_MULT", 2.0, lambda: outputs(kw0)))
    add("visco_cc_mult", "1.0",
        lambda: patched("VISCO_CC_MULT", 1.0, lambda: outputs(kw0)),
        "1.6",
        lambda: patched("VISCO_CC_MULT", 1.6, lambda: outputs(kw0)))
    add("e_sc_mmhg", "21",
        lambda: patched("E_SC", 21.0, lambda: outputs(kw0)),
        "35",
        lambda: patched("E_SC", 35.0, lambda: outputs(kw0)))
    add("h0_um", "11",
        lambda: patched("H0", 11e-6, lambda: outputs(kw0)),
        "17",
        lambda: patched("H0", 17e-6, lambda: outputs(kw0)))
    add("kd_scalar", "x0.75",
        lambda: outputs(dict(kw0, kd=m.CAL["kd"] * 0.75)),
        "x1.25",
        lambda: outputs(dict(kw0, kd=m.CAL["kd"] * 1.25)))
    add("evp_mmhg_tm_factor_fixed", "8",
        lambda: outputs(kw0, {"evp": 8.0}),
        "10",
        lambda: outputs(kw0, {"evp": 10.0}))
    add("inflow_ul_min_tm_factor_fixed", "1.92",
        lambda: outputs(kw0, {"q_in": m.Q_IN * 0.8}),
        "2.88",
        lambda: outputs(kw0, {"q_in": m.Q_IN * 1.2}))
    add("distal_stenosis_factor", "0.32",
        lambda: outputs(dict(kw0, distal_scale=0.32)),
        "0.60",
        lambda: outputs(dict(kw0, distal_scale=0.60)))
    variants.sort(key=lambda v: -v["range_abl180"])
    return {"reference_distal_factor": lev, "base": base,
            "note": "One-at-a-time variation around the reference "
                    "operating point; TM factor held at the value "
                    "fitted under baseline constants except where the "
                    "varied parameter is the TM factor's own inputs. "
                    "Not a variance-based (Sobol) analysis.",
            "variants": variants}


ITEMS = [("item1_viscodilation", item1_visco),
         ("item2_calibration", item2_calibration),
         ("item3_bias_shift", item3_bias_shift),
         ("item4_sector_coupling", item4_sector),
         ("item5_tornado", item5_tornado)]


def main():
    import platform
    import scipy
    res = load()
    res.setdefault("environment", {
        "python": platform.python_version(),
        "numpy": np.__version__, "scipy": scipy.__version__})
    # calibrate() must run in every process: it sets the model's CAL
    # constants. Only the record of its output is banked.
    kt, kd = m.calibrate()
    if "baseline_calibration" not in res:
        res["baseline_calibration"] = {"KT": kt, "KD": kd}
        save(res)
    print("baseline calibration", res["baseline_calibration"], flush=True)
    for name, fn in ITEMS:
        if name in res:
            print("skip", name, flush=True)
            continue
        t = time.time()
        res[name] = fn()
        res[f"_time_{name}_s"] = time.time() - t
        save(res)
        print("DONE", name, round(time.time() - t, 1), "s", flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
