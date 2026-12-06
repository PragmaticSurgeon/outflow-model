"""Rebuild the v8 results, plots and offline explorer."""
from pathlib import Path
import csv, json, sys, math, statistics
import numpy as np
import model as m
import sensitivity as sens

ROOT = Path(__file__).resolve().parents[1]
LEVELS = (1., .60, .45, .32, .22, .15)
PLANS = {"a90": ([(270,90)],[]), "a180": ([(270,180)],[]), "split": ([(270,60),(30,60),(150,60)],[]),
         "a270": ([(270,270)],[]), "a360": ([(270,360)],[]), "added": ([(270,180)],[(270,360)]),
         "maximal": ([(270,360)],[(270,360)])}
def median(values):
    return float(np.median(values))

def crossing(index, pressure, target):
    for x,y in zip(zip(index,pressure),zip(index[1:],pressure[1:])):
        x0,p0=x; x1,p1=y
        if p0 == target: return x0
        if p0 < target <= p1: return x0+(x1-x0)*(target-p0)/(p1-p0)
    return None

def crossings(rows, phaco="alone"):
    output={}
    for key in ("a180","maximal"):
        for target in (15,18):
            x=[row["index"] for row in rows]
            y=[median(row[phaco][key]) for row in rows]
            map_values=[crossing([r["indices"][j] for r in rows],[r[phaco][key][j] for r in rows],target) for j in range(len(rows[0]["indices"]))]
            output[f"{key}_{target}"]={"median_curve":crossing(x,y,target),"paired_map_crossings":map_values}
    return output

def sweep(seeds=range(900,905), plans=PLANS, phaco_options=("alone","phaco")):
    eyes=[m.Eye(180,s) for s in seeds]
    factors=[m.tm_factor_for_baseline(eye,24.) for eye in eyes]
    rows=[]
    for level in LEVELS:
        row={"scale":level,"indices":[],"untreated":[]}
        for op in phaco_options:row[op]={key:[] for key in plans}
        for eye,factor in zip(eyes,factors):
            kw=dict(m.CALKW(),tm_factor=factor,distal_scale=level)
            row["indices"].append(100*m.emergent_distal_share(eye,15.,**kw))
            row["untreated"].append(m.goldmann_iop(eye,**kw))
            for op in phaco_options:
                for key,(a,v) in plans.items():
                    val=m.goldmann_iop(eye,ablation_arcs=a,visco_arcs=v,phaco=(op=="phaco"),**kw)
                    row[op][key].append(val)
        row["index"]=median(row["indices"])
        rows.append(row)
    return rows

def matched_baseline():
    out=[]
    for lev in LEVELS:
        cases=[]
        for s in range(900,905):
            eye=m.Eye(180,s)
            try:tf=m.tm_factor_for_baseline(eye,24.,distal_scale=lev)
            except m.BaselineOutOfRange:
                cases.append({"seed":s,"feasible":False});continue
            kw=dict(m.CALKW(),tm_factor=tf,distal_scale=lev)
            case={"seed":s,"feasible":True,"baseline":m.goldmann_iop(eye,**kw),"index":100*m.emergent_distal_share(eye,15.,**kw)}
            for key in ("a180","maximal"):
                a,v=PLANS[key];case[key]=m.goldmann_iop(eye,ablation_arcs=a,visco_arcs=v,**kw)
            cases.append(case)
        out.append({"scale":lev,"cases":cases})
    return out

