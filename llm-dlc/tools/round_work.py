"""Keep the queue's run list separate from the assembly records that can corroborate it."""
import json
from pathlib import Path
import re

from factory_events import fields, key
from proof_line import STAGES
import merge_intake
import rounds


def phase_start(group, row, start, prior):
    from loop_review import phases
    return group.add("assembly", row["start"], "PhaseStarted",
                     dict(**fields(row, "case generation run stage start toolRevision"),
                          startSha256=phases.event_key(start)), prior)


def phase_finish(group, row, started):
    return group.add("assembly", row["finish"], "PhaseFinished",
                     fields(row, "case generation run stage finish"), started)


def observe(group, root, member, membership, receipt, result, at, *, check):
    outcome = result["outcome"]
    effective = outcome.get("effective") or {}
    runs = effective.get("runs") or {}
    if not outcome.get("entry") and not runs:
        return
    if (not result["case"] or not rounds.KEY.fullmatch(outcome["entry"]) or set(runs).difference(STAGES)
            or (runs and (not rounds.SHA256.fullmatch(effective["generation"])
                          or not rounds.SHA.fullmatch(effective["toolRevision"])))):
        raise ValueError("unbound round execution")
    # The admission can name a generator and the terminal outcome its generated brief.
    # Only the results file records that distinction. Its digest also pins the runs,
    # which are outside the narrower seal_of projection.
    data = dict(resultsSha256=receipt, slot=member["slot"], case=result["case"], entry=outcome["entry"],
                **fields(effective, "generation toolRevision"), runs={})
    for field in ("stage", "blocker", "policy"):
        if isinstance(outcome.get(field), str) and rounds.KEY.fullmatch(outcome[field]):
            data[field] = outcome[field]
    for stage in STAGES:
        if stage not in runs:
            continue
        run = runs[stage]
        if (not rounds.KEY.fullmatch(run["run"]) or run["client"] not in rounds.CLIENTS
                or not re.fullmatch(r"[a-zA-Z0-9._/-]+", run["model"])
                or type(run["legs"]) is not int or run["legs"] < 0):
            raise ValueError("invalid phase run")
        data["runs"][stage] = fields(run, "run client model legs")
    work = group.add("round-work", key(receipt, membership), "RoundWorkReported", data, membership, at=at)
    if runs and check:
        check_runs(group, root, member, membership, data, work)


def check_runs(group, root, member, membership, data, work):
    """No plan, handoff or review is needed to check the launch itself."""
    import merge_wave_view
    from loop_review import phases
    case, generation = Path(data["case"]), data["generation"]
    folder = case / "assembly" / generation
    directory = merge_intake.local(root, folder)
    events = {str(folder / p.name): merge_intake.local(root, folder / p.name).read_bytes()
              for p in directory.glob("*.json") if phases.EVENT.fullmatch(str(folder / p.name))}
    records = phases.phase_groups(events)[str(case), generation]
    # The assembly can continue after settlement. An omitted predecessor
    # would change the immutable inputs of a later PhaseStarted.
    stages = [stage for stage in STAGES if (stage, "start") in records]
    if list(data["runs"]) != stages[:len(data["runs"])]:
        raise ValueError("reported runs do not follow the recorded starts")
    prior = membership
    for stage, run in data["runs"].items():
        path, start = records[stage, "start"]
        effort = merge_intake.local(root, folder / f"effort-{stage}.json")
        decision = json.loads(effort.read_bytes())
        launch = merge_wave_view.checked_launch(case, member, generation, path, start, decision)
        merge_wave_view.check_run(case, stage, run, launch)
        if (launch["toolRevision"] != data["toolRevision"]
                or decision["schema"] != "merge-intake-effort/v1"
                or not decision["observation"] == member["mergeIntake"]["observation"] == decision["evidence"]["merge"]
                or phases.invoke(launch["requested"], stage) != launch["invocation"]):
            raise ValueError("different launch for the reported run")
        row = dict(case=str(case), generation=generation, run=run["run"], stage=stage, start=path,
                   toolRevision=start["toolRevision"])
        prior = phase_start(group, row, start, prior)
        if end := records.get((stage, "finish")):
            if any(start[k] != end[1][k] for k in ("producer", "toolRevision", "profile")):
                raise ValueError("unrelated phase finish")
            phase_finish(group, dict(row, finish=end[0]), prior)
        group.add("round-checks", key(work, stage), "RoundRunChecked",
                  dict(stage=stage, effort=launch["invocation"]["effort"], effortSha256=start["intakeEffortSha256"]),
                  work, prior)


def index(by_id):
    """Only an exact work reference, phase and start can carry an invocation check."""
    work, checks, finishes = {}, {}, {}
    for row in by_id.values():
        source, kind, data = row["source"], row["kind"], row["data"]
        if (source, kind) == ("round-work", "RoundWorkReported"):
            membership, = row["inputs"]
            receipt = data["resultsSha256"]
            member = by_id[membership]
            if (row["key"] != key(receipt, membership) or member["source"] != "rounds"
                    or member["kind"] not in ("RoundMemberLinked", "RoundMemberAdmitted")
                    or any(data[k] != member["data"][k] for k in ("slot", "case"))):
                raise ValueError("wrong membership for reported work")
            work[receipt, membership] = dict(data, event=row["id"])
        elif (source, kind) == ("round-checks", "RoundRunChecked"):
            reported, started = row["inputs"]
            if row["key"] != key(reported, data["stage"]):
                raise ValueError("wrong phase for run check")
            checks[reported, data["stage"]] = row, by_id[started]
        elif (source, kind) == ("assembly", "PhaseFinished"):
            started, = row["inputs"]
            if started in finishes:
                raise ValueError("multiple finishes for a recorded start")
            finishes[started] = row
    for (_, membership), data in work.items():
        prior = membership
        runs = {}
        for stage in STAGES:
            if stage not in data["runs"]:
                continue
            run = data["runs"][stage]
            runs[stage] = dict(run, check=None)
            if (data["event"], stage) not in checks:
                prior = None
                continue
            checked, start = checks[data["event"], stage]
            expected = dict(stage=stage, run=run["run"], **fields(data, "case generation toolRevision"))
            if (start["source"] != "assembly" or start["kind"] != "PhaseStarted" or start["inputs"] != [prior]
                    or any(start["data"][k] != v for k, v in expected.items())):
                raise ValueError("unrelated work and phase start")
            prior = start["id"]
            end = finishes.get(prior)
            if end and any(end["data"][k] != expected[k] for k in ("stage", "run", "case", "generation")):
                raise ValueError("unrelated finish")
            runs[stage]["check"] = dict(event=checked["id"], start=prior, finish=end and end["id"],
                                        **fields(checked["data"], "effort effortSha256"))
        data["runs"] = runs
    return work


def describe(work):
    print("    result entry", work["entry"], work["event"])
    if work.get("stage"):
        print("    stopped at", work["stage"], work.get("blocker") or work.get("policy") or "")
    for stage, run in work["runs"].items():
        print("     ", stage, run["run"], run["client"], run["model"], "legs", run["legs"])
        if check := run["check"]:
            print("        effort", check["effort"], "start", check["start"],
                  "finish " + check["finish"] if check["finish"] else "no recorded finish")
