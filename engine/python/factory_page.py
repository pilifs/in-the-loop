"""Read-only display of already checked factory comparisons."""
from hashlib import sha256

from loop_review import document


def snapshot(name, result, crossings=None):
    """Project verified evidence once. The browser filters, never rescores."""
    result.verify()
    h = result.history
    states, reasons = [], {}
    for i, key in enumerate(h.claims):
        state = result.status(key)
        if state == "reopened" and h.claims[key].evidence and result.reusable(key) == h.claims[key].evidence:
            state = "context"
        states.append(state)
        if state != "supported":
            reasons[i] = list(result.explain(key))
    causes = result.experiments()
    experiment = None
    if causes:
        lead = causes[0]
        selected = set(lead.claims)
        experiment = dict(key=lead.observation, also=len(lead.also_blocked),
                          basis="First change" if lead.observation in result.first else "Missing evidence",
                          rows=[i for i, key in enumerate(h.claims) if key in selected])
    return dict(name=name, states=states, paths=reasons, experiment=experiment, missing=sorted(result.incomplete),
                affected=sorted(result.affected), edits=len(result.changed), crossings=crossings,
                counts=result.summary(), pin=sha256(result.receipt()).hexdigest())


def section(history, choices, report, **stats):
    return dict(history=history.pin, choices=choices, stats=stats,
                nodes={n.id: [n.kind, n.basis, n.sha256] for n in history.nodes.values()},
                claims=[[c.id, c.verdict, c.evidence, c.context, q.get("statement")]
                        for c, q in zip(history.claims.values(), report["questions"], strict=True)])


def render(publication, budgets):
    return document.render("Consequence review", BODY, [publication, budgets], STYLE, SCRIPT).encode()


BODY = """
<header><div class="wrap bar"><strong><span>↳</span> In the Loop</strong> <span>Consequence review</span>
<small>Private · December 2026</small></div></header>
<main class="wrap">
<nav aria-label="Study"><button id="publication">Shared conversation</button>
<button id="rules">Budget alternatives</button></nav>
<section id="intro"><div><div class="kicker" id="label"></div><h1 id="title"></h1><p id="lede"></p></div>
<div id="visual"></div></section>
<div id="options"></div>
<div id="versus"></div>
<div id="coverage" aria-live="polite"></div>
<section id="explore">
<div id="pick">
<label for="search">Find a conclusion</label>
<input type="search" id="search" placeholder="Project, PR or question" autocomplete="off">
<select id="filter" aria-label="Filter conclusions"></select>
<div id="count"></div>
<div id="list"></div></div>
<article id="detail" aria-live="polite"></article>
</section>
<aside id="experiment"></aside>
<footer><strong>Scope of this review</strong>
<p>The December reconstruction uses recorded source mappings and session links. It cannot tell us what a model read or how it would answer after an edit. A deadline crossing compares a recorded pass with a shorter budget. Actual savings and new outcomes require fresh execution.</p>
<details><summary>Check the comparison</summary><p>Run the factory review with the same source mappings. Compare these SHA-256 digests with your own independently verified files. This page displays a snapshot and carries no permission to execute work.</p><code id="pins"></code></details>
</footer></main>
<noscript>Enable JavaScript to inspect these local comparisons.</noscript>
"""

