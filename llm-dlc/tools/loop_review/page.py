"""An offline view with downloadable proposals. The browser never evaluates a policy."""
from base64 import b64encode
from hashlib import sha256
import json

from . import edits, encode
from .engine import DEFAULT, PURPOSES


def _repair(receipts):
    """Keep the exact JSON spelling of numeric answers after the browser parses the report."""
    def display(check):
        values = {k: encode(check[k]).decode() for k in ("observed", "expected", "actual", "reviewAnswer") if k in check}
        return dict(check, literals=values)

    return dict(receipts, rows=[dict(row, checks=[display(c) for c in row["checks"]]) for row in receipts["rows"]])


def _changes(report, other):
    """Store shared job evidence once. The browser only selects precomputed answers."""
    changed = {}
    for before, after in zip(report["rows"], other["rows"], strict=True):
        fields = {k: v for k, v in after.items() if v is not before.get(k) and encode(v) != encode(before[k])}
        if fields:
            changed[before["id"]] = fields
    result = dict(impact=other["impact"], summary=other["summary"], inbox=other.get("inbox"), changes=changed)
    if "combination" in other:
        result.update(policy=other["policy"], combination=other["combination"])
    if "repair" in other:
        result["repair"] = _repair(other["repair"])
    return result


def render(report: dict, evidence=None, comparison=None, *, branch=None, checked=False, implementation=None,
           journal=None, witness=None, proposal=None, views=None, followup=None, progress=None) -> str:
    """Allow only the fixed program and stylesheet. Report values enter the DOM as text."""
    def integrity(text):
        return "'sha256-" + b64encode(sha256(text.encode()).digest()).decode() + "'"

    fixed = implementation or journal or witness or proposal or report.get("impact") or progress is not None
    view = dict(report, baseline=DEFAULT, disclosure=evidence, alternate={} if fixed else edits.alternatives(report),
                parent=edits.identity(report), allPurposes=PURPOSES, comparison=comparison,
                branch=branch, sourceChecked=checked, implementation=implementation, journal=journal, witness=witness,
                proposal=proposal)
    if views:
        view["attempts"] = {n: _changes(report, other) for n, other in views.items() if other is not report}
    if "repair" in report:
        view["repair"] = _repair(report["repair"])
    style, script = STYLE, SCRIPT
    if progress is not None:
        view["progress"] = progress
        style += PROGRESS_STYLE
        script += _progress_script(any("samples" in s for r in progress["rows"] for s in r["steps"]))
    if "claims" in report:
        script += CLAIMS
    script += JOB
    if "claims" in report:
        script += "  showQuestions(panel, row);\n"
    if progress is not None:
        script += "  showProgress(panel, row);\n"
    script += CONTROLS
    if followup is not None:
        if not view.get("repair") or not proposal or proposal["selected"] != followup["attempt"]:
            raise ValueError("the subsequent collection needs its selected repair attempt")
        view["followup"] = followup
        script += FOLLOWUP
    if not fixed and report["policy"]["keepJobs"]:
        view["purposeOffer"] = edits.offer(report, view["alternate"], view["parent"])
    payload = json.dumps(view, sort_keys=True, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    title = "Runner source review" if report.get("impact") else "Runner policy review"
    if "combination" in report:
        title = "Budget and warning review"
    if "repair" in report:
        title = "Runner repair review"
    if followup and "previous" in followup:
        title = "Eight passing jobs, two wrong limits"
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"style-src {integrity(style)}; script-src {integrity(script)}")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · In the Loop</title>
<style>{style}</style></head><body>
<header><div class="wrap bar">
  <svg width="32" height="32" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true">
    <path d="M8 9V6a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3v12M24 23v3a3 3 0 0 1-3 3H11a3 3 0 0 1-3-3V14"/>
    <circle cx="8" cy="11" r="3"/><circle cx="24" cy="21" r="3"/>
  </svg>
  <strong>In the Loop</strong><span>Offline review</span><code id="revision"></code>
</div></header>
<noscript>This local file needs JavaScript to display the report.</noscript>
<main class="wrap">
  <div class="headline"><h1>{title}</h1><span id="coverage"></span></div>
  <div id="rules"></div><p id="intent"></p>
  <div id="trust" hidden></div>
  <div id="delta" class="notice" role="status" hidden></div>
  <section id="combination" aria-label="Combined effects" hidden></section>
  <section id="repair" aria-label="Later worker receipts" hidden></section>
  <section id="witness" aria-label="Witnessed exchanges" hidden></section>
  <section id="journal" aria-label="Shadow inbox recovery" hidden></section>
  <section id="implementation" aria-label="Implementation check" hidden></section>
  <section id="conflicts" class="notice" hidden></section>
  <section id="edit" aria-label="Draft exceptions" hidden>
    <div class="line">
      <strong id="draft">Fork this review</strong>
      <div class="actions">
        <button id="narrow">Limit changes to declared purposes</button>
        <button id="reset" disabled>Reset</button><button id="save" disabled>Save proposal ↓</button>
      </div>
    </div>
    <div id="exceptions" class="actions"></div>
    <p id="impact" role="status"></p>
  </section>
  <section aria-label="Filter jobs" id="filters">
    <div id="totals"></div>
    <div class="toolbar"><div id="flags"></div>
      <div><button id="change">First change →</button><button id="cross">First crossing →</button></div>
    </div>
  </section>
  <div class="review">
    <section id="catalog" aria-label="Jobs">
      <input id="search" aria-label="Find a job, purpose, run or brief" placeholder="Find a job, run or brief" type="search" autocomplete="off" spellcheck="false">
      <div class="line pager"><button id="prev" aria-label="Previous page">←</button>
        <span role="status" id="count"></span><button id="next" aria-label="Next page">→</button>
      </div>
      <div id="list" role="group" aria-label="Matching jobs"></div>
    </section>
    <article id="job" aria-label="Selected job" tabindex="-1"></article>
  </div>
  <details><summary>Coverage, evidence gaps and revision</summary><div id="identity"></div></details>
