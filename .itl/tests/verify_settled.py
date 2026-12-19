"""Check the diagnostic 26 frequencies against the planned lookups and original attempts."""
from pathlib import Path
import sys
import tomllib

ITL = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ITL.parent / "engine/python"), str(ITL / "projects/java/python")]
import project_pool
from itl_inference import decode, require
from itl_questions import evaluate


def check(h, spec, arm, flagged):
    # Use the scheduled task and the response recorded on the attempt. The catalog
    # reads separate derived slots, even for decisions that were never attempted.
    trial = project_pool.pool_status.trial
    roster, excluded = [], []
    for wave, tasks in enumerate(trial.schedule(status=True)):
        for i, task in enumerate(tasks):
            if task["item"] == "diagnostic-26":
                roster.append(f"{wave}-{i}-ask")
            for side in trial.ARMS:
                if task["item"] != "diagnostic-26" or side != arm:
                    excluded.append(f"reading/{wave}-{i}-{side}")
    result = evaluate(h, spec, {})
    require(len(roster) == 12 and roster == spec["roster"] == result["roster"], "wrong planned population")
    require(result["excluded"] == excluded and not result["unknown"] and not result["outside"],
            "wrong reading selection")
    frequencies, gaps = {}, []
    for case in roster:
        key = case.removesuffix("ask") + arm
        row = result["cases"][case]
        record, = row["records"]
        require(record["id"] == "reading/" + key, f"wrong citation at {case}")
        if key not in h:
            gaps.append(case)
            require(h[case]["facts"]["error"] == "timeout" and row["state"] == "unresolved"
                    and record["gap"] == "timeout" and "timeout" in row["reason"], f"wrong gap at {case}")
            continue
        value = h[key]["facts"]["answer"]["parent"]
        context = record["context"]
        require(context["seen"] == h[key]["facts"]["answer"]["seen"]
                and context["attached"] == h[key]["facts"]["attached"], f"wrong context at {case}")
        frequencies.setdefault(value, []).append(case)
        state = "expected" if value in spec["expected"] else "unexpected"
        require(row["value"] == record["value"] == value and row["state"] == state, f"wrong result at {case}")
    require(gaps == result["unresolved_ids"] == [f"{wave}-3-ask" for wave in range(2, 6)], "changed gaps")
    require(result["unexpected_ids"] == flagged and result["counts"] == dict(
        expected=8 - len(flagged), unexpected=len(flagged), unresolved=4), "wrong review flags")
    require({d["value"]: d["ids"] for d in result["distribution"] if d["count"]} == frequencies,
            "different outcome memberships")
    for d in result["distribution"]:
        require(d["count"] == len(d["ids"]) and d["expected"] == (d["value"] in spec["expected"]),
                "wrong outcome summary")


def verify():
    h = project_pool.project()
    folder = ITL / "projects/java"
    settings = tomllib.loads((ITL / "project.toml").read_text())["projects"]["java"]
    require(h.revision == settings["sha256"] and h.export() == (folder / "fixtures" / settings["fixture"]).read_bytes(),
            "Pool fixture differs from public sources")
    spec = decode((folder / "questions/settled.json").read_bytes())
    primary = h["primary-1"]["facts"]
    require(h["diagnostic-26"]["facts"]["outside"] is False, "changed diagnostic observation")
    require(primary["complete"] is False and primary["disposition"] == "open", "changed registered search")
    require(spec["expected"] == ["open", "unknown"] and h["0-2-status"]["facts"]["answer"]["parent"] == "unknown"
            and h["3-2-status"]["facts"]["answer"]["parent"] == "established", "changed counterexample")
    check(h, spec, "status", ["3-2-ask"])
    check(h, dict(spec, expected=["open"]), "status", ["0-2-ask", "3-2-ask"])
    q = spec["question"]
    for arm in ("selected", "repeat"):
        check(h, dict(spec, question=dict(q, where=dict(q["where"], arm=arm))), arm, [])
    print("Diagnostic 26 · 12 planned, 4 timeouts, 1 established at 3-2-ask, 1 explicit unknown at 0-2-ask")


if __name__ == "__main__":
    verify()
