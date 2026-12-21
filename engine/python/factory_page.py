"""Read-only display of already checked factory comparisons."""
from hashlib import sha256

from loop_review import document, encode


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


def pack_limits(history, views, protected):
    """Keep paths only once across the checked policies. Reuse the budget
    section's node and claim inventory and the common baseline gaps.
    """
    # Match the browser’s UTF-16 sort, including supplementary characters.
    keys = sorted(history.nodes, key=lambda k: k.encode("utf-16-be"))
    index = {k: i for i, k in enumerate(keys)}
    paths, locations = [], {}

    def store(row):
        key = encode(row)
        if key not in locations:
            locations[key] = len(paths)
            paths.append(row)
        return locations[key]

    rows = []
    for v in views:
        if v["missing"] != views[0]["missing"]:
            raise ValueError("policy changed the evidence gaps")
        rows.append(dict(v, paths={i: store(p) for i, p in v["paths"].items()},
                         states="".join(s[0] for s in v["states"]), missing=None,
                         affected=[index[k] for k in v["affected"]]))
    return dict(rows=rows, paths=paths, protected=protected, missing=views[0]["missing"])


def section(history, choices, report, **stats):
    return dict(history=history.pin, choices=choices, stats=stats,
                nodes={n.id: [n.kind, n.basis, n.sha256] for n in history.nodes.values()},
                claims=[[c.id, c.verdict, c.evidence, c.context, q.get("statement")]
                        for c, q in zip(history.claims.values(), report["questions"], strict=True)])


def sessions(session, study):
    """Only the verified counts and labels needed for the offline view."""
    labels = [dict(position=r["position"], repo=r["repository"], edited=r["id"] == session["edit"],
                   phase="branch" in r) for r in session["turns"]]
    policies = [dict({k: v for k, v in p.items() if k != "comparison"},
                     digest=sha256(encode(p["comparison"])).hexdigest()) for p in study["policies"]]
    return dict(before=study["before"], pin=study["parent"], turns=labels, policies=policies,
                protect=len(session["citations"]))


def starts(study):
    """Keep the goal, digest, witnesses and totals. Recheck the full receipts offline."""
    plans = [dict({key: v for key, v in row.items() if key not in ("comparison", "segments")},
                  digest=sha256(encode(row)).hexdigest()) for row in study["plans"]]
    return dict(study, plans=plans, pin=sha256(encode(study)).hexdigest())


def render(publication, budgets):
    return document.render("Consequence review", BODY, [publication, budgets], STYLE, SCRIPT).encode()


