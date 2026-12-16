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
    payload = encode(dict(report, originalSha256=pin)).decode().replace("<", r"\u003c")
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
  <p>Select Follow dependencies to propagate a change through the named controls.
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
#totals button {padding:9px 14px}
#totals span {font-size:13px}
#result {margin:11px 0 14px;gap:8px;font-size:14px}
#impact {font-weight:600}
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
const report=JSON.parse(el("report").textContent),{rows,choices,guards,allow}=report;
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
const toggles=guards.map(g=>{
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
let choice,states,filter,selected,results,offset;
const size=25;
function choose(candidate){
  choice=candidate;
  for(const t of toggles)t.checked=choice.require.includes(t.value);
  states=rows.map((q,i)=>q.gap!=null?"unknown":Object.hasOwn(choice.reopened,i)?
    (allow.includes(q.role)?"intended":"unexpected"):"preserved");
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
  const requirements=choice.require.length?choice.require:["none"];
  el("command").textContent="python3 -I reader.pyz controls --evidence reviews.loop "+report.evidenceSha256+
    requirements.map(name=>" --require "+name).join("")+
    allow.map(role=>" --allow '"+role.replaceAll("'","'\\''")+"'").join("")+" --expect "+choice.sha256;
  el("reset").hidden=choice===choices[report.selected];
  filter=choice.changed?"changed":"all";
  el("search").value="";
  browse(choice.first);
}
function browse(prefer){
  for(const b of filters)b.setAttribute("aria-pressed",b.value===filter);
  const term=el("search").value.trim().toLowerCase();
  results=rows.map((_,i)=>i).filter(i=>(filter==="all"||filter===states[i]||
    filter==="changed"&&["intended","unexpected"].includes(states[i]))&&terms[i].includes(term));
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
function cause(notice,q){
  const chain=choice.reopened[selected];
  if(!chain){
    add(notice,"div",choice.require.length?"The selected checks preserve this verdict.":"The original control rule applies.");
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
  const failed=root.failures.filter(id=>choice.require.includes(id));
  add(notice,"div",root.id+" relies on “"+root.control+"”, which fails "+
    failed.map(id=>labels.get(id)).join(" · "));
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
    add(box,"h3","Question · "+q.subject);
    if(q.deployment||q.subjectId)add(box,"small",[q.subjectId,q.deployment&&"Deployment · "+q.deployment].filter(Boolean).join(" · "));
    add(box,"p",q.domain);
    const highlight=q.failures.includes("stable")&&choice.require.includes("stable");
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
el("allow").textContent=allow.length?"Reopening counts as intended for these roles · "+allow.join(" · "):
  "Try stricter controls on the same readings. Every change counts as unexpected.";
el("scope").textContent=count(report.reviews,"review")+" in this import · "+num(report.withQuestions)+
  " with questions · "+count(report.assessments,"assessment")+" checked on "+count(report.jobs,"job")+
  ". The reader compares published observations and grades. It does not authenticate the workers.";
for(const [label,sha] of [["Original report",report.originalSha256],["Evidence",report.evidenceSha256],
    ["All alternatives",report.comparisonSha256],["Decision rule",report.ruleSha256],["Reader",report.readerSha256]])pin(el("pins"),label+" SHA-256",sha);
el("prev").onclick=()=>{offset-=size;page()};
el("next").onclick=()=>{offset+=size;page()};
el("search").oninput=()=>browse();
el("first").onclick=()=>jump(choice.first);
el("surprise").onclick=()=>jump(choice.firstUnexpected);
el("reset").onclick=()=>choose(choices[report.selected]);
el("catalog").open=!mobile.matches;
mobile.onchange=()=>el("catalog").open=!mobile.matches;
choose(choices[report.selected]);
"""
