"""Exercise setup, domain, review and final offline. Only scripted clients and temporary state."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock, patch
import uuid

ROOT = Path(__file__).resolve().parents[4]
if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(ROOT), str(ROOT / "llm-dlc/tools")]

from factory.base.problem import Problem
from factory.briefs import brief_queue as queue, final_review, queue_dispatch, queue_settings, queue_state, session_costs, single_run
from factory.clients import agent_client, managed_worker as worker, offline_policy, offline_transcript
from factory.clients.continuity import digest, require
from cache_files import sha256
import client_events

CLIENTS = ("opencode", "pi")
MODES = {"setup": "read-only", "domain": "workspace-write", "review": "read-only", "final": "workspace-write"}


def fixture(client):
    """An explicit test selection. Never read, amend or write queue settings."""
    require(client in CLIENTS, "unknown offline client")
    other, = (c for c in CLIENTS if c != client)
    entry = queue_state.new_entry("example-" + client)
    entry["settings"] = dict(kind="product", workspace="fixture", client=client, model=worker.MODEL, effort="low",
                             session="new", cycles="2", holdAfter="yes", handover="compact", handoverCompactAt="2k",
                             setupClient=other, setup=worker.MODEL, setupEffort="low",
                             reviewClient=other, review=worker.MODEL, reviewEffort="low", reviewCycles="1",
                             reviewSession="previous", reviewHandover="compact", reviewCompactAt="2k")
    entry["billing"] = dict.fromkeys(MODES, "offline")
    return entry


def plans(data, entry):
    own = entry["settings"]
    require(set(entry["billing"]) == MODES.keys(), "expected a billing profile for each role")
    require(all(own.get(k) not in (None, "auto", "none") for k in ("reviewClient", "review", "reviewEffort")),
            "select the reviewer explicitly, fixture/local has no opposing family")
    # Only these three keys are special to the rehearsal. The live validator must refuse them.
    fields = ("client", "setupClient", "reviewClient")
    queue_settings.checked({k: v for k, v in own.items() if k not in fields})
    for field in fields:
        try:
            queue_settings.checked({field: own[field]})
        except Problem:
            continue
        raise Problem(f"the real queue admitted an offline {field}")
    settings, origin = queue_settings.resolved(data, entry)
    require(settings["session"] == "new" and settings["cycles"] == "2" and settings["holdAfter"] == "yes"
            and settings["reviewCycles"] == "1" and settings["workspace"] == "fixture"
            and settings["reviewSession"] == "previous"
            and settings["handover"] == settings["reviewHandover"] == "compact",
            "expected two domain cycles, one review and a hold")
    for key in ("handoverCompactAt", "reviewCompactAt"):
        threshold = agent_client.tokens(settings[key])
        require(threshold and threshold < offline_policy.CONTEXT_WINDOW, "threshold outside the fixture window")
    selected = {}
    for phase, mode in MODES.items():
        keys = queue_settings.PHASE_KEYS[phase][:3]
        require(all(origin[k] == "entry" for k in keys), "each role needs an explicit selection")
        client, model, effort = (settings[k] for k in keys)
        require(client in CLIENTS and entry["billing"].get(phase) == "offline", "unsupported role or billing profile")
        selected[phase] = worker.plan(client, model, effort, sandbox=mode)
        require(selected[phase]["queueEligible"] is False, "offline role became eligible for dispatch")
    return settings, origin, selected


def handover(report, threshold):
    size = report["contextTokens"]
    require(0 < threshold < offline_policy.CONTEXT_WINDOW, "threshold outside the fixture window")
    require(report["compactedSince"] or type(size) is int and 0 < size <= offline_policy.CONTEXT_WINDOW,
            "unknown or excessive context, inspect before continuing")
    return queue._handover_record(report["session"], "compact", threshold, report)["did"]


def binding(folder, state, sid, plan):
    """Pin the private store too. The checkpoint covers the Pi leaf and branch or the OpenCode prefix."""
    require(agent_client.state_dir(folder) == state, "different worker store")
    bound = agent_client.binding(sid, folder)
    require(worker.ready(bound, state, folder, sid) and plan.items() <= bound.items()
            and bound["build"] == worker.build_of(plan["client"], None)
            and bound["instructionsSha256"] == sha256((folder / "CLAUDE.md").read_bytes()),
            "incompatible role binding")
    store, record, cut, validate = offline_transcript.verified(plan["client"], sid, folder, state, None)
    offline_transcript.replay(store, record)
    validate()
    return dict(session=sid, thread=bound["thread"], checkpoint=bound["checkpoint"], cut=cut["id"],
                attempts=bound["attempts"], identity=digest([str(store), record["native"], record["build"]]))


def verify_events(events, plan, bound, stamp, result):
    """Check what the observer actually saw, independently of the assistant output."""
    def one(kind):
        found = [e["data"] for e in events if e["kind"] == kind]
        require(len(found) == 1, "expected one " + kind)
        return found[0]

    selected, policy, supplied = (one(k) for k in ("ContextSelected", "LaunchPolicy", "ContextSupplied"))
    client = plan["client"]
    require(all(e["source"] == "agent-client/" + client for e in events)
            and selected["session"] == bound["session"] and selected["number"] == bound["attempts"]
            and selected["model"] == plan["model"] and selected["effort"] == plan["effort"]
            and selected["promptSha256"] == stamp == supplied["promptSha256"] and supplied["via"] == worker.VIA[client]
            and selected["attempt"] == uuid.UUID(bound["attemptId"]).hex
            and policy["sandbox"] == plan["sandbox"] and not policy["journalGranted"] and not policy["journalRequested"]
            and one("ThreadBound")["thread"] == bound["thread"] and one("ClientAttempt")["outcome"] == result["subtype"],
            "role delivery evidence differs")
    starts = [e for e in events if e["kind"] == "ToolStarted"]
    ends = [e for e in events if e["kind"] == "ToolFinished"]
    require(len(starts) == len(ends) == len(result["tool_results"]) == 1
            and events.index(starts[0]) < events.index(ends[0])
            and client_events.identity(starts[0]["source"], starts[0]["key"]) in ends[0]["inputs"]
            and ends[0]["data"]["status"] == result["tool_results"][0]["status"]
            and ends[0]["data"].get("exit") == result["tool_results"][0]["exit_code"], "unpaired role inspection")


def outcome(path):
    """Read the same closing message and sign-in indication as the feature loop."""
    results, reply = session_costs.turn_end(path)
    require(len(results) == 1, "missing or extra terminal result")
    result, = results
    if agent_client.turn_sign_in(path):
        return result, "sign-in"
    if result["is_error"] or result["subtype"] != "success":
        return result, "stopped"
    return result, "answered" if reply and reply == result["result"] else "no answer"


def exercise_turn(folder, state, plan, sid, prompt, prior=None, *, stop=None, compact=False, retry=None):
    """Reopen the adapter each time. Capture observer events in memory without a journal or an installed CLI."""
    client = plan["client"]
    if prior:
        require(binding(folder, state, sid, plan) == prior, "role history changed before resume")
    else:
        require(not agent_client.binding(sid, folder), "fresh role unexpectedly bound")
    args = ["compact" if compact else "run", "--client", client, "--cwd", str(folder), "--session", sid,
            "--sandbox", plan["sandbox"]]
    if not compact:
        args.extend(["--model", plan["model"], "--effort", plan["effort"]])
        if stop:
            # The host may read the tool start after a fast inspection has already settled.
            # Keep this scripted call running until the host interrupts it.
            args.extend(["--offline-commands", "hold"])
        if prior:
            args.append("--require-thread")
        args.extend(["--", prompt])
    progress, events = [], []

    def emit(row):
        progress.append(row)
        if stop and row.get("type") == "assistant" and row["message"]["content"][0]["type"] == "tool_use":
            raise stop

    env = dict(ITL_EVENT_INVOCATION=uuid.uuid4().hex, ITL_EVENT_SESSION=uuid.uuid4().hex,
               ITL_EVENT_START=digest([sid, prompt]), ITL_EVENT_CLI=str(folder / "absent-itl"))
    if prior:
        env["FEATURE_LOOP_REQUIRE_RESUME"] = prior["thread"]
    observer = Mock()
    exchange = worker.exchange

    def scripted(argv, request, timeout):
        return exchange(argv, dict(request, fixtureRetry=retry), timeout)

    with (patch.dict(os.environ, env), patch.object(agent_client, "emit", emit),
          patch.object(worker, "exchange", scripted),
          patch.object(client_events.Events, "append", side_effect=events.extend),
          patch.object(client_events, "subprocess", observer), redirect_stderr(StringIO()) as errors):
        code = agent_client.main(args)
    require(not errors.getvalue() and code == int(bool(stop)), f"{client} worker did not confirm the expected outcome")
    after = binding(folder, state, sid, plan)
    bound = agent_client.binding(sid, folder)
    require(after["attempts"] == (prior["attempts"] if prior else 0) + 1
            and (not prior or (after["thread"] == prior["thread"] and after["identity"] == prior["identity"]
                               and after["cut"] != prior["cut"])), "role resumed a different session")
    stamp = sha256(prompt.encode())
    require(bound["promptSha256"] == stamp and all(r.get("session_id") == sid and r.get("thread_id") == after["thread"]
            for r in progress) and progress[0]["subtype"] == "init", "wrong role or input")
    attempt = Path(bound["attempt"])
    result, reaction = outcome(attempt)
    require(result == progress[-1] and result["is_error"] is bool(stop), "wrong terminal result")
    report = offline_transcript.describe(client, sid, folder, state)
    require(report["phase"] == ("cancelled" if stop else "settled") and report["id"] == after["cut"]
            and result["usage"] == report["turn"]["usage"] and result["tool_results"] == report["tool_results"]
            and result["turn_cost_usd"] == report["turn"]["cost_usd"] and not report["gap"],
            "incomplete checkpoint evidence")
    if compact:
        require(report["compactedSince"] and report["contextTokens"] is None and
                progress[1]["subtype"] == "compact_boundary", "missing compaction boundary")
    else:
        verify_events(events, plan, bound, stamp, result)
        if stop:
            kind = "error_timeout" if stop is TimeoutError else "error_cancelled"
            require(result["subtype"] == kind and reaction == "stopped" and report["contextTokens"] is None
                    and not observer.run.called,
                    "a stopped turn cannot advance a role")
        else:
            require(reaction == "answered", "no verified closing reply")
            # A retry before the first byte replaces OpenCode's pending step.
            extra = retry and not (client == "opencode" and retry == "error")
            require(report["turn"]["steps"] == (3 if extra else 2) and report["turn"]["incomplete_steps"] == 0,
                    "lost or doubled model step")
            require(observer.run.call_count == 1 and json.loads(observer.run.call_args.kwargs["input"])["stream"]
                    == offline_transcript.event_stream(client, sid, folder, state, last_turn=True),
                    "unmatched worker checkpoint")
    return after, report


def final_prompt(folder, state, entry, settings, plan, domain, reviewer, selection):
    """Use the final-pass guards with stopped fixture controllers and the offline session lookup."""
    require(reviewer["session"] != domain["session"] and reviewer["thread"] != domain["thread"],
            "reviewer cannot own the final pass")
    require(selection["domainRun"] == entry["runs"]["domain"] and selection["reviewRun"] == entry["runs"]["review"]
            and selection["base"] == domain["cut"] and selection["head"] == reviewer["cut"], "stale review range")
    require("final" not in entry["runs"], "the final pass already started")
    prompt = final_review.prompt(entry["name"], selection, "")
    args = SimpleNamespace(model=plan["model"], effort=plan["effort"], cycles=1)
    queued = dict(finalReview=selection, watcherLanding=True)
    info = dict(workspace=settings["workspace"], session=domain["session"], client=settings["client"],
                model=settings["model"], effort=settings["effort"])

    def stopped(root, name):
        return SimpleNamespace(name=name, read=lambda: info, running=lambda: False)

    def exists(cwd, client, sid):
        return client == plan["client"] and binding(cwd, state, sid, plan) == domain

    with patch.object(single_run, "Run", stopped), patch.object(single_run, "has_session", exists):
        single_run._final_session(SimpleNamespace(name="final", root=folder), queued, folder, settings["workspace"],
                                  True, {}, args, plan["client"], domain["session"], prompt, prompt)
    return prompt


def check_launch(record, bound, workspace):
    """Apply the queue's start check to worker metadata with a simulated controller acknowledgement."""
    leg = dict(started=bound["updated"])
    ack = dict(queue=record, session=bound["session"], workspace=workspace,
               client=bound["client"], model=bound["model"], effort=bound["effort"],
               legs=[leg], loop=dict(leg, pid=1))
    require(queue_dispatch.acknowledged_start(ack, record, workspace), "worker did not match the recorded role")


