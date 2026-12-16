"""Preview an exact set of question changes on the reader's checked dependency graph."""

PANEL = """
<div id="selection" class="line">
  <label for="pr">Choose PR</label>
  <select id="pr" aria-label="Choose a pull request"></select>
  <button id="only">Use this PR</button><button id="append">Add PR</button>
  <button id="none">Clear</button><button id="reset">Reset</button>
</div>
<div id="score" role="group" aria-label="Compare with target"></div>
<p id="explain"></p>
<details id="examples">
  <summary>Try an assessment</summary>
  <p id="caseCount"></p>
  <div id="examplesList" class="actions"></div>
</details>
<details id="method">
  <summary>How this scope works</summary>
  <p id="hint">Choose a question in the list to include or remove it. A PR selects every linked question on that PR.</p>
  <p>The goal is to block reuse of exactly the targeted results. A block leaves the new answer open.</p>
  <p>The individual job option keeps the original budget on every job behind a question outside the target.
  The estimate rule extends that protection to other jobs with the same purpose and estimate.
  Both preserve exceptions in the proposal and keep changes inside the declared worker purposes.
  Neither can undo a phase change.</p>
  <p>Inspect the changed requests in each group. Totals include existing exceptions.</p>
  <div id="estimates" class="actions"></div>
  <p>Save scope includes the original proposal, any phase fork and this scope.
  An edited target is a browser preview. Verify it with a trusted reader before relying on it.</p>
  <code id="replay" class="source"></code>
  <div id="rulePin"></div>
</details>
"""

STYLE = """
#choices,#score {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
#score {grid-template-columns:repeat(4,minmax(0,1fr))}
#choices button:disabled {color:white}
#edit [hidden] {display:none}
#choices.fixed {display:block;margin-bottom:8px}
#choices.fixed button {width:100%;display:flex;align-items:center;justify-content:space-between}
#examplesList {margin-top:6px}
#selection {justify-content:flex-start;gap:6px;margin:10px 0;font-size:13px}
#pr {color:inherit;font:inherit;padding:6px;border-radius:6px;border:1px solid #afcfc5;background:white;max-width:100%;flex:1;min-width:130px}
#score button {background:white;text-align:left;border-left:3px solid var(--tone);color:var(--tone)}
#score button:hover:enabled {border-color:var(--tone)}
#score strong {display:block;font-size:20px;line-height:1.2;letter-spacing:-.02em}
#score button:disabled {color:var(--muted)}
#edit #explain {font-weight:600}
#edit details {padding-top:0;margin:6px 0;border:0}
#edit summary,#edit #scope {font-size:13px;color:var(--teal)}
#explain.problem {color:#993811}
#method p {font-size:13px}
#estimates {margin:8px 0}
#estimates button {background:var(--tint);color:var(--tone);border:1px solid var(--tone)}
#estimates button:hover {text-decoration:underline}
#subset {color:var(--teal);margin-bottom:8px}
#plan {background:var(--teal);color:white}
#plan:hover {background:#0f4847}
#save:enabled {background:white;color:var(--teal);margin:0}
#scopeTools {background:#edf4f9;padding:10px 12px;border-radius:7px;margin:8px 0}
#scopeTools p {margin:4px 0 0}
#scopeTools button {font-size:12px}
#scopeTools .actions {margin:6px 0 0}
#scopeTools button[aria-pressed=true] {color:#113969;border-color:#9fbee6}
@media(max-width:780px){
  #score,#choices {gap:4px}
  #edit #score button,#edit #choices button {padding:5px;font-size:12px}
  #pr {flex:1 1 76%}
  #selection {gap:4px}
  #selection button {font-size:12px}
  #edit .line #scope {flex-basis:100%}
  #plan {margin-top:4px}
}
"""

