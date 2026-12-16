"""Follow a checked dependency path, keeping the same selection across alternative time rules."""
from base64 import b64encode
from hashlib import sha256

from . import encode
from .page import STYLE


def render(report, pin):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    def download(value):
        # The browser must never round numbers on their way to a receipt.
        return encode(value).decode() + "\n" if value else None

    choices = {k: dict(c, receipt=download(c["receipt"])) for k, c in report["choices"].items()}
    view = dict(report, reportSha256=pin, choices=choices, branch=download(report["branch"]),
                intent=download(report.get("intent")))
    payload = encode(view).decode().replace("<", r"\u003c")
    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Evidence paths · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="revision"></code></div></header>
<noscript>This local file needs JavaScript to display the review.</noscript>
<main class="wrap">
<div class="headline"><h1>Which results still have support?</h1><span id="coverage"></span></div>
<section id="edit" aria-label="Compare time policies">
  <div id="choices" role="group" aria-label="Time policy"></div>
  <div class="line"><p id="scope"></p><button id="save" hidden>Save time receipt ↓</button></div>
  <p id="impact" role="status"></p><p id="limits"></p>
</section>
<div id="alert" class="notice unexpected" role="alert" hidden></div>
<div class="toolbar">
  <div id="mode" role="group" aria-label="Browse evidence"></div>
  <div><button id="first">Blocked refutation →</button><button id="indirect">Indirect change →</button>
  <button id="charged">Affected charge →</button></div>
</div>
<div class="review">
  <section id="catalog" aria-label="Search evidence">
    <input id="search" type="search" aria-label="Find a question, project, job or run"
      placeholder="Find a question, project, job or run" autocomplete="off" spellcheck="false">
    <div id="filters" role="group" aria-label="Availability"></div>
    <div class="line pager"><button id="prev" aria-label="Previous page">←</button>
      <span role="status" id="count"></span><button id="next" aria-label="Next page">→</button></div>
    <div id="list"></div>
  </section>
  <article id="detail" tabindex="-1" aria-label="Selected evidence"></article>
</div>
<details><summary>Reproduce this review and check its limits</summary>
  <p id="basis"></p><p id="boundary"></p>
  <p>Use a trusted reader and independently checked pins. The command checks the initial selection and all included alternatives.
  A time receipt alone covers runner decisions. A phase fork alone covers launch changes.</p>
  <code class="source" id="command"></code>
  <div class="actions"><button id="intent" hidden>Save original time receipt ↓</button>
    <button id="fork" hidden>Save phase fork ↓</button></div>
  <div id="pins"></div>
</details>
</main><script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
body {font-variant-numeric:tabular-nums}
button {overflow-wrap:anywhere}
#choices {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
#choices:empty {display:none}
#choices button {text-align:left;border-color:#bedad4}
#choices small {display:block;font-weight:500;margin-top:2px;color:inherit}
#choices [aria-pressed=true],#filters [aria-pressed=true] {background:#0f4847;color:white}
#scope {flex:1 1 280px}
#save {margin-top:8px}
#edit #impact {font-weight:650;color:#15453d}
#limits {font-size:13px}
#filters {display:flex;flex-wrap:wrap;margin-top:8px;gap:4px}
#filters button {font-size:12px;padding:5px 7px}
#list small,article button small {display:block;margin-top:4px;font-weight:500}
#detail h2 {font:650 21px/1.2 system-ui;letter-spacing:-.02em}
#detail h3 {font-size:14px;margin:16px 0 6px}
#detail .line {justify-content:flex-start}
#back {padding:4px 8px;color:var(--teal)}
#detail .source,.source {font-size:12px;user-select:all}
#detail details {margin-top:12px;padding-top:10px}
#detail .route {padding-left:10px}
.route button {display:block;position:relative;text-align:left;width:100%;background:var(--tint);
  border-color:transparent;color:var(--tone);padding:9px 12px;margin-bottom:8px}
.route button:hover:enabled {border-color:var(--tone)}
.route button:before {content:"";position:absolute;top:16px;left:-14px;background:var(--tone);
  width:7px;height:7px;border-radius:50%}
