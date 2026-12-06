"""All four manuscript figures and the web data are rendered from output/results.json."""
from pathlib import Path
import json, csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
COLORS=["#1e536e","#b45824","#32816d","#694581"]
def out(fig,n):
    fig.savefig(ROOT/"figures"/f"figure{n}.png",dpi=300,bbox_inches="tight",pad_inches=.09,facecolor="white")
    plt.close(fig)
def axes_style(ax):
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(axis="y",alpha=.17)
    ax.set_axisbelow(True)
def render(r):
    plt.rcParams.update({"font.size":9,"axes.titlesize":10,"font.family":"DejaVu Sans"})
    (ROOT/"figures").mkdir(exist_ok=True);(ROOT/"website").mkdir(exist_ok=True)
    rows=r["sweep"];x=[z["index"] for z in rows]
    f,ax=plt.subplots(figsize=(6.3,3.8),layout="constrained")
    for key,label,c,mk,ls in zip(("a180","a360","added","maximal"),("180° ablation","360° ablation","180° + 360° dilation","360° + 360° dilation"),COLORS,("o","s","^","D"),("-","-","--","--")):
        ax.plot(x,[np.median(z["alone"][key]) for z in rows],color=c,marker=mk,ms=4,ls=ls,lw=1.6,label=label)
    for goal in (15,18):
        ax.axhline(goal,ls=":",color="#6a6a6a",lw=1)
        ax.text(59.8,goal+.15,str(goal),ha="right",va="bottom",fontsize=8)
    ax.set(xlabel="Distal resistance index at 15 mmHg (%)",ylabel="Postoperative IOP (mmHg)",xlim=(17,61))
    axes_style(ax);ax.legend(frameon=False,ncol=2,loc="upper left",fontsize=8);out(f,1)
    f,(a,b)=plt.subplots(1,2,figsize=(6.5,3),layout="constrained")
    arc=r["arc"]; deg=[90,180,270,360]
    for k,col,lab in (("baffles_off",COLORS[0],"Reference"),("baffles_on",COLORS[1],"Septal baffles")):
        a.plot(deg,[arc[k][f"contig_{i}"] for i in deg],marker="o",color=col,label=lab)
    a.scatter([180],[arc["baffles_off"]["split_3x60"]],color=COLORS[2],marker="D",label="Three 60° arcs",zorder=5)
    a.set(xticks=deg,xlabel="Total ablation (degrees)",ylabel="Median IOP (mmHg)",title="A   Arc extent");a.legend(frameon=False,fontsize=7)
    stages=list(r["staging"].values())
    xx=np.arange(3)
    for offset,key,label,col in ((-.08,"staged_final_iop_median","Staged",COLORS[0]),(.08,"maximal_iop_median","Immediate maximal",COLORS[1])):
        b.scatter(xx+offset,[v[key] for v in stages],s=30,label=label,color=col)
    b.axhline(15,color="#555",ls=":",lw=1);b.set(xticks=xx,xticklabels=["1.00","0.45","0.22"],xlabel="Distal conductance scale",ylabel="Median IOP (mmHg)",title="B   Stopping at 15 mmHg")
    b.legend(frameon=False,fontsize=7);axes_style(a);axes_style(b);out(f,2)
    f,ax=plt.subplots(figsize=(6,3.2),layout="constrained")
    vals=list(r["sector"].values());xx=np.arange(4)
    for off,key,lab,c in ((-.15,"clearing_vs_control","Forward flow",COLORS[0]),(.15,"reflux_vs_control","Provoked reverse flow",COLORS[1])):
        ax.bar(xx+off,[y[key] for y in vals],width=.3,label=lab,color=c)
    ax.axhline(1,color="#444",ls=":",lw=1);ax.set(xticks=xx,xticklabels=["High TM\nresistance","Control","Stenotic\ncollectors","Raised local\nvenous pressure"],ylabel="Flow relative to paired control",ylim=(0,1.85))
    ax.legend(frameon=False,ncol=2);axes_style(ax);out(f,3)
    f,ax=plt.subplots(figsize=(5.5,3.7),layout="constrained")
    groups=(("canaloplasty combo","Canal intervention","o"),("scaffold","Scaffold","s"),("phaco alone","Phaco alone","^"),("historical control","Historical control","D"))
    ax.plot([10,26],[10,26],color="#777",lw=1,ls="--")
    for (key,label,mk),c in zip(groups,COLORS):
        entries=[v for v in r["clinical"]["rows"] if (v["role"] if v["role"]=="historical control" else v["class"])==key]
        ax.scatter([v["observed"] for v in entries],[v["predicted"] for v in entries],marker=mk,color=c,label=label,s=31,alpha=.85)
    ax.set(xlim=(10,26),ylim=(10,26),xlabel="Published or reconstructed mean IOP (mmHg)",ylabel="Median model IOP (mmHg)");axes_style(ax);ax.legend(frameon=False,fontsize=8);out(f,4)
    js="window.OUTFLOW_RESULTS = "+json.dumps({"version":r["version"],"rows":rows,"crossings":r["crossings"]},allow_nan=False,separators=(",",":"))+";\n"
    (ROOT/"website/scenarios.js").write_text(js,encoding="utf8")
    # The project Pages site serves the repository root; both entry points share assets.
    html=(ROOT/"website/index.html").read_text(encoding="utf-8-sig")
    for asset in ("style.css","gate.css","explorer.js","scenarios.js","gate.js"):
        html=html.replace('"'+asset+'"','"website/'+asset+'"')
    (ROOT/"index.html").write_text(html,encoding="utf8")
    with (ROOT/"output/benchmark.csv").open("w",encoding="utf8",newline="") as stream:
        w=csv.writer(stream);w.writerow(["id","name","role","class","month","baseline","observed","predicted","predicted_minus_observed"])
        for v in r["clinical"]["rows"]:w.writerow([v[k] for k in ("id","name","role","class","month","baseline","observed","predicted")]+[v["predicted"]-v["observed"]])
if __name__=="__main__":
    render(json.loads((ROOT/"output/results.json").read_text()))

