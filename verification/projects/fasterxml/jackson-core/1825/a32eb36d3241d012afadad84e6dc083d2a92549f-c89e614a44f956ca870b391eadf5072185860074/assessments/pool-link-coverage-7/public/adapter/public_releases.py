"""Measure the two serial controls and check the original fixed release frames from public entry in a job."""
from collections import deque
from copy import deepcopy
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
CASE = HERE.parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("llm-dlc/tools", "examples/tools", "lib/python")]
import case_helpers
import project_exchange_entry as audit
from project_environment import admission
from project_evidence import digest, load, registered_plan, route_task, within, work_key, write
from project_frame_transfer import require
from project_review import paired_claims
from project_worker import run_public
from targets import exchange_entry, public_comparison


def materialize(rows, stacks):
    """Track each actor's prefix alongside the actual saved frames from the original suffix."""
    start = "-/0/0/"
    steps = (len(stacks)-1,) * 2
    root = (0, 0, start)
    def key(n):
        return f"{n[0]},{n[1]}|{n[2]}"
    todo = deque([root])
    product = {}
    while todo:
        node = todo.popleft()
        if key(node) in product:
            continue
        left, right, tail = node
        retained = rows[tail]
        state = deepcopy(retained["state"])
        for i, prep in enumerate((left, right)):
            if prep < steps[i]:
                pc, operands = stacks[prep]
                state["frames"][i] = [["release", pc, ["r", audit.TOP], operands]]
            elif int(tail.split("/")[i+1]) < 2:
                state["frames"][i][0][2][1] = audit.TOP
        moves = dict(exchange_entry.labelled_steps(node, steps, retained["next"]))
        product[key(node)] = {"state": state, "next": {actor: key(to) for actor, to in moves.items()}}
        todo.extend(moves.values())
    edges = {k: v["next"] for k,v in rows.items()}
    counts = exchange_entry.count_orders(edges, start, steps, endpoints={k for k,v in edges.items() if not v})
    counts["firstExchangeAndEndpointOrder"] = {k.split("/")[0]+"/"+k.split("/")[3]: n
                                               for k,n in counts.pop("terminalOrders").items()}
    return product, counts


def observe_fields(work, out, jdk, execution, coords, original, old):
    order = execution["classpath"]["pins"]["fix"]
    require(order == [{k:v[k] for k in ("file","sha256")} for v in coords["launchOrder"]["fix"]],
            "different fixed archive or dependency order")
    archives = [work / "classpath" / item["file"] for item in order]
    require(all(digest(f.read_bytes()) == x["sha256"] for f,x in zip(archives, order)), "different class path bytes")
    compiled = work / "field-caller"
    compiled.mkdir()
    cp = os.pathsep.join(map(str, archives))
    fixture = CASE / "public/caller/PoolFixture.java"
    subprocess.run([jdk / "bin/javac", "-proc:none", "-cp", cp, "-d", compiled, fixture, HERE / "ReleaseCoordinates.java"],
                   check=True)
    expected_pool = old["domain"]["classesInFix"]["PoolFixture$Pool.class"]
    require(digest((compiled / "PoolFixture$Pool.class").read_bytes()) == expected_pool, "different recording fixture")
    output = subprocess.check_output([jdk / "bin/java", "-cp", cp + os.pathsep + str(compiled),
                                      "ReleaseCoordinates", archives[0]])
    (out / "release-coordinates.txt").write_bytes(output)
    audit.coordinates(output, digest(original), coords)


