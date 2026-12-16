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


def assess(cases, prior, show=False):
    """Keep the original observations for comparison. Judge the new cuts by the live control."""
    reference = prior["setup-start-uninterrupted"]
    control = cases["setup-start-uninterrupted"]["firstPoll"]["disk"]
    run = control["run"]["name"]
    errors = []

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

    if show:
        print("Injected watcher exits during setup. The launcher is a stand-in.")
        print("Case                 First poll  Second poll Phase    Launches  Starts Sessions     Move")
        for name in ("running", "stopped"):
            row("recorded " + name, prior["setup-start-" + name])

    for name in CASES:
        key = "setup-start-" + name
        case = cases[key]
        if show:
            row(name, case)
        if name != "uninterrupted":
            cut = case["atInterruption"]
            if (cut["journal"] or cut["pidRecorded"] != (name != "unconfirmed")
                    or cut["entryState"] != ("setup" if name == "saved" else "queued")
                    or cut["launches"] != [["loop", run]] or cut["legCount"] != 1):
                errors.append(f"{name}: interruption missed the intended boundary")
        for label in ("firstPoll", "secondPoll"):
            poll = case[label]
            disk, reply = poll["disk"], poll["report"]
            if name == "uninterrupted":
                pinned = reference[label]
                if {**poll, "disk": {k: disk[k] for k in pinned["disk"]}} != pinned:
                    errors.append(f"uninterrupted {label}: the recorded setup control changed")
            if name == "unconfirmed":
                if (reply.get("failedAt") != "setup-start" or not reply.get("problem") or reply.get("started")
                        or disk["starts"] or disk["done"] or disk["pidRecorded"]
                        or disk["legCount"] != 1 or disk["launches"] != [["loop", run]]):
                    errors.append(f"{name} {label}: unacknowledged launch must stay unresolved without another dispatch")
                continue
            changed = [k for k in control if disk[k] != control[k]]
            if changed:
                errors.append(f"{name} {label}: differs from uninterrupted setup in {', '.join(changed)}")
            if poll["status"] or reply.get("failedAt"):
                errors.append(f"{name} {label}: poll failed")
            if label == "firstPoll" and name in ("running", "stopped"):
                if reply.get("started") != run or reply.get("recovered") is not True:
                    errors.append(f"{name}: missing recovery acknowledgement")
            elif label == "secondPoll" or name == "saved":
                if reply.get("stopped" if name == "stopped" else "underWay") != run:
                    errors.append(f"{name} {label}: wrong run status")

        move = case["moveAfterStop"]
        if not move["status"] or move["order"] != reference["moveAfterStop"]["order"]:
            errors.append(f"{name}: a launched setup could be moved after stop")

    worked = control["sessions"].get(control["run"]["session"], {}).get("worked", [])
    if (len(worked) != 1 or worked[0].get("run") != run or worked[0].get("phase") != "setup"
            or control["launches"] != [["loop", run]] or control["legCount"] != 1
            or len(control["starts"]) != 1 or control["starts"][0].get("ranWith") != control["request"]
            or control["ranWith"].get("setup") != control["request"]):
        errors.append("uninterrupted setup did not keep one launch and its original settings")
    return errors
