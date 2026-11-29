"""
v7_outflow_model.py
Version 7: copy of v6 with ONLY the three pre-declared changes of
MODEL_AUDIT_v7.md (C1 scaffold anatomy, C2 phaco tonography anchor,
C3 facility-denominator correctness). SCOPE (Kenny, 2026-11-27): this
model makes claims for TM bypass / canaloplasty-type procedures
(ablation arcs, canaloplasty/viscodilation, canal scaffold) and phaco.
The focal-stent operator remains in the code for completeness but is
OUT OF SCOPE: no validation target and no claim rests on it.

Original v6 header follows.

v6_outflow_model.py
Version 6 rebuild of the human conventional outflow network model.

Design brief (Kenny Lin, 2026-11-27): a quantitative model that supports
clinical heuristics for angle surgery:
  Q1  Can sectoral episcleral hyperemia identify high- vs low-flow sectors,
      and does it localise resistance upstream (TM) vs distal (collector /
      venous)? Provocative reflux is tested as the discriminator.
  Q2  When is TM ablation alone sufficient, and when does distal
      canaloplasty / viscodilation add enough to matter?
  Q3  If TM ablation alone suffices, how wide an arc is needed?

Construction rules for v6 (fixes by construction, not by patch):
  * SI units throughout. Aqueous inflow Q = 2.4 uL/min = 2.4e-9/60 m3/s.
    A units table is printed by main().
  * Per-node TM conductance is a total conductance divided by N, so total
    TM conductance is independent of node count (mesh independence is
    tested, not asserted).
  * Two-way distal coupling. Collector channels (CC) carry flux from
    Schlemm's canal (SC) into a second ring (intrascleral venous plexus,
    ISVP); the ISVP ring drains through aqueous-vein conductances to
    episcleral venous pressure (EVP). ISVP pressure feeds back into the
    canal solve in the same linear system. There is NO distal-fraction
    multiplier anywhere. The distal share of total resistance is computed
    from two solves (full network vs network with distal conductances
    multiplied by 200) and is reported as an emergent quantity.
  * Distal conductances are computed from published morphometry
    (Poiseuille) and multiplied by ONE declared calibration scalar, KD,
    solved in code (calibrate()) so that the healthy-eye emergent distal
    share equals 0.38, the mid-range literature value (range 0.25-0.50).
    KD absorbs the difference between anatomical lumens and effective
    in vivo lumens (partial collapse, segmental filling). TM conductance
    is likewise multiplied by ONE scalar, KT, solved so that healthy
    total facility at 15 mmHg equals 0.28 uL/min/mmHg. Both scalars are
    solved from declared targets inside the code; no other tuning exists.
  * Stents are physical lumens from the anterior chamber into SC at
    specified nodes, bypassing TM only. Their facility gain is computed
    and compared with Toris et al. (2020); the comparison is reported
    whether it matches or not.
  * Validation design, declared here in advance:
      - Each trial arm's TM resistance factor is set from that arm's own
        washed-out baseline IOP (one parameter per arm, solved by
        bisection). The procedure is then applied and the postoperative
        steady-state IOP is predicted. Baseline IOP is therefore an
        input with a defined role, not an ignored argument.
      - CALIBRATION arms (excluded from headline validation): the two
        phaco-only control arms (HORIZON phaco alone, iStent inject
        phaco alone). They are the source of the phaco operator
        (TM conductance x1.18) and are reported as calibration checks.
      - HELD-OUT VALIDATION arms (headline RMSE / bias): the remaining
        11 arms (GEMINI, HORIZON Hydrus+Phaco, iStent inject+Phaco,
        COMPARE Hydrus, COMPARE 2x iStent, Katz 1/2/3x iStent,
        ROMEO G1, ROMEO G2, Sato 180 GATT).
  * Surgical operators are distinct levers: TM ablation (arc list, so
    contiguous and split geometries are genuinely different operators),
    viscodilation / canaloplasty (luminal height expansion plus CC
    ostial recruitment over its own arc), their combination, stents,
    scaffold (Hydrus approximation: canal height floor plus distributed
    TM inlet over 90 degrees), and phaco (x1.18 TM conductance, labelled
    calibration).
  * Septal baffles, when enabled, scale the canal face conductivity at
    baffle faces to 12 percent. They are off unless requested.

Author: model rebuild for K. Lin. Pure NumPy / SciPy / Matplotlib.
Run:  python3 v6_outflow_model.py            (full analysis, JSON + figures)
"""

