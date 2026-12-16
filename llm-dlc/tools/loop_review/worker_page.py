"""A private, offline comparison of precomputed worker ceilings."""
from base64 import b64encode
from hashlib import sha256
import json

from .page import STYLE


def render(views, evidence, limit):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    payload = json.dumps(dict(views=views, evidence=evidence, limit=limit), sort_keys=True,
                         allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Worker capacity · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="rev"></code></div></header>
<noscript>This local file needs JavaScript to display the comparisons.</noscript>
<main class="wrap">
<div class="headline"><h1>Worker capacity</h1><span id="coverage"></span></div>
<div class="line"><strong>Choose a worker ceiling</strong><small>Minimum conflicts · <b>Minimum historical passes</b></small></div>
<div id="choices" role="group" aria-label="Worker ceiling"></div>
<section id="edit" aria-label="Review summary" role="status">
  <strong id="impact"></strong><p id="scope"></p><p id="risk"></p>
</section>
<details><summary id="unknown"></summary><div id="gaps"></div>
  <p>Tied starts remain individually unknown. Their unavoidable excess counts once in the minimum.
  Other missing intervals can hide more conflicts. No job ran during this comparison.</p>
</details>
<div class="toolbar"><small id="count"></small><div>
  <button id="alert" hidden>First violation →</button><button id="outside">Outside scope →</button>
  <button id="tie">First tie →</button><button id="first">First conflict →</button>
</div></div>
<div class="review">
  <section id="catalog" aria-label="Conflicts, violations and tied starts">
    <input id="search" type="search" aria-label="Find a job or peer" placeholder="Find a job or peer" autocomplete="off">
    <div id="list"></div>
  </section>
  <article id="job" aria-label="Selected observation" tabindex="-1"></article>
</div>
<details><summary>Reproduce the selected comparison offline</summary>
<p>Run the command with the reader and history. Check the report against the selected digest.</p>
<code class="source" id="command" tabindex="0"></code><div id="pins"></div></details></main>
<script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
#choices {display:grid;grid-template-columns:repeat(auto-fit,minmax(56px,1fr));gap:5px;margin:10px 0}
#choices button {padding:6px 2px;font-variant-numeric:tabular-nums}
#choices [aria-pressed=true] {box-shadow:inset 0 0 0 2px var(--teal);background:#e6f2ef}
#choices svg {display:block;width:100%;height:65px;margin:5px 0;background:#edf1f0}
#choices small {display:block;font-size:12px}
#choices strong {display:block;background:#e6eeed;border-radius:4px;margin:5px 2px 0;padding:2px}
#choices [aria-pressed=true] strong {background:var(--teal);color:white}
.line b,#choices small {color:var(--teal)}
#alert,#risk {color:#9a3614}
#risk:empty {display:none}
.levels {display:flex;gap:4px;flex-wrap:wrap}
.levels button {padding:4px 7px;color:var(--tone);background:var(--tint);border-color:transparent}
.levels [aria-pressed=true] {border-color:currentColor}
.levels button:hover:enabled {background:white;border-color:currentColor}
h3 {font-size:14px;margin:16px 0 6px}
#list {margin-top:8px}
#list button,#job summary {overflow-wrap:anywhere}
#list small {margin-left:6px}
#job details {margin-top:8px;padding:8px 0 2px}
#job summary {font:12px/1.55 ui-monospace,monospace}
#command {user-select:all}
@media(max-width:780px){
  .bar {min-height:44px;font-size:12px}
  #coverage {font-size:13px}
  #choices {grid-template-columns:repeat(auto-fit,minmax(45px,1fr));gap:4px}
  #choices button {padding:4px 0;font-size:12px}
  #choices svg {height:34px}
  #edit {padding:10px}
  #job {grid-row:1}
  #list {max-height:40vh}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id),num=n=>n.toLocaleString("en-US");
const {views,evidence,limit}=JSON.parse(el("report").textContent),box=el("job");
let items,selected,ceiling;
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
function witness(id,open=false){
  const f=evidence[id],d=add(box,"details");
  d.open=open;
  add(d,"summary",id+" · "+(f?.status ?? "unknown"));
  if(!f){add(d,"p","No receipt available.");return;}
  add(d,"p",(f.purpose ?? "Unknown purpose")+" · admitted "+(f.admittedAt ?? "unknown"));
  add(d,"p",(f.startedAt ?? "Unknown start")+" → "+(f.finishedAt ?? "unknown finish"));
  if(f.assignment)pin(d,"Assignment",JSON.stringify(f.assignment));
  pin(d,"Runner group",f.group);
  pin(d,"Runner revision",f.runnerCommit);
  pin(d,"Runner digest",f.runnerDigest);
}
function inspect(item){
  selected=item;
  box.replaceChildren();
  for(const b of el("list").children)b.setAttribute("aria-pressed",b.item===item);
  if(!item){add(box,"p",items.length?"No matching jobs.":"No identified conflicts, tied excess or baseline violations.");return;}
  const r=item;
  if(r.members){
    add(box,"strong","Tied starts · "+r.at);
    add(box,"div","At least "+r.extra+" of "+r.members.length+" starts conflict, including at least "+r.passes+
      " historical passes. The clock cannot identify which jobs.","notice flag");
    if(r.unexpected)add(box,"p","At least "+r.unexpected+" changes fall outside the declared scope.","unexpected");
    add(box,"h3","Started in the same second");
    for(const id of r.members)witness(id);
  }else{
    add(box,"span",r.violations.length?"Baseline violation":r.outcome,"tag "+(r.violations.length?"alert":r.outcome));
    add(box,"h2",r.id);
    add(box,"div",r.violations.join(" · ") || r.reason,"notice "+(r.violations.length?"alert":r.outcome));
    add(box,"p","Ceiling "+r.original+" → "+r.proposed+" · "+(r.basis==="claim"?"":"at least ")+r.occupied+
      " occupied · "+(r.basis==="claim"?"":"at least ")+r.required+" required"+(r.assignment?.early?" including a slot reserved for foreground work":""));
    const checks=evidence[r.id]?.checks;
    if(checks){
      add(box,"h3","Compare this job at another ceiling");
      const levels=add(box,"div",null,"levels");
      for(const v of views){
        const outcome=checks[v.limit].outcome;
        const label={intended:"Conflict",unexpected:"Conflict",preserved:"Fits",unknown:"Unknown"}[outcome];
        const button=add(levels,"button",v.limit+" · "+label,outcome);
        button.setAttribute("aria-pressed",ceiling===v.limit);
        button.onclick=()=>{choose(v,r.id);box.focus();};
      }
    }
    witness(r.id,true);
  }
  add(box,"h3","Other jobs holding slots · "+r.peers.length+" receipts");
  add(box,"p",r.basis==="claim"?"The claim records active assignment numbers even when receipts are missing.":
    "These jobs started before admission and finished after the observed start. Other slots may also have been occupied.");
  for(const id of r.peers)witness(id);
}
function show(pick){
  const q=el("search").value.trim().toLowerCase(),list=el("list");
  const matches=items.filter(r=>!q || [...(r.members ?? [r.id]),...r.peers].some(id=>id.toLowerCase().includes(q)));
  list.replaceChildren();
  for(const r of matches){
    const b=add(list,"button");
    b.item=r;
    const issue=r.violations?.length,kind=issue?"alert":r.outcome ?? "unknown";
    add(b,"span",issue?"Violation":r.outcome ?? "Tied starts","tag "+kind);
    add(b,"small",r.at ?? r.admittedAt);
    add(b,"code",r.id ?? r.members.length+" jobs · at least "+r.extra+" conflicts");
    b.onclick=()=>{inspect(r);if(matchMedia("(max-width:780px)").matches)box.focus();};
  }
  el("count").textContent=num(matches.length)+" of "+num(items.length)+" observations";
  inspect(matches.includes(pick)?pick:matches[0]);
  list.scrollTop=list.querySelector("[aria-pressed=true]")?.offsetTop ?? 0;
}
function choose(v,tracked=null){
  ceiling=v.limit;
  const s=v.summary;
  items=[...v.rows,...v.ties];
  for(const b of el("choices").children)b.setAttribute("aria-pressed",Number(b.value)===v.limit);
  el("rev").textContent=v.revision.slice(0,12);
  el("coverage").textContent=num(s.total)+" jobs · "+num(s.exact)+" claim snapshots · "+num(s.bounded)+" clock bounds";
  el("impact").textContent="Ceiling "+v.limit+" · at least "+num(s.minimum)+" conflicts including at least "+num(s.minimumPasses)+" historical passes";
  el("scope").textContent=num(s.changed)+" identified ("+num(s.intended)+" intended, "+num(s.unexpected)+" outside scope) · "+
    num(v.ties.length)+" unresolved groups · "+num(s.preserved)+" preserved. Allowed purposes · "+(v.allow.join(", ") || "none")+". "+
    "Each comparison holds other jobs on their recorded schedule. Later outcomes remain open.";
  el("risk").textContent=[s.sourceGaps?"Partial import · "+num(s.sourceGaps)+" source gaps · only the retained jobs were compared":"",
    s.violations?num(s.violations)+" baseline violations":"",s.extraUnexpected?
    "At least "+num(s.extraUnexpected)+" additional conflicts outside scope in tied groups":""].filter(Boolean).join(" · ");
  el("unknown").textContent=num(s.unknown)+" individually unknown · What limits this comparison?";
  el("gaps").replaceChildren();
  for(const [reason,n] of Object.entries(s.gaps))add(el("gaps"),"p",num(n)+" · "+reason);
  el("command").textContent=v.command;
  el("pins").replaceChildren();
  pin(el("pins"),"Git commit",v.revision);
  pin(el("pins"),"History SHA-256",v.historySha256);
  pin(el("pins"),"Report SHA-256",v.reportSha256);
  const first=v.rows.find(r=>r.id===s.first),alert=v.rows.find(r=>r.violations.length);
  el("alert").hidden=!alert;
  for(const [id,r] of Object.entries({first,alert,tie:v.ties[0],outside:items.find(r=>r.outcome==="unexpected" || r.unexpected)})){
    el(id).disabled=!r;
    el(id).onclick=()=>{el("search").value="";show(r);box.focus();};
  }
  el("search").value="";
  const here=v.rows.find(r=>r.id===tracked);
  show(here ?? alert ?? first);
  if(tracked && !here){
    const item=evidence[tracked];
    inspect({...item.observation,...item.checks[v.limit]});
  }
}
const max=Math.max(1,...views.map(v=>v.summary.minimum));
for(const v of views){
  const s=v.summary,b=add(el("choices"),"button",num(s.minimum));
  b.value=v.limit;
  b.title=v.limit+" workers · minimum "+num(s.minimum)+" conflicts including "+num(s.minimumPasses)+" passes";
  b.setAttribute("aria-label",b.title);
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("aria-hidden","true");
  b.append(svg);
  for(const [n,color] of [[s.minimum,"#e09754"],[s.minimumPasses,"#07756a"]]){
    const rect=document.createElementNS(svg.namespaceURI,"rect"),height=100*n/max;
    for(const [k,x] of Object.entries({x:"14%",width:"72%",y:(100-height)+"%",height:height+"%",fill:color}))rect.setAttribute(k,x);
    svg.append(rect);
  }
  add(b,"small",num(s.minimumPasses));
  add(b,"strong","≤"+v.limit);
  b.onclick=()=>choose(v);
}
el("search").oninput=()=>show(selected);
choose(views.find(v=>v.limit===limit));
"""


def chart(comparison, report):
    """Reuse the verified projection across all ceilings. The browser only selects one."""
    from . import digest, encode
    data, limit, allow = comparison.data, report["limit"], report["allow"]
    maximum = max((row.get("original", 1) for row in report["rows"]), default=1)
    # Keep very wide pools readable. Include the selected ceiling even if above the pool.
    values = {1, maximum, limit}
    values.update(range(1, maximum, max(1, (maximum + 15) // 16)))
    views, evidence, observations = [], {}, {}
    for n in sorted(values):
        alt = report if n == limit else comparison.view(workers=n)
        pin = digest(encode(alt))
        command = [f"python3 -I -S reader.pyz workers jobs.loop --limit {n}"]
        command.extend("--allow " + p for p in allow)
        command.append("--expect " + pin)
        rows = [r for r in alt["rows"] if r["outcome"] in ("intended", "unexpected") or r["violations"]]
        for r in rows:
            observations.setdefault(r["id"], dict(observation=r, checks={}))
        # The first limit is one, so any job that can conflict already
        # appeared. Preserve that row for side-by-side comparisons.
        for row in alt["rows"]:
            if row["id"] in observations:
                observations[row["id"]]["checks"][n] = {k: row[k] for k in ("outcome", "reason", "proposed")}
        views.append(dict(alt, command=" ".join(command), reportSha256=pin, rows=rows))
    for fact in data["history"]["jobs"]:
        key = fact["id"]
        worker = data["inputs"].get(key, {}).get("worker")
        if worker and (key in observations or worker.get("assignment") or fact.get("admittedAt")):
            evidence[key] = dict(group=worker["group"], assignment=worker.get("assignment"),
                                 **observations.get(key, {}),
                                 **{k: fact.get(k) for k in ("id", "purpose", "status", "admittedAt",
                                                            "startedAt", "finishedAt", "runnerCommit", "runnerDigest")})
    return render(views, evidence, limit).encode(), views
