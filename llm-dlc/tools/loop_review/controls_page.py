"""Explore the control policies already compared by the offline reader."""
from base64 import b64encode
from hashlib import sha256

from . import encode
from .page import STYLE


def render(report, pin):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    can_draft = False
    if report.get("focus") and report.get("implementation"):
        from . import control_focus, digest
        can_draft = (report["evidenceSha256"] == control_focus.INVENTORY and
                     report["implementation"]["sourceSha256"] == digest(control_focus.draft(report["focus"])))
    payload = encode(dict(report, originalSha256=pin, localDraft=can_draft)).decode().replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Control rules · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Offline review <code id="revision"></code></div></header>
<noscript>This offline review needs JavaScript to compare the policies.</noscript>
<main class="wrap">
<div class="headline"><h1>Which verdicts would reopen?</h1><span id="coverage"></span></div>
<div class="line" id="intro"><p id="allow"></p><button id="reset">Restore original choice</button></div>
<div id="guards" role="group" aria-label="Require these control checks"></div>
<details id="help"><summary>What do the control checks require?</summary></details>
<div id="totals" role="group" aria-label="Filter questions"></div>
<div id="result" class="line"><span id="impact" role="status"></span>
  <div class="actions"><button id="first">First change →</button><button id="surprise">First unexpected →</button>
  <button id="indirect">First indirect →</button></div>
</div>
<section id="implementation" hidden aria-label="Check the rule edit">
  <div class="line"><strong id="match" role="status"></strong><small id="registration"></small></div>
  <div id="checks" class="actions"></div>
  <details id="probes" hidden></details>
  <details id="primary"><summary></summary><p></p><div></div></details>
  <details id="patch" hidden><summary>Check the patch in a trusted checkout</summary>
    <p>Verify the witness and comparison pins independently. The checkout regenerates the rule and test expectations from the recorded choice. This writes a patch for inspection.</p>
    <code class="source"></code>
  </details>
  <details id="source"><summary>Rule edit and local witness</summary></details>
  <details id="alternatives"><summary>Compare this edit with every proposal</summary></details>
</section>
<p id="preview" hidden></p>
<div class="review">
<details id="catalog"><summary>Find a question</summary>
  <input id="search" type="search" aria-label="Search questions, controls or PRs" autocomplete="off"
    placeholder="Search PR, question or control" spellcheck="false">
  <div class="line pager"><button id="prev" aria-label="Previous page">←</button>
    <span id="count" role="status"></span><button id="next" aria-label="Next page">→</button></div>
  <div id="list" role="group" aria-label="Matching questions"></div>
</details>
<article id="detail" aria-label="Question and control" tabindex="-1"></article>
</div>
<details id="verify"><summary>Reproduce this choice and check its limits</summary>
  <p>Use a trusted reader with an independently obtained digest. Keep the evidence private.</p>
  <code class="source" id="command"></code>
  <p id="scope"></p>
  <p><span id="propagate">Select Follow dependencies to propagate a change through the named controls.</span>
  The records describe the original review. No JVM ran here and no policy was installed.</p>
  <div id="pins"></div>
</details>
</main><script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
body {font-variant-numeric:tabular-nums}
button,summary,label {overflow-wrap:anywhere}
#intro p {margin:0}
#help {display:none}
#intro button:enabled,.actions button {color:var(--teal);padding:5px 9px}
#guards {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,175px),1fr));gap:7px;margin:12px 0}
#guards label {display:flex;align-items:baseline;gap:7px;cursor:pointer;padding:9px;background:white;
  border:1px solid var(--edge);border-radius:9px}
