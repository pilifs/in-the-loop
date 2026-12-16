"""Inspect the scope of a budget fork. The reader recomputes every returned choice."""
from base64 import b64encode
from hashlib import sha256

from . import encode
from .page import STYLE


def _compact(data):
    # Hundreds of targets can share the same affected set. Store it once.
    seen, offers = {}, []

    def choice(row, name):
        offer = row[name]
        if "added" in offer:
            offer = dict(jobs=offer["jobs"], reached=sorted(row["target"] + offer["added"]))
        pin = encode(offer)
        if pin not in seen:
            seen[pin] = len(offers)
            offers.append(offer)
        return seen[pin]

    def rows(items):
        return [dict(row, **{name: choice(row, name) for name in ("estimate", "prepared", "job")}) for row in items]

    return dict(data, cases=rows(data["cases"]), questions=rows(data["questions"]), offers=offers)


def render(data):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    payload = encode(_compact(data)).decode().replace("<", r"\u003c")
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Budget forks · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private planner <code id="revision"></code></div></header>
<noscript>This offline planner needs JavaScript to display the comparison.</noscript>
<main class="wrap">
<div class="headline"><h1>Which results can reopen alone?</h1><span id="coverage"></span></div>
<p>A changed budget blocks reuse of the recorded result and answers that depend on it. Fresh outcomes stay open.</p>
<div id="totals" aria-label="How often can each target reopen alone?"></div>
<div class="review">
<details id="catalog"><summary>Find a target</summary>
  <div class="actions" id="mode" role="group" aria-label="Target type">
    <button id="cases">Assessments</button><button id="questions">Questions</button>
  </div>
  <input id="search" type="search" placeholder="Find a PR, assessment or question" aria-label="Search targets"
    autocomplete="off" spellcheck="false">
  <div class="line pager"><span role="status" id="count"></span>
    <select id="filter" aria-label="Filter by impact">
      <option value="all">All targets</option><option value="exact">Alone</option>
      <option value="more">Needs others</option><option value="none">Unreachable</option>
    </select>
  </div>
  <div id="list" role="group" aria-label="Matching targets"></div>
</details>
<article aria-label="Budget options">
  <div id="selected" role="status" tabindex="-1"></div>
  <div id="choices" role="group" aria-label="Group requests by"></div>
  <p id="rule"></p>
  <div id="outcome" role="status"></div>
  <div id="approval" hidden><label><input type="checkbox" id="accept"><span id="permission"></span></label></div>
  <div class="line" id="export"><span id="scope"></span><button id="save">Save pick ↓</button></div>
  <div id="evidence"></div>
</article></div>
<details><summary>How to check a pick and read the limits</summary>
  <p id="limits"></p>
  <p>The planner minimizes additional linked questions, then changed requests, then groups.
  An individual job gives the finest choice available. Reopening other questions can still be unavoidable when they share inputs.</p>
  <p>The local witness covered the original review. The history and new picks are unsigned.
  A pick changes no policy and starts no jobs. Keep the data private and use a trusted reader with an independently obtained journal digest.</p>
  <code id="command" class="source"></code><p id="parent"></p>
