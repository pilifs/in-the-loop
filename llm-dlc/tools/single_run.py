#!/usr/bin/env python3
"""The watcher's tools for a single agent's run (.claude/skills/orchestrate-run; llm-dlc/README.md, "A single
agent's run").

One agent works toward one outcome, and one watcher session stands outside it. The agent is
given a first text. When its turn ends (a cycle: the loop compacts the session after each, so a cycle is one
context window) the watcher is asked whether there is another, and every later cycle is given the run's continue
message, as it stands when that cycle starts. That message is a person's: written for a long run, and changed
between two cycles only by a person, from their own terminal, which is how a run is steered while it is under way.
The watcher never changes it: a run that the message no longer serves is ended, and the person decides. The loop
is feature-loop.sh's `single-agent`, with this run's directory as its conductor. NAME names the run.

    single_run.py start NAME [--prompt TEXT | --prompt-file FILE] [--continue TEXT | --continue-file FILE]
                        [--brief FILE] [--workspace WS] [--session ID | --fork ID] [--model ID] [--effort LEVEL]
                        [--memory SIZE] [--cycles N] [--verdict-wait SECONDS] [--summary-interval SECONDS]
                        [--no-verification | --verification] [--compact-first]
        start the run, detached. A new run needs its first text (--prompt). Without --continue the message is
        DEFAULT_CONTINUE. --brief names a file the agent is pointed at in every cycle, in one sentence after the
        text; nothing else is added to either text. The agent works in this checkout, or with --workspace in the
        jj workspace WS, made beside it from this line's last commit when there is none: its commits then come
        in by `land`. Its session is new (Fable 5.2 at high effort, under the memory cap the doctor's budget
        gives a loop), or with --session one of that folder's that it continues, or with --fork a copy of any
        session of this machine, which carries on untouched. A fork is made on the client of the session it
        copies: a Claude Code run forks a Claude Code session, and a Codex run (--client codex) a Codex session
        that a workspace of this repository has a binding of (fork_source); the other client's session is
        refused. Run again on a run that has stopped, it continues the
        same session, and that leg's first cycle takes the continue message, or --prompt when one is given;
        --continue is refused there, since the message of a run that exists is changed by `message` alone. That
        leg keeps the count of cycles and the queue's setting of the leg before unless it is given its own
        (--cycles N, 0 for no limit; --verification), and `start` prints what it kept. A Codex run is checked
        first: that the client is given this checkout's CLAUDE.md whole in the agent's folder, and, at a restart,
        that the thread the run had can still be found. Managed agy uses automatic compaction during work and skips
        the manual request. Otherwise --compact-first compacts the session the leg continues
        before its first text (refused for a new session that is no fork): the brief queue gives it at a handover,
        when the session a domain run is to continue is near its compaction point (brief_queue.py: handover). With
        --fork it compacts the fork's copy, straight after the fork and before the run's first text, and never the
        session the copy was made from: a family's proving session starts so (proving.py). What such a run's copy
        is still owed, its compaction and the run's first text, is kept in the run's record (`forkOwes`) until a
        first cycle has ended with a result: a leg that ended before that (a login that ran out, an interrupt)
        is followed by one that compacts the copy and gives it the first text, not the continue message.
    single_run.py wait NAME [--interval SECONDS] [--timeout SECONDS]
        block until something needs the watcher, and print it: a `question` (a cycle has ended: another, or stop;
        or the session compacted with no commit), `results` and `verification` (the queue, kept as the watcher
        of a brief's run keeps it), a summary (every 30 minutes, or `interval`), or `ended`. Exit 3 with nothing
        after the timeout: wait again.
    single_run.py answer NAME continue|stop|await-round --reason TEXT [--confidence medium]
        answer the question that is open. The answer is recorded as a decision
        (llm-dlc/decisions/single-NAME.jsonl). `await-round` is for a run whose brief declared a round of proofs for
        the line (`brief_queue.py delegate`): the run ends as with `stop`, its brief stays open, and when the run has
        landed the queue releases the round and later starts the brief again with the round's results.
    single_run.py handoff NAME await-round|stop --reason TEXT
        the same word for a run that has ended with no question open: whether its brief waits for the round it
        declared, or closes.
    single_run.py message NAME [TEXT | --file FILE]
        the continue message: print it, with every one before it, or set it. Setting it is for a person at
        their own terminal, as sync.py's approvals are: from a Claude Code session, the watcher's included, it
        is refused. A cycle under way is not interrupted: the message is read when a cycle starts.
    single_run.py status NAME           where the run stands, as data
    single_run.py summary NAME          a summary now
    single_run.py interval NAME SECONDS how often `wait` gives a summary from now on
    single_run.py cycles NAME LINE      change how many cycles are left, as typed in the loop's terminal: +N, -N, =N, inf
    single_run.py stop NAME [--now]     end the run after the cycle under way (it still compacts and summarizes);
                                        --now interrupts it mid-cycle instead. `start` continues it.
    single_run.py collect NAME          collect and commit the verification results that are back, as `wait` does
    single_run.py jobs NAME [--timeout SECONDS]
                                        block until no verification job is queued, running or back and not collected,
                                        keeping the queue meanwhile: for a run stopped only to wait on its jobs,
                                        which `start` then continues. Returns early with a result that did not pass.
    single_run.py land NAME             bring a workspace's commits to this checkout's line (landing.py's `land`);
                                        `timing` in what it prints says where the attempt's time went, and a
                                        refused attempt's is kept too (landing_timing.py NAME reads them)
    single_run.py unhang NAME [--min-age MINUTES] [--dry-run]
                                        end the run's hung waits: a wait loop (until/while ... pgrep -f PATTERN ...) in
                                        the run's processes, at least MINUTES old (10), whose PATTERN no process matches
                                        but the loop itself, so it can never end (VF-069); and a wait on a batch
                                        (`pipeline.py wait --batch NAME`) every job left in which is held, as the
                                        pipeline of the run's folder says, so it can only end at its timeout (VF-097
                                        items 17 and 19): its rows are named with what each waits for. Each is ended by
                                        its pid, and named; nothing else of the run is touched. --dry-run only names them.
    single_run.py list                  the runs this checkout knows, and which are under way
    single_run.py setup NAME --brief FILE [--record FILE] [start's options, but the texts]
        start a brief's setup phase as the run NAME: a setup agent (Claude Opus 5.5 at high effort, unless --client,
        --model or --effort say otherwise) that only prepares what the brief needs, so that the domain run that
        follows can start the real work at once. It prepares through jobs (`/run-setup`): it writes a setup request
        and reads what the jobs found, and fetches, clones and builds nothing inline. Its two texts are SETUP_TEMPLATE's, with the
        brief and the record filled in. The record (--record; by default llm-dlc/loops/BRIEF-setup.md) holds a
        section headed SETUP_RECORD for the domain agent, in five fixed sections, which `jobs/setup.py record`
        writes from the input lock and the receipts. Run again on a setup run that has stopped (to wait on its
        jobs, say), it continues it, as `start` does.
    single_run.py generate NAME --input FILE --output FILE [--record FILE] [start's options, but the texts]
        Start generation as NAME. See run_record.py for standalone defaults and `brief_queue.py defaults`
        for queue defaults. The author writes one verification brief from a list of pull requests
        according to GENERATE_HANDOFF. The brief goes into --output (a path
        in the checkout, committed in the folder it works in). Its two texts are GENERATE_TEMPLATE's. With --kind
        product-planning the input is any other handoff, and a planner writes the brief a run will carry out, with
        PLANNING_TEMPLATE's texts and the handoff pinned at admission or the current PLANNING_HANDOFF.
        The record
        (--record; by default llm-dlc/loops/OUTPUT-generation.md) says which pull requests are written and what is
        open. Run again on a generation run that has stopped, it continues it, as `start` does. The brief it
        writes then goes through a setup phase and a domain run like any other (brief_queue.py does all three).
    single_run.py review NAME --brief FILE [--workspace WS] [--base REV] [--head REV] [--domain-run RUN]
                        [start's options, but the texts]
        Start a pre-landing review as NAME. See run_record.resolve_review for opposing-family defaults
        and overrides. The fixer inspects the unlanded commits (`base..head`) in the domain run's
        workspace before landing, applies confident fixes, notes anything
        uncertain without blocking landing, and updates `## Review & Fixer Notes` in the brief.
        Its two texts are REVIEW_TEMPLATE's, with `{brief}`, `{base}`, `{head}`, `{commits}`, `{domain_run}` and
        `{section}` filled in (or custom texts that name `{brief}`). Run again on a stopped review run, it continues
        it, as `start` does, without resetting the unlanded workspace.
    single_run.py notes NAME [--to FILE ...]
        put a setup run's SETUP_RECORD section into the brief it set up, and into each FILE (another copy of the
        brief, such as the user's original): appended, or in place of the section already there, so that running it
        again changes nothing. A record that lacks one of its five sections is refused, with which, and so is one
        that has only the free-form SETUP_NOTES of setups before 2026-11-28. It prints which files changed; one in
        the checkout is then committed as usual.

The run's directory is llm-dlc/loop-summaries/single-NAME/ (gitignored): watch.json (the run and the watcher's own
state), first.md and continue.md (the two texts), messages.jsonl (each continue message and when it was set),
loop.log (the loop's output), and the loop's questions (events.jsonl, conductor.py). The loop's record is
llm-dlc/loop-summaries/TIME-single-NAME.md in the folder the agent works in, as for every loop.

Standard library only.
"""
from __future__ import annotations

import queue_state

import argparse
import contextlib
import fcntl
import json
import os
import re
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path

import agent_client
import conductor
import doctor
import landing
import loop_stats
import queue_keeping
import managed_recording
import run_common
from run_record import (single_parent, unfinished_setup, record_gaps, GENERATE_CLIENT, GENERATE_COMPACT, GENERATE_EFFORT, GENERATE_HANDOFF, GENERATE_KINDS,
                        GENERATE_MODEL, GENERATE_TEMPLATE, LEGACY_PLANNING_HANDOFF, NAME, PLANNING_HANDOFF, PLANNING_TEMPLATE, Problem,
                        REVIEW_AUTO, REVIEW_CLIENT, REVIEW_COMPACT, REVIEW_CYCLES, REVIEW_EFFORT, REVIEW_MODEL, REVIEW_SECTION,
                        REVIEW_TEMPLATE, Run, SETUP_CLIENT, SETUP_EFFORT, SETUP_MODEL, SETUP_NOTES, SETUP_RECORD,
                        SETUP_SECTIONS, SETUP_TEMPLATE, SIGN_IN_STATUS, needs_now, notes_of,
                        person_at_terminal, record_state, resolve_review, review_notes_of, template_texts, text_of, thread_named,
                        with_review_notes, write)
import session_costs
import proving
import rounds
import worker_view
import brief_artifacts

REPO = Path(__file__).resolve().parents[2]
INTERVAL = 1800
MODEL, EFFORT = "claude-fable-5-2", "high"
VERDICT_WAIT = 900  # seconds the loop waits for the watcher after a cycle: time to read a report, or to ask the user
# What a later cycle is told when the user gave no message of their own. It asks for the two things a watcher
# needs to see at the end of a turn: that the work is committed, and a plain word when there is nothing left.
DEFAULT_CONTINUE = ("Continue the work toward the outcome you were given. Take the next piece that is not done, "
                    "finish it, verify it, and commit it as CLAUDE.md describes. If the outcome is reached, or what "
                    "is left needs a decision from the user, don't start something new: say so plainly at the end "
                    "of your reply, with what is left.")
OPEN_CONTINUE = ("Continue in the direction set by the brief. Use the last cycle's evidence to choose the next "
                 "useful advance. Verify and commit your work. Report what changed, what you learned and any "
                 "decision needed from the user. End with the most valuable next direction.")
REPORT_LIMIT = 8000  # characters of a cycle's report a question carries: the watcher's context is the run's memory
def set_message(run: Run, text: str, why: str) -> bool:
    """Make TEXT the continue message, and keep when it was set. False when it is the message already."""
    if run.message.exists() and run.message.read_text() == text:
        return False
    write(run.message, text)
    with open(run.history, "a") as f:
        f.write(json.dumps({"time": conductor.now(), "set": why, "text": text.strip()}) + "\n")
    return True


