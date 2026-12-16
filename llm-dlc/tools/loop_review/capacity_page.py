"""Select a complete, precomputed capacity review and follow a job through the alternatives."""
from base64 import b64encode
from hashlib import sha256
import json

from .page import STYLE


def render(views, evidence, variants, initial):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    payload = json.dumps(dict(views=views, evidence=evidence, variants=variants, initial=initial), sort_keys=True,
                         allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Runner capacity · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="rev"></code></div></header>
<noscript>This local file needs JavaScript to display the comparisons.</noscript>
<main class="wrap">
  <div class="headline"><h1>Runner capacity</h1><span id="coverage"></span></div>
  <div class="line"><strong>Compare ceilings</strong><small>— keeps the original limit · Both counts are minimums</small></div>
  <div id="choices" role="group" aria-label="Ceiling alternatives">
    <div class="plan"><span>Plan</span><span>Workers</span><span>CPUs</span><span>GiB</span>
      <span class="key">Conflicts including <b>historical passes</b></span><span>Conflicts</span><b>Passes</b></div>
  </div>
  <section id="edit" role="status">
    <strong id="impact"></strong><p id="scope"></p><p id="source"></p><p id="risk"></p>
    <div id="preservation"><span id="protected"></span> <button id="unconfirmed">First unknown outside scope →</button></div>
  </section>
  <section id="fork" hidden aria-label="Review a counterproposal">
    <div class="line"><strong>Cover demand outside the declared scope</strong>
      <button id="save">Save counterproposal</button></div>
    <p id="why"></p><div class="levels" id="drivers"></div>
    <div id="together" hidden></div>
  </section>
  <details><summary id="unknown"></summary><div id="gaps"></div>
    <p>Each comparison holds other jobs at their recorded occupancy. Missing intervals and reservations can hide conflicts.
    The minimum counts unavoidable conflicts among simultaneous starts once. It can exceed the number of identifiable jobs.
    Later queue order, waiting time and outcomes remain open.</p>
  </details>
  <div class="toolbar">
    <div id="gates" role="group" aria-label="Filter identified conflicts"></div>
    <div><button id="alert" hidden>First violation →</button><button id="outside">Outside scope →</button>
      <button id="tie">First tie →</button><button id="first">First conflict →</button></div>
  </div>
  <div class="review">
    <section id="catalog" aria-label="Jobs and simultaneous starts">
      <input id="search" type="search" aria-label="Find a job or peer" placeholder="Find a job or peer" autocomplete="off">
      <p id="count" role="status"></p><div id="list"></div>
    </section>
    <article id="job" aria-label="Selected admission" tabindex="-1"></article>
  </div>
  <details><summary>Reproduce this plan offline</summary>
    <p>Use a trusted reader, the private history and a report digest obtained separately.</p>
    <code class="source" id="command" tabindex="0"></code><div id="pins"></div>
  </details>
</main><script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
#choices {margin:8px 0 14px;border:1px solid var(--edge);border-radius:10px;background:white;overflow:hidden}
.plan {display:grid;grid-template-columns:1.3fr repeat(3,.52fr) 2fr repeat(2,.6fr);align-items:center;gap:12px;
       width:100%;padding:8px 14px;text-align:right;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
div.plan {color:var(--muted);font-size:12px;background:#edf1f0}
button.plan {border:0;border-top:1px solid var(--edge);border-radius:0;font-weight:500}
.plan :first-child,.key {text-align:left}
.plan b {color:var(--teal)}
.plan[aria-pressed=true] {background:#e2f2ef;box-shadow:inset 4px 0 var(--teal)}
.plan:focus-visible {outline-offset:-3px}
.plan svg {height:12px;width:100%;background:#edf1f0;border-radius:2px}
#fork {margin:14px 0;padding:14px 18px;border-left:4px solid var(--teal);background:white}
#fork p {margin:6px 0 10px}
#drivers button {background:#e6f2ef;color:var(--teal)}
#together button {display:block;margin-top:5px;overflow-wrap:anywhere;white-space:normal;text-align:left}
#alert,#risk {color:#a13711}
#risk:empty {display:none}
#preservation {margin-top:8px;border-top:1px solid var(--edge);padding-top:10px}
#protected {font-size:14px;font-weight:600;margin-right:6px}
#unconfirmed {font-size:13px;margin:4px 0}
#job summary {font:12px/1.55 ui-monospace,monospace;overflow-wrap:anywhere}
#job details {margin-top:8px;padding:8px 0 2px}
#job h3 {font-size:14px;margin:16px 0 6px}
#job table {table-layout:fixed}
#job tr.alert td {color:var(--tone)}
#list small {margin-left:6px}
#count {font-size:12px;margin:10px 0 4px}
#command {user-select:all}
.levels {display:flex;flex-wrap:wrap;gap:6px}
.levels button {padding:5px 8px;background:var(--tint);color:var(--tone);border-color:transparent}
.levels [aria-pressed=true] {border-color:currentColor}
@media(max-width:780px) {
  .bar {min-height:44px;font-size:12px}
  #coverage {font-size:13px}
  .plan {grid-template-columns:minmax(0,2fr) 1.2fr .8fr .8fr 1.22fr .98fr;gap:4px;padding:9px 7px;font-size:12px}
  .plan svg,.key {display:none}
  div.plan {font-size:11px}
  #edit {padding:10px}
  #job {grid-row:1}
  #list {max-height:40vh}
  .toolbar button {padding:6px 7px}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id),num=n=>n==null?"—":n.toLocaleString("en-US",{maximumFractionDigits:6});
const {views,evidence,variants,initial}=JSON.parse(el("report").textContent),box=el("job");
const gates={workers:"Workers",cpus:"CPUs",memoryBytes:"Memory"};
const gib=n=>n==null?"—":num(n/2**30);
const amount=(o,k)=>k==="memoryBytes"?gib(o?.[k]):num(o?.[k]);
const plural=(n,word)=>num(n)+" "+word+(n===1?"":"s");
const conflict=r=>r.outcome==="intended" || r.outcome==="unexpected";
const kind=r=>r.violations?.length?"alert":r.outcome ?? "unknown";
const here=()=>location.hash.slice(1);
let current,selected,gate;
function add(parent,tag,text,cls){
  const node=document.createElement(tag);
  if(text!=null)node.textContent=text;
  if(cls)node.className=cls;
  parent.append(node);
  return node;
}
function pin(parent,label,value){
  if(value==null)return;
  add(parent,"small",label);
  add(parent,"code",value,"source");
}
function reservations(d,capacity){
  const t=add(d,"table"),head=add(t,"tr");
  for(const title of ["Reservation","CPUs","GiB","Available GiB"])add(head,"th",title);
  function demand(label,r){
    const row=add(t,"tr");
    add(row,"th",label);
    for(const n of [num(r.cpus),gib(r.memoryBytes),gib(r.availableBytes)])add(row,"td",n);
  }
  for(const r of capacity.active)demand("Claim "+r.sequence,r);
  for(const [i,r] of capacity.probes.entries())demand(i?"Job + reserve":"Job",r);
  add(d,"p","Physical memory floor · "+gib(capacity.floorBytes)+" GiB. "+
    (capacity.probes.length>1?"Early setup checks the job again with capacity for foreground work. ":"")+
    (capacity.probes.some(r=>r.availableBytes==null)?"The runner skipped the floor check where a sample was unavailable.":""));
  pin(d,"Recorded inputs in bytes",JSON.stringify(capacity));
}
function receipt(id,open=false){
  const f=evidence[id],d=add(box,"details");
  d.open=open;
  add(d,"summary",id+" · "+(f?.status ?? "unknown"));
  if(!f){add(d,"p","No matching receipt.");return;}
  add(d,"p",[f.purpose,num(f.jobCpus)+" CPUs",gib(f.jobMemoryBytes)+" GiB job limit",
      "admitted "+(f.admittedAt ?? "at an unknown time")].join(" · "));
  add(d,"p",(f.startedAt ?? "Unknown start")+" → "+(f.finishedAt ?? "unknown finish"));
  if(id!==selected.id && current.jobs.has(id))add(d,"button","Inspect this job →").onclick=()=>jump(current.jobs.get(id));
  if(f.source)add(d,"p","Runner source · "+f.source+(f.source==="matched"?"":" · This receipt alone cannot establish the charging rule."),
                  f.source==="mismatch"?"notice alert":"");
  if(f.assignment)pin(d,"Assignment",JSON.stringify(f.assignment));
  if(f.capacity)reservations(d,f.capacity);
  pin(d,"Runner revision",f.runnerCommit);
  pin(d,"Runner digest",f.runnerDigest);
}
function inspect(r){
  selected=r;
  box.replaceChildren();
  for(const b of el("list").children)b.setAttribute("aria-pressed",b.item===r);
  if(!r){add(box,"p","No matching job or group. Check coverage and limits above.");return;}
  const group=r.members,original=group?current.jobs.get(group[0])?.original:r.original;
  if(group){
    add(box,"strong","Simultaneous starts · "+r.at);
    add(box,"div","At least "+plural(r.extra,"additional conflict")+" among "+num(group.length)+" starts. "+
        "Historical passes among them · at least "+num(r.passes)+". The order within this second is unknown.","notice flag");
    if(r.unexpected)add(box,"p","Additional conflicts outside scope · at least "+num(r.unexpected));
  }else{
    add(box,"span",r.violations.length?"Baseline violation":r.outcome,"tag "+kind(r));
    add(box,"h2",r.id);
    add(box,"div",r.violations.join(" · ") || r.reason,"notice "+kind(r));
  }
  if(r.required){
    const t=add(box,"table"),head=add(t,"tr");
    for(const title of ["Resource","Original","Ceiling",r.basis==="claim"?"Required":"At least"])add(head,"th",title);
    for(const [k,name] of Object.entries(gates)){
      const row=add(t,"tr",null,r.exceeded?.includes(k)?"alert":"");
      add(row,"th",k==="memoryBytes"?"Memory (GiB)":name);
      for(const o of [original,r.proposed,r.required])add(row,"td",amount(o,k));
    }
    add(box,"p",group?"The last column includes all simultaneous starts and their known peers.":
      r.basis==="claim"?"The runner recorded its active assignments when checking this request.":
      r.basis==="request"?"The request alone sets a lower bound. Other reservations are unknown.":
      "The lower bound includes this request and overlapping jobs. Reservations can exceed job limits.");
  }
  if(group){
    add(box,"h3","Started in the same second");
    for(const id of group)receipt(id);
  }else{
    add(box,"h3","Follow this admission across plans");
    const levels=add(box,"div",null,"levels");
    for(const v of views){
      const row=v.jobs.get(r.id);
      if(!row)continue;
      const button=add(levels,"button",v.label+" · "+(row.violations.length?"violation":row.outcome),kind(row));
      button.setAttribute("aria-pressed",current===v);
      button.onclick=()=>{choose(v,r.id);box.focus();};
    }
    receipt(r.id,true);
  }
  if(r.peers.length){
    add(box,"h3","Other active jobs · "+num(r.peers.length)+" receipts");
    for(const id of r.peers)receipt(id);
  }
}
function show(pick){
  const q=el("search").value.trim().toLowerCase(),list=el("list");
  const matches=[...current.rows,...current.ties].filter(r=>{
    if(gate)return conflict(r) && (gate==="overlap"?r.exceeded.length>1:r.exceeded.includes(gate));
    return q || r===pick || r.members || r.violations.length || conflict(r);
  }).filter(r=>!q || [...(r.members ?? [r.id]),...r.peers].some(id=>id.toLowerCase().includes(q)));
  list.replaceChildren();
  for(const r of matches){
    const b=add(list,"button");
    b.item=r;
    add(b,"span",r.violations?.length?"Violation":r.outcome ?? "Tied starts","tag "+kind(r));
    add(b,"small",r.exceeded?.length?r.exceeded.map(k=>gates[k]).join(" + "):r.at ?? r.admittedAt);
    add(b,"code",r.id ?? r.members.length+" jobs · at least "+plural(r.extra,"additional conflict"));
    b.onclick=()=>{inspect(r);remember(r);if(matchMedia("(max-width:780px)").matches)box.focus();};
  }
  el("count").textContent=plural(matches.length,"observation")+" · "+(gate?"filtered by resource":"jobs and tied groups");
  inspect(matches.includes(pick)?pick:matches[0]);
  list.scrollTop=list.querySelector("[aria-pressed=true]")?.offsetTop ?? 0;
}
function remember(r){
  history.replaceState(null,"","#"+(r?.id ?? ""));
}
function filter(key,pick){
  gate=key;
  for(const b of el("gates").children)b.setAttribute("aria-pressed",b.value===key);
  el("search").value="";
  show(pick);
}
function jump(r){
  filter("",r);
  remember(r);
  box.focus();
}
function explain(v){
  const together=el("together"),buttons=el("drivers");
  el("fork").hidden=!v.proposal;
  together.hidden=true;
  buttons.replaceChildren();
  if(!v.proposal)return;
  el("why").textContent="Only the ceilings change. The original intent and runner checks stay fixed. "+
    "Missing reservations can still hide changes. Select a limit to see why it rose.";
  for(const r of v.reasons){
    const label=amount(r.required,r.resource)+" "+({workers:"workers",cpus:"CPUs",memoryBytes:"GiB"})[r.resource]+
      (r.together.length?" · "+num(r.together.length)+" simultaneous starts":"");
    const b=add(buttons,"button",label);
    b.onclick=()=>{
      together.hidden=!r.together.length;
      together.replaceChildren();
      if(r.together.length){
        add(together,"p","The selected job could have entered last. Include all starts in this group.");
        for(const id of r.together)add(together,"button",id).onclick=()=>jump(current.jobs.get(id));
      }
      jump(current.jobs.get(r.id));
    };
  }
  el("save").onclick=()=>{
    const link=add(document.body,"a");
    link.href=URL.createObjectURL(new Blob([v.proposal],{type:"application/json"}));
    link.download="capacity-fork.json";
    link.click();
    link.remove();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
}
function choose(v,tracked){
  current=v;
  const s=v.summary;
  for(const b of el("choices").querySelectorAll("button"))b.setAttribute("aria-pressed",views[b.value]===v);
  el("rev").textContent=v.revision.slice(0,12);
  el("coverage").textContent=num(s.total)+" jobs · "+plural(s.exact,"exact check")+" · "+plural(s.bounded,"clock bound")+
    (s.requests?" · "+num(s.requests)+" based on request alone":"");
  el("impact").textContent=v.label+" · At least "+plural(s.minimum,"conflict")+" · Historical passes among them · at least "+num(s.minimumPasses);
  el("scope").textContent=num(s.changed)+" identified ("+num(s.intended)+" intended, "+num(s.unexpected)+" outside scope) · "+
    plural(v.ties.length,"unresolved group")+" · "+num(s.preserved)+" preserved. Allowed purposes · "+(v.policy.allow.join(", ") || "none")+".";
  el("source").textContent=(s.matched!=null?"Runner source matched for "+plural(s.matched,"receipt")+". ":"")+
    (s.requireSource?"Each check requires a matching runner digest and a known charging rule. Unknown versions stay open.":
     "Where source is unconfirmed, conflicts assume the reported limits and charging rule.")+
    (v.label==="Observed peaks"?" These are lower bounds. Unrecorded work can require more capacity.":"")+
    " No later execution is predicted.";
  el("risk").textContent=[s.sourceGaps?"Partial import · "+num(s.sourceGaps)+" source gaps · only the retained jobs were compared":"",
    s.violations?plural(s.violations,"baseline violation"):"",s.extraUnexpected?
    "At least "+plural(s.extraUnexpected,"additional conflict")+" outside scope in tied groups":""].filter(Boolean).join(" · ");
  const keep=v.coverage;
  el("preservation").hidden=!keep.total;
  el("protected").textContent=(s.sourceGaps?"Retained jobs outside scope · ":"Outside scope · ")+num(keep.preserved)+" of "+num(keep.total)+
    " preserved · "+num(keep.unknown)+" individually unknown";
  el("unconfirmed").hidden=!keep.firstUnknown;
  el("unconfirmed").onclick=()=>jump(v.jobs.get(keep.firstUnknown));
  el("unknown").textContent=num(s.unknown)+" individually unknown · What limits this comparison?";
  el("gaps").replaceChildren();
  for(const [reason,n] of Object.entries(s.gaps))add(el("gaps"),"p",num(n)+" · "+reason);
  for(const [reason,n] of Object.entries(s.sources))add(el("gaps"),"p",num(n)+" · runner source "+reason);
  el("command").textContent=v.command;
  el("pins").replaceChildren();
  pin(el("pins"),"Git commit",v.revision);
  pin(el("pins"),"History SHA-256",v.historySha256);
  pin(el("pins"),"Report SHA-256",v.reportSha256);
  el("gates").replaceChildren();
  const overlap=v.rows.filter(r=>conflict(r) && r.exceeded.length>1).length;
  for(const [key,name] of Object.entries({"":"Overview",...gates,overlap:"Multiple"})){
    const count=key==="overlap"?overlap:s.byGate[key] ?? 0;
    const b=add(el("gates"),"button",name+(key?" · "+num(count):""));
    b.value=key;
    b.disabled=!!key && !count;
    b.onclick=()=>filter(key);
  }
  const first=v.jobs.get(s.first),alert=v.rows.find(r=>r.violations.length);
  const outside=v.rows.find(r=>r.outcome==="unexpected") ?? v.ties.find(r=>r.unexpected);
  el("alert").hidden=!alert;
  for(const [id,r] of Object.entries({first,alert,tie:v.ties[0],outside})){
    el(id).disabled=!r;
    el(id).onclick=()=>jump(r);
  }
  explain(v);
  filter("",v.jobs.get(tracked) ?? alert ?? first);
}
const max=Math.max(1,...views.map(v=>v.summary.minimum));
for(const [index,v] of views.entries()){
  if(v.indices)v.rows=views[0].rows.map((r,i)=>({...r,...variants[v.indices[i]]}));
  v.jobs=new Map(v.rows.map(r=>[r.id,r]));
  const b=add(el("choices"),"button",null,"plan"),s=v.summary,p=v.policy;
  b.value=index;
  add(b,"strong",v.label);
  for(const n of [p.workers,p.cpus,p.memoryGiB])add(b,"span",num(n));
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("aria-hidden","true");
  b.append(svg);
  for(const [n,color] of [[s.minimum,"#e2a464"],[s.minimumPasses,"#07756a"]]){
    const rect=document.createElementNS(svg.namespaceURI,"rect");
    rect.setAttribute("width",100*n/max+"%");
    rect.setAttribute("height","100%");
    rect.setAttribute("fill",color);
    svg.append(rect);
  }
  add(b,"strong",num(s.minimum));
  add(b,"b",num(s.minimumPasses));
  b.setAttribute("aria-label",v.label+" · minimum "+s.minimum+" conflicts, including "+s.minimumPasses+" historical passes");
  b.onclick=()=>choose(v,selected?.id);
}
el("search").oninput=()=>show(selected);
window.onhashchange=()=>{if(current.jobs.has(here()))jump(current.jobs.get(here()));};
choose(views[initial],here());
"""