SCRIPT = r"""
const scope=report.scope,source=report.kind==="source",target=new Set(scope.target);
const excluded=new Set(scope.surprises);
const labelsByPlan={original:"As proposed",scoped:"Individual jobs",rule:"Estimate rule"};
const groups=new Map(),causes=questions.map(()=>[]),prs=new Map();
const questionsAt=indices=>indices.map(i=>ids.question[i]);
const ordered=indices=>[...indices].sort((a,b)=>a-b);
const plansForScope=Object.keys(labelsByPlan).filter(key=>choices[key]);
const command=report.shared?'python3 -I -S reader.pyz paths --page review.html "$PAGE_SHA256"':
  "python3 -I -S reader.pyz paths factory.loop --evidence inputs.loop "+report.evidenceSha256+
  (report.reconstructed?" --rounds":"");
let selected=report.selected;
for(const g of scope.groups)for(const k of [...g.jobs,...g.protected])groups.set(k,g);
for(const [k,indices] of Object.entries(scope.users))for(const i of indices)causes[i].push(k);
for(const [i,q] of questions.entries()){
  const pr=project(q);
  if(!prs.has(pr))prs.set(pr,[]);
  prs.get(pr).push(i);
}
function browse(label,keys){
  trail.length=0;
  subset={label,keys};
  jump(keys[0],false);
}
function linked(parent,label,indices){
  if(indices.length)add(parent,"button",label+" →").onclick=()=>browse(label,questionsAt(indices));
}
function toggle(indices,replace=false){
  const remove=!replace&&indices.every(i=>target.has(i));
  if(replace)target.clear();
  for(const i of indices)if(remove)target.delete(i);else target.add(i);
  subset=null;
  choose(selected);
}
function offer(buttons,indices){
  if(!indices.length)return;
  add(buttons,"button","Add "+num(indices.length)+(indices.length===1?" question":" questions")).onclick=()=>toggle(indices);
}
function explainScope(id,n){
  if(n.kind!=="question"&&!groups.has(id)&&!scope.users[id])return;
  const panel=add(box,"div");panel.id="scopeTools";
  if(n.kind==="question"){
    const i=n.index,wanted=target.has(i),hit=state(id)==="blocked";
    add(panel,"strong",wanted?(hit?"Reopens as intended":"Missed target"):(hit?"Unexpected change":"Outside the target"));
    if(scope.baseline[i]==="unknown")add(panel,"p","This path already had an evidence gap before the change.");
    const buttons=add(panel,"div",null,"actions");
    if(!source){
      const edit=add(buttons,"button",wanted?"Remove question":"Include question");
      edit.setAttribute("aria-pressed",wanted);
      edit.onclick=()=>toggle([i]);
      const all=prs.get(project(n));
      if(all.length>1)add(buttons,"button",(all.every(i=>target.has(i))?"Remove":"Include")+" PR · "+num(all.length)).onclick=()=>toggle(all);
    }
    if(wanted&&!hit&&!source){
      if(!causes[i].length)add(panel,"p","The original changes do not reach this question.");
      for(const k of causes[i]){
        const g=groups.get(k);
        if(!g)continue;
        if(excluded.has(k)){
          add(panel,"p","The time proposal excludes "+g.purpose+" jobs. Changing the question target cannot override that limit.");
          add(panel,"button","Input "+k.slice(-8)+" →").onclick=()=>jump(k);
          continue;
        }
        const direct=scope.users[k].find(j=>!target.has(j));
        const competitor=g.jobs.find(v=>scope.users[v].some(j=>!target.has(j)));
        const peer=direct!=null?k:competitor??g.protected[0];
        const other=scope.users[peer]?.find(j=>!target.has(j));
        const text=direct!=null?"This job also supports a question outside the target.":
          other!=null?"Another job with "+(g.calls?.length===1?"identical budget inputs":"the same estimate")+
            " supports a question outside the target.":
          "The original proposal already protects a job at this estimate.";
        add(panel,"p",g.purpose+" · "+seconds(g.estimate)+" · "+text);
        const actions=add(panel,"div",null,"actions");
        for(const key of new Set([k,peer]))if(key)
          add(actions,"button",(k===key?"Input ":"Peer ")+key.slice(-8)+" →").onclick=()=>jump(key);
        if(other!=null)add(actions,"button",title(nodes[ids.question[other]])+" →").onclick=()=>jump(ids.question[other]);
        const group=selected==="rule";
        if(!group||!g.protected.length){
          const extras=ordered(new Set((group?g.jobs:[k]).flatMap(v=>scope.users[v]).filter(j=>!target.has(j))));
          offer(actions,extras);
        }
      }
    }
    if(!wanted&&hit&&causes[i].some(k=>nodes[k].kind==="phase")){
      add(panel,"p","The phase fork reaches this question even if every worker budget is restored.");
      const extra=choice.scope.unexpected.filter(j=>causes[j].some(k=>nodes[k].kind==="phase"));
      if(!source&&extra.length>1)offer(add(panel,"div",null,"actions"),extra);
    }
    return;
  }
  const g=groups.get(id),indices=scope.users[id]??[];
  add(panel,"strong",g?g.purpose+" · estimate "+seconds(g.estimate):"Phase fork");
  const actions=add(panel,"div",null,"actions");
  linked(actions,"Questions reached · "+num(indices.length),indices);
  if(g){
    const keys=[...g.jobs,...g.protected];
    add(actions,"button","Same estimate · "+num(keys.length)+" →").onclick=()=>browse(g.purpose+" · "+seconds(g.estimate),keys);
    const other=ordered(new Set(g.jobs.flatMap(k=>scope.users[k]).filter(i=>!target.has(i))));
    linked(actions,"Outside target at this estimate · "+num(other.length),other);
    if(g.calls?.length===1)pin(panel,keys.length>1?"Identical budget inputs":"Budget inputs",g.calls[0]);
    if(g.protected.includes(id))add(panel,"p","This job has a named exception in the original time proposal.");
  }
}
// Only choose between the reviewed original and proposed budget for each job.
// Keep phase edits fixed even if they have no acceptable time-only repair.
function selection(key){
  const restore=new Set();
  for(const g of scope.groups){
    const outside=g.jobs.filter(k=>excluded.has(k)||scope.users[k].some(i=>!target.has(i)));
    if(key==="scoped")for(const k of outside)restore.add(k);
    if(key==="rule"&&(outside.length||g.protected.length))for(const k of g.jobs)restore.add(k);
  }
  const changed=Object.fromEntries(Object.entries(choices.original.changed).filter(([k])=>!restore.has(k)));
  const reached=new Set(Object.keys(changed).flatMap(k=>scope.users[k]));
  const intended=ordered(target).filter(i=>reached.has(i)),missed=ordered(target).filter(i=>!reached.has(i));
  const unexpected=ordered(reached).filter(i=>!target.has(i));
  return {changed,scope:{intended,missed,unexpected},states:scope.baseline.map((s,i)=>reached.has(i)?"blocked":s),
    summary:{jobs:{changed:choices.original.summary.jobs.changed-restore.size},
      crossings:scope.crossings.filter(k=>!restore.has(k)).length,unexpected:scope.surprises.filter(k=>!restore.has(k)).length}};
}
function propagate(){
  blocked=new Set();unknown=new Set();shadowed=new Set();
  for(const k of scope.order){
    const n=nodes[k],dependent=n.needs.some(v=>blocked.has(v));
    if(dependent||changed(k)){
      blocked.add(k);
      if(dependent&&changed(k))shadowed.add(k);
    }else if(n.gap||n.needs.some(v=>unknown.has(v)))unknown.add(k);
  }
}
function proposal(key){
  // The two embedded receipts must keep the Python encoder's exact numbers and strings.
  if(source)return scope.proposal;
  const preview={blocked:questions.map((_,i)=>i).filter(i=>choice.states[i]==="blocked"),jobs:choice.summary.jobs.changed};
  return '{"branch":'+(report.branch?.trim()??"null")+',"evidenceSha256":"'+report.evidenceSha256+
    '","historySha256":"'+report.historySha256+'","intent":'+(report.intent?.trim()??"null")+
    ',"preview":'+JSON.stringify(preview)+',"schema":"factory-question-scope/v1","selected":"'+key+
    '","target":'+JSON.stringify(ordered(target))+'}\n';
}
function choose(key){
  if(key!==selected)subset=null;
  selected=key;
  const edited=target.size!==scope.target.length||scope.target.some(i=>!target.has(i));
  for(const b of el("choices").children){
    const k=b.value,c=edited?selection(k):choices[k],issues=c.scope.unexpected.length+c.scope.missed.length;
    b.setAttribute("aria-pressed",k===key);
    b.lastChild.textContent=num(c.summary.jobs.changed)+" job edits · "+(issues?num(issues)+" off target":"exact");
    if(k===key)choice=c;
  }
  if(edited)propagate();
  else{
    blocked=new Set(choice.blocked);unknown=new Set(choice.unknown);shadowed=new Set(choice.shadowed);
  }
  const {intended,missed,unexpected}=choice.scope,s=choice.summary;
  const reopened=choice.states.filter(v=>v==="blocked").length,available=choice.states.filter(v=>v==="available").length;
  const gaps=report.questionsTotal-reopened-available;
  const unclear=choice.states.filter((v,i)=>v==="blocked"&&scope.baseline[i]==="unknown").length;
  const p={resumed:ids.phase.filter(k=>nodes[k].last&&!blocked.has(k)&&blocked.has(nodes[k].last))};
  el("resume").hidden=!p.resumed.length;
  el("resume").onclick=()=>jump(nodes[p.resumed[0]].last);
  const score=el("score");
  score.replaceChildren();
  for(const [label,indices,color] of [["Target",ordered(target),"intended"],["Intended",intended,"preserved"],
      ["Outside scope",unexpected,"unexpected"],["Missed",missed,"unexpected"]]){
    const b=add(score,"button",null,indices.length?color:"unknown");
    add(b,"strong",num(indices.length));
    add(b,"span",label+(indices.length?" →":""));
    b.disabled=!indices.length;
    b.onclick=()=>browse(label,questionsAt(indices));
  }
  const fixed=unexpected.filter(i=>causes[i].some(k=>nodes[k].kind==="phase"));
  el("explain").textContent=(source?"Implementation check. ":edited?"Browser preview. ":"")+
    (unexpected.length||missed.length?"The blocked results differ from the target. ":"The blocked results match the target. ")+
    (fixed.length?num(fixed.length)+" outside scope depend on the changed phase. ":"")+
    (missed.length&&!source?"Select Missed to inspect the constraints. ":"");
  el("explain").className=unexpected.length||missed.length?"problem":"";
  const policy=JSON.parse(report.intent).policy;
  el("scope").textContent=policy.multiplier+"× estimate · "+seconds(policy.floor)+" floor"+(report.branch?" · Phase fork included":"");
  el("impact").textContent=num(reopened)+(reopened===1?" question":" questions")+" blocked"+(unclear?" ("+num(unclear)+" already unknown)":"")+
    " · "+num(available)+" available · "+num(gaps)+" unknown overall.";
  el("limits").textContent=num(s.jobs.changed)+" worker requests changed · "+
    num(ids.job.filter(k=>blocked.has(k)&&!changed(k)).length)+" more blocked · "+num(s.crossings)+" new crossings · "+
    num(ids.job.filter(k=>unknown.has(k)).length)+" jobs unknown. "+
    num(ids.job.filter(k=>blocked.has(k)&&nodes[k].status==="passed").length)+" original passes affected."+
    (source?" "+num(report.impact.generated)+" controls checked. Saved answers alone cannot establish execution.":"");
  el("alert").hidden=!(s.unexpected||s.violations||report.impact?.drift||report.impact?.controls.length);
  el("alert").textContent=num(s.unexpected)+" unexpected worker decisions · "+num(s.violations??0)+" limit violations"+
    (report.impact?" · "+num(report.impact.drift)+" mismatches · "+num(report.impact.controls.length)+" failed generated checks":"");
  el("none").disabled=!target.size;
  el("reset").disabled=!edited&&key===report.selected;
  el("estimates").replaceChildren();
  for(const g of scope.groups){
    const keys=[...g.jobs,...g.protected],count=keys.filter(changed).length;
    const label=g.purpose+" · "+seconds(g.estimate);
    const b=add(el("estimates"),"button",label+" · "+count+"/"+keys.length,count?"intended":"preserved");
    b.onclick=()=>browse(label,keys);
  }
  const draft=!edited&&key==="rule"&&!source&&!missed.length&&!unexpected.length&&s.jobs.changed&&!s.unexpected;
  el("rulePin").replaceChildren();
  if(draft)pin(el("rulePin"),"Draft SHA-256",scope.draftSha256);
  el("replay").textContent=command+(report.shared&&source?"":" --scope scope.json")+
    (source&&!report.shared?" --answers answers.json":"")+" --check"+
    (draft?" --draft-rule runner_time.py":"");
  download("plan","scope.json",proposal(key));
  download("save","time-"+key+".json",edited?null:choice.receipt);
  if(!pick)pick=ids.question[unexpected[0]??missed[0]??intended[0]];
"""