def messages(run: Run) -> list[dict]:
    try:
        return [json.loads(line) for line in run.history.read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        return []


def is_default(root: Path) -> bool:
    default = run_common.workspaces(root).get("default")
    return default is not None and default.resolve() == root.resolve()


def change_id(folder: Path) -> str | None:
    r = run_common.jj(folder, "log", "--no-graph", "-r", "@-", "-T", "change_id", snapshot=False)
    return r.stdout.strip() or None if r.returncode == 0 else None


# -- starting

def workspace_folder(run: Run, name: str, revision: str | None = None) -> tuple[Path, bool]:
    """The folder of the jj workspace NAME, made beside the default workspace's from this line's last commit when
    there is none. (the folder, whether it was made now)."""
    if not NAME.fullmatch(name):
        raise Problem(f"a workspace's name is lower-case letters, digits and dashes: {name!r}")
    if revision == run_common.JJ_ROOT_COMMIT:
        raise Problem(f"cannot open workspace {name} at jj's empty root commit")
    known = run_common.workspaces(run.root)
    if name in known:
        if known[name] is None or not known[name].is_dir():
            raise Problem(f"jj knows the workspace {name} but not its folder: `jj workspace forget {name}`, or give another name")
        parents = run_common.working_parents(known[name])
        if revision and parents != [revision]:
            dirty = run_common.jj(known[name], "diff", "--name-only")
            if dirty.returncode or dirty.stdout.strip() or len(parents) != 1 or not landing.is_ancestor(run.root, parents[0], revision):
                raise Problem("the producer workspace needs its owner before it can open the selected parent")
            changed = run_common.jj(known[name], "new", revision)
            if changed.returncode:
                raise Problem("could not open the selected parent in the producer workspace")
        return known[name], False
    base = known.get("default") or run.root
    folder = base.parent / f"{base.name}-{name}"
    if folder.exists():
        raise Problem(f"{folder} already exists, but no jj workspace is at it: delete it first, or give another name")
    if revision is None:
        run_common.working_parents(run.root)
    r = run_common.jj(run.root, "workspace", "add", "--name", name, "-r", revision or "@-", str(folder))
    if r.returncode != 0:
        raise Problem(f"could not add the workspace {name}: {r.stderr.strip()}")
    try:
        parents = run_common.working_parents(folder)
        if revision and re.fullmatch(r"[0-9a-f]{40}", revision) and parents != [revision]:
            raise run_common.Problem(f"workspace {name} opened on {parents[0][:12]} instead of {revision[:12]}")
    except run_common.Problem as exc:
        run_common.jj(run.root, "workspace", "forget", name, snapshot=False)
        shutil.rmtree(folder, ignore_errors=True)
        raise Problem(f"workspace {name} did not open at a valid parent commit: {exc}") from None
    return folder, True


RETAINED_WRITER_INPUT = re.compile(r"^[0-9a-f]{64}$")


def _is_retained_writer_input(root: Path, raw: Path, resolved: Path) -> bool:
    """Whether RAW/RESOLVED names an immutable retained run input under .git/itl-writer-v1/run-inputs/<sha256>."""
    if raw.is_symlink():
        return False
    try:
        rel = resolved.relative_to(root.resolve())
    except ValueError:
        return False
    return (
        len(rel.parts) == 4
        and rel.parts[:3] == (".git", "itl-writer-v1", "run-inputs")
        and bool(RETAINED_WRITER_INPUT.fullmatch(rel.parts[3]))
    )


def brief_named(run: Run, file: str, workspace: str | None) -> str:
    """How the agent is told where the brief is: by its path in the checkout when it is inside this one (the same
    path in a workspace, where it must then be committed), else by its absolute path. Within `.git`/`.jj`, only an
    immutable retained writer input (`.git/itl-writer-v1/run-inputs/<64-hex>`, non-symlink) is accepted."""
    raw = Path(file).expanduser()
    if not raw.is_absolute():  # from where the command was typed, else from the checkout's root
        raw = next((p for p in (Path.cwd() / raw, run.root / raw) if p.exists() or p.is_symlink()), raw)
    root_resolved = run.root.resolve()
    try:
        raw_rel = (raw.parent.resolve() / raw.name).relative_to(root_resolved)
    except ValueError:
        raw_rel = None
    path = raw.resolve()
    if not path.is_file():
        raise Problem(f"no brief at {file}")
    if raw_rel is not None and raw_rel.parts[:1] in ((".git",), (".jj",)):
        if not _is_retained_writer_input(run.root, raw, path):
            raise Problem(f"the brief {raw_rel} cannot point into repository metadata ({raw_rel.parts[0]})")
        return str(path)
    try:
        rel = path.relative_to(root_resolved)
    except ValueError:
        return str(path)
    if rel.parts[:1] in ((".git",), (".jj",)):
        if not _is_retained_writer_input(run.root, raw, path):
            raise Problem(f"the brief {rel} cannot point into repository metadata ({rel.parts[0]})")
        return str(path)
    if workspace:
        known = run_common.workspaces(run.root).get(workspace)
        if known is not None:
            if not (known / rel).is_file():
                raise Problem(f"the brief {rel} is not in the workspace {workspace} ({known}): bring it there, or give a "
                              f"file outside the checkout")
        elif (run_common.jj(run.root, "file", "show", "-r", "@-", str(rel)).returncode != 0
              or run_common.jj(run.root, "diff", "-r", "@", "--name-only", "--", str(rel)).stdout.strip()):
            raise Problem(f"the brief {rel} is not committed as it stands, and the workspace {workspace} is made from this "
                          f"line's last commit: commit it first (`sync.py commit --only {rel} -m ...`)")
    return str(rel)


def claim_workspace(folder: Path, workspace: str, marker: Path, scope: str, claim: dict) -> None:
    """Write the marker of the case a Proof Workflow workspace is at work for. A case's own workspace belongs to that
    case for good: a start for another one is refused. A proving session's workspace (proving.py) takes one case a
    turn, so its marker is replaced by the next turn's: until 2026-12-06 it was refused as any other, and the second
    case of a proving session could not start. It is replaced only while no loop is at work in the folder, since the
    marker is what a turn's landing is held to (landing.phase_scope)."""
    if marker.is_file() and marker.stat().st_size and json.loads(marker.read_bytes())["case"] != claim["case"]:
        if not proving.is_workspace(workspace):
            raise Problem("this workspace belongs to a different project comparison")
        at_work = run_common.loops_in(folder)
        if at_work:
            raise Problem(f"the proving session's workspace {workspace} is at work for another case (pid {at_work[0]}): a "
                          f"proving session has one turn at a time")
        changed = run_common.jj(folder, "diff", "-r", "@", "--name-only")
        if changed.returncode or any(not landing.regenerable(folder, f) for f in changed.stdout.splitlines() if f.strip()):
            raise Problem(f"cannot hand {workspace} to another PR: its previous turn's work is not known to be clean")
    marker.write_text(scope)


def has_session(folder: Path, client: str, session: str) -> bool:
    """Whether SESSION exists for CLIENT in FOLDER: Claude Code's transcript of it there, or a binding to a Codex thread or Agy conversation."""
    if client in ("codex", "agy"):
        bound = agent_client.binding(session, folder)
        return bound is not None and bound.get("client") == client
    return run_common.transcript(folder, session).exists()


def fork_source(root: Path, client: str, session: str) -> Path | None:
    """The folder that holds SESSION for CLIENT, for a run that is to start as a fork of it: ROOT or a workspace of
    its repository, whichever has Claude Code's transcript of the session (claude) or the binding of the session to
    a Codex thread (codex) or Agy conversation (agy). None when none has. A fork is made on the client of the session
    it copies, so a session found for another client alone is no source. For Codex and agy the folder is what the fork
    needs (agent_client.py fork --of-cwd); Claude Code finds a transcript wherever on the machine it is, and the
    folder only says whose it is. Nothing is written, and only the binding is read. The brief queue asks the same
    before it starts a family's proving session as a fork of the session its cases come from."""
    folders = [root, *(f for f in run_common.workspaces(root).values() if f and f != root)]
    for folder in folders:
        if folder.is_dir() and has_session(folder, client, session) \
                and (client not in ("codex", "agy") or (agent_client.binding(session, folder) or {}).get("client") == client):
            return folder
    return None


def open_domain(queue):
    return (queue.get("phase") == "domain" and (queue.get("settings") or {}).get("ending") == "open")


def verbatim_domain(queue):
    return (queue.get("phase") == "domain" and queue.get("kind") == "product"
            and (queue.get("settings") or {}).get("prompt") == "verbatim"
            and queue["settings"].get("proofMode") in ("single-parent", "as-briefed"))


def start_texts(run, a, data, new, *, verbatim=False, open_ended=False):
    """Read the requested messages and check whether they apply to a new or continued session."""
    prompt = text_of(a.prompt, a.prompt_file, "--prompt", verbatim=verbatim)
    given = text_of(getattr(a, "continue"), a.continue_file, "--continue", verbatim=verbatim)
    if new and prompt is None:
        raise Problem("a new run needs its first text: --prompt TEXT or --prompt-file FILE")
    if not new and given is not None:
        raise Problem(f"the run {run.name} has its continue message, which a person changes from their own terminal "
                      f"(`single_run.py message {run.name} --file FILE`): `start` continues the run with the message as it stands")
    if not new and (a.session or a.fork):
        raise Problem(f"the run {run.name} has its session ({data['session']}), which `start` continues: a run of "
                      f"another name starts another session")
    if a.session and a.fork:
        raise Problem("--session continues a session and --fork starts from a copy of one: give one of them")
    for flag, value in (("--session", a.session), ("--fork", a.fork)):
        if value and not run_common.SESSION.fullmatch(value):
            raise Problem(f"{flag}: not a session id: {value}")
    if new and given is None and open_ended:
        given = OPEN_CONTINUE + "\n"
    return prompt, given


def claim_start_scope(run, folder, workspace, data, new, extra, prompt, given):
    """Bind a project workspace to the producer and include the declared outputs in the messages."""
    narrowed = None   # for a delegated case under a declared view: whether its checkout holds only the view
    claimed = None    # for a case of the proof line: the case it was started for, kept where its session's checkout is not
    if workspace and workspace.startswith("proof-line-"):
        marker = folder / "verification/.state/assembly-worker"
        marker.parent.mkdir(parents=True, exist_ok=True)
        scope = os.environ.get("ITL_PROOF_SCOPE")
        if not new and (data.get("queue") or {}).get("openCases"):
            if data.get("landed") and not scope:
                raise Problem("this PR checkpoint has landed; the dispatcher reacquires its proving session")
            original = data["scope"]
            actual = json.loads(scope) if scope else None
            if actual is None and marker.is_file():
                actual = json.loads(marker.read_bytes())
            actual = actual or {}
            if any(actual.get(k) != original.get(k) for k in ("case", "generation", "producer")):
                raise Problem("another case owns this checkout; the dispatcher resumes the PR with its own scope")
        if scope:
            sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
            from assembly_records import identity
            claim = json.loads(scope)
            identity({"labels": {"proof-line": [claim["case"]], "proof-generation": [claim["generation"]],
                                 "proof-producer": [claim["producer"]]}})
            claim_workspace(folder, workspace, marker, scope, claim)
            claimed = {k: claim.get(k) for k in ("case", "generation", "producer")}
            # Taken out of the environment here: the loop this command starts, and the session the loop starts,
            # inherit what is left, and the list of what a worker is not shown is not for the worker to read.
            given_view = os.environ.pop("ITL_PROOF_VIEW", None)
            if given_view:
                # Before anything is generated: the checkout is made to hold only the view the round declared for
                # this case (worker_view.py). When that cannot be done the run starts all the same, in a whole
                # checkout, and its record says so. Keep any other brief's
                # accepted instructions and attached inputs out even then.
                tree = json.loads(given_view)
                narrowed = ({"enforced": False, "why": tree["unresolved"], "view": tree.get("view")} if tree.get("unresolved")
                            else worker_view.materialize(run.root, folder, tree))
                if not narrowed["enforced"] and any((folder / "briefs" / kind).exists() or (folder / "briefs" / kind).is_symlink()
                                                    for kind in ("accepted", "artifacts")):
                    raise Problem("cannot isolate brief inputs in this worker's narrowed checkout")
            if new:
                # The phase is told what it may put on the line, from the declaration its landing is checked
                # against (jobs/assembly_records.py, PHASE_RULES): in its first text, and in its continue message,
                # which is all a cycle after a compaction is given.
                from assembly_records import outputs_text
                stage = next((s for s in ("generate", "setup") if (extra or {}).get(s)), "domain")
                try:
                    told = outputs_text(run.root, claim, stage)
                except (OSError, ValueError, KeyError) as e:
                    raise Problem(f"the {stage} phase of {claim['case']} cannot be told its outputs: {e}")
                if prompt is not None:
                    prompt = prompt.rstrip() + "\n\n" + told + "\n"
                given = (given if given is not None else DEFAULT_CONTINUE).rstrip() + "\n\n" + told + "\n"
        else:
            marker.touch()
    return claimed, narrowed, prompt, given


def ready_start_workspace(run, folder, workspace, new, made, pinned=False):
    """Bring a continued workspace onto the line when possible and check that its loop can start."""
    # A run restarted in its own workspace starts from the line when it can (VF-070, item 7): what the watcher
    # collected for it while it was stopped (its jobs' results) is committed on the line, not in the workspace, and an
    # agent that does not see it reads "recorded on another head", or waits for a commit that is already there. Moved
    # only when the workspace's own commits are landed and nothing is left uncommitted in it; otherwise `start` says so.
    onto = None
    if not new and workspace and not made and not pinned:
        try:
            onto = landing.onto_line(run.root, workspace)
        except run_common.Problem as e:
            onto = (f"left where it is: {e}" + ("; `single_run.py land` and then `start` bring in what the line has since"
                                                 if "commits the line lacks" in str(e) else ""))
    script = folder / "llm-dlc" / "tools" / "feature-loop.sh"
    try:
        knows = "single-agent)" in script.read_text()
    except OSError:
        knows = False
    if not knows:
        raise Problem(f"{script} has no single-agent loop: {folder} is on a line from before it was added")
    at_work = run_common.loops_in(folder)
    if at_work:
        raise Problem(f"another loop is at work in {folder} (pid {at_work[0]}): two loops in one working copy commit over "
                      f"each other. --workspace NAME gives this run a folder of its own")
    return onto


def start_client(run, a, data, new, folder):
    """Resolve the model and the client session that can be continued or forked in this workspace."""
    # The client is chosen once, when the run starts, and a run keeps it: a session belongs to the client that began it.
    client = data.get("client") or a.client or "claude"
    if a.client and a.client != client:
        raise Problem(f"the run {run.name} is {client}'s: a run keeps the client it started with. A new piece of work "
                      f"with the other client takes another name")
    try:
        resolved = agent_client.plan(client, a.model or data.get("model") or MODEL, a.effort or data.get("effort") or EFFORT)
    except agent_client.Problem as e:
        raise Problem(str(e))
    # A fork is made on the client of the session it copies (the user, 2026-12-06: a family's cases follow their
    # parent's client). Codex and agy fork the thread or conversation a session is bound to, so the binding has to be
    # found, in this checkout or a workspace of its repository; a session that only Claude Code has is refused, and
    # so is the reverse.
    projects = run_common.transcript(folder, "x").parents[1]
    fork_folder, label = None, ("Codex" if client == "codex" else "Agy" if client == "agy" else "Claude Code")
    if new and a.fork and client in ("codex", "agy"):
        fork_folder = fork_source(run.root, client, a.fork)
        if fork_folder is None and list(projects.glob(f"*/{a.fork}.jsonl")):
            raise Problem(f"session {a.fork} is a Claude Code conversation, and a {label} session cannot start as a fork of one: "
                          f"a fork is made on the parent's own client. Start this run with Claude Code, or give {label} the "
                          f"brief and the prompt, which is the handoff both clients read")
        if fork_folder is None:
            raise Problem(f"no {label} session {a.fork} to fork: no workspace of this repository has a binding of it "
                          f"(llm-dlc/loop-summaries/agent-sessions/{a.fork}.json)")
    if new and a.fork and client == "claude" and not list(projects.glob(f"*/{a.fork}.jsonl")):
        if other := next((c for c in ("codex", "agy") if fork_source(run.root, c, a.fork)), None):
            raise Problem(f"session {a.fork} is a {'Codex' if other == 'codex' else 'Agy'} session, and a Claude Code session cannot start as a fork of one: a fork "
                          f"is made on the parent's own client. Start this run with --client {other}")
    if client in ("codex", "agy"):
        # As a brief's run checks before a Codex or agy stream starts: the client is there, and in the folder the
        # agent works in it is given this checkout's instruction file whole (CLAUDE.md for Codex, GEMINI.md for agy;
        # nothing shadows it, nothing is cut off).
        problems = run_common.codex_ready(folder) if client == "codex" else run_common.agy_ready(folder)
        if problems:
            raise Problem("; ".join(problems))
        # A run that has had a thread or conversation continues it. With its binding gone, the loop would start a new
        # one and give it the continue message: a session that knows nothing of the run, with nothing to say so.
        if not new and thread_named(data) and not agent_client.binding(data.get("session") or "", folder):
            unit = "Codex thread" if client == "codex" else "Agy conversation"
            raise Problem(f"the run {run.name} had a {unit} ({thread_named(data)}), and the folder no longer says which "
                          f"({folder}/llm-dlc/loop-summaries/agent-sessions/{data.get('session')}.json is gone): a new thread "
                          f"would know nothing of the run. Start the rest as a new run, by another name, with what was "
                          f"reached written into its prompt or brief")
    if new:
        if a.session and client in ("codex", "agy") and not has_session(folder, client, a.session):
            raise Problem(f"no {label} session {a.session} of {folder} to continue (llm-dlc/loop-summaries/agent-sessions there)")
        if a.session and client == "claude" and not run_common.transcript(folder, a.session).exists():
            raise Problem(f"no session {a.session} of {folder} to continue ({run_common.transcript(folder, a.session).parent})")
        if a.fork and client == "claude" and not list(projects.glob(f"*/{a.fork}.jsonl")):
            raise Problem(f"no transcript of session {a.fork} to fork, under {projects}")
    return client, resolved, fork_folder


def start_queue_record(a, data):
    """Read the queue settings for the new leg or keep the existing record."""
    # What the brief queue started this run for (its entry, phase and kind) and with which settings, each with where
    # it came from: the run's record names them, whatever the kinds' settings are changed to later. A run started by
    # hand has none, and a leg keeps the first one's unless the queue gives its own.
    queued_as = data.get("queue")
    if getattr(a, "queue_record", None):
        try:
            queued_as = json.loads(a.queue_record)
        except ValueError:
            raise Problem("--queue-record takes the brief queue's record of the start, as JSON")
        if not isinstance(queued_as, dict):
            raise Problem("--queue-record takes the brief queue's record of the start, as a JSON object")
    return queued_as


def prepare_leg_files(run, new, prompt, given, owes):
    """Write the messages and clear the conductor files belonging to the previous leg."""
    run.dir.mkdir(parents=True, exist_ok=True)
    set_message(run, given or (run.message.read_text() if run.message.exists() else DEFAULT_CONTINUE + "\n"),
                "at the start" if new else "at a restart")
    # A copy that has not had the run's first text yet is still owed it, whether an earlier leg made the copy or this
    # one has to (cmd_loop): the text says which checkout is the copy's own, where the session it was copied from
    # worked in another. A restart that gives no text keeps the one the run began with.
    owed = prompt is None and not new and bool(owes.get("firstText")) and run.first.exists()
    if not owed:
        write(run.first, prompt or run.message.read_text())
    with conductor.command_lock(run.dir):
        # Commands sent as the old leg exited never belong to its successor.
        leg = len(run.read().get("legs") or [])
        for name in ("commands", "commands.taken"):
            path = run.dir / name
            if path.exists():
                path.rename(run.dir / f"{name}.{leg}.{time.time_ns()}.unconfirmed")
        for stale in ("events.jsonl", "ended.seen", *[p.name for p in run.dir.glob("verdict-*.json")]):
            (run.dir / stale).unlink(missing_ok=True)
    return owed


def setup_wait_gate(run: Run) -> dict | None:
    """When an existing setup run has an active `setup-waits` marker for its current leg with a job that can still
    settle by itself (`queue_keeping.setup_wait`), return that batch summary so premature watcher continues are
    gated on batch settlement. Rows that wait on someone (held, an unanswered question, a job nobody can find) do
    not hold the setup agent back."""
    data = run.read()
    if not data or not data.get("session"):
        return None
    if not (data.get("setup") or (data.get("queue") or {}).get("phase") == "setup"):
        return None
    folder = Path(data.get("folder") or run.root)
    marker_path = folder / "verification/.state/setup-waits" / f"single-{run.name}.json"
    if not marker_path.is_file():
        return None
    try:
        marker = json.loads(marker_path.read_bytes())
    except (OSError, ValueError):
        return None
    if not isinstance(marker, dict) or marker.get("leg") != len(data.get("legs") or []):
        return None
    status = queue_keeping.queue(run.root)
    batch, mover = queue_keeping.setup_wait(run, status)
    return batch if mover == "jobs" else None


def _setup_wait_problem(run: Run, pending: dict) -> Problem:
    unsettled = [f"{j['job']} ({j['state']})" for j in pending.get("jobs") or []
                 if j.get("state") not in queue_keeping.job_batch.SETTLED]
    sample = ", ".join(unsettled[:4]) + (" …" if len(unsettled) > 4 else "")
    return Problem(
        f"setup run {run.name} still waits on {pending['left']} unsettled job(s) in batch {pending['batch']}"
        + (f" ({sample})" if sample else "")
        + f": wait for settlement (`single_run.py jobs {run.name}`) before continuing, or pass --force to override"
    )


def _final_session(run, queued, folder, workspace, new, data, a, client, session, prompt, given):
    """The single final pass belongs to the original domain conversation."""
    handover = queued.get("finalReview") or {}
    owner = Run(run.root, handover.get("domainRun") or "")
    reviewer = Run(run.root, handover.get("reviewRun") or "")
    domain = owner.read()
    if (owner.running() or reviewer.running() or run.name in (owner.name, reviewer.name)
            or domain.get("landed") or not workspace or domain.get("workspace") != workspace
            or session != domain.get("session") or not queued.get("watcherLanding") or a.fork
            or any((getattr(a, field) or data.get(field)) != domain.get(field) for field in ("model", "effort"))
            or (a.cycles if a.cycles is not None else data.get("cycles")) != 1
            or client != domain.get("client") or not has_session(folder, client, session)):
        raise Problem("final review requires one cycle in the original stopped domain session and workspace")
    if not new or not prompt or not given:
        raise Problem("a final review starts once with its own first and continuation messages")
    if client in ("codex", "agy"):
        thread = (agent_client.binding(session, folder) or {}).get("thread")
        if not thread or thread_named(domain) not in (None, thread):
            raise Problem("the binding no longer identifies the original domain conversation")
        return thread


def cmd_start(run: Run, a: argparse.Namespace, extra: dict | None = None) -> int:
    from writer_workspace import configured
    if getattr(a, "queue_record", None) and not run.read().get("session"):
        queue_keeping.require_clear_keeper(run.root)
    previous = run.read()
    selected = managed_recording.select(run.root, start_queue_record(a, previous),
                                        folder=previous.get("folder") if previous.get("session") else None)
    selected.require()
    if authority := configured(run.root):
        import sync
        import writer_runs
        if refusal := run_common.nested_run_refusal(f"single_run.py start {run.name}"):
            raise Problem(refusal)
        if not getattr(a, "force", False) and (pending := setup_wait_gate(run)):
            raise _setup_wait_problem(run, pending)
        try:
            cmd = writer_runs.register(authority,sync.services(),run,a,extra=extra)
            if getattr(a,"queue_leg",False):
                print(json.dumps({"run":run.name,"legCommand":cmd["id"],"state":cmd["state"]}))
                return 0
            reply = writer_runs.drive_inline(sync.services(),authority,cmd)
            print(json.dumps(reply))
            return 1 if reply.get("state")=="launch_unknown" else 0
        except (OSError, ValueError, sqlite3.Error) as exc:
            if (extra or {}).get("review") and isinstance(
                exc, (TimeoutError, BlockingIOError, ConnectionError, sqlite3.OperationalError)
            ):
                print(f"temporary review launch failure: {exc}", file=sys.stderr)
                return os.EX_TEMPFAIL
            raise Problem(str(exc)) from exc
    return _start(run,a,extra)


def _start(run: Run, a: argparse.Namespace, extra: dict | None = None, ticket=None) -> int:
    if refusal := run_common.nested_run_refusal(f"single_run.py start {run.name}"):
        raise Problem(refusal)
    data = run.read()
    if run.running():
        print(f"the run {run.name} is already under way (pid {data['loop']['pid']}): `single_run.py wait {run.name}`")
        return 0
    if not getattr(a, "force", False) and (pending := setup_wait_gate(run)):
        raise _setup_wait_problem(run, pending)
    new = not data.get("session")
    queued_as = start_queue_record(a, data)
    prompt, given = start_texts(run, a, data, new, verbatim=verbatim_domain(queued_as or {}),
                                open_ended=open_domain(queued_as or {}))
    workspace = a.workspace or data.get("workspace")
    if not new and a.workspace and a.workspace != data.get("workspace"):
        raise Problem(f"the run {run.name} works in {data.get('workspace') or 'this checkout'}, where its session is: "
                      f"a run of another name works elsewhere")
    brief = brief_named(run, a.brief, workspace) if a.brief else data.get("brief")
    workspace_began = time.time()
    final = (queued_as or {}).get("phase") == "final"
    if (data.get("queue") or {}).get("phase") == "final" and not final:
        raise Problem("a final review cannot resume as a different phase")
    is_review = bool(final or (extra or {}).get("review") or data.get("review"))
    selected_parent = ticket[1]["payload"]["parent"] if ticket else getattr(a, "start_revision", None)
    private_head = ticket[1]["payload"].get("privateHead") if ticket else None
    folder, made = ((workspace_folder(run, workspace, None if (is_review or private_head) else selected_parent)
                     if (ticket or selected_parent) else workspace_folder(run, workspace))
                    if workspace else (run.root, False))
    managed_recording.select(run.root, queued_as, folder=folder).require()
    workspace_seconds = time.time() - workspace_began
    claimed, narrowed, prompt, given = claim_start_scope(run, folder, workspace, data, new, extra, prompt, given)
    onto = (ready_start_workspace(run, folder, workspace, new, made, pinned=True) if ticket else
            ready_start_workspace(run, folder, workspace, new, made, pinned=is_review))
    if ticket:
        parents = run_common.working_parents(folder)
        if review := ticket[1]["payload"].get("review"):
            import writer_runs
            writer_runs.check_review_workspace(ticket[0], folder, review)
        elif private_head:
            if parents != [private_head] or not landing.is_ancestor(run.root, selected_parent, private_head):
                raise Problem("the private workspace changed since the continuation head was selected")
        elif is_review:
            if not parents or not landing.is_ancestor(run.root, selected_parent, parents[0]):
                raise Problem("the review workspace does not descend from the authorized parent")
        elif parents != [selected_parent]:
            raise Problem("the opened workspace does not have the authorized parent")
    # The writer can retain the approved Markdown outside this checkout. Check
    # the inputs in the actual leg's workspace just before reserving the leg.
    import early_setup
    if early_setup.is_workspace(workspace) or (queued_as or {}).get("earlySetup"):
        if not queued_as or queued_as.get("phase") != "setup" or not ((extra or {}).get("setup") or data.get("setup")):
            raise Problem("an advance preparation workspace is reserved for its setup phase")
        queue_data = queue_state.read(run.root)
        owner = next((e for e in queue_data["entries"] if e["name"] == queued_as.get("entry")), None)
        if why := early_setup.launch_refusal(run.root, queue_data, owner, run.name, queued_as.get("earlySetup"), workspace):
            raise Problem(why)
    try:
        attachments = (queued_as or {}).get("artifacts")
        brief_artifacts.check(folder, attachments)
        if ticket and attachments:
            brief_artifacts.check(run.root, attachments, revision=private_head or selected_parent)
    except (brief_artifacts.Problem, OSError) as exc:
        raise Problem(str(exc)) from None
    client, resolved, fork_folder = start_client(run, a, data, new, folder)
    session = data.get("session") or a.session or str(uuid.uuid4())
    if final:
        final_thread = _final_session(run, queued_as, folder, workspace, new, data, a, client, session, prompt, given)
    # A session that is continued near its compaction point is compacted before the leg's first text, not in the
    # middle of its first cycle (the brief queue asks for it at a handover: handover, handoverCompactAt). It is this
    # leg's alone: a later `start` compacts first only when it is asked again.
    # A run that starts as a fork may ask for it too (since 2026-12-06): the fork's copy is compacted straight after
    # the fork, before the run's first text, and the session it was made from is not touched. That belongs to the
    # fork and not to the leg, and so does the run's first text, which says which checkout is the copy's own: the
    # run's record keeps what the copy is still owed (`forkOwes`), and cmd_loop clears it from what a leg did. A leg
    # that ended with the copy made and not compacted, or compacted and not yet given its first text (a login that
    # ran out at the compaction, an interrupt), is followed by one that does what is left. Until the review of
    # 2026-12-06 this was read off whether the session existed: once the copy was there, a restart sent it the
    # continue message, uncompacted, and the first text was never sent.
    fork_of = a.fork if new else data.get("fork")
    fork_compact = bool(fork_of) and (bool(getattr(a, "compact_first", False)) if new else bool(data.get("forkCompact")))
    owes = ({"compaction": fork_compact, "firstText": True} if new else dict(data.get("forkOwes") or {})) if fork_of else {}
    fork_pending = bool(fork_of) and (new or not has_session(folder, client, session))   # the copy has still to be made
    compact_first = bool(getattr(a, "compact_first", False)) or bool(owes.get("compaction"))
    if compact_first and new and not a.session and not a.fork:
        raise Problem("--compact-first compacts the session a run continues, or the copy a fork starts from, before its "
                      "first text: this run starts a new session, which has nothing to compact (give --session ID or "
                      "--fork ID, or leave it out)")
    memory = a.memory or data.get("memory") or doctor.budget(doctor.machine())["loopMemory"]
    compact_at = getattr(a, "compact_at", None) or data.get("compactAt")
    try:
        agent_client.tokens(compact_at)
    except agent_client.Problem as e:
        raise Problem(f"--compact-at: {e}")
    # A leg keeps the limits of the leg before unless it is given its own: a bare `start NAME` on a run that had
    # stopped used to drop its count of cycles and turn its verification queue back on, with nothing to say so.
    kept = []
    cycles = a.cycles if a.cycles is not None else None
    if cycles is None and not new and data.get("cycles"):
        cycles = data["cycles"]
        kept.append(f"cycles: {cycles}, as the leg before (--cycles N changes it, --cycles 0 removes the limit)")
    cycles = cycles or None  # 0 is no limit
    queue = "off" if a.no_verification else "on" if is_default(run.root) else "off: this checkout is not the default workspace"
    if not new and not a.no_verification and not a.verification and data.get("verification") == "off":
        queue = "off"
        kept.append("verificationQueue: off, as the leg before (--verification turns it on)")

    reserved_budget = False
    spawn_attempted = False
    if ticket:
        import writer_runs
        if not writer_runs.reserve(ticket[0],run,ticket[1],folder):
            raise Problem("the launch already has a reservation. Reconcile its controller receipt")
        reserved_budget = True
    try:
        owed = prepare_leg_files(run, new, prompt, given, owes)
        base = change_id(folder)
        leg_model = a.model or data.get("model") or MODEL
        leg_effort = a.effort or data.get("effort") or EFFORT
        is_durable_leg = bool(queued_as and queued_as.get("definitionSha256"))
        prior_legs = [dict(x) for x in (data.get("legs") or [])]
        leg_override = bool(
            prior_legs
            and (
                (data.get("model") and leg_model != data.get("model"))
                or (data.get("effort") and leg_effort != data.get("effort"))
                or (data.get("client") and client != data.get("client"))
            )
        )
        if leg_override:
            for prev in prior_legs:
                prev.setdefault("client", data.get("client") or client)
                prev.setdefault("model", data.get("model") or MODEL)
                prev.setdefault("runs", data.get("runs") or prev["model"])
                prev.setdefault("effort", data.get("effort") or EFFORT)
        leg_entry = {
            "started": conductor.now(),
            "first": "the prompt" if prompt or owed else "the continue message",
            "base": base,
            **({"compactFirst": True} if compact_first else {}),
        }
        if is_durable_leg or leg_override:
            leg_entry.update({
                "client": client,
                "model": leg_model,
                "runs": resolved["model"],
                "effort": leg_effort,
            })
        if queued_as and queued_as.get("definitionSha256"):
            leg_entry["definitionSha256"] = queued_as["definitionSha256"]
        if queued_as and queued_as.get("briefRevision") is not None:
            leg_entry["briefRevision"] = queued_as["briefRevision"]
        legs = prior_legs + [leg_entry]
        if claimed is not None:
            run.update(scope=claimed)   # the landing reads the case from here, and refuses a marker that names another (landing.integrate)
        if narrowed is not None:
            # One record a leg, and the run's own says what held for all of them: a leg that started in a whole checkout
            # is not made good by a later one that was narrowed.
            views = [*(data.get("views") or ([data["view"]] if data.get("view") else [])), {**narrowed, "leg": len(legs)}]
            run.update(views=views, view={**{k: v for k, v in narrowed.items() if k not in ("hide", "watch")}, "enforced": all(v.get("enforced") for v in views),
                                          **({"why": next(v["why"] for v in views if not v.get("enforced") and v.get("why"))}
                                             if any(not v.get("enforced") and v.get("why") for v in views) else {})})
        run.update(name=run.name, session=session, fork=fork_of, continued=bool(a.session) or data.get("continued", False),
                   # For a fork: where the session it copies is bound to its Codex thread (the loop's fork needs the
                   # folder), and whether the copy is compacted before the first text, whichever leg makes the fork.
                   forkFolder=str(fork_folder) if fork_folder else data.get("forkFolder"), forkCompact=fork_compact,
                   # What the copy is still owed before the run goes on as any run does (cmd_loop clears it).
                   **({"forkOwes": owes} if fork_of else {}),
                   folder=str(folder), workspace=workspace, brief=brief, model=a.model or data.get("model") or MODEL,
                   client=client, runs=resolved["model"],
                   effort=a.effort or data.get("effort") or EFFORT, memory=memory, cycles=cycles,
                   verdictWait=a.verdict_wait or data.get("verdictWait") or VERDICT_WAIT, verification=queue,
                   base=data.get("base") or base, legs=legs, told=[], lastSummary=None, loop=None,
                   stopAsked=None,  # a stop was asked of the leg before, not of this one (cmd_stop)
                   **({"launchIntent":ticket[1]["id"],"startRevision":selected_parent,
                       "memberGeneration":ticket[1]["payload"]["memberGeneration"]} if ticket else {}),
                   # A new leg's commits are not landed yet, whatever an earlier leg's landing left here: the queue's
                   # domain-land step reads this, and once skipped the leg's commits for a landing of the leg before.
                   landed=None, changePlan=getattr(a, "change_plan", None) or data.get("changePlan"),
                   compactFirst=compact_first,
                   **({"queue": queued_as} if queued_as else {}),
                   **({"finalThread": final_thread} if final else {}),
                   **({"compactAt": compact_at} if compact_at else {}),
                   **({"interval": a.summary_interval} if a.summary_interval else {}), **(extra or {}))
        # Join to the existing cycle-start event by leg. Measurements do not change
        # the controller's replayable run record or event sequence.
        with contextlib.suppress(OSError):
            with (run.dir / "workspace-timing.jsonl").open("a") as stream:
                stream.write(json.dumps({"leg": len(legs), "began": workspace_began, "created": made,
                                         "workspaceSeconds": workspace_seconds, "launch": time.time()}) + "\n")
        intent = ["--launch-intent", ticket[1]["id"]] if ticket else []
        # Once spawn starts, a lost acknowledgement is ambiguous. Keep the slot
        # until the controller or stop reconciliation proves the leg ended.
        spawn_attempted = True
        pid = run_common.detached([sys.executable, str(Path(__file__).resolve()), "--root", str(run.root), "loop", run.name, *intent],
                             run.root, run.dir / "loop.log")
        run.update(loop={"pid": pid, "started": legs[-1]["started"], "log": str(run.dir / "loop.log"),
                         **({"launchIntent":ticket[1]["id"], "processIdentity":writer_runs.process_identity(pid)} if ticket else {})})
        if ticket:
            writer_runs.started(ticket[0],run,ticket[1]["id"],pid)
    except BaseException:
        if reserved_budget and not spawn_attempted:
            writer_runs.release_host_budget(run.root, run.name)
        raise
    data = run.read()
    print(json.dumps({
        "started": run.name, "pid": pid, "session": session, "newSession": new and not a.session,
        "forkOf": data["fork"] if new else None, "folder": str(folder),
        "workspace": workspace, **({"workspaceMade": "now, from this line's last commit"} if made else {}),
        **({"workspaceOntoLine": onto} if onto else {}),
        "client": client, "model": data["model"], **({"runs": resolved["model"]} if resolved["model"] != data["model"] else {}),
        "effort": data["effort"], **({"compactAt": compact_at} if compact_at else {}), "memory": memory,
        "cycles": cycles or "no limit",
        **({"compactFirst": ("manual compaction requested but skipped for agy, which compacts automatically during work"
                             if client == "agy" else
                             f"the fork's copy of session {fork_of} is compacted straight after the fork, before the run's "
                             f"first text; session {fork_of} itself is not touched: its "
                             f"{'thread and its binding are' if client in ('codex', 'agy') else 'transcript is'} only read"
                             if fork_pending else
                             f"the copy of session {fork_of} that an earlier leg made is compacted before the run's first text, "
                             f"which it has not had yet; session {fork_of} itself is not touched"
                             if owes.get("compaction") else "the session is compacted before this leg's first text")} if compact_first else {}),
        **({"forkFolder": data["forkFolder"]} if new and data.get("forkFolder") else {}),
        **({"queue": {k: queued_as[k] for k in ("entry", "phase", "kind") if k in queued_as}} if queued_as else {}),
        "firstCycleTakes": legs[-1]["first"], "continueMessage": run.message.read_text().strip(), "brief": brief,
        "verificationQueue": queue, **({"keptFromTheLegBefore": kept} if kept else {}), **(extra or {}),
        "output": str(run.dir / "loop.log"),
        "next": f"run `python3 llm-dlc/tools/single_run.py wait {run.name}` as a background task"}, indent=1))
    return 0


def lines_from_the_end(path: Path, block: int = 1 << 20):
    """A file's lines, last first, read a block at a time: a session's log can be hundreds of megabytes, and what is
    asked of it here is near its end."""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        at, rest = f.tell(), b""
        while at > 0:
            size = min(block, at)
            at -= size
            f.seek(at)
            pieces = (f.read(size) + rest).split(b"\n")
            rest = pieces[0]  # may be the end of a line that began in the block before
            yield from (line for line in reversed(pieces[1:]) if line.strip())
        if rest.strip():
            yield rest


def session_context(folder: Path, client: str, session: str) -> dict:
    """The size of a session's context as it stands now, for whoever is about to continue it: `contextTokens`, from
    the usage of its last model call (what that call read, and what it wrote), or None with `compactedSince` when
    the session was compacted after that call (what is left is the compaction's summary, whose size no line of the
    log gives), or None when it cannot be known; `basis` says which. Only the usage counts and the compaction marks
    of the session's log are read: no text of it is kept, returned or printed.
      claude: Claude Code's transcript of the session in FOLDER. A call reads input_tokens, cache_read_input_tokens
              and cache_creation_input_tokens (as metrics.py counts a call's context) and adds its output_tokens.
      codex:  the log of the thread bound to the session in FOLDER: the last `token_usage_record`'s total_tokens,
              the figure a `compacted` line gives for the context it replaced.
      agy:    the log of the conversation bound to the session in FOLDER: the last `PLANNER_RESPONSE`'s input, cache
              and output tokens, or a `CHECKPOINT` after it."""
    unknown = {"contextTokens": None}
    try:
        if client == "codex":
            thread = (agent_client.binding(session, folder) or {}).get("thread")
            path = agent_client.rollout_of(thread) if thread else None
            marks = (b'"token_usage_record"', b'"compacted"')
        elif client == "agy":
            thread = (agent_client.binding(session, folder) or {}).get("thread")
            path = agent_client.agy_log_of(thread) if thread else None
            marks = (b'"PLANNER_RESPONSE"', b'"CHECKPOINT"')
        else:
            path = run_common.transcript(folder, session)
            marks = (b'"usage"', b'"compact_boundary"')
        if path is None or not path.is_file():
            return {**unknown, "basis": f"no log of the session {session} for {folder}"}
        for line in lines_from_the_end(path):
            if not any(mark in line for mark in marks):
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if not isinstance(e, dict):
                continue
            if client == "codex":
                compacted = e.get("type") == "compacted"
                holder, keys = (e.get("payload") if e.get("type") == "token_usage_record" else None), ("input_tokens", "output_tokens")
            elif client == "agy":
                compacted = e.get("type") == "CHECKPOINT"
                holder = {"usage": e} if e.get("type") == "PLANNER_RESPONSE" else None
                keys = ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens")
            else:
                compacted = (e.get("type"), e.get("subtype")) == ("system", "compact_boundary")
                holder = e.get("message") if e.get("type") == "assistant" and not e.get("isSidechain") else None
                keys = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
            if compacted:
                return {**unknown, "compactedSince": True, "basis": "compacted after its last model call"}
            usage = holder.get("usage") if isinstance(holder, dict) else None
            if not isinstance(usage, dict):
                continue
            if client == "codex" and usage.get("total_tokens"):
                keys = ("total_tokens",)  # Codex's own sum, the figure a `compacted` line gives
            size = sum(n for n in map(usage.get, keys) if isinstance(n, int) and not isinstance(n, bool))
            if size:  # the client's own note, with every count at zero, says nothing of the context
                return {"contextTokens": size, "basis": "the usage of its last model call"}
    except (OSError, ValueError, TypeError, AttributeError) as e:
        return {**unknown, "basis": f"the session's log could not be read ({type(e).__name__})"}
    return {**unknown, "basis": "its log holds no model call's usage"}


def settle_fork(run: Run) -> None:
    """Clear, from what the leg that just ended did, what a run's forked copy is still owed (`forkOwes`): read from
    the leg's events before the next start removes them. The run's first text is owed until a first cycle has ended
    with a result (the loop's `first-text` event: the text was given and answered). The compaction before it is owed
    until the loop said it ended well, or until the first text was answered: a first cycle that ran on an uncompacted
    copy is not compacted "first" any more, and the loop's own compaction point takes over. A leg that ended earlier
    (the client's login ran out at the compaction, the leg was interrupted, the fork failed) clears nothing, and the
    next leg does what is left."""
    owes = dict(run.read().get("forkOwes") or {})
    if not (owes.get("compaction") or owes.get("firstText")):
        return
    events = conductor.read_events(run.dir)
    if any(e.get("type") == "first-text" for e in events):
        owes = {"compaction": False, "firstText": False}
    elif any(e.get("type") == "compaction" and e.get("when") == "before-first-cycle" and e.get("ok") == "yes" for e in events):
        owes["compaction"] = False
    run.update(forkOwes=owes)


def proof_guidance(queued: dict) -> str:
    """Domain ownership for this leg, delivered beside the person's first and continuation messages."""
    guidance = ownership(queued)
    if open_domain(queued):
        return (guidance + "\n\nThis brief runs until a person holds it. Treat milestones as a foundation for "
                "further work. Record progress and evidence in the results page without declaring completion. "
                "End each cycle's report with the most valuable next direction.").strip()
    return guidance


def ownership(queued):
    if queued.get("phase") != "domain" or queued.get("kind") == "proof-domain":
        return ""
    mode = (queued.get("settings") or {}).get("proofMode")
    if single_parent(queued):
        return ("I trust you to carry this brief through in your own session. Choose how to break down the work "
                "and which step to take next. Use another cycle when you need one. Submit builds, jobs or tests "
                "when needed, and use their results to guide your next decision.\n\n"
                + ("" if open_domain(queued) else
                   "When you reach the stopping point, summarize the outcome and its evidence in your closing message. ")
                + "If a proof is unsuccessful, record the first blocker and what would justify trying again later. "
                "Leave that proof for a later attempt.")
    if mode == "as-briefed" and queued.get("kind") == "pull-requests":
        return ("For a pinned comparison index, use python3 llm-dlc/tools/brief_queue.py project-register REQUEST "
                "in this workspace to register the setup cases. Here prove can queue separate PRs. "
                "See llm-dlc/project-proof.md for registration and waiting. Use one bounded batch wait. "
                "Do independent work or tell the watcher which jobs remain. Avoid sleep loops and runner workdirs.")
    if mode == "two-pr-fork":
        return ("Own the product decisions and evaluate the sealed results. Delegate the full registered proof backlog "
                "for each PR to the brief-lived fork. Group eligible PRs in one round with their controls, allowed "
                "shared writes and stopping conditions. The fork can take a second PR while the first awaits jobs. "
                "Keep blind assessments independent. Follow llm-dlc/project-proof.md.")
    return ""


def cmd_loop(run: Run, launch_intent=None) -> int:
    identity = run.read().get("launchIntent")
    if launch_intent and launch_intent != identity:
        raise Problem("this controller's launch was superseded")
    if identity:
        selection = managed_recording.select(run.root, run.read().get("queue"), folder=run.folder)
        from writer_workspace import configured
        import writer_runs
        authority = configured(run.root)
        if not authority:
            raise Problem("the reserved controller cannot reach its writer authority")
        answer = writer_runs.started(authority,run,identity,os.getpid())
        if answer.get("kind")=="AgentLegEnded":
            return int(answer["status"])
        observation = binding = registry = None
        if selection.gap:
            print(f"single_run.py: ITL recording gap ({selection.gap})", file=sys.stderr)
        if cli := selection.env.get("ITL_EVENT_LEGS"):
            try:
                import run_events
                history = run_events.destination(run.folder, cli)
                import recording_archive
                before = history.changes()["head"]
                binding = run_events.record(authority, run, identity, history)
                managed_recording.annotate(history, binding, selection)
                try:
                    registry = recording_archive.begin(run, history, binding, before, selection)
                except Exception:
                    print("single_run.py: ITL stream registration unavailable", file=sys.stderr)
                    if selection.required:
                        raise
                if not selection.gap or "loop" not in selection.gap:
                    observation = (cli, binding)
            except Exception:
                print("single_run.py: ITL controller observation unavailable", file=sys.stderr)
        refused = selection.required and (selection.gap or not observation)
        code = _loop(run, observation, launch_env=selection.env, refused=bool(refused))
        try:
            writer_runs.ended(authority, run, identity, code)
        except writer_runs.WriterError as exc:
            raise Problem(str(exc)) from exc
        if binding:
            ended = False
            try:
                run_events.record(authority, run, identity, history, ended=True)
                ended = True
            except Exception:
                print("single_run.py: ITL controller exit unavailable, import the writer scan", file=sys.stderr)
            if registry:
                try:
                    cut = recording_archive.seal(run.root, registry, ended=ended)
                    if not cut.get("selections"):
                        print("single_run.py: ITL coverage gap, no bound client turns", file=sys.stderr)
                except Exception:
                    print("single_run.py: ITL snapshot unavailable, retain the workspace and retry the seal",
                          file=sys.stderr)
        return code
    return _loop(run)


def _loop(run: Run, observation=None, *, launch_env=None, refused=False) -> int:
    """The detached process of a run: the loop itself, and afterwards the record of how it ended."""
    with (run.dir / "lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print(f"single_run.py: the run {run.name} is already under way ({run.dir / 'lock'} is held)", flush=True)
            return 1
        return _locked_loop(run, observation, launch_env=launch_env, refused=refused)


def _locked_loop(run: Run, observation=None, *, launch_env=None, refused=False) -> int:
    launch_env = os.environ if launch_env is None else launch_env
    data = run.read()
    folder = Path(data["folder"])
    env = {k: v for k, v in launch_env.items()
           if not k.startswith(("FEATURE_LOOP_", "RUN_STREAMS_", "LOOP_WATCH_", "ITL_EVENT_")) and k not in ("TMUX", "TMUX_PANE")}
    for key in ("FEATURE_LOOP_UNCAPPED", "FEATURE_LOOP_AUTOCOMPACT", "FEATURE_LOOP_UNWATCHED", "FEATURE_LOOP_CONDUCTOR_WAIT",
                "FEATURE_LOOP_TURN_RECEIPTS"):
        if key in launch_env:  # the caller's own word on these stands
            env[key] = launch_env[key]
    # Keep the watcher's invocation and journal out of the agent's worktree.
    if observation:
        env["FEATURE_LOOP_EVENT_CLI"], env["FEATURE_LOOP_EVENT_BINDING"] = observation
        owner = data.get("queue") or {}
        env["FEATURE_LOOP_EVENT_LABEL"] = " ".join(dict.fromkeys(
            str(v)[:48] for v in (owner.get("entry"), run.name, owner.get("phase")) if v))
        # Only the controller can opt the newly bound leg into recording
        # publication attempts. Never forward a parent turn's destination.
        if (launch_env.get("ITL_EVENT_LEGS") == observation[0]
                and launch_env.get("ITL_EVENT_ATTEMPTS") == "1"
                and not launch_env.get("ITL_EVENT_INVOCATION")):
            env["FEATURE_LOOP_EVENT_ATTEMPTS"] = "1"
            if folder_name := launch_env.get("ITL_EVENT_ATTEMPT_ROSTER"):
                env["FEATURE_LOOP_EVENT_ROSTER"] = folder_name
    env.pop("ITL_SETUP_ROUTING_INDEX",None)
    env.pop("ITL_BRIEF_PHASE", None)
    env.pop("ITL_EARLY_SETUP", None)
    phase_owner = data.get("queue") or {}
    if phase_owner.get("phase") == "setup" and phase_owner.get("earlySetup"):
        env["ITL_EARLY_SETUP"] = json.dumps(phase_owner["earlySetup"], sort_keys=True)
    if phase_owner.get("wholeBrief") and phase_owner.get("phase") in ("setup", "domain"):
        env["ITL_BRIEF_PHASE"] = json.dumps({"commission": phase_owner["wholeBrief"], "input": phase_owner["input"],
                                            "phase": phase_owner["phase"], "entry": phase_owner["entry"], "run": run.name})
    if routing_index := (data.get("setup") or {}).get("routingIndex"):
        env["ITL_SETUP_ROUTING_INDEX"] = json.dumps(routing_index)
    if phase_owner.get("phase") == "final":
        env["FEATURE_LOOP_REQUIRE_RESUME"] = data.get("finalThread") or "bound"
    guidance = proof_guidance(phase_owner)
    if phase_owner.get("watcherLanding"):
        guidance = (guidance + "\n\nCommit normally with sync.py commit. Use prepared revisions for jobs and "
                    "evidence. Leave admission and landing to the watcher after review.").strip()
    if verbatim_domain(phase_owner):
        env["FEATURE_LOOP_VERBATIM"] = "1"
    elif guidance:
        env["FEATURE_LOOP_PROOF_GUIDANCE"] = guidance
    if single_parent(phase_owner):
        env["FEATURE_LOOP_SINGLE_PARENT"] = "1"
    env.pop("ITL_CASE_CONTINUE", None)
    if (data.get("queue") or {}).get("openCases"):
        env["ITL_CASE_CONTINUE"] = str(run.continuation(data))
    env["FEATURE_LOOP_LEG"] = str(len(data.get("legs") or []))
    env["FEATURE_LOOP_MEMBER_GENERATION"] = str(data.get("memberGeneration") or 0)
    if env.get("ITL_VIEWER_LIVE_SOCKET") or env.get("ITL_VIEWER_LIVE_SPOOL"):
        env.update(
            ITL_VIEWER_LIVE_CAUSE=data.get("launchIntent") or f"local:{run.name}:{len(data.get('legs') or [])}",
            ITL_VIEWER_LIVE_RUN=run.name,
            ITL_VIEWER_LIVE_ENTRY=phase_owner.get("entry") or run.name,
            ITL_VIEWER_LIVE_PHASE=phase_owner.get("phase") or "domain",
        )
    env.update(LOOP_CONDUCTOR=str(run.dir), FEATURE_LOOP_RECORD_AS=run.loop, FEATURE_LOOP_FIRST=str(run.first),
               FEATURE_LOOP_CONTINUE=str(run.message), FEATURE_LOOP_SESSION=data["session"],
               FEATURE_LOOP_MODEL=data["model"], FEATURE_LOOP_EFFORT=data["effort"],
               FEATURE_LOOP_CLIENT=data.get("client") or "claude",
               FEATURE_LOOP_JUDGE_WAIT=str(data["verdictWait"]))
    if data["memory"] == "none":
        env["FEATURE_LOOP_UNCAPPED"] = "1"
    else:
        env["FEATURE_LOOP_MEMORY_MAX"] = data["memory"]
    if data.get("brief") and not verbatim_domain(phase_owner):
        env["FEATURE_LOOP_BRIEF"] = data["brief"]
    if data.get("compactAt"):
        env["FEATURE_LOOP_COMPACT_AT"] = str(data["compactAt"])
    if data.get("compactFirst"):
        env["FEATURE_LOOP_COMPACT_FIRST"] = "1"
    # The loop is told of the fork while there is one to make, and while the copy is still owed its compaction or
    # the run's first text: it then says the compaction in a fork's words, and says when the first text was answered.
    owes = data.get("forkOwes") or {}
    if data.get("fork") and (owes.get("compaction") or owes.get("firstText")
                             or not has_session(folder, data.get("client") or "claude", data["session"])):
        env["FEATURE_LOOP_FORK"] = data["fork"]
        if data.get("forkFolder"):  # a Codex fork: where the session it copies is bound to its thread
            env["FEATURE_LOOP_FORK_FOLDER"] = data["forkFolder"]
    command = [str(folder / "llm-dlc" / "tools" / "feature-loop.sh"), "single-agent"] + ([str(data["cycles"])] if data.get("cycles") else [])
    # An interrupt (`stop --now`) goes to the whole group: the loop records it and ends, and this process outlives
    # it to record the end.
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: None)
    if refused:
        print("single_run.py: required ITL start unconfirmed. No client dispatched.", file=sys.stderr)
        status = 2
    else:
        p = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL)
        status = p.wait()
    records = sorted((folder / "llm-dlc" / "loop-summaries").glob(f"*-{run.loop}.md"))
    record = str(records[-1]) if records else None
    how = {0: "the run was ended by its watcher, by a stop, or its cycles ran out",
           1: "a turn or a compaction did not end well (a quota, a cut-off, an error of the client), a cycle made no commit "
              "and no verdict came, the session compacted and was stopped, or the loop could not start: the record's "
              "last line says which",
           2: "the loop refused its arguments", SIGN_IN_STATUS: SIGN_IN, 130: "interrupted"}.get(status, "see the loop's output")
    if refused:
        how = "required ITL start unconfirmed. No client dispatched"
    needs = sign_in_needed(run, data) if status == SIGN_IN_STATUS else None
    if needs:
        how = needs["say"]
        needs["told"] = tell_person(needs["say"])
    settle_fork(run)
    loop = {**(run.read().get("loop") or {}), "ended": conductor.now(), "status": status, "record": record,
            **({"needs": needs} if needs else {})}
    if phase_owner.get("phase") == "final":
        # One snapshot pins the committed head and any unfinished work for a delayed handover.
        with contextlib.suppress(OSError):
            template = 'if(empty, "-", commit_id) ++ " " ++ parents.map(|p| p.commit_id()).join(" ")'
            cut = run_common.jj(folder, "log", "--no-graph", "-r", "@", "-T", template)
            if cut.returncode and "working copy is stale" in (cut.stderr or ""):
                import unstale
                if unstale.recover(folder)[0] == 0:
                    cut = run_common.jj(folder, "log", "--no-graph", "-r", "@", "-T", template)
            if not cut.returncode and len(cut.stdout.split()) == 2:
                dirty, loop["finalHead"] = cut.stdout.split()
                if dirty != "-":
                    loop["finalDirty"] = dirty
    legs = list(run.read().get("legs") or [])
    if legs:
        legs[-1] = {**legs[-1], "ended": loop["ended"], "status": status, "record": record, **({"needs": needs["kind"]} if needs else {})}
    with conductor.command_lock(run.dir):
        run.update(loop=loop, legs=legs)
        conductor.append_event(run.dir, type="ended", status=status, record=record, session=data["session"], note=how,
                               **({"needs": needs} if needs else {}))
    return status


