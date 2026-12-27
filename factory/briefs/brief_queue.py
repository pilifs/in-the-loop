"""The brief queue: the briefs a watcher runs, each as a single-agent run (single_run.py), with a setup phase before it
by default (.claude/skills/orchestrate-run/queue.md).

  llm-dlc/loop-summaries/queue.json   the queue as it stands (gitignored: it changes too often to commit)
  llm-dlc/loops/queue-journal/        every change to it, one JSON line each, a file a line (DAY/TIME-DIGEST.json, so
                                      that two sessions' lines never conflict), committed with the queue's own commits;
                                      the lines before 2026-12-07 are in llm-dlc/loops/queue.jsonl, frozen. Read the
                                      whole log with queue_state.journal_rows (`queue_history.py --root .`)
  briefs/inbox/manual/               interactive review with /intake-brief
  briefs/inbox/auto/                 submissions explicitly delegated to the watcher

Briefs in one workspace take turns: the one that has begun, else the first in the queue. Briefs in different
workspaces (the setting `workspace`) run side by side (queue_order.py).

Commands (python3 llm-dlc/tools/brief_queue.py COMMAND ...):
  preparation [--concurrency N] [--ahead N] [--pause|--resume] [--preview]
                                forecast or configure advance preparation of briefs marked earlySetup=yes

  add BRIEF [--name NAME] [--first | --after NAME | --before NAME] [--no-setup] [--no-review] [KEY=VALUE ...]
        put a brief on the queue: its copy goes into llm-dlc/loops/ unchanged and is committed. KEY=VALUE overrides a
        default for this brief alone (the keys of DEFAULTS), as does a front-matter block at the brief's top
        (`---`, `queue.KEY: VALUE` lines, `---`).
  intake list | show NAME       submissions, admitted plans, execution and time evidence
  intake preview FILE           review before --confirm PREVIEW or explicit auto assessment
  intake update NAME            review a change before start, or future review settings and holdAfter on a stopped domain
  intake resume NAME            complete an interrupted publication of an approved plan
  list | status                 the queue, the run under way, and what `next` would do; `status --json` as data
  move NAME (--first | --after NAME | --before NAME)
                                move a brief. One that has begun moves while no run of it is at work and nothing of it
                                waits to land. An interrupted domain run moves too, and is continued as it is when the
                                brief has the turn again. It commits its line of the log, and says why when it cannot
  hold NAME [--reason TEXT]     take a brief out of turn, with its runs and its place, until `release NAME`. A brief
                                that has begun and has holdAfter=yes holds the queue as well
  hold NAME --policy provider-filter-stop --reason TEXT
                                the same, because a provider's filter stopped its run. It is neither retried nor
                                rerouted, and its session is never continued
  release NAME                  put it back where it was
  release NAME --end-review --reason TEXT [--dry-run]
                                only a person: end a review that a provider's filter stopped, after the rounds that it
                                finished. The brief goes on to its author's final pass and its landing. The stopped
                                session is never continued. --dry-run shows what would happen
  archive --entry NAME OUTCOME REASON [--entry ...] [--dry-run]
                                take a policy stop off the list, and keep its record
  list --archived [--json]      inspect archived entries with their original blockers and decisions
  remove NAME                   take a brief off the queue (not one whose run is under way)
  set NAME proofMode=single-parent|as-briefed
                                choose who owns its domain proofs
  set NAME KEY=VALUE ...        change a brief's settings; `run=RUN` makes the queue follow another run (a fresh
                                session started by hand after a client refused the old one, say)
  defaults [KEY=VALUE ...] [--last-session ID [--last-session-client CLIENT]]
           [--last-review-session ID [--last-review-session-client CLIENT]]
                                print or change the queue's defaults. A change cannot move a brief that has begun
                                to another workspace. --last-session names the session `previous`
                                continues for that client (the defaults' client unless named) when the queue has
                                started no domain run of it yet; `previous` is kept per client, so a Codex brief never
                                continues a Claude session or the reverse; --last-review-session names the pre-landing
                                fixer's
  defaults --kind KIND [--new] KEY=VALUE ...
        change what a brief of a kind is started with when nothing is given with its entry: the kinds' settings, kept
        beside their texts in llm-dlc/loops/brief-kinds.json (`pull-requests`, `product`; --new defines another). The
        change is checked (the client, the model and the effort must go together, the template must be there), logged
        and committed with the file. `KEY=` takes a setting off the kind. An entry resolves its own settings first,
        then its kind's, then the queue's defaults; one queued before the file existed has no kind's settings.
        `defaults` alone prints every kind with what an entry of it resolves to. `session=previous` is the last
        session of the same kind and client (`--last-session ID --kind KIND` tells one by hand). If the queue last
        used that session in another workspace, this brief starts a new session. Refused from inside a run.
  machine [LIMIT=N ...]         show or change what agent sessions and verification jobs may use of this machine
                                together (machine_budget.py)
  next [--finished [RUN]]       the handover. It does every step that is due for each brief that has the turn, in order,
        and records each, so that it can be run again after a failure or a crash and carries on where it stopped: move the
        workspace onto the line and start the setup run; when that has finished, land it, put its notes into both
        copies of the brief and commit; move the workspace onto the line again and start the domain run; when that has
        finished, if `review` is configured (default for `product` briefs: persistent Gemini Neon xhigh fixer,
        1 cycle), start the pre-landing review run in the same workspace. A failed launch stays pending for another
        named --finished or a watcher waiver (waive-review RUN --reason TEXT). If the reviewer changes work beyond
        notes or generated traces, give the original domain session one final cycle. A failed final pass warns. Land
        the clean workspace once, mirror `## Review & Fixer Notes` back to the external brief if one exists,
        checkpoint develop, clear what is safe to clear, and go on to the next brief. A run that has stopped is taken
        as finished only with --finished: one stopped to wait on its jobs is continued with `single_run.py jobs` and
        `start`, not handed over. `scratch` in the report names work that an ended run has only in its scratch, and stops
        nothing. While several briefs are at work, name the RUN. A brief that cannot go on stops no
        other one, and the report has the other briefs under `others`. It never promotes `main` and never runs the
        default tests: both are the user's to decide, and it says so when a brief is done. A domain start that
        continues a session measures its context first (the settings `handover` and `handoverCompactAt`). On a line
        with an unresolved conflict `next` records nothing and takes no step: it prints why, with the files, and exits 1.
        When a landing it made changed the queue's own code in its checkout, it takes no further step itself: the
        same process becomes the landed code and does the rest, in one report (`handover`), with a line of the log.
        A handover it cannot make (code that is not committed, or does not start) is said (`handoverRefused`) and
        the call goes on as it is.
        One `next` works at a time, under the handover's lock, and not under the queue's: while it lands, `add`,
        `set`, `move`, `remove` and `hold` finish at once, and what they changed is brought together with what it
        did when it saves (queue_state.merge_queue). A second `next` meanwhile reports who is at work (`busy`) and does nothing.
  code                          the digest of the queue's own code in this checkout, which `next` hands over by
  hold [--reason TEXT]          hold the queue: `next` still lands, checkpoints and clears what has finished, but
                                starts no run until `resume`; for a pause between briefs, such as work by hand on the
                                code the next run will start from. A brief at work stops at its next phase: its review
                                and its final pass wait too
  hold --after NAME ... [--finish-setup NAME ...] [--reason TEXT]
                                hold the queue once the briefs named have landed, also while they run. The hold is
                                planned until then, and `status` says so. Each of them, and every other brief whose
                                domain run has started by then, goes on to its landing. Nothing else starts. --finish-setup lets
                                an early setup under way finish, whatever else changes; without --after it is added to
                                the hold or the plan there is
  watch [--timeout S]           block until there is something to say (a look every 30 s): verification jobs that
                                returned, a preparation that moved, a submission in the inbox, and each phase that has
                                ended and is not landed, once. Exit 3 when nothing happened in time
  resume                        end a hold: the next `next` starts what is due. While a hold is only planned, withdraw
                                the plan. A brief with holdAfter=yes holds the
                                queue itself once it is done, so that the briefs before it run on and it stops after
  report [--json]               each brief with its runs, cycles, landing and state
  report NAME | --session ID | --sessions [--since WHEN] [--json]
        which session worked which brief, in both directions (session_record.py). NAME: every session that worked the
        brief, in order, one line a leg of each of its runs (a restart after an error is a second leg), with the leg's
        time span, its cycles and how it ended. --session ID (or the beginning of one): every brief and phase that
        session worked, what it was forked from, and whether `previous` continues it. --sessions: every session.
        It reads the queue, its log, the runs' own records and their loop records, and writes nothing; from another
        workspace it reads the watcher's queue. A line from before the queue kept its sessions record (2026-12-04)
        says `reconstructed`, and what no record holds is said, not guessed. (`report URL` is a project's review.)

Families of briefs, delegated rounds, the assembly line with `prove URL`, and briefs written from a list of pull
requests are retired (llm-dlc/retired.md). Their records stay readable.

Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import hashlib
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from factory.briefs import conductor
from factory.base import decided, own_code, person
from factory.briefs import brief_records
from factory.briefs import brief_inbox
from factory.briefs import brief_intake
from factory.briefs import early_setup
from factory.briefs import early_dispatch
from factory.briefs import dead_letter
from factory.briefs import durable_brief
from factory.briefs import final_review
from factory.landing import landing
from factory.briefs import machine_budget
import project_pr
import project_routing
import run_common
from factory.briefs import queue_settings
from factory.briefs.queue_settings import (DEFAULTS, KINDS, KINDS_SCHEMA, KIND_KEYS, LOOPS, PHASE_KEYS, PROMPT_TEMPLATE, Problem,
                            SETTINGS_BY, TEXT_KEYS, brief_kinds, checked, checked_kind, effective, load_kinds,
                            name_for, placed, resolved, settings)
from factory.briefs.handover_policy import handover_decision
from factory.briefs.phase_rules import run_end
from factory.briefs import planned_hold
from factory.briefs import queue_dispatch
import queue_lock as locks
from factory.briefs import queue_order
from factory.briefs import queue_state
from factory.briefs import scratch_copy
from factory.briefs import session_record
from factory.briefs import single_run

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "jobs") not in sys.path:
    sys.path.append(str(REPO / "jobs"))  # the runner's modules, which the queue loads by name
from factory.briefs.queue_state import QUEUE, Landed, read, watcher_root
LOG = queue_state.JOURNAL_DIR  # what a queue commit names
SELF_COMMISSION = re.compile(r"brief_queue\.py\s+add\b|/orchestrate-run\b|single_run\.py\s+start\b")
STEPS_SETUP = ("setup-start", "setup-land", "notes")
# A pull request as a list of them names it: a GitHub URL, which `add` reads to tell a list from a brief and the
# `brief` step to check that the brief accounts for each one.
from project_pr import PULL
STEPS_DOMAIN = ("domain-start", "domain-land", "checkpoint", "cleanup")


def previous_session(data: dict, client: str, kind: str | None = None, *, workspace: str | None = None) -> str | None:
    sid = queue_state.previous_domain(data, client, kind)
    if sid and queue_state.flag_of(data, sid):
        return None
    if sid and workspace:
        # A parallel start may just have changed the client's last session. Its binding belongs to its
        # own workspace. Leave a hand-entered or legacy session with no workspace for the client to check.
        worked = ((data.get("sessions") or {}).get(sid) or {}).get("worked") or []
        if worked and (origin := worked[-1].get("workspace")) and origin != workspace:
            return None
    return sid


def _check_unflagged_session(data: dict, sid: str | None, context: str) -> None:
    if sid and sid not in ("previous", "new") and (flag := queue_state.flag_of(data, sid)):
        raise Problem(f"{context} names session {sid}, which is flagged by a provider policy stop "
                      f"({flag['entry']}): never continue or assign a flagged session (VF-046/VF-061); "
                      f"use `session=new` or `session=previous`")


def record_session(data: dict, client: str, session: str | None, kind: str | None = None) -> None:
    queue_state.remember_domain(data, client, session, kind)


def who() -> str:
    return queue_state.who(single_run.person_at_terminal)


def shown(path: Path) -> str:
    """A path as a person writes it: under the home folder with `~`."""
    try:
        return "~/" + str(path.resolve().relative_to(Path.home().resolve()))
    except ValueError:
        return str(path)


def now() -> str:
    return conductor.now()


# The queue's two locks (queue_lock.py). The queue's own is held only while queue.json is read, changed and written.
# Until 2026-12-04 `next` held it through a whole landing and its publication, and an `add` waited 7.5 minutes behind
# one with nothing to say why. A `next` now holds the handover's lock instead, from its first step to its last, and
# works on the queue as it read it: when it saves, what another command changed meanwhile is brought together with
# what it did (queue_state.merge_queue). A command that has to wait for either lock says who holds it, since when and for
# what, and gives up after the time below.
LOCK_WAIT = float(os.environ.get("BRIEF_QUEUE_LOCK_WAIT") or 60)       # the queue's own lock: held for milliseconds
HANDOVER_WAIT = float(os.environ.get("BRIEF_QUEUE_HANDOVER_WAIT") or 120)  # another `next` under way
COMMAND = None  # what this process is doing, for whoever waits on a lock it holds (set by main)


def _said(text: str) -> None:
    print(f"brief_queue.py: {text}", file=sys.stderr, flush=True)


def queue_lock(root: Path, what: str | None = None, wait: float | None = None):
    return queue_state.queue_lock(root, what or COMMAND, LOCK_WAIT if wait is None else wait, actor=who(), say=_said)


@contextlib.contextmanager
def locked(root: Path, what: str | None = None):
    with queue_lock(root, what), queue_state.rows_of_this_save(root) as rows:
        queue_state.recover_audit(root)
        data = read(root)
        before = copy.deepcopy(data)
        with queue_state.collecting() as events:
            for entry in queue_order.turns(data):
                taken_up(root, entry)
            yield data
            planned_hold.settle(data, now())
            preparing = early_setup.relevant(before) or early_setup.relevant(data)
            if preparing:
                early_setup.reconcile(root, data)
                revoke_before_save(root, before, data)
            queue_state.write(root, data, before=before, events=events, records=rows)
            if preparing:
                write_permits(root, data)


def taken_up(root: Path, entry: dict) -> str | None:
    """End the `parked` mark of a brief that has the turn again, or name its interrupted run while that still waits
    to be continued. A mark that outlived the run's return would give the turn to any brief placed before it."""
    if not entry.get("parked"):
        return None
    domain = (entry.get("runs") or {}).get("domain")
    if domain and queue_order.suspended(entry, single_run.Run(root, domain).read()):
        return domain
    queue_state.discard_field(entry, "parked")
    return None


class Working(queue_state.Working):
    def __init__(self, root: Path):
        super().__init__(root, lock=queue_lock, reader=read,
                         before_write=revoke_before_save, after_write=refresh_permits_after_save)

    def settle(self, merged):
        planned_hold.settle(merged, now())


@contextlib.contextmanager
def handover_lock(root: Path, wait: float | None = None):
    """One `next` at a time: its landings, publications and starts are not to interleave with another's. A second
    one says who is at work and for what, and gives up (queue_lock.Busy) after WAIT seconds."""
    path = (root / QUEUE).with_suffix(".next.lock")
    began = time.monotonic()
    with locks.held(path, name="the queue's handover (`brief_queue.py next`)", by=who(),
                                  what="next: reading the queue", wait=HANDOVER_WAIT if wait is None else wait,
                                  say=_said) as mine:
        acquired = time.monotonic()
        try:
            yield mine
        finally:
            # A host measurement, including unsuccessful handovers, outside the versioned queue.
            with contextlib.suppress(OSError):
                with path.with_suffix(".timing.jsonl").open("a") as stream:
                    stream.write(json.dumps({"at": now(), "waitSeconds": acquired - began,
                                             "heldSeconds": time.monotonic() - acquired}) + "\n")


def recordable(root: Path, value):
    """VALUE (a text, or a record's nested fields) as the queue commits it: a path inside the checkout relative to
    it and any other path under the user's home with `~` (run_common.portable). Every text the queue takes from a
    command's own words goes through here on its way into the log, a blocker, an event or a commit message, so that
    none of them names this machine's home."""
    return run_common.portable_value(value, root)


def log(root: Path, action: str, name: str | None, **fields) -> None:
    queue_state.append_command(root, {"time": now(), "action": action, **({"name": name} if name else {}),
                                      "by": who(), **recordable(root, fields)})



def changed(root: Path, paths: list[str]) -> list[str]:
    """Which of these files the working copy has changed."""
    if (paths and any(p.startswith(("briefs/accepted/", "briefs/artifacts/")) for p in paths)
            and all(p.startswith(("briefs/accepted/", "briefs/artifacts/", LOOPS + "/", queue_state.JOURNAL_DIR + "/"))
                    and p != queue_state.JOURNAL_DIR for p in paths)):
        # Intake names files only. A single snapshot includes all reviewed blobs up to the checkpoint limit.
        from checkpoint import MAX_BLOB
        query = run_common.jj(root, "--config", f"snapshot.max-new-file-size={MAX_BLOB // (1 << 20)}MiB",
                              "diff", "-r", "@", "--name-only", "--", *map(Landed.named, paths))
        if query.returncode:
            raise Problem(f"could not inspect reviewed inputs: {query.stderr.strip()[-350:]}")
        changed_paths = set(query.stdout.splitlines())
        return [p for p in dict.fromkeys(paths) if p in changed_paths]
    found = []
    for path in dict.fromkeys(paths):
        query = run_common.jj(root, "diff", "-r", "@", "--name-only", "--", path)
        if query.returncode:
            raise Problem(f"could not inspect the queue files before committing: {query.stderr.strip()[-350:]}")
        if query.stdout.strip():
            found.append(path)
    return found


def check_queue_receipt(authority, receipt, exit_code, diagnostic):
    """This receipt covers the queue update only. An earlier phase has its own receipt."""
    accepted = authority.receipt(receipt["submission"]) if receipt.get("submission") else None
    if not accepted and receipt.get("state") == "stale":
        before, after = (str(receipt.get(field) or "unknown")[:12] for field in ("expected", "observed"))
        raise Problem(f"the queue update is still pending because the writer moved from {before} to {after}. "
                      "Check the separate phase receipt before retrying a landing")
    if not accepted or accepted["descriptor"] != receipt.get("descriptor"):
        detail = (json.dumps(receipt, sort_keys=True) if receipt else diagnostic)[-500:]
        raise Problem("the queue change has no matching canonical acceptance receipt: " + detail)
    if exit_code:
        raise Problem(f"the queue change was admitted at {accepted['after'][:12]}, but the commit command "
                      f"exited {exit_code}. Check the checkout before retrying: {diagnostic[-350:]}")


