"""Offline display of selection results. All branches are evaluated before export."""
from dataclasses import asdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "llm-dlc/tools"))
from loop_review import document


def render(h, source, finish, collected, pins):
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
    data = dict(cases=cases, withheld=finish.withheld, outside=source["outside"], other=source["otherSchemas"], pins=pins,
                intact=sum(finish.impact.status(k) == "supported" for k in links), citations=len(links))
    return document.render("Which attempt came first?", BODY, data, STYLE, SCRIPT).encode()


BODY = """
<header><div><b>↳ &nbsp; In the Loop</b> <span>Decision review</span><small>Offline · Read only</small></div></header>
<main>
<p class="eyebrow">Review timing &nbsp; / &nbsp; Recorded attempts</p>
<h1>Which attempt came first?</h1>
<p id="lead"></p>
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
let policy=1, current=cases[0], omit=null;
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
function list(){
 const q=el("query").value.trim().toLowerCase(), box=el("cases");box.replaceChildren();
 const hits=cases.filter(c=>(c.name+" "+c.key+" "+c.order.join(" ")).toLowerCase().includes(q));
 el("count").textContent=hits.length+" of "+cases.length+" assessments";
 if(!hits.includes(current)){current=hits[0];omit=null}
 for(const c of hits)button(box,c.name,state(c.trials[policy])+(c.study?" · "+c.study:""),c===current,()=>{current=c;omit=null;list()});
 detail();
}
function detail(){
 const c=current, d=el("detail");d.replaceChildren();
 if(!c){add(d,"p","No matching assessments.");return}
 const r=(omit?c.jobs[omit].omit:c.trials)[policy], a=c.jobs[r.previous], b=c.jobs[r.proposed];
 add(d,"h2",c.name); add(d,"p",c.study||"Original review","muted");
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
 for(const id of c.order){
   const f=c.jobs[id], item=add(d,"div",null,"job"+(r.proposed===id?" winner":""));
   const title=add(item,"div"); add(title,"code",short(id));add(title,"small",omit===id||data.withheld.includes(id)?"withheld":f.basis);
   if(f.beforeSubmission)add(title,"small","Finished before this submission");
   for(const [field,label] of [["finished","Finish"],["collected","Collected"]]){
     const cell=add(item,"div");add(cell,"small",label);
     const stamp=f[field];add(cell,"span",stamp?stamp.slice(11,19)+" UTC":"—");
     if(stamp)add(cell,"small",stamp.slice(0,10));
   }
   const toggle=add(item,"button",omit===id?"Restore":"Withhold");
   toggle.setAttribute("aria-label",toggle.textContent+" "+short(id));
   toggle.disabled=data.withheld.includes(id);
   toggle.onclick=()=>{omit=omit===id?null:id;detail()};
 }
 add(d,"h3","Qualified refutations");
 if(!Object.keys(c.citations).length)add(d,"p","No qualified refutations in this assessment.","muted");
 for(const [key,refs] of Object.entries(c.citations)){
   const ok=r.linked.includes(key), line=add(d,"div",null,"cite"+(ok?"":" alert"));
   add(line,"b",key.split("#").pop()+" · "+(ok?"links intact":"evidence gap"));
   add(line,"p","Cited attempts · "+refs.map(short).join(" "));
 }
 const more=add(d,"details");add(more,"summary","Inspect the recorded references");
 add(more,"code",c.key);
 for(const files of Object.values(c.files))for(const [job,path,pin] of files)add(more,"code",path+" · "+pin);
 for(const id of c.order){const f=c.jobs[id];add(more,"code",id+" · "+(f.pin||"receipt unavailable")+(f.finished?" · "+f.finished+" / "+f.collected:""))}
}
function update(){
 const nav=el("policies");nav.replaceChildren();
 policies.forEach((name,i)=>{
   const count=key=>cases.filter(c=>c.trials[i].status===key).length;
   button(nav,name,count("changed")+" changed · "+count("same")+" same · "+count("unknown")+" unknown",i===policy,
     ()=>{policy=i;update()});
 });
 list();
}
el("query").oninput=list;update();
"""