def mesh():
    out={}
    for n in (180,360,720):
        pairs=[]
        for seed in range(1000,1005):
            src=m.Eye(180,seed); eye=m.Eye(n,seed)
            eye.cc_idx=src.cc_idx*(n//180);eye.g_cc_morph=np.zeros(n)
            eye.g_cc_morph[eye.cc_idx]=src.g_cc_morph[src.cc_idx]
            patch=[src.tm_patch[np.flatnonzero(src.deg//15==b)[0]] for b in range(24)]
            eye.tm_patch=np.asarray(patch)[(eye.deg//15).astype(int)]
            kw=dict(m.CALKW(),tm_factor=m.tm_factor_for_baseline(eye,24.))
            pairs.append({k:m.goldmann_iop(eye,ablation_arcs=PLANS[k][0],**kw) for k in ("a180","split","a270","a360")})
        out[n]={"cases":pairs,"split_gain":median([z["a180"]-z["split"] for z in pairs]),
                "last90":median([z["a270"]-z["a360"] for z in pairs])}
    return out

def same_targets():
    original_modulus=m.E_SC
    rows=[]
    try:
        for modulus in (18.,28.,40.):
            m.E_SC=modulus
            m.calibrate()
            healthy=m.Eye(180,1,False)
            row=dict(modulus_mmHg=modulus,**m.CALKW(),facility=m.facility_at(healthy,15.,**m.CALKW()),
                     index=m.emergent_distal_share(healthy,15.,**m.CALKW()),cases=[])
            for seed in range(900,905):
                eye=m.Eye(180,seed)
                tm=m.tm_factor_for_baseline(eye,24.,distal_scale=.45)
                kw=dict(m.CALKW(),tm_factor=tm,distal_scale=.45)
                row["cases"].append(dict(seed=seed,baseline=m.goldmann_iop(eye,**kw),**{
                    key:m.goldmann_iop(eye,ablation_arcs=PLANS[key][0],visco_arcs=PLANS[key][1],**kw)
                    for key in ("a180","maximal")}))
            rows.append(row)
    finally:
        m.E_SC=original_modulus
        m.calibrate()
    return rows

def stats(rows):
    err=np.array([r["predicted"]-r["observed"] for r in rows])
    return {"n":len(err),"bias":float(err.mean()),"rmse":float(np.sqrt(np.mean(err**2))),
            "sd":float(err.std(ddof=1)) if len(err)>1 else None}

def clinical():
    with (ROOT/"input/clinical_arms.csv").open(encoding="utf-8-sig") as f:inputs=list(csv.DictReader(f))
    records=[];responders=[]
    eyes=[m.Eye(180,s) for s in range(500,524)]
    for row in inputs:
        if row["role"] not in ("benchmark","historical control"):continue
        op={"proc":row["proc"],"arc":float(row["arc_deg"]),"visco":float(row["visco_deg"]),"stents":int(row["stents"]),"phaco":int(row["phaco"])}
        before,after=([v for v in row[k].split(";") if v] for k in ("meds_pre_operator","meds_post_operator"))
        base=float(row["baseline_iop"]);arr=[]
        for eye in eyes:
            tf=m.tm_factor_for_baseline(eye,base,meds=before)
            arr.append(m.goldmann_iop(eye,meds=after,tm_factor=tf,**m.CALKW(),**m.procedure_kwargs(eye,op)))
        r={"id":row["arm_id"],"name":row["name"],"role":row["role"],"class":row["class_primary"],
           "month":int(row["month"]),"cohort":row["cohort"],"baseline":base,"observed":float(row["followup_iop"]),"predicted":median(arr),"maps":arr}
        records.append(r)
        if r["role"]=="benchmark" and row["responder_type"]:
            crit=row["responder_type"]
            if crit=="range5_18": meets=[5<=a<=18 for a in arr]
            elif crit=="gt20": meets=[a<0.8*base for a in arr]
            elif crit=="ge20": meets=[a<=0.8*base for a in arr]
            else: raise ValueError(crit)
            responders.append({"id":r["id"],"definition":row["responder_definition"],"observed":float(row["responder_published_pct"]),"simulated":100*sum(meets)/len(arr)})
    held=[r for r in records if r["role"]=="benchmark"]
    assert len(held)==14 and len(records)==16
    classes=sorted({r["class"] for r in held})
    return {"rows":records,"summary":stats(held),"by_class":{c:stats([r for r in held if r["class"]==c]) for c in classes},
            "responders":responders,"without_streamline":stats([r for r in held if r["id"]!="N15"])}

def bench():
    absolute={}
    for p in (7.,25.):
        vals=[]
        for seed in range(300,306):
            eye=m.Eye(180,seed,False);kw=dict(m.CALKW(),evp_override=np.zeros(180))
            c0=m.facility_at(eye,p,**kw);c1=m.facility_at(eye,p,ablation_arcs=[(270,360)],**kw)
            vals.append(100*(1-c0/c1))
        absolute[int(p)]=median(vals)
    return {"capture":m.rosenquist(),"absolute_removed":absolute,"device_facility_gain":m.toris()}

def hydraulic_checks():
    eye=m.Eye(180,900);tf=m.tm_factor_for_baseline(eye,24.)
    kw=dict(m.CALKW(),tm_factor=tf,distal_scale=.45,ablation_arcs=[(270,180)])
    s=m.solve_network(eye,required_flow=2.,**kw)
    flows=[a.sum()/m.ULMIN for a in (s["q_tm"],s["q_cc"],s["q_vein"])]
    assert max(abs(q-2) for q in flows)<2e-8
    fixed=m.solve_network(eye,s["iop"],**kw)
    assert abs(fixed["q_conv"]/m.ULMIN-2)<1e-8
    reverse=m.solve_network(eye,10.,evp_override=np.full(180,15.),**kw)
    assert reverse["q_conv"]<0 and reverse["facility"]>0
    zero=m.solve_network(eye,9.,**kw)
    assert zero["facility"] is None and abs(zero["q_conv"]/m.ULMIN)<1e-9
    for n in (180,360,720):
        e=m.Eye(n,900)
        for arcs in (PLANS["split"][0],PLANS["a180"][0],[(0,180)]):
            assert abs(m.ablated_fraction(e,arcs).sum()*360/n-180)<1e-9
    return {"seed":900,"scale":.45,"ablated_degrees":180,"iop":s["iop"],"flows":flows}

def main():
    m.calibrate();eye=m.Eye(180,1,False)
    result={"version":"v8","parent":"f2ffc639512020e2d1d35b7a2ba60d14d579f47d",
            "calibration":dict(m.CALKW(),facility=m.facility_at(eye,15.,**m.CALKW()),index=m.emergent_distal_share(eye,15.,**m.CALKW()))}
    result["witness"]=hydraulic_checks()
    result["sweep"]=sweep()
    result["crossings"]=crossings(result["sweep"])
    print("reference sweep complete",flush=True)
    result["bench"]=bench();result["arc"]=m.q3_arc_width();result["mesh"]=mesh()
    result["staging"]=m.staged_vs_maximal()
    result["sector_partition"]=[]
    result["sector"]=m.q1_sector_classification(partition_rows=result["sector_partition"])
    result["matched_baseline"]=matched_baseline()
    result["same_targets"]=same_targets()
    result["clinical"]=clinical();print("clinical benchmark complete",flush=True)
    result["visco_grid"]=sens.item1_visco()
    result["coupling"]=sens.item4_sector()
    result["tornado"]=sens.item5_tornado()
    result["calibration_sensitivity"]={}
    for target in (.25,.38,.50):
        m.DISTAL_TARGET_SHARE=target;m.calibrate()
        rows=sweep(range(900,905),{k:PLANS[k] for k in ("a180","maximal")},("alone",))
        result["calibration_sensitivity"][str(target)]=crossings(rows)
    m.DISTAL_TARGET_SHARE=.38;m.calibrate()
    result["solver_diagnostics"]=m.diagnostics.copy()
    out=ROOT/"output";out.mkdir(exist_ok=True)
    data=json.dumps(result,allow_nan=False,indent=2,default=float)
    temp=out/"results.tmp";temp.write_text(data,encoding="utf8");temp.replace(out/"results.json")
    from render import render
    render(result)
    print("Completed",result["clinical"]["summary"],result["solver_diagnostics"],flush=True)

if __name__=="__main__":main()

