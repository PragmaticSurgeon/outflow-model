"""Two-ring outflow model v8, derived from v7."""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy import optimize

MMHG = 133.322                 # Pa per mmHg
ULMIN = 1e-9 / 60.0            # m3/s per (uL/min)

L_SC = 38e-3                   # m, limbal circumference (36-40 mm)
W_SC = 250e-6                  # m, SC meridional width (150-350 um)
H0 = 14e-6                     # m, uncompressed SC height (1-30 um)
H_MIN = 1e-6                   # m
E_SC = 28.0                    # mmHg, Johnson-Kamm type compliance modulus
MU = 0.718e-3                  # Pa s, aqueous viscosity at 36 C
Q_IN = 2.4 * ULMIN             # m3/s, aqueous inflow (2.4 uL/min)
U_US = 0.4 * ULMIN             # m3/s, uveoscleral outflow (0.4 uL/min)
EVP0 = 9.0                     # mmHg, episcleral venous pressure (8-12)

N_CC = 30                      # collector channels (25-35)
D_CC = 30e-6                   # m, CC orifice diameter (centre, lognormal)
L_CC = 150e-6                  # m, CC path length (assumption, declared)
D_ISVP = 25e-6                 # m, ISVP venule diameter (10-50 um)
N_AV = 20                      # aqueous veins (declared assumption)
D_AV = 50e-6                   # m, aqueous vein diameter (mean ~50 um)
L_AV = 8e-3                    # m, aqueous vein path length (assumption)

G_TM_HEALTHY_GUESS = 0.45 * ULMIN / MMHG     # SI total TM conductance guess
#   0.45 uL/min/mmHg proximal conductance, converted to m3/s/Pa:
#   C_SI = C[uL/min/mmHg] * (m3/s per uL/min) / (Pa per mmHg) = 5.6e-14.
DISTAL_TARGET_SHARE = 0.38     # declared calibration target (range 0.25-0.50)
HEALTHY_FACILITY_TARGET = 0.28  # uL/min/mmHg at 15 mmHg, healthy eye

ABLATION_TM_MULT = 50.0        # TM conductance multiplier inside ablated arc
VISCO_H_MULT = 1.55            # luminal height multiplier inside visco arc
VISCO_CC_MULT = 1.28           # CC ostial recruitment inside visco arc
PHACO_TM_MULT = 1.21           # v7: Alaghband 2018 tonographic facility ratio (0.14->0.17 at 12 mo)
STENT_D = 80e-6                # m, stent lumen diameter
STENT_L = 360e-6               # m, stent lumen length
BAFFLE_FACE_FACTOR = 0.12      # face conductivity factor at baffle faces

PHARM = {  # class-level effects, literature-approximated, as in v1-v5
    "pga":   {"dQ": 0.0,   "dU": 0.35, "dEVP": 0.0},
    "bb":    {"dQ": -0.25, "dU": 0.0,  "dEVP": 0.0},
    "cai":   {"dQ": -0.20, "dU": 0.0,  "dEVP": 0.0},
    "alpha": {"dQ": -0.20, "dU": 0.0,  "dEVP": 0.0},
    "rho":   {"dQ": 0.0,   "dU": 0.0,  "dEVP": -1.2},
}

# ----------------------------------------------------------------------
def poiseuille_g(d, length):
    """Poiseuille conductance of one cylindrical lumen, m3/s/Pa."""
    return np.pi * d ** 4 / (128.0 * MU * length)


G_STENT = poiseuille_g(STENT_D, STENT_L)
G_AV_EACH = poiseuille_g(D_AV, L_AV)


