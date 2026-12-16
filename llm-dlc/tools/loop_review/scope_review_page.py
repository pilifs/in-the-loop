"""Inspect the checked edits against one fixed target and one private dependency graph."""
from . import encode, paths_page


def _control(item):
    # Preserve typed arguments and floating-point neighbors through the browser.
    inputs = ", ".join(encode(v).decode() for v in item["input"])
    expected, actual = (encode(item[k]).decode() for k in ("reviewed", "implemented"))
    return f"{item['purpose']} · {item['rule']}({inputs}) · Expected {expected} · Received {actual}"


def render(summary, views, evidence, *, branch=None):
    selected = summary["selected"]
    results = {}
    for number, view in views.items():
        paths = view["paths"]
        # The declaration and dependencies are shared. Each attempt has its own
        # implementation, answers and forward replay, including its blocked set.
        result = {k: paths[k] for k in ("choices", "impact", "code", "sourceReportSha256")}
        result["crossings"] = {"job/" + row["id"]: steps for row in view["rows"]
                               if (steps := [s for s in row["steps"] if s["crossed"]])}
        if controls := paths["impact"]["controls"]:
            result["firstControl"] = _control(controls[0])
        results[number] = result
    pin = summary["attempts"][selected - 1]["pathsSha256"]
    exchange = dict(summary=summary, results=results, evidence=evidence)
    if branch is not None:
        exchange["branch"] = branch
    return paths_page.render(views[selected]["paths"], pin, exchange=exchange)


PANEL = """
<section id="witness" aria-label="Witnessed source review">
  <div class="line" id="verdict"></div>
  <div id="attempts" role="group" aria-label="View an attempt"></div>
  <div id="current" role="status"></div>
  <details id="source"><summary></summary><div class="patch" tabindex="0"></div></details>
  <details><summary>Witness, sources and signed rounds</summary>
    <p>The local witness signed the registration and reported its process exchanges.
    The historical import is unsigned. Other registrations may exist.
    Independent execution and deployment remain unverified.</p>
    <div id="receipts"></div>
  </details>
</section>
"""

STYLE = """
#attempts {display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
#attempts button {flex:1 1 180px;text-align:left;color:var(--tone);border-left:4px solid}
#attempts button[aria-pressed=true] {color:white}
#attempts small {display:block;color:inherit;font-weight:500}
#current code {display:block}
#current button {margin-top:6px}
#witness .patch {max-height:14rem}
#witness details {margin-top:8px;padding-top:6px}
@media(max-width:780px){#witness {padding:9px}#attempts button {flex-basis:130px}}
"""


def script(*, minimum, branch=None):
    # The original page is itself a pinned input to a signed review.
    extra = (_JVM if "comparison" in branch else _BRANCH) if branch else ""
    return _HEADER + (_MINIMUM if minimum else _QUESTIONS) + _DETAILS + extra + _END


_HEADER = r"""
const {summary:journal,results,evidence:origin}=report.exchange;
const {attempts,complete,ok,pinned,filePinned}=journal;
el("witness").className=ok?"preserved":"alert";
add(el("verdict"),"strong","Local witness · "+(pinned?"Key matched":"Signature valid · key unpinned"));
add(el("verdict"),"span",complete?"All attempts accounted for":"Incomplete journal · Results remain open");
const checked=journal.scope==="all"?"All attempts":"Attempt "+journal.scope;
add(el("verdict"),"small",checked+" · CLI check "+(ok?"passed":"did not pass"));
const receipt=el("receipts");
if(filePinned)add(receipt,"p","The review file matched the supplied digest.");
if(journal.reproduced)add(receipt,"p","Local runner functions reproduced the answers for attempt "+journal.selected+".");
pin(receipt,"Local witness key SHA-256",journal.fingerprint);
pin(receipt,"Signed review SHA-256",journal.transcriptSha256);
pin(receipt,"Original private page SHA-256",origin.pageSha256);
pin(receipt,"Proposed scope SHA-256",origin.scopeSha256);
for(const a of attempts){
  const b=add(el("attempts"),"button","Attempt "+a.number);
  b.disabled=a.status!=="returned";
  b.onclick=()=>{location.hash="attempt-"+a.number;};
  if(b.disabled){
    b.className="unknown";
    add(b,"small",a.status+" · Rounds started "+a.rounds.length);
  }else{
    const off=a.missedQuestions+a.outsideQuestions;
"""

