"""Select the commission's identities from the saved Stage 1 export, without running a census."""
from pathlib import Path
import hashlib
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / d) for d in ("llm-dlc/tools", "verification", "examples/tools")]
import backlog_links
import layout
from targets import sidecar, workflow

BASE = "96e43184109553ea094091d70faa9b8376dfa4d1"
NAME = HERE.name
INDEX = ROOT / "llm-dlc/loops" / (NAME + "-roster.json")
REPORT = Path.home() / ".cache/in-the-loop/review-tmp/proof-backlog-baseline.json"
SHA = "1fab262dfac540fbb52ff94e524382cc9390e82e9a7902408f440ea962872ce5"
PROJECT = dict(R01="fasterxml/jackson-core/1698", R02="fasterxml/jackson-core/1772",
               S01="apache/commons-lang/1749", S02="apache/commons-collections/704",
               S03="apache/commons-io/932", S08="apache/commons-lang/1733",
               S09="apache/commons-lang/1718", S10="apache/commons-lang/1758",
               S11="aeron-io/agrona/385", S12="spring-projects/spring-boot/52557")
NUMBER = dict(R03="305", R04="306", R05="341", G01="105", G02="375", G03="650", G04="337",
              S04="541", S05="542", S06="551", S07="549")
TASKS = dict(R03="preservation finite-outcome-before finite-outcome-after mutant-preservation",
             R04="preservation mutant-preservation", R05="eof-separate",
             G01="confined-change regression fix-property-before fix-property",
             G02="precise-parent precise-landed preserved-parent preserved-landed",
             G03="cells wrong-array weak",
             G04="fill-any-length caller-any-length caller-extra-any-length")
NESTED = {"R02": "empty-builder-registered", "S11": "backlog-13-v1"}
WHY = dict(R01="Test reference-array support at BufferRecycler on the separate commissioned gate. Leave the held batch and original review untouched.",
           R02="Revisit JDK range checking on the empty receiver. The parent only needs JVM replay.",
           R03="Recheck the interface input and class initialization in distinct closures.",
           R04="Check nullable strings and separate release classpaths.",
           R05="Check the original second EOF predicate before considering the separate-decoder residual.")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(p):
    return json.loads(Path(p).read_bytes())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def saved(p):
    return dict(path=str(p.relative_to(ROOT)), sha256=sha(p))


def collected(job, digest):
    path = layout.find_result(ROOT, job) / "result.json"
    r = read(path)
    require(r["id"] == job and sha(path) == digest, job)
    return dict(job=job, receipt=saved(path), status=r["status"], revision=r["sourceCommit"],
                wallSeconds=r.get("wallSeconds"), peakBytes=r.get("usage", {}).get("peakMemoryBytes"))


def history(r):
    fields = ("id", "source", "claim", "entry", "role", "disposition", "reason", "open",
              "blocker", "inputsKey", "formal", "finite", "route", "beforeHold", "protections",
              "evidenceClass", "retry", "priorOwner", "candidates", "evidence", "deployments")
    old = {k: r[k] for k in fields if r.get(k) is not None}
    if "sides" in r:
        old["sides"] = {s: {k: x[k] for k in ("kind", "conclusion", "receipt", "checkerBlocker") if k in x}
                        for s, x in r["sides"].items()}
    if r.get("history"):
        old["attempts"] = [{k: x[k] for k in ("path", "execution", "conclusion", "claimKey", "firstBlocker")
                            if k in x} for x in r["history"]]
    if r.get("results"):
        old["evidenceGrades"] = [{k: x[k] for k in ("method", "status", "scope", "source", "record")
                                  if k in x} for x in r["results"]]
    return old


def project(card, rows, holds):
    pair, = (ROOT / "verification/projects" / PROJECT[card]).glob("*-*/comparison.json")
    directory = pair.parent
    if card in NESTED:
        directory = directory / "assessments" / NESTED[card]
    rel = str(directory.relative_to(ROOT))
    selected = [r for r in rows if r["source"] == rel + "/review.json"]
    pair, plan, review, setup, deploy = (read(directory / (n+".json")) for n in
                                         ("comparison", "plan", "review", "handoff", "original-deployment"))
    pins = dict(parent=pair["before"], fix=pair["after"])
    require(selected and all(x["revisions"] == pins for x in [plan, review, setup, deploy, *selected]), card)
    require({x["claim"] for x in selected} == {x["id"] for x in review["claims"]}, rel)
    require(sha(ROOT/setup["lock"]) == setup["lockSha256"] == deploy["inputLockSha256"], setup["lock"])
    require(read(ROOT/setup["lock"])["state"] == "pinned", card)
    applicable = [h for h in holds if h["folder"] == rel or
                  (h["scope"] == "comparison" and h["url"] == pair["url"] and h["revisions"] == pins)]
    require(not applicable or (card == "R01" and all(h["scope"] == "assessment" for h in applicable)), str(applicable))
    tasks = []
    for t in setup["tasks"]:
        require(Path(t["receipt"]).stem == t["receiptKey"] and t["jobStatus"] == "passed", rel)
        tasks.append(dict(task=t["task"], level=t["level"], readiness=saved(ROOT/t["receipt"]),
                          testsBothSides=t.get("testsExecuted"), **collected(t["job"], t["jobReceiptSha256"])))
    require(deploy["readiness"] in [Path(t["readiness"]["path"]).stem for t in tasks], rel)
    return dict(url=pair["url"], pins=pins, kind=pair["kind"], predecessor=rel,
                originalAssessment=pair.get("assessment", "original"), protections=applicable,
                setup=dict(decision={"parent": "reused", "fix": "reused"}, tasks=tasks,
                           lock=saved(ROOT/setup["lock"]), jdk=deploy["jdk"],
                           deployment=saved(directory/"original-deployment.json"),
                           limit={"R01": "Reconstructed 2.18 BOM 51eb4657b141. Use the locked gate.",
                                  "R02": "Reconstructed 3.3 BOM 204a5f43292d. Empty builder only.",
                                  "S11": "Resolution artifacts only. Both later UnsafeApi builds differ."}.get(card)),
                historical=[history(r) for r in selected],
                imported=[collected(a["job"], a["receiptSha256"]) for a in review["attempts"]],
                bindings=[saved(p) for p in sorted(directory.glob("public/**/*")) if p.is_file()]
                         + [saved(directory / name) for name in ("comparison.json", "plan.json", "review.json", "handoff.json")])


