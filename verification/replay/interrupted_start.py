"""Replay a watcher's death just before its first durable queue write naming the launched run."""
import json
import multiprocessing
import os
from pathlib import Path
import uuid
from unittest.mock import patch


def interrupt_next(queue, root, run_name):
    import attempts

    write = attempts.write_durably

    def cut(path, data):
        if path == root / queue.QUEUE and any(run_name in e["runs"].values() for e in data["entries"]):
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

    def detach(argv, folder, logfile):
        with launches.open("a") as f:
            f.write(json.dumps(argv[-2:]) + "\n")
        return loop_pid

    def snapshot():
        data = json.loads(state.read_bytes())
        e, receipt = data["entries"][0], run.read()
        events = [json.loads(line) for line in queue.queue_state.journal_lines(root)]
        return {"entryState": e["state"], "runs": e["runs"], "done": e["done"],
                "settingsRecordedFor": sorted(e.get("ranWith", {})), "queueSessions": sorted(data.get("sessions", {})),
                "journal": [{k: event[k] for k in ("action", "name", "run", "session") if k in event} for event in events],
                "run": {k: receipt[k] for k in ("name", "session")},
                "receiptPhase": receipt["queue"]["phase"], "receiptEntry": receipt["queue"]["entry"],
                "legCount": len(receipt["legs"]), "pidRecorded": receipt["loop"]["pid"] == loop_pid,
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
            process = multiprocessing.get_context("fork").Process(target=interrupt_next, args=(queue, root, run.name))
            process.start()
            process.join()
            if process.exitcode != 75:
                raise RuntimeError(f"expected interruption at queue write, got exit {process.exitcode}")
            seen["atInterruption"] = snapshot()
        # The next watcher reads only surviving files. The launcher and its PID liveness stand in for the model.
        loop_alive = outcome != "stopped"
        for label in ("firstPoll", "secondPoll"):
            obs = invoke("brief_queue.py", ["next"], lambda: queue.main(["next"], root=root))
            report = json.loads(obs["stdout"])
            seen[label] = {"status": obs["status"], "stderr": obs["stderr"],
                           "report": {k: report[k] for k in ("steps", "started", "underWay", "stopped", "failedAt", "problem") if k in report},
                           "disk": snapshot()}
        # The ordinary queue keeps the order of a brief whose setup started, even after its loop has stopped.
        loop_alive = False
        args = ["move", entry["name"], "--after", waiting["name"]]
        obs = invoke("brief_queue.py", args, lambda: queue.main(args, root=root))
        seen["moveAfterStop"] = {**obs, "order": [e["name"] for e in json.loads(state.read_bytes())["entries"]]}
    return seen
