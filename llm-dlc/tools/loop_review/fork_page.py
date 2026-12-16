"""Browse the reader's checked phase forks and download a selected proposal offline."""
from base64 import b64encode
from hashlib import sha256

from . import digest, encode
from .page import STYLE


def _view(report, sha):
    return dict(report, reportSha256=sha, branch=encode(report["branch"]).decode() + "\n")


def _delta(base, alternative):
    """Share unchanged rows. Each changed row is replaced whole, including any missing fields."""
    patch = _view(alternative, digest(encode(alternative)))
    for name in ("rows", "questions"):
        pairs = zip(base[name], alternative[name], strict=True)
        patch[name] = {str(i): new for i, (old, new) in enumerate(pairs) if old != new}
    return patch


def _parts(raw, **values):
    """Keep canonical bytes, including numeric spellings, between the few digests that can change."""
    result, start = [], 0
    for i, name in sorted((raw.index(v), k) for k, v in values.items()):
        if i < start or raw.count(values[name]) != 1:
            raise ValueError("ambiguous brief template")
        result.extend((raw[start:i].decode("ascii"), name))
        start = i + len(values[name])
    return [*result, raw[start:].decode("ascii")]


def _editor(evidence, generation):
    """A byte change stops at setup. All changes therefore have the same dependent outcomes."""
    from . import phase_replay, proof_fork

    row = next((r for r in evidence["launches"] if r["generation"] == generation and r["stage"] == "setup"), None)
    if not row or not row.get("briefSha256"):
        return None
    marker = digest(encode(["brief-template/v1", generation, row["briefSha256"]]))
    changed = proof_fork.review(evidence, generation=generation, stage="setup", replacementBriefSha256=marker)
    setup = next(r for r in changed["rows"] if r["run"] == row["run"])
    holes = dict(brief=marker.encode())
    request = None
    if "after" in setup:
        request = _parts(phase_replay.request_bytes(setup, setup["proposed"], marker), **holes)
        holes["after"] = setup["after"].encode()
    # The branch binds the report without itself. The external pin covers both.
    full = encode(changed)
    branch = changed.pop("branch")
    body, saved = encode(changed), encode(branch)
    return dict(original=row["briefSha256"], request=request, body=_parts(body, **holes),
                branch=_parts(saved, brief=marker.encode(), review=branch["reviewSha256"].encode()),
                full=_parts(full, body=body[1:-1], branch=saved))


def render(report, sha, alternatives=(), *, evidence=None):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    data = _view(report, sha)
    data["alternatives"] = [_delta(report, r) for r in alternatives]
    if evidence is not None and report["generation"]:
        data["editor"] = _editor(evidence, report["generation"])
    payload = encode(data).decode().replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Proof run fork · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="rev"></code></div></header>
<noscript>This local file needs JavaScript to display the comparison.</noscript>
<main class="wrap">
<div class="headline"><h1 id="title">Fork a proof run</h1><span id="coverage"></span></div>
<section id="edit" aria-label="Review a fork">
  <div class="line"><strong id="scope"></strong><div class="actions">
    <button id="first">First change →</button><button id="save">Save fork ↓</button>
  </div></div>
  <label id="picker" hidden>Compare forks by blocked work <select id="choices"></select></label>
  <div id="localEdit" hidden>
    <label>Compare a local brief at setup <input type="file" id="brief"></label>
    <small>Frozen digest <code id="original"></code> · File stays on this device</small>
    <span id="briefStatus" role="status"></span>
  </div>
  <div id="impact" aria-live="polite">
    <button id="worker"></button><button id="question"></button><button id="charge"></button>
    <button id="roundCost" hidden></button>
  </div>
  <p id="basis" hidden></p>
  <p id="limits"></p>
</section>
<div id="totals" role="group" aria-label="Filter phase decisions"></div>
<div class="toolbar">
  <div id="stages" role="group" aria-label="Filter by stage"></div>
  <button id="shared">Shared setup →</button>
  <button id="session" hidden>Shared session →</button>
  <small id="count" role="status"></small>
</div>
<div class="review">
  <section id="catalog" aria-label="Phase decisions">
    <input type="search" id="search" placeholder="Find a project, run, job or question"
      aria-label="Find a project, run, job or question" autocomplete="off" spellcheck="false">
    <div id="list"></div>
  </section>
  <article id="phase" aria-label="Selected phase" tabindex="-1"></article>
