"""Generate manuscript_v21.docx from the v8 results and the v19 author metadata."""
from pathlib import Path
import json,re,statistics, math
from docx import Document
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/'output/results.json').read_text(encoding='utf8'))
src=json.loads((ROOT/'paper/source_material.json').read_text(encoding='utf8'))
doc=Document()
ver=r['version']; title='Distal Outflow Resistance and Target Pressure After Trabecular Ablation and Canaloplasty in a Two-Ring Model'
sec=doc.sections[0];sec.left_margin=Inches(.92);sec.right_margin=Inches(.92);sec.top_margin=Inches(.78);sec.bottom_margin=Inches(.78)
sec.header_distance=Inches(.35);sec.footer_distance=Inches(.35)
sty=doc.styles['Normal'];sty.font.name='Arial';sty.font.size=Pt(11);sty.paragraph_format.space_after=Pt(5);sty.paragraph_format.line_spacing=2
for name,size in (('Title',23),('Heading 1',16),('Heading 2',12)):
    st=doc.styles[name];st.font.name='Arial';st.font.size=Pt(size);st.font.color.rgb=RGBColor(0,0,0);st.font.bold=True
    st.paragraph_format.space_before=Pt(7);st.paragraph_format.space_after=Pt(4)
    props=st.element.get_or_add_pPr()
    for el in list(props):
        if el.tag==qn('w:pBdr'):props.remove(el)
for name in ('Caption','Reference','Equation'):
    st=doc.styles[name] if name in doc.styles else doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
    st.font.name='Arial';st.font.size=Pt(10 if name!='Equation' else 11);st.font.color.rgb=RGBColor(0,0,0)
    st.font.italic=False;st.paragraph_format.space_after=Pt(5);st.paragraph_format.keep_together=True
p=sec.header.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.RIGHT;p.add_run('Distal outflow resistance').font.size=Pt(8)
p=sec.footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
p.add_run('Page ').font.size=Pt(8)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');p._p.append(field)
med=statistics.median
C=r['crossings'];S=r['sweep'];A=r['arc']['baffles_off'];K=r['clinical'];B=K['summary'];G=r['visco_grid']['levels'];D=r['solver_diagnostics']
stage=list(r['staging'].values());rr={z['id']:z for z in K['rows']};max_grid=max(y['max_grid_benefit'] for y in G);grid_count=sum(v>=1.5 for y in G for v in y['benefit_grid_mmHg'].values())
paired=[med([a-b for a,b in zip(z['alone']['a180'],z['alone']['added'])]) for z in S]
individual=max(a-b for z in S for a,b in zip(z['alone']['a180'],z['alone']['added']))
def ct(k):return C[k]['median_curve']
line_num=OxmlElement('w:lnNumType')
line_num.set(qn('w:countBy'),'1')
line_num.set(qn('w:restart'),'continuous')
sec._sectPr.insert_element_before(line_num,'w:pgNumType','w:cols','w:docGrid')
reforder=[]
newrefs={'registry':'Ivantis. Hydrus versus iStent in patients undergoing cataract surgery. ClinicalTrials.gov. NCT02024464. https://clinicaltrials.gov/study/NCT02024464?tab=results',
'zhang':'Zhang W, Wang Y, Chen X, et al. Comparative effectiveness and safety of GATT with or without ABiC in patients with open-angle glaucoma. Front Med (Lausanne). 2025;12:1581608. doi:10.3389/fmed.2025.1581608.',
'sato5':'Sato T, Kawaji T. Outcomes of a randomised trial comparing 360° and 180° Schlemm’s canal incisions in suture trabeculotomy ab interno for primary open-angle glaucoma and exfoliation glaucoma: a 5-year analysis. Jpn J Ophthalmol. 2025;69(6):947–954. doi:10.1007/s10384-025-01236-w.',
'gunay':'Gunay M, Turk A, Bozat IB, Mor B, Kose B, Uzlu D. Comparative analysis of efficacy and safety between partial and complete gonioscopy-assisted transluminal trabeculotomy for open-angle glaucoma. Acta Ophthalmol. 2026;104(3):e251–e259. doi:10.1111/aos.70017.'}
def cite(*ids):
    for i in ids:
        if i not in reforder:reforder.append(i)
    return '['+', '.join(str(reforder.index(i)+1) for i in ids)+']'
def cite_text(numbers):
    # Three or more consecutive reference numbers are written as a range.
    parts=[];i=0
    while i<len(numbers):
        j=i
        while j+1<len(numbers) and numbers[j+1]==numbers[j]+1:j+=1
        parts.append(f'{numbers[i]}–{numbers[j]}' if j-i>=2 else ','.join(map(str,numbers[i:j+1])))
        i=j+1
    return ','.join(parts)
