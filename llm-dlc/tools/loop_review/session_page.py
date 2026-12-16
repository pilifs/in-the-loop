"""Display precomputed handover comparisons. Only the offline reader runs the rule."""
from base64 import b64encode
from hashlib import sha256
import json

from . import digest, encode
from .page import STYLE


def render(report, sha, case, alternatives):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    data = dict(report, reportSha256=sha, case=case, alternatives=[dict(v) for v in alternatives])
    # Keep exact bytes and pins from Python. A browser selects a complete check.
    for variant in (data, *data["alternatives"]):
        raw = encode(variant.pop("case"))
        variant.update(caseText=raw.decode("ascii"), caseSha256=digest(raw))
    payload = json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Session handovers · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="rev"></code></div></header>
<noscript>This local file needs JavaScript to display the comparisons.</noscript>
<main class="wrap">
<div class="headline"><h1>Session handovers</h1><span id="coverage"></span></div>
<section id="edit" aria-label="Compare policies">
  <div class="line"><strong>Compaction threshold</strong><div id="choices" class="actions"></div></div>
  <p id="scope" role="status"></p>
</section>
<div id="totals" role="group" aria-label="Filter starts"></div>
<section id="linked" aria-label="Jobs linked to a single start" hidden></section>
<div class="toolbar"><small id="count" aria-live="polite"></small>
  <div class="actions"><button id="save">Save regression case</button><button id="first">First change →</button></div>
</div>
<div class="review">
  <section id="catalog" aria-label="Recorded starts">
    <input type="search" placeholder="Find an event, run or brief" aria-label="Find an event, run or brief"
           id="search" autocomplete="off" spellcheck="false">
    <div id="list"></div>
  </section>
  <article id="job" tabindex="-1" aria-label="Selected decision"></article>
</div>
<details><summary>Reproduce this comparison offline</summary>
  <p>Each option shows a separate replay of the same history. Run this command beside the reader and history file to check the selected report against its pin.</p>
  <code class="source" id="command" tabindex="0"></code>
  <p>Save this comparison as a regression case. To check it on another version of the reader, run the following command with the downloaded file.</p>
  <code class="source" id="caseCommand" tabindex="0"></code>
  <div id="pins"></div>
  <p>The watcher recorded these starts. A matching action establishes a handover choice only.
  No agent ran during replay. These records cannot establish a model response or a successful compaction.</p>
