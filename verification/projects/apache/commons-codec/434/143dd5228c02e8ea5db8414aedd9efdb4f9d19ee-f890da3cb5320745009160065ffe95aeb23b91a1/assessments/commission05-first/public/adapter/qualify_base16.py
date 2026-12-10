"""Qualify the frozen Base16 histories against an independent replay on the same two JARs."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import case_helpers
import project_environment
import project_evidence as evidence
import project_worker

FOLLOW = ROOT / "verification/experiments/java-pr-fast-follow"
SIDES = ("parent", "fix")


def oracle(side, value):
    symbols = b"1023456789ABCD" + bytes((254, 255))
    high, low = divmod(value, 16)
    if side == "fix":
        result = str(value)
    elif high >= 14 or low >= 14:
        result = "IAE"
    else:
        parent_digits = (1, 0, *range(2, 14))
        result = str(16 * parent_digits[high] + parent_digits[low])
    return f"{value}:{symbols[high]},{symbols[low]}:{result}"


def qualify_population(work, cache, runtime, jdk, out, record, plan):
    """Keep all actual lines and the first deviation, even if the aggregate counts agree."""
    caller = work / "classes/PublicCaller.class"
    compiled = evidence.digest(caller.read_bytes())
    claim = next(row for row in plan["claims"] if row["id"] == "B16.4")
    results = {}
    for side in SIDES:
        if compiled != claim["preparedClasses"][side]["PublicCaller"]:
            raise ValueError("the change-plan client differs from the registered public caller on " + side)
        order = runtime["deployments"]["pins"]["classpath"][side]
        cp = os.pathsep.join(map(str, [caller.parent, *(cache / entry for entry in order)]))
        path = out / f"ordered-pairs-{side}.txt"
        replay = subprocess.run([jdk / "bin/java", "-XX:-UsePerfData", "-Xmx128m", "-cp", cp,
                                 "PublicCaller", path], check=True, capture_output=True, text=True, timeout=30)
        actual = path.read_bytes()
        rows = actual.decode("ascii").splitlines()
        first = None
        for value in range(max(256, len(rows))):
            expected = oracle(side, value) if value < 256 else None
            observed = rows[value] if value < len(rows) else None
            if expected != observed:
                first = {"input": value, "predicted": expected, "observed": observed}
                break
        observed = next(row["outcome"] for row in record["rows"]
                        if row["claim"] == claim["id"] and row["side"] == side)
        sha = hashlib.sha256(actual).hexdigest()
        summary = replay.stdout.strip()
        results[side] = {"file": path.name, "sha256": sha, "rows": len(rows), "finalLF": actual.endswith(b"\n"),
                         "firstDisagreement": first, "summary": summary, "independentReadback": observed,
                         "sameReadback": observed == {"return": summary} and summary.endswith("/" + sha),
                         "matchesPopulation": first is None and actual.endswith(b"\n")
                                              and claim["expected"][side] == {"return": summary},
                         "callerClassSha256": compiled}
    evidence.write(out / "ordered-pair-check.json", results)
    if not all(side["sameReadback"] for side in results.values()):
        raise ValueError("ordered-pair replay differs from the separately collected public readback")


def main():
    pair = evidence.load(CASE / "comparison.json")
    plan = evidence.registered_plan(CASE, pair)
    handoff = evidence.load(CASE / "handoff.json")
    if (evidence.work_key(ROOT, CASE) != sys.argv[1] or CASE != ROOT / project_worker.folder(pair)
            or handoff["url"] != plan["url"] or handoff["revisions"] != plan["revisions"]):
        raise ValueError("the committed comparison, executable inputs or readiness handoff changed")
    for name, pinned in plan["pairedQualification"]["tools"].items():
        if evidence.digest((ROOT / name).read_bytes()) != pinned:
            raise ValueError("the registered qualification tool changed: " + name)
    task = evidence.route_task(plan, handoff)
    if not task or os.environ["ITL_READINESS_KEY"] != task["receiptKey"]:
        raise ValueError("the qualification needs the original landed-tests receipt")
    gate = project_environment.admission(ROOT, pair, plan, handoff)
    if gate["blocked"] or "checker" not in gate["prepared"]:
        raise ValueError("the role preflight withheld a required environment: " + str(gate["roleStops"]))
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    record = {"schema": "project-execution/v1", "url": pair["url"], "revisions": plan["revisions"], "job": job,
              "planSha256": evidence.digest((CASE / "plan.json").read_bytes()), "roleAdmission": gate,
              "handoffSha256": evidence.digest((CASE / "handoff.json").read_bytes()), "rows": []}
    operation = "bind and observe the registered public Base16 histories"
    try:
        with tempfile.TemporaryDirectory(prefix="base16-pair-") as tmp:
            work = Path(tmp)
            project_worker.run_public(plan, handoff, task, PUBLIC, out, work, record)
            cache = work / "classpath"
            runtime = evidence.load(out / "runtime.json")
            if runtime["sha256"] != evidence.pinned_runtime(ROOT, plan)["sha256"]:
                raise ValueError("the paired comparison requires both whole JARs at their registered digests")
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            paired = work / "paired"
            paired.mkdir()
            operation = "qualify each registered return value on the original parent and landed classpaths"
            trace = case_helpers.load(FOLLOW / "measure.py").trace
            trace(CASE, cache, runtime, jdk, out, paired)
            report = out / "change-plan/result.json"
            if not report.is_file() or evidence.load(report).get("executionState") != "complete":
                raise ValueError("inspect the change-plan result and first-stop receipt for the operation that stopped")
            operation = "compare every ordered wire and unsigned readback with the positional oracle"
            qualify_population(paired, cache, runtime, jdk, out, record, plan)
    except Exception as exc:
        record["blocker"] = f"{operation}: {exc}"
        evidence.write(out / "first-stop.json", {"operation": operation, "reason": str(exc)})
        raise
    finally:
        evidence.write(out / "execution.json", record)


if __name__ == "__main__":
    main()