# -- a stop that only a person ends

# feature-loop.sh's status when the client's login no longer works (stop_for_sign_in). The loop asks nothing of the
# watcher then, whose own session may be signed out with it, and the run says so before anything else, wherever it
# is read: `wait` (the end's `needs`, and the summary's first line), `list` (first, with the reason), and
# `brief_queue.py status` through people_needed.
SIGN_IN = "a person must sign in"


def sign_in_needed(run: Run, data: dict) -> dict:
    """What a loop that stopped for a sign-in leaves in the run's state: the client, its words, and what to do."""
    said = next((e for e in reversed(conductor.read_events(run.dir)) if e.get("type") == "sign-in"), {})
    client = said.get("client") or data.get("client") or "claude"
    command = agent_client.SIGN_IN_COMMANDS.get(client, f"the {client} client's sign-in")
    reason = said.get("reason") or "the client's login no longer works"
    if (data.get("queue") or {}).get("phase") == "final":
        handover = f"After this final pass use `brief_queue.py next --finished {run.name}` to land the committed work."
        return {"kind": "sign-in", "client": client, "reason": reason, "during": said.get("when"), "since": conductor.now(),
                "next": handover, "say": f"{SIGN_IN} for {client} with `{command}` before its next task. {handover}"}
    then = f"python3 llm-dlc/tools/single_run.py start {run.name}"
    return {"kind": "sign-in", "client": client, "reason": reason, "during": said.get("when"), "since": conductor.now(),
            "next": f"at a terminal, `{command}`; then `{then}` continues the run in its session",
            "say": f"{SIGN_IN}: the run {run.name} stopped because the {client} client's login no longer works ({reason}). "
                   f"No turn of any {client} session on this login can run until then, a watcher's own included. "
                   f"At a terminal: `{command}`, then `{then}`."}


