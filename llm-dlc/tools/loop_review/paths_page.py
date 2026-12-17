"""Follow a checked dependency path, keeping the same selection across alternative time rules."""
from base64 import b64encode
from hashlib import sha256

from . import encode
from .page import STYLE


def render(report, pin, *, prices=None, shared=False, exchange=None, parent_check=None, observation=None):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    def download(value):
        # The browser must never round numbers on their way to a receipt.
        return encode(value).decode() + "\n" if value else None

    choices = {k: dict(c, receipt=download(c["receipt"])) for k, c in report["choices"].items()}
    fitted = "fit" in report
    if fitted:
        for c in choices.values():
            c["plan"] = download(c.get("plan"))
    view = dict(report, reportSha256=pin, choices=choices, branch=download(report["branch"]),
                intent=download(report.get("intent")))
    transfer = report.get("transfer")
    if transfer:
        view["transfer"] = dict(transfer, plan=download(transfer["plan"]))
    style = STYLE + EXTRA + (FIT_STYLE if fitted else "")
    panel = FIT_PANEL if fitted else ""
    script = INSPECT + BROWSER + CHOOSE + NAVIGATE + COMMAND + START + (FIT_SCRIPT if fitted else "")
    title = "Earlier stall checks" if fitted else "Which results still have support?"
    if transfer:
        title = "Can stall checks still start earlier?"
        script += TRANSFER_SCRIPT
    if "scope" in report:
        from . import path_graph, scope_page
        scope = report["scope"]
        view["scope"] = dict(scope, proposal=download(scope["proposal"]), order=list(path_graph.order(report["nodes"])))
        if shared:
            view["shared"] = True
        title = "Which questions should reopen?"
        style += scope_page.STYLE
        panel = scope_page.PANEL
        crossing = "  showCrossing(id);\n" if exchange else ""
        inspect = INSPECT + "  explainScope(id, n);\n" + crossing + BROWSER
        if "minimum" in scope:
            title = "Which budget changes do we need?"
            panel = scope_page.MINIMUM_PANEL
            style += scope_page.MINIMUM_STYLE
            script = inspect + scope_page.MINIMUM_SCRIPT + NAVIGATE + scope_page.MINIMUM_COMMAND + START
        else:
            refresh = "  showPrice();\n" if prices is not None else ""
            menu = scope_page.PRICE_SCRIPT if prices is not None else ""
            focus = scope_page.PRICE_FOCUS if prices is not None else ""
            script = inspect + scope_page.SCRIPT + refresh + NAVIGATE + scope_page.COMMAND + menu + START + focus
    intro = TRANSFER_AIM if transfer else FIT_AIM if fitted else ""
    if prices is not None:
        from . import scope_page
        view["prices"] = prices
        intro = scope_page.PRICES
        style += scope_page.PRICE_STYLE
    guidance = """Use a trusted reader and independently checked pins. The command checks the initial selection and all included alternatives.
  A time receipt alone covers runner decisions. A phase fork alone covers launch changes."""
    if "finite" in report:
        title += " · JVM and other finite checks"
        guidance += f" Includes {report['finite']['additional']} additional finite publisher paths."
    if "pick" in report:
        title = "What does this budget choice change?"
        view["parentCheck"] = parent_check
        intro = '<section id="picked" aria-label="Selected scope"></section>'
        script = INSPECT + BROWSER + CHOOSE + NAVIGATE + PICK + START + PICK_FOCUS
        if observation:
            from . import scope_review_page
            view["observation"] = observation
            style += scope_review_page.PICK_STYLE
            script += scope_review_page.picked(observation)
        guidance = ("Use the original signed journal and the returned pick. The witness covered the parent "
                    "comparison only. A time receipt covers the worker decisions on this history.")
    if exchange:
        from . import scope_review_page
        title = "Which edit meets the target?"
        view["exchange"] = exchange
        intro = scope_review_page.PANEL
        style += scope_review_page.STYLE
        script += scope_review_page.script(minimum="minimum" in report["scope"], branch=exchange.get("branch"))
        guidance = ("Use a trusted reader and an independently checked digest of signed.loop. "
                    "This command verifies the whole journal and checks the attempt on display.")
    payload = encode(view).decode().replace("<", r"\u003c")
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(script)}")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Evidence paths · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="revision"></code></div></header>
<noscript>This local file needs JavaScript to display the review.</noscript>
<main class="wrap">
<div class="headline"><h1>{title}</h1><span id="coverage"></span></div>
{intro}
<section id="edit" aria-label="Compare time policies">
  <div id="choices" role="group" aria-label="Time policy"></div>
  {panel}
  <div class="line"><p id="scope"></p><button id="plan" hidden>Save plan ↓</button>
    <button id="save" hidden>Save time receipt ↓</button></div>
  <p id="impact" role="status"></p><p id="limits"></p>