import json
import time

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ----------------------------------------------------------------------
# 1. CONSTANTS (SI units throughout)
# ----------------------------------------------------------------------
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
# 2. TRIAL ARMS (from the Gemini handoff literature summary)
#    split declared in the module docstring above.
# ----------------------------------------------------------------------
ARMS = [
    # calibration arms (phaco-only controls; source of the phaco operator)
    {"name": "HORIZON Phaco alone", "base": 25.4, "post": 20.1, "proc": "phaco",
     "arc": 0, "visco": 0, "stents": 0, "phaco": 1, "meds": [], "set": "calibration"},
    {"name": "iStent inject Phaco alone", "base": 24.5, "post": 19.1, "proc": "phaco",
     "arc": 0, "visco": 0, "stents": 0, "phaco": 1, "meds": [], "set": "calibration"},
    # held-out validation arms
    {"name": "GEMINI OMNI-360/180", "base": 23.8, "post": 15.6, "proc": "omni",
     "arc": 180, "visco": 360, "stents": 0, "phaco": 1, "meds": [], "set": "validation"},
    {"name": "HORIZON Hydrus+Phaco", "base": 25.5, "post": 17.9, "proc": "hydrus",
     "arc": 0, "visco": 0, "stents": 0, "phaco": 1, "meds": [], "set": "validation"},
    {"name": "iStent inject+Phaco", "base": 24.8, "post": 17.8, "proc": "stent",
     "arc": 0, "visco": 0, "stents": 2, "phaco": 1, "meds": [], "set": "validation"},
    {"name": "COMPARE Hydrus", "base": 27.5, "post": 17.3, "proc": "hydrus",
     "arc": 0, "visco": 0, "stents": 0, "phaco": 0, "meds": [], "set": "validation"},
    {"name": "COMPARE 2x iStent", "base": 27.3, "post": 19.2, "proc": "stent",
     "arc": 0, "visco": 0, "stents": 2, "phaco": 0, "meds": [], "set": "validation"},
    {"name": "Katz 1x iStent", "base": 25.0, "post": 14.9, "proc": "stent",
     "arc": 0, "visco": 0, "stents": 1, "phaco": 0, "meds": [], "set": "validation"},
    {"name": "Katz 2x iStent", "base": 25.0, "post": 13.6, "proc": "stent",
     "arc": 0, "visco": 0, "stents": 2, "phaco": 0, "meds": [], "set": "validation"},
    {"name": "Katz 3x iStent", "base": 25.0, "post": 12.7, "proc": "stent",
     "arc": 0, "visco": 0, "stents": 3, "phaco": 0, "meds": [], "set": "validation"},
    {"name": "ROMEO OMNI G1 (>18)", "base": 21.8, "post": 15.6, "proc": "omni",
     "arc": 180, "visco": 360, "stents": 0, "phaco": 0, "meds": ["pga"], "set": "validation"},
    {"name": "ROMEO OMNI G2 (<=18)", "base": 15.4, "post": 13.9, "proc": "omni",
     "arc": 180, "visco": 360, "stents": 0, "phaco": 0, "meds": ["pga"], "set": "validation"},
    {"name": "Sato 180 GATT", "base": 22.0, "post": 15.5, "proc": "gatt",
     "arc": 180, "visco": 0, "stents": 0, "phaco": 0, "meds": [], "set": "validation"},
]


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
def _cyclic_tridiag(diag, upper, lower):
    """Periodic tridiagonal matrix. upper[i] joins i to i+1 (wraps);
    lower[i] joins i to i-1 (wraps)."""
    n = len(diag)
    A = sp.diags([lower[1:], diag, upper[:-1]], [-1, 0, 1], format="lil")
    A[0, n - 1] = lower[0]
    A[n - 1, 0] = upper[n - 1]
    return A.tocsc()