def tell_person(text: str) -> list[str]:
    """Say TEXT to a person directly, past every agent: a watcher that shares the login cannot pass it on. Two ways,
    each tried and each said in the run's state when it worked: the command in ITL_NOTIFY_COMMAND, run with the
    text as its last argument (a person's own: a mail, a phone notification), and every terminal attached to the
    user's tmux server, in its status line until a key is pressed (nothing of a terminal is read). ITL_NOTIFY=off
    turns both off, ITL_NOTIFY_TMUX=off the second."""
    reached = []
    if os.environ.get("ITL_NOTIFY") == "off":
        return reached
    if command := os.environ.get("ITL_NOTIFY_COMMAND"):
        try:
            if subprocess.run([*shlex.split(command), text], stdin=subprocess.DEVNULL, capture_output=True, timeout=30).returncode == 0:
                reached.append("ITL_NOTIFY_COMMAND")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    if os.environ.get("ITL_NOTIFY_TMUX") != "off":
        try:
            clients = subprocess.run(["tmux", "list-clients", "-F", "#{client_name}"], stdin=subprocess.DEVNULL,
                                     capture_output=True, text=True, timeout=10).stdout.split()
            shown = sum(subprocess.run(["tmux", "display-message", "-c", client, "-d", "0", text], stdin=subprocess.DEVNULL,
                                       capture_output=True, timeout=10).returncode == 0 for client in clients)
            if shown:
                reached.append(f"tmux, {shown} terminal(s)")
        except (OSError, subprocess.TimeoutExpired):
            pass
    return reached


def people_needed(root: Path) -> list[dict]:
    """The runs of this checkout that stopped for something only a person ends (a sign-in) and have not been
    started again, landed or abandoned since (needs_now): [{"run", "kind", "client", "reason", "since", "next",
    "told"}], oldest first. For a status page to say before anything else."""
    rows = []
    for path in sorted((root / "llm-dlc" / "loop-summaries").glob("single-*/watch.json")):
        try:
            needs = needs_now(json.loads(path.read_text()))
        except (OSError, ValueError, AttributeError):
            continue
        if needs:
            rows.append({"run": path.parent.name.removeprefix("single-"), **{k: v for k, v in needs.items() if k != "say"}})
    return sorted(rows, key=lambda row: row.get("since") or "")


# -- where the run stands

def last_result(path: str | None) -> dict | None:
    """The result event a turn's stream ends with."""
    try:
        lines = Path(path or "").read_text().splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("type") == "result":
            return e
    return None


def closing_message(path: str | None) -> str | None:
    """The agent's last message of its own in a turn's stream: what a cycle reports when the result event holds the
    client's error and not the agent's words (a client error after a finished turn)."""
    try:
        lines = Path(path or "").read_text().splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict) or e.get("type") != "assistant":
            continue
        content = (e.get("message") or {}).get("content")
        texts = [b.get("text") or "" for b in content if isinstance(b, dict) and b.get("type") == "text"] if isinstance(content, list) else []
        texts = [t for t in texts if t.strip() and not t.startswith("(the client reports:")]
        if texts:
            return "\n".join(texts).strip()
    return None


STOPPING_POINT = re.compile(r"^(#{2,4})[ \t]+Stopping point[ \t]*$", re.I | re.M)
STOPPING_LIMIT = 2000


def stopping_point(folder: Path, brief: str | None, *, ending="bounded") -> dict | None:
    """What the run's brief, or its results page, says its stopping point is: the text under a `Stopping point`
    heading, to the next heading of that level or above. An open domain takes its direction exclusively
    from the brief. Otherwise the results page is read first (`NAME-results.md` beside
    the briefs, which the agent writes as it works), then the brief: the page is the later word. None when neither
    says, which is what both runs of 2026-12-02 were: continued for four cycles each because "the cycle is done" is
    not "the work is done", and a list of what is not built is never empty."""
    if not brief:
        return None
    path = Path(brief).expanduser()
    path = path if path.is_absolute() else folder / path
    pages = (folder / "llm-dlc" / "loops" / f"{path.stem}-results.md", path)
    for page in (path,) if ending == "open" else pages:
        try:
            text = page.read_text()
        except (OSError, UnicodeError):
            continue
        if ending == "open":
            import durable_brief
            # A retained writer input can include annotations after the definition.
            text = text.partition(durable_brief.DEF_START)[0].partition(brief_artifacts.START)[0]
            m = durable_brief.DIRECTION.search(text)
        else:
            m = STOPPING_POINT.search(text)
        if not m:
            continue
        rest = text[m.end():]
        end = re.search(rf"^#{{1,{len(m.group(1))}}}[ \t]", rest, re.M)
        said = rest[:end.start() if end else len(rest)].strip()
        if said:
            try:
                shown = str(page.resolve().relative_to(folder.resolve()))
            except ValueError:
                shown = str(page)
            return {"from": shown, "text": said[:STOPPING_LIMIT] + (" [...]" if len(said) > STOPPING_LIMIT else "")}
    return None