BODY = """
<header><div class="wrap bar"><strong><span>↳</span> In the Loop</strong> <span>Consequence review</span>
<small>Private · December 2026</small></div></header>
<main class="wrap">
<nav aria-label="Study"><button id="publication">Shared conversation</button>
<button id="rules">Budget alternatives</button><button id="limits">Set a limit</button></nav>
<section id="intro"><div><div class="kicker" id="label"></div><h1 id="title"></h1><p id="lede"></p></div>
<div id="visual"></div></section>
<section id="packet" hidden>
<div class="kicker">Checked handoff · Pulsar #25988</div>
<h2 id="draftTitle"></h2>
<div class="row" id="steps"></div>
<p id="draftLimit"></p>
<details><summary>Inspect the evidence boundary</summary><p id="draftEvidence"></p>
<code id="draftPins"></code></details></section>
<details id="fresh" hidden>
<summary>Where would a fresh conversation protect these citations?</summary>
<div class="split">
<div>
<label for="editSet">Which effort changes should we separate?</label>
<select id="editSet"></select>
<h2 id="startTitle" aria-live="polite"></h2>
<p id="startResult"></p>
<div class="caution"><strong id="startCost"></strong><p id="startNote"></p></div>
</div>
<div><div class="kicker">Recorded turns · in order</div>
<div id="turns"></div>
<small>Edit changes effort. Start drops the previous conversation. Same keeps those settings. All worker inputs remain, and outcomes can still change.</small>
<p id="startRule"></p></div>
</div>
<details><summary>Check the scope and replay this question</summary>
<p id="startScope"></p><code id="startPins"></code></details>
</details>
<details id="sessions" hidden>
<summary>Could two conversations keep the Pulsar review separate?</summary>
<div class="split">
<div>
<div class="kicker">Future workflow · two sessions</div>
<h2 id="outcome" aria-live="polite"></h2>
<p id="pairs"></p>
<label for="pickSplit">Choose a grouping</label>
<select id="pickSplit"></select>
<div id="quick" class="row"></div>
<div id="groups"></div>
<div class="caution"><strong>Cost of adopting this split</strong><p id="adoption"></p></div>
</div>
<div><div class="kicker">Conclusions reached by each effort edit</div>
<div id="bars"></div>
<small>Each line changes one launch from xhigh to medium. Light bars show shared context. Dark bars show the proposed grouping.</small>
</div></div>
<details><summary>Follow the changed context and check the pins</summary>
<div id="moves"></div>
<p>The grouping reconnects each turn to its last predecessor in the same session. Returned job results and other requirements stay in place. The comparison counts each edit and linked claim once, even at a join. It predicts neither answers nor savings.</p>
<code id="sessionPins"></code></details>
</details>
<section id="cap" hidden>
<div class="tune">
<div><div class="row"><label for="limit">Reopening limit</label>
<input id="amount" type="number" min="0" aria-label="Maximum conclusions to reopen"></div>
<input id="limit" type="range" min="0" step="1">
<div id="preset" class="row"></div>
<p id="change" aria-live="polite"></p></div>
<div><div class="kicker">Most edits allowed at each limit</div>
<svg viewBox="0 0 460 145" role="img" aria-label="Step chart of maximum retained edits against reopened conclusions">
<path id="line" fill="none" stroke="#086c61" stroke-width="2.6"/>
<path id="guide" fill="none" stroke="#a54315" stroke-dasharray="4,3"/>
<circle id="point" r="5" fill="#a54315"/>
<text id="top" x="43" y="20" text-anchor="end"></text>
<text id="base" x="43" y="116" text-anchor="end"></text>
<text x="56" y="137">0</text>
<text x="250" y="137" text-anchor="middle">Reopened conclusions</text>
<text id="right" x="450" y="137" text-anchor="end"></text></svg></div>
</div>
<details><summary>Inspect the proposed budget rule</summary>
<p>Apply the shorter limit only for these purposes and exact estimates in seconds. The saved drafts in limits.json use the smallest limit that selects each policy. Other inputs keep the recorded rule.</p>
<code id="bands"></code></details>
</section>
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
#cap{border:1px solid var(--line);border-radius:14px;background:white;padding:18px 22px;margin:0 0 14px}
.tune{display:grid;grid-template-columns:1fr 1fr;gap:4%;align-items:center}
.tune .row{justify-content:space-between;flex-wrap:wrap;gap:5px}
#amount{width:80px;margin:0;font-size:17px;font-weight:600;text-align:right}
#limit{margin:12px 0;accent-color:var(--teal);padding:0;cursor:pointer}
#preset{justify-content:start}
#preset button{border:1px solid var(--line);border-radius:6px;padding:5px 11px;font-size:13px}
#preset button[aria-pressed=true]{background:var(--ink);color:white}
#change{font-size:14px;margin-top:10px}
.tune svg{width:100%;font-size:13px;fill:var(--muted);display:block}
#cap details{border-top:1px solid var(--line);margin-top:10px;padding-top:10px}
@media(max-width:760px){
 .tune{grid-template-columns:1fr;gap:14px}
 #cap{padding:12px}nav{flex-wrap:wrap;gap:0 13px}
 nav{display:grid;grid-template-columns:1.2fr 1.2fr 1fr;gap:3px}
 nav button{font-size:13px;text-align:center;padding:10px 0}
}
#packet{margin-bottom:12px;padding:18px 20px;background:#e6f1ed;border-radius:12px}
#packet h2{font-size:21px}
#steps{gap:8px;margin:14px 0}
#steps span{font-size:14px;font-weight:550;background:white;padding:6px 11px;border-radius:6px}
#fresh,#sessions{margin:0 0 20px;padding:15px 20px;background:white;border:1px solid var(--line);border-radius:12px}
#fresh>summary,#sessions>summary{color:var(--teal);font-weight:700}
#fresh{margin-bottom:10px}
#fresh label{margin:0}
#startTitle{margin-top:16px}
#startNote{overflow-wrap:anywhere}
#turns{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:5px;margin:10px 0}
#turns div{border-radius:6px;padding:6px 0;text-align:center;background:#eff2f2;color:#405156}
#turns strong{display:block;font-size:16px;font-variant-numeric:tabular-nums}
#turns span{font-size:11px}
#turns .edited{background:#feeadb;color:#893006}
#turns .fresh{background:var(--teal);color:white}
#turns .edited.fresh{box-shadow:inset 0 4px #ed9557}
#startRule{font-size:14px;color:var(--ink)}
@media(max-width:430px){#turns{grid-template-columns:repeat(3,minmax(0,1fr))}}
.split{display:grid;grid-template-columns:1fr 1fr;gap:6%;margin:20px 0 10px;color:var(--ink)}
.split>*{min-width:0}
.split label{margin-top:16px}
#quick{margin:9px 0 14px}
#quick button{font-size:13px;padding:5px 9px;border:1px solid var(--line);border-radius:6px}
#quick button[aria-pressed=true]{background:var(--teal);color:white}
#groups{font-size:14px}
.caution{margin-top:15px;padding:12px 16px;font-size:14px;background:#fff3e6;border-left:3px solid var(--amber)}
.caution p{margin-bottom:0}
#bars{margin:12px 0}
#bars>div{display:grid;grid-template-columns:146px 1fr 74px;gap:8px;align-items:center;font-size:13px;padding:4px 0}
#bars .focus{font-weight:bold;color:var(--teal)}
#bars b{text-align:right;font-variant-numeric:tabular-nums}
#bars i,#bars em{display:block;height:9px;border-radius:0 4px 4px 0;background:#c5d9d4}
#bars em{background:var(--teal)}
@media(max-width:900px){.split{grid-template-columns:1fr;gap:20px}}
@media(max-width:430px){#fresh,#sessions{padding:12px}#bars>div{grid-template-columns:112px 1fr 65px;gap:4px;font-size:12px}}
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
const limit=get("limit"),amount=get("amount");
const nodeKeys=Object.keys(data[1].nodes).sort();
let capChoice=0,oldHits=null;
function limitView(index) {
  const v=section.limits.rows[index], keys=nodeKeys;
  const expand={s:"supported",r:"reopened",c:"context",u:"unknown"};
  return {...v,affected:v.affected.map(i=>keys[i]),missing:section.limits.missing,
          states:Array.from(v.states,x=>expand[x]),
          paths:Object.fromEntries(Object.entries(v.paths).map(([i,j])=>[i,section.limits.paths[j]]))};
}
function updateCap() {
  const rows=section.limits.rows,last=rows.at(-1),max=last.counts.reopened;
  const n=view.counts.reopened, prior=rows[capChoice-1];
  oldHits=prior?prior.states:null;
  const x=k=>56+394*k/(max||1), y=k=>112-96*(k-rows[0].edits)/(last.edits-rows[0].edits||1);
  get("line").setAttribute("d","M56,112"+rows.map(v=>"H"+x(v.counts.reopened)+"V"+y(v.edits)).join(""));
  get("point").setAttribute("cx",x(n));get("point").setAttribute("cy",y(view.edits));
  get("guide").setAttribute("d","M56,"+y(view.edits)+"H"+x(n)+"V112");
  get("top").textContent=last.edits;get("base").textContent=rows[0].edits;get("right").textContent=max;
  get("preset").replaceChildren();
  for(const k of new Set([0,6,7,100,max].filter(k=>k<=max))){
    const b=add(get("preset"),"button",k===max?"Max "+fmt(k):fmt(k));
    b.setAttribute("aria-pressed",Number(limit.value)===k);
    b.onclick=()=>setCap(k);
  }
  let change="This rule uses "+fmt(n)+" of "+fmt(Number(limit.value))+" allowed reopenings.";
  if(prior){
    const changed=(s,i)=>"rc".includes(s[0])&&!"rc".includes(prior.states[i]);
    const added=view.states.filter(changed).length;
    const back=added-n+prior.counts.reopened;
    change+=" Compared with a limit of "+fmt(prior.counts.reopened)+", it retains "+fmt(view.edits-prior.edits)+
            " more edits, reopens "+fmt(added)+" new conclusions and restores "+fmt(back)+".";
  }
  get("change").textContent=change;
  get("bands").textContent="Limit "+n+String.fromCharCode(10)+Object.entries(view.bands)
    .map(([purpose,seconds])=>purpose+"  "+seconds.join(", ")).join(String.fromCharCode(10));
}
function setCap(k) {
  const focus=get("preset").contains(document.activeElement);
  const rows=data[1].limits.rows;
  limit.max=amount.max=rows.at(-1).counts.reopened;
  if(!Number.isFinite(k))k=0;
  limit.value=amount.value=Math.min(Number(limit.max),Math.max(0,Math.trunc(k)));
  capChoice=rows.findLastIndex(v=>v.counts.reopened<=Number(limit.value));
  draw(2,capChoice);
  if(focus)get("preset").querySelector('[aria-pressed="true"]')?.focus();
}
limit.oninput=()=>setCap(Number(limit.value));
amount.onchange=()=>setCap(Number(amount.value));
get("limits").hidden=!data[1].limits;
get("limits").onclick=()=>setCap(7);
const packet=data[0].handoff;
if(packet){
  get("draftTitle").textContent=packet.matched.length+" citation rows reproduced without the intervening conversation";
  const steps=get("steps");
  add(steps,"span",fmt(packet.size)+" bytes from the earlier review");
  add(steps,"b","+");add(steps,"span","Retry receipt and observations");
  add(steps,"b","→");add(steps,"span","Draft matches final rows");
  get("draftLimit").textContent="The draft changes only the cited file on each side. "+packet.outside.length+
    " questions remain outside the rule. The first operation changed for "+packet.changedOperation.join(", ")+
    ". Reproducing a draft does not establish what a reviewer would choose.";
  get("draftEvidence").textContent="The earlier review, both plans and the retry request were available before turn 16. "+
    "The retry returned at turn 18. Both workers bound the same observation bytes. Only the final check reads the later review. "+
    "Matched "+packet.matched.join(", ")+". Outside the rule "+packet.outside.join(", ")+".";
  get("draftPins").textContent=[["Citation inventory",packet.pin],["Observations",packet.observations],
    ["Handoff",packet.handoff],["Draft",packet.draft]].map(([label,pin])=>label+"  "+pin).join(String.fromCharCode(10));
}
const sessions=data[0].sessions;
const fresh=data[0].fresh;
function showStart(index) {
  const plan=fresh.plans[index],possible=plan.cost!==null;
  const strip=get("turns");strip.replaceChildren();
  for(const t of sessions.turns){
    const edit=plan.changes.includes(t.position),reset=plan.starts.includes(t.position);
    const tile=add(strip,"div",null,(edit?"edited ":"")+(reset?"fresh":""));
    add(tile,"strong",t.position);
    add(tile,"span",reset?"Start":edit?"Edit":"Same");
    tile.title=t.repo+(t.phase?" · launch":" · return");
    tile.setAttribute("aria-label","Turn "+t.position+" · "+tile.title+(edit?" · edit":"")+(reset?" · start fresh":""));
  }
  get("startTitle").textContent=possible?(plan.cost?"Start fresh at turn"+(plan.cost===1?" ":"s ")+plan.starts.join(", "):
    "No new boundary needed"):"Conversation changes alone cannot protect the citations";
  get("startResult").textContent=possible?"This is the minimum to separate all "+fresh.protect+
    " citations. Linked claims reached by the selected edits · "+plan.before+" → "+plan.after+".":
    plan.exposed+" citations still depend on the edited work through other inputs.";
  get("startCost").textContent=possible?"Adoption reopens "+plan.reopened+" linked claims":"A path that no fresh start can remove";
  get("startNote").textContent=possible?"Jobs reached · "+plan.jobs+". Linked refutations retaining support · "+plan.supported+" of "+fresh.refuted+
    ". New decisions still need evidence.":plan.bypass.join(" → ");
  get("startRule").textContent=plan.rule?"These starts follow one rule. Start fresh when switching from another repository to a supplemental assessment for "+fresh.owner+".":
    possible?"This proposal describes positions in this history. Check the launch rule before applying it elsewhere.":"All recorded job and return dependencies stay in place.";
  get("startScope").textContent=fmt(fresh.claims)+" linked claims · "+fresh.incomplete+" incomplete · "+fresh.omitted+
    " omitted. Every fresh start costs one. This analysis holds the workflow structure fixed and predicts no savings.";
  get("startPins").textContent=["python3 session_review.py . --fresh "+plan.goal+" --expect "+fresh.parent,
    "Fresh starts  "+fresh.pin,"Selected comparison  "+plan.digest].join(String.fromCharCode(10));
}
if(fresh){
  const sel=get("editSet");
  fresh.plans.forEach((p,i)=>{
    const t=sessions.turns[p.changes[0]-1];
    add(sel,"option",p.goal==="outside"?"All launches outside "+fresh.owner:p.goal==="all"?"All launches":
      "Turn "+t.position+" · "+t.repo).value=i;
  });
  sel.onchange=()=>showStart(Number(sel.value));showStart(0);
}
function showSplit(index) {
  const {policies,turns,before,pin,protect}=sessions;
  const choice=policies[index];
  get("pickSplit").value=index;
  for(const b of get("quick").children)b.setAttribute("aria-pressed",Number(b.value)===index);
  get("outcome").textContent=choice.exposed?
    choice.exposed+" of "+protect+" citations would still depend on the edited review":
    "The Resilience4j edit no longer reaches the "+protect+" citations";
  get("pairs").textContent=fmt(before.reduce((a,b)=>a+b))+" → "+fmt(choice.pairs)+
    " edit and claim pairs across "+before.length+" proposals. Compared all "+policies.length+" two-session splits by repository.";
  const groups=get("groups");groups.replaceChildren();
  for(const value of ["A","B"]){
    const line=add(groups,"p");add(line,"strong",value+"  ·  ");
    line.append(Object.keys(choice.groups).filter(k=>choice.groups[k]===value).map(k=>k.split("/")[1]).join(", "));
  }
  get("adoption").textContent=choice.boundaries.length+" turns change context. That reaches "+choice.jobs+
    " jobs and reopens "+choice.reopened+" historical conclusions. A new Pulsar review is still required.";
  const bars=get("bars");bars.replaceChildren();
  const maximum=Math.max(...before);
  const label=t=>t.position+" · "+t.repo.split("/")[1];
  turns.filter(t=>t.phase).forEach((t,i)=>{
    const row=add(bars,"div",null,t.edited?"focus":"");
    add(row,"span",label(t));
    const bar=add(row,"i");bar.style.width=100*before[i]/maximum+"%";
    add(bar,"em").style.width=100*choice.affected[i]/(before[i]||1)+"%";
    add(row,"b",before[i]+" → "+choice.affected[i]);
  });
  const moves=get("moves");moves.replaceChildren();
  for(const [to,old,next] of choice.boundaries){
    add(moves,"p",label(turns[to-1])+" follows "+(next?label(turns[next-1]):"a fresh start")+" instead of "+label(turns[old-1]));
  }
  get("sessionPins").textContent="Session  "+pin+"\\nProposed partition  "+choice.digest;
}
if(sessions){
  const pick=get("pickSplit"),policies=sessions.policies;
  const best=policies.findIndex(p=>!p.exposed);
  const smallest=policies.reduce((a,b)=>!b.exposed&&b.reopened<a.reopened?b:a,policies[best]);
  for(const [text,index] of [["Keep Pulsar separate",best],["Fewest pairs",0],["Least to reopen",policies.indexOf(smallest)]]){
    const button=add(get("quick"),"button",text);button.value=index;
    button.onclick=()=>showSplit(index);
  }
  policies.forEach((p,i)=>{
    add(pick,"option",(i+1)+" · "+fmt(p.pairs)+" pairs · "+p.exposed+" exposed").value=i;
  });
  pick.onchange=()=>showSplit(Number(pick.value));showSplit(best);
}
function draw(which,choice,keep=false) {
  get("packet").hidden=!!which||!packet;
  get("fresh").hidden=!!which||!fresh;
  get("sessions").hidden=!!which||!sessions;
  const previous=keep?selected:null;
  tab=which;section=data[which?1:0];view=which===2?limitView(choice):section.choices[choice];
  affected=new Set(view.affected);missing=new Set(view.missing);
  const s=view.counts;
  get("publication").setAttribute("aria-pressed",!tab);
  get("rules").setAttribute("aria-pressed",tab===1);
  get("limits").setAttribute("aria-pressed",tab===2);
  get("cap").hidden=tab!==2;
  get("label").textContent=tab?"Runner policy · "+fmt(section.stats.total)+" jobs":"Resilience4j #2506 → Pulsar #25988";
  get("title").textContent=tab?fmt(view.edits)+" edits retain support for "+fmt(s.supported)+" conclusions":
    "Why "+s.context_only+" Pulsar citations need a new review";
  get("lede").textContent=tab?"Following shared conversations reveals "+fmt(section.stats.extra)+" more losses under the original edits. Each option protects more evidence by keeping whole groups of jobs on their old budgets. The rule can see only purpose and estimated duration.":
    "Both tests had already been requested. Reducing effort on Resilience4j changes the shared conversation before Pulsar resumes. The measurements still apply. The choice of which one to cite needs fresh support.";
  if(tab===2){
    get("title").textContent=fmt(view.edits)+" of "+fmt(section.choices[0].edits)+" edits fit this limit";
    get("lede").textContent="Keep all "+section.limits.protected+" linked refutations and avoid every known pass crossing. The rule uses job purpose and estimated duration. Each conclusion counts once. Try limits 6 and 7.";
    updateCap();
  }
  const visual=get("visual");visual.replaceChildren();
  const stats=tab?[["Request changes",fmt(view.edits)],["Historical pass crossings",view.crossings],["Conclusions reopened",s.reopened]]:
    [["Measurements retained per citation",section.stats.retained],["Only the citation needs support",s.context_only],["Other conclusions reopened",s.reopened-s.context_only]];
  for(const [label,value] of stats) {
    const r=add(visual,"div",null,"stat");add(r,"span",label);add(r,"strong",value);
  }
  const options=get("options");options.replaceChildren();
  if(tab===1)section.choices.forEach((opt,i)=>{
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
  if(tab===2)get("pins").textContent+="\\nPlan  "+view.plan+"\\nRule  "+view.rule;
  const filter=get("filter");filter.replaceChildren();
  if(tab===2&&oldHits){
    for(const [key,title] of [["new","Newly reopened"],["back","Restored"]]){
      const opt=add(filter,"option",title+" since limit "+section.limits.rows[capChoice-1].counts.reopened);
      opt.value=key;
    }
  }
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
    if(filter==="new"||filter==="back"){
      const is="rc".includes(state[0]),was="rc".includes(oldHits[i]);
      if(is===was||is!==(filter==="new"))return;
    }
    if(filter==="shared"&&!view.experiment.rows.includes(i))return;
    if(!["all","shared","new","back"].includes(filter) && state!==filter && !(filter==="refuted" && verdict==="refuted") &&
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