def commit(root: Path, paths: list[str], title: str, body: str) -> None:
    """Commit these files alone, as CLAUDE.md says (`sync.py commit --only`); a failure that left them uncommitted
    stops the step. Files that did not change are left out."""
    paths = changed(root, paths)
    if not paths:
        return
    # Keep paths in the queue's generated messages portable across checkouts.
    title, body = recordable(root, title), recordable(root, body)
    from factory.landing.writer_workspace import configured, generated_subject
    authority = configured(root)
    if authority and len(title) > 72:
        verb, _, detail = title.partition(" ")
        title = generated_subject(verb, detail)
    r = subprocess.Popen([sys.executable, str(root / "llm-dlc/tools/sync.py"), "commit", "--only", *paths, "-m", title,
                          "-m", body], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    errors: list[str] = []

    def relay() -> None:
        # sync.py says whom it waits for when another command (a landing's step) holds the repository: a queue
        # command that waits there says so too, where until 2026-12-04 the line went into a captured stream.
        for said in r.stderr:
            errors.append(said)
            if said.startswith("waiting for "):
                _said(f"the commit of {', '.join(paths[:3])} is {said.strip()}")
    import threading
    with r:
        reader = threading.Thread(target=relay, daemon=True)
        reader.start()
        out = r.stdout.read()
        r.wait()
        reader.join(30)
    # A path the command says is in its commit is not left, even when another process has changed it again since:
    # every queue command appends to the queue's log. The line is read whole: `NOT in the commit: PATH` ends in the
    # same words.
    # sync.py's forms: `in the commit: PATH`, `... PATH (N file(s))`, and `... PATH; changed again since, ...`.
    held = {said.split(": ", 1)[1].split("; ")[0].split(" (")[0] for said in out.splitlines() if said.startswith("in the commit: ")}
    if authority:
        receipt = next((json.loads(line) for line in reversed(out.splitlines()) if line.startswith('{"')), {})
        check_queue_receipt(authority, receipt, r.returncode, "".join(errors) or out)
    left = [p for p in changed(root, paths) if p not in held]
    if left:
        raise Problem(f"could not commit {', '.join(left)}: {(''.join(errors) or out).strip()[-600:]}")


def checkpoint(root: Path) -> dict:
    """Put the line's last commit on develop (sync.py checkpoint): unattended, as the user decided on 2026-11-21."""
    rev = queue_state.writer_tip(root, integration_only=False) or "@-"
    r = subprocess.run([sys.executable, str(root / "llm-dlc/tools/sync.py"), "checkpoint", "--rev", rev], cwd=root,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise Problem(f"the develop checkpoint was refused (a refusal is reported, not worked round): "
                      f"{(r.stderr or r.stdout).strip()[-800:]}")
    return {"checkpoint": (r.stdout.strip().splitlines() or ["done"])[-1]}


def pruned(root: Path) -> dict | None:
    """What the pipeline's own prune removed and what it kept, with the reason for each (`pipeline.py prune --json`),
    or None when it could not be asked."""
    r = subprocess.run([sys.executable, str(root / "jobs/pipeline.py"), "prune", "--json"],
                       cwd=root, capture_output=True, text=True)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except ValueError:
        return None


def cleanup(root: Path) -> dict:
    """What is safe to clear between two briefs: the work folders the runner keeps for jobs that did not pass. The
    pipeline decides which, by one rule (`pipeline.py prune`): the job's result is collected, and the original
    sealed from that very attempt's work folder is verified in the archive. Until 2026-11-27 this function had a
    rule of its own, that every original of the *job* was verified, which says nothing of a later attempt whose
    capture failed. Nothing else is touched."""
    report = pruned(root)
    if report is None:
        return {"cleared": 0, "freedGB": 0.0, "keptNotYetSealed": 0, "problem": "the pipeline's prune could not be asked"}
    return {"cleared": len(report["removed"]), "freedGB": round(report["bytes"] / 2**30, 2),
            "keptNotYetSealed": len(report["kept"])}


def front_matter(text: str) -> dict:
    """A brief's own settings: `durable-brief/v1` specification, or legacy `queue.KEY: VALUE` lines in a `---` block at its very top."""
    if durable_brief.is_durable_text(text):
        return durable_brief.extract_flat_settings(durable_brief.parse(text, strict=True)["definition"])
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        k = re.match(r"\s*queue\.([A-Za-z]+)\s*:\s*(.*?)\s*$", line)
        if k and k.groups() != queue_settings.NO_GENERATION:
            out[k.group(1)] = k.group(2)
    return out


def queue_defaults_for_display(data):
    """Per-brief permission cannot be configured as a queue default."""
    return {k: v for k, v in {**DEFAULTS, **data["defaults"]}.items() if k not in ("earlySetup", "ending")}


def ran_with(entry: dict, s: dict, base: dict, origin: dict, phase: str) -> dict:
    """What a run's record names of the settings it was started with (PHASE_KEYS): the entry, the phase, the kind, and
    each setting with where it came from. S is what the run is started with and BASE what the entry resolves to
    (`resolved`): where they differ, the queue set it."""
    kind = s["kind"]
    durable = entry.get("durableBrief") if isinstance(entry.get("durableBrief"), dict) else None
    record = {"entry": entry["name"], "phase": phase, "kind": kind,
              **({"watcherLanding": True} if phase in ("domain", "review") and s.get("review", "none") != "none" else {}),
              "settings": {k: s.get(k, base.get(k)) for k in PHASE_KEYS[phase]},
              "from": {k: origin.get(k, "built-in") if s.get(k, base.get(k)) == base.get(k) else "launch" for k in PHASE_KEYS[phase]},
              **({"briefId": durable["briefId"], "briefRevision": durable["revision"],
                  "requestedEnvelope": {"memory": s.get("memory"),
                                        "cycles": s.get("reviewCycles" if phase == "review" else "cycles")},
                  "definitionSha256": durable["definitionSha256"]} if durable else {})}
    if phase == "domain" and s.get("ending") == "open":
        record["settings"]["ending"] = "open"
        record["from"]["ending"] = origin.get("ending", "entry")
    if phase == "setup" and s.get("earlySetup") == "yes":
        record["settings"]["earlySetup"] = "yes"
        record["from"]["earlySetup"] = origin.get("earlySetup", "entry")
    if durable and durable.get("artifacts", {}).get("enabled"):
        record["artifacts"] = durable["artifacts"]
    if phase == "review" and (amendment := entry.get("intake", {}).get("reviewAmendment")):
        record["reviewAmendment"] = amendment["request"]
    texts = [k for k in (("first", "continue") if phase == "domain"
                         else ("setupFirst", "setupContinue") if phase == "setup"
                         else ("reviewFirst", "reviewContinue") if phase == "review"
                         else ()) if s.get(k)]
    if texts:
        record["textsGivenInline"] = texts
    return record


def _watcher_landing_active(root: Path, entry: dict) -> bool:
    """Whether an entry's active, unlanded domain run froze watcherLanding=True (so review-start stays required)."""
    domain = (entry.get("runs") or {}).get("domain")
    if not domain or entry.get("state") not in ("domain", "review", "final") or "domain-land" in entry.get("done", ()):
        return False
    if entry["runs"].get("review") or (entry.get("ranWith") or {}).get("domain", {}).get("watcherLanding"):
        return True
    try:
        record = single_run.Run(root, domain).read()
    except single_run.Problem:
        return False
    return bool((record.get("queue") or {}).get("watcherLanding")) and not record.get("landed")


def _review_run_name(entry: dict, phase="review") -> str:
    if existing := (entry.get("runs") or {}).get(phase):
        return existing
    generation = entry.get("generation") or 0
    name = entry["name"]
    suffix = f"g{generation}" if isinstance(generation, int) else str(generation)
    candidate = f"{name}-{suffix}-{phase}" if generation else f"{name}-{phase}"
    if single_run.NAME.fullmatch(candidate):
        return candidate
    # Run names have a 48-character limit. Distinguish even entries with a common long prefix.
    tag = hashlib.sha256(json.dumps([name, generation]).encode()).hexdigest()[:12]
    return f"{name[:28]}-{tag}-{phase}"


def _entry_steps(root, entry, settings):
    steps = steps_of(settings, review_required=_watcher_landing_active(root, entry))
    done = entry.get("done", ())
    if ("domain-land" in done or ("review-start" in done and not entry["runs"].get("review"))
            or (entry.get("finalNote") or {}).get("status") in ("skipped", "warning", "ok")):
        return tuple(step for step in steps if step != "final-start")
    return steps


def due_run(entry: dict, due: str | None) -> str | None:
    """The run whose end the step DUE waits for: one that was started and is not landed. None before a start."""
    runs = entry.get("runs") or {}
    if due == "domain-land" and runs.get("review"):
        return runs.get("final") or runs["review"]
    return runs.get({"review-start": "domain", "final-start": "review", "setup-land": "setup", "domain-land": "domain"}.get(due))


def session_holder(root: Path, data: dict, session: str, but: dict) -> tuple[dict, str] | None:
    """The entry at work in SESSION (a phase of it started with that session and has not landed), other than BUT,
    with its run: by the runs' own records, so that it holds for a run from before the sessions record."""
    for e in data["entries"]:
        if e is but or e["state"] in ("done", "removed"):
            continue
        for phase, run in (e.get("runs") or {}).items():
            land_step = "domain-land" if phase in ("review", "final") else f"{phase}-land"
            if f"{phase}-start" in e["done"] and land_step not in e["done"] and single_run.Run(root, run).read().get("session") == session:
                return e, run
    return None


def kinds_view(data: dict) -> dict:
    """The kinds' settings for a reader (`defaults`): what the file has for each, and for a kind of brief what an
    entry of it with no settings of its own resolves to, each with where it comes from."""
    view = {}
    for name, kind in (data.get("kinds") or {}).items():
        view[name] = {**({"for": kind["for"]} if kind.get("for") else {}), "settings": kind["settings"]}
        s, origin = resolved(data, {"name": "-", "kind": name, "settings": {}, SETTINGS_BY: "kind"})
        view[name]["anEntryWithNoSettingsRunsWith"] = {k: f"{s[k]} ({origin[k]})" for k in KIND_KEYS}
    return view


def set_kind(root: Path, name: str, over: dict, new: bool = False) -> dict:
    """`defaults --kind KIND KEY=VALUE ...`: change a kind's settings in their file (KINDS), which the caller logs and
    commits. `KEY=` takes a setting off the kind, so that the queue's default stands again; `for=TEXT` says what the
    kind is for; --new defines a kind of brief the file does not have. Refused from inside a run: what later runs are
    started with is the watcher's to change, or a person's, never a step of an agent's work."""
    if loop := run_common.enclosing_loop():
        raise Problem(f"a kind's settings decide what every later run of the kind is started with: not changed from "
                      f"inside the loop {loop}. Say in your report what should change, for the watcher or the user")
    path = root / KINDS
    kinds = load_kinds(root)
    if kinds is None:
        raise Problem(f"no {KINDS} in {root}: this checkout is on a line from before the kinds' settings")
    if name not in kinds and not new:
        raise Problem(f"no kind {name} in {KINDS}: its kinds are {', '.join(kinds)} (--new defines a kind of brief)")
    if name in kinds and new:
        raise Problem(f"the kind {name} is in {KINDS} already: leave --new out to change it")
    over = dict(over)
    said = over.pop("for", None)
    kind = kinds.setdefault(name, {"for": said or "", "settings": {}})
    before = dict(kind["settings"])
    merged = {k: v for k, v in {**before, **over}.items() if v != ""}
    checked_kind(name, merged, root=root)
    kind["settings"] = merged
    if said is not None:
        kind["for"] = said
    document = {"schema": KINDS_SCHEMA, **{k: v for k, v in json.loads(path.read_text()).items() if k not in ("schema", "proofModes")}, "kinds": kinds}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(document, indent=1) + "\n")
    os.replace(tmp, path)
    return {"kind": name, "before": before, "settings": merged, **({"new": True} if new else {})}


def self_commissioning(text: str) -> list[str]:
    """The lines of a brief that tell whoever reads it to queue or start it. A brief is read by the agent that
    works it, and an agent never starts a run or queues its own brief: how to queue a brief is said to the
    person, outside it."""
    if durable_brief.is_durable_text(text):
        body = durable_brief.strip_for_body(text)
    else:
        body = re.sub(r"\A---[ \t]*\n.*?\n---[ \t]*\n", "", text, flags=re.S)
    return [f"line {n}: {' '.join(line.split())[:160]}" for n, line in enumerate(body.splitlines(), 1 + text.count("\n") - body.count("\n"))
            if SELF_COMMISSION.search(line)]


def position(a: argparse.Namespace) -> tuple[str | None, str | None]:
    if getattr(a, "first", False):
        return "first", None
    if getattr(a, "after", None):
        return "after", a.after
    if getattr(a, "before", None):
        return "before", a.before
    return None, None


def pull_requests(text: str) -> list[str]:
    """The pull requests a text names, as owner/repo#number, in order and each once."""
    out = []
    for owner, repo, number in PULL.findall(text):
        key = f"{owner}/{repo}#{number}"
        if key.lower() not in [k.lower() for k in out]:
            out.append(key)
    return out


# A line of a list of pull requests: the URL alone, or as a Markdown link, bulleted, numbered or bare.
PULL_LINE = re.compile(r"\s*(?:[-*+]|\d+[.)])?\s*(?:\[[^\]]*\]\(\s*<?|<)?" + PULL.pattern + r"[^\s)>]*>?\s*\)?\s*")


def is_pull_request_list(text: str) -> bool:
    """A list of pull requests, not a brief: every line with words on it is a pull request's link (a heading
    aside). A brief that mentions one in a sentence is a brief."""
    body = durable_brief.strip_for_body(text) if durable_brief.is_durable_text(text) else re.sub(r"\A---[ \t]*\n.*?\n---[ \t]*\n", "", text, flags=re.S)
    lines = [l for l in body.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    return bool(lines) and all(PULL_LINE.fullmatch(l) for l in lines)


def make_entry(root: Path, data: dict, source: Path, name: str | None = None, where: str | None = None,
               other: str | None = None, over: dict | None = None, *, reviewed_text: str | None = None) -> dict:
    """A brief's entry, put on the queue DATA (read under its lock): the file's copy is written into llm-dlc/loops/,
    and the caller logs the entry and commits the copy."""
    source = source.expanduser().resolve()
    if reviewed_text is None and not source.is_file():
        raise Problem(f"no brief at {source}")
    text = source.read_text() if reviewed_text is None else reviewed_text
    durable_doc = None
    if durable_brief.is_durable_text(text):
        durable_doc = durable_brief.parse(text, strict=True, root=root if (root / LOOPS).is_dir() else None)
        if durable_doc["header"]["recordKind"] != "runnable":
            raise Problem(f"{shown(source)} is a `{durable_doc['header']['recordKind']}` durable brief and cannot be dispatched directly; "
                          "inspect it or commission a runnable brief")
        db_ident = durable_doc["definition"]["identity"]
        db_id = db_ident["briefId"]
        db_rev = db_ident["revision"]
        db_sha = durable_doc["definitionSha256"]
        for existing in dead_letter.everywhere(data):
            if existing.get("state") == "removed":
                continue
            edb = existing.get("durableBrief") or {}
            if edb.get("briefId") == db_id:
                if edb.get("revision") == db_rev and edb.get("definitionSha256") == db_sha and not over:
                    return existing
                if edb.get("revision") == db_rev and edb.get("definitionSha256") != db_sha:
                    raise durable_brief.ConflictError(
                        f"conflicting payload claiming immutable revision {db_rev} of brief {db_id}: "
                        f"queued has {edb.get('definitionSha256')}, supplied has {db_sha}",
                    )
        pinned_flat = durable_brief.extract_flat_settings(durable_doc["definition"])
        if durable_doc["definition"].get("members") or durable_doc["definition"]["settings"]["phases"]["generate"]["enabled"]:
            raise Problem(f"{shown(source)} delegates its cases to other agents or asks for a brief to be written first. "
                          f"Both are retired (llm-dlc/retired.md): give the work to one brief")
        if any(pinned_flat.get(k) != v for k, v in (over or {}).items()):
            durable_doc = durable_brief.amend(
                durable_doc,
                expected=db_sha,
                actor=who(),
                reason="Admission settings override via `brief_queue.py add`",
                kind="settings-change",
                settings_updates=dict(over or {}),
                origin_label="cli",
                root=root if (root / LOOPS).is_dir() else None,
            )
            text = durable_doc["raw"]
            pinned_flat = durable_brief.extract_flat_settings(durable_doc["definition"])
        over = dict(pinned_flat)
        if name is None:
            name = durable_doc["definition"]["identity"].get("queueName") or db_id
        body_text = durable_doc["body"]
    else:
        over = {**front_matter(text), **(over or {})}
        body_text = text
    if is_pull_request_list(text):
        raise Problem(f"{shown(source)} is a list of pull requests, not a brief. Writing a brief from a list is retired "
                      f"(llm-dlc/retired.md): write the brief and queue that")
    checked(over, root=None if durable_doc else (root if (root / LOOPS).is_dir() else None), source=str(source))
    _check_unflagged_session(data, over.get("session"), shown(source))
    _check_unflagged_session(data, over.get("reviewSession"), f"{shown(source)} reviewSession")
    copy = f"{LOOPS}/{source.name}"
    try:
        inside = source.relative_to(root.resolve())
    except ValueError:
        inside = None
    for e in dead_letter.everywhere(data):
        if Path(e["source"]).expanduser().resolve() == source and e["state"] != "removed":
            raise Problem(f"{shown(source)} is on the queue already, as {e['name']}"
                          + (" (set aside)" if e.get(dead_letter.LIST) else ""))
    taken = {e["name"] for e in dead_letter.everywhere(data)}
    name = name or name_for(source, taken)
    if name in taken:
        raise Problem(f"a brief named {name} is on the queue already")
    single_run.Run(root, name + "-setup")
    target = root / copy
    if reviewed_text is not None:
        # A preview runs the same checks in memory. Custody starts only on admission.
        if inside is None or durable_doc is None:
            raise Problem("reviewed input must be a durable brief in this checkout")
        copy = str(inside)
    elif inside is None:
        if target.exists():
            if durable_doc is not None and durable_brief.is_durable_text(target.read_text()):
                existing_target = durable_brief.parse(target.read_text(), strict=True)
                if existing_target["definitionSha256"] != durable_doc["definitionSha256"]:
                    raise Problem(f"{copy} exists and differs from {shown(source)}: name the brief's file differently")
            elif target.read_text() != text:
                raise Problem(f"{copy} exists and differs from {shown(source)}: name the brief's file differently")
        target.parent.mkdir(parents=True, exist_ok=True)
        if durable_doc is not None:
            durable_brief.write_atomic(target, text)
        else:
            target.write_text(text)
    else:
        copy = str(inside)
        if durable_doc is not None and (root / copy).read_text() != text:
            durable_brief.write_atomic(root / copy, text)
    # What the brief is for decides the texts it gets when nothing names any (KIND_PROMPT): it proves pull requests
    # when it names any, and is product work otherwise. `kind=...` says so where this is wrong.
    kind = (over["kind"] if durable_doc is not None and over.get("kind") not in (None, "auto") else
            "pull-requests" if pull_requests(body_text) else "product")
    warnings = [f"the brief tells whoever reads it to queue or start it ({where_}): an agent never queues its own brief, so say "
                f"that to the person, outside the brief" for where_ in self_commissioning(text)]
    entry = {**queue_state.new_entry(name), "source": shown(source), "copy": copy, "settings": over,
             "runs": {}, "added": now(), "kind": kind, **({"warnings": warnings} if warnings else {}),
             # Durable briefs pin their settings (`settingsBy: durable`); legacy briefs use kinds when present.
             **({SETTINGS_BY: "durable", "durableBrief": durable_brief.queue_metadata(durable_doc, copy_path=copy)}
                if durable_doc is not None
                else ({SETTINGS_BY: "kind"} if data.get("kinds") else {}))}
    if early_setup.enabled(entry):
        queue_settings.validate_early_setup(effective(data, entry))
    from factory.landing.writer_workspace import configured
    if reviewed_text is None and (authority := configured(root)):
        from factory.briefs import writer_runs
        queue_state.update_entry(entry,approvedBrief=writer_runs.freeze_entry(authority,root,entry,root / copy if durable_doc is not None else source))
    placed(data["entries"], entry, where, other)
    return entry


def log_added(root: Path, entry: dict, where: str | None, other: str | None) -> None:
    log(root, "add", entry["name"], source=entry["source"], copy=entry["copy"], settings=entry["settings"],
        **({"position": where, "other": other} if where else {}),
        **({"kind": entry.get("kind"), SETTINGS_BY: entry[SETTINGS_BY]} if entry.get(SETTINGS_BY) else {}))


def queued(root: Path, entry: dict, where: str | None = None, other: str | None = None, why: str = "") -> None:
    """The commit of an entry just added, with its copy."""
    at = "at the head" if where == "first" else f"{where} {other}" if where else "at the end"
    over = entry["settings"]
    commit(root, [entry["copy"], LOG], f"Queue the brief {entry['name']}",
           f"The brief {entry['source']} is copied unchanged to {entry['copy']} and put on the brief queue "
           f"(llm-dlc/tools/brief_queue.py), {at}" + (f", with its own settings {json.dumps(over)}" if over else "")
           + (f". {why}" if why else "") + ".")


def add(root: Path, source: Path, name: str | None = None, where: str | None = None, other: str | None = None,
        over: dict | None = None) -> dict:
    if source.expanduser().resolve().is_relative_to(root.resolve() / brief_inbox.INBOX):
        raise Problem("review submissions with intake preview before admitting them")
    if not source.expanduser().is_file():
        raise Problem(f"no brief at {source}")
    with locked(root) as data:
        before_names = {e["name"] for e in dead_letter.everywhere(data)}
        entry = make_entry(root, data, source, name, where, other, over)
        resolved_existing = entry["name"] in before_names
        took, origin = resolved(data, entry)
        if not resolved_existing:
            log_added(root, entry, where, other)
    if resolved_existing:
        return {**entry, "resolvedExisting": True}
    queued(root, entry, where, other)
    for warning in entry.get("warnings") or []:
        print(f"warn: {entry['name']}: {warning}", file=sys.stderr)
    # What the entry will be told, said when it is queued: the kind `add` took it for decides the default texts.
    queue_state.update_entry(entry, texts={"kind": took["kind"], "prompt": took["prompt"],
                      **{k: "given inline" for k in TEXT_KEYS if took.get(k)}})
    if entry.get(SETTINGS_BY):
        # And what it will run with, each setting with where it comes from (its own, its kind's, the queue's): a
        # kind's setting is read again when a phase starts, so a later `defaults --kind` still reaches it.
        phases = [p for p in PHASE_KEYS if f"{p}-start" in steps_of(took)]
        runs_with = {p: {k: f"{took[k]} ({origin.get(k, 'built-in')})" for k in PHASE_KEYS[p]} for p in phases}
        if "final" in runs_with:
            runs_with["final"].update(session="original domain session", cycles="1 (final pass)")
        queue_state.update_entry(entry, runsWith=runs_with)
    return entry


def project_status(root: Path, url: str, revision: str | None = None, *, selected=None, live=False, assessment=None) -> dict:
    record = selected or project_pr.lookup(root, url, revision, assessment)
    directory = project_pr.folder(record)
    # The watcher's queue: a file of that name in another workspace is a leftover and says nothing about today's entries.
    rows = [e for e in read(watcher_root(root))["entries"] if e.get("project") == str(directory)]
    entry = next((e for e in rows if e.get("generatedBy")), rows[0] if rows else {})
    state = entry.get("state", "submitted")
    review = root / directory / "review.json"
    published = json.loads(review.read_text()) if review.is_file() else {}
    stopped = root / directory / "setup-stop.json"
    setup_stop = json.loads(stopped.read_bytes()).get("firstBlocker") if stopped.is_file() and not (stopped.parent / "handoff.json").is_file() else None
    jobs = []
    if live and (root / directory / "job.manifest.json").is_file():
        import project_evidence
        batch = project_evidence.load(root / directory / "job.manifest.json")["batch"]
        snapshot = project_evidence.job_setup.pipeline("view", "--batch", batch)
        if snapshot.stdout:
            for j in json.loads(snapshot.stdout)["jobs"]:
                jobs.append({"job": j["id"], "state": j["state"], "why": project_pr.public_reason(j["why"]),
                             "receiptCommit": (j.get("result") or {}).get("commit")})
    return {**record, "workflow": "Proof Workflow", "state": (published.get("state") if published.get("state") != "queued" else None) or
            ("open" if record.get("blocker") or setup_stop else state), "queueEntry": entry.get("name", None if record.get("parentRun") else record["entry"]),
            "generation": entry.get("generation"), "disposition": entry.get("disposition"),
            "firstBlocker": published.get("firstBlocker") or record.get("blocker") or setup_stop or entry.get("problem"), "report": str(directory / "review.md"), "jobs": jobs}


def show_project(row):
    print(f"Proof Workflow · {row['url']} · {row['state']}")
    if row.get("parentRun") and not row.get("queueEntry"):
        print(f"  Owned by run {row['parentRun']} in its workspace")
    if row.get("before"):
        print(f"  {row['kind'].capitalize()} comparison  {row['before'][:12]} → {row['after'][:12]}")
    if row.get("firstBlocker"):
        print(f"  First blocker  {row['firstBlocker']}")
    for job in row["jobs"]:
        print(f"  {job['job']}  {job['state']}")
    if row.get("parentRun") and not row.get("queueEntry"):
        print(f"  Case  {Path(row['report']).parent}")
    else:
        print(f"  Review  {row['report']}")


def enclosing_run(root: Path, home: Path) -> dict | None:
    """The run a command is called from, when it is called from one: the run whose loop this process is in, when the
    watcher's checkout HOME knows a run of that name, else the run at work in the workspace ROOT. None for a person's
    or a watcher's own session."""
    loop = run_common.enclosing_loop()
    name = loop.removeprefix("feature-loop-").removeprefix("single-") if loop else None
    if name and single_run.NAME.fullmatch(name):
        known = single_run.Run(home, name).read()
        if known.get("session"):
            return {"run": name, "workspace": known.get("workspace") or str(known.get("folder") or home)}
    if root.resolve() == home.resolve():
        return None
    for path in sorted((home / "llm-dlc" / "loop-summaries").glob("single-*/watch.json")):
        try:
            known = json.loads(path.read_text())
            at_work = (Path(known["folder"]).resolve() == root.resolve() and single_run.Run(home, known["name"]).running())
        except (OSError, ValueError, KeyError, TypeError, single_run.Problem):
            continue
        if at_work:
            return {"run": known["name"], "workspace": known.get("workspace") or str(root)}
    return None


# -- a line with an unresolved conflict

def line_conflicts(root: Path) -> dict[str, list[str]]:
    """The unresolved conflicts of the watcher's line: the working-copy commit and its parents that jj marks as
    conflicted, each with its files. A conflict comes from a jj operation (a merge, a rebase), so it is asked first
    without a snapshot, which changes nothing and is what every look of a watcher at the queue costs. Only when jj
    has one on record is the working copy read as well: someone may have resolved it in the files since."""
    if not (root / ".jj").exists():
        return {}

    def marked(snapshot: bool) -> list[str]:
        r = run_common.jj(root, "log", "--no-graph", "-r", "(@ | @-) & conflicts()", "-T", 'commit_id ++ "\n"', snapshot=snapshot)
        if r.returncode != 0:
            raise Problem(f"could not ask jj whether the line has an unresolved conflict: {r.stderr.strip()[-350:]}")
        return r.stdout.split()

    found = {}
    for commit in marked(False) and marked(True):
        try:
            found[commit] = landing.conflicted(root, commit)
        except run_common.Problem as e:
            found[commit] = [f"(its files could not be listed: {e})"]
    return found


CONFLICT_NEXT = ("Resolve the conflict, or take the merge back (llm-dlc/operating-notes.md, \"A landing that conflicts\"), "
                 "then run `brief_queue.py {command}` again")


def conflict_refusal(root: Path, command: str) -> dict | None:
    """The report of a command that records nothing because the line has an unresolved conflict, or None. When run
    44's landing failed with a conflict, `next` still recorded its handover commit into the conflicted merge."""
    found = line_conflicts(root)
    if not found:
        if (root / ".jj").exists() and len(run_common.working_parents(root)) > 1:
            return {"refused": "the watcher’s working copy is a merge in progress; finish it before advancing the queue",
                    "next": CONFLICT_NEXT.format(command=command)}
        return None
    paths = sorted({path for paths in found.values() for path in paths})
    return {"refused": f"the watcher's line has an unresolved conflict in {', '.join(paths[:8])}"
                       + (f" and {len(paths) - 8} more" if len(paths) > 8 else "")
                       + f": `{command}` records nothing on it (no queue change, no log line, no commit) and takes no step",
            "conflicted": paths, "conflictedCommits": {commit[:12]: paths for commit, paths in found.items()},
            "next": CONFLICT_NEXT.format(command=command)}


def commit_log(root: Path, report: dict, title: str, body: str) -> None:
    """Commit the queue's log, so that the default workspace is left clean; never into a line that a step has left
    with an unresolved conflict, where the commit would become part of the conflicted merge."""
    try:
        found = line_conflicts(root)
        if found:
            paths = sorted({path for paths in found.values() for path in paths})
            report["logNotCommitted"] = (f"the line has an unresolved conflict in {', '.join(paths[:8])}: the queue's log is "
                                         f"left uncommitted. " + CONFLICT_NEXT.format(command="next"))
            return
        names = {step.split(": ", 1)[0] for step in report.get("steps", []) if isinstance(step, str)}
        names |= {row["brief"] for row in (report, *report.get("others", ())) if row.get("started")}
        copies = []
        if names:
            for entry in read(root)["entries"]:
                if (entry["name"] in names and entry.get("durableBrief")
                        and not entry.get("intake", {}).get("pending")):
                    durable_brief.read_admitted(root / entry["copy"], entry["durableBrief"]["definitionSha256"])
                    copies.append(entry["copy"])
        commit(root, [LOG, *copies], title, body)
    except Problem as e:
        report["logNotCommitted"] = str(e)


def landed_bytes(root: Path, path: str, commit: str | None = None) -> bytes | None:
    """A file as a commit of the line holds it (the landed line's last commit when none is named), or None. Its bytes
    as committed, never decoded: a brief's asset may be binary (an archive of classes), and its digest is of those
    bytes."""
    commit = commit or Landed(root).commit
    if not commit:
        return None
    r = subprocess.run(["jj", "--ignore-working-copy", "file", "show", "-r", commit, "--", Landed.named(path)],
                       cwd=root, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def permits_file(root: Path) -> Path:
    """Where the runner reads which early setups may use it (jobs/setup_permits.py): the store every workspace shares,
    beside the drain mark, or the runner's state folder where there is none."""
    import setup_permits
    named = os.environ.get("VERIFY_REPO_STORE")
    store = named if named and Path(named).is_dir() else run_common.store(root)
    return setup_permits.file(store, root / "verification" / ".state")


def revoke_before_save(root, before, after):
    """Remove old permits first. A crash can delay work until the next poll, never grant withdrawn work."""
    if not early_setup.relevant(before):
        return
    old = early_setup.permits(before)
    new = early_setup.permits(after)
    if any(ticket not in kept for previous, kept in zip(old, new) for ticket in previous):
        write_permits(root, before, allowed=new)


def refresh_permits_after_save(root, before, after):
    if early_setup.relevant(before) or early_setup.relevant(after):
        write_permits(root, after)


def write_permits(root: Path, data: dict, *, allowed=None) -> None:
    """Tell the runner which early setups may use it now: written when it differs from what is on file, so a look that
    changes nothing writes nothing."""
    import setup_permits
    path = permits_file(root)
    early, foreground = early_setup.permits(data)
    if allowed is not None:
        early = [ticket for ticket in early if ticket in allowed[0]]
        foreground = [ticket for ticket in foreground if ticket in allowed[1]]
    on_file = setup_permits.read(path)
    if on_file is None and not early and not foreground:
        return
    if on_file and "unreadable" not in on_file and (on_file["early"], on_file["foreground"]) == (early, foreground):
        return
    setup_permits.write(path, by=who(), at=now(), early=early, foreground=foreground)


def run_tool(root: Path, *args: str) -> dict:
    """A single_run.py command, in this process: what it printed, as data, or the problem it named."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = single_run.main([str(a) for a in args], root=root)
    if status != 0:
        if status == os.EX_TEMPFAIL and args[0] == "review":
            raise BlockingIOError(recordable(root, err.getvalue().strip()))
        raise Problem(recordable(root, f"single_run.py {' '.join(map(str, args[:2]))}: {(err.getvalue() or out.getvalue()).strip()}"))
    try:
        return json.loads(out.getvalue())
    except ValueError:
        return {"output": out.getvalue().strip()}


def onto_line(root: Path, workspace: str) -> str:
    return landing.onto_line(root, workspace)


def inline_text(text: str, brief: str, record: str = "") -> str:
    """A text given inline with its placeholders filled in, as a template's are."""
    return single_run.template_texts(f"## First text\n\n{text}\n\n## Continue message\n\n-\n", {"brief": f"`{brief}`", "record": record})[0]


def domain_run_name(entry):
    restart = (entry.get("intake") or {}).get("domainRestart")
    return restart["run"] if restart else entry["name"]


def prompt_files(root: Path, entry: dict, s: dict) -> tuple[Path, Path]:
    from factory.landing.writer_workspace import configured
    if entry.get("durableBrief"):
        # A queued copy can advance independently of the author's original file.
        entry = {**entry, "source": entry["copy"]}
    if authority := configured(root):
        from factory.briefs import writer_runs
        approved=writer_runs.brief_at(authority,root,entry,entry.get("generation") or 0)
        if approved:
            entry={**entry,"source":str(writer_runs.brief_file(authority,approved))}
    verbatim = s["prompt"] == "verbatim"
    if verbatim:
        queue_settings.validate_verbatim(s)
    template = root / PROMPT_TEMPLATE.format(s["prompt"])
    if durable := entry.get("durableBrief"):
        admitted = durable_brief.read_admitted(root / entry["copy"], durable["definitionSha256"])
        attached = admitted["definition"]["settings"].get("artifacts")
        queued_att = durable.get("artifacts")
        if ((attached or {}).get("enabled") or (queued_att or {}).get("enabled")) and queued_att != attached:
            raise Problem("brief artifacts do not match the admitted queue record")
        dom_p = admitted["definition"].get("prompts", {}).get("domain", {})
        if not dom_p.get("first") or not dom_p.get("continue"):
            raise Problem("prompts.domain: the admitted brief is missing its first or continue text")
        if verbatim and any(dom_p[k] != s[k] for k in ("first", "continue")):
            raise Problem("the inline texts differ from the admitted brief")
    else:
        dom_p = s
    if verbatim:
        first, cont = (dom_p[k].replace("{brief}", f"`{entry['source']}`") for k in ("first", "continue"))
    else:
        first = inline_text(dom_p["first"], entry["source"]) if dom_p.get("first") else None
        cont = inline_text(dom_p["continue"], entry["source"]) if dom_p.get("continue") else None
    if first is None or cont is None:  # the template gives what the entry does not give itself
        try:
            texts = single_run.setup_texts(template.read_text(), entry["source"], "")
        except OSError:
            raise Problem(f"no prompt template {template.relative_to(root)}")
        first, cont = first or texts[0], cont or texts[1]
    folder = Path.home() / ".cache" / "in-the-loop" / "prompts"
    folder.mkdir(parents=True, exist_ok=True)
    paths = folder / f"{entry['name']}-prompt.txt", folder / f"{entry['name']}-continue.txt"
    paths[0].write_text(first)
    paths[1].write_text(cont)
    return paths


def _handover_record(session: str, setting: str, threshold: int, measured: dict) -> dict:
    context = measured.get("contextTokens")
    compacted = bool(measured.get("compactedSince"))
    did, why = handover_decision(setting, context, threshold, compacted)
    return {"session": session, "contextTokens": context, "compactedSince": compacted, "threshold": threshold,
            "setting": setting, "did": did, "why": why, **({"basis": measured["basis"]} if measured.get("basis") else {})}


def handover(root: Path, s: dict, session: str) -> dict:
    """The handover of SESSION to a domain run that is to continue it: what was measured and what is done, for the
    start's report, the entry and the queue's log. Only the usage counts of the session's log are read."""
    try:
        threshold = single_run.agent_client.tokens(s["handoverCompactAt"])
    except single_run.agent_client.Problem as e:
        raise Problem(f"handoverCompactAt: {e}") from None
    measured = {"contextTokens": None}
    if s["handover"] != "off":
        folder = run_common.workspaces(root).get(s["workspace"]) if s.get("workspace") else root
        measured = single_run.session_context(folder or root, s["client"], session)
    return _handover_record(session, s["handover"], threshold, measured)


def review_handover(root: Path, s: dict, folder: Path, session: str) -> dict:
    """The handover of SESSION to a pre-landing review run that continues it (reviewHandover, reviewCompactAt)."""
    try:
        threshold = single_run.agent_client.tokens(s["reviewCompactAt"])
    except single_run.agent_client.Problem as e:
        raise Problem(f"reviewCompactAt: {e}") from None
    measured = {"contextTokens": None}
    if s["reviewHandover"] != "off":
        measured = single_run.session_context(folder, s["reviewClient"], session)
    return _handover_record(session, s["reviewHandover"], threshold, measured)


def run_state(root: Path, name: str, data: dict | None = None) -> str:
    """For whoever looks: a state that can't be read counts as none. By the state DATA if the caller has read it."""
    run = single_run.Run(root, name)
    data = run.read() if data is None else data
    if not data.get("session"):
        return "none"
    return "running" if run.running(data) else "stopped"


def parked_domain_receipt(root: Path, entry: dict, name: str) -> str | None:
    """The receipt of a domain run that was stopped before it left any work: another brief may use its workspace, and
    the run is continued later as it is. None for any other run."""
    import sqlite3
    from factory.briefs import writer_runs
    from factory.landing.writer_workspace import configured, has_commits, jj

    try:
        run = single_run.Run(root, name)
        record = run.read()
        workspace, base = record.get("workspace"), record.get("startRevision")
        if (not workspace or not base or record.get("landed") or not record.get("session")
                or not (authority := configured(root)) or not writer_runs.confirmed_stop(authority, run, entry)):
            return None
        reviewer = _review_run_name(entry)
        if review_launch_state(authority, reviewer) or run_state(root, reviewer) != "none":
            return None
        folder = Path(jj(root, "workspace", "root", "--name", workspace))
        if str(folder) != record.get("folder") or run_common.loops_in(folder):
            return None
        head, = _review_parents(folder)
        if not authority.ancestor(base, head) or not landing.merged_in(root, workspace):
            return None
        # A later tenant can have advanced this checkout, so ask for the stopped session's own commits.
        if has_commits(authority, record["session"], base):
            return None
        return record["endedLegReceipt"]
    except (Problem, OSError, ValueError, sqlite3.Error):
        return None


def _review_parents(folder: Path) -> list[str]:
    """A skip or waiver requires positive evidence of a clean, single-parent workspace."""
    diff = run_common.jj(folder, "diff", "-r", "@", "--name-only")
    if diff.returncode:
        raise Problem("cannot verify the domain workspace is clean")
    if dirty := diff.stdout.splitlines():
        shown = ", ".join(dirty[:5]) + (f", +{len(dirty) - 5} more" if len(dirty) > 5 else "")
        raise Problem(f"domain workspace has uncommitted edits ({shown})")
    parents = run_common.working_parents(folder)
    if len(parents) != 1:
        raise Problem(f"domain workspace has {len(parents)} parents, expected a single commit before review")
    return parents


def _inspect_reviewer(root, entry, folder):
    """Handle partial reviewer edits once, before the original session gets the workspace back."""
    review_run = entry["runs"]["review"]
    rev_obj = single_run.Run(root, review_run)
    rev_data = rev_obj.read()
    loop = rev_data.get("loop") or {}
    warnings: list[str] = []
    if not rev_data.get("session"):
        warnings.append(f"{review_run} left no session record")
    elif loop.get("needs") or rev_data.get("signIn"):
        why = (loop.get("needs") or {}).get("say") or "sign-in needed"
        warnings.append(f"{review_run} stopped needing attention ({why})")
    elif loop.get("status") not in (None, 0) or loop.get("exit") not in (None, 0):
        code = loop.get("status") if loop.get("status") not in (None, 0) else loop.get("exit")
        warnings.append(f"{review_run} ended with non-zero status ({code})")

    if ended := dead_letter.ended_review(entry, review_run):
        warnings.append(dead_letter.told_of(ended))
    if saved := final_review.preserve_partial(rev_obj, folder, "review"):
        warnings.append(saved)

    if warnings:
        reason = "; ".join(warnings)
        queue_state.update_entry(entry, reviewNote={"status": "warning", "run": review_run, "reason": reason, "at": now()})
        log(root, "review-warning", entry["name"], run=review_run, why=reason)
    else:
        queue_state.update_entry(entry, reviewNote={"status": "ok", "run": review_run, "at": now()})


def _mirror_review_notes(root: Path, entry: dict, review_run: str) -> str | None:
    """Mirror `## Review & Fixer Notes` from the landed repo brief back to the external `source` brief if present.

    Never raises: failure to mirror is logged as a warning so it never blocks landing.
    """
    copy_path = root / entry["copy"]
    source_raw = entry.get("source")
    if not source_raw or not copy_path.is_file():
        return None
    try:
        text = copy_path.read_text()
        if durable_brief.is_durable_text(text):
            doc = durable_brief.parse(text)
            annotations = list(durable_brief.review_annotations(doc, review_run))
            notes = annotations[-1]["text"] if annotations else single_run.review_notes_of(doc["body"])
        else:
            notes = single_run.review_notes_of(text)
        if not notes:
            return None
        source_path = Path(source_raw).expanduser()
        if not source_path.is_absolute():
            source_path = root / source_path
        if not source_path.is_file() or source_path.resolve() == copy_path.resolve():
            return None
        old = source_path.read_text()
        if durable_brief.is_durable_text(old):
            changed = brief_records.record_review_notes_on_file(source_path, review_run, notes)
            if changed:
                dest = shown(source_path)
                log(root, "review-notes-mirrored", entry["name"], run=review_run, source=dest)
                return dest
        else:
            new = single_run.with_review_notes(old, notes)
            if new != old:
                source_path.write_text(new)
                dest = shown(source_path)
                log(root, "review-notes-mirrored", entry["name"], run=review_run, source=dest)
                return dest
    except (OSError, Problem) as exc:
        why = recordable(root, str(exc))[:300]
        log(root, "review-warning", entry["name"], run=review_run, why=f"could not mirror review notes to {source_raw}: {why}")
    return None


def review_launch_state(authority, run, record=None):
    if authority:
        with authority.ledger() as ledger:
            selected = ledger.selected("run/" + run)["command"]
            if selected:
                if record is not None and record.get("launchIntent") != selected:
                    return "superseded"
                return ledger.command(selected)["state"]


def launch_review(root, authority, run, *args):
    """One retry only for a transient failure known to precede a launch reservation."""
    try:
        return run_tool(root, "review", run, *args)
    except (TimeoutError, BlockingIOError, ConnectionError):
        if (run_state(root, run) != "none"
                or review_launch_state(authority, run) not in (None, "recorded", "preparing", "cancelled")):
            raise
        return run_tool(root, "review", run, *args)


def ended_run(root: Path, run: str, advice: str, data: dict | None = None) -> dict:
    """What `next` answers for a run that has ended, until the watcher says that it has finished. One that was stopped
    ended with status 0 too, so the answer says so."""
    if data and (why := queue_state.flag_refusal(data, single_run.Run(root, run).read().get("session"), run)):
        return {"stopped": run, "next": f"{why}. `brief_queue.py next --finished {run}` goes on with what it has committed"}
    if not run_end(root, run)["stopAsked"]:
        return {"stopped": run, "next": advice}
    return {"stopped": run, "stopAsked": True,
            "next": f"{run} was stopped, so its work may not be finished. `single_run.py start {run}` continues it. "
                    f"`brief_queue.py next --finished {run}` takes what it has committed as the finished phase"}


def _start_review_step(root: Path, data: dict, entry: dict, s: dict, finished: bool) -> dict | None:
    """Keep a failed launch at review-start. Once started, the review's findings remain advisory."""
    from factory.landing.writer_workspace import LINE as WRITER_LINE, configured

    domain_run = (entry.get("runs") or {}).get("domain")
    if not domain_run:
        raise Problem("review needs a recorded domain run")
    d_state = run_state(root, domain_run)
    if d_state == "running":
        return {"underWay": domain_run, "next": f"`single_run.py wait {domain_run}`: nothing to hand over yet"}
    if not finished:
        return ended_run(root, domain_run, f"if {domain_run} has finished, `brief_queue.py next --finished {domain_run}`; if it only waits on "
                                           f"its jobs, `single_run.py jobs {domain_run}` and then `single_run.py start {domain_run}`")

    run = _review_run_name(entry)
    authority = configured(root)

    def pending(reason, *, reconcile=False):
        note = {"status": "pending", "domain": domain_run, "reason": reason, "at": now()}
        queue_state.update_entry(entry, reviewNote=note)
        log(root, "review-pending", entry["name"], domainRun=domain_run, why=reason)
        next_step = (f"Reconcile the existing launch for {run} (`single_run.py stop {run}` if not running) before continuing"
                     if reconcile else
                     f"Retry with `brief_queue.py next --finished {domain_run}` or explicitly waive with "
                     f"`brief_queue.py waive-review {domain_run} --reason TEXT`")
        return {"reviewPending": domain_run, "reason": reason, "next": next_step}

    if authority:
        from factory.briefs import writer_runs

        try:
            writer_runs.reconcile_domain(authority, single_run.Run(root, domain_run), entry)
        except (ValueError, OSError) as exc:
            return pending(str(exc))

    state = review_launch_state(authority, run)
    if state in ("launching", "launch_unknown"):
        return pending("review launch is unconfirmed", reconcile=True)
    if run_state(root, run) != "none":  # started by an earlier `next` cut off before saving the queue
        prior = single_run.Run(root, run).read()
        ran = dict(prior.get("queue") or {})
        handed = ran.pop("launchHandover", None)
        domain = single_run.Run(root, domain_run).read()
        workspace = domain.get("workspace") or s.get("workspace")
        settings = ran.get("settings") or {}
        loop = prior.get("loop") or {}
        leg = (prior.get("legs") or [{}])[-1]
        # The controller writes its session before it tries to detach. With a
        # writer require its selected receipt. Otherwise require the spawn PID.
        acknowledged = (review_launch_state(authority, run, prior) in ("started", "completed") if authority else
                        not prior.get("launchIntent") and type(loop.get("pid")) is int and loop["pid"] > 0
                        and loop.get("started") == leg.get("started"))
        if (not acknowledged or not leg.get("started") or not workspace or prior.get("workspace") != workspace
                or prior.get("name") != run or (prior.get("review") or {}).get("domainRun") != domain_run
                or (authority and prior.get("memberGeneration") != (entry.get("generation") or 0))
                or ran.get("entry") != entry["name"] or ran.get("phase") != "review" or not ran.get("kind")
                or ran.get("definitionSha256") != (entry.get("durableBrief") or {}).get("definitionSha256")
                or not settings.get("reviewClient") or settings["reviewClient"] != prior.get("client")
                or not prior.get("session") or not prior.get("model")):
            return pending("existing review has no matching launch acknowledgement", reconcile=True)
        out = {k: prior[k] for k in ("session", "model")}
        result = _accept_review(root, data, entry, run, workspace, ran, out, handed, at=leg["started"])
        return dict(result, recovered=True)
    if state in ("started", "completed"):
        return pending("selected review has no local controller record", reconcile=True)

    def skip(reason: str, head=None) -> None:
        queue_state.update_entry(entry, reviewNote={"status": "skipped", "reason": reason, "at": now(),
                                                    **({"head": head} if head else {})})
        log(root, "review-skipped", entry["name"], domainRun=domain_run, why=reason)
        return None

    domain_data = single_run.Run(root, domain_run).read()
    if domain_data.get("landed"):
        return skip("domain run already landed")
    workspace = domain_data.get("workspace") or s.get("workspace")
    folder = (run_common.workspaces(root).get(workspace) if workspace else None) or (
        Path(domain_data["folder"]) if domain_data.get("folder") else None)
    if not workspace or folder is None or not folder.is_dir():
        return pending("domain run has no workspace to review before landing")
    try:
        parents = _review_parents(folder)
    except (Problem, OSError) as exc:
        return pending(recordable(root, str(exc) or type(exc).__name__)[:400])
    if authority and (tip := authority.ref(WRITER_LINE)):
        if authority.ancestor(parents[0], tip):
            return skip("no unlanded commits in workspace", parents)
    else:
        try:
            if landing.merged_in(root, workspace):
                return skip("no unlanded commits in workspace", parents)
        except (run_common.Problem, OSError):
            pass

    note = entry.get("reviewNote") or {}
    if note.get("status") == "waived":
        if (note.get("domain") != domain_run or note.get("generation") != (entry.get("generation") or 0)
                or note.get("head") != parents):
            return pending("review waiver no longer matches the domain work")
        return None

    if s.get("review", "none") == "none":
        return pending("review was disabled after domain-start; re-enable review or waive with `brief_queue.py waive-review`")

    # Respect a hold only once we are actually ready to start a fixer run.
    if planned_hold.stops(data, entry, "review"):
        return {"_held": True}

    try:
        base_s, origin = resolved(data, entry)
        rev_s = dict(s)
        # When review=auto (opposing family), align against the actual domain run's client/model in case it differed
        # from current defaults (e.g. a Gemini domain leg followed by a defaults change).
        if domain_data.get("client") or domain_data.get("model"):
            actual_c, actual_m, actual_e = single_run.resolve_review(
                "auto" if origin.get("reviewClient", "").startswith("opposing family") else rev_s["reviewClient"],
                "auto" if origin.get("review", "").startswith("opposing family") else rev_s["review"],
                "auto" if origin.get("reviewEffort", "").startswith("opposing family") else rev_s["reviewEffort"],
                domain_data.get("client") or rev_s["client"],
                domain_data.get("model") or rev_s["model"],
            )
            rev_s.update(reviewClient=actual_c, review=actual_m, reviewEffort=actual_e)
        ran = ran_with(entry, rev_s, base_s, origin, "review")
        session = review_session(data, rev_s)
        if session and rev_s["reviewSession"] == "previous" and not single_run.has_session(folder, rev_s["reviewClient"], session):
            session = None  # binding lives in another workspace or was removed: start fresh here
        handed = None
        first_compact = []
        if session:
            handed = review_handover(root, rev_s, folder, session)
            if handed["did"] == "new-session":
                session = None
            elif handed["did"] == "compact-first":
                first_compact = ["--compact-first"]
        own = []
        for key, flag in (("reviewFirst", "--prompt-file"), ("reviewContinue", "--continue-file")):
            if rev_s.get(key):
                prompt_dir = Path.home() / ".cache" / "in-the-loop" / "prompts"
                prompt_dir.mkdir(parents=True, exist_ok=True)
                (prompt_dir / f"{entry['name']}-{key}.txt").write_text(rev_s[key] + "\n")
                own += [flag, str(prompt_dir / f"{entry['name']}-{key}.txt")]
        launch = dict(ran, launchHandover=handed) if handed else ran
        common = ["--workspace", workspace, "--memory", rev_s["memory"], "--cycles", rev_s["reviewCycles"],
                  "--queue-record", json.dumps(launch, sort_keys=True)]
        out = launch_review(root, authority, run, "--brief", entry["copy"], "--domain-run", domain_run,
                       "--client", rev_s["reviewClient"], "--model", rev_s["review"], "--effort", rev_s["reviewEffort"],
                       *common, *own, *(["--session", session] if session else []), *first_compact)
        if out.get("state") in ("launch_unknown", "cancelled") or run_state(root, run) == "none":
            reserved = review_launch_state(authority, run) in ("launching", "launch_unknown", "started", "completed")
            return pending("review launch has no confirmed run", reconcile=reserved)
    except (Problem, OSError, ValueError, sqlite3.Error) as exc:
        why = recordable(root, str(exc) or type(exc).__name__)[:400]
        reserved = review_launch_state(authority, run) in ("launching", "launch_unknown", "started", "completed")
        return pending(f"review agent could not start ({why})", reconcile=reserved)

    return _accept_review(root, data, entry, run, workspace, ran, dict(out, session=out.get("session") or session), handed)


def _accept_review(root, data, entry, run, workspace, ran, out, handed, *, at=None):
    """The original reply and a recovered acknowledgement bind the same session and decision."""
    began = out["session"]
    rev_s = ran["settings"]
    record_review_session(data, rev_s, began)
    if handed:
        queue_state.update_entry(entry, reviewHandover=handed)
    session_record.note(data, began, client=rev_s["reviewClient"], kind=ran["kind"], entry=entry["name"], phase="review",
                        run=run, at=at or now(), workspace=workspace)
    queue_state.bind_run(entry, "review", run)
    if entry["state"] != "review":
        queue_state.transition(entry, "phase-start", "queue", "controller returned a run", phase="review")
    queue_state.run_settings(entry, "review", ran)
    queue_state.discard_field(entry, "reviewNote", None)
    with contextlib.suppress(durable_brief.Problem, OSError):
        brief_records.record_launch_on_file(root, entry, "review", run, ran, out, handed=handed)
    return {"started": run, "phase": "review", "workspace": workspace, "session": out.get("session"),
            "model": out.get("model"), "ranWith": ran,
            **({"handover": handed} if handed else {}),
            "next": f"watch it (`single_run.py wait {run}` as a background task); when it has finished, "
                    f"`brief_queue.py next --finished {run}`"}


def _final_note(root, entry, status, run, reason, head=None):
    cleaned = recordable(root, reason)[:650].strip() if reason else ""
    if status != "ok" and not cleaned:
        cleaned = f"final review {status}"
    note = {"status": status, "run": run, "reason": cleaned, "at": now()}
    if head:
        note["head"] = [head]
    queue_state.update_entry(entry, finalNote=note)
    if status != "ok":
        log(root, "final-" + status, entry["name"], why=note["reason"], run=run, head=note.get("head"))
    if status == "pending":
        return {"finalPending": run, "reason": note["reason"],
                "next": f"check the workspace and controller with single_run.py status {run}, "
                        f"then retry brief_queue.py next --finished {run}"}


def _launch_final(root, data, entry, run, domain, selection):
    """One turn of the actual implementing session, independent of subsequent changes to queue defaults."""
    session = domain.get("session")
    if not session or session == single_run.Run(root, selection["reviewRun"]).read().get("session"):
        raise Problem("the original domain session is missing or also acted as reviewer")
    _check_unflagged_session(data, session, "final review")
    if held := session_holder(root, data, session, entry):
        raise Problem(f"the domain session is already in use by {held[1]}")
    settings = {k: domain.get(k) for k in PHASE_KEYS["final"]}
    settings["cycles"] = "1"
    if not all(settings.values()):
        raise Problem("cannot recover the original domain settings")
    original = domain.get("queue") or entry.get("ranWith", {}).get("domain") or {}
    ran = {k: original[k] for k in ("kind", "briefId", "briefRevision", "definitionSha256", "artifacts") if k in original}
    ran.setdefault("kind", entry.get("kind") or "product")
    ran.update(entry=entry["name"], phase="final", watcherLanding=True, finalReview=selection, settings=settings,
               **{"from": {k: "one final pass" if k == "cycles" else "domain run" for k in settings}})
    if "briefId" in ran:
        ran["requestedEnvelope"] = {"memory": settings["memory"], "cycles": "1"}
    warning = (entry.get("reviewNote") or {}).get("reason", "")
    text = final_review.prompt(entry["copy"], selection, warning, (entry.get("reviewNote") or {}).get("escapes", "unknown"))
    compact = ["--compact-at", str(domain["compactAt"])] if domain.get("compactAt") else []
    out = run_tool(root, "start", run, "--workspace", domain["workspace"], "--brief", entry["copy"],
                   "--session", session, "--client", settings["client"], "--model", settings["model"],
                   "--effort", settings["effort"], "--memory", settings["memory"], "--cycles", "1",
                   *compact, "--prompt", text, "--continue", text, "--queue-record", json.dumps(ran, sort_keys=True))
    if out.get("state") in ("launch_unknown", "cancelled") or run_state(root, run) == "none":
        raise Problem("the final review has no confirmed launch")


def _bind_final(root, data, entry, run, domain, base, recovered):
    record = run.read()
    ran = record.get("queue") or {}
    selected = ran.get("finalReview") or {}
    if (ran.get("phase") != "final" or ran.get("entry") != entry["name"]
            or selected.get("domainRun") != entry["runs"]["domain"] or selected.get("base") != base
            or selected.get("reviewRun") != entry["runs"]["review"]
            or record.get("workspace") != domain.get("workspace") or record.get("session") != domain.get("session")
            or record.get("memberGeneration", entry.get("generation") or 0) != (entry.get("generation") or 0)):
        raise Problem("the existing final run belongs to another handover")
    session_record.note(data, record["session"], client=record["client"], kind=ran["kind"], entry=entry["name"],
                        phase="final", run=run.name, at=now(), workspace=record["workspace"])
    queue_state.bind_run(entry, "final", run.name)
    queue_state.transition(entry, "phase-start", "queue", "return reviewed changes to their author", phase="final")
    queue_state.run_settings(entry, "final", ran)
    queue_state.discard_field(entry, "finalNote", None)
    with contextlib.suppress(durable_brief.Problem, OSError):
        brief_records.record_launch_on_file(root, entry, "final", run.name, ran, record)
    return {"started": run.name, "phase": "final", "workspace": record["workspace"],
            "session": record["session"], "model": record["model"], "ranWith": ran,
            **({"recovered": True} if recovered else {}),
            "next": f"single_run.py wait {run.name}, then brief_queue.py next --finished {run.name}"}


def _start_final_step(root, data, entry, finished):
    """Consume the fixer's finish. A known failure to resume is advisory. An unknown launch is not."""
    from factory.briefs import writer_runs
    from factory.landing.writer_workspace import configured

    domain_run, reviewer = (entry["runs"][p] for p in ("domain", "review"))
    for name in (reviewer, domain_run):
        if run_state(root, name) == "running":
            return {"underWay": name, "next": f"single_run.py wait {name}"}
    if not finished:
        return ended_run(root, reviewer, f"brief_queue.py next --finished {reviewer}", data)
    domain = single_run.Run(root, domain_run).read()
    if domain.get("landed"):
        return None
    fix = single_run.Run(root, reviewer).read()
    run = single_run.Run(root, _review_run_name(entry, "final"))
    authority = configured(root)
    try:
        folder = run_common.workspaces(root).get(domain.get("workspace"))
        meta = fix.get("review") or {}
        base = meta.get("head")
        if (not folder or fix.get("workspace") != domain.get("workspace") or not base
                or meta.get("domainRun") != domain_run or run_state(root, reviewer) != "stopped"):
            raise Problem("cannot identify the stopped review and its original workspace")
        if authority and writer_runs.check_finished_review(authority, root, entry) != base:
            raise Problem("review start changed since its launch")
        prior = run.read()
        state = review_launch_state(authority, run.name, prior if prior.get("session") else None)
        if state in ("launching", "launch_unknown", "superseded"):
            raise Problem(f"reconcile the unconfirmed final launch {run.name} before landing")
        # Check for a lost launch acknowledgement BEFORE touching any partial edits.
        if prior.get("session"):
            if authority and state not in ("started", "completed"):
                raise Problem(f"the existing final run {run.name} has no launch receipt")
            return _bind_final(root, data, entry, run, domain, base, True)
        if state in ("started", "completed"):
            raise Problem(f"the selected final run {run.name} has no local record")
        if (entry.get("reviewNote") or {}).get("run") != reviewer:
            _inspect_reviewer(root, entry, folder)
        head, = _review_parents(folder)
        reason = final_review.reason_to_skip(folder, entry["copy"], base, head, reviewer)
        note = entry.get("reviewNote") or {}
        escapes = final_review.escape_summary(folder, entry["copy"], base, head, reviewer, note.get("status"),
                                              substantive=not reason)
        queue_state.update_entry(entry, reviewNote={**note, "escapes": escapes})
        # A review that a person ended early goes to its author, also if it only wrote notes: rounds of it are missing.
        if reason and not dead_letter.ended_review(entry, reviewer):
            if authority and not writer_runs.cancel_pending_final(authority, run, entry):
                raise Problem("a final launch must be reconciled before skipping")
            return _final_note(root, entry, "skipped", reviewer, reason, head)
        if planned_hold.stops(data, entry, "final"):
            return {"_held": True}

        selection = {"domainRun": domain_run, "reviewRun": reviewer, "base": base, "head": head}
        try:
            _launch_final(root, data, entry, run.name, domain, selection)
        except (Problem, OSError, ValueError, sqlite3.Error) as exc:
            if (run.read().get("session") or authority and not writer_runs.cancel_pending_final(authority, run, entry)
                    or _review_parents(folder) != [head]):
                raise Problem(f"reconcile {run.name} before landing ({exc})") from exc
            return _final_note(root, entry, "warning", reviewer, f"could not resume the domain session ({exc})", head)
        return _bind_final(root, data, entry, run, domain, base, False)
    except (Problem, OSError, ValueError, sqlite3.Error) as exc:
        return _final_note(root, entry, "pending", reviewer, str(exc) or type(exc).__name__)


def _finish_final(root, entry, name):
    """Pin the exact result, even on an advisory failure. Never include changes after exit."""
    from factory.briefs import writer_runs
    from factory.landing.writer_workspace import configured

    run = single_run.Run(root, name)
    record = run.read()
    loop = record.get("loop") or {}
    try:
        domain = single_run.Run(root, entry["runs"]["domain"]).read()
        folder = run_common.workspaces(root).get(domain.get("workspace"))
        selection = (record.get("queue") or {}).get("finalReview") or {}
        head = loop.get("finalHead")
        if (not folder or record.get("workspace") != domain.get("workspace")
                or record.get("session") != domain.get("session") or not head or not loop.get("ended")
                or selection.get("reviewRun") != entry["runs"]["review"] or not selection.get("head")
                or not landing.is_ancestor(folder, selection["head"], head)):
            raise Problem("the final review has no matching completion for this workspace")
        prior = entry.get("finalNote") or {}
        already = prior.get("status") in ("ok", "warning") and prior.get("run") == name and prior.get("head") == [head]
        end = run_end(root, name)
        warnings: list[str] = []
        if end["status"] != 0 or end["stopAsked"] or end["signIn"] or loop.get("needs"):
            warnings.append(f"{name} stopped early or failed (status {end['status']})")
        saved = None
        if dirty := loop.get("finalDirty"):
            if saved := final_review.preserve_partial(run, folder, "final", expected=dirty):
                warnings.append(saved)
            elif not (already and prior.get("status") == "warning"):
                warnings.append("partial final work saved")
        if _review_parents(folder) != [head]:
            raise Problem("workspace moved since final review")
        had_warning = bool(warnings) or (already and prior.get("status") == "warning")
        if authority := configured(root):
            verified = writer_runs.final_completion(authority, run, entry, allow_failure=had_warning)
            if verified != head:
                raise Problem("final review completion changed during handover")
        if already and not saved and (prior.get("status") == "warning" or not warnings):
            return None
        warning = "; ".join(warnings)
        return _final_note(root, entry, "warning" if warning else "ok", name, warning, head)
    except (Problem, OSError, ValueError, sqlite3.Error) as exc:
        return _final_note(root, entry, "pending", name, str(exc) or type(exc).__name__)


def land_phase(root: Path, data: dict, entry: dict, name: str, finished: bool) -> dict | None:
    """Account for a stopped phase and land its workspace together with the watcher’s decisions."""
    run = entry["runs"][name.split("-")[0]]
    review_run = (entry.get("runs") or {}).get("review") if name == "domain-land" else None
    final = entry["runs"].get("final") if review_run else None
    active = final or review_run or run
    known = {}  # one look at each run decides: a state that can't be read would pass for a run with nothing to land
    for controller in filter(None, (final, review_run, run)):
        looked = single_run.Run(root, controller)
        known[controller] = looked.read(strict=True)
        state = "running" if looked.running(known[controller]) else run_state(root, controller)
        if state == "running":
            return {"underWay": controller, "next": f"single_run.py wait {controller}"}
        if state == "none" and review_run:
            raise Problem(f"missing run record for {controller}. Reconcile it before landing")
    if name == "setup-land":
        if pending := single_run.setup_wait_gate(single_run.Run(root, run)):
            return {"waiting": run, "setupBatch": pending,
                    "next": pending.get("retry") or (
                        f"setup run {run} still waits on {pending['left']} unsettled job(s) in batch {pending['batch']}: "
                        f"wait for settlement (`single_run.py jobs {run}`) before continuing")}
        if owed := single_run.unfinished_setup(single_run.Run(root, run)):
            return owed
    if not finished:
        advice = f"if {active} has finished, brief_queue.py next --finished {active}. If waiting on jobs, check single_run.py jobs {active}."
        return {"stopped": final, "next": advice} if final else ended_run(root, active, advice)  # a final pass has one leg
    landed = known[run].get("landed")
    landed_commit = None
    if review_run and not landed:
        if final and (pending := _finish_final(root, entry, final)):
            return pending
        note = entry.get("finalNote") or {}
        folder = run_common.workspaces(root).get(known[run].get("workspace"))
        if (note.get("status") not in ("skipped", "warning", "ok") or not folder
                or note.get("head") != _review_parents(folder)):
            raise Problem("reviewed head changed or the final pass is still pending")
        # A restart between recording the decision and admitting the head resumes landing alone.
        if WORK is not None and data is WORK.data:
            WORK.save()
            WORK.refresh_entry(entry)
            if entry.get("finalNote") != note or entry["runs"].get("domain") != run:
                raise Problem("review selection changed during handover")
    if not landed and known[run].get("workspace"):
        # The watcher's verdicts on the run, and the queue's log, are committed first: a landing that needs a
        # merge refuses while the default workspace has uncommitted files.
        # Where the landing spends its time is kept with the attempt (landing_timing.py): the queue opens the
        # record here, so that its own commit before the landing and the landing's stages are one attempt's, and
        # a refused attempt keeps what it had measured.
        from factory.landing import landing_timing
        kind = name.split("-")[0]
        timing = None
        try:
            with landing_timing.attempt(single_run.Run(root, run).dir, run=run,
                                        phase={"entry": entry["name"], "stage": kind}) as timing:
                with timing.stage("commits", "watcher-decisions"):
                    mine = [path for controller in filter(None, (run, review_run, final))
                            for path in landing.pending_decision_paths(single_run.Run(root, controller))]
                    commit(root, [*mine, LOG], f"Record the watcher’s decisions and queue log for {run}",
                           f"Record the watcher’s progress on the single-agent run {run}"
                           + (f" and its pre-landing review run {review_run}" if review_run else "")
                           + (f" and final pass {final}" if final else "")
                           + " before landing its work.")
                from factory.landing.writer_workspace import queue_landing
                if name == "setup-land" and early_setup.adopted(entry):
                    with early_setup.landing(root, entry):
                        out = run_tool(root, "land", run)
                else:
                    with queue_landing(root, entry) if name == "domain-land" else contextlib.nullcontext():
                        out = run_tool(root, "land", run)
        finally:
            if timing is not None and getattr(timing, "record", None):
                queue_state.phase_log(entry, "landings").append(landing_timing.brief(timing.record))
        if out.get("unfinished"):
            return out
        landed_commit = out.get("commit") or out.get("landed")
        queue_state.remember_landing(entry, run, landed_commit)
        with contextlib.suppress(Exception):
            budget = machine_budget.HostBudget(root)
            for controller in filter(None, (run, review_run, final)):  # another leg can have been started during the landing
                early_dispatch.released(root, controller, budget, known[controller])
    for controller in filter(None, (review_run, final)):
        revision = landed or landed_commit
        queue_state.remember_landing(entry, controller, revision)
        if not single_run.Run(root, controller).read().get("landed"):
            single_run.Run(root, controller).update(landed=revision)
    if review_run:
        if mirrored := _mirror_review_notes(root, entry, review_run):
            note = dict(entry.get("reviewNote") or {"status": "ok", "run": review_run, "at": now()})
            note["mirrored"] = mirrored
            queue_state.update_entry(entry, reviewNote=note)
    if entry.get("durableBrief"):
        revision = landed or (entry.get("landed") or {}).get(run) or line(root)
        with contextlib.suppress(durable_brief.Problem, OSError):
            brief_records.record_landing_on_file(root, entry, name.split("-")[0], run, revision)
            if review_run:
                brief_records.record_landing_on_file(root, entry, "review", review_run, revision)
            if final:
                brief_records.record_landing_on_file(root, entry, "final", final, revision)
    # A run somebody landed by hand (`single_run.py land`) counts here too, when this step meets it.
    queue_state.set_queue_fields(data, landings={"n": dead_letter.landings(data) + 1, "commit": line(root), "at": now(), "run": run})
    return None


def launch_setup(root, entry, s, run, common):
    own = []  # the entry's own setup texts: the setup command fills in the brief and the record, as in its template
    for key, flag in (("setupFirst", "--prompt-file"), ("setupContinue", "--continue-file")):
        if s.get(key):
            folder = Path.home() / ".cache" / "in-the-loop" / "prompts"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{entry['name']}-{key}.txt").write_text(s[key] + "\n")
            own += [flag, str(folder / f"{entry['name']}-{key}.txt")]
    return run_tool(root, "setup", run, "--brief", entry["copy"], "--client", s.get("setupClient", single_run.SETUP_CLIENT), "--model", s["setup"], "--effort", s["setupEffort"], *common, *own)


def _accept_start(root, data, entry, s, run, ran, out, moved, *, began=None, handed=None, at=None):
    """Apply a new acknowledgement or recover one after a lost queue write."""
    kind, at = ran["phase"], at or now()
    if kind == "domain":
        record_session(data, s["client"], began, ran["kind"])
        if handed:
            queue_state.update_entry(entry, handover=handed)
    # Which session works which brief, kept with the queue for both directions (session_record.py; `report`).
    client = s.get("setupClient", single_run.SETUP_CLIENT) if kind == "setup" else s["client"]
    session_record.note(data, began or out.get("session"), client=client, kind=ran["kind"], entry=entry["name"], phase=kind,
                        run=run, at=at, workspace=s.get("workspace"))
    if kind == "domain":
        session_record.primary(data, began, client, ran["kind"])
    queue_state.bind_run(entry, kind, run)
    if entry.get("state") != kind:
        queue_state.transition(entry, "phase-start", "queue", "controller returned a run", phase=kind)
    queue_state.run_settings(entry, kind, ran)
    if entry.get("durableBrief"):
        with contextlib.suppress(durable_brief.Problem, OSError):
            brief_records.record_launch_on_file(root, entry, kind, run, ran, out, handed=handed)
    return {"started": run, "workspace": moved, "session": out.get("session"), "model": out.get("model"), "ranWith": ran,
            **({"handover": handed} if handed else {}),
            "next": f"watch it (`single_run.py wait {run}` as a background task); when it has finished, "
                    f"`brief_queue.py next --finished {run}`"}


def _recover_start(root, data, entry, s, run, kind):
    from factory.landing.writer_workspace import configured

    record = single_run.Run(root, run).read()
    expected = ran_with(entry, s, *resolved(data, entry), kind)
    command = None
    authority = configured(root)
    if authority:
        with authority.ledger() as ledger:
            selected = ledger.selected("run/" + run)["command"]
            if selected:
                command = ledger.command(selected)
    if (record.get("name") != run or (authority and not command)
            or not queue_dispatch.acknowledged_start(record, expected, s["workspace"],
                                                     generation=entry.get("generation") or 0, command=command)):
        # A controller might own the workspace all the same. The receipt is checked again by the next `next`.
        return {"failedAt": kind + "-start", "problem": f"{run} has no matching launch acknowledgement",
                "next": "Reconcile the controller record before advancing. No new launch was requested."}
    out = {k: record[k] for k in ("session", "model")}
    result = _accept_start(root, data, entry, s, run, record["queue"], out, s["workspace"],
                           began=out["session"], handed=record["queue"].get("launchHandover"),
                           at=record["legs"][0]["started"])
    return dict(result, recovered=True)


def step(root: Path, data: dict, entry: dict, s: dict, name: str, finished: bool) -> dict | None:
    """Do one step. None means it is done; a dict means stop here (a run started, or one is under way or stopped)."""
    if (name in START_STEPS or name == "domain-land") and (entry.get("intake") or {}).get("pending"):
        return {"waitingFor": "intake", "next": f"brief_queue.py intake resume {entry['name']}"}
    if name == "setup-start" and entry.get("preparation"):
        result = early_dispatch.take(sys.modules[__name__], root, data, entry)
        if result is not False:
            return None if result is True else result
    if name in ("setup-start", "domain-start"):
        kind = name.split("-")[0]
        run = entry["runs"].get(kind) or (domain_run_name(entry) if kind == "domain" else f"{entry['name']}-{kind}")
        state = run_state(root, run)
        if state != "none":  # a previous launch may have outlived the watcher
            # take() has already handled an adopted setup. Its record cannot acknowledge an ordinary launch.
            if kind not in entry["runs"] or (kind == "domain" and entry["state"] == "domain"):
                return _recover_start(root, data, entry, s, run, kind)
            queue_state.bind_run(entry, kind, run)
            return None
        if kind == "domain":
            from factory.briefs import project_register
            if refused := project_register.before_domain(root, entry, s):
                return refused
        moved = onto_line(root, s["workspace"])
        # What this run is started with, and where each setting came from: kept with the entry, in the queue's log
        # and in the run's own record, so that a run names its kind and its settings long after the kinds have changed.
        ran = ran_with(entry, s, *resolved(data, entry), kind)
        common = ["--workspace", s["workspace"], "--memory", s["memory"], "--cycles", s["cycles"],
                  "--queue-record", json.dumps(ran, sort_keys=True)]
        handed = began = None  # `began` is the session the run works in
        if kind == "setup":
            out = launch_setup(root, entry, s, run, common)
        else:
            first, cont = prompt_files(root, entry, s)
            # `previous` is the last session of the same kind and client for an entry queued under the kinds'
            # settings; one queued before continues the client's last session, as it always did.
            session = (previous_session(data, s["client"], s["kind"] if entry.get(SETTINGS_BY) else None, workspace=s["workspace"])
                       if s["session"] == "previous" else None if s["session"] == "new" else s["session"])
            _check_unflagged_session(data, session, entry["name"])
            first_compact = []
            if session:  # a session is continued: is it near its compaction point? (handover, handoverCompactAt)
                handed = handover(root, s, session)
                if handed["did"] == "new-session":
                    session = None
                elif handed["did"] == "compact-first":
                    first_compact = ["--compact-first"]
            if handed:
                ran["launchHandover"] = handed
                common[-1] = json.dumps(ran, sort_keys=True)
            # The writer reads the approved input from the durable queue.
            # Publish setup annotations even when this brief skips review.
            if (WORK is not None and WORK.data is data and
                    (ran.get("watcherLanding") or (entry.get("approvedBrief") or {}).get("annotations"))):
                WORK.reserve_domain(entry, run)
            out = run_tool(root, "start", run, "--prompt-file", first, "--continue-file", cont, "--brief", entry["copy"],
                           "--client", s["client"], "--model", s["model"], "--effort", s["effort"], *common,
                           *(["--session", session] if session else []), *first_compact)
            began = out.get("session") or session
        return _accept_start(root, data, entry, s, run, ran, out, moved, began=began, handed=handed)
    if name == "review-start":
        return _start_review_step(root, data, entry, s, finished)
    if name == "final-start":
        return _start_final_step(root, data, entry, finished)
    if name in ("setup-land", "domain-land"):
        if name == "setup-land" and early_setup.adopted(entry):
            return land_phase(root, data, entry, name, True)
        return land_phase(root, data, entry, name, finished)
    if name == "notes":
        run = entry["runs"]["setup"]
        if (owed := single_run.unfinished_setup(single_run.Run(root, run))):
            if "setup-land" in entry["done"]:
                queue_state.transition(entry, "retry-land", "queue", "setup record is unfinished", step="setup-land")
            queue_state.discard_field(entry, "problem", None)
            return owed
        source = str(Path(entry["source"]).expanduser())
        out = run_tool(root, "notes", run, "--to", source)
        if annotation:=out.get("annotation"):
            from factory.landing.writer_workspace import configured
            from factory.briefs import writer_runs
            authority=configured(root)
            approved=writer_runs.brief_at(authority,root,entry,entry.get("generation") or 0)
            annotations=list(approved.get("annotations",[]))
            if annotation not in annotations:
                annotations.append(annotation)
            queue_state.update_entry(entry,approvedBrief={**approved,"annotations":annotations})
            if entry.get("durableBrief") and (root / entry["copy"]).is_file():
                with contextlib.suppress(durable_brief.Problem, OSError):
                    dcur = durable_brief.parse((root / entry["copy"]).read_text(), strict=True, root=root)
                    dupd, dch = durable_brief.deliver_event(dcur, {
                        "eventId": f"setup-ann-{annotation['digest'][:16]}",
                        "kind": "annotation",
                        "at": now(),
                        "actor": run,
                        "changelogKind": "setup-handoff",
                        "affected": ["annotations.setupRecord"],
                        "reason": f"Attached setup record annotation from {annotation.get('record')}",
                        "eventRef": annotation["digest"],
                        "payload": {"kind": "setup-annotation", **annotation},
                    })
                    if dch:
                        durable_brief.write_atomic(root / entry["copy"], dupd["raw"])
        elif entry.get("durableBrief") and (root / entry["copy"]).is_file():
            with contextlib.suppress(durable_brief.Problem, OSError):
                refreshed = durable_brief.parse((root / entry["copy"]).read_text(), strict=True, root=root)
                if refreshed["kind"] == "durable":
                    queue_state.update_entry(entry, durableBrief=durable_brief.queue_metadata(refreshed, copy_path=entry["copy"]))
        log(root, "notes", entry["name"], changed=out.get("changed", []))
        with following_landing(root, run) as timed, timed("commits", "setup-record"):
            commit(root, [entry["copy"], LOG], f"Put the setup record of {entry['name']} into its brief",
                   f"The setup run {run} left a 'Setup record' section in its record (jobs/setup.py writes it, in five fixed "
                   f"sections), and brief_queue.py put it into {entry['copy']} and {entry['source']}, for the domain agent.")
        if early_setup.adopted(entry):
            early_setup.change(entry, "consumed", consumedAt=now())
        return None
    if name == "checkpoint":
        # Later work for the landing the brief's domain run made: timed as a second line of that landing attempt.
        with following_landing(root, (entry.get("runs") or {}).get("domain")) as timed:
            with timed("publication", "develop-checkpoint"):
                queue_state.update_entry(entry, checkpoint=checkpoint(root)["checkpoint"])
        return None
    if name == "cleanup":
        queue_state.update_entry(entry, cleanup=cleanup(root))
        return None
    raise Problem(f"no step {name}")


@contextlib.contextmanager
def following_landing(root: Path, run: str | None):
    """A later step's work for the landing RUN made last, timed with that landing's attempt. Yields what times one
    stage of it: `with timed(KIND, NAME): ...`. Nothing is timed for an entry with no run."""
    if not run or not single_run.Run(root, run).dir.is_dir():
        yield lambda kind, name: contextlib.nullcontext()
        return
    from factory.landing import landing_timing
    with landing_timing.attempt(single_run.Run(root, run).dir, run=run, following=True) as timing:
        yield timing.stage


def review_session(data: dict, s: dict) -> str | None:
    sid = queue_state.review_session(data, s)
    if sid and queue_state.flag_of(data, sid):
        if s.get("reviewSession") == "previous":
            return None
        _check_unflagged_session(data, sid, "reviewSession")
    return sid


def record_review_session(data: dict, s: dict, session: str | None) -> None:
    queue_state.remember_review(data, s, session)


def steps_of(s: dict, *, review_required: bool = False) -> tuple[str, ...]:
    """A brief has its setup phase, if any, its domain run, and its pre-landing review phase when configured."""
    domain = (("domain-start", "review-start", "final-start", "domain-land", "checkpoint", "cleanup")
              if (review_required or s.get("review", "none") != "none") else STEPS_DOMAIN)
    return (STEPS_SETUP if s["setup"] != "none" else ()) + domain


START_STEPS = ("setup-start", "domain-start", "review-start", "final-start")


# -- the queue's own code, and a `next` that lands it
#
# `next` runs the code it loaded. A step of it lands a run, and the run may have changed this very code: the `next`
# that landed in-the-loop-run-lessons-fast-follow at 17:03Z on 2026-12-03 brought the rule that settles an entry
# whose review is landed and reported, and did not settle the fifteen entries it had just made settleable; the next
# `next` did, at 20:11Z. So after a landing, `next` asks whether the queue's code in its checkout is still what it
# loaded, and when it is not, the same process becomes that code (os.execv) and does the rest: what it had done so
# far goes along in a file and is in the one report, and the handover is a line of the queue's log.
#
# It is the runner's handover (jobs/pipeline.py, handed_over) and the uploader's: one digest of the code's files,
# read when the call began and again after a landing (pipeline.code_digest, over the queue's files); the code must
# be the checkout's last commit's, must start, and must still be what was seen. A handover that cannot be made never
# ends a `next`: it says why, in the report and the log, and goes on as it is. It cannot go round: a call hands over
# only after a landing it made, never twice to the same code, and at most HANDOVER_LIMIT times.
CODE_ROOT = REPO  # the checkout this code is in: a landing into it changes the code a later step should run
# What `next` runs, its imports included: the run tools, and the pipeline's modules they load by path.
OWN_CODE = (("factory/briefs", "queue.schema.json"), ("factory/briefs", "*.py"), ("factory/clients", "*.py"), ("factory/landing", "*.py"), ("factory/rules", "*.py"),
            ("factory/older", "*.py"), ("factory/older/sync_commands", "*.py"), ("factory/services", "*.py"), ("llm-dlc/tools", "*.py"), ("llm-dlc/tools", "*.sh"),
            ("jobs", "*.py"), ("verification", "layout.py"), ("verification", "capture.py"), *own_code.SHARED)
HANDOVER_ENV = "ITL_QUEUE_NEXT_CARRY"  # where the call that handed over left what it had done, for the one it became
HANDOVER_LIMIT = 8
AS_COMMAND = False  # this file is the command at work (`command`): only a command can become another
NEXT_ARGV = ["next"]  # what the landed code is started with: the rest of this call, with no run left to speak for
OWN = None  # the call of `next` under way, for a step that asks whether it landed the queue's code (code_landed)
TURN = None  # the handover's lock as this `next` holds it: `doing` tells whoever waits what it is at
WORK = None  # the queue as this `next` works on it (Working)


def own_code_files(root: Path | None = None) -> list[Path]:
    return own_code.files(root or CODE_ROOT, OWN_CODE)


def own_code_digest(root: Path | None = None) -> str | None:
    """One digest of the queue's code in a checkout (names and bytes), as the runner digests its own; None where it
    cannot be read."""
    import pipeline
    root = Path(root or CODE_ROOT)
    return pipeline.code_digest(root, own_code_files(root))


def own_code_committed(root: Path | None = None) -> bool | None:
    """Whether the queue's code in the checkout is its last commit's (an edit under way there is not a landing). None
    where git cannot say."""
    return own_code.committed(root or CODE_ROOT, OWN_CODE)


def own_code_starts(entry: Path, root: Path) -> str | None:
    """The digest the code on disk gives of itself when it is started (`code --json`), or None when it does not start."""
    try:
        asked = subprocess.run([sys.executable, str(entry), "code", "--json"], capture_output=True, text=True, timeout=120,
                               cwd=root, stdin=subprocess.DEVNULL)
        return json.loads(asked.stdout)["digest"] if asked.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


class OwnCode:
    """What one call of `next` knows of the queue's own code: the digest it loaded, the code this call has become
    already (the calls before it in the same handover), and what it could not hand over to."""

    def __init__(self, carried: dict | None):
        self.finish = (carried or {}).get("finish")
        self.loaded = own_code_digest() if AS_COMMAND else None
        self.chain = [d for d in (carried or {}).get("to") or [] if isinstance(d, str)]
        self.declined: set[str] = set()

    def landed(self) -> str | None:
        """The digest of the code on disk, when it is no longer what this call loaded and has not been declined."""
        if not self.loaded:
            return None
        now = own_code_digest()
        return now if now and now != self.loaded and now not in self.declined else None


def merged_report(before: dict | None, after: dict) -> dict:
    """One report of a call that handed over: what was done before it, then what the landed code did."""
    out = dict(after)
    for key, value in (before or {}).items():
        if isinstance(value, list) and isinstance(out.get(key, []), list):
            out[key] = value + out.get(key, [])
    return out


def carried_handover(root: Path) -> dict | None:
    """What the call this process was until a moment ago left for it, taken once: None for a `next` of its own."""
    path = os.environ.pop(HANDOVER_ENV, None)
    if not path:
        return None
    try:
        carry = json.loads(Path(path).read_text())
        Path(path).unlink()
    except (OSError, ValueError):
        return None
    return carry if isinstance(carry, dict) and carry.get("root") == str(root) and isinstance(carry.get("report"), dict) else None


def hand_over(root: Path, own: OwnCode, landed: str, so_far: dict) -> str:
    """Become the queue's code as landed: the same process, started as `next` again, with SO_FAR for its report.
    It does not return when it hands over. It returns why not otherwise, the reason is logged, and the call goes on
    as it is."""
    def declined(why: str) -> str:
        own.declined.add(landed)
        log(root, "handover-refused", None, code={"from": own.loaded, "to": landed}, why=why)
        return f"not handing over to the queue's code on disk ({landed[:12]}): {why}; this call goes on as it is"

    if landed in own.chain:
        return declined("this call became that very code already")
    if len(own.chain) >= HANDOVER_LIMIT:
        return declined(f"this call has handed over {len(own.chain)} times already")
    committed = own_code_committed()
    if committed is None:
        return declined("git does not say whether it is the checkout's last commit")
    if not committed:
        return declined("it is not the checkout's last commit (files of the queue's code are changed or new in the working copy)")
    entry = Path(sys.argv[0]).resolve()
    if own_code_starts(entry, root) != landed or own_code_digest() != landed:
        return declined("it does not start, or changed again while it was looked at")
    carry = root / "llm-dlc" / "loop-summaries" / f"queue-next-handover-{os.getpid()}.json"
    try:
        carry.parent.mkdir(parents=True, exist_ok=True)
        carry.write_text(json.dumps({"root": str(root), "from": own.loaded, "to": [*own.chain, landed], "report": so_far,
                                     **({"finish": own.finish} if getattr(own, "finish", None) else {})}))
    except OSError as e:
        return declined(f"what this call did could not be left for it ({type(e).__name__}: {e})")
    log(root, "handover", None, code={"from": own.loaded, "to": landed}, after=(so_far.get("steps") or [None])[-1])
    os.environ[HANDOVER_ENV] = str(carry)
    sys.stdout.flush()
    sys.stderr.flush()
    try:
        os.execv(sys.executable, [sys.executable, str(entry), *NEXT_ARGV])
    except OSError as e:
        os.environ.pop(HANDOVER_ENV, None)
        carry.unlink(missing_ok=True)
        return declined(f"{type(e).__name__}: {e}")
    return declined("the handover returned")  # only a stand-in's execv comes back


@contextlib.contextmanager
def worked(root: Path):
    """The queue for one pass of a `next`: read, worked on outside the queue's lock, and saved when the pass ends as it
    should. A pass that raises saves nothing more. What was saved between its steps stands."""
    global WORK
    WORK = Working(root)
    try:
        with queue_state.collecting():
            yield WORK.data
            WORK.save()
    finally:
        WORK = None


def save_admission(data: dict, admission: dict) -> bool:
    """Commit a phase's claim and its reservation together, before asking the controller to start."""
    if WORK is None or data is not WORK.data:
        raise Problem("a phase admission requires the watcher handover")
    WORK.save(admission=admission)
    return data == admission


def doing(what: str) -> None:
    """Say what this `next` is at, for a command that waits on it."""
    if TURN is not None:
        TURN.doing(f"next: {what}")


def line(root: Path) -> str | None:
    """The same committed parent used by the queue's record readers."""
    return Landed(root).commit


def set_aside(root: Path, data: dict, entry: dict, blocker: dict, hold: dict) -> dict:
    """Take a brief out of turn and record why. The caller commits the log."""
    give_back(root, entry)  # first, since it refuses while a state can't be read
    mark = dead_letter.put(data, entry, recordable(root, blocker), commit=line(root), at=now(), hold=hold)
    log(root, "dead-letter", entry["name"], blocker=blocker, line=mark["commit"], position=mark["position"], held=hold)
    return mark


@contextlib.contextmanager
def next_context(root, wait):
    global OWN, TURN
    try:
        with handover_lock(root, wait) as TURN:
            carried = carried_handover(root)
            OWN = OwnCode(carried)
            try:
                yield carried
            finally:
                OWN = None
    finally:
        TURN = None


def cmd_next(root: Path, finished: bool, *, wait: float | None = None, hold_before_domain: bool = False) -> dict:
    from factory.landing.writer_workspace import configured

    def dispatch(root, finished, carried):
        # Selection, resolution of a bare --finished and execution share the
        # handover lock, including a restart into code the phase just landed.
        carry = (carried or {}).get("finish")
        if isinstance(finished, str) and not carry:
            if result := early_dispatch.accept(sys.modules[__name__], root, finished):
                return result
        if not (finished or carry) or not (authority := configured(root)):
            return next_steps(root, finished, carried, hold_before_domain=hold_before_domain)
        from factory.briefs import writer_runs

        def advance(selection):
            OWN.finish = selection
            # A handover already consumed the original finish. Its remaining
            # steps must not apply that verdict to the next phase.
            return next_steps(root, selection["run"] if finished and not carry else False, carried, hold_before_domain=hold_before_domain)

        return writer_runs.finish(authority, root, finished, advance, carry=carry)

    result = queue_dispatch.advance(root, finished, begin=next_context, steps=dispatch, merge_report=merged_report, wait=wait)
    if not any(key in result for key in ("busy", "refused", "failedAt", "logNotCommitted")):
        if events := early_dispatch.poll(sys.modules[__name__], root):
            result["preparations"] = events
    return result


# -- a wait on the queue itself

WATCH_LOOK = 30.0


def ended_unlanded(root: Path, data: dict, entry: dict) -> dict | None:
    """The phase of ENTRY whose run has ended and that is not landed: the run, when it ended and for how many minutes
    it has waited. None for any other entry."""
    due = queue_state.next_step(entry, _entry_steps(root, entry, effective(data, entry)))
    run = due_run(entry, due)
    if not run or run_state(root, run) != "stopped":
        return None
    end = run_end(root, run)
    since = machine_budget.stamp_epoch(end["ended"])
    return {"entry": entry["name"], "stage": due, "run": run, "at": end["ended"],
            **({"stopAsked": True} if end["stopAsked"] else {}),
            "minutes": int((time.time() - since) // 60) if since is not None else None}


def watch_look(root: Path) -> dict | None:
    """One look of `watch`: tend the verification job queue (collecting finished jobs, admitting readiness
    resolutions, and starting the runner when queued pin/resolution/proof jobs wait) and the preparations of later
    briefs, then say what happened and what stands that someone has to hear of, each standing thing once: a phase
    that has ended and is not landed, which the watcher hands over, and the collector's calls for action. None when
    there is nothing to say."""
    from factory.briefs import queue_keeping
    tended = queue_keeping.tend_watch(root)
    data = read(root)
    observations = {"collector": rows} if (rows := machine_budget.collector_observations(root)) else {}
    actions = {json.dumps([row["job"], row["reason"], row.get("hook"), row.get("occurrence")]): row
               for rows in observations.values() for row in rows if row["level"] == "action"}
    unlanded = [row for e in queue_order.live(data) if not queue_order.waits(data, e) and (row := ended_unlanded(root, data, e))]
    standing = {"unlanded": [{k: v for k, v in row.items() if k != "minutes"} for row in unlanded], "jobActions": actions}
    said = json.dumps(standing, sort_keys=True)
    flags = {}
    if said != data.get("watchSaid"):
        with locked(root) as mine:
            fresh = said != mine.get("watchSaid")
            if fresh:
                try:
                    before = json.loads(mine.get("watchSaid") or "{}")
                except ValueError:
                    before = {}
                from factory.landing.writer_workspace import configured
                if authority := configured(root):
                    from factory.briefs import writer_attention
                    writer_attention.observe(authority, before, actions, observations)
                queue_state.set_queue_fields(mine, watchSaid=said)
        if fresh:
            if new := [row for row, said_ in zip(unlanded, standing["unlanded"]) if said_ not in (before.get("unlanded") or [])]:
                flags["unlanded"] = new
            if added := [row for key, row in actions.items() if key not in (before.get("jobActions") or {})]:
                flags["jobActions"] = added
    prepared = early_dispatch.poll(sys.modules[__name__], root) if early_setup.relevant(data) else None
    if intake := brief_inbox.notice(root, data):
        flags["intake"] = intake
    if not prepared and not flags and not tended:
        return None
    return {"kind": "queue", **({"preparations": prepared} if prepared else {}), **({"flags": flags} if flags else {}),
            **({"queueTended": tended} if tended else {}),
            **({"jobObservations": observations} if observations else {}),
            "note": "a phase under `flags.unlanded` has ended and is not landed: one that waits on its own jobs is continued when they "
                    "are back (`single_run.py start RUN`), one that has finished is handed over (`brief_queue.py next --finished RUN`). "
                    "One with `stopAsked` was stopped, so its work may not be finished"}


def cmd_watch(root: Path, timeout: float, interval: float = WATCH_LOOK) -> tuple[int, dict]:
    """`watch`: block until the queue has something to say, looking every INTERVAL seconds (watch_look), for TIMEOUT
    seconds at most. For the watcher of a queue no run of which is at work to wait on: `single_run.py wait` of an
    ended run returns at once. Run as a background task."""
    until = time.monotonic() + timeout
    interval = max(1.0, interval)   # a look reads the job queue: never one after the other without a pause
    while True:
        seen = watch_look(root)
        if seen is not None:
            return 0, seen
        if time.monotonic() >= until:
            return 3, {"kind": "nothing", "note": "nothing yet: watch again"}
        time.sleep(max(0.0, min(interval, until - time.monotonic())))


def named_turn(turns: list[dict], run: str | None) -> dict:
    """The brief that `--finished` speaks for: the one RUN belongs to, or the only one at work."""
    if run:
        matching = [e for e in turns if run == e["name"] or run in (e.get("runs") or {}).values()]
        if len(matching) > 1:
            raise Problem(f"{run} matches several briefs at work. Check `brief_queue.py report` before handing over")
        if matching:
            entry, = matching
            runs = entry.get("runs") or {}
            active = runs.get(entry.get("state"))
            if active and active != run and run in runs.values():
                raise Problem(f"{run} is an earlier phase. Check `single_run.py status {active}` before handing over")
            return entry
        raise Problem(f"{run} is no run of a brief at work ({', '.join(e['name'] for e in turns)}): "
                      f"`brief_queue.py report` lists each brief's runs")
    began = [e for e in turns if queue_order.begun(e)] or turns[:1]
    if len(began) > 1:
        raise Problem(f"{len(began)} briefs are at work ({', '.join(e['name'] for e in began)}): name the run that has "
                      f"finished, `brief_queue.py next --finished RUN`")
    return began[0]


def remember(root: Path, name: str, looked: dict | None, answer: dict) -> None:
    """Keep what `next` looked at for one step of a brief, and what came of it. A dark run asks this again later."""
    if looked is not None:
        key = decided.folder(root), "queue/next", name
        with decided.recording(*key):
            decided.save(*key, looked, answer, code=OWN and OWN.loaded)


def tell_scratch(root: Path, report: dict, run: str | None) -> None:
    """Add to the answer what the ended RUN has only in its scratch. The run is handed over all the same."""
    if run and (said := scratch_copy.handover(single_run.Run(root, run))):
        report.setdefault("scratch", []).append(said)


def next_steps(root: Path, finished: bool | str, carried: dict | None = None, hold_before_domain: bool = False) -> dict:
    """Every step that is due, for each brief that has the turn in its workspace (queue_order.py): first for the one
    --finished speaks for. The report says where it came to a stop, and under `others` where the other briefs are."""
    # HOLD_BEFORE_DOMAIN holds the queue when a domain run is due, in the same edit of the queue: a brief's setup lands at
    # its turn and its domain run does not start.
    # Nothing is recorded on a line with an unresolved conflict: not a step, not the log.
    if refusal := conflict_refusal(root, "next"):
        return refusal
    report = {"done": [], "steps": []}
    # Take back the stops from before exec. Skip those briefs on this pass, include their starts in
    # commit_log, and leave the other lists for merged_report to prepend just once.
    outcomes: list[dict] = (carried or {}).get("report", {}).pop("others", [])
    spoken = None  # the brief --finished spoke for
    pending = None  # the queue's code as a landing of this call left it, to hand over to once the queue is saved
    named, finished = (finished if isinstance(finished, str) else None), bool(finished)
    while True:
        if pending:
            # Does not return when it hands over: the landed code then does everything below, from the queue as saved.
            so_far = merged_report((carried or {}).get("report"), {**report, **({"others": outcomes} if outcomes else {})})
            report.setdefault("handoverRefused", []).append(hand_over(root, OWN, pending, so_far))
            pending = None
        with worked(root) as data:
            turns = queue_order.turns(data)
            if not turns:
                count = sum(not e[dead_letter.LIST].get("archive") for e in data.get(dead_letter.LIST, []))
                report["next"] = ("the queue is empty: nothing to start" if not count else
                                  f"nothing to start: the queue's {count} other entr"
                                  f"{'y is' if count == 1 else 'ies are'} set aside (`brief_queue.py list`)")
                break
            seen = {row["brief"] for row in outcomes}
            entry = named_turn(turns, named) if finished else next((e for e in turns if e["name"] not in seen), None)
            if entry is None:
                break
            name, out = entry["name"], {}
            spoken = name if finished else spoken
            if interrupted := taken_up(root, entry):
                why = planned_hold.stops(data, entry, "domain")
                outcomes.append({"brief": name, "stopped": interrupted,
                                 "next": f"{why}. The interrupted run {interrupted} is continued after `brief_queue.py resume`" if why else
                                         f"continue the interrupted run with `single_run.py start {interrupted}`"})
                finished = False
                continue
            s = effective(data, entry)
            if finished:  # before anything of the run is landed or cleared
                tell_scratch(root, report, due_run(entry, queue_state.next_step(entry, _entry_steps(root, entry, s))))
            # Older code completed review-start on launch failure. A resumed waiver also
            # has to match the workspace again if landing was interrupted.
            if (finished and entry.get("state") == "domain" and "review-start" in entry["done"]
                    and "domain-land" not in entry["done"] and not entry["runs"].get("review")
                    and (entry.get("reviewNote") or {}).get("status") in ("warning", "waived", "skipped")):
                queue_state.transition(entry, "retry-review", "queue", "recheck unstarted review before landing")
            stop, held = None, None
            for step_ in [n for n in _entry_steps(root, entry, s) if n not in entry["done"]]:
                if step_ == "final-start" and (not entry["runs"].get("review") or "domain-land" in entry["done"]):
                    # A skipped/waived review and an already landed brief owe no return to the author.
                    continue
                if step_ == "domain-start" and hold_before_domain and not data.get("hold"):
                    queue_state.transition(data, "hold", "queue", "hold before a domain run", record={
                        "since": now(), "by": who(), "reason": f"the domain run of {name} was not to start (next --hold-before-domain)"})
                looked = None
                with decided.recording(decided.folder(root), "queue/next", name):
                    looked = copy.deepcopy({"step": step_, "finished": finished, "queue": queue_order.standing(data), "entry": entry, "settings": s})
                if step_ in ("setup-start", "domain-start") and planned_hold.stops(data, entry, step_.removesuffix("-start")):
                    # Held: what had finished is landed, checkpointed and cleared above; nothing new starts.
                    stop, held = "held", step_
                    remember(root, name, looked, {"stop": "held"})
                    break
                try:
                    stop = step(root, data, entry, s, step_, finished)
                    remember(root, name, looked, {"stop": stop})
                except Problem as exc:
                    remember(root, name, looked, {"problem": str(exc)})
                    queue_state.update_entry(entry, problem=f"{step_}: {exc}")
                    again = "next" + (f" --finished {named}" if finished and named else "")
                    out = {"failedAt": step_, "problem": str(exc),
                           "next": f"fix what it names, then run `brief_queue.py {again}` again: it carries on from this step"}
                    stop = "failed"
                    break
                if step_ == "final-start" and stop is None:
                    # Nothing to return to the author, or the original session was unavailable.
                    continue
                if isinstance(stop, dict) and stop.get("_held"):
                    stop, held = "held", step_
                    break
                if stop is not None and step_ in START_STEPS and "started" in stop:
                    phase = step_.split("-")[0]
                    if entry["runs"].get(phase) not in (None, stop["started"]):
                        raise Problem(f"the controller started {stop['started']} but the entry names another {phase} run")
                    queue_state.bind_run(entry, phase, stop["started"])
                    queue_state.transition(entry, "step-finished", "queue", "completed queue step", step=step_)  # the start is the step; the run is what comes after it
                    queue_state.discard_field(entry, "problem", None)
                    # The controller reply belongs to the same recovery intent as the phase and session.
                    WORK.records.append(dict(time=now(), action="start", name=name, by=who(), run=stop["started"],
                                             session=stop.get("session"), **{k: stop[k] for k in ("handover", "ranWith") if k in stop}))
                if stop is not None:
                    break
                queue_state.transition(entry, "step-finished", "queue", "completed queue step", step=step_)
                queue_state.discard_field(entry, "problem", None)
                report["steps"].append(f"{name}: {step_}")
                finished = finished and step_ != "setup-land"  # --finished speaks for the run that had stopped
                if step_.endswith("-land") and OWN and (pending := OWN.landed()):
                    stop = "handover"  # the landing brought the queue's own code: the steps after it are that code's
                    break
            if stop is None:
                queue_state.transition(entry, "complete", "queue", "workflow complete")
                queue_state.update_entry(entry, ended=now())
                report["done"].append(name)
                if s.get("holdAfter") == "yes" and not data.get("hold"):
                    queue_state.transition(data, "hold", "queue", "holdAfter", record={"since": now(), "by": f"the queue, after {name} (holdAfter=yes)",
                                    "reason": f"{name} is done: a person looks at it before the next brief starts"})
                    report["heldAfter"] = name
                review_note, final_note = entry.get("reviewNote"), entry.get("finalNote") or {}
            hold, plan = data.get("hold"), planned_hold.shown(data)
        if stop == "handover":
            continue  # with the queue saved: handed over at the top, or gone on with as it is
        finished = False  # --finished speaks for the run that had stopped
        if stop == "failed":
            log(root, "failed", name, step=out["failedAt"], problem=out["problem"])
        elif stop == "held":
            out = {"heldAt": held, "hold": hold,
                   "next": f"the queue is held (since {hold['since']}" + (f": {hold['reason']}" if hold.get("reason") else "")
                           + f"): {held} of {name} waits for `brief_queue.py resume`"} if hold else {
                   "heldAt": held, "plannedHold": plan,
                   "next": f"{held} of {name} waits: {' and '.join(plan['over'])} is over, and the queue is to be held after "
                           f"{' and '.join(plan['awaited']) or 'that'} too. `brief_queue.py resume` withdraws that plan"}
            log(root, "held", name, step=held)
        elif stop is not None:
            out = stop
            tell_scratch(root, report, out.get("stopped"))
        if stop is not None:
            outcomes.append({"brief": name, **out})
            continue
        if not hold and data.get("hold") and (data.get("plannedHold") or {}).get("heldSince"):
            report["heldAfter"] = ", ".join(data["plannedHold"]["after"])  # the save that ended this brief held the queue
        log(root, "done", name)
        told = report.setdefault("forTheUser", [])
        told.append(f"{name} is landed and on develop: promoting main and running the default tests are yours to decide")
        if final_note.get("status") == "warning":
            told.append(f"{name}: final review warning — {final_note['reason']}")
        if review_note:
            status_ = review_note.get("status")
            told.append(f"{name} · Escapes {review_note.get('escapes', 'unknown')}")
            if status_ == "warning":
                told.append(f"{name}: pre-landing review warning — {review_note.get('reason')}")
            elif status_ == "waived":
                told.append(f"{name}: pre-landing review waived ({review_note['reason']})")
            elif status_ == "skipped":
                told.append(f"{name}: pre-landing review skipped ({review_note.get('reason')})")
            elif status_ == "ok" and review_note.get("mirrored"):
                told.append(f"{name}: pre-landing review notes mirrored to {review_note['mirrored']}")
    # What this call started, or what needs the watcher, comes before the briefs that are simply at work.
    outcomes.sort(key=lambda row: (row["brief"] != spoken, "underWay" in row))
    if outcomes:
        report.update(outcomes[0])
    if outcomes[1:]:
        report["others"] = outcomes[1:]
    # What this call did is in the log: committed now, so that the default workspace is left clean. Not into a line
    # a step has left with an unresolved conflict (a landing that failed half-way).
    commit_log(root, report, "Record the brief queue's handover",
               "The brief queue's log (llm-dlc/loops/queue-journal/) records what `brief_queue.py next` did: the steps it "
               "took, the runs it started and the briefs it finished.")
    return report


def describe(root: Path) -> dict:
    data = read(root)
    rows = []
    for e in data["entries"]:
        if e["state"] == "removed":
            continue
        s = effective(data, e)
        runs = {k: f"{v} ({run_state(root, v)})" for k, v in e.get("runs", {}).items()}
        # What each phase's run cost by its own turns, each turn once (session_costs.py): never a session's total.
        costs = {k: {"usd": c["usd"], "turns": c["turns"], **({"unknownTurns": c["unknownTurns"]} if c["unknownTurns"] else {})}
                 for k, v in e.get("runs", {}).items() if (c := single_run.session_costs.spent(single_run.Run(root, v).dir))}
        # A finished brief has no next step, whatever phases its settings would name today.
        due = None if e["state"] == "done" else queue_state.next_step(e, _entry_steps(root, e, s))
        rows.append({"name": e["name"], "state": e["state"], "source": e["source"], "runs": runs, "nextStep": due,
                     **({"holdAfter": True} if s.get("holdAfter") == "yes" else {}),
                     **({"parked": e["parked"]} if e.get("parked") else {}),
                     **({"costs": costs} if costs else {}),
                     **({"problem": e["problem"]} if e.get("problem") else {}),
                     **({"disposition": e["disposition"]} if e.get("disposition") else {}),
                     **({"waitingFor": f"pending intake: brief_queue.py intake resume {e['name']}", "pendingAdmission": True}
                        if (e.get("intake") or {}).get("pending") else {}),
                     "agent": f"{s['client']} {s['model']} {s['effort']}, session {s['session']}",
                     **({"review": f"{s['reviewClient']} {s['review']} {s['reviewEffort']}, session {s['reviewSession']}, cycles {s['reviewCycles']}"}
                        if s.get("review", "none") != "none" else {}),
                     **({"reviewNote": e["reviewNote"]} if e.get("reviewNote") else {}),
                     **({"finalNote": e["finalNote"]} if e.get("finalNote") else {}),
                     "setup": s["setup"]})
    sessions = queue_state.legacy_sessions(data)
    review_last = {c: row["last"] for c, row in (queue_state.session_history(data).get("review") or {}).items() if row.get("last")}
    if early_setup.relevant(data):
        by_name = {e["name"]: e for e in data["entries"]}
        for row in rows:
            if e := by_name.get(row.get("name")):
                row.update(earlySetup="yes" if early_setup.enabled(e) else "no", preparation=early_setup.status(e))
    return {**({"preparationQueue": early_setup.summary(data)} if early_setup.relevant(data) or data.get("earlySetup") else {}),
            "queue": rows, "queueFile": str(root / QUEUE),
            **queue_order.named(data),
            "deadLetter": dead_letter.rows(data),
            "needsAPerson": single_run.people_needed(root),
            **({"hold": data["hold"]} if data.get("hold") else {}),
            **({"plannedHold": plan} if (plan := planned_hold.shown(data)) else {}),
            "lastSession": sessions.get("lastSession"), "lastSessions": sessions.get("lastSessions") or {},
            **({"lastReviewSessions": review_last} if review_last else {}),
            "defaults": queue_defaults_for_display(data)}


def cmd_report(root: Path) -> list[dict]:
    rows = []
    for e in read(root)["entries"]:
        if e["state"] == "removed":
            continue
        runs = []
        for kind, name in e.get("runs", {}).items():
            run = single_run.Run(root, name)
            cycles = sum(1 for ev in conductor.read_events(run.dir) if ev.get("type") == "cycle-start") if run.dir.exists() else 0
            legs = len(run.read().get("legs") or [])
            # What the queue started the run with, where it is on record: the kind and each setting with where it
            # came from. A run from before 2026-12-04 has none.
            ran = (e.get("ranWith") or {}).get(kind) or run.read().get("queue")
            runs.append({"kind": kind, "run": name, "state": run_state(root, name), "legs": legs,
                         "cyclesThisLeg": cycles, "landed": run.read().get("landed"),
                         **({"ranWith": {k: ran[k] for k in ("kind", "settings", "from") if k in ran}} if ran else {})})
        rows.append({"name": e["name"], "state": e["state"], "added": e.get("added"), "ended": e.get("ended"),
                     "runs": runs, "checkpoint": e.get("checkpoint"), "cleanup": e.get("cleanup")})
    return rows


def cmd_sessions(root: Path, *, session: str | None = None, brief: str | None = None, since: str | None = None) -> dict:
    """`report NAME`, `report --session ID`, `report --sessions`: which sessions worked a brief, in order, and which
    briefs and phases a session worked, with each run's legs, cycles and time spans and what a session was forked from
    (session_record.py). It reads the queue, its log and the runs' own records, and writes nothing: from another
    workspace it reads the watcher's. A row from before the queue kept its sessions record says `reconstructed`."""
    root = root if (root / QUEUE).is_file() else watcher_root(root)
    data = read(root)
    lines = queue_state.journal_rows(root)
    # A run that no entry names is nobody's, so the report on one brief needs none of them.
    every = [] if brief is not None else [
        p.parent.name.removeprefix("single-") for p in sorted((root / "llm-dlc" / "loop-summaries").glob("single-*/watch.json"))]

    def record(run: str) -> dict:
        try:
            return single_run.Run(root, run).read()
        except single_run.Problem:
            return {}

    rows = session_record.since(session_record.worked(root, data, lines, record, every, brief), since)
    if brief is not None:
        if not rows and dead_letter.find(data, brief, removed=True) is None and not any(l.get("name") == brief for l in lines):
            raise Problem(f"no brief {brief} on the queue or in its log (`brief_queue.py report` lists the briefs)")
        return {"brief": brief, **({"since": since} if since else {}),
                "sessions": list(dict.fromkeys(r["session"] for r in rows if r["session"])), "worked": rows}
    sessions = queue_state.legacy_sessions(data)
    last = {f"the last session of {client}": s for client, s in (sessions.get("lastSessions") or {}).items()}
    last.update({f"the last session of {kind} and {client}": s for kind, by in (sessions.get("lastSessionsByKind") or {}).items()
                 for client, s in by.items()})
    for client, row in (queue_state.session_history(data).get("review") or {}).items():
        if row.get("last"):
            last[f"the pre-landing reviewer's last session ({client})"] = row["last"]
    found = session_record.sessions(session_record.of_session(rows, session) if session else rows, data, last)
    if session and not found:
        raise Problem(f"no run on record worked in a session {session}" + (f" since {since}" if since else ""))
    return {**({"since": since} if since else {}), "sessions": found}


def parkable(root: Path, entry: dict) -> dict | None:
    """The mark that lets other briefs go before ENTRY, which has begun (queue_order.py), or None when work of it is
    still to be landed."""
    mark = {"at": now(), "by": who()}
    runs, done = entry.get("runs") or {}, entry["done"]
    if runs.get("setup") and "setup-land" not in done:
        return None
    if not runs.get("domain") or "domain-land" in done:
        return mark
    if "review-start" in done or runs.get("review") or entry.get("finalNote") or not (receipt := parked_domain_receipt(root, entry, runs["domain"])):
        return None
    return {**mark, "run": runs["domain"], "receipt": receipt}


def movable(root: Path, data: dict, name: str) -> dict:
    """The entry `move` may move, or the reason it may not, said in full. One that has begun is marked `parked`."""
    found = dead_letter.find(data, name)
    if found is None:
        raise Problem(f"no brief {name} on the queue")
    where, e = found
    if where == dead_letter.LIST:
        raise Problem(f"{name} cannot move: it is set aside ({e[dead_letter.LIST]['blocker']['why']}), and its place is "
                      f"kept. `brief_queue.py release {name}` returns it")
    if e["state"] == "done":
        raise Problem(f"{name} cannot move: it is done")
    running = at_work(root, e, f"{name} cannot move")
    if running:
        raise Problem(f"{name} cannot move: its run {running[0]} is under way. Wait for the run's end, or stop it "
                      f"(`single_run.py stop {running[0]}`)")
    if not queue_order.begun(e) and not e.get("preparation"):
        for phase in ("setup", "domain"):
            run = domain_run_name(e) if phase == "domain" else f"{name}-{phase}"
            if not single_run.NAME.fullmatch(run):
                continue
            record = run_states(root, [run], f"{name} cannot move")[run]
            if record.get("session") and (record.get("queue") or {}).get("entry") == name:
                raise Problem(f"{name} cannot move: reconcile the launch of {run} with brief_queue.py next first")
    if queue_order.begun(e):
        if not (mark := parkable(root, e)):
            raise Problem(f"{name} cannot move: it has started ({e['state']}) and work of it is not landed. Hand its run over "
                          f"with `brief_queue.py next --finished`, or continue it, then move the brief")
        queue_state.update_entry(e, parked=mark)
    return e


def run_states(root: Path, runs, refused: str) -> dict[str, dict]:
    """The states of these runs, for a command that takes their brief out of its place. If one can't be read, nobody can say
    whether its agent is at work: a Problem then, which begins with REFUSED and names the file."""
    try:
        return {run: single_run.Run(root, run).read(strict=True) for run in runs if run}
    except Problem as exc:
        raise Problem(f"{refused}: {exc}") from None


def at_work(root: Path, e: dict, refused: str) -> list[str]:
    """The runs of a brief whose agent is at work."""
    states = run_states(root, (e.get("runs") or {}).values(), refused)
    return [run for run, state in states.items() if run_state(root, run, state) == "running"]


def give_back(root: Path, e: dict) -> None:
    """A brief that leaves its turn with a phase stopped and not landed gives its session reservation back. The phase
    reserves again when it is continued. A leg that is being started keeps what was reserved for it."""
    states = run_states(root, (e.get("runs") or {}).values(), f"{e['name']} cannot give its reservation back")
    stopped = {run: state for run, state in states.items() if run_state(root, run, state) != "running"}
    if not stopped:
        return
    with contextlib.suppress(Exception):
        budget = machine_budget.HostBudget(root)
        for run, state in stopped.items():
            early_dispatch.released(root, run, budget, state)


def actor_role():
    if single_run.person_at_terminal():
        return "person"
    return "run" if run_common.nested_run_refusal("queue controls") else "watcher"


def person_only(what: str) -> None:
    if not single_run.person_at_terminal():
        raise Problem(f"{what} is a person's call: run it at your own terminal (--dry-run, where the command has one, shows "
                      f"what it would do)")


def person_alone(what: str) -> None:
    """As `person_only`, and also refused to a service or a run's loop that happens to have a terminal."""
    person_only(what)
    if loop := run_common.enclosing_loop():  # asked directly: no setting of the environment allows this
        raise Problem(f"{what} is a person's call, and this process runs inside the loop {loop}")
    if (asks := person.actor()) != {"kind": "person", "known": "terminal"}:
        raise Problem(f"{what} is a person's call, and this is {asks['kind']} {asks.get('id', '')}".rstrip())


def cmd_hold_entry(root: Path, name: str, reason: str, policy: str | None = None) -> dict:
    """`hold NAME`: take a brief out of turn, with no run of it under way, until `release NAME`. A brief that has begun
    and has holdAfter=yes was to be looked at before anything else starts, so the queue is held with it."""
    if policy is not None and (policy not in dead_letter.POLICIES or not reason):
        raise Problem(f"`hold NAME --policy KIND --reason TEXT` sets one entry aside by a policy, with what happened: KIND is "
                      f"{', '.join(dead_letter.POLICIES)}")
    hold = {"since": now(), "by": who(), "reason": reason, **({"policy": policy} if policy else {})}
    kept = None
    with locked(root) as data:
        found = dead_letter.find(data, name)
        if found is None:
            raise Problem(f"no brief {name} on the queue or set aside")
        where, e = found
        if e.get("intake", {}).get("pending"):
            raise Problem("resume the pending intake before holding this entry")
        if policy == "provider-filter-stop":  # read first: a hold that is refused changes nothing
            runs, stage = e.get("runs") or {}, e[dead_letter.LIST]["blocker"].get("stage") if where == dead_letter.LIST else e["state"]
            run = runs.get(stage) or next(reversed(list(runs.values())), None)
            session = (run_states(root, [run], f"the session of {name} cannot be flagged").get(run) or {}).get("session")
        if where == dead_letter.LIST:
            mark = e[dead_letter.LIST]
            if str((mark.get("hold") or {}).get("by") or "").startswith("a person"):
                person_only(f"changing the hold a person set on {name}")  # a session's hold never takes its place
            if policy:
                # Said of an entry that is set aside already (the watcher held it before it knew why).
                was = mark["blocker"]
                queue_state.update_blocker(e, blocker={"kind": "policy", "policy": policy, "stage": was.get("stage"), "step": was.get("step"),
                                                       "why": recordable(root, reason), **({"run": was["run"]} if was.get("run") else {})})
            queue_state.update_blocker(e, hold=hold)
            dead_letter.history(e, "held", hold["since"], by=hold["by"], reason=reason, **({"policy": policy} if policy else {}))
        else:
            if e["state"] == "done":
                raise Problem(f"{name} is done: nothing of it is left to hold")
            running = at_work(root, e, f"{name} cannot leave the queue")
            if running:
                raise Problem(f"{name} cannot leave the queue while its run {running[0]} is under way: wait for its end, or "
                              f"stop it (`single_run.py stop {running[0]}`)")
            stops_after = queue_order.begun(e) and effective(data, e).get("holdAfter") == "yes"
            set_aside(root, data, e, {"kind": "policy" if policy else "person", **({"policy": policy} if policy else {}), "stage": e["state"],
                                      "step": None, "why": reason or f"set aside by {hold['by']}"}, hold)
            if stops_after and not data.get("hold"):
                kept = {"since": now(), "by": f"the queue, with {name} set aside (holdAfter=yes)",
                        "reason": f"{name} was to be looked at before the next brief starts"}
                queue_state.transition(data, "hold", "queue", "holdAfter", record=kept)
            elif planned_hold.settle(data, now()):
                kept = data["hold"]
        if policy == "provider-filter-stop":
            # The session the filter stopped is flagged for good: nothing continues it (VF-046).
            queue_state.flag_session(data, session, entry=name, why=recordable(root, reason), at=now())
        if where == dead_letter.LIST:
            log(root, "hold-entry", name, reason=reason, **({"policy": policy} if policy else {}))
    commit(root, [LOG], f"Set {name} aside",
           f"{name} leaves its turn on the brief queue with its runs and its place" + (f": {reason}" if reason else "")
           + f". `brief_queue.py release {name}` returns it.")
    return {"held": name, "hold": hold, "from": "the briefs set aside" if where == dead_letter.LIST else "the queue",
            **({"queueHeld": kept} if kept else {})}


def stopped_review(root: Path, data: dict, e: dict) -> dict:
    """The review of E that a provider's filter stopped, as a person would end it. A Problem names the condition that is missing."""
    from factory.briefs import writer_runs
    from factory.landing.writer_workspace import configured

    blocker, run = e[dead_letter.LIST]["blocker"], (e.get("runs") or {}).get("review")

    def no(why):
        return Problem(f"the review of {e['name']} can't be ended: {why}")

    if blocker.get("policy") != "provider-filter-stop":
        raise no("no provider's filter stopped it")
    if blocker.get("stage") != "review" or e["state"] != "review" or not run:
        raise no(f"the filter stopped it at {blocker.get('stage') or e['state']}, not in its review")
    if e["runs"].get("final") or e.get("finalNote") or run_state(root, _review_run_name(e, "final")) != "none":
        raise no("its final pass has begun already")
    if (state := run_state(root, run)) != "stopped":
        raise no(f"its review run {run} is {state}, not stopped")
    record = single_run.Run(root, run).read()
    if not queue_state.flag_of(data, record.get("session")):
        raise no("its review session is not flagged, so it could be started again")
    base, folder = (record.get("review") or {}).get("head"), run_common.workspaces(root).get(record.get("workspace"))
    head = run_common.working_parents(folder) if folder and folder.is_dir() else []
    finished = single_run.finished_cycles(conductor.read_events(single_run.Run(root, run).dir))
    if not finished:
        raise no("it has finished no round")
    if not any(finished):
        raise no("no round that it finished made a commit")
    if not base or len(head) != 1 or head == [base] or not landing.is_ancestor(folder, base, head[0]):
        raise no("no round of it is committed in its workspace")
    if authority := configured(root):
        try:
            writer_runs.check_finished_review(authority, root, e, look_only=True)
        except (ValueError, OSError, sqlite3.Error) as exc:
            raise no(f"its record does not fit the queue ({exc})") from exc
    return {"run": run, "finished": len(finished), "planned": record.get("cycles"), "base": base, "head": head[0], "stop": blocker["why"]}


def cmd_release(root: Path, name: str, end_review: str | None = None, dry_run: bool = False) -> dict:
    """`release NAME`: put a brief that was set aside back where it was. When it had begun and another brief is at
    work, it waits for its turn again.
    With END_REVIEW, a person's reason, it also ends a review that a provider's filter stopped. That is the user's exception
    from their policy (VF-061) for one brief: nothing repeats the review or gives it to anybody else."""
    if end_review is not None and not dry_run:
        person_alone(f"ending the review of {name}")
    at_line = line(root)
    with (contextlib.nullcontext(read(root)) if dry_run else locked(root)) as data:
        found = dead_letter.find(data, name)
        if found is None or found[0] != dead_letter.LIST:
            raise Problem(f"{name} is not set aside (`brief_queue.py list` shows what is)")
        e = found[1]
        mark = e[dead_letter.LIST]
        if mark.get("archive"):
            raise Problem(f"{name} is not released: it is archived ({mark['archive']['reason']})")
        ended = None
        if end_review is not None:
            ended = {**stopped_review(root, data, e), "by": who(), "reason": recordable(root, end_review)}
        elif mark["blocker"]["kind"] == "policy":
            raise Problem(f"{name} is not released: it is {dead_letter.POLICIES.get(mark['blocker'].get('policy'), 'held by policy')}, "
                          f"and {dead_letter.POLICY_NOTE}")
        if not dry_run and str((mark.get("hold") or {}).get("by") or "").startswith("a person"):
            person_only(f"ending the hold a person set on {name}")  # a session ends its own holds, never a person's
        now_ = queue_order.ahead(data, e)
        waits = None
        if queue_order.begun(e) and now_ and queue_order.begun(now_):
            if not (waits := parkable(root, e)):
                raise Problem(f"{name} is not released now: {now_['name']} is at work, and work of {name} is not landed. "
                              f"Release it when {now_['name']} is done")
        if dry_run:
            return {"name": name, "wouldEndReview": ended, "next": "nothing is changed. A person runs the same without --dry-run"}
        was = dead_letter.back(data, e, at=now(), commit=at_line, why="released by " + who())
        if ended:
            dead_letter.history(e, "review-ended", now(), **ended)
        if waits:
            queue_state.update_entry(e, parked=waits)
        report = {"name": name, "returned": "the queue", "blocker": was["blocker"], **({"holdEnded": was["hold"]} if was.get("hold") else {}),
                  **({"reviewEnded": ended} if ended else {}),
                  "next": f"it waits behind {now_['name']}" if waits else
                          f"`brief_queue.py next --finished {ended['run']}` starts the author's final pass" if ended else
                          "`brief_queue.py next` takes it up where it stopped; nothing of it that landed is run again"}
        log(root, "release", name, **{k: v for k, v in report.items() if k not in ("name", "next")})
    commit(root, [LOG], f"Return {name} to the brief queue",
           f"`brief_queue.py release {name}` puts it back where it was" + (f", to wait behind {now_['name']}." if waits else ".")
           + (f" In it, {dead_letter.told_of(ended)}. The reason given: {ended['reason']}" if ended else ""))
    return report


def person_or_watcher(what: str) -> None:
    """Refuse from inside a run: a run's agent says in its report what should change; the queue's own controls are the
    watcher's and a person's."""
    if refusal := run_common.nested_run_refusal(what):
        raise Problem(refusal)


def cli_routing_report(root: Path, args: argparse.Namespace):
    import project_assessment
    members = json.loads(args.submission.read_bytes())["members"]
    print(json.dumps(project_assessment.rollup(root, members), indent=2))


def cli_classify(root: Path, args: argparse.Namespace):
    import immutable
    decisions = project_routing.generation_batch(project_routing.pinned_list(args.pins), isolated=args.isolated)
    if args.output:
        immutable.publish(args.output, immutable.encoded(decisions))
        print(args.output)
    else:
        print(json.dumps(decisions, indent=2))


def cli_project_register(root: Path, args: argparse.Namespace):
    from factory.briefs import project_register
    if AS_COMMAND:
        # A missing object in a partial mirror belongs to setup.
        os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    rows, others = project_register.register(sys.modules[__name__], root, args.request, args.part)
    if others:
        print(f"Left to other briefs that share this setup: {', '.join(others)}", file=sys.stderr)
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            show_project(row)
        print(f"Submission batch  {rows[0]['submissionBatch']}")


def cli_project_publish(root: Path, args: argparse.Namespace):
    import project_evidence
    import project_review
    pair = project_pr.lookup(root, args.url, args.revision, args.assessment)
    try:
        if getattr(args, "stage", False):
            import writer_staging
            return print(json.dumps(writer_staging.stage(root, pair), indent=2))
        review = project_review.publish(root, pair, project_evidence.job_setup.queue_view())
    except (KeyError, ValueError, OSError, project_evidence.job_setup.Problem) as exc:
        raise Problem(f"cannot publish the project review: {exc}") from None
    print(json.dumps({"state": review["state"], "report": str(project_pr.folder(pair) / "review.md"),
                      "metrics": review["metrics"]}, indent=2))


def cli_project_inputs(root: Path, args: argparse.Namespace):
    import project_evidence
    pair = project_pr.lookup(root, args.url, args.revision, args.assessment)
    path = project_pr.folder(pair) / ("handoff.json" if args.command == "project-setup" else "job.manifest.json")
    try:
        verified = (project_evidence.handoff(root, pair, project_evidence.job_setup.queue_view())
                    if args.command == "project-setup" else project_evidence.job_manifest(root, pair))
        directory = root / project_pr.folder(pair)
        if (directory / "plan.json").is_file():
            plan = project_evidence.registered_plan(directory, pair)
            if plan.get("route") and plan["route"]["kind"] not in ("pinned-source", "lean-kernel"):
                setup = verified if args.command == "project-setup" else project_evidence.load(directory / "handoff.json")
                bound = project_evidence.ordered_inputs(root, pair, plan, setup)
                project_evidence.write(directory / "original-deployment.json", bound)
    except (project_evidence.job_setup.Problem, FileNotFoundError) as exc:
        raise Problem(str(exc)) from None
    project_evidence.write(root / path, verified)
    print(path)


def cli_session_report(root: Path, args: argparse.Namespace):
    # Which session worked which brief, in both directions (session_record.py). A URL is a project's review.
    if args.url and (args.sessions or args.session):
        raise Problem("give a brief's name, or --session ID, or --sessions: one of them")
    found = cmd_sessions(root, session=args.session, brief=None if args.sessions or args.session else args.url, since=args.since)
    if args.json:
        print(json.dumps(found, indent=1))
    elif "brief" in found:
        print(session_record.brief_text(found["brief"], found["worked"]))
    else:
        print("\n\n".join(session_record.session_text(s) for s in found["sessions"]) or "no session is on record")
    if not args.json:
        print("\n[reconstructed]: read from the runs' own records, their loop records and the queue's log; "
              "[the sessions record]: as the queue recorded it at the start. What no record holds is said, not guessed.")


def cli_project_report(root: Path, args: argparse.Namespace):
    if not project_pr.RELEASE_URL.fullmatch(args.url) and not project_pr.history(root, args.url):
        root = watcher_root(root)
    row = project_status(root, args.url, args.revision, live=args.command == "status", assessment=args.assessment)
    path = root / row["report"]
    if args.command == "report" and not args.json and path.is_file():
        print(path.read_text(), end="")
    elif args.command == "report" and args.json and path.with_suffix(".json").is_file():
        print(path.with_suffix(".json").read_text(), end="")
    elif args.json:
        print(json.dumps(row, indent=2))
    else:
        show_project(row)


def cli_add(root: Path, args: argparse.Namespace):
    if args.brief.lower().startswith(("https:", "http:")):
        raise Problem("a pull request's link is no brief: proving one from its link alone is retired (llm-dlc/retired.md). Write a brief that names it")
    over = settings(args.settings)
    if args.no_setup:
        over["setup"] = "none"
    if getattr(args, "no_review", False):
        over["review"] = "none"
    w, other = position(args)
    print(json.dumps(add(root, Path(args.brief), args.name, w, other, over), indent=1))


def cli_archive(root: Path, args: argparse.Namespace):
    home = watcher_root(root)
    decisions = [(name, outcome, recordable(home, reason)) for name, outcome, reason in args.entry]
    if args.dry_run:
        names = dead_letter.archive(read(home), decisions, at=now(), by=who())
        print(json.dumps({"wouldArchive": names}, indent=1))
        return
    person_or_watcher("archiving dead letters")
    with locked(home) as data:
        names = dead_letter.archive(data, decisions, at=now(), by=who())
    if names:
        commit(home, [LOG], "Archive terminal dead letters",
               "Record why these entries left the attention list. Keep their blockers and holds.")
    print(json.dumps({"archived": names}, indent=1))


def cli_status(root: Path, args: argparse.Namespace):
    if args.archived:
        if args.url or args.revision:
            raise Problem("--archived lists dead letters and takes no PR URL or revision")
        home = watcher_root(root)
        rows = dead_letter.rows(read(home), archived=True)
        if args.json:
            print(json.dumps(rows, indent=1))
        else:
            print(f"Archived dead letters ({len(rows)})")
            for row in rows:
                decision = row["archive"]
                print(f"  {row['name']} [{decision['outcome']}] {decision['reason']}")
        return
    if args.url:
        return cli_project_report(root, args)
    if args.revision:
        raise Problem("--revision needs the PR URL")
    d = describe(root)
    if args.json:
        print(json.dumps(d, indent=1))
    else:
        for waits in d.get("needsAPerson") or []:
            print(f"A PERSON IS NEEDED: the run {waits['run']} ({waits.get('client')}) stopped: {waits['reason']}. {waits.get('next') or ''}")
        for i, r in enumerate(d["queue"], 1):
            runs = ", ".join(f"{k}: {v}" for k, v in r["runs"].items()) or "no run yet"
            spent = ", ".join(f"{k} ${c['usd']:.2f} over {c['turns']} turn(s)"
                              + (f", {c['unknownTurns']} of them of unknown cost" if c.get("unknownTurns") else "")
                              for k, c in (r.get("costs") or {}).items())
            armed = " (holdAfter=yes)" if r.get("holdAfter") else ""
            prep = r.get("preparation")
            prep_note = (f"; early setup {prep['state']} ({prep['run']}"
                         + (", draining" if prep.get("draining") else "") + ")"
                         if isinstance(prep, dict) else
                         "; early setup opted in" if r.get("earlySetup") == "yes" else "")
            print(f"{i}. {r['name']}{armed} [{r['state']}{', moved back' if r.get('parked') else ''}] {r['source']}: {runs}; next step {r['nextStep'] or '-'}"
                  + prep_note
                  + (f"; cost by its own turns: {spent}" if spent else "")
                  + (f"; {r['waitingFor']}" if r.get("waitingFor") else "")
                  + (f"; PROBLEM {r['problem']}" if r.get("problem") else ""))
        if pq := d.get("preparationQueue"):
            paused_note = ", PAUSED" if pq.get("paused") else ""
            print(f"early setup: {len(pq['active'])}/{pq['maxEarlySetups']} active, "
                  f"{len(pq['ahead'])}/{pq['maxPreparedAhead']} ahead{paused_note}"
                  + (f" (active: {', '.join(pq['active'])})" if pq.get("active") else ""))
        if turns := d.get("turns"):
            print("have the turn, one in each workspace: " + ", ".join(f"{name} in {where}" for where, name in turns.items()))
        if d["deadLetter"]:
            print(f"set aside ({len(d['deadLetter'])}): out of turn until `release NAME`")
            for row in d["deadLetter"]:
                print(f"  - {dead_letter.line_of(row)}")
        if not d["queue"] and not d["deadLetter"]:
            print("the queue is empty")
        if d.get("hold"):
            print(f"HELD since {d['hold']['since']} by {d['hold']['by']}"
                  + (f": {d['hold']['reason']}" if d["hold"].get("reason") else "")
                  + f"; `next` lands what finishes and starts nothing {'else ' if (d.get('plannedHold') or {}).get('goesOn') else ''}until `resume`")
        if d.get("plannedHold"):
            print("\n".join(planned_hold.lines(d["plannedHold"])))


def cli_move(root: Path, args: argparse.Namespace):
    w, other = position(args)
    if w is None:
        raise Problem("say where: --first, --after NAME or --before NAME")
    with locked(root) as data:
        e = movable(root, data, args.name)
        if e.get("intake", {}).get("pending"):
            raise Problem("resume the pending intake before moving this entry")
        give_back(root, e)
        was = {"index": data["entries"].index(e), "state": e["state"], **({"parked": e["parked"]} if e.get("parked") else {})}
        queue_state.remove_entry(data, e)
        placed(data["entries"], e, w, other)
        log(root, "move", args.name, position=w, other=other, **was)
    at = "to the head" if w == "first" else f"{w} {other}"
    commit(root, [LOG], f"Move {args.name} on the brief queue",
           f"{args.name} ({was['state']}) is moved {at} on the brief queue (llm-dlc/tools/brief_queue.py move). Its "
           f"records, its runs and the steps it has taken stay as they are.")
    print(json.dumps(describe(root)["queue"], indent=1))


def cli_remove(root: Path, args: argparse.Namespace):
    with locked(root) as data:
        found = dead_letter.find(data, args.name)
        if found is None:
            raise Problem(f"no brief {args.name} on the queue or set aside")
        e = found[1]
        if e.get("intake", {}).get("pending"):
            raise Problem("resume the pending intake before removing this entry")
        if at_work(root, e, f"{args.name} cannot be removed"):
            raise Problem(f"a run of {args.name} is under way: stop it first (`single_run.py stop`)")
        give_back(root, e)
        if e.get(dead_letter.LIST):
            # Set aside and now removed: it goes back to its place among the entries, as a removed one.
            dead_letter.back(data, e, at=now(), commit=line(root), why="removed from the queue")
            queue_state.history_of(e)[-1].update(action="removed-from-the-dead-letter-list")
        dead_letter.history(e, "removed", now(), by=who())
        queue_state.transition(e, "remove", actor_role(), "entry withdrawn")
        log(root, "remove", args.name, **({"generation": e["generation"]} if e.get("generation") else {}))
    commit(root, [LOG], f"Take {args.name} off the brief queue",
           f"{e['name']} is taken off the brief queue (llm-dlc/tools/brief_queue.py remove). Its records and whatever "
           f"of it landed stay as they are.")
    print(json.dumps({"removed": args.name}, indent=1))


def cli_set(root: Path, args: argparse.Namespace):
    over = settings(args.settings)
    if "holdAfter" in over:
        person_or_watcher("saying whether a brief holds the queue after it")   # not a run's own to take back
    with locked(root) as data:
        e = next((e for e in dead_letter.everywhere(data) if e["name"] == args.name and e["state"] != "removed"), None)
        if e is None:
            raise Problem(f"no brief {args.name} on the queue or set aside")
        if e.get("intake") and (e["intake"].get("pending") or set(over) - {"run"}):
            raise Problem("use intake update and confirm its preview for a reviewed brief")
        checked(over, allow_run=True, root=root, source=e.get("source"))
        _check_unflagged_session(data, over.get("session"), args.name)
        _check_unflagged_session(data, over.get("reviewSession"), f"{args.name} reviewSession")
        if "run" in over:
            if e.get("preparation") and "notes" not in e["done"]:
                raise Problem("cannot replace the selected preparation during its handoff")
            kind = next((k for k in ("final", "review", "domain", "setup") if f"{k}-start" in e["done"] or e["state"] == k), "setup")
            single_run.Run(root, over["run"])
            queue_state.transition(e, "follow-run", actor_role(), "operator selected a run",
                                   phase=kind, record=over.pop("run"))
        if over.get("review") == "none" and _watcher_landing_active(root, e):
            raise Problem("review is pinned by the active domain run; waive it with `brief_queue.py waive-review` instead of setting review=none")
        if "ending" in over and e["runs"].get("domain"):
            raise Problem("the domain run already has its ending")
        if "workspace" in over and queue_order.begun(e):
            raise Problem(f"{args.name} has begun in its workspace, and keeps it until it is done")
        if "earlySetup" in over and (e["runs"] or e["done"] or e["state"] != "queued"):
            raise Problem("early setup is a choice for an unstarted brief")
        if early_setup.adopted(e):
            if set(over) & {"setup", "setupClient", "setupEffort", "setupFirst", "setupContinue", "cycles", "memory"}:
                raise Problem("cannot replace the selected preparation during its handoff")
        queue_state.settings_of(e).update(over)
        if early_setup.enabled(e):
            queue_settings.validate_early_setup(effective(data, e))
        for key in TEXT_KEYS:  # KEY= takes an inline text away: the template's is back
            if key in over and not over[key]:
                queue_state.settings_of(e).pop(key)
        durable_updated_copy = None
        if e.get("durableBrief") and over:
            copy_file = root / e["copy"]
            cur_doc = durable_brief.read_admitted(copy_file, e["durableBrief"]["definitionSha256"])
            expected_pred = getattr(args, "expected", None) or cur_doc["definitionSha256"]
            amend_reason = getattr(args, "reason", None) or f"Updated settings via `brief_queue.py set {args.name}`"
            amended_doc = durable_brief.amend(
                cur_doc,
                expected=expected_pred,
                actor=who(),
                reason=amend_reason,
                kind="settings-change",
                settings_updates=dict(over),
                origin_label="entry",
                root=root,
            )
            durable_brief.write_atomic(copy_file, amended_doc["raw"])
            metadata = durable_brief.queue_metadata(amended_doc, copy_path=e["copy"])
            queue_state.update_entry(e, durableBrief=metadata, settings=dict(metadata["pinnedSettings"]))
            from factory.landing.writer_workspace import configured
            if (authority := configured(root)) and not any(st.endswith("-start") for st in e.get("done") or []):
                from factory.briefs import writer_runs
                queue_state.update_entry(e, approvedBrief=writer_runs.freeze_entry(authority, root, e, copy_file))
            durable_updated_copy = e["copy"]
        log(root, "set", args.name, settings=over,
            **({"reason": getattr(args, "reason", None)} if getattr(args, "reason", None) else {}))
    commit_paths = [durable_updated_copy, LOG] if durable_updated_copy else [LOG]
    commit(root, commit_paths, f"Change the settings of {args.name} on the brief queue",
           f"`brief_queue.py set {args.name}`: {json.dumps(over) if over else 'no setting'}"
           + ". The line of the queue's log is committed with the command that wrote it, as `add`, `move` and `remove` commit theirs.")
    said = describe(root)
    candidates = [*said["queue"], *said["deadLetter"]]
    if e.get("deadLetter", {}).get("archive"):
        candidates.extend(dead_letter.rows(read(root), archived=True))
    print(json.dumps(next(r for r in candidates if r["name"] == args.name), indent=1))


def cli_defaults(root: Path, args: argparse.Namespace):
    given_pairs = settings(args.settings)
    if "ending" in given_pairs:
        raise Problem("ending is declared on each brief, never through defaults")
    if "earlySetup" in given_pairs:
        raise Problem("earlySetup is authorized on each brief, never through defaults")
    if given_pairs.get("prompt") == "verbatim":
        raise Problem("choose prompt=verbatim on the individual brief")
    if args.new and not args.kind:
        raise Problem("--new defines a kind: name it with --kind")
    # With --kind the pairs are that kind's, in the kinds' file; without, the queue's own defaults.
    over = {} if args.kind else checked(given_pairs, root=root)
    for given in (args.last_session, getattr(args, "last_review_session", None)):
        if given and not run_common.SESSION.fullmatch(given):
            raise Problem(f"not a session id: {given}")
    changed_kind = None
    if args.kind and (given_pairs or args.new):
        with locked(root):
            changed_kind = set_kind(root, args.kind, given_pairs, args.new)
            log(root, "defaults", None, kind=args.kind, settings=given_pairs, before=changed_kind["before"],
                **({"new": True} if args.new else {}))
        commit(root, [KINDS, LOG], f"Change the settings of the kind {args.kind}"[:72],
               f"`brief_queue.py defaults --kind {args.kind}` changed what a brief of the kind {args.kind} "
               f"is started with when nothing is given with its entry ({KINDS}): {json.dumps(given_pairs)}; before, "
               f"{json.dumps(changed_kind['before'])}. An entry's own settings still stand over its kind's, and "
               f"the queue's defaults under them.")
    last_review = getattr(args, "last_review_session", None)
    if over or args.last_session or last_review:
        with locked(root) as data:
            if "workspace" in over:
                # Older briefs can inherit the workspace. Changing their turn would release a checkout still in use.
                proposed = {**data, "defaults": {**data["defaults"], **over}}
                for entry in dead_letter.everywhere(data):
                    if (entry["state"] not in ("done", "removed") and not (entry.get("deadLetter") or {}).get("archive")
                            and queue_order.begun(entry) and queue_order.workspace(data, entry) != queue_order.workspace(proposed, entry)):
                        raise Problem(f"{entry['name']} has begun in its workspace, and keeps it until it is done")
            queue_state.queue_defaults(data).update(over)
            if args.last_session:
                client = args.last_session_client or resolved(data, {"name": "-", "settings": {}, "kind": args.kind or "",
                                                                     **({SETTINGS_BY: "kind"} if args.kind else {})})[0]["client"]
                if args.kind:
                    if args.kind not in brief_kinds(data.get("kinds")):
                        raise Problem(f"--last-session --kind names a kind of brief ({', '.join(brief_kinds(data.get('kinds')))})")
                    queue_state.remember_domain(data, client, args.last_session, args.kind, specific=True)
                else:
                    queue_state.remember_domain(data, client, args.last_session, forget_kinds=True)
            if last_review:
                review_client = getattr(args, "last_review_session_client", None) or single_run.REVIEW_CLIENT
                queue_state.remember_review(data, {"reviewClient": review_client}, last_review)
            log(root, "defaults", None, settings=over, **({"lastSession": args.last_session} if args.last_session else {}),
                **({"lastSessionKind": args.kind} if args.last_session and args.kind else {}),
                **({"lastReviewSession": last_review} if last_review else {}))
    state = read(root)
    # A queue default that a kind settles reaches only the entries queued before the kinds' file: said, since
    # `defaults client=...` used to change what every brief without a client of its own ran with.
    for key in over:
        settled = [k for k, v in (state.get("kinds") or {}).items() if key in v["settings"]]
        if settled:
            print(f"note: {key} is settled by the kind(s) {', '.join(settled)} for every entry queued since {KINDS} "
                  f"was there: `defaults --kind KIND {key}=...` changes it for them", file=sys.stderr)
    sessions = queue_state.legacy_sessions(state)
    review_last = {c: row["last"] for c, row in (queue_state.session_history(state).get("review") or {}).items() if row.get("last")}
    print(json.dumps({**queue_defaults_for_display(state), "lastSession": sessions.get("lastSession"),
                      "lastSessions": sessions.get("lastSessions") or {},
                      **({"lastReviewSessions": review_last} if review_last else {}),
                      **({"lastSessionsByKind": sessions["lastSessionsByKind"]} if sessions.get("lastSessionsByKind") else {}),
                      **({"kinds": kinds_view(state), "kindsFile": KINDS} if state.get("kinds") else {}),
                      **({"changed": changed_kind} if changed_kind else {})}, indent=1))


def cli_release(root: Path, args: argparse.Namespace):
    if args.end_review and not args.reason.strip() or not args.end_review and (args.reason or args.dry_run):
        raise Problem("`release NAME --end-review --reason TEXT` ends a stopped review. --reason and --dry-run belong to it alone")
    print(json.dumps(cmd_release(root, args.name, args.reason.strip() if args.end_review else None, args.dry_run), indent=1))


def cli_plan_hold(root: Path, args: argparse.Namespace):
    """`hold --after NAME ...` and `hold --finish-setup NAME ...`."""
    person_or_watcher("planning a hold")
    if watcher_root(root) != root.resolve():
        raise Problem("plan the hold in the integration checkout: the queue is there")
    reason = recordable(root, args.reason)
    with locked(root) as data:
        ready = [name for name in args.finish_setup if not early_setup.let_finish(data, name, at=now(), by=who())]
        if args.after:
            plan = planned_hold.make(data, args.after, at=now(), by=who(), reason=reason)
            log(root, "plan-hold", None, after=plan["after"], reason=reason, **({"finishSetups": args.finish_setup} if args.finish_setup else {}))
        else:
            log(root, "finish-setup", None, setups=args.finish_setup, reason=reason)
            if not data.get("hold") and not planned_hold.pending(data):
                queue_state.transition(data, "hold", actor_role(), "explicit hold", record={"since": now(), "by": who(), "reason": reason})
                log(root, "hold", None, reason=args.reason)
    data = read(root)
    print(json.dumps({**({"hold": data["hold"]} if data.get("hold") else {}),
                      **({"plannedHold": plan} if (plan := planned_hold.shown(data)) else planned_hold.reach(data)),
                      **({"readyAlready": ready} if ready else {}),
                      **({"next": " ".join(line.strip() for line in planned_hold.lines(plan))} if plan else {})}, indent=1))


def cli_hold(root: Path, args: argparse.Namespace):
    if args.after or args.finish_setup:
        if args.name or args.policy:
            raise Problem("--after and --finish-setup are for a hold of the whole queue: name the briefs behind them alone")
        return cli_plan_hold(root, args)
    if args.name:
        return print(json.dumps(cmd_hold_entry(root, args.name, args.reason, args.policy), indent=1))
    if args.policy:
        raise Problem("--policy sets one entry aside: name it")
    with locked(root) as data:
        was = data.get("hold")
        queue_state.transition(data, "hold", actor_role(), "explicit hold", record={"since": now(), "by": who(), "reason": recordable(root, args.reason)})
        if not was:
            log(root, "hold", None, reason=args.reason)
        if (data.get("plannedHold") or {}).get("heldSince"):
            queue_state.set_planned_hold(data, None)  # said again by hand: now the briefs still at work stop as well
        ends = planned_hold.reach(data)["stopsSetups"]
        stops = [e["name"] for e in queue_order.turns(data) if queue_order.begun(e) and not e.get("parked")]
    ways = [*([f"{', '.join(stops)}: stops before its next run, such as a review. To let it land first, `resume` and then "
               f"`hold --after {' '.join(stops)}`"] if stops else []),
            *([f"{', '.join(ends)}: `hold --finish-setup NAME` lets the early setup finish"] if ends else [])]
    print(json.dumps({"hold": read(root)["hold"], **({"already": True} if was else {}), **({"stopsBriefs": stops} if stops else {}),
                      **({"stopsSetups": ends} if ends else {}), **({"next": ways} if ways else {})}, indent=1))


def cli_resume(root: Path, args: argparse.Namespace):
    seen = read(root)
    if str((seen.get("hold") or planned_hold.pending(seen) or {}).get("by") or "").startswith("a person"):
        person_or_watcher("ending a hold a person set")
    with locked(root) as data:
        was, plan = data.get("hold"), planned_hold.pending(data)
        queue_state.transition(data, "resume", actor_role(), "operator resumed queue")
        if was:
            log(root, "resume", None, heldSince=was["since"])
        elif plan:
            log(root, "withdraw-plan", None, after=plan["after"], plannedSince=plan["since"])
        if not (was and plan):  # a hold given by hand ends by itself. The plan beside it still stands
            queue_state.set_planned_hold(data, None)
    print(json.dumps({"resumed": bool(was), **({"heldSince": was["since"]} if was else {}),
                      **({"stillPlanned" if was else "withdrawn": plan} if plan else {}),
                      "next": "run `brief_queue.py next` (with --finished if a run has ended) to start what is due"
                      if was else "the queue was not held" + (", and the plan to hold it is withdrawn" if plan else "")}, indent=1))


def cli_machine(root: Path, args: argparse.Namespace):
    root = watcher_root(root)
    budget = machine_budget.HostBudget(root)
    before = budget.limits()
    changes = dict(pair.split("=", 1) if "=" in pair else (pair, None) for pair in args.limits)
    try:
        limits = machine_budget.configured(before, changes)
    except ValueError as exc:
        raise Problem(str(exc)) from None
    if changes:
        person_or_watcher("changing the machine's limits")
        budget.configure(limits)
        log(root, "machine", None, limits=limits, before=before)
        commit(root, [LOG], "Change what sessions and jobs may use",
               f"`brief_queue.py machine`: {', '.join(args.limits)}. Agent sessions and verification jobs share these limits.")
    print(json.dumps({"limits": limits if before or changes else None, **({"before": before} if changes else {})}, indent=1))


def cli_code(root: Path, args: argparse.Namespace):
    print(json.dumps({"digest": own_code_digest(), "files": len(own_code_files()), "root": str(CODE_ROOT)}, indent=1))


def cli_watch(root: Path, args: argparse.Namespace):
    global NEXT_ARGV
    person_or_watcher("watching the queue")
    NEXT_ARGV = [*(["--root", str(args.root)] if args.root else []), "next"]
    code, seen = cmd_watch(root, args.timeout, args.interval)
    print(json.dumps(seen, indent=1))
    return code


def cli_waive_review(root: Path, args: argparse.Namespace):
    from factory.landing.writer_workspace import configured

    if refusal := run_common.nested_run_refusal("brief_queue.py waive-review"):
        raise Problem(refusal)
    if not args.reason.strip() or queue_state.watcher_root(root) != root.resolve():
        raise Problem("the watcher must give a reason from the integration workspace")
    authority = configured(root)

    @contextlib.contextmanager
    def guard(where, what):
        # Same order as brief replacement. Keep reservations excluded through the durable save.
        with queue_lock(where, what), authority.lock() if authority else contextlib.nullcontext():
            yield

    with handover_lock(root), queue_state.locked(root, lock=guard, reader=read) as data:
        entry = next((e for e in data["entries"] if (e.get("runs") or {}).get("domain") == args.run), None)
        if (not entry or entry.get("state") != "domain" or "review-start" in entry["done"]
                or (entry.get("reviewNote") or {}).get("status") != "pending"
                or (entry.get("reviewNote") or {}).get("domain") != args.run):
            raise Problem("only a pending, unstarted review may be waived")
        run = _review_run_name(entry)
        if (entry["runs"].get("review") or run_state(root, run) != "none" or run_state(root, args.run) != "stopped"
                or review_launch_state(authority, run) not in (None, "recorded", "preparing", "cancelled")):
            raise Problem("a review with a launch reservation cannot be waived")
        domain = single_run.Run(root, args.run).read()
        folder = run_common.workspaces(root).get(domain.get("workspace"))
        if not folder or not folder.is_dir() or domain.get("landed"):
            raise Problem("a review waiver needs the unlanded domain workspace")
        try:
            parents = _review_parents(folder)
        except (run_common.Problem, OSError) as exc:
            raise Problem(recordable(root, str(exc))[:400]) from exc
        note = {"status": "waived", "domain": args.run, "generation": entry.get("generation") or 0,
                "head": parents, "by": who(), "at": now(),
                "reason": recordable(root, args.reason.strip())}
        queue_state.update_entry(entry, reviewNote=note)
        log(root, "review-waived", entry["name"], domainRun=args.run, why=note["reason"], head=note["head"])
    print(json.dumps({"reviewNote": note, "next": f"brief_queue.py next --finished {args.run}"}))


def cli_next(root: Path, args: argparse.Namespace):
    global NEXT_ARGV
    NEXT_ARGV = [*(["--root", str(args.root)] if args.root else []), "next"]
    if args.poll:
        NEXT_ARGV.append("--poll")
    if args.hold_before_domain:
        NEXT_ARGV.append("--hold-before-domain")
    report = cmd_next(root, args.finished, wait=0 if args.poll else None, hold_before_domain=args.hold_before_domain)
    print(json.dumps(report, indent=1))
    if report.get("refused") or report.get("busy") is not None:
        return 1  # nothing was recorded and no step was taken: not a handover that went through


def cli_report(root: Path, args: argparse.Namespace):
    if args.interventions:
        import operation_events
        clients = []
        for specification in args.client_outcomes:
            run, separator, name = specification.partition("=")
            scoped = bool(separator) and not Path(specification).is_file()
            try:
                doc = json.loads(Path(name if scoped else specification).read_bytes())
                if not isinstance(doc, dict):
                    doc = {}
            except (OSError, ValueError):
                doc = {}
            clients.append({**doc, "run": run} if scoped else doc)
        result = operation_events.report(queue_state.journal_rows(watcher_root(root)), clients, args.since, args.until)
        from factory.landing.writer_workspace import configured
        if not clients and (authority:=configured(root)):
            from factory.briefs import writer_attention
            result=writer_attention.recalled(authority,args.since,args.until) or result
        print(json.dumps(result, indent=2))
        return
    if args.sessions or args.session or (args.url and not args.url.lower().startswith(("http:", "https:"))):
        return cli_session_report(root, args)
    if args.url:
        return cli_project_report(root, args)
    if args.revision:
        raise Problem("--revision needs the PR URL")
    rows = cmd_report(root)
    if args.json:
        print(json.dumps(rows, indent=1))
    else:
        for r in rows:
            runs = "; ".join(f"{x['kind']} {x['run']} {x['state']}, {x['legs']} leg(s)"
                             + (f", landed {str(x['landed'])[:12]}" if x["landed"] else "") for x in r["runs"]) or "not started"
            print(f"- {r['name']} [{r['state']}]: {runs}" + (f"; ended {r['ended']}" if r.get("ended") else ""))


COMMAND_HANDLERS = {
    "preparation": lambda root, args: early_dispatch.cli(sys.modules[__name__], root, args),
    "add": cli_add,
    "classify": cli_classify,
    "code": cli_code,
    "defaults": cli_defaults,
    "hold": cli_hold,
    "intake": lambda root, args: brief_intake.cli(sys.modules[__name__], root, args),
    "list": cli_status,
    "machine": cli_machine,
    "move": cli_move,
    "next": cli_next,
    "waive-review": cli_waive_review,
    "project-job": cli_project_inputs,
    "project-register": cli_project_register,
    "project-publish": cli_project_publish,
    "project-setup": cli_project_inputs,
    "release": cli_release,
    "archive": cli_archive,
    "remove": cli_remove,
    "report": cli_report,
    "resume": cli_resume,
    "routing-report": cli_routing_report,
    "set": cli_set,
    "status": cli_status,
    "watch": cli_watch,
}


def queue_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)
    early_dispatch.parser(sub)
    brief_intake.parser(sub)

    def where(p):
        g = p.add_mutually_exclusive_group()
        g.add_argument("--first", action="store_true")
        g.add_argument("--after")
        g.add_argument("--before")
        return p

    a = where(sub.add_parser("add", help="put a brief on the queue"))
    a.add_argument("brief")
    a.add_argument("--name")
    a.add_argument("--no-setup", action="store_true")
    a.add_argument("--no-review", action="store_true")
    a.add_argument("settings", nargs="*", metavar="KEY=VALUE")
    summary = sub.add_parser("routing-report", help="count the qualified records of one revision-bound submission")
    summary.add_argument("submission", type=Path)
    route = sub.add_parser("classify", help="freeze source routing for an ordered list of comparisons, or one")
    route.add_argument("pins", help="JSON array with url, before and after for every input position")
    route.add_argument("--isolated", action="store_true", help="run the classifier without access to the checkout or network")
    route.add_argument("--output", type=Path, help="save the immutable routing record")
    register = sub.add_parser("project-register", help="register the owning as-briefed domain's pinned comparisons without child entries")
    register.add_argument("request", type=Path, help="the completed setup request in brief comparison order")
    register.add_argument("--part", action="store_true",
                          help="the setup serves several briefs: register the cases of this brief's index and name the others")
    register.add_argument("--json", action="store_true")
    prep = sub.add_parser("project-setup", help="write the project worker's verified input handoff")
    prep.add_argument("url")
    prep.add_argument("--revision")
    job = sub.add_parser("project-job", help="prepare the registered project's verification job manifest")
    job.add_argument("url")
    job.add_argument("--revision")
    publication = sub.add_parser("project-publish", help="render the review from the registered plan and collected receipts")
    publication.add_argument("url")
    publication.add_argument("--revision")
    publication.add_argument("--stage", action="store_true",
                             help="qualify this private prepared case against canonical collector receipts")
    for c in ("list", "status"):
        view = sub.add_parser(c, help="the queue or a submitted PR")
        view.add_argument("url", nargs="?")
        view.add_argument("--revision")
        view.add_argument("--json", action="store_true")
        view.add_argument("--archived", action="store_true", help="show archived dead letters only")
    archive = sub.add_parser("archive", help="archive policy-held dead letters in one transaction")
    archive.add_argument("--entry", action="append", nargs=3, required=True, metavar=("NAME", "OUTCOME", "REASON"),
                         help="repeat for each entry, choosing from " + ", ".join(dead_letter.OUTCOMES))
    archive.add_argument("--dry-run", action="store_true")
    m = where(sub.add_parser("move", help="move a brief"))
    m.add_argument("name")
    remove = sub.add_parser("remove", help="take a brief off the queue")
    remove.add_argument("name")
    s = sub.add_parser("set", help="change a brief's settings")
    s.add_argument("name")
    s.add_argument("--reason", help="why the setting changed (recorded in durable brief changelog and queue log)")
    s.add_argument("--expected", help="expected predecessor definitionSha256 or revision for a durable brief")
    s.add_argument("settings", nargs="+", metavar="KEY=VALUE")
    d = sub.add_parser("defaults", help="print or change the defaults")
    d.add_argument("settings", nargs="*", metavar="KEY=VALUE")
    d.add_argument("--last-session")
    d.add_argument("--last-session-client", help="the client of --last-session (default: the defaults' client)")
    d.add_argument("--last-review-session")
    d.add_argument("--last-review-session-client", help="the client of --last-review-session (default: agy)")
    d.add_argument("--kind", help=f"the kind whose settings KEY=VALUE changes, in {KINDS} (and the kind --last-session is "
                                  "the last session of); KEY= takes a setting off the kind")
    d.add_argument("--new", action="store_true", help="with --kind: define a kind of brief the file does not have yet")
    code = sub.add_parser("code", help="the digest of the queue's own code in this checkout, which `next` hands over by")
    code.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    watch = sub.add_parser("watch", help="block until the queue has something to say: a job that returned, a preparation that "
                                         "moved, a phase that ended and is not landed. For a background task")
    watch.add_argument("--timeout", type=float, default=3300.0, help="seconds to watch at most (exit 3 when nothing happened)")
    watch.add_argument("--interval", type=float, default=WATCH_LOOK, help="seconds between two looks")
    next_ = sub.add_parser("next", help="the handover: every step that is due")
    waive = sub.add_parser("waive-review", help="record a watcher waiver for a pending review launch")
    waive.add_argument("run", help="the exact stopped domain run")
    waive.add_argument("--reason", required=True)
    next_.add_argument("--poll", action="store_true", help="return immediately when another handover is active")
    next_.add_argument("--hold-before-domain", action="store_true",
                       help="land what is due, a prepared setup included, and hold the queue instead of starting a domain run")
    next_.add_argument("--finished", nargs="?", const=True, default=False, metavar="RUN",
                       help="the run that had stopped has finished; RUN names it")
    machine = sub.add_parser("machine", help="show or change what agent sessions and verification jobs may use of this machine together")
    machine.add_argument("limits", nargs="*", metavar="LIMIT=N")
    view = sub.add_parser("report", help="reopen a project review (URL), list the queue's runs, or say which sessions worked "
                                         "a brief (NAME) and which briefs a session worked (--session ID, --sessions)")
    view.add_argument("url", nargs="?", metavar="URL_OR_NAME", help="a pull request's URL: its review; a brief's name: every session that worked it, in order")
    view.add_argument("--revision")
    view.add_argument("--json", action="store_true")
    view.add_argument("--sessions", action="store_true", help="every session on record, with the briefs and phases it worked")
    view.add_argument("--interventions", action="store_true", help="count identified queue and normalized client observations")
    view.add_argument("--client-outcomes", action="append", default=[], metavar="[RUN=]FILE", help="session tool outcomes with a recorded or explicit run")
    view.add_argument("--until", metavar="WHEN", help="last event time in an intervention report")
    view.add_argument("--session", metavar="ID", help="one session, by its id or the beginning of it")
    view.add_argument("--since", metavar="WHEN", help="with NAME, --session or --sessions: only what ran at or after this date or time (2026-12-02)")
    hold = sub.add_parser("hold", help="land what finishes, start nothing until `resume`; with --after, once a brief has landed; "
                                       "with NAME, take one brief out of turn")
    hold.add_argument("name", nargs="?", help="a brief with no phase running: it keeps its runs and its place until `release NAME`")
    hold.add_argument("--after", action="extend", nargs="+", default=[], metavar="NAME",
                      help="hold the queue once these briefs have landed. They may be running")
    hold.add_argument("--finish-setup", action="extend", nargs="+", default=[], metavar="NAME",
                      help="let the early setup of these briefs, which is under way, finish under the hold")
    hold.add_argument("--reason", default="")
    hold.add_argument("--policy", help="with NAME: the entry is set aside by a policy "
                                       "(provider-filter-stop: a provider's filter stopped its run; it is neither retried nor rerouted)")
    release = sub.add_parser("release", help="put a brief that was set aside back where it was")
    release.add_argument("name")
    release.add_argument("--end-review", action="store_true",
                         help="only a person: end its review, which a provider's filter stopped, after the rounds that it finished")
    release.add_argument("--reason", default="", help="why the review ends there, for the record")
    release.add_argument("--dry-run", action="store_true", help="with --end-review: show what would happen and change nothing")
    sub.add_parser("resume", help="end a hold, or withdraw a planned one")
    for command in ("status", "report", "project-setup", "project-job", "project-publish"):
        sub.choices[command].add_argument("--assessment", help="select a recorded reassessment of the pinned pair")
    return ap


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    args = queue_parser().parse_args(argv)
    root = (args.root or root).resolve()
    try:
        result = COMMAND_HANDLERS[args.command](root, args)
    except (Problem, ValueError) as e:
        print(f"brief_queue.py: {e}", file=sys.stderr)
        return 1
    return 0 if result is None else result


def command() -> int:
    """This file as the command `brief_queue.py`."""
    global AS_COMMAND
    AS_COMMAND = True
    if sys.argv[1:2] == ["intake"]:
        with contextlib.suppress(ImportError):  # a copy without the recorder works all the same
            sys.path.append(str(REPO / "engine/python"))
            import factory_launch
            factory_launch.join(REPO)
    return main()