_QUESTIONS = r"""    const issues=off||a.drift||a.unexpected||a.controls||a.violations;
    b.className=issues?"unexpected":"preserved";
    add(b,"small",num(a.open)+" requests changed · "+(off?num(off)+" off target":"Exact target"));
    add(b,"small",issues?"Failed controls "+num(a.controls)+" · Mismatches "+num(a.drift)+" · Unexpected "+
      num(a.unexpected)+" · Violations "+num(a.violations):"Worker decisions and controls match");
"""

_MINIMUM = r"""    const issues=off||a.drift||a.unexpected||a.controls||a.violations||a.protectedPassesLost||a.missedWindows;
    b.className=issues?"unexpected":"preserved";
    add(b,"small",counted(a.open,"request")+" changed · "+(issues?"Needs review":"Matches the proposal"));
    if(off)add(b,"small",counted(off,"question")+" off target");
    if(a.protectedPassesLost)add(b,"small",counted(a.protectedPassesLost,"pass","passes")+" exposed");
    if(a.missedWindows)add(b,"small",counted(a.missedWindows,"missed stall window"));
    if(a.drift||a.unexpected||a.controls||a.violations)add(b,"small","Mismatches "+num(a.drift)+
      " · Failed controls "+num(a.controls)+" · Unexpected "+num(a.unexpected)+" · Violations "+num(a.violations));
"""

_DETAILS = r"""  }
  const entry=add(receipt,"details");
  add(entry,"summary","Attempt "+a.number+" · "+a.status);
  pin(entry,"Program SHA-256",a.programSha256);
  pin(entry,"runner_time.py",a.code.choices);
  pin(entry,"timeout_policy.py",a.code.rules);
  pin(entry,"Report SHA-256",a.reportSha256);
  pin(entry,"Dependency report SHA-256",a.pathsSha256);
  for(const r of a.rounds){
    add(entry,"b",r.kind+" · "+num(r.inputs)+" inputs · "+r.status);
    pin(entry,"Questions SHA-256",r.questionsSha256);
    pin(entry,"Answers SHA-256",r.answersSha256);
    if(r.elapsedNs!=null)add(entry,"p",num(r.elapsedNs/1e6)+" ms · Exit "+(r.exit??"unknown"));
  }
}
function showCrossing(id){
  const steps=report.crossings?.[id];
  if(!steps)return;
  const note=add(box,"div",null,"notice unexpected");
  add(note,"strong","Originally "+nodes[id].status+" · Over the proposed threshold");
  for(const s of steps)add(note,"div","Step "+s.index+" took "+seconds(s.wall)+
    " · Threshold "+seconds(s.before)+" → "+seconds(s.after));
  add(note,"small","A stall stop also depends on progress. The new outcome is unknown.");
}
function displayAttempt(){
  const a=attempts.find(t=>results[t.number]&&location.hash==="#attempt-"+t.number)??attempts[journal.selected-1];
  const result=results[a.number];
  for(const [i,b] of [...el("attempts").children].entries())b.setAttribute("aria-pressed",i+1===a.number);
  const status=el("current");
  status.replaceChildren();
  add(status,"b","Viewing attempt "+a.number+" · "+num(a.intendedQuestions)+" intended · "+
    num(a.outsideQuestions)+" outside scope · "+num(a.missedQuestions)+" missed · "+num(a.unknownQuestions)+" unknown");
  if(result.firstControl){
    const fail=add(status,"div","First failed control","notice unexpected");
    add(fail,"code",result.firstControl);
  }
  report.crossings=result.crossings;
  const over=Object.keys(result.crossings),passes=over.filter(k=>nodes[k].status==="passed");
  if(over.length){
    const note=add(status,"div",null,"notice unexpected");
    add(note,"strong","Recorded steps cross the new threshold in "+num(over.length)+
      (over.length===1?" job":" jobs")+".");
    const actions=add(note,"div",null,"actions");
    if(passes.length)add(actions,"button","Historical passes · "+num(passes.length)+" →").onclick=()=>
      browse("Crossings on historical passes",passes);
    add(actions,"button","All crossings →").onclick=()=>browse("All crossings",over);
  }
  const drift=result.impact.firstDrift;
  if(drift)add(status,"button","First mismatch · "+drift+" →").onclick=()=>jump("job/"+drift);
  const source=el("source"),patch=source.querySelector(".patch");
  source.querySelector("summary").textContent="Attempt "+a.number+" · "+(a.diff?"Source changes from version 1":"Source unchanged");
  patch.replaceChildren();
  patch.hidden=!a.diff;
  for(const line of a.diff.split("\n")){
    const kind=/^(--- |\+\+\+ )/.test(line)?"file":line.startsWith("@@")?"range":
      line.startsWith("+")?"added":line.startsWith("-")?"removed":"";
    add(patch,"code",line,kind);
  }
  // Preserve the graph and original CLI verdict. Replace all candidate evidence together.
  Object.assign(choices,result.choices);
  report.impact=result.impact;report.code=result.code;
  report.sourceReportSha256=result.sourceReportSha256;report.reportSha256=a.pathsSha256;
  subset=null;trail.length=0;pick=null;search.value="";filter="total";mode="question";
  choose(report.selected);
  el("scope").prepend("Proposed · ");
  el("command").textContent=el("replay").textContent="python3 -I reader.pyz review signed.loop --expect "+
    journal.transcriptSha256+" --attempt "+a.number;
  el("pins").replaceChildren();
  for(const [name,value] of Object.entries({"Git revision":report.revision,"Time history SHA-256":report.historySha256,
    "Inputs SHA-256":report.evidenceSha256,"Dependency report SHA-256":a.pathsSha256,
    "Source comparison SHA-256":result.sourceReportSha256,"Report SHA-256":a.reportSha256}))pin(el("pins"),name,value);
"""


