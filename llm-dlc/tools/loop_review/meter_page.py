"""Inspect precomputed token ceilings against the same recorded model requests."""
from base64 import b64encode
from hashlib import sha256

from . import encode
from .page import STYLE
from .meter import CONTINUE, EXAMPLE, EXAMPLE_EDIT


def render(report, sha, variants):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    data = dict(views=[dict(report=report, sha=sha), *variants], example=EXAMPLE_EDIT, original=CONTINUE, edited=EXAMPLE)
    payload = encode(data).decode("ascii").replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Model budget · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Model budget <code id="rev"></code></div></header>
<noscript>This local file needs JavaScript to display the comparisons.</noscript>
<main class="wrap">
<div class="headline"><h1>Would the next request fit?</h1><span id="coverage"></span></div>
<p>Choose a token ceiling per case. Each comparison starts from the recorded history.
These are operator reports. The reader uses no model replies and sends no requests.</p>
<div class="toolbar"><div id="limits" role="group" aria-label="Token ceiling"></div></div>
<div id="totals" role="status"></div>
<div class="toolbar"><div id="cases" role="group" aria-label="Cases"></div>
<button id="first">First change →</button></div>
<div class="review">
  <section id="catalog" aria-label="Historical measurements">
    <div class="line"><h2>Original requests</h2><small id="scale"></small></div>
    <p id="legend">Each bar adds the <b>prior spend</b> to the <b>reservation</b>.
    The mark shows the selected ceiling.</p>
    <div id="chart" role="group" aria-label="Minimum token ceilings"></div>
    <div id="stop" class="notice"></div>
  </section>
  <article id="job" aria-label="Selected request" tabindex="-1"></article>