</details>
</main><script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
body {font-variant-numeric:tabular-nums}
.review {grid-template-columns:minmax(0,30%) minmax(0,1fr)}
#catalog {margin:0}
#totals {grid-template-columns:repeat(3,minmax(0,1fr));margin-bottom:16px}
#totals div {background:#e0efec;border-radius:8px;padding:10px 15px}
#totals span:before {display:none}
#totals span {font-size:13px;color:#365553;display:block}
#totals em {font-style:normal;font-weight:650}
#totals b {color:#064e49}
#mode {margin:12px 0 8px}
#mode button {flex:auto}
#mode [aria-pressed=true] {color:white;background:#0f4847}
select {font:inherit;color:inherit;border:0;border-radius:5px;background:#eef3f2;padding:6px}
#list {max-height:56vh}
#list button {overflow-wrap:anywhere}
#list small {display:block;margin-top:3px}
#list .tag {float:right;margin-left:8px}
h2 {font:650 22px/1.25 system-ui;letter-spacing:-.02em;margin:4px 0}
#choices {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:16px}
#choices button {text-align:left;padding:12px}
#choices strong {display:block;margin:6px 0 2px;color:var(--tone);font-size:clamp(15px,1.35vw,19px);letter-spacing:-.02em}
#choices small {display:block;font-weight:500;font-size:12px}
#choices [aria-pressed=true] {border-color:var(--teal);box-shadow:inset 0 0 0 1px var(--teal);background:#ecf8f4}
#rule {font-size:13px;margin:10px 0}
#outcome details {margin:8px 0;padding:6px 0;border:0}
#outcome button {margin:0 5px 5px 0;text-align:left}
#approval {background:#fff2df;color:#78340d;margin-top:8px;padding:10px;border-radius:6px}
#approval label {display:flex;align-items:center;gap:8px;font-size:14px;cursor:pointer}
#accept {width:17px;height:17px;accent-color:#914110}
#export[hidden] {display:none}
#export {background:#edf4f3;border-radius:7px;padding:10px 14px;margin-top:14px;font-size:14px;font-weight:600}
#save:enabled:hover {background:#0f4847}
#evidence h3 {font-size:14px;margin:16px 0 5px}
#evidence details {margin:10px 0;padding:8px 0 0}
#evidence code {display:block;font-size:12px;color:var(--muted);margin-top:3px;user-select:all}
#evidence p {margin:4px 0}
.scroll {max-height:16rem;overflow:auto;margin-top:6px;padding:3px}
@media(max-width:780px) {
  .review {grid-template-columns:1fr;gap:10px}
  #totals div {padding:6px}
  #totals b {font-size:12px}
  #totals span {font-size:12px}
  #list {max-height:36vh}
  #choices {gap:4px}
  #choices button {padding:7px 5px;font-size:12px}
  #choices strong {font-size:15px}
  #export {padding:8px}
  #coverage {font-size:14px}
}
@media(max-width:355px) {
  #choices button {padding:6px 3px;font-size:11px}
  #choices strong {font-size:14px}
}
"""


SCRIPT = r"""
const el=id=>document.getElementById(id);
const data=JSON.parse(el("report").textContent);
const {cases,questions,jobs,parentSha256}=data;
const names={estimate:"Estimate",prepared:"Preparation",job:"Job"};
for(const q of [...cases,...questions])for(const k in names){
  const o=data.offers[q[k]];
  q[k]=o.unreachable?o:{jobs:o.jobs,added:o.reached.filter(i=>!q.target.includes(i))};
}
const rules={
  estimate:"Change requests together when their purpose and numeric estimate match.",
  prepared:"Match purpose, estimate, declared readiness keys and whether the job replaces another. Only jobs with named inputs qualify.",
  job:"Allow each request to change independently, even when other jobs share its budget inputs."
};
const num=n=>n.toLocaleString("en-US");
const count=(n,label)=>num(n)+" "+label+(n===1?"":"s");
const state=o=>o.unreachable?"none":o.added.length?"more":"exact";
const tone=o=>({exact:"preserved",more:"unexpected",none:"unknown"})[state(o)];
const impact=o=>o.unreachable?"No route":o.added.length?"+"+num(o.added.length)+" more":"Alone";
function add(parent,tag,text,cls=""){
  const node=document.createElement(tag);
  node.textContent=text;
  node.className=cls;
  parent.append(node);
  return node;
}
function name(q){
  const [,,owner,repo,pr,,,assessment]=q.case.split("/");
  return owner+"/"+repo+" #"+pr+(assessment?" · "+assessment:"")+(q.id?" · "+q.id:"");
}
const mobile=matchMedia("(max-width:780px)");
el("catalog").open=!mobile.matches;
mobile.onchange=()=>el("catalog").open=!mobile.matches;
el("catalog").ontoggle=()=>{if(el("catalog").open)browse()};
el("revision").textContent=data.revision.slice(0,12);
el("coverage").textContent=num(questions.length)+" / "+num(data.questionsTotal)+" questions linked";
const attempt=data.parentCheck.scope==="all"?"":" --attempt "+data.parentCheck.scope;
el("parent").textContent="Parent journal SHA-256 · "+parentSha256;
if(!data.parentCheck.matched)add(el("selected").parentNode,"p","The parent implementation missed its goal.","notice unexpected");
el("command").textContent="python3 llm-dlc/tools/loop.py review JOURNAL --expect "+parentSha256+attempt+" --pick pick.json";
el("limits").textContent=num(data.plans)+" of "+num(data.jobsTotal)+" jobs have budget evidence. Of "+
  count(Object.keys(jobs).length,"proposed change")+", "+num(data.preparedJobs)+" have named preparation inputs and "+
  num(data.unlinked)+" reach no linked question. A declaration does not establish input availability. The search protects "+
  num(data.protectedPasses)+" exposed passes and their inputs. The comparison excludes "+
  count(data.questionsTotal-questions.length,"unlinked question")+".";
let selected=questions.find(q=>q.case.startsWith("verification/projects/apache/tika/3543/")&&q.id==="detector")||questions[0];
let mode="questions",by="prepared";
function browse(){
  for(const k of ["questions","cases"])el(k).setAttribute("aria-pressed",k===mode);
  const term=el("search").value.toLowerCase().trim(),filter=el("filter").value;
  const options=data[mode].filter(q=>(filter==="all"||state(q[by])===filter)&&
    (!term||[name(q),q.case,q.statement].join(" ").toLowerCase().includes(term)));
  el("count").textContent=num(options.length)+" · by "+names[by].toLowerCase();
  const list=el("list");
  list.replaceChildren();
  for(const q of options){
    const b=add(list,"button","");
    b.setAttribute("aria-pressed",q===selected);
    add(b,"span",impact(q[by]),"tag "+tone(q[by]));
    add(b,"span",name(q));
    add(b,"small",q.id?"#"+q.target[0]+" · "+q.state:count(q.target.length,"linked question"));
    b.onclick=()=>choose(q);
  }
  const match=list.querySelector('[aria-pressed="true"]');
  list.scrollTop=match?match.offsetTop-list.clientHeight/4:0;
  if(!options.length)add(list,"p","No matches. Try a different search or filter.");
}
function choose(q){
  selected=q;
  if(mobile.matches)el("catalog").open=false;
  show();
  browse();
  el("selected").focus();
}
function links(parent,title,indices){
  const d=add(parent,"details","");
  add(d,"summary",title);
  const list=add(d,"div","","scroll");
  for(const i of indices){
    const q=questions[i];
    add(list,"button","#"+i+" · "+name(q)).onclick=()=>{
      mode="questions";
      el("search").value="";
      el("filter").value="all";
      choose(q);
    };
  }
}
function job(parent,id){
  const j=jobs[id];
  add(parent,"strong",j.before+" s → "+j.after+" s · "+j.purpose+" · "+j.estimate+" s estimate");
  add(parent,"code",id);
  add(parent,"p",(j.replacement?"Declares a replacement":"No replacement declared")+" · "+
    count(j.users.length,"linked question")+" · "+j.status+(j.wall==null?"":" in "+j.wall+" s")+" originally");
  for(const key of j.keys)add(parent,"code","Readiness · "+key);
}
function show(){
  const title=el("selected"),panel=el("outcome"),proof=el("evidence");
  title.replaceChildren();
  add(title,"small",selected.id?"Question #"+selected.target[0]+" · "+selected.state+" · "+selected.verdict:
      "Assessment · "+count(selected.target.length,"linked question"));
  add(title,"h2",name(selected));
  if(selected.statement)add(title,"p",selected.statement);
  for(const k in names){
    const b=el(k),o=selected[k];
    b.replaceChildren();
    b.setAttribute("aria-pressed",k===by);
    add(b,"span",names[k]);
    add(b,"strong",impact(o),tone(o));
    add(b,"small",o.jobs?count(o.jobs.length,"changed job"):count(o.unreachable.length,"unreachable target"));
  }
  el("rule").textContent=rules[by];
  const offer=selected[by],extra=offer.added?.length;
  panel.replaceChildren();
  proof.replaceChildren();
  el("export").hidden=Boolean(offer.unreachable);
  el("accept").checked=false;
  el("approval").hidden=!extra;
  if(!selected.id)links(panel,"Requested questions",selected.target);
  if(offer.unreachable){
    links(panel,"Outside the reach of these budget changes",offer.unreachable);
    return;
  }
  if(extra){
    links(panel,"Inspect "+count(extra,"additional question"),offer.added);
    el("permission").textContent="Include "+count(extra,"additional question")+" in this pick.";
  }
  el("save").disabled=Boolean(extra);
  el("scope").textContent=count(selected.target.length+extra,"question")+" · "+count(offer.jobs.length,"changed request");
  const unlinked=offer.jobs.filter(k=>!jobs[k].users.length).length;
  if(unlinked)add(proof,"p","Changed requests with no linked questions · "+num(unlinked));
  const [first,...others]=offer.jobs;
  add(proof,"h3","First change in dependency order");
  job(proof,first);
  if(others.length){
    const details=add(proof,"details","");
    add(details,"summary",count(others.length,"other changed request"));
    const list=add(details,"div","","scroll");
    for(const id of others)job(add(list,"div","","source"),id);
  }
}
for(const k in names){
  const label=add(el("totals"),"div","");
  add(label,"b",names[k]);
  for(const [list,noun] of [[cases,"assessments"],[questions,"questions"]]){
    const n=list.filter(q=>state(q[k])==="exact").length;
    const stat=add(label,"span","");
    add(stat,"em",num(n)+" / "+num(list.length));
    stat.append(" "+noun);
  }
  const b=add(el("choices"),"button","");
  b.id=k;
  b.onclick=()=>{by=k;show();browse()};
}
for(const k of ["questions","cases"])el(k).onclick=()=>{
  mode=k;
  el("filter").value="all";
  el("search").value="";
  browse();
};
el("search").oninput=browse;
el("filter").onchange=browse;
el("accept").onchange=()=>el("save").disabled=!el("accept").checked;
el("save").onclick=()=>{
  const {added,jobs}=selected[by];
  if(!jobs||added.length&&!el("accept").checked)return;
  const pick={schema:"factory-budget-pick/v1",parentSha256,by,target:selected.target,added,jobs};
  const link=document.createElement("a");
  link.download="pick.json";
  link.href=URL.createObjectURL(new Blob([JSON.stringify(pick)+"\n"],{type:"application/json"}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
show();
"""
