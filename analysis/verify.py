"""Independent numerical and file-consistency checks for a completed build."""
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import numpy as np
from scipy.sparse import bmat, coo_matrix, diags
from scipy.sparse.linalg import spsolve
import model as m

ROOT=Path(__file__).resolve().parents[1]

def picard_witness():
    """Fixed chamber pressure. Independently assemble absolute-pressure equations."""
    m.calibrate()
    eye=m.Eye(180,900)
    tm=m.tm_factor_for_baseline(eye,24.)
    cfg=m.CALKW()
    n=eye.n
    step=360/n
    dist=np.abs((eye.deg-270+180)%360-180)
    fraction=np.clip((90+step/2-dist)/step,0,1)
    unit=m.MMHG/m.ULMIN
    inlet=cfg['kt']*m.G_TM_HEALTHY_GUESS*unit*tm*eye.tm_patch*(1+49*fraction)/n
    cc=.45*cfg['kd']*unit*eye.g_cc_morph
    vein=.45*cfg['kd']*unit*eye.g_av_morph
    plex=np.full(n,.45*cfg['kd']*unit*eye.g_isvp_morph)
    def laplace(g):
        i=np.arange(n)
        j=(i+1)%n
        return coo_matrix((np.r_[g,g,-g,-g],(np.r_[i,j,i,j],np.r_[i,j,j,i])),shape=(n,n)).tocsc()
    def interfaces(pressure):
        h=np.full(n,m.H0)
        for _ in range(150):
            axial=np.pi*m.W_SC**3*h**3*unit/(64*m.MU*(m.W_SC**2+h**2)*eye.dx)
            matrix=bmat([[laplace(axial)+diags(inlet+cc),-diags(cc)],
                         [-diags(cc),laplace(plex)+diags(cc+vein)]],format='csc')
            psc,pvp=np.split(spsolve(matrix,np.r_[inlet*pressure,vein*eye.evp_node]),2)
            equilibrium=np.clip(m.H0*(1-(pressure-psc)/m.E_SC),m.H_MIN,45e-6)
            if np.max(np.abs(h-equilibrium))<1e-16:
                return np.array([sum(inlet*(pressure-psc)),sum(cc*(psc-pvp)),sum(vein*(pvp-eye.evp_node))])
            h=(h+equilibrium)/2
        raise ArithmeticError('Independent Picard reference failed to converge')
    from scipy.optimize import brentq
    pressure=brentq(lambda p:interfaces(p)[0]-2.,10.,24.,xtol=1e-11)
    return pressure,interfaces(pressure)

