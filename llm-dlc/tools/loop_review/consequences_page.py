"""A private comparison of the worker proposal, evidence and finite control rule."""
from base64 import b64encode
from hashlib import sha256

from . import encode
from .page import STYLE


def render(report, pin, menu, *, shared=False):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    files = {"pick.json": report["worker"]["pick"], "focus.json": report["publisher"]["focus"],
             "scope.json": report.get("expansion") or report["worker"].get("scope")}
    for priority, pick in report.get("plans", {}).items():
        files[priority + ".json"] = pick
    downloads = {k: encode(v).decode() + "\n" for k, v in files.items() if v is not None}
    data = dict(report, reportSha256=pin, files=downloads, menu=menu)
    if shared:
        data["shared"] = True
    payload = encode(data).decode().replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Worker and publisher · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="revision"></code></div></header>
<noscript>Enable JavaScript to explore this offline review.</noscript>
<main class="wrap">
<div class="headline"><h1 id="title"></h1><span id="coverage"></span></div>
<div id="changes"></div>
<div id="impact" hidden></div>
<div id="totals" role="group" aria-label="Filter questions for this combination"></div>
<div class="line" id="selection"><b id="summary" role="status"></b><div id="shortcuts" class="actions"></div></div>
<div class="review">
<details id="catalog"><summary>Find a question</summary>
  <input type="search" id="search" placeholder="PR, question or control" autocomplete="off" spellcheck="false"
     aria-label="Search for a PR, question or control">
  <div class="line pager"><button id="prev" aria-label="Previous page">←</button>
    <span id="count" role="status"></span><button id="next" aria-label="Next page">→</button></div>
  <div id="list" role="group" aria-label="Matching questions"></div>
