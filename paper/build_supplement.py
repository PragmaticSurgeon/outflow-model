"""Generate the supplement from the same numerical output as the paper."""
import csv,json,statistics
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH

root=Path(__file__).resolve().parents[1]
r=json.loads((root/'output/results.json').read_text(encoding='utf8'))
doc=Document()
sec=doc.sections[0]
sec.left_margin=sec.right_margin=Inches(.85)
sec.header.paragraphs[0].text='Supplementary Material'
sec.header.paragraphs[0].alignment=WD_ALIGN_PARAGRAPH.RIGHT
foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.RIGHT
foot.add_run('Page ').font.size=Pt(8)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
style=doc.styles['Normal'];style.font.name='Arial';style.font.size=Pt(11)
def table(head,body):
    t=doc.add_table(rows=1,cols=len(head))
    t.style='Light Shading Accent 1'
    widths=None
    if head[:2]==['ID','Arm or cohort']:
        widths=[.45,2.1,.55,.8,.95,.85,.75]
    elif head[:2]==['ID','Source criterion']:
        widths=[.48,3.12,1.15,1.7]
    elif 'Untreated' in head:
        widths=[.72,.69,.80,.80,.80,1.02,1.02,.75]
    if widths:
        t.autofit=False
        for col,width in zip(t.columns,widths):col.width=Inches(width)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
    for row in [head,*body]:
        cells=t.rows[0].cells if row is head else t.add_row().cells
        for j,(cell,value) in enumerate(zip(cells,row)):
            if widths:cell.width=Inches(widths[j])
            q=cell.paragraphs[0];q.paragraph_format.space_after=Pt(2)
            q.add_run(str(value)).font.size=Pt(9)
    return t
