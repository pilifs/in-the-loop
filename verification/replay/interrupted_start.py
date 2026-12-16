"""Interrupt a real setup handover at the launch, queue and journal boundaries."""
import json
import multiprocessing
import os
from pathlib import Path
import uuid
from unittest.mock import patch


CASES = ("uninterrupted", "running", "stopped", "saved", "unconfirmed")


def interrupt_next(queue, root, run_name, outcome):
    import attempts

    write = attempts.write_durably

    def cut(path, data):
        if path == root / queue.QUEUE and any(run_name in e["runs"].values() for e in data["entries"]):
            if outcome == "saved":
                write(path, data)  # The prepared intent survives, but its journal is still absent.
            # Bypass all finally blocks, including the handover lock's cleanup. The kernel releases its locks.
            os._exit(75)
        return write(path, data)

    with patch.object(attempts, "write_durably", cut):
        status = queue.main(["next"], root=root)
    raise RuntimeError(f"next returned {status} without reaching the queue write for {run_name}")


def replay(queue, added, started, invoke, outcome):
    import single_run

    root = Path("/work") / f"setup-start-{outcome}"
    state = root / queue.QUEUE
    state.parent.mkdir(parents=True)
    entry = {k: added[k] for k in ("name", "source", "copy", "settings")}
    entry.update(state="queued", runs={}, done=[])
    waiting = {"name": "waiting-brief", "source": "waiting-brief.md", "state": "queued", "done": [], "runs": {}}
    state.write_text(json.dumps({"defaults": {}, "entries": [entry, waiting]}))
    brief = root / entry["copy"]
    brief.parent.mkdir(parents=True)
    brief.write_text("Replay the setup of this brief.\n")
    (root / single_run.SETUP_TEMPLATE).write_text("## First text\nPrepare {brief} in {record}.\n## Continue message\nContinue {brief}.\n")
    (root / "llm-dlc/tools").symlink_to("/case/llm-dlc/tools", target_is_directory=True)
    run = single_run.Run(root, started["run"])
    launches = root / "detached.jsonl"
    loop_pid = 1234567

    parent = os.getpid()

    def detach(argv, folder, logfile):
        with launches.open("a") as f:
            f.write(json.dumps(argv[-2:]) + "\n")
        if outcome == "unconfirmed" and os.getpid() != parent:
            os._exit(75)  # The launcher saw the request. The watcher never received the PID.
        return loop_pid

    def snapshot():
        data = json.loads(state.read_bytes())
        e, receipt = data["entries"][0], run.read()
        events = [json.loads(line) for line in queue.queue_state.journal_lines(root)]
        return {"ranWith": e.get("ranWith", {}), "sessions": data.get("sessions", {}),
                "request": receipt["queue"], "starts": [row for row in events if row["action"] == "start"],
                "entryState": e["state"], "runs": e["runs"], "done": e["done"],
                "settingsRecordedFor": sorted(e.get("ranWith", {})), "queueSessions": sorted(data.get("sessions", {})),
                "journal": [{k: event[k] for k in ("action", "name", "run", "session") if k in event} for event in events],
                "run": {k: receipt[k] for k in ("name", "session")},
                "receiptPhase": receipt["queue"]["phase"], "receiptEntry": receipt["queue"]["entry"],
                "legCount": len(receipt["legs"]), "pidRecorded": (receipt.get("loop") or {}).get("pid") == loop_pid,
                "launches": [json.loads(line) for line in launches.read_text().splitlines()]}

    loop_alive = True
    alive = single_run.run_common.alive

    def is_alive(pid):
        return loop_alive if pid == loop_pid else alive(pid)

    # The simulated workspace has a valid committed parent but no jj repository.
    seen = {}
    with patch.object(queue, "now", return_value=started["time"]), patch.object(queue, "who", return_value=started["by"]), \
            patch.object(single_run.conductor, "now", return_value=started["time"]), \
            patch.object(single_run.uuid, "uuid4", return_value=uuid.UUID(started["session"])), \
            patch.object(queue, "commit"), patch.object(queue, "onto_line", return_value="replay workspace"), \
            patch.object(single_run.run_common, "workspaces", return_value={queue.DEFAULTS["workspace"]: root}), \
            patch.object(single_run.run_common, "working_parents", return_value=["a" * 40]), \
            patch.object(single_run.run_common, "detached", detach), patch.object(single_run.run_common, "alive", is_alive):
        if outcome != "uninterrupted":
            process = multiprocessing.get_context("fork").Process(target=interrupt_next, args=(queue, root, run.name, outcome))
            process.start()
            process.join()
            if process.exitcode != 75:
                raise RuntimeError(f"expected interruption ({outcome}), got exit {process.exitcode}")
            seen["atInterruption"] = snapshot()
        # The next watcher reads only surviving files. The launcher and its PID liveness stand in for the model.
        loop_alive = outcome != "stopped"
        for label in ("firstPoll", "secondPoll"):
            obs = invoke("brief_queue.py", ["next"], lambda: queue.main(["next"], root=root))
            report = json.loads(obs["stdout"])
            seen[label] = {"status": obs["status"], "stderr": obs["stderr"],
                           "report": {k: report[k] for k in ("steps", "started", "recovered", "underWay", "stopped", "failedAt", "problem") if k in report},
                           "disk": snapshot()}
        # The ordinary queue keeps the order of a brief whose setup started, even after its loop has stopped.
        loop_alive = False
        args = ["move", entry["name"], "--after", waiting["name"]]
        obs = invoke("brief_queue.py", args, lambda: queue.main(args, root=root))
        seen["moveAfterStop"] = {**obs, "order": [e["name"] for e in json.loads(state.read_bytes())["entries"]]}
    return seen