</div>
<details><summary>Reproduce the fork and check the evidence</summary>
<p>Use a trusted reader and compare the digests with independent pins. This page displays recorded comparisons.
Saving a fork does not launch a run.</p>
<code id="command" class="source"></code><div id="pins"></div><p id="reach"></p>
<p>The reader compares phase inputs. It cannot reconstruct a full conversation or authenticate a provider reply.
The original charges are historical observations. The cost and outcome of new work are unknown.</p>
</details></main>
<script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
body {font-variant-numeric:tabular-nums}
.fresh {--tone:#934111;--tint:#fff0d9}
.dependent {--tone:#60429a;--tint:#f1ebfb}
#localEdit {margin:10px 0;color:#274e4c;font-size:13px}
#localEdit label {font-weight:650}
#localEdit input {width:135px;color:transparent;margin-left:4px;cursor:pointer}
#localEdit input::file-selector-button {color:var(--teal);background:white;border:1px solid #9bbab4;
          border-radius:6px;padding:6px 16px;font-weight:600;cursor:pointer}
#localEdit small,#briefStatus {font-size:13px}
#briefStatus:not(:empty) {display:block;margin-top:5px}
@media(max-width:700px){#localEdit small {display:block;margin-top:6px}}
#picker {font-size:13px;font-weight:650;color:#345851}
#picker:not([hidden]) {display:flex;align-items:center;gap:12px;margin-top:10px}
#choices {background:white;color:#163a34;padding:7px;border:1px solid #9bbab4;border-radius:6px;
          font:inherit;min-width:0;max-width:100%}
@media(max-width:520px){#picker:not([hidden]) {display:block}#choices {width:100%;margin-top:4px}}
#impact {display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px}
#impact.rounds {grid-template-columns:repeat(4,1fr)}
#impact [hidden] {display:none}
#impact button {text-align:left;border-color:#c7dfda;font-size:14px}
#impact button:hover:enabled {background:#f4fcfa;border-color:var(--teal)}
#impact strong {display:block;color:#17483f;font-size:16px}
#impact small {display:block;font-weight:500;font-size:13px}
#impact span {display:block;color:var(--teal);margin-top:5px;font-size:13px}
#edit #limits {font-size:13px}
#basis {color:#17483f}
#list {margin-top:8px}
#list button {overflow-wrap:anywhere}
#list small,article summary small {display:block;margin-top:5px;font-weight:500}
h2 {font:650 22px/1.2 system-ui;margin:0}
h3 {margin:18px 0 6px;font-size:14px}
.flow {display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:14px 0 8px}
.flow button {text-align:left;padding:10px;color:var(--tone);background:var(--tint);min-width:0;overflow-wrap:anywhere}
.flow button[aria-pressed=true] {border-color:var(--tone);box-shadow:inset 0 -3px var(--tone)}
.flow small {display:block;color:inherit;margin-top:4px}
.source {user-select:all;font-size:12px}
article details {margin-top:8px;padding:8px 0}
article button {color:var(--teal)}
article details button {margin:4px 4px 0 0;text-align:left;overflow-wrap:anywhere}
article summary code {font-size:12px}
.notice button {display:block;margin-top:6px;text-align:left}
#paths {margin-top:16px}
#paths button {font-size:12px}
#paths input {margin-top:6px;font-size:13px}
#paths details {margin:0}
.watcher {border-left:3px solid var(--teal);padding-left:10px;margin:12px 0}
.watcher small {display:block}
.sequence {max-height:16rem;overflow:auto;padding:4px;margin-top:4px}
.sequence button {display:block;width:100%;margin:0 0 4px;padding:7px 10px;color:var(--tone);
                  background:var(--tint);border-color:transparent}
.sequence button[aria-pressed=true] {border-color:var(--tone);box-shadow:inset 4px 0 var(--tone)}
.sequence small {display:block;color:inherit;font-weight:500}
@media(max-width:960px){#impact.rounds {grid-template-columns:repeat(2,1fr)}}
@media(max-width:780px){
  .bar {font-size:12px;min-height:44px}
  #coverage {font-size:13px}
  #edit {padding:9px}
  #edit p {font-size:13px;margin-top:4px}
  .toolbar button,#edit button {padding:6px;font-size:12px}
  #impact,#impact.rounds {grid-template-columns:1fr;gap:4px}
  #impact button {display:grid;grid-template-columns:1fr auto;align-items:center;gap:0 4px}
  #impact strong {font-size:13px}
  #impact small {grid-column:1/-1;font-size:12px}
  #impact span {grid-column:2;grid-row:1;font-size:12px;margin:0}
  #phase {grid-row:1}
  #list {max-height:42vh}
  #totals {grid-template-columns:repeat(5,1fr)}
  #totals button {font-size:11px}
  #totals span:before {display:none}
  .flow button {padding:8px 5px}
  .flow small {font-size:11px}
  dl {grid-template-columns:92px 1fr}
}
@media(max-width:480px){#totals {grid-template-columns:repeat(3,1fr)}}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id), num=n=>n.toLocaleString("en-US");
const base=JSON.parse(el("report").textContent), box=el("phase"), list=el("list"), search=el("search");
const labels={total:"All phases",fresh:"New work",dependent:"Dependent",preserved:"Preserved",unknown:"Unknown"};
const stages={total:"All stages",generate:"Generate",setup:"Setup",domain:"Domain"};
const short=s=>s.slice(0,12), usd=cents=>"US$"+(cents/100).toFixed(2);
const roundUSD=(micros,places=2)=>"US$"+(micros/1e6).toFixed(places);
const count=(n,word)=>num(n)+" "+word+(n===1?"":"s");
const project=r=>r.case.split("/").slice(2,4).join("/")+" #"+r.case.split("/")[4];
function add(parent,tag,text,cls){
  const item=document.createElement(tag);
  if(text!=null)item.textContent=text;
  if(cls)item.className=cls;
  parent.append(item);
  return item;
}
function pin(parent,name,value){
  if(value==null)return;
  add(parent,"small",name);
  add(parent,"code",value,"source");
}
function display(report){
for(const key of ["totals","stages","worker","question","charge","roundCost","pins"])el(key).replaceChildren();
search.value="";
const {rows,questions,summary,stage,effort,replacementBriefSha256:replacement}=report;
const {jobs:j,questions:q,costs:c,rounds}=summary;
const grouped=new Map(),owners=new Map();
for(const r of rows){
  if(!grouped.has(r.generation))grouped.set(r.generation,[]);
  grouped.get(r.generation).push(r);
  for(const job of r.jobs)owners.set(job.id,r);
}
const publishedBy=new Map();
questions.forEach((q,i)=>{
  if(!q.publication)return;
  const run=q.publication.run;
  if(!publishedBy.has(run))publishedBy.set(run,[]);
  publishedBy.get(run).push(i);
});
const linked=r=>[...new Set(r.jobs.flatMap(job=>job.questions).concat(publishedBy.get(r.run)??[]))].map(i=>questions[i]);
const setup=r=>[...new Set((r.tasks??[]).map(t=>owners.get(t.job)))].filter(owner=>owner&&owner.generation!==r.generation);
const tone={available:"preserved",blocked:"unexpected",unknown:"unknown"};
const command="python3 reader.pyz fork"+(rounds?" --rounds":"")+" --evidence phases.loop "+report.evidenceSha256;
const changed=r=>r.outcome==="fresh" || r.outcome==="dependent";
const session=report.session??[],byRun=new Map(rows.map(r=>[r.run,r]));
const lastLeg=new Map(session.map(l=>[l.run,l]));
const cut=session.findIndex(l=>{
  const owner=byRun.get(l.run);
  return changed(owner)&&l.leg===(owner.sessionBlock?.leg??1);
});
let filter="total",byStage="total",selected;
function timeline(row,focus){
  const target=session.includes(focus)?focus:session.find(l=>l.run===row.run&&l.leg===(row.sessionBlock?.leg??1));
  const d=add(box,"details");
  d.open=focus===target;
  add(d,"summary","Shared session · "+count(rounds.shared,"phase")+" · "+count(session.length,"leg"));
  add(d,"p","The starts and continuations follow Git history. A run may resume after another enters the session. "+
    "The reader leaves later work open once the conversation could change.");
  const list=add(d,"div",null,"sequence");
  for(const [i,l] of session.entries()){
    const owner=byRun.get(l.run),atCut=i===cut,later=cut>=0&&i>cut;
    const b=add(list,"button",null,atCut?"fresh":later?"dependent":"preserved");
    add(b,"strong",num(i+1)+" · "+project(owner)+" · "+(l.leg===1?"Start":"Resume · leg "+l.leg));
    add(b,"small",short(l.commit)+" · "+(atCut?"Context changes here":later?"Needs new context":cut<0?"Original session":"Before change"));
    b.setAttribute("aria-pressed",l===target);
    b.onclick=()=>jump(owner,l);
  }
  pin(d,"Selected leg",target.path);
  pin(d,"Commit",target.commit);
  d.ontoggle=()=>{
    if(!d.open)return;
    const selected=list.querySelector("[aria-pressed=true]");
    list.scrollTop=selected.offsetTop-list.offsetTop-list.clientHeight/2+selected.offsetHeight/2;
  };
}
function publication(d,path){
  const p=path.publication,publisher=byRun.get(p.run),last=lastLeg.get(p.run);
  if(path.publicationOnly)add(d,"div","All cited worker requests still match. The final review depends on a leg where the conversation may differ. "+
    "The original verdict cannot carry over to the fork.","notice dependent");
  add(d,"button","Final review · "+project(publisher)+" · Leg "+last.leg+" →")
    .onclick=()=>jump(publisher,last);
  if(p.previousJob&&p.previousJob!==p.job)add(d,"p","The earlier review cited a different job for this observation.");
  pin(d,"Job cited before the final leg",p.previousJob);
  pin(d,"Job cited at publication",p.job);
  pin(d,"Revision before the final leg",p.before);
  pin(d,"Earlier review SHA-256",p.beforeSha256);
  pin(d,"Phase finish commit",p.finish);
  pin(d,"Review SHA-256 at phase finish",p.finishSha256);
}
function published(row,paths,focus){
  const root=add(box,"section");
  root.id="paths";
  add(root,"h3","Published JVM questions · "+num(paths.length));
  const field=add(root,"input");
  field.type="search";field.placeholder="Find a question, verdict or job";
  field.setAttribute("aria-label",field.placeholder);
  if(row.jobs.includes(focus)&&focus.questions.length)field.value=focus.id;
  const pager=add(root,"div",null,"line pager");
  const back=add(pager,"button","← Previous"),total=add(pager,"span"),next=add(pager,"button","Next →");
  total.setAttribute("role","status");
  const list=add(root,"div"),size=10;
  function page(start){
    const term=field.value.trim().toLowerCase();
    const matches=paths.filter(p=>!term||[p.case,p.statement,p.id,p.verdict,p.state,p.publication?.previousJob,
      p.publicationOnly?"publication":null,...p.workers.map(w=>w.job)].some(v=>v?.toLowerCase().includes(term)));
    const end=Math.min(start+size,matches.length);
    total.textContent=matches.length?num(start+1)+"–"+num(end)+" of "+num(matches.length):"No matches";
    back.disabled=!start;next.disabled=end===matches.length;
    back.onclick=()=>page(start-size);next.onclick=()=>page(end);
    list.replaceChildren();
    for(const path of matches.slice(start,end)){
      const d=add(list,"details"),s=add(d,"summary");
      d.open=path===focus;
      add(s,"span",path.publicationOnly?"Blocked at publication":path.state,"tag "+tone[path.state]);
      add(s,"strong"," "+path.id+" · Originally "+path.verdict);
      if(path.case!==row.case)add(s,"small",project(path)+" · "+(path.case.split("/assessments/")[1]??"Original assessment"));
      add(s,"small",path.statement);
      add(d,"p","The verdict belongs to the original review. Follow each cited job to its evidence.");
      if(path.publication)publication(d,path);
      for(const w of path.workers){
        const owner=owners.get(w.job);
        const text=w.state+" · "+w.role+" · "+w.job;
        if(owner)add(d,"button",text+" →").onclick=()=>jump(owner,owner.jobs.find(v=>v.id===w.job));
        else if(w.prior){
          add(d,"p",text+" · This setup pass was already committed at admission. The fork holds it fixed.");
          pin(d,"Admission revision",w.prior.revision);
          pin(d,"Setup receipt",w.prior.path);
          pin(d,"Receipt SHA-256",w.receiptSha256);
        }
        else add(d,"p",text+" · No matching launch");
      }
      pin(d,"Review",path.case+"/review.json");
      pin(d,"Review SHA-256",path.reviewSha256);
    }
  }
  field.oninput=()=>page(0);
  page(Math.floor(Math.max(0,paths.indexOf(focus))/size)*size);
}
function inspect(row,focus){
  selected=row;
  box.replaceChildren();
  if(!row){add(box,"p","No matching phases. Try another filter.");return;}
  for(const b of list.children)b.setAttribute("aria-pressed",b.value===row.generation);
  const group=grouped.get(row.generation),head=add(box,"div",null,"line");
  add(head,"h2",project(row));
  add(head,"code",short(row.generation));
  if(row.case.includes("/assessments/"))add(box,"small",row.case.split("/assessments/")[1]);
  const flow=add(box,"div",null,"flow");
  for(const r of group){
    const b=add(flow,"button",stages[r.stage],r.outcome);
    add(b,"small",labels[r.outcome]);
    add(b,"small",count(r.jobs.length,"job"));
    b.setAttribute("aria-pressed",r===row);
    b.onclick=()=>{jump(r);box.querySelector(".flow [aria-pressed=true]").focus({preventScroll:true});};
  }
  const {invocation:a,proposed:b,cost,round}=row;
  if(round)add(box,"span","Reconstructed request","tag intended").after(" ");
  if(a)add(box,"strong",a.client+" · "+a.model+" · "+a.effort+(b && b.effort!==a.effort?" → "+b.effort:"")+" effort");
  const explanation={
    unknown:row.briefChanged===false?"The frozen brief matches. Other launch inputs remain unknown.":"The reader cannot compare this launch.",
    preserved:row.historicalFinish?"The inputs match. The original phase finish remains linked.":
      "The inputs match. No finish was recorded.",
    fresh:(replacement?"The frozen brief changed.":"The effort changed.")+
      " A new run is needed before any later decision in this generation can be checked.",
    dependent:"An earlier launch needs evidence. The next request and its results remain open."
  };
  const notice=add(box,"div",explanation[row.outcome],"notice "+row.outcome);
  if(round)add(notice,"div","The queue rules and round records imply these settings. The actual invocation was not recorded.");
  if(row.sessionBlock)add(notice,"div",row.sessionBlock.leg===1?"This start follows a change in the shared session.":
    "This run started before the change and resumed in the same session at leg "+row.sessionBlock.leg+".");
  if(row.reusedSetup)add(notice,"div","The queue reused a handoff without launching a new setup.");
  if(row.gap)add(notice,"div","Missing evidence · "+row.gap);
  if(row.blockedBy){
    const prev=byRun.get(row.blockedBy);
    if(prev)add(notice,"button","← Inspect "+stages[prev.stage]+" · "+project(prev)+" · "+short(prev.generation)).onclick=()=>jump(prev);
  }
  if(round?.shared)timeline(row,focus);
  const donors=setup(row),users=rows.filter(r=>setup(r).includes(row));
  if(donors.length||users.length){
    const sharing=add(box,"div",null,"notice intended");
    add(sharing,"strong","Setup shared across generations");
    for(const owner of donors){
      const n=row.tasks.filter(t=>owners.get(t.job)===owner).length;
      add(sharing,"button","← "+count(n,"task")+" from "+short(owner.generation)+" · "+labels[owner.outcome]).onclick=()=>jump(owner);
    }
    for(const user of users)add(sharing,"button","Domain · "+short(user.generation)+" · "+labels[user.outcome]+" →").onclick=()=>jump(user);
  }
  if(cost){
    const d=add(box,"div",null,"watcher");
    add(d,"strong",usd(cost.reportedCents)+" original watcher charge");
    add(d,"small",count(cost.legs,"run leg")+" · "+usd(cost.reservedCents)+" reserved · Study position "+cost.position);
  }else if(round){
    const d=add(box,"div",null,"watcher");
    add(d,"strong",roundUSD(round.reportedMicros,6)+" in the original round report");
    add(d,"small",count(round.legs,"run leg")+" · "+count(round.turns,"turn")+" · Entire original phase");
  }else add(box,"p","No watcher charge linked to this phase.");
  if(row.jobs.length){
    add(box,"h3","Original jobs · "+num(row.jobs.length));
    for(const job of row.jobs){
      const d=add(box,"details"),s=add(d,"summary");
      d.open=job===focus;
      add(s,"span",job.retained?"Request retained":job.state,"tag "+tone[job.state]);
      add(s,"strong"," "+job.purpose+" · "+(job.status?"Originally "+job.status:"No result")+(job.wall==null?"":" · "+num(job.wall)+" s"));
      add(s,"small",job.id);
      if(job.gap)add(d,"p",job.gap);
      if(job.boundary){
        const bound=job.boundary,leg=session[bound.position-1];
        add(d,"p","The "+(bound.proof==="request"?"job request":"worker attempt")+" was already committed before session position "+
          bound.position+". This run submitted it by leg "+bound.leg+" at the latest."+
          (job.retained?" The later change to the conversation leaves this request comparable.":""));
        add(d,"button","Inspect session position "+bound.position+" →").onclick=()=>jump(byRun.get(leg.run),leg);
        pin(d,"Evidence in the parent commit",bound.locator);
        pin(d,"Session commit",bound.commit);
        add(d,"p",bound.receiptPosition==null?"No earlier receipt was established from these session positions.":
          "The receipt appears before session position "+bound.receiptPosition+".");
      }
      if(job.questions.length)add(d,"button","See "+count(job.questions.length,"linked question")+" →").onclick=()=>{
        const field=el("paths").querySelector("input");
        field.value=job.id;field.oninput();field.focus();
      };
      for(const [k,v] of Object.entries({"Attempt":job.attempt,"Source commit":job.sourceCommit,
        "Job specification SHA-256":job.specSha256,"Collector receipt SHA-256":job.receiptSha256,
        "Assembly manifest SHA-256":job.manifestSha256}))pin(d,k,v);
    }
  }
  const paths=linked(row);
  if(paths.length)published(row,paths,focus);
  const ev=add(box,"details");
  add(ev,"summary","Launch evidence and digests");
  for(const [k,v] of Object.entries({"Run":row.run,"Generation":row.generation,"Start":row.start,
    "Tool revision":row.toolRevision,"Effort decision":row.effortReceipt,"Queue choice digest":row.launchChoice,"Original input":row.before,
    "Proposed input":row.after,"Original finish":row.finish,"Finish carried over":row.historicalFinish??"None",
    "Initial prompt digest before guidance":cost?.promptSha256,"Base commit":cost?.baseCommit,
    "Frozen brief":row.brief,"Brief digest":row.briefSha256,
    "Replacement brief digest":row.outcome==="fresh"?replacement:null,"Plan":row.plan,"Plan revision":row.planRevision,"Plan digest":row.planSha256,
    "Handoff revision":row.handoffRevision,"Handoff digest":row.handoffSha256}))pin(ev,k,v);
  if(round){
    add(ev,"h3","Reconstructed from the queue and round");
    for(const [k,v] of Object.entries({"Membership":round.membership,"Membership SHA-256":round.membershipSha256,
      "Admission revision":round.admitted,"Queue addition SHA-256":round.addSha256,
      ["Queue binding · event "+round.sequence+" · SHA-256"]:round.bindSha256,
      "Start commit":round.commit,"Start parent":round.base,"Queue rules SHA-256":round.guardSha256,
      "Tool rules SHA-256":round.toolSha256,"Session digest":round.session,
      "Round result":round.result,"Full result SHA-256":round.resultSha256}))pin(ev,k,v);
  }
  for(const t of row.tasks??[]){
    const donor=owners.get(t.job);
    pin(ev,"Setup task receipt · "+t.job+(donor?" · "+short(donor.generation):""),t.sha256);
  }
  if(row.outcome==="fresh" && !replacement){
    const d=add(box,"details");
    add(d,"summary","Try this change on this generation alone");
    pin(d,"Use the same private evidence",command+" --generation "+row.generation+" --stage "+row.stage+" --effort "+effort);
  }
  if(focus)box.querySelector("details[open] summary")?.focus();
}
function show(wanted,focus){
  const term=search.value.trim().toLowerCase(),matches=new Map();
  let found=0;
  for(const r of rows){
    if(filter!=="total" && r.outcome!==filter || byStage!=="total" && r.stage!==byStage)continue;
    if(term && ![r.generation,r.case,r.run,project(r),r.invocation?.model,...r.jobs.map(job=>job.id),
      ...linked(r).map(p=>p.id)].some(v=>v?.toLowerCase().includes(term)))continue;
    found++;
    const current=matches.get(r.generation);
    if(!current || r===wanted || current!==wanted && r.outcome==="fresh")matches.set(r.generation,r);
  }
  list.replaceChildren();
  for(const r of matches.values()){
    const b=add(list,"button");
    b.value=r.generation;
    add(b,"span",labels[r.outcome],"tag "+r.outcome);
    add(b,"strong"," "+project(r));
    add(b,"small",short(r.generation)+" · "+stages[r.stage]+" · "+count(r.jobs.length,"job")+
      (r.round?" · Reconstructed":""));
    b.onclick=()=>{inspect(r);if(matchMedia("(max-width:780px)").matches)box.focus();};
  }
  el("count").textContent=count(found,"matching phase")+" in "+count(matches.size,"generation");
  for(const b of el("totals").children)b.setAttribute("aria-pressed",b.value===filter);
  for(const b of el("stages").children)b.setAttribute("aria-pressed",b.value===byStage);
  inspect(matches.get(wanted?.generation)??matches.values().next().value,focus);
  list.scrollTop=list.querySelector("[aria-pressed=true]")?.offsetTop??0;
}
function jump(r,focus){
  filter=byStage="total";
  search.value="";
  show(r,focus);
  if(!focus)box.focus();
}
function card(id,title,detail,action,r,focus){
  const b=el(id);
  add(b,"strong",title);
  add(b,"small",detail);
  b.disabled=!r;
  if(r){
    add(b,"span",action+" →");
    b.onclick=()=>jump(r,focus);
  }
}
el("rev").textContent=short(report.revision);
el("title").textContent=replacement?(summary.first?"Edited setup brief":"Frozen brief matches"):stage?stages[stage]+" at "+effort+" effort":"Original proof launches";
el("coverage").textContent=count(rows.length,"phase")+" across "+count(grouped.size,"generation");
el("scope").textContent=report.generation?(stage?"Change only ":"Focus on ")+short(report.generation):stage?"Change every comparable "+stage+" launch":
  rounds?"Compare recorded and reconstructed requests":"Replay recorded decisions";
const first=byRun.get(summary.first),pass=rows.flatMap(r=>r.jobs).find(job=>job.state==="blocked"&&job.status==="passed");
el("first").disabled=!first;
el("first").onclick=()=>jump(first);
const shared=rows.find(r=>setup(r).some(changed))??rows.find(r=>setup(r).length);
el("shared").hidden=!shared;
el("shared").onclick=()=>jump(shared);
el("session").hidden=!session.length;
if(session.length){
  const leg=session.find(l=>l.leg>1&&byRun.get(l.run).sessionBlock?.leg===l.leg)??session[cut]??session[0];
  el("session").textContent="Shared session"+(rounds.sessionBlocked?" · "+num(rounds.sessionBlocked)+" dependent":"")+" →";
  el("session").onclick=()=>jump(byRun.get(leg.run),leg);
}
const path=questions.find(p=>p.state==="blocked"&&p.verdict==="refuted")??questions.find(p=>p.state==="blocked");
card("worker",count(j.blocked,"job")+" blocked",num(j.blockedPasses)+" passed originally · "+num(j.blockedSeconds)+" s recorded"+
  (rounds?.retainedJobs?" · "+count(rounds.retainedJobs,"earlier request")+" retained":""),
  "First blocked pass",owners.get(pass?.id),pass);
card("question",count(q.blocked,"question")+" blocked",count(q.blockedRefutations,"refutation")+" · "+num(q.available)+" available"+
  (rounds?.publicationOnly?" · "+num(rounds.publicationOnly)+" blocked only at publication":""),
  path?.verdict==="refuted"?"First blocked refutation":"First blocked question",
  owners.get(path?.workers.find(w=>w.state==="blocked")?.job)??byRun.get(path?.publication?.run),path);
const affected=rows.filter(changed).length;
el("impact").classList.toggle("rounds",!!rounds);
el("roundCost").hidden=el("basis").hidden=!rounds;
if(rounds){
  card("charge",usd(c.blockedCents)+" in watcher charges",count(c.blockedPhases,"affected phase")+" · "+usd(c.reportedCents)+" total",
    "First watcher charge",rows.find(r=>r.cost&&changed(r)));
  card("roundCost",roundUSD(rounds.blockedMicros)+" in round reports",count(rounds.blockedPhases,"affected phase")+" · "+
    roundUSD(rounds.reportedMicros)+" total","First round charge",rows.find(r=>r.round&&changed(r)));
  el("basis").textContent=num(rounds.recorded)+" recorded choices · "+num(rounds.reconstructed)+
    " requests inferred from queue rules and round records · "+num(rows.length-rounds.recorded-rounds.reconstructed)+" unavailable. "+
    "Original charges cover "+num(c.blockedPhases+rounds.blockedPhases)+" of "+count(affected,"affected phase")+".";
}else if(c.gap){
  card("charge","Watcher charges unavailable",c.gap,"",null);
}else{
  card("charge",affected&&!c.blockedPhases?"No linked charge":usd(c.blockedCents)+" in original charges",
    num(c.blockedPhases)+" of "+count(affected,"affected phase")+" priced · "+usd(c.reportedCents)+" total reported",
    "First affected charge",rows.find(r=>r.cost&&changed(r)));
}
el("limits").textContent="Linked "+num(j.linked)+" of "+num(j.total)+" jobs ("+num(j.missing)+" missing receipts), "+
  num(q.linked)+" of "+num(q.total)+" questions and "+num(c.phases)+" watcher charges. "+
  (q.alreadyUnknown?num(q.alreadyUnknown)+" blocked questions already lacked launch evidence. ":"")+
  "New costs and outcomes remain open.";
el("reach").textContent="The reader found "+count(j.labelled,"job")+" with proof labels. Among jobs linked to a launch, "+
  "the reader counted "+num(j.available)+" available, "+num(j.blocked)+" blocked and "+num(j.unknown)+" unknown. "+
  "Evidence is incomplete for "+count(q.unknown,"linked question")+". Unlinked jobs and questions stay outside this comparison.";
if(rounds)el("reach").textContent+=" The fork holds "+count(rounds.priorJobs,"setup job")+" fixed across "+
  count(rounds.priorQuestions,"question")+" where the exact pass was present at admission. "+
  "Round reports account for "+roundUSD(rounds.reportedMicros,6)+" across "+count(rounds.turns,"turn")+" in "+
  count(rounds.legs,"leg")+". Watcher charges are reported separately in cents.";
for(const [key,label] of Object.entries(labels)){
  const b=add(el("totals"),"button",null,key);
  add(b,"span",label);add(b,"strong",num(key==="total"?rows.length:summary.counts[key]??0));
  b.value=key;b.onclick=()=>{filter=key;show(selected);};
}
for(const [key,label] of Object.entries(stages)){
  const b=add(el("stages"),"button",label);
  b.value=key;b.onclick=()=>{byStage=key;show(selected);};
}
el("save").onclick=()=>{
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([report.branch],{type:"application/json"}));
  a.download="branch.json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
};
el("command").textContent=command+" --branch branch.json";
for(const [key,value] of Object.entries({"Git revision":report.revision,"Phase evidence SHA-256":report.evidenceSha256,
  "Report SHA-256":report.reportSha256}))pin(el("pins"),key,value);
search.oninput=()=>show(selected);
show(first??rows.find(r=>r.generation===report.generation)??rows.find(r=>r.outcome==="preserved"));
}

const menu=el("choices"), options=[base,...base.alternatives], status=el("briefStatus");
function label(choice,what){
  const s=choice.summary;
  return what+" — "+count(s.jobs.blocked,"job")+" · "+count(s.questions.blocked,"question");
}
function showOption(index){
  menu.value=String(index);
  const picked=options[index];
  if(index===0||index>base.alternatives.length)display(picked);
  else display({...picked,rows:Object.assign([...base.rows],picked.rows),
    questions:Object.assign([...base.questions],picked.questions)});
}
for(const [i,choice] of options.entries()){
  const what=choice.replacementBriefSha256?"Saved brief":choice.stage?
    stages[choice.stage]+" · "+choice.effort:"Original";
  add(menu,"option",label(choice,what)).value=String(i);
}
el("picker").hidden=options.length===1;
menu.onchange=()=>{status.textContent="";showOption(Number(menu.value));};
showOption(0);

async function sha256(value){
  const bytes=typeof value==="string"?new TextEncoder().encode(value):value;
  const hash=await crypto.subtle.digest("SHA-256",bytes);
  return Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,"0")).join("");
}
async function edit(brief){
  const plan=base.editor, values={brief};
  const fill=parts=>parts.map((part,i)=>i%2?values[part]:part).join("");
  if(plan.request)values.after=await sha256(fill(plan.request));
  const body=fill(plan.body);
  values.review=await sha256(body);
  values.body=body.slice(1,-1);
  values.branch=fill(plan.branch);
  return {...JSON.parse(body),branch:values.branch+"\n",reportSha256:await sha256(fill(plan.full))};
}
if(base.editor){
  const file=el("brief"),index=options.length;
  el("localEdit").hidden=false;
  el("original").textContent=short(base.editor.original);
  file.onchange=async()=>{
    const item=file.files[0];
    if(!item)return;
    file.disabled=menu.disabled=el("save").disabled=true;
    status.textContent="Comparing the file locally…";
    try{
      const bytes=new Uint8Array(await item.arrayBuffer());
      if(!bytes.some(b=>b!==32&&(b<9||b>13)))throw Error("Select a nonempty brief.");
      const pin=await sha256(bytes);
      if(pin===base.editor.original){
        showOption(options.findIndex(c=>!c.stage));
        status.textContent="Identical to the frozen brief. Showing the original run.";
      }else{
        const choice=await edit(pin);
        options[index]=choice;
        const option=menu.options[index]??add(menu,"option");
        option.value=String(index);
        option.textContent=label(choice,"Local brief");
        el("picker").hidden=false;
        showOption(index);
        status.textContent="Changed at setup · "+short(pin)+" · Save fork keeps the digest only.";
      }
    }catch(err){
      status.textContent=(err.message==="Select a nonempty brief."?err.message:"Cannot compare here. Try the reader with --brief.")+
        " The previous selection still applies.";
    }finally{
      file.value="";file.disabled=menu.disabled=el("save").disabled=false;
    }
  };
}
"""
