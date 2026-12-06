/* Optional regression check. Run with Node.js after reproduce.py. */
"use strict";
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const assert=require("node:assert/strict");
const root=path.resolve(__dirname,"..");
const context={window:{}};
vm.runInNewContext(fs.readFileSync(path.join(root,"website","scenarios.js"),"utf8"),context);
const source=JSON.parse(fs.readFileSync(path.join(root,"output","results.json"),"utf8"));
const data=JSON.parse(JSON.stringify(context.window.OUTFLOW_RESULTS));
assert.deepEqual(data.rows,source.sweep);
const logic=require("../website/explorer.js");
let checks=0;
for(const r of data.rows) for(const op of ["alone","phaco"]) for(const target of [5,15,15.02,15.03,18,45]){
  const state=logic.describe(r,op,target);
  for(const line of state.answers){
    const v=r[op][line.key];
    const n=v.reduce((s,p)=>s+Number(p<=target),0);
    assert.equal(n,line.count);
    assert.equal(line.meets,n>=3);
    const listed=state.summary.split(", ").includes(logic.names[line.key]);
    assert.equal(listed,line.meets);
    ++checks;
  }
}
const near=data.rows[2].alone.maximal;
assert.equal(logic.summarise(near,15.02).meets,false);
assert.equal(logic.summarise(near,15.03).meets,true);
console.log(checks+" procedure/target checks passed. Boundary switches correctly between 15.02 and 15.03 mmHg.");