STYLE = """
*{box-sizing:border-box}
:root{--ink:#132d31;--muted:#526971;--teal:#086c61;--line:#d2dedd;--amber:#9e421d;--paper:#f6f7f4}
body{margin:0;background:var(--paper);font:15px/1.5 system-ui,sans-serif;color:var(--ink)}
.wrap{max-width:1190px;width:93%;margin:auto}
header{background:#122e33;color:#f5fffc}
.bar,nav,.row,#coverage,.stat,.path{display:flex;align-items:center;gap:12px}
.bar{height:62px;color:#c1d6d2;font-size:14px}
.bar strong{color:white;font-size:18px;letter-spacing:-.6px;border-right:1px solid #456365;padding-right:18px}
.bar strong span{color:#71ddc1}.bar small{margin-left:auto}
nav{gap:24px;border-bottom:1px solid var(--line)}
button,input,select{font:inherit;color:inherit}
button{background:none;border:0;cursor:pointer;text-align:left}
button:hover{background:#e9f1ed}
button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #297abc;outline-offset:-2px}
nav button{padding:17px 2px 14px;border-bottom:3px solid transparent;font-weight:600;color:var(--muted)}
nav button[aria-pressed=true]{border-color:var(--teal);color:var(--teal)}
#intro,#explore{display:grid;gap:30px;align-items:center}
#intro{grid-template-columns:1.65fr 1fr;padding:30px 0 20px}
.kicker,label{display:block;font-size:12px;text-transform:uppercase;font-weight:750;letter-spacing:1.2px;color:var(--teal)}
h1{font-size:clamp(28px,3vw,43px);letter-spacing:-1.4px;line-height:1.12;max-width:660px;margin:10px 0}
h2{font-size:23px;line-height:1.2;letter-spacing:-.5px;margin:7px 0}
h3{font-size:16px;margin:20px 0 8px}
p{color:var(--muted);max-width:78ch;margin:6px 0}
#lede{font-size:16px}
#visual{border-left:2px solid #aec5be;padding:4px 0 4px 22px}
.stat{justify-content:space-between;margin:5px 0;gap:10px}
.stat strong{font-size:21px;font-variant-numeric:tabular-nums}
#versus:not(:empty){margin:0 0 14px;color:var(--muted);font-size:14px}
#coverage{margin-bottom:18px;gap:5px 20px;flex-wrap:wrap;font-size:14px;color:var(--muted)}
#coverage b{color:var(--ink);font-size:17px;margin-right:5px}
#explore{border-radius:14px;border:1px solid var(--line);background:white;align-items:start;grid-template-columns:32% 1fr;gap:0;overflow:hidden}
#pick{background:#fcfdfb;border-right:1px solid var(--line);padding:20px}
input,select{width:100%;padding:8px 10px;border:1px solid #b9cdca;border-radius:6px;background:white;margin:9px 0 0;font-size:14px}
#count,small{font-size:13px;color:var(--muted)}
.bar small{color:#c1d6d2}
#count{margin:12px 0 6px}#list{height:342px;overflow:auto}
#list button{width:100%;padding:10px 12px;border-top:1px solid #e0e7e5;display:grid;gap:2px;overflow-wrap:anywhere}
#list button[aria-pressed=true],#options button[aria-pressed=true]{background:#e0f2ed;box-shadow:inset 3px 0 var(--teal)}
article{min-width:0;padding:24px 28px;overflow-wrap:anywhere}
.row{flex-wrap:wrap;gap:8px}
.tag{display:inline-block;background:#edf1f2;color:var(--muted);border-radius:5px;font-size:13px;font-weight:650;padding:4px 9px}
.reopened,.context{color:var(--amber);background:#ffefe5}
.supported{color:#08624f;background:#e0f2eb}
.path{margin:8px 0;flex-wrap:wrap;gap:5px}
.path code,.ref{background:#f2f5f5;border-radius:5px;padding:8px;font-size:13px}
.path code:first-child{background:#fff1e8;color:var(--amber)}
code{font:12px/1.5 ui-monospace,monospace;overflow-wrap:anywhere;white-space:pre-wrap}
details{padding:7px 0;color:var(--muted)}
summary{cursor:pointer;font-weight:550;font-size:14px}
.ref{margin:6px 0;display:grid;gap:5px}
#options{display:grid;grid-template-columns:repeat(5,1fr);gap:6px}
#options:not(:empty){margin:0 0 18px}
#options button{border:1px solid var(--line);border-radius:8px;padding:10px 12px;font-size:14px;display:grid;background:white}
#options button:hover{border-color:var(--teal)}
#options b{font-size:18px;margin-top:4px}
#experiment:not(:empty){margin-top:20px;background:#e7eeea;border-radius:12px;padding:20px}
#experiment button{border:1px solid var(--teal);background:white;border-radius:7px;font-weight:600;padding:6px 12px;margin-top:8px}
#experiment code{font-weight:600;display:block;margin-top:8px}
footer{padding:24px 0 40px;font-size:14px}
footer p{max-width:110ch}
@media(max-width:760px){
 #intro,#explore{grid-template-columns:1fr}
 #intro{gap:14px;padding:20px 0}
 #options{grid-template-columns:repeat(2,1fr)}
 #pick{border-bottom:1px solid var(--line);border-right:none;padding:14px}
 #list{height:155px}article{padding:18px}
 .bar small{display:none}nav{gap:15px;font-size:14px}
 .stat strong{font-size:17px}
}
"""