# ----------------------------------------------------------------------
# 3. EYE: parameterised anatomy on an N-node periodic ring
# ----------------------------------------------------------------------
class Eye:
    """All sector-varying anatomy lives here, as per-node arrays.

    Angles: node angle deg = 360*i/N. Nasal centre is 270 deg, inferior
    180 deg (the convention used in v1-v5). Sectors are 90 degree
    quadrants centred on (superior 0, temporal 90, inferior 180,
    nasal 270).
    """

    def __init__(self, n=180, seed=0, patchy=True):
        self.n = n
        self.deg = np.linspace(0.0, 360.0, n, endpoint=False)
        self.dx = L_SC / n
        rng = np.random.default_rng(seed)
        # Collector map: nasal/inferior weighted prior, lognormal diameters
        wgt = 1.0 + 0.55 * np.cos(np.radians(self.deg - 270.0)) \
                  + 0.35 * np.cos(np.radians(self.deg - 180.0))
        wgt = np.clip(wgt, 0.05, None); wgt /= wgt.sum()
        self.cc_idx = np.sort(rng.choice(n, size=N_CC, replace=False, p=wgt))
        d_cc = rng.lognormal(mean=np.log(D_CC), sigma=0.35, size=N_CC)
        self.g_cc_morph = np.zeros(n)          # morphometric CC conductance
        self.g_cc_morph[self.cc_idx] = poiseuille_g(d_cc, L_CC)
        # Aqueous-vein drain: distributed per node (total = N_AV veins)
        self.g_av_morph = np.full(n, N_AV * G_AV_EACH / n)
        # ISVP axial segment conductance (morphometric, per segment)
        self.g_isvp_morph = poiseuille_g(D_ISVP, self.dx)
        # TM patchiness: one lognormal factor per 15 degree block
        # (Strohmaier-style segmental heterogeneity), mean normalised to 1
        self.tm_patch = np.ones(n)
        if patchy:
            blocks = rng.lognormal(mean=0.0, sigma=0.35, size=24)
            blocks /= blocks.mean()
            self.tm_patch = blocks[(self.deg // 15).astype(int)]
        self.h0_sector = np.ones(n)            # sector SC height factor
        self.evp_node = np.full(n, EVP0)       # per-node venous pressure

    def sector_mask(self, centre_deg, width_deg=90.0):
        d = np.abs(((self.deg - centre_deg + 180.0) % 360.0) - 180.0)
        return d <= width_deg / 2.0

    def arc_mask(self, arcs):
        """arcs: list of (centre_deg, width_deg)."""
        m = np.zeros(self.n, dtype=bool)
        for centre, width in arcs:
            m |= self.sector_mask(centre, width)
        return m


# ----------------------------------------------------------------------
# 4. SOLVER: coupled two-ring linear system with compliance iteration
# ----------------------------------------------------------------------
def ablated_fraction(eye, arcs):
    """Fraction of each angular cell covered by the union of the openings."""
    width = 360.0 / eye.n
    left = eye.deg - width / 2
    right = left + width
    intervals = []
    for centre, arc in arcs:
        if not 0 <= arc <= 360:
            raise ValueError("Arc must be within [0, 360] degrees")
        if arc == 360:
            return np.ones(eye.n)
        for shift in (-360, 0, 360):
            mid = centre % 360 + shift
            intervals.append((mid - arc / 2, mid + arc / 2))
    merged = []
    for lo, hi in sorted(intervals):
        if merged and lo <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(hi, merged[-1][1]))
        else:
            merged.append((lo, hi))
    coverage = np.zeros(eye.n)
    for lo, hi in merged:
        coverage += np.maximum(0.0, np.minimum(right, hi) - np.maximum(left, lo))
    return np.clip(coverage / width, 0., 1.)


FLOW_TOL = 2e-10  # uL/min, absolute nodal and imposed-flow tolerance
INTERFACE_TOL = 4e-8  # uL/min
diagnostics = {"solves": 0, "worst_node": 0., "worst_interface": 0., "worst_imposed": 0.}


def solve_network(eye, iop=None, kt=1., kd=1., tm_factor=1., tm_sector=None,
                  ablation_arcs=(), visco_arcs=(), stent_nodes=(), scaffold_arcs=(),
                  phaco=False, baffles=False, cc_sector=None, av_sector=None,
                  distal_scale=1., evp_override=None, pas_penalty=False, required_flow=None):
    """Steady state for fixed IOP or prescribed conventional flow (uL/min).

    The Newton unknowns are chamber-minus-ring pressures in mmHg. Flows inside
    the assembly are in uL/min. Exposed q fields retain SI units, m3/s.
    """
    if (iop is None) == (required_flow is None):
        raise ValueError("Specify either chamber pressure or conventional flow")
    n = eye.n
    idx = np.arange(n)
    nxt = (idx + 1) % n
    unit = MMHG / ULMIN
    inlet = kt * G_TM_HEALTHY_GUESS * unit * eye.tm_patch * tm_factor / n
    if tm_sector is not None:
        inlet *= tm_sector
    if phaco:
        inlet *= PHACO_TM_MULT
    gain = ABLATION_TM_MULT
    if pas_penalty:
        for _, extent in ablation_arcs:
            if extent > 150:
                gain *= 1. - 0.55 * (extent - 150.) / 210.
    inlet *= 1. + (gain - 1.) * ablated_fraction(eye, ablation_arcs)
    tm_only = inlet.copy()
    for k in stent_nodes:
        inlet[k] += G_STENT * unit
    for centre, _ in scaffold_arcs:
        inlet[int(round((centre % 360.) * n / 360.)) % n] += G_STENT * unit
    dilated = eye.arc_mask(visco_arcs)
    cc = kd * distal_scale * unit * eye.g_cc_morph
    vein = kd * distal_scale * unit * eye.g_av_morph
    plexus = kd * distal_scale * unit * eye.g_isvp_morph
    if cc_sector is not None:
        cc *= cc_sector
    if av_sector is not None:
        vein *= av_sector
    cc[dilated] *= VISCO_CC_MULT
    evp = np.broadcast_to(eye.evp_node if evp_override is None else evp_override, (n,))
    h0 = H0 * eye.h0_sector * np.where(dilated, VISCO_H_MULT, 1.)
    floor = np.where(eye.arc_mask(scaffold_arcs), 28e-6, H_MIN)
    axial_factor = np.full(n, np.pi * W_SC**3 * unit / (64.*MU*eye.dx))
    if baffles:
        axial_factor[eye.deg % 30. < 360./n] *= BAFFLE_FACE_FACTOR
    free = required_flow is not None
    pressure = float(np.mean(evp) + 7. if free else iop)
    initial_drop = pressure - np.mean(evp)
    x = np.r_[np.full(n, .3 * initial_drop), np.full(n, .8 * initial_drop)]
    if free:
        x = np.r_[x, pressure]
    # Each edge contributes a positive flux to its origin and a negative flux
    # to its neighbor. The row and column ordering matches these four entries.
    rows = np.r_[idx, idx, nxt, nxt, idx, n+idx, n+idx, n+idx, n+idx, n+nxt, n+nxt]
    cols = np.r_[idx, nxt, idx, nxt, n+idx, idx, n+idx, n+idx, n+nxt, n+idx, n+nxt]
    if free:
        rows = np.r_[rows, n+idx, np.full(n, 2*n)]
        cols = np.r_[cols, np.full(n, 2*n), idx]
    for step in range(31):
        sc_drop, plexus_drop = x[:n], x[n:2*n]
        if free:
            pressure = float(x[-1])
        raw_height = h0 * (1. - sc_drop/E_SC)
        height = np.clip(raw_height, floor, 45e-6)
        axial = axial_factor * height**3 / (W_SC**2 + height**2)
        slope_h = np.where((raw_height > floor) & (raw_height < 45e-6), -h0/E_SC, 0.)
        slope_g = axial * (3./height - 2.*height/(W_SC**2+height**2)) * slope_h
        drop = sc_drop - sc_drop[nxt]
        sc_axial_flux = axial * drop
        plexus_axial_flux = plexus * (plexus_drop - plexus_drop[nxt])
        q_in = inlet * sc_drop
        q_cc = cc * (plexus_drop-sc_drop)
        q_vein = vein * (pressure-plexus_drop-evp)
        residual = np.r_[q_in-q_cc+sc_axial_flux-np.roll(sc_axial_flux,1),
                         q_cc-q_vein+plexus_axial_flux-np.roll(plexus_axial_flux,1)]
        nodal_error = float(np.max(np.abs(residual)))
        flow_error = float(np.sum(q_in)-required_flow) if free else 0.
        imbalance = max(abs(q_in.sum()-q_cc.sum()), abs(q_cc.sum()-q_vein.sum()))
        if nodal_error <= FLOW_TOL and abs(flow_error) <= FLOW_TOL and imbalance <= INTERFACE_TOL:
            break
        if step == 30 or not np.isfinite(nodal_error):
            raise ArithmeticError(f"Hydraulic network failed to converge: node {nodal_error:g}, interface {imbalance:g}")
        left = axial + slope_g * drop
        data = np.r_[inlet+cc+left, -axial, -left, axial, -cc, -cc, vein+cc,
                     np.full(n,plexus), np.full(n,-plexus), np.full(n,-plexus), np.full(n,plexus)]
        if free:
            data = np.r_[data, -vein, inlet]
            residual = np.r_[residual, flow_error]
        matrix = sp.coo_matrix((data,(rows,cols)),shape=(len(x),len(x))).tocsc()
        x += spla.spsolve(matrix,-residual)
    diagnostics["solves"] += 1
    for name, error in (("worst_node",nodal_error),("worst_interface",imbalance),("worst_imposed",abs(flow_error))):
        diagnostics[name] = max(diagnostics[name],float(error))
    gradient = pressure-float(np.mean(evp))
    return {"iop": pressure, "q_conv":float(sum(q_in))*ULMIN, "q_tm":q_in*ULMIN,
            "q_cc":q_cc*ULMIN, "q_vein":q_vein*ULMIN, "g_cc":cc/unit,"g_tm":tm_only/unit,
            "facility":float(q_in.sum()/gradient) if abs(gradient)>1e-12 else None,
            "p_sc":pressure-sc_drop, "p_isvp":pressure-plexus_drop,"h_um":height*1e6}


def facility_at(eye,iop,**kw):
    return solve_network(eye,iop,**kw)["facility"]


def emergent_distal_share(eye,iop=15.,**kw):
    intact = facility_at(eye,iop,**kw)
    enhanced = dict(kw, distal_scale=200.*kw.get("distal_scale",1.))
    return 1.-intact/facility_at(eye,iop,**enhanced)


CAL = {}


def calibrate():
    eye = Eye(n=180,seed=1,patchy=False)
    def errors(log_scales):
        kt,kd = np.exp(log_scales)
        return [facility_at(eye,15.,kt=kt,kd=kd)-HEALTHY_FACILITY_TARGET,
                emergent_distal_share(eye,15.,kt=kt,kd=kd)-DISTAL_TARGET_SHARE]
    fit = optimize.root(errors, np.log([1.,.3]))
    if not fit.success or max(abs(np.asarray(errors(fit.x))))>1e-8:
        raise ArithmeticError("Healthy calibration targets were not reached")
    kt,kd = np.exp(fit.x)
    CAL.update(kt=float(kt),kd=float(kd))
    return kt,kd


def CALKW():
    if not CAL:
        raise RuntimeError("Run calibrate() first")
    return CAL.copy()


def flow_boundary(meds,q_in,u_us,evp):
    for med in meds:
        effects = PHARM[med]
        q_in *= 1. + effects["dQ"]
        u_us *= 1. + effects["dU"]
        evp += effects["dEVP"]
    return (q_in-u_us)/ULMIN,evp


def goldmann_iop(eye,meds=(),q_in=Q_IN,u_us=U_US,evp=EVP0,**kw):
    flow,venous = flow_boundary(meds,q_in,u_us,evp)
    kw.setdefault("evp_override",np.full(eye.n,venous))
    return solve_network(eye,required_flow=flow,**kw)["iop"]


class BaselineOutOfRange(ValueError):
    """The target flow lies outside the predeclared TM-factor bracket."""


def tm_factor_for_baseline(eye,baseline_iop,meds=(),evp=EVP0,distal_scale=1.):
    flow, venous = flow_boundary(meds,Q_IN,U_US,evp)
    def error(factor):
        q = solve_network(eye,baseline_iop,tm_factor=factor,distal_scale=distal_scale,
                          evp_override=np.full(eye.n,venous),**CALKW())["q_conv"]/ULMIN
        return q-flow
    if error(.02)*error(3.)>0:
        raise BaselineOutOfRange("Reference IOP outside the [0.02, 3] TM bracket")
    return optimize.brentq(error,.02,3.,xtol=1e-10)



def stent_nodes_for(eye, count):
    """Stents are placed at the first `count` nasal collector nodes."""
    nasal = [i for i in eye.cc_idx if eye.sector_mask(270.0, 120.0)[i]]
    pool = nasal if len(nasal) >= count else list(eye.cc_idx)
    return pool[:count]


def procedure_kwargs(eye, arm):
    kw = {}
    proc = arm["proc"]
    if arm["arc"] > 0 or proc in ("omni", "gatt"):
        kw["ablation_arcs"] = [(270.0, float(arm["arc"]))]
    if arm["visco"] > 0:
        kw["visco_arcs"] = [(270.0, float(arm["visco"]))]
    if arm["stents"] > 0:
        kw["stent_nodes"] = stent_nodes_for(eye, int(arm["stents"]))
    if proc == "hydrus":
        kw["scaffold_arcs"] = [(270.0, 90.0)]
    if arm["phaco"]:
        kw["phaco"] = True
    return kw


# ----------------------------------------------------------------------
# 5. ANALYSES
# ----------------------------------------------------------------------
def rosenquist(n_maps=6):
    """Ex vivo check: fixed perfusion pressure, EVP 0. Rosenquist
    reported the fraction of total resistance removed, so the primary
    metric is resistance capture (R_0 - R_arc)/(R_0 - R_360) with
    R = 1/C at the perfusion pressure; facility capture is also kept."""
    out = {}
    for pressure in (7.0, 25.0):
        caps = {30: [], 120: []}
        caps_f = {30: [], 120: []}
        for s in range(n_maps):
            eye = Eye(n=180, seed=300 + s, patchy=False)
            kw = dict(CALKW(), evp_override=np.zeros(eye.n))
            c0 = facility_at(eye, pressure, **kw)
            c360 = facility_at(eye, pressure, ablation_arcs=[(270.0, 360.0)], **kw)
            for arc in (30, 120):
                ca = facility_at(eye, pressure,
                                 ablation_arcs=[(270.0, float(arc))], **kw)
                caps[arc].append(float(((1 / c0 - 1 / ca) / (1 / c0 - 1 / c360)) * 100.0))
                caps_f[arc].append(float((ca - c0) / (c360 - c0) * 100.0))
        out[f"{pressure:.0f}"] = {str(a): float(np.median(v))
                                  for a, v in caps.items()}
        out[f"{pressure:.0f}_facility"] = {str(a): float(np.median(v))
                                           for a, v in caps_f.items()}
    return out


def toris(n_maps=6):
    """Facility change at 25 mmHg perfusion for focal implants."""
    res = {}
    for label, kwp in [("1_stent", "s1"), ("2_stent", "s2"), ("hydrus", "hy")]:
        gains = []
        for s in range(n_maps):
            eye = Eye(n=180, seed=400 + s, patchy=False)
            kw = dict(CALKW(), evp_override=np.zeros(eye.n))
            c0 = facility_at(eye, 25.0, **kw)
            if kwp == "s1":
                kw2 = dict(kw, stent_nodes=stent_nodes_for(eye, 1))
            elif kwp == "s2":
                kw2 = dict(kw, stent_nodes=stent_nodes_for(eye, 2))
            else:
                kw2 = dict(kw, scaffold_arcs=[(270.0, 90.0)])
            c1 = facility_at(eye, 25.0, **kw2)
            gains.append(float((c1 - c0) / c0 * 100.0))
        res[label] = float(np.median(gains))
    return res


def lambda_sc(n_maps=5):
    """Decay length: fit exp decay of P_SC elevation vs angular distance
    from the edge of a 90 degree ablation, at perfusion IOP 24."""
    lams = []
    for s in range(n_maps):
        eye = Eye(n=180, seed=700 + s, patchy=False)
        res = solve_network(eye, 24.0, ablation_arcs=[(270.0, 90.0)], **CALKW())
        p = res["p_sc"]
        far = np.median(p[eye.sector_mask(90.0, 90.0)])
        edge = 315.0
        dist = np.abs(((eye.deg - edge + 180.0) % 360.0) - 180.0)
        sel = (dist >= 2) & (dist <= 80)
        y = p[sel] - far
        ok = y > 0.05
        if ok.sum() >= 5:
            slope = np.polyfit(dist[sel][ok], np.log(y[ok]), 1)[0]
            if slope < 0:
                lams.append(float(-1.0 / slope))
    return {"lambda_deg_median": float(np.median(lams)) if lams else None,
            "lambda_mm": float(np.median(lams) * L_SC * 1000 / 360.0) if lams else None,
            "n_fittable": len(lams)}


# ---- Q1: sector flow classification -----------------------------------
SECTOR_CENTRE = 270.0  # nasal sector under test

def q1_sector_classification(n_maps=5, partition_rows=None):
    """Within-eye design: one nasal sector is diseased, rest of the eye
    is at the reference (POAG, baseline 24) state, same collector map
    for phenotype and its control. Observables at perfusion IOP 24:
    sector clearing = sector CC exit flux relative to the same sector
    in the control eye; reflux = reverse CC flux with IOP lowered to
    10 and venous pressure provoked to 15 mmHg, relative to control."""
    phenos = {
        "A_high_TM_patent_distal": {"tm": 0.15, "cc": 1.0, "av": 1.0, "evp_add": 0.0},
        "B_normal_reference":      {"tm": 1.0,  "cc": 1.0, "av": 1.0, "evp_add": 0.0},
        "C_stenotic_CC":           {"tm": 1.0,  "cc": 0.12, "av": 1.0, "evp_add": 0.0},
        "D_raised_distal_EVP":     {"tm": 1.0,  "cc": 1.0, "av": 0.30, "evp_add": 4.0},
    }
    table = {name: {"clear": [], "reflux": []} for name in phenos}
    for s in range(n_maps):
        eye = Eye(n=180, seed=800 + s)
        tf = tm_factor_for_baseline(eye, 24.0)
        for name, ph in phenos.items():
            mask = eye.sector_mask(SECTOR_CENTRE, 90.0)
            tm_s = np.where(mask, ph["tm"], 1.0)
            cc_s = np.where(mask, ph["cc"], 1.0)
            av_s = np.where(mask, ph["av"], 1.0)
            evp_arr = eye.evp_node + np.where(mask, ph["evp_add"], 0.0)
            kw = dict(CALKW(), tm_factor=tf)
            ctrl = solve_network(eye, 24.0, **kw)
            ctrl_r = solve_network(eye, 10.0, evp_override=np.full(eye.n, 15.0), **kw)
            test = solve_network(eye, 24.0, tm_sector=tm_s, cc_sector=cc_s,
                                 av_sector=av_s, evp_override=evp_arr, **kw)
            test_r = solve_network(eye, 10.0, tm_sector=tm_s, cc_sector=cc_s,
                                   av_sector=av_s,
                                   evp_override=np.full(eye.n, 15.0) + np.where(mask, ph["evp_add"], 0.0),
                                   **kw)
            if partition_rows is not None and name == "C_stenotic_CC":
                from sector_partition import audit_map
                row = audit_map(eye,ctrl,test,ctrl_r,test_r,mask,kw["kd"],MMHG)
                partition_rows.append(dict(seed=800+s,**row))
            def sector_flux(res):
                return float(np.sum(res["q_cc"][mask]))
            def sector_reflux(res):
                return float(np.sum(np.minimum(res["q_cc"][mask], 0.0)))
            cf, cr = sector_flux(ctrl), sector_flux(test)
            rf, rr = sector_reflux(ctrl_r), sector_reflux(test_r)
            if cf > 0:
                table[name]["clear"].append(cr / cf)
            if rf < 0:
                table[name]["reflux"].append(rr / rf)
    out = {}
    for name, d in table.items():
        out[name] = {
            "clearing_vs_control": float(np.median(d["clear"])) if d["clear"] else None,
            "reflux_vs_control": float(np.median(d["reflux"])) if d["reflux"] else None,
        }
        c = out[name]["clearing_vs_control"]
        r = out[name]["reflux_vs_control"]
        out[name]["below_forward_proxy_cutoff"] = bool(c is not None and c < 0.70)
        out[name]["above_reverse_proxy_cutoff"] = bool(r is not None and r > 0.50)
    return out


def staged_vs_maximal(n_maps=5, target=15.0):
    """Apply a stopping rule to steady-state pressures on each reference map.
    Track the angular extent of each intervention on its own structure.
    """
    levels = [1.0, 0.45, 0.22]
    out = {}
    for lev in levels:
        diffs, staged_iops, max_iops, cases = [], [], [], []
        shares = []
        for s in range(n_maps):
            eye = Eye(n=180, seed=1100 + s)
            tf = tm_factor_for_baseline(eye, 24.0)
            kw = dict(CALKW(), tm_factor=tf, distal_scale=lev)
            shares.append(emergent_distal_share(eye, 15.0, **kw))
            i1 = goldmann_iop(eye, ablation_arcs=[(270.0, 180.0)], **kw)
            ablated, dilated = 180., 0.
            final = i1
            if final > target:
                i2 = goldmann_iop(eye, ablation_arcs=[(270.0, 180.0)],
                                  visco_arcs=[(270.0, 360.0)], **kw)
                dilated, final = 360., i2
            if final > target:
                i3 = goldmann_iop(eye, ablation_arcs=[(270.0, 360.0)],
                                  visco_arcs=[(270.0, 360.0)], **kw)
                ablated, final = 360., i3
            imax = goldmann_iop(eye, ablation_arcs=[(270.0, 360.0)],
                                visco_arcs=[(270.0, 360.0)], **kw)
            staged_iops.append(final); max_iops.append(imax)
            diffs.append(final - imax)
            cases.append(dict(seed=1100+s,ablated_degrees=ablated,dilated_degrees=dilated,
                              staged_iop=final,maximal_iop=imax))
        out[f"distal_factor_{lev}"] = {
            "emergent_distal_share_pct": float(np.median(shares) * 100.0),
            "staged_final_iop_median": float(np.median(staged_iops)),
            "maximal_iop_median": float(np.median(max_iops)),
            "staged_minus_maximal_median": float(np.median(diffs)),
            "staged_minus_maximal_max": float(np.max(diffs)),
            "cases": cases,
            "maximal_ablated_degrees": 360.,
            "maximal_dilated_degrees": 360.,
            "fraction_eyes_stopping_at_stage1": float(np.mean([c['dilated_degrees']==0 for c in cases])),
        }
    return out


# ---- Q3: arc width in the low-distal regime ---------------------------
def q3_arc_width(n_maps=5):
    geoms = {
        "contig_90": [(270.0, 90.0)],
        "contig_180": [(270.0, 180.0)],
        "contig_270": [(270.0, 270.0)],
        "contig_360": [(270.0, 360.0)],
        "split_2x90": [(270.0, 90.0), (90.0, 90.0)],
        "split_3x60": [(270.0, 60.0), (30.0, 60.0), (150.0, 60.0)],
    }
    vals = {cond: {name: [] for name in geoms}
            for cond in ("baffles_off", "baffles_on", "pas_penalty")}
    for s in range(n_maps):
        eye = Eye(n=180, seed=1000 + s)
        tf = tm_factor_for_baseline(eye, 24.0)
        for baff, cond in ((False, "baffles_off"), (True, "baffles_on")):
            for name, arcs in geoms.items():
                vals[cond][name].append(goldmann_iop(
                    eye, tm_factor=tf, ablation_arcs=arcs, baffles=baff, **CALKW()))
        for name in ("contig_180", "contig_270", "contig_360"):
            vals["pas_penalty"][name].append(goldmann_iop(
                eye, tm_factor=tf, ablation_arcs=geoms[name],
                pas_penalty=True, **CALKW()))
    return {cond: {name: float(np.median(v)) if v else None for name, v in d.items()}
            for cond, d in vals.items()}


# ----------------------------------------------------------------------