CHECKPOINTS = ("atInterruption", "firstPoll", "secondPoll", "moveAfterStop")


def expected_cases(baseline):
    """Derive every cut from the pinned setup event and the reviewed queue defaults."""
    reference = baseline["setup-start-uninterrupted"]
    pinned = reference["firstPoll"]["disk"]
    run, session, entry = pinned["run"]["name"], pinned["run"]["session"], pinned["receiptEntry"]
    # The original disk projection lacks the request, session history and
    # complete start. Use the recorded list --json defaults for this format,
    # never fields from the checkout under test.
    defaults = json.loads(baseline["hold-after-visibility"][1]["stdout"])["defaults"]
    settings = dict(setup=defaults["setup"], setupClient=defaults.get("setupClient", "claude"),
                    setupEffort=defaults["setupEffort"])
    request = {"entry": entry, "kind": "pull-requests", "phase": "setup", "settings": settings,
               "from": dict.fromkeys(settings, "built-in")}
    event = json.loads(Path(__file__).with_name("workflow-corpus.json").read_bytes())["start"]["event"]
    if (event["name"], event["session"], event["run"]) != (entry, session, run):
        raise ValueError("launch event disagrees with recorded setup")
    work = dict(entry=entry, run=run, phase="setup", started=event["time"], workspace=defaults["workspace"])
    past = dict(client=settings["setupClient"], first=event["time"], kind=request["kind"],
                forkedAt=None, parent=None, primary=False, worked=[work])
    disk = {**pinned, "request": request, "ranWith": {"setup": request},
            "starts": [dict(event, family=entry, turn=1, ranWith=request)], "sessions": {session: past}}
    saved = {**disk, "starts": [], "journal": []}
    queued = {**saved, "entryState": "queued", "done": [], "runs": {}, "ranWith": {},
              "sessions": {}, "queueSessions": [], "settingsRecordedFor": []}
    unresolved = {**queued, "pidRecorded": False}

    def poll(report, state=disk):
        return {"status": 0, "stderr": "", "report": {"steps": [], **report}, "disk": state}

    recovered = poll({"started": run, "recovered": True})
    running = poll({"underWay": run})
    failed = poll({"failedAt": "setup-start", "problem": f"{run} has no matching launch acknowledgement"}, unresolved)
    move = reference["moveAfterStop"]
    refusal = f"brief_queue.py: {entry} cannot move: reconcile the launch of {run} with brief_queue.py next first\n"
    control_case = {label: {**reference[label], "disk": {**disk, **reference[label]["disk"]}}
                    for label in ("firstPoll", "secondPoll")}
    return {
        "setup-start-uninterrupted": {**control_case, "moveAfterStop": move},
        "setup-start-running": {"atInterruption": queued, "firstPoll": recovered, "secondPoll": running, "moveAfterStop": move},
        "setup-start-stopped": {"atInterruption": queued, "firstPoll": recovered,
                                "secondPoll": poll({"stopped": run}), "moveAfterStop": move},
        "setup-start-saved": {"atInterruption": saved, "firstPoll": running, "secondPoll": running, "moveAfterStop": move},
        "setup-start-unconfirmed": {"atInterruption": unresolved, "firstPoll": failed,
                                    "secondPoll": failed, "moveAfterStop": {**move, "stderr": refusal}},
    }


def show(cases, prior):
    """The old running and stopped observations demonstrate the original defect."""
    def row(label, case):
        disk = case["secondPoll"]["disk"]
        move = case["moveAfterStop"]
        starts = sum(r["action"] == "start" for r in disk["journal"])
        def outcome(poll):
            reply = case[poll]["report"]
            return next((v for k, v in (("failedAt", "unresolved"), ("recovered", "recovered"), ("started", "started"),
                                        ("underWay", "running"), ("stopped", "stopped")) if reply.get(k)), "?")
        print(f"{label:20} {outcome('firstPoll'):11} {outcome('secondPoll'):11} "
              f"{disk['entryState']:8} {len(disk['launches']):8} {starts:7} "
              f"{len(disk['queueSessions']):8} {'refused' if move['status'] else 'allowed':>8}")

    print("Injected watcher exits during setup. The launcher is a stand-in.")
    print("Case                 First poll  Second poll Phase    Launches  Starts Sessions     Move")
    for name in ("running", "stopped"):
        row("recorded " + name, prior["setup-start-" + name])
    for name in CASES:
        try:
            row(name, cases["setup-start-" + name])
        except (KeyError, TypeError, AttributeError):
            print(f"{name:20} missing or malformed observations")