def waiting_behind(root: Path, name: str) -> list[str] | None:
    """The briefs that wait on the queue behind this run, in order; None when the run is no queue entry's."""
    try:
        entries = [e for e in queue_state.read(root)["entries"] if e.get("state") != "removed"]
    except Exception:
        return None
    for i, e in enumerate(entries):
        if name in (e.get("runs") or {}).values():
            return [later["name"] for later in entries[i + 1:] if later.get("state") == "queued"]
    return None


def uncommitted(folder: Path) -> list[str]:
    """The files the folder's working copy holds beyond its last commit, without the ones sync.py writes."""
    r = run_common.jj(folder, "diff", "-r", "@", "--name-only")
    return [f for f in r.stdout.splitlines() if f.strip() and not landing.generated(f)] if r.returncode == 0 else []


def queue_counts(root: Path) -> dict:
    """How many jobs can start, are running, and are back and not collected; `unknown` when the queue could not be
    read, which a reader must not take for an empty one."""
    jobs = run_common.jobs(root)
    if jobs is None:
        return {"pending": None, "running": None, "finished": None, "unknown": True}
    return {k: len(jobs.get(k) or []) for k in ("pending", "running", "finished")}


def current_cycle(run: Run) -> dict | None:
    """The cycle under way, or the last one: its number, when it began, its turn's stream."""
    started = [e for e in conductor.read_events(run.dir) if e.get("type") == "cycle-start"]
    return started[-1] if started else None


def cycle_cost(run: Run, folder: Path, event: dict, client: str | None, fresh: bool) -> float | None:
    """What a cycle's turn cost by itself, whichever client carried it (session_costs.py): never the session's
    running total, which a continued Claude Code session's result gives, and never a later Codex turn's cost less an
    earlier one's. The loop's display has recorded the turn as its result arrived; the same events read here from
    the turn's file give the same rows, and record them when the display could not. None when any part of it is
    unknown: a first turn of a resumed session with no earlier total on record, or a client that reported no cost."""
    rows = [session_costs.account(folder, e, run_dir=run.dir, fresh=fresh and i == 0, client=client, kind="cycle",
                                  cycle=event.get("cycle"))
            for i, e in enumerate(session_costs.results_of(event.get("turn")))]
    if not rows or any(r.get("turnUsd") is None for r in rows):
        return None
    return sum(r["turnUsd"] for r in rows)


OPEN_VERDICT = (
    "Judge progress toward the direction in the brief. `continue` while the agent advances it. "
    "`stop` after two consecutive cycles with no new capability or evidence, on repeated failure, "
    "when work needs the user, or on a person's hold. Disregard completion claims on the results page. "
    "Reaching a milestone, a single cycle without a commit and a waiting brief are each insufficient "
    "grounds to stop. Respect holdAfter."
)


def open_flags(folder: Path, entry: str) -> list[str]:
    # The frozen brief's filename may be a digest and the run name may include a restart suffix.
    import durable_brief
    page = folder / "llm-dlc" / "loops" / f"{Path(entry).name}-results.md"
    try:
        return ["agent-declared-stop"] if durable_brief.STOP_CLAIM.search(page.read_text()) else []
    except (OSError, UnicodeError):
        return []


def assessment(run: Run, event: dict) -> dict:
    """What the watcher needs beside a `run` question: what the cycle did, by its own report and by the repository."""
    data = run.read()
    folder = Path(data["folder"])
    result = last_result(event.get("turn")) or {}
    report = (result.get("result") or "").strip()
    key = f"{len(data.get('legs') or [])}.{event.get('cycle')}"
    costs = dict(data.get("cycleCosts") or {})
    if key not in costs:
        fresh = key == "1.1" and not data.get("continued") and not data.get("fork")
        cost = cycle_cost(run, folder, event, data.get("client"), fresh)
        if cost is not None:
            costs[key] = round(cost, 4)
            run.update(cycleCosts=costs)
    committed = run_common.commits(folder, event.get("before"))
    left = uncommitted(folder)
    client_error = (event.get("clientError") or "").strip() or None
    if client_error:  # the result event holds the client's error: the agent's own closing message is the report
        report = (closing_message(event.get("turn")) or report).strip()
    queue = data.get("queue") or {}
    behind = waiting_behind(run.root, run.name)
    opened = open_domain(queue)
    if opened:
        direction = stopping_point(folder, data.get("brief"), ending="open")
        flags = open_flags(folder, queue.get("entry") or run.name)
        target = {"ending": "open", "direction": direction, "stoppingPoint": None, "flags": flags}
        hint = OPEN_VERDICT
    else:
        stops = stopping_point(folder, data.get("brief"))
        target = {"stoppingPoint": stops}
        hint = ("Read the report against the outcome the run was given. `stop` when the outcome is reached, when what is "
                "left needs the user (a decision, credentials, a review), or when the cycle shows the agent going round "
                "the same failure. `continue` while the report shows work the agent can still do itself. ")
        hint += ("This cycle made no commit: `stop` unless the report says why and another cycle would end with one."
                 if not committed else "")
    if left:
        hint += " It left files uncommitted: another cycle finishes and commits them, a stop leaves them where they are."
    if client_error:
        hint += (" The client reported an error after this cycle's closing message. The cycle's commit stands and the report "
                 "is the agent's own, so judge it as any cycle; a `continue` resumes the same session, and a client that is "
                 "still failing stops the loop there, with nothing lost.")
    if not opened:
        if stops:
            hint += (f" The run states its stopping point ({stops['from']}): judge the report against that, not against the "
                     "agent's list of what is not built, which is never empty. `stop` when the stopping point is reached, "
                     "even if the report names more it could do.")
        else:
            hint += (" Neither the brief nor its results page states a stopping point (a `Stopping point` section): "
                     "\"the cycle is done\" is not \"the work is done\", so say in your answer what part of the outcome a "
                     "further cycle would serve.")
        if behind:
            hint += (f" {len(behind)} brief(s) wait behind this run ({', '.join(behind[:6])}{', ...' if len(behind) > 6 else ''}). "
                     "Weigh what another cycle here would find against starting them: findings past the stopping point go "
                     "into the results page or a finding for a later brief, not into another cycle.")
    staged = staged_round(run.root, run.name)
    if staged:
        hint += (f" The run staged round {staged['round']} for the line ({staged['members']} membership(s); it expects to decide: "
                 f"{staged['decision']}). If the cycle committed its work and the declaration and says the round now waits, "
                 f"the answer is `await-round`: the run ends, `brief_queue.py next --finished` lands it and releases the "
                 f"round, and the brief is started again with the results. `stop` there needs a word on the round "
                 f"(`brief_queue.py delegate --withdraw`), and `continue` gives the agent another cycle first.")
    return {"cycle": event.get("cycle"), "turn": {k: result.get(k) for k in ("subtype", "num_turns", "duration_ms")},
            "cost": costs.get(key), "commits": committed, "uncommitted": left[:20],
            **({"stagedRound": staged} if staged else {}),
            **({"clientError": client_error} if client_error else {}),
            **target, **({"waitingBehind": behind} if behind is not None else {}),
            **watched_plan(folder, data),
            "report": report[:REPORT_LIMIT] + (f"\n[... {len(report) - REPORT_LIMIT} more characters, in the session's "
                                                f"transcript: {run_common.transcript(folder, data['session'])}]"
                                                if len(report) > REPORT_LIMIT else ""),
            "jobs": queue_counts(run.root), "nextCycleTakes": run.message.read_text().strip() if run.message.exists() else None,
            "hint": hint.strip() + " The next cycle takes the continue message as it stands, which is a person's to "
                                   "change and never yours: if the run should not go on as it reads, the answer is `stop`."}


def preservation_summary(file: Path, *, details=False) -> str:
    if str(REPO / "examples/tools") not in sys.path:
        sys.path.insert(0, str(REPO / "examples/tools"))
    from targets import preservation_review
    try:
        review = preservation_review.project(json.loads(file.read_bytes()), file.parent)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return f"Preservation review unavailable for {file}. {error}"
    markdown = file.with_suffix(".preservation.md")
    # An interrupted run may leave the previous plan's Markdown beside the current JSON.
    inline = True
    if not details:
        try:
            inline = markdown.read_bytes() != (preservation_review.render(review) + "\n").encode()
        except OSError:
            pass
    return preservation_review.render(review, details=inline, evidence_base=file.resolve().parent,
                                      source=None if inline else str(markdown.resolve()))


def watched_plan(folder, data):
    path = folder / (data.get("changePlan") or "change-plan.json")
    if data.get("changePlan") or path.is_file():
        return {"preservationReview": preservation_summary(path)}
    return {}


def state(run: Run) -> dict:
    data = run.read()
    if not data:
        raise Problem(f"no run {run.name} here ({run.dir}): `single_run.py list` names the ones there are")
    folder = Path(data["folder"])
    loop = data.get("loop") or {}
    running = run.running()
    cycle = current_cycle(run) if loop else None
    events = conductor.read_events(run.dir)
    asked = conductor.pending(run.dir)
    under_way = None
    if cycle:
        answered = any(e.get("type") == "run" and e.get("cycle") == cycle.get("cycle") for e in events)
        t = run_common.turn(cycle.get("turn"))
        under_way = {"cycle": cycle.get("cycle"), "began": cycle.get("time"),
                     "state": "running" if running and not answered else "ended",
                     "toolCalls": t["toolCalls"],
                     "lastOutput": run_common.span(run_common.now() - t["lastOutput"]) + " ago" if t["lastOutput"] else None}
    first = run_common.stamp((data.get("legs") or [{}])[0].get("started"))
    history = messages(run)
    turns = session_costs.spent(run.dir)
    return {"name": run.name, "running": running, "pid": loop.get("pid") if running else None,
            "session": data.get("session"), "folder": str(folder), "workspace": data.get("workspace"),
            "client": data.get("client") or "claude", "model": data.get("model"),
            **({"runs": data["runs"]} if data.get("runs") and data.get("runs") != data.get("model") else {}),
            "effort": data.get("effort"), "brief": data.get("brief"),
            "started": loop.get("started"), "ended": loop.get("ended"), "status": loop.get("status"),
            # What only a person ends (a sign-in: sign_in_needed), from the loop's end until the run is started again,
            # landed or gone (needs_now).
            **({"needs": needs} if (needs := needs_now(data)) else {}),
            "elapsed": run_common.span(run_common.now() - first) if first else None, "legs": len(data.get("legs") or []),
            "cycle": under_way,
            "question": {k: asked.get(k) for k in ("n", "type", "cycle")} if asked and asked.get("needsVerdict") else None,
            "commits": run_common.commits(folder, data.get("base")) if data.get("base") else [],
            # What the run's turns reported, every one of them (its cycles, and the compactions, summaries and fork
            # turn beside them), each at its own cost: none on record is not nought, and a turn of unknown cost is
            # counted as one. A run older than that record (2026-12-04) has its cycles' costs alone.
            "spent": round(turns["usd"], 2) if turns and turns["turns"] > turns["unknownTurns"]
            else round(sum(data["cycleCosts"].values()), 2) if data.get("cycleCosts") else None,
            "turnCosts": turns,
            "cycleCosts": data.get("cycleCosts") or {},
            "continueMessage": run.message.read_text().strip() if run.message.exists() else None,
            "messageSet": history[-1]["time"] if history else None, "messagesSet": len(history),
            "jobs": queue_counts(run.root), "verificationQueue": data.get("verification"),
            "record": loop.get("record"), "output": loop.get("log"), **watched_plan(folder, data),
            **({"landed": data["landed"]} if data.get("landed") else {})}