</section>
<div id="alert" class="notice unexpected" role="alert" hidden></div>
<div class="toolbar">
  <div id="mode" role="group" aria-label="Browse evidence"></div>
  <div><button id="first">Blocked refutation →</button><button id="indirect">Indirect change →</button>
  <button id="resume" hidden>Changed on return →</button><button id="charged">Affected charge →</button></div>
</div>
<div class="review">
  <section id="catalog" aria-label="Search evidence">
    <button id="subset" hidden></button>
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
  <p>{guidance}</p>
  <code class="source" id="command"></code>
  <div class="actions"><button id="intent" hidden>Save original time receipt ↓</button>
    <button id="earlier" hidden>Save earlier plan ↓</button>
    <button id="fork" hidden>Save phase fork ↓</button></div>
  <div id="pins"></div>
</details>
</main><script id="report" type="application/json">{payload}</script><script>{script}</script></body></html>"""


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


INSPECT = r"""
"use strict";
const el=id=>document.getElementById(id),num=n=>Number(n).toLocaleString("en-US");
const report=JSON.parse(el("report").textContent),{nodes,questions,choices,fit,transfer}=report;
const list=el("list"),box=el("detail"),search=el("search");
const plans=transfer?{carried:"Frozen rule",focused:"Focused repair",wide:"Wider repair"}:fit?{original:"As proposed",purposes:"Whole purposes",focused:"Focused range",wide:"Wider range"}:
  {original:"As proposed",cited:"Keep cited jobs",inputs:"Keep upstream jobs too",purposes:"Keep whole purposes"};
const modes={question:"Questions",job:"Jobs",phase:"Phases"};
if(report.reconstructed)modes.leg="Continuations";
const tone={available:"preserved",blocked:"unexpected",unknown:"unknown"};
const labels={total:"All",available:"Available",blocked:"Blocked",unknown:"Unknown"};
const usd=n=>"US$"+(n/100).toFixed(2),seconds=n=>n==null?"unknown":n+" s";
const project=r=>r.case.split("/").slice(2,4).join("/")+" #"+r.case.split("/")[4];
const ids={question:questions.map((_,i)=>"question/"+i),job:[],phase:[]},users=new Map();
if(report.reconstructed)ids.leg=[];
for(const [i,q] of questions.entries())nodes[ids.question[i]]={...q,kind:"question",index:i};
for(const [id,n] of Object.entries(nodes)){
  if(n.kind!=="question")ids[n.kind].push(id);
  for(const key of n.needs){
    if(!users.has(key))users.set(key,[]);
    users.get(key).push(id);
  }
}
if(ids.leg)ids.leg.sort((a,b)=>nodes[a].position-nodes[b].position);
let mode="question",filter="total",choice,blocked,unknown,shadowed,pick,subset;
const state=id=>nodes[id].kind==="question"?choice.states[nodes[id].index]:
  blocked.has(id)?"blocked":unknown.has(id)?"unknown":"available";
