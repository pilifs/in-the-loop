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

_SCOPE = r"""
const scope=report.scope,source=report.kind==="source",target=new Set(scope.target);
"""

_INDEX = r"""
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
"""

_SCORE = r"""  const {intended,missed,unexpected}=choice.scope,s=choice.summary;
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
"""

_RESULTS = r"""  const policy=JSON.parse(report.intent).policy;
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
"""

SCRIPT = _SCOPE + r"""const excluded=new Set(scope.surprises);
const labelsByPlan={original:"As proposed",scoped:"Individual jobs",rule:"Estimate rule"};""" + _INDEX + r"""function toggle(indices,replace=false){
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
""" + _SCORE + r"""  const fixed=unexpected.filter(i=>causes[i].some(k=>nodes[k].kind==="phase"));
  el("explain").textContent=(source?"Implementation check. ":edited?"Browser preview. ":"")+
    (unexpected.length||missed.length?"The blocked results differ from the target. ":"The blocked results match the target. ")+
    (fixed.length?num(fixed.length)+" outside scope depend on the changed phase. ":"")+
    (missed.length&&!source?"Select Missed to inspect the constraints. ":"");
  el("explain").className=unexpected.length||missed.length?"problem":"";
""" + _RESULTS + r"""  el("none").disabled=!target.size;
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


_EVIDENCE = r"""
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
"""

COMMAND = _EVIDENCE + r"""if(source){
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


# The optimization fixes the target. Browsing a different policy or witnessed
# attempt never changes the proposal returned to the author.
MINIMUM_PANEL = """
<div id="score" role="group" aria-label="Question target"></div>
<p id="explain"></p>
<div id="protection" class="actions"></div>
<details id="guards">
  <summary></summary>
  <div id="reasons"></div>
</details>
<details id="method">
  <summary>What counts as a smaller change?</summary>
  <p>Minimize the number of changed worker requests on this history. Each rule changes all eligible jobs
  with one purpose and estimate together. Existing exceptions still apply. A phase fork stays fixed.</p>
  <p>Protect passing jobs whose steps cross an earlier threshold, have room for a full stall window or
  lack timing evidence for this change. Changing a known input to one of those passes also exposes it.
  Other passes can still need fresh results.</p>
  <p>A stall window describes time on a recorded clock. New worker outcomes remain open.</p>
  <p>Saving the scope always returns the fixed proposal, including when viewing another policy or implementation.</p>
  <code id="replay" class="source"></code><div id="rulePin"></div>
</details>
"""

MINIMUM_STYLE = """
#score {margin-top:8px}
#protection,#reasons .actions {margin:6px 0}
#protection button,#reasons button {font-size:12px;color:var(--tone);border-color:var(--edge)}
#protection button:disabled {color:var(--muted)}
#reasons .actions {align-items:center;font-size:13px}
#edit #guards {padding:8px 10px;background:#fff;border-radius:6px}
#guards small {display:block;margin-top:5px}
"""

MINIMUM_SCRIPT = _SCOPE + r"""const minimum=scope.minimum;
const labelsByPlan={original:"As proposed",wide:"Estimate rule",
  rule:source?"Implementation":minimum.exact?"Fewest edits":"Partial coverage"};""" + _INDEX + r"""
function counted(n,label,plural=label+"s"){
  return num(n)+" "+(n===1?label:plural);
}
function jobs(parent,label,keys,color){
  const b=add(parent,"button",label+" · "+num(keys.length)+(keys.length?" →":""),color);
  b.disabled=!keys.length;
  b.onclick=()=>browse(label,keys);
}
function explainScope(id,n){
  const g=groups.get(id),goals=choice.protection;
  if(n.kind!=="question"&&!g&&!goals.exposed.includes(id))return;
  const panel=add(box,"div");panel.id="scopeTools";
  if(n.kind==="question"){
    const i=n.index,wanted=target.has(i),hit=state(id)==="blocked";
    add(panel,"strong",wanted?(hit?"Reopens as intended":"Missed target"):(hit?"Unexpected change":"Outside the target"));
    if(scope.baseline[i]==="unknown")add(panel,"p","This path already lacked evidence.");
    if(causes[i].some(k=>nodes[k].kind==="phase"))add(panel,"p","The phase fork reaches this question on its own.");
    if(wanted&&!hit){
      if(!causes[i].length)add(panel,"p","No proposed change reaches this question.");
      else jobs(add(panel,"div",null,"actions"),"Inputs in the original proposal",causes[i]);
    }
    return;
  }
  if(goals.exposed.includes(id))add(panel,"strong","Historical pass exposed");
  else if(minimum.passes.includes(id))add(panel,"strong","Historical pass protected");
  if(goals.missed.includes(id))add(panel,"strong","Required stall window missed");
  if(goals.retained.includes(id))add(panel,"strong","Time for a full stall window on the original clock");
  if(g){
    add(panel,"p",g.purpose+" · estimate "+seconds(g.estimate));
    const links=add(panel,"div",null,"actions"),indices=scope.users[id]??[];
    jobs(links,"Same estimate",[...g.jobs,...g.protected]);
    linked(links,"Questions using this input · "+num(indices.length),indices);
    const others=ordered(new Set(g.jobs.flatMap(k=>scope.users[k]).filter(i=>!target.has(i))));
    linked(links,"Outside target at this estimate · "+num(others.length),others);
    if(g.protected.length)jobs(links,"Inherited exceptions",g.protected);
  }
}
function choose(key){
  if(key!==selected)subset=null;
  selected=key;choice=choices[key];
  blocked=new Set(choice.blocked);unknown=new Set(choice.unknown);shadowed=new Set(choice.shadowed);
  for(const b of el("choices").children){
    const c=choices[b.value],g=c.protection;
    b.setAttribute("aria-pressed",b.value===key);
    b.lastChild.textContent=counted(c.summary.jobs.changed,"edit")+" · "+counted(c.scope.unexpected.length+c.scope.missed.length,
      "question")+" off target · "+counted(g.exposed.length,"pass","passes")+" exposed";
  }
""" + _SCORE + _RESULTS + r"""  const goals=choice.protection;
  const risk=goals.exposed.length||goals.missed.length||unexpected.length||missed.length;
  const failed=choice.summary.unexpected||choice.summary.violations||report.impact?.drift||report.impact?.controls.length;
  el("explain").className=risk||failed?"problem":"";
  el("explain").textContent=failed?"Worker checks failed. Inspect the discrepancies below.":
    risk?"This choice misses a goal. Inspect the highlighted counts.":
    source?"The implementation matches the proposed changes on the checks shown.":
    key==="rule"?"This rule meets the goals with the fewest changed requests.":"This choice meets the protection and question goals.";
  const bar=el("protection");
  bar.replaceChildren();
  jobs(bar,"Passes exposed",goals.exposed,"unexpected");
  if(minimum.passes.length)jobs(bar,"Protected passes",minimum.passes.filter(k=>!goals.exposed.includes(k)),"preserved");
  if(minimum.objective==="stalls"){
    jobs(bar,"Failure windows retained",goals.retained,"preserved");
    if(goals.missed.length)jobs(bar,"Windows missed",goals.missed,"unexpected");
  }
  jobs(bar,"Changed requests",ids.job.filter(changed),"intended");
  if(source&&!report.exchange)el("scope").prepend("Proposed · ");
  el("limits").textContent+=" New outcomes remain open.";
  download("save","time-"+key+".json",choice.receipt);
  if(!pick)pick=ids.question[unexpected[0]??missed[0]]??goals.exposed[0]??goals.missed[0]??
    ids.question[intended[0]]??goals.retained[0];
"""

MINIMUM_COMMAND = _EVIDENCE + r"""
if(source)el("choices").classList.add("fixed");
const guards=el("guards"),reasons=el("reasons");
guards.querySelector("summary").textContent=(minimum.exact?"Smallest proposal":"No exact solution · Partial proposal")+
  " · "+num(minimum.wideJobs)+" → "+num(minimum.jobs)+" worker requests changed";
guards.open=minimum.guards.length<=2;
if(minimum.guards.length)add(reasons,"small","Each row shows which goals this proposal would miss without that group.");
else add(reasons,"small",minimum.exact?"The selected goals need no budget change.":"No compatible budget change resolves the conflict.");
for(const guard of minimum.guards){
  const g=scope.groups[guard.group],row=add(reasons,"div",null,"actions");
  jobs(row,g.purpose+" · "+seconds(g.estimate)+" · Requests",g.jobs,"intended");
  linked(row,"Would miss "+counted(guard.questions.length,"question"),guard.questions);
  if(guard.failures.length)add(row,"button","Would lose "+counted(guard.failures.length,"stall window")+" →").onclick=()=>
    browse("Stall windows requiring this change",guard.failures);
}
const keep=new Set(minimum.guards.map(g=>g.group));
const restored=minimum.wideGroups.filter(i=>!keep.has(i)).flatMap(i=>scope.groups[i].jobs);
if(restored.length)jobs(reasons,"Budgets restored from the estimate rule",restored,"preserved");
el("plan").textContent=minimum.exact?"Save minimum scope ↓":"Save partial scope ↓";
download("plan","scope.json",scope.proposal);
const draft=minimum.exact&&minimum.jobs&&!source;
if(draft)pin(el("rulePin"),"Draft SHA-256",scope.draftSha256);
el("replay").textContent=command+(report.shared&&source?"":" --scope scope.json")+
  (source&&!report.shared?" --answers answers.json":"")+" --check"+(draft?" --draft-rule runner_time.py":"");
"""


PRICES = """
<section id="prices" aria-label="Budget tradeoffs">
  <div class="line"><strong id="priceTitle"></strong><span id="priceModel"></span></div>
  <div id="priceList" role="group" aria-label="Select a comparison">
    <div class="priceRow"><span>Pick</span><span>Price ≤</span><span>Changes</span><span>Blocked</span>
      <span>Refuted</span><span>Passing crossings</span></div>
  </div>
  <div class="line"><span id="priceStatus" role="status"></span><button id="restore" hidden></button></div>
  <details><summary>What wins at each price?</summary>
    <p>Start at zero. Each change earns one point. Each distinct blocked question costs the chosen price,
    even if several edits reach it or the question already had a gap. The row with the most points wins.
    At an exact tie the choice with more changes wins through that price.</p>
    <p>The bars show the share of proposed worker changes retained and the share of linked questions blocked.
    Refutations are a subset of those blocked questions. Passing crossings are historical passes
    with a step beyond a tighter threshold. Unlinked questions stay unknown.</p>
    <p>A price comparison can skip choices that might suit a hard cap.
    Saving a scope records your selection. It authorizes no work.</p>
  </details>
</section>
"""

PRICE_STYLE = """
#prices {background:white;border-radius:10px;border:1px solid var(--edge);padding:12px 16px;font-size:13px}
#prices strong {font-size:16px}
#prices details {border:0;margin:6px 0 0;padding:0}
#prices summary,#priceModel {color:var(--muted)}
#priceList {overflow:auto;max-height:350px;margin:10px 0;scroll-padding:36px 0 4px}
.priceRow {display:grid;grid-template-columns:5fr 10fr 31fr 31fr 8fr 15fr;align-items:center;
  gap:15px;padding:4px 9px;text-align:right;width:100%;border:1px solid transparent;background:white}
.priceRow:first-child {color:var(--muted);font-weight:600;position:sticky;top:0;background:#f4f7f6;z-index:1}
.priceRow span {min-width:0}
.priceRow span:first-child {text-align:left}
.priceRow span:nth-child(3) {color:#00675e}
.priceRow span:nth-child(4) {color:#983f10}
.priceRow span:nth-child(3),.priceRow span:nth-child(4) {display:flex;align-items:center;gap:8px;justify-content:flex-end}
.priceRow b {min-width:4.5em;font-weight:600}
.priceRow svg {flex:1;min-width:0;height:8px;border-radius:3px;background:#e8edee}
#prices button[aria-pressed=true] {background:#e0f2ef;border-color:var(--teal);color:#153e39}
#prices button:focus-visible {outline-offset:-3px}
#priceStatus {font-weight:600}
#restore {padding:4px 8px;color:var(--teal)}
@media(max-width:780px){
  #prices {padding:9px}
  .priceRow {grid-template-columns:8fr 16fr 18fr 18fr 16fr 24fr;font-size:11px;gap:2px;padding:7px 3px}
  .priceRow:first-child {font-size:10px}
  .priceRow b {min-width:0}
  .priceRow svg {display:none}
  #priceList {max-height:260px;scroll-padding-top:44px}
}
"""

PRICE_SCRIPT = r"""
const prices=report.prices,priceRows=prices.choices,priceButtons=[];
const priceMode=prices.selected;
el("priceTitle").textContent=labelsByPlan[priceMode]+" · "+num(priceRows.length)+" choices";
el("priceModel").textContent="Price per blocked question, in retained changes · "+num(prices.fixed.length)+" fixed losses";
function bar(button,value,total){
  const cell=add(button,"span");
  const tag=name=>document.createElementNS("http://www.w3.org/2000/svg",name);
  const svg=tag("svg"),fill=tag("rect");
  svg.setAttribute("aria-hidden","true");
  fill.setAttribute("width",100*value/Math.max(1,total)+"%");
  fill.setAttribute("height","100%");
  fill.setAttribute("fill","currentColor");
  svg.append(fill);
  cell.append(svg);
  add(cell,"b",num(value));
}
function priceTarget(n){
  const indices=new Set(prices.reached);
  for(let j=0;j<n;j++)for(const i of priceRows[j].restoreAfter)indices.delete(i);
  return ordered(indices);
}
for(const [n,row] of priceRows.entries()){
  const q=row.questions;
  const b=add(el("priceList"),"button",null,"priceRow");
  const upper=row.through??(n?"higher":"all");
  b.setAttribute("aria-label","Choice "+row.number+", "+row.jobs+" changes, "+q.blocked+" blocked, "+
    q.blockedRefutations+" refutations, "+row.crossingPasses+" passing crossings");
  add(b,"span",row.number);
  add(b,"span",upper);
  bar(b,row.jobs,prices.coverage.proposed);
  bar(b,q.blocked,prices.coverage.linkedQuestions);
  add(b,"span",num(q.blockedRefutations));
  add(b,"span",num(row.crossingPasses));
  b.onclick=()=>{
    selected=priceMode;pick=null;trail.length=0;search.value="";filter="total";
    const ids=priceTarget(n);
    if(ids.length)el("pr").value=project(questions[ids[0]]);
    toggle(ids,true);
  };
  priceButtons.push(b);
}
function showPrice(){
  const n=selected===priceMode?priceRows.findIndex(row=>row.questions.blocked===target.size):-1;
  const row=n>=0&&priceTarget(n).every(i=>target.has(i))?priceRows[n]:null;
  const status=el("priceStatus"),restore=el("restore"),save=el("plan");
  for(const [i,b] of priceButtons.entries())b.setAttribute("aria-pressed",Boolean(row)&&i===n);
  restore.hidden=true;
  save.disabled=false;
  if(!row){
    status.textContent="Custom selection. Choose a row to return to the comparison.";
    return;
  }
  if(choice.scope.unexpected.length||choice.scope.missed.length||choice.summary.jobs.changed!==row.jobs||
     choice.summary.crossings!==row.crossings){
    status.textContent="Preview differs from the comparison. Check this choice with the reader.";
    save.disabled=true;
    return;
  }
  const next=priceRows[n+1];
  status.textContent="Choice "+row.number+" · "+(next?"Choice "+next.number+" gives up "+
    num(row.jobs-next.jobs)+" changes and blocks "+num(row.restoreAfter.length)+" fewer "+(row.restoreAfter.length===1?"question.":"questions."):
    "Only the fixed losses remain.");
  if(next){
    restore.hidden=false;
    restore.textContent="Inspect "+num(row.restoreAfter.length)+" →";
    restore.onclick=()=>browse("No longer blocked in choice "+next.number,questionsAt(row.restoreAfter));
  }
}
pin(el("pins"),"Tradeoff sweep SHA-256",prices.sweepSha256);
"""

PRICE_FOCUS = r"""
const chosen=el("priceList").querySelector('[aria-pressed="true"]');
if(chosen){
  const table=el("priceList");
  table.scrollTop=chosen.getBoundingClientRect().top-table.getBoundingClientRect().top-table.clientHeight/2;
}
"""