COMMAND = r"""
el("command").textContent=command+(report.shared?"":" --scope initial.json"+(source?" --answers answers.json":""))+
  " --expect "+report.reportSha256;
if(report.shared){
  el("boundary").textContent+=" This page contains the full private time history and dependency inputs"+
    (source?" including saved implementation answers. ":". ")+"Use the file name review.html and obtain PAGE_SHA256 independently.";
}
el("intent").textContent="Save initial scope ↓";
download("intent","initial.json",scope.proposal);
for(const [name,value] of Object.entries({"Git revision":report.revision,"Time history SHA-256":report.historySha256,
  "Inputs SHA-256":report.evidenceSha256,"Report SHA-256":report.reportSha256,
  "runner_time.py SHA-256":report.code?.choices,"timeout_policy.py SHA-256":report.code?.rules}))pin(el("pins"),name,value);
el("plan").textContent=source?"Save proposed scope ↓":"Save scope ↓";
el("subset").onclick=()=>{subset=null;show(pick);};
for(const k of plansForScope){
  const b=add(el("choices"),"button",labelsByPlan[k]);
  b.value=k;b.onclick=()=>choose(k);b.disabled=source;
  add(b,"small");
}
if(source){
  el("selection").hidden=true;
  el("examples").hidden=true;
  el("hint").hidden=true;
  el("choices").classList.add("fixed");
}else{
  function replaceTarget(key,indices){
    selected=key;pick=null;trail.length=0;search.value="";filter="total";
    if(indices.length)select.value=project(questions[indices[0]]);
    toggle(indices,true);
  }
  const select=el("pr");
  const examples=scope.cases.filter(c=>c.rule);
  el("caseCount").textContent="Of "+num(scope.cases.length)+" assessments, "+
    num(scope.cases.filter(c=>c.scoped).length)+" can reopen alone by job and "+num(examples.length)+
    " by estimate."+(examples.length?" Select an example to replace the target and try its estimate rule.":"");
  for(const c of examples){
    const label=project(questions[c.target[0]])+" · "+(c.case.split("/assessments/")[1]??"base");
    const b=add(el("examplesList"),"button",label);
    b.onclick=()=>replaceTarget("rule",c.target);
  }
  for(const label of [...prs.keys()].sort())add(select,"option",label+" · "+num(prs.get(label).length)).value=label;
  const first=scope.target[0];
  if(first!=null)select.value=project(questions[first]);
  el("only").onclick=()=>replaceTarget(selected,prs.get(select.value));
  el("append").onclick=()=>toggle(ordered(new Set([...target,...prs.get(select.value)])),true);
  el("none").onclick=()=>toggle([],true);
  el("reset").onclick=()=>replaceTarget(report.selected,scope.target);
}
"""