def main(key, seal):
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    qfile = within(CASE, plan["route"]["frameQuestion"])
    q = load(qfile)
    require(digest(qfile.read_bytes()) == seal and work_key(ROOT, CASE) == key, "different registration or caller")
    handoff = json.loads(audit.pinned(ROOT, q["handoff"]))
    require(audit.pinned(ROOT, q["plan"]) == (CASE / "plan.json").read_bytes()
            and q["domain"] == plan["registration"]["publicReleaseEntry"]
            and q["revisions"] == plan["revisions"] == handoff["revisions"]
            and digest((ROOT / handoff["lock"]).read_bytes()) == handoff["lockSha256"], "different domain, pair or input lock")
    gate = admission(ROOT, pair, plan, handoff)
    task = route_task(plan, handoff)
    require(not gate["blocked"] and gate["eligible"] == [c["id"] for c in plan["claims"]]
            and os.environ["ITL_READINESS_KEY"] == task["receiptKey"], "role, control or artifact withheld")
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    execution = {"schema": "project-execution/v1", "job": job, "url": pair["url"], "revisions": q["revisions"],
                 "planSha256": q["plan"]["sha256"], "handoffSha256": q["handoff"]["sha256"], "roleAdmission": gate, "rows": []}
    operation = "Replay the original compiled suffix and its complete labelled relation"
    try:
        tails, original, old, coords, previous_counts = audit.predecessor(ROOT, plan, handoff, q)
        jdk = Path(handoff["jdk"]["path"]).expanduser()
        os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            operation = "Bind and qualify the two serial public controls on both original deployments"
            run_public(plan, handoff, task, CASE / "public", out, work, execution)
            measure = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py")
            measure.trace(CASE, work / "classpath", load(out / "runtime.json"), jdk, out, work)
            result = out / "change-plan/result.json"
            if not result.exists():
                raise ValueError(load(out / "change-plan/first-stop.json")["diagnostic"])
            observed = load(out / "observations.json")
            answers = paired_claims(ROOT, result, CASE, plan, execution, observed)
            require(set(answers) == {"q3", "q4"} and all(a["status"] == "established" for a in answers.values())
                    and public_comparison.jar_classes(work / "client.jar") ==
                    {n:h for n,h in observed["deployments"]["pins"]["callerClasses"].items() if n != "UpgradeObservation.class"},
                    "missing original control or different caller bytes")
            operation = "Observe the fixed receiver's actual final fields, handle and array coordinates in its loader"
            observe_fields(work, out, jdk, execution, coords, original, old)
        operation = "Bind each public stack to the actual clearing exchange and check every enabled peer step"
        stacks, faults = audit.prefix_binding(original, old, q)
        cases, coverage = {}, {}
        for cell, rows in tails.items():
            cases[cell], coverage[cell] = materialize(rows, stacks)
            require(coverage[cell] == audit.account(None if cell == "empty" else cell, cases[cell]),
                    "executor and independent prefix equations differ for " + cell)
        faults.update(audit.rejected_graphs(cases))
        graph_name = "public-release-prefixes.json.gz"
        graph = json.dumps(cases, separators=(",", ":"), sort_keys=True).encode()
        (out / graph_name).write_bytes(gzip.compress(graph, mtime=0))
        public_ref = str(out.relative_to(CASE) / "release-from-entry.json")
        packet = {"schema": audit.PROFILE, "job": job, "workKey": key, "sourceCommit": os.environ["VERIFY_SOURCE_COMMIT"],
                  "planSha256": q["plan"]["sha256"], "questionSha256": seal, "revisions": q["revisions"],
                  "claims": q["claims"], "scope": q["scope"], "subject": q["subject"], "domain": q["domain"],
                  "roles": q["roles"], "implementationSides": ["fix"], "controls": q["control"],
                  "coverage": coverage, "suffixCoverage": previous_counts, "refused": faults, "operandStacks": stacks,
                  "overlapWitness": {a: ("6,0|L/1/0/" if a == "L" else "0,6|R/0/1/") for a in "LR"},
                  "outputs": {n:digest((out / n).read_bytes()) for n in (graph_name, "release-coordinates.txt")},
                  "firstOutside": q["firstOutside"], "wholeCaller": "open", "publicEntry": q["publicEntry"],
                  "javaScheduleDenominator": None}
        write(out / "release-from-entry.json", packet)
        for ident in q["claims"].values():
            execution["rows"].extend([
                {"claim": ident, "side":"fix", "kind":"conditional compiled interval", "receipt":public_ref,
                 "conditionalTransfer":{"status":"established", "scope":q["scope"], "receipt":public_ref}},
                {"claim": ident, "side":"parent", "kind":"outside repaired interval",
                 "blocker":"This compiled claim is registered only on the repaired implementation."}])
        history = "history-scope.json"
        write(out / history, {"open":q["openHistories"],"firstReceipts":plan["registration"]["finiteCallerEvidence"],
                              "wholeCaller":q["publicEntry"],"revisions":q["revisions"]})
        for ident, reason in q["openHistories"].items():
            execution["rows"].extend({"claim":ident,"side":side,"kind":"open","blocker":reason,
                                      "receipt":str(out.relative_to(CASE) / history)} for side in q["revisions"])
    except Exception as exc:
        execution["blocker"] = operation + ". " + str(exc)
        write(out / "first-stop.json", {"operation":operation,"diagnostic":str(exc)})
        raise
    finally:
        write(out / "execution.json", execution)


if __name__ == "__main__":
    main(*sys.argv[1:])