def solve_network(eye, iop, kt=1.0, kd=1.0, tm_factor=1.0, tm_sector=None,
                  ablation_arcs=(), visco_arcs=(), stent_nodes=(),
                  scaffold_arcs=(), phaco=False, baffles=False,
                  cc_sector=None, av_sector=None, distal_scale=1.0,
                  evp_override=None, picard=5, pas_penalty=False):
    """Solve SC + ISVP pressures at a fixed anterior chamber pressure.

    iop in mmHg; all internal pressures in Pa. Returns dict with total
    conventional outflow (m3/s), facility (uL/min/mmHg), pressure fields
    (mmHg), per-node TM inflow and CC exit flux (m3/s), and luminal
    height (um). tm_sector / cc_sector / av_sector are per-node
    multipliers used for sector phenotypes (Q1) and distal disease (Q2).
    """
    n = eye.n
    iop_pa = iop * MMHG
    evp_node = eye.evp_node if evp_override is None else evp_override
    # per-node TM conductance: total conductance divided by N (mesh rule)
    g_tm = np.full(n, kt * G_TM_HEALTHY_GUESS / n) * eye.tm_patch * tm_factor
    if tm_sector is not None:
        g_tm = g_tm * tm_sector
    if phaco:
        g_tm = g_tm * PHACO_TM_MULT
    # v7 (C1, device anatomy): NO TM multiplier over the scaffold span.
    # The Hydrus admits aqueous only through its single inlet; its windows
    # face the canal lumen, so TM over the scaffolded span is not bypassed.
    abl_mask = eye.arc_mask(ablation_arcs)
    abl_mult = ABLATION_TM_MULT
    if pas_penalty:
        # PAS / cleft re-closure penalty (v1-v5 assumption, declared):
        # continuous ablation wider than 150 degrees loses up to 55
        # percent of its conductance gain, scaled by the excess width.
        for centre, width in ablation_arcs:
            if width > 150.0:
                abl_mult *= 1.0 - 0.55 * (width - 150.0) / 210.0
    g_tm[abl_mask] *= abl_mult
    # CC conductance (morphometry x KD x disease / recruitment factors)
    g_cc = kd * distal_scale * eye.g_cc_morph.copy()
    if cc_sector is not None:
        g_cc = g_cc * cc_sector
    vis_mask = eye.arc_mask(visco_arcs)
    g_cc[vis_mask] *= VISCO_CC_MULT
    # AV drain conductance
    g_av = kd * distal_scale * eye.g_av_morph.copy()
    if av_sector is not None:
        g_av = g_av * av_sector
    g_isvp = kd * distal_scale * eye.g_isvp_morph
    # stent conductance per node
    g_st = np.zeros(n)
    for node in stent_nodes:
        g_st[node] += G_STENT
    for centre, width in scaffold_arcs:
        # Hydrus inlet: the scaffold inlet sits in the anterior chamber
        # and bypasses TM at one node (declared anatomical feature).
        mid = int(round(((centre % 360.0) / 360.0) * n)) % n
        g_st[mid] += G_STENT
    # luminal height field and its sector / procedure modifiers
    h_mult = eye.h0_sector.copy()
    h_mult[vis_mask] *= VISCO_H_MULT
    h_floor = np.zeros(n)
    for centre, width in scaffold_arcs:
        h_floor[eye.sector_mask(centre, width)] = 28e-6
    h = H0 * h_mult
    p_sc = np.full(n, iop_pa * 0.9)
    p_isvp = np.full(n, EVP0 * MMHG + 100.0)
    dx = eye.dx
    for _ in range(picard):
        # Johnson-Kamm type compliance, clipped
        h_new = H0 * h_mult * (1.0 - (iop - p_sc / MMHG) / E_SC)
        h_new = np.maximum(h_new, h_floor)
        h = np.clip(0.5 * h + 0.5 * h_new, H_MIN, 45e-6)
        # canal axial segment conductance from elliptical Poiseuille K(h)
        K = (np.pi / (64.0 * MU)) * (W_SC ** 3 * h ** 3) / (W_SC ** 2 + h ** 2)
        g_seg = K / dx                       # segment i joins node i to i+1
        if baffles:
            face = (eye.deg % 30.0) < (360.0 / n)
            g_seg = np.where(face, g_seg * BAFFLE_FACE_FACTOR, g_seg)
        g_seg_prev = np.roll(g_seg, 1)       # segment joining i-1 to i
        # assemble 2N x 2N block system (sparse; measured fastest here)
        diag_sc = g_seg_prev + g_seg + g_tm + g_cc + g_st
        diag_iv = 2.0 * g_isvp + g_av + g_cc
        sc = _cyclic_tridiag(diag_sc, -g_seg, -g_seg_prev)
        iv = _cyclic_tridiag(diag_iv, np.full(n, -g_isvp), np.full(n, -g_isvp))
        coup = sp.diags(-g_cc, 0, format="csc")
        A = sp.bmat([[sc, coup], [coup, iv]], format="csc")
        rhs = np.zeros(2 * n)
        rhs[:n] = (g_tm + g_st) * iop_pa
        rhs[n:] = g_av * evp_node * MMHG
        x = spla.spsolve(A, rhs)
        p_sc_new, p_isvp_new = x[:n], x[n:]
        if np.max(np.abs(p_sc_new - p_sc)) < 1e-6:
            p_sc, p_isvp = p_sc_new, p_isvp_new
            break
        p_sc = 0.5 * p_sc + 0.5 * p_sc_new
        p_isvp = 0.5 * p_isvp + 0.5 * p_isvp_new
    q_tm = g_tm * (iop_pa - p_sc) + g_st * (iop_pa - p_sc)
    q_cc = g_cc * (p_sc - p_isvp)             # positive: SC -> ISVP
    q_conv = float(np.sum(q_tm))
    evp_eff = float(np.mean(evp_node))
    fac = q_conv / max((iop - evp_eff) * MMHG, 1e-9) / (ULMIN / MMHG)
    return {"q_conv": q_conv, "facility": float(fac),
            "p_sc": p_sc / MMHG, "p_isvp": p_isvp / MMHG,
            "q_tm": q_tm, "q_cc": q_cc, "h_um": h * 1e6,
            "g_cc": g_cc, "g_tm": g_tm}