</div>
<details id="repro"><summary>Reproduce this comparison</summary>
<p id="hint"></p><code class="source" id="command"></code>
<small>Report SHA-256</small><code class="source" id="report-pin"></code>
<p>The page displays saved comparisons. Verify the report digest against a trusted pin.</p>
</details></main>
<script id="reports" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
body {font-variant-numeric:tabular-nums}
.kept {--tone:#08695b;--tint:#e0f4ef}
.stopped {--tone:#a13711;--tint:#ffede3}
.fresh,.unmeasured {--tone:#924513;--tint:#fff0d9}
.dependent {--tone:#60429a;--tint:#f1ebfb}
#totals div {background:white;border:1px solid var(--edge);border-radius:9px;padding:10px 12px}
#totals span {font-size:13px;font-weight:600}
h2 {font:650 21px/1.2 system-ui;margin:0}
#legend {margin:10px 0}
#legend b:first-child {color:#144e55}
#legend b:last-child {color:#327981}
#chart button {display:grid;grid-template-columns:32px 1fr 72px;align-items:center;
  background:white;gap:8px;padding:5px 8px;border:0;width:100%;text-align:right}
#chart button:hover,#chart button[aria-pressed=true] {background:var(--tint);color:var(--tone)}
#chart button[aria-pressed=true] {box-shadow:inset 4px 0 var(--tone)}
#chart svg {width:100%;height:17px}
#chart .dependent svg,#chart .unmeasured svg {opacity:.55}
#chart .fresh,#chart .stopped,#chart .unmeasured {color:var(--tone);background:var(--tint)}
.pair {display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:14px 0}
.pair section {padding:10px;background:#f3f6f6;border-radius:7px}
#branch {background:var(--tint);color:var(--tone)}
.pair strong {display:block;font-size:20px}
.pair small {color:inherit}
.source {font-size:12px;user-select:all}
#evidence small {display:block;margin-top:10px}
@media(max-width:780px) {
  .bar {min-height:46px;font-size:12px}
  #job {grid-row:1}
  #totals div {padding:7px}
  #totals span {font-size:12px}
  .toolbar button {padding:6px 8px}
  #coverage {font-size:13px}
  dl {grid-template-columns:95px 1fr}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id);
const {views,example,original,edited}=JSON.parse(el("reports").textContent);
const fmt=n=>n.toLocaleString("en-US");
const exampleEdit=e=>e?.case===example.case && e.number===example.number && e.prompt===example.prompt;
const labels={kept:"Unchanged",stopped:"New stop",fresh:"Would fit",unmeasured:"Remeasure",dependent:"Blocked"};
const names={verified:"Revised meter",original:"Original meter","verified-intake":"Revised intake","original-intake":"Original intake"};
const gates={admit:"Admit",refuse:"Refuse"};
const ends={"token-budget":"The next reservation exceeded the original budget.",
  "shadow-meter":"The next context check failed before the budget decision.",
  "original-intake":"Intake stopped before the first request. There is no budget decision to compare."};
function add(root,tag,text,cls){
  const item=document.createElement(tag);
  if(text!=null)item.textContent=text;
  if(cls)item.className=cls;
  root.append(item);
  return item;
}
function bars(b,r,ceiling,max){
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("aria-hidden","true");
  function rect(x,width,fill){
    const bar=document.createElementNS(svg.namespaceURI,"rect");
    for(const [k,v] of Object.entries({x:(100*x/max)+"%",width,y:3,height:11,fill}))bar.setAttribute(k,v);
    svg.append(bar);
  }
  rect(0,"100%","#edf2f2");
  rect(0,(100*r.spent/max)+"%","#144e55");
  rect(r.spent,(100*r.reservation/max)+"%","#70b9bf");
  rect(ceiling,2,"#152f32");
  svg.lastChild.setAttribute("height",17);
  svg.lastChild.setAttribute("y",0);
  b.append(svg);
}
function inspect(report,c,r){
  const box=el("job");
  box.replaceChildren();
  for(const b of el("chart").children)b.setAttribute("aria-pressed",Number(b.dataset.number)===r?.number);
  const head=add(box,"div",null,"line");
  add(head,"h2",r?"Request "+r.number:"No requests");
  if(r)add(head,"span",labels[r.outcome],"tag "+r.outcome);
  add(box,"small",names[c.key]+" · "+c.case);
  if(r){
    const pair=add(box,"div",null,"pair");
    function gate(id,title,limit,decision){
      const card=add(pair,"section",null,r.outcome);
      card.id=id;
      add(card,"small",title+" · "+fmt(limit));
      add(card,"strong",gates[decision]??"Unknown");
    }
    gate("original","Original",report.baseline,r.baseline);
    gate("branch","Proposed",report.limit,r.proposed);
    const why={
      fresh:"The reservation fits at this ceiling. No historical call followed the reservation check. The reply and charge remain open.",
      stopped:"The new ceiling stops the case here. The original charge falls outside this branch.",
      kept:r.proposed==="admit"?"The decision holds. The recorded token charge still applies.":"Both ceilings refuse this request.",
      unmeasured:"The prompt changed. Measure the new context before deciding whether the request fits.",
      dependent:"An earlier difference leaves the context and next reservation unresolved."
    };
    add(box,"div",why[r.outcome],"notice "+r.outcome);
    if(r.blockedBy){
      const b=add(box,"button","← Inspect request "+r.blockedBy);
      b.id="blocker";
      b.onclick=()=>inspect(report,c,c.rows.find(x=>x.number===r.blockedBy));
    }
    const dl=add(box,"dl");
    function field(k,v){add(dl,"dt",k);add(dl,"dd",v);}
    field("Original need",fmt(r.spent)+" spent + "+fmt(r.reservation)+" reserved = "+fmt(r.minimum)+" tokens");
    if(r.proposed){
      const gap=report.limit-r.minimum;
      field("Proposed",gap===0?"Exact fit":fmt(Math.abs(gap))+(Math.abs(gap)===1?" token":" tokens")+(gap>0?" left after reserving":" short"));
    }
    field("Context",fmt(r.wire)+" bytes · "+r.prior+" prior assistant message"+(r.prior===1?"":"s"));
    field("Original charge",r.charge==null?"No call recorded":fmt(r.charge)+" tokens · "+fmt(r.cacheReads)+" cache reads excluded");
    if(r.tools!=null)field("Tool calls",r.tools);
    if(r.disposition)field("Client stop",r.disposition);
    if(r.restore)field("Restoration",r.restore);
    const same=c.rows.filter(x=>x.prompt===r.prompt&&x.session===r.session);
    if(r.prompt && r.number>1){
      const demo=exampleEdit(report.edit)&&c.key===example.case&&r.number===example.number;
      const text=add(box,"details");
      text.id="continuation";
      text.open=demo;
      add(text,"summary","Reconstructed prompt"+(demo?" and example edit":""));
      add(text,"p",original);
      if(demo)add(text,"mark","+ "+edited.slice(original.length).trim());
      add(text,"p","The public planner template reproduces the original digest. The rest of the conversation is unavailable.");
    }
    if(!r.prompt)add(box,"p","Only a context measurement is available. No prompt digest or answer was recorded for this request.");
    else if(same.length>1)add(box,"p",same.length+" requests share this prompt and session across "+
      new Set(same.map(x=>x.prior)).size+" different history lengths. An identical prompt cannot establish identical context.");
  }else add(box,"p",ends[c.stop]);
  const ev=add(box,"details");
  ev.id="evidence";
  add(ev,"summary","Source and SHA-256 digests");
  const edit=report.edit?.case===c.key && report.edit.number===r?.number;
  for(const [k,v] of Object.entries({"Operator record":c.source,"Record SHA-256":c.sha256,
       "Profile":c.profile,"Measurement":r?.evidence,"Original prompt":r?.prompt,"Proposed prompt":edit&&report.edit.prompt,"Session":r?.session})){
    if(v){add(ev,"small",k);add(ev,"code",v,"source");}
  }
}
function selectCase(report,key){
  const c=report.cases.find(item=>item.key===key);
  for(const b of el("cases").children)b.setAttribute("aria-pressed",b.dataset.case===key);
  const chart=el("chart");
  chart.replaceChildren();
  const max=1.04*Math.max(report.limit,...c.rows.map(r=>r.minimum));
  el("legend").hidden=!c.rows.length;
  el("scale").textContent=c.rows.length?"Ceiling "+fmt(report.limit):"";
  for(const r of c.rows){
    const b=add(chart,"button",null,r.outcome);
    b.dataset.number=r.number;
    b.title="Request "+r.number+" · minimum "+fmt(r.minimum)+" tokens · "+labels[r.outcome];
    b.setAttribute("aria-label",b.title);
    add(b,"span","#"+r.number);
    bars(b,r,report.limit,max);
    add(b,"span",fmt(r.minimum));
    b.onclick=()=>{inspect(report,c,r);if(matchMedia("(max-width:780px)").matches)el("job").focus();};
  }
  el("stop").textContent="Original run · "+ends[c.stop]+" "+fmt(c.retained)+" of "+fmt(c.charged)+" charged tokens retained.";
  const first=c.rows.find(r=>r.number===c.first);
  const pick=first??c.rows.at(-1);
  el("first").disabled=!pick;
  el("first").textContent=first?"First change →":"Last decision →";
  el("first").onclick=()=>{inspect(report,c,pick);el("job").focus();};
  inspect(report,c,pick);
}
function show(index){
  const {report,sha}=views[index];
  const {limit,summary,edit,cases}=report;
  el("rev").textContent=sha.slice(0,12);
  el("report-pin").textContent=sha;
  el("coverage").textContent=summary.decisions+" budget decisions · "+cases.length+" histories";
  for(const [i,b] of Array.from(el("limits").children).entries())b.setAttribute("aria-pressed",index===i);
  el("totals").replaceChildren();
  for(const [key,label] of Object.entries(labels)){
    const tile=add(el("totals"),"div",null,key);
    add(tile,"span",label);
    add(tile,"strong",summary[key]);
  }
  el("cases").replaceChildren();
  for(const c of cases){
    const b=add(el("cases"),"button",names[c.key]+" · "+c.rows.length);
    b.dataset.case=c.key;
    b.onclick=()=>selectCase(report,c.key);
  }
  let command="python3 llm-dlc/tools/loop.py model-budget --tokens "+limit;
  if(exampleEdit(edit))command+=" --example-edit";
  else if(edit)command+=" --case "+edit.case+" --at "+edit.number+" --prompt FILE";
  el("hint").textContent=edit&&!exampleEdit(edit)?"Replace FILE with the exact proposed prompt. The page carries its digest only.":"Use the checkout or replace the script path with reader.pyz.";
  el("command").textContent=command+" --expect "+sha;
  selectCase(report,edit?.case??cases.find(c=>c.first)?.key??"verified");
}
views.forEach(({report},index)=>{
  const b=add(el("limits"),"button",fmt(report.limit)+(exampleEdit(report.edit)?" · example edit":report.edit?" · custom edit":report.limit===report.baseline?" · original":""));
  b.dataset.limit=report.limit;
  b.dataset.edit=report.edit?"yes":"no";
  b.onclick=()=>show(index);
});
show(0);
"""
