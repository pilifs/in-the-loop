"""Offline display of selection results. All branches are evaluated before export."""
from base64 import b64encode
from dataclasses import asdict
from hashlib import sha256
from html import escape
import json


def page(title, body, data, style, script):
    """One stylesheet, one program and inert data. The page's own policy lets nothing else load or run."""
    def allowed(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    # Not even a closing script tag in the data can end its element.
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {allowed(style)}; script-src {allowed(script)}")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · In the Loop</title><style>{style}</style></head>
<body>{body}<script id="report" type="application/json">{payload}</script><script>{script}</script></body></html>"""


def render(h, source, finish, collected, pins, waiting, study=None):
    baseline = h.reselect("listed", withhold=finish.withheld)
    policies = baseline, finish, collected
    links = source["links"]

    def outcome(query, key, citations):
        return dict(**asdict(query.decisions[key]),
                    linked=[k for k in citations if query.impact.status(k) == "supported"])

    cases = []
    for key, choice in h.choices.items():
        label = key.removeprefix("select/")
        parts = label.split("/")
        citations = {k: v for k, v in links.items() if k.startswith(label + "#")}
        jobs = {}
        for job, _ in choice.candidates:
            # Keep omission local to the chosen assessment. The facts are
            # retained, so this exercise does not redact anything.
            withheld = [*finish.withheld, job]
            trials = [h.reselect(rule, ranks=ranks, withhold=withheld)
                      for rule, ranks in (("listed", None), ("earliest", None), ("earliest", source["collected"]))]
            jobs[job] = dict(basis=h.nodes[job].basis, pin=h.nodes[job].sha256,
                             omit=[outcome(q, key, citations) for q in trials], **source["facts"].get(job, {}))
        cases.append(dict(key=key, name="/".join(parts[:2]) + " #" + parts[2], study=" / ".join(parts[4:]),
                          jobs=jobs, order=[k for k, _ in choice.candidates],
                          reported=source["metrics"][key], citations=citations,
                          files={k: source["references"][k] for k in citations},
                          trials=[outcome(q, key, citations) for q in policies]))
    cases.sort(key=lambda c: (not any(t["status"] == "changed" for t in c["trials"]),
                              not bool(c["citations"]), c["key"]))
    scenarios = {k: v["cases"] for k, v in waiting["policies"].items()}
    results = {k: v["cases"] for k, v in study["policies"].items()} if study else None
    data = dict(files=results, waits=scenarios, cases=cases, withheld=finish.withheld, outside=source["outside"], other=source["otherSchemas"], pins=pins,
                intact=sum(finish.impact.status(k) == "supported" for k in links), citations=len(links))
    title = "Which later results can we use?" if study else "Would waiting change the result?"
    return page(title, BODY, data, STYLE, SCRIPT).encode()


BODY = """
<header><div><b>↳ &nbsp; In the Loop</b> <span>Decision review</span><small>Offline · Read only</small></div></header>
<main>
<p class="eyebrow">Review evidence &nbsp; / &nbsp; Recorded attempts</p>
<h1 id="headline">Would waiting change the result?</h1>
<p id="lead"></p>
<div id="mode" role="group" aria-label="Choose a question">
<button id="files" hidden>Prefer a retry</button><button id="delay">Wait for pending work</button><button id="full">Compare the full list</button></div>
<div id="fileOptions" hidden>
<label>Prefer <select id="position"><option value="last">Last match in list</option><option value="second">Second eligible attempt</option></select></label>
<label>Require <select id="require"><option value="any">No match required</option><option value="counts" selected>Counts by kind</option>
<option value="finite">Finite rows</option><option value="open">Open rows</option><option value="rows">All normalized rows</option>
<option value="literal">Rows with paths</option><option value="execution">Entire execution file</option></select></label>
</div>
<div id="options">
<label>First observation <select id="clock"><option value="finished">Worker finish</option><option value="collected">Collection time</option></select></label>
<label>Prefer <select id="priority"><option value="listed">First in list</option><option value="newest">Latest start</option></select></label>
</div>
<p id="summary" aria-live="polite"></p>
<nav id="policies" aria-label="Choose an ordering rule"></nav>
<div class="layout">
<aside><label for="query">Find an assessment</label>
<input id="query" type="search" placeholder="Project, PR or job" autocomplete="off">
<div id="count"></div><div id="cases"></div></aside>
<article aria-live="polite" id="detail"></article></div>
<footer><details><summary>Scope and verification</summary>
<p>A qualifying attempt passed, fulfilled the request and has a finite or target row in its checked execution file.
The comparison holds these observations fixed. Missing evidence leaves the choice unknown.
A worker timestamp cannot establish when a reviewer saw a result.
Citation checks trace published refutations to the cited files and controls. They do not rerun the checks or establish fresh verdicts.</p>
<p>For each assessment the wait scenario freezes the list at the first completion on the chosen clock.
It includes the whole first group. A different start tied with that boundary leaves the set unknown.
Latest start breaks equal starts by list order. The wait ends after all included results arrive.
A missing attempt leaves this exercise unresolved. These are reconstructed scenarios with fixed starts and arrivals.
They cannot establish whether a wait would have changed the work or delayed publication.</p>
<p id="fileScope" hidden>The retry comparison holds the whole list fixed. Last match searches backwards. Second eligible tries just the second qualifying entry.
Both keep the first when the preferred alternatives fail the requirement. Normalization removes only the top-level receipt field of each row.
Counts group all rows by kind. Finite and open each select only their own kind of normalized row, including empty arrays.
Rows with paths use the original ordered arrays in canonical JSON. Entire file compares the original execution bytes.
Changing a file reopens a consumer that needs it even if another file matches. The file consumers are hypothetical.</p>
<p>The page displays precomputed decisions. To check them, open the inventory in the Python client and replay each comparison.
Keep the supplied digests separately. Withholding here simulates a gap and retains all source data.</p><div id="pins"></div></details></footer>
</main><noscript>Enable JavaScript to explore these local results.</noscript>
"""

STYLE = """
*{box-sizing:border-box}
:root{--ink:#183536;--muted:#526867;--green:#056556;--warm:#953e17;--line:#d4deda}
body{margin:0;background:#f5f6f1;color:var(--ink);font:15px/1.5 system-ui,sans-serif}
header{background:#103334;color:#fff}header div,main{width:min(94%,1160px);margin:auto}
header div{height:56px;display:flex;align-items:center;gap:18px}header b{font-size:18px}header span,header small{color:#b8d7d1}
header small{margin-left:auto}
[hidden]{display:none!important}
#mode,#options,#fileOptions{display:flex;align-items:center;gap:18px;flex-wrap:wrap}
#mode{border-bottom:1px solid var(--line);margin-bottom:18px}
#mode button{font-weight:650;padding:7px 1px 11px;border-radius:0;color:var(--muted);width:auto}
#mode button[aria-pressed=true]{color:var(--green);border-bottom:3px solid var(--green);padding-bottom:9px}
#options label,#fileOptions label{font-size:14px}select{margin-left:5px;background:white;color:var(--ink);font:inherit;font-weight:450;padding:7px;border:1px solid #aabdb6;border-radius:7px}
#summary{margin-top:12px;color:var(--green);font-weight:600}
.waiting .job{grid-template-columns:1.2fr 1fr 1fr 1fr 92px}
.waiting article p{overflow-wrap:anywhere}
.job .arrived{color:var(--warm);font-weight:650}
.filegrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,165px),1fr));gap:7px;margin:11px 0}
.filecell{background:#edf6ef;padding:8px 11px;color:var(--green);border-radius:6px}.filecell b{display:block}
.filecell.different,.filecell.unknown{background:#fff2df;color:var(--warm)}article{overflow-wrap:anywhere}
@media(max-width:900px){.waiting .job{grid-template-columns:1fr 1fr;gap:10px}#options{gap:10px}}
@media(max-width:500px){#mode{gap:11px}#mode button{font-size:13px}#options label,#fileOptions label{width:100%;display:flex;align-items:center;justify-content:space-between}#options select,#fileOptions select{width:55%}}
h1,h2,p{margin:0}h1{font-size:clamp(32px,4vw,48px);line-height:1.08;letter-spacing:-.045em}
h2{font-size:clamp(21px,3vw,29px);letter-spacing:-.025em;line-height:1.25}
.eyebrow{font:600 12px system-ui;letter-spacing:.12em;text-transform:uppercase;color:var(--green);margin:30px 0 9px}
#lead{margin:12px 0 20px;color:var(--muted)}label,b,summary{font-weight:650}
button,input{font:inherit;color:inherit;border-radius:8px}button,summary{cursor:pointer}
button{display:block;width:100%;text-align:left;background:none;border:1px solid transparent;padding:10px 12px}
button:hover{background:#e1eee9}button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid #4b85ca;outline-offset:-2px}
nav{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}nav button{border-color:var(--line);background:white;padding:15px 18px}
nav strong{font-size:17px}button span{display:block;color:var(--muted);font-size:13px;margin-top:4px}
nav button[aria-pressed=true]{background:var(--green);color:white}nav button[aria-pressed=true] span{color:#e4fff3}
.layout{display:grid;grid-template-columns:minmax(220px,27%) minmax(0,1fr);gap:24px;margin:23px 0;align-items:start}
aside{min-width:0}input{width:100%;margin-top:8px;border:1px solid #aabdb6;background:white;padding:8px 12px}
#cases{max-height:490px;overflow:auto;padding-right:4px}#cases button{font-weight:560;overflow-wrap:anywhere}
#cases button[aria-pressed=true]{background:#dbede5;color:#064b43;border-color:#b3d4c9}
#count,small,.muted{font-size:13px;color:var(--muted)}#count{margin:11px 0}
article{padding:24px 26px;background:white;border:1px solid var(--line);border-radius:12px}
.notice{margin-top:16px;background:#eaf5ed;padding:13px 17px;border-left:4px solid var(--green);color:var(--green)}
.alert{background:#fff2df;color:var(--warm);border-left-color:#c86020}
.notice strong{font-size:17px}h3{font-size:16px;margin:18px 0 7px}
.job{display:grid;grid-template-columns:1.2fr 1fr 1fr 98px;gap:7px;padding:12px 6px;border-top:1px solid var(--line);align-items:center;font-variant-numeric:tabular-nums}
.job small,.job span{display:block}.winner{background:#eaf5ed;color:var(--green)}
.job button{font-size:13px;padding:6px 8px;border:1px solid var(--line);background:white;text-align:center}
.job button:hover{background:var(--ink);color:white}.job button:disabled{color:var(--muted);background:transparent}
code{font-size:13px;overflow-wrap:anywhere}details code{display:block;padding:7px 0;color:var(--muted)}
details{margin-top:12px}.cite{border-left:3px solid var(--green);padding:6px 12px;margin:10px 0;overflow-wrap:anywhere}
.cite.alert{border-left-color:#c86020}footer{margin:12px 0 48px;border-top:1px solid var(--line);color:var(--muted)}footer p{margin:12px 0;max-width:92ch}
@media(max-width:790px){.layout{grid-template-columns:1fr;gap:14px}#cases{max-height:150px}nav button{padding:9px}nav{gap:5px}nav strong{font-size:15px}
article{padding:17px}header span{display:none}.job{grid-template-columns:1fr 1fr;gap:10px}.job button{max-width:110px}h1{font-size:31px}.eyebrow{margin-top:20px}}
"""

SCRIPT = """
const el=id=>document.getElementById(id), data=JSON.parse(el("report").textContent);
const {cases}=data, policies=["Attempt list","Worker finish","Collection time"];
let policy=1, current=null, omit=null, comparing=!!data.files, waiting=!comparing;
el("files").hidden=el("fileScope").hidden=!data.files;
const view=()=>data.waits[el("clock").value+"/"+el("priority").value];
const waited=c=>view()[c.key];
const waitLabel=w=>w.gap?"Unknown":!w.pending.length?"No pending work":
   (w.previous===w.proposed?"Same result":w.previous?"Switch":"New result")+" · +"+w.extraMicros/1000000+" s";
const group=w=>w.gap?4:!w.pending.length?3:w.previous===w.proposed?2:w.previous?0:1;

const short=id=>id?id.split("-").pop():"none";
const add=(p,t,s,c)=>{const n=document.createElement(t);n.textContent=s||"";if(c)n.className=c;p.append(n);return n};
const button=(p,label,desc,on,click)=>{
 const b=add(p,"button");b.type="button";add(b,"strong",label);add(b,"span",desc);
 b.setAttribute("aria-pressed",String(on)); b.onclick=click;return b;
};
const state=r=>r.status==="unknown"?(r.tied.length?"Tied":"Unknown"):r.status==="changed"?"Changed":"Unchanged";
el("lead").textContent=cases.length+" multi-attempt reviews · "+data.outside+" other PR reviews and "+data.other+" other formats outside this comparison · "+
 data.intact+" of "+data.citations+" qualified refutations keep their cited files under both clock rules."+
 (data.withheld.length?" Starting with "+data.withheld.length+" simulated omissions.":"");
for(const [name,pin] of Object.entries(data.pins))add(el("pins"),"code",name+"  "+pin);
const labels={counts:"Counts by kind",finite:"Finite rows",open:"Open rows",rows:"All normalized rows",literal:"Rows with paths",execution:"Entire execution file"};
const filesFor=c=>data.files[el("position").value+"/"+el("require").value][c.key];
const fileLabel=r=>r.status==="unknown"?"Unknown":r.eligible<2?"No alternative":r.status==="same"?"Keep first":
    r.files.finite==="different"?"Finite rows change":r.files.rows==="different"?"Other rows change":
    r.files.literal==="different"?"Receipt paths change":"Rows match";
function fileGroup(r){
 if(r.status==="unknown")return 6;
 if(r.eligible<2)return 5;
 if(r.status==="same")return 4;
 if(r.files.finite==="different")return 0;
 if(r.files.rows==="different")return 1;
 return r.files.literal==="different"?2:3;
}
function showFiles(d,c){
 const r=filesFor(c), unknown=omit||r.status==="unknown", changes=r.status==="changed";
 const box=add(d,"div",null,"notice"+(unknown||r.first?" alert":""));
 if(unknown){
    add(box,"strong","The choice needs more evidence");
    add(box,"p",omit?"Withholding "+short(omit)+" leaves the list incomplete. The cohort totals stay fixed.":"A candidate is missing or unavailable.");
 }else{
    add(box,"strong",changes?short(r.previous)+" → "+short(r.proposed):r.previous?"Keep "+short(r.previous):"No qualifying attempt");
    const first=r.first;
    if(first){
       add(box,"p",(r.files.counts==="matched"?"Counts match. ":"")+"First normalized difference at row "+first.row+" · "+first.fields.join(", "));
       add(box,"p",first.previous);
       if(first.previous!==first.proposed)add(box,"p","→ "+first.proposed);
    }else if(changes)add(box,"p",r.files.literal==="different"?"The normalized rows match. Receipt paths differ.":"The full ordered row arrays match.");
    else add(box,"p",r.eligible<2?"No eligible alternative.":"Every preferred alternative failed the file requirement.");
    if(r.counts){
       const describe=row=>Object.entries(row).map(([kind,n])=>n+" "+kind).join(" · ");
       add(d,"h3","What each reader can keep");
       add(d,"p",describe(r.counts[0])+(r.files.counts==="different"?" → "+describe(r.counts[1]):""),"muted");
       const grid=add(d,"div",null,"filegrid");
       for(const [key,name] of Object.entries(labels)){
          const value=r.files[key], cell=add(grid,"div",null,"filecell "+value);
          const empty=["open","finite"].includes(key)&&r.counts.every(row=>!row[key]);
          add(cell,"small",name);add(cell,"b",empty?"Both empty":({different:"Reopened",matched:"Match",same:"Same source",unknown:"Unknown"})[value]);
       }
       if(changes)add(d,"p","A reader relying on which attempt won needs fresh support.","muted");
    }
    for(const [id,reasons] of Object.entries(r.excluded))
       add(d,"p","Excluded "+short(id)+" · "+reasons.map(k=>labels[k]).join(", ")+" differ","cite alert");
 }
 add(d,"h3","Attempts in report order");
 add(d,"p","Priority follows list position. Finish and collection times do not break ties here.","muted");
}
function list(){
 const q=el("query").value.trim().toLowerCase(), box=el("cases");box.replaceChildren();
 const hits=cases.filter(c=>(c.name+" "+c.key+" "+c.order.join(" ")).toLowerCase().includes(q));
 if(comparing)hits.sort((a,b)=>fileGroup(filesFor(a))-fileGroup(filesFor(b)));
 if(waiting)hits.sort((a,b)=>group(waited(a))-group(waited(b)));
 el("count").textContent=hits.length+" of "+cases.length+" assessments";
 if(!hits.includes(current)){current=hits[0];omit=null}
 for(const c of hits)button(box,c.name,(comparing?fileLabel(filesFor(c)):waiting?waitLabel(waited(c)):state(c.trials[policy]))+(c.study?" · "+c.study:""),c===current,()=>{current=c;omit=null;list()});
 detail();
}
function detail(){
 const c=current, d=el("detail");d.replaceChildren();
 if(!c){add(d,"p","No matching assessments.");return}
 const r=(omit?c.jobs[omit].omit:c.trials)[policy], a=c.jobs[r.previous], b=c.jobs[r.proposed];
 add(d,"h2",c.name); add(d,"p",c.study||"Original review","muted");
 const w=waiting?waited(c):null;
 const gap=w&&(omit?"withheld attempt":w.gap);
 if(comparing)showFiles(d,c);
 else if(w){
   const warn=gap||w.previous!==w.proposed;
   const note=add(d,"div",null,"notice"+(warn?" alert":""));
   if(gap){
     add(note,"strong","Cannot reconstruct this choice");
     add(note,"p",(omit?"Withholding "+short(omit)+" in this assessment. The cohort totals above stay fixed.":gap));
   }else{
     const cut=el("clock").value==="finished"?"finish":"collection";
     const delta=w.extraMicros/1000000;
     add(note,"strong",w.previous===w.proposed?(w.previous?"Keep "+short(w.proposed):"No qualifying result"):
      w.previous?short(w.previous)+" → "+short(w.proposed):"No result → "+short(w.proposed));
     add(note,"p","At the first "+cut+" · "+w.pending.length+" pending · "+w.outside.length+(w.outside.length===1?" later start excluded":" later starts excluded"));
     if(delta)add(note,"p","The last pending result arrived "+delta+" s later on this clock.");
     if(w.previous&&w.previous!==w.proposed){
       add(note,"p",w.sameRows?"A reader that ignores receipt paths can keep its result. All other row data matches.":"The checked row data differs.");
       add(note,"p",w.sameExecution?"The execution files match.":"The full execution files differ. A file check needs fresh support.");
     }
   }
   add(d,"h3","Attempts in priority order");
   add(d,"p","Starts and arrivals are fixed. Eligibility comes from completed work. What the reviewer saw remains unknown.","muted");
 }else{
 const note=add(d,"div",null,"notice"+(r.status==="same"?"":" alert"));
 const blocked=r.status==="unknown", tied=blocked&&r.tied.length&&!omit&&!c.order.some(k=>data.withheld.includes(k));
 const difference=a?.seconds!=null&&b?.seconds!=null?Math.round((a.seconds-b.seconds)*1000000)/1000000:0;
 add(note,"strong",blocked?(tied?"No unique first result":"The selection needs more evidence"):
    r.status==="changed"?short(r.previous)+" → "+short(r.proposed)+(difference?" · "+
   Math.abs(difference)+" s "+(difference>0?"earlier":"later"):""):"Same selection · "+short(r.proposed));
 const time=s=>s==null?"unknown":s.toLocaleString("en-US",{maximumFractionDigits:6})+" s";
 add(note,"p",omit?"Withholding "+short(omit)+" in this assessment. The cohort totals above stay fixed.":
   tied?"Several attempts share the earliest "+(policy===1?"finish":"collection")+" time. Their order is unresolved.":
   blocked?"One or more candidate observations are unavailable.":
   "Published elapsed time · "+time(c.reported)+"   /   Selected finish · "+time(b?.seconds));
 add(d,"h3","Candidates in declared order");
 add(d,"p","Passing, fulfilled attempts with a finite or target result qualify for this timing comparison.","muted");
 }
 const display=w&&!gap?[...w.visible,...w.outside]:c.order;
 const chosen=comparing?(omit?null:filesFor(c).proposed):w?(gap?null:w.proposed):r.proposed;
 for(const id of display){
   const f=c.jobs[id], item=add(d,"div",null,"job"+(chosen===id?" winner":""));
   const title=add(item,"div"); add(title,"code",short(id));add(title,"small",omit===id||data.withheld.includes(id)?"withheld":f.basis);
   if(f.beforeSubmission)add(title,"small","Finished before this submission");
   if(w&&!gap)add(title,"small",w.outside.includes(id)?"Later start":w.pending.includes(id)?"Pending":"Arrived",
                    w.pending.includes(id)?"arrived":"");
   const stamps=[["finished","Finish"],["collected","Collected"]];
   if(w)stamps.unshift(["started","Start"]);
   for(const [field,label] of stamps){
     const cell=add(item,"div");add(cell,"small",label);
     const stamp=f[field];add(cell,"span",stamp?stamp.slice(11,19)+" UTC":"—");
     if(stamp)add(cell,"small",stamp.slice(0,10));
   }
   const toggle=add(item,"button",omit===id?"Restore":"Withhold");
   toggle.setAttribute("aria-label",toggle.textContent+" "+short(id));
   toggle.disabled=data.withheld.includes(id);
   toggle.onclick=()=>{omit=omit===id?null:id;detail()};
 }
 add(d,"h3",w||comparing?"Recorded refutations · checked separately":"Qualified refutations");
 if(!Object.keys(c.citations).length)add(d,"p","No qualified refutations in this assessment.","muted");
 for(const [key,refs] of Object.entries(c.citations)){
   const ok=r.linked.includes(key), line=add(d,"div",null,"cite"+(ok?"":" alert"));
   add(line,"b",key.split("#").pop()+" · "+(ok?"links intact":"evidence gap"));
   add(line,"p","Cited attempts · "+refs.map(short).join(" "));
 }
 const more=add(d,"details");add(more,"summary","Inspect the recorded references");
 add(more,"code",c.key);
 for(const files of Object.values(c.files))for(const [job,path,pin] of files)add(more,"code",path+" · "+pin);
 for(const id of c.order){
   const f=c.jobs[id];
   add(more,"code",id+" · "+(f.pin||"receipt unavailable")+(f.finished?" · "+(f.started||"unknown")+" / "+f.finished+" / "+f.collected:""));
   if(f.rowsSha256)add(more,"code","Rows "+f.rowsSha256+" · Execution "+f.executionSha256);
 }
}
function update(){
 document.body.classList.toggle("waiting",waiting);
 el("files").setAttribute("aria-pressed",String(comparing));
 el("fileOptions").hidden=!comparing;
 el("headline").textContent=comparing?"Which later results can we use?":waiting?"Would waiting change the result?":"Which attempt came first?";
 el("delay").setAttribute("aria-pressed",String(waiting));
 el("full").setAttribute("aria-pressed",String(!waiting&&!comparing));
 el("options").hidden=!waiting;
 el("summary").hidden=!waiting&&!comparing;
 const nav=el("policies");nav.hidden=waiting||comparing;nav.replaceChildren();
 if(comparing){
   const rows=cases.map(filesFor),switched=rows.filter(r=>r.status==="changed");
   const alone=rows.filter(r=>fileGroup(r)===5).length, lost=rows.filter(r=>fileGroup(r)===6).length;
   const changed=key=>switched.filter(r=>r.files[key]==="different").length;
   el("summary").textContent=switched.length+" switches in "+(rows.length-alone-lost)+" comparable assessments · "+
     changed("rows")+" change normalized rows · "+changed("finite")+" change finite rows · "+alone+" without an alternative · "+lost+" unknown";
   list();return;
 }
 if(waiting){
   const values=Object.values(view()),count=i=>values.filter(w=>group(w)===i).length;
   el("summary").textContent=(count(0)+count(1)+count(2))+" of "+values.length+" had pending work · "+
    count(1)+" gained a result · "+count(0)+" switched · "+count(4)+" unknown";
   list();return;
 }
 policies.forEach((name,i)=>{
   const count=key=>cases.filter(c=>c.trials[i].status===key).length;
   button(nav,name,count("changed")+" changed · "+count("same")+" same · "+count("unknown")+" unknown",i===policy,
     ()=>{policy=i;update()});
 });
 list();
}
function switchMode(value){comparing=value==="files";waiting=value===true;current=null;omit=null;el("cases").scrollTop=0;update()}
el("files").onclick=()=>switchMode("files");
el("position").onchange=el("require").onchange=()=>{omit=null;update()};
el("delay").onclick=()=>switchMode(true);el("full").onclick=()=>switchMode(false);
el("clock").onchange=el("priority").onchange=()=>switchMode(true);
el("query").oninput=list;update();
"""