def main():
    data=json.loads((ROOT/'output/results.json').read_text(encoding='utf8'))
    sweep=data['sweep']
    with (ROOT/'output/benchmark.csv').open(encoding='utf-8-sig') as f:
        rows=[r for r in csv.DictReader(f) if r['role']=='benchmark']
    with (ROOT/'input/clinical_arms.csv').open(encoding='utf-8-sig') as f:
        ledger=list(csv.DictReader(f))
    assert len(ledger)==33 and len(rows)==14
    assert {r['id'] for r in rows}=={r['arm_id'] for r in ledger if r['role']=='benchmark'}
    assert 'V11' not in {r['id'] for r in rows}
    errors=[float(r['predicted'])-float(r['observed']) for r in rows]
    bias=statistics.mean(errors)
    rmse=math.sqrt(statistics.mean(e*e for e in errors))
    assert abs(bias-data['clinical']['summary']['bias'])<1e-11 and abs(rmse-data['clinical']['summary']['rmse'])<1e-11
    lower,upper=sweep[1:3]
    p0,p1=(statistics.median(r['alone']['a180']) for r in (lower,upper))
    boundary=lower['index']+(15-p0)*(upper['index']-lower['index'])/(p1-p0)
    assert abs(boundary-data['crossings']['a180_15']['median_curve'])<1e-11
    p,flows=picard_witness()
    assert abs(p-data['witness']['iop'])<1e-7 and max(abs(flows-2.))<1e-8
    payload=(ROOT/'website/scenarios.js').read_text(encoding='utf8')
    site=json.loads(payload.removeprefix('window.OUTFLOW_RESULTS = ').strip().removesuffix(';'))
    assert site['rows']==sweep and site['crossings']==data['crossings'] and site['version']==data['version']
    with ZipFile(ROOT/'manuscript_v21.docx') as z:
        media={hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.startswith('word/media/')}
        assert media=={hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'figures').glob('figure*.png')}
        text=''.join(ET.fromstring(z.read('word/document.xml')).itertext())
        for number in (f'{bias:.2f}',f'{rmse:.2f}',f'{boundary:.2f}'):
            assert number in text,number
    # Check Figure 3 working fractions directly on each retained map.
    mechanism=data['sector_partition']
    assert [z['seed'] for z in mechanism]==list(range(800,805))
    for z in mechanism:
        assert abs(z['cc_pct_distal_work']+z['plexus_pct_distal_work']+z['vein_pct_distal_work']-100)<1e-9
        assert abs(.12*z['nasal_weighted_gradient_ratio']-z['nasal_forward_flow_ratio'])<1e-9
        assert abs(.12*z['nasal_weighted_reverse_gradient_ratio']-z['nasal_reverse_flow_ratio'])<1e-9
    for field,reported in [('nasal_forward_flow_ratio','clearing_vs_control'),('nasal_reverse_flow_ratio','reflux_vs_control')]:
        assert abs(statistics.median(z[field] for z in mechanism)-data['sector']['C_stenotic_CC'][reported])<1e-9
    from docx import Document
    manuscript=Document(ROOT/'manuscript_v21.docx')
    supplement=Document(ROOT/'supplement_v21.docx')
    prose=' '.join(p.text for p in manuscript.paragraphs)
    for number in range(1,6):assert f'Supplementary Table S{number}' in prose
    plot_table=next(t for t in supplement.tables if 'Untreated' in [c.text for c in t.rows[0].cells])
    col_names=[c.text for c in plot_table.rows[0].cells]
    for row,scenario in zip(plot_table.rows[1:],sweep,strict=True):
        for col,plan in [('180° alone','a180'),('360° alone','a360'),('180° + dilation','added'),('360° + dilation','maximal')]:
            assert row.cells[col_names.index(col)].text==f"{statistics.median(scenario['alone'][plan]):.2f}"
    import re
    cited=set()
    for para in manuscript.paragraphs:
        for run in para.runs:
            if run.font.superscript and re.fullmatch(r'[0-9]+(?:[,–][0-9]+)*',run.text) and para.style.name!='Equation':
                for part in run.text.split(','):
                    first,_,last=part.partition('–')
                    cited.update(range(int(first),int(last or first)+1))
    assert cited==set(range(1,1+sum(p.style.name=='Reference' for p in manuscript.paragraphs)))
    root_page=(ROOT/'index.html').read_text(encoding='utf8')
    site_page=(ROOT/'website/index.html').read_text(encoding='utf-8-sig')
    for asset in ('scenarios.js','style.css','explorer.js','gate.css','gate.js'):
        assert f'"website/{asset}"' in root_page
        site_page=site_page.replace(f'"{asset}"',f'"website/{asset}"')
    assert site_page==root_page
    # Both entry points open on the disclaimer gate, which quotes the benchmark summary.
    assert bias<0
    for token in ('id="gate"','id="agreeBtn"','id="declineBtn"','<main id="tool" hidden>',f'{len(rows)} clinical observations',f'{rmse:.2f}&nbsp;mmHg',f'&minus;{abs(bias):.2f}&nbsp;mmHg'):
        assert token in root_page,token
    print(f'14 observations. RMSE {rmse:.8f}, bias {bias:.8f}. Interpolated crossing {boundary:.8f}%.')
    print(f'Independent Picard network: {p:.9f} mmHg, inflow / collectors / veins {flows}.')
    print('Word figures match all four PNG files. Website scenario data and crossings match results.json.')
    print('Both site pages open on the disclaimer gate, and its benchmark figures match results.json.')
if __name__=='__main__':main()

