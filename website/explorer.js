"use strict";
const names={a90:"90° ablation",a180:"180° ablation",split:"Three separate 60° openings",a270:"270° ablation",a360:"360° ablation",added:"180° ablation + 360° dilation",maximal:"360° ablation + 360° dilation"};
function summarise(values,target){
  const sorted=values.slice().sort((a,b)=>a-b);
  const middle=Math.floor(sorted.length/2);
  const median=sorted.length%2?sorted[middle]:(sorted[middle-1]+sorted[middle])/2;
  const count=sorted.filter(value=>value<=target).length;
  return {median,low:sorted[0],high:sorted[sorted.length-1],count,meets:median<=target};
}
function describe(row,procedure,target){
  const answers=Object.entries(row[procedure]).map(([key,v])=>({key,...summarise(v,target)}));
  const subset=answers.filter(a=>a.meets);
  return {answers,summary:subset.length?subset.map(a=>names[a.key]).join(", "):"None of the listed procedures"};
}
function start(){
  const data=window.OUTFLOW_RESULTS, el=id=>document.getElementById(id);
  el("version").textContent=data.version;
  data.rows.forEach((r,j)=>el("scenario").add(new Option(r.index.toFixed(2)+"% · scale "+r.scale,j)));
  function update(){
    const target=el("target").valueAsNumber, chosen=el("scenario").value, procedure=el("phaco").value;
    const dest=el("output");dest.replaceChildren();
    if(!Number.isFinite(target)||!el("target").validity.valid){el("summary").textContent="Enter a target between 5 and 45 mmHg (up to two decimal places).";return;}
    const rows=chosen===""?data.rows:[data.rows[Number(chosen)]];
    el("summary").textContent=chosen===""?"Unknown index. All six reference scenarios are shown.":"Selected index "+rows[0].index.toFixed(2)+"%. Read the target status alongside the map counts.";
    for(const r of rows){
      const s=document.createElement("section");s.className="results";
      const {answers,summary}=describe(r,procedure,target);
      s.innerHTML="<h2>Index "+r.index.toFixed(2)+"%</h2><p>Untreated median "+summarise(r.untreated,target).median.toFixed(2)+" mmHg · distal conductance scale "+r.scale+".</p><p>At or below the target on the median: "+summary+".</p><div class='scroll'><table><thead><tr><th>Procedure</th><th>Median IOP</th><th>Map range</th><th>Maps at target</th><th>Median at target</th></tr></thead><tbody>"+answers.map(a=>"<tr><td>"+names[a.key]+"</td><td>"+a.median.toFixed(3)+"</td><td>"+a.low.toFixed(3)+"–"+a.high.toFixed(3)+"</td><td>"+a.count+" / "+r.indices.length+"</td><td>"+(a.meets?"Yes":"No")+"</td></tr>").join("")+"</tbody></table></div>";
      dest.append(s);
    }
  }
  ["scenario","phaco","target"].forEach(id=>el(id).addEventListener("input",update));update();
}
if(typeof document!=="undefined")start();
if(typeof module!=="undefined")module.exports={summarise,describe,names};

