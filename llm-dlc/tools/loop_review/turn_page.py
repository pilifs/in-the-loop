"""Inspect the reader's verified client receipts and follow a prompt change offline."""
from base64 import b64encode
from hashlib import sha256

from . import encode
from .page import STYLE


def render(report, sha):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    style = STYLE + EXTRA
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(SCRIPT)}")
    payload = encode(dict(report, reportSha256=sha)).decode("ascii").replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Client turns · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="rev"></code></div></header>
<noscript>This local file needs JavaScript to display the comparison.</noscript>
<main class="wrap">
<div class="headline"><h1 id="title">Client turns</h1><span id="coverage"></span></div>
<p>The local adapter signed these observations. The provider and the full conversation remain unverified.
Prompt and reply text stay out of this page.</p>
<p id="scope"></p>
<section id="submissions" class="survey" aria-label="Job links" hidden></section>
<div id="totals" role="group" aria-label="Filter turns"></div>
<div class="toolbar"><small id="count" role="status"></small><button id="first"></button></div>
<div class="review">
  <section id="catalog" aria-label="Turn selection">
    <input id="search" type="search" placeholder="Find a turn, model or digest" aria-label="Find a turn, model or digest"
           autocomplete="off" spellcheck="false">
    <div id="list" role="group" aria-label="Matching turns"></div>
  </section>
  <article id="job" tabindex="-1" aria-label="Selected turn"></article>