def rehearse(root, client):
    """Only queue transitions in memory. Fixture steps stand in for jobs, landing and publication."""
    folder, state = root / "work", root / "state"
    folder.mkdir()
    (folder / "CLAUDE.md").write_text("Inspect only the temporary role fixture.\n")
    data = dict(defaults={})
    entry = fixture(client)
    settings, origin, selected = plans(data, entry)
    require(not worker.instructions(client, folder)["problems"], "unavailable fixture workspace")
    steps = queue.steps_of(settings)
    done, output = {}, []
    brief = entry["name"] + ".md"
    base = digest(["fixture", brief])
    while step := queue_state.next_step(entry, steps):
        if step in queue.START_STEPS:
            phase = step.removesuffix("-start")
            plan = selected[phase]
            who = plan["client"]
            prior = None
            run = entry["name"] + "-" + phase
            if phase == "setup":
                prompt, _ = single_run.setup_texts("## First text\nInspect {brief} for {record}.\n## Continue message\nContinue {brief}.",
                                                   brief, single_run.setup_record(brief))
            elif phase == "domain":
                prompt = f"Inspect {brief} with setup evidence {done['setup']['cut']}."
            elif phase == "review":
                # Exercise the queue's default persistent review before requesting a fresh one.
                previous_id = str(uuid.uuid4())
                timed_out, _ = exercise_turn(folder, state, plan, previous_id, "Previous fixture review.", stop=TimeoutError)
                seeded, previous = exercise_turn(folder, state, plan, previous_id, "Resume previous review.", timed_out)
                queue.record_review_session(data, settings, seeded["session"])
                require(queue.review_session(data, settings) == seeded["session"]
                        and queue.review_session(data, dict(settings, reviewSession="new")) is None, "review history leaked")
                prior = seeded
                if handover(previous, agent_client.tokens(settings["reviewCompactAt"])) == "compact-first":
                    prior, _ = exercise_turn(folder, state, plan, prior["session"], "", prior, compact=True)
                fills = dict(brief=brief, base=base, head=done["domain"]["cut"], domain_run=entry["runs"]["domain"])
                prompt, _ = single_run.review_texts("## First text\nReview {brief} from {base} to {head} for {domain_run}."
                                                   "\n## Continue message\nContinue {brief}.", fills)
            else:
                prior = done["domain"]
                review = done["review"]
                require(binding(folder, state, review["session"], selected["review"]) == review,
                        "review evidence changed before the final pass")
                selection = dict(domainRun=entry["runs"]["domain"], reviewRun=entry["runs"]["review"],
                                 base=prior["cut"], head=review["cut"])
                prompt = final_prompt(folder, state, entry, settings, plan, prior, review, selection)
            sid = prior["session"] if prior else str(uuid.uuid4())
            launch = dict(settings, session=sid, cycles="1" if phase == "final" else settings["cycles"])
            if phase == "review":
                launch["reviewSession"] = sid
            record = queue.ran_with(entry, launch, settings, origin, phase)
            queue_state.bind_run(entry, phase, run)
            queue_state.run_settings(entry, phase, record)
            queue_state.transition(entry, "phase-start", "queue", "fixture", phase=phase)
            stopped, _ = exercise_turn(folder, state, plan, sid, prompt, prior, stop=KeyboardInterrupt)
            if phase != "final":  # final uses the original run and its own guard
                check_launch(record, agent_client.binding(sid, folder), settings["workspace"])
            require(queue_state.next_step(entry, steps) == step, "stop advanced the queue")
            # A separate watcher decision to continue the stopped run, including in the final pass.
            retry = {"domain": "error", "setup": "empty", "review": "length"}.get(phase)
            if who == "pi" and retry != "error":
                retry = None
            finished, report = exercise_turn(folder, state, plan, sid, "Continue the stopped request. " + prompt,
                                              stopped, retry=retry)
            if phase == "domain":
                queue.record_session(data, who, sid, settings["kind"])
                require(queue.previous_session(data, who, settings["kind"]) == sid, "lost domain session")
                if handover(report, agent_client.tokens(settings["handoverCompactAt"])) != "compact-first":
                    raise Problem("fixture did not reach its handover threshold")
                compacted, summary = exercise_turn(folder, state, plan, sid, "", finished, compact=True)
                require(handover(summary, agent_client.tokens(settings["handoverCompactAt"])) == "nothing",
                        "repeated compaction")
                finished, report = exercise_turn(folder, state, plan, sid, f"Check {brief} after the summary.", compacted)
            require(report["contextTokens"] and report["turn"]["steps"] >= 2, "missing model evidence")
            done[phase] = finished
            output.append(dict(role=phase, client=who, contextTokens=report["contextTokens"],
                               retry=retry, mode=plan["sandbox"]))
        queue_state.transition(entry, "step-finished", "queue", "fixture", step=step)
    require(set(done) == set(MODES) and len({d["session"] for d in done.values()}) == 3,
            "expected three distinct conversations")
    queue_state.transition(entry, "complete", "queue", "fixture")
    queue_state.transition(data, "hold", "queue", "holdAfter", record=dict(since="fixture", by="fixture", reason="holdAfter"))
    require(queue_state.hold_source(data["hold"]) == "holdAfter", "missing hold")
    return output


