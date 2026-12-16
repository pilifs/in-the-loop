"""Explore precomputed stall thresholds and return a choice for full replay."""
from base64 import b64encode
from hashlib import sha256
from string import Template

from . import digest, encode
from .page import STYLE


def render(data):
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    stall = data.get("criterion") == "stall"
    if stall:
        headline = "Which steps had time to stall?"
        aim = ("Keep the failed jobs with time for a full stall window at 1×, while leaving no passing job "
               "with that much time. Count only earlier thresholds, including on steps already over the original one.")
        explanation = ("A stall needs a sample past the threshold and a full window without progress. "
                       "These counts use clocks alone. CPU, output, actual stops and outcomes remain open.")
        catalog = "Jobs with room for a stall window at one estimate"
        title = "Time for a stall at 1×"
        legend = "Each bar ends at the last earlier threshold with room for a full window."
    else:
        headline = "How early can stall checks start?"
        aim = ("Try to keep every failed job that newly crossed a step threshold at 1× in view, while avoiding new crossings\n"
               "on historical passes.")
        explanation = ("Each changed request leaves the worker outcome open. A crossing means a recorded step ran\n"
                       "  past the proposed threshold. Whether the runner would stop the job stays unknown.")
        catalog = "Jobs crossing at one estimate"
        title = "Crossings at 1×"
        legend = "Each bar ends at the job’s last crossing."
    style = STYLE + EXTRA
    script = _script(stall)
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(script)}")
    payload = encode(data).decode("ascii").replace("<", r"\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Earlier stall checks · In the Loop</title><style>{style}</style></head>
<body><header><div class="wrap bar"><strong>In the Loop</strong> Private review <code id="rev"></code></div></header>
<noscript>This local file needs JavaScript to display the comparisons.</noscript>
<main class="wrap">
<div class="headline"><h1>{headline}</h1><span id="coverage"></span></div>
<p>{aim} <span id="scope"></span></p>
<div id="alerts"></div>
<div class="panels">
<section class="panel" aria-label="Compare rules">
  <div class="line">
    <label for="multiplier">Estimate × <input type="number" id="multiplier" min="1" max="4" step="0.001" required></label>
    <button id="save">Save proposal ↓</button>
  </div>
  <input type="range" id="tick" min="1000" max="4000" step="1" aria-label="Estimate multiplier">
  <div class="axis" aria-hidden="true"><span>1×</span><span>2×</span><span>3×</span><span>4×</span></div>
  <div id="bands"></div>
  <div id="presets" role="group" aria-label="Select a multiplier"></div>
  <small id="choice" role="status"></small>
  <button id="inspect" hidden></button>
</section>
<section class="panel" aria-label="Consequences">
  <div class="line"><h2>Historical exposure</h2><b id="selected"></b></div>
  <table id="comparison"></table>
  <small id="transfer"></small>
  <p>{explanation}</p>
</section>
</div>
<details id="limits"><summary>Coverage and missing evidence</summary><div id="gaps"></div></details>
<div class="toolbar">
  <div id="cohorts" role="group" aria-label="Inspect history"></div>
  <div id="bounds"><button id="pass">Limiting pass →</button><button id="fail">Limiting failure →</button></div>
</div>
<div class="review">
  <section id="catalog" aria-label="{catalog}">
    <h2 id="crossings">{title}</h2>
    <p>{legend} The mark tracks your selection.</p>
    <div id="list"></div>
  </section>
  <article id="job" tabindex="-1" aria-label="Step evidence"></article>
</div>
<details id="repro"><summary>Check the proposal offline</summary>
<p id="hint"></p><code class="source" id="command"></code>
<p>Compare the first window’s SHA-256 with a trusted pin. The download includes that binding, your multiplier
and the preview counts for the first history. The reader replays the choice before drafting any code.</p>
<code class="source" id="pin"></code>
<p>Reproduce the initial selection and the complete comparison with the reader.</p>
<code class="source" id="original" data-pin="{digest(encode(data))}"></code><div id="sources"></div>
</details></main>
<script id="report" type="application/json">{payload}</script><script>{script}</script></body></html>"""


EXTRA = """
body {font-variant-numeric:tabular-nums}
h2 {font:650 19px/1.25 system-ui;margin:0;letter-spacing:-.02em}
#alerts .notice {margin-bottom:12px;overflow-wrap:anywhere}
#transfer {font-weight:600;color:var(--teal)}
.panels {display:grid;grid-template-columns:1.2fr 1fr;gap:16px}
.panel {background:white;border:1px solid var(--edge);border-radius:12px;padding:18px;min-width:0}
.panel p {margin:10px 0 0}
label,#selected {font-weight:650}
#multiplier {width:7.4em;margin-left:4px;padding:5px 8px;font-size:18px;color:var(--teal);font-weight:650}
#multiplier:invalid {border-color:#a13711;color:#a13711}
#tick {padding:0;display:block;margin:14px 0 0;accent-color:var(--teal);cursor:pointer}
.axis {display:flex;justify-content:space-between;font-size:12px;color:var(--muted)}
#bands {padding:0 8px}
#bands .line {margin-top:8px;font-size:14px;gap:6px}
svg {display:block;width:100%;height:18px;margin:5px 0}
#presets {display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 8px}
#presets button,.pair button {font-size:12px;padding:6px 8px}
#presets [aria-pressed=true],.pair [aria-pressed=true] {background:#0f4847;color:white}
#choice {display:block}
#choice.warn {color:#a13711}
#inspect {font-size:13px;padding:4px 0;border:0;margin-top:6px;color:#963707}
#comparison {margin:10px 0 6px}
#comparison th,#comparison td {padding:6px 4px;overflow-wrap:anywhere}
#comparison td:nth-child(3) {background:#eef7f5}
#comparison td.bad {color:#9b340b;background:#ffefe7;font-weight:650}
#list button {padding:8px}
#list svg {height:12px}
#list .line {gap:4px}
#list .title {display:block;text-overflow:ellipsis;white-space:nowrap;overflow:hidden}
#job h2 {font:500 14px/1.4 ui-monospace,monospace;margin:8px 0}
#job h3 {font:650 14px/1.4 system-ui;margin:14px 0 0}
.pair {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:8px}
.pair button {display:grid;text-align:left;gap:3px;padding:10px;background:#f3f6f6;overflow-wrap:anywhere}
.pair strong {font-size:19px;font-weight:650}
.pair span {font-weight:500}
.source {font-size:12px;user-select:all}
#limits summary {color:var(--muted)}
@media(max-width:850px) {
  .bar {min-height:46px;font-size:12px;gap:2px}
  .bar code {font-size:11px}
  .panels,.review {grid-template-columns:1fr;gap:10px}
  #coverage {font-size:13px}
  .panel {padding:12px}
  .toolbar button {padding:7px 8px}
  #job {grid-row:1}
  #list {max-height:45vh}
  #multiplier {width:5.6em;font-size:16px}
  .panel .line {gap:4px}
  #save {padding:7px}
}
"""


def _script(stall):
    # Only fixed labels and controls enter the program. Preserve the original
    # crossing review byte for byte, including its reproducible offline tour.
    if stall:
        return SCRIPT.substitute(
            passes="Passes with time", failures="Failures with time", count=" jobs with time at 1×",
            empty="No measured step has an earlier threshold and room for a full stall window at 1× in this scope.",
            yes="Time available", no="No earlier window", protect="Exclude this pass at",
            last="Last with room", next="First excluded", see="See the exposed pass",
            step=STALL_STEP, tooltip='b.title="Threshold "+limit+" s · window "+s.stall+" s";',
            note=('"One qualifying step counts the job once. The time bound includes one millisecond for rounding '
                  'when the last poll is unavailable. A hard ceiling takes precedence."'),
            conflict=STALL_CONFLICT, double=STALL_DOUBLE, option=" --progress", hint=STALL_HINT,
            command='cmd+" --choice stall-choice.json";')
    return SCRIPT.substitute(
        passes="Passing crossings", failures="Failed crossings", count=" crossings at 1×",
        empty="No measured step newly crossed a threshold at 1× in this scope.",
        yes="Crosses", no="Within limit", protect="Keep this pass within the threshold at",
        last="Last crossing", next="First within", see="See the passing crossing",
        step=CROSSING_STEP, tooltip='b.title="Recorded "+s.wall+" s · threshold "+limit+" s";',
        note=CROSSING_NOTE, conflict=CROSSING_CONFLICT, double="", option="", hint="",
        command='cmd+" --choice stall-choice.json "+(exampleSha256?"--check":"--save review.json");')


CROSSING_STEP = r'''add(box,"h3","Step "+s.index+" · "+num(s.wall)+" s recorded");
    add(box,"p","Stall threshold · "+num(s.before)+" s originally · "+num(s.atStart)+" s at 1×");'''
CROSSING_NOTE = r'''"The recorded time must exceed the new threshold and stay within the original one. "+
    "One crossing step counts the job once. Times shown to six decimal places at most."'''
CROSSING_CONFLICT = r'''if(!valid)add(el("alerts"),"div",title+" · The pass bound exceeds the failure bound. No choice meets both.","notice alert");'''


STALL_STEP = r"""
    const threshold=Math.min(s.before,s.ceiling,s.explicit||Infinity,Math.max(300,(tick/1000)*s.estimate));
    const clock=s.lastPoll??s.wall;
    const margin=Math.min(clock,s.ceiling)-threshold-s.stall;
    const room=tick<=s.until;
    add(box,"h3","Step "+s.index+" · "+num(clock)+(s.lastPoll==null?" s elapsed":" s at last poll"));
    add(box,"p","Original threshold "+num(s.before)+" s · proposed "+num(threshold)+" s · window "+num(s.stall)+" s");
    const detail=add(box,"div",null,"notice "+(room?"intended":""));
    add(detail,"strong","Time left after threshold and window · "+(margin>0?"+":"")+num(margin)+" s");
    add(detail,"div","Clock bound "+num(s.end)+" s · "+
        (threshold>=s.before?"Threshold unchanged":room?"Time for a full window":"Too little time"));
"""


STALL_CONFLICT = r"""
  if(!valid)add(el("alerts"),"div",title+" · No single multiplier fits. Excluding passes requires at least "+
    times(c.lower)+". Keeping all "+num(c.targets)+" failures requires at most "+times(c.upper)+
    ". Try the two bound buttons below to see which jobs set them.","notice alert");
  add(el("gaps"),"p",title+" at 1× · "+num(c.missingClocks)+" missing clocks · "+
    num(c.missingWindows)+" missing stall windows. Steps with missing evidence impose no constraint.");
"""


STALL_DOUBLE = r"""
el("double").onclick=()=>{
  const c=later??first;
  select(2000);
  catalog(c);
  const eligible=c.jobs.filter(j=>j.until>=tick);
  if(eligible.length){
    inspect(eligible.reduce((a,b)=>a.until<=b.until?a:b));
    box.focus();
  }
};
"""


STALL_HINT = r"""
el("hint").textContent=(exampleSha256?"Both December samples are included. ":"Replace the history names with your private files. ")+
  "Check the download with a trusted reader. Add --check to require that every range fits. "+
  "To draft observation settings for an earlier policy, add --draft-preview preview.toml. "+
  "The draft cannot stop work. A rule draft needs a choice that fits all histories.";
"""


SCRIPT = Template(r"""
"use strict";
const el=id=>document.getElementById(id);
const data=JSON.parse(el("report").textContent), {first,later,allowed,selection,transfer,exampleSha256}=data;
const histories=later?[first,later]:[first], name=c=>c===first?"First":"Later";
const num=n=>n.toLocaleString("en-US",{maximumFractionDigits:6});
const times=t=>(t/1000).toFixed(3)+"×", short=sha=>sha.slice(0,12);
const fits=(c,t)=>c.lower<=t && t<=c.upper;
const bounds=c=>c.lower>c.upper?"No overlap":c.lower===c.upper?times(c.lower):times(c.lower)+" – "+times(c.upper);
const box=el("job"),input=el("multiplier"),slider=el("tick");
let current=first, tick=data.tick, job;
function add(parent,tag,text,cls){
  const node=document.createElement(tag);
  if(text!=null)node.textContent=text;
  if(cls)node.className=cls;
  parent.append(node);
  return node;
}
function preview(c,t){
  let {open,changedSteps}=c.events[0],passes=0,failures=0;
  for(const e of c.events){
    if(e.tick>t)break;
    ({open,changedSteps}=e);
  }
  for(const j of c.jobs)if(t<=j.until){
    if(j.status==="passed")passes++;
    if(j.status==="failed")failures++;
  }
  return {open,changedSteps,passes,failures};
}
function bar(parent,lo,hi,color){
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("aria-hidden","true");
  const x=t=>(t-1000)/30;
  function rect(start,width,h,fill){
    const r=document.createElementNS(svg.namespaceURI,"rect");
    for(const [k,v] of Object.entries({x:start+"%",width,y:(100-h)/2+"%",height:h+"%",fill,rx:2}))
      r.setAttribute(k,v);
    svg.append(r);
  }
  rect(0,"100%",60,"#e6ecec");
  if(lo<=hi)rect(x(lo),Math.max(.4,x(hi)-x(lo))+"%",60,color);
  rect(x(tick),3,100,"#152f32");
  svg.lastChild.setAttribute("transform","translate(-1.5 0)");
  parent.append(svg);
  return svg.lastChild;
}
function band(c){
  const line=add(el("bands"),"div",null,"line");
  add(line,"strong",name(c)+" · "+bounds(c));
  const tag=add(line,"span");
  const mark=bar(el("bands"),c.lower,c.upper,"#41b39d");
  return ()=>{
    mark.setAttribute("x",(tick-1000)/30+"%");
    tag.textContent=c.violations?"Baseline error":!c.assessed?"Unassessed":fits(c,tick)?"Within range":"Outside range";
    tag.className="tag "+(c.violations || !fits(c,tick)?"alert":c.assessed?"preserved":"unknown");
  };
}
function comparison(){
  const table=el("comparison");
  table.replaceChildren();
  const headings=add(table,"tr");
  const cols=[[first,1000,"First · 1×"],[first,tick,"First"],...(later?[[later,tick,"Later"]]:[])];
  add(headings,"th","Jobs");
  const values=cols.map(([c,t,label])=>{
    add(headings,"th",label);
    return {...preview(c,t),unknown:c.unknown,total:c.total,targets:c.targets};
  });
  function row(title,field){
    const tr=add(table,"tr");
    add(tr,"th",title);
    for(const v of values){
      const bad=field==="passes" && v.passes>0 || field==="failures" && v.failures<v.targets;
      add(tr,"td",num(v[field])+(field==="failures"?" / "+num(v.targets):""),bad?"bad":"");
    }
  }
  row("$passes","passes");
  row("$failures","failures");
  row("Open requests","open");
  row("Unknown budgets","unknown");
  row("All jobs","total");
  row("Changed steps","changedSteps");
}
function limiting(c,status){
  return c.jobs.find(j=>j.status===status && j.until===(status==="passed"?c.lower-1:c.upper));
}
function inspect(j){
  job=j;
  box.replaceChildren();
  for(const b of el("list").children)b.setAttribute("aria-pressed",b.dataset.id===j?.id);
  if(!j){add(box,"p","$empty");return;}
  const pass=j.status==="passed",fail=j.status==="failed";
  const line=add(box,"div",null,"line");
  add(line,"span",name(current)+" · "+j.purpose+" · "+j.status);
  const cross=tick<=j.until;
  add(line,"span",(cross?"$yes":"$no")+" at "+times(tick),
      "tag "+((pass&&cross || fail&&!cross)?"alert":"preserved"));
  add(box,"h2",j.id);
  const role=pass && j.until+1===current.lower?"This pass sets the lower bound. ":
    fail && j.until===current.upper?"This failure sets the upper bound. ":"";
  add(box,"div",role+(pass?"$protect "+times(j.until+1)+" or higher.":
    fail?"Keep this failure in view at "+times(j.until)+" or lower.":"This job imposes no constraint."),"notice");
  const decisive=j.steps.find(s=>s.until===j.until);
  for(const s of j.steps){
    $step
    const pair=add(box,"div",null,"pair");
    for(const [id,t,limit,label] of [["last",s.until,s.atLast,"$last"],["next",s.until+1,s.atNext,"$next"]]){
      const b=add(pair,"button");
      if(s===decisive)b.id=id;
      b.dataset.tick=t;
      b.setAttribute("aria-pressed",tick===t);
      add(b,"span",label+" · "+times(t));
      add(b,"strong",num(limit)+" s");
      $tooltip
      b.onclick=()=>select(t);
    }
  }
  add(box,"p",$note);
}
function pick(j){
  inspect(j);
  if(matchMedia("(max-width:850px)").matches)box.focus();
}
function catalog(c){
  current=c;
  for(const b of el("cohorts").children)b.setAttribute("aria-pressed",b.id===name(c).toLowerCase());
  el("crossings").textContent=num(c.jobs.length)+"$count";
  for(const [id,status] of [["pass","passed"],["fail","failed"]]){
    const j=limiting(c,status);
    el(id).disabled=!j;
    el(id).onclick=()=>{inspect(j);if(j)box.focus();};
  }
  el("list").replaceChildren();
  for(const j of c.jobs){
    const b=add(el("list"),"button");
    b.title=j.id;
    b.dataset.id=j.id;
    const line=add(b,"div",null,"line");
    add(line,"span",j.status+" · "+j.purpose);
    add(line,"span","Through "+times(j.until));
    bar(b,1000,j.until,j.status==="passed"?"#e4976d":"#6aa7ab");
    add(b,"small",j.id,"title");
    b.onclick=()=>pick(j);
  }
  inspect(limiting(c,tick>c.upper?"failed":"passed")??limiting(c,"failed")??c.jobs[0]);
  const selected=el("list").querySelector('[aria-pressed="true"]');
  if(selected)el("list").scrollTop=selected.offsetTop;
}
function preset(id,title,t,c=first,status){
  const b=add(el("presets"),"button",title+" "+times(t));
  b.id=id;
  b.dataset.tick=t;
  b.onclick=()=>{
    select(t);
    if(status){
      catalog(c);
      const j=limiting(c,status);
      if(j)inspect(j);
    }
  };
}
const markers=histories.map(band);
function select(t,typing=false){
  tick=t;
  slider.value=t;
  slider.setAttribute("aria-valuetext",times(t));
  if(!typing)input.value=(t/1000).toFixed(3);
  for(const marker of markers)marker();
  for(const svg of el("list").querySelectorAll("svg"))svg.lastChild.setAttribute("x",(t-1000)/30+"%");
  for(const b of document.querySelectorAll("button[data-tick]"))b.setAttribute("aria-pressed",+b.dataset.tick===tick);
  el("selected").textContent=times(tick);
  const good=fits(first,tick) && first.assessed && !first.violations;
  el("choice").textContent=(!good?"Outside the first range or unconfirmed. ":"")+
    "Export uses the first history only."+(later?" The later history tests the same value.":"");
  el("choice").className=good?"":"warn";
  const issue=histories.find(c=>!fits(c,tick));
  el("inspect").hidden=!issue;
  if(issue){
    const status=tick<issue.lower?"passed":"failed";
    el("inspect").textContent=name(issue)+(status==="passed"?" · $see →":" · See the missed failure →");
    el("inspect").onclick=()=>{catalog(issue);inspect(limiting(issue,status));box.focus();};
  }
  el("save").disabled=false;
  comparison();
  if(job){
    const focus=box.contains(document.activeElement)?document.activeElement.dataset.tick:null;
    inspect(job);
    if(focus)box.querySelector('button[data-tick="'+focus+'"]')?.focus({preventScroll:true});
  }
}
el("save").onclick=()=>{
  const choice={...selection,tick,preview:preview(first,tick)};
  const link=add(document.body,"a");
  link.href=URL.createObjectURL(new Blob([JSON.stringify(choice)+"\n"],{type:"application/json"}));
  link.download="stall-choice.json";
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
slider.oninput=()=>select(+slider.value);
input.oninput=()=>{
  if(input.validity.valid)select(Math.round(input.valueAsNumber*1000),true);
  else{
    el("save").disabled=true;
    el("choice").className="warn";
    el("choice").textContent="Enter 1 to 4 in increments of 0.001. The comparison keeps the last valid choice.";
  }
};
input.onchange=()=>{if(input.validity.valid)select(tick);};
el("rev").textContent=short(first.revision)+(later?" → "+short(later.revision):"");
el("coverage").textContent="First history · "+num(first.assessed)+" of "+num(first.total)+" budgets assessed";
el("scope").textContent="Change "+(allowed.includes("all")?"all purposes":allowed.join(", "))+
  ". Keep the 300 s floor, explicit limits and runner ceilings.";
preset("start","Try",1000);
preset("double","Try",2000);$double
for(const c of histories){
  const title=name(c), id=title.toLowerCase(), prefix=c===first?"":"later-";
  const valid=c.lower<=c.upper;
  preset(prefix+"earliest",title+(valid?" min":" pass bound"),c.lower,c,"passed");
  preset(prefix+"latest",title+(valid?" max":" failure bound"),c.upper,c,"failed");
  const b=add(el("cohorts"),"button",title+" · "+short(c.revision));
  b.id=id;
  b.onclick=()=>catalog(c);
  if(c.violations)add(el("alerts"),"div",title+" · "+num(c.violations)+" baseline violations. Resolve before relying on this range.","notice alert");
  $conflict
  if(!c.targets)add(el("alerts"),"div",title+" · No failed job imposes an upper bound.","notice");
  add(el("gaps"),"strong",title+" · "+num(c.assessed)+" budgets assessed · "+num(c.unknown)+" unknown");
  const gaps=Object.entries(c.gaps).map(([k,n])=>num(n)+" "+k);
  add(el("gaps"),"p",[...gaps,num(c.sourceGaps)+" source gaps",num(c.missingStepTimes)+" missing step times"].join(" · "));
  add(el("sources"),"small",title+" history · "+c.revision);
  add(el("sources"),"code",c.historySha256,"source");
}
preset("baseline","Original",4000);
if(later && transfer){
  const {added,addedAssessed,disrupted}=transfer;
  el("transfer").textContent="Later history · "+num(addedAssessed)+" of "+num(added)+" added jobs assessed";
  add(el("gaps"),"p",num(added-addedAssessed)+" added jobs lack a budget comparison. "+
    num(disrupted.length)+" earlier jobs are missing or have changed evidence.");
  if(disrupted.length)add(el("alerts"),"div","The transfer check fails. "+num(disrupted.length)+
    " earlier jobs are missing or have changed evidence. First affected job · "+disrupted[0],"notice alert");
}
el("pin").textContent=selection.windowSha256;
if(exampleSha256){
  el("hint").textContent="The reader includes both December samples. To draft a rule that fits both, add --draft-rule runner_time.py to the following check. Full receipts require the original histories.";
  add(el("sources"),"small","December timing sample · original histories identified below");
  add(el("sources"),"code",exampleSha256,"source");
  add(el("gaps"),"p","This example carries recorded timing inputs. The original worker contexts and full receipts stay in the source trees.");
}else{
  el("hint").textContent="Use a trusted reader. Replace HISTORY"+(later?" and LATER":"")+" with the corresponding private files.";
}
${hint}const cmd="python3 -I reader.pyz window$option "+(exampleSha256?"--example":"HISTORY"+(later?" --later LATER":""))+
  (allowed.includes("all")?"":allowed.map(p=>" --allow "+p).join(""));
el("command").textContent=$command
el("original").textContent=cmd+" --multiplier "+(data.tick/1000).toFixed(3)+" --expect "+el("original").dataset.pin;
select(tick);
catalog(first);
""")