def p(t,style=None):
    pg=doc.add_paragraph(style=style)
    for fragment in re.split(r'(\s*\[(?:\d+, )*\d+\])',t):
        if not fragment:continue
        if re.fullmatch(r'\s*\[(?:\d+, )*\d+\]',fragment):
            numbers=sorted(set(int(v) for v in re.findall(r'\d+',fragment)))
            pg.add_run(cite_text(numbers)).font.superscript=True
        else:pg.add_run(fragment)
    return pg
def hd(t,n=1):return doc.add_heading(t,n)
def eq(j):
    if j==7:
        pg=doc.add_paragraph(style='Equation')
        pg.alignment=WD_ALIGN_PARAGRAPH.CENTER
        pg.add_run('S = (R − R₂₀₀) / R,     R = 1 / C     (7)')
        return
    if j in (1,3):
        pg=doc.add_paragraph(style='Equation')
        pg.alignment=WD_ALIGN_PARAGRAPH.CENTER
        pg.add_run('K' if j==1 else 'h(θ) = min{45 μm, max{h')
        pg.add_run('SC' if j==1 else 'floor').font.subscript=True
        if j==1:
            pg.add_run('(h) = (π w³ h³) / [64 μ (w² + h²)]     (1)')
        else:
            pg.add_run(', h₀(θ) [1 − (IOP − P')
            pg.add_run('SC').font.subscript=True
            pg.add_run('(θ)) / E')
            pg.add_run('SC').font.subscript=True
            pg.add_run(']}}     (3)')
        return
    orig=parse_xml(src['equations'][str(j)])
    pg=doc.add_paragraph(style='Equation')
    pg.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for run in orig.findall(qn('w:r')):
        text=''.join(node.text or '' for node in run.iter(qn('w:t')))
        rr=pg.add_run(text);vertical=run.find('.//'+qn('w:vertAlign'))
        if vertical is not None:
            if vertical.get(qn('w:val'))=='subscript':rr.font.subscript=True
            if vertical.get(qn('w:val'))=='superscript':rr.font.superscript=True
def tbl(headers,rows):
    t=doc.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1';t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for j,x in enumerate(headers):t.rows[0].cells[j].text=x
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
    for row in rows:
        cells=t.add_row().cells
        for j,v in enumerate(row):cells[j].text=str(v)
    for row in t.rows:
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for cell in row.cells:
            for q in cell.paragraphs:
                q.paragraph_format.space_after=Pt(2);q.paragraph_format.space_before=Pt(2)
                for rr in q.runs:rr.font.size=Pt(9.5)
def fig(i,caption):
    pg=doc.add_paragraph();pg.alignment=WD_ALIGN_PARAGRAPH.CENTER;pg.paragraph_format.keep_with_next=True
    pg.add_run().add_picture(str(ROOT/'figures'/f'figure{i}.png'),width=Inches(5.7))
    p('Figure '+str(i)+'. '+caption,'Caption')
def page():doc.add_page_break()
doc.add_paragraph(title,'Title')
for key in ('authors','affiliation','correspondence'):p(src[key])
p(src['funding'])
p(src['disclosures'])
count_line=p('')
p('Four figures, one main table and five supplementary tables.')
page()
hd('Abstract')
abstract=[
('Purpose','To determine how distal outflow conductance modifies the pressure response to trabecular ablation, adjunctive canal dilation, and sequential treatment in a two-ring model.'),
('Methods','A compliant Schlemm canal ring drained through 30 collectors into a venous ring. We fitted two conductance scalars to healthy reference targets, solved the steady-state flow balances, and compared procedures on common collector maps. Comparators included donor-eye perfusion data and published clinical arm means.'),
('Results',f'At targets of 15 and 18 mmHg, the median curve for 180° ablation crossed at distal resistance index values of {ct("a180_15"):.1f}% and {ct("a180_18"):.1f}%. Corresponding crossings for 360° ablation plus 360° dilation were {ct("maximal_15"):.1f}% and {ct("maximal_18"):.1f}%. The largest median paired benefit of adding dilation to 180° ablation was {max(paired):.2f} mmHg at default settings and {max_grid:.2f} mmHg in the parameter grid. At the lowest distal load, staged treatment stopped after 180° in all five maps, with median pressure {stage[0]["staged_minus_maximal_median"]:.2f} mmHg above immediate maximal treatment. Across {B["n"]} clinical observations, root mean square error was {B["rmse"]:.2f} mmHg and mean predicted minus observed pressure was {B["bias"]:.2f} mmHg.'),
('Conclusions','Wider openings gave diminishing pressure returns in the reference geometry. Target crossings and gains from dilation depended on distal conductance and treatment assumptions. The model supports ordering of choices within a simulated eye, not patient-level prediction.'),
('Translational Relevance','The model identifies comparisons of ablation extent and adjunctive dilation that could be tested in patients grouped by an independently measured marker of distal outflow.')]
for label,tx in abstract:
    q=doc.add_paragraph();q.add_run(label+'. ').bold=True;q.add_run(tx)
