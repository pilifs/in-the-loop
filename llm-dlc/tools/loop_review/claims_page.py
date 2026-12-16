"""Follow a published question through precomputed alternatives without running any rule in the browser."""
from base64 import b64encode
from hashlib import sha256
import json

from . import encode
from .page import STYLE


def render(report, sha):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    def display(row):
        if row["gap"]:
            return row
        # Keep exact JSON numbers in evidence and downloads, including integers beyond browser precision.
        def literal(value):
            return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)
        return dict(row, expected={k: literal(v) for k, v in row["expected"].items()},
                    sides={k: dict(v, observed=literal(v["observed"])) for k, v in row["sides"].items()})

    choices = {k: dict(v, receipt=encode(v["receipt"]).decode() + "\n") for k, v in report["choices"].items()}
    data = dict(report, rows=[display(r) for r in report["rows"]], choices=choices, reportSha256=sha)
    payload = encode(data).decode().replace("<", r"\u003c")
    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Claim evidence · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="revision"></code></div></header>
<noscript>This offline comparison requires JavaScript.</noscript>
<main class="wrap">
<div class="headline"><h1>Can we reuse the evidence?</h1><span id="coverage"></span></div>
<p>Changing a worker request leaves the result open even when the recorded step finished within both limits.
Other inputs stay fixed. Verdicts describe the original runs only.</p>
<section id="edit" aria-label="Compare exceptions">
  <div class="line"><div class="actions" id="choices"></div><button id="save">Save receipt ↓</button></div>
  <p id="scope"></p><p id="impact" role="status"></p><p id="limits"></p>
</section>
<div id="totals" role="group" aria-label="Filter questions"></div>
<div class="toolbar">
  <small>Availability requires matching JVM and setup requests.</small>
  <div><button id="reuse" hidden>Reused measurement →</button><button id="copy" hidden>Earlier plan →</button>
    <button id="first">First blocked refutation →</button><button id="setup">Setup change only →</button></div>
</div>
<div class="review">
  <section id="catalog" aria-label="Questions">
    <input type="search" id="search" placeholder="Find a project, claim or job" aria-label="Find a project, claim or job" autocomplete="off">
    <div class="line pager"><button id="prev" aria-label="Previous page">←</button>
      <span id="count" role="status"></span><button id="next" aria-label="Next page">→</button></div>
    <div id="list"></div>
  </section>
  <article id="question" aria-label="Selected question" tabindex="-1"></article>