_BRANCH = r"""  const {packet,sha256}=report.exchange.branch;
  if(packet.number===a.number){
    el("command").textContent+=" --branch branch.loop "+sha256;
    el("replay").textContent=el("command").textContent;
"""

_BRANCH_RESULT = r"""    const {fact,original,input,before,after}=packet,key="job/"+original;
    const complete=after.length===before.length&&after.length===fact.steps.length&&after.length>0;
    const outcome=complete?fact.status:"incomplete";
    const panel=add(status,"div",null,"notice "+(outcome==="passed"?"preserved":"unexpected"));
    panel.id="fresh";
    add(panel,"strong","Fresh test · Worker reported "+outcome+" · "+seconds(fact.wall));
    add(panel,"p","Explicit threshold "+seconds(nodes[key].before)+" → "+seconds(fact.timeout)+
      " for this job only. Deployment remains unverified. The original verdicts stay on their own branch.");
    const actions=add(panel,"div",null,"actions");
    add(actions,"button","Original job →").onclick=()=>jump(key);
    if(report.pick){
      const qs=report.observation.questions;
      add(actions,"button","Questions using this job · "+num(qs.length)).onclick=()=>{
        trail.length=0;subset={label:"Test inputs",keys:qs.map(i=>ids.question[i])};jump(subset.keys[0],false);
      };
    }else{
      const affected=scope.users[key];
      linked(actions,"Questions using this job · "+num(affected.length),affected);
    }
    if(nodes["job/"+input.resolver])add(actions,"button","Prepared inputs →").onclick=()=>jump("job/"+input.resolver);
    const detail=add(panel,"details");
    add(detail,"summary","Worker evidence and log digests");
    add(detail,"p","The local witness covers only the parent comparison. The imported worker logs lack independent authentication.");
    pin(detail,"Fresh job · Attempt "+fact.attempt,fact.id);
    pin(detail,"Branch SHA-256",sha256);
    pin(detail,"Collector commit",packet.revision);
    pin(detail,"Worker source",fact.sourceCommit);
    pin(detail,"Readiness operation",input.key);
    pin(detail,"Prepared bundle SHA-256",input.bundleSha256);
    for(const [i,old] of before.entries()){
      const fresh=after[i],step=fact.steps[i];
      add(panel,"p",old.name+" · "+num(old.executed)+" executed originally · "+(fresh&&step?
        num(fresh.executed)+" on this branch · "+fresh.status+" · "+seconds(step.wall):"missing result"));
      for(const [label,row] of [["Original",old],["Fresh",fresh]]){
        if(!row)continue;
        const d=add(detail,"details");
        add(d,"summary",label+" · "+row.name+" · "+row.status+" · Exit "+row.exit);
        add(d,"p",num(row.reports)+" reports · "+num(row.executed)+" executed · "+num(row.minimum)+" required · "+
          num(row.failed)+" failed · "+num(row.errors)+" errors · "+num(row.skipped)+" skipped");
        add(d,"p","Network "+row.network+" · Repository door "+row.door+" · "+
          (row.overran?"Exceeded threshold":"Within threshold")+(row.stoppedFor?" · "+row.stoppedFor:""));
        pin(d,"Test revision",row.revision);
        pin(d,"Step log",row.logPath);
        pin(d,"Log SHA-256",row.logSha256);
      }
    }
"""