@contextmanager
def temporary_writes(root):
    """Guard the host too. The worker already runs under read-only mounts."""
    active, violations = True, []

    def audit(event, args):
        if not active or event != "open":
            return
        path, _, flags = args
        if isinstance(path, int) or not flags & (os.O_CREAT | os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_TRUNC):
            return
        name = Path(os.fsdecode(path)).resolve()
        if name != Path(os.devnull) and not name.is_relative_to(root):
            violations.append(True)
            raise Problem("write outside the temporary role exercise")

    sys.addaudithook(audit)
    try:
        yield
    finally:
        active = False
        require(not violations, "role attempted to write outside the temporary root")


def check(client):
    """All writable worker paths live below this one temporary root. No ambient agent or writer settings."""
    with tempfile.TemporaryDirectory(prefix="role-trial-") as folder:
        root = Path(folder).resolve()
        env = dict(PATH=os.defpath, HOME=str(root), TMPDIR=str(root), AGENT_CLIENT_STATE=str(root / "state"),
                   ITL_UNDER_TEST="1", ITL_ORIGINALS_OFF="1")
        with patch.dict(os.environ, env, clear=True), temporary_writes(root):
            return rehearse(root, client)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    for client in CLIENTS:
        for row in check(client):
            continued = f", recovered from {row['retry']}" if row["retry"] else ""
            print(f"{row['client']:8} {row['role']:6} {row['mode']:15} stop and resume passed, "
                  f"{row['contextTokens']} tokens in last call{continued}")
        print(f"{client} domain held after final pass, live queue disabled")


if __name__ == "__main__":
    try:
        main()
    except (Problem, OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error) if isinstance(error, Problem) else "could not verify the offline role exercise")