const changed=id=>Object.hasOwn(choice.changed,id);
const title=n=>n.kind==="leg"?project(n)+" · Resume "+n.leg:n.kind==="job"?n.id:project(n)+" · "+(n.kind==="question"?n.id:n.stage);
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
  if(n.kind==="question")return p.kind==="job"?n.workers.find(w=>w.job===p.id)?.role??"Cited job":"Final review";
  if(n.kind==="leg"&&p.kind==="job")return "Result before return";
  if(n.kind==="job"&&p.kind==="leg")return "Submitting phase · leg "+p.leg;
  if(n.position&&p.position)return "Earlier session context";
  if(p.kind==="phase")return (n.kind==="job"?"Submitted by ":"Earlier phase · ")+p.stage;
  if(n.kind==="phase")return "Setup handoff";
  if(n.inputs.some(t=>t.resolver===p.id))return "Readiness bundle";
  return n.prerequisites.some(t=>t.by===p.id&&t.basis==="admission")?"Admission prerequisite":"Declared prerequisite";
}
function effect(id){
  const n=nodes[id],edit=choice.changed[id];
  if(n.kind==="question")return n.statement;
  if(n.kind==="leg")return "Shared session · step "+n.position+" · return for leg "+n.leg;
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
    add(b,"small",(n.kind==="job"?n.id.slice(-8)+" · ":"")+effect(key)+(shadowed.has(key)?" · Also blocked upstream":""));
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
    if(n.publication){
      const p=n.publication;
      pin(d,"Before final leg",p.before);pin(d,"Review SHA-256 before final leg",p.beforeSha256);
      pin(d,"Finish commit",p.finish);pin(d,"Review SHA-256 at finish",p.finishSha256);
    }
  }else if(n.kind==="job"){
    if(n.boundary){
      const b=n.boundary;
      pin(d,"Committed "+b.proof,b.locator);pin(d,"Present before this commit",b.commit);
      pin(d,"Request present by session step",b.position);pin(d,"Result present by session step",b.receiptPosition);
    }
    pin(d,"Worker start",n.startedAt);pin(d,"Worker finish",n.finishedAt);
    for(const req of n.prerequisites)pin(d,req.basis+" · "+req.job,req.by??"Unresolved");
    pin(d,"Worker",n.id);pin(d,"Collector receipt SHA-256",n.receiptSha256);
    for(const t of edit?.steps??[])pin(d,"Step "+t.index,seconds(t.before)+" → "+seconds(t.after));
  }else{
    pin(d,"Run",n.run);pin(d,"Generation",n.generation);pin(d,"Start",n.start);
    pin(d,"Session position",n.position);pin(d,"Leg commit",n.commit);
    if(n.round){
      pin(d,"Round membership",n.round.membership);
      pin(d,"Membership SHA-256",n.round.membershipSha256);
      pin(d,"Queue event "+n.round.sequence,n.round.bindSha256);
      pin(d,"Round result",n.round.result);pin(d,"Full result SHA-256",n.round.resultSha256);
    }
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
  if(transfer)transferOrigin(n);
"""


BROWSER = r"""  if(n.publication){
    const p=n.publication;
    if(s==="blocked"&&n.workers.every(w=>state("job/"+w.job)==="available"))
      add(box,"p","The worker inputs still match. The final review needs a fresh decision about which evidence to cite.");
    for(const [name,job] of [["Earlier citation",p.previousJob],["Final citation",p.job]]){
      if(job&&nodes["job/"+job])add(box,"button",name+" · "+job+" →").onclick=()=>jump("job/"+job);
    }
  }
  if(n.kind==="leg"){
    const parent="phase/"+n.run;
    add(box,"button","Inspect the original start →").onclick=()=>jump(parent);
    add(box,"p","This return requires the previous session context and the result collected for this run. Earlier jobs keep their own inputs.");
  }
  if(n.round){
    add(box,"small","Reconstructed request · US$"+(n.round.reportedMicros/1e6).toFixed(6)+" reported for the whole phase");
    if(n.last&&n.last!==id)add(box,"button","Final continuation · "+labels[state(n.last)]+" →").onclick=()=>jump(n.last);
  }else if(n.kind==="phase")add(box,"small",n.reportedCents==null?"No watcher charge linked":
    usd(n.reportedCents)+" reported on this original phase");
  if(n.kind==="job"){
    add(box,"small",(fit?"Estimate · "+seconds(n.estimate)+" · ":"")+"Recorded wall time · "+seconds(n.wall));
    if(n.boundary)add(box,"p","The request was committed by session step "+n.boundary.position+
      ". The result was present by step "+n.boundary.receiptPosition+".");
    if(fit)fitJob(n);
  }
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
  const items=subset?.keys??ids[mode];
  el("subset").hidden=!subset;
  if(subset)el("subset").textContent=subset.label+" · Clear ×";
  const matches=items.filter(key=>(filter==="total"||state(key)===filter)&&index.get(key).includes(term));
  const pos=Math.max(0,matches.indexOf(wanted)),start=pos-pos%size,end=Math.min(start+size,matches.length);
  for(const [id,n] of [["prev",start-size],["next",end]]){
    el(id).disabled=!matches[n];
    el(id).onclick=()=>{trail.length=0;show(matches[n]);};
  }
  el("count").textContent=matches.length?num(start+1)+"–"+num(end)+" of "+num(matches.length):"No matches";
  for(const b of el("mode").children)b.setAttribute("aria-pressed",b.value===mode);
  for(const b of el("filters").children){
    b.setAttribute("aria-pressed",b.value===filter);
    const total=b.value==="total"?items.length:items.filter(id=>state(id)===b.value).length;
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
  if(!subset?.keys.includes(id))subset=null;
  mode=nodes[id].kind;search.value="";filter="total";show(id);box.focus();
}
"""


CHOOSE = r"""function choose(key){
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
  const starts=p.changed+p.dependent,priced=ids.phase.filter(id=>blocked.has(id)&&nodes[id].reportedCents!=null).length;
  el("limits").textContent="Worker requests changed · "+num(j.changed)+" · "+num(j.dependent)+" more blocked · "+
    num(s.restored)+" restored · "+num(s.crossings)+" new crossings ("+num(s.crossingPasses)+" passes). "+
    (report.reconstructed?"Affected starts":"Affected phases")+" · "+num(starts)+
    (priced?" · "+usd(p.blockedCents)+" in watcher charges on "+num(priced)+" of them.":".");
  if(report.reconstructed){
    if(q.publicationOnly)el("impact").textContent+=" "+num(q.publicationOnly)+" blocked only at publication.";
    el("limits").textContent+=" Blocked continuations · "+num(p.blockedLegs)+
      (p.roundPhases?" · US$"+(p.blockedMicros/1e6).toFixed(2)+" across "+num(p.roundPhases)+" affected round phases. ":". ")+
      num(report.reconstructed)+" requests use settings inferred from queue and round records.";
    const earlier=p.resumed[0];
    el("resume").hidden=!earlier;
    if(earlier)el("resume").onclick=()=>jump(nodes[earlier].last);
  }
  el("alert").hidden=!(s.unexpected||s.violations||report.impact?.drift||report.impact?.controls.length);
  el("alert").textContent=num(s.unexpected)+" unexpected decisions · "+num(s.violations)+" limit violations"+
    (report.impact?" · "+num(report.impact.drift)+" mismatches · "+num(report.impact.controls.length)+" failed generated checks":"");
  download("save","time-"+key+".json",choice.receipt);
  if(fit)fitView(key);
"""


NAVIGATE = r"""  const first=ids.question.find(id=>state(id)==="blocked"&&nodes[id].verdict==="refuted");
  const indirect=ids.question.find(id=>state(id)==="blocked"&&!nodes[id].needs.some(changed))??
    ids.job.find(id=>blocked.has(id)&&!changed(id));
  const charge=ids.phase.find(id=>blocked.has(id)&&nodes[id].reportedCents!=null)??
    ids.phase.find(id=>nodes[id].round&&blocked.has(nodes[id].last??id));
  for(const [name,id] of [["first",first],["indirect",indirect],["charged",charge]]){
    el(name).disabled=!id;
    el(name).onclick=()=>jump(id);
  }
  if(pick&&filter!=="total"&&state(pick)!==filter)filter="total";
  const affected=first??(p.resumed?.length?ids.question.find(k=>state(k)==="blocked"&&path(k).some(v=>nodes[v].kind==="leg")):null)??indirect??ids.question.find(id=>state(id)==="blocked");
  const focus=pick??(transfer&&key==="carried"?first??ids.question.find(id=>state(id)==="blocked"):null)??
    (fit&&fit.targets.length?"job/"+fit.targets[0]:null)??affected??charge;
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
if(report.reconstructed)el("boundary").textContent+=" In the shared session each return can use the previous leg’s context. "+
  "An earlier job can remain comparable even when the final review must be revisited.";
"""


COMMAND = r"""el("command").textContent="python3 -I -S reader.pyz paths factory.loop --evidence inputs.loop "+report.evidenceSha256+
  (report.reconstructed?" --rounds":"")+(transfer?" --plan earlier.json --from-cohort earlier.loop earlier-inputs.loop"+(report.selected==="carried"?"":" --narrow "+report.selected):
    fit?(fit.fromPlan?" --plan plan.json":" --intent change.json --fit "+report.selected):
    (report.intent?" --intent change.json":"")+(report.branch?" --branch fork.json":"")+
    (report.selected==="original"?"":" --protect "+report.selected))+(report.kind==="source"?" --answers answers.json":"")+
  " --expect "+report.reportSha256;
download("intent","change.json",report.intent);
download("fork","fork.json",report.branch);
if(transfer)beginTransfer();
for(const [k,v] of Object.entries({"Git revision":report.revision,"Time history SHA-256":report.historySha256,
  "Inputs SHA-256":report.evidenceSha256,"Report SHA-256":report.reportSha256,
  "runner_time.py SHA-256":report.code?.choices,"timeout_policy.py SHA-256":report.code?.rules}))pin(el("pins"),k,v);
if(report.kind==="proposal"&&Object.keys(choices).length>1)for(const [key,label] of Object.entries(plans)){
  if(!choices[key])continue;
  const b=add(el("choices"),"button",label);
  b.value=key;b.onclick=()=>choose(key);
  const c=choices[key];
  const n=c.summary.jobs.changed;
  if(transfer)add(b,"small",num(c.summary.questions.blocked)+" questions blocked");
  add(b,"small",fit?num(n)+(n===1?" request":" requests")+" changed":num(c.summary.questions.blocked)+" questions blocked");
}
"""


PICK = r"""const selection=report.pick,statusPanel=el("picked");
const group={estimate:"Purpose and estimate",prepared:"Prepared inputs and replacement",job:"Individual jobs"};
el("subset").onclick=()=>{subset=null;show(pick);};
add(statusPanel,"strong",group[selection.by]+" · "+num(selection.target.length)+" requested · "+
  num(selection.added.length)+" additional linked questions");
add(statusPanel,"p","Full replay on this history. The new selection is unsigned. No rule has been installed.");
const linksPanel=add(statusPanel,"div",null,"actions");
for(const [name,keys] of [["Requested",selection.target.map(i=>ids.question[i])],
    ["Additional",selection.added.map(i=>ids.question[i])],["Changed jobs",selection.jobs.map(k=>"job/"+k)]]){
  if(keys.length)add(linksPanel,"button",name+" · "+num(keys.length)+" →").onclick=()=>{
    trail.length=0;subset={label:name,keys};jump(keys[0],false);
  };
}
if(!report.parentCheck.matched)add(statusPanel,"p","The parent implementation missed its goal.","notice unexpected");
const attempt=report.parentCheck.scope==="all"?"":" --attempt "+report.parentCheck.scope;
el("command").textContent="python3 -I reader.pyz review signed.loop --expect "+selection.parentSha256+attempt+
  " --pick pick.json --expect-pick "+report.reportSha256;
for(const [name,value] of Object.entries({"Parent journal SHA-256":selection.parentSha256,
  "Time history SHA-256":report.historySha256,"Inputs SHA-256":report.evidenceSha256,
  "Report SHA-256":report.reportSha256}))pin(el("pins"),name,value);
download("fork","pick.json",JSON.stringify(selection)+"\n");
el("fork").textContent="Save pick ↓";
for(const [key,label] of [["original","Broad proposal"],["picked","Your choice"]]){
  const b=add(el("choices"),"button",label);
  b.value=key;b.onclick=()=>choose(key);
  add(b,"small",num(choices[key].summary.jobs.changed)+" requests changed");
}
"""

PICK_FOCUS = r"""jump(ids.question[selection.target[0]],false);
"""

START = r"""for(const [k,label] of Object.entries(modes)){
  const b=add(el("mode"),"button",label+" "+num(ids[k].length));
  b.value=k;b.onclick=()=>{trail.length=0;subset=null;mode=k;filter="total";search.value="";show();};
}
for(const k of Object.keys(labels)){
  const b=add(el("filters"),"button");
  b.value=k;b.onclick=()=>{trail.length=0;filter=k;show(pick);};
}
search.oninput=()=>{trail.length=0;show(pick);};
choose(report.selected);
"""


FIT_AIM = """<p>Look for earlier checks on failed jobs with time for a full stall window.
Avoid new crossings on passing jobs and preserve the inputs behind linked questions.</p>"""

FIT_PANEL = """
  <div id="goals" aria-label="Inspect the review goals" role="group"></div>
  <div id="cohorts" class="actions" hidden></div>
  <details id="estimates">
    <summary>Compare jobs with the same purpose and estimate</summary>
    <div class="line">
      <label>Purpose <select id="purpose"></select></label>
      <div class="actions"><span class="tag intended">Changed</span><span class="tag preserved">Required input kept</span>
        <span class="tag unexpected">Required input changed</span><span class="tag unknown">Outside range</span></div>
    </div>
    <div id="groups" class="actions"></div>
    <small>Each button opens jobs affected by the original proposal or protected by a named exception.
    Keeping an input can exclude other jobs with the same estimate. Ranges include both endpoints.</small>
    <p>The range choices each use one interval per purpose to cover as many target failures as possible.
    <span id="strategy">
    Focused then changes the fewest requests and Wider changes the most. Whole purposes excludes any purpose with a protected input.</span></p>
    <p>A pass counts as exposed if a step newly crosses its threshold, has time to stall after an earlier threshold
    or lacks timing evidence for the change. A change to an input behind one of those passes also counts.</p>
  </details>
  <details id="draft"><summary>Check the plan offline</summary>
    <p>Use the saved plan with a trusted reader. A time receipt records the limits on this history alone.
    The plan also records where the rule applies. Only a plan meeting the goals can produce a draft.
    Nothing installs it.</p>
    <code class="source" id="draftCommand"></code><div id="draftPin"></div>
  </details>
"""

FIT_STYLE = """
#choices.transfer {grid-template-columns:repeat(3,minmax(0,1fr))}
#cohorts:not([hidden]) {margin-top:8px;align-items:center;font-size:13px}
#cohorts[hidden] {display:none}
#cohorts button {font-size:12px;color:var(--teal)}
#goals {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:10px}
#goals button {border-color:transparent;text-align:left;background:white;font-size:13px;border-left:4px solid var(--tone)}
#goals button:hover:enabled,#groups button:hover:enabled {border-color:var(--tone)}
#goals button:disabled {color:var(--muted)}
#goals strong {display:block;color:var(--tone);font-size:21px;font-weight:650;letter-spacing:-.03em}
#edit details {margin:9px 0 0;padding:0;border:0}
#edit summary {font-size:13px;color:var(--teal)}
#estimates .line {margin:10px 0;font-size:14px}
#purpose {font:inherit;padding:3px 6px;border:1px solid var(--edge);color:inherit;background:white;border-radius:6px}
#groups {margin-bottom:8px}
#groups button {text-align:left;color:var(--tone);background:var(--tint);border:1px solid #97b9b3}
#groups small {display:block;color:inherit;font-weight:500}
#plan {margin-top:8px;background:var(--teal);color:white}
#plan:not([hidden])+#save {background:white;color:var(--teal)}
#plan:not([hidden]):hover {background:#0f4847}
#subset {margin-bottom:8px;font-size:12px;color:var(--teal)}
#detail .clock {margin-top:10px;padding:10px 12px;border-radius:6px;background:#eef4f9;font-size:14px}
#detail .clock p {margin:3px 0 0}
@media(max-width:780px){
  #goals {gap:4px}
  #goals strong {font-size:17px}
  #goals button {padding:6px;font-size:12px}
  #edit .line #scope {flex-basis:100%}
}
"""

FIT_SCRIPT = r"""
function inspectJobs(label,keys){
  subset={label,keys:keys.map(k=>"job/"+k)};
  trail.length=0;
  jump(subset.keys[0],false);
}
function fitJob(n){
  const k=n.id,g=choice.goals;
  const reasons=[];
  if(fit.targets.includes(k))reasons.push(g.retained.includes(k)?
    "Failed job with time for a full stall window":"Failed job outside this selection’s stall windows");
  if(fit.passes.includes(k)||g.exposed.includes(k))reasons.push(g.exposed.includes(k)?
    "Passing job exposed by this change":"Passing job protected by this choice");
  if(fit.linked.includes(k))reasons.push("Input to a linked question");
  else if(fit.required.includes(k)&&!fit.passes.includes(k))reasons.push("Input to a passing job");
  if(fit.exceptions.includes(k))reasons.push("Named exception");
  if(fit.outside.includes(k))reasons.push("Outside declared scope");
  if(reasons.length)add(box,"p",reasons.join(" · "));
  for(const t of g.steps[k]??[]){
    const panel=add(box,"div",null,"clock");
    add(panel,"strong","Step "+t.index+" · "+(t.room?"Time for a full stall window":
      t.end==null||t.stall==null?"Incomplete timing evidence":"Too little time for a full stall window"));
    add(panel,"p","Threshold "+seconds(t.before)+" → "+seconds(t.after)+" · Step ran for "+seconds(t.wall)+
      (t.crossed?" · Newly over the threshold":""));
    const end=t.end==null?"unknown":Number(t.end.toFixed(3))+" s";
    add(panel,"p","Sample time bound (rounded) · "+end+" · Stall window "+seconds(t.stall)).title=seconds(t.end);
    add(panel,"small","The clock alone cannot tell us whether the worker would have stopped.");
  }
}
function estimateGroups(){
  const p=el("purpose").value,groups=new Map(),keep=new Set([...fit.required,...fit.exceptions,...fit.outside]);
  el("groups").replaceChildren();
  for(const id of [...fit.changed,...fit.exceptions]){
    const n=nodes["job/"+id];
    if(n.purpose!==p)continue;
    if(!groups.has(n.estimate))groups.set(n.estimate,[]);
    groups.get(n.estimate).push(id);
  }
  for(const [estimate,keys] of [...groups].sort(([a],[b])=>a-b)){
    const count=keys.filter(k=>changed("job/"+k)).length;
    const protectedJobs=keys.filter(k=>keep.has(k));
    const conflict=protectedJobs.some(k=>changed("job/"+k));
    const cls=conflict?"unexpected":protectedJobs.length?"preserved":count?"intended":"unknown";
    const b=add(el("groups"),"button",seconds(estimate),cls);
    add(b,"small",num(count)+"/"+num(keys.length)+" changed");
    if(protectedJobs.length)add(b,"small",num(protectedJobs.length)+" required"+(conflict?" · conflict":""));
    b.onclick=()=>inspectJobs(p+" · "+seconds(estimate),keys);
  }
}
function fitView(key){
  const g=choice.goals,{questions:q,jobs:j,phases:p}=choice.summary,origin=JSON.parse(report.intent).policy;
  const panel=el("goals");
  panel.replaceChildren();
  function goal(count,label,ok,keys,select){
    const b=add(panel,"button",null,ok?"preserved":"unexpected");
    b.disabled=!keys.length;
    add(b,"strong",count);
    add(b,"span",label+(b.disabled?"":" →"));
    b.onclick=select??(()=>inspectJobs(label,keys));
  }
  const missed=fit.targets.filter(k=>!g.retained.includes(k));
  goal(num(g.retained.length)+" / "+num(fit.targets.length),"Target failures",!missed.length,[...missed,...g.retained]);
  goal(num(g.exposed.length),"Passes exposed",!g.exposed.length,g.exposed.length?g.exposed:fit.passes);
  const blockedQuestions=ids.question.filter(k=>state(k)==="blocked");
  goal(num(q.blocked),"Questions blocked",!q.blocked,questions,()=>{
    const id=blockedQuestions.find(k=>nodes[k].verdict==="refuted")??blockedQuestions[0]??ids.question[0];
    jump(id);
  });
  const policy=choice.bands?Object.entries(choice.bands).map(([p,range])=>
    range?p+" "+(range[0]===range[1]?seconds(range[0]):range[0]+"–"+seconds(range[1])):p).join(", ")||"no jobs":
    (origin.keep.length?"all except "+origin.keep.join(", "):"all purposes")+
      (origin.keepJobs.length?" · "+num(origin.keepJobs.length)+" named exceptions":"");
  el("scope").textContent=(report.kind==="source"?"Checked against ":"")+plans[key]+" · "+
    origin.multiplier+"× estimate · "+seconds(origin.floor)+" floor · "+policy;
  const ok=g.ok&&(!transfer||transfer.complete&&transfer.earlierMet)&&!report.impact?.drift&&!report.impact?.controls.length;
  el("impact").textContent=(ok?"Review goals met. ":"Review goals unmet. ")+
    num(q.available)+" questions available · "+num(q.unknown)+" unknown · "+num(g.missingClocks)+" missing clocks or windows.";
  el("limits").textContent=num(j.changed)+" changed requests · "+num(j.dependent)+" more jobs blocked · "+
    num(j.blockedPasses)+" historical passes affected ("+num(choice.summary.crossingPasses)+" new crossings) · "+
    num(j.unknown)+" jobs unknown · "+num(p.dependent)+" affected phase"+(p.dependent===1?"":"s");
  if(report.impact)el("limits").textContent+=" · "+num(report.impact.generated)+" generated checks. Saved answers alone cannot establish execution.";
  download("plan","plan.json",choice.plan);
  el("draft").hidden=!choice.plan;
  el("draftPin").replaceChildren();
  if(choice.plan)pin(el("draftPin"),"Draft SHA-256",JSON.parse(choice.plan).draftSha256);
  el("draftCommand").textContent="python3 -I -S reader.pyz paths factory.loop --evidence inputs.loop "+
    report.evidenceSha256+" --plan plan.json"+(ok?" --check --draft-rule runner_time.py":"");
  const menu=el("purpose");
  if(!menu.options.length){
    const purposes=new Set([...fit.changed,...fit.exceptions].map(k=>nodes["job/"+k].purpose));
    for(const p of [...purposes].sort())add(menu,"option",p);
    if(fit.targets.length)menu.value=nodes["job/"+fit.targets[0]].purpose;
    menu.onchange=estimateGroups;
    el("subset").onclick=()=>{subset=null;show(pick);};
  }
  estimateGroups();
  if(transfer)transferView(key,ok);
}
"""


TRANSFER_AIM = """
<p id="comparison"></p>
<p id="loss" class="notice unexpected" hidden></p>
"""


TRANSFER_SCRIPT = r"""
function beginTransfer(){
  const t=transfer,old=t.previous,plan=JSON.parse(t.plan);
  const method={focused:"focused range",wide:"wider range",purposes:"purpose rule"}[plan.strategy];
  el("choices").className="transfer";
  el("strategy").textContent="Both repairs stay within the frozen ranges and retain as many failure windows as possible. "+
    "Focused then changes the fewest requests and Wider the most.";
  el("comparison").textContent=t.revision.slice(0,12)+" → "+report.revision.slice(0,12)+" · "+
    num(t.jobs)+" → "+num(ids.job.length)+" jobs · "+num(t.questions)+" → "+num(questions.length)+" linked questions. "+
    "The earlier "+method+" changed "+num(old.jobs.changed)+" requests and blocked "+
    num(old.questions.blocked)+" questions. On the later history the "+comparisonName()+" changes "+num(t.retained)+" of those requests and "+
    num(t.addedChanges.length)+" of "+num(t.added.length)+" added jobs.";
  if(!t.complete){
    el("loss").hidden=false;
    el("loss").textContent="Evidence coverage declined. Check source gaps, "+num(t.lost.length)+
      " missing or revised jobs, "+num(t.lostInputs.length)+" decisions with lost inputs and "+
      num(t.lostQuestions.length)+" lost or revised questions before using this comparison.";
  }
  if(!t.earlierMet){
    el("loss").hidden=false;
    el("loss").textContent+=" The earlier plan missed its original goals.";
  }
  el("intent").textContent="Save time receipt on later history ↓";
  download("earlier","earlier.json",t.plan);
  for(const [name,value] of Object.entries({"Earlier Git revision":t.revision,"Earlier time history SHA-256":t.historySha256,
    "Earlier inputs SHA-256":t.evidenceSha256,"Frozen draft SHA-256":plan.draftSha256}))pin(el("pins"),name,value);
}
function transferOrigin(n){
  if(n.kind==="job"){
    const earlier=!transfer.added.includes(n.id);
    add(box,"small",(earlier?"Earlier job":"Added job")+
      (Object.hasOwn(choices.carried.changed,"job/"+n.id)?" · Changed under the "+comparisonName():"")+" · ");
  }
  if(n.kind!=="question")return;
  const i=n.index,group=transfer.oldOnly.includes(i)?"earlier jobs only":
    transfer.newOnly.includes(i)?"added jobs only":transfer.both.includes(i)?"earlier and added jobs":null;
  add(box,"small",(transfer.newQuestions.includes(i)?"Newly linked question":"Earlier question")+
    (group?" · The "+comparisonName()+" blocked it through changes to "+group:""));
}
function comparisonName(){
  return report.impact?.drift?"tested implementation":"frozen rule";
}
function transferView(key,ok){
  const t=transfer,carried=key==="carried";
  const bar=el("cohorts");
  bar.hidden=false;
  bar.replaceChildren();
  add(bar,"strong","Questions blocked by the "+comparisonName());
  for(const [field,label] of [["oldOnly","Earlier jobs only"],["both","Both"],["newOnly","Added jobs only"]]){
    const keys=t[field].map(i=>"question/"+i);
    const remaining=keys.filter(id=>state(id)==="blocked");
    const b=add(bar,"button",label+" · "+num(keys.length)+(carried?"":" ("+num(remaining.length)+" still blocked)"));
    b.disabled=!keys.length;
    b.onclick=()=>{
      trail.length=0;
      subset={label,keys};
      jump(keys.find(k=>nodes[k].verdict==="refuted")??keys[0],false);
    };
  }
  if(t.addedChanges.length)add(bar,"button","Added jobs with a change →").onclick=()=>inspectJobs("Added jobs with a change",t.addedChanges);
  el("plan").textContent=carried?"Save earlier plan ↓":"Save current plan ↓";
  if(carried){
    download("plan","earlier.json",t.plan);
    el("draft").hidden=!ok||!t.complete;
    el("draftCommand").textContent="python3 -I -S reader.pyz paths earlier.loop --evidence earlier-inputs.loop "+
      t.evidenceSha256+" --plan earlier.json --check --draft-rule runner_time.py";
  }
}
"""
