"""One private phase report. The browser groups decisions and displays their evidence."""
from base64 import b64encode
from hashlib import sha256
import json

from .page import STYLE


def render(report, sha):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"
    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    payload = json.dumps(report, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Proof phase review · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private phase review <code id="rev"></code></div></header>
<main class="wrap">
<div class="headline"><h1 id="proposal"></h1><span id="coverage"></span></div>
<p id="intent"></p>
<div id="totals" role="group" aria-label="Filter phase decisions"></div>
<div class="toolbar"><small id="count" aria-live="polite"></small><button id="first">First change →</button></div>
<div class="review">
<section id="catalog" aria-label="Generations"><input type="search" placeholder="Find a project, run or generation"
  aria-label="Find a project, run or generation" id="search" autocomplete="off" spellcheck="false"><div id="list"></div></section>
<article id="job" tabindex="-1" aria-label="Phase decisions"></article>
</div>
<details><summary>Evidence and scope</summary>
<p>Each generation follows its recorded phase order. A change cuts off later decisions within that generation.
An unknown phase has incomplete evidence. A historical finish records a factory event. The full conversation and provider response are unavailable.</p>
<p>This local page displays the original report. Reproduce it from the pinned Git history with the same proposal to check its digest.</p>
<code class="source">{sha}</code></details></main>
<script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
.fresh {--tone:#9a410b;--tint:#fff0d9}
.dependent {--tone:#5e4993;--tint:#f0ebfc}
h2 {font:650 21px/1.3 system-ui;margin:0}
#list {margin-top:12px}
#list button small {display:block;margin-top:4px}
.flow {display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:14px 0}
.flow button {text-align:left;padding:12px 9px;color:var(--tone);background:var(--tint);min-width:0;overflow-wrap:anywhere}
.flow button[aria-pressed=true] {border-color:var(--tone);box-shadow:inset 0 -3px var(--tone)}
.flow strong {display:block;font-size:14px;margin-bottom:5px}
.flow small {display:block;color:inherit}
#job .source {font-size:12px}
@media(max-width:780px) {
  #job {grid-row:1}
  #list {max-height:32vh}
  .bar {min-height:48px}
  .bar code {margin-left:0}
}
@media(max-width:520px){.flow button {padding:9px 5px}.flow small {font-size:11px}dl {grid-template-columns:92px 1fr}}
"""


SCRIPT = r"""
"use strict";
const el = id => document.getElementById(id);
const report = JSON.parse(el("report").textContent);
const {rows, summary, replacementBriefSha256:replacement} = report;
const labels = {total:"All phases",preserved:"Preserved",fresh:"Needs work",dependent:"Dependent",unknown:"Unknown"};
const stages = {generate:"Generate",setup:"Setup",domain:"Domain"};
const generations = new Map();
for (const row of rows) {
  if (!generations.has(row.generation)) generations.set(row.generation, []);
  generations.get(row.generation).push(row);
}
const project = row => row.case.split("/").slice(2,4).join("/") + " #" + row.case.split("/")[4];
const selected = rows.find(r => r.outcome === "fresh") ?? rows.find(r => r.generation === report.generation) ??
  rows.find(r => r.outcome === "preserved") ?? rows[0];
const target = selected.generation;
let filter = "total";
const buttons = new Map();
function add(root, tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  root.append(node);
  return node;
}
el("rev").textContent = report.revision.slice(0,12);
el("proposal").textContent = replacement ? "Review an edited brief" : report.stage ?
  stages[report.stage] + " at " + report.effort + " effort" : "Recorded phase decisions";
el("coverage").textContent = rows.length + " launches across " + generations.size + " generations";
el("intent").textContent = summary.invocations + " invocation choices reproduced · " + summary.keptPlans +
  " launches linked to earlier plans · " + summary.tasks + " task links checked · " + summary.finishes + " historical finishes still linked";
function inspect(group, pick) {
  const box = el("job");
  box.replaceChildren();
  if (!group) {add(box,"p","No matching generations. Try another filter.");return;}
  for (const [key,b] of buttons) b.setAttribute("aria-pressed",key === group[0].generation);
  const row = pick ?? group.find(r=>r.outcome===filter) ?? group.find(r=>r.outcome==="fresh") ?? group[0];
  add(box,"h2",project(row));
  add(box,"p",row.case.split("/assessments/")[1] ?? "Original comparison");
  const flow = add(box,"div",null,"flow");
  for (const r of group) {
    const button = add(flow,"button",null,r.outcome);
    add(button,"strong",stages[r.stage]);
    add(button,"small",labels[r.outcome]);
    button.setAttribute("aria-pressed",r===row);
    button.onclick=()=>{inspect(group,r);box.querySelector(".flow [aria-pressed=true]").focus({preventScroll:true});};
  }
  const explanations = {
    unknown:row.briefChanged===false?"Frozen bytes match. Other launch inputs remain unknown.":"Cannot compare this launch · " + row.gap,
    preserved:row.historicalFinish ? "The recorded inputs match. A historical finish is linked." : "The recorded inputs match. No finish is recorded.",
    dependent:"The preceding decision needs evidence. No proposed launch or finish can be inferred.",
    fresh:(replacement ? "The brief changed." : "The effort setting changed.") + " The historical finish cannot answer this request."
  };
  add(box,"div",explanations[row.outcome]+(row.briefChanged?" Only the brief is comparable.":""),"notice " + row.outcome);
  const data=add(box,"dl");
  function field(k,v){add(data,"dt",k);add(data,"dd",v);}
  field("Run",row.run);
  if(row.blockedBy) field("Next evidence","New work on the earlier phase");
  if(row.outcome==="fresh") field("Next evidence","A new " + stages[row.stage].toLowerCase() + " run");
  if (row.blockedBy) field("Depends on",row.blockedBy);
  if (row.invocation) {
    field("Recorded",row.invocation.client+" · "+row.invocation.model+" · "+row.invocation.effort);
    if (row.proposed && row.proposed.effort!==row.invocation.effort) field("Proposed effort",row.proposed.effort);
  }
  field("Finish",row.historicalFinish ? "Historical only" : row.finish ? "Excluded" : "Absent");
  if(row.plan) field("Launch plan",row.plan.split("/").slice(-1)[0]);
  if(row.handoffRevision && row.handoffRevision !== report.revision)
    field("Recovered handoff",row.handoffRevision);
  const details=add(box,"details");
  add(details,"summary","Phase inputs and source records");
  for (const [k,v] of Object.entries({"Generation":row.generation,"Tool revision":row.toolRevision,
      "Recorded input":row.before,"Proposed input":row.after,"Start":row.start,"Effort receipt":row.effortReceipt,
      "Frozen brief":row.brief,"Original brief digest":row.briefSha256,
      "Replacement brief digest":row.outcome==="fresh" && replacement,"Launch plan":row.plan,
      "Launch plan revision":row.planRevision,"Launch plan digest":row.planSha256,
      "Queue choice digest":row.launchChoice,"Handoff digest":row.handoffSha256,"Linked finish":row.historicalFinish})) {
    if(v){add(details,"small",k);add(details,"code",v,"source");}
  }
  if (row.tasks) {
    const tasks=add(box,"details");
    add(tasks,"summary",row.tasks.length+" original setup task receipts");
    for(const task of row.tasks){add(tasks,"strong",task.job);add(tasks,"code",task.sha256,"source");}
  }
}
function show(focus) {
  const q=el("search").value.trim().toLowerCase();
  const list=el("list");
  buttons.clear();
  list.replaceChildren();
  for (const [key,group] of generations) {
    if(filter!=="total" && !group.some(r=>r.outcome===filter))continue;
    if(q && !group.some(r=>[key,project(r),r.case,r.run].some(v=>v.toLowerCase().includes(q))))continue;
    const b=add(list,"button",project(group[0]));
    buttons.set(key,b);
    add(b,"small",key.slice(0,12)+" · "+group.map(r=>labels[r.outcome]).join(" → "));
    b.onclick=()=>{inspect(group);if(matchMedia("(max-width:780px)").matches)el("job").focus();};
  }
  el("count").textContent=buttons.size+" matching generations · showing all recorded stages for each";
  for(const b of el("totals").children)b.setAttribute("aria-pressed",b.className===filter);
  const choice=buttons.has(focus) ? focus : buttons.keys().next().value;
  inspect(generations.get(choice),choice===focus ? selected : undefined);
  if(choice)list.scrollTop=buttons.get(choice).offsetTop;
}
for(const [key,label] of Object.entries(labels)){
  const b=add(el("totals"),"button",null,key);
  add(b,"span",label);
  add(b,"strong",key==="total" ? rows.length : summary.counts[key] ?? 0);
  b.onclick=()=>{filter=key;show();};
}
el("first").disabled=!summary.first;
el("first").onclick=()=>{filter="total";el("search").value="";show(target);el("job").focus();};
el("search").oninput=()=>show();
show(target);
"""
