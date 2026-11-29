"""Regenerate Figure 4 (in-scope parity plot) from v7_validation_results.json.

The original parity_inscope_v7.png (200 dpi) was produced by in-session code
that was not saved; this script closes that gap. It plots predicted (version 7)
against observed postoperative IOP for the 15 held-out in-scope arms, markers
by procedure class, plus the 2 calibration arms, at 300 dpi.
"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

d = json.load(open("v7_validation_results.json"))
rows = d["rows"]
held = [r for r in rows if r["set"] in ("validation_new", "validation_original")]
cal = [r for r in rows if r["set"] == "calibration"]
assert len(held) == 15 and len(cal) == 2, (len(held), len(cal))

styles = {
    "canaloplasty combo": ("o", "Canaloplasty combination"),
    "scaffold": ("s", "Canal scaffold (Hydrus)"),
    "trabeculotomy arc": ("^", "Trabeculotomy arc"),
    "phaco alone": ("D", "Phacoemulsification alone"),
}
fig, ax = plt.subplots(figsize=(5.2, 5.2))
for cls, (marker, label) in styles.items():
    pts = [r for r in held if r["class"] == cls]
    if pts:
        ax.scatter([r["observed"] for r in pts], [r["pred_v7"] for r in pts],
                   marker=marker, s=55, label=label, edgecolors="k", linewidths=0.5)
if cal:
    ax.scatter([r["observed"] for r in cal], [r["pred_v7"] for r in cal],
               marker="x", s=70, label="Calibration (phaco alone)", color="0.35")
lo = min([r["observed"] for r in rows] + [r["pred_v7"] for r in rows]) - 1
hi = max([r["observed"] for r in rows] + [r["pred_v7"] for r in rows]) + 1
ax.plot([lo, hi], [lo, hi], "k--", lw=0.8)
ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
ax.set_xlabel("Observed postoperative IOP (mmHg)")
ax.set_ylabel("Predicted postoperative IOP (mmHg)")
ax.legend(fontsize=7, loc="upper left")
ax.set_aspect("equal")
fig.tight_layout()
fig.savefig("figures/parity_inscope_v7_300dpi.png", dpi=300)
print("saved figures/parity_inscope_v7_300dpi.png")