.route button:not(:first-child):after {content:"";position:absolute;top:-23px;left:-11px;
  border-left:1px solid #adc6bf;height:calc(100% - 6px);max-height:36px}
.route button small {color:inherit;font-weight:500}
.links button {width:100%;text-align:left;margin-top:5px}
.links strong {font-size:12px;color:var(--tone)}
article summary small {display:block;font-weight:500}
@media(max-width:780px){
  .bar {min-height:44px;font-size:12px}
  .headline {gap:6px}
  h1 {font-size:23px}
  #coverage,#edit p {font-size:13px}
  #edit {padding:9px}
  #edit .line {gap:0 6px}
  #choices {grid-template-columns:repeat(2,minmax(0,1fr));gap:5px}
  #choices button,.toolbar button {font-size:12px;padding:6px}
  .toolbar {gap:6px}
  .toolbar div {gap:4px}
  #detail {grid-row:1}
  #list {max-height:40vh}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id),num=n=>Number(n).toLocaleString("en-US");
const report=JSON.parse(el("report").textContent),{nodes,questions,choices}=report;
const list=el("list"),box=el("detail"),search=el("search");
const plans={original:"As proposed",cited:"Keep cited jobs",inputs:"Keep upstream jobs too",purposes:"Keep whole purposes"};
const modes={question:"Questions",job:"Jobs",phase:"Phases"};
const tone={available:"preserved",blocked:"unexpected",unknown:"unknown"};
const labels={total:"All",available:"Available",blocked:"Blocked",unknown:"Unknown"};
const usd=n=>"US$"+(n/100).toFixed(2),seconds=n=>n==null?"unknown":n+" s";
const project=r=>r.case.split("/").slice(2,4).join("/")+" #"+r.case.split("/")[4];
const ids={question:questions.map((_,i)=>"question/"+i),job:[],phase:[]},users=new Map();
for(const [i,q] of questions.entries())nodes[ids.question[i]]={...q,kind:"question",index:i};
for(const [id,n] of Object.entries(nodes)){
  if(n.kind!=="question")ids[n.kind].push(id);
  for(const key of n.needs){
    if(!users.has(key))users.set(key,[]);
    users.get(key).push(id);
  }
}
let mode="question",filter="total",choice,blocked,unknown,shadowed,pick;
const state=id=>nodes[id].kind==="question"?choice.states[nodes[id].index]:
  blocked.has(id)?"blocked":unknown.has(id)?"unknown":"available";
const changed=id=>Object.hasOwn(choice.changed,id);
const title=n=>n.kind==="job"?n.id:project(n)+" · "+(n.kind==="question"?n.id:n.stage);
const subtitle=n=>n.kind==="question"?n.verdict+(n.case.split("/assessments/")[1]?" · "+n.case.split("/assessments/")[1]:""):
  n.kind==="job"?n.purpose+" · "+(n.status??"No receipt"):n.run;
const index=new Map(Object.entries(nodes).map(([id,n])=>[id,[title(n),subtitle(n),n.statement,n.case,n.generation,...n.needs,
  ...(n.inputs??[]).map(t=>t.key)].join(" ").toLowerCase()]));
const trail=[];
function add(parent,tag,text,cls){
  const item=document.createElement(tag);
  if(text!=null)item.textContent=text;
  if(cls)item.className=cls;
  parent.append(item);
  return item;
}
function pin(parent,label,value){
  if(value==null)return;
  add(parent,"small",label);add(parent,"code",value,"source");
}
function download(id,name,content){
  el(id).hidden=!content;
  el(id).onclick=()=>{
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([content],{type:"application/json"}));
    a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
  };
}
function relation(id,parent){
  const n=nodes[id],p=nodes[parent];
  if(n.kind==="question")return n.workers.find(w=>w.job===p.id)?.role??"Cited job";
  if(p.kind==="phase")return (n.kind==="job"?"Submitted by ":"Earlier phase · ")+p.stage;
  if(n.kind==="phase")return "Setup handoff";
  if(n.inputs.some(t=>t.resolver===p.id))return "Readiness bundle";
  return n.prerequisites.some(t=>t.by===p.id&&t.basis==="admission")?"Admission prerequisite":"Declared prerequisite";
}
function effect(id){
  const n=nodes[id],edit=choice.changed[id];
  if(n.kind==="question")return n.statement;
  if(n.kind==="phase"){
    if(edit)return n.proposedEffort && n.proposedEffort!==n.effort?
      "Effort "+n.effort+" → "+n.proposedEffort:"Frozen brief changed";
    return n.effort?n.effort+" effort":n.gap??"No recorded effort";
  }
  if(!edit)return n.before==null?"No comparable limit":"Job limit stays at "+seconds(n.before);
  const step=edit.steps[0];
  return n.before===edit.after&&step?"Step "+step.index+" · "+seconds(step.before)+" → "+seconds(step.after):
    "Job limit "+seconds(n.before)+" → "+seconds(edit.after);
}
// The reader decided availability. Pick a short route through those decisions for navigation.
function path(id){
  const pending=[[id]],seen=new Set([id]);
  for(const chain of pending){
    const last=chain[0];
    if(changed(last)&&!shadowed.has(last))return chain;
    for(const parent of nodes[last].needs){
      if(blocked.has(parent)&&!seen.has(parent)){seen.add(parent);pending.push([parent,...chain]);}
    }
  }
  return [];
}
function trace(id){
  const route=path(id);
  if(!route.length)return;
  add(box,"h3",route.length===1?"Changed request":"One path from a changed request");
  const root=add(box,"div",null,"route");
  for(const [i,key] of route.entries()){
    const n=nodes[key],next=route[i+1],b=add(root,"button",null,i?"unknown":"unexpected");
    const role=next?relation(next,key):modes[n.kind].slice(0,-1);
    add(b,"strong",role+" · "+(n.kind==="job"?n.purpose:title(n))+(next?" →":""));
    add(b,"small",effect(key)+(shadowed.has(key)?" · Also blocked upstream":""));
    if(next)b.onclick=()=>jump(key);else b.disabled=true;
  }
}
function links(id,parents){
  const related=parents?nodes[id].needs:users.get(id);
  if(!related?.length)return;
  const wrap=add(box,"details",null,"links");
  add(wrap,"summary",(parents?"Inputs":"Used by")+" · "+num(related.length));
  wrap.open=parents&&related.length<6;
  for(const key of related){
    const n=nodes[key],s=state(key),b=add(wrap,"button",null,tone[s]);
    add(b,"strong",labels[s]+" · "+(parents?relation(id,key):relation(key,id)));
    add(b,"small",title(n)+" →");
    b.onclick=()=>jump(key);
  }
}
function evidence(id){
  const n=nodes[id],edit=choice.changed[id];
  for(const t of n.inputs??[]){
    const d=add(box,"details"),s=add(d,"summary","Readiness bundle · "+t.key.slice(0,12));
    add(s,"small",t.gap??(t.basis==="output"?"Matched by collected output":"Matched by resolver conclusion"));
    pin(d,"Operation key",t.key);pin(d,"Bundle SHA-256",t.bundleSha256);
    pin(d,"Resolver receipt time",t.receiptAt);pin(d,"Output SHA-256",t.outputSha256);
    if(t.resolver)add(d,"button","Resolver · "+t.resolver+" →").onclick=()=>jump("job/"+t.resolver);
  }
  const d=add(box,"details");add(d,"summary","Evidence and digests");
  if(n.kind==="question"){
    pin(d,"Published review",n.case+"/review.json");pin(d,"Review SHA-256",n.reviewSha256);
    for(const w of n.workers)pin(d,w.role+" · "+w.job,w.receiptSha256);
  }else if(n.kind==="job"){
    pin(d,"Worker start",n.startedAt);pin(d,"Worker finish",n.finishedAt);
    for(const req of n.prerequisites)pin(d,req.basis+" · "+req.job,req.by??"Unresolved");
    pin(d,"Worker",n.id);pin(d,"Collector receipt SHA-256",n.receiptSha256);
    for(const t of edit?.steps??[])pin(d,"Step "+t.index,seconds(t.before)+" → "+seconds(t.after));
  }else{
    pin(d,"Run",n.run);pin(d,"Generation",n.generation);pin(d,"Start",n.start);
    pin(d,"Handoff SHA-256",n.handoffSha256);pin(d,"Launch gap",n.invocationGap);
  }
}
function inspect(id){
  pick=id;box.replaceChildren();
  for(const b of list.children)b.setAttribute("aria-pressed",b.value===id);
  if(!id){add(box,"p","No matches. Try another filter or a shorter search.");return;}
  const n=nodes[id],s=state(id),head=add(box,"div",null,"line");
  if(trail.length){
    const back=add(head,"button","← Back");back.id="back";
    back.onclick=()=>{jump(trail.pop(),false);};
  }
  add(head,"span",labels[s],"tag "+tone[s]);
  add(head,"small",n.kind==="question"?"Originally "+subtitle(n):subtitle(n));
  add(box,"h2",title(n));
  add(box,"p",effect(id));
  if(n.kind==="phase")add(box,"small",n.reportedCents==null?"No watcher charge linked":
    usd(n.reportedCents)+" reported on this original phase");
  if(n.kind==="job")add(box,"small","Recorded wall time · "+seconds(n.wall));
  const msg=s==="available"?"Recorded dependencies match. This applies only to the inputs checked.":
    s==="unknown"?"At least one request lacks comparable evidence.":
    shadowed.has(id)?"This request changes and an earlier change also blocks it.":
    changed(id)?"The original outcome cannot answer this changed request.":
    n.kind==="question"?"A required input changed. The original verdict stays on its original branch.":
    "An earlier change blocks reuse of this result.";
  add(box,"div",msg+(n.gap?" Evidence gap · "+n.gap:""),"notice "+tone[s]);
  if(s==="blocked")trace(id);
  links(id,true);links(id,false);evidence(id);
}
function show(wanted){
  const term=search.value.trim().toLowerCase(),size=36;
  const matches=ids[mode].filter(key=>(filter==="total"||state(key)===filter)&&index.get(key).includes(term));
  const pos=Math.max(0,matches.indexOf(wanted)),start=pos-pos%size,end=Math.min(start+size,matches.length);
  for(const [id,n] of [["prev",start-size],["next",end]]){
    el(id).disabled=!matches[n];
    el(id).onclick=()=>{trail.length=0;show(matches[n]);};
  }
  el("count").textContent=matches.length?num(start+1)+"–"+num(end)+" of "+num(matches.length):"No matches";
  for(const b of el("mode").children)b.setAttribute("aria-pressed",b.value===mode);
  for(const b of el("filters").children){
    b.setAttribute("aria-pressed",b.value===filter);
    const total=b.value==="total"?ids[mode].length:ids[mode].filter(id=>state(id)===b.value).length;
    b.textContent=labels[b.value]+" "+num(total);
  }
  list.replaceChildren();
  for(const key of matches.slice(start,end)){
    const n=nodes[key],b=add(list,"button"),s=state(key);
    b.value=key;
    add(b,"span",labels[s],"tag "+tone[s]);
    add(b,"strong"," "+title(n));add(b,"small",subtitle(n));
    b.onclick=()=>{trail.length=0;inspect(key);if(matchMedia("(max-width:780px)").matches)box.focus();};
  }
  inspect(matches[pos]);
  list.scrollTop=list.querySelector("[aria-pressed=true]")?.offsetTop??0;
}
function jump(id,remember=true){
  if(pick&&pick!==id&&remember)trail.push(pick);
  mode=nodes[id].kind;search.value="";filter="total";show(id);box.focus();
}
function choose(key){
  choice=choices[key];
  blocked=new Set(choice.blocked);unknown=new Set(choice.unknown);shadowed=new Set(choice.shadowed);
  for(const b of el("choices").children)b.setAttribute("aria-pressed",b.value===key);
  const s=choice.summary,{questions:q,jobs:j,phases:p}=s;
  const rule=choice.receipt?JSON.parse(choice.receipt).policy:null;
  const terms=rule?[rule.multiplier+"× estimate",rule.floor+" s floor","Warn above "+rule.warning+"×",
    rule.keepJobs.length?num(rule.keepJobs.length)+" named exceptions":null,rule.keep.length?"Keep "+rule.keep.join(", "):null]:
    ["Runner source comparison · saved answers alone cannot establish execution"];
  if(report.branch)terms.push("Phase fork included");
  el("scope").textContent=terms.filter(Boolean).join(" · ");
  el("impact").textContent=num(q.blocked)+" questions blocked, including "+num(q.indirect)+" with unchanged cited limits and "+
    num(q.blockedRefutations)+(q.blockedRefutations===1?" refutation. ":" refutations. ")+num(q.available)+" available · "+num(q.unknown)+" unknown overall.";
  el("limits").textContent=num(j.changed)+" job requests changed · "+num(j.dependent)+" more blocked · "+
    num(s.restored)+" restored · "+num(s.crossings)+" new crossings ("+num(s.crossingPasses)+" passes) · "+
    num(p.changed+p.dependent)+" affected phases · "+usd(p.blockedCents)+" reported on "+
    num(ids.phase.filter(id=>blocked.has(id)&&nodes[id].reportedCents!=null).length)+" of them";
  el("alert").hidden=!(s.unexpected||s.violations||report.impact?.drift||report.impact?.controls.length);
  el("alert").textContent=num(s.unexpected)+" unexpected decisions · "+num(s.violations)+" limit violations"+
    (report.impact?" · "+num(report.impact.drift)+" mismatches · "+num(report.impact.controls.length)+" failed generated checks":"");
  download("save","time-"+key+".json",choice.receipt);
  const first=ids.question.find(id=>state(id)==="blocked"&&nodes[id].verdict==="refuted");
  const indirect=ids.question.find(id=>state(id)==="blocked"&&!nodes[id].needs.some(changed))??
    ids.job.find(id=>blocked.has(id)&&!changed(id));
  const charge=ids.phase.find(id=>blocked.has(id)&&nodes[id].reportedCents!=null);
  for(const [name,id] of [["first",first],["indirect",indirect],["charged",charge]]){
    el(name).disabled=!id;
    el(name).onclick=()=>jump(id);
  }
  if(pick&&filter!=="total"&&state(pick)!==filter)filter="total";
  const focus=pick??first??indirect??ids.question.find(id=>state(id)==="blocked")??charge;
  if(focus)mode=nodes[focus].kind;
  show(focus);
}
const supply=report.supply;
el("revision").textContent=report.revision.slice(0,12);
el("coverage").textContent=num(questions.length)+" of "+num(report.questionsTotal)+" questions linked · "+
  num(report.questionsTotal-questions.length)+" outside this view";
el("basis").textContent=num(supply.matched)+" of "+num(supply.declared)+" readiness dependencies matched across "+
  num(supply.consumers)+" consumers and "+num(supply.resolvers)+" resolvers. "+
  num(supply.early)+" inputs were in use before the resolver job finished.";
el("boundary").textContent=(report.branch?"The phase comparison includes "+num(report.invocations)+" comparable choices. A time exception cannot restore a changed model request. ":
  "The reader holds launch choices fixed, including "+num(ids.phase.length-report.invocations)+" without invocation evidence. ")+
  "Submissions with no linked launch stay fixed. "+
  "Historical costs apply only to the original work. New costs, outcomes and scheduling remain open.";
el("command").textContent="python3 -I -S reader.pyz paths factory.loop --evidence inputs.loop "+report.evidenceSha256+
  (report.intent?" --intent change.json":"")+(report.branch?" --branch fork.json":"")+
  (report.selected==="original"?"":" --protect "+report.selected)+(report.kind==="source"?" --answers answers.json":"")+
  " --expect "+report.reportSha256;
download("intent","change.json",report.intent);
download("fork","fork.json",report.branch);
for(const [k,v] of Object.entries({"Git revision":report.revision,"Time history SHA-256":report.historySha256,
  "Inputs SHA-256":report.evidenceSha256,"Report SHA-256":report.reportSha256,
  "runner_time.py SHA-256":report.code?.choices,"timeout_policy.py SHA-256":report.code?.rules}))pin(el("pins"),k,v);
if(report.kind==="proposal")for(const [key,label] of Object.entries(plans)){
  const b=add(el("choices"),"button",label);
  b.value=key;b.onclick=()=>choose(key);
  add(b,"small",num(choices[key].summary.questions.blocked)+" questions blocked");
}
for(const [k,label] of Object.entries(modes)){
  const b=add(el("mode"),"button",label+" "+num(ids[k].length));
  b.value=k;b.onclick=()=>{trail.length=0;mode=k;filter="total";search.value="";show();};
}
for(const k of Object.keys(labels)){
  const b=add(el("filters"),"button");
  b.value=k;b.onclick=()=>{trail.length=0;filter=k;show(pick);};
}
search.oninput=()=>{trail.length=0;show(pick);};
choose(report.selected);
"""