</details></main>
<script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
.bar code {margin-left:auto}
#choices button[aria-pressed=true] {color:white;background:#006d65;border-color:#006d65}
#choices {max-width:100%}
#totals {grid-template-columns:repeat(6,minmax(0,1fr))}
#totals button {padding:9px 12px}
.dependent {--tone:#60429a;--tint:#f1ebfb}
#list {margin-top:10px}
#list small {display:block;margin-bottom:4px}
#list button {overflow-wrap:anywhere}
#list .tag {margin-right:6px}
h2 {font:650 21px/1.25 system-ui;letter-spacing:-.02em}
h3 {font-size:14px;font-weight:650;margin:16px 0 7px}
article .actions {max-height:134px;overflow:auto;margin:6px 0}
.actions button {font-variant-numeric:tabular-nums}
article .actions button {background:var(--tint);color:var(--tone);border-color:transparent}
article .actions button:hover {border-color:currentColor}
#linked {margin-top:12px;border:1px solid var(--edge);background:white;border-radius:10px;padding:10px 12px}
#linked .actions {gap:4px}
#linked {overflow-wrap:anywhere}
#linked .source {font-size:12px}
#linked button {padding:5px 8px}
#linked button[aria-pressed=true] {color:white;background:#0f4847}
#linked .line + .line {margin-top:6px}
#linked details {margin-top:6px;padding-top:6px}
#linked p {margin-bottom:0}
#lost {color:#a13711}
#observations {max-height:285px;overflow:auto;scrollbar-width:thin}
#observations .source {margin:4px 0 8px;padding:7px;font-size:12px}
#observations .source.alert {background:var(--tint);color:var(--tone);border-left:3px solid currentColor}
#observations .source.alert small {color:inherit}
#command,#caseCommand {user-select:all;cursor:text}
.toolbar {flex-wrap:wrap;gap:8px}
@media(max-width:780px){
  .bar {min-height:46px;font-size:12px}
  #coverage {font-size:13px}
  #edit {padding:10px;margin:10px 0}
  #totals {grid-template-columns:repeat(3,minmax(0,1fr))}
  #totals button {padding:6px}
  .toolbar {margin:9px 0}
  #job {grid-row:1}
  #list {max-height:40vh}
  h2 {font-size:18px}
  dl {grid-template-columns:92px 1fr}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id);
const base=JSON.parse(el("report").textContent);
const variants=[base,...base.alternatives];
const labels={total:"All starts",preserved:"Preserved",intended:"Intended",unexpected:"Unexpected",dependent:"Dependent",unknown:"Unknown"};
const names={review:"Review",domain:"Domain",all:"Domain and review"};
const action={"nothing":"No action","compact-first":"Compact first","new-session":"Start a new session"};
const num=n=>n.toLocaleString("en-US");
const event=r=>"#"+r.sequence+" · "+(r.phase ?? "unlabelled");
const changed=r=>r.outcome==="intended" || r.outcome==="unexpected";
const box=el("job");
let rows, summary, current, jobs, jobFilter, filter="total";
function add(parent, tag, text, cls) {
  const node=document.createElement(tag);
  if(text!=null)node.textContent=text;
  if(cls)node.className=cls;
  parent.append(node);
  return node;
}
function evidence(parent, values) {
  for(const [label,value] of Object.entries(values)) {
    if(value==null)continue;
    add(parent,"small",label);
    add(parent,"code",value,"source");
  }
}
function links(title, items) {
  if(!items.length)return;
  add(box,"h3",title);
  const group=add(box,"div",null,"actions");
  for(const r of items) {
    const b=add(group,"button",event(r),r.outcome);
    b.title=r.run+" · "+labels[r.outcome];
    b.setAttribute("aria-label",b.textContent+" · "+b.title);
    b.onclick=()=>jump(r.sequence);
  }
}
const contextLabels={blocked:"Blocked",unassessed:"Unassessed",available:"Available"};
const groupFor=r=>jobs?.groups[r.sequence];
const lostHere=r=>groupFor(r)?.outcome==="blocked" && groupFor(r).items.some(changed);
function jobOverview(attached) {
  jobs=attached;
  jobFilter=null;
  const panel=el("linked");
  panel.replaceChildren();
  panel.hidden=!jobs;
  el("save").textContent=jobs ? "Save session case only" : "Save regression case";
  if(!jobs)return;
  const top=add(panel,"div",null,"line");
  add(top,"strong",num(jobs.linked)+" of "+num(jobs.total)+" jobs linked to one start");
  const controls=add(top,"div",null,"actions");
  for(const [kind,name] of Object.entries(contextLabels)){
    const b=add(controls,"button",num(jobs[kind])+" "+name.toLowerCase());
    b.value=kind;
    b.disabled=!jobs[kind];
    b.onclick=()=>{jobFilter=jobFilter===kind ? null : kind;filter="total";el("search").value="";show(current);};
  }
  const line=add(panel,"div",null,"line");
  add(line,"small",num(jobs.changed)+" linked time "+(jobs.changed===1 ? "change" : "changes")+" · "+num(jobs.lost)+" without supporting context after this fork");
  const first=rows.find(lostHere);
  if(first) {
    const b=add(line,"button","Open affected start #"+first.sequence+" →");
    b.id="lost";
    b.onclick=()=>jump(first.sequence);
  }
  const scope=add(panel,"details");
  add(scope,"summary","Which jobs can be compared?");
  add(scope,"p",num(jobs.unlinked)+" jobs without a matching start · "+num(jobs.repeated)+
    " linked to repeated starts · "+num(jobs.preparation)+" linked to preparation · "+num(jobs.later)+" after this range.");
  add(scope,"p",num(jobs.assessed)+" time decisions assessed on unchanged handovers. "+
    num(jobs.openPasses)+" of the blocked jobs passed historically.");
  evidence(scope,{"Time report SHA-256":jobs.reportSha256,"Job history SHA-256":jobs.historySha256});
  add(scope,"p","A handover change blocks later use of a linked job. An unassessed start lacks a comparable handover. "+
    "An available start preserves the handover. Worker outcomes belong to the original history. Saved cases cover session decisions only.");
  el("search").placeholder="Find an event, run, brief or job";
  el("search").setAttribute("aria-label",el("search").placeholder);
}
function observations(r) {
  const group=groupFor(r);
  if(!group)return;
  const items=group.items;
  add(box,"h3","Linked jobs · "+items.length+" · "+contextLabels[group.outcome]);
  add(box,"p",group.outcome==="blocked" ? "This fork cannot reuse these observations." :
    group.outcome==="unassessed" ? "The handover evidence is insufficient to carry these observations forward." :
    "The handover preserves the context for these historical comparisons.");
  const list=add(box,"div",null,"observations");
  list.id="observations";
  list.tabIndex=0;
  for(const item of [...items].sort((a,b)=>Number(changed(b))-Number(changed(a)))){
    const lost=group.outcome==="blocked" && changed(item);
    const card=add(list,"code",item.id,lost ? "source alert" : "source");
    if(lost)add(card,"strong"," · Time decision lost its supporting context");
    add(card,"small","Historical status · "+(item.status ?? "unknown")+" · Time comparison · "+labels[item.outcome]);
    if(item.reason)add(card,"small",item.reason);
    if(item.before.timeout!=null)add(card,"small","Original time review · stall threshold "+
      num(item.before.timeout)+" → "+num(item.after.timeout)+" seconds");
    if(item.ratio!=null && item.before.warning!=null)add(card,"small",num(item.ratio)+
      "× estimate · warning "+(item.before.warning?"on":"off")+" → "+
      (item.after.warning==null?"unknown":item.after.warning?"on":"off"));
    if(item.open)add(card,"small","Changed worker request. The outcome remains unknown.");
  }
}
function inspect(r) {
  current=r?.sequence;
  box.replaceChildren();
  for(const b of el("list").children)b.setAttribute("aria-pressed",Number(b.value)===current);
  if(!r){add(box,"p","No matching starts. Try another filter.");return;}
  const line=add(box,"div",null,"line");
  add(line,"span",labels[r.outcome],"tag "+r.outcome);
  add(line,"small","Event "+event(r));
  add(box,"h2",r.brief);
  const h=r.handover;
  const proposed=r.proposed===null ? "Unresolved" : action[r.proposed];
  const message=changed(r) ? action[h.did]+" → "+proposed+". This change needs a fresh run." :
    r.outcome==="dependent" ? "The earlier change leaves this start unresolved." :
    r.outcome==="preserved" ? "The recorded action is preserved." : "No comparable handover decision.";
  add(box,"div",message,"notice "+r.outcome);
  if(r.reason && !changed(r))add(box,"p",r.reason);
  if(r.blockedBy)links("Trace back to #"+r.blockedBy,rows.filter(s=>s.sequence===r.blockedBy || s.sequence===r.via));
  const dl=add(box,"dl");
  function field(k,v){add(dl,"dt",k);add(dl,"dd",v);}
  if(h) {
    field("Past context",h.compactedSince ? "Compacted after the last model call" :
          h.contextTokens==null ? "No token count" : num(h.contextTokens)+" tokens");
    field("Original rule",h.setting+" · "+num(h.threshold)+" tokens");
    field("Recorded",action[h.did]);
    field("Proposed",proposed);
  }
  field("Run",r.run);
  if(r.session)field("Session",r.session.slice(0,12));
  if(r.time)field("Time",r.time);
  const dependents=rows.filter(s=>s.blockedBy===r.sequence);
  if(dependents.length)links("Later starts left open · "+dependents.length,dependents);
  else links("Directly dependent starts",rows.filter(s=>s.via===r.sequence));
  observations(r);
  const evidenceBox=add(box,"details");
  add(evidenceBox,"summary","Original queue event and session");
  evidence(evidenceBox,{"Source":r.locator,"Event SHA-256":r.sha256,"Session digest":r.session,
    "Prior session":h && h.session!==r.session ? h.session : null,"Forked from":r.forkOf});
}
function show(pick) {
  const q=el("search").value.trim().toLowerCase();
  const list=el("list");
  list.replaceChildren();
  const matches=rows.filter(r=>(filter==="total" || r.outcome===filter) &&
    (!jobFilter || groupFor(r)?.outcome===jobFilter) &&
    (!q || [event(r),r.run,r.brief,r.session].some(v=>v?.toLowerCase().includes(q)) ||
     groupFor(r)?.items.some(item=>item.id.toLowerCase().includes(q))));
  const selected=matches.find(r=>r.sequence===pick) ?? matches[0];
  for(const r of matches) {
    const b=add(list,"button");
    b.value=r.sequence;
    const info=add(b,"small");
    add(info,"span",labels[r.outcome],"tag "+r.outcome);
    info.append(event(r));
    const group=groupFor(r);
    if(group)info.append(" · "+group.items.length+" "+group.outcome+" job"+(group.items.length===1 ? "" : "s"));
    if(lostHere(r))add(info,"span","Lost context","tag alert");
    b.append(r.run);
    b.onclick=()=>{inspect(r);if(matchMedia("(max-width:780px)").matches)box.focus();};
  }
  inspect(selected);
  list.scrollTop=list.querySelector("[aria-pressed=true]")?.offsetTop ?? 0;
  el("count").textContent=num(matches.length)+" of "+num(rows.length)+" starts";
  for(const b of el("totals").children)b.setAttribute("aria-pressed",b.className===filter && !jobFilter);
  for(const b of el("linked").querySelectorAll(".actions button"))b.setAttribute("aria-pressed",b.value===jobFilter);
}
function jump(sequence) {
  jobFilter=null;
  filter="total";
  el("search").value="";
  show(sequence);
  box.focus();
}
function choose(variant) {
  const {policy:p,reportSha256}=variant;
  summary=variant.summary;
  const edits=new Map((variant.changes ?? []).map(r=>[r.sequence,r]));
  rows=base.rows.map(r=>edits.has(r.sequence) ? {...r,...edits.get(r.sequence)} : r);
  jobOverview(variant.jobs);
  for(const b of el("choices").children)b.setAttribute("aria-pressed",variants[b.value]===variant);
  el("scope").textContent=p.threshold==null ? "Original settings at each start. No policy change." :
    names[p.phase]+" from event #"+p.at+" · Declared intent · "+(p.allow.map(k=>names[k]).join(", ") || "none")+
    " · "+num(summary.withheld)+" later handovers unresolved";
  el("coverage").textContent=num(summary.matched)+" handovers reproduced through event #"+base.through;
  el("first").disabled=!summary.first;
  for(const b of el("totals").children)b.querySelector("strong").textContent=num(summary[b.className]);
  const proposal=p.threshold==null ? "" : " --threshold "+p.threshold+" --phase "+p.phase+" --at "+p.at+
    p.allow.map(k=>" --allow "+k).join("");
  el("command").textContent="python3 -I -S reader.pyz sessions starts.loop --through "+base.through+proposal+
    (jobs ? " --jobs factory.loop time.json" : "")+" --expect "+reportSha256;
  const filename="handover-"+variant.caseSha256.slice(0,12)+".json";
  el("caseCommand").textContent="python3 -I -S reader.pyz check-sessions "+filename+
    " --history starts.loop --expect "+variant.caseSha256;
  el("save").onclick=()=>{
    const url=URL.createObjectURL(new Blob([variant.caseText+"\n"],{type:"application/json"}));
    const a=document.createElement("a");
    a.href=url;
    a.download=filename;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  el("pins").replaceChildren();
  evidence(el("pins"),{"Git commit":base.revision,"History SHA-256":base.historySha256,
    "Engine SHA-256":base.code?.engine,"Handover rule SHA-256":base.code?.rule,
    "State SHA-256":variant.stateSha256,"Report SHA-256":reportSha256});
  filter="total";
  el("search").value="";
  show(summary.first ?? current ?? rows.find(r=>r.handover && r.handover.did!=="nothing")?.sequence ??
       rows.find(r=>r.handover)?.sequence);
}
el("rev").textContent=base.revision.slice(0,12);
for(const [index,variant] of variants.entries()){
  const threshold=variant.policy.threshold;
  const b=add(el("choices"),"button",threshold==null ? "Recorded" : num(threshold)+" tokens");
  b.value=index;
  b.onclick=()=>choose(variant);
}
for(const [key,label] of Object.entries(labels)){
  const b=add(el("totals"),"button",null,key);
  add(b,"span",label);
  add(b,"strong");
  b.onclick=()=>{jobFilter=null;filter=key;show(current);};
}
el("search").oninput=()=>show(current);
el("first").onclick=()=>jump(summary.first);
choose(base);
"""