_BRANCH += _BRANCH_RESULT + """  }
"""


_JVM = r"""  const {packet,sha256,comparison}=report.exchange.branch;
  if(packet.number===a.number){
    el("command").textContent+=" --branch branch.loop "+sha256;
    el("replay").textContent=el("command").textContent;
    el("verdict").lastChild.textContent=checked+" · Source check "+(ok?"passed":"did not pass")+
      " · JVM comparison "+(comparison.matched?"matched":"needs review")+
      " · Finite replay "+comparison.replay.status;
"""

_JVM_RESULT = r"""    const {fact,original,input}=packet,{before,after}=comparison,key="job/"+original;
    el("command").textContent+=" --expect-replay "+comparison.replaySha256;
    if(packet.number)el("replay").textContent=el("command").textContent;
    const {rows,context,replay}=comparison,comparable=!context.length;
    const differences=rows.filter(r=>!r.same);
    const decisions=new Map(replay.questions.map(q=>[q.id,q]));
    const preserved=replay.status==="checked"&&replay.questions.every(q=>q.verdict===q.before);
    const panel=add(status,"div",null,"notice "+
      (preserved&&comparable&&!differences.length&&fact.status==="passed"?"preserved":"unexpected"));
    panel.id="fresh";
    add(panel,"strong","Fresh JVM comparison · Worker reported "+fact.status+" · "+seconds(fact.wall)+" overall");
    const step=fact.steps[0];
    add(panel,"p","Explicit threshold "+seconds(nodes[key].before)+" → "+seconds(fact.timeout)+
      " for this job only. The comparison took "+seconds(step.wall)+
      (step.wall<step.timeout?" and finished before the new threshold.":" on the worker clock.")+
      " The original verdicts stay on the original branch.");
    if(comparable){
      add(panel,"b",num(rows.length-differences.length)+" of "+num(rows.length)+
        " observations matched the original run · "+num(differences.length)+" changed");
    }else{
      add(panel,"b","Cannot compare outcomes across different execution contexts.");
      add(panel,"p","Changed inputs · "+context.join(", "));
    }
    const actions=add(panel,"div",null,"actions");
    add(actions,"button","Original job →").onclick=()=>jump(key);
    if(nodes["job/"+input.resolver])add(actions,"button","Prepared inputs →").onclick=()=>jump("job/"+input.resolver);
    const total=choices[report.selected].summary.questions.blocked;
    if(replay.status==="checked"){
      add(panel,"h2","Finite branch review · Blocked questions answered · "+num(replay.linked.length)+" of "+num(total));
    }else{
      add(panel,"h2","Finite branch review withheld");
      add(panel,"p",replay.reason);
    }
    add(panel,"p","The original graph still shows "+num(total)+" blocked and "+num(replay.unknown)+" unknown. "+
      "Blocked questions without a branch answer · "+num(replay.remainingBlocked)+
      " · Other changed jobs untested here · "+num(replay.otherChangedJobs));
    if(replay.omissions.length){
      const checks=add(panel,"details");
      add(checks,"summary","What if one reading were missing?");
      add(checks,"p","Each simulation removes one fresh reading and lists the questions that would reopen.");
      const effects=add(checks,"dl");
      for(const test of replay.omissions){
        add(effects,"dt",test.id+" · "+test.side);
        add(effects,"dd",test.opened.join(", ")||"None");
      }
    }
    const groups=new Map();
    for(const row of rows){
      if(!groups.has(row.id))groups.set(row.id,[]);
      groups.get(row.id).push(row);
    }
    const results=add(panel,"details");
    add(results,"summary",project(questions[rows[0].index])+" · Observations on parent and fix");
    results.open=groups.size<=4||!comparable||!!differences.length;
    for(const [id,pair] of groups){
      const i=pair[0].index,q=decisions.get(id);
      const head=add(results,"div",null,"line");
      if(i===null)add(head,"strong",id+" · additional "+pair[0].evidenceClass);
      else add(head,"button",id+" →").onclick=()=>jump(ids.question[i]);
      add(head,"small",pair[0].role);
      if(q){
        add(head,"span","Original "+q.before+" → Branch "+q.verdict,
          "tag "+(q.verdict===q.before?"preserved":"unexpected"));
        add(results,"p",q.domain+(q.id===q.control?"":" · Depends on “"+q.control+"”"));
        if(q.reason)add(results,"p",q.reason,"notice unexpected");
      }
      const values=add(results,"dl");
      for(const r of pair){
        const side=add(values,"dt",r.side==="parent"?"Parent":"Fix"),cell=add(values,"dd");
        if(q){
          const {grade,expectedText}=q.sides[r.side];
          add(side,"div",grade==="matched"?"Matched prediction":"Unexpected difference",
            "tag "+(grade==="matched"?"preserved":"unexpected"));
          if(expectedText!==r.afterText){
            add(cell,"small","Registered prediction");
            add(cell,"code",expectedText);
          }
        }
        if(comparable&&r.same){
          add(cell,"small","Both runs");
          add(cell,"code",r.afterText);
        }else{
          if(comparable)add(side,"div","Changed","tag unexpected");
          add(cell,"small","Original");
          add(cell,"code",r.beforeText);
          add(cell,"small","Fresh");
          add(cell,"code",r.afterText);
        }
      }
    }
    add(panel,"p","The witness signed the parent comparison. The separate worker report is unsigned. "+
      "Replay covers only these calls. It neither resumes the agent nor changes the published review.");
    const detail=add(panel,"details");
    add(detail,"summary","Caller classes, runtime and worker receipts");
    const copy=add(detail,"button","Copy finite replay SHA-256");
    const replayPin=add(detail,"code",comparison.replaySha256,"source");
    copy.onclick=async()=>{
      try{
        await navigator.clipboard.writeText(comparison.replaySha256);
        copy.textContent="Finite replay SHA-256 copied";
      }catch{
        window.getSelection().selectAllChildren(replayPin);
        copy.textContent="Finite replay SHA-256 selected · Copy manually";
      }
    };
    pin(detail,"Decision rule SHA-256",replay.ruleSha256);
    pin(detail,"Proposed request",replay.candidateRequest);
    pin(detail,"Separate worker request",replay.freshRequest);
    pin(detail,"Worker measurement packet SHA-256",sha256);
    pin(detail,"Fresh job · Attempt "+fact.attempt,fact.id);
    pin(detail,"Collector commit",packet.revision);
    pin(detail,"Fresh collector receipt SHA-256",packet.receiptSha256);
    pin(detail,"Original review SHA-256",questions[rows[0].index].reviewSha256);
    pin(detail,"Original receipt SHA-256",nodes[key].receiptSha256);
    pin(detail,"Worker source",fact.sourceCommit);
    pin(detail,"Readiness operation",input.key);
    pin(detail,"Prepared bundle SHA-256",input.bundleSha256);
    for(const [label,run] of [["Original",before],["Fresh",after]]){
      const d=add(detail,"details");
      add(d,"summary",label+" · JDK "+run.jdk+" · "+num(run.classpath.parent)+
        " classpath entries on parent · "+num(run.classpath.fix)+" on fix");
      for(const [name,pinValue] of Object.entries(run.callerClasses))pin(d,name+" SHA-256",pinValue);
      pin(d,"JDK tree SHA-256",run.jdkTreeSha256);
      pin(d,"Launcher SHA-256",run.launcherSha256);
      pin(d,"Runtime SHA-256",run.runtimeSha256);
      pin(d,"Execution SHA-256",run.executionSha256);
      pin(d,"Observations SHA-256",run.observationsSha256);
      pin(d,"Step log SHA-256",run.logSha256);
    }
"""

_JVM += _JVM_RESULT + """  }
"""


_END = r"""}
window.addEventListener("hashchange",displayAttempt);
displayAttempt();
"""


PICK_STYLE = """
#fresh code {display:block;overflow-wrap:anywhere}
#fresh dd code {margin:3px 0 7px}
#fresh dt {font-weight:600}
#fresh .actions {margin-top:8px}
@media(max-width:600px) {
  #fresh dl {display:block}
  #fresh dd {margin:0 0 10px}
}
"""


def picked(observation):
    return r'''{
    const {packet,sha256,comparison}=report.observation;
    const status=el("picked");
    el("command").textContent+=" --branch branch.loop "+sha256;
    add(status,"p","This worker tested one request from the selection."+
      (selection.jobs.length>1?" Other changes remain open.":""));
''' + (_JVM_RESULT if observation["comparison"] else _BRANCH_RESULT) + "}\n"