</details>
<article id="detail" tabindex="-1" aria-label="Question and outcomes"></article>
</div>
<details id="requests"><summary>Changed requests and their evidence</summary></details>
<details id="verify"><summary>Reproduce the comparison offline</summary>
<p>Verify the reader and evidence pins independently. The local witnesses signed process exchanges.
Worker reports and project reviews are imports. No job starts and no verdict is published here.</p>
<div id="save" class="actions"></div><code id="command" class="source"></code>
<div id="pins"></div>
</details>
</main><script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
body {font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
#changes,#totals,.readings {display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:8px}
#changes {margin:12px 0}
#changes button {text-align:left;border-color:#c4dcd6;background:#e8f4ef;color:#0f4847}
#changes button:hover {background:#dcedea}
#changes small,#list small,.readings small,.readings code {display:block;font-size:12px;font-weight:450;margin-top:3px}
.blocked {--tint:#fff2d7;--tone:#824a0d}
.outside {--tint:#eceaf4;--tone:#645882}
#impact {margin:10px 0}
#impact .actions {margin-top:6px}
#matches,#plans,#branch,#answer {margin-top:7px;padding-top:6px}
#branch p,#answer p {margin:6px 0}
#branch .source,#answer .source {background:white;color:#152f32}
#plans nav {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(195px,100%),1fr));gap:6px}
#plans nav strong {display:block;font-size:13px;margin-top:6px}
#plans nav button {text-align:left;color:#152f32}
#plans nav small {display:block;color:inherit;font-weight:450}
#plans nav button[aria-pressed=true],#plan button[aria-pressed=true] {background:#0f4847;color:white}
#plans .source,#plan .source {background:white;color:#152f32}
#plan .source {max-height:9rem;overflow:auto}
#plan {margin:10px 0;padding:7px 10px;border-radius:7px;background:#eef7f4}
#plan .actions {margin:4px 0}
#plan summary {color:var(--teal)}
#plan label {display:grid;gap:4px;margin:6px 0;font-size:13px}
#plan select {padding:5px;max-width:100%;background:white;color:inherit;border:1px solid var(--edge);border-radius:6px}
#plan .options {display:flex;gap:8px;flex-wrap:wrap}
#plan button {font-size:12px}
#plan details {margin:4px 0 0;padding-top:6px}
#plans .items {max-height:12rem;overflow:auto}
#plan .items select {flex:1 1 150px;min-width:0}
#matches section {padding:10px 12px;border-radius:7px;background:white;color:#152f32;min-width:0}
#matches section details {margin-top:9px;padding-top:7px}
#matches .tag {margin-right:6px}
#matches .experiments {grid-auto-flow:row;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr))}
#selection {margin:12px 0;font-size:14px}
.actions button {color:var(--teal)}
.review {grid-template-columns:minmax(0,30%) minmax(0,1fr)}
#catalog {margin:0}
#search {margin:9px 0 0;font-size:14px}
#list button {padding:10px}
#list .tag {float:right;margin-left:5px}
h2 {font:650 22px/1.2 system-ui;letter-spacing:-.02em;margin:7px 0}
h3 {font-size:15px;margin:14px 0 4px}
#detail .line {justify-content:flex-start}
#detail p {margin:5px 0}
#detail .notice {border-left:3px solid var(--tone)}
#matrix {margin:10px 0;font-size:13px;table-layout:fixed}
#matrix td,#matrix th {border:0;text-align:center;padding:3px}
#matrix th {color:var(--muted);font-weight:550}
#matrix th:first-child {text-align:left;width:19%}
#matrix button {width:100%;display:block;height:100%;padding:8px 4px;font-size:14px}
#matrix button small {display:block;color:inherit;font-weight:450;font-size:12px}
#matrix button[aria-pressed=true] {background:#0f4847;color:white;border-color:#0f4847}
#matrix td {height:4rem;color:inherit}
#matrix caption {text-align:left;padding:6px 0;color:var(--muted)}
.readings>div {padding:9px 12px;border-radius:6px;background:#f4f7f6}
.readings b {font-size:13px}
.readings code {max-height:12rem;overflow:auto;white-space:pre-wrap}
#verify button,#fork button {color:var(--teal)}
#fork {background:#eef7f4;border-radius:9px;padding:12px;margin:12px 0}
#fork h3 {margin:0}
#fork p {font-size:14px}
#fork .actions {margin:8px 0}
#fork select {max-width:100%;min-width:0;flex:1 1 240px}
#fork button[aria-pressed=true] {background:#0f4847;color:white}
#fork .options {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(145px,100%),1fr));gap:6px}
#fork .options small {display:block;color:inherit}
#fork .questions {max-height:13rem;overflow:auto}
#fork .questions button {display:block;width:100%;text-align:left;margin:3px 0}
#requests section {margin:10px 0;background:white;padding:12px;border:1px solid var(--edge);border-radius:8px}
.source {user-select:all;font-size:12px;margin:4px 0 7px}
@media(max-width:780px){
  h1 {font-size:clamp(19px,5.6vw,24px)}
  #changes {grid-auto-flow:row;margin:8px 0;gap:4px}
  #changes button {padding:6px 9px}
  #changes small {display:inline;margin-left:6px}
  #plans nav {grid-template-columns:1fr}
  #plan .items select {flex-basis:100%}
  #totals {grid-auto-flow:row;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px}
  #totals button {padding:6px 8px;font-size:clamp(11px,3.4vw,12px)}
  #totals span:before {display:none}
  #coverage,#selection {font-size:13px}
  #selection {margin:10px 0;gap:5px}
  .review,.readings {grid-auto-flow:row;grid-template-columns:1fr;gap:7px}
  #matrix td,#matrix th {padding:2px}
  #matrix button {padding:5px 1px}
  #matrix button,#matrix button small,#matrix th {font-size:clamp(10px,2.95vw,12px)}
  .bar {min-height:42px}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id),num=n=>n.toLocaleString("en-US"),report=JSON.parse(el("report").textContent);
const {rows,primary,worker,publisher,observation:obs,views,matches,branch,answer}=report,{focus}=publisher;
const runs=matches?matches.filter(m=>m.status==="matched").map(m=>m.observation):obs?[obs]:[];
const experiments=new Map((matches??[]).filter(m=>m.experimentSha256).map((m,i)=>[m,"experiment-"+(i+1)+".loop"]));
const runLabel=matches?"Earlier evidence":"Separate run";
const evidenceLabel=branch?"With evidence":runLabel;
const branchChecked=branch?.replay.status==="checked";
const mobile=matchMedia("(max-width:780px)");
const labels={preserved:"Preserved",intended:"Intended",unexpected:"Unexpected",blocked:"Needs evidence",
  unknown:"Unknown",outside:"Outside scope"};
const guards={stable:"same prediction",subject:"same subject",deployment:"same deployment",anchor:"self-contained control"};
const project=q=>{
  const [,,owner,repo,pr,,,assessment]=q.case.split("/");
  return owner+"/"+repo+" #"+pr+(assessment?" · "+assessment:"");
};
const count=(n,word)=>num(n)+" "+word+(n===1?"":"s");
const assessment=new Map(primary.map((p,i)=>[p.case,i]));
const search=rows.map(q=>[project(q),q.id,q.case,q.role,q.statement,q.control,q.evidenceClass,q.gap].join(" ").toLowerCase());
const changed=worker.requests.flatMap(r=>r.users);
const targets=worker.pick?.targets??[];
const first=branch?.indices[0]??targets[0]??worker.pick?.question??obs?.indices[0]??changed.find(i=>rows[i].linked!=null)??changed[0]??focus.target;
const order=Array.from(new Set([first,...targets,focus.target,...changed,...focus.additional,...rows.keys()]));
const grouping={estimate:"Estimate",prepared:"Prepared inputs",job:"Individual job"};
const priorities={questions:"Fewest questions",outcomes:"Protect PR outcomes",separate:"Separate choices",evidence:"Reuse evidence"};
const draft={targets:new Set(targets),keep:new Set(targets.length?worker.pick.keep:[]),
             by:worker.pick?.by??"prepared",priority:worker.pick?.priority??"questions",open:false};
const names={original:"Original",publisher:"Publisher only",budget:"Budget only",both:"Both edits",
  measured:evidenceLabel+" · original rule",combined:evidenceLabel+" · stricter rule"};
let view=answer?"combined":branch?"measured":runs.length?"combined":"both",selected=first,filter="all",hits=[],offset=0;
const size=30;
function add(box,tag,text,cls=""){
  const n=document.createElement(tag);
  if(text!=null)n.textContent=text;
  n.className=cls;
  box.append(n);
  return n;
}
function pin(box,label,sha){add(box,"small",label);add(box,"code",sha,"source")}
function button(box,text,click){const b=add(box,"button",text);b.onclick=click;return b}
function jump(i){
  filter="all";el("search").value="";selected=i;refresh();
  if(mobile.matches)el("catalog").open=false;
  el("detail").focus();
}
function link(box,i,label){return button(box,label??rows[i].id,()=>jump(i))}
function page(){
  const list=el("list");list.replaceChildren();
  el("prev").disabled=!offset;
  el("next").disabled=offset+size>=hits.length;
  el("count").textContent=hits.length?num(offset+1)+"–"+num(Math.min(offset+size,hits.length))+" of "+num(hits.length):"No matches";
  for(const i of hits.slice(offset,offset+size)){
    const q=rows[i],state=views[view].states[i];
    const b=button(list,null,()=>{
      selected=i;page();inspect();
      if(mobile.matches)el("catalog").open=false;
      el("detail").focus();
    });
    b.setAttribute("aria-pressed",i===selected);b.value=i;
    add(b,"span",labels[state],"tag "+state);add(b,"span",project(q));add(b,"small",q.id+" · "+q.role);
  }
  const active=list.querySelector('[aria-pressed="true"]');
  list.scrollTop=active?active.offsetTop-list.clientHeight/3:0;
}
function refresh(restore=false){
  const v=views[view],term=el("search").value.trim().toLowerCase();
  hits=order.filter(i=>(filter==="all"||v.states[i]===filter)&&search[i].includes(term));
  if(!hits.includes(selected))selected=hits[0];
  offset=Math.max(0,Math.floor(hits.indexOf(selected)/size))*size;
  for(const b of el("totals").children){
    b.setAttribute("aria-pressed",filter===b.value);
    b.firstChild.textContent=num(v.counts[b.value]);
  }
  el("summary").textContent=names[view]+" · "+count(v.assessed,"PR outcome")+" supported";
  page();inspect();
  if(restore)el(view).focus({preventScroll:true});
}
function matrix(box,primaryIndex){
  const table=add(box,"table");table.id="matrix";
  add(table,"caption",answer?"Both rules use the branch. The stricter answers come from a separate signed exchange.":
      branch?"Only the original rule can use the branch."+(runs.length?" Earlier matches apply to both rules.":""):
      "Select a combination to compare the verdict and primary PR outcome.");
  const head=add(add(table,"thead"),"tr"),body=add(table,"tbody");
  for(const h of ["Rule","Original budget","New budget",...views.measured?[evidenceLabel]:[]])add(head,"th",h).scope="col";
  for(const [name,...options] of [["Original","original","budget","measured"],["Stricter","publisher","both","combined"]]){
    const line=add(body,"tr");add(line,"th",name).scope="row";
    for(const key of options){
      const v=views[key];
      if(!v)continue;
      const value=v.verdicts[selected],outcome=v.outcomes[primaryIndex];
      const b=button(add(line,"td"),value??labels[v.states[selected]],()=>{
        view=key;filter="all";refresh(true);
      });
      b.id=key;b.setAttribute("aria-pressed",view===key);
      add(b,"small",primaryIndex==null?"PR outside scope":"PR "+(outcome??"unsupported"));
    }
  }
}
function valueText(panel,text){
  if(text.length<800){add(panel,"code",text);return}
  add(panel,"code",text.slice(0,320)+"…");
  const full=add(panel,"details");
  add(full,"summary","Show complete value");
  add(full,"code",text);
}
function readings(box,i,attached){
  const q=rows[i],grid=add(box,"div",null,"readings");
  for(const side of ["parent","fix"]){
    const panel=add(grid,"div"),fresh=attached&&attached.indices.includes(i)&&attached.rows.find(r=>r.id===q.id&&r.side===side);
    add(panel,"b",side==="parent"?"Parent":"Fix");
    add(panel,"small","Registered prediction");add(panel,"code",JSON.stringify(q.expected[side]));
    add(panel,"small","Original reading · "+q.sides[side].outcome);
    valueText(panel,JSON.stringify(q.sides[side].observed));
    if(fresh){
      const result=fresh.same==null?"different inputs":fresh.same?"same reading":"different reading";
      add(panel,"small",(attached===branch?"Branch":runLabel)+" · "+result);valueText(panel,fresh.afterText);
      if(attached===branch&&branchChecked){
        const trial=branch.replay.questions.find(r=>r.id===q.id);
        if(trial)add(panel,"small","Prediction · "+trial.sides[side].grade);
      }
    }
  }
}
function fork(box,q){
  const {header,groups,options}=report.menu;
  const panel=add(box,"section");panel.id="fork";
  add(panel,"h3","Can the budget change for this question alone?");
  const ids=Object.keys(grouping).filter(k=>options[k][selected].length);
  if(!ids.length){
    add(panel,"p",q.needs.length?"No eligible group affects this question while keeping the protected inputs.":
      "The evidence includes no worker path to this question.");
    return;
  }
  const choices=add(panel,"div",null,"options"),body=add(panel,"div");
  let activeKeep=[];
  function show(by,keep=activeKeep){
    activeKeep=keep;
    body.replaceChildren();
    const eligible=k=>options[k][selected].map(i=>groups[i]).filter(g=>keep.every(j=>!g.reached.includes(j)));
    const candidates=eligible(by);
    const option=candidates[0],other=option.reached.filter(i=>i!==selected);
    for(const b of choices.children){
      b.setAttribute("aria-pressed",b.value===by);
      const best=eligible(b.value)[0];
      b.disabled=!best;
      b.querySelector("small").textContent=best?count(best.reached.length-1,"other question"):"Unavailable";
    }
    const flexible=other.filter(i=>candidates.some(g=>!g.reached.includes(i)));
    const added=option.reached.filter(i=>rows[i].linked==null);
    add(body,"p",count(option.jobs.length,"request")+" · "+count(option.reached.length,"affected question")+
        " · "+num(added.length)+" outside the original JVM paths");
    add(body,"p",count(other.length-flexible.length,"other question")+" affected by every eligible choice under these constraints.");
    if(keep.length){
      const line=add(body,"div",null,"actions");add(line,"b","Keeping worker inputs for");
      for(const i of keep)button(line,project(rows[i])+" · "+rows[i].id+" ×",()=>show(by,keep.filter(j=>j!==i)));
    }
    if(flexible.length){
      const line=add(body,"div",null,"actions");
      const select=add(line,"select");select.setAttribute("aria-label","Choose another question to protect");
      for(const i of flexible)add(select,"option",project(rows[i])+" · "+rows[i].id).value=i;
      button(line,"Keep these inputs",()=>show(by,[...keep,Number(select.value)].sort((a,b)=>a-b))).id="keep-inputs";
    }
    const inspect=add(body,"details");
    add(inspect,"summary","See affected questions and jobs");
    const links=add(inspect,"div",null,"questions");
    for(const i of option.reached){
      const r=rows[i];
      link(links,i,project(r)+" · "+r.id+(r.linked==null?" · added path":"")).disabled=i===selected;
    }
    for(const id of option.jobs)pin(inspect,"Changed job",id);
    const proposal={...header,...option,question:selected,by,keep};
    report.files["budget.json"]=JSON.stringify(proposal,Object.keys(proposal).sort())+"\n";
    const actions=add(body,"div",null,"actions");
    save(actions,"Include "+count(option.reached.length,"question")+" · Save budget.json ↓","budget.json").id="budget-save";
    if(other.length)link(actions,other[0],"First other question →");
    add(body,"small","This download declares every affected question. Use --match to check earlier runs with a trusted reader. No job starts and changed requests stay open.");
    add(body,"code",command()+" --pick budget.json"+forkOptions(),"source");
  }
  const current=worker.pick?.question===selected?worker.pick:null;
  const initial=current?.by??(ids.includes("prepared")?"prepared":ids[0]);
  for(const [k,label] of Object.entries(grouping)){
    const b=button(choices,label,()=>show(k));b.value=k;
    add(b,"small");
  }
  show(initial,current?.keep);
}
function plan(box,q){
  const panel=add(box,"section");panel.id="plan";
  const bar=add(panel,"div",null,"actions");
  const edit=add(panel,"details");
  edit.open=draft.open;
  edit.ontoggle=()=>{if(edit.isConnected)draft.open=edit.open};
  const sorted=set=>Array.from(set).sort((a,b)=>a-b);
  const toggle=(field,other)=>{
    if(!draft[field].delete(selected)){
      draft[other].delete(selected);
      draft[field].add(selected);
    }
    edit.open=true;update();
  };
  const target=button(bar,"Add to plan",()=>toggle("targets","keep"));target.id="plan-add";
  const keep=button(bar,"Keep inputs",()=>toggle("keep","targets"));keep.id="plan-keep";
  target.disabled=!Object.values(report.menu.options).some(by=>by[selected].length);
  keep.disabled=!q.needs.length;
  function list(field,label){
    if(!draft[field].size)return;
    add(edit,"small",label);
    const row=add(edit,"div",null,"actions items");
    const select=add(row,"select");select.setAttribute("aria-label",label);
    for(const i of sorted(draft[field]))add(select,"option",project(rows[i])+" · "+rows[i].id).value=i;
    if(draft[field].has(selected))select.value=selected;
    button(row,"View",()=>jump(Number(select.value)));
    button(row,"Remove",()=>{draft[field].delete(Number(select.value));update()});
  }
  function update(){
    edit.replaceChildren();
    target.setAttribute("aria-pressed",draft.targets.has(selected));
    keep.setAttribute("aria-pressed",draft.keep.has(selected));
    const n=draft.targets.size,m=draft.keep.size;
    add(edit,"summary","Plan a joint change"+(n||m?" · "+count(n,"target")+" · "+num(m)+" protected":""));
    add(edit,"p","Choose questions across PRs. Use “Add to plan” to target this question or “Keep inputs” to protect it. Choose again to remove it.");
    if(!n&&!m)return;
    list("targets","Target questions");list("keep","Protected questions");
    const options=add(edit,"div",null,"options");
    for(const [key,title,menu] of [["by","Group by",grouping],["priority","Priority",priorities]]){
      const select=add(add(options,"label",title),"select");select.id="plan-"+key;
      for(const [k,label] of Object.entries(menu))add(select,"option",label).value=k;
      select.value=draft[key];
      select.onchange=()=>{draft[key]=select.value;showCommand()};
    }
    const carry=report.shared&&answer&&branch.matched;
    if(carry)add(edit,"p","The new plan also checks this branch as earlier evidence. Remove --carry to keep the previous evidence set.");
    const cmd=add(edit,"code",null,"source");cmd.id="plan-command";
    function showCommand(){
      cmd.textContent=n?command()+(carry?" --carry":"")+" --questions "+sorted(draft.targets).join(" ")+" --by "+draft.by+
        (m?" --keep "+sorted(draft.keep).join(" "):"")+" --prefer "+draft.priority+forkOptions():
        "Choose at least one target question.";
    }
    showCommand();
    add(edit,"p","Use the trusted reader to find an eligible plan and replay it. These choices leave the current report unchanged.");
    button(add(edit,"div",null,"actions"),"Clear plan",()=>{draft.targets.clear();draft.keep.clear();update()});
  }
  update();
}
function inspect(){
  const box=el("detail");box.replaceChildren();
  if(selected==null){add(box,"h2","No matching questions");add(box,"p","Try another search or choose All.");return}
  const q=rows[selected],v=views[view],state=v.states[selected],pr=assessment.get(q.case);
  const strict=["publisher","both","combined"].includes(view);
  const onBranch=branch?.indices.includes(selected);
  const signed=onBranch&&view==="combined"&&answer?.decisions.find(d=>d.index===selected);
  const attached=(signed||onBranch&&view==="measured")?branch:
    ["measured","combined"].includes(view)&&runs.find(run=>run.indices.includes(selected));
  const header=add(box,"div",null,"line");
  add(header,"span",labels[state],"tag "+state);add(header,"small",project(q)+" · "+q.role);
  add(box,"h2",q.id);add(box,"p",q.statement);
  matrix(box,pr);
  const notice=add(box,"div",null,"notice "+state);
  add(notice,"b","Published "+q.verdict+" → "+(v.verdicts[selected]??"no supported answer"));
  if(q.gap)add(notice,"div",q.gap);
  else if(signed){
    add(notice,"div","The local witness recorded the stricter publisher’s answer in a separate exchange on these branch readings.");
    if(signed.reason)add(notice,"div",signed.reason);
  }else if(onBranch&&view==="combined"){
    add(notice,"div","The signed publisher comparison has no answer for this branch. The stricter verdict needs evidence.");
  }else if(onBranch&&view==="measured"){
    const decision=branch.replay.questions.find(r=>r.id===q.id);
    add(notice,"div",branchChecked?"The original rule was replayed on this branch.":branch.replay.reason);
    if(decision?.reason)add(notice,"div",decision.reason);
  }else if(state==="blocked")add(notice,"div","The budget edit changes a required request. Its original result cannot answer the new request.");
  else if(state==="unknown")add(notice,"div","The evidence does not establish all required inputs.");
  else {
    add(notice,"div",!attached?"The original readings still apply here.":matches?
        "An earlier experiment measured this caller with the proposed limits and the same inputs.":
        "The separate worker supplied fresh readings under the changed budget.");
    const reason=attached?q.freshReason:q.reason;
    if(strict&&reason)add(notice,"div",reason);
  }
  const prior=attached&&matches?.find(m=>m.experimentSha256&&m.observation===attached);
  if(prior){
    const source=add(notice,"details");
    add(source,"summary",strict?"Signed answer from "+experiments.get(prior):"Earlier worker evidence from "+experiments.get(prior));
    runPins(source,attached);
    experimentPins(source,prior);
  }
  plan(box,q);
  if(state==="blocked"&&report.routes?.[selected]){
    const trace=add(box,"details");trace.open=selected===first;
    add(trace,"summary","One path from a changed request");
    const list=add(trace,"ol");
    for(const key of report.routes[selected]){
      const n=add(list,"li");
      const [type,id,leg]=key.split("/");
      add(n,"small",type==="job"?"Worker":type==="phase"?"Phase start":"Session return "+leg);
      add(n,"code",id,"source");
    }
    add(list,"li",project(q)+" · "+q.id);
  }
  if(pr!=null){
    const links=add(box,"div",null,"actions");add(links,"small","PR intent");
    for(const i of primary[pr].indices)link(links,i,rows[i].id+" · "+(v.verdicts[i]??"unsupported")).disabled=i===selected;
  }
  if(!q.gap){
    const line=add(box,"div",null,"line");
    add(line,"h3","Control · "+q.control);
    if(q.controlIndex!=null&&q.controlIndex!==selected)link(line,q.controlIndex,"Inspect control →");
    const checks=focus.acceptAny.map(k=>guards[k]+" "+(q.failures.includes(k)?"✗":"✓"));
    add(box,"p","Stricter rule · "+checks.join(" or ")+". One passing check suffices for this additional requirement.");
    add(box,"p",q.subjectId+" → "+q.controlSubjectId+" · "+q.controlStatement);
    const evidence=add(box,"details");
    const extra=onBranch?"branch readings":matches?"earlier evidence":"the separate run";
    add(evidence,"summary","Predictions and readings"+(attached?" · including "+extra:""));
    add(evidence,"p","Original values are shown for comparison. A changed request needs its own evidence.");
    add(evidence,"h3",q.id+" · "+q.evidenceClass);
    add(evidence,"p",q.domain);readings(evidence,selected,attached);
    if(q.controlIndex!=null&&q.controlIndex!==selected){
      add(evidence,"h3",q.control+" · named control");readings(evidence,q.controlIndex,attached);
    }
  }
  fork(box,q);
  const evidence=add(box,"details");
  add(evidence,"summary","Worker inputs and publication");
  pin(evidence,"Original review",q.case+"/review.json");
  pin(evidence,"Review SHA-256",q.reviewSha256);
  add(evidence,"p","Publisher index "+selected+" · "+(q.linked!=null?"Original worker index "+q.linked:
    q.state==="unlinked"?"No worker path":"Additional worker path"));
  if(q.job){
    pin(evidence,"Original measurement job",q.job);
    pin(evidence,"Receipt SHA-256",q.receiptSha256);
    pin(evidence,"Observation SHA-256",q.observationsSha256);
  }
  for(const need of q.needs)pin(evidence,"Dependency",need);
  for(const id of q.causes)pin(evidence,"Changed request upstream",id);
  if(attached)pin(evidence,(onBranch?"Branch":runLabel)+" · receipt SHA-256",attached.receiptSha256);
  if(signed)pin(evidence,"Signed publisher answer · journal SHA-256",answer.journalSha256);
}
function save(box,label,file){
  return button(box,label,()=>{
    const link=document.createElement("a");link.download=file;
    link.href=URL.createObjectURL(new Blob([report.files[file]],{type:"application/json"}));
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  });
}
function runPins(box,run){
  add(box,"h3","Separate job · "+num(run.stepSeconds)+"s on the step · "+num(run.wallSeconds)+"s overall");
  for(const [k,label] of Object.entries({freshJob:"Job",freshRequest:"Request",revision:"Collector revision",
    packetSha256:"Import",receiptSha256:"Receipt",replaySha256:"Finite replay"}))pin(box,label,run[k]);
}
function showBranch(note){
  const {indices,replay,rows:trials,context}=branch;
  const open=i=>{view="measured";jump(i)};
  const b=button(changes,"Worker branch · "+num(branch.wallSeconds)+"s",()=>open(indices[0]));
  add(b,"small",count(trials.length,"reading")+" · "+count(indices.length,"question")+" · "+replay.status);
  const message=context.length?"Changed inputs · "+context.join(", "):branch.matched?
    "All "+count(trials.length,"reading")+" match":
    count(trials.filter(r=>r.same===false).length,"different reading");
  const banner=add(note,"div",null,"notice "+(branchChecked&&branch.matched?"preserved":"unexpected"));
  add(banner,"b",message+" · "+(branchChecked?"Original rule checked":"Branch verdicts withheld"));
  if(replay.reason&&!context.length)add(banner,"div",replay.reason);
  add(banner,"div",answer?"A separate signed exchange covers "+count(answer.decisions.length,"branch question")+
      " under the stricter rule.":"The signed exchange for the stricter rule has no answers for this branch.");
  const panel=add(note,"details");panel.id="branch";
  add(panel,"summary","Inspect the branch · "+project(rows[indices[0]]));
  if(answer)add(panel,"p","Original publisher");
  const links=add(panel,"div",null,"actions");
  for(const i of indices){
    const text=views.measured.verdicts[i]??labels[views.measured.states[i]];
    button(links,rows[i].id+" · "+text+" →",()=>open(i));
  }
  if(replay.omissions.length){
    const tests=add(panel,"details");
    add(tests,"summary","Simulation · Remove one branch reading");
    add(tests,"p","Each trial omits one reading and lists the questions that reopen under the original rule.");
    const list=add(tests,"ul");
    for(const o of replay.omissions)add(list,"li",o.id+" · "+o.side+" → "+(o.opened.join(", ")||"none"));
  }
  add(panel,"p",replay.baselineChecked?"The reader reproduced the original verdicts.":"Original verdicts could not be checked.");
  pin(panel,"Original job",branch.originalJob);
  pin(panel,"Proposed request",branch.candidateRequest);
  if(replay.setup)pin(panel,"Setup",replay.setup);
  pin(panel,"Original rule",replay.ruleSha256);
  pin(panel,"Replay adapter",replay.adapterSha256);
  runPins(panel,branch);
}
function showAnswer(note){
  const panel=add(note,"details");panel.id="answer";
  add(panel,"summary","Stricter rule · Signed branch answers");
  add(panel,"p","The local witness signed the exchange with the publisher program. The worker receipt remains a separate import.");
  const links=add(panel,"div",null,"actions");
  for(const d of answer.decisions){
    button(links,rows[d.index].id+" · "+d.verdict+" →",()=>{view="combined";jump(d.index)});
  }
  answerPins(panel,answer);
}
function experimentPins(panel,m){
  pin(panel,experiments.get(m)+" · SHA-256",m.experimentSha256);
  add(panel,"p","A local witness signed the stricter publisher’s answers on this earlier worker import.");
  answerPins(panel,m.answer);
}
function answerPins(panel,answer){
  add(panel,"p","The exchange included "+count(answer.invariants,"missing evidence check")+".");
  for(const [k,label] of Object.entries({witness:"Witness fingerprint",journalSha256:"Signed journal",
    sourceSha256:"Publisher source",registrationSha256:"Registration",inputsSha256:"Inputs",
    answersSha256:"Answers"}))pin(panel,label,answer[k]);
}
function showPlans(note){
  const panel=add(note,"details");panel.id="plans";
  const pick=worker.pick;
  add(panel,"summary","Compare priorities · Checked plan · "+grouping[pick.by]+" · "+priorities[pick.priority]);
  const {support}=report;
  panel.open=pick.priority==="evidence";
  add(panel,"p",support?
    "Compare the full effect of each plan with the evidence still needed after matching earlier runs. Only the checked plan has been replayed here."+
      (branch?" Counts exclude the new branch.":""):
    "These previews count every affected question and primary PR outcome before matching earlier runs. Only the checked plan has been replayed here.");
  const nav=add(panel,"nav"),preview=add(panel,"div");
  nav.setAttribute("aria-label","Choose a plan to preview");
  function show(key){
    for(const b of nav.children)b.setAttribute("aria-pressed",b.value===key);
    const other=report.plans[key],file=key+".json";
    preview.replaceChildren();
    if(key==="separate")add(preview,"p","Combine the best individual choice for each target.");
    if(key==="outcomes")add(preview,"p","Minimize affected PR outcomes first, then affected questions.");
    if(key==="evidence")add(preview,"p","Minimize unsupported PR outcomes first, then unanswered finite questions, all affected questions and changed requests.");
    const score=support?.[key];
    if(score){
      add(preview,"p","Earlier runs supply "+count(score.recovered.length,"finite verdict")+".");
      if(key===pick.priority){
        const final=views.combined??views.both;
        const remaining=score.unanswered.find(i=>final.verdicts[i]==null);
        if(remaining!=null)button(preview,"First question needing evidence →",()=>{
          view=views.combined?"combined":"both";jump(remaining);
        });
      }
    }
    if(other.affectedPrimary.length){
      const list=add(preview,"details");
      add(list,"summary","See the "+count(other.affectedPrimary.length,"affected PR outcome"));
      const names=add(list,"ul",null,"items");
      const missing=new Set(score?.missingPrimary);
      for(const i of other.affectedPrimary)add(names,"li",project(primary[i])+
        (score?(missing.has(i)?" · Needs evidence":" · Supported with earlier evidence"):""));
    }
    save(add(preview,"div",null,"actions"),"Save "+file+" ↓",file);
    add(preview,"code",command()+" --pick "+file+forkOptions(),"source");
  }
  for(const [k,title] of Object.entries(priorities)){
    const p=report.plans[k],score=support?.[k];
    if(!p)continue;
    const b=button(nav,title,()=>show(k));b.value=k;
    if(score){
      add(b,"strong",num(primary.length-score.missingPrimary.length)+"/"+num(primary.length)+" PR outcomes supported");
      add(b,"small",count(score.unanswered.length,"unanswered finite question"));
    }
    add(b,"small",(score?"Affected · ":"")+count(p.reached.length,"question")+" · "+count(p.affectedPrimary.length,"PR outcome")+
      " · "+count(p.jobs.length,"request"));
    add(b,"small",k===pick.priority?"Checked plan":"Preview");
  }
  show(pick.priority);
}
function showMatches(note){
  const final=views.combined??views.both,remaining=final.counts.blocked;
  const restored=runs.flatMap(r=>r.indices).filter(i=>views.both.states[i]==="blocked"&&final.verdicts[i]!=null).length;
  const panel=add(note,"details");panel.id="matches";
  const heading=add(panel,"summary","Inspect the earlier experiments");
  const b=button(changes,num(runs.length)+" of "+num(matches.length)+" earlier runs matched",()=>{
    panel.open=true;heading.focus();
  });
  add(b,"small",count(restored,"verdict")+" supported again · "+(branch?"stricter rule":
    num(remaining)+" still "+(remaining===1?"needs":"need")+" evidence"));
  add(panel,"p","Each experiment keeps its own registration and receipt. Matching checks the original job, prepared inputs and all time limits. Request IDs can differ across formats.");
  const cards=add(panel,"div",null,"readings");
  if(experiments.size)cards.classList.add("experiments");
  for(const m of matches){
    const card=add(cards,"section"),run=m.observation;
    const css={matched:"preserved",blocked:"blocked",unrelated:"outside"};
    add(card,"span",m.status,"tag "+css[m.status]);
    add(card,"b",project(rows[m.indices[0]]));
    if(m.experimentSha256)add(card,"small",experiments.get(m)+" · "+count(m.answer.decisions.length,"signed answer"));
    add(card,"p",m.reason);
    const actions=add(card,"div",null,"actions");
    for(const i of m.indices)button(actions,rows[i].id+" →",()=>{
      view=run?"combined":"both";jump(i);
    });
    const pins=add(card,"details");
    add(pins,"summary",run?count(run.rows.length,"reading")+" · "+num(run.wallSeconds)+"s overall · Show evidence":"Show source");
    if(m.experimentSha256)experimentPins(pins,m);
    pin(pins,"Original job",m.originalJob);
    pin(pins,"Original experiment journal",m.journalSha256);
    for(const [k,label] of Object.entries({loopReviews:"Original worker review",loopPicks:"Original budget choice",
      loopScopes:"Original scope",preparedBundles:"Prepared inputs"})){
      for(const sha of m.originLinks[k]??[])pin(pins,label,sha);
    }
    pin(pins,"Request reviewed in that experiment",m.originRequest);
    if(m.candidateRequest)pin(pins,"Request in this fork",m.candidateRequest);
    if(m.contextSha256)pin(pins,"Matching execution context",m.contextSha256);
    if(run)runPins(pins,run);
    else{
      pin(pins,"Separate job",m.freshJob);
      pin(pins,"Import",m.packetSha256);
    }
  }
}
el("revision").textContent=report.revision.slice(0,12);
el("title").textContent=branch?"What does the branch establish?":matches?"Which earlier runs still apply?":
  obs?"What does a fresh run settle?":"What changes with a new budget?";
el("coverage").textContent=count(rows.length,"question")+" · "+count(primary.length,"complete intent set");
const changes=el("changes");
const budget=button(changes,count(worker.requests.length,"changed request"),()=>{
  el("requests").open=true;el("requests").querySelector("summary").focus();
});
const r=worker.requests[0];
add(budget,"small","First budget · "+num(r.before)+"s → "+num(r.after)+"s");
const target=link(changes,focus.target,"Stricter rule · "+focus.id);
add(target,"small",focus.acceptAny.map(k=>guards[k]).join(" or "));
if(obs){
  const b=link(changes,first,"Separate run · "+num(obs.wallSeconds)+"s");
  add(b,"small",count(obs.rows.length,"reading")+" · "+count(obs.indices.length,"question"));
}
if(worker.pick?.reached){
  const note=el("impact");
  note.hidden=false;note.className="notice "+(branch?"unknown":"preserved");
  add(note,"b",targets.length?count(targets.length,"target")+" · "+count(worker.pick.reached.length,"affected question")+
    " · "+count(worker.pick.affectedPrimary.length,"affected PR outcome")+" before matching":
    "The fork declares all "+count(worker.pick.reached.length,"affected question")+".");
  if(worker.pick.keep.length)add(note,"div","Original worker inputs retained for "+count(worker.pick.keep.length,"protected question")+".");
  if(branch)showBranch(note);
  if(answer)showAnswer(note);
  if(report.plans)showPlans(note);
  if(matches){
    if(!branch)add(note,"div","No new jobs ran. Earlier readings support only the matching questions. All changed requests stay open.");
    showMatches(note);
  }else if(!branch)add(note,"div","A new proposal has no attached worker run. The verdicts that rely on those inputs need evidence.");
}
if(worker.additional.length||worker.expanded){
  const note=el("impact"),n=worker.additional.length;
  note.hidden=false;note.className="notice "+(n?"unexpected":"preserved");
  add(note,"b",n?"This budget also affects "+count(n,"question")+" outside the declared scope.":
    "The expanded scope includes the additional questions affected by this budget.");
  if(n)add(note,"div","Use the saved file with --scope scope.json to declare the expected impact. It starts no jobs.");
  const actions=add(note,"div",null,"actions");
  for(const i of n?worker.additional:worker.scope.additional.map(r=>r.index))link(actions,i,rows[i].id+" →");
  if(n)save(actions,"Include "+count(n,"more question")+" in scope ↓","scope.json").id="expand";
}
for(const [key,label] of Object.entries(labels)){
  const b=button(el("totals"),null,()=>{
    filter=filter===key?"all":key;el("catalog").open=true;refresh();
  });
  b.className=key;b.value=key;add(b,"strong");add(b,"span",label);
}
button(el("shortcuts"),"All",()=>{filter="all";el("search").value="";el("catalog").open=true;refresh()});
if(changed.length)link(el("shortcuts"),targets[0]??changed[0],"Budget impact →");
link(el("shortcuts"),focus.target,"Publisher target →");
if(focus.additional.length)link(el("shortcuts"),focus.additional[0],"First unexpected →");
for(const request of worker.requests){
  const box=add(el("requests"),"section");
  add(box,"b",num(request.before)+"s → "+num(request.after)+"s · "+count(request.users.length,"question"));
  pin(box,"Original job",request.id);
  pin(box,"Original request",request.recordedRequest);pin(box,"Proposed request",request.candidateRequest);
  const links=add(box,"div",null,"actions");
  for(const i of request.users)link(links,i,project(rows[i])+" · "+rows[i].id);
  const run=branch?.originalJob===request.id?branch:runs.find(item=>item.originalJob===request.id);
  if(run)runPins(box,run);
}
function forkOptions(){
  return " --match "+(report.shared?"--share":"--html")+" fork.html --check";
}
function command(){
  if(report.shared)return 'python3 -I reader.pyz consequences --page review.html "$page_sha"';
  return "python3 -I reader.pyz consequences --example "+report.example+" --basis ."+
    (publisher.custom?" --focus focus.json --witness candidate.loop "+publisher.witness:"")+
    Array.from(experiments,([m,file])=>" --experiment "+file+" "+m.experimentSha256).join("");
}
let cmd=command();
if(worker.pick){save(el("save"),"Save pick.json ↓","pick.json");cmd+=" --pick pick.json"}
if(matches)cmd+=" --match";
if(!report.shared&&experiments.size){
  add(el("pins"),"p","Keep the private experiment files alongside the reader. Verify their digests and witness fingerprints independently.");
  for(const [m,file] of experiments)pin(el("pins"),file+" · "+project(rows[m.indices[0]])+" · Witness fingerprint",m.answer.witness);
}
if(!report.shared&&branch){
  cmd+=" --branch branch.loop "+branch.packetSha256;
  add(el("pins"),"p","Use the private branch.loop packet and check its digest independently. The worker report is an import. Every changed historical request remains open.");
}
if(!report.shared&&answer){
  cmd+=" --answer answer.loop "+answer.witness;
  add(el("pins"),"p","Keep the separate answer.loop journal with the branch and check its witness fingerprint independently.");
}
if(publisher.custom){
  save(el("save"),"Save focus.json ↓","focus.json");
}
if(worker.expanded){
  save(el("save"),"Save scope.json ↓","scope.json");
  cmd+=" --scope scope.json";
}
if(report.shared){
  el("command").textContent=command()+" --expect "+report.reportSha256+" --check";
  add(el("pins"),"p","This private page includes the full replay inputs. Use its file name in place of review.html and set page_sha to its independently trusted SHA-256. The reader verifies the original page before trying another choice.");
  if(branch&&answer&&branch.matched){
    add(el("pins"),"p","To include this branch in later comparisons, add --carry when starting a new plan or interactive reader.");
    add(el("pins"),"code",command()+" --carry --forks","source");
  }
}else{
  el("command").textContent=cmd+" --expect "+report.reportSha256+" --html received.html --check";
  add(el("pins"),"p","To verify this page, replace --html received.html with --verify and the file name.");
}
add(el("pins"),"p","Only the question targeted by the stricter rule may reopen. The scope check also reports extra questions affected by changed worker requests.");
add(el("pins"),"p","The publisher passed "+count(publisher.invariants,"missing evidence check")+" in the local exchange."+
  (worker.pick?" The budget pick is an unsigned fork of the witnessed review.":" The worker comparison uses witnessed attempt "+worker.attempt+"."));
for(const [label,record] of [["",report],["Worker · ",worker],["Publisher · ",publisher]]){
  for(const [key,value] of Object.entries(record))if(key.endsWith("Sha256")||key==="witness")pin(el("pins"),label+key,value);
}
el("prev").onclick=()=>{offset-=size;page()};
el("next").onclick=()=>{offset+=size;page()};
el("search").oninput=()=>{selected=null;refresh()};
el("catalog").open=!mobile.matches;
mobile.onchange=()=>el("catalog").open=!mobile.matches;
refresh();
"""