</div>
<details><summary>Report digest and limits</summary>
<p>Recheck the same ordered receipts, proposal and openings with the offline reader.
Compare the report SHA-256 with a pin from a trusted source.</p>
<code class="source" id="report-pin"></code>
<div id="job-history"></div>
<p>A signature checks integrity under the supplied key. It cannot establish who holds that key,
whether other attempts exist or what a new call would return. This page displays a saved comparison.
No client runs here.</p></details></main>
<script id="report" type="application/json">{payload}</script><script>{SCRIPT}</script></body></html>"""


EXTRA = """
.recorded {--tone:#08695b;--tint:#e0f4ef}
.fresh {--tone:#9a410b;--tint:#fff0d9}
.dependent {--tone:#60429a;--tint:#f1ebfb}
#list {margin-top:10px}
#list button {overflow-wrap:anywhere}
#list small {display:block;margin-top:5px}
h2 {font:650 22px/1.25 system-ui;margin:0}
h3 {font-size:14px;margin:0}
.pair {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:14px 0}
.pair section {padding:12px;background:#f3f6f6;border-radius:7px}
#branch {background:var(--tint);color:var(--tone)}
.pair small {display:block;margin-top:8px;color:inherit}
.pair code {display:block;font-size:13px}
.survey {background:#f3f6f6;border-left:3px solid var(--teal);margin:14px 0;padding:12px}
.survey p {margin:6px 0}
.survey div {display:flex;flex-wrap:wrap;gap:6px;max-height:12rem;overflow:auto;margin-top:6px}
@media(min-width:781px){#totals {grid-template-columns:repeat(auto-fit,minmax(140px,1fr))}}
#submissions button {float:right}
#submissions {display:flow-root}
#submissions[hidden] {display:none}
#job-history .source {display:block;overflow-wrap:anywhere}
.survey div span {width:100%}
article button {color:var(--teal)}
article .source {font-size:12px;user-select:all}
article details small {display:block;margin-top:10px}
@media(max-width:780px){
  .bar {min-height:46px;font-size:12px}
  #coverage {font-size:13px}
  #submissions button {float:none;margin-bottom:6px}
  #job {grid-row:1}
  .pair section {padding:9px}
  dl {grid-template-columns:92px 1fr}
  #list {max-height:40vh}
}
"""


SCRIPT = r"""
"use strict";
const el=id=>document.getElementById(id);
const {rows,summary,proposal,openings,reportSha256,survey,journal,jobs}=JSON.parse(el("report").textContent);
const edits=new Map((Array.isArray(proposal) ? proposal : proposal ? [proposal] : []).map(p=>[p.at,p.prompt]));
const labels={total:"All turns",recorded:"Retained",fresh:"New work",dependent:"Blocked",unknown:"Unknown"};
function differs(n){
  const [before,after]=journal.receipts[n-1];
  return before!==after;
}
if(edits.size>1){
  labels.edited="Proposed prompts";
  summary.edited=edits.size;
}
if(journal){
  labels.different="Changed receipts";
  summary.different=rows.filter(row=>differs(row.number)).length;
}
const short=sha=>sha.slice(0,12);
const first=rows.find(r=>r.outcome==="fresh") ?? rows.find(r=>r.status!=="complete") ??
  rows.find(r=>edits.has(r.number)) ?? rows[0];
const box=el("job"), buttons=new Map();
let filter="total";
function add(root,tag,text,cls){
  const item=document.createElement(tag);
  if(text!=null)item.textContent=text;
  if(cls)item.className=cls;
  root.append(item);
  return item;
}
el("rev").textContent=short(reportSha256);
el("report-pin").textContent=reportSha256;
el("coverage").textContent=summary.complete+" of "+summary.total+" original turns complete";
const standIn="a575ccf0181c7bb0b57d174362885680485a871234cdc719ca26ebefe6ed8f37";
if(rows.every(r=>r.request.executable===standIn)){
  add(el("scope"),"strong","These receipts identify the repository’s stand-in client. ");
}
if(proposal){
  el("title").textContent=edits.size===1 ? "Prompt comparison at turn "+proposal.at : "Review "+edits.size+" prompt edits together";
  const deferred=rows.filter(r=>edits.has(r.number) && r.blockedBy).length;
  if(deferred)add(el("scope"),"strong",deferred+(deferred===1 ? " edit is" : " edits are")+" waiting for earlier context. ");
  el("scope").append("The reviewer supplied the prompt commitments. The adapter signed only the original turns.");
}
if(survey){
  el("scope").append(" Each survey edit starts from the original receipts, with "+
    survey.supported+" of "+rows.length+" replies supported for replay.");
}
if(journal){
  el("scope").append(" Recovered "+journal.head.next+" turns from journal "+short(journal.head.sha256)+
    ". "+journal.requests.length+(journal.requests.length===1 ? " proposed request." : " proposed requests.")+" No dispatch.");
}
const linked=new Map();
const passes=n=>n+(n===1 ? " historical pass" : " historical passes");
if(jobs){
  const panel=el("submissions"), j=jobs.summary;
  panel.hidden=false;
  for(const item of jobs.rows){
    if(!linked.has(item.turn))linked.set(item.turn,[]);
    linked.get(item.turn).push(item);
  }
  const lost=jobs.rows.find(item=>item.context==="lost");
  if(lost){
    const b=add(panel,"button","Inspect job "+lost.job+" at turn "+lost.turn+" →");
    b.onclick=()=>jump(lost.turn);
  }
  add(panel,"h3",j.linked+" of "+j.total+" jobs linked to submitting turns");
  add(panel,"p","Jobs linked to replies · "+j.lost+" lost ("+passes(j.lostPasses)+") · "+j.retained+
    " retained · "+j.unsupported+" already unsupported");
  const gaps=Object.entries(jobs.unlinked).map(([why,ids])=>ids.length+" "+why);
  add(panel,"p",[...gaps,j.sourceGaps+" source gaps",j.missingResults+" missing results"].join(" · "));
  add(panel,"small","Local attribution only. Job numbers refer to the pinned capture. No job result is predicted.");
  add(el("job-history"),"p","Job history SHA-256");
  add(el("job-history"),"code",jobs.historySha256,"source");
}
function inspect(row){
  box.replaceChildren();
  if(!row){add(box,"p","No matching turns. Try another filter.");return;}
  const {request:q,number,outcome,blockedBy}=row;
  for(const [n,b] of buttons)b.setAttribute("aria-pressed",n===number);
  const head=add(box,"div",null,"line");
  add(head,"h2","Turn "+number);
  add(head,"span",labels[outcome],"tag "+outcome);
  add(box,"small",q.model+" · "+q.effort+" effort · attempt "+q.attempt);
  const why={
    recorded:"The request matches. The original reply remains a historical observation.",
    fresh:"The new prompt needs a fresh reply. The original reply cannot answer this request.",
    dependent:"The earlier context is unresolved. No later reply carries over.",
    unknown:"The evidence is insufficient to retain a reply."
  };
  add(box,"div",why[outcome],"notice "+outcome);
  if(row.reason)add(box,"p",row.reason);
  if(blockedBy){
    if(edits.has(number))add(box,"p","This proposal stays on file. A new request here must wait for the earlier reply.");
    const b=add(box,"button","← Inspect turn "+blockedBy+" that blocked this one");
    b.id="blocker";
    b.onclick=()=>jump(blockedBy);
  }
  if(linked.has(number)){
    const panel=add(box,"section",null,"survey");
    add(panel,"h3","Jobs linked to this work cycle");
    const entries=add(panel,"div");
    for(const item of linked.get(number)){
      const detail=item.cause ? "reply lost at turn "+item.cause :
        item.context==="retained" ? "reply retained" : "original reply unsupported";
      add(entries,"span","Job "+item.job+" · "+(item.status ?? "no result")+" · "+detail);
    }
  }
  if(survey){
    const lost=survey.lostReplies[number-1], panel=add(box,"section",null,"survey");
    add(panel,"h3","Change only the original prompt at turn "+number);
    if(!lost.length){
      const reason=row.reply ? "The signed reply lacks the earlier context required for replay." :
        "The original receipt supplies no supported reply.";
      add(panel,"p",reason+" This turn was excluded from the survey.");
    }else{
      add(panel,"p",(survey.supported-lost.length)+" of "+survey.supported+
          " supported replies would remain. A fresh reply would be needed here.");
      if(jobs){
        const affected=jobs.survey[number-1];
        add(panel,"p","Jobs linked to those lost replies · "+affected.lost+" ("+passes(affected.lostPasses)+")");
      }
      if(lost.length>1){
        add(panel,"small","Later replies that would lose their context");
        const links=add(panel,"div");
        for(const target of lost.slice(1)){
          const b=add(links,"button","Turn "+target+" →");
          b.onclick=()=>jump(target);
        }
      }
    }
  }
  const pair=add(box,"div",null,"pair");
  const proposed=edits.get(number) ?? (row.after && q.prompt);
  function card(id,title,prompt,request,reply){
    const panel=add(pair,"section",null,outcome);
    panel.id=id;
    add(panel,"h3",title);
    for(const [key,value] of [["Prompt",prompt],["Request",request],["Reply",reply]]){
      add(panel,"small",key);
      add(panel,"code",value ? short(value) : key==="Reply" ? "Unavailable" : "Unresolved");
    }
  }
  card("original","Original · "+row.status,q.prompt,row.before,row.reply);
  card("branch",proposal ? "Proposed" : "Replay",proposed,row.after,row.historicalReply);
  const dl=add(box,"dl");
  function field(label,value){add(dl,"dt",label);add(dl,"dd",value);}
  const checked=role=>openings.some(o=>o.number===number && o.role===role) ? "checked locally" : "withheld";
  field("Original text","Prompt "+checked("prompt")+(row.reply ? " · Reply "+checked("reply") : ""));
  if(edits.has(number))field("Proposed text",checked("proposal"));
  if(q.executable===standIn)field("Client","Test stand-in");
  field("Session",short(q.session)+(q.resume ? " · resumed" : " · new"));
  if(q.launch)field("Launch",q.launch.kind+" · leg "+q.launch.leg+" · cycle "+q.launch.cycle);
  field("Client stream",row.events+" events · "+row.tools+" tool calls"+
    (row.elapsedNs==null ? "" : " · "+(row.elapsedNs/1e9).toFixed(2)+" s"));
  field("Local signer",short(row.signer));
  if(journal){
    const [a,b]=journal.receipts[number-1];
    field("Replay receipt",a===b ? "Unchanged · "+short(a) : short(a)+" → "+short(b));
  }
  const evidence=add(box,"details");
  evidence.id="evidence";
  add(evidence,"summary","Receipt and full SHA-256 digests");
  if(journal){
    const [a,b]=journal.receipts[number-1];
    for(const [key,value] of [["Original replay receipt",a],["Proposed replay receipt",b],
        ["Baseline journal head",journal.head.sha256],["Journal file",journal.sha256],
        ["Original state",journal.beforeState],["Proposed state",journal.afterState]]){
      add(evidence,"small",key);
      add(evidence,"code",value,"source");
    }
  }
  for(const [key,value] of Object.entries({"Signed receipt":row.receiptSha256,"Signer fingerprint":row.signer,
      "Original prompt":q.prompt,"Proposed prompt":edits.has(number) && proposed,
      "Original request":row.before,"Compared request":row.after,"Original reply":row.reply,
      "Retained reply":row.historicalReply,"Session":q.session,"Resumed thread":q.resume,
      "Manual compaction marker":q.manualCompaction,"Parent receipt":q.parent,"Run":q.launch?.run,"Invocation":q.invocation,"Adapter":q.adapter,
      "Observer":q.observer,"Protocol":q.protocol,"Executable":q.executable})){
    if(value){add(evidence,"small",key);add(evidence,"code",value,"source");}
  }
}
function list(pick){
  const query=el("search").value.trim().toLowerCase();
  el("list").replaceChildren();
  buttons.clear();
  let choice;
  for(const row of rows){
    if(filter==="different" && !differs(row.number))continue;
    if(filter==="edited" && !edits.has(row.number))continue;
    if(!["total","different","edited"].includes(filter) && row.outcome!==filter)continue;
    const q=row.request;
    if(query && !["turn "+row.number,row.status,row.receiptSha256,row.signer,row.reply,row.before,row.after,
        q.launch?.run,...(journal?.receipts[row.number-1] ?? []),edits.get(row.number),...Object.values(q)]
        .some(s=>typeof s==="string" && s.toLowerCase().includes(query)))continue;
    const b=add(el("list"),"button");
    b.dataset.turn=row.number;
    buttons.set(row.number,b);
    const line=add(b,"div",null,"line");
    add(line,"strong","Turn "+row.number+" · "+q.model);
    add(line,"span",labels[row.outcome],"tag "+row.outcome);
    if(edits.size>1 && edits.has(row.number)){
      add(b,"small",row.blockedBy ? "Proposed prompt · waiting for turn "+row.blockedBy :
        row.outcome==="fresh" ? "Proposed prompt · needs a reply" : "Proposed prompt · unchanged");
    }
    add(b,"small",short(q.session)+" · attempt "+q.attempt+" · "+row.status);
    if(linked.has(row.number)){
      const count=linked.get(row.number).length;
      add(b,"small",count+(count===1 ? " linked job" : " linked jobs"));
    }
    if(survey){
      const lost=survey.lostReplies[row.number-1].length;
      add(b,"small",lost ? "Edit alone loses "+lost+(lost===1 ? " reply" : " replies") : "No supported original reply");
    }
    b.onclick=()=>{inspect(row);if(matchMedia("(max-width:780px)").matches)box.focus();};
    if(!choice || row.number===pick)choice=row;
  }
  for(const b of el("totals").children)b.setAttribute("aria-pressed",filter===b.className);
  el("count").textContent=buttons.size+" of "+rows.length+" turns in review order";
  inspect(choice);
  if(choice)el("list").scrollTop=buttons.get(choice.number).offsetTop;
}
function jump(number){
  filter="total";
  el("search").value="";
  list(number);
  box.focus();
}
for(const [key,label] of Object.entries(labels)){
  const b=add(el("totals"),"button",null,key);
  add(b,"span",label);
  add(b,"strong",summary[key]);
  b.onclick=()=>{filter=key;list();};
}
el("search").oninput=()=>list();
el("first").textContent=first.outcome==="fresh" ? "First change →" :
  first.status!=="complete" ? "First incomplete turn →" : "Return to turn "+first.number+" →";
el("first").onclick=()=>jump(first.number);
list(first.number);
"""