def facility_at(eye, iop, **kw):
    return solve_network(eye, iop, **kw)["facility"]


def emergent_distal_share(eye, iop=15.0, **kw):
    """Distal share of total resistance, from two solves. The proximal
    reference multiplies every distal conductance by 200."""
    r_tot = 1.0 / facility_at(eye, iop, **kw)
    kw2 = dict(kw); kw2["distal_scale"] = kw.get("distal_scale", 1.0) * 200.0
    r_prox = 1.0 / facility_at(eye, iop, **kw2)
    return float((r_tot - r_prox) / r_tot)


CAL = {"kt": None, "kd": None}


def calibrate():
    """Solve KT and KD from the two declared targets on a healthy,
    non-patchy reference eye at 15 mmHg. Alternating fixed-point
    iteration; targets: total facility 0.28 uL/min/mmHg, emergent
    distal share 0.38."""
    eye = Eye(n=180, seed=1, patchy=False)
    kt, kd = 1.0, 0.02
    for _ in range(14):
        f = facility_at(eye, 15.0, kt=kt, kd=kd)
        share = emergent_distal_share(eye, 15.0, kt=kt, kd=kd)
        # facility scales ~linearly with kt at fixed share; share rises
        # as kd falls. Correct kd from share, then kt from facility.
        kd *= (share / DISTAL_TARGET_SHARE) ** 1.0 if share > 0 else 1.0
        kd = float(np.clip(kd, 1e-4, 5.0))
        f2 = facility_at(eye, 15.0, kt=kt, kd=kd)
        kt *= HEALTHY_FACILITY_TARGET / f2 if f2 > 0 else 1.0
        kt = float(np.clip(kt, 1e-3, 50.0))
    CAL["kt"], CAL["kd"] = kt, kd
    return kt, kd


def goldmann_iop(eye, meds=(), q_in=Q_IN, u_us=U_US, evp=EVP0, **kw):
    """Postoperative steady-state IOP (mmHg): bisection on the modified
    Goldmann balance Q_conv(IOP) = Q - U, with EVP the venous floor."""
    q, u, ev = q_in, u_us, evp
    for m in meds:
        p = PHARM[m]; q *= (1.0 + p["dQ"]); u *= (1.0 + p["dU"]); ev += p["dEVP"]
    kw = dict(kw); kw.setdefault("evp_override", np.full(eye.n, ev))
    lo, hi = ev + 0.3, 60.0
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        res = solve_network(eye, mid, **kw)
        if res["q_conv"] > (q - u):
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def tm_factor_for_baseline(eye, baseline_iop, meds=(), evp=EVP0):
    """One-parameter-per-eye calibration: TM factor so the untreated
    steady state equals the given baseline IOP. Cached per eye."""
    cache = getattr(eye, "_tf_cache", None)
    if cache is None:
        cache = eye._tf_cache = {}
    key = (round(baseline_iop, 2), tuple(meds), round(evp, 2))
    if key in cache:
        return cache[key]
    lo, hi = 0.02, 3.0
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        val = goldmann_iop(eye, meds=meds, evp=evp, tm_factor=mid, **CALKW())
        if val > baseline_iop:
            lo = mid
        else:
            hi = mid
    cache[key] = 0.5 * (lo + hi)
    return cache[key]