def summary_fingerprint(s: dict) -> str:
    """Content digest of the non-clock fields rendered by `summary(s)`, so `wait` suppresses elapsed-time-only
    monitor chatter when nothing in the run's state has changed."""
    import hashlib
    c = s.get("cycle") or {}
    turns = s.get("turnCosts") or {}
    payload = {
        "running": bool(s.get("running")),
        "needs": s.get("needs"),
        "preservationReview": s.get("preservationReview"),
        "question": s.get("question"),
        "cycle": {"cycle": c.get("cycle"), "state": c.get("state"), "toolCalls": c.get("toolCalls")} if c else None,
        "commits": list(s.get("commits") or []),
        "spent": s.get("spent"),
        "turnCosts": {"turns": turns.get("turns"), "unknownTurns": turns.get("unknownTurns"), "usd": turns.get("usd")} if turns else None,
        "jobs": s.get("jobs"),
        "messagesSet": s.get("messagesSet"),
        "messageSet": s.get("messageSet"),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def summary(s: dict) -> str:
    now = time.strftime("%H:%M", time.gmtime())
    lines = [f"### {now} UTC · single-agent run {s['name']} · {s['elapsed'] or 'not started'}{'' if s['running'] else ' · not running'}"]
    if s.get("needs"):  # before anything else: nothing below moves until a person has done it
        lines.append(f"- **{s['needs'].get('say') or SIGN_IN}**")
    if s.get("preservationReview"):
        lines.append(s["preservationReview"])
    c = s["cycle"]
    if c:
        began = run_common.stamp(c["began"])
        took = f", {run_common.span(run_common.now() - began)} in" if began and c["state"] == "running" else ""
        lines.append(f"- cycle {c['cycle']} {c['state']}{took}: {c['toolCalls'] if c['toolCalls'] is not None else '?'} tool calls"
                     + (f", last output {c['lastOutput']}" if c["lastOutput"] else ""))
    if s["question"]:
        lines.append(f"- a question is open ({s['question']['type']}, event {s['question']['n']}): the loop waits for its answer")
    commits = s["commits"]
    lines.append(f"- commits this run: {len(commits)}" + (f", the last: {commits[-1]}" if commits else ""))
    if (turns := s.get("turnCosts")) and turns["turns"] == turns["unknownTurns"]:
        lines.append(f"- spend: not known: none of this run's {turns['turns']} turn(s) reported a cost")
    elif turns:
        unknown = f", and {turns['unknownTurns']} more whose cost is not known" if turns["unknownTurns"] else ""
        stands = "; ".join(f"session {name[:8]} stands at ${total:.2f}" for name, total in sorted(turns["sessions"].items()))
        lines.append(f"- spend: ${turns['usd']:.2f} for this run's own {turns['turns'] - turns['unknownTurns']} turn(s){unknown}"
                     + (f" ({stands}, which is the session's total and not this run's)" if stands else ""))
    elif s["cycleCosts"]:
        lines.append(f"- spend: ${s['spent']:.2f} over {len(s['cycleCosts'])} cycle(s) that have ended")
    jobs = s["jobs"]
    if jobs.get("unknown"):
        lines.append("- the job queue could not be read (`python3 jobs/pipeline.py view` says why): unknown, not empty")
    elif any(jobs.values()):
        lines.append(f"- job queue: {jobs['pending']} can start, {jobs['running']} running, {jobs['finished']} back and not collected")
    if s["messagesSet"] > 1:
        lines.append(f"- the continue message was last set {s['messageSet']}: {' '.join((s['continueMessage'] or '').split())[:160]}")
    return "\n".join(lines)


# -- waiting for something to do

RESULTS_NOTE = ("say what came back in a line. Triage each one in `attention` as the run-verification skill's step 4 says, "
                "and record what needs a person in verification/findings.md (its step 5); a job out of time or memory is "
                "resubmitted (`pipeline.py resubmit ID ...`). Commit what you changed with `sync.py commit --only "
                "$(python3 verification/pipeline.py commit-paths)`. The agent reads the results itself, in its next cycle")


def keeps_queue(run: Run) -> bool:
    """Whether this watcher keeps the verification queue: when the run says so, which it does by default in the
    default workspace (`--no-verification` leaves the queue alone). Two runs that both keep it take turns, by the
    lock a collection holds."""
    return run.read().get("verification") == "on"


def next_thing(run: Run, interval: float) -> dict | None:
    data = run.read()
    if not data:
        raise Problem(f"no run {run.name} here ({run.dir})")
    told = list(data.get("told") or [])

    def once(key: str) -> bool:
        if key in told:
            return False
        run.update(told=told + [key])
        return True

    def final_recovery() -> dict:
        if (data.get("queue") or {}).get("phase") != "final" or not data.get("launchIntent"):
            return {}
        if (run.read().get("loop") or {}).get("finalHead"):
            return {}
        return {"next": f"The final review lacks its exit snapshot. Confirm the controller is gone, preserve "
                        f"any later edits and use single_run.py stop {run.name} to reconcile the clean reviewed head. "
                        f"Then run brief_queue.py next --finished {run.name}."}

    def ended_reply(event: dict) -> dict | None:
        # A restart clears the event and its acknowledgement together.
        with conductor.command_lock(run.dir):
            if conductor.pending(run.dir) != event:
                return None
            (run.dir / "ended.seen").write_text(conductor.now() + "\n")
        needs = event.get("needs") if isinstance(event.get("needs"), dict) else None
        return {"kind": "ended",
                # First, and in words for the user: a watcher that reads this tells them at once, and judges
                # nothing else of the run until they have signed in.
                **({"needs": needs["say"], "tellTheUser": "now, before anything else: the run cannot go on, and "
                    "your own session stops at its next turn if it shares this login"} if needs else {}),
                "event": event, "state": state(run), **final_recovery()}

    event = conductor.pending(run.dir)
    if event is not None:
        if event.get("type") == "ended":
            return ended_reply(event)
        out = {"kind": "question", "event": {**event, "secondsLeft": int(event["deadline"] - time.time())},
               "answer": f"python3 llm-dlc/tools/single_run.py answer {run.name} {'|'.join(conductor.answers(event))} "
                         f"--reason TEXT [--confidence medium]"}
        if event.get("type") == "run":
            out["cycle"] = assessment(run, event)
            if out["cycle"].get("stagedRound"):   # the run declared a round: a third answer ends the run and keeps its brief open
                out["answer"] = out["answer"].replace("continue|stop", "continue|stop|await-round")
        return out
    loop = data.get("loop") or {}
    if not loop.get("started"):
        return {"kind": "not-running", "note": f"the run {run.name} has not started a loop"}
    if not run.running():
        # running() may have seen the controller's update between the
        # first read and publication of the end event. Check that same
        # leg again before suggesting a restart.
        latest = run.read()
        current = latest.get("loop") or {}
        if (len(latest.get("legs") or []) != len(data.get("legs") or [])
                or any(current.get(k) != loop.get(k) for k in ("pid", "started", "launchIntent"))):
            return None
        data, loop = latest, current
        alive = loop.get("pid") and run_common.alive(loop["pid"])
        ended = next((e for e in reversed(conductor.read_events(run.dir)) if e.get("type") == "ended"), None)
        if ended and not (run.dir / "ended.seen").exists():
            return ended_reply(ended)
        if not ended and alive:
            return None
        if recovery := final_recovery():
            return {"kind": "ended", "state": state(run), **recovery}
        if not ended and once(f"gone:{loop['started']}"):
            return {"kind": "ended", "state": state(run),
                    "note": "the loop's process is gone and recorded no end: read the end of its output (`output`), "
                            "and `single_run.py start NAME` continues the run"}
        return {"kind": "not-running", "state": state(run), "note": "the run has ended: `start` continues it"}
    last = (data.get("lastSummary") or {}).get("time") or run_common.stamp(loop.get("started")) or 0
    if run_common.now() - last >= interval:
        return {"kind": "summary"}
    return None


def reconcile_capacity(run: Run):
    """A controller which started on older code can have recorded its end without returning its slot."""
    if run.read().get("launchIntent") and not run.running():
        from writer_workspace import configured
        import writer_runs
        if authority := configured(run.root):
            writer_runs.reconcile_finished_capacity(authority, run)


def print_and_acknowledge(run: Run, report: dict, pending: set[str], *, indent=1):
    """An exit after flushing can repeat a report. A flush gives no evidence that anyone read it."""
    print(json.dumps(report, indent=indent), flush=True)
    if pending:
        queue_keeping.acknowledge_deliveries(run, pending)


def cmd_wait(run: Run, interval: float | None, timeout: float) -> int:
    interval = interval if interval is not None else run.read().get("interval", INTERVAL)
    until, looked = time.monotonic() + timeout, None
    pending = set()
    while True:
        thing = next_thing(run, interval)
        if thing is None and (looked is None or time.monotonic() - looked >= queue_keeping.QUEUE_LOOK):
            looked = time.monotonic()
            if keeps_queue(run):
                thing = queue_keeping.tend(run, pending=pending)
                if thing is None:
                    import brief_inbox
                    thing = brief_inbox.notice(run.root)
        if thing is not None:
            if thing["kind"] in ("ended", "not-running"):
                reconcile_capacity(run)
            if thing["kind"] == "results":
                thing["note"] = RESULTS_NOTE if thing.get("attention") else "say what came back in a line: every job passed"
            if thing["kind"] == "summary":
                current = state(run)
                fp = summary_fingerprint(current)
                prior = (run.read().get("lastSummary") or {}).get("fingerprint")
                run.update(lastSummary={"time": run_common.now(), "fingerprint": fp})
                if prior is None or fp != prior:
                    print(summary(current))
                    return 0
            else:
                print_and_acknowledge(run, thing, pending)
                return 0
        if time.monotonic() >= until:
            print(json.dumps({"kind": "nothing", "note": "nothing yet: wait again"}))
            return 3
        time.sleep(2)


# -- what the watcher does

HANDOFFS = ("await-round", "stop")


def record_handoff(run: Run, verdict: str, reason: str, staged: dict | None = None) -> dict:
    """The watcher's structured word on how the run's leg ends, beside `continue` and `stop`: `await-round`. The
    physical run ends as with `stop`, and the brief stays open: when it has landed, the queue releases the round the
    run declared (`brief_queue.py delegate`), and starts the brief again with the round's results. Recorded with the
    leg it speaks for, so that a later leg needs a word of its own."""
    data = run.read()
    if not data:
        raise Problem(f"no run {run.name} here ({run.dir})")
    said = {"verdict": verdict, "leg": len(data.get("legs") or []), "reason": reason, "at": conductor.now()}
    if staged:
        said["planSha256"] = staged["planSha256"]
    run.update(handoff=said)
    return said


def cmd_handoff(run: Run, verdict: str, reason: str) -> int:
    """`handoff NAME await-round|stop`: for a run that has ended with no question open (its cycles ran out, its
    watcher answered `stop` before the round was thought of). It changes nothing of a run under way."""
    if run.running():
        raise Problem(f"the run {run.name} is under way: answer its question (`single_run.py answer {run.name} {verdict}`), "
                      f"or stop it first")
    print(json.dumps({"handoff": record_handoff(run, verdict, reason),
                      "next": "`brief_queue.py next --finished` lands the run" + (", releases its round and keeps the brief open for the results"
                                                                                 if verdict == "await-round" else " and closes its brief")}, indent=1))
    return 0


def staged_round(root: Path, name: str) -> dict | None:
    """The round a run's brief has staged for the line, when it has: what `await-round` would release."""
    try:
        for e in queue_state.read(queue_state.watcher_root(root))["entries"]:
            if name in (e.get("runs") or {}).values() and e.get("staged"):
                return {k: e["staged"].get(k) for k in ("round", "planSha256", "positions", "members", "decision", "declaration")}
    except Exception:
        return None
    return None


def handoff_summary(run: Run, leg: int, start: str) -> str | None:
    """Render a successful parent handoff using the decision for this leg and the declaration at its committed tip."""
    from urllib.parse import quote

    data = run.read()
    said = data.get("handoff") or {}
    queued = data.get("queue") or {}
    if (leg < 1 or len(data.get("legs") or []) != leg or said.get("leg") != leg or said.get("verdict") != "await-round"
            or queued.get("phase") != "domain" or queued.get("kind") == "proof-domain"):
        return None
    staged = staged_round(run.root, run.name)
    parent = queued.get("entry") or ""
    if not staged or not rounds.KEY.fullmatch(parent) or not rounds.ROUND.fullmatch(staged.get("round") or ""):
        return None
    path = rounds.folder(parent, staged["round"]) / "declaration.json"
    if staged.get("declaration") != str(path) or staged.get("planSha256") != said.get("planSha256"):
        return None

    folder = Path(data["folder"])
    def jj(*args):
        result = run_common.jj(folder, *args, snapshot=False)
        if result.returncode:
            raise Problem("could not read the committed handoff evidence")
        return result.stdout

    tip = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", tip) or not re.fullmatch(r"[k-z]{32}", start):
        return None
    declaration = rounds.normalized(json.loads(jj("file", "show", "-r", tip, str(path))))
    if (declaration["parent"], declaration["round"], declaration["planSha256"]) != (parent, staged["round"], said.get("planSha256")):
        return None
    commits = jj("log", "--no-graph", "--reversed", "-r", f"{start}..{tip}", "-T",
                 r'"- `" ++ change_id.short(12) ++ "` " ++ description.first_line() ++ "\n"').strip()
    def link(target):
        return f"[{target.as_posix()}](/{quote(target.as_posix())})"

    lines = [f"Round **{declaration['round']}** of **{parent}** is staged. Its proof results are pending.",
             "", f"**Decision pending.** {declaration['decision']}", "", f"**Watcher’s reason.** {said['reason']}",
             "", "**PR assessments**", ""]
    for member in rounds.memberships(declaration):
        lines.append(f"- {member['url']} · `{member['slot']}` ({member['operation']})")
    links = [link(path)]
    if data.get("brief"):
        brief = Path(data["brief"])
        if not brief.is_absolute() and ".." not in brief.parts:
            results = Path("llm-dlc/loops") / f"{brief.stem}-results.md"
            files = jj("file", "list", "-r", tip, "--", str(brief), str(results)).splitlines()
            links.extend(link(p) for p in (brief, results) if str(p) in files)
    lines += ["", f"**Commits in this leg** (`{start[:12]}..{tip[:12]}`)", "",
              commits or "No new commits in this range.", "", " · ".join(links)]
    return "\n".join(lines)


def cmd_answer(run: Run, verdict: str, reason: str, confidence: str) -> int:
    event = conductor.pending(run.dir)
    if event is None or not event.get("needsVerdict"):
        raise Problem(f"no question of the run {run.name} is open (one that was is past its deadline: the loop went on without an answer)")
    if verdict == "await-round":
        # A third outcome of a cycle: the loop is told `stop`, and the run's record says why, for the queue.
        if event.get("type") != "run":
            raise Problem(f"`await-round` answers a cycle's end, and the open question is a {event.get('type')}")
        staged = staged_round(run.root, run.name)
        if not staged:
            raise Problem(f"the run {run.name} has staged no round (`brief_queue.py delegate FILE`, from inside the run): "
                          f"there is nothing to wait for, and the answer is `continue` or `stop`")
        record_handoff(run, "await-round", reason, staged)
        return conductor.cmd_decide(run.dir, event["n"], "stop", f"await-round: {reason}", confidence)
    if verdict == "stop" and event.get("type") == "run":
        record_handoff(run, "stop", reason)
    if verdict not in conductor.answers(event):
        raise Problem(f"the open question ({event.get('type')}) takes {' or '.join(conductor.answers(event))}, not {verdict}")
    return conductor.cmd_decide(run.dir, event["n"], verdict, reason, confidence)


def cmd_message(run: Run, text: str | None) -> int:
    if not run.read():
        raise Problem(f"no run {run.name} here ({run.dir})")
    if text is None:
        print(json.dumps({"continueMessage": run.message.read_text().strip() if run.message.exists() else None,
                          "history": messages(run)}, indent=1))
        return 0
    if not person_at_terminal():
        raise Problem("refused: the continue message is a person's to change, from their own terminal. A watcher never "
                      "sets it: if the run should not go on as the message stands, end it (`answer NAME stop`, or "
                      "`stop NAME`) and say why")
    changed = set_message(run, text, "by a person, from their terminal")
    cycle = current_cycle(run) if run.running() else None
    when = (f"cycle {cycle['cycle']} is under way and is not interrupted: the message is read when cycle {cycle['cycle'] + 1} starts"
            if cycle and isinstance(cycle.get("cycle"), int) and state(run)["cycle"]["state"] == "running"
            else "the next cycle to start takes it (the first of a run takes its prompt)" if run.running()
            else "the run is not under way: `start` continues it with this message")
    print(("the continue message is set" if changed else "that is the continue message already") + f"; {when}")
    return 0


def queue_command(run, data, line, *, stop=None):
    """Publish only to the controller that the command addressed."""
    with conductor.command_lock(run.dir):
        current = run.read()
        leg = len(data.get("legs") or [])
        # Reconciliation can add metadata while a stop waits for the
        # writer. The caller still addresses the original controller.
        before, loop = data.get("loop") or {}, current.get("loop") or {}
        if (len(current.get("legs") or []) != leg or current.get("launchIntent") != data.get("launchIntent")
                or any(loop.get(k) != before.get(k) for k in ("started", "pid", "processIdentity", "launchIntent"))
                or not run.running()):
            raise Problem("the run leg changed or ended before the command could be sent")
        if loop.get("processIdentity"):
            import writer_runs
            if writer_runs.process_identity(loop.get("pid")) != loop["processIdentity"]:
                raise Problem("the controller process changed before the command could be sent")
        if stop is not None:
            run.update(stopAsked={"at": conductor.now(), "leg": leg, **stop})
        if line is not None:
            conductor.publish_locked(run.dir, line)
        else:
            os.killpg(int(current["loop"]["pid"]), signal.SIGINT)


def cmd_cycles(run: Run, line: str) -> int:
    if not re.fullmatch(r"[-+=]?\d+|[-+]|inf", line.replace(" ", "")):
        raise Problem(f"cycles takes +N, -N, =N or inf, as the loop's terminal does: {line!r}")
    data = run.read()
    if not run.running():
        raise Problem(f"the run {run.name} is not under way: `start --cycles N` sets its count")
    if (data.get("queue") or {}).get("phase") == "final" and line.replace(" ", "") not in ("0", "=0"):
        raise Problem("the final review has one cycle")
    stop = {"now": False, "by": "cycles 0"} if line.replace(" ", "") in ("0", "=0") else None
    queue_command(run, data, line, stop=stop)
    print(f"left for the loop: {line} (applied when its cycle under way ends)")
    return 0


def cmd_stop(run: Run, now: bool) -> int:
    from writer_workspace import configured
    data = run.read()
    loop = data.get("loop") or {}
    reconciled = None
    if authority := configured(run.root):
        import writer_runs
        # A reservation may precede its watch record. Pin the writer only
        # when this stop already addresses a specific controller.
        target = None
        if loop.get("pid") and not loop.get("ended") and run_common.alive(loop["pid"]):
            target = loop.get("launchIntent") or data.get("launchIntent")
        try:
            reconciled = writer_runs.stop(authority, run, expected_launch=target)
        except writer_runs.WriterError as exc:
            raise Problem(str(exc)) from exc
    if reconciled in ("completed", "cancelled") or not run.running():
        if reconciled == "cancelled":
            print(f"the run {run.name} is not under way (cancelled its unconfirmed launch reservation)")
        elif reconciled == "completed":
            print(f"the run {run.name} is not under way (reconciled its ended writer leg)")
        else:
            print(f"the run {run.name} is not under way")
        return 0
    # The dispatcher needs the fact that this leg was asked to stop even
    # when the loop has applied the command and ended with status zero.
    queue_command(run, data, None if now else "stop", stop={"now": bool(now)})
    if now:
        print(f"interrupted the run {run.name} (pid {loop['pid']}) mid-cycle: what it had not committed stays in the "
              f"working copy, and `single_run.py start {run.name}` continues the session")
        return 0
    asked = conductor.pending(run.dir)
    print(f"the run {run.name} ends after its cycle under way, which still compacts and summarizes; `wait` returns "
          f"`ended` when it has" + (f". A question is open (event {asked['n']}): answer it `stop`, which ends the run now"
                                    if asked and asked.get("needsVerdict") else ""))
    return 0


# Hung waits (VF-069). An agent that waits for a command with `until ! pgrep -f 'PATTERN'; do sleep N; done` waits
# forever when PATTERN also matches the loop's own command line, which holds it: pgrep then always finds the loop. On
# 2026-11-25 and 26 such loops held setup runs for 36 to 46 minutes until a person ended them. A loop whose patterns
# no other process matches can never end, and ending it takes nothing from the run: the command it waited for is
# gone. This is the sanctioned way to end one, which the user delegated to the watcher until it existed.
WAIT_LOOP = re.compile(r"\b(?:until|while)\b.*\bpgrep\b.*\bsleep\b", re.S)
PGREP_PATTERN = re.compile(r"""\bpgrep\s+(?:-[a-zA-Z]+\s+)*-[a-zA-Z]*f[a-zA-Z]*\s+(?:'([^']*)'|"([^"]*)"|(\S+))""")


def processes() -> dict[int, dict]:
    """This machine's processes, as unhang reads them: ppid, age in seconds and command line."""
    ticks, uptime = os.sysconf("SC_CLK_TCK"), float(Path("/proc/uptime").read_text().split()[0])
    out = {}
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            stat = (d / "stat").read_text()
            fields = stat[stat.rindex(")") + 2:].split()
            cmd = (d / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
        except (OSError, ValueError):
            continue
        try:
            cwd = os.readlink(d / "cwd")
        except OSError:
            cwd = None
        out[int(d.name)] = {"ppid": int(fields[1]), "age": uptime - int(fields[19]) / ticks, "cmd": cmd, "cwd": cwd}
    return out


def run_processes(run: Run, procs: dict[int, dict]) -> set[int]:
    """The run's processes: the loop's descendants, and whatever its scope still holds (a loop left by a turn that
    ended is no longer below the loop)."""
    pids: set[int] = set()
    loop = (run.read().get("loop") or {}).get("pid")
    if loop and int(loop) in procs:
        pids.add(int(loop))
        grew = True
        while grew:
            more = {pid for pid, p in procs.items() if p["ppid"] in pids} - pids
            pids |= more
            grew = bool(more)
    try:
        r = subprocess.run(["systemctl", "--user", "show", "-p", "ControlGroup", "--value",
                            f"feature-loop-single-{run.name}.scope"], capture_output=True, text=True, timeout=30)
        group = r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        group = ""
    if group:
        try:
            pids |= {int(x) for x in Path(f"/sys/fs/cgroup{group}/cgroup.procs").read_text().split()}
        except OSError:
            pass
    return pids


def hung_waits(procs: dict[int, dict], candidates: set[int], min_age: float) -> list[dict]:
    """The wait loops among candidates, at least min_age seconds old, whose every pgrep -f pattern matches no process
    besides other waits on it: no process it waits for is left, so it can never end."""
    found = []
    for pid in sorted(candidates):
        p = procs.get(pid)
        if not p or not WAIT_LOOP.search(p["cmd"]) or p["age"] < min_age:
            continue
        # Claude Code runs a command inside eval '...', where each quote of it is '"'"': read the command as typed.
        typed = p["cmd"].replace("'\"'\"'", "'")
        patterns = [next(g for g in m.groups() if g is not None) for m in PGREP_PATTERN.finditer(typed)]
        if not patterns:
            continue
        try:
            compiled = [re.compile(x) for x in patterns]
        except re.error:
            continue  # pgrep's own dialect, which this does not read: left alone
        waited = [q for q, o in procs.items() if q != pid and not WAIT_LOOP.search(o["cmd"])
                  and any(c.search(o["cmd"]) for c in compiled)]
        if not waited:
            found.append({"pid": pid, "age": round(p["age"]), "patterns": patterns, "cmd": p["cmd"][-160:]})
    return found


# A wait on a batch of jobs that are held (VF-097 items 17 and 19). On 2026-12-02, after the agent had declared its
# brief done, two `pipeline.py wait --batch ... --timeout 7000` calls kept its cycle open: every job left in their
# batches was one that would not start as things were (readiness withheld; a job of a newer format than the runner
# at work read), `unhang` found nothing, and the watcher ended them by hand. A wait started since returns by itself
# with `held` (exit 5); one that is still open (started by the code of a line before, or by a loop of the agent's
# own around `batch`) is recognized here: the pipeline of the run's folder is asked, once a wait, whether every job
# left in the batch is held, and a wait over such a batch can only end at its timeout.
BATCH_WAIT = re.compile(r"^\S*python[\d.]*\s+(?:-\S+\s+)*\S*pipeline\.py\s+wait(?=\s)(?=.*?\s--batch[=\s]\s*(?P<batch>[\w.-]+))(?:(?=.*?\s--rev[=\s]\s*(?P<rev>\S+)))?", re.S)


BATCH_PROBE_GAP = 5     # seconds between the two looks at a batch before a wait on it is called hung


def batch_held(folder: Path, batch: str, rev: str | None = None, again: float | None = None) -> dict | None:
    """What the pipeline of FOLDER says of a batch all of whose unsettled jobs are held: the rows that will not start
    as things are, each with its reason. None when the batch is anything else (settled, at work, unknown), or when
    the pipeline there does not say (the code of a line before). Asked twice, AGAIN seconds apart, and held both
    times with the same rows: a look in the moment a runner starts, or hands over, is not what a wait is ended on."""
    again = BATCH_PROBE_GAP if again is None else again
    first = _batch_held(folder, batch, rev)
    if first is None or not again:
        return first
    time.sleep(again)
    return first if _batch_held(folder, batch, rev) == first else None


def _batch_held(folder: Path, batch: str, rev: str | None) -> dict | None:
    try:
        r = subprocess.run([sys.executable, str(folder / "jobs" / "pipeline.py"), "wait", "--batch", batch, "--timeout", "0", "--json",
                            *(["--rev", rev] if rev else [])], cwd=folder, capture_output=True, text=True, timeout=300)
        said = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 5 or not isinstance(said, dict) or said.get("outcome") != "held":
        return None
    rows = [{"row": row.get("row"), "job": row.get("job"), "state": row.get("state"), "why": row.get("held") or row.get("why")}
            for row in said.get("rows") or [] if row.get("held") or row.get("state") in ("blocked", "unschedulable", "invalid")]
    return {"batch": batch, "rows": rows}


def held_batch_waits(procs: dict[int, dict], candidates: set[int], min_age: float, held) -> list[dict]:
    """The waits on a batch among candidates (`pipeline.py wait --batch NAME`, the process itself and not the shell
    around it), at least min_age seconds old, whose batch HELD(name, rev, cwd) says is held: every job left in it waits
    for something outside the queue, so the wait can only end at its timeout."""
    found, asked = [], {}
    for pid in sorted(candidates):
        p = procs.get(pid)
        m = BATCH_WAIT.search(p["cmd"]) if p else None
        if not m or p["age"] < min_age:
            continue
        key = (m["batch"], m["rev"], p.get("cwd"))      # asked where the wait itself runs: that checkout's view is the one it waits on
        if key not in asked:
            asked[key] = held(*key)
        if asked[key]:
            found.append({"pid": pid, "age": round(p["age"]), "kind": "batch-wait", "batch": m["batch"], "held": asked[key]["rows"], "cmd": p["cmd"][-160:]})
    return found


def cmd_unhang(run: Run, min_age_minutes: float, dry_run: bool) -> int:
    data = run.read()
    if not data:
        raise Problem(f"no run {run.name} here ({run.dir})")
    procs = processes()
    mine = run_processes(run, procs) - {os.getpid()}
    folder = Path(data.get("folder") or run.root)
    found = hung_waits(procs, mine, min_age_minutes * 60)
    there = lambda cwd: Path(cwd) if cwd and (Path(cwd) / "jobs" / "pipeline.py").is_file() else folder
    found += held_batch_waits(procs, mine, min_age_minutes * 60, lambda batch, rev, cwd: batch_held(there(cwd), batch, rev))
    ended = []
    if not dry_run:
        for f in found:
            try:
                os.kill(f["pid"], signal.SIGTERM)
                ended.append(f["pid"])
            except ProcessLookupError:
                pass
        if found:
            with open(run.dir / "unhang.jsonl", "a") as out:
                for f in found:
                    out.write(json.dumps({"time": run_common.now(), **f, "ended": f["pid"] in ended}) + "\n")
    print(json.dumps({"run": run.name, "hung": found, "ended": ended,
                      "next": ("nothing hung" if not found else "named only (--dry-run)" if dry_run else
                               "ended; record each in VF-069's occurrences (a wait on a held batch: in VF-097's, with what "
                               "its jobs wait for) and the next report to the user")}, indent=1))
    return 0


def cmd_land(run: Run) -> int:
    data = run.read()
    workspace = data.get("workspace")
    if (data.get("queue") or {}).get("earlySetup"):
        import early_setup
        if not early_setup.authorized(run.root, workspace, run.name, run_common.working_parents(run.folder)[0]):
            raise Problem("only the watcher may land a prepared setup at the brief's foreground turn")
    if not workspace:
        raise Problem(f"the run {run.name} worked in this checkout: its commits are on this line already")
    if run.running():
        raise Problem(f"the run {run.name} is under way: stop it first, or wait for its end")
    # Proof Workflow entries have their own bounded continuation and explicit as-is landing.
    if not workspace.startswith("proof-line-") and (owed := unfinished_setup(run)):
        print(json.dumps(owed, indent=1))
        return 0
    left = uncommitted(Path(data["folder"]))
    if left:
        raise Problem(f"the workspace {workspace} has uncommitted files ({', '.join(left[:5])}): `single_run.py start "
                      f"{run.name}` gives the agent a cycle to finish and commit them")
    try:
        from writer_workspace import generated_subject
        land_message = (
            generated_subject("Merge", f"the single-agent run {run.name} into the line"),
            f"The single-agent run {run.name} (session {data.get('session')}) worked in the workspace {workspace} while "
            f"this line moved on, so its commits come in by a merge. Nothing but the generated trace files met; they "
            f"were regenerated from the session files.")
        out = landing.land(run, workspace, land_message, attempts=3)
    except run_common.Problem as e:
        raise Problem(str(e))
    run.update(landed=out.get("commit"))
    import writer_runs
    writer_runs.release_host_budget(run.root, run.name)
    # Until 2026-12-03 a merge was followed here by "run the default test run inline, as CLAUDE.md asks after a merge".
    # CLAUDE.md and the operating notes have said otherwise since 2026-11-21: that run is owed at a promotion to
    # `main` alone, which runs it itself.
    out["next"] = ("merged, and no test run is owed for it: the default test run belongs to a promotion to `main`, which runs "
                   "it itself when no passed run covers the commit (CLAUDE.md, Tests). Run it only when the merge raises a "
                   "question it would answer: `python3 lib/tools/default_run.py after-merge`"
                   if out.get("landed", "").startswith("merged") else
                   "the line moved forward to the run's commits: nothing was merged, and no test run is owed for a landing")
    print(json.dumps(out, indent=1))
    return 0


def cmd_collect(run: Run) -> int:
    pending = set()
    try:
        got = queue_keeping.collect(run, pending=pending)
    except run_common.Problem as e:
        raise Problem(str(e))
    print_and_acknowledge(run, got or {"collected": [], "note": "nothing is back"}, pending)
    return 0


def jobs_next(run: Run, batch, came, flagged) -> str:
    """Tell the watcher which phase owns unlanded work after a wait."""
    if flagged and not batch:
        return RESULTS_NOTE
    data = run.read()
    queue = data.get("queue") or {}
    workspace = data.get("workspace")
    ready = f"the setup batch {batch['batch']} is settled" if batch else "the queue is clear"
    if batch or data.get("setup") or queue.get("phase") == "setup":
        return (f"{ready}. From the integration checkout, run `single_run.py start {run.name}` to resume setup. "
                "Keep its private commits there until the setup record is complete. "
                "The setup tools can read collected receipts from the line.")
    if queue.get("phase") == "final":
        return f"{ready}. After the final pass use `brief_queue.py next --finished {run.name}`."
    if queue.get("phase") == "review" or data.get("review"):
        return f"{ready}. Continue the review with `single_run.py review {run.name}`."
    note = f"{ready}. `single_run.py start {run.name}` continues the run"
    if came and workspace:
        from writer_workspace import configured
        if configured(run.root):
            note += ". A later job can read a collected result with `jobs/pipeline.py submit --use-result JOB`."
        elif not (queue.get("watcherLanding") or workspace.startswith("proof-line-")):
            note += (f". Its results are committed on this line, outside {workspace}. "
                     f"Use `single_run.py land {run.name}` first so start can bring the workspace up to date.")
    return note


def cmd_jobs(run: Run, timeout: float) -> int:
    """Wait for the verification queue to clear of what this machine can run, keeping it meanwhile as `wait` does."""
    if not run.read():
        raise Problem(f"no run {run.name} here ({run.dir})")
    reconcile_capacity(run)
    until, came = time.monotonic() + timeout, []
    pending = set()
    while True:
        thing = queue_keeping.tend(run, drain=True, pending=pending) if keeps_queue(run) else None
        if thing is not None and thing["kind"] in ("results", "attention"):
            came.append({k: v for k, v in thing.items() if k != "note"})
        status = queue_keeping.queue(run.root)
        batch = queue_keeping.setup_batch(run, status)
        left = batch["left"] if batch else queue_keeping.left(status)
        flagged = [c for c in came if c.get("attention") or c["kind"] == "attention"]
        if batch and batch["held"]:
            report = {"kind": "jobs-held", "setupBatch": batch, "came": came,
                      "note": "All remaining setup jobs are held. Read their reasons before continuing."}
            print_and_acknowledge(run, report, pending)
            return 5
        if left == 0 or (flagged and not batch):
            report = {"kind": "jobs", "left": left, "came": came, **({"setupBatch": batch} if batch else {}),
                      "note": jobs_next(run, batch, came, flagged)}
            print_and_acknowledge(run, report, pending)
            return 0
        if time.monotonic() >= until:
            report = {"kind": "nothing", "left": left, "came": came, "note": "jobs are still out: wait again"}
            print_and_acknowledge(run, report, pending, indent=None)
            return 3
        time.sleep(min(queue_keeping.QUEUE_LOOK, max(1, until - time.monotonic())))


def setup_texts(template: str, brief: str, record: str) -> tuple[str, str]:
    """The setup agent's first text and continue message, with the brief and the record filled in."""
    return template_texts(template, {"brief": f"`{brief}`", "record": record})


def phase_files(stage: str, brief: str) -> dict[str, str]:
    """The files a phase keeps for a brief, by the name its template calls each. They are declared once, in
    jobs/assembly_records.py (PHASE_FILES), where the landing of a Proof Workflow phase reads its allow-list: a
    template that names a file the landing does not know cannot be written."""
    sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
    import assembly_records
    path = brief if brief.endswith(".md") else brief + ".md"  # a brief named without its suffix keeps its name
    return assembly_records.siblings(stage, path)


def setup_record(brief: str) -> str:
    """Where a brief's setup is written down by default: beside the briefs, named for this one."""
    return phase_files("setup", f"llm-dlc/loops/{Path(brief).stem}.md")["record"]


def with_notes(text: str, notes: str) -> str:
    """A brief with the notes in it: in place of the setup section it has (a record, or the older notes), else appended."""
    old = notes_of(text)
    if old is not None:
        return text.replace(old, notes, 1)
    return text.rstrip() + "\n\n" + notes + "\n"


def phase_template(run: Run, args: argparse.Namespace, phase: str, path: str) -> str:
    """Setup and review need only the two sections, generation also consumes a handoff."""
    return phase_inputs(run, args, phase, path)[0]


def phase_inputs(run: Run, args: argparse.Namespace, phase: str, path: str) -> tuple[str, str | None]:
    """Read the template and select the same generation handoff for verification and expansion."""
    kind = getattr(args, "kind", None) or "pull-requests"
    handoff = GENERATE_KINDS[kind][1] if phase == "generate" else None
    queued = start_queue_record(args, {}) or {}
    if not queued.get("definitionSha256"):
        return (run.root / path).read_text(), handoff
    import durable_brief
    import queue_settings
    source = args.input if phase == "generate" else args.brief
    try:
        doc = durable_brief.read_admitted(run.root / source, queued["definitionSha256"])
        attached = doc["definition"]["settings"].get("artifacts")
        if ((attached or {}).get("enabled") or (queued.get("artifacts") or {}).get("enabled")) and queued.get("artifacts") != attached:
            raise Problem("brief artifacts do not match the admitted launch record")
        brief_artifacts.check(run.root, attached)
        texts = doc["definition"]["prompts"].get(phase) or {}
        if phase == "review" and not texts and queued.get("reviewAmendment"):
            # A late review can supply the template absent from the original
            # definition. Never replace an embedded prompt or read a floating one.
            import writer_runs
            import writer_workspace
            entry = next((e for e in queue_state.read(run.root)["entries"] if e["name"] == queued["entry"]), {})
            approval = entry.get("intake", {}).get("reviewAmendment", {})
            authority = writer_workspace.configured(run.root)
            if (not authority or not approval.get("commit") or approval.get("request") != queued["reviewAmendment"]
                    or approval.get("definitionSha256") != queued["definitionSha256"]
                    or approval.get("domain") != args.domain_run):
                raise Problem("the reviewed settings no longer select this review template")
            try:
                return writer_runs.retained_input(authority, approval.get("templateSha256")).read_text(), None
            except ValueError as exc:
                raise Problem(str(exc)) from None
        if not texts.get("first") or not texts.get("continue"):
            raise Problem(f"prompts.{phase}: the admitted brief is missing its first or continue text")
        if phase == "generate":
            # An admitted path can select a known instruction version, never an arbitrary file.
            selected = texts.get("handoffPath", handoff)
            pin = texts.get("handoffSha256")
            if selected != handoff:
                if kind != "product-planning" or selected != LEGACY_PLANNING_HANDOFF or not pin:
                    raise Problem(f"prompts.generate.handoffPath: unknown or unpinned instructions for {kind}")
                handoff = selected
            if pin and durable_brief.sha256_bytes((run.root / handoff).read_bytes()) != pin:
                raise Problem(f"prompts.generate.handoffSha256: {handoff} differs from the admitted handoff")
    except (OSError, queue_settings.Problem) as exc:
        raise Problem(str(exc)) from None
    return f"## First text\n\n{texts['first']}\n\n## Continue message\n\n{texts['continue']}\n", handoff


def cmd_setup(run: Run, a: argparse.Namespace) -> int:
    data = run.read()
    texts = a.prompt or a.prompt_file or getattr(a, "continue") or a.continue_file
    if data.get("session"):  # a setup run that has stopped: continued as `start` continues any run
        if not data.get("setup"):
            raise Problem(f"the run {run.name} is not a setup run: `single_run.py start {run.name}` continues it")
        if texts or a.record:
            raise Problem(f"the setup run {run.name} has its texts and its record: `setup` only continues it")
        return cmd_start(run, a)
    if not a.brief:
        raise Problem("a setup phase is for a brief: --brief FILE")
    try:
        template = phase_template(run, a, "setup", SETUP_TEMPLATE)
    except OSError:
        raise Problem(f"no {SETUP_TEMPLATE} in {run.root}: this checkout is on a line from before setup phases")
    brief = brief_named(run, a.brief, a.workspace)
    record = a.record or setup_record(brief)
    first, cont = setup_texts(template, brief, record)
    # A text of the run's own takes the template's place, with the brief and the record filled in the same way
    # (the queue gives an entry's `setupFirst` and `setupContinue` so; until 2026-12-03 a setup run's texts could
    # only be the template's).
    own = lambda text: template_texts(f"## First text\n\n{text}\n\n## Continue message\n\n-\n", {"brief": f"`{brief}`", "record": record})[0]
    given = text_of(a.prompt, a.prompt_file, "--prompt"), text_of(getattr(a, "continue"), a.continue_file, "--continue")
    if (given[0] and not ("{brief}" in given[0] and "{record}" in given[0])) or (given[1] and "{brief}" not in given[1]):
        raise Problem(f"a setup run's texts are {SETUP_TEMPLATE}'s unless its own name the brief and where the record goes "
                      "({brief} in each, and {record} in the first): a setup agent that is not told both writes no record")
    a.prompt, a.prompt_file = own(given[0]) if given[0] else first, None
    setattr(a, "continue", own(given[1]) if given[1] else cont)
    a.continue_file = None
    a.client, a.model, a.effort = a.client or SETUP_CLIENT, a.model or SETUP_MODEL, a.effort or SETUP_EFFORT
    setup = {"brief":brief,"record":record}
    index = (run.root/brief).with_suffix(".routing.json")
    if index.is_file() and index.resolve().is_relative_to(run.root.resolve()):
        import hashlib
        setup["routingIndex"] = {"path":str(index.resolve().relative_to(run.root.resolve())),
                                 "sha256":hashlib.sha256(index.read_bytes()).hexdigest()}
    return cmd_start(run, a, extra={"setup": setup,
                                    "afterSetup": f"land the run if it has a workspace, then `single_run.py notes {run.name}` "
                                                  f"(--to FILE for each other copy of the brief), commit, and start the domain run"})


def generation_record(output: str) -> str:
    """Where a brief's generation is written down by default: beside the briefs, named for the brief it writes."""
    return phase_files("generate", f"llm-dlc/loops/{Path(output).stem}.md")["record"]


def output_named(run: Run, output: str) -> str:
    """The brief a generation run writes: a Markdown file in the checkout (the agent commits it where it works),
    which does not exist yet or is the one an earlier leg of this run began."""
    path = Path(output)
    if path.is_absolute():
        try:
            path = path.resolve().relative_to(run.root.resolve())
        except ValueError:
            raise Problem(f"--output {output}: the brief is written in the checkout (llm-dlc/loops/NAME.md), where it "
                          f"is committed and the setup phase finds it")
    if path.suffix != ".md" or ".." in path.parts:
        raise Problem(f"--output {output}: a Markdown file in the checkout, such as llm-dlc/loops/NAME.md")
    return path.as_posix()


def cmd_generate(run: Run, a: argparse.Namespace) -> int:
    data = run.read()
    texts = a.prompt or a.prompt_file or getattr(a, "continue") or a.continue_file
    if data.get("session"):  # a generation run that has stopped: continued as `start` continues any run
        if not data.get("generate"):
            raise Problem(f"the run {run.name} is not a generation run: `single_run.py start {run.name}` continues it")
        if texts or a.record or a.input or a.output:
            raise Problem(f"the generation run {run.name} has its texts, its input and its brief: `generate` only continues it")
        return cmd_start(run, a)
    if not a.input or not a.output:
        raise Problem("a generation phase writes a brief from its input (a list of pull requests, or with --kind "
                      "product-planning any other handoff): --input FILE --output FILE")
    kind = getattr(a, "kind", None) or "pull-requests"
    template_name, _ = GENERATE_KINDS[kind]
    if texts:
        raise Problem(f"a generation run's texts are {template_name}'s: change the template, or `start` a run with "
                      f"texts of your own")
    try:
        template, handoff = phase_inputs(run, a, "generate", template_name)
    except OSError:
        raise Problem(f"no {template_name} in {run.root}: this checkout is on a line from before generation phases of kind {kind}")
    if not (run.root / handoff).is_file():
        raise Problem(f"no {handoff} in {run.root}: the brief author's instructions")
    source = brief_named(run, a.input, a.workspace)
    output = output_named(run, a.output)
    record = a.record or generation_record(output)
    # The files the author saves beside the brief, by the declaration the landing reads (phase_files).
    beside = phase_files("generate", output)
    a.prompt, cont = template_texts(template, {"input": f"`{source}`", "output": f"`{output}`", "record": f"`{record}`",
                                               "routing": f"`{beside['routing']}`", "lookup": f"`{beside['lookup']}`",
                                               "handoff": f"`{handoff}`"}, template_name)
    setattr(a, "continue", cont)
    a.brief = None  # the brief does not exist yet: the agent's instructions are the handoff, named in its texts
    a.client, a.model = a.client or GENERATE_CLIENT, a.model or GENERATE_MODEL
    a.effort, a.compact_at = a.effort or GENERATE_EFFORT, a.compact_at or GENERATE_COMPACT
    return cmd_start(run, a, extra={"generate": {"input": source, "output": output, "record": record,
                                                 **({"kind": kind} if kind != "pull-requests" else {})},
                                    "afterGenerate": f"land the run if it has a workspace; the brief {output} then has a "
                                                     f"setup phase (`single_run.py setup`) and a domain run, as any brief"})


def review_range(root: Path, folder: Path, base: str | None = None, head: str | None = None) -> tuple[str, str, str]:
    """The revision range a pre-landing fixer inspects in FOLDER: (base_id, head_id, commit_bullets)."""
    def rev_id(expr: str) -> str | None:
        r = subprocess.run(["jj", "--ignore-working-copy", "log", "-r", expr, "--no-graph", "-T", "commit_id"],
                           cwd=folder, capture_output=True, text=True)
        out = [line.strip() for line in r.stdout.splitlines() if line.strip()]
        return out[0] if r.returncode == 0 and out else None

    head_id = (rev_id(head) or head) if head else (rev_id("@-") or "@-")
    if base:
        base_id = rev_id(base) or base
    else:
        base_id = rev_id("fork_point(default@- | @-)") or rev_id("default@-") or rev_id("@--") or "default@-"
    r = subprocess.run(
        ["jj", "--ignore-working-copy", "log", "-r", f"({base_id}..{head_id})", "--no-graph",
         "-T", 'change_id.shortest(8) ++ " " ++ commit_id.shortest(12) ++ " " ++ description.first_line() ++ "\\n"'],
        cwd=folder, capture_output=True, text=True,
    )
    lines = [line.strip() for line in r.stdout.splitlines() if line.strip()] if r.returncode == 0 else []
    commits = "\n".join(f"- {line}" for line in reversed(lines)) if lines else "(no commits listed in range)"
    return base_id, head_id, commits


def review_texts(template: str, fills: dict[str, str]) -> tuple[str, str]:
    """The pre-landing fixer agent's first text and continue message, with the review range and brief filled in."""
    return template_texts(template, fills, REVIEW_TEMPLATE)


def cmd_review(run: Run, a: argparse.Namespace) -> int:
    data = run.read()
    texts = a.prompt or a.prompt_file or getattr(a, "continue") or a.continue_file
    if data.get("session"):  # a review run that has stopped: continued as `start` continues any run
        if not data.get("review"):
            raise Problem(f"the run {run.name} is not a review run: `single_run.py start {run.name}` continues it")
        if texts or getattr(a, "base", None) or getattr(a, "head", None) or getattr(a, "domain_run", None):
            raise Problem(f"the review run {run.name} has its texts and review range: `review` only continues it")
        return cmd_start(run, a)
    if not a.brief:
        raise Problem("a review phase is for a brief: --brief FILE")
    try:
        template = phase_template(run, a, "review", REVIEW_TEMPLATE)
    except OSError:
        raise Problem(f"no {REVIEW_TEMPLATE} in {run.root}: this checkout is on a line from before pre-landing review phases")
    brief = brief_named(run, a.brief, a.workspace)
    folder = (run_common.workspaces(run.root).get(a.workspace) if a.workspace else None) or run.root
    domain_run = getattr(a, "domain_run", None) or run.name.removesuffix("-review")
    domain_data = Run(run.root, domain_run).read() if domain_run and NAME.fullmatch(domain_run) else {}
    base = getattr(a, "base", None) or (domain_data.get("startRevision") if a.queue_record else None)
    base_id, head_id, commits = review_range(run.root, folder, base, getattr(a, "head", None))
    short = lambda rev: rev[:12] if re.fullmatch(r"[0-9a-f]{12,}", rev) else rev
    fills = {"brief": f"`{brief}`", "base": short(base_id), "head": short(head_id),
             "commits": commits, "domain_run": domain_run, "section": REVIEW_SECTION}
    first, cont = review_texts(template, fills)
    own = lambda text: template_texts(f"## First text\n\n{text}\n\n## Continue message\n\n-\n", fills, REVIEW_TEMPLATE)[0]
    given = text_of(a.prompt, a.prompt_file, "--prompt"), text_of(getattr(a, "continue"), a.continue_file, "--continue")
    if (given[0] and "{brief}" not in given[0]) or (given[1] and "{brief}" not in given[1]):
        raise Problem(f"a review run's texts are {REVIEW_TEMPLATE}'s unless its own name the brief ({{brief}})")
    a.prompt, a.prompt_file = own(given[0]) if given[0] else first, None
    setattr(a, "continue", own(given[1]) if given[1] else cont)
    a.continue_file = None
    # Older admitted prompts also ask the fixer to append a Markdown section. A durable brief
    # binds that body to its digest, so deliver notes through the annotation writer instead.
    if (start_queue_record(a, {}) or {}).get("definitionSha256"):
        import shlex
        guide = (f"\nThis is a durable brief. For the notes step, leave the authored body and settings intact. "
                 f"Pipe the single {REVIEW_SECTION} Markdown section to "
                 f"`python3 llm-dlc/tools/brief_records.py review-notes {shlex.quote(brief)} --run {run.name}` "
                 "on standard input and commit the updated file. This supersedes any instruction to edit the body.\n")
        a.prompt += guide
        setattr(a, "continue", getattr(a, "continue") + guide)
    a.client, a.model, a.effort = resolve_review(
        a.client, a.model, a.effort, domain_data.get("client"), domain_data.get("model"))
    if a.cycles is None:
        a.cycles = int(REVIEW_CYCLES)
    review_meta = {"brief": brief, "base": base_id, "head": head_id, "domainRun": domain_run, "section": REVIEW_SECTION}
    after = (f"when {run.name} finishes, use brief_queue.py next --finished {run.name} for the domain agent's final pass"
             if a.queue_record else f"when {run.name} finishes, land {domain_run}'s workspace")
    return cmd_start(run, a, extra={"review": review_meta, "afterReview": after})


def cmd_notes(run: Run, targets: list[str]) -> int:
    setup = run.read().get("setup")
    if not setup:
        raise Problem(f"the run {run.name} is not a setup run (`single_run.py setup`)")
    record = next((p for p in (run.root / setup["record"], run.folder / setup["record"]) if p.is_file()), None)
    if record is None:
        raise Problem(f"no record at {setup['record']}, in this checkout or in {run.folder}: the setup agent has not written it")
    notes = notes_of(record.read_text())
    state, gaps = record_state(record.read_text())
    if state == "free-form":
        # The free-form section is retired: it had no fixed sections, so anything passed. A setup hands over its record.
        raise Problem(f"{record} has the free-form `{SETUP_NOTES}` of setups before 2026-11-28 and no `{SETUP_RECORD}`: a setup hands over its "
                      f"record in five sections, which `python3 jobs/setup.py record REQUEST --into {setup['record']}` writes: continue the setup run")
    if state == "missing":
        raise Problem(f"{record} has no `{SETUP_RECORD}` section, or an empty one: continue the setup run, whose texts ask for it "
                      f"(`python3 jobs/setup.py record REQUEST --into {setup['record']}` writes it)")
    if gaps:
        raise Problem(f"the setup record in {record} lacks, or has empty: " + "; ".join(gaps) + ". It is written whole by "
                      f"`python3 jobs/setup.py record REQUEST --into {setup['record']}`, not by hand: continue the setup run")
    from writer_workspace import configured
    if authority := configured(run.root):
        import writer_runs
        frozen=writer_runs.input_file(authority,notes.encode())
        annotation={"digest":frozen.name,"setupRun":run.name,"record":setup["record"]}
        run.update(setupAnnotation=annotation)
        print(json.dumps({"changed":[],"annotation":annotation}))
        return 0
    files: list[Path] = []
    for name in [setup["brief"], *targets]:
        path = Path(name).expanduser()
        path = path if path.is_absolute() else run.root / path
        if not path.is_file():
            raise Problem(f"no brief at {path}")
        if path.resolve() not in [f.resolve() for f in files]:
            files.append(path)
    changed = []
    for path in files:
        old = path.read_text()
        import durable_brief
        if durable_brief.is_durable_text(old):
            doc = durable_brief.parse(old, strict=True, root=run.root)
            new_body = with_notes(doc["body"], notes)
            if durable_brief.normalize_body(new_body) != doc["body"]:
                amended = durable_brief.amend(
                    doc,
                    expected=doc["definitionSha256"],
                    actor=f"single_run.py notes {run.name}",
                    reason=f"Record setup handoff from {setup['record']}",
                    kind="setup-handoff",
                    body=new_body,
                    lineage_updates={"preSetupSha256": doc["definition"]["identity"]["lineage"].get("preSetupSha256") or doc["definitionSha256"]},
                    event_ref=setup["record"],
                    root=run.root,
                )
                durable_brief.write_atomic(path, amended["raw"])
                changed.append(path)
        else:
            new = with_notes(old, notes)
            if new != old:
                path.write_text(new)
                changed.append(path)
    inside = [str(f.resolve().relative_to(run.root.resolve())) for f in changed if f.resolve().is_relative_to(run.root.resolve())]
    print(json.dumps({"notes": str(record), "files": [str(f) for f in files], "changed": [str(f) for f in changed],
                      **({"next": f"commit {' '.join(inside)} with `sync.py commit --only`"} if inside else {})}, indent=1))
    return 0


def cmd_list(root: Path) -> int:
    rows = []
    for path in sorted((root / "llm-dlc" / "loop-summaries").glob("single-*/watch.json")):
        try:
            run = Run(root, path.parent.name.removeprefix("single-"))
        except Problem:
            continue
        data = run.read()
        loop = data.get("loop") or {}
        needs = needs_now(data)
        rows.append({**({"needs": needs["say"]} if needs else {}),
                     "name": run.name, "running": run.running(), "started": loop.get("started"), "ended": loop.get("ended"),
                     "workspace": data.get("workspace"), "session": data.get("session")})
    rows.sort(key=lambda row: "needs" not in row)  # a run that waits for a person is said first
    print(json.dumps(rows, indent=1))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, help=argparse.SUPPRESS)  # the detached loop's, and the tests'
    sub = ap.add_subparsers(dest="command", required=True)

    def named(command: str, text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(command, help=text)
        p.add_argument("name", metavar="NAME")
        return p

    s = named("start", "start the run, or continue one that has stopped")
    s.add_argument("--change-plan", help="application change plan in the run workspace for live and final summaries")
    s.add_argument("--force", action="store_true", help="continue a setup run even while its submitted batch still has unsettled jobs")
    u = named("setup", "start a brief's setup phase: a setup agent that only prepares what the brief needs, through jobs (/run-setup)")
    u.add_argument("--record", help="the setup's record, in the checkout (default llm-dlc/loops/BRIEF-setup.md)")
    g = named("generate", "start a brief's generation phase: a brief author that writes a brief from pull requests, or a planner from another handoff")
    g.add_argument("--input", help="the list of pull requests (a file of URLs)")
    g.add_argument("--output", help="the brief to write, in the checkout (llm-dlc/loops/NAME.md)")
    g.add_argument("--record", help="the generation's record (default llm-dlc/loops/OUTPUT-generation.md)")
    g.add_argument("--kind", choices=tuple(GENERATE_KINDS), default="pull-requests",
                   help="what the input is: a list of pull requests (the default), or any other handoff to plan from")
    r = named("review", "start a brief's pre-landing review / fixer phase on the domain run's unlanded commits")
    r.add_argument("--base", help="base revision of the unlanded diff to review (default: fork_point(default@- | @-))")
    r.add_argument("--head", help="head revision of the unlanded diff to review (default: @-)")
    r.add_argument("--domain-run", help="name of the domain run whose commits are being reviewed")
    for p in (s, u, g, r):  # setup, generate and review take start's options
        p.add_argument("--prompt")
        p.add_argument("--prompt-file")
        p.add_argument("--continue")
        p.add_argument("--continue-file")
        p.add_argument("--brief")
        p.add_argument("--workspace")
        p.add_argument("--start-revision", help="the eligible canonical Git SHA selected for this leg")
        p.add_argument("--leg-id", help="the logical execution identity of this continuation")
        p.add_argument("--queue-leg",action="store_true",help="record this launch for the authorized controller worker")
        p.add_argument("--session")
        p.add_argument("--fork", help="start the run's session as a copy of this one, which carries on untouched; the copy "
                                      "is made on that session's own client")
        p.add_argument("--client", choices=agent_client.CLIENTS,
                       help="who carries the agent's turns: claude (the default) or codex, for which the model's name is "
                            "resolved by the operator's equivalences (agent_client.py)")
        p.add_argument("--model")
        p.add_argument("--effort")
        p.add_argument("--memory", help="the loop's memory cap, as 12G; `none` runs it uncapped")
        p.add_argument("--compact-at", help="the tokens at which the session compacts itself mid-turn (600k), over the "
                                            "client's own setting; a run keeps it")
        p.add_argument("--compact-first", action="store_true",
                       help="compact the session this leg continues before its first text, so that a session near its "
                            "compaction point does not compact itself in the middle of the first cycle; this leg's alone. "
                            "With --fork: compact the fork's copy before the run's first text, never the session forked")
        p.add_argument("--cycles", type=int)
        p.add_argument("--queue-record", metavar="JSON",
                       help="the brief queue's: the entry, phase and kind this run is started for and the settings it "
                            "resolved, each with where it came from; kept in the run's record as `queue`")
        p.add_argument("--verdict-wait", type=int, help=f"seconds the loop waits for the watcher after a cycle ({VERDICT_WAIT})")
        p.add_argument("--no-verification", action="store_true", help="leave the verification queue alone")
        p.add_argument("--verification", action="store_true",
                       help="at a restart: keep the verification queue again, after a leg that left it alone")
        p.add_argument("--summary-interval", type=float, help=f"seconds between two summaries of `wait` ({INTERVAL})")
    w = named("wait", "block until something needs the watcher")
    w.add_argument("--interval", type=float)
    w.add_argument("--timeout", type=float, default=3300, help="seconds (default 3300, under an hour)")
    a = named("answer", "answer the open question")
    a.add_argument("verdict", choices=("continue", "stop", "await-round"))
    a.add_argument("--reason", required=True)
    a.add_argument("--confidence", choices=("high", "medium"), default="high")
    h = named("handoff", "for a run that has ended: whether its brief waits for the round it declared, or closes")
    h.add_argument("verdict", choices=HANDOFFS)
    h.add_argument("--reason", required=True)
    m = named("message", "print the continue message, or, for a person at their own terminal, set it")
    m.add_argument("text", nargs="?")
    m.add_argument("--file")
    named("status", "where the run stands, as data")
    summary_parser = named("summary", "a summary now")
    summary_parser.add_argument("--change-plan", type=Path, help="review this saved plan, including after a run ends")
    i = named("interval", "how often `wait` gives a summary")
    i.add_argument("seconds", type=float)
    c = named("cycles", "change how many cycles are left")
    c.add_argument("line")
    t = named("stop", "end the run after the cycle under way")
    t.add_argument("--now", action="store_true")
    named("collect", "collect and commit the verification results that are back")
    j = named("jobs", "block until the verification queue is clear, keeping it meanwhile")
    j.add_argument("--timeout", type=float, default=3300)
    named("land", "bring a workspace's commits to this checkout's line")
    h = named("unhang", "end the run's hung waits: wait loops whose pgrep pattern only matches themselves (VF-069), and "
                        "waits on a batch of jobs every one of which is held (VF-097 items 17 and 19)")
    h.add_argument("--min-age", type=float, default=10, help="minutes a loop must have run (10)")
    h.add_argument("--dry-run", action="store_true")
    n = named("notes", "put a setup run's notes into the brief, and into each other copy of it")
    n.add_argument("--to", action="append", default=[], metavar="FILE")
    h = named("handoff-summary", "render the current leg’s staged round for the ending loop")
    h.add_argument("leg", type=int)
    h.add_argument("start")
    loop = sub.add_parser("loop")  # detached by start
    loop.add_argument("name")
    loop.add_argument("--launch-intent", help=argparse.SUPPRESS)
    sub.add_parser("list", help="the runs this checkout knows")
    return ap


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    args = build_parser().parse_args(argv)
    root = (args.root or root).resolve()
    try:
        if args.command == "list":
            return cmd_list(root)
        run = Run(root, args.name)
        if args.command == "start":
            if args.cycles is not None and args.cycles < 0:
                raise Problem("--cycles takes a count of 1 or more, or 0 for no limit")
            return cmd_start(run, args)
        if args.command == "setup":
            if args.cycles is not None and args.cycles < 0:
                raise Problem("--cycles takes a count of 1 or more, or 0 for no limit")
            return cmd_setup(run, args)
        if args.command == "generate":
            if args.cycles is not None and args.cycles < 0:
                raise Problem("--cycles takes a count of 1 or more, or 0 for no limit")
            return cmd_generate(run, args)
        if args.command == "review":
            if args.cycles is not None and args.cycles < 0:
                raise Problem("--cycles takes a count of 1 or more, or 0 for no limit")
            return cmd_review(run, args)
        if args.command == "notes":
            return cmd_notes(run, args.to)
        if args.command == "handoff-summary":
            try:
                text = handoff_summary(run, args.leg, args.start)
            except (KeyError, TypeError, ValueError, OSError, Problem):
                text = None
            if not text:
                return 1
            print(text)
            return 0
        if args.command == "loop":
            return cmd_loop(run, args.launch_intent)
        if args.command == "wait":
            return cmd_wait(run, args.interval, args.timeout)
        if args.command == "answer":
            return cmd_answer(run, args.verdict, args.reason, args.confidence)
        if args.command == "handoff":
            return cmd_handoff(run, args.verdict, args.reason)
        if args.command == "message":
            return cmd_message(run, text_of(args.text, args.file, "the message"))
        if args.command == "status":
            status = state(run)
            if notices := queue_keeping.project_deliveries(run, history=True):
                status["projectNotifications"] = notices
            print(json.dumps(status, indent=1))
            return 0
        if args.command == "summary":
            if args.change_plan:
                print(preservation_summary(args.change_plan, details=True))
                return 0
            cur = state(run)
            print(summary(cur))
            run.update(lastSummary={"time": run_common.now(), "fingerprint": summary_fingerprint(cur)})
            return 0
        if args.command == "interval":
            if not run.read():
                raise Problem(f"no run {run.name} here ({run.dir})")
            run.update(interval=args.seconds)
            print(f"`wait` gives a summary every {run_common.span(args.seconds)} from now on")
            return 0
        if args.command == "cycles":
            return cmd_cycles(run, args.line)
        if args.command == "stop":
            return cmd_stop(run, args.now)
        if args.command == "collect":
            return cmd_collect(run)
        if args.command == "jobs":
            return cmd_jobs(run, args.timeout)
        if args.command == "unhang":
            return cmd_unhang(run, args.min_age, args.dry_run)
        return cmd_land(run)
    except Problem as e:
        # Relative to the checkout, or with `~`: the queue copies these words into blockers, its log and commit
        # messages, which are published (run_common.portable).
        print(f"single_run.py: {run_common.portable(str(e), root)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