p('Keywords: trabecular meshwork, Schlemm canal, outflow resistance, trabeculotomy, canaloplasty')
page()
body_start=len(doc.paragraphs)
hd('Introduction')
p('How much trabecular meshwork should be opened, and what pressure benefit can dilation of Schlemm canal add after that opening? In enucleated human eyes, Rosenquist and colleagues showed that limited trabeculotomy removed much of the resistance removable by a full incision. A network model by Farrar, Yan, and Johnson provided a mechanism for diminishing returns and for an advantage from distributing openings around the canal. '+cite(1,7))
p('A randomized comparison of full and half-circumference trabeculotomy and clinical comparisons of OMNI procedures motivate a narrower question. Can a distal bottleneck cause an otherwise effective opening to miss a specified pressure target? We compared ablation and canal dilation on the same simulated collector maps. We compared the final pressures after staged and immediate circumferential treatment. '+cite(13,2,3))
p('The practical question arises after the first half of the angle has been opened. The remainder can be incised, the canal can be dilated, or the surgeon can stop. All three choices leave aqueous to drain through the same downstream vessels. A second observation prompted the sector experiment. Under irrigation, a wave of clearing can appear in episcleral vessels over the treated angle. We asked what local collector flow could tell us about the site of resistance underlying that sign.')
hd('Methods');hd('Hydraulic network',2)
p('We represented Schlemm canal and the intrascleral venous plexus as two periodic rings of 180 nodes over a 38-mm circumference. The anterior chamber supplied the canal through a distributed trabecular conductance divided among the nodes. Canal axial conductivity K and segment conductance g followed elliptical Poiseuille flow.')
eq(1);eq(2)
p('Here w is canal width (250 µm), μ is viscosity (0.718 mPa·s), h is height, and Δx is cell length. K has units of m⁴/(Pa·s) and g has units of m³/(Pa·s). Canal height decreased with the chamber-to-canal pressure difference. '+cite(8))
eq(3)
p('The reference height was 14 µm, the lower bound 1 µm and the effective stiffness 28 mmHg. We applied a 45-µm upper bound and a 28-µm lower bound in the scaffolded sector. Each eye had 30 collectors drawn without replacement, favoring the nasal and inferior sectors. Collector diameters followed a lognormal distribution with median 30 µm and log standard deviation 0.35. Untreated trabecular conductance varied in 15° blocks except in the healthy calibration eye and ex vivo checks. For a circular lumen of diameter d and length L, conductance was')
eq(4)
p('Collector paths were 150 µm long. The plexus had 25-µm axial vessels, with 20 equivalent 50-µm veins of 8-mm length distributed around its circumference. These are nominal morphometric inputs and assumptions. Aqueous inflow Q was 2.4 µL/min, uveoscleral flow U was 0.4 µL/min, and baseline episcleral venous pressure (EVP) was 9 mmHg. Whole-eye facility and pressure obeyed')
eq(5);eq(6)
p('We solved the two nodal flux balances and, for imposed flow, chamber pressure in a single Newton system with the clipped height relation. Each accepted state required a maximum local imbalance and imposed-flow error ≤2 × 10⁻¹⁰ µL/min and disagreement across the inlet, collectors, and venous outlet ≤4 × 10⁻⁸ µL/min. For perfusion checks the chamber pressure was prescribed and EVP was zero. A uniform zero pressure gradient defines no facility ratio.')
hd('Reference calibration and distal resistance index',2)
p('We fitted one trabecular and one distal conductance scalar to facility 0.28 µL/min/mmHg and distal index 0.38 in one unpatchy healthy reference eye at 15 mmHg. We computed the index at a fixed reference pressure by increasing collector, plexus and aqueous-vein conductances 200-fold, allowing canal height and the distribution of flow to change.')
eq(7)
p('R is resistance before this perturbation and R₂₀₀ is the residual resistance after it. The resulting fractional decrease is an index of a specified perturbation. A pressure-drop fraction measured in a patient would be a different quantity. To generate the principal sweep, we first fitted trabecular conductance to an untreated IOP of 24 mmHg on each patchy reference map, then imposed six levels of distal conductance (1.00, 0.60, 0.45, 0.32, 0.22 and 0.15 times reference). In a separate analysis we imposed each distal level first and refitted to the same actual untreated pressure of 24 mmHg. We recorded an infeasible fit if the required flow lay outside the trabecular multiplier bracket 0.02–3.')
hd('Interventions and paired outcomes',2)
p('Ablation increased the treated fraction of the local trabecular conductance 50-fold. A boundary cell received its exact fractional angular coverage. Dilation multiplied reference canal height by 1.55 and collector conductance by 1.28 in the treated sector. These factors describe a stipulated postoperative state. For the scaffold benchmark, a single effective cylindrical inlet (80-µm diameter, 360-µm length) fed the supported 90° segment. The ×1.21 trabecular multiplier for phacoemulsification approximates the ratio of published whole-eye tonographic facilities (0.17/0.14). Mapping that ratio specifically to trabecular conductance is an assumption. '+cite(10))
p('At each distal level we compared four principal procedures on five matched maps: 180° and 360° ablation, each with and without 360° dilation. We linearly interpolated the location of the 15- and 18-mmHg crossings between successive median pressures and median indices. We also calculated a crossing within each map. For dilation, the primary incremental effect was the median of the within-map pressure differences. A 1.5-mmHg cutoff was a chosen sensitivity threshold. We varied canal-height and collector multipliers in 96 combinations (six height factors, four collector factors, four loads) using three matched maps per combination. Shorter, sustained dilation segments of 7 or 15 mm were investigated separately. '+cite(20))
p('To test the effect of incomplete circumferential communication, we represented septal baffles by reducing axial canal conductance to 12% of reference at one interface every 30°. We compared contiguous 90°, 180°, 270° and 360° arcs and distributed openings with and without these barriers on five maps, holding each map and its baseline trabecular conductance fixed. We refined the angular mesh from 180 to 720 cells while holding collector positions, conductances and trabecular blocks fixed. For staged treatment, five further maps underwent 180° ablation, then 360° dilation if simulated postoperative IOP exceeded 15 mmHg, then completion of ablation if IOP still exceeded 15. We compared this final pressure with immediate 360° ablation plus 360° dilation. Ablated trabecular degrees and dilated canal degrees refer to different structures.')
hd('Perfusion checks and clinical benchmark',2)
p('Rosenquist resistance capture compared limited trabeculotomy with the effect of a full opening in six simulated donor maps at 7 and 25 mmHg. We also quantified the fraction of initial resistance removed by a full opening, (R₀ − R₃₆₀)/R₀. For the scaffold, we compared facility gain on six maps at a model perfusion pressure of 25 mmHg with the reported laboratory gain. '+cite(1,9))
eq(8)
p('Of 33 previously assembled trial-arm and visit records, two historical phaco controls were reported separately, 16 focal-stent records were outside scope, and one putative 180° trabeculotomy record lacked a traceable cohort. We excluded that record before computing the revised summaries. The resulting 14 comparison records came from seven study families (Supplementary Table S1). We used the original trial publications and the posted head-to-head registry results. The phaco-alone arms of HORIZON and the iStent inject pivotal trial were reported separately as historical controls; the HORIZON Hydrus arm is a comparison record. '+cite(11,12)+' All 14 records were available while earlier model versions were developed, so these comparisons are not independent validation.')
p('For each record we fitted the baseline IOP on 24 maps and applied the coded procedure. The output was the median of the map pressures, compared with the published or reconstructed arm mean. The sources included HORIZON, HYDRUS II, GEMINI and its extension, ROMEO, COMPARE, VENICE and the Ivantis registry. Repeat follow-ups shared patients. HYDRUS II and GEMINI used diurnal washout measures. HORIZON and the iStent pivotal control include endpoints reconstructed from baseline and published mean change. The Ivantis 24-month absolute endpoint also imports a baseline inferred at 12 months. '+cite(11,14,15,16,17,18,19,'registry'))
p('ROMEO involved previously pseudophakic patients, 24 per subgroup. We retained a generic prostaglandin analogue on both sides as a coding approximation to differing medication burdens. COMPARE lacked a universal postoperative washout. VENICE contributed a six-month medicated outcome after discrete STREAMLINE applications, represented approximately as full-circle dilation with zero ablation. We examined its exclusion separately. We summarized unweighted arm-timepoint errors using root mean square error (RMSE) and mean predicted minus observed pressure. Supplementary Table S2 gives each published responder criterion and the fraction of simulated maps meeting it. Drug rescue, washout eligibility and participant variability were not simulated.')
hd('Sectoral flow',2)
p('On each of five paired maps we changed one nasal quadrant. The four states were control, trabecular conductance ×0.15, collector conductance ×0.12, and vein conductance ×0.30 with local EVP raised by 4 mmHg. We measured the forward collector-flow ratio at chamber pressure 24 mmHg and the ratio of summed negative collector flux under provocation (chamber pressure 10 mmHg, background EVP 15 mmHg). '+cite(4,5,6))
eq(9);eq(10)
p('The denominator in each ratio is the same sector on its paired control map. Both are hydraulic observables. Tissue color, blood and image grading were outside the equations. For the unperturbed 24-mmHg state, we calculated hydraulic work per unit time for each distal segment by summing edge flow times its pressure drop. We normalized collector, plexus and vein losses to their combined total. Within the nasal quadrant we also calculated the collector-conductance-weighted pressure gradient in the control and stenosed states. We repeated sector perturbations with reduced canal coupling. All analyses used simulations and published aggregate data.')
hd('Results');hd('Pressure targets and the effect of a wider opening',2)
p(f'The healthy reference reached facility {r["calibration"]["facility"]:.3f} and index {r["calibration"]["index"]:.3f}, with trabecular and distal scalars {r["calibration"]["kt"]:.5f} and {r["calibration"]["kd"]:.5f}. Over {D["solves"]:,} network solves the largest local flow imbalance was {D["worst_node"]:.2e} µL/min and the largest interface discrepancy was {D["worst_interface"]:.2e} µL/min. As distal conductance fell, untreated median IOP rose from {med(S[0]["untreated"]):.1f} to {med(S[-1]["untreated"]):.1f} mmHg. Figure 1 shows the four treated median curves. Supplementary Table S3 gives their six plotted points.')
p('Table 1 gives interpolated crossings. Differences between eyes with the same reference IOP were substantial relative to the spacing between some procedure crossings. In the matched-baseline analysis at distal scale 0.45, the median for maximal treatment reached 15 mmHg and the median for 180° alone exceeded it. At 0.32 both missed. At 1.00 both reached the target. At scale 0.15 none of the five maps could fit the reference pressure within the specified bracket.')
p('Table 1. Interpolated distal index at each target','Caption').paragraph_format.keep_with_next=True
tbl(['Ablation / dilation','Target (mmHg)','Median curve (%)','Individual map range (%)'],[(label,t,f'{ct(k+"_"+str(t)):.2f}',f'{min(C[k+"_"+str(t)]["paired_map_crossings"]):.2f}–{max(C[k+"_"+str(t)]["paired_map_crossings"]):.2f}') for k,label in [('a180','180° / none'),('maximal','360° / 360°')] for t in (15,18)])
p(f'At default settings the median paired IOP gain from adding dilation to 180° ablation ranged from {min(paired):.2f} to {max(paired):.2f} mmHg across distal loads. The largest individual-map gain was {individual:.2f} mmHg. The 1.5-mmHg threshold was exceeded in {grid_count} of 96 sensitivity cells. The peak three-map median was {max_grid:.2f} mmHg at height ×5, collectors ×2 and distal scale 0.15. Holding the same five maps across healthy calibration targets of 0.25 and 0.50 moved the 180°/15-mmHg crossing from {r["calibration_sensitivity"]["0.25"]["a180_15"]["median_curve"]:.2f}% to {r["calibration_sensitivity"]["0.5"]["a180_15"]["median_curve"]:.2f}%.')
ident=r['same_targets']
p('We also varied the canal compliance modulus while refitting both conductance scalars to the same healthy targets. At distal scale 0.45 we refitted each synthetic eye to an untreated IOP of 24 mmHg. For moduli of 18, 28 and 40 mmHg, maximal-treatment median IOP was '+', '.join(f"{med([v['maximal'] for v in case['cases']]):.2f}" for case in ident)+' mmHg, respectively (Supplementary Table S4). These perturbations illustrate identifiability near a target. They do not estimate a population distribution of moduli.')
p('Supplementary Table S5 gives the largest dilation benefit at each distal level and the number of parameter combinations reaching 1.5 mmHg.')
hd('Arc geometry and staged treatment',2)
p(f'At the least stenotic setting, median pressures after contiguous 90°, 180°, 270° and 360° ablation were {A["contig_90"]:.2f}, {A["contig_180"]:.2f}, {A["contig_270"]:.2f} and {A["contig_360"]:.2f} mmHg (Fig. 2). Across matched maps, the median advantage of three separate 60° openings over contiguous 180° was {r["mesh"]["180"]["split_gain"]:.2f} mmHg at 180 cells and {r["mesh"]["720"]["split_gain"]:.2f} at 720. The median paired gain for the last 90° was {r["mesh"]["180"]["last90"]:.2f} and {r["mesh"]["720"]["last90"]:.2f} mmHg, respectively.')
p(f'The 180-cell paired estimate uses the five within-map differences. Subtracting the two plotted medians ({A["contig_270"]:.2f} and {A["contig_360"]:.2f} mmHg) gives {A["contig_270"]-A["contig_360"]:.2f} mmHg. With septal baffles, median IOP fell from {r["arc"]["baffles_on"]["contig_90"]:.2f} at 90° to {r["arc"]["baffles_on"]["contig_360"]:.2f} mmHg at 360°. The last 90° still gave the smallest change between successive plotted medians.')
p(f'At distal scale 1.00, all five staged eyes stopped after the first 180°, sparing 180° of trabecular ablation and avoiding 360° of canal dilation. The paired median pressure cost was {stage[0]["staged_minus_maximal_median"]:.2f} mmHg. At scales 0.45 and 0.22 all five progressed to the maximal procedure. Their final median pressures were {stage[1]["maximal_iop_median"]:.2f} and {stage[2]["maximal_iop_median"]:.2f} mmHg. Equality of final pressure when both strategies deliver the same operation follows from the steady-state design.')
hd('Sectoral perturbations and perfusion checks',2)
sector=list(r['sector'].values())
p(f'Forward/reverse flow ratios were {sector[0]["clearing_vs_control"]:.2f}/{sector[0]["reflux_vs_control"]:.2f} for high trabecular resistance, {sector[2]["clearing_vs_control"]:.2f}/{sector[2]["reflux_vs_control"]:.2f} for collector stenosis and {sector[3]["clearing_vs_control"]:.2f}/{sector[3]["reflux_vs_control"]:.2f} for the raised venous-pressure lesion. Control was 1.00 for both (Fig. 3). High trabecular resistance suppressed both ratios more than collector stenosis in these runs. The forward-flow ratio did not specifically identify collector obstruction.')
partition=r['sector_partition']
def middle(key):return med(row[key] for row in partition)
p(f'Across five control maps at 24 mmHg, summed collector conductance was a median {middle("whole_eye_cc_to_vein_conductance"):.1f} times summed aqueous-vein conductance. The aqueous veins accounted for {middle("vein_pct_distal_work"):.1f}% of distal hydraulic dissipation (range {min(z["vein_pct_distal_work"] for z in partition):.1f}–{max(z["vein_pct_distal_work"] for z in partition):.1f}%; Supplementary Material). When nasal collector conductance fell to 12%, the weighted pressure gradient across those collectors rose {middle("nasal_weighted_gradient_ratio"):.2f}-fold in forward flow and {middle("nasal_weighted_reverse_gradient_ratio"):.2f}-fold for the reverse component under provocation. These larger gradients offset much of the imposed conductance loss.')
bench=r['bench'];cap=bench['capture']
p(f'At 7 and 25 mmHg, simulated 30° resistance captures were {cap["7"]["30"]:.1f}% and {cap["25"]["30"]:.1f}% versus 60% and 41% observed. The corresponding 120° captures were {cap["7"]["120"]:.1f}% and {cap["25"]["120"]:.1f}%. Full ablation removed {bench["absolute_removed"]["7"]:.1f}% and {bench["absolute_removed"]["25"]:.1f}% of intact resistance compared with 49% and 71% observed. The model reproduced saturation but attenuated its pressure dependence. Model scaffold facility gain was {bench["device_facility_gain"]["hydrus"]:.1f}% compared with a reported 79.3% laboratory gain. '+cite(1,9))
hd('Comparison with published arm means',2)
p(f'The 14 observations gave RMSE {B["rmse"]:.2f} mmHg and bias {B["bias"]:.2f} mmHg (Fig. 4). Mean errors were {K["by_class"]["scaffold"]["bias"]:.2f} for scaffold, {K["by_class"]["canaloplasty combo"]["bias"]:.2f} for canal interventions and +{K["by_class"]["phaco alone"]["bias"]:.2f} mmHg for phaco alone. Omitting VENICE gave RMSE {K["without_streamline"]["rmse"]:.2f} and bias {K["without_streamline"]["bias"]:.2f} mmHg (13 records). The historical controls do not enter these statistics.')
p(f'In the randomized HYDRUS II comparison, modeled postoperative pressure favored combined scaffold and phaco over phaco alone by {rr["N2"]["predicted"]-rr["N1"]["predicted"]:.2f} mmHg at both visits. The observed washed-out differences were 0.8 and 2.3 mmHg at 12 and 24 months. These means were available in 46/44 and 44/34 eyes respectively; responder estimates used randomized denominators. All 24 maps met the criterion in each of eight surgical responder observations, and none met it in the two phaco controls. This included GEMINI extension responder fractions of 77% and 78% at 24 and 36 months. Mean absolute disagreement across the ten coded responder observations was {statistics.mean(abs(a["simulated"]-a["observed"]) for a in K["responders"]):.1f} percentage points. '+cite(14,16))
hd('Discussion')
p('Increasing distal resistance made both operating strategies less likely to reach the target in the modeled eyes. The new contribution is a conditional comparison of feasible pressures, adjunctive dilation and a sequential policy on common maps. A large aggregate pressure error could cancel when comparing procedures within an eye. HYDRUS II shows the converse risk: errors specific to a procedure can preserve the direction of a randomized difference while greatly overstating its magnitude. The clinical benchmark contains no traceable standalone ablation arm after source adjudication.')
p('The diminishing pressure return from a wider incision agrees with earlier perfusion and network studies. In the randomized trial by Sato and Kawaji, 12-month mean IOP was 13.8, 13.9 and 13.3 mmHg after 360°, upper 180° and lower 180° suture trabeculotomy, respectively. Eighty-six of 99 analyzed eyes had concomitant phacoemulsification. A five-year report found no significant difference in success among groups, with follow-up completed in 56 eyes. A retrospective four-extent GATT comparison likewise found no significant differences in final pressure or success. These comparisons do not establish equivalence or a universal 270° stopping point. Superior-versus-inferior treatment and comparisons involving different devices address separate questions. '+cite(1,7,13,'sato5','gunay',2,3,22))
p('A direct comparison of adjunctive dilation is available for intended circumferential gonioscopy-assisted transluminal trabeculotomy (GATT). Zhang et al. retrospectively compared GATT alone with GATT plus ab interno canaloplasty. Mean pressures were 14.8 and 16.6 mmHg at 12 months and 15.3 and 15.5 at 24 months. Patient selection, medication use and different starting pressures limit causal interpretation. This comparison gives no evidence of a durable average pressure advantage from adding dilation there. It cannot identify the effect after a 180° opening at a given distal index. '+cite('zhang'))
p('The model treats a split opening as a geometric change and measures reduction in treated arc. It does not simulate hyphema, healing or the burden and timing of a second intervention. A staged decision requires either a validated intraoperative surrogate for subsequent steady pressure or a later visit to assess the first procedure. The sector experiment supplies neither. An episcleral vessel that clears during irrigation gives the surgeon evidence that fluid has reached that vessel. Failure to see a wave leaves two questions open. How much fluid entered the canal locally? How much reached the observed vein from adjacent sectors? Our forward and reverse flow experiments leave both possibilities relevant. The balance depends on the assumed sizes of the collectors, the plexus and the receiving veins. A simulated collector-flow ratio relative to an unavailable matched control cannot assign the site of obstruction from redness or reflux in an individual eye. '+cite(4,5,6,24))
hd('Clinical pearls',2)
# Every figure in this section is read from output/results.json. The assertions guard the wording that is not a number.
surgical=[z for z in K['rows'] if z['role']=='benchmark' and z['class']!='phaco alone']
below=sum(z['predicted']<z['observed'] for z in surgical)
second=[med(z['alone']['a180'])-med(z['alone']['a360']) for z in S]
highest_loads=sorted(G,key=lambda y:y['distal_stenosis_factor'])[:2]
assert .5<min(second) and max(second)<1.5 and .5<stage[0]['staged_minus_maximal_median']<1.5
assert sum(len(y['benefit_grid_mmHg']) for y in G)==96
assert grid_count==sum(v>=1.5 for y in highest_loads for v in y['benefit_grid_mmHg'].values())
assert stage[0]['fraction_eyes_stopping_at_stage1']==1
assert all(z['fraction_eyes_stopping_at_stage1']==0 and abs(z['staged_minus_maximal_max'])<1e-9 for z in stage[1:])
assert ct('a180_15')<ct('maximal_15') and ct('a180_18')<ct('maximal_18')
def pearl(lead,body):
    q=doc.add_paragraph();q.add_run(lead+' ').bold=True;q.add_run(body)