def numbered(card, rows):
    n = NUMBER[card]
    folder, = (ROOT / "examples").glob(n + "-*")
    selected = [r for r in rows if r.get("example") == n and
                (card.startswith("S") or r["claim"] in TASKS[card].split() or card == "G04")]
    require(selected, card)
    if card.startswith("S"):
        runtime = read(folder / "runtime.json")
        cache = Path.home() / ".cache/in-the-loop" / runtime["cache"]
        require(all(sha(cache/p) == h for p, h in runtime["sha256"].items()), card)
        require(sha(Path.home()/".sdkman/candidates/java"/runtime["jdk"]/"release") == runtime["jdkReleaseSha256"], card)
        pins = selected[0]["revisions"]
        setup = dict(decision={"parent": "reused", "fix": "reused"}, jdk=runtime["jdk"],
                     deployment=saved(folder/"runtime.json"), testsBothSides=None,
                     limit="2026-11-26 shell builds verified by digest only. No setup job or offline build receipt.")
        assets = [folder / name for name in ("comparison.json", "runtime.json", "caller/PublicCaller.java", "observations.json")]
        kind = "public comparison"
    else:
        example = read(folder / "example.json")
        target = sidecar.load(folder, example)
        for r in selected:
            plan = workflow.plan_task(folder, example, target, r["claim"])
            require(workflow.inputs_key(plan) == r["inputsKey"], r["id"])
        pins = {s: r.get("commit", r.get("fixture", r.get("mutant"))) for s, r in target["history"]["revisions"].items()}
        if card == "R05":
            pins = {"separate": pins["separate"]}
        kind = target["preparation"]["route"]
        setup = dict(decision={s: "reuse through target preparation" for s in pins}, jdk=target["preparation"]["jdks"],
                     testsBothSides=None, limit="The job reopens locks and runs the registered controls. No new setup verdict.")
        assets = [folder / "target.json"] + sorted((folder/"claims").glob("*.json"))
    return dict(example=n, pins=pins, kind=kind, predecessor=str(folder.relative_to(ROOT)), setup=setup,
                historical=[history(r) for r in selected], bindings=[saved(p) for p in assets])


def intake(path):
    require(sha(path) == SHA, "Select the archived Stage 1 baseline at 2e151096ba73")
    report = read(path)
    require(report["schema"] == "proof-backlog/v1" and not report["issues"], "incomplete export")
    holds = backlog_links.holds(ROOT)
    positions = []
    for card in sorted({**NUMBER, **PROJECT}, key=lambda k: ("RGS".index(k[0]), k)):
        row = project(card, report["rows"], holds) if card in PROJECT else numbered(card, report["rows"])
        wave = ("A" if card <= "S06" else "B") if card.startswith("S") else None
        positions.append(dict(id=card, stage=3 if wave else 2, wave=wave, owner=NAME,
                              eligibility="independent gate only" if card == "R01" else "eligible",
                              reason=WHY.get(card, "Commissioned regression" if not wave else "New quantified child of the recorded histories"),
                              key="backlog-"+card.lower()+"-v1", tasks=TASKS.get(card, "").split(), **row))
    return dict(campaign=NAME, intakeRevision=BASE, setup=saved(ROOT/"verification/setups"/NAME/"setup-record.json"),
                stage1=dict(report="~/.cache/in-the-loop/review-tmp/proof-backlog-baseline.json", sha256=SHA,
                            exportRevision="2e151096ba73b77a6214228dc468df124801bdbb",
                            landed="fc9826af6940186e6569e3241498938c276f5463",
                            regenerate="python3 llm-dlc/tools/proof_backlog.py --json", issues=[]),
                positions=positions)


if __name__ == "__main__":
    result = intake(Path(sys.argv[1]) if len(sys.argv) == 2 else REPORT)
    print(json.dumps(result, indent=2, ensure_ascii=True))