</main>
<script id="report" type="application/json">{payload}</script>
<script>{script}</script></body></html>
"""


STYLE = """
* {box-sizing:border-box}
body {margin:0;background:#f5f7f6;color:#152f32;font:15px/1.45 system-ui,sans-serif;--edge:#d6e0df;--teal:#006d65;--muted:#51686b}
code,h2 {font:13px/1.5 ui-monospace,monospace;overflow-wrap:anywhere}
button,input {color:inherit;font:inherit;border:1px solid var(--edge);border-radius:7px;background:white;padding:8px 12px}
button {cursor:pointer;font-weight:600;font-size:13px}
button:hover:enabled {background:#edf6f4}
button:disabled {cursor:default;color:#788989;background:transparent}
:focus-visible {outline:3px solid #1480cf;outline-offset:2px}
.wrap {width:min(1190px,94%);margin:auto}
header {background:#0f3236;color:white}
.bar,.line,.headline,.toolbar,.toolbar div,#rules {display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.bar {min-height:56px;font-size:14px;color:#c4dedc}
.bar strong {color:white;font-size:17px;margin-right:8px}
.bar svg {color:#65d8b2}
.bar code {margin-left:auto}
.line,.headline,.toolbar {justify-content:space-between}
.headline {margin:24px 0 10px}
h1 {margin:0;font-size:clamp(24px,3vw,34px);letter-spacing:-.04em}
#rules {gap:4px 20px;font-size:14px}
#rules b {color:var(--teal)}
#intent span {display:block}
#coverage,p,dt,.pager,small {color:var(--muted)}
p {margin:6px 0 14px;font-size:14px;overflow-wrap:anywhere}
#trust {margin-bottom:14px;font-size:13px;color:var(--muted);overflow-wrap:anywhere}
#trust button {font-size:13px;padding:4px 8px;margin-right:8px}
#witness,#journal,#combination,#repair,#implementation {background:white;border:1px solid var(--edge);border-left:4px solid var(--tone);border-radius:10px;padding:12px 16px;margin:12px 0}
#witness strong,#journal strong,#combination strong,#repair strong,#implementation strong {color:var(--tone)}
#witness p,#journal p,#combination p,#repair p,#implementation p {margin:4px 0;overflow-wrap:anywhere}
#repair select {max-width:100%;color:inherit;background:white;font:13px system-ui,sans-serif;padding:6px;border:1px solid var(--edge);border-radius:6px}
#repair .decision {background:var(--tint);border-radius:7px;padding:10px 14px;margin:8px 0}
#repair .answers {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px;margin-top:6px}
#repair .answers b {display:block;font-size:clamp(16px,2vw,22px);font-weight:600;overflow-wrap:anywhere}
#repair .answers div:last-child b {color:var(--tone)}
#repair details {padding-top:8px;margin-top:10px}
#combination {background:var(--tint)}
#combination button {color:var(--tone)}
#combination details {margin-top:10px;padding-top:8px}
#witness .line {margin:5px 0;justify-content:flex-start;font-size:14px}
#witness button {padding:5px 8px}
#witness button[aria-pressed=true] {background:#0f4847;color:white}
#witness .attempt {gap:5px 12px;align-items:baseline;border-top:1px solid var(--edge);padding-top:6px}
#witness .attempt code {font-size:12px;color:var(--muted)}
#witness details,#implementation details {margin-top:10px;padding-top:8px}
#implementation .notice {margin:8px 0}
.patch {overflow:auto;max-height:19rem;border:1px solid var(--edge);border-radius:6px;margin:8px 0}
.patch code {display:block;white-space:pre-wrap;tab-size:4;padding:1px 10px;min-height:1.5em}
.patch .added {background:#def5e6;color:#0a5233}
.patch .removed {background:#ffe9e2;color:#863120}
.patch .file {background:#eaf0f2;color:#254b55;font-weight:600}
.patch .range {background:#edf4ff;color:#315697}
#conflicts {background:white;border:1px solid var(--edge);margin:12px 0;padding:14px;overflow-wrap:anywhere}
#conflicts strong {font-size:16px}
#conflicts button {margin:2px 8px 6px 0;text-align:left}
#edit {background:#e6f2ef;border:1px solid #c7e3da;padding:12px 16px;margin:12px 0;border-radius:10px}
#edit p {margin:6px 0 0}
#edit button,.actions button {padding:6px 10px}
.actions {display:flex;gap:6px;flex-wrap:wrap}
article .actions {margin:10px 0}
#exceptions:not(:empty) {margin-top:8px}
#exceptions button {color:#17483f;border:1px solid #afcfc5}
#save:enabled {background:#006d65;color:white}
.notice.flag {color:#8b4018;background:#fff2de}
#totals {display:grid;grid-template-columns:repeat(5,1fr);gap:10px}
#totals button {padding:10px 16px;text-align:left;overflow-wrap:anywhere}
#totals strong {font-size:26px;font-weight:650;display:block;letter-spacing:-.03em}
#totals span:before {content:"";display:inline-block;width:8px;height:8px;border-radius:100%;background:var(--tone);margin-right:7px}
.preserved {--tone:#08695b;--tint:#e0f4ef}
.intended {--tone:#2355a6;--tint:#e6efff}
.unexpected,.alert {--tone:#a13711;--tint:#ffede3}
.unknown {--tone:#59616a;--tint:#e9eef2}
#totals button[aria-pressed=true],.toolbar button[aria-pressed=true] {border-color:#0f4847;background:#0f4847;color:white}
#totals button[aria-pressed=true] span:before {background:#65d8b2}
.toolbar {margin:14px 0;gap:8px}
.toolbar div {gap:6px}
.toolbar button {color:var(--teal)}
.toolbar button:disabled {color:var(--muted);font-weight:400}
.review {display:grid;grid-template-columns:minmax(0,37%) minmax(0,1fr);gap:16px;align-items:start}
#catalog,article {border:1px solid var(--edge);background:white;border-radius:12px;padding:16px;min-width:0}
input {width:100%}
.pager {padding:10px 0;font-size:13px}
.pager button {padding:4px 10px;font-size:16px}
#list {position:relative;max-height:60vh;overflow:auto;padding:4px;scrollbar-width:thin}
#list button {display:block;width:100%;text-align:left;border:0;border-top:1px solid #e9eeee;border-radius:0;padding:12px 10px}
#list code {display:block;font-size:12px;margin:6px 0 0}
#list [aria-pressed=true] {background:#e8f5f2;box-shadow:inset 4px 0 var(--teal)}
#list small {font-size:12px;font-weight:500;overflow-wrap:anywhere}
.tag {display:inline-block;font-size:12px;font-weight:650;padding:3px 8px;background:var(--tint);color:var(--tone);border-radius:5px}
article {padding:22px;overflow-wrap:anywhere}
h2 {margin:8px 0 0;font-size:16px;font-weight:600}
.notice {padding:10px 12px;background:var(--tint,#f1f5f4);color:var(--tone,#365553);border-radius:6px;font-size:14px;margin-top:10px}
table {border-collapse:collapse;width:100%;font-size:14px;margin:16px 0 8px}
td,th {border-bottom:1px solid var(--edge);padding:9px 6px;font-variant-numeric:tabular-nums;text-align:right}
th {font-weight:600;font-size:13px}
th:first-child {text-align:left}
td:nth-child(3) {color:var(--teal);font-weight:600}
tr.alert {background:var(--tint);color:var(--tone)}
details {border-top:1px solid var(--edge);margin-top:16px;padding-top:12px}
summary {font-size:14px;font-weight:600;cursor:pointer}
dl {display:grid;grid-template-columns:minmax(105px,24%) 1fr;gap:7px 12px;font-size:14px;overflow-wrap:anywhere}
dd {margin:0}
.source {display:block;margin:8px 0;padding:10px;border-radius:6px;background:#f3f6f6}
.source small {display:block;font-size:12px;margin-top:4px}
main {padding-bottom:36px}
@media(max-width:920px) {
  th,td {font-size:12px;padding:7px 3px}
  article {padding:14px}
}
@media(max-width:780px) {
  .review {grid-template-columns:1fr}
  #list {max-height:210px}
  .headline {gap:0;margin-top:12px}
  #totals {grid-template-columns:repeat(3,1fr);gap:5px}
  #totals button {padding:6px;font-size:12px}
  #totals strong {font-size:21px}
  .bar span {display:none}
  article,#catalog {padding:12px}
  th,td {font-size:12px;padding:7px 3px}
  #flags button {padding:7px 8px}
}
"""


SCRIPT = r"""
"use strict";
const el = id => document.getElementById(id);
const viewData = JSON.parse(el("report").textContent);
const switched = viewData.proposal?.attempts.find(a =>
  location.hash === "#attempt-"+a.number && viewData.attempts?.[a.number]);
if (switched) {
  const {changes, ...result} = viewData.attempts[switched.number];
  Object.assign(viewData, result);
  for (const row of viewData.rows) Object.assign(row,changes[row.id]);
  viewData.proposal.selected = switched.number;
}
const {revision,historySha256,baseline,policy,summary,rows:original,fork,disclosure,inbox,alternate,parent:binding,allPurposes,
  comparison,branch,sourceChecked,implementation:checked,purposeOffer,journal,witness,proposal:observation,impact:sourceEdit,combination,repair}
  = viewData;
const choice = witness?.attempts.find(a => a.comparison && location.hash === "#attempt-"+a.number);
const implementation = choice?.comparison ?? checked;
const viewing = choice?.number ?? witness?.selected;
if (witness || observation) window.addEventListener("hashchange", () => location.reload());
let rows = original;
const jobs = new Set(), purposes = new Set();
const branched = branch?.links.jobs[0];
const opened = new Map(Object.entries(disclosure?.opened ?? {}));
const promotion = disclosure?.promotion;
const promoted = new Set(promotion?.matches ?? []), complete = new Set(promotion?.queueMatches ?? []);
const additions = new Set(Object.keys(comparison?.inputs ?? {}).filter(k => comparison.inputs[k] === "added"));
const coveredAdditions = new Set(comparison?.additions.coveredPasses ?? []);
const newRisk = new Set(comparison?.newPassingCrossings ?? []);
const mismatches = new Map(implementation?.differences.map(d => [d.id, d]));
const unasked = new Map(Object.entries(implementation?.unasked ?? {}));
const drift = sourceEdit && original.filter(r => r.drift?.length);
const interactions = new Map(combination?.interactions.map(r => [r.id,r]));
const lostWarnings = new Set(combination?.interactions.filter(r => r.state !== "preserved").map(r => r.id));
const restored = new Set(combination?.restored);
const matching = new Map(Object.entries(combination?.matching ?? {}));
const extra = new Set([...restored].filter(id => !matching.has(id)));
const firstInteraction = lostWarnings.values().next().value ?? combination?.interactions[0]?.id;
const breaches = new Map();
for (const v of implementation?.violations ?? []) {
  if (!breaches.has(v.id)) breaches.set(v.id, []);
  breaches.get(v.id).push(v);
}
const byId = new Map(original.map(r => [r.id,r]));
const canEdit = row => Object.hasOwn(alternate,row.id);
const num = n => n.toLocaleString("en-US");
const duration = n => Number.isFinite(n) ? (n && n % 3600 === 0 ? n / 3600 + "h" :
  n && n % 60 === 0 ? n / 60 + "m" : num(n) + "s") : "—";
const ratio = n => n == null ? "—" : n + "×";
const warn = v => v == null ? "Unknown" : v ? "Warn" : "No warning";
function add(parent, tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  parent.append(node);
  return node;
}
function fields(parent, values) {
  const dl = add(parent, "dl");
  for (const [label,value] of Object.entries(values)) {
    add(dl, "dt", label);
    add(dl, "dd", value ?? "Unknown");
  }
}
function source(parent, path, digest) {
  const block = add(parent, "code", path, "source");
  add(block, "small", digest ? "SHA-256  " + digest : "Digest unavailable");
}
function section(parent, title) {
  const d = add(parent, "details");
  add(d, "summary", title);
  return d;
}
el("revision").textContent = revision.slice(0,12);
el("coverage").textContent = num(summary.assessed) + " of " + num(summary.total) + " jobs assessed";
fields(el("identity"), {"Revision":revision, "History SHA-256":historySha256,
  "Plans checked":num(summary.plans), "Warnings checked":num(summary.warnings),
  "Baseline stop decisions checked":num(summary.journals), "Jobs linked to briefs":disclosure ? "Withheld except for opened records" : num(summary.linkedBriefs),
  "Source gaps":num(summary.sourceGaps), "Steps without times":num(summary.missingStepTimes),
  "Evidence gaps":Object.entries(summary.gaps).map(([reason,n]) => num(n)+" "+reason).join(" · ") || "None"});
if (comparison) {
  el("delta").hidden = false;
  fields(el("identity"), {"Earlier capture":comparison.prior.revision, "Earlier history":comparison.prior.historySha256,
    "Earlier report":comparison.prior.reportSha256, "Input changes":Object.entries(comparison.counts)
      .map(([kind,n])=>num(n)+" "+kind).join(" · "),
    "Lost coverage before drafting":num(comparison.lostCoverage.length),
    "Gained coverage before drafting":num(comparison.gainedCoverage.length)});
}
if (disclosure) {
  const trust = el("trust");
  trust.hidden = false;
  const receipt = add(trust, "button", (combination ? "Warning import · " : "") +
    (disclosure.pinned ? "Publisher key matched" : "Signature valid · key unpinned"));
  add(trust, "span").id = "scope";
  const withheld = summary.total-opened.size;
  add(trust, "span", " · " + num(withheld) + (withheld === 1 ? " name" : " names") + " omitted · " + num(opened.size) + " opened");
  add(el("identity"), "p", "Anyone with the source revision can recover the names in job order. Timings may also identify jobs.");
  fields(el("identity"), {"Publisher key SHA-256":disclosure.publisher, "Signed manifest":disclosure.manifestSha256,
    "Import scope":combination ? "Warning review import and openings" : sourceEdit ? "Historical import only" :
      disclosure.signedReportSha256 === binding.parentReportSha256 ? "This initial review" : "Parent import only. This is a local proposal.",
    "Original history":disclosure.originalSha256, "Source comparison":disclosure.sourceChecked ? "Timing inputs and openings checked against Git" : "Not requested"});
  add(el("identity"),"p","The publisher signed an import. The signature does not establish who ran a job, what a model saw or whether other runs were omitted.");
  if (inbox) fields(el("identity"), {"Inbox notifications":num(inbox.linked)+" linked · "+num(summary.total-inbox.linked)+" without evidence"});
  if (promotion) fields(el("identity"), {"Promotion commit":promotion.commit, "Tag object":promotion.tagObject,
    "Promoted tree":promotion.tree, "Decision":promotion.decidedAt, "Default test run":promotion.defaultRun,
    "Matching jobs":num(promoted.size)+" · "+num(complete.size)+" with queue history"});
  receipt.onclick = () => {
    el("identity").parentNode.open = true;
    el("identity").parentNode.scrollIntoView();
  };
}
const warningPolicy = combination?.parents.warning.policy ?? policy;
if (sourceEdit) add(el("rules"), "strong", sourceEdit.intentSha256 ? "Declared intent" : "Baseline");
for (const [label,before,after] of [
  ["Stall checks after", ratio(baseline.multiplier), ratio(policy.multiplier)],
  ["Minimum", duration(baseline.floor), duration(policy.floor)],
  ["Warn above", ratio(baseline.warning), ratio(warningPolicy.warning)]]) {
  add(add(el("rules"), "span", label + " "), "b", sourceEdit || before === after ? after : before + " → " + after);
}
const exceptions = policy.keep.concat(policy.keepJobs);
const scopeLabels = [...policy.keep];
if (policy.keepJobs.length) {
  scopeLabels.push(num(policy.keepJobs.length)+" named "+(policy.keepJobs.length === 1 ? "job" : "jobs"));
  const names = section(el("identity"),"Named job exceptions");
  for (const id of policy.keepJobs) add(names,"code",id,"source");
}
if (combination) {
  function scope(rule, terms) {
    const allowed = terms.allow.includes("all") ? "all purposes" : terms.allow.join(", ") || "no purposes";
    const original = terms.keep.length ? " · Original rule for "+terms.keep.join(", ") : "";
    add(el("intent"),"span",rule+" changes allowed for "+allowed+original);
  }
  scope("Budget", policy);
  for (const [purpose, minimum] of Object.entries(combination.minimumEstimates))
    add(el("intent"),"span","Original budget for "+purpose+" jobs with estimates of "+duration(minimum)+" or longer");
  scope("Warning", warningPolicy);
} else el("intent").textContent = (policy.allow.length ? "Changes allowed for " + policy.allow.join(", ") : "No changes declared")
  + "." + (exceptions.length ? (sourceEdit ? " Expect the original rules for " : " Original rules retained for ") +
    scopeLabels.join(", ") + "." : "");

if (fork) {
  add(el("intent"), "strong", " Fork restored " + num(fork.restored.length) + " decisions and covered "
    + num(fork.coveredCrossings.length) + " previous crossings (" + num(fork.coveredPasses) + " historical passes).");
  fields(el("identity"), {"Previous decisions SHA-256":fork.decisionsSha256,
    "Previous proposal":JSON.stringify(fork.policy), "New crossings on this fork":num(fork.introducedCrossings.length)});
}
if (witness) {
  const box = el("witness"), attempts = witness.attempts;
  box.hidden = false;
  box.className = witness.ok && !witness.missingInputs ? "preserved" : "alert";
  const heading = add(box,"div",null,"line");
  add(heading,"strong","Local witness · Key matched · " + (witness.complete ? "Complete" : "Incomplete"));
  add(heading,"small", "Registered attempts · " + attempts.length + " · CLI checked " +
    (witness.scope === "all" ? "all" : "attempt "+witness.selected));
  for (const a of attempts) {
    const selected = viewing === a.number;
    const detail = a.status === "returned" ? "Differences · "+num(a.differences)+" historical · "+
      num(a.controls)+" generated · Limit violations · "+num(a.violations)+
      (a.unasked ? " · "+num(a.unasked)+" jobs missing inputs" : "") : a.status;
    const line = add(box,"div",null,"line");
    const control = add(line,"button","Attempt "+a.number+" · "+a.programSha256.slice(0,12));
    control.disabled = selected || a.status !== "returned";
    control.setAttribute("aria-pressed",selected);
    control.onclick = () => { location.hash = "attempt-"+a.number; };
    add(line,"span",detail);
    if (selected) add(line,"strong","Viewing");
    const view = section(el("identity"),"Witnessed attempt "+a.number+" · "+a.status);
    fields(view, {"Program SHA-256":a.programSha256, "Rule source":a.code.choices, "Time functions":a.code.rules,
      "Answers":a.answersSha256, "Exit code":a.exit, "Elapsed":a.elapsedNs == null ? null : num(a.elapsedNs/1e6)+" ms"});
  }
  add(box,"small","This key reports local subprocess exchanges. Other attempts outside this registration may exist.");
  fields(el("identity"), {"Witness key SHA-256":witness.fingerprint, "Challenge":witness.challengeSha256,
    "Exchange journal":witness.transcriptSha256});
}
if (observation) {
  const box = el("witness"), {complete,ok,pinned,attempts,selected} = observation;
  box.hidden = false;
  box.className = complete && ok && (pinned || observation.filePinned) ? "preserved" : "alert";
  const heading = add(box,"div",null,"line");
  add(heading,"strong","Local witness · "+(pinned ? "Key matched" : "Signature valid · key unpinned"));
  add(heading,"span",complete ? "All attempts accounted for" : "Incomplete journal · Results remain open");
  const scope = observation.scope === "all" ? "All attempts" : "Attempt "+observation.scope;
  add(heading,"small","CLI verdict · "+scope+(ok ? " · Check passed" : " · Check did not pass"));
  if (observation.filePinned) add(heading,"small","File digest matched");
  const receipt = section(box,"Signed rounds and program digests");
  fields(receipt,{"Witness key SHA-256":observation.fingerprint,"Journal SHA-256":observation.transcriptSha256});
  for (const a of attempts) {
    const line = add(box,"div",null,"line attempt");
    const label = combination ? ["Both edits","Keep by purpose","Keep by estimate"][a.number-1] : "";
    const control = add(line,"button","Attempt "+a.number+(label ? " · "+label : ""));
    control.disabled = a.number === selected || a.status !== "returned";
    control.setAttribute("aria-pressed",a.number === selected);
    control.onclick = () => { location.hash = "attempt-"+a.number; };
    add(line,"code",a.programSha256.slice(0,12));
    if (a.number === selected) add(line,"span","Viewing","tag intended");
    if (a.status === "returned") {
      add(line,"span",(repair ? "History · " : "")+num(a.changed)+" changed · "+num(a.open)+" open");
      if (combination) add(line,"span","Unsupported warning changes · "+num(a.lostWarnings)+" · Budgets restored · "+
        num(a.restored)+(a.remaining ? "" : " · No budget changes left"),"tag "+(a.lostWarnings || !a.remaining ? "alert" : "preserved"));
      const issues = a.drift || a.controls || a.unexpected || a.violations;
      if (repair) add(line,"span","Receipts · "+num(a.fixed)+" fixed · "+num(a.preserved)+" preserved · "+
        num(a.failed)+" unresolved","tag "+(a.failed ? "alert" : "preserved"));
      if ((!combination && !repair) || issues) add(line,"span",num(a.drift)+" mismatches · "+num(a.controls)+" controls failed · "+
        num(a.unexpected)+" unexpected · "+num(a.violations)+" violations","tag "+(issues ? "alert" : "preserved"));
      else if (repair) add(line,"span","History and controls matched","tag preserved");
    } else add(line,"span",a.status,"tag alert");
    const item = section(receipt,"Attempt "+a.number+" · "+a.status);
    fields(item,{"Program SHA-256":a.programSha256,"runner_time.py":a.code.choices,
      "timeout_policy.py":a.code.rules,"Report SHA-256":a.reportSha256});
    for (const r of a.rounds) {
      add(item,"b",r.kind+" · "+num(r.inputs)+" inputs · "+r.status);
      fields(item,{"Questions":r.questionsSha256,"Answers":r.answersSha256,
        "Elapsed":r.elapsedNs == null ? null : num(r.elapsedNs/1e6)+" ms"});
    }
  }
  if (observation.reproduced) add(box,"p",scope+" · Answers reproduced by the local runner functions.");
  add(box,"small","The witness reports local process exchanges. Other registrations may exist. Deployment and independent execution remain unverified.");
  box.append(receipt);
}
function sourceDiff(panel, attempt, label = "Attempt "+attempt.number+" · Source changes from version 1", expanded = true) {
  if (!attempt.diff) return add(panel,"p",label+" · None");
  const view = section(panel,label);
  view.open = expanded;
  const patch = add(view,"div",null,"patch");
  patch.tabIndex = 0;
  for (const line of attempt.diff.split("\n")) {
    const kind = /^(--- |\+\+\+ )/.test(line) ? "file" : line.startsWith("@@") ? "range" :
      line.startsWith("+") ? "added" : line.startsWith("-") ? "removed" : "";
    add(patch,"code",line,kind);
  }
}
if (repair) {
  const box = el("repair"), {summary:s,rows,fixed,preserved,failed} = repair;
  box.hidden = false;
  box.className = failed ? "alert" : "preserved";
  const heading = add(box,"div",null,"line");
  const progress = s.conflict === 1 ? (fixed ? "Conflict fixed" : "Conflict unresolved") :
    num(fixed)+" of "+num(s.conflict)+" conflicts fixed";
  add(heading,"strong","Attempt "+observation.selected+" · "+progress);
  if (s.matched) add(heading,"span","Prior matches preserved · "+num(preserved)+" of "+num(s.matched)+" · "+num(failed)+" unresolved");
  const first = rows.find(r => r.conflict) ?? rows[0];
  const picker = add(box,"div",null,"line");
  const panel = add(box,"div");
  panel.setAttribute("aria-live","polite");
  const states = {fixed:"Fixed", preserved:"Preserved", failed:"Mismatch", open:"Open"};
  function decision(parent, c) {
    const item = add(parent,"div",null,"decision "+(c.matched ? "preserved" : c.actual == null ? "unknown" : "alert"));
    const title = add(item,"div",null,"line");
    const [kind,context,value] = c.call;
    const label = kind === "budget" ? "Budget · "+context+" · Estimate "+num(value)+" s" :
      kind === "warning" ? "Warning · "+context+" · Ratio "+ratio(value) : "Budget "+num(context)+" s · "+c.decision;
    add(title,"strong",label);
    add(title,"code",c.typedInput);
    const answers = add(item,"div",null,"answers");
    const describe = k => c[k] == null ? "Withheld" : typeof c[k] === "boolean" ? warn(c[k]) : c.literals[k]+" s";
    for (const [label,key] of [["Worker","observed"],["Expected","expected"],["Attempt "+observation.selected,"actual"]]) {
      const answer = add(answers,"div");
      add(answer,"small",label);
      add(answer,"b",describe(key));
    }
    if (c.actual == null) add(item,"p","An earlier decision changed. This call has no supported answer on that path.");
    else if (c.matched) add(item,"p","Matches the declaration.");
    else add(item,"p",c.observed === c.expected ? "Mismatch. Preserving the reported answer requires the same numeric type." :
      "This answer still differs from the declaration.");
    if (Object.hasOwn(c,"reviewAnswer")) add(item,"p","The original review also requires the exact answer "+describe("reviewAnswer")+".");
    if (c.reviewJob) {
      const link = add(item,"button","Inspect matching input on "+c.reviewJob+" →");
      link.onclick = () => { search.value = ""; filter = "total"; refresh(c.reviewJob); el("job").focus(); };
    } else add(item,"p","No job in the original review used this exact input.");
  }
  function show(row) {
    panel.replaceChildren();
    const title = add(panel,"div",null,"line");
    add(title,"code",row.job);
    add(title,"span",(row.conflict ? "Original conflict" : "Original match")+" · "+states[row.state],"tag "+
      (row.state === "fixed" || row.state === "preserved" ? "preserved" : "alert"));
    const check = row.conflict ? row.checks.at(-1) : row.checks.find(c => !c.matched) ?? row.checks[0];
    if (check.actual == null) decision(panel,row.checks.find(c => !c.matched));
    decision(panel,check);
    if (row.checks.length > 1) {
      const calls = section(panel,"All "+num(row.checks.length)+" calls in order");
      for (const c of row.checks) decision(calls,c);
    }
    const info = section(panel,"Worker receipt, collection and original review");
    fields(info,{"Original audit":row.reason ?? "Matched", "Receipt SHA-256":row.receiptSha256, "Runner commit":row.runnerCommit, "Runner digest":row.runnerDigest,
      "Collection commit":repair.revision, "Collection SHA-256":repair.collectionSha256, "Audit SHA-256":repair.auditSha256,
      "Original review SHA-256":repair.reviewSha256,"Original attempt":repair.attempt, "Original program SHA-256":repair.programSha256});
    add(info,"p","The worker reported these observations. The local witness covers the rule checks. Independent worker verification remains open.");
  }
  if (rows.length > 1) {
    const select = add(picker,"select");
    select.setAttribute("aria-label","Inspect a later worker receipt");
    for (const r of rows) add(select,"option",states[r.state]+" · "+r.job);
    select.selectedIndex = rows.indexOf(first);
    select.onchange = () => show(rows[select.selectedIndex]);
  }
  add(picker,"p",num(rows.length)+" of "+num(s.total)+" collected jobs checked · "+num(s.outside)+
    " on other versions · "+num(s.unknown)+" unknown · "+num(s.sourceGaps)+" source gaps");
  show(first);
  sourceDiff(box,repair,"Source changes from the original reviewed attempt",false);
  add(box,"p","This comparison repeats only the recorded rule calls. Worker outcomes remain open. The historical counts below are separate.");
}
const deliveries = new Map(journal?.rows.map(r => [r.job,r]));
const atCut = r => r.earlier ?? r.status;
const toAck = new Set((journal?.rows ?? []).filter(r => atCut(r) === "awaiting acknowledgement").map(r => r.job));
const toPublish = new Set((journal?.rows ?? []).filter(r => atCut(r) === "pending").map(r => r.job));
if (journal) {
  const banner = el("journal"), prior = journal.earlier;
  banner.hidden = false;
  banner.className = journal.complete ? "preserved" : "alert";
  const heading = add(banner, "div", null, "line");
  add(heading,"strong","Shadow inbox · " + (journal.complete ? "Complete" : "Incomplete"));
  add(heading,"small",num(journal.events)+" events · up to "+journal.batch+" jobs per batch");
  if (prior) add(banner,"p","At event "+prior.events+" · "+num(prior.acknowledged)+" acknowledged · "+
    num(toAck.size)+" written but unacknowledged · "+num(toPublish.size)+" still to write in the pending batch.");
  add(banner,"p",num(journal.acknowledged)+" of "+num(journal.supported)+" supported deliveries acknowledged · "+
    num(journal.flagged)+" flagged among them · "+num(inbox.open)+" unresolved notifications excluded.");
  add(banner,"small","The reader checked the recorded outputs against the proposal. The publisher signed only the import.");
  fields(el("identity"), {"Reviewed report":journal.reviewSha256, "Inbox journal":journal.journalSha256,
    "Last event":journal.head,...(prior ? {"Earlier journal":prior.journalSha256} : {})});
}
const flag = value => value == null ? "Open" : value ? "Flagged" : "Unflagged";
const interactionLabels = {open:"Changed request", preserved:"Warning change supported",
  different:"Different warning", unconfirmed:"Incomplete evidence"};
function interactionReason(item, row) {
  if (item.state === "unconfirmed") return "A missing budget leaves the worker request unconfirmed.";
  if (item.state === "different") return "The combined rules give a different warning decision.";
  if (item.state === "open") {
    const change = row.before.timeout !== row.after.timeout ?
      "The budget changes from "+duration(row.before.timeout)+" to "+duration(row.after.timeout) : "A step limit changes";
    return change+". The recorded result cannot answer the new request.";
  }
  return "The worker request stays the same, so the recorded result still supports this warning change.";
}
if (combination) {
  const box = el("combination");
  box.hidden = false;
  const remaining = combination.budgetChanges - restored.size;
  box.className = lostWarnings.size || !remaining ? "alert" : "preserved";
  const line = add(box,"div",null,"line");
  const total = interactions.size;
  const impact = total === 1 ? (lostWarnings.size ? "Warning change unsupported" : "Warning change supported") :
    num(total-lostWarnings.size)+" of "+num(total)+" reviewed warning changes supported";
  add(line,"strong","Attempt "+observation.selected+" · "+impact);
  if (firstInteraction) {
    const item = interactions.get(firstInteraction);
    const inspect = add(line,"button","Inspect "+item.id+" →");
    inspect.onclick = () => {
      search.value = "";
      filter = lostWarnings.size ? "lostWarnings" : "interactions";
      refresh(item.id);
      el("job").focus();
    };
    add(box,"p",(total > 1 ? item.id+" · " : "")+interactionReason(item, byId.get(item.id)));
  }
  const minimum = combination.minimumRestored;
  if (minimum) {
    add(box,"p","Preserving every warning change requires restoring at least "+num(minimum)+
      " budgets. Each job in that group has the same budget inputs as a job with a warning change.");
  }
  if (restored.size) {
    const scope = combination.protected.length ? "all "+combination.protected.join(", ")+" jobs" :
      Object.entries(combination.minimumEstimates).map(([k,v]) => k+" jobs estimated at "+duration(v)+" or more").join(", ");
    add(box,"p","Retaining original budgets for "+scope+" restores "+num(restored.size)+
      " requests from the budget edit"+(minimum && restored.size > minimum ? ", "+num(restored.size-minimum)+" above that lower bound" : "")+".");
  }
  if (!remaining) add(box,"strong","This exception undoes every reviewed budget change.");
  const parents = section(box,"Source reviews and signatures");
  add(parents,"p","Each review identifies its import publisher and local witness. The combined rule has a separate review.");
  for (const [label, parent] of [["Budget", combination.parents.budget], ["Warning", combination.parents.warning]]) {
    add(parents,"b",label+" review · Attempt "+parent.attempt);
    fields(parents,{"Rule":JSON.stringify(parent.policy), "File SHA-256":parent.sha256, "Report SHA-256":parent.reportSha256, "Program SHA-256":parent.programSha256,
      "Publisher key SHA-256":parent.publisher, "Witness key SHA-256":parent.witness});
  }
}
function generated(panel, total, controls) {
  add(panel,"p","Generated checks · "+num(controls.length)+" of "+num(total)+" differed, counted separately.");
  let more;
  for (const [i,c] of controls.entries()) {
    const box = i === 0 ? panel : (more ??= section(panel,"More generated differences"));
    add(box,"div",(i === 0 ? "First generated difference · " : "")+c.purpose+" · "+c.rule+" · input "+JSON.stringify(c.input)+
      " · expected "+JSON.stringify(c.reviewed)+" · reported "+JSON.stringify(c.implemented),"notice alert");
  }
}
if (sourceEdit) {
  const panel = el("implementation");
  panel.hidden = false;
  const {code,controls,partial,withheldWarnings,intentSha256} = sourceEdit;
  panel.className = drift.length || controls.length || summary.violations || summary.unexpected || lostWarnings.size ? "alert" : "preserved";
  const heading = add(panel,"div",null,"line");
  const changedJobs = summary.intended+summary.unexpected;
  add(heading,"strong","Candidate vs. history · "+num(changedJobs)+(changedJobs === 1 ? " changed job" : " changed jobs"));
  add(heading,"small","runner_time.py · "+code.choices.slice(0,12)+" · timeout_policy.py · "+code.rules.slice(0,12));
  add(panel,"p",num(summary.plans)+" job budgets · "+num(summary.warnings)+" warning comparisons · "+
    num(partial)+" partially assessed jobs · "+num(withheldWarnings)+" warnings withheld after changed requests");
  if (inbox) add(panel,"p","Watcher inbox · "+num(inbox.changed)+(inbox.changed===1?" flag change":" flag changes")+" across "+num(inbox.linked)+
    " linked jobs · "+num(inbox.open)+" unresolved");
  const missed = drift.filter(r => r.outcome === "preserved").length;
  add(panel,"p","Candidate vs. "+(intentSha256 ? "declared intent" : "expected preservation")+" · "+
    num(drift.length)+" jobs with mismatches"+(missed ? " · "+num(missed)+" kept their old decision despite an expected change" : ""));
  generated(panel,sourceEdit.generated,controls);
  if (observation) sourceDiff(panel,observation.attempts.find(a => a.number === observation.selected),undefined,!repair);
  add(panel,"small",combination ?
    "The reader regenerated the rule from both declarations and checked every signed exchange. Changed worker requests remain open." : observation ?
    "Replay checked the program digest against the supplied source and used earlier answers to reconstruct later questions. Worker outcomes after changed requests remain open." :
    "Unsigned answers for normalized limits and warnings. Replay checks the comparison. Worker execution and new stop decisions remain unverified.");
  fields(el("identity"), {"Intent SHA-256":intentSha256 ?? "Preserve the baseline", "Rule inputs":sourceEdit.questionsSha256,
    "Candidate answers":sourceEdit.answersSha256, "runner_time.py":code.choices, "timeout_policy.py":code.rules});
}
if (implementation) {
  const {summary:s,kind,code,controls=[]} = implementation;
  const panel = el("implementation");
  panel.hidden = false;
  panel.className = s.differences || s.violations || controls.length || s.unasked || s.unaskedControls ? "alert" : "preserved";
  const heading = add(panel,"div",null,"line");
  add(heading,"strong",kind === "warning" ? "Implementation check · Duration warnings" : "Implementation check · Stall thresholds");
  add(heading,"small",implementation.locallyComputed ? "Computed by this reader" :
    witness ? "Witnessed answers · Attempt "+viewing : "Unsigned answers · Execution unverified");
  add(panel,"p",num(s.matched)+" matched · "+num(s.differences)+" differed · "+num(s.unknown)+" unassessed · "+
    "Limit violations · "+num(s.violations));
  add(panel,"p",num(s.budgets)+" job budgets and "+num(s.warnings)+" warnings checked on available evidence.");
  if (s.unasked || s.unaskedControls) add(panel,"p","Missing exact input types for "+num(s.unasked)+
      " jobs and "+num(s.unaskedControls)+" generated checks. Request a new comparison to cover them.");
  if (s.withheldWarnings) add(panel,"p","Warning comparisons withheld for changed or unknown limits · "+num(s.withheldWarnings));
  if (inbox && s.flags != null) add(panel,"p","Inbox differences from the proposal · "+num(s.flags)+" across "+
    num(s.linked)+" comparisons · "+num(inbox.linked-s.linked)+" linked jobs unresolved.");
  if (s.uncheckedSteps) add(panel,"p","Step comparisons withheld for differing job limits · "+num(s.uncheckedSteps));
  if (s.generated != null) generated(panel,s.generated,controls);
  fields(el("identity"), {"Reviewed report":implementation.reviewSha256,"Rule inputs":implementation.questionsSha256,
    "Reported answers":implementation.answersSha256,"Reported decision code":code.choices,"Reported time rules":code.rules});
  add(el("identity"),"p",witness ? "The witness reports matching code digests in the candidate archive and answers." :
    "The answer file supplies these code digests. A signature on a history does not cover these answers.");
  add(panel,"small","The totals below compare the reviewed proposal with the historical decisions.");
  el("change").textContent = "First proposal change →";
}
function checkAnswer(panel, row) {
  const d = mismatches.get(row.id);
  const omitted = unasked.get(row.id);
  if (omitted) {
    const labels = omitted.map(x => x.index == null ? x.rule : "step "+x.index);
    add(panel,"div","Missing input · "+labels.join(", ")+". This exchange has no answer for that exact argument type.","notice alert");
    if (!d) return;
  }
  for (const v of breaches.get(row.id) ?? []) {
    const where = v.index == null ? "Job" : "Step "+v.index;
    add(panel,"div","Limit violation · "+where+" reports "+v.actual+"s above the "+v.maximum+"s "+v.rule,"notice alert");
  }
  if (!d) {
    const checked = [];
    if (row.after.timeout != null) checked.push("limits");
    if (row.after.warning != null) checked.push("warning");
    add(panel,"div",row.outcome === "unknown" ? "Implementation unassessed for this job." :
      "Reported answers match the proposal for " + checked.join(" and ") + ".","notice");
    return;
  }
  const block = add(panel,"div",null,"notice alert");
  add(block,"strong","Implementation differs from the proposal");
  const values = {};
  if (d.rule === "warning") {
    values["Ratio"] = ratio(d.ratio);
    values["Reviewed"] = warn(d.reviewed);
    values["Reported"] = warn(d.implemented);
    if (d.flag) {
      values["Reviewed inbox"] = flag(d.flag.reviewed);
      values["Inbox under reported rule"] = flag(d.flag.implemented);
    }
  } else if (d.rule === "budget") {
    values["Reviewed job limit"] = d.reviewed+"s";
    values["Reported job limit"] = d.implemented+"s";
    if (d.uncheckedSteps != null) values["Steps unassessed"] = num(d.uncheckedSteps);
  } else {
    for (const step of d.steps) values["Step "+step.index] = "Reviewed "+step.reviewed+"s · reported "+step.implemented+"s";
  }
  fields(block,values);
}
function download(proposal, name) {
  const blob = new Blob([JSON.stringify(proposal)+"\n"],{type:"application/json"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name+"-"+binding.parentReportSha256.slice(0,10)+".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url),3000);
}
if (purposeOffer) {
  const panel = el("conflicts");
  panel.hidden = false;
  const {conflict:{groups,minimum},proposal,reason,restored} = purposeOffer;
  add(panel,"strong",minimum ? "The proposal requires different answers for identical inputs" : "Named exceptions");
  add(panel,"p",minimum ? "A rule using the available inputs must disagree on at least "+num(minimum)+
    " jobs. Inspect one example on each side." : "The runner sees the job purpose and timing inputs but no job ID.");
  let more;
  for (const [index,g] of groups.entries()) {
    const [value,explicit,ceiling] = g.inputs;
    const context = g.rule === "warning" ? ratio(value)+" the estimate" :
      duration(value)+" estimate · "+(explicit == null ? "no override" : duration(explicit)+" override")+" · "+duration(ceiling)+" ceiling";
    const box = index < 2 ? panel : (more ??= section(panel,"More conflicting inputs"));
    add(box,"p",g.purpose+" · "+context);
    for (const side of g.choices) {
      const result = g.rule === "warning" ? warn(side.answer) : duration(side.answer);
      const visit = add(box,"button",num(side.jobs)+(side.jobs === 1 ? " job" : " jobs")+" → "+result);
      visit.title = side.example;
      visit.onclick = () => {
        search.value = "";
        filter = "total";
        refresh(side.example);
        el("job").focus();
      };
    }
  }
  if (proposal) {
    add(panel,"p","Keeping the original rule for all "+proposal.keep.join(", ")+" jobs would restore "+num(restored)+
      " additional decisions and leave "+num(proposal.preview.open)+" changed worker requests.");
    const button = add(panel,"button","Save purpose proposal ↓");
    button.id = "generalize";
    button.onclick = () => download(proposal,"purposes");
  } else add(panel,"p",reason);
}
const outcomes = {preserved:"Preserved", intended:"Intended", unexpected:"Unexpected", unknown:"Unknown"};
function badge(parent, row) {
  add(parent, "span", (implementation ? "Proposal · " : "") + outcomes[row.outcome], "tag " + row.outcome);
}
function fresh(panel, retained) {
  const {fact, worker, test} = branch;
  const step = fact.steps[0];
  const box = add(panel, "div", null, "notice" + (fact.status === "passed" ? "" : " flag"));
  add(box, "strong", "Fresh branch · " + fact.status + " · " + test.executed + " tests executed · " + test.skipped + " skipped");
  add(box, "p", "Step ran for " + duration(step.wall) + " with stall checks after " + duration(step.timeout)
    + ". " + (worker.overran ? "It crossed the threshold." : "No overrun recorded."));
  if (test.unmet) add(box, "p", "The test promise was unmet. Inspect the step log before another attempt.");
  if (retained) add(box, "p", "This separate attempt used the earlier proposal. The draft keeps the original rule here.");
  const details = section(panel, "Fresh execution and evidence");
  fields(details, {"Fresh job":fact.id, "Attempt":fact.attempt,
    "Verification":sourceChecked ? "Collector receipt, test log and request checked against Git" : "Local import · source unchecked",
    "Test evidence":test.source, "Job elapsed":duration(fact.wall), "Step CPU":duration(worker.cpu),
    "External networking":"Disabled", "Progress journal":step.journal && !step.journal.truncated ? "Checked" : "Unavailable",
    "Runner":fact.runnerCommit, "Worker source":fact.sourceCommit, "Collector revision":branch.revision,
    "Job declaration":branch.embedded ? "Embedded in receipt" : "Separate file"});
  source(details, branch.logPath, worker.logSha256);
  source(details, branch.resultPath, branch.receiptSha256);
}
"""


JOB = r"""function inspect(row) {
  const panel = el("job");
  panel.replaceChildren();
  if (!row) {
    add(panel, "p", "No matching jobs. Try another filter or clear the search.");
    return;
  }
  const opening = opened.get(row.id);
  const e = opening?.fact ?? row.evidence ?? {};
  const changed = canEdit(row);
  const retained = purposes.has(row.purpose) || jobs.has(row.id);
  const top = add(panel, "div", null, "line");
  badge(top, row);
  add(top, "small", "Recorded result · " + (e.status ?? "unknown"));
  add(panel, "h2", row.id);
  if (opening) add(panel,"code",e.id,"source");
  const access = opening ? "Opening verified" : e.withheld ? "Original evidence withheld" : "";
  add(panel, "p", [row.purpose, e.run, access].filter(Boolean).join(" · "));
  if (comparison) {
    const comparisonLabels = {added:"New to this capture", references:"Source references changed",
      identical:"Same recorded evidence", replaced:"Different request context", revised:"Revised evidence"};
    add(panel, "p", comparisonLabels[comparison.inputs[row.id]]);
  }
  if (changed) {
    const actions = add(panel, "div", null, "actions");
    const job = add(actions,"button",jobs.has(row.id) ? "Undo job exception" : "Keep original for this job");
    job.disabled = purposes.has(row.purpose);
    job.onclick = () => toggle(jobs, row.id);
    const group = add(actions,"button",(purposes.has(row.purpose) ? "Undo exception for " : "Keep original for ") + row.purpose + " jobs");
    group.onclick = () => toggle(purposes, row.purpose);
  }
  for (const message of row.violations) add(panel, "div", "Invariant violation · " + message, "notice alert");
  if (retained && changed) add(panel,"div","Draft exception · This job uses its original policy.","notice");
  if (implementation) checkAnswer(panel, row);
  if (interactions.has(row.id)) {
    const item = interactions.get(row.id);
    const box = add(panel,"div",null,"notice "+(item.state === "preserved" ? "preserved" : "alert"));
    add(box,"strong",interactionLabels[item.state]);
    add(box,"div","Warning edit alone · "+warn(item.before)+" → "+warn(item.warning));
    if (item.flagBefore != null || item.flagAfter != null)
      add(box,"div","Inbox with warning edit alone · "+flag(item.flagBefore)+" → "+flag(item.flagAfter));
    add(box,"div",interactionReason(item, row));
  }
  if (restored.has(row.id))
    add(panel,"p","The budget edit alone changed this request. The combined rules restore its original limits.");
  if (matching.has(row.id)) {
    const id = matching.get(row.id);
    const fact = row.evidence;
    const text = id === row.id ? "A warning change depends on this budget." : "This job has the same budget inputs as "+id+".";
    add(panel,"p",text+" The runner sees only the purpose, estimate, explicit override and ceiling.");
    add(panel,"code",JSON.stringify([row.purpose, fact.estimate, fact.explicit, fact.ceiling]),"source");
    if (id !== row.id) add(panel,"button","Inspect "+id+" →").onclick = () => {
      search.value = ""; filter = "interactions"; refresh(id); el("job").focus();
    };
  } else if (extra.has(row.id)) {
    add(panel,"p","This exception goes beyond the jobs with matching budget inputs.");
  }
  for (const d of row.drift ?? []) {
    const decision = d.rule === "warning" ? warn : (seconds => seconds+"s");
    const label = d.rule === "step" ? "step "+d.index : d.rule;
    add(panel,"div","Intent mismatch · "+label+" · Expected "+decision(d.expected)+" · Candidate "+decision(d.actual),"notice alert");
  }
  if (row.id === branched) fresh(panel, retained);
  if (row.open) add(panel, "div", "The timeout changes the worker request. The outcome and duration warning remain open.", "notice");
  else if (row.reason && row.before.warning !== row.after.warning)
    add(panel,"div","Step time reached " + ratio(e.ratio) + " the estimate. " +
      (sourceEdit ? "The candidate" : "The proposal")+(row.after.warning ? " adds a warning." : " removes a warning."), "notice");
  else if (row.reason) add(panel, "div", row.reason, "notice");
  else if (!sourceEdit && (exceptions.includes(row.id) || exceptions.includes(row.purpose)))
    add(panel, "div", "This job retains the original rules.", "notice");
"""


CONTROLS = r"""
  if (row.outcome !== "unknown" && (row.planGap || row.warningGap))
    add(panel, "p", "Partial evidence · " + (row.planGap || row.warningGap));
  if (fork?.coveredCrossings.includes(row.id)) add(panel, "p", "The previous proposal had a crossing here.");
  if (row.delivery) {
    const d = row.delivery;
    add(panel,"div","Watcher inbox · " + flag(d.before) + " → " + flag(d.after),
      "notice" + (d.changed ? " flag" : ""));
    add(panel,"p",d.open ? "The notification cannot be inferred." :
      num(d.otherAttention) + " other alerts · " + num(d.conflicts) + " conflicts. The watcher's response remains unknown.");
  } else if (inbox) add(panel,"p","No matching assembly notification for this job.");
  if (deliveries.has(row.id)) {
    const r = deliveries.get(row.id);
    const events = r.status === "unrequested" ? "No request" : "Request "+r.position +
      (r.status === "acknowledged" ? " · acknowledgement "+(r.position+1) : "");
    add(panel,"div","Shadow inbox · " + (r.earlier ? r.earlier+" → " : "")+r.status, "notice");
    add(panel,"p",events);
    fields(section(panel, "Delivery evidence"), {"Effect ID":r.effect,"Reported output":r.sha256 ?? "Missing"});
  }
  if (promotion && promoted.has(row.id)) {
    add(panel,"p",(complete.has(row.id) ? "Queue through launch, job, result and index" : "Job, result and index") +
      " match the local promotion " + promotion.commit.slice(0,12) + ". Default test run " + promotion.defaultRun + ".");
  }
  const table = add(panel, "table");
  const header = add(add(table, "thead"), "tr");
  for (const title of ["Stall check", "Original", sourceEdit ? "Candidate" : "Proposed", "Recorded time"]) add(header, "th", title).scope = "col";
  const body = add(table, "tbody");
  function comparisonRow(label, before, after, observed, crossed) {
    const tr = add(body, "tr", null, crossed ? "alert" : "");
    add(tr, "th", label + (crossed ? " · New crossing" : "")).scope = "row";
    for (const value of [before,after,observed]) add(tr, "td", value);
  }
  comparisonRow("Job limit", duration(row.before?.timeout), duration(row.after?.timeout), "—");
  for (const s of row.steps) comparisonRow("Step " + s.index, duration(s.before), duration(s.after), duration(s.wall), s.crossed);
  if (row.open || row.steps.some(s => s.crossed))
    add(panel, "p", "Crossing the threshold starts checking for a stall. A working step can continue up to the ceiling.");
  fields(panel, {"Estimate":duration(e.estimate), "Explicit timeout":e.explicit == null ? "—" : duration(e.explicit),
    "Hard ceiling":duration(e.ceiling), "Job elapsed":duration(e.wall), "Step total / estimate":ratio(e.ratio),
    "Warning":warn(row.before?.warning) + " → " + warn(row.after?.warning)});

  const requestLabel = sourceEdit ? "Candidate request" : "Proposed request";
  if (e.withheld) {
    const refs = section(panel, "Commitment and request digests");
    fields(refs, {"Commitment":e.commitment, "Recorded request":row.recordedRequest, [requestLabel]:row.candidateRequest});
    add(refs,"p","These request digests use the numbered job and its commitment. An opening can identify the source record later.");
    return;
  }
  const queue = section(panel, "Queue and worker history");
  if (e.lineage) {
    add(queue, "p", e.lineage.brief);
    for (const event of e.lineage.events) {
      add(queue, "strong", "#" + event.sequence + " · " + event.action + " · " + event.time);
      if (event.position) add(queue, "p", [event.position, event.other].filter(Boolean).join(" "));
      if (event.definitionSha256) source(queue, "Brief definition", event.definitionSha256);
      source(queue, event.locator, event.sha256);
    }
  } else add(queue, "p", "No queue launch could be linked to this job.");
  fields(queue, {"Attempt":e.attempt, "Written":e.writtenAt, "Announced":e.announcedAt,
    "First seen":e.seenAt, "Admitted":e.admittedAt, "Started":e.startedAt,
    "Finished":e.finishedAt, "Collected":e.collectedAt});
  const refs = section(panel, "Evidence and digests");
  fields(refs, {"Source commit":e.sourceCommit, "Runner commit":e.runnerCommit, "Runner digest":e.runnerDigest,
    "Specification":e.specSha256, "Context":e.contextSha256, "Recorded request":row.recordedRequest,
    [requestLabel]:row.candidateRequest, "Stop decisions checked":row.checkedJournals});
  if (opening?.notification) {
    const n = opening.notification;
    fields(refs, {"Notification":n.notificationSha256, "Manifest":n.manifestSha256, "Staged receipt":n.receiptSha256});
  }
  if (opening) {
    fields(refs, {"Opened commitment":row.evidence.commitment});
    add(refs,"p","Request digests use the numbered job and its commitment. The context digest comes from the opened original.");
  }
  for (const ref of e.sources ?? []) source(refs, ref.path, ref.sha256);
}

const labels = {total:"All jobs", ...outcomes, crossings:"New crossings", open:"Open outcomes", violations:"Violations"};
if (sourceEdit) labels.drift = "Intent mismatches";
if (combination) {
  labels.interactions = "Reviewed warning changes";
  labels.lostWarnings = "Unsupported warning changes";
  labels.restored = "Restored budgets";
  labels.matching = "Matching budget inputs";
  labels.extra = "Additional exceptions";
}
if (implementation) {
  labels.mismatches = "Implementation differences";
  if (unasked.size) labels.unasked = "Missing inputs";
  labels.violations = "Baseline violations";
  if (breaches.size) labels.breaches = "Jobs over limits";
}
if (additions.size) labels.added = "Added jobs";
if (newRisk.size) labels.risks = "New passing crossings";
if (coveredAdditions.size) labels.covered = "New passes covered";
if (inbox?.linked) labels.inboxChanges = implementation ? "Proposed inbox changes" : "Inbox changes";
if (journal) {
  labels.deliveries = "Shadow inbox";
  if (toAck.size) labels.toAck = journal.earlier ? "Written at interruption" : "Awaiting acknowledgement";
  if (toPublish.size) labels.toPublish = journal.earlier ? "Unwritten at interruption" : "Pending publication";
}
if (branch) labels.fresh = "Fresh branch";
if (opened.size) labels.opened = "Opened";
if (complete.size) labels.complete = "Queue to promotion";
const buttons = new Map();
let filter = "total", matches = [], offset = 0, selected;
const size = 30;
const list = el("list"), search = el("search");
function page(index, focus = false) {
  offset = Math.floor(index / size) * size;
  const end = Math.min(offset + size, matches.length);
  el("count").textContent = (end ? num(offset+1) + "–" + num(end) + " of " : "") + num(matches.length) + " jobs";
  el("prev").disabled = !offset;
  el("next").disabled = end === matches.length;
  list.replaceChildren();
  for (let i = offset; i < end; ++i) {
    const row = matches[i];
    const b = add(list, "button");
    const title = add(b, "span", null, "line");
    badge(title, row);
    add(title, "small", row.purpose);
    if (mismatches.has(row.id)) add(b, "small", "Implementation differs", "tag alert");
    if (unasked.has(row.id)) add(b, "small", "Missing input", "tag alert");
    if (row.drift?.length) add(b, "small", "Intent mismatch", "tag alert");
    if (interactions.has(row.id)) add(b, "small", interactionLabels[interactions.get(row.id).state],
      "tag "+(lostWarnings.has(row.id) ? "alert" : "preserved"));
    add(b, "code", row.id);
    b.onclick = () => select(i, true);
  }
  select(index, focus);
}
function select(index, focus) {
  selected = matches[index];
  for (const [i,b] of Array.from(list.children).entries()) {
    const active = offset + i === index;
    b.setAttribute("aria-pressed", active);
    b.tabIndex = active ? 0 : -1;
    if (active) {
      if (focus) b.focus({preventScroll:true});
      if (b.offsetTop < list.scrollTop || b.offsetTop + b.offsetHeight > list.scrollTop + list.clientHeight)
        list.scrollTop = b.offsetTop;
    }
  }
  inspect(selected);
}
function refresh(target) {
  const q = search.value.trim().toLowerCase();
  for (const [key,button] of buttons) button.setAttribute("aria-pressed", filter === key);
  matches = rows.filter(r => {
    const hit = filter === "total" || filter === r.outcome || (filter === "open" && r.open)
      || (filter === "mismatches" && mismatches.has(r.id)) || (filter === "breaches" && breaches.has(r.id))
      || (filter === "unasked" && unasked.has(r.id))
      || (filter === "drift" && r.drift?.length)
      || (filter === "interactions" && interactions.has(r.id))
      || (filter === "lostWarnings" && lostWarnings.has(r.id)) || (filter === "restored" && restored.has(r.id))
      || (filter === "matching" && matching.has(r.id)) || (filter === "extra" && extra.has(r.id))
      || (filter === "deliveries" && deliveries.has(r.id))
      || (filter === "toAck" && toAck.has(r.id)) || (filter === "toPublish" && toPublish.has(r.id))
      || (filter === "fresh" && r.id === branched)
      || (filter === "added" && additions.has(r.id))
      || (filter === "risks" && newRisk.has(r.id) && crossing(r))
      || (filter === "covered" && coveredAdditions.has(r.id))
      || (filter === "inboxChanges" && r.delivery?.changed)
      || (filter === "opened" && opened.has(r.id)) || (filter === "complete" && complete.has(r.id))
      || (filter === "violations" && r.violations.length) || (filter === "crossings" && r.steps.some(s => s.crossed));
    return hit && (!q || [r.id,r.purpose,r.evidence?.run,r.evidence?.lineage?.brief,
      opened.get(r.id)?.fact.id,opened.get(r.id)?.fact.run,opened.get(r.id)?.fact.lineage?.brief].some(v => v?.toLowerCase().includes(q)));
  });
  page(Math.max(0,matches.findIndex(r => r.id === target)));
}
for (const [key,label] of Object.entries(labels)) {
  const flag = !["total", ...Object.keys(outcomes)].includes(key);
  const button = add(el(flag ? "flags" : "totals"), "button", null, key);
  if (!flag) {
    add(button, "span", label);
    add(button, "strong");
  }
  button.onclick = () => { filter = key; refresh(); };
  buttons.set(key, button);
}
function toggle(set, key) {
  if (!set.delete(key)) set.add(key);
  update();
}
const crossing = row => row.steps.some(s => s.crossed);
const differs = row => row.outcome === "unexpected" || row.outcome === "intended";
const outside = allPurposes.filter(k => !policy.allow.includes(k) && !policy.keep.includes(k));
function update() {
  const target = selected?.id ?? byId.get(location.hash.slice(1))?.id ?? implementation?.differences[0]?.id ??
    implementation?.violations[0]?.id ?? branched ?? firstInteraction ?? sourceEdit?.firstDrift ?? (sourceEdit ? summary.first : inbox?.first) ??
    comparison?.newPassingCrossings[0] ?? comparison?.additions.coveredPasses[0] ??
    comparison?.lostCoverage[0] ?? summary.first;
  const editing = !!(purposes.size || jobs.size);
  if (purposeOffer) el("conflicts").hidden = editing;
  rows = original.map(r => canEdit(r) && (purposes.has(r.purpose) || jobs.has(r.id)) ? {...r,...alternate[r.id]} : r);
  const preview = {preserved:0,intended:0,unexpected:0,unknown:0,open:0,crossings:0,crossingPasses:0,violations:0};
  if (inbox) preview.inboxChanges = 0;
  for (const row of rows) {
    preview[row.outcome]++;
    if (row.open) preview.open++;
    if (row.violations.length) preview.violations++;
    if (row.delivery?.changed) preview.inboxChanges++;
    if (crossing(row)) {
      preview.crossings++;
      if (row.evidence.status === "passed") preview.crossingPasses++;
    }
  }
  const counts = {...preview, total:rows.length, fresh:branch ? 1 : 0, opened:opened.size, complete:complete.size};
  if (sourceEdit) counts.drift = drift.length;
  if (combination) Object.assign(counts, {interactions:interactions.size,lostWarnings:lostWarnings.size,
    restored:restored.size,matching:matching.size,extra:extra.size});
  if (journal) Object.assign(counts,{deliveries:deliveries.size,toAck:toAck.size,toPublish:toPublish.size});
  if (implementation) {
    counts.mismatches = mismatches.size;
    counts.unasked = unasked.size;
    counts.breaches = breaches.size;
  }
  if (comparison) {
    const added = rows.filter(r => additions.has(r.id));
    counts.added = added.length;
    counts.risks = rows.filter(r => newRisk.has(r.id) && crossing(r)).length;
    counts.covered = coveredAdditions.size;
    const open = added.filter(r => r.open).length;
    const unknown = added.filter(r => r.outcome === "unknown").length;
    const absent = comparison.counts.absent ?? 0;
    el("delta").textContent = "Since " + comparison.prior.revision.slice(0,12) + " · " + num(added.length) +
      " added jobs (" + num(open) + " open outcomes, " + num(unknown) + " unknown) · " + num(absent) + " absent";
  }
  for (const [key,b] of buttons) {
    const count = num(counts[key]);
    if (b.lastElementChild) b.lastElementChild.textContent = count;
    else b.textContent = labels[key] + " · " + count;
  }
  el("coverage").textContent = num(rows.length-counts.unknown) + " of " + num(rows.length) + " jobs assessed";
  for (const [id,match] of [["change",differs],["cross",crossing]]) {
    const found = rows.find(match);
    el(id).disabled = !found;
    el(id).onclick = () => {
      search.value = "";
      filter = id === "cross" ? "crossings" : "total";
      refresh(found.id);
      el("job").focus();
    };
  }
  el("edit").hidden = !Object.keys(alternate).length;
  el("draft").textContent = editing ? "Draft fork" : "Fork this review";
  el("reset").disabled = el("save").disabled = !editing;
  el("narrow").hidden = !summary.unexpected || !policy.allow.length;
  el("narrow").textContent = "Limit changes to " + policy.allow.join(", ") + " jobs";
  el("narrow").disabled = !preview.unexpected;
  el("exceptions").replaceChildren();
  for (const set of [purposes,jobs]) for (const key of set) {
    const remove = add(el("exceptions"),"button",key + " ×");
    remove.setAttribute("aria-label","Remove exception for " + key);
    remove.onclick = () => toggle(set,key);
  }
  if (disclosure) {
    const origin = disclosure.signedReportSha256 === binding.parentReportSha256 ? "Signed import" : "Local fork of signed import";
    el("scope").textContent = (sourceEdit ? "Candidate answers on signed inputs" : editing ? "Unsigned preview on signed inputs" : origin) +
      (disclosure.sourceChecked ? " · Inputs checked against Git" : "");
  }
  const affected = preview.preserved - summary.preserved;
  const impact = [];
  if (preview.unknown > summary.unknown) impact.push(num(preview.unknown-summary.unknown) + " newly unknown");
  if (editing) impact.push(num(affected) + (affected === 1 ? " decision restored" : " decisions restored"));
  if (summary.unexpected) impact.push((editing ? num(summary.unexpected) + " → " : "") + num(preview.unexpected) + " unexpected changes");
  if (summary.crossings) impact.push((editing ? num(summary.crossingPasses) + " → " : "") +
    num(preview.crossingPasses) + " passing jobs newly over a threshold");
  if (inbox?.linked) {
    const pending = rows.filter(r => r.delivery?.open).length;
    impact.push("Inbox flags changed for " + num(preview.inboxChanges) + " of " + num(inbox.linked) +
      " linked jobs" + (pending ? " (" + num(pending) + " unresolved)" : ""));
  }
  el("impact").textContent = impact.join(" · ") || "Select a change and keep the original rule for that job or purpose.";
  el("save").onclick = () => {
    const proposal = {...binding, keep:[...policy.keep,...purposes].sort(), keepJobs:[...policy.keepJobs,...jobs].sort(), preview};
    download(proposal,"exceptions");
  };
  if (editing && target && canEdit(byId.get(target))) {
    filter = "total";
    search.value = "";
  }
  refresh(target);
}
window.onhashchange = () => {
  const key = location.hash.slice(1);
  if (byId.has(key)) { search.value = ""; filter = "total"; refresh(key); }
};
el("reset").onclick = () => { jobs.clear(); purposes.clear(); update(); };
el("narrow").onclick = () => { for (const k of outside) purposes.add(k); update(); };
search.oninput = () => refresh();
el("prev").onclick = () => page(offset-size);
el("next").onclick = () => page(offset+size);
list.onkeydown = event => {
  if (!["ArrowUp","ArrowDown"].includes(event.key)) return;
  event.preventDefault();
  const index = matches.indexOf(selected) + (event.key === "ArrowUp" ? -1 : 1);
  if (index < 0 || index >= matches.length) return;
  if (index < offset || index >= offset+size) page(index, true);
  else select(index, true);
};
update();
"""


PROGRESS_STYLE = """
#progress {margin:12px 0;border:1px solid var(--edge);border-radius:10px;padding:14px;background:white}
#progress .counts {display:grid;grid-template-columns:repeat(6,1fr);gap:6px;margin:10px 0}
#progress .counts div {border-radius:6px;background:var(--tint);color:var(--tone);font-size:13px;padding:6px 10px}
#progress .counts b {display:block;font-size:22px;font-weight:650}
#progress p,.step-progress p {margin:5px 0}
.step-progress dl {margin:8px 0;gap:3px 12px}
.step-progress details {margin-top:8px;padding-top:6px}
.samples {max-height:16rem;overflow:auto;background:white}
.samples table {table-layout:fixed;margin:0;color:#152f32}
.samples td {font:12px/1.45 ui-monospace,monospace;overflow-wrap:anywhere}
@media(max-width:800px) {#progress .counts {grid-template-columns:repeat(3,1fr)}}
"""


def _progress_script(complete):
    # Keep the previous script byte-identical on older signed tours.
    matched = "matching replays" if complete else "matching previews"
    stop = "Proposed stop" if complete else "Preview stop"
    detail = r"""
    if (s.samples != null) {
      add(box,"p",num(s.samples)+" measurements reused on "+num(record.preview.polls.length)+" recorded polls");
      if (s.stopPoll != null) add(box,"p","Proposed stop at poll "+num(s.stopPoll));
    }""" if complete else ""
    return r"""
const stepProgress = new Map(viewData.progress.rows.map(r => [r.id, r.steps]));
const progressStates = {
  short:["Too little time", "preserved"], same:["Same decision", "preserved"],
  stop:["Earlier stop", "alert"], later:["Still running", "intended"],
  open:["Unresolved", "unknown"], blocked:["Blocked", "unknown"]
};
{
  const s = viewData.progress.summary;
  const panel = document.createElement("section");
  panel.id = "progress";
  panel.setAttribute("aria-label","Stall decisions");
  el("filters").before(panel);
  const line = add(panel,"div",null,"line");
  add(line,"strong","Could the runner have stopped a step earlier?");
  add(line,"small",num(s.changedSteps)+" changed thresholds · "+num(s.matched)+" """ + matched + r"""");
  const counts = add(panel,"div",null,"counts");
  for (const [state,[label,tone]] of Object.entries(progressStates)) {
    const box = add(counts,"div",null,tone);
    add(box,"b",num(s[state]));
    add(box,"span",label);
  }
  add(panel,"p","A stall needs a sample past the threshold and a full window without progress. " +
    "Even a quiet step can run out of time for that check. Matching previews replay the runner’s observations.");
  add(panel,"p","A preview sends no signals. A changed or unresolved stop can leave later steps blocked. " +
    "These checks cannot predict cancellation or a job result.");
  const actions = add(panel,"div",null,"actions");
  for (const [id,label,target] of [["firstStop","First earlier stop",s.firstStop],["firstOpen","First unresolved step",s.firstOpen]]) {
    const button = add(actions,"button",label+" →");
    button.id = id;
    button.disabled = !target;
    button.onclick = () => {
      search.value = "";
      filter = "total";
      refresh(target);
      el("job").focus();
    };
  }
}
const seconds = n => Number.isFinite(n) ? n+" s" : "Unavailable";
function showSamples(box, title, trace) {
  if (!trace) return;
  if (trace.truncated) {
    add(box,"p",title+" · Incomplete journal");
    return;
  }
  const samples = trace.samples;
  const detail = section(box,title+" · "+num(samples.length)+(samples.length === 1 ? " sample" : " samples"));
  add(detail,"p",trace.lastPoll == null ? "No poll recorded" : "Last poll at "+seconds(trace.lastPoll));
  if (!samples.length) return;
  let built = false;
  detail.ontoggle = () => {
    if (!detail.open || built) return;
    built = true;
    const scroll = add(detail,"div",null,"samples");
    scroll.tabIndex = 0;
    const table = add(scroll,"table");
    table.setAttribute("aria-label",title);
    const headings = add(add(table,"thead"),"tr");
    for (const h of ["Elapsed (s)","CPU (s)","Log bytes"]) add(headings,"th",h).scope = "col";
    const body = add(table,"tbody");
    for (const sample of samples) {
      const tr = add(body,"tr");
      for (const value of sample) add(tr,"td",value ?? "Unknown");
    }
  };
}
function showProgress(panel, row) {
  const steps = stepProgress.get(row.id);
  if (!steps) return;
  const records = new Map(row.evidence.steps.map(s => [s.index,s]));
  for (const s of steps) {
    const record = records.get(s.index);
    const [label,tone] = progressStates[s.state];
    const box = add(panel,"div",null,"notice step-progress "+tone);
    add(box,"strong","Step "+s.index+" · "+label);
    add(box,"p",s.reason);
    const live = s.originalStop ? s.originalStop+" at "+seconds(s.lastPoll) :
      record.journal && !record.journal.truncated ? "No timeout stop" : "Unavailable";
    fields(box,{"Threshold":seconds(s.before)+" → "+seconds(s.after), "Step elapsed":seconds(s.wall),
      "Stall window":seconds(s.stall), "Last live poll":seconds(s.lastPoll), "Live stop":live,
      """ + json.dumps(stop) + r""":s.at != null ? seconds(s.at) : ["same","later"].includes(s.state) ? "None through the last poll" : "—"});""" + detail + r"""
    showSamples(box,"Live observations",record.journal);
    if (record.preview)
      showSamples(box,"Preview at "+seconds(record.preview.timeout),record.preview.journal);
  }
}
"""


FOLLOWUP = r"""
function subsequent(host, select, f) {
  const s = f.summary;
  const box = add(host,"section",null,"notice "+(f.ok ? "intended" : "alert"));
  box.setAttribute("aria-label","Subsequent collection");
  const heading = add(box,"div",null,"line");
  add(heading,"strong","Subsequent collection · Attempt "+f.attempt+" · "+(f.ok ? "Check passed" : "Check did not pass"));
  add(heading,"span","Distinct inputs from conflicts · "+num(f.observed)+" of "+num(f.groups.length)+" observed on new jobs");
  if (f.unmet) {
    if (f.requireAll) add(box,"p","Every job in the collection must match the selected runner.");
    if (f.selectedJob) add(box,"p","Required job · "+f.selectedJob);
    for (const reason of f.unmet) add(box,"p",reason);
  }
  const result = add(box,"div");
  result.setAttribute("aria-live","polite");
  const pending = f.groups.find(g => !g.matches.length);
  function showFollowup() {
    const row = repair.rows[select ? select.selectedIndex : 0];
    result.replaceChildren();
    const group = f.groups.find(g => g.original.includes(row.job));
    if (group) {
      const matched = group.matches.length;
      const line = add(result,"div",null,"line");
      add(line,"code",group.typedInput+" → "+group.expected);
      add(line,"span",matched ? "Same input and answer" : "Open · No matching new receipt","tag "+(matched ? "preserved" : "unknown"));
      for (const m of group.matches) {
        const detail = section(result,"New job · "+m.job+" · "+m.decision);
        fields(detail,{"Job status reported":m.status, "Runner commit":m.runnerCommit,
          "Runner digest":m.runnerDigest, "Receipt SHA-256":m.receiptSha256});
      }
    } else add(result,"p","This receipt was already consistent. Only conflicts need new examples here.");
    if (select && pending && pending !== group) {
      const jump = add(result,"button","Show first open input →");
      jump.onclick = () => {
        select.selectedIndex = repair.rows.findIndex(r => r.job === pending.original[0]);
        select.dispatchEvent(new Event("change"));
        select.focus();
      };
    }
  }
  showFollowup();
  add(box,"p",num(f.added)+(f.added===1?" new job":" new jobs")+" · Earlier checked receipts retained "+num(f.retained)+
    " of "+num(f.prior)+" · Conflicts "+num(s.conflict)+" · Source gaps "+num(s.sourceGaps));
  const record = section(box,"Collection and audit digests");
  if (f.missing.length) add(record,"p","First missing or changed receipt · "+f.missing[0]);
  fields(record,{"Collection commit":f.revision, "Collection SHA-256":f.collectionSha256, "Audit SHA-256":f.auditSha256,
    "Checked against Git":f.sourceChecked ? "Yes" : "No · Offline comparison",
    "Jobs":num(s.matched)+" matched of "+num(s.total)+" · "+num(s.outside)+" other versions · "+num(s.unknown)+" unknown"});
  add(box,"p","This separate pinned collection is outside the signed review. A match on another job leaves the original outcome open. Worker execution is not independently verified.");
  return showFollowup;
}
const later = viewData.followup;
if (later.previous) {
  el("coverage").textContent = "1 baseline job · 8 jobs in all";
  const intro = document.createElement("section");
  intro.className = "notice intended";
  el("repair").before(intro);
  add(intro,"strong","Offline example · Disposable worker jobs");
  add(intro,"p","A test took 1.60 times its estimate. All three drafts add the requested warning. Later jobs exposed two limits set to 60 seconds by mistake.");
  const nav = add(intro,"div",null,"line");
  const actions = add(nav,"div",null,"actions");
  for (const a of observation.attempts) {
    const label = ["Original edit","Budget fix","Both fixes"][a.number-1];
    const button = add(actions,"button",a.number+" · "+label);
    button.disabled = a.number === observation.selected;
    button.onclick = () => { location.hash = "attempt-"+a.number; };
  }
  add(nav,"small",observation.selected === later.attempt ?
    "Choose After 8 jobs below to see the missing step." : "Choose Both fixes to check the new jobs.");
}
if (later.attempt === observation.selected) {
  const select = el("repair").querySelector("select");
  const host = add(el("repair"),"div");
  host.id = "followup";
  const choices = later.previous ? [later.previous, later] : [later];
  const buttons = [];
  const controls = add(host,"div",null,"actions");
  const content = add(host,"div");
  content.setAttribute("aria-live","polite");
  let refreshReceipt;
  function showCollection(f) {
    for (const [index,button] of buttons.entries()) {
      button.disabled = f === choices[index];
      button.setAttribute("aria-pressed",button.disabled);
    }
    content.replaceChildren();
    refreshReceipt = subsequent(content,select,f);
  }
  if (later.previous) {
    for (const f of choices) {
      const button = add(controls,"button","After "+f.summary.total+" jobs");
      button.onclick = () => showCollection(f);
      buttons.push(button);
    }
    const missing = later.previous.groups.find(g => !g.matches.length);
    if (select && missing) {
      select.selectedIndex = repair.rows.findIndex(r => r.job === missing.original[0]);
      select.dispatchEvent(new Event("change"));
    }
  }
  if (select) select.addEventListener("change",() => refreshReceipt());
  showCollection(choices[0]);
}
"""

CLAIMS = r"""
const questionsByJob = new Map();
function goToJob(id) {
  filter = "total";
  search.value = "";
  refresh(id);
  el("job").focus();
}
{
  const {summary:s,paths,evidenceSha256} = viewData.claims;
  const box = document.createElement("section");
  box.id = "questions";
  box.className = "notice " + (s.available===s.linked ? "preserved" : "alert");
  el("filters").before(box);
  add(box,"strong",num(s.available)+" of "+num(s.linked)+" linked JVM observations retained");
  add(box,"div",num(s.blocked)+" blocked · "+num(s.blockedRefutations)+" refutations blocked · "+
      num(s.unknown)+" unknown across "+num(s.total)+" questions");
  add(box,"small","This comparison holds other inputs fixed. All verdicts describe the historical execution.");
  const actions = add(box,"div",null,"actions");
  for (const q of paths) for (const w of q.workers) {
    if (!questionsByJob.has(w.job)) questionsByJob.set(w.job,[]);
    questionsByJob.get(w.job).push(q);
  }
  for (const [label,predicate] of [
    ["Blocked refutation",q=>q.state==="blocked" && q.verdict==="refuted"],
    ["First blocked question",q=>q.state==="blocked"],
    ["Retained example",q=>q.state==="available"]
  ]) {
    const q = paths.find(predicate);
    if (!q) continue;
    const w = q.workers.find(w=>byId.get(w.job).open) ?? q.workers[0];
    add(actions,"button",label+" →").onclick=()=>goToJob(w.job);
  }
  add(el("identity"),"small","Question evidence SHA-256");
  add(el("identity"),"code",evidenceSha256,"source");
}
function showQuestions(panel,row) {
  const paths = questionsByJob.get(row.id);
  if (!paths) return;
  const group = add(panel,"div");
  add(group,"h3",num(paths.length)+" linked JVM "+(paths.length===1?"question":"questions"));
  for (const q of paths) {
    const [,,owner,repo,number] = q.case.split("/");
    const d=add(group,"details");
    add(d,"summary",owner+"/"+repo+" #"+number+" · "+q.id+" · "+q.verdict+" · "+q.state);
    add(d,"p",q.statement);
    for (const w of q.workers) {
      const step = byId.get(w.job);
      const state = step.open?"changed":step.recordedRequest?"same request":"unknown";
      const label = w.role+" · "+state;
      if (row.id === w.job) add(d,"strong",label+" · selected");
      else add(d,"button",label+" →").onclick=()=>goToJob(w.job);
      add(d,"code",w.job,"source");
    }
    add(d,"code",q.case+"/review.json","source");
    add(d,"code",q.reviewSha256,"source");
  }
}
"""