def CALKW():
    return {"kt": CAL["kt"], "kd": CAL["kd"]}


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


def validate_arms(n_maps=6):
    rows = []
    for arm in ARMS:
        preds = []
        for s in range(n_maps):
            eye = Eye(n=180, seed=500 + s)
            tf = tm_factor_for_baseline(eye, arm["base"], meds=arm["meds"])
            kw = dict(CALKW(), tm_factor=tf)
            kw.update(procedure_kwargs(eye, arm))
            preds.append(goldmann_iop(eye, meds=arm["meds"], **kw))
        rows.append({"arm": arm["name"], "set": arm["set"],
                     "base": arm["base"], "observed": arm["post"],
                     "predicted": float(np.median(preds)),
                     "pi_lo": float(np.percentile(preds, 2.5)),
                     "pi_hi": float(np.percentile(preds, 97.5))})
    def stats(sub):
        r = np.array([x["predicted"] - x["observed"] for x in sub])
        return {"n": len(sub), "rmse": float(np.sqrt(np.mean(r ** 2))),
                "bias": float(np.mean(r))}
    val = [x for x in rows if x["set"] == "validation"]
    cal = [x for x in rows if x["set"] == "calibration"]
    return {"rows": rows, "validation": stats(val), "calibration": stats(cal),
            "validation_no_katz": stats([x for x in val
                                         if not x["arm"].startswith("Katz")])}


def mesh_convergence():
    out = {}
    for n in (90, 180, 360):
        vals = []
        for s in range(3):
            eye = Eye(n=n, seed=600 + s)
            tf = tm_factor_for_baseline(eye, 24.0)
            vals.append(goldmann_iop(eye, tm_factor=tf,
                                     ablation_arcs=[(270.0, 180.0)], **CALKW()))
        out[str(n)] = float(np.median(vals))
    return out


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

def q1_sector_classification(n_maps=5):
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
        out[name]["hyperemia_present"] = bool(c is not None and c < 0.70)
        out[name]["reflux_present"] = bool(r is not None and r > 0.50)
    return out


# ---- Q2: TM ablation vs distal intervention ---------------------------
def q2_distal_sweep(n_maps=5):
    """Distal disease is a global stenosis factor on CC and AV
    conductances. Emergent distal share is measured at each level.
    Treatments at each level: 180 ablation, 360 ablation, 180 ablation
    + 360 viscodilation. Reference eye: untreated IOP 24."""
    levels = [1.0, 0.6, 0.45, 0.32, 0.22, 0.15]
    rows = []
    for lev in levels:
        shares, iops = [], {"abl180": [], "abl360": [], "abl180_visco360": [],
                            "maximal_abl360_visco360": []}
        for s in range(n_maps):
            eye = Eye(n=180, seed=900 + s)
            tf = tm_factor_for_baseline(eye, 24.0)
            kw = dict(CALKW(), tm_factor=tf, distal_scale=lev)
            shares.append(emergent_distal_share(eye, 15.0, **kw))
            iops["abl180"].append(goldmann_iop(eye, ablation_arcs=[(270.0, 180.0)], **kw))
            iops["abl360"].append(goldmann_iop(eye, ablation_arcs=[(270.0, 360.0)], **kw))
            iops["abl180_visco360"].append(goldmann_iop(
                eye, ablation_arcs=[(270.0, 180.0)], visco_arcs=[(270.0, 360.0)], **kw))
            iops["maximal_abl360_visco360"].append(goldmann_iop(
                eye, ablation_arcs=[(270.0, 360.0)], visco_arcs=[(270.0, 360.0)], **kw))
        row = {"distal_stenosis_factor": lev,
               "emergent_distal_share_pct": float(np.median(shares) * 100.0)}
        for k, v in iops.items():
            row[k] = float(np.median(v))
        row["visco_added_benefit_vs_abl180"] = row["abl180"] - row["abl180_visco360"]
        rows.append(row)
    return rows