SCRIPT = """
"use strict";
const data=JSON.parse(document.getElementById("report").textContent);
const get=id=>document.getElementById(id);
function add(parent,tag,text,cls) {
  const e=document.createElement(tag);
  if(text!=null)e.textContent=text;
  if(cls)e.className=cls;
  parent.append(e);return e;
}
const fmt=n=>n.toLocaleString("en-US");
const labels={supported:"Supported",context:"Review needs support",reopened:"Reopened",unknown:"Incomplete"};
function name(id) {
  const parts=id.split("/"), q=id.slice(id.lastIndexOf("#")+1);
  return parts[3]+" #"+parts[4]+" · "+q;
}
let tab,section,view,chosen,affected,missing,selected;
function draw(which,choice,keep=false) {
  const previous=keep?selected:null;
  tab=which;section=data[which];view=section.choices[choice];
  affected=new Set(view.affected);missing=new Set(view.missing);
  const s=view.counts;
  get("publication").setAttribute("aria-pressed",!tab);
  get("rules").setAttribute("aria-pressed",!!tab);
  get("label").textContent=tab?"Runner policy · "+fmt(section.stats.total)+" jobs":"Resilience4j #2506 → Pulsar #25988";
  get("title").textContent=tab?fmt(view.edits)+" edits retain support for "+fmt(s.supported)+" conclusions":
    "Why "+s.context_only+" Pulsar citations need a new review";
  get("lede").textContent=tab?"Following shared conversations reveals "+fmt(section.stats.extra)+" more losses under the original edits. Each option protects more evidence by keeping whole groups of jobs on their old budgets. The rule can see only purpose and estimated duration.":
    "Both tests had already been requested. Reducing effort on Resilience4j changes the shared conversation before Pulsar resumes. The measurements still apply. The choice of which one to cite needs fresh support.";
  const visual=get("visual");visual.replaceChildren();
  const stats=tab?[["Request changes",fmt(view.edits)],["Historical pass crossings",view.crossings],["Conclusions reopened",s.reopened]]:
    [["Measurements retained per citation",section.stats.retained],["Only the citation needs support",s.context_only],["Other conclusions reopened",s.reopened-s.context_only]];
  for(const [label,value] of stats) {
    const r=add(visual,"div",null,"stat");add(r,"span",label);add(r,"strong",value);
  }
  const options=get("options");options.replaceChildren();
  if(tab)section.choices.forEach((opt,i)=>{
    const b=add(options,"button",opt.name);b.setAttribute("aria-pressed",choice===i);
    add(b,"b",fmt(opt.edits)+" edits");add(b,"small",fmt(opt.counts.reopened)+" reopened");
    b.onclick=()=>draw(tab,i,true);
  });
  get("versus").textContent=tab?fmt(section.stats.plans)+" comparable requests · "+fmt(section.stats.total-section.stats.plans)+" without a comparable plan · "+fmt(view.edits)+" fresh outcomes still needed":"";
  const coverage=get("coverage");coverage.replaceChildren();
  for(const [field,title] of [["total","questions"],["supported","supported"],["reopened","reopened"],["unknown","unknown"],["omitted","unlinked"]]){
    const cell=add(coverage,"span");add(cell,"b",fmt(s[field]));cell.append(" "+title);
  }
  get("pins").textContent="History  "+section.history+"\\nComparison  "+view.pin;
  const filter=get("filter");filter.replaceChildren();
  for(const [key,title] of [["all","All linked conclusions"],["context","Citation only"],["reopened","All reopened"],["refuted","Historical refutations"],["supported","Supported"],["unknown","Incomplete"]]) {
    if(key==="context"&&!s.context_only)continue;
    const option=add(filter,"option",title);option.value=key;
  }
  filter.value=tab?(s.reopened?"reopened":"refuted"):"context";
  const next=get("experiment"), lead=view.experiment;next.replaceChildren();
  if(lead){
    add(next,"div","Which observation reaches the most conclusions?","kicker");
    add(next,"code",lead.basis+" · "+lead.key);
    add(next,"p",fmt(lead.rows.length)+" conclusions depend on this observation. "+fmt(lead.also)+
        " also have another known obstacle. A new result could introduce different work.");
    const option=add(filter,"option","Most shared observation");option.value="shared";
    add(next,"button","Inspect these conclusions").onclick=()=>{
      filter.value="shared";get("search").value="";list();get("explore").scrollIntoView();
    };
  }
  if(previous!=null)filter.value="all";
  else get("search").value="";
  list(previous);
}
function list(previous=null) {
  const list=get("list"),filter=get("filter").value,term=get("search").value.toLowerCase();
  list.replaceChildren();list.scrollTop=0;selected=null;
  const rows=[];
  section.claims.forEach(([id,verdict],i)=>{
    const state=view.states[i];
    if(filter==="shared"&&!view.experiment.rows.includes(i))return;
    if(filter!=="all" && filter!=="shared" && state!==filter && !(filter==="refuted" && verdict==="refuted") &&
      !(filter==="reopened" && state==="context"))return;
    if(!(name(id)+" "+id).toLowerCase().includes(term))return;
    rows.push(i);
  });
  get("count").textContent=fmt(rows.length)+" matches";
  get("detail").replaceChildren();
  if(!rows.length)add(get("detail"),"p","No matching conclusions. Change the filter or search.");
  for(const i of rows) {
    const id=section.claims[i][0];
    const button=add(list,"button");add(button,"strong",name(id));
    add(button,"small",(id.split("/assessments/")[1]||"Original review").split("#")[0]+" · "+labels[view.states[i]]);
    button.onclick=()=>show(i,button);
  }
  if(rows.length) {
    const idx=Math.max(0,rows.indexOf(previous));
    show(rows[idx],list.children[idx]);
    if(idx)list.scrollTop=list.children[idx].offsetTop-list.firstChild.offsetTop;
  }
}
function show(i,button) {
  if(chosen)chosen.setAttribute("aria-pressed","false");
  chosen=button;button.setAttribute("aria-pressed","true");
  selected=i;
  const [id,verdict,jobs,context,statement]=section.claims[i],state=view.states[i];
  const d=get("detail");d.replaceChildren();
  const flags=add(d,"div",null,"row");
  add(flags,"span",labels[state],"tag "+state);add(flags,"span","Historical verdict · "+verdict,"tag");
  add(d,"h2",name(id));
  if(statement)add(d,"p",statement);
  if(tab&&view!==section.choices[0])add(d,"small","Under the original edits · "+labels[section.choices[0].states[i]]);
  const identity=add(d,"details");add(identity,"summary","View assessment identity");add(identity,"code",id);
  const paths=view.paths[i]||[];
  if(paths.length)add(d,"h3","First changes and evidence gaps");
  for(const reason of paths) {
    const tag=reason.changed?"Edited":"Missing";
    add(d,"small",tag+" · "+(reason.role==="context"?"publication context":"measurement path"));
    const line=add(d,"div",null,"path");
    reason.path.forEach((key,j)=>{if(j)add(line,"span","→");add(line,"code",key)});
    if(reason.gap)add(d,"p",reason.gap);
  }
  if(state==="supported")add(d,"p","All required observations in this graph retain support.");
  if(state==="unknown"&&!paths.length)add(d,"p","The inventory lacks a supporting measurement.");
  for(const [title,keys] of [["Measurement evidence",jobs],["Publication context",context]]) {
    if(!keys.length)continue;
    add(d,"h3",title);
    for(const key of keys) {
      const [kind,basis,pin]=section.nodes[key];
      const box=add(d,"div",null,"ref");add(box,"code",key);
      const r=add(box,"div",null,"row");
      const changed=affected.has(key),lost=missing.has(key);
      add(r,"span",changed?"Reopen":lost?"Unknown":"Reusable","tag "+(changed?"reopened":lost?"unknown":"supported"));
      if(lost&&changed)add(r,"span","Incomplete","tag");
      add(r,"small",basis);
      if(pin){const e=add(box,"details");add(e,"summary","Receipt SHA-256");add(e,"code",pin)}
    }
  }
}
get("publication").onclick=()=>draw(0,0);
get("rules").onclick=()=>draw(1,data[1].choices.length-1);
get("filter").onchange=()=>list();get("search").oninput=()=>list();
draw(0,0);
"""