p(f'The statements below restate the converged results in operative terms. Each is a model result in the reference geometry and holds under the stated assumptions. None has been tested in patients. Modeled pressures were lower than observed in {below} of {len(surgical)} coded surgical comparisons (Supplementary Table S1).')
pearl('1. The second half of the angle added about 1 mmHg.',f'After a 180° opening, completing the circumference lowered the plotted median pressure by {min(second):.2f} to {max(second):.2f} mmHg across the six distal loads (Supplementary Table S3). In the arc analysis the last 90° added a median {r["mesh"]["180"]["last90"]:.2f} mmHg. These results show diminishing returns and do not define a universal stopping arc.')
pearl('2. Adjunctive dilation was a small lever under default assumptions.',f'Adding 360° dilation to 180° ablation lowered pressure by a median {min(paired):.2f} to {max(paired):.2f} mmHg. The gain reached at least 1.5 mmHg in {grid_count} of 96 parameter combinations, all at the two highest distal loads, with a maximum of {max_grid:.2f} mmHg (Supplementary Table S5). The model does not support a blanket rule against dilation. Its benefit depends on how much dilation changes canal height and collector conductance.')
pearl('3. A 180° first stage cost about 1 mmHg where it sufficed.',f'At the lowest distal load all five staged eyes stopped after 180°, at a median {stage[0]["staged_minus_maximal_median"]:.2f} mmHg above immediate maximal treatment, sparing 180° of ablation and 360° of dilation. At distal scales 0.45 and 0.22 staging ended with the same operation and the same pressure. The model does not price a second procedure, and staging needs a way to judge the first stage.')
pearl('4. Distal load set what angle surgery could reach.',f'On the median curves, 180° ablation crossed 15 and 18 mmHg at distal index values of {ct("a180_15"):.1f}% and {ct("a180_18"):.1f}%, and maximal treatment crossed at {ct("maximal_15"):.1f}% and {ct("maximal_18"):.1f}% (Table 1). Only between the two crossings for a given target did extending treatment change whether the median curve met it. The index has no clinical measurement, so these values describe a regime and cannot be read before surgery.')
pearl('Hypothesis: a sector that fails to clear is not specific for collector obstruction.',f'In an untreated eye, a quadrant with reduced trabecular conductance carried {sector[0]["clearing_vs_control"]:.2f} of control forward collector flow, compared with {sector[2]["clearing_vs_control"]:.2f} for collector stenosis (Fig. 3). Poor clearing before the meshwork is opened may therefore reflect reduced inflow. The sector experiment did not include an ablated sector, so it does not address the fluid wave seen over a treated angle. The model computes flow and does not simulate vessel appearance.')
hd('Limitations and prospective test',2)
p('The model shares anatomy priors, pharmacology, assumed surgical gains and venous boundaries across synthetic eyes. No patient has a measured value of the counterfactual distal index. A single baseline IOP can be reproduced by different combinations of proximal and distal resistance that imply different treatment comparisons. The quoted crossings interpolate six median scenarios. Their across-map ranges describe the sampled anatomy and do not provide patient prediction intervals. The model is steady-state and cannot estimate durability, healing, or the operative costs of staging. Implant-held dilation and focal bypass have different mechanisms from the ablation and dilation operators studied here. The partition of modeled distal resistance between collector channels, intrascleral plexus and aqueous veins rests on nominal morphometry rather than in vivo measurements, so both collector-stenosis ratios and ostial dilation gains depend on that partition.')
p('A clinical test would compare prespecified ablation extents with and without adjunctive dilation, record washed-out pressure at a common follow-up, and measure an independent preoperative or intraoperative marker of distal function before treatment assignment. The primary test would be the interaction of treatment with that marker. Measuring only postoperative arm means would leave the proposed ordering by distal function untested.')
body_end=len(doc.paragraphs)
hd('Data and code availability')
p('The accompanying analysis archive contains the code used here, the source ledger of 33 clinical records, the map-level pressure results, the four figures and an offline scenario explorer. The README gives the reproduction command and identifies the public v7 parent at github.com/PragmaticSurgeon/outflow-model, commit f2ffc639512020e2d1d35b7a2ba60d14d579f47d.')
hd('Author contributions')
p(src['contributions'].split(' Both authors approved')[0].strip())
hd('Acknowledgments')
p('Use of artificial intelligence. OpenAI Codex (OpenAI, GPT-6 family, December 2, 2026) assisted with the model audit, trial-arm data extractions, implementation and testing, figure generation, scenario explorer updates, and the drafting and editing of this manuscript. Claude (Anthropic, Opus 5.5 and Fable 5.2, December 4, 2026) assisted with a pre-submission review and minor text edits. Earlier work used generative AI to check references and proofread Python code. The authors independently reviewed and verified all equations, code, data, analyses, and manuscript content and take full responsibility for the work.')
page();hd('References')
for j,key in enumerate(reforder,1):p(str(j)+'. '+(src['references'][str(key)] if isinstance(key,int) else newrefs[key]),'Reference')
page();hd('Figures')
fig(1,'Postoperative IOP across six distal conductance levels. Points are medians of five common maps after trabecular conductance was fitted at the reference distal level. Dotted lines mark the 15- and 18-mmHg targets. Solid and dashed curves show ablation alone and ablation plus 360° dilation, respectively.')
fig(2,'Panel A compares the reference canal with septal baffles modeled as a reduction to 12% of axial conductance every 30°. The diamond represents three separate 60° openings in the reference canal. Panel B compares final median pressures for the staged policy and immediate maximal treatment on a different set of five matched maps. Symbols are offset horizontally for visibility.')
page()
fig(3,'Forward flow at 24 mmHg and reverse flow during provocation at 10 mmHg chamber pressure and 15 mmHg background EVP. Bars are median paired sector-to-control ratios across five maps. The horizontal line represents the paired control. These quantities are hydraulic proxies.')
fig(4,'Published or reconstructed mean postoperative IOP against median model IOP in 14 benchmark observations and two historical controls. The dashed line indicates identity. Several observations are repeat visits in the same cohort. The 24 synthetic maps per observation describe modeled anatomy.')
doc.core_properties.author='Kyrillos Gendy and Ken Y. Lin';doc.core_properties.title=title;doc.core_properties.subject='Trabecular ablation and canaloplasty in a two-ring outflow model'
# Count main prose and headings, excluding equations, citations, the table and its caption.
def count_words(tx):return len(re.findall(r"\b[\w]+(?:[-.’'][\w]+)*\b",tx))
main_count=sum(count_words(''.join(run.text for run in q.runs if not run.font.superscript))
               for q in doc.paragraphs[body_start:body_end] if q.style.name not in ('Caption','Equation'))
abstract_words=sum(count_words(tx) for _,tx in abstract)
count_line.add_run(f'Main text word count {main_count:,} (Introduction through Discussion, excluding equations, table and citations). Structured abstract {abstract_words} words excluding headings.')
doc.save(ROOT/'manuscript_v21.docx')
abstract_count=sum(len(t.split()) for _,t in abstract)
assert abstract_count+6<250 and len(title)<150
print('Manuscript saved; abstract words excluding headings:',abstract_count)

