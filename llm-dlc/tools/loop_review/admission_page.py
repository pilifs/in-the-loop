"""Display precomputed prerequisite checks on the recorded admission timeline."""
from base64 import b64encode
from hashlib import sha256
import json

from .page import STYLE


def render(context, variants, focus=None):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    view = dict(context, variants=variants, focus=focus)
    warning = ""
    if gaps := context.get("sourceGaps"):
        warning = (f'<p role="alert" class="notice alert">Partial import · {gaps:d} source gaps. '
                   'Affected admissions cannot establish preservation.</p>')
    payload = json.dumps(view, sort_keys=True, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Job admission · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="rev"></code></div></header>
<noscript>This local file needs JavaScript to display the comparisons.</noscript>
<main class="wrap">
<div class="headline"><h1>Job admission</h1><span id="coverage"></span></div>
{warning}<section id="edit" aria-label="Compare prerequisite rules">
  <div class="line"><strong>Prerequisite rule</strong><div id="choices" class="actions"></div></div>
  <p id="scope" role="status"></p>
  <div id="exceptions" class="actions"></div>
</section>
<div id="totals" role="group" aria-label="Filter admission outcomes"></div>
<div class="toolbar"><small id="impact"></small>
  <div><button id="alert" hidden></button><button id="lost">Blocked time change →</button>
    <button id="first">First change →</button></div>
</div>
<div class="review">
  <section id="catalog" aria-label="Jobs with prerequisites">
    <input type="search" placeholder="Find a job, run or brief" aria-label="Find a job, run or brief"
           id="search" autocomplete="off" spellcheck="false">
    <div class="line pager"><select id="status" aria-label="Historical job status"></select>
      <small id="count" role="status"></small></div>
    <div id="list" role="group" aria-label="Matching jobs"></div>
  </section>
  <article id="job" tabindex="-1" aria-label="Selected job"></article>
</div>
<details><summary>Reproduce this comparison offline</summary>
  <p>Each option shows a separate replay. Check the selected report against its digest with the supplied reader and history.</p>
  <code class="source" id="command" tabindex="0"></code>
  <div id="pins"></div>
  <p>The comparison holds readiness and capacity fixed at each recorded admission.
     A changed worker request leaves its result open. A delayed admission leaves the next start time,
     queue order and outcome open. No work runs here.</p>
</details></main>
<script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
#choices button[aria-pressed=true] {color:white;background:var(--teal);border-color:var(--teal)}
#choices {max-width:100%}
#choices button, #list button, article button {overflow-wrap:anywhere}
#totals {grid-template-columns:repeat(6,minmax(0,1fr))}
#totals button {padding:9px 12px}
.dependent {--tone:#60429a;--tint:#f1ebfb}
select {font:inherit;color:inherit;background:white;border:1px solid var(--edge);border-radius:6px;padding:6px;max-width:100%}
#list small {display:block;margin-bottom:4px}
#list .tag {margin-right:6px}
#alert {color:#a13711}
h3 {font-size:14px;font-weight:650;margin:14px 0 6px}
article dl {grid-template-columns:126px minmax(0,1fr)}
article button {text-align:left;max-width:100%;font-weight:500;color:var(--teal);font-size:13px;padding:6px 8px}
#job .edge {border-left:3px solid #b6d2cc;padding:2px 0 2px 10px;margin:8px 0}
.edge small {display:block;margin:4px 0}
.edge.later {border-color:#b16d39}
article .links {max-height:192px;overflow:auto;scrollbar-width:thin}
.links button {display:block;margin:4px 0}
article .source {font-size:12px}
#command {user-select:all;cursor:text}
@media(max-width:780px){
  .bar {min-height:46px;font-size:12px}
  #coverage {font-size:13px}
  #edit {padding:10px;margin:10px 0}
  #totals {grid-template-columns:repeat(3,minmax(0,1fr))}
  #totals button {padding:6px}
  .toolbar {margin:9px 0}
  #job {grid-row:1}
  #list {max-height:40vh}
  article dl {grid-template-columns:92px minmax(0,1fr)}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id);
const {revision,historySha256,schedulerSha256,timeReportSha256,timeUnexpected,total,promotion,evidence,variants,focus,incomplete=[]}=JSON.parse(el("report").textContent);
const labels={total:"All jobs",preserved:"Preserved",intended:"Intended",unexpected:"Unexpected",dependent:"Dependent",unknown:"Unknown"};
const box=el("job"), num=n=>n.toLocaleString("en-US");
const statusOf=id=>evidence[id]?.status ?? "unknown";
const changed=t=>t?.outcome==="intended" || t?.outcome==="unexpected";
let current, rows, outcomes, filter="total";
function add(parent,tag,text,cls) {
  const node=document.createElement(tag);
  if(text!=null)node.textContent=text;
  if(cls)node.className=cls;
  parent.append(node);
  return node;
}
function pin(parent,label,value) {
  if(value==null)return;
  add(parent,"small",label);
  add(parent,"code",value,"source");
}
function fields(parent,values){
  const dl=add(parent,"dl");
  for(const [name,value] of Object.entries(values)){
    if(value==null)continue;
    add(dl,"dt",name);
    add(dl,"dd",value);
  }
}
function link(parent,id,label){
  const b=add(parent,"button",label+" · "+id);
  if(!Object.hasOwn(evidence,id))b.disabled=true;
  b.onclick=()=>jump(id);
}
function links(title,ids){
  if(!ids.length)return;
  add(box,"h3",title+" · "+num(ids.length));
  const list=add(box,"div",null,"links");
  for(const id of ids)link(list,id,labels[outcomes.get(id)?.outcome] ?? "Original job");
}
function relationships(id,r) {
  if(r?.needs.length){
    add(box,"h3","Prerequisites · "+(r.requiresCollection?"Collection required":"Pass required"));
    for(const need of r.needs){
      const edge=add(box,"div",null,"edge "+need.collection);
      if(need.by && need.by!==need.job)link(edge,need.job,"Requested");
      link(edge,need.by ?? need.job,need.by ? (need.by===need.job ? "Matched" : "Superseded by") : "Requested");
      const offset=need.seconds==null?"":num(Math.abs(need.seconds))+" s ";
      add(edge,"small",need.collection==="unknown" ? "Collection order unknown" :
        "Collected "+offset+(need.collection==="later" ? "after" : "before")+" admission");
    }
  }
  if(r)links("Blocked by",r.blockedBy);
  links("Downstream jobs left open",rows.filter(x=>x.blockedBy.includes(id)).map(x=>x.id));
  links("Direct consumers",rows.filter(x=>x.needs.some(n=>n.by===id || n.job===id) &&
      !x.blockedBy.includes(id)).map(x=>x.id));
}
function timing(f,r){
  const t=f.time;
  if(!t)return;
  add(box,"h3","Time proposal · "+labels[t.outcome]);
  if(changed(t) && r && r.outcome!=="preserved")
    add(box,"div","This time change lacks a supported admission on the selected branch.","notice alert");
  if(t.reason)add(box,"p",t.reason);
  const warning=b=>b==null?"unknown":b?"on":"off";
  const limit=n=>n==null?"unknown":num(n)+" s";
  fields(box,{"Stall limit":t.before?.timeout!=null || t.after?.timeout!=null ?
    limit(t.before?.timeout)+" → "+limit(t.after?.timeout) : null,
    "Warning":t.before?.warning!=null || t.after?.warning!=null ?
    warning(t.before?.warning)+" → "+warning(t.after?.warning) : null});
  if(t.open)add(box,"p","The proposed worker request changed. Its result cannot support later jobs.");
  if(t.unconfirmed)add(box,"p","Insufficient evidence to compare the worker requests.");
}
function records(f){
  add(box,"h3","Original run");
  if(incomplete.includes(f.id))add(box,"p","Incomplete result evidence. This job cannot supply a pass.","notice alert");
  const w=f.worker;
  fields(box,{"Brief":f.lineage?.brief ?? "No linked brief","Run":f.run,
    "Admission":f.admittedAt ?? "Unknown","Start":f.startedAt,"Finish":f.finishedAt,
    "Collection":f.collectedAt ?? "Unknown","Result":statusOf(f.id)+(f.wall==null?"":" · "+num(f.wall)+" s"),
    "Readiness checks":f.readiness,"Workers":w?.workers,"Isolation":w?.isolation});
  const details=add(box,"details");
  add(details,"summary","Queue, worker and source evidence");
  if(f.lineage)for(const e of f.lineage.events)
    pin(details,"#"+e.sequence+" · "+e.action+" · "+e.time,e.locator+"\nSHA-256 "+e.sha256);
  if(w){
    fields(details,{"Runner CPUs":w.cpus,"Memory budget":w.memoryBudgetBytes==null?null:num(w.memoryBudgetBytes)+" bytes",
      "Job CPUs":w.jobCpus,"Job memory":w.jobMemoryBytes==null?null:num(w.jobMemoryBytes)+" bytes",
      "Stall limit":f.timeout==null?null:num(f.timeout)+" s"});
    pin(details,"Runner group · opaque host and process identifier",w.group);
    if(w.assignment){
      const a=w.assignment;
      pin(details,"Runner instance",a.instance);
      fields(details,{"Claim sequence":a.sequence,"Active claims":a.active.join(", ") || "None",
                      "Reserved foreground slot":a.early?"Yes":"No"});
    }
  }else add(details,"p","Worker identity unavailable.");
  pin(details,"Attempt",f.attempt);
  pin(details,"Worker revision",f.runnerCommit);
  pin(details,"Worker code digest",f.runnerDigest);
  pin(details,"Job source revision",f.sourceCommit);
  for(const s of f.sources)pin(details,s.path,s.sha256);
  const promoted=add(box,"details");
  add(promoted,"summary","Local promotion · "+(!promotion?"not checked":f.promoted?"job files match":"no exact match"));
  if(!promotion){add(promoted,"p","No promotion receipt was supplied.");return;}
  add(promoted,"p",f.queueMatched?"The launch evidence also matches.":"No matching launch evidence was established.");
  add(promoted,"p","The import checked a local annotated tag. This does not establish current remote publication or authenticate the worker.");
  fields(promoted,{"Default run":promotion.defaultRun});
  pin(promoted,"Promoted commit",promotion.commit);
  pin(promoted,"Tag object",promotion.tagObject);
  pin(promoted,"Tree",promotion.tree);
}
function inspect(id){
  current=id;
  box.replaceChildren();
  for(const b of el("list").children)b.setAttribute("aria-pressed",b.value===id);
  if(!id){add(box,"p","No matching jobs. Try another filter.");return;}
  const f=evidence[id],r=outcomes.get(id);
  const line=add(box,"div",null,"line");
  add(line,"span",r ? labels[r.outcome] : "Prerequisite only","tag "+(r?.outcome ?? "unknown"));
  add(line,"small",[f.purpose,"Historical result · "+statusOf(id)].filter(Boolean).join(" · "));
  add(box,"h2",id);
  for(const msg of r?.violations ?? [])add(box,"div",msg,"notice alert");
  if(r)add(box,"div",r.reason,"notice "+r.outcome);
  else add(box,"p","This job supplies evidence for a consumer. Its own admission is outside the comparison.");
  relationships(id,r);
  timing(f,r);
  records(f);
}
function show(pick,external=false){
  const q=el("search").value.trim().toLowerCase(), status=el("status").value;
  const list=el("list");
  list.replaceChildren();
  const matches=rows.filter(r=>(filter==="total" || r.outcome===filter) && (!status || status===statusOf(r.id)) &&
    (!q || [r.id,evidence[r.id].run,evidence[r.id].lineage?.brief].some(s=>s?.toLowerCase().includes(q))));
  for(const r of matches){
    const f=evidence[r.id];
    const b=add(list,"button");
    b.value=r.id;
    const info=add(b,"small");
    add(info,"span",labels[r.outcome],"tag "+r.outcome);
    info.append(statusOf(r.id));
    if(r.violations?.length)add(info,"span","Violation","tag alert");
    if(f.lineage)add(b,"small",f.lineage.brief);
    add(b,"code",r.id);
    b.onclick=()=>{inspect(r.id);if(matchMedia("(max-width:780px)").matches)box.focus();};
  }
  el("count").textContent=num(matches.length)+" of "+num(rows.length)+" jobs";
  for(const b of el("totals").children)b.setAttribute("aria-pressed",b.className===filter);
  inspect((external && Object.hasOwn(evidence,pick)) || matches.some(r=>r.id===pick) ? pick : matches[0]?.id);
  list.scrollTop=list.querySelector("[aria-pressed=true]")?.offsetTop ?? 0;
}
function reset(){
  filter="total";
  el("search").value=el("status").value="";
}
function jump(id){
  reset();
  show(id,true);
  box.focus();
}
function choose(v){
  const s=v.summary;
  rows=v.rows;
  outcomes=new Map(rows.map(r=>[r.id,r]));
  for(const b of el("choices").children)b.setAttribute("aria-pressed",variants[b.value]===v);
  el("coverage").textContent=num(s.total)+" of "+num(total)+" jobs have job prerequisites";
  const p=v.policy;
  el("scope").textContent=p.collectBefore ?
    "Require collected passes for "+(p.collectBefore==="all"?"all":p.collectBefore)+" jobs"+
    (p.at?" from "+evidence[p.at].admittedAt:"")+". Intended changes · "+(p.allow.join(", ") || "none") :
    "Accept staged or collected passes. Readiness and worker capacity stay fixed.";
  el("exceptions").replaceChildren();
  for(const id of p.keep)link(el("exceptions"),id,"Keep original");
  el("impact").textContent="Historical passes on changed or dependent jobs · "+num(s.passes)+
    (timeReportSha256?"   /   Unsupported time changes · "+num(s.lost):"")+
    (timeUnexpected?"   /   Surprises in time review · "+num(timeUnexpected):"");
  el("lost").hidden=!timeReportSha256;
  for(const b of el("totals").children)b.querySelector("strong").textContent=num(s[b.className]);
  const alerts=rows.filter(r=>r.violations?.length);
  el("alert").hidden=!alerts.length;
  el("alert").textContent="Violations on "+num(alerts.length)+" jobs →";
  el("alert").onclick=()=>jump(alerts[0].id);
  el("first").disabled=!s.first;
  el("first").onclick=()=>jump(s.first);
  el("lost").disabled=!s.firstLost;
  el("lost").onclick=()=>jump(s.firstLost);
  el("command").textContent=v.command;
  el("pins").replaceChildren();
  pin(el("pins"),"Git commit",revision);
  pin(el("pins"),"History SHA-256",historySha256);
  pin(el("pins"),"Scheduler SHA-256",schedulerSha256);
  pin(el("pins"),"Time report SHA-256",timeReportSha256);
  pin(el("pins"),"Report SHA-256",v.reportSha256);
  reset();
  show(current ?? focus ?? s.first ?? alerts[0]?.id,true);
}
el("rev").textContent=revision.slice(0,12);
for(const [i,v] of variants.entries()){
  const b=add(el("choices"),"button",v.label);
  b.value=i;
  b.onclick=()=>choose(v);
}
for(const [key,label] of Object.entries(labels)){
  const b=add(el("totals"),"button",null,key);
  add(b,"span",label);
  add(b,"strong");
  b.onclick=()=>{filter=key;show(current);};
}
add(el("status"),"option","All results").value="";
for(const status of [...new Set(variants[0].rows.map(r=>statusOf(r.id)))].sort())
  add(el("status"),"option",status);
el("search").oninput=el("status").onchange=()=>show(current);
choose(variants[0]);
"""