</div>
<details><summary>Check the download and review the evidence limits</summary>
<p>Use a trusted reader and the same private history. This verifies the worker time receipt.
Use the report digest separately to check the links to published questions.</p>
<code id="verify" class="source"></code><div id="pins"></div>
<p>The comparison follows the cited finite JVM observations and their handoffs. It neither rechecks a claim nor predicts a cancellation.
Other evidence and missing links stay unknown.</p><div id="gaps"></div></details>
</main><script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
body {font-variant-numeric:tabular-nums}
.toolbar>div {display:flex;flex-wrap:wrap;gap:4px}
#choices [aria-pressed=true] {background:#0f4847;color:white}
#impact {font-weight:600;color:#17483f}
#edit #limits {font-size:13px}
#list button {overflow-wrap:anywhere}
#list small {display:block;margin-top:5px}
h2 {font:650 20px/1.25 system-ui}
h3 {margin:18px 0 6px;font-size:14px}
.pair {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.side {border-radius:7px;background:var(--tint);padding:10px;color:var(--tone)}
.side small,.side code {display:block;color:inherit;font-size:12px}
.side small {margin-top:6px;font-weight:600}
.side code {max-height:10rem;overflow:auto}
.source {user-select:all;font-size:12px}
article details {margin-top:8px;padding:8px 0}
article summary small {display:block;margin-top:4px;font-weight:500}
@media(max-width:780px) {
 .bar {font-size:12px;min-height:44px}
 #coverage {font-size:13px}
 #edit {padding:9px}
 #edit p {font-size:13px;margin-top:4px}
 .toolbar button {padding:6px;font-size:12px}
 #question {grid-row:1}
 #list {max-height:45vh}
 #choices {display:grid;grid-template-columns:1fr 1fr;width:100%}
 #choices button {font-size:12px}
}
@media(max-width:520px) {.pair {grid-template-columns:1fr} h1 {font-size:22px}}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id), num=n=>n.toLocaleString("en-US");
const report=JSON.parse(el("report").textContent), {rows,jobs,choices}=report;
const box=el("question"),list=el("list"),search=el("search"),pageSize=40;
const plans={original:"As proposed",refuted:"Protect refutations",all:"Protect all linked",purposes:"Keep whole purposes"};
const labels={total:"All questions",blocked:"Blocked",available:"Available",unknown:"Unknown",refuted:"Refutations"};
const tone={available:"preserved",blocked:"unexpected",unknown:"unknown",refuted:"intended"};
const links=rows.map(r=>new Set(r.gap?[]:[r.job,...r.tasks.map(t=>t.job),...(r.measured?[r.measured.job]:[])]));
let current,restored,pick,filter="total",matches=[];
function add(parent,tag,text,cls){
  const item=document.createElement(tag);
  if(text!=null)item.textContent=text;
  if(cls)item.className=cls;
  parent.append(item);
  return item;
}
function pin(parent,name,value){
  add(parent,"small",name);
  add(parent,"code",value,"source");
}
function project(row){
  const [, ,owner,repo,number]=row.case.split("/");
  return owner+"/"+repo+" #"+number;
}
const seconds=n=>n==null?"unknown":n+" s";
const changed=id=>jobs[id].changed && !restored.has(id);
function worker(id,label){
  const f=jobs[id],d=add(box,"details"),s=add(d,"summary");
  const unknown=f.before==null || f.after==null;
  add(s,"span",unknown?"Unknown":changed(id)?"Changed":restored.has(id)?"Restored":"Unchanged",
      "tag "+(unknown?"unknown":changed(id)?"unexpected":"preserved"));
  add(s,"strong"," "+label+" · "+f.purpose);
  add(s,"small","Job limit "+seconds(f.before)+" → "+seconds(restored.has(id)?f.before:f.after)+
    " · Recorded wall time "+seconds(f.wall)+(changed(id)?(f.crossed?" · Step crossed":" · No recorded crossing"):""));
  pin(d,"Job",id);
  const count=links.filter(ids=>ids.has(id)).length;
  if(count>1)add(d,"button","See all "+num(count)+" linked questions →").onclick=()=>{
    filter="total";search.value=id;show(pick);search.focus();
  };
  pin(d,"Source commit",f.sourceCommit);
  pin(d,"Collector receipt",f.receipt);
  pin(d,"Receipt SHA-256",f.receiptSha256);
}
function inspect(i){
  pick=i;
  box.replaceChildren();
  for(const b of list.children)b.setAttribute("aria-pressed",b.index===i);
  const row=rows[i];
  if(!row){add(box,"p","No matches. Try a different search or filter.");return;}
  const state=current.states[i];
  add(box,"span",labels[state],"tag "+tone[state]);
  add(box,"small"," Historical verdict · "+row.verdict+" · "+(row.evidenceClass ?? "Unclassified"));
  add(box,"h2",project(row)+" · "+row.id);
  if(row.case.includes("/assessments/"))add(box,"small","Assessment · "+row.case.split("/assessments/")[1]);
  add(box,"p",row.statement);
  add(box,"div",row.gap ?? (state==="unknown"?"Missing evidence for at least one worker request.":
    state==="available"?"The cited requests match. Both recorded observations remain available.":
    row.measured && changed(row.measured.job)?"The earlier measuring job changed. Its observations cannot carry into the later job.":
    changed(row.job)?"The JVM request changed. Its old result cannot answer this branch.":
    "A setup request changed. Its result remains open even if the JVM job keeps its limit."),"notice "+tone[state]);
  if(!row.gap){
    add(box,"h3","Recorded JVM observations · "+row.deployment);
    const pair=add(box,"div",null,"pair");
    for(const [key,name] of [["parent","Parent"],["fix","Fix"]]){
      const side=row.sides[key],panel=add(pair,"div",null,"side "+(side.outcome==="matched"?"preserved":"unexpected"));
      add(panel,"strong",name+" · "+side.outcome);
      add(panel,"small","Predicted");add(panel,"code",row.expected[key]);
      add(panel,"small","Observed");add(panel,"code",side.observed);
    }
    add(box,"h3","Worker requests");
    if(row.measured){
      add(box,"p","The later attempt reused both observations. Both jobs must keep their original requests.");
      worker(row.measured.job,"Original JVM measurement");
      worker(row.job,"Reused for qualification");
    }else{
      if(row.registration)add(box,"p","This review cites an earlier registration in "+row.registration.assessment+
        ", revision "+row.registration.revision+". Its copied results refer to the same execution.");
      worker(row.job,"JVM observations");
    }
    for(const t of row.tasks)worker(t.job,t.task);
  }
  const d=add(box,"details");
  add(d,"summary","Published review and source digests");
  pin(d,"Review",row.case+"/review.json");
  pin(d,"Review SHA-256",row.reviewSha256);
  if(row.gap)return;
  if(row.measured){
    pin(d,"Measurement key",row.measured.key);
    pin(d,"Original execution SHA-256",row.measured.executionSha256);
    pin(d,"Shared runtime SHA-256",row.measured.runtimeSha256);
  }
  if(row.registration){
    pin(d,"Original registration",row.registration.path);
    pin(d,"Original plan SHA-256",row.registration.planSha256);
  }
  for(const side of ["parent","fix"])pin(d,side+" commit",row.revisions[side]);
  for(const k of ["plan","handoff","execution","observations"])pin(d,k+".json SHA-256",row[k+"Sha256"]);
}
function show(i){
  const term=search.value.trim(),q=term.toLowerCase();
  matches=rows.map((_,n)=>n).filter(n=>{
    const r=rows[n];
    if(filter!=="total" && (filter==="refuted"?r.verdict:current.states[n])!==filter)return false;
    if(Object.hasOwn(jobs,term))return links[n].has(term);
    return !q || [project(r),r.case,r.id,r.statement,...links[n]].some(v=>v?.toLowerCase().includes(q));
  });
  const index=Math.max(0,matches.indexOf(i)),start=index-index%pageSize,end=Math.min(start+pageSize,matches.length);
  el("count").textContent=matches.length?num(start+1)+"–"+num(end)+" of "+num(matches.length):"No matches";
  for(const [id,n] of [["prev",start-pageSize],["next",end]]){
    el(id).disabled=matches[n]==null;
    el(id).onclick=()=>show(matches[n]);
  }
  list.replaceChildren();
  for(const n of matches.slice(start,end)){
    const r=rows[n],b=add(list,"button"),state=current.states[n];
    b.index=n;
    add(b,"span",labels[state],"tag "+tone[state]);
    add(b,"strong"," "+project(r));
    add(b,"small",r.id+" · "+r.verdict+(r.case.includes("/assessments/")?" · "+r.case.split("/assessments/")[1]:""));
    b.onclick=()=>{inspect(n);if(matchMedia("(max-width:780px)").matches)box.focus();};
  }
  inspect(matches[index]);
  list.scrollTop=list.querySelector("[aria-pressed=true]")?.offsetTop ?? 0;
  for(const b of el("totals").children)b.setAttribute("aria-pressed",b.value===filter);
}
function choose(key){
  current=choices[key];
  restored=new Set(current.restored);
  for(const b of el("choices").children)b.setAttribute("aria-pressed",b.value===key);
  const {summary:s,states,receipt}=current,{policy:p,summary:time}=JSON.parse(receipt);
  el("scope").textContent=p.multiplier+"× estimate · "+p.floor+" s floor · Warning above "+p.warning+"×"+
    (p.keepJobs.length?" · Keep "+num(p.keepJobs.length)+" named jobs":"")+(p.keep.length?" · Keep "+p.keep.join(", "):"");
  const unknown=rows.filter((r,i)=>r.verdict==="refuted" && states[i]==="unknown").length;
  el("impact").textContent=num(s.blockedRefutations)+" refutations blocked · "+num(unknown)+" refutations unknown · "+
    num(s.restoredJobs)+" job requests restored";
  el("limits").textContent=num(s.openJobs)+" of "+num(time.total)+" worker requests changed · "+
    num(s.unexpected)+" unexpected decisions · "+num(time.unknown)+" jobs unassessed";
  const first=rows.findIndex((r,i)=>states[i]==="blocked" && r.verdict==="refuted");
  const setup=rows.findIndex((r,i)=>states[i]==="blocked" && !changed(r.job) && !(r.measured && changed(r.measured.job)));
  for(const [id,field] of [["reuse","measured"],["copy","registration"]]){
    const n=rows.findIndex(r=>r[field]);
    el(id).hidden=n<0;
    el(id).onclick=()=>{filter="total";search.value="";show(n);box.focus();};
  }
  el("setup").textContent="Setup change only · "+num(s.setupOnly)+" →";
  for(const [id,n] of [["first",first],["setup",setup]]){
    el(id).disabled=n<0;
    el(id).onclick=()=>{filter="total";search.value="";show(n);box.focus();};
  }
  const counts={...s,total:rows.length,refuted:rows.filter(r=>r.verdict==="refuted").length};
  for(const b of el("totals").children)b.lastChild.textContent=num(counts[b.value]);
  const file="protect-"+key+".json";
  el("verify").textContent="python3 -I -S reader.pyz verify factory.loop "+file+" --expect "+report.historySha256;
  el("save").onclick=()=>{
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([receipt],{type:"application/json"}));
    a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
  };
  if(pick!=null && states[pick]!==filter && filter!=="refuted")filter="total";
  show(pick ?? (first<0?states.indexOf("blocked"):first));
}
el("revision").textContent=report.revision.slice(0,12);
el("coverage").textContent=num(rows.length)+" questions in "+num(report.withQuestions)+" of "+num(report.reviews)+" reviews";
const gaps=new Map();
for(const r of rows)if(r.gap)gaps.set(r.gap,(gaps.get(r.gap) ?? 0)+1);
for(const [gap,n] of gaps)add(el("gaps"),"p",num(n)+" · "+gap);
for(const [name,value] of Object.entries({"Git revision":report.revision,"Evidence SHA-256":report.evidenceSha256,
  "Time history SHA-256":report.historySha256,"Report SHA-256":report.reportSha256}))pin(el("pins"),name,value);
for(const [k,label] of Object.entries(plans)){
  const b=add(el("choices"),"button",label);
  b.value=k;b.onclick=()=>choose(k);
}
for(const [k,label] of Object.entries(labels)){
  const b=add(el("totals"),"button",null,tone[k]);
  add(b,"span",label);add(b,"strong");
  b.value=k;b.onclick=()=>{filter=k;show(pick);};
}
search.oninput=()=>show(pick);
choose(report.selected);
"""