#guards label:has(:checked) {background:#e5f5ee;border-color:var(--teal)}
#guards input {width:16px;height:16px;flex:none;align-self:flex-start;margin:2px 0;accent-color:var(--teal)}
#guards small,#list small {display:block;margin-top:3px;line-height:1.35}
#guards small {font-size:12px}
#guards label:has(:checked) b {color:#064e49}
#guards span {display:block}
#guards b {font-size:14px}
#guards .fork {grid-column:1 / -1}
.fork {background:#e6f2ef;border-radius:9px;padding:10px 12px;overflow-wrap:anywhere}
.fork p {margin:3px 0 6px}
#saveFocus {background:var(--teal);color:white}
#preview button {margin-left:8px}
#probes summary {color:var(--tone)}
#totals button {padding:9px 14px}
#totals span {font-size:13px}
#result {margin:11px 0 14px;gap:8px;font-size:14px}
#impact {font-weight:600}
#checks {margin-top:8px}
#checks button {color:var(--tone);background:var(--tint);border:none;padding:5px 9px}
#checks button:enabled:hover {text-decoration:underline}
#checks button[aria-pressed=true] {box-shadow:inset 0 0 0 2px var(--tone)}
#primary div,#alternatives div {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(290px,100%),1fr));gap:5px;margin-top:8px}
#primary button,#alternatives button {text-align:left}
#primary small,#alternatives small {display:block;font-weight:400;margin-top:4px}
#primary .alert small {color:var(--tone)}
#alternatives button:disabled {background:#e5f5ee;color:var(--teal)}
.review {grid-template-columns:minmax(0,32%) minmax(0,1fr)}
#catalog {margin:0}
#search {margin-top:10px;font-size:14px}
#list button {padding:10px}
#list .tag {float:right;margin-left:4px}
#list small {color:var(--muted)}
h2 {font:650 21px/1.25 system-ui;letter-spacing:-.02em;margin:5px 0}
#detail h3 {font-size:15px;margin:14px 0 4px}
#detail p {margin:5px 0}
#detail .notice {margin:10px 0;border-left:3px solid var(--tone)}
#detail .notice div {margin-top:3px}
#detail .notice button {padding:3px 7px}
mark {background:#ffe3b0;color:#623b0d}
#detail .line {justify-content:flex-start}
#detail details {margin-top:12px;padding-top:9px}
.passages {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:8px}
.reading {background:#f4f7f6;border-radius:6px;padding:9px 12px}
.reading small,.reading code {display:block;font-size:12px}
.reading small {margin:7px 0 2px}
.reading b {font-size:13px}
.source {user-select:all;font-size:12px}
@media(max-width:780px){
  h1 {font-size:clamp(20px,5.5vw,24px)}
  .bar {min-height:40px;font-size:12px}
  .review,.passages {grid-template-columns:1fr;gap:6px}
  #help {display:block;border:0;margin:0 0 10px;padding-top:0;color:var(--muted)}
  #help summary {font-size:13px}
  #guards {margin:7px 0;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px}
  #guards label:last-child {grid-column:1 / -1}
  #guards b {font-size:13px}
  #guards label {padding:8px 10px}
  #guards small {display:none}
  #list {max-height:35vh}
  #coverage,#impact,#intro p {font-size:13px}
  #totals {grid-template-columns:repeat(6,minmax(0,1fr))}
  #totals button {grid-column:span 2;padding:6px 8px}
  #totals button:nth-child(n+4) {grid-column:span 3}
  #totals span {font-size:12px}
  #totals span:before {display:none}
  #detail .line {gap:4px 7px}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id),num=n=>n.toLocaleString("en-US");
const report=JSON.parse(el("report").textContent),{rows,choices,guards,allow,focus:plan,implementation:edit}=report;
const names={changed:"Changed",unexpected:"Unexpected",unknown:"Outside scope",preserved:"Preserved",all:"All"};
const tone={changed:"intended",intended:"intended",unexpected:"unexpected",unknown:"unknown",preserved:"preserved",all:"unknown"};
const project=q=>{
  const [,,owner,repo,pr,,,assessment]=q.case.split("/");
  return owner+"/"+repo+" #"+pr+(assessment?" · "+assessment:"");
};
const count=(n,name)=>num(n)+" "+name+(n===1?"":"s");
const mobile=matchMedia("(max-width:780px)");
function add(box,tag,text,cls=""){
  const element=document.createElement(tag);
  if(text!=null)element.textContent=text;
  element.className=cls;
  box.append(element);
  return element;
}
function pin(box,label,value){
  add(box,"small",label);
  add(box,"code",value,"source");
}
const labels=new Map(guards.map(g=>[g.id,g.label]));
const toggles=plan?[]:guards.map(g=>{
  const label=add(el("guards"),"label"),input=add(label,"input");
  input.type="checkbox";
  input.value=g.id;
  input.onchange=()=>choose(choices.find(c=>toggles.every(t=>c.require.includes(t.value)===t.checked)));
  const text=add(label,"span");
  add(text,"b",g.label);
  add(text,"small",g.description);
  const help=add(el("help"),"p");
  add(help,"b",g.label+" · ");
  help.append(g.description);
  return input;
});
const filters=Object.keys(names).map(key=>{
  const b=add(el("totals"),"button",null,tone[key]);
  b.value=key;
  add(b,"strong");
  add(b,"span",names[key]);
  b.onclick=()=>{filter=key;el("catalog").open=true;browse()};
  return b;
});
const lookup=new Map(rows.map((q,i)=>[JSON.stringify([q.case,q.id]),i]));
const terms=rows.map(q=>[project(q),q.case,q.role,q.id,q.statement,q.control,q.controlStatement,q.domain,q.gap]
  .join(" ").toLowerCase());
let choice,required,states,filter,selected,results,offset,checks;
const size=25;
function source(){
  el("allow").prepend("Proposal · ");
  el("implementation").hidden=false;
  const box=el("source");
  add(box,"p","The local witness recorded answers from a candidate process. Worker imports are unsigned. "+
    (plan?"":"Changing requirements compares the same answers with a different proposal. ")+
    "The invariant checks remove evidence and require the edited rule to leave the question open.");
  if(edit.diff){
    const patch=add(box,"div",null,"patch");
    patch.tabIndex=0;
    for(const line of edit.diff.split("\n")){
      const kind=/^(--- |\+\+\+ )/.test(line)?"file":line.startsWith("@@")?"range":
        line.startsWith("+")?"added":line.startsWith("-")?"removed":"";
      add(patch,"code",line,kind);
    }
  }else add(box,"p","The candidate source matches the original rule.");
  for(const [name,sha] of [["Candidate source",edit.sourceSha256],["Candidate program",edit.programSha256],
    ["Inputs",edit.inputsSha256],["Answers",edit.answersSha256],["Local witness key",edit.witness],
    ["Witness journal",edit.journalSha256],["Comparison reader",edit.readerSha256]])pin(box,name+" SHA-256",sha);
  if(plan){el("alternatives").hidden=true;return}
  const list=add(el("alternatives"),"div");
  for(const c of [...choices].sort((a,b)=>a.mismatches.length-b.mismatches.length)){
    const b=add(list,"button",c.require.map(k=>labels.get(k)).join(" + ")||"Original requirements");
    b.value=choices.indexOf(c);
    add(b,"small",(c===choices[edit.registered]?"Registered · ":"")+"Differences · "+
      num(c.mismatches.length)+" historical · "+num(c.branchMismatches.length)+" branch · "+num(c.simulated.length)+" simulated");
    b.onclick=()=>{el("alternatives").open=false;choose(c);el("guards").scrollIntoView()};
  }
}
function compare(){
  const {branches,invariants,violations,probes=[]}=edit;
  const {mismatches,branchMismatches,simulated,primary}=choice;
  const n=rows.length-choice.unknown;
  const failed=probes.filter(p=>!p.ok);
  el("implementation").className=mismatches.length||branchMismatches.length||simulated.length||
    violations.length||failed.length?"alert":"preserved";
  if(probes.length){
    const box=el("probes");
    box.hidden=false;
    box.open=!!failed.length;
    box.className=failed.length?"alert":"preserved";
    box.replaceChildren();
    add(box,"summary","Generated control checks · "+num(failed.length)+" of "+num(probes.length)+" differ");
    add(box,"p","Each example varies which of the four direct checks the control fails.");
    for(const p of failed)add(box,"p","Failed checks · "+(p.failed.map(id=>labels.get(id)).join(", ")||"none")+
      " · expected "+p.expected+" · edit "+p.actual+(Object.keys(p.sides).length?" · unexpected side verdicts":""));
  }
  if(report.localDraft&&!choice.unexpected&&el("implementation").className==="preserved"){
    el("patch").hidden=false;
    el("patch").querySelector("code").textContent="python3 llm-dlc/tools/loop.py publisher --focus focus.json"+
      " --evidence reviews.loop "+report.evidenceSha256+" --witness candidate.loop "+edit.witness+
      " --expect "+choice.sha256+" --out publisher.patch";
  }
  el("registration").textContent=choice===choices[edit.registered]?"Registered proposal":"Exploring another proposal";
  el("match").textContent="Rule edit · "+num(n-mismatches.length)+" of "+num(n)+" historical decisions match the proposal";
  for(const b of el("alternatives").querySelectorAll("button"))b.disabled=choice===choices[b.value];
  checks=new Map();
  el("checks").replaceChildren();
  function check(name,indices,failures){
    const b=add(el("checks"),"button",name+(indices.length?" →":""),failures?"alert":"preserved");
    checks.set(b,new Set(indices));
    b.disabled=!indices.length;
    b.onclick=()=>{filter=b;el("search").value="";browse();focusQuestion()};
  }
  check(mismatches.length?"First mismatch · "+num(mismatches.length)+" historical":"No historical differences",
    mismatches,mismatches.length);
  if(branches.length)check("Fresh decisions · "+branchMismatches.length+" of "+branches.length+" differ",
    [...branchMismatches.map(i=>branches[i].index),...branches.map(b=>b.index)],branchMismatches.length);
  else add(el("checks"),"span","No fresh decisions","tag unknown");
  check("Simulated differences · "+num(simulated.length)+" of "+num(edit.simulations.length),
    [...simulated,...edit.simulations].map(s=>s.index),simulated.length);
  check("Invariant violations · "+num(violations.length)+" of "+num(invariants),violations.map(s=>s.index),violations.length);
  const panel=el("primary"),list=panel.querySelector("div");
  panel.querySelector("summary").textContent="Primary outcomes · "+num(primary.changed.length)+
    " of "+num(primary.assessed)+" change under either rule · "+num(primary.outside)+" outside scope";
  panel.querySelector("p").textContent="Only assessments with every intent question checked count here. Open the first intent question for each.";
  list.replaceChildren();
  for(const d of primary.changed){
    const b=add(list,"button",project(rows[d.index])+" →",d.proposed===d.actual?"":"alert");
    add(b,"small","Published "+d.before+" · Proposed "+d.proposed+" · Edit "+d.actual);
    b.onclick=()=>jump(d.index);
  }
}
function choose(candidate){
  choice=candidate;
  required=plan?.acceptAny??choice.require;
  for(const t of toggles)t.checked=required.includes(t.value);
  states=rows.map((q,i)=>q.gap!=null?"unknown":Object.hasOwn(choice.reopened,i)?
    ((plan?i===plan.target:allow.includes(q.role))?"intended":"unexpected"):"preserved");
  for(const b of filters)b.firstChild.textContent=num(b.value==="all"?rows.length:choice[b.value]);
  el("impact").textContent=count(choice.assessments,"assessment")+" affected · "+num(choice.intended)+
    " intended · "+num(choice.unexpected)+" unexpected · "+num(choice.indirect)+" indirect · "+
    count(choice.refutations,"refutation")+" reopened";
  el("first").hidden=choice.first==null;
  el("surprise").hidden=choice.firstUnexpected==null||choice.firstUnexpected===choice.first;
  if(choice.first!=null)el("first").textContent="First change · "+project(rows[choice.first])+" →";
  const indirect=rows.findIndex((_,i)=>choice.reopened[i]?.length>1);
  el("indirect").hidden=indirect<0;
  el("indirect").onclick=()=>jump(indirect);
  const requirements=required.length?required:["none"];
  el("command").textContent="python3 -I reader.pyz controls --evidence reviews.loop "+report.evidenceSha256+
    (plan?" --focus focus.json":requirements.map(name=>" --require "+name).join(""))+
    allow.map(role=>" --allow '"+role.replaceAll("'","'\\''")+"'").join("")+
    (edit?" --witness candidate.loop "+edit.witness:"")+" --expect "+choice.sha256;
  el("reset").hidden=choice===choices[report.selected];
  if(edit)compare();
  filter=choice.changed?"changed":"all";
  el("search").value="";
  browse(plan?.target??choice.first);
}
function browse(prefer){
  for(const b of filters)b.setAttribute("aria-pressed",b.value===filter);
  for(const b of checks?.keys()||[])b.setAttribute("aria-pressed",b===filter);
  const term=el("search").value.trim().toLowerCase();
  const preview=el("preview");
  preview.hidden=!filter.additional;
  if(filter.additional){
    preview.textContent="Other questions the fork would reopen. Status tags still show the current proposal.";
    add(preview,"button","Back to "+filter.id+" →").onclick=()=>jump(filter.target);
  }
  const candidates=filter.additional??(checks?.has(filter)?[...checks.get(filter)]:rows.map((_,i)=>i).filter(i=>
    filter==="all"||filter===states[i]||filter==="changed"&&["intended","unexpected"].includes(states[i])));
  results=candidates.filter(i=>terms[i].includes(term));
  selected=results.includes(prefer)?prefer:results[0];
  offset=Math.max(0,Math.floor(results.indexOf(selected)/size))*size;
  page();
  inspect();
}
function page(){
  const list=el("list");
  list.replaceChildren();
  el("prev").disabled=!offset;
  el("next").disabled=offset+size>=results.length;
  el("count").textContent=results.length?num(offset+1)+"–"+num(Math.min(offset+size,results.length))+
    " of "+num(results.length):"No matches";
  for(const i of results.slice(offset,offset+size)){
    const q=rows[i],b=add(list,"button");
    b.value=i;
    b.setAttribute("aria-pressed",i===selected);
    add(b,"span",states[i],"tag "+tone[states[i]]);
    add(b,"span",project(q));
    add(b,"small",q.id+" · "+q.role);
    b.onclick=()=>{selected=i;page();inspect();focusQuestion()};
  }
  const active=list.querySelector('[aria-pressed="true"]');
  list.scrollTop=active?active.offsetTop-list.clientHeight/3:0;
}
function focusQuestion(){
  if(mobile.matches)el("catalog").open=false;
  el("detail").focus();
}
function jump(i){
  filter=Object.hasOwn(choice.reopened,i)?"changed":"all";
  el("search").value="";
  browse(i);
  focusQuestion();
}
function readings(box,sides,expected,highlight=false){
  const grid=add(box,"div",null,"passages");
  for(const side of ["parent","fix"]){
    const {outcome,observed}=sides[side];
    const card=add(grid,"div",null,"reading"),title=add(card,"div",null,"line");
    add(title,"b",side==="parent"?"Parent":"Fix");
    add(title,"span",outcome,"tag "+(outcome==="matched"?"preserved":"unexpected"));
    if(edit&&sides[side].finiteVerdict)add(card,"small","Published verdict · "+sides[side].finiteVerdict);
    const prediction=JSON.stringify(expected[side]),actual=JSON.stringify(observed);
    add(card,"small",prediction===actual?"Predicted and observed":"Predicted");
    const value=add(card,"code");
    if(highlight){
      const other=JSON.stringify(expected[side==="parent"?"fix":"parent"]);
      let start=0,end=0,limit=Math.min(prediction.length,other.length);
      while(start<limit&&prediction[start]===other[start])start++;
      while(start+end<limit&&prediction.at(-end-1)===other.at(-end-1))end++;
      value.append(prediction.slice(0,start));
      add(value,"mark",prediction.slice(start,prediction.length-end));
      value.append(prediction.slice(prediction.length-end));
    }else value.textContent=prediction;
    if(prediction!==actual){
      add(card,"small","Observed");
      add(card,"code",actual);
    }
  }
}
function fork(box,q){
  if(!q.failures.length){
    add(box,"p","This control passes all four direct checks. A stricter rule that accepts a control passing all four checks cannot reopen this question directly.");
    return;
  }
  const additional=[];
  if(!plan)rows.forEach((r,i)=>{
    if(i!==selected&&!r.gap&&q.failures.every(id=>r.failures.includes(id)))additional.push(i);
  });
  const focus=plan??{schema:"factory-control-focus/v1",evidenceSha256:report.evidenceSha256,target:selected,
    case:q.case,id:q.id,reviewSha256:q.reviewSha256,acceptAny:q.failures,additional};
  const panel=add(box,"div",null,"fork");
  add(panel,"b",(plan?"Focused rule · ":"Fork at ")+q.id+" · "+(focus.additional.length?
    count(focus.additional.length,"other question")+" would reopen":"Only this question would reopen"));
  const names=focus.acceptAny.map(id=>labels.get(id));
  add(panel,"p","Keep a control if it passes "+(names.length>1?"at least one of these checks · ":"")+names.join(" or ")+
    ".");
  const compare=add(panel,"details");
  add(compare,"summary","Why these checks?");
  add(compare,"p","The target fails each check named above. Any control that fails those same checks must also reopen "+
    "if the rule uses only the four direct checks and never rewards a failed check. This rule keeps every other decision.");
  for(const id of focus.acceptAny){
    const n=rows.filter(r=>!r.gap&&r.failures.includes(id)).length;
    add(compare,"div",labels.get(id)+" alone · "+count(n,"reopening"));
  }
  if(names.length>1)add(compare,"b","Accept any one · "+count(focus.additional.length+1,"reopening"));
  const actions=add(panel,"div",null,"actions");
  const save=add(actions,"button","Save focus.json ↓");
  save.id="saveFocus";
  save.onclick=()=>{
    const link=document.createElement("a");
    link.download="focus.json";
    const json=JSON.stringify(focus,Object.keys(focus).sort()).replace(/[\u007f-\uffff]/g,
      c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));
    link.href=URL.createObjectURL(new Blob([json+"\n"],{type:"application/json"}));
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
  if(plan){
    const target=add(actions,"button","Open target →");
    target.id="target";
    target.onclick=()=>jump(plan.target);
  }else{
    const info=add(panel,"details");
    info.className="review-command";
    add(info,"summary","Review this fork in a trusted checkout");
    add(info,"p","Run the generated rule locally and keep the signed answers. The proposal contains no program.");
    add(info,"code","python3 llm-dlc/tools/loop.py controls --focus focus.json --evidence reviews.loop "+
      report.evidenceSha256+" --record candidate.loop --html focused.html","source");
  }
  if(focus.additional.length){
    const extras=add(actions,"button","Inspect other questions →");
    extras.id="extras";
    extras.onclick=()=>{
      filter=plan?"unexpected":focus;
      el("search").value="";
      el("catalog").open=true;
      browse();
      el(plan?"catalog":"preview").scrollIntoView();
    };
  }
}
function cause(notice,q){
  const chain=choice.reopened[selected];
  if(!chain){
    if(plan){
      const passed=plan.acceptAny.filter(id=>!q.failures.includes(id));
      add(notice,"div","The control passes "+passed.map(id=>labels.get(id)).join(" and ")+". One passing check is enough.");
      return;
    }
    add(notice,"div",required.length?"The selected checks preserve this verdict.":"The original control rule applies.");
    return;
  }
  const root=rows[chain.at(-1)];
  if(chain.length>1){
    add(notice,"div","This verdict depends on a control that would reopen.");
    const links=add(notice,"div",null,"line");
    add(links,"b",q.id);
    for(const i of chain.slice(1)){
      add(links,"span","→");
      add(links,"button",rows[i].id).onclick=()=>jump(i);
    }
  }
  const failed=root.failures.filter(id=>required.includes(id));
  add(notice,"div",root.id+" relies on “"+root.control+"”, which fails "+
    failed.map(id=>labels.get(id)).join(" · "));
}
function implementation(box){
  function decision(title,d,diff){
    const panel=add(box,"div",null,"notice "+(diff?"alert":"preserved"));
    add(panel,"b",title+" · "+d.verdict);
    if(Object.keys(d.sides).length)add(panel,"div","Parent · "+d.sides.parent+" · Fix · "+d.sides.fix);
    if(d.reason)add(panel,"div",d.reason);
    return panel;
  }
  const mismatch=choice.mismatches.includes(selected);
  decision(mismatch?"Rule edit differs from proposal":"Rule edit matches proposal",edit.decisions[selected],mismatch);
  edit.branches.forEach((d,i)=>{
    if(d.index!==selected)return;
    const diff=choice.branchMismatches.includes(i);
    const panel=decision("Separate worker · original rule "+d.before+" → edited rule",d,diff);
    add(panel,"div",diff?"Differs from proposal":"Matches proposal");
    const info=add(panel,"details");
    add(info,"summary","Unsigned worker import");
    pin(info,"Job",d.job);
    pin(info,"Reported receipt SHA-256",d.receiptSha256);
    pin(info,"Worker packet SHA-256",d.packetSha256);
  });
  for(const d of edit.violations)if(d.index===selected)decision("Invariant violation · "+d.test+" · expected open → edit",d,true);
  for(const d of edit.simulations)if(d.index===selected){
    const failure=choice.simulated.find(s=>s.index===selected&&s.test===d.test);
    const panel=decision("Simulation · "+d.test+" · "+(failure?"expected "+failure.expected+" → edit":"matches proposal"),d,!!failure);
    if(d.expectedPredictions&&d.observations){
      const inputs=add(panel,"details");
      add(inputs,"summary","Generated control inputs");
      for(const side of ["parent","fix"]){
        pin(inputs,side+" · predicted",JSON.stringify(d.expectedPredictions[side]));
        pin(inputs,side+" · simulated result",JSON.stringify(d.observations[side]));
      }
    }
  }
}
function inspect(){
  const box=el("detail");
  box.replaceChildren();
  if(selected==null){
    add(box,"h2","No matching questions");
    add(box,"p","Try another search or change the filter.");
    return;
  }
  const q=rows[selected],state=states[selected];
  const heading=add(box,"div",null,"line");
  add(heading,"span",state,"tag "+tone[state]);
  add(heading,"small",project(q)+" · "+q.role+(q.evidenceClass?" · "+q.evidenceClass:""));
  add(box,"h2",q.id);
  add(box,"p",q.statement);
  const notice=add(box,"div",null,"notice "+tone[state]);
  const effect=state==="unknown"?"Proposal unassessed":state==="preserved"?"Verdict preserved":"Proposed open";
  add(notice,"b","Published "+q.verdict+" → "+effect);
  if(q.gap!=null){
    add(notice,"div",q.gap);
  }else{
    cause(notice,q);
    if(edit)implementation(box);
    if(!plan)fork(box,q);
    add(box,"h3","Question · "+q.subject);
    if(q.deployment||q.subjectId)add(box,"small",[q.subjectId,q.deployment&&"Deployment · "+q.deployment].filter(Boolean).join(" · "));
    add(box,"p",q.domain);
    const highlight=q.failures.includes("stable")&&required.includes("stable");
    readings(box,q.sides,q.expected,highlight&&q.control===q.id);
    const line=add(box,"div",null,"line");
    add(line,"h3","Control · "+q.control);
    const control=lookup.get(JSON.stringify([q.case,q.control]));
    if(control!=null&&control!==selected)add(line,"button","Inspect control →").onclick=()=>jump(control);
    add(box,"p",q.controlSubject+" · "+(q.control===q.controlNames?"Names itself as control":"Names "+q.controlNames+" as control"));
    if(q.controlDeployment||q.controlSubjectId)add(box,"small",[q.controlSubjectId,q.controlDeployment&&"Deployment · "+q.controlDeployment].filter(Boolean).join(" · "));
    if(q.control!==q.id){
      add(box,"p",q.controlStatement);
      readings(box,q.controlSides,q.controlExpected,highlight);
    }
  }
  const detail=add(box,"details");
  add(detail,"summary","Original review and receipts");
  pin(detail,"Review path",q.case+"/review.json");
  pin(detail,"Review SHA-256",q.reviewSha256);
  if(q.gap==null){
    pin(detail,"Question and control on both revisions",q.sides.parent.receipt);
    pin(detail,"Observation file SHA-256",q.observationsSha256);
    pin(detail,"Reported collector receipt SHA-256",q.receiptSha256);
    if(q.retained||q.reused)add(detail,"p",q.retained?"This assessment retained an earlier attempt.":
      "This attempt reused earlier measurements.");
  }
}
el("revision").textContent=report.revision.slice(0,12);
el("coverage").textContent=num(rows.length-choices[report.selected].unknown)+" of "+count(rows.length,"question")+" assessed";
if(plan){
  el("allow").textContent="Only "+project(rows[plan.target])+" · "+plan.id+" is intended to reopen. All other changes are unexpected.";
  el("guards").setAttribute("aria-label","Fixed control rule");
  el("help").remove();
  el("propagate").remove();
  fork(el("guards"),rows[plan.target]);
}else el("allow").textContent=allow.length?"Reopening counts as intended for these roles · "+allow.join(" · "):
  "Try stricter controls on the same readings. Every change counts as unexpected.";
el("scope").textContent=count(report.reviews,"review")+" in this import · "+num(report.withQuestions)+
  " with questions · "+count(report.assessments,"assessment")+" checked on "+count(report.jobs,"job")+
  ". The reader compares published observations and grades. It does not authenticate the workers.";
for(const [label,sha] of [["Original report",report.originalSha256],["Evidence",report.evidenceSha256],
    [plan?"Focused rule":"All alternatives",report.comparisonSha256],["Decision rule",report.ruleSha256],["Reader",report.readerSha256]])pin(el("pins"),label+" SHA-256",sha);
el("prev").onclick=()=>{offset-=size;page()};
el("next").onclick=()=>{offset+=size;page()};
el("search").oninput=()=>browse();
el("first").onclick=()=>jump(choice.first);
el("surprise").onclick=()=>jump(choice.firstUnexpected);
el("reset").onclick=()=>choose(choices[report.selected]);
el("catalog").open=!mobile.matches;
mobile.onchange=()=>el("catalog").open=!mobile.matches;
if(edit)source();
choose(choices[report.selected]);
"""