# ---- Staged (adaptive) vs upfront maximal strategy --------------------
def staged_vs_maximal(n_maps=5, target=15.0):
    """Intraoperative adaptive sequence, modelled as a policy:
    Stage 1 ablate 180. If predicted IOP > target, add 360
    viscodilation. If still > target, extend ablation to 360.
    Compared against upfront maximal surgery (360 ablation + 360
    viscodilation for every eye) at three distal levels. Treated
    circumference counts ablated degrees plus viscodilated degrees.
    The policy is evaluated on model predictions, which is exactly the
    quantity a surgeon using this model would act on; it is not a
    simulation of intraoperative IOP measurement."""
    levels = [1.0, 0.45, 0.22]
    out = {}
    for lev in levels:
        diffs, staged_iops, max_iops, arcs_staged = [], [], [], []
        shares = []
        for s in range(n_maps):
            eye = Eye(n=180, seed=1100 + s)
            tf = tm_factor_for_baseline(eye, 24.0)
            kw = dict(CALKW(), tm_factor=tf, distal_scale=lev)
            shares.append(emergent_distal_share(eye, 15.0, **kw))
            i1 = goldmann_iop(eye, ablation_arcs=[(270.0, 180.0)], **kw)
            treated = 180.0
            final = i1
            if final > target:
                i2 = goldmann_iop(eye, ablation_arcs=[(270.0, 180.0)],
                                  visco_arcs=[(270.0, 360.0)], **kw)
                treated += 360.0; final = i2
            if final > target:
                i3 = goldmann_iop(eye, ablation_arcs=[(270.0, 360.0)],
                                  visco_arcs=[(270.0, 360.0)], **kw)
                treated += 180.0; final = i3
            imax = goldmann_iop(eye, ablation_arcs=[(270.0, 360.0)],
                                visco_arcs=[(270.0, 360.0)], **kw)
            staged_iops.append(final); max_iops.append(imax)
            diffs.append(final - imax); arcs_staged.append(treated)
        out[f"distal_factor_{lev}"] = {
            "emergent_distal_share_pct": float(np.median(shares) * 100.0),
            "staged_final_iop_median": float(np.median(staged_iops)),
            "maximal_iop_median": float(np.median(max_iops)),
            "staged_minus_maximal_median": float(np.median(diffs)),
            "staged_minus_maximal_max": float(np.max(diffs)),
            "mean_treated_degrees_staged": float(np.mean(arcs_staged)),
            "treated_degrees_maximal": 720.0,
            "fraction_eyes_stopping_at_stage1": float(np.mean(
                [1.0 if a == 180.0 else 0.0 for a in arcs_staged])),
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
    return {cond: {name: float(np.median(v)) for name, v in d.items()}
            for cond, d in vals.items()}


# ----------------------------------------------------------------------
# 6. MAIN
# ----------------------------------------------------------------------
def units_table():
    rows = [
        ("Aqueous inflow Q", "2.4 uL/min", f"{Q_IN:.3e} m3/s"),
        ("Uveoscleral outflow U", "0.4 uL/min", f"{U_US:.3e} m3/s"),
        ("Viscosity mu", "0.718 mPa s", f"{MU:.3e} Pa s"),
        ("SC circumference", "38 mm", f"{L_SC:.3e} m"),
        ("SC height h0", "14 um", f"{H0:.3e} m"),
        ("EVP", "9 mmHg", f"{EVP0 * MMHG:.1f} Pa"),
        ("Stent conductance (Poiseuille)", "80 um x 360 um", f"{G_STENT:.3e} m3/s/Pa"),
        ("Aqueous vein conductance each", "50 um x 8 mm", f"{G_AV_EACH:.3e} m3/s/Pa"),
        ("Facility conversion", "1 uL/min/mmHg", f"{ULMIN / MMHG:.3e} m3/s/Pa"),
    ]
    return rows


def main():
    t0 = time.time()
    kt, kd = calibrate()
    eye = Eye(n=180, seed=1, patchy=False)
    results = {"calibration": {"KT": kt, "KD": kd,
                               "healthy_facility_15": facility_at(eye, 15.0, kt=kt, kd=kd),
                               "healthy_distal_share": emergent_distal_share(eye, 15.0, kt=kt, kd=kd)},
               "units_table": units_table()}
    print("Calibration:", results["calibration"], flush=True)
    results["rosenquist"] = rosenquist(); print("Rosenquist:", results["rosenquist"], flush=True)
    results["toris"] = toris(); print("Toris:", results["toris"], flush=True)
    results["mesh_convergence_abl180_iop"] = mesh_convergence()
    print("Mesh:", results["mesh_convergence_abl180_iop"], flush=True)
    results["lambda_sc"] = lambda_sc(); print("Lambda:", results["lambda_sc"], flush=True)
    results["validation"] = validate_arms(); print("Validation:", results["validation"]["validation"], flush=True)
    results["q1_sector_classification"] = q1_sector_classification()
    print("Q1:", results["q1_sector_classification"], flush=True)
    results["q2_distal_sweep"] = q2_distal_sweep(); print("Q2:", results["q2_distal_sweep"], flush=True)
    results["staged_vs_maximal"] = staged_vs_maximal()
    print("Staged:", results["staged_vs_maximal"], flush=True)
    results["q3_arc_width"] = q3_arc_width(); print("Q3:", results["q3_arc_width"], flush=True)
    results["runtime_s"] = time.time() - t0
    with open("v6_results.json", "w") as f:
        json.dump(results, f, indent=2, default=float)
    make_figures(results)
    print("Done in", results["runtime_s"], "s")
    return results


def make_figures(results):
    # Q1 classification scatter
    q1 = results["q1_sector_classification"]
    fig, ax = plt.subplots(figsize=(6, 4))
    for name, r in q1.items():
        ax.scatter(r["clearing_vs_control"], r["reflux_vs_control"], s=60)
        ax.annotate(name.split("_")[0], (r["clearing_vs_control"], r["reflux_vs_control"]),
                    fontsize=8, xytext=(4, 4), textcoords="offset points")
    ax.axhline(0.5, ls="--", color="grey"); ax.axvline(0.7, ls="--", color="grey")
    ax.set_xlabel("Sector clearing (fraction of control sector)")
    ax.set_ylabel("Provocative reflux (fraction of control sector)")
    ax.set_title("Q1. Sector phenotypes in clearing / reflux space")
    fig.tight_layout(); fig.savefig("figures/fig_q1_classification.png", dpi=300); plt.close(fig)
    # Q2 sweep
    q2 = results["q2_distal_sweep"]
    fig, ax = plt.subplots(figsize=(6, 4))
    x = [r["emergent_distal_share_pct"] for r in q2]
    for key, lab in [("abl180", "180 ablation"), ("abl360", "360 ablation"),
                     ("abl180_visco360", "180 ablation + 360 viscodilation")]:
        ax.plot(x, [r[key] for r in q2], marker="o", label=lab)
    ax.axhline(15, ls="--", color="grey"); ax.axhline(18, ls=":", color="grey")
    ax.set_xlabel("Emergent distal share of total resistance (%)")
    ax.set_ylabel("Postoperative IOP (mmHg)")
    ax.set_title("Q2. TM ablation vs added viscodilation by distal share")
    ax.legend(fontsize=8); fig.tight_layout()
    fig.savefig("figures/fig_q2_distal.png", dpi=300); plt.close(fig)
    # Q3 arc width
    q3 = results["q3_arc_width"]
    fig, ax = plt.subplots(figsize=(6, 4))
    for cond, lab in [("baffles_off", "Baffles off"), ("baffles_on", "Baffles on")]:
        d = q3[cond]
        xs = [90, 180, 270, 360]
        ax.plot(xs, [d["contig_90"], d["contig_180"], d["contig_270"], d["contig_360"]],
                marker="o", label="Contiguous, " + lab)
    ax.set_xlabel("Contiguous ablation arc (degrees)")
    ax.set_ylabel("Postoperative IOP (mmHg)")
    ax.set_title("Q3. Arc saturation in the low-distal-resistance regime")
    ax.legend(fontsize=8); fig.tight_layout()
    fig.savefig("figures/fig_q3_arc.png", dpi=300); plt.close(fig)
    # Validation parity
    rows = results["validation"]["rows"]
    fig, ax = plt.subplots(figsize=(5, 5))
    for r in rows:
        mk = "o" if r["set"] == "validation" else "s"
        ax.scatter(r["observed"], r["predicted"], marker=mk, s=45)
    ax.plot([12, 22], [12, 22], "k--", lw=0.8)
    ax.set_xlabel("Observed postoperative IOP (mmHg)")
    ax.set_ylabel("Predicted postoperative IOP (mmHg)")
    ax.set_title("Held-out validation (circles) and calibration arms (squares)")
    fig.tight_layout(); fig.savefig("figures/fig_validation_parity.png", dpi=300); plt.close(fig)


if __name__ == "__main__":
    main()