med=statistics.median
def f(x):return f'{x:.2f}'
def sci(x):
    mantissa,exponent=f'{x:.2e}'.split('e')
    return mantissa+' × 10'+str(int(exponent)).translate(str.maketrans('-0123456789','⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))
rows=r['clinical']['rows']
benchmark=[z for z in rows if z['role']=='benchmark']
doc.add_heading('Supplementary material',0)
doc.add_paragraph('Distal Outflow Resistance and Target Pressure After Trabecular Ablation and Canaloplasty in a Two-Ring Model')
doc.add_paragraph(f"Model {r['version']} · Supplementary Material")
doc.add_heading(f'Table S1. Clinical pressure comparisons ({len(benchmark)} benchmark observations)',1)
doc.add_paragraph('Model values are medians over 24 synthetic collector maps. Observed values are published arm means or reconstructions documented in the clinical source ledger. Errors are model minus observation (mmHg). Repeat visits in a cohort enter the descriptive summary separately.')
with (root/'input/clinical_arms.csv').open(encoding='utf-8-sig') as stream:
    ledger={z['arm_id']:z for z in csv.DictReader(stream)}
def row(z):return (z['id'],z['name'],z['month'],f(z['baseline']),f(z['observed']),f(z['predicted']),f(z['predicted']-z['observed']))
cols=['ID','Arm or cohort','Month','Base','Follow-up','Model','Error']
table(cols,[row(z) for z in benchmark])
doc.add_paragraph().add_run(f'Historical phacoemulsification controls (excluded from the {len(benchmark)}-observation benchmark):').bold=True
table(cols,[row(z) for z in rows if z['role']=='historical control'])
doc.add_paragraph(f'Note: The {len(ledger)}-record source ledger in the accompanying analysis archive includes source URLs, exclusion categories, endpoint notes, medication assumptions, and responder definitions. Record V11 (untraceable 180° trabeculotomy entry) was excluded. Follow-up and washout denominators can differ from enrollment.')
doc.add_page_break();doc.add_heading('Table S2. Published and modeled responder percentages',1)
doc.add_paragraph('The model percentage is the fraction of 24 simulated collector maps meeting the coded pressure criterion. Medication changes required by clinical endpoints are approximated only through class-level operators, and a map frequency is not an estimated patient-level probability.')
table(['ID','Source criterion','Published (%)','Maps meeting criterion (%)'],[(z['id'],z['definition'],f(z['observed']),f(z['simulated'])) for z in r['clinical']['responders']])
doc.add_heading('Table S3. Reference scenarios without phacoemulsification',1)
doc.add_paragraph('Each value is a median from five matched collector maps (all pressures in mmHg). The untreated IOP was fitted to 24 mmHg at reference distal conductance (scale 1.0). The paired gain column reports the median of within-map differences between 180° ablation alone and 180° ablation plus 360° dilation.')
table(['Distal scale','Index (%)','Untreated','180° alone','360° alone','180° + dilation','360° + dilation','Paired gain'],[(z['scale'],f(z['index']),f(med(z['untreated'])),f(med(z['alone']['a180'])),f(med(z['alone']['a360'])),f(med(z['alone']['added'])),f(med(z['alone']['maximal'])),f(med(a-b for a,b in zip(z['alone']['a180'],z['alone']['added'])))) for z in r['sweep']])
doc.add_heading('Table S4. Different canal compliance moduli fitting the same healthy targets',1)
doc.add_paragraph('For each canal compliance modulus we refitted both conductance scalars to healthy facility 0.28 µL/min/mmHg and counterfactual distal index 0.38 in the healthy reference eye. At distal scale 0.45, each of five synthetic eyes was refitted to the same 24-mmHg untreated baseline. Pressure columns are five-map medians (mmHg); the last column counts maps at or below 15 mmHg after 360° ablation plus 360° dilation.')
table(['Modulus (mmHg)','TM scale','Distal scale at calibration','Healthy facility / index','180° alone','360° + dilation','At target / 5'],[(f(v['modulus_mmHg']),f"{v['kt']:.5f}",f"{v['kd']:.5f}",f"{v['facility']:.3f} / {v['index']:.3f}",f(med(c['a180'] for c in v['cases'])),f(med(c['maximal'] for c in v['cases'])),sum(c['maximal']<=15 for c in v['cases'])) for v in r['same_targets']])
grid=r['visco_grid'];heights=grid['h_vals'];collectors=grid['cc_vals']
assert len(heights)==6 and len(collectors)==4 and all(len(z['benefit_grid_mmHg'])==24 for z in grid['levels'])
doc.add_heading(f"Table S5. Dilation sensitivity across the {sum(len(z['benefit_grid_mmHg']) for z in grid['levels'])}-cell parameter grid",1)
doc.add_paragraph(f'Each distal conductance level contains 24 combinations of six canal-height multipliers ({min(heights):.1f}–{max(heights):.1f}) and four collector-conductance multipliers ({min(collectors):.1f}–{max(collectors):.1f}). Each cell is a three-map median paired benefit of adding 360° dilation after 180° ablation. The final column gives the largest benefit across modeled 7-mm and 15-mm sustained dilation segments at that level. All benefits are in mmHg.')
table(['Distal scale','Index (%)','Maximum, 360°','Cells ≥1.5 / 24','Maximum, short segments'],[(z['distal_stenosis_factor'],f(z['emergent_distal_share_pct']),f(z['max_grid_benefit']),sum(x>=1.5 for x in z['benefit_grid_mmHg'].values()),f(z['max_yuan_benefit'])) for z in r['visco_grid']['levels']])
doc.add_heading('Distal hydraulic dissipation in the Figure 3 control maps',1)
diss=r['sector_partition']
def median_key(k):return med(z[k] for z in diss)
doc.add_paragraph(f'For the control at chamber pressure 24 mmHg, the whole-eye collector-to-vein conductance ratio ranged from {min(x["whole_eye_cc_to_vein_conductance"] for x in diss):.1f} to {max(x["whole_eye_cc_to_vein_conductance"] for x in diss):.1f} across the five maps (median {median_key("whole_eye_cc_to_vein_conductance"):.1f}). The median shares of distal hydraulic dissipation were {median_key("cc_pct_distal_work"):.1f}% in collectors, {median_key("plexus_pct_distal_work"):.1f}% in the plexus, and {median_key("vein_pct_distal_work"):.1f}% in aqueous veins. Within each map these shares sum to 100%; the separately calculated medians need not sum to 100%.')
doc.add_paragraph('For an edge with flow q and pressure drop Δp, the hydraulic power loss is qΔp. Distal power includes the collectors, both directions of axial flow in the plexus (each edge counted once), and the outflow to the aqueous veins. In each solved control map the sum equaled the power entering from the canal less that delivered to the venous boundary. The conductance ratio alone omits the plexus losses and the distribution of pressures and flows. These are model quantities at the stated operating point.')
doc.add_heading('Numerical verification and conservation audit',1)
q=r['witness'];d=r['solver_diagnostics']
inflow,transfer,outflow=(f'{v:.8f}' for v in q['flows'])
doc.add_paragraph(f"Conservation witness (seed {q['seed']}, distal scale {q['scale']}, 180° nasal ablation): steady-state IOP = {q['iop']:.8f} mmHg; trabecular inflow, collector-channel transfer, and aqueous-vein outflow were {inflow}, {transfer}, and {outflow} µL/min, respectively. An independent verification script solved this case using absolute ring pressures, fixed-point iteration for canal height, and a scalar pressure root.")
doc.add_paragraph(f"Across all {d['solves']:,} hydraulic solves in the main analysis, the maximum absolute local nodal residual was {sci(d['worst_node'])} µL/min and the maximum interface discrepancy across inlet, collectors, and venous outlet was {sci(d['worst_interface'])} µL/min.")
doc.core_properties.title='Supplementary material — Two-ring outflow model'
doc.save(root/'supplement_v21.docx')

