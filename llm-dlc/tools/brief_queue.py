#!/usr/bin/env python3
"""The brief queue: the briefs a watcher runs one after the other, each as a single-agent run (single_run.py), with
a setup phase before it by default (.claude/skills/orchestrate-run/queue.md).

Until 2026-11-23 a watcher kept its queue as prose in its own memory, and the user sent the same message with each
brief: the path, copy it into llm-dlc/loops/, Astra at max effort in the same session, the two prompts, start it
after the current run. The queue is now data any session reads, the message is the defaults below, and the handover
between two briefs is one command.

  llm-dlc/loop-summaries/queue.json   the queue as it stands (gitignored: it changes too often to commit)
  llm-dlc/loops/queue-journal/        every change to it, one JSON line each, a file a line (DAY/TIME-DIGEST.json, so
                                      that two sessions' lines never conflict), committed with the queue's own commits;
                                      the lines before 2026-12-07 are in llm-dlc/loops/queue.jsonl, frozen. Read the
                                      whole log with queue_state.journal_rows (`queue_history.py --root .`)
  briefs/inbox/manual/               interactive review with /intake-brief
  briefs/inbox/auto/                 submissions explicitly delegated to the watcher
  ~/code/scripts/analysis/queue/     legacy inbox, imported on next only with BRIEF_QUEUE_INBOX set

Commands (python3 llm-dlc/tools/brief_queue.py COMMAND ...):
  preparation [--concurrency N] [--ahead N] [--pause|--resume] [--preview]
                                forecast or configure advance preparation of briefs marked earlySetup=yes

  add BRIEF [--name NAME] [--first | --after NAME | --before NAME] [--no-setup] [--no-review] [--generate] [KEY=VALUE ...]
        put a brief on the queue: its copy goes into llm-dlc/loops/ unchanged and is committed. KEY=VALUE overrides a
        default for this brief alone (the keys of DEFAULTS), as does a front-matter block at the brief's top
        (`---`, `queue.KEY: VALUE` lines, `---`). A list of pull requests instead of a brief (a file whose every
        line is a GitHub pull request's link, or any file with --generate) is a generation entry: a brief author
        writes its brief (single_run.py generate) into llm-dlc/loops/NAME-brief.md; once it is landed and names
        every pull request, its copy goes beside the list (~/code/scripts/analysis/NAME-brief.md) and is queued as
        the brief NAME-brief, a brief of the user's like any other: setup phase, notes, domain run. It goes right
        after its list (generatedBrief=next, the default), so each list is generated, set up and proved before the
        next list starts; generatedBrief=end puts it at the end of the queue instead. With --generate and
        generateKind=product-planning the file is any other handoff (research notes, a product question): a planner
        on the same model writes the brief, in a session of its own kind, and the brief is queued as product work.
  intake list | show NAME       submissions, admitted plans, execution and time evidence
  intake preview FILE           review before --confirm PREVIEW or explicit auto assessment
  intake update NAME            review a change before start, or future review settings and holdAfter on a stopped domain
  intake resume NAME            complete an interrupted publication of an approved plan
  inbox                         import the explicit legacy inbox
  list | status                 the queue, the run under way, and what `next` would do; `status --json` as data
  move NAME (--first | --after NAME | --before NAME)
                                move a brief still waiting, or a Proof Workflow entry that has started while none of
                                its phases is running (its records and steps go with it); it commits its line of the
                                log, and says why when it cannot move an entry
  archive --entry NAME OUTCOME REASON [--entry ...] [--dry-run]
                                retire sealed or policy-held dead letters from the attention list
  list --archived [--json]      inspect archived entries with their original blockers and decisions
  remove NAME                   take a brief off the queue or out of its dead-letter list (not one whose run is under
                                way); `--generation G` (and `--run RUN`) withdraws an exact Proof Workflow generation
  reopen NAME --generation G [--dry-run]
                                return a withdrawn generation with its records and whatever of it had landed, its
                                setup included, without running again what landed: to the dead-letter list when its
                                blocker still stands (held, when its batch is), else to the queue at its place. Its
                                history keeps the withdrawal and the reopening. A person's call; --dry-run is anyone's
  blocked [--json]              the entries with a named blocker now, which the next `next` sets aside; reads only
  release NAME | --batch ID     end a dead-lettered entry's hold and ask its blocker again (one that can only be found
                                by trying is tried); --batch ends the hold of a submitted batch, a person's call
  reassess NAME KEY [--audit]   for an entry whose routing was frozen: classify the same pull request at the same
                                revisions again under a new key (`prove URL --reassess KEY --revision SHA`). The
                                frozen decision and its entry are kept; the new decision is recorded beside it
  unblocked BRIEF [--json]      for a brief that names the dead-lettered entries it aims to unblock (the setting
                                `aimsToUnblock`): whether each was unblocked, and by which commit
  set NAME proofMode=single-parent|two-pr-fork|as-briefed
                                choose who owns its domain proofs. A staged round keeps its choice.
  set NAME KEY=VALUE ...        change a brief's settings; `run=RUN` makes the queue follow another run (a fresh
                                session started by hand after a client refused the old one, say); `generatorRun=none`
                                gives back to the queue an entry that waits for the run that submitted it
  defaults [KEY=VALUE ...] [--last-session ID [--last-session-client CLIENT]] [--last-generate-session ID]
           [--last-review-session ID [--last-review-session-client CLIENT]]
                                print or change the queue's defaults; --last-session names the session `previous`
                                continues for that client (the defaults' client unless named) when the queue has
                                started no domain run of it yet; `previous` is kept per client, so a Codex brief never
                                continues a Claude session or the reverse; --last-generate-session the brief author's,
                                and --last-review-session the pre-landing fixer's, each kept apart from the others
  defaults --kind KIND [--new] KEY=VALUE ...
        change what a brief of a kind, or a phase of the Proof Workflow, is started with when nothing is given with
        its entry: the kinds' settings, kept beside their texts in llm-dlc/loops/brief-kinds.json (`pull-requests`,
        `product`, `proof-generate`, `proof-setup`, `proof-domain`; --new defines another kind of brief). The change
        is checked (the client, the model and the effort must go together, the template must be there), logged and
        committed with the file. `KEY=` takes a setting off the kind. An entry resolves its own settings first, then
        its kind's, then the queue's defaults; one queued before the file existed has no kind's settings. `defaults`
        alone prints every kind with what an entry of it resolves to. `session=previous` is the last session of the
        same kind and client (`--last-session ID --kind KIND` tells one by hand). Refused from inside a run.
        `agents=N` is a kind's count of agents, kept beside its settings (built on 2026-12-04 and switched off: no
        kind has one, and absent is 1, one brief at a time as always). With N above 1 the queue has up to N briefs
        of the kind at work at once: the first in the queue's workspace and the kind's own session, each further one
        in a jj workspace of its own and a session forked from that one (FORKING_CLIENTS: refused for a client that
        cannot fork, and for a phase of the Proof Workflow). `agents=` takes the count off.
  next [--finished [RUN]]       the handover. It does every step that is due, in order, and records each, so that it
        can be run again after a failure or a crash and carries on where it stopped: bring the inbox in; for a list
        of pull requests at the head, start its generation run, and when that has finished, land it, check that the
        brief accounts for every pull request, put its copy beside the list, queue that copy (next or at the end) and
        checkpoint develop; for the brief at the head, move the workspace onto the line and start its setup run; when that has finished, land it, put its
        notes into both copies of the brief and commit; move the workspace onto the line again and start the domain
        run; when that has finished, if `review` is configured (default for `product` briefs: persistent Gemini Neon
        xhigh fixer, 1 cycle), start the pre-landing review run in the same workspace. A failed launch stays
        pending for another named --finished or a watcher waiver (waive-review RUN --reason TEXT). If the
        reviewer changes work beyond notes or generated traces, give the original domain session one final
        cycle. A failed final pass warns. Land the clean workspace once, mirror `## Review & Fixer Notes` back to
        the external brief if one exists, checkpoint develop, clear what is safe to clear, and go on to the next
        brief. A run that has stopped is taken as finished only with --finished: one stopped to wait on its jobs is
        continued with `single_run.py jobs` and `start`, not handed over. It never promotes `main` and never runs the
        default tests: both are the user's to decide, and it says so when a brief is done. When several briefs of a
        kind are at work (a kind's `agents`), --finished speaks for the only run that has stopped, and `--finished
        RUN` says which when more than one has: landing stays one at a time, in the order the runs are named.
        Before it dispatches anything, in either queue mode and held or not, it settles as reported each Proof
        Workflow entry that has not started and whose review is landed and reported (see `reconcile`). An entry that
        a `prove` from inside a run submitted names that run (`generatorRun`), and nothing is started for it while
        the run has not landed. A domain start that continues a session measures its context first (the settings
        `handover` and `handoverCompactAt`). On a line with an unresolved conflict `next` records nothing and takes
        no step: it prints why, with the files, and exits 1.
        When a landing it made changed the queue's own code in its checkout, it takes no further step itself: the
        same process becomes the landed code and does the rest, in one report (`handover`), with a line of the log.
        A handover it cannot make (code that is not committed, or does not start) is said (`handoverRefused`) and
        the call goes on as it is.
        One `next` works at a time, under the handover's lock, and not under the queue's: while it lands, `add`,
        `set`, `move`, `remove` and `hold` finish at once, and what they changed is brought together with what it
        did when it saves (queue_merge.py). A second `next` meanwhile reports who is at work (`busy`) and does
        nothing. For the Proof Workflow (`assembly`), it lands by itself each phase whose run ended by itself with
        none of its jobs outstanding, continues one whose jobs are back, sets an entry with a named blocker aside in
        the dead-letter list (`list` shows it) and goes on to what is behind it, and after each landing asks every
        entry of that list again: one the line has unblocked returns to its place, with the commit named (`unblocked`).
        What takes judgment is reported and left: `attention` (a run that did not end by itself), `refusedLandings`.
  code                          the digest of the queue's own code in this checkout, which `next` hands over by
  reconcile [--dry-run] [--json]
        every Proof Workflow entry by name, pull request and assessment, with the report that is landed for it or
        its next step or blocker; and, as `next` does before it dispatches anything, each entry that has not started
        and whose review is on the watcher's landed line in state `reported`, for the same pull request, parent,
        landed commit and assessment, is settled as reported without a run. --dry-run changes nothing and may be run
        from any workspace: it reads the queue and the landed line, and writes neither
  hold [--reason TEXT]          hold the queue: `next` still lands, checkpoints and clears what has finished, but
                                starts no run (no generation, setup or domain run) until `resume`; for a pause
                                between briefs, such as work by hand on the code the next run will start from
  hold NAME --policy provider-filter-stop --reason TEXT
                                set an entry aside by a policy, not by a blocker a fix lifts: a provider's filter
                                stopped its run. It is neither retried nor rerouted, its round is sealed with it
                                `held-by-policy`, and a proving session it was a turn of is closed (proving.py)
  hold NAME [--reason TEXT]     hold one entry in the dead-letter list whatever the line does; an entry of the queue
                                with no phase running goes there, held. `hold --batch ID --reason TEXT` holds every
                                dead-lettered entry of a submitted batch (llm-dlc/loops/dead-letter-holds.json)
  watch [--timeout S]           block until the queue has something to say (a look every 30 s polls the dispatcher,
                                as `single_run.py wait` does): what was landed, started, sealed or set aside, and each
                                phase that has ended and is not landed, once. Exit 3 when nothing happened in time
  resume                        end a hold: the next `next` starts what is due. A brief with holdAfter=yes holds the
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
  rules BRIEF ...               what each written brief shows of the four rules a brief author is given for each case
                                (llm-dlc/loops/brief-generation-template.md): the cases with a `Variation` row and
                                those without, the `Remaining defect` rows, and the cases whose words leave an order
                                open. A count, which `next` also gives for a generated brief when it queues it: it
                                refuses nothing, and whether a row keeps its rule takes reading the case
  delegate FILE                 stage a round of proofs for the brief whose run calls it (round_handoff.py, rounds.py):
                                the declaration is validated and written into this checkout, for the run to commit.
                                Nothing of it runs until the run's phase has landed and the watcher has said
                                `await-round`. `delegate --withdraw PARENT ROUND --reason TEXT` takes a staged round
                                back (the watcher's or a person's)
  rounds [PARENT] [--json]      every brief with a round on record: its phase, what is out with each position, since
                                when it waits, and what may be done next. `rounds abandon PARENT --reason TEXT` closes
                                a brief whose round is out (the watcher's or a person's). `rounds project PARENT` and
                                `rounds project --batch ID` read what a brief's run, or a batch, submitted before
                                rounds existed as a family would hold it, and write nothing
  families park KEY --until landed:NAME|word [--reason TEXT] | families unpark KEY
                                keep a family out of turn until the entry NAME is done, or until a word; its entries
                                stay in the queue and move. `families set KEY members.PHASE.FIELD=VALUE` says what
                                the family's delegated cases are started with (round_handoff.member_settings)
  families [--json]             whom the queue works for (families.py): the active family and why its turn began, and
                                each other family with its place, how its entries stand and why it waits.
                                `families next KEY` asks for the next turn that is given, `families set KEY
                                projectShare=N` changes a family's own setting (both the watcher's or a person's), and
                                `families costs KEY` adds up what its evaluator phases and cases cost

Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
from datetime import datetime, timezone
from types import SimpleNamespace
import fcntl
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

import conductor
import brief_batch
import brief_records
import brief_inbox
import brief_intake
import early_setup
import early_dispatch
import batch_queue
import batch_commands
import batch_rollout
import dead_letter
import durable_brief
import queue_blockers
import families
import final_review
import landing
import machine_budget
import project_pr
import project_routing
import project_submission
import proof_line
import proving
import round_handoff
import rounds
import run_common
import queue_settings
from queue_settings import (AGENTS, BY_KIND, DEFAULTS, FORKING_CLIENTS, HANDOVER, KINDS, KINDS_SCHEMA, KIND_KEYS,
                            KIND_PROMPT, LOOPS, PHASE_KEYS, PROMPT_TEMPLATE, PROOF_KINDS, Problem, SETTINGS_BY, name_for, placed,
                            TEXT_KEYS, TEXT_MAX, agents_of, brief_kinds, checked, checked_agents, checked_kind,
                            effective, kind_of, kind_settings, load_kinds, resolved, settings)
from handover_policy import handover_decision
from phase_rules import run_end, setup_owes, without_homes
import queue_dispatch
import queue_lock as locks
import queue_state
import session_record
import single_run

REPO = Path(__file__).resolve().parents[2]
from queue_state import QUEUE, Landed, last_kind_of, read, watcher_root
LOG = project_pr.SUBMISSION_LOG  # llm-dlc/loops/queue-journal, what a queue commit names; a landing reads it too
SELF_COMMISSION = re.compile(r"brief_queue\.py\s+add\b|/orchestrate-run\b|single_run\.py\s+start\b")
STEPS_GENERATE = ("generate-start", "generate-land", "brief")  # then the brief is queued (generatedBrief)
STEPS_SETUP = ("setup-start", "setup-land", "notes")
# A pull request as a list of them names it: a GitHub URL, which `add` reads to tell a list from a brief and the
# `brief` step to check that the brief accounts for each one.
from project_pr import PULL
import earlier_work
import fork_record
import worker_view
STEPS_DOMAIN = ("domain-start", "domain-land", "checkpoint", "cleanup")
ORDER = ("first", "after", "before")


def previous_session(data: dict, client: str, kind: str | None = None) -> str | None:
    sid = queue_state.previous_domain(data, client, kind)
    if sid and queue_state.flag_of(data, sid):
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


def inbox() -> Path:
    return Path(os.environ.get("BRIEF_QUEUE_INBOX") or "~/code/scripts/analysis/queue").expanduser()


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
# what it did (queue_merge.py). A command that has to wait for either lock says who holds it, since when and for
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
    with queue_lock(root, what):
        queue_state.recover_audit(root)
        data = read(root)
        before = copy.deepcopy(data)
        with queue_state.collecting() as events:
            yield data
            preparing = early_setup.relevant(before) or early_setup.relevant(data)
            if preparing:
                early_setup.reconcile(root, data)
                revoke_before_save(root, before, data)
            queue_state.write(root, data, before=before, events=events)
            if preparing:
                write_gate(root, data)


class Working(queue_state.Working):
    def __init__(self, root: Path):
        super().__init__(root, lock=queue_lock, reader=read,
                         before_write=revoke_before_save, after_write=refresh_gate_after_save)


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


def inbox_briefs(folder: Path) -> list[Path]:
    """The inbox's briefs in the order they were put there: by the time of the file itself (a link's own time, not
    its target's), then by name. Until 2026-11-24 they went by name alone, and a later brief whose name sorted first
    jumped ahead."""
    return sorted(folder.glob("*.md"), key=lambda p: (p.lstat().st_mtime, p.name))


def recordable(root: Path, value):
    """VALUE (a text, or a record's nested fields) as the queue commits it: a path inside the checkout relative to
    it and any other path under the user's home with `~` (run_common.portable). Every text the queue takes from a
    command's own words goes through here on its way into the log, a blocker, an event, a round's record or a
    commit message, so that none of them names this machine's home."""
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
    from writer_workspace import configured, generated_subject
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


# A step's failure that says nothing of its entry: the line's own (the remote refused the checkpoint). The dispatcher
# asks such a step again where it is, and sets no entry aside for it (proof_line.admit).
LINE_LEVEL = ("the develop checkpoint was refused",)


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
        parsed = durable_brief.parse(text, strict=True)
        out = durable_brief.extract_flat_settings(parsed["definition"])
        fam = (parsed["definition"]["identity"].get("family") or {})
        if isinstance(fam, dict) and fam.get("key"):
            out["family"] = fam["key"]
        return out
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        k = re.match(r"\s*queue\.([A-Za-z]+)\s*:\s*(.*?)\s*$", line)
        if k:
            out[k.group(1)] = k.group(2)
    return out


def queue_defaults_for_display(data):
    """Per-brief permission cannot be configured as a queue default."""
    return {k: v for k, v in {**DEFAULTS, **data["defaults"]}.items() if k not in ("earlySetup", "ending")}


def ran_with(entry: dict, s: dict, base: dict, origin: dict, phase: str) -> dict:
    """What a run's record names of the settings it was started with (PHASE_KEYS): the entry, the phase, the kind (a
    Proof Workflow phase's own), and each setting with where it came from. S is what the run is started with and BASE
    what the entry resolves to (`resolved`): where they differ, the dispatcher set it (a project phase's session)."""
    kind = f"proof-{phase}" if entry.get("project") else s["kind"]
    durable = entry.get("durableBrief") if isinstance(entry.get("durableBrief"), dict) else None
    record = {"entry": entry["name"], "phase": phase, "kind": kind,
              **({"watcherLanding": True} if phase in ("domain", "review") and not entry.get("project")
                 and s.get("review", "none") != "none" else {}),
              "settings": {k: s.get(k, base.get(k)) for k in PHASE_KEYS[phase]},
              "from": {k: origin.get(k, "built-in") if s.get(k, base.get(k)) == base.get(k) else "dispatcher" for k in PHASE_KEYS[phase]},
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


# -- several agents of one kind (FORKING_CLIENTS above; switched off while no kind has a count)

def lane(data: dict) -> list[dict]:
    """The entries a `next` may have at work at once, in the queue's order. The first entry that is not done, always:
    with nothing more, the queue as it always was. Behind it, every entry that is at work as a further agent already
    (it keeps being served whatever the count is now), and then, while the head's kind has a count above 1 and the
    count is not reached, the entries that follow it, as long as each is a brief of the same kind, queued under the
    kinds' settings, with no generation phase (the brief author's session is one) and a client that can fork. The
    first entry that is not such a brief ends the lane: no entry is passed that has not started."""
    live = [e for e in data["entries"] if e["state"] not in ("done", "removed")]
    # The head is the first entry of the family the queue works for now, without a brief that waits for the round it
    # delegated (families.scope). With no selection on record that is the first unfinished entry, as it always was.
    mine = families.scope(data)
    if not mine:
        return []
    head = mine[0]
    live = live[live.index(head):]
    # A further agent whose brief waits for the round it delegated holds no session: it is not in the lane, and is
    # back in it, for its return, when the round has settled.
    out = [head] + [e for e in live[1:] if e.get("agent") and not families.waiting_parent(e)]
    if head.get("project") or head.get("wholeBrief") or head.get(SETTINGS_BY) != "kind":
        return out
    if families.keepers(data, sys.modules[__name__]):
        return out   # a brief holds the queue after it: no further agent is started beside it, or past it
    kind = effective(data, head)["kind"]
    count = agents_of(data, kind)
    for e in live[1:]:
        if len(out) >= count:
            break
        if e in out or families.waiting_parent(e):
            continue
        if early_setup.enabled(e) or e.get("preparation"):
            break
        s = effective(data, e) if not e.get("project") and not e.get("wholeBrief") and e.get(SETTINGS_BY) == "kind" else None
        if s is None or s["kind"] != kind or s["generate"] != "none" or s["client"] not in FORKING_CLIENTS:
            break
        # One family is active at a time: a further agent works within the head's family. A brief with no family of
        # its own joins it when it starts (as_agent); one that was given another family waits for that family's turn.
        if families.active(data) and families.key_of(e) != families.key_of(head) and isinstance(e.get("family"), dict):
            break
        out.append(e)
    return [e for e in live if e in out]


def _watcher_landing_active(root: Path, entry: dict) -> bool:
    """Whether an entry's active, unlanded domain run froze watcherLanding=True (so review-start stays required)."""
    domain = (entry.get("runs") or {}).get("domain")
    if (not domain or entry.get("project") or entry.get("state") not in ("domain", "review", "final")
            or "domain-land" in entry.get("done", ())):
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


def due_run(root: Path, data: dict, entry: dict) -> tuple[str | None, str | None]:
    """The run of the phase an entry is in the middle of (started, not landed), and how it stands; (None, None) else."""
    due = next((n for n in _entry_steps(root, entry, effective(data, entry))
                if n not in entry["done"]), None)
    if not due:
        return None, None
    if due in ("review-start", "final-start"):
        run = (entry.get("runs") or {}).get("domain" if due == "review-start" else "review")
        return run, run_state(root, run) if run else None
    if not due.endswith("-land"):
        return None, None
    phase = due.split("-")[0]
    if phase == "domain" and (entry.get("runs") or {}).get("review"):
        run = entry["runs"].get("final") or entry["runs"]["review"]
        return run, run_state(root, run) if run else None
    run = (entry.get("runs") or {}).get(phase)
    return run, run_state(root, run) if run else None


def finished_entry(root: Path, data: dict, working: list[dict], named: str | None) -> str:
    """Which entry `next --finished` speaks for. With one entry at work, that one, as always. With several, the one
    whose run is named (`next --finished RUN`), or the only one whose run has stopped; two stopped runs must be told
    apart by a person or the watcher, since a stopped run may only be waiting on its jobs. Landing stays one at a
    time, in the order the runs are said to have finished."""
    if named:
        for e in working:
            if named == e["name"] or named in (e.get("runs") or {}).values():
                return e["name"]
        raise Problem(f"no run {named} among the entries at work ({', '.join(e['name'] for e in working)}): "
                      f"`brief_queue.py report` lists each entry's runs")
    if len(working) == 1:
        return working[0]["name"]
    stopped = [(e["name"], run) for e in working for run, state in [due_run(root, data, e)] if state == "stopped"]
    if len(stopped) > 1:
        raise Problem(f"{len(stopped)} runs have stopped ({', '.join(run for _, run in stopped)}): say which has finished, "
                      f"`brief_queue.py next --finished RUN`. Landing stays one at a time, in the order you name them; a run "
                      f"that only waits on its jobs is continued, not handed over")
    return stopped[0][0] if stopped else working[0]["name"]


def agent_workspace(kind: str, name: str) -> str:
    """The jj workspace of a further agent: named for its kind and its entry, within what a workspace's name may be."""
    stem = re.sub(r"[^a-z0-9]+", "-", f"agent-{kind}-{name}".lower()).strip("-")[:40].strip("-")
    return f"{stem}-{proof_line.digest([kind, name])[:6]}"


def as_agent(data: dict, entry: dict, s: dict, working: list[dict]) -> dict:
    """ENTRY's settings as it works them. An entry that begins while another entry of the lane holds the queue's
    workspace becomes a further agent: it is marked (`agent`: its own workspace, beside whom, since when) and every
    phase of it runs in that workspace. With one entry in the lane nothing is marked and S is returned as it is."""
    mark = entry.get("agent")
    if not mark:
        if len(working) < 2 or entry.get("runs") or entry.get("done"):
            return s
        holder = next((e for e in working if e is not entry and not e.get("agent") and (e.get("runs") or e.get("done"))
                       and effective(data, e)["workspace"] == s["workspace"]), None)
        if holder is None:
            return s
        mark = {"workspace": agent_workspace(s["kind"], entry["name"]), "beside": holder["name"], "since": now()}
        queue_state.update_entry(entry, agent=mark)
        if families.active(data) and families.key_of(entry) != families.key_of(holder):
            families.assign(entry, families.key_of(holder), method=f"it began as a further agent beside {holder['name']}",
                            by="the queue", at=mark["since"])
    return {**s, "workspace": mark["workspace"]}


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
        view[name] = {**({"for": kind["for"]} if kind.get("for") else {}), "settings": kind["settings"],
                      **({AGENTS: kind[AGENTS]} if kind.get(AGENTS) else {})}
        if name not in PROOF_KINDS:
            s, origin = resolved(data, {"name": "-", "kind": name, "settings": {}, SETTINGS_BY: "kind"})
            view[name]["anEntryWithNoSettingsRunsWith"] = {k: f"{s[k]} ({origin[k]})" for k in KIND_KEYS if k != "generate"}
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
    count = over.pop(AGENTS, None)
    kind = kinds.setdefault(name, {"for": said or "", "settings": {}})
    before = dict(kind["settings"])
    merged = {k: v for k, v in {**before, **over}.items() if v != ""}
    checked_kind(name, merged, root=root)
    # The count of agents, beside the settings: `agents=N` sets it and `agents=` takes it off (1 again). It is held to
    # the client the kind's entries resolve to, when it is set and when the client is changed while it is above 1.
    agents_before = kind.get(AGENTS)
    if count is not None:
        if count != "" and not re.fullmatch(r"[1-9]\d{0,2}", count):
            raise Problem(f"the kind {name}: agents is a whole number, 1 or more")
        wanted = None if count in ("", "1") else int(count)
    else:
        wanted = agents_before
    client = {**DEFAULTS, **read(root)["defaults"], **merged}["client"]
    checked_agents(name, wanted, client)
    if (wanted or 1) > max(agents_before or 1, 1):
        # Several agents of a kind have run on stand-ins alone (2026-12-04): switching them on, or adding one, is a
        # person's decision, at their own terminal. Lowering the count, and every other setting, is the watcher's too.
        person_only(f"raising the kind {name}'s count of agents to {wanted}")
    kind.pop(AGENTS, None)
    if wanted:
        kind[AGENTS] = wanted
    kind["settings"] = merged
    if said is not None:
        kind["for"] = said
    document = json.loads(path.read_text())
    document["kinds"] = kinds
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(document, indent=1) + "\n")
    os.replace(tmp, path)
    return {"kind": name, "before": before, "settings": merged, **({"new": True} if new else {}),
            **({AGENTS: kind.get(AGENTS, 1), "agentsBefore": agents_before or 1} if count is not None else {})}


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


def workflow_name(entry: dict) -> str:
    return "Proof Workflow" if entry.get("project") or entry.get("brief") or entry.get("generatedBy") else "Brief Workflow"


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


# The four rules for each case that the generation template gives a brief author (VF-075), as far as a written brief
# shows them to a count: the two roles the rules name for a claim row, and the words that leave an order open. The
# count is for whoever compares the brief, and is never a verdict: whether a `Variation` row changes one input, and
# whether an order may stay open, takes reading the case.
VARIATION, REMAINING_DEFECT = "Variation", "Remaining defect"
CLAIM_ROW = re.compile(r"^\|[^|\n]*?\.\d+\s*·\s*([^|\n]+?)\s*\|", re.M)  # `| ID.N · Role |`, the handoff's format
ORDER_OPEN = re.compile(r"\b(?:either|any|no particular|arbitrary) order\b|\bas (?:a |an unordered )?sets?\b"
                        r"|\border[- ]insensitive\b|\b(?:regardless|irrespective) of (?:the |their )?order\b", re.I)


def case_rules(text: str) -> dict:
    """What a brief shows of the four case rules. Its cases are the sections with claim rows in the handoff's format:
    how many have a `Variation` row and which have none, how many `Remaining defect` rows there are, and which cases
    have words that leave an order open."""
    cases, variation, remaining, without, order_open = 0, 0, 0, [], []
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        roles = [role.lower() for role in CLAIM_ROW.findall(section)]
        if not roles:
            continue
        cases += 1
        name = re.split(r" [·—] ", section.splitlines()[0], maxsplit=1)[0].strip()
        if any(VARIATION.lower() in role for role in roles):
            variation += 1
        else:
            without.append(name)
        remaining += sum(REMAINING_DEFECT.lower() in role for role in roles)
        if ORDER_OPEN.search(section):
            order_open.append(name)
    return {"cases": cases, "variation": variation, "withoutVariation": without, "remainingDefect": remaining,
            "orderLeftOpen": order_open}


def rules_note(rules: dict) -> str:
    """The count of `case_rules` in a sentence, for a person."""
    if not rules["cases"]:
        return ("no section of it has claim rows in the handoff's format (`| ID.N · Role |`), so the four case rules "
                "could not be counted")

    def some(n: int, what: str) -> str:
        return f"{n} {what}" + ("" if n == 1 else "s")

    def named(names: list[str]) -> str:
        return ", ".join(names[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else "")
    note = f"a `{VARIATION}` row in {rules['variation']} of its {some(rules['cases'], 'case')}"
    if rules["withoutVariation"]:
        note += f" (none in {named(rules['withoutVariation'])})"
    note += f", {some(rules['remainingDefect'], f'`{REMAINING_DEFECT}` row')}"
    if rules["orderLeftOpen"]:
        note += (f", and words that leave an order open in {some(len(rules['orderLeftOpen']), 'case')} "
                 f"({named(rules['orderLeftOpen'])}), which is right only where a contract leaves the order unspecified")
    return note


# A line of a list of pull requests: the URL alone, or as a Markdown link, bulleted, numbered or bare.
PULL_LINE = re.compile(r"\s*(?:[-*+]|\d+[.)])?\s*(?:\[[^\]]*\]\(\s*<?|<)?" + PULL.pattern + r"[^\s)>]*>?\s*\)?\s*")


def is_pull_request_list(text: str) -> bool:
    """A list of pull requests, not a brief: every line with words on it is a pull request's link (a heading
    aside). A brief that mentions one in a sentence is a brief."""
    body = durable_brief.strip_for_body(text) if durable_brief.is_durable_text(text) else re.sub(r"\A---[ \t]*\n.*?\n---[ \t]*\n", "", text, flags=re.S)
    lines = [l for l in body.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    return bool(lines) and all(PULL_LINE.fullmatch(l) for l in lines)


def generation_defaults(text: str, over: dict, auto: tuple = ()) -> list[str]:
    """Apply the list inference shared by admission and read-only migration."""
    inferred = [k for k in auto if k in over]
    if over.get("generate") in (None, "auto") and is_pull_request_list(text):
        over["generate"] = single_run.GENERATE_MODEL
        if "generate" not in inferred:
            inferred.append("generate")
    elif over.get("generate") == "auto":
        over.pop("generate")
    return inferred


def make_entry(root: Path, data: dict, source: Path, name: str | None = None, where: str | None = None,
               other: str | None = None, over: dict | None = None, *, recover: bool = False, auto: tuple = (),
               reviewed_text: str | None = None) -> dict:
    """A brief's entry, or a list of pull requests' entry, put on the queue DATA (read under its lock): the file's
    copy is written into llm-dlc/loops/, and the caller logs the entry and commits the copy. AUTO names the settings
    of OVER that nobody gave (the caller filled them in): the entry's kind may settle them (`resolved`)."""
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
                        expected=edb.get("definitionSha256"),
                        actual=db_sha,
                    )
        pinned_flat = durable_brief.extract_flat_settings(durable_doc["definition"])
        cli_over = {k: v for k, v in (over or {}).items() if k != "family"}
        cli_family = (over or {}).get("family")
        pinned_family = db_ident.get("family")
        if isinstance(pinned_family, dict):
            pinned_family = pinned_family.get("key")
        if (any(pinned_flat.get(k) != v for k, v in cli_over.items())
                or (cli_family and cli_family != pinned_family)):
            durable_doc = durable_brief.amend(
                durable_doc,
                expected=db_sha,
                actor=who(),
                reason="Admission settings override via `brief_queue.py add`",
                kind="settings-change",
                settings_updates={**cli_over, **({"family": cli_family} if cli_family else {})},
                origin_label="cli",
                root=root if (root / LOOPS).is_dir() else None,
            )
            text = durable_doc["raw"]
            pinned_flat = durable_brief.extract_flat_settings(durable_doc["definition"])
        over = dict(pinned_flat)
        family = cli_family or pinned_family
        if name is None:
            name = durable_doc["definition"]["identity"].get("queueName") or db_id
        body_text = durable_doc["body"]
    else:
        over = {**front_matter(text), **(over or {})}
        family = over.pop("family", None)   # whom the brief is for (families.py): its own family unless one is named
        body_text = text
    if family:
        families.checked_key(family)
    auto = generation_defaults(text, over, auto)
    checked(over, root=None if durable_doc else (root if (root / LOOPS).is_dir() else None), source=str(source))
    _check_unflagged_session(data, over.get("session"), shown(source))
    _check_unflagged_session(data, over.get("reviewSession"), f"{shown(source)} reviewSession")
    generating = over.get("generate", "none") != "none"
    planning = generating and over.get("generateKind", DEFAULTS["generateKind"]) != "pull-requests"
    whole = over.get("proofMode") == brief_batch.MODE
    if generating and not planning and not (brief_batch.urls(body_text) if whole else pull_requests(body_text)):
        raise Problem(f"{shown(source)} names no GitHub pull request (https://github.com/OWNER/REPO/pull/N): a "
                      f"generation phase writes a brief from a list of them")
    copy = f"{LOOPS}/{source.name}"
    try:
        inside = source.relative_to(root.resolve())
    except ValueError:
        inside = None
    for e in dead_letter.everywhere(data):
        if Path(e["source"]).expanduser().resolve() == source and e["state"] != "removed":
            raise Problem(f"{shown(source)} is on the queue already, as {e['name']}"
                          + (" (in its dead-letter list)" if e.get(dead_letter.LIST) else ""))
    taken = {e["name"] for e in dead_letter.everywhere(data)}
    name = name or name_for(source, taken)
    if name in taken:
        raise Problem(f"a brief named {name} is on the queue already")
    single_run.Run(root, name if whole else name + "-setup")
    extra = {}
    if generating and not whole:
        try:
            single_run.Run(root, name + "-generate")
            single_run.Run(root, name + "-brief-setup")
        except single_run.Problem:
            raise Problem(f"{name} is too long for the names of its runs ({name}-brief-setup): give a shorter --name")
        # The brief the author writes, in the checkout, and its copy beside the list, which is queued as a brief of
        # the user's once it is written: its setup notes go there. Neither may exist yet.
        written, beside = f"{LOOPS}/{name}-brief.md", source.parent / f"{name}-brief.md"
        for path in (root / written, beside):
            if path.exists() and not recover:
                raise Problem(f"{shown(path)} exists: the brief generated from {shown(source)} would overwrite it. "
                              f"Give another --name")
        extra = {"brief": written, "beside": shown(beside), "pullRequests": [] if planning else pull_requests(body_text)}
    target = root / copy
    if reviewed_text is not None:
        # A preview runs the same checks in memory. Custody starts only on admission.
        if inside is None or durable_doc is None:
            raise Problem("reviewed input must be a durable brief in this checkout")
        copy = str(inside)
    elif inside is None:
        raw = source.read_bytes()
        if target.exists():
            if durable_doc is not None and durable_brief.is_durable_text(target.read_text()):
                existing_target = durable_brief.parse(target.read_text(), strict=True)
                if existing_target["definitionSha256"] != durable_doc["definitionSha256"]:
                    raise Problem(f"{copy} exists and differs from {shown(source)}: name the brief's file differently")
            elif (target.read_bytes() != raw if whole else target.read_text() != text):
                raise Problem(f"{copy} exists and differs from {shown(source)}: name the brief's file differently")
        target.parent.mkdir(parents=True, exist_ok=True)
        if whole:
            target.write_bytes(raw)
        elif durable_doc is not None:
            durable_brief.write_atomic(target, text)
        else:
            target.write_text(text)
    else:
        copy = str(inside)
        if durable_doc is not None and (root / copy).read_text() != text:
            durable_brief.write_atomic(root / copy, text)
    # What the brief is for decides the texts it gets when nothing names any (KIND_PROMPT): it proves pull requests
    # when it is a list of them or names any, and is product work otherwise. `kind=...` says so where this is wrong.
    kind = (over["kind"] if durable_doc is not None and over.get("kind") not in (None, "auto") else
            "pull-requests" if (generating and not planning) or (not planning and pull_requests(body_text)) else "product")
    warnings = [f"the brief tells whoever reads it to queue or start it ({where_}): an agent never queues its own brief, so say "
                f"that to the person, outside the brief" for where_ in self_commissioning(text)]
    entry = {**queue_state.new_entry(name), "source": shown(source), "copy": copy, "settings": over,
             "runs": {}, "added": now(), "kind": kind, **({"warnings": warnings} if warnings else {}), **extra,
             # Durable briefs pin their settings (`settingsBy: durable`); legacy briefs use kinds when present.
             **({SETTINGS_BY: "durable", "durableBrief": durable_brief.queue_metadata(durable_doc, copy_path=copy)}
                if durable_doc is not None
                else ({SETTINGS_BY: "kind"} if data.get("kinds") else {})),
             **({"auto": auto} if auto else {})}
    if early_setup.enabled(entry):
        queue_settings.validate_early_setup(effective(data, entry), entry)
    if family:
        families.assign(entry, family, method="named when it was queued", by=who(), at=now())
    from writer_workspace import configured
    if reviewed_text is None and (authority := configured(root)):
        import writer_runs
        queue_state.update_entry(entry,approvedBrief=writer_runs.freeze_entry(authority,root,entry,root / copy if durable_doc is not None else source))
    placed(data["entries"], entry, where, other)
    return entry


def queued(root: Path, entry: dict, where: str | None = None, other: str | None = None, why: str = "") -> None:
    """An entry just made, logged and its copy committed."""
    at = "at the head" if where == "first" else f"{where} {other}" if where else "at the end"
    over = entry["settings"]
    log(root, "add", entry["name"], source=entry["source"], copy=entry["copy"], settings=over, workflow=workflow_name(entry),
        **({"project": entry["project"], "queueFile": shown(root / QUEUE),
            "submission": entry.get("submission")} if entry.get("project") else {}),
        **({"position": where, "other": other} if where else {}),
        **({"brief": entry["brief"], "pullRequests": len(entry["pullRequests"])} if entry.get("brief") else {}),
        **({"generatedBy": entry["generatedBy"]} if entry.get("generatedBy") else {}),
        **({"generatorRun": entry["generatorRun"]} if entry.get("generatorRun") else {}),
        **({"family": entry["family"]} if entry.get("family") else {}),
        **({"kind": entry.get("kind"), SETTINGS_BY: entry[SETTINGS_BY], **({"auto": entry["auto"]} if entry.get("auto") else {})}
           if entry.get(SETTINGS_BY) else {}))
    if entry.get("brief") and planned(entry):
        commit(root, [entry["copy"], LOG], f"Queue a brief to be planned from a handoff: {entry['name']}",
               f"The handoff {entry['source']} is copied unchanged to {entry['copy']} and put on the brief queue "
               f"(llm-dlc/tools/brief_queue.py), {at}. A planner ({over['generate']}, generation of kind "
               f"{over['generateKind']}) writes its brief into {entry['brief']}, and that brief is then queued "
               + ("right after the handoff" if over.get("generatedBrief", DEFAULTS["generatedBrief"]) == "next"
                  else "at the end")
               + ", as product work, with a setup phase and a domain run as any other.")
    elif entry.get("brief"):
        commit(root, [entry["copy"], LOG, *entry.get("projectFiles", [])],
               f"Queue a brief to be generated from {len(entry['pullRequests'])} pull requests: {entry['name']}",
               f"The list of pull requests {entry['source']} is copied unchanged to {entry['copy']} and put on the brief "
               f"queue (llm-dlc/tools/brief_queue.py), {at}. A brief author ({over['generate']}) writes its brief into "
               f"{entry['brief']}, and that brief is then queued "
               + ("right after the list" if over.get("generatedBrief", DEFAULTS["generatedBrief"]) == "next"
                  else "at the end")
               + ", with a setup phase and a domain run as any other.")
    else:
        commit(root, [entry["copy"], LOG], f"Queue the brief {entry['name']}",
               f"The brief {entry['source']} is copied unchanged to {entry['copy']} and put on the brief queue "
               f"(llm-dlc/tools/brief_queue.py), {at}" + (f", with its own settings {json.dumps(over)}" if over else "")
               + (f". {why}" if why else "") + ".")


def add(root: Path, source: Path, name: str | None = None, where: str | None = None, other: str | None = None,
        over: dict | None = None, auto: tuple = (), *, roster=None) -> dict:
    if source.expanduser().resolve().is_relative_to(root.resolve() / brief_inbox.INBOX):
        raise Problem("review submissions with intake preview before admitting them")
    if not source.expanduser().is_file():
        raise Problem(f"no brief at {source}")
    selected = {**front_matter(source.expanduser().read_text()), **(over or {})}
    if selected.get("proofMode") == brief_batch.MODE or batch_rollout.ordinary(sys.modules[__name__], root, source.expanduser(), selected):
        return batch_queue.register(sys.modules[__name__], root, source.expanduser(), name, over or {},
                                    options=roster, where=where, other=other)
    if roster is not None:
        raise Problem("--roster belongs to proofMode=whole-brief")
    with locked(root) as data:
        before_names = {e["name"] for e in dead_letter.everywhere(data)}
        entry = make_entry(root, data, source, name, where, other, over, auto=auto)
        resolved_existing = entry["name"] in before_names
        if not resolved_existing and entry.get("brief") and not planned(entry):
            queue_state.update_entry(entry, routingFile=str(Path(entry["brief"]).with_suffix(".routing.json")))
        took, origin = resolved(data, entry)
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
    rows = [e for e in read(root)["entries"] if e.get("project") == str(directory)]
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


# -- the watcher's landed line, and the reviews that are on it

# A run that called `prove` and then did the work itself left generation entries behind it (run 44: three; run 47
# submitted ten on purpose). When the queue reached one, it would have started a generation run that repeats the
# work. So before anything is dispatched, in either queue mode and held or not, an entry that has not started is
# settled when its review is landed and reported for the very same question: the same pull request, parent, landed
# commit and assessment (the original has no assessment key, and is never settled by a named assessment's report,
# nor the reverse). "Reported" says that the review is published, and no more than that.
REPORTED_NOTE = "reported; a reported review may still hold open proof obligations"
IDENTITIES = {"url": "pull request", "parent": "parent SHA", "landed": "landed SHA", "assessment": "assessment key"}


def identities(url, parent, landed, assessment) -> dict | None:
    """The four identities of a question put to the Proof Workflow, or None when one of them is missing: the
    canonical pull request, the parent and the landed commit, and the assessment key (None for the original)."""
    try:
        url = project_pr.canonical(url)
    except (project_pr.Problem, AttributeError, TypeError):
        return None
    if not all(isinstance(v, str) and v for v in (parent, landed)):
        return None
    if assessment == "":
        assessment = None
    if assessment is not None and not isinstance(assessment, str):
        return None  # neither a key nor the absence of one
    return {"url": url, "parent": parent, "landed": landed, "assessment": assessment}


def comparison_identity(pair: dict) -> dict | None:
    return identities(pair.get("url"), pair.get("before"), pair.get("after"), pair.get("assessment"))


def review_identity(review: dict) -> dict | None:
    revisions = review.get("revisions") if isinstance(review.get("revisions"), dict) else {}
    return identities(review.get("url"), revisions.get("parent"), revisions.get("fix"), review.get("assessment"))


def reported_for(pair: dict | None, review: dict | None) -> tuple[dict | None, str]:
    """Whether REVIEW (a review.json) is the reported review of the comparison PAIR (its comparison.json): the four
    identities when it is, else None and why not. Nothing but an exact match settles an entry: the same pull request
    at other revisions is another question, and so is another assessment of the same revisions."""
    if review is None:
        return None, "no review on the landed line"
    if review.get("state") != "reported":
        return None, f"review on the landed line in state {review.get('state') or 'unknown'}"
    if pair is None:
        return None, "a reported review is landed, but the entry's comparison is not on the landed line"
    asked, given = comparison_identity(pair), review_identity(review)
    if asked is None:
        return None, "the entry's comparison names no pull request with both of its revisions"
    if given is None:
        return None, "the landed review names no pull request with both of its revisions"
    differs = [words for key, words in IDENTITIES.items() if asked[key] != given[key]]
    if differs:
        return None, f"a reported review is landed there for another {', '.join(differs)}: it does not settle this entry"
    return asked, ""


def unstarted(entry: dict) -> bool:
    """A Proof Workflow entry the queue has done nothing for yet: no run, no step."""
    return bool(entry.get("project")) and entry.get("state") == "queued" and not entry.get("runs") and not entry.get("done")


def reported_entries(data: dict, landed) -> list[tuple[dict, dict, str]]:
    """The entries that have not started and whose review is landed and reported: each with its four identities and
    the review's path. It changes nothing."""
    # A case a brief delegated is a fresh attempt: it is never settled from a report that was there before it ran
    # (round_handoff.release refuses one whose question is reported already, with the report named).
    waiting = [e for e in data["entries"] if unstarted(e) and not e.get("member")]
    if not waiting or not landed.commit:
        return []
    there = landed.files([f"{e['project']}/review.json" for e in waiting])
    found = []
    for e in waiting:
        path = f"{e['project']}/review.json"
        if path in there:
            same, _ = reported_for(landed.json(f"{e['project']}/comparison.json"), landed.json(path))
            if same:
                found.append((e, same, path))
    return found


def settle_reported(root: Path) -> list[dict]:
    """Settle, without starting anything, each entry that has not started and whose review is landed and reported.
    The entry keeps all it had (its submission's batch and position, when it was added, its files), and gets its
    state, a disposition and where the report was read. No receipt and no event of a run is written, and nothing of
    the dispatch budget or the sessions is touched: nothing was attempted. A second call finds nothing to do. A hold
    is left as it is: this starts nothing."""
    settled = []
    with locked(root) as data:
        if any(unstarted(e) for e in data["entries"]):
            landed = Landed(root)
            for entry, same, path in reported_entries(data, landed):
                queue_state.transition(entry, "complete", "queue", "already reported")
                queue_state.update_entry(entry, ended=now(), disposition="reported",
                             reported={"review": path, "commit": landed.commit, **same, "note": REPORTED_NOTE})
                queue_state.discard_field(entry, "problem", None)  # of a start that failed: the log has it, and nothing is left to start
                settled.append({"name": entry["name"], **entry["reported"]})
    for row in settled:
        log(root, "reported", row["name"], **{k: v for k, v in row.items() if k != "name"})
    return settled


def path_identity(project: str) -> dict:
    """What an entry's folder alone says of it, for a list: the pull request and the assessment."""
    parts = Path(project).parts[len(project_pr.PROJECTS.parts):]
    url = f"https://github.com/{parts[0]}/{parts[1]}/pull/{parts[2]}" if len(parts) >= 3 else None
    return {"url": url, "assessment": parts[parts.index("assessments") + 1] if "assessments" in parts[:-1] else None}


# -- a run that submitted an entry and produces its review itself

def enclosing_run(root: Path, home: Path) -> dict | None:
    """The run a `prove` is called from, when it is called from one: the run whose loop this process is in, when the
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


def generator_wait(root: Path, entry: dict) -> str | None:
    """Why the queue starts nothing for this entry yet, or None. A `prove` from inside a run records the run on the
    entry (`generatorRun`): that run produces the review itself, so the queue starts no generation for the entry
    while the run is under way, or has stopped with commits that are not landed. Once the run has landed, the entry
    is either settled by its landed, reported review (settle_reported) or an ordinary entry again, which the queue
    generates. A run this checkout does not know, or whose workspace is gone, is nothing to wait for."""
    given = entry.get("generatorRun") or {}
    if not given.get("run") or not unstarted(entry):
        return None
    try:
        run = single_run.Run(root, given["run"])
    except single_run.Problem:
        return None
    known = run.read()
    if not known.get("session"):
        return None
    if run.running():
        return f"awaiting the landing of run {run.name}, which submitted it: the run is under way"
    if known.get("landed") or not known.get("workspace"):
        return None
    try:
        if landing.merged_in(root, known["workspace"]):
            return None
    except run_common.Problem:
        return None
    return (f"awaiting the landing of run {run.name}, which submitted it: the run has stopped, and its commits are not "
            f"landed (`single_run.py land {run.name}`; `brief_queue.py set {entry['name']} generatorRun=none` gives the "
            f"entry back to the queue)")


def generator_released(root: Path, entry: dict) -> str | None:
    """What to say when the queue starts an entry a run had submitted: the run landed no reported review for it."""
    given = entry.get("generatorRun") or {}
    if not given.get("run") or given.get("released") or not unstarted(entry) or generator_wait(root, entry):
        return None
    return (f"the run {given['run']}, which submitted it, has landed no reported review for it (or is not known here): "
            f"it is an ordinary entry again, and the queue generates it")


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
        names.update(row.get("brief") for row in (report, *report.get("alsoAtWork", [])) if row.get("started"))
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


def own_reviews(root: Path, name: str, directory: Path, before: dict) -> None:
    """Record in the queue's log the review files this submission itself just wrote in the watcher's checkout, each
    with its digest (`wrote`): those whose bytes are no longer what they were BEFORE (project_pr.wrote, taken before
    the submission rendered anything). The run that then does the work publishes at the same paths in its own
    workspace, and its landing takes the run's side exactly where the line still holds these bytes (landing.py,
    submission_sides): until 2026-12-04 nothing said which of two reviews was the submission's own, and such a
    landing was taken back for a person to resolve. A review the submission found and left as it was is not its
    own, and gets no line: it may be a run's, landed."""
    files = {name_: digest for name_, digest in project_pr.wrote(root / directory).items() if before.get(name_) != digest}
    if files:
        log(root, "wrote", name, project=str(directory), files=files)


def pinned_pair(root: Path, url: str, get, *, resolved=None) -> dict:
    """Record a pull request's pinned pair with no entry of its own: for a round whose every membership of the pull
    request has an assessment key (two arms, neither of them `the original`). The comparison is the one `prove URL`
    would record, so a later ordinary submission finds it and queues its entry as usual."""
    record = dict(resolved) if resolved is not None else project_pr.comparison(url, get)
    directory = project_pr.folder(record)
    path = root / directory / "comparison.json"
    if path.is_file():
        return json.loads(path.read_text())
    record.update(submittedAt=datetime.now(timezone.utc).isoformat(timespec="microseconds"), entry=project_pr.run_name(record),
                  recordedFor="its assessments: the pair is pinned here, and no entry of its own was queued for it")
    path.parent.mkdir(parents=True, exist_ok=True)
    project_pr.atomic_text(path, json.dumps(record, indent=2) + "\n")
    commit(root, [str(directory / "comparison.json")], f"Pin the comparison of {url} for its assessments",
           "A round declared this pull request under assessment keys alone: the pinned pair is recorded where every "
           "assessment of it looks for it, and nothing is queued for the pair itself.")
    return record


def submit_project(root: Path, argument: str, get=None, *, assessment=None, revision=None, audit=False, reuse_from=None, routing_index=None,
                   correction=None, inputs=None, pin_missing=False, resolved=None, merge_origin=None) -> list[dict]:
    return project_submission.submit_project(root, argument, get, assessment=assessment, revision=revision,
                                             audit=audit, reuse_from=reuse_from, routing_index=routing_index,
                                             correction=correction, inputs=inputs, pin_missing=pin_missing, resolved=resolved, merge_origin=merge_origin,
                                             _said=_said, commit=commit, enclosing_run=enclosing_run,
                                             is_pull_request_list=is_pull_request_list, log=log,
                                             make_entry=make_entry, now=now, on_the_line=on_the_line,
                                             own_reviews=own_reviews, pinned_pair=pinned_pair,
                                             project_status=project_status, queued=queued,
                                             reported_for=reported_for, shown=shown, standing=standing,
                                             watcher_root=watcher_root, who=who,
                                             withdrawn_submission=withdrawn_submission, locked=locked,
                                             Landed=Landed)


def submit_member(root: Path, declaration: dict, member: dict, get=None) -> dict:
    """One delegated membership of a round as a Proof Workflow entry (round_handoff.release): the same submission as
    `prove`, bound to the member's view and pins. {"entry": NAME, ...}, or {"refused": {"why": ...}} when no entry
    may work it: its question is reported already (a fresh attempt is never settled from an earlier report), its
    pins differ from what the pull request resolves to, or its comparison could not be recorded."""
    view = declaration["views"][member["view"]]
    pins = member.get("revisions")
    chosen = {}
    entries = list(dead_letter.everywhere(read(root)))
    def existing_intake(owners):
        return merge_intake.existing(root, chosen["resolved"], member.get("assessment"), chosen["merge_origin"], owners,
                                     lambda case: round_handoff.Facts(sys.modules[__name__], root).reported({"project": case}))

    if "mergeIntake" in member:
        import merge_intake
        try:
            chosen["resolved"] = merge_intake.reopen(root, declaration, member)
            chosen["merge_origin"] = {"wave": [declaration["parent"], declaration["round"]], "slot": member["slot"], **member["mergeIntake"]}
            linked = existing_intake(entries)
            if linked:
                return {"linked": linked}
        except (KeyError, OSError, TypeError, ValueError, merge_intake.Unavailable) as exc:
            raise Problem(f"withheld merge intake: {exc}") from exc
    before = {e["name"] for e in entries}
    rows = submit_project(root, member["url"], get, assessment=member["assessment"], inputs=worker_view.inputs(view), pin_missing=True,
                          revision=pins["fix"] if pins and member["assessment"] else None, **chosen)
    row = rows[0]
    name = project_pr.run_name(row)
    owners = list(dead_letter.everywhere(read(root)))
    entry = next((e for e in owners if e["name"] == name and e["state"] != "removed"), None)
    if entry is None:
        if row.get("state") == "reported":
            return {"refused": {"why": f"its question is reported already ({row['report']}): a fresh attempt is never settled from an "
                                       f"earlier report. Take that review with an `observe` member, or give the attempt an "
                                       f"assessment key of its own", "report": row["report"]}}
        return {"refused": {"why": row.get("firstBlocker") or f"no queue entry was made for it (it is {row.get('state')})"}}
    if pins and (row.get("before"), row.get("after")) != (pins["parent"], pins["fix"]):
        why = (f"the declaration pins {pins['parent'][:12]}..{pins['fix'][:12]}, and the pull request resolves to "
               f"{str(row.get('before'))[:12]}..{str(row.get('after'))[:12]}: nothing is run on other revisions than the declared ones")
        if name not in before:
            with locked(root) as data:
                made = next(e for e in data["entries"] if e["name"] == name)
                queue_state.transition(made, "remove", "queue", "submission refused")
                queue_state.update_entry(made, disposition=f"refused: {why}", ended=now())
        return {"refused": {"why": why}}
    if "mergeIntake" in member:
        try:
            linked = existing_intake(owners)
        except (KeyError, OSError, TypeError, ValueError) as exc:
            raise Problem(f"withheld merge intake: {exc}") from exc
        if linked:
            return {"linked": linked}
    return {"entry": name, "project": entry.get("project"), "revisions": {"parent": row.get("before"), "fix": row.get("after")},
            "new": name not in before}


def member_exposures(root: Path, declaration: dict, records: dict, outcomes: dict, children: list[dict]) -> dict:
    """What each member's sessions were shown beyond its declared view (worker_view.exposures)."""
    return worker_view.exposures(sys.modules[__name__], root, declaration, records, outcomes, children)


def publish_sealed(root: Path, parent: str, round_: str) -> list[str]:
    """The evaluator-only material that was kept off every commit until this round sealed (worker_view.py)."""
    return worker_view.publish_sealed(root, parent, round_)


def landed_bytes(root: Path, path: str, commit: str | None = None) -> bytes | None:
    """A file as a commit of the line holds it (the landed line's last commit when none is named), or None. Its bytes
    as committed, never decoded: a view's asset may be binary (an archive of classes), and its digest is of those bytes.
    Until 2026-12-07 the output was read as text, and a round whose view named a zip could not be released."""
    commit = commit or Landed(root).commit
    if not commit:
        return None
    r = subprocess.run(["jj", "--ignore-working-copy", "file", "show", "-r", commit, "--", Landed.named(path)],
                       cwd=root, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def landed_reviews(root: Path, url: str, commit: str | None = None) -> list[str]:
    """Every review.json of the pull request URL on the landed line: the case's own and each assessment's."""
    try:
        owner, repo, number = project_pr.identity(url)
    except (project_pr.Problem, ValueError, TypeError):
        return []
    commit = commit or Landed(root).commit
    if not commit:
        return []
    base = f"{project_pr.PROJECTS.as_posix()}/{owner}/{repo}/{number}"
    r = run_common.jj(root, "file", "list", "-r", commit, "--", "root-glob:" + json.dumps(base + "/**/review.json"), snapshot=False)
    return sorted(r.stdout.split("\n")[:-1]) if r.returncode == 0 else []


def landed_is_file(root: Path, path: str, commit: str | None = None) -> bool:
    """Whether the landed line holds one file at PATH (a folder is not an asset: `jj file show` would give its files
    one after the other, and a digest of that binds nothing)."""
    commit = commit or Landed(root).commit
    if not commit:
        return False
    r = run_common.jj(root, "file", "list", "-r", commit, "--", Landed.named(path), snapshot=False)
    return r.returncode == 0 and r.stdout.split("\n")[:-1] == [path]


def unpublished_sealed(root: Path, parent: str, round_: str) -> list[str]:
    return worker_view.unpublished(root, parent, round_)


def landed_holds(root: Path, commit: str, head: str | None = None) -> bool:
    """Whether COMMIT is on the landed line."""
    try:
        return landing.is_ancestor(root, commit, head or landing.commit_id(root, "@-"))
    except (run_common.Problem, subprocess.CalledProcessError, OSError):
        return False


def gate_file(root: Path) -> Path:
    """Where the runner reads which families are parked (jobs/family_gate.py): the store every workspace shares,
    beside the drain mark, or the runner's state folder where there is none."""
    sys.path.append(str(REPO / "jobs")) if str(REPO / "jobs") not in sys.path else None
    import family_gate
    named = os.environ.get("VERIFY_REPO_STORE")
    store = named if named and Path(named).is_dir() else run_common.store(root)
    return family_gate.file(store, root / "verification" / ".state")


def revoke_before_save(root, before, after):
    """Remove old permits first. A crash can delay work until the next poll, never grant withdrawn work."""
    if not early_setup.relevant(before):
        return
    old = early_setup.permits(before)
    new = early_setup.permits(after)
    if any(ticket not in kept for previous, kept in zip(old, new) for ticket in previous):
        write_gate(root, before, allowed=new)


def refresh_gate_after_save(root, before, after):
    if early_setup.relevant(before) or early_setup.relevant(after):
        write_gate(root, after)


def write_gate(root: Path, data: dict, *, allowed=None) -> None:
    """Tell the runner the selection: written when it differs from what is on file, so a look that changes nothing
    writes nothing."""
    import family_gate
    rec = data.get("families") or {}
    path = gate_file(root)
    early, foreground = early_setup.permits(data)
    if allowed is not None:
        early = [ticket for ticket in early if ticket in allowed[0]]
        foreground = [ticket for ticket in foreground if ticket in allowed[1]]
    wanted = (rec.get("active"), families.parked(data), rec.get("epoch"), early, foreground)
    on_file = family_gate.read(path)
    if on_file and "unreadable" not in on_file and (
            on_file.get("active"), on_file.get("parked"), on_file.get("epoch"),
            on_file.get("early", []), on_file.get("foreground", [])) == wanted:
        return
    if not rec.get("active") and on_file is None and not early and not foreground:
        return
    family_gate.write(path, active=wanted[0], parked=wanted[1], epoch=wanted[2], by=who(), at=now(),
                      why=(rec.get("turn") or {}).get("why"), early=early, foreground=foreground)


def turn(root: Path, data: dict, report: dict, last: dict | None = None) -> dict | None:
    """Keep the family the queue works for, or make the next selection (families.select): a change is logged, said
    in the report, and told to the runner."""
    for row in families.lift_parks(data, now()):
        # A park whose condition is met is lifted here, before the selection: the family is ready again in its place.
        log(root, "family-unparked", None, family=row["unparked"], why=row["why"], parkedAt=row.get("parkedAt"))
        report.setdefault("families", []).append(row)
    changed_ = families.select(root, data, sys.modules[__name__], now=now(), by=who(), last=last)
    if changed_ and not changed_.pop("plain", False):
        log(root, "family", None, **changed_)
        report.setdefault("families", []).append(changed_)
    try:
        if early_setup.relevant(data):
            # A planned turn may still be interrupted or reordered. Keep
            # promotions private until refresh_gate_after_save sees the durable turn.
            with queue_lock(root, "checking the setup permits for this turn"):
                write_gate(root, data, allowed=early_setup.permits(read(root)))
        else:
            write_gate(root, data)
    except OSError as exc:
        report.setdefault("roundProblems", []).append(f"the family gate could not be written: {exc}")
    return changed_


def standing(root: Path, directory: Path) -> dict:
    """What stands in a case's folder, and of its setup's request, before a submission writes: for taking a failed
    submission back (withdrawn_submission)."""
    folder = root / directory
    return {"files": {str(p.relative_to(root)) for p in folder.rglob("*") if p.is_file()} if folder.is_dir() else set(),
            "journal": {str(p.relative_to(root)) for p in queue_state.journal_files(root)}}


def on_the_line(root: Path, paths: list[str]) -> bool:
    """Whether each of these files is in the checkout's last commit as it is in the working copy (git's own answer:
    it is asked when a commit's own report could not be trusted)."""
    for path in paths:
        if (root / path).is_dir():
            continue
        try:
            held = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{path}"], capture_output=True)
            if held.returncode or held.stdout != (root / path).read_bytes():
                return False
        except OSError:
            return False
    return bool(paths)


def withdrawn_submission(root: Path, directory: Path, name: str, stood: dict, record: dict) -> list[str]:
    """Take back what a submission that could not be queued wrote: the files it made in the case's folder, the setup
    request it created, and its line of the queue's log. What was there before stays, and is returned by name."""
    folder, kept = root / directory, []
    if folder.is_dir():
        for path in sorted(folder.rglob("*"), reverse=True):
            relative = str(path.relative_to(root))
            if path.is_file() and relative not in stood["files"]:
                path.unlink()
            elif path.is_file():
                kept.append(relative)
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        for parent in [folder, *folder.parents]:
            if parent == root or not parent.is_dir() or any(parent.iterdir()):
                break
            parent.rmdir()
    setup = record.get("setup") or {}
    if setup.get("created") and setup.get("request"):
        request = root / setup["request"]
        request.unlink(missing_ok=True)
        with contextlib.suppress(OSError):
            request.parent.rmdir()
    for path in queue_state.journal_files(root):
        if str(path.relative_to(root)) in stood["journal"]:
            continue
        row = next(iter(queue_state.parsed_rows(path.read_text(errors="replace").splitlines())), {})
        if row.get("name") == name and row.get("action") == "add":
            path.unlink()
    return kept


def take_inbox(root: Path) -> list[str]:
    folder = inbox()
    if not folder.is_dir():
        return []
    known = {Path(e["source"]).expanduser().resolve() for e in dead_letter.everywhere(read(root)) if e["state"] != "removed"}
    added = []
    for path in inbox_briefs(folder):
        if path.resolve() not in known:
            added.append(add(root, path)["name"])
    return added


def run_tool(root: Path, *args: str) -> dict:
    """A single_run.py command, in this process: what it printed, as data, or the problem it named."""
    out, err = io.StringIO(), io.StringIO()
    with queue_dispatch.poll_with(nonblocking_next), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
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
    """landing.onto_line, with its refusal as this tool's."""
    try:
        return landing.onto_line(root, workspace)
    except run_common.Problem as e:
        raise Problem(str(e))


def inline_text(text: str, brief: str, record: str = "") -> str:
    """A text given inline with its placeholders filled in, as a template's are."""
    return single_run.template_texts(f"## First text\n\n{text}\n\n## Continue message\n\n-\n", {"brief": f"`{brief}`", "record": record})[0]


def domain_run_name(entry):
    restart = (entry.get("intake") or {}).get("domainRestart")
    return restart["run"] if restart else entry["name"]


def prompt_files(root: Path, entry: dict, s: dict) -> tuple[Path, Path]:
    from writer_workspace import configured
    if entry.get("durableBrief"):
        # A queued copy can advance independently of the author's original file.
        entry = {**entry, "source": entry["copy"]}
    if authority := configured(root):
        import writer_runs
        approved=writer_runs.brief_at(authority,root,entry,entry.get("generation") or 0)
        if approved:
            entry={**entry,"source":str(writer_runs.brief_file(authority,approved))}
    verbatim = s["prompt"] == "verbatim"
    if verbatim:
        queue_settings.validate_verbatim(s)
        if entry.get("project") or entry.get("wholeBrief") or entry.get("member"):
            raise Problem("verbatim texts require an ordinary product brief")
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
    if directory := entry.get("project"):
        pair = json.loads((root / directory / "comparison.json").read_text())
        detail = (f"\n\nThis Proof Workflow review belongs in `{directory}`. Its verified pair is "
                  f"{pair['before']} and {pair['after']}. Use `{pair['setup']['request']}` and the worker commands in "
                  "`llm-dlc/project-proof.md`. Preserve all registered claims and publish the review there.")
        first, cont = first + detail, cont + detail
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


def proving_parent(root: Path, data: dict, entry: dict) -> dict | None:
    """For a case of a forked proving session (proving.py): what the queue reads of its parent brief's own domain run,
    {"entry", "run", "session", "client", "folder"}. The session is the one the brief's last leg ran in (a brief
    that was returned to in a new session has a new run, and that run's session is the one), and None when the brief
    has had no domain leg yet. None when the case names no parent."""
    name = (entry.get("member") or {}).get("parent")
    if not name:
        return None
    parent = round_handoff.named(sys.modules[__name__], data, name) or {}
    run = (parent.get("runs") or {}).get("domain")
    record = single_run.Run(root, run).read() if run else {}
    folder = record.get("folder") or str(workspace_place(root, record["workspace"]) if record.get("workspace") else root)
    return {"entry": name, "run": run, "session": record.get("session"),
            **({"client": record.get("client") or "claude", "folder": folder} if record.get("session") else {})}


def proving_start(root: Path, data: dict, entry: dict, s: dict) -> dict:
    """How the first turn of ENTRY's proving session starts (proving.source), with the life and the settings the
    session's record keeps: as a fork of the parent brief's session, or fresh and why."""
    life = (proving.forks(entry) or {}).get("life")
    kept = {"life": life, "model": s.get("model"), "effort": s.get("effort")}
    if proving.forks(entry) is None:
        return {"start": "fresh", **kept}   # the family's session as it was before forks: it starts knowing nothing
    there = lambda parent: single_run.fork_source(root, parent.get("client") or "claude", parent["session"]) is not None
    return {**proving.source(data, entry, proving_parent(root, data, entry), there=there), **kept}


def proving_origin(root: Path, run: str) -> dict | None:
    """How the session of RUN began, as the run's own record says it (what `step` gave the start to keep): for a turn
    whose start was cut off before the queue recorded it."""
    return (single_run.Run(root, run).read().get("queue") or {}).get("proving")


def workspace_place(root: Path, name: str) -> Path:
    """Where the jj workspace NAME is, or will be made (single_run.workspace_folder makes it there)."""
    known = run_common.workspaces(root)
    if known.get(name):
        return known[name]
    base = known.get("default") or root
    return base.parent / f"{base.name}-{name}"


def fork_texts(root: Path, data: dict, entry: dict, s: dict, plan: dict | None, first: Path, cont: Path) -> None:
    """What a case of a forked proving session is told beside its own texts (fork_record.py). The turn that starts
    the session (PLAN) is told, after its compaction: which checkout is its own, that its parent's workspace is not
    to be edited, and where the record of the family's past forks is, with the three things to know of it. Every
    turn is told where its story of the case goes; a later turn of the same session is reminded of the record. A
    session that began fresh where a fork was asked for is told that, and why, and nothing of a conversation above."""
    family = families.key_of(entry)
    checkout = workspace_place(root, s["workspace"])
    if plan is not None:
        parent = proving_parent(root, data, entry) or {}
        # Why the session is no fork, as the queue recorded it, without the id of the session that was not copied:
        # a session that is flagged is not handed by name to the one that begins in its place (VF-046).
        fresh = plan.get("fresh")
        if fresh and parent.get("session"):
            fresh = fresh.replace(f"the session {parent['session']} of", "the session of")
        head = fork_record.first_text(root, data, family, parent_session=(plan.get("forkOf") or {}).get("session"),
                                      parent_entry=parent.get("entry"), checkout=str(checkout),
                                      parent_checkout=parent.get("folder") if plan.get("forkOf") else None,
                                      fresh=fresh)
    else:
        head = (f"This is the next case of your proving session. Your checkout is `{checkout}`; the record of the family's "
                f"past forks is `{fork_record.path_of(family)}`, which is guidance and not a script.")
    if proving.open_cases(entry):
        owner = (f"You own the full registered proof backlog for `{entry['project']}` through a result or a "
                 "reproducible blocker for each obligation. Within the declared write scope, register revised "
                 "predictions before measuring them and keep intermediate attempts in this case. Ordinary technical "
                 "steps do not require another round. Commit your work before yielding for jobs. To request another "
                 "leg for unfinished work without a pending job, commit your next action in the case notes, then "
                 'touch "$ITL_CASE_CONTINUE" before ending this leg. Finish normally once the review is ready. '
                 "On resuming, reopen this case's notes, pinned plan and own job receipts before editing: your "
                 "session may have worked on a different PR in the meantime.")
        head += "\n\n" + owner
        cont.write_text(cont.read_text().rstrip() + "\n\n" + owner + "\n")
    story = fork_record.story_text(entry["project"])
    first.write_text(head.rstrip() + "\n\n" + first.read_text().rstrip() + "\n\n" + story.rstrip() + "\n")
    cont.write_text(cont.read_text().rstrip() + "\n\n" + story.rstrip() + "\n")


def family_forks(data: dict, family: str) -> bool:
    """Whether the family's cases start, or have started, as forks of its brief's session: by its settings, or by a
    proving session of the family that has a fork's life on record."""
    said = ((families.settings(data, family).get("members") or {}).get("domain") or {}).get("session")
    return said == rounds.PARENT_FORK or any(effective(data, b)["proofMode"] == "two-pr-fork"
                                            for b in family_briefs(data, family)) or any(
        rec.get("family") == family and any(row.get("life") for row in rec.get("sessions") or [])
        for rec in (data.get("proving") or {}).values())


def family_briefs(data: dict, family: str) -> list[dict]:
    """The briefs of a family that are not finished: the entries its cases are delegated by, set aside or not."""
    return [e for e in dead_letter.everywhere(data)
            if not e.get("project") and families.key_of(e) == family and e.get("state") not in ("done", "removed")]


def fork_client_problem(data: dict, family: str, domain: dict) -> str | None:
    """Why the family's member settings for the domain phase (DOMAIN) cannot stand, or None: with
    `session=parent-fork` its cases start as forks of their brief's own session, a fork can only be made on the
    brief's own client, and a client named for the members that is another one is refused."""
    if domain.get("session") != rounds.PARENT_FORK or not domain.get("client"):
        return None
    theirs = {e["name"]: effective(data, e).get("client") for e in family_briefs(data, family)}
    other = {name: client for name, client in theirs.items() if client != domain["client"]}
    if theirs and not other:
        return None
    whose = ("; ".join(f"{name} is {client}'s" for name, client in sorted(other.items())) if other
             else "no brief of the family is on the queue to say whose that is")
    return (f"its cases start as forks of their brief's own session (`members.domain.session={rounds.PARENT_FORK}`), a fork can "
            f"only be made on the brief's own client, and `members.domain.client` names {domain['client']} ({whose}). The cases "
            f"follow their brief's client by themselves: take the setting back (`members.domain.client=`), or give the "
            f"members another session first (`members.domain.session=family`)")


def fork_view(root: Path, data: dict, family: str) -> list[dict]:
    """For each brief of FAMILY that is not finished: what its cases' forked proving session would be made from as
    the queue stands. The brief's client, model, effort and domain session; what the family says for its members;
    and what the first case of a round would do (fork that session, or start fresh and why). Read only: nothing is
    started, and no model is called. It answers whether or not the family has forking on (`on`)."""
    defaults = (families.settings(data, family).get("members") or {}).get("domain") or {}
    rows = []
    for brief in family_briefs(data, family):
        s = effective(data, brief)
        mode = s["proofMode"]
        of_family = {**defaults, **rounds.TWO_PR_FORK} if mode == "two-pr-fork" else defaults
        parent = proving_parent(root, data, {"member": {"parent": brief["name"]}}) or {}
        client = s.get("client")
        key = f"{family}/{client}"
        probe = {"name": "the first case of a round", "member": {"parent": brief["name"], "proving": key, "fork": {}}}
        there = lambda p: single_run.fork_source(root, p.get("client") or "claude", p["session"]) is not None
        try:
            start = proving.source(data, probe, parent, there=there)
        except ValueError as exc:
            start = {"start": "refused", "why": str(exc)}
        # What a member of this brief would resolve to with forking on, as a release would resolve it: the settings
        # its domain run would get, or why it would be refused (another client's model named for the members).
        refused, table = None, None
        try:
            asked = {"settings": {"domain": {"session": rounds.PARENT_FORK}}} if of_family.get("session") != rounds.PARENT_FORK else {"settings": {}}
            table, _, _ = round_handoff.resolve_member(sys.modules[__name__], data, round_handoff.prospective(sys.modules[__name__], data),
                                                       family, {**asked, "proofMode": mode}, {"mode": "ordinary", "name": rounds.LINE_VIEW}, brief["name"])
        except (families.Problem, Problem, ValueError) as exc:
            refused = str(exc)
        # A fork that is there already and whose life reaches the next round is continued, not made again.
        now_ = proving.session_for(data, key)
        row_ = next((r for r in reversed((proving.known(data, key) or {}).get("sessions") or []) if r.get("session") == now_), None) if now_ else None
        if row_ and row_.get("life") == "brief" and (of_family.get("forkLife") or "round") == "brief" and (row_.get("forkOf") or {}).get("entry") == brief["name"]:
            start = {"start": "continue", "session": now_, "forkOf": row_.get("forkOf")}
        will = None
        if not parent.get("session"):
            # It has had no domain leg: which session its own setting gives its first one, so that the watcher can
            # read what its cases will fork once it has run (`previous`: the last of its kind and client).
            named_ = s.get("session")
            will = (previous_session(data, client, s.get("kind") if brief.get(SETTINGS_BY) else None) if named_ == "previous"
                    else None if named_ == "new" else named_)
            will = {"setting": named_, "session": will or "a new session"}
        binding = None
        if parent.get("session") and parent.get("client") in ("codex", "agy") and parent.get("folder"):
            bound = single_run.agent_client.binding(parent["session"], Path(parent["folder"])) or {}
            binding = {"thread": bound.get("thread"), "folder": recordable(root, bound.get("folder") or parent["folder"])} if bound else None
        rows.append({"family": family, "brief": brief["name"], "state": brief.get("state"),
                     "proofMode": mode, "on": mode != "single-parent" and of_family.get("session") == rounds.PARENT_FORK,
                     "members": {"session": of_family.get("session") or "fresh",
                                 "forkLife": of_family.get("forkLife") or ("round" if of_family.get("session") == rounds.PARENT_FORK else None)},
                     "parent": {"client": client, "model": s.get("model"), "effort": s.get("effort"), "run": parent.get("run"),
                                "session": parent.get("session"), **({"agyConversation" if parent.get("client") == "agy" else "codexThread": binding} if binding else {}),
                                **({"willRunIn": will} if will else {}),
                                **({"sessionClient": parent["client"]} if parent.get("client") and parent["client"] != client else {})},
                     # What a case's domain run would be worked by: the brief's client, and its model and effort
                     # unless the family names its own.
                     "cases": {"client": client, "model": ((table or {}).get("domain") or {}).get("model") or of_family.get("model") or s.get("model"),
                               "effort": ((table or {}).get("domain") or {}).get("effort") or of_family.get("effort") or s.get("effort"),
                               "provingSession": key, "sessionNow": now_, **({"refused": refused} if refused else {})},
                     "firstCase": {"start": "single-parent"} if mode == "single-parent" else start})
    return rows


def fork_view_text(rows: list[dict]) -> str:
    lines = []
    for row in rows:
        parent, cases, first = row["parent"], row["cases"], row["firstCase"]
        if row.get("proofMode") == "single-parent":
            lines.append(f"{row['brief']}: proofMode=single-parent; the brief’s domain session owns its proofs")
            continue
        would = (f"would fork the session {first['forkOf']['session']} of {row['brief']}" if first["start"] == "parent-fork" else
                 f"would continue the fork {first['session']} that is there (its life is `brief`), which was made from the session "
                 f"{(first.get('forkOf') or {}).get('session')}" if first["start"] == "continue" else
                 f"would start fresh: {first.get('fresh')}" if first["start"] == "fresh" else f"would be refused: {first.get('why')}")
        if cases.get("refused"):
            would += f". A member would be refused as the settings stand: {cases['refused']}"
        lines.append(f"{row['family']}: {row['brief']} is {parent['client']} {parent['model']} at {parent['effort']}, session "
                     + (parent.get("session") or f"none yet (its first domain leg will run in {parent['willRunIn']['session']}, by "
                                                 f"session={parent['willRunIn']['setting']}; its cases fork the session it then has)")
                     + (f" (Codex thread {parent['codexThread']['thread']})" if parent.get("codexThread") else f" (Agy conversation {parent['agyConversation']['thread']})" if parent.get("agyConversation") else "")
                     + f"; proofMode={row['proofMode']}; forking is {'on' if row['on'] else 'off'} (members.domain.session={row['members']['session']}"
                     + (f", forkLife={row['members']['forkLife']}" if row["members"].get("forkLife") else "") + ")"
                     + f"; its cases' domain runs: {cases['client']} {cases['model']} at {cases['effort']}, proving session "
                     f"{cases['provingSession']}; the first case of a round {would}")
    return "\n".join(lines) or "no family with a brief that is not finished"


def fork_record_refresh(root: Path, data: dict, family: str, why: str) -> str | None:
    """Bring the family's record of past forks (fork_record.py) up to the queue's records, and commit it. Called
    when a turn of a forked proving session has landed, when a round is sealed, when a session of the family is
    flagged or ended, and when a brief of the family has landed a leg. For a family that neither forks nor has a
    record, nothing. It is never a reason for a landing or a seal to fail: what went wrong is logged.

    While a brief of the family is at work the record is left as it is: the brief curates the same file in its own
    workspace, and a commit of the queue's on the line beside its edit would be a conflict its landing is refused
    for. What was put off is written at the next call, the brief's own landing included. The file is committed
    whenever it differs from the line, not only when this call changed it: a commit that failed is made good by the
    next call, where it was once left uncommitted until the facts next changed."""
    try:
        path = fork_record.path_of(family)
        if not family_forks(data, family) and not (root / path).is_file():
            return None
        at_work = [e["name"] for e in family_briefs(data, family)
                   if any(run_state(root, run) == "running" for run in (e.get("runs") or {}).values())]
        if at_work:
            log(root, "fork-record-deferred", None, family=family, why=f"{at_work[0]} is at work, and may be editing the record")
            return None
        changed = fork_record.refresh(root, data, family)
        if (root / path).is_file():
            commit(root, [path], f"Bring the record of {family}'s forks up to date"[:72],
                   f"{why} `{path}` is the family's record of its past fork sessions: the facts of each are written from the "
                   f"queue's and the runs' records, and a case's story is taken from the file its fork wrote in the case's folder.")
        return changed
    except Exception as exc:   # whatever it is: the record is a convenience of the next fork's, not a step of the line
        log(root, "fork-record-problem", None, family=family, why=recordable(root, str(exc))[:400])
        return None


def fork_questions_counted(root: Path, data: dict, family: str) -> None:
    """Before a round's costs are added up for its seal: every question a case of the family asked a past fork
    session (`fork_record.py ask`) is a turn of the asking case's run, also when that case's turn never landed and
    no later landing refreshed the record. Counted once however often this is called; never a seal's failure."""
    try:
        if family_forks(data, family) or (root / fork_record.path_of(family)).is_file():
            fork_record.count_questions(root, data, family)
    except Exception as exc:
        log(root, "fork-record-problem", None, family=family, why=recordable(root, str(exc))[:400])


def fork_curation(root: Path, entry: dict, round_: str) -> str | None:
    """What a brief is told of its family's record of forks when a round is back, or None: it has no record, or no
    entry of the record waits for it (a family whose cases are not forks is not told to curate at every round)."""
    try:
        family = families.key_of(entry)
        if not (root / fork_record.path_of(family)).is_file():
            return None
        said = fork_record.check(root, read(root), family)
        if not any("curat" in line for line in [*said.get("problems", []), *said.get("notes", [])]):
            return None
        return fork_record.curation_text(family, entry["name"], round_)
    except Exception:
        return None


def run_state(root: Path, name: str) -> str:
    run = single_run.Run(root, name)
    data = run.read()
    if not data.get("session"):
        return "none"
    return "running" if run.running() else "stopped"


def parked_domain_receipt(root: Path, entry: dict, name: str) -> str | None:
    """An explicit park can defer a stopped, untouched domain without consuming its landing."""
    import sqlite3
    import writer_runs
    from writer_workspace import LINE, configured, jj
    from commit_writer import PREFIX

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
        # A later tenant can have advanced this checkout. Check the stopped session's
        # own history, including private writer candidates still pinned off the line.
        if authority.call("rev-list", "--max-count=1", "--fixed-strings", "--grep=LLM-Trace: " + record["session"],
                          authority.ref(LINE), "--glob=" + PREFIX + "prepared/*", "--not", base):
            return None
        return record["endedLegReceipt"]
    except (Problem, run_common.Problem, OSError, ValueError, sqlite3.Error):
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


def _start_review_step(root: Path, data: dict, entry: dict, s: dict, finished: bool) -> dict | None:
    """Keep a failed launch at review-start. Once started, the review's findings remain advisory."""
    from writer_workspace import LINE as WRITER_LINE, configured

    domain_run = (entry.get("runs") or {}).get("domain")
    if not domain_run:
        raise Problem("review needs a recorded domain run")
    d_state = run_state(root, domain_run)
    if d_state == "running":
        return {"underWay": domain_run, "next": f"`single_run.py wait {domain_run}`: nothing to hand over yet"}
    if not finished:
        return {"stopped": domain_run, "next": f"if {domain_run} has finished, `brief_queue.py next --finished`; if it only waits on "
                                               f"its jobs, `single_run.py jobs {domain_run}` and then `single_run.py start {domain_run}`"}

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
        import writer_runs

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

    # Skip intermediate await-round pauses: review only runs before final landing.
    if entry.get("staged"):
        return skip("await-round: intermediate round staging skips pre-landing review")
    said_handoff = {}
    with contextlib.suppress(Exception):
        said_handoff = round_handoff.handoff_of(sys.modules[__name__], root, domain_run) or {}
    if said_handoff.get("verdict") == "await-round":
        return skip("await-round: intermediate round handoff skips pre-landing review")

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
    except (Problem, run_common.Problem, OSError) as exc:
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

    # Respect queue hold or family park only once we are actually ready to start a fixer run.
    if data.get("hold") or families.park_hold(data):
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
    if not entry.get("agent"):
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
                    f"`brief_queue.py next --finished`"}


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
    text = final_review.prompt(entry["copy"], selection, warning)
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
    import writer_runs
    from writer_workspace import configured

    domain_run, reviewer = (entry["runs"][p] for p in ("domain", "review"))
    for name in (reviewer, domain_run):
        if run_state(root, name) == "running":
            return {"underWay": name, "next": f"single_run.py wait {name}"}
    if not finished:
        return {"stopped": reviewer, "next": f"brief_queue.py next --finished {reviewer}"}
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
        if reason := final_review.reason_to_skip(folder, entry["copy"], base, head, reviewer):
            if authority and not writer_runs.cancel_pending_final(authority, run, entry):
                raise Problem("a final launch must be reconciled before skipping")
            return _final_note(root, entry, "skipped", reviewer, reason, head)
        if data.get("hold") or families.park_hold(data):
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
    except (Problem, run_common.Problem, OSError, ValueError, sqlite3.Error) as exc:
        return _final_note(root, entry, "pending", reviewer, str(exc) or type(exc).__name__)


def _finish_final(root, entry, name):
    """Pin the exact result, even on an advisory failure. Never include changes after exit."""
    import writer_runs
    from writer_workspace import configured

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
    except (Problem, run_common.Problem, OSError, ValueError, sqlite3.Error) as exc:
        return _final_note(root, entry, "pending", name, str(exc) or type(exc).__name__)


def land_phase(root: Path, data: dict, entry: dict, name: str, finished: bool) -> dict | None:
    """Account for a stopped phase and land its workspace together with the watcher’s decisions."""
    run = entry["runs"][name.split("-")[0]]
    review_run = (entry.get("runs") or {}).get("review") if name == "domain-land" else None
    final = entry["runs"].get("final") if review_run else None
    active = final or review_run or run
    for controller in filter(None, (final, review_run, run)):
        state = run_state(root, controller)
        if state == "running":
            return {"underWay": controller, "next": f"single_run.py wait {controller}"}
        if state == "none" and review_run:
            raise Problem(f"missing run record for {controller}. Reconcile it before landing")
    if name == "setup-land" and not entry.get("project"):
        if pending := single_run.setup_wait_gate(single_run.Run(root, run)):
            return {"waiting": run, "setupBatch": pending,
                    "next": f"setup run {run} still waits on {pending['left']} unsettled job(s) in batch {pending['batch']}: "
                            f"wait for settlement (`single_run.py jobs {run}`) before continuing"}
        if owed := single_run.unfinished_setup(single_run.Run(root, run)):
            return owed
    if not finished:
        return {"stopped": active, "next": f"if {active} has finished, brief_queue.py next --finished {active}. "
                                           f"If waiting on jobs, check single_run.py jobs {active}."}
    landed = single_run.Run(root, run).read().get("landed")
    landed_commit = None
    if review_run and not landed:
        if final and (pending := _finish_final(root, entry, final)):
            return pending
        note = entry.get("finalNote") or {}
        folder = run_common.workspaces(root).get(single_run.Run(root, run).read().get("workspace"))
        if (note.get("status") not in ("skipped", "warning", "ok") or not folder
                or note.get("head") != _review_parents(folder)):
            raise Problem("reviewed head changed or the final pass is still pending")
        # A restart between recording the decision and admitting the head resumes landing alone.
        if WORK is not None and data is WORK.data:
            WORK.save()
            WORK.refresh_entry(entry)
            if entry.get("finalNote") != note or entry["runs"].get("domain") != run:
                raise Problem("review selection changed during handover")
    if not landed and single_run.Run(root, run).read().get("workspace"):
        # The watcher's verdicts on the run, and the queue's log, are committed first: a landing that needs a
        # merge refuses while the default workspace has uncommitted files.
        # Where the landing spends its time is kept with the attempt (landing_timing.py): the queue opens the
        # record here, so that its own commit before the landing and the landing's stages are one attempt's, and
        # a refused attempt keeps what it had measured.
        import landing_timing
        kind = name.split("-")[0]
        timing = None
        try:
            with landing_timing.attempt(single_run.Run(root, run).dir, run=run, phase={
                    "entry": entry["name"], "stage": kind, **({"case": entry["project"]} if entry.get("project") else {})}) as timing:
                with timing.stage("commits", "watcher-decisions"):
                    try:
                        mine = [path for controller in filter(None, (run, review_run, final))
                                for path in landing.pending_decision_paths(single_run.Run(root, controller))]
                    except run_common.Problem as exc:
                        raise Problem(str(exc)) from exc
                    commit(root, [*mine, LOG], f"Record the watcher’s decisions and queue log for {run}",
                           f"Record the watcher’s progress on the single-agent run {run}"
                           + (f" and its pre-landing review run {review_run}" if review_run else "")
                           + (f" and final pass {final}" if final else "")
                           + " before landing its work.")
                from writer_workspace import queue_landing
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
            budget = proof_line.HostBudget(root)
            if budget is not None:
                budget.release(run)
                for controller in filter(None, (review_run, final)):
                    budget.release(controller)
        if name == "domain-land" and not entry.get("project"):
            # The brief's own edit of its family's fork record is on the line now: what the queue put off while
            # the brief worked (fork_record_refresh) is written on top of it, before its next round's first fork.
            fork_record_refresh(root, data, families.key_of(entry), f"The brief {entry['name']} landed a leg.")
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
    # What "after each landing" is measured by: the dead-letter list is asked again when this count has moved,
    # and never because the queue committed a line of its own log (dead_letter.still_blocked). A run somebody
    # landed by hand (`single_run.py land`) counts here too, when this step meets it.
    queue_state.set_queue_fields(data, landings={"n": dead_letter.landings(data) + 1, "commit": line(root), "at": now(), "run": run})
    return None


def reuse_setup(root, data, entry):
    """Settle a verified reassessment before allocating a session. A failed check leaves the ordinary route open."""
    if (not entry.get("project") or entry.get("runs", {}).get("setup") or entry.get("wholeBrief")
            or "setup-start" in entry.get("done", [])):
        return False
    import project_evidence
    setup = project_evidence.job_setup
    case = root / entry["project"]
    destination = case / "handoff.json"
    try:
        pair = project_evidence.load(case / "comparison.json")
        named = pair.get("setup") or {}
        if named.get("created") is not False or pair.get("blocker"):
            return False
        if destination.exists() and str(destination.relative_to(root)) in pinned_by_views(root, data):
            return False
        prepared = project_evidence.handoff(root, pair, setup.queue_view())
        tasks = prepared.get("tasks")
        if (project_evidence.refusal(prepared) or not tasks
                or any(row.get("jobStatus") != "passed" or not row.get("receiptKey")
                       or not row.get("jobReceiptSha256") for row in tasks)):
            return False
        record = project_evidence.load(project_evidence.within(root, named["record"]))
        own = named["case"]
        scoped = setup.filter_record(record, {own}, {r["case"] for r in record["asked"]})
        if not scoped["ready"]:
            return False
        section = setup.render(scoped)
        page = root / single_run.setup_record(entry["copy"])
        brief = root / entry["copy"]
        text = brief.read_text()
        # Preserve the frozen body and put a durable brief's annotation in the separate setup page.
        annotate = not durable_brief.is_durable_text(text)
    except (KeyError, ValueError, OSError, setup.Problem):
        return False
    page.parent.mkdir(parents=True, exist_ok=True)
    project_pr.atomic_text(page, f"# Reused setup for {entry['name']}\n\n{section}")
    project_evidence.write(destination, prepared)
    paths = [str(p.relative_to(root)) for p in (page, destination)]
    if annotate:
        project_pr.atomic_text(brief, setup.into_page(text, section))
        paths.append(entry["copy"])
    log(root, "setup-reused", entry["name"], request=named["request"], record=paths[0], setupTurns=0)
    commit(root, [LOG, *paths], f"Reuse the verified setup for {entry['name']}"[:72],
           f"Checked the pinned handoff against the current assessment and recorded {named['request']} without opening a setup session.")
    queue_state.transition(entry, "reuse-setup", "queue", "verified the reused setup and recorded its handoff", record=paths[0])
    return True


def launch_setup(root, entry, s, run, common):
    own = []  # the entry's own setup texts: the setup command fills in the brief and the record, as in its template
    for key, flag in (("setupFirst", "--prompt-file"), ("setupContinue", "--continue-file")):
        if s.get(key):
            folder = Path.home() / ".cache" / "in-the-loop" / "prompts"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{entry['name']}-{key}.txt").write_text(s[key] + "\n")
            own += [flag, str(folder / f"{entry['name']}-{key}.txt")]
    return run_tool(root, "setup", run, "--brief", entry["copy"], "--client", s.get("setupClient", single_run.SETUP_CLIENT), "--model", s["setup"], "--effort", s["setupEffort"], *common, *own)


def _accept_start(root, data, entry, s, run, ran, out, moved, released, *,
                  began=None, handed=None, forked=None, started_as=None, at=None):
    """Apply a new acknowledgement or recover one after a lost queue write."""
    kind, at = ran["phase"], at or now()
    by_kind = None if entry.get("project") else ran["kind"]
    if kind == "generate":
        record_generate_session(data, s, began)
    if kind == "domain":
        if not entry.get("agent"):
            record_session(data, s["client"], began, by_kind)
        if handed:
            queue_state.update_entry(entry, handover=handed)
    # Which session works which brief, kept with the queue for both directions (session_record.py; `report`).
    client = s["generateClient"] if kind == "generate" else s.get("setupClient", single_run.SETUP_CLIENT) if kind == "setup" else s["client"]
    session_record.note(data, began or out.get("session"), client=client, kind=ran["kind"], entry=entry["name"], phase=kind,
                        run=run, at=at, workspace=s.get("workspace"),
                        parent=forked["parent"] if forked else None, forked_at=forked["at"] if forked else None)
    if kind == "domain" and by_kind and not entry.get("agent"):
        session_record.primary(data, began, client, ran["kind"])
    queue_state.bind_run(entry, kind, run)
    if entry.get("state") != kind:
        queue_state.transition(entry, "phase-start", "queue", "controller returned a run", phase=kind)
    queue_state.run_settings(entry, kind, ran)
    if entry.get("durableBrief"):
        with contextlib.suppress(durable_brief.Problem, OSError):
            brief_records.record_launch_on_file(root, entry, kind, run, ran, out, handed=handed, forked=forked)
    if released:
        queue_state.release_generator(entry, {"at": at, "why": released})
    return {"started": run, "workspace": moved, "session": out.get("session"), "model": out.get("model"), "ranWith": ran,
            **({"handover": handed} if handed else {}), **({"generatorRun": released} if released else {}),
            **({"forkOf": forked["parent"], "forkedAt": forked["at"]} if forked else {}),
            **({"provingStart": started_as} if kind == "domain" and started_as else {}),
            "next": f"watch it (`single_run.py wait {run}` as a background task); when it has finished, "
                    f"`brief_queue.py next --finished`"}


def _recover_start(root, data, entry, s, run, kind):
    from writer_workspace import configured

    record = single_run.Run(root, run).read()
    expected = ran_with(entry, s, *resolved(data, entry), kind)
    if kind == "domain" and proving.open_cases(entry):
        expected["openCases"] = proving.open_cases(entry)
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
        # Persisting a generic start failure would yield this family's workspace to the
        # next brief even though a controller might own it. Recheck the receipt each poll.
        return {"failedAt": kind + "-start", "problem": f"{run} has no matching launch acknowledgement",
                "next": "Reconcile the controller record before advancing. No new launch was requested."}
    out = {k: record[k] for k in ("session", "model")}
    result = _accept_start(root, data, entry, s, run, record["queue"], out, s["workspace"], generator_released(root, entry),
                           began=out["session"], handed=record["queue"].get("launchHandover"),
                           at=record["legs"][0]["started"])
    return dict(result, recovered=True)


def step(root: Path, data: dict, entry: dict, s: dict, name: str, finished: bool) -> dict | None:
    """Do one step. None means it is done; a dict means stop here (a run started, or one is under way or stopped)."""
    if (name in ("review-start", "domain-land") and (domain := entry.get("runs", {}).get("domain"))
            and domain in data.get("families", {}).get("deferredDomains", {})):
        if families.deferred_domain(data, entry, single_run.Run(root, domain).read()):
            return {"stopped": domain, "next": f"continue the interrupted run with single_run.py start {domain}"}
    if (name in START_STEPS or name == "domain-land") and (entry.get("intake") or {}).get("pending"):
        return {"waitingFor": "intake", "next": f"brief_queue.py intake resume {entry['name']}"}
    if name == "setup-start" and entry.get("preparation"):
        result = early_dispatch.take(sys.modules[__name__], root, data, entry)
        if result is not False:
            return None if result is True else result
    if name == "setup-start" and entry.get("project"):
        directory = root / entry["project"]
        pair = json.loads((directory / "comparison.json").read_bytes())
        routing = project_routing.checked(directory, pair)
        if routing and routing["decision"] == "open":
            return {"project": entry["project"], "problem": routing["firstBlocker"]}
        if (not entry.get("generation") and run_state(root, entry["name"] + "-setup") == "none"
                and reuse_setup(root, data, entry)):
            return None
    if name in ("generate-start", "generate-land") and entry.get("recoveredGeneration"):
        return None
    if name in ("generate-start", "setup-start", "domain-start"):
        kind = name.split("-")[0]
        run = entry["runs"].get(kind) or (domain_run_name(entry) if kind == "domain" else f"{entry['name']}-{kind}")
        state = run_state(root, run)
        if state != "none":  # a previous launch may have outlived the watcher
            if (not any(entry.get(k) for k in ("project", "wholeBrief", "preparation", "agent", "awaiting"))
                    and (kind not in entry["runs"] or (kind == "domain" and entry["state"] == "domain"))):
                return _recover_start(root, data, entry, s, run, kind)
            queue_state.bind_run(entry, kind, run)
            return None
        if any(e.get("wholeBrief") for e in families.live(data)):
            if holder := batch_queue.workspace_holder(sys.modules[__name__], root, data, s["workspace"], entry, only_batches=True):
                return {"waitingFor": holder, "next": f"{holder} owns workspace {s['workspace']} until its phase lands"}
        released = generator_released(root, entry)
        moved = onto_line(root, s["workspace"])
        # What this run is started with, and where each setting came from: kept with the entry, in the queue's log
        # and in the run's own record, so that a run names its kind and its settings long after the kinds have changed.
        ran = ran_with(entry, s, *resolved(data, entry), kind)
        if kind == "domain" and proving.open_cases(entry):
            ran["openCases"] = proving.open_cases(entry)
        common = ["--workspace", s["workspace"], "--memory", s["memory"], "--cycles", s["cycles"],
                  "--queue-record", json.dumps(ran, sort_keys=True)]
        by_kind = None if entry.get("project") else s["kind"]  # a Proof Workflow phase has a session of its own
        handed = None
        began = forked = None  # the session the run works in, and what it was forked from (a further agent of its kind)
        started_as = None      # for a turn that starts a proving session: how it starts (proving.source)
        if kind == "generate":
            # The brief author's own session, which every generation continues: never the domain runs'.
            session = generate_session(data, s)
            kind_flag = ["--kind", s["generateKind"]] if s["generateKind"] != "pull-requests" else []
            out = run_tool(root, "generate", run, "--input", entry["copy"], "--output", entry["brief"],
                           "--client", s["generateClient"], "--model", s["generate"], "--effort", s["generateEffort"],
                           "--compact-at", s["generateCompactAt"], *kind_flag, *common,
                           *(["--session", session] if session else []))
            began = out.get("session") or session
        elif kind == "setup":
            out = launch_setup(root, entry, s, run, common)
        else:
            first, cont = prompt_files(root, entry, s)
            # `previous` is the last session of the same kind and client for an entry queued under the kinds'
            # settings; one queued before continues the client's last session, as it always did.
            session = (previous_session(data, s["client"], by_kind if entry.get(SETTINGS_BY) else None)
                       if s["session"] == "previous" else None if s["session"] == "new" else s["session"])
            _check_unflagged_session(data, session, entry["name"])
            first_compact = []
            # A further agent of its kind (`agent`, as_agent) whose session is at work on another entry starts as a
            # fork of it: a copy that knows what the session knew at that point, in the agent's own workspace. The
            # session itself goes on untouched, and stays the one `previous` continues.
            if session and entry.get("agent"):
                # A further agent never continues the session itself: the session lives in the queue's workspace, where
                # another entry is, or was a moment ago, at work in it. It takes a copy.
                held = session_holder(root, data, session, entry)
                if s["client"] not in FORKING_CLIENTS:
                    raise Problem(f"{entry['name']} is a further agent of its kind (beside {entry['agent']['beside']}), which starts "
                                  f"as a fork of the session {session}, and {s['client']} cannot fork a session: it starts "
                                  f"when it is the only brief of its kind at work, or with `session=new` of its own")
                # Measured where the session lives, the queue's own workspace. `handover=new` gives a new session here
                # too; a session near its compaction point is not compacted for a fork, since it may be at work: the
                # fork's own loop compacts the copy at its compaction point.
                handed = handover(root, {**s, "workspace": effective(data, entry)["workspace"]}, session)
                if handed["did"] == "compact-first":
                    handed = {**handed, "did": "nothing", "why": handed["why"] + "; the session may be at work, so it is forked as "
                                                                                 "it is and the fork's own loop compacts the copy"}
                if handed["did"] != "new-session":
                    forked = {"parent": session, "beside": held[0]["name"] if held else None, "parentRun": held[1] if held else None,
                              "at": session_record.fork_point(root, session, now(), line(root))}
                session = None
            elif session:  # a session is continued: is it near its compaction point? (handover, handoverCompactAt)
                handed = handover(root, s, session)
                if proving.open_cases(entry) and handed["did"] == "new-session":
                    handed = {**handed, "did": "compact-first", "why": "compact the session that owns this PR batch"}
                if handed["did"] == "new-session":
                    session = None
                elif handed["did"] == "compact-first":
                    first_compact = ["--compact-first"]
            if entry.get("project") and proving.key_of(entry):
                if not session:
                    # The first turn of the key's session, also when the key had one that a handover leaves behind
                    # (`handover=new`, over its compaction point). A case of a forked family session starts it as a
                    # copy of the session its parent brief's last leg ran in, compacted before this turn's first
                    # text; the parent's session is not touched. With nothing to fork it starts fresh, and its
                    # record says why: a fork is never replaced by a cold session with no reason on record.
                    started_as = proving_start(root, data, entry, s)
                    if started_as["start"] == "parent-fork":
                        source = started_as["forkOf"]
                        forked = {"parent": source["session"], "beside": None, "parentRun": source.get("run"),
                                  "at": session_record.fork_point(root, source["session"], now(), line(root))}
                        first_compact = ["--compact-first"]
                    ran["proving"] = {k: v for k, v in started_as.items() if v is not None}
                    common[-1] = json.dumps(ran, sort_keys=True)
                if proving.forks(entry) is not None:
                    fork_texts(root, data, entry, s, started_as, Path(first), Path(cont))
            if entry.get("agent"):  # what the run's own record says of it: whose agent it is, where, and what it was forked from
                ran["agent"] = {**entry["agent"], **({"forkOf": forked["parent"], "forkedAt": forked["at"]} if forked else {})}
                common[-1] = json.dumps(ran, sort_keys=True)
            if handed and not entry.get("project") and not entry.get("agent"):
                ran["launchHandover"] = handed
                common[-1] = json.dumps(ran, sort_keys=True)
            # The writer reads the approved input from the durable queue.
            # Publish setup annotations even when this brief skips review.
            if (not entry.get("project") and WORK is not None and WORK.data is data and
                    (ran.get("watcherLanding") or (entry.get("approvedBrief") or {}).get("annotations"))):
                WORK.reserve_domain(entry, run)
            out = run_tool(root, "start", run, "--prompt-file", first, "--continue-file", cont, "--brief", entry["copy"],
                           "--client", s["client"], "--model", s["model"], "--effort", s["effort"], *common,
                           *(["--session", session] if session else []), *(["--fork", forked["parent"]] if forked else []),
                           *first_compact)
            began = out.get("session") or session
        return _accept_start(root, data, entry, s, run, ran, out, moved, released, began=began,
                             handed=handed, forked=forked, started_as=started_as)
    if name == "review-start":
        return _start_review_step(root, data, entry, s, finished)
    if name == "final-start":
        return _start_final_step(root, data, entry, finished)
    if name in ("generate-land", "setup-land", "domain-land"):
        if name == "setup-land" and early_setup.adopted(entry):
            return land_phase(root, data, entry, name, True)
        return land_phase(root, data, entry, name, finished)
    if name == "brief":
        return written_brief(root, data, entry)
    if name == "notes":
        run = entry["runs"]["setup"]
        if not entry.get("project") and (owed := single_run.unfinished_setup(single_run.Run(root, run))):
            if "setup-land" in entry["done"]:
                queue_state.transition(entry, "retry-land", "queue", "setup record is unfinished", step="setup-land")
            queue_state.discard_field(entry, "problem", None)
            return owed
        source = str(Path(entry["source"]).expanduser())
        # A setup that landed without its record: the queue has the tool write it, from the receipts (write_setup_record).
        recovered = write_setup_record(root, entry, run) if entry.get("project") else []
        out = run_tool(root, "notes", run, "--to", source)
        if annotation:=out.get("annotation"):
            from writer_workspace import configured
            import writer_runs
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
        project_files = []
        refused = None    # why the proof stage would admit no claim on what was set up, where the handoff says so
        if directory := entry.get("project"):
            import project_evidence
            case = root / directory
            pair = project_evidence.load(case / "comparison.json")
            try:
                setup = project_evidence.handoff(root, pair, project_evidence.job_setup.queue_view())
                destination = case / "handoff.json"
                refused = project_evidence.refusal(setup)
            except (OSError, ValueError, KeyError, project_evidence.job_setup.Problem) as exc:
                setup = {"url": pair["url"], "setup": pair["setup"], "stoppedAt": "setup", "firstBlocker": without_homes(root, exc)}
                destination = case / "setup-stop.json"
                refused = str(exc)
            # A handoff that a view which is out names with its digest is not written again (pinned_by_views): a setup
            # that lands a second time leaves it as the view's readers were given it, and the log says so.
            kept = pinned_by_views(root, data).get(str(destination.relative_to(root))) if destination.is_file() else None
            if not kept:
                project_evidence.write(destination, setup)
                project_files.append(str(destination.relative_to(root)))
            else:
                # The file that stands is the handoff in force, and it is the one that is judged: what this landing
                # would have written is on no line. Until 2026-12-06 the unwritten one was judged, and a setup was
                # sent back for a file that the queue then left as it was.
                with contextlib.suppress(OSError, ValueError, AttributeError):
                    standing = json.loads(destination.read_bytes())
                    refused = project_evidence.refusal(standing) if destination.name == "handoff.json" else standing.get("firstBlocker") or refused
            # The handoff check runs here, where the setup lands, and a setup it refuses goes back to its agent while
            # its jobs are fresh: the same run is continued once for it (proof_line.OWED_LIMIT), and its landing and
            # this step come again. Reactor Core #3707's mismatch of 2026-12-06 was first said at domain-start, where
            # the entry could only be set aside. A later assessment that reuses a request cannot change it, and is
            # not sent back.
            # Not for a handoff that is kept (the setup cannot change a file a view pins), not for a landing that
            # somebody asked for with `next --finish` (the run as it stands: sending it back would be answered by the
            # same word again), and not where the dispatcher does not continue a run by itself (`autoLand=0`): there
            # the entry is set aside with the gate's reason at its domain start, as before.
            legs = len(single_run.Run(root, run).read().get("legs") or [])
            as_is = entry.get("asIs") or {}
            asked_for = as_is.get("run") == run and as_is.get("legs") in (None, legs)
            continues = bool({**proof_line.DEFAULTS, **(data.get("assembly") or {})}.get("autoLand"))
            back = bool(refused and not kept and not asked_for and continues and "setup-land" in (entry.get("done") or [])
                        and (pair.get("setup") or {}).get("created") and proof_line.may_owe(entry, run, "handoff"))
            refused = without_homes(root, refused) if refused else None
        else:
            back = False
        log(root, "notes", entry["name"], changed=out.get("changed", []),
            **({"recordWrittenBy": "brief_queue.py, with jobs/setup.py record", "record": recovered} if recovered else {}),
            **({"setupReturned": {"run": run, "why": refused}} if back else {}),
            **({"handoffKept": {"path": str(destination.relative_to(root)), "pinnedBy": kept, **({"refused": refused} if refused else {})}}
               if entry.get("project") and kept else {}))
        with following_landing(root, run) as timed, timed("commits", "setup-record"):
            commit(root, [entry["copy"], LOG, *project_files, *recovered], f"Put the setup record of {entry['name']} into its brief",
                   (f"The setup run {run} landed without a 'Setup record' section, so brief_queue.py had jobs/setup.py write it "
                    f"from the request, the lock and the receipts ({', '.join(recovered)}), and put it" if recovered else
                    f"The setup run {run} left a 'Setup record' section in its record (jobs/setup.py writes it, in five fixed "
                    f"sections), and brief_queue.py put it") + f" into {entry['copy']} and {entry['source']}, for the domain agent."
                   + (f" The handoff written from it is refused ({refused}): the setup run is continued for it." if back else "")
                   + (f" The handoff {destination.relative_to(root)} is pinned by {kept} and stands as it was"
                      + (f"; as it stands it is refused ({refused}), and the setup is not sent back for a file it cannot change."
                         if refused else ".") if entry.get("project") and kept else ""))
        if early_setup.adopted(entry):
            early_setup.change(entry, "consumed", consumedAt=now())
        if back:
            # Counted here, where the return is made: whoever continues the run, it is not sent back a second time.
            proof_line.owe(entry, run, "handoff", refused, legs=legs, at=now())
            queue_state.transition(entry, "retry-land", "queue", "phase owes another landing", step="setup-land")
            return {"project": entry["project"], "setupReturned": run,
                    "next": f"the handoff written when {run} landed is refused ({refused}): the setup run is continued for it, and lands again"}
        return None
    if name == "checkpoint":
        # The publication and the checkpoint are a later step's work for the landing the entry's last run made: timed
        # as a second line of that landing attempt (landing_timing.py), so that a wave's slowest stage can be told.
        last = (entry.get("runs") or {}).get("domain") or (entry.get("runs") or {}).get("generate")
        with following_landing(root, last) as timed:
            if entry.get("project") and entry.get("generatedBy"):
                import project_evidence
                import project_review
                directory = root / entry["project"]
                pair = project_evidence.load(directory / "comparison.json")
                if not (directory / "plan.json").is_file():
                    raise Problem(f"the domain run still owes the registered project plan at {entry['project']}/plan.json")
                try:
                    with timed("publication", "review"):
                        review = project_review.publish(root, pair, project_evidence.job_setup.queue_view())
                except (ValueError, OSError, KeyError, project_evidence.job_setup.Problem) as exc:
                    raise Problem(f"the Proof Workflow report could not be verified: {exc}") from None
                if review["state"] != "reported":
                    return {"project": entry["project"], "next": "wait for the project's verification job receipts"}
                with timed("commits", "review"):
                    commit(root, [entry["project"]], f"Publish the Proof Workflow review for {pair['url']}",
                           "The project review is rendered from the registered claims, setup handoff and collected evidence.")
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
    import landing_timing
    with landing_timing.attempt(single_run.Run(root, run).dir, run=run, following=True) as timing:
        yield timing.stage


def brief_place(s: dict, entry: dict) -> tuple[str | None, str | None]:
    """Where a list's generated brief is queued, as `placed` takes it: right after the list (generatedBrief=next), so
    that it is set up and proved before the next list starts, or at the end of the queue (generatedBrief=end)."""
    return ("after", entry["name"]) if s["generatedBrief"] == "next" else (None, None)


def written_brief(root: Path, data: dict, entry: dict) -> None:
    """The generated brief, landed: it is there, it is a brief, and it accounts for every pull request of the list.
    Its copy then goes beside the list, and that copy is queued as a brief of the user's, right after the list or at
    the end (generatedBrief), with the list's own settings but the generation's: its setup notes go there, and from
    there on nothing differs."""
    brief = root / entry["brief"]
    run = entry["runs"].get("generate")

    def again(why: str) -> Problem:
        # The run is continued and lands again: its next commits are not on the line yet.
        if "generate-land" in entry["done"]:
            queue_state.transition(entry, "retry-land", "queue", "phase owes another landing", step="generate-land")
        if run:
            single_run.Run(root, run).update(landed=None)
        return Problem(f"{why}: continue the generation run (`single_run.py generate {run}`), and when it has finished, "
                       f"`brief_queue.py next --finished` lands it again and checks the brief")
    if not brief.is_file():
        raise again(f"the generation run {run} landed no brief at {entry['brief']}")
    # Idempotent repeated landing: if this list already queued its active child, keep that single child and do not duplicate.
    if existing_child := entry.get("queued"):
        if any(row.get("name") == existing_child and row.get("generatedBy") == entry["name"] and row.get("state") != "removed"
               for row in dead_letter.everywhere(data)):
            return None
    text = brief.read_text()
    if durable_brief.is_durable_text(text):
        parsed_gen = durable_brief.parse(text, strict=True, root=root)
        body_for_check = parsed_gen["body"]
    else:
        body_for_check = re.sub(r"\A---[ \t]*\r?\n.*?\r?\n---[ \t]*(?:\r?\n|\Z)", "", text, flags=re.S)
    if not body_for_check.lstrip().startswith("# "):
        raise again(f"{entry['brief']} does not start with a title (`# ...`), as the handoff's format does")
    named = {k.lower() for k in pull_requests(body_for_check)}
    missing = [k for k in entry.get("pullRequests") or [] if k.lower() not in named]
    if missing:
        raise again(f"{entry['brief']} does not name {len(missing)} of the list's pull requests by URL "
                    f"({', '.join(missing[:5])}{'…' if len(missing) > 5 else ''})")
    if entry.get("routingFile") and not entry.get("project"):
        import project_evidence
        index = root / entry["routingFile"]
        if not index.is_file():
            raise again(f"freeze the ordered source routing at {entry['routingFile']}")
        document = project_evidence.load(index)
        source_text = (root / entry["copy"]).read_text()
        if durable_brief.is_durable_text(source_text):
            source_text = durable_brief.parse(source_text)["body"]
        source_urls = [project_pr.canonical(f"https://github.com/{a}/{b}/pull/{n}") for a,b,n in
                       PULL.findall(source_text)]
        rows = document.get("positions", [])
        try:
            brief_batch.check_routing(document, source_urls)
        except Problem:
            raise again("the routing record does not cover every pinned comparison in input order")
        queue_state.update_entry(entry, routingSha256=project_evidence.digest(index.read_bytes()))
        if all(r["routing"]["decision"] == "scope" for r in rows):
            for r in rows:
                pair = {"url":r["url"], "before":r["revisions"]["parent"], "after":r["revisions"]["fix"]}
                if project_routing.assess(pair, get=project_pr.github) != r["routing"]:
                    raise again("the source-only disposition differs from the original tree difference")
            queue_state.update_entry(entry, disposition="pinned-source")
            log(root,"source-handoff",entry["name"],routingSha256=entry["routingSha256"],positions=len(rows))
            commit(root,[entry["brief"],entry["routingFile"],LOG],"Complete the source-scoped aggregate review",
                   "The original tree differences qualified every input position without upstream setup or proof jobs.")
            return None
    if directory := entry.get("project"):
        pair = json.loads((root / directory / "comparison.json").read_text())
        if pair.get("blocker"):
            # Even a URL whose revisions are unavailable went to the brief author. Keep the authored
            # stop alongside the immediate review. A repeat that resolves the pair gets a new comparison.
            if pair["blocker"] not in body_for_check:
                raise again(f"record the first missing revision fact from {directory}/comparison.json")
            queue_state.update_entry(entry, generationStop=pair["blocker"])
            log(root, "brief", entry["name"], brief=entry["brief"], workflow="Proof Workflow", stoppedAt="revision discovery")
            dest = root / directory / "review.md"
            project_pr.atomic_text(dest, f"# Proof Workflow review\n\n{pair['url']}\n\nOpen at revision discovery. "
                                   f"{pair['blocker']}. [Generated brief]({os.path.relpath(brief, dest.parent)})\n")
            commit(root, [str(dest.relative_to(root)), entry["brief"], LOG], "Record the project's revision discovery stop",
                   f"The generated brief for {pair['url']} identifies the missing comparison. Its review can be reopened by URL.")
            return None
        for key in ("before", "after"):
            if pair[key] not in body_for_check:
                raise again(f"the Proof Workflow brief is missing its verified {key} revision {pair[key]}")
        if pair["setup"]["request"] not in body_for_check:
            raise again(f"the Proof Workflow brief must hand setup its request {pair['setup']['request']}")
    beside = Path(entry["beside"]).expanduser()
    if entry.get("intake"):
        text = brief_intake.generated(root, entry, body_for_check)
    if beside.exists() and beside.read_text() != text:
        raise Problem(f"{entry['beside']} exists and differs from the generated brief: move it away, then run `next` again")
    if entry.get("intake"):
        durable_brief.write_atomic(beside, text)
    else:
        beside.write_text(text)
    # What the brief shows of the four case rules is counted and said, and refuses nothing: a person compares it.
    queue_state.update_entry(entry, caseRules=case_rules(body_for_check))
    # So is what the brief names of the lookup of earlier work its author was told to run (earlier_work.py, VF-097
    # item 6), when the lookup is there beside it: a count for the watcher's judgment, and never a refusal.
    lookup = brief.with_name(brief.name.removesuffix(".md") + ".earlier-work.json")
    queue_state.discard_field(entry, "earlierWork", None)
    if lookup.is_file():
        try:
            queue_state.update_entry(entry, earlierWork=earlier_work.named(json.loads(lookup.read_text()), body_for_check))
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            queue_state.update_entry(entry, earlierWork={"unread": f"{lookup.relative_to(root)}: {type(e).__name__}: {e}"[:300]})
    log(root, "brief", entry["name"], brief=entry["brief"], copy=entry["beside"],
        pullRequests=len(entry.get("pullRequests") or []), caseRules=entry["caseRules"],
        **({"earlierWork": entry["earlierWork"]} if "earlierWork" in entry else {}))
    own = {} if entry.get("intake") else generated_settings(entry)
    where, other = brief_place(effective(data, entry), entry)
    made = make_entry(root, data, beside, f"{entry['name']}-brief", where, other, own)
    queue_state.update_entry(made, generatedBy=entry["name"])
    # It carries the same work on: the family its list was given, and a delegated case's membership, write scope and
    # view (the dispatcher copies the same for a case; a brief written from a list has only this).
    for key in ("family", "member", "work", "view"):
        if isinstance(entry.get(key), dict):
            queue_state.update_entry(made, **{key: json.loads(json.dumps(entry[key]))})
    if not entry.get(SETTINGS_BY) and not made.get("durableBrief"):
        queue_state.discard_field(made, SETTINGS_BY, None)  # the brief of a list queued before the kinds' settings resolves as its list does
    if entry.get("routingFile"):
        queue_state.update_entry(made, routingFile=entry["routingFile"], routingSha256=entry["routingSha256"])
    if entry.get("project"):
        queue_state.update_entry(made, project=entry["project"])
    queue_state.update_entry(entry, queued=made["name"])
    queue_state.update_entry(entry, queuedAt="next" if where else "end")
    queued(root, made, where, other,
           why=f"It was written by the generation run {run} from "
               + (f"the handoff {entry['source']}" if planned(entry) else f"the pull requests of {entry['source']}"))
    return None


def planned(entry: dict) -> bool:
    """A generation entry whose input is a handoff to plan from, not a list of pull requests (generateKind)."""
    return (entry.get("settings") or {}).get("generateKind", DEFAULTS["generateKind"]) != "pull-requests"


def generate_session(data: dict, s: dict) -> str | None:
    return queue_state.generation_session(data, s)


def record_generate_session(data: dict, s: dict, session: str | None) -> None:
    queue_state.remember_generation(data, s, session)


def review_session(data: dict, s: dict) -> str | None:
    sid = queue_state.review_session(data, s)
    if sid and queue_state.flag_of(data, sid):
        if s.get("reviewSession") == "previous":
            return None
        _check_unflagged_session(data, sid, "reviewSession")
    return sid


def record_review_session(data: dict, s: dict, session: str | None) -> None:
    queue_state.remember_review(data, s, session)


def generated_settings(entry: dict) -> dict:
    """A generated brief's settings: its list's own, but the generation's; and a brief, whatever it looks like (one
    that is only links and headings would otherwise be taken for another list). A planned brief is product work unless
    its handoff's settings say otherwise."""
    own = {**{k: v for k, v in entry.get("settings", {}).items() if not k.startswith("generate") and k != "earlySetup"}, "generate": "none"}
    if planned(entry):
        own.setdefault("kind", "product")
    return own


def steps_of(s: dict, *, review_required: bool = False) -> tuple[str, ...]:
    """A list of pull requests is done once its brief is written, landed, checked and queued (and develop has it);
    a brief has its setup phase, if any, its domain run, and its pre-landing review phase when configured."""
    if s.get("proofMode") == brief_batch.MODE:
        return tuple(f"{stage}-{edge}" for stage in brief_batch.STAGES for edge in ("start", "land"))
    if s["generate"] != "none":
        return STEPS_GENERATE + ("checkpoint",)
    domain = (("domain-start", "review-start", "final-start", "domain-land", "checkpoint", "cleanup")
              if (review_required or s.get("review", "none") != "none") else STEPS_DOMAIN)
    return (STEPS_SETUP if s["setup"] != "none" else ()) + domain


START_STEPS = ("generate-start", "setup-start", "domain-start", "review-start", "final-start")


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
OWN_CODE = (("llm-dlc/tools", "queue.schema.json"), ("llm-dlc/tools", "*.py"), ("llm-dlc/tools", "*.sh"), ("llm-dlc/tools/sync_commands", "*.py"),
            ("jobs", "*.py"), ("verification", "layout.py"), ("verification", "capture.py"))
HANDOVER_ENV = "ITL_QUEUE_NEXT_CARRY"  # where the call that handed over left what it had done, for the one it became
HANDOVER_LIMIT = 8
AS_COMMAND = False  # this file is the command at work (set under __main__): only a command can become another
NEXT_ARGV = ["next"]  # what the landed code is started with: the rest of this call, with no run left to speak for
ACCUMULATED = ("caseRules", "earlierWork")  # the report's maps that add up over a call; its other maps are states
STATE_MAPS = ("blocked", "waiting", "attention", "finished", "jobObservations")
OWN = None  # the call of `next` under way, for a step that asks whether it landed the queue's code (code_landed)
TURN = None  # the handover's lock as this `next` holds it: `doing` tells whoever waits what it is at
WORK = None  # the queue as this `next` works on it (Working): `sync` saves it between two steps of the dispatcher


def own_code_files(root: Path | None = None) -> list[Path]:
    root = Path(root or CODE_ROOT)
    return sorted({p for folder, pattern in OWN_CODE for p in (root / folder).glob(pattern) if not p.name.startswith("test_")})


def own_code_digest(root: Path | None = None) -> str | None:
    """One digest of the queue's code in a checkout (names and bytes), as the runner digests its own; None where it
    cannot be read."""
    import pipeline  # jobs/pipeline.py, on the path since proof_line was imported
    root = Path(root or CODE_ROOT)
    return pipeline.code_digest(root, own_code_files(root))


def own_code_committed(root: Path | None = None) -> bool | None:
    """Whether the queue's code in the checkout is its last commit's: none of its files changed or new in the working
    copy (an edit under way there is not a landing). None where git cannot say."""
    root = Path(root or CODE_ROOT)
    asked = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all", "--", *sorted({f for f, _ in OWN_CODE})],  # the folders: a new file counts
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if asked.returncode != 0:
        return None
    mine = {p.relative_to(root).as_posix() for p in own_code_files(root)}
    return not [line for line in asked.stdout.splitlines() if line[3:].strip().strip('"').split(" -> ")[-1] in mine]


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


def code_landed() -> bool:
    """Whether the call of `next` under way has landed code of the queue's own that it does not run: asked by the
    Proof Workflow's dispatch after each landing (proof_line.admit), which then takes no further step itself."""
    return OWN is not None and OWN.landed() is not None


def merged_report(before: dict | None, after: dict) -> dict:
    """One report of a call that handed over: what was done before it, then what the landed code did."""
    out = dict(after)
    for key, value in (before or {}).items():
        if key not in out:
            if isinstance(value, list) or key in ACCUMULATED:
                out[key] = value
        elif isinstance(value, list) and isinstance(out[key], list):
            out[key] = value + out[key]
        elif key in ACCUMULATED and isinstance(value, dict) and isinstance(out[key], dict):
            out[key] = {**value, **out[key]}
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
    """The queue for one round of a `next`: read, worked on outside the queue's lock, and saved when the round ends
    as it should (a round that raises saves nothing, as before; what the dispatcher saved between its steps stands)."""
    global WORK
    WORK = Working(root)
    try:
        with queue_state.collecting():
            yield WORK.data
            WORK.save()
    finally:
        WORK = None


def sync(data: dict) -> None:
    """Between two steps of the dispatcher: save the queue as it stands, and take in what another command changed."""
    if WORK is not None and data is WORK.data:
        WORK.save()


def save_admission(data: dict, admission: dict) -> bool:
    """Commit a whole-brief claim and its charge together, before asking the controller to start."""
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


def epoch() -> float:
    return time.time()


def write_setup_record(root: Path, entry: dict, run_name: str) -> list[str]:
    """Have the setup's record written by the tool that writes it (`jobs/setup.py record`), where the setup run landed
    without one: the files written, as paths in the checkout. The record is rendered from the request, the lock and
    the receipts, by no model, so the queue can write it as well as the setup's agent can, and no brief that
    delegated the case has to (Jackson Core #1825's parent rebuilt one from three passing receipts on 2026-12-06,
    and the watcher wrote the next from this checkout). Nothing is judged here: a record that says the setup
    incomplete is written all the same, and the handoff then says what it lacks."""
    setup = single_run.Run(root, run_name).read().get("setup") or {}
    if not setup.get("record"):
        return []
    page = root / setup["record"]
    if single_run.record_state(page.read_text() if page.is_file() else "")[0] == "written":
        return []
    comparison = f"{entry['project']}/comparison.json"
    try:
        named = json.loads((root / comparison).read_bytes()).get("setup") or {}
    except (OSError, ValueError):
        return []
    request = named.get("request")
    if not request or not (root / request).is_file():
        return []
    plain = {k: v for k, v in os.environ.items() if k not in ("ITL_SETUP_COMPARISON", "ITL_SETUP_ROUTING_INDEX")}
    # Read for this entry's own comparison (a later assessment reuses the first one's request), with the routing
    # index the setup run was given.
    mine = {**plain, "ITL_SETUP_COMPARISON": comparison,
            **({"ITL_SETUP_ROUTING_INDEX": json.dumps(setup["routingIndex"])} if setup.get("routingIndex") else {})}
    calls = [(mine, [request, "--into", setup["record"]])]
    if not named.get("created") and not (root / Path(request).parent / "setup-record.json").is_file():
        calls.insert(0, (plain, [request]))     # the request's own record, which the handoff reads and its own setup never wrote
    wrote, failed = [], None
    for env, args in calls:
        said = "python3 jobs/setup.py record " + " ".join(args)
        try:
            # The tool reads files and the queue's view, in seconds. A limit all the same: this is a step of the
            # queue's own call, which holds the queue's lock while it waits.
            ran = subprocess.run([sys.executable, str(root / "jobs/setup.py"), "record", *args], cwd=root, env=env, capture_output=True, text=True,
                                 stdin=subprocess.DEVNULL, timeout=300)
        except subprocess.TimeoutExpired:
            failed = {"command": said, "exit": None, "said": "it had not ended after 300 seconds, and was stopped"}
            break
        try:
            wrote += [path for path in json.loads(ran.stdout).get("record") or [] if path not in wrote]
        except (ValueError, AttributeError):
            # The request cannot be read as it stands (a `record` that only found the setup incomplete prints what it
            # wrote and exits 1: that is no failure of the tool). The notes step then says what the page lacks, as
            # before, and the log says why the tool wrote nothing: until 2026-12-06 its words were dropped.
            failed = {"command": said, "exit": ran.returncode, "said": " ".join((ran.stderr or ran.stdout).split())[-600:]}
            break
    if failed:
        log(root, "setup-record", entry["name"], run=run_name, failed=failed, **({"record": wrote} if wrote else {}))
        if wrote:
            # What an earlier call wrote (the request's own record) is kept: the notes step fails before its commit,
            # and the files would stay in the working copy as nobody's.
            commit(root, [LOG, *wrote], f"Keep the setup record written for {entry['name']}"[:72],
                   f"The setup run {run_name} landed without its record, and brief_queue.py had jobs/setup.py write it "
                   f"({', '.join(wrote)}). The next call, `{failed['command']}`, failed ({failed['said']}), so the record page is "
                   "still not written and the notes step says so; what was written is committed here.")
    return wrote


def set_aside(root: Path, data: dict, entry: dict, blocker: dict, report: dict | None = None, *, hold: dict | None = None,
              commit=None, log=None) -> dict:
    """Move an entry with a named blocker to the dead-letter list, and record it: a line of the log, an event in the
    case's assembly folder (a Proof Workflow entry), the commit of both. The queue then moves on."""
    commit, log = commit or globals()["commit"], log or globals()["log"]
    at = now()
    blocker = recordable(root, blocker)   # the queue's file keeps it, and every later record quotes it from there
    mark = dead_letter.put(root, data, entry, blocker, commit=line(root), at=at, hold=hold)
    held = dead_letter.held(root, entry)
    paths = [LOG]
    if entry.get("project") and entry.get("generation"):
        paths.append(proof_line.event(root, entry, "dead-letter", blocker.get("stage") or "queue", blocker.get("run") or entry["name"],
                                      operation=proof_line.digest([blocker, at, mark["commit"], len(entry.get("history") or [])])[:16],
                                      blocker=blocker, line=mark["commit"],
                                      **({"held": held} if held else {})))
    log(root, "dead-letter", entry["name"], blocker=blocker, line=mark["commit"], batch=mark.get("batch"),
        position=mark["position"], **({"held": held} if held else {}))
    commit(root, paths, f"Set the blocked entry {entry['name']} aside",
           f"{entry['name']} is blocked at {blocker.get('step') or blocker.get('stage')}: {blocker['why']}. It leaves the brief "
           f"queue for the dead-letter list, with its state, its records and its place, so that the queue reaches what is "
           f"behind it. After each landing its blocker is asked again against the landed line"
           + (f"; it is held there ({held.get('reason') or held.get('until')})." if held else "."))
    give_back(root, entry)
    if report is not None:
        report.setdefault("deadLettered", []).append({"name": entry["name"], "blocker": blocker, **({"held": held} if held else {})})
    return mark


def refresh_handoffs(root: Path, entries: list[dict]) -> list[str]:
    """Write each of these entries' setup handoff again from the setup's record (project_evidence.write_handoff), as
    the setup's landing wrote it. Returns the files written. An entry whose handoff cannot be written keeps the one
    it has, and its blocker says why."""
    if not entries:
        return []
    import project_evidence
    written, view = [], None
    for e in entries:
        try:
            pair = json.loads((root / e["project"] / "comparison.json").read_bytes())
            view = view or project_evidence.job_setup.queue_view()
            written.append(str(project_evidence.write_handoff(root, pair, view)))
        except (OSError, ValueError, KeyError, project_evidence.job_setup.Problem):
            continue
    return written


def recheck(root: Path, data: dict, report: dict | None = None, *, commit=None, log=None, api=None, refresh=None) -> list[dict]:
    """Ask every entry of the dead-letter list again whether its blocker stands, when the queue has made a landing
    since it was last asked. One the line has unblocked returns to the queue, and its record names the commit the
    line was at after that landing. A commit that is no landing of the queue's (the queue's own log, a session's
    commit on the line) asks nothing again: `release NAME` does, for one entry."""
    if not data.get(dead_letter.LIST):
        return []
    count = dead_letter.landings(data)
    if data.get("deadLetterChecked") == count:
        return []
    at_line = (data.get("landings") or {}).get("commit") or line(root)
    commit, log = commit or globals()["commit"], log or globals()["log"]
    # An entry that waits on its setup: the handoff is written again from the setup's record as the line has it, so
    # that a short setup cycle (a task added, a mapping recorded, the plan revised) is read, and no new setup is needed.
    # Not for a member of a sealed round, which stays as its round recorded it, and not where a view that is out pins
    # the handoff: a file a declared view names with its digest is not rewritten under it (on 2026-12-06 this
    # rewrite changed the handoff round 3's view had pinned an hour before, and the round's member was refused).
    pinned = pinned_by_views(root, data)
    waiting = [e for e in data[dead_letter.LIST] if e[dead_letter.LIST]["blocker"]["kind"] == "handoff"
               and not dead_letter.held(root, e) and not dead_letter.closed_with_round(data, e)]
    kept = [{"entry": e["name"], "path": path, "pinnedBy": pinned[path]} for e in waiting
            for path in (f"{e['project']}/handoff.json", f"{e['project']}/setup-stop.json") if path in pinned]
    if kept and report is not None:
        report.setdefault("handoffsKept", []).extend(row for row in kept if row not in report.get("handoffsKept", []))
    rewritten = (refresh or refresh_handoffs)(root, [e for e in waiting if e["name"] not in {row["entry"] for row in kept}])
    back = queue_blockers.recheck(root, data, api or sys.modules[__name__], at_line, now(), count)
    queue_state.set_queue_fields(data, deadLetterChecked=count)
    if rewritten:
        commit(root, rewritten, "Write the setup handoff of a blocked entry again",
               "An entry of the brief queue's dead-letter list waits on its setup's handoff. After a landing the handoff is "
               "written again from the setup's record as the line has it (a task added, a mapping recorded, a plan revised), "
               "and the domain gate is asked again.")
    for row in back:
        entry = next(e for e in data["entries"] if e["name"] == row["name"])
        paths = [LOG]
        if entry.get("project") and entry.get("generation"):
            paths.append(proof_line.event(root, entry, "unblocked", row["blocker"].get("stage") or "queue", entry["name"],
                                          operation=proof_line.digest([str(at_line), len(entry.get("history") or [])])[:16],
                                          blocker=row["blocker"], unblockedBy=at_line, blockedAt=row["blockedAt"]))
        log(root, "unblocked", row["name"], unblockedBy=at_line, blocker=row["blocker"], blockedAt=row["blockedAt"])
        commit(root, paths, f"Return {row['name']} from the dead-letter list",
               f"The landed line at {str(at_line)[:12]} no longer holds what blocked {row['name']} at "
               f"{row['blocker'].get('step') or row['blocker'].get('stage')} ({row['blocker']['why']}): it is back in the "
               f"brief queue at its place, with its records, and nothing of it that landed is run again.")
    if back and report is not None:
        report.setdefault("unblocked", []).extend(back)
    return back


def pinned_by_views(root: Path, data: dict) -> dict[str, str]:
    """The files that a view which is out names with their digests, each with who pins it: the views of a round that
    is staged (its declaration as the checkout holds it) or released and not sealed (its members' entries). The queue
    writes none of them again while the view is out: a new handoff is a new assessment's, at a path of its own."""
    out = {}
    for entry in dead_letter.everywhere(data):
        staged = entry.get("staged")
        if staged and entry.get("state") not in ("done", "removed"):
            # The declaration is where `delegate` wrote it: in the parent's own checkout until its phase has landed.
            folders = [root]
            for run in (entry.get("runs") or {}).values():
                try:
                    folder = single_run.Run(root, run).read().get("folder")
                except (OSError, ValueError):
                    folder = None
                if folder:
                    folders.append(Path(folder))
            declaration = None
            for folder in folders:
                try:
                    declaration = rounds.normalized(json.loads((folder / staged["declaration"]).read_bytes()))
                    break
                except (OSError, ValueError):
                    continue
            for name, view in ((declaration or {}).get("views") or {}).items():
                for asset in view.get("assets") or []:
                    out.setdefault(asset["path"], f"the view {name} of round {staged['round']} of {entry['name']} (staged)")
        member = entry.get("member") or {}
        if member and entry.get("state") not in ("done", "removed") and dead_letter.round_of(data, entry).get("state") not in ("sealed", "abandoned"):
            for asset in (entry.get("view") or {}).get("assets") or []:
                out.setdefault(asset["path"], f"the view {(entry.get('view') or {}).get('name')} of round {member.get('round')} of {member.get('parent')}")
    return out


def sweep(root: Path, data: dict, report: dict | None = None) -> list[str]:
    """Set aside every Proof Workflow entry before whose next step a check refuses that needs nothing run (a frozen
    routing that leaves the change open, a setup handoff the domain gate refuses), wherever it stands in the queue:
    the dispatcher does it for the entries it has reached, and an entry behind a brief would otherwise hold the queue
    on the day the queue reaches it, and count as an open case until then. An entry with a run under way is left."""
    if not data.get("assembly"):
        return []
    gone = []
    for e in list(data["entries"]):
        if e["state"] in ("done", "removed") or not e.get("project") or e.get("supersededBy"):
            continue
        if any(run_state(root, r) == "running" for r in (e.get("runs") or {}).values()):
            continue
        _, blocker = named_blocker(root, data, e)
        if blocker and not blocker["why"].startswith("its records could not be read"):
            set_aside(root, data, e, blocker, report)
            gone.append(e["name"])
    return gone


def land_refusal(root: Path, entry: dict, run_name: str | None) -> str | None:
    """Whether the landing of a phase would still be refused, without landing anything: the checks a landing makes
    before it moves the line that can be made apart from it (uncommitted files in the run's workspace; a decision in
    its line that no person is recorded as having taken, `sync.py decisions`; a conflict with the line as it is, by
    a merge made beside every working copy; the phase's allowed outputs). None when none of them refuses, which is
    not a promise that the landing goes through: a refusal that none of these reproduces stands until a person
    releases its entry (dead_letter.still_blocked, `askable`)."""
    if not run_name:
        return None
    run = single_run.Run(root, run_name)
    data = run.read()
    workspace, folder = data.get("workspace"), data.get("folder")
    if not workspace or not folder or not Path(folder).is_dir():
        return f"the workspace of {run_name} is gone: its landing cannot be asked again"
    if left := single_run.uncommitted(Path(folder)):
        return f"the workspace {workspace} has uncommitted files ({', '.join(left[:5])})"
    try:
        incoming = landing.commit_id(root, f"{workspace}@-")
        tool = root / "llm-dlc/tools/sync.py"
        if tool.exists():
            asked = subprocess.run([sys.executable, str(tool), "decisions", "--at", f"{workspace}@-"], cwd=root, capture_output=True,
                                   text=True, stdin=subprocess.DEVNULL)
            if asked.returncode:
                return (f"the workspace {workspace}'s line changes what only a person decides: "
                        f"{(asked.stdout or asked.stderr).strip()[-600:]}")
        ours = landing.commit_id(root, "@-")
        if not landing.is_ancestor(root, incoming, ours) and not landing.is_ancestor(root, ours, incoming):
            if meet := [f for f in landing.trial_merge(root, ours, incoming) if not landing.generated(f)]:
                return f"the merge of {workspace}'s line conflicts in {', '.join(meet[:8])}"
        if workspace.startswith("proof-line-"):
            landing.phase_files(root, Path(folder), landing.phase_scope(root, run, Path(folder)), incoming)
    except (ValueError, run_common.Problem, subprocess.CalledProcessError) as exc:
        return str(exc)
    return None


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


def cmd_next(root: Path, finished: bool, *, acknowledge=None, parked=None, resume_run=None, wait: float | None = None) -> dict:
    from writer_workspace import configured

    def dispatch(root, finished, carried, **options):
        # Selection, resolution of a bare --finished and execution share the
        # handover lock, including a restart into code the phase just landed.
        carry = (carried or {}).get("finish")
        if isinstance(finished, str) and not carry:
            if result := early_dispatch.accept(sys.modules[__name__], root, finished):
                return result
        if not (finished or acknowledge or carry) or not (authority := configured(root)):
            return next_steps(root, finished, carried, **options)
        import writer_runs

        def advance(selection):
            OWN.finish = selection
            # A handover already consumed the original finish. Its remaining
            # steps must not apply that verdict to the next phase.
            return next_steps(root, selection["run"] if finished and not carry else False, carried, **options)

        return writer_runs.finish(authority, root, finished, acknowledge, advance, bind=True, carry=carry)

    result = queue_dispatch.advance(root, finished, begin=next_context, steps=dispatch, merge_report=merged_report,
                                    acknowledge=acknowledge, parked=parked, resume_run=resume_run, wait=wait)
    if not any(key in result for key in ("busy", "refused", "failedAt", "logNotCommitted")):
        if events := early_dispatch.poll(sys.modules[__name__], root):
            result["preparations"] = events
    return result


# -- a wait on the queue itself

# What a look of `watch` returns at once: something was landed, started, settled, set aside or returned.
WATCH_EVENTS = ("preparations", "steps", "startedRuns", "started", "reviewPending", "finalPending", "done", "deadLettered", "unblocked", "refusedLandings", "families", "released",
                "settledRounds", "awaitingRounds", "budgetStopped", "reconciled", "handoffsKept", "failedAt", "heldAfter")
WATCH_LOOK = 30.0


def polls(data: dict) -> bool:
    return queue_dispatch.polls(data)


def nonblocking_next(root: Path):
    return cmd_next(root, False, wait=0)


def watch_look(root: Path) -> dict | None:
    """One look of `watch`: tend the verification job queue (collecting finished jobs, admitting readiness
    resolutions, and starting the runner when queued pin/resolution/proof jobs wait), poll the dispatcher where
    it has entries to work on (a phase that ended by itself is landed and the next one admitted, as `single_run.py
    wait` does at each of its looks), then say what happened and what stands that someone has to hear of, each
    standing thing once: a phase that has ended and is not landed (it waits on its own jobs, or it stopped in a
    way that takes judgment, or it is a brief's own run, which the watcher hands over), a round's problem, and
    the dispatcher's calls for attention. None when there is nothing to say."""
    import queue_keeping
    tended = queue_keeping.tend_watch(root)
    data = read(root)
    dispatches = polls(data) and (bool(data.get("assembly")) or any(e.get("wholeBrief") for e in families.live(data)))
    report = cmd_next(root, False, wait=0) if dispatches else {}
    polled = dispatches and report.get("busy") is None
    if not polled:
        report = {}
    events = {key: report[key] for key in WATCH_EVENTS if report.get(key)}
    data = read(root)
    try:
        before = json.loads(data.get("watchSaid") or "{}")
    except ValueError:
        before = {}
    # What a `next` reports stands until the next one that ran says otherwise: a look that polled nothing (another
    # `next` was at work, or there was nothing to poll) has no word on it, and must not make it new again.
    of_next = ({"attention": report.get("attention") or {}, "roundProblems": sorted(report.get("roundProblems") or []), "refused": report.get("refused")}
               if polled else {key: before.get(key) for key in ("attention", "roundProblems", "refused")})
    observations = dict(report.get("jobObservations") or {})
    collector = machine_budget.collector_observations(root)
    if collector:
        observations["collector"] = collector
    actions = {json.dumps([row["job"], row["reason"], row.get("hook"), row.get("occurrence")]): row
               for rows in observations.values() for row in rows if row["level"] == "action"}
    if not polled:
        actions.update({k: v for k, v in (before.get("jobActions") or {}).items() if v["source"] != "collector"})
    waits = {entry["name"] for entry in data.get("entries", []) if entry.get("waiting")}
    waits.update(report.get("waiting") or {})
    waits.update(row["job"] for rows in observations.values() for row in rows if row["reason"] == "waiting-for-proving-session")
    unlanded = [row for row in round_handoff.unlanded(sys.modules[__name__], root, data) if row["entry"] not in waits]
    standing = {"unlanded": [{k: v for k, v in row.items() if k != "minutes"} for row in unlanded],
                "jobActions": actions,
                "attention": of_next.get("attention") or {}, "roundProblems": of_next.get("roundProblems") or [], "refused": of_next.get("refused")}
    said = json.dumps(standing, sort_keys=True)
    fresh = said != data.get("watchSaid")
    if fresh:
        with locked(root) as mine:
            fresh = said != mine.get("watchSaid")
            if fresh:
                try:
                    before = json.loads(mine.get("watchSaid") or "{}")
                except ValueError:
                    before = {}
                from writer_workspace import configured
                if authority := configured(root):
                    import writer_attention
                    writer_attention.observe(authority, before, actions, observations)
                queue_state.set_queue_fields(mine, watchSaid=said)
    flags = {}
    if fresh:
        for key in ("attention", "roundProblems", "refused", "unlanded"):
            value, prior = standing[key], before.get(key)
            if key == "attention":
                value = {k: v for k, v in value.items() if (prior or {}).get(k) != v}
            elif isinstance(value, list):
                value = [item for item in value if item not in (prior or [])]
            elif value == prior:
                continue
            if value:
                flags[key] = value
    if fresh and (added := [value for key, value in actions.items() if key not in (before.get("jobActions") or {})]):
        flags["jobActions"] = added
    if flags.get("unlanded"):
        flags["unlanded"] = [row for row in unlanded if {k: v for k, v in row.items() if k != "minutes"} in flags["unlanded"]]
    if not dispatches and early_setup.relevant(data):
        if activity := early_dispatch.poll(sys.modules[__name__], root):
            events["preparations"] = activity
    if intake := brief_inbox.notice(root, data):
        flags["intake"] = intake
    if not events and not flags and not tended:
        return None
    return {"kind": "queue", **events, **({"flags": flags} if flags else {}),
            **({"queueTended": tended} if tended else {}),
            **({"jobObservations": observations} if observations else {}),
            **({"next": report["next"]} if report.get("next") else {}),
            "note": "what the queue did by itself is above; a phase under `flags.unlanded` has ended and is not landed: one that waits "
                    "on its own jobs is continued when they are back, one that stopped otherwise is yours (`single_run.py start RUN`, "
                    "or `brief_queue.py next --finish RUN GENERATION`; a brief's own run: `brief_queue.py next --finished`)"}


def cmd_watch(root: Path, timeout: float, interval: float = WATCH_LOOK) -> tuple[int, dict]:
    """`watch`: block until the queue has something to say, looking every INTERVAL seconds (watch_look), for TIMEOUT
    seconds at most. For the watcher of a queue no run of which is its own to wait on: a brief that waits for its
    round holds no run, and `single_run.py wait` of an ended run returns at once. Run as a background task."""
    until = time.monotonic() + timeout
    interval = max(1.0, interval)   # a look is a whole `next`: never one after the other without a pause
    while True:
        seen = watch_look(root)
        if seen is not None:
            return 0, seen
        if time.monotonic() >= until:
            return 3, {"kind": "nothing", "note": "nothing yet: watch again"}
        time.sleep(max(0.0, min(interval, until - time.monotonic())))


# What a `next` says of families and rounds, beside the dispatcher's own report.
ROUND_REPORT = ("families", "released", "settledRounds", "awaitingRounds", "budgetStopped", "roundProblems")


def next_steps(root: Path, finished: bool, carried: dict | None = None, *, acknowledge=None, parked=None, resume_run=None) -> dict:
    # Nothing is recorded on a line with an unresolved conflict: not the inbox's briefs, not a step, not the log.
    if refusal := conflict_refusal(root, "next"):
        return refusal
    # The external compatibility inbox is explicit. Ordinary drops require a watcher decision.
    report = {"inbox": take_inbox(root) if os.environ.get("BRIEF_QUEUE_INBOX") else [], "done": [], "steps": []}
    admitted = None
    pending = None  # the queue's code as a landing of this call left it, to hand over to once the queue is saved
    # Several agents of one kind (lane): `--finished RUN` names the run that has finished when more than one is under
    # way, `speaks_for` is the entry it speaks for, and `visited` the entries of the lane this call has taken as far
    # as they go. With one entry in the lane, which is every queue whose kinds have no count, none of them matters.
    named, finished = (finished if isinstance(finished, str) else None), bool(finished)
    speaks_for, visited, several = None, set(), False
    turns = 0  # how often this call went from one family's dispatch to a look at the selection

    def so_far() -> dict:
        mine = report if admitted is None else {**admitted, **{k: report[k] for k in ("reconciled", "forTheUser", "handoverRefused", *ROUND_REPORT) if k in report}}
        if admitted is not None:
            # What this call's own re-check and sweep did (before the dispatcher took over) joins what the dispatcher
            # did: an entry set aside or returned is said whoever did it.
            for key in ("deadLettered", "unblocked"):
                rows = [*(report.get(key) or []), *(admitted.get(key) or [])]
                if rows:
                    mine[key] = [row for i, row in enumerate(rows) if row not in rows[:i]]
        return merged_report((carried or {}).get("report"), mine)

    while True:
        if pending:
            # Does not return when it hands over: the landed code then does everything below, from the queue as saved.
            report.setdefault("handoverRefused", []).append(hand_over(root, OWN, pending, so_far()))
            pending = None
        # Before anything is dispatched, in either queue mode and held or not: an entry whose review is landed and
        # reported is settled, and nothing starts for it. Each time round, since a landing this call made may have
        # brought the review.
        if settled := settle_reported(root):
            report.setdefault("reconciled", []).extend(settled)
            report.setdefault("forTheUser", []).extend(
                f"{row['name']} is settled without a run: its review is landed ({row['review']} at {row['commit'][:12]}), "
                f"{REPORTED_NOTE}" for row in settled)
        # A round a brief delegated (round_handoff.py): each membership of a released round gets its entry and its
        # record, and a round whose members have all a landed report or a disposition gets its one results receipt.
        # Both find what is done already, so a call cut off anywhere is finished by the next.
        for task in (round_handoff.release, round_handoff.settle):
            try:
                task(sys.modules[__name__], root, report)
            except (Problem, rounds.Problem, families.Problem, OSError, ValueError) as exc:
                report.setdefault("roundProblems", []).append(f"{task.__name__}: {exc}")
        with worked(root) as data:
            # After a landing, every entry of the dead-letter list is asked again: one the line has unblocked is back
            # in the queue, at its place, before the entry that is due is chosen.
            recheck(root, data, report)
            sweep(root, data, report)
            # Whom the queue works for now: the active family keeps its turn, or the next one begins (families.py).
            # A word for a run of the active family is that family going on: the selection is not made over it (a
            # family that waits for a person would give its turn up in the very call that brings the person's word,
            # and the word would be refused as stale).
            spoken = (acknowledge or parked or resume_run or [None])[0]
            owner = spoken and next((e for e in dead_letter.everywhere(data) if spoken in (e.get("runs") or {}).values()), None)
            turn(root, data, report, {"steps": 1} if owner and families.key_of(owner) == families.active(data) else None)
            working = lane(data)
            batch_head = working[0]["name"] if working and working[0].get("wholeBrief") else None
            batch_results = batch_queue.poll(sys.modules[__name__], root, data, batch_head, finished)
            if batch_results:
                report["briefPhases"] = batch_results
                for brief_name, action in batch_results.items():
                    if action.get("started"):
                        report.setdefault("startedRuns", []).append(action["started"])
                    if action.get("landed") or action.get("sealed"):
                        report["steps"].append(f"{brief_name} {action.get('landed') or action.get('sealed')}")
                    if action.get("complete") and brief_name == batch_head:
                        report["done"].append(brief_name)
                if batch_head:
                    action = batch_results[batch_head]
                    report["next"] = action.get("reason") or action.get("blocked") or f"watch the whole-brief phases of {batch_head}"
                    break
                if named and any(named in e.get("runs", {}).values() for e in data["entries"] if e.get("wholeBrief")):
                    finished, named = False, None
                working = lane(data)
            several = len(working) > 1
            if finished and speaks_for is None and working and not (working[0].get("project") and data.get("assembly")):
                speaks_for = finished_entry(root, data, working, named)
            # The entry `--finished` speaks for first, so that what has finished lands before anything else starts;
            # then the entries of the lane in the queue's order, each once.
            entry = (next((e for e in working if finished and e["name"] == speaks_for and e["name"] not in visited), None)
                     or next((e for e in working if e["name"] not in visited), None))
            if acknowledge or parked or resume_run:
                # A word for a run of a parked family is stale: nothing of it is continued or landed until its
                # family is active again, and what its jobs returned is kept until then. Said before anything else:
                # a word that is dropped with "nothing to start" would look taken.
                if owner is not None and (stale := families.refusal(data, owner, f"`next` for the run {spoken}")):
                    sync(data)   # a selection this call made is on record and in the log: saved, not made and logged again
                    raise Problem(stale)
            if entry is None and working:
                break  # every entry of the lane has been taken as far as it goes
            if entry is None and families.live(data):
                # Nothing of the active family can be at work: its brief waits for the round it delegated, and
                # nothing of the round is in the queue to start.
                out_ = [f"{e['name']} waits for its round {e['awaiting']['round']}" for e in data["entries"] if families.waiting_parent(e)]
                kept = (data.get("families") or {}).get("kept")
                parks_ = "; ".join(f"{key}: {families.park_text(data, key).split(';')[0]}" for key in families.parks(data))
                report["next"] = ((f"nothing starts: no family has a turn" + (f" ({parks_})" if parks_ else "")
                                   if not families.active(data) else
                                   f"nothing to start for the family {families.active(data)}: " + ("; ".join(out_) or "its entries wait"))
                                  + (f"; nothing of another family starts, since {kept['by']} holds the queue once it is done (holdAfter=yes)"
                                     if kept else "")
                                  + " (`brief_queue.py rounds`, `brief_queue.py families`)")
                break
            if entry is None:
                count = sum(not e[dead_letter.LIST].get("archive") for e in data.get(dead_letter.LIST, []))
                report["next"] = ("the queue is empty: nothing to start" if not count else
                                  f"nothing to start: the queue's {count} other entr"
                                  f"{'y is' if count == 1 else 'ies are'} in the dead-letter list (`brief_queue.py list`)")
                break
            if entry.get("project") and data.get("assembly"):
                if finished and not acknowledge:
                    raise Problem("finish the exact project run with --finish RUN GENERATION")
                took = proof_line.admit(root, data, sys.modules[__name__], proof_line.HostBudget(root),
                                        acknowledge=acknowledge, parked=parked, resume=resume_run, only=families.in_scope)
                # A landing of its own that changed the queue's code ends its dispatch there (code_landed): the
                # queue is saved as it leaves this block, and the landed code admits what is next.
                pending = OWN.landed() if took.pop("codeLanded", None) and OWN else None
                if admitted is None:
                    admitted = took
                else:
                    # A call that dispatched for one family and then for the next reports both: the first one's
                    # entries keep what was said of them (who waits, who needs a person, who is blocked), and the
                    # entries just dispatched have what this dispatch said, as a state is the latest word.
                    again = {e["name"] for e in families.scope(data)}
                    kept = {key: {name: why for name, why in admitted[key].items() if name not in again}
                            for key in STATE_MAPS if isinstance(admitted.get(key), dict)}
                    admitted = merged_report(admitted, took)
                    for key, rows in kept.items():
                        if rows:
                            admitted[key] = {**rows, **(admitted.get(key) if isinstance(admitted.get(key), dict) else {})}
                if pending:
                    finished, acknowledge, parked, resume_run = False, None, None, None
                    continue
                said = str(took.get("next") or "")
                if "budget" in said and "exhausted" in said and (stopped_ := round_handoff.budget_stop(sys.modules[__name__], root, data, said)):
                    report.setdefault("budgetStopped", []).extend(stopped_)   # a round declared {"budget": "seal"} returns with what it has
                # The family's turn may have ended with what was just landed, or the family cannot go on: the next
                # family is taken up in this call. A few times at most: a queue whose every family waits comes to rest.
                turns += 1
                if turns <= 4 and (turn(root, data, report, {"started": len(took.get("startedRuns") or []), "steps": len(took.get("steps") or []),
                                                             "next": took.get("next")}) or report.get("budgetStopped")):
                    finished, acknowledge, parked, resume_run = False, None, None, None
                    continue
                break
            if acknowledge or parked or resume_run:
                raise Problem("that project run is outside the active Proof Workflow entries")
            s = as_agent(data, entry, effective(data, entry), working)
            its = finished and entry["name"] == speaks_for  # whether `--finished` speaks for this entry's run
            # An older dispatcher completed review-start on launch failure. A resumed waiver also
            # has to match the workspace again if landing was interrupted.
            if (its and entry.get("state") == "domain" and "review-start" in entry["done"]
                    and "domain-land" not in entry["done"] and not entry["runs"].get("review")
                    and (entry.get("reviewNote") or {}).get("status") in ("warning", "waived", "skipped")):
                queue_state.transition(entry, "retry-review", "queue", "recheck unstarted review before landing")
            todo = [n for n in _entry_steps(root, entry, s) if n not in entry["done"]]
            stop = None
            for name in todo:
                if name in entry["done"]:
                    continue
                if name == "final-start" and (not entry["runs"].get("review") or "domain-land" in entry["done"]):
                    # A skipped/waived review and an already landed brief owe no return to the author.
                    continue
                if name in START_STEPS and name not in ("review-start", "final-start") and (data.get("hold") or families.park_hold(data)):
                    # Held: what had finished is landed, checkpointed and cleared above; nothing new starts. The same
                    # for the active family when it is parked in the middle of its turn.
                    stop = "held"
                    held = {"brief": entry["name"], "heldAt": name, "hold": data.get("hold") or families.park_hold(data)}
                    break
                if name in START_STEPS and (awaited := generator_wait(root, entry)):
                    # The run that submitted this entry produces its review itself. One after the other, the queue
                    # waits for it here and starts nothing behind it either: that run is at work on this machine,
                    # and a brief started past the entry would run out of the order the queue was given.
                    stop = "waiting"
                    waits = {"brief": entry["name"], "waitingAt": name, "waitingFor": entry["generatorRun"]["run"], "next": awaited}
                    break
                try:
                    if name == "domain-start" and (entry.get("awaiting") or {}).get("settled"):
                        # Its round is back: the brief is started again, once for the round's seal (round_handoff.resume).
                        stop = round_handoff.resume(sys.modules[__name__], root, data, entry, s)
                    elif name == "checkpoint" and not entry.get("project") and (
                            handed_ := round_handoff.handoff_due(sys.modules[__name__], root, data, entry)) is not None:
                        # Its run landed with a round declared: the brief waits for it, or says what it needs to be told.
                        stop = handed_
                        queue_state.discard_field(entry, "problem", None)   # of a handoff that failed before (the declaration was not on the line yet)
                    else:
                        stop = step(root, data, entry, s, name, finished and its)
                except (Problem, rounds.Problem) as e:
                    queue_state.update_entry(entry, problem=f"{name}: {e}")
                    report.update(brief=entry["name"], failedAt=name, problem=str(e),
                                  next="fix what it names, then run `brief_queue.py next` again: it carries on from this step")
                    stop = "failed"
                    break
                if name == "final-start" and stop is None:
                    # Nothing to return to the author, or the original session was unavailable.
                    continue
                if isinstance(stop, dict) and stop.get("_held"):
                    stop = "held"
                    held = {"brief": entry["name"], "heldAt": name, "hold": data.get("hold") or families.park_hold(data)}
                    break
                if stop is not None and name in START_STEPS and "started" in stop:
                    phase = name.split("-")[0]
                    if entry["runs"].get(phase) not in (None, stop["started"]):
                        raise Problem(f"the controller started {stop['started']} but the entry names another {phase} run")
                    queue_state.bind_run(entry, phase, stop["started"])
                    queue_state.transition(entry, "step-finished", "queue", "completed queue step", step=name)  # the start is the step; the run is what comes after it
                    queue_state.discard_field(entry, "problem", None)
                    # The controller reply belongs to the same recovery intent as the phase and session.
                    WORK.records.append(dict(time=now(), action="start", name=entry["name"], by=who(),
                                             run=stop["started"], session=stop.get("session"),
                                             family=families.key_of(entry), turn=(data.get("families") or {}).get("epoch"),
                                             **{k: stop[k] for k in ("handover", "generatorRun", "ranWith", "forkOf",
                                                                    "forkedAt", "round", "sessionChange") if k in stop}))
                if stop is not None:
                    break
                queue_state.transition(entry, "step-finished", "queue", "completed queue step", step=name)
                queue_state.discard_field(entry, "problem", None)
                report["steps"].append(f"{entry['name']}: {name}")
                finished = finished and name not in ("generate-land", "setup-land")  # --finished speaks for the run that had stopped
                if name.endswith("-land") and OWN and (pending := OWN.landed()):
                    stop = "handover"  # the landing brought the queue's own code: the steps after it are that code's
                    break
            if entry.get("agent") and not entry.get("runs") and not entry.get("done"):
                queue_state.discard_field(entry, "agent")  # it did not begin after all (a hold, a wait, a start that failed): decided when it does
            name = entry["name"]
            if stop is None:
                queue_state.transition(entry, "complete", "queue", "workflow complete")
                queue_state.update_entry(entry, ended=now())
                report["done"].append(name)
                # The forks that served its rounds end with the brief (proving.py: the life `brief`).
                ended_ = proving.parent_ended(data, name, at=now())
                for closed_ in ended_:
                    log(root, "proving-session-ended", name, **closed_)
                if ended_:
                    fork_record_refresh(root, data, families.key_of(entry), f"The brief {name} ended, and its forks with it.")
                if s.get("holdAfter") == "yes" and not data.get("hold"):
                    queue_state.transition(data, "hold", "queue", "holdAfter", record={"since": now(), "by": f"the queue, after {name} (holdAfter=yes)",
                                    "reason": f"{name} is done: a person looks at it before the next brief starts"})
                    report["heldAfter"] = name
                made = entry.get("queued")
                made_at = "right after it" if entry.get("queuedAt") == "next" else "at the end"
                rules = entry.get("caseRules")
                reuse = entry.get("earlierWork")
                review_note = entry.get("reviewNote")
        if stop == "handover":
            continue  # with the queue saved: handed over at the top, or gone on with as it is
        if stop == "failed":
            log(root, "failed", name, step=report["failedAt"], problem=report["problem"])
            break
        if stop == "held":
            report.update(**held, next=(f"{held['hold']['reason']}: {held['heldAt']} of {name} waits for it" if held["hold"].get("family") else
                                        f"the queue is held (since {held['hold']['since']}"
                                        + (f": {held['hold']['reason']}" if held["hold"].get("reason") else "")
                                        + f"): {held['heldAt']} of {name} waits for `brief_queue.py resume`"))
            log(root, "held", name, step=held["heldAt"])
            break
        if stop == "waiting":
            report.update(**waits)  # nothing changed, so the log gets no line
            break
        if stop is None:
            log(root, "done", name)
            if made:
                report.setdefault("queued", []).append(made)
                report.setdefault("forTheUser", []).append(
                    f"{name}'s brief is written and queued {made_at} as {made}; it is on develop: review it whenever "
                    f"you like, before its setup phase starts or while it runs")
                if rules:
                    report.setdefault("caseRules", {})[made] = rules
                    report["forTheUser"].append(f"{made}, by the four case rules its author was given: {rules_note(rules)}")
                if reuse:
                    report.setdefault("earlierWork", {})[made] = reuse
                    report["forTheUser"].append(
                        f"{made}, by the lookup of earlier work beside it: " + (earlier_work.named_note(reuse) if "unread" not in reuse
                                                                               else f"it could not be read ({reuse['unread']})"))
            else:
                report.setdefault("forTheUser", []).append(
                    f"{name} is landed and on develop: promoting main and running the default tests are yours to decide")
                if (final_note := entry.get("finalNote") or {}).get("status") == "warning":
                    report["forTheUser"].append(f"{name}: final review warning — {final_note['reason']}")
                if review_note:
                    status_ = review_note.get("status")
                    if status_ == "warning":
                        report["forTheUser"].append(f"{name}: pre-landing review warning — {review_note.get('reason')}")
                    elif status_ == "waived":
                        report["forTheUser"].append(f"{name}: pre-landing review waived ({review_note['reason']})")
                    elif status_ == "skipped":
                        report["forTheUser"].append(f"{name}: pre-landing review skipped ({review_note.get('reason')})")
                    elif status_ == "ok" and review_note.get("mirrored"):
                        report["forTheUser"].append(f"{name}: pre-landing review notes mirrored to {review_note['mirrored']}")
            finished = False
            continue
        if "awaiting" in stop:
            # The brief waits for the round it delegated: its cases are released and dispatched in this same call.
            report.setdefault("awaitingRounds", []).append({"brief": name, **stop})
            visited.add(name)
            finished = False
            continue
        if not visited:
            report.update(brief=name, **stop)
        else:  # a further entry of the lane: the first one's report stands, and each other is listed beside it
            report.setdefault("alsoAtWork", []).append({"brief": name, **stop})
        visited.add(name)
        if several:
            if its:
                finished = False  # it spoke for this entry's run, which has not finished: it speaks for no other
            continue  # the next entry of the lane; the round that finds none ends the call
        break
    if admitted is not None:
        # The Proof Workflow's own report, with what was settled before it dispatched. Its steps commit the lines
        # they log themselves, so the log is committed here only for an entry this call settled: a watcher's look
        # at the queue that changes nothing runs no command that reads the working copy.
        mine_ = ("reconciled", "forTheUser", "handoverRefused", "unblocked", "briefPhases", *ROUND_REPORT)
        logged = bool(carried or any(report.get(k) for k in mine_ if k not in ("forTheUser", "roundProblems")))
        report = {**admitted, **{k: report[k] for k in mine_ if k in report}}
        said_moves(root, report)
        if not logged:
            return report
    else:
        said_moves(root, report)
    # What this call did is in the log: committed now, so that the default workspace is left clean. Not into a line
    # a step has left with an unresolved conflict (a landing that failed half-way).
    commit_log(root, report, "Record the brief queue's handover",
               "The brief queue's log (llm-dlc/loops/queue-journal/) records what `brief_queue.py next` did: the steps it "
               "took, the runs it started, the briefs it finished, and the entries it settled as reported.")
    return report


def said_moves(root: Path, report: dict) -> None:
    """A turn that moved because a family could not go on says so, and names what the call then started for the
    family it moved to (on 2026-12-06 a round was judged stuck and the next brief's setup began in the same call,
    and nothing but the log's two lines, a minute apart, connected them)."""
    moved = [c for c in report.get("families") or [] if c.get("to") and "cannot go on" in str(c.get("why") or "")]
    if not moved:
        return
    data = read(root)
    began = [row["run"] for row in report.get("startedRuns") or []] + ([report["started"]] if report.get("started") else [])
    owner = {run: families.key_of(e) for e in dead_letter.everywhere(data) for run in (e.get("runs") or {}).values()}
    for change in moved:
        change["started"] = [run for run in began if owner.get(run) == change["to"]]
        report.setdefault("forTheUser", []).append(
            f"the turn moved from {change.get('from')} to {change['to']}: {change['why']}. Started for {change['to']} in this call: "
            f"{', '.join(change['started']) or 'nothing'}")


def progress(root: Path, s: dict, entry: dict) -> str:
    """What the queue has done for an entry that has begun, in a line: its runs and the step that is due."""
    runs = ", ".join(f"{kind} run {name} ({run_state(root, name)})" for kind, name in (entry.get("runs") or {}).items())
    due = next((n for n in _entry_steps(root, entry, s) if n not in entry["done"]), None)
    return (f"started: {runs or 'no run yet'}; next step {due or '-'}"
            + (f"; PROBLEM {entry['problem']}" if entry.get("problem") else ""))


def reconcile_rows(root: Path, data: dict, landed, to_settle: set[str] = frozenset()) -> list[dict]:
    """Every Proof Workflow entry, whatever its state, by name, pull request and assessment (`original` when it has
    none): the report that is landed for it (the review's path, and the commit it was read at) when its review is on
    the landed line and reported for the very same question, else its next step or what it waits for. Reads only."""
    entries = [e for e in data["entries"] if e.get("project")]
    there = landed.files([f"{e['project']}/review.json" for e in entries])
    rows = []
    for e in entries:
        path = f"{e['project']}/review.json"
        review = landed.json(path) if path in there else None
        pair = landed.json(f"{e['project']}/comparison.json") if review else None
        same, why = reported_for(pair, review)
        if not landed.commit:
            why = f"the landed line could not be read ({landed.why})"
        named = same or comparison_identity(pair or {}) or path_identity(e["project"])
        row = {"name": e["name"], "url": named["url"], "assessment": named["assessment"] or "original", "state": e["state"]}
        if same:
            row["report"] = {"review": path, "page": f"{e['project']}/review.md", "commit": landed.commit, "note": REPORTED_NOTE}
        if e["state"] == "removed":
            row["next"] = "removed" + (f": {e['disposition']}" if e.get("disposition") else "")
        elif e["state"] == "done":
            row["next"] = (f"done: reported, settled without a run by the review landed at {e['reported']['commit'][:12]}"
                           if e.get("reported") else f"done: {e.get('disposition') or 'its steps are finished'}")
        elif not unstarted(e):
            row["next"] = progress(root, effective(data, e), e)
        elif e["name"] in to_settle:
            row.update(settles=True, next="its review is landed and reported: `next` or `reconcile` settles it as reported, and "
                                          "starts nothing for it")
        else:
            due = next((n for n in _entry_steps(root, e, effective(data, e)) if n not in e["done"]), None)
            awaited, released = generator_wait(root, e), generator_released(root, e)
            row["next"] = (f"{why}: " + (awaited or f"next is {'generation' if due == 'generate-start' else due}")
                           + (f" ({released})" if released else "")
                           + ("; the queue is held, and starts nothing" if data.get("hold") else ""))
        rows.append(row)
    return rows


def cmd_reconcile(root: Path, dry_run: bool) -> dict:
    """`reconcile`: the list of the Proof Workflow's entries, and, unless it is a dry run, the rule `next` applies
    before it dispatches. A dry run takes no lock and writes nothing: the queue is read as it stands, and the landed
    line without a snapshot, so it is safe from any workspace while the watcher is at work."""
    root = watcher_root(root)
    report = {"queueFile": str(root / QUEUE), "dryRun": dry_run}
    if dry_run:
        data, landed = read(root), Landed(root)
        found = reported_entries(data, landed)
        report["wouldReconcile"] = [{"name": e["name"], "review": path, "commit": landed.commit, **same, "note": REPORTED_NOTE}
                                    for e, same, path in found]
    else:
        if refusal := conflict_refusal(root, "reconcile"):
            return refusal
        report["reconciled"] = settle_reported(root)
        data, landed, found = read(root), Landed(root), []
    report.update(landedCommit=landed.commit, **({"landedLine": landed.why} if landed.why else {}),
                  **({"hold": data["hold"]} if data.get("hold") else {}),
                  entries=reconcile_rows(root, data, landed, {e["name"] for e, _, _ in found}))
    if not dry_run:
        commit_log(root, report, "Record the brief queue's reconciliation",
                   "The brief queue's log (llm-dlc/loops/queue-journal/) records the entries `brief_queue.py reconcile` "
                   "settled as reported: their reviews were on the landed line already, so no run was started for them.")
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
        due = queue_state.next_step(e, _entry_steps(root, e, s))
        rows.append({"name": e["name"], "workflow": workflow_name(e), "state": e["state"], "source": e["source"], "runs": runs, "nextStep": due,
                     **({"briefPhases": batch_queue.state(sys.modules[__name__], root, e)} if e.get("wholeBrief") else {}),
                     **({"jobObservations": e["jobObservations"]} if e.get("jobObservations") else {}),
                     "family": families.key_of(e), **({"holdAfter": True} if s.get("holdAfter") == "yes" else {}),
                     **({"member": {k: e["member"][k] for k in ("parent", "round", "slot", "arm", "settings", "proving", "label") if k in e["member"]}}
                        if e.get("member") else {}),
                     **({"awaitingRound": e["awaiting"]["round"]} if e.get("awaiting") else {}),
                     **({"costs": costs} if costs else {}),
                     **({"problem": e["problem"]} if e.get("problem") else {}),
                     **({"disposition": e["disposition"]} if e.get("disposition") else {}),
                     **({"waitingFor": awaited} if (awaited := generator_wait(root, e)) else
                        ({"waitingFor": f"pending intake: brief_queue.py intake resume {e['name']}", "pendingAdmission": True}
                         if (e.get("intake") or {}).get("pending") else {})),
                     # A phase with no agent at work: it waits on its own jobs, or it stopped in a way that takes judgment.
                     **({"jobCheckpoint": e["jobCheckpoint"]} if e.get("jobCheckpoint") else {}),
                     **({"waitingOnJobs": e["waiting"]} if e.get("waiting") else {}),
                     **({"attention": e["attention"]} if e.get("attention") else {}),
                     **({"brief": e["brief"], "pullRequests": len(e.get("pullRequests") or []),
                         "generator": f"{s['generateClient']} {s['generate']} {s['generateEffort']}, compacting at "
                                      f"{s['generateCompactAt']}, session {s['generateSession']}"} if e.get("brief") else {}),
                     **({"generatedBy": e["generatedBy"]} if e.get("generatedBy") else {}),
                     "agent": f"{s['client']} {s['model']} {s['effort']}, session {s['session']}",
                     **({"review": f"{s['reviewClient']} {s['review']} {s['reviewEffort']}, session {s['reviewSession']}, cycles {s['reviewCycles']}"}
                        if s.get("review", "none") != "none" else {}),
                     **({"reviewNote": e["reviewNote"]} if e.get("reviewNote") else {}),
                     **({"finalNote": e["finalNote"]} if e.get("finalNote") else {}),
                     "setup": s["setup"]})
    folder = inbox()
    known = {Path(e["source"]).expanduser().resolve() for e in dead_letter.everywhere(data) if e["state"] != "removed"}
    waiting = [shown(p) for p in inbox_briefs(folder)] if folder.is_dir() else []
    waiting = [w for w in waiting if Path(w).expanduser().resolve() not in known]
    sessions = queue_state.legacy_sessions(data)
    review_last = {c: row["last"] for c, row in (queue_state.session_history(data).get("review") or {}).items() if row.get("last")}
    if early_setup.relevant(data):
        by_name = {e["name"]: e for e in data["entries"]}
        for row in rows:
            if e := by_name.get(row.get("name")):
                row.update(earlySetup="yes" if early_setup.enabled(e) else "no", preparation=early_setup.status(e))
    return {**({"preparationQueue": early_setup.summary(data)} if early_setup.relevant(data) or data.get("earlySetup") else {}),
            "queue": rows, "queueFile": str(root / QUEUE), "assembly": data.get("assembly"), "inboxNotYetAdded": waiting,
            "deadLetter": dead_letter.rows(root, data), "heldBatches": dead_letter.holds(root),
            "costly": costly(root, data),
            # Whom the queue works for, and the rounds briefs delegated (families.py, round_handoff.py).
            "families": families.view(root, data, sys.modules[__name__]),
            "rounds": round_handoff.status(sys.modules[__name__], root, data),
            **({"provingSessions": sessions_} if (sessions_ := proving.view(data, lambda e: next(
                (n for n in _entry_steps(root, e, effective(data, e)) if n not in e.get("done", [])), None))) else {}),
            "needsAPerson": single_run.people_needed(root),
            **({"hold": data["hold"]} if data.get("hold") else {}),
            "lastSession": sessions.get("lastSession"), "lastSessions": sessions.get("lastSessions") or {},
            "lastGenerateSession": sessions.get("lastGenerateSession"),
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
            # What the queue started the run with, where it is on record: the kind (of the brief, or of the Proof
            # Workflow's phase) and each setting with where it came from. A run from before 2026-12-04 has none.
            ran = (e.get("ranWith") or {}).get(kind) or run.read().get("queue")
            runs.append({"kind": kind, "run": name, "state": run_state(root, name), "legs": legs,
                         "cyclesThisLeg": cycles, "landed": run.read().get("landed"),
                         **({"ranWith": {k: ran[k] for k in ("kind", "settings", "from") if k in ran}} if ran else {})})
        rows.append({"name": e["name"], "workflow": workflow_name(e), "state": e["state"], "added": e.get("added"), "ended": e.get("ended"),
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
    every = [p.parent.name.removeprefix("single-") for p in sorted((root / "llm-dlc" / "loop-summaries").glob("single-*/watch.json"))]

    def record(run: str) -> dict:
        try:
            return single_run.Run(root, run).read()
        except single_run.Problem:
            return {}

    rows = session_record.since(session_record.worked(root, data, lines, record, every), since)
    if brief is not None:
        mine = session_record.of_brief(rows, brief)
        if not mine and dead_letter.find(data, brief, removed=True) is None and not any(l.get("name") == brief for l in lines):
            raise Problem(f"no brief {brief} on the queue or in its log (`brief_queue.py report` lists the briefs)")
        return {"brief": brief, **({"since": since} if since else {}),
                "sessions": list(dict.fromkeys(r["session"] for r in mine if r["session"])), "worked": mine}
    sessions = queue_state.legacy_sessions(data)
    last = {f"the last session of {client}": s for client, s in (sessions.get("lastSessions") or {}).items()}
    last.update({f"the last session of {kind} and {client}": s for kind, by in (sessions.get("lastSessionsByKind") or {}).items()
                 for client, s in by.items()})
    if sessions.get("lastGenerateSession"):
        last["the brief author's last session"] = sessions["lastGenerateSession"]
    for client, row in (queue_state.session_history(data).get("review") or {}).items():
        if row.get("last"):
            last[f"the pre-landing reviewer's last session ({client})"] = row["last"]
    found = session_record.sessions(session_record.of_session(rows, session) if session else rows, data, last)
    if session and not found:
        raise Problem(f"no run on record worked in a session {session}" + (f" since {since}" if since else ""))
    return {**({"since": since} if since else {}), "sessions": found}


def movable(root: Path, data: dict, name: str) -> dict:
    """The entry `move` may move, or the reason it may not, said in full. A brief still waiting moves, and so does a
    Proof Workflow entry that has started while none of its phases is running: its records and the steps it has taken
    go with it (until 2026-12-04 no started entry moved, and Spring #37234 was withdrawn to let the queue past it)."""
    found = dead_letter.find(data, name)
    if found is None:
        raise Problem(f"no brief {name} on the queue")
    where, e = found
    if where == dead_letter.LIST:
        raise Problem(f"{name} cannot move: it is in the dead-letter list ({e[dead_letter.LIST]['blocker']['why']}), which "
                      f"keeps its place in the queue for it. `brief_queue.py release {name}` returns it when its blocker is gone")
    if e["state"] == "done":
        raise Problem(f"{name} cannot move: it is done")
    running = [r for r in (e.get("runs") or {}).values() if run_state(root, r) == "running"]
    if running:
        raise Problem(f"{name} cannot move: its run {running[0]} is under way. A started entry moves when none of its phases "
                      f"is running: wait for the run's end, or stop it (`single_run.py stop {running[0]}`)")
    if e["state"] == "queued" and not (e.get("project") or e.get("wholeBrief") or e.get("preparation")):
        for phase in ("generate", "setup", "domain"):
            run = domain_run_name(e) if phase == "domain" else f"{name}-{phase}"
            if not single_run.NAME.fullmatch(run):
                continue
            record = single_run.Run(root, run).read()
            if record.get("session") and (record.get("queue") or {}).get("entry") == name:
                raise Problem(f"{name} cannot move: reconcile the launch of {run} with brief_queue.py next first")
    if e["state"] != "queued" and not (e.get("project") or e.get("wholeBrief")):
        raise Problem(f"{name} cannot move: it has started ({e['state']}) and is a brief of the Brief Workflow, whose runs share "
                      f"one workspace and one session with the briefs around it, so its order is kept. A brief still "
                      f"waiting moves, and so does a started Proof Workflow entry with no phase running")
    return e


def named_blocker(root: Path, data: dict, e: dict) -> tuple[str | None, dict | None]:
    """The step that is due for an entry, and the blocker with a name that stands before it, if any: the checks the
    dispatcher makes before it starts a setup (the frozen routing) or a domain phase (the gate on the setup's
    handoff). It reads only."""
    due = next((n for n in _entry_steps(root, e, effective(data, e)) if n not in e["done"]), None)
    try:
        if e.get("project") and due == "setup-start":
            directory = root / e["project"]
            decision = project_routing.checked(directory, json.loads((directory / "comparison.json").read_bytes()))
            if decision and decision["decision"] == "open":
                return due, {"kind": "routing", "stage": "setup", "step": due, "why": decision["firstBlocker"]}
        elif e.get("project") and due == "domain-start" and e.get("generation"):
            _, why = proof_line.handoff(root, e)
            if why and why != proof_line.SCOPE_NOTE:
                return due, {"kind": "handoff", "stage": "domain", "step": due, "why": why}
    except (OSError, ValueError, KeyError) as exc:
        return due, {"kind": "handoff" if due == "domain-start" else "routing", "stage": (due or "queue").split("-")[0], "step": due,
                     "why": f"its records could not be read: {exc}"}
    return due, None


def costly(root: Path, data: dict) -> list[dict]:
    """The cases whose phase cost more than twice the median of its stage in its submitted batch (jsoup #2615's domain
    phase cost $45.14, 3.2 times the median of its batch's others): session_costs.costly_phases, on the assembly
    ledger's phases. A phase of an entry that was set aside counts as any other: it cost what it cost."""
    phases = (data.get("assemblyLedger") or {}).get("phases") or {}
    if not phases:
        return []
    rows = [{"case": e["name"], "batch": dead_letter.batch_of(root, data, e), "stage": stage, "run": run,
             "cents": (phases.get(run) or {}).get("reportedCents"), "open": bool((phases.get(run) or {}).get("open"))}
            for key in ("entries", dead_letter.LIST) for e in data.get(key) or [] if e.get("project")
            for stage, run in (e.get("runs") or {}).items()]
    try:
        return single_run.session_costs.costly_phases(rows)
    except (AttributeError, KeyError, TypeError, ValueError):
        return []


def cmd_blocked(root: Path) -> list[dict]:
    """`blocked`: the entries of the queue with a named blocker now, which the next `next` sets aside in the
    dead-letter list (a Proof Workflow entry before whose next step a check refuses), each with its blocker, its batch
    and whether it would be held there. It reads only, and may be run from any workspace."""
    root = root if (root / QUEUE).is_file() else watcher_root(root)
    data = read(root)
    rows = []
    for e in data["entries"]:
        if e["state"] in ("done", "removed") or not e.get("project") or e.get("supersededBy"):
            continue
        if any(run_state(root, r) == "running" for r in (e.get("runs") or {}).values()):
            continue
        due, blocker = named_blocker(root, data, e)
        if blocker and not blocker["why"].startswith("its records could not be read"):
            batch = dead_letter.batch_of(root, data, e)
            hold = dead_letter.holds(root).get(batch)
            rows.append({"name": e["name"], "state": e["state"], "nextStep": due, "blocker": blocker, "batch": batch,
                         **({"wouldBeHeld": {"scope": "batch", "batch": batch, **hold}} if hold else {})})
    return rows


def give_back(root: Path, e: dict) -> None:
    """An entry that leaves the dispatcher's reach with a phase stopped and not landed (`hold NAME`,
    `move`, `remove`, `set_aside`) gives its session reservation back: nothing lands or releases it out
    there, and the phase reserves again when it is continued."""
    runs = e.get("runs") or {}
    if not runs:
        return
    budget = None
    with contextlib.suppress(Exception):
        budget = proof_line.HostBudget(root)
    if budget is None:
        return
    for stage, run in runs.items():
        if not run:
            continue
        if e.get("project") and (f"{stage}-start" not in e.get("done", []) or f"{stage}-land" in e.get("done", [])):
            continue
        if run_state(root, run) == "running":
            continue
        with contextlib.suppress(Exception):
            budget.release(run)


def actor_role():
    if single_run.person_at_terminal():
        return "person"
    return "run" if run_common.nested_run_refusal("queue controls") else "watcher"


def person_only(what: str) -> None:
    if not single_run.person_at_terminal():
        raise Problem(f"{what} is a person's call: run it at your own terminal (--dry-run, where the command has one, shows "
                      f"what it would do)")


def session_given(root: Path, entry: dict) -> list[dict]:
    """What a case's session starts with, as files of the line: its brief (the queued copy) and the hints its view
    lists."""
    import case_material
    hints = [a["path"] for a in (entry.get("view") or {}).get("assets") or [] if a.get("role") == "hint" and a.get("path")]
    return case_material.given(root, [entry.get("copy") or f"{LOOPS}/{entry['name']}.md", *hints])


def cmd_hold_entry(root: Path, name: str | None, batch: str | None, reason: str, policy: str | None = None) -> dict:
    """`hold NAME`: an entry of the dead-letter list stays there whatever the line does; an entry of the queue with
    no phase running goes there, held. `hold --batch ID --reason TEXT`: every dead-lettered entry of that submitted
    batch is held, by a committed file (dead_letter.HOLDS), so the hold lands with the change that needs it."""
    if batch:
        if name:
            raise Problem("give an entry or a batch, not both")
        if not re.fullmatch("[a-f0-9]{64}", batch) or not reason:
            raise Problem("a batch is held by its full identifier, as `prove` printed it, with --reason TEXT")
        path = root / dead_letter.HOLDS
        said = {"batches": dead_letter.holds(root)}
        said["batches"][batch] = {"reason": reason, "since": now(), "by": who()}
        path.write_text(json.dumps(said, indent=1, sort_keys=True) + "\n")
        log(root, "hold-batch", None, batch=batch, reason=reason)
        commit(root, [dead_letter.HOLDS, LOG], f"Hold the batch {batch[:12]} in the dead-letter list",
               f"Every entry of the submitted batch {batch} that is, or comes to be, in the brief queue's dead-letter list "
               f"stays there whatever the line does: {reason}. `brief_queue.py release --batch {batch}` ends the hold.")
        return {"held": {"batch": batch, **said["batches"][batch]}}
    if policy is not None and (policy not in rounds.POLICIES or batch or not reason):
        raise Problem(f"`hold NAME --policy KIND --reason TEXT` sets one entry aside by a policy, with what happened: KIND is "
                      f"{', '.join(rounds.POLICIES)}")
    hold = {"since": now(), "by": who(), "reason": reason, **({"policy": policy} if policy else {})}
    with locked(root) as data:
        found = dead_letter.find(data, name)
        if found is None:
            raise Problem(f"no brief {name} on the queue or in its dead-letter list")
        where, e = found
        if e.get("intake", {}).get("pending"):
            raise Problem("resume the pending intake before holding this entry")
        # What the stopped session was given, by digest and by what the wording checks name in it (case_material.py):
        # the one thing a later reader may compare between the cases that were stopped and those that were not.
        given = {"given": session_given(root, e)} if policy else {}
        if where == dead_letter.LIST and policy:
            # Said of an entry that is set aside already (the watcher held it before it knew why): its blocker is
            # the policy from here on, so that its round's seal says so. A round that is sealed already keeps the
            # outcome it recorded; `list` and a refused release say the policy from now on.
            if str((e[dead_letter.LIST].get("hold") or {}).get("by") or "").startswith("a person"):
                person_only(f"changing the hold a person set on {name}")  # a session's hold never takes its place
            before_ = e[dead_letter.LIST]["blocker"]
            queue_state.update_blocker(e, blocker={"kind": "policy", "policy": policy, "stage": before_.get("stage"), "step": before_.get("step"),
                                              "why": recordable(root, reason), **({"run": before_["run"]} if before_.get("run") else {}), **given})
            queue_state.update_blocker(e, hold=hold)
            dead_letter.history(e, "held", hold["since"], by=hold["by"], reason=reason, policy=policy)
        elif where == dead_letter.LIST:
            there = e[dead_letter.LIST].get("hold") or {}
            if str(there.get("by") or "").startswith("a person"):
                person_only(f"changing the hold a person set on {name}")  # a session's hold never takes its place
            queue_state.update_blocker(e, hold=hold)
            dead_letter.history(e, "held", hold["since"], by=hold["by"], reason=reason)
        else:
            if e["state"] == "done":
                raise Problem(f"{name} is done: nothing of it is left to hold")
            running = [r for r in (e.get("runs") or {}).values() if run_state(root, r) == "running"]
            if running:
                raise Problem(f"{name} cannot leave the queue while its run {running[0]} is under way: wait for its end, or "
                              f"stop it (`single_run.py stop {running[0]}`)")
            set_aside(root, data, e, {"kind": "policy" if policy else "person", **({"policy": policy} if policy else {}), "stage": e["state"],
                                      "step": None, "why": reason or f"set aside by {hold['by']}", **given}, hold=hold, commit=lambda *a: None)
    closed_session = None
    if policy == "provider-filter-stop":
        with locked(root) as data:
            # A flagged session is not continued (VF-046): the cases that wait for it go on in a new one (proving.py).
            held_ = dead_letter.find(data, name)[1]
            closed_session = proving.flagged(data, held_, why=reason, at=now())
            # The session the filter stopped is flagged for good, whatever it was (a brief's own, a case's): nothing
            # continues it and nothing is forked from it (proving.flag_of; a fork of a flagged parent starts fresh).
            stage_ = ((held_.get(dead_letter.LIST) or {}).get("blocker") or {}).get("stage")
            run_ = (held_.get("runs") or {}).get(stage_) or next(reversed(list((held_.get("runs") or {}).values())), None)
            queue_state.flag_session(data, single_run.Run(root, run_).read().get("session") if run_ else None,
                                 entry=name, why=recordable(root, reason), at=now())
        if closed_session:
            log(root, "proving-session-closed", name, **closed_session)
        if held_.get("project") and held_.get("member"):
            # Before the next fork is told to read the record: the flagged session's entry gives its summary only.
            fork_record_refresh(root, read(root), families.key_of(held_), f"A provider's filter stopped {name}, and its session is flagged.")
    if where == dead_letter.LIST:
        log(root, "hold-entry", name, reason=reason, **({"policy": policy} if policy else {}))
    commit(root, [LOG, *([str(p.relative_to(root)) for p in (root / e["project"] / "assembly").glob("*/*.json")]
                         if e.get("project") and where != dead_letter.LIST else [])],
           f"Hold {name} in the dead-letter list",
           f"{name} stays in the brief queue's dead-letter list whatever the line does"
           + (f": {reason}" if reason else "") + f". `brief_queue.py release {name}` ends the hold.")
    return {"held": name, "hold": hold, "from": "the dead-letter list" if where == dead_letter.LIST else "the queue",
            **({"provingSessionClosed": closed_session,
                "next": (f"the proving session {closed_session['key']} is closed with its workspace {closed_session['workspace']}: its "
                         f"next case starts a new session in a fresh workspace ({closed_session['nextWorkspace']}), from the case's "
                         f"own records")}
               if closed_session else {})}


def cmd_release(root: Path, name: str | None, batch: str | None) -> dict:
    """`release NAME`: end the entry's own hold and ask its blocker again; it returns to the queue when the blocker is
    gone (one that can only be found by trying is tried). `release --batch ID` ends a batch's hold: a person's call."""
    if batch:
        person_only("releasing a held batch")
        said = {"batches": dead_letter.holds(root)}
        if batch not in said["batches"]:
            raise Problem(f"no held batch {batch}")
        was = said["batches"].pop(batch)
        (root / dead_letter.HOLDS).write_text(json.dumps(said, indent=1, sort_keys=True) + "\n")
        with locked(root) as data:
            queue_state.forget_blocker_check(data)  # its entries are asked again at the next `next`
            for e in data.get(dead_letter.LIST) or []:
                if e[dead_letter.LIST].get("batch") == batch:
                    queue_state.update_blocker(e, checked=None)  # though no landing was made since each was last asked
        log(root, "release-batch", None, batch=batch, held=was)
        commit(root, [dead_letter.HOLDS, LOG], f"End the hold of the batch {batch[:12]}",
               f"The entries of the submitted batch {batch} in the dead-letter list are asked again after each landing, "
               f"as any other ({was.get('reason')}).")
        return {"released": {"batch": batch, **was}, "next": "its entries are asked again by the next `brief_queue.py next`"}
    if not name:
        raise Problem("say which: an entry's name, or --batch ID")
    at_line = line(root)
    before = dead_letter.find(read(root), name)
    if before and before[0] == dead_letter.LIST:
        if before[1][dead_letter.LIST]["blocker"]["kind"] == "policy":
            raise Problem(f"{name} is not released: it is {rounds.POLICIES.get(before[1][dead_letter.LIST]['blocker'].get('policy'), 'held by policy')}, "
                          f"and {rounds.POLICY_NOTE}")
        if closed := dead_letter.closed_with_round(read(root), before[1]):
            raise Problem(f"{name} is not released: {closed['reason']}")
        if (pin := pinned_by_views(root, read(root)).get(f"{before[1].get('project')}/handoff.json")) \
                and before[1][dead_letter.LIST]["blocker"]["kind"] == "handoff":
            raise Problem(f"{name} is not released now: its handoff is pinned by {pin}, and a file a view names with its digest is "
                          f"not written again while that view is out. It is asked again when the round is sealed or abandoned")
    rewritten = (refresh_handoffs(root, [before[1]]) if before and before[0] == dead_letter.LIST
                 and before[1][dead_letter.LIST]["blocker"]["kind"] == "handoff" and not dead_letter.holds(root).get(before[1][dead_letter.LIST].get("batch"))
                 else [])
    # A refused landing is asked again by checks that take seconds (a `sync.py` call, a trial merge): outside the
    # queue's lock, as the handoff's rewriting is, and the answer is applied under it.
    api = sys.modules[__name__]
    if before and before[0] == dead_letter.LIST and before[1][dead_letter.LIST]["blocker"]["kind"] == "land" \
            and not dead_letter.held(root, {**before[1], dead_letter.LIST: {**before[1][dead_letter.LIST], "hold": None}}):
        answer = land_refusal(root, before[1], before[1][dead_letter.LIST]["blocker"].get("run"))
        api = SimpleNamespace(land_refusal=lambda *a: answer)
    with locked(root) as data:
        found = dead_letter.find(data, name)
        if found is None or found[0] != dead_letter.LIST:
            raise Problem(f"{name} is not in the dead-letter list (`brief_queue.py list` shows it)")
        e = found[1]
        mark = e[dead_letter.LIST]
        was_held = mark.get("hold")
        if was_held and str(was_held.get("by") or "").startswith("a person"):
            person_only(f"ending the hold a person set on {name}")  # a session ends its own holds, never a person's
        queue_state.update_blocker(e, hold=None)
        still = dead_letter.held(root, e)
        why = None if still else queue_blockers.still_blocked(root, e, api, at_line, asked=True)
        report = {"name": name, **({"holdEnded": was_held} if was_held else {})}
        if still:
            report.update(stays="the dead-letter list", held=still,
                          next=f"its batch is held: `brief_queue.py release --batch {still['batch']}` (a person's call)")
        elif why:
            queue_state.update_blocker(e, checked=dead_letter.landings(data))
            report.update(stays="the dead-letter list", blocker=why, next="its blocker stands; it is asked again after each landing")
        else:
            was = dead_letter.back(data, e, at=now(), commit=at_line, why="released by " + who())
            queue_state.discard_field(e, "retries", None)
            report.update(returned="the queue", blocker=was["blocker"], unblockedBy=at_line,
                          next="`brief_queue.py next` takes it up where it stopped; nothing of it that landed is run again")
    log(root, "release", name, **{k: v for k, v in report.items() if k not in ("name", "next")})
    paths = [LOG, *rewritten]
    if report.get("returned") and e.get("project") and e.get("generation"):
        paths.append(proof_line.event(root, e, "released", report["blocker"].get("stage") or "queue", e["name"],
                                      operation=now(), blocker=report["blocker"], line=at_line))
    commit(root, paths, f"Release {name} from its hold in the dead-letter list",
           f"`brief_queue.py release {name}`: " + (f"it returns to the brief queue at its place, at the line's {str(at_line)[:12]}."
                                                    if report.get("returned") else f"it stays in the list ({report.get('blocker') or 'its batch is held'})."))
    return report


def cmd_reopen(root: Path, name: str, generation: str | None, dry_run: bool) -> dict:
    """`reopen NAME --generation G`: a withdrawn generation returns with its records and whatever of it had landed,
    its setup included, and nothing that landed is run again: to the dead-letter list when its blocker still stands
    (held, when its batch is), else to the queue at its place. Its history keeps both the withdrawal and the
    reopening. Reopening is a person's call; --dry-run changes nothing and says what would happen."""
    if not dry_run:
        person_only("reopening a withdrawn generation")
    at_line = None if dry_run else line(root)

    def look(data: dict) -> tuple[dict, dict]:
        rows = [e for e in data["entries"] if e["name"] == name and e["state"] == "removed"]
        if not rows:
            live = dead_letter.find(data, name)
            raise Problem(f"{name} is not a removed entry of the queue" + (f": it is there, {live[1]['state']}" if live else ""))
        e = rows[-1]
        if e.get("disposition") == "superseded":
            raise Problem(f"{name} was superseded by {e.get('supersededBy')}, a later submission of the same pull request: "
                          f"that one is the entry to work on")
        if e.get("generation") and generation != e["generation"]:
            raise Problem(f"reopen this exact generation with --generation {e['generation']}")
        state = next((p for p in reversed(queue_state.PHASES)
                      if f"{p}-start" in e["done"] and (p not in ("review", "final") or (e.get("runs") or {}).get(p))),
                     "queued")
        due, blocker = named_blocker(root, data, e)
        if (e.get("blockedBefore") or {}).get("kind") == "policy":
            blocker = e["blockedBefore"]   # a policy's hold is not ended by a removal: it returns to the list as it was
        batch = dead_letter.batch_of(root, data, e)
        hold = {"scope": "batch", "batch": batch, **dead_letter.holds(root)[batch]} if batch in dead_letter.holds(root) else None
        if hold and not blocker:
            # Its batch is held: it comes back to the list and starts nothing, whether or not a check refuses its
            # next step today. A fix that lifted its blocker must not restart it while the hold stands.
            blocker = {"kind": "person", "stage": state, "step": due, "batchHold": True,
                       "why": f"its batch is held ({hold.get('reason') or hold.get('until') or 'no reason given'})"}
        landed = [{"phase": n.split("-")[0], "run": (e.get("runs") or {}).get(n.split("-")[0]),
                   "commit": (e.get("landed") or {}).get((e.get("runs") or {}).get(n.split("-")[0]))}
                  for n in e["done"] if n.endswith("-land")]
        return e, {"name": name, "generation": e.get("generation"), "dryRun": dry_run,
                   "returnsTo": "the dead-letter list" if blocker else "the queue, at its place",
                   **({"blocker": blocker} if blocker else {}), **({"held": hold} if hold else {}),
                   "state": state, "nextStep": due, "batch": batch, "landedKept": landed, "stepsNotTakenAgain": list(e["done"]),
                   "runs": e.get("runs") or {},
                   "rerun": "nothing: the steps it has taken and what they landed stay, and the next step is the one that was due"}

    if dry_run:
        _, report = look(read(watcher_root(root)) if not (root / QUEUE).is_file() else read(root))
        report["next"] = "a dry run: nothing was changed. Reopening is a person's call, at their terminal"
        return report
    with locked(root) as data:
        e, report = look(data)
        at = now()
        if not any(h.get("action") in ("withdrawn", "removed") for h in e.get("history") or []):
            dead_letter.history(e, "withdrawn" if e.get("disposition") == "withdrawn" else "removed", e.get("ended") or at,
                                note="recorded at the reopening: the queue's log has the removal's own line")
        dead_letter.history(e, "reopened", at, by=who(), line=at_line)
        queue_state.transition(e, "reopen", actor_role(), "operator reopened generation", phase=report["state"], generation=generation)
        was = queue_state.discard_field(e, "disposition", None)
        for key in ("problem", "retries", "startFailures", "blockedBefore"):
            queue_state.discard_field(e, key, None)
        paths = [LOG]
        if e.get("project") and e.get("generation"):
            paths.append(proof_line.event(root, e, "reopened", report["state"], e["name"], operation=at, line=at_line, was=was))
        if report.get("blocker"):
            set_aside(root, data, e, report["blocker"], commit=lambda *a: None)
            paths += [str(p.relative_to(root)) for p in (root / e["project"] / "assembly" / e["generation"]).glob("*.json")]
    log(root, "reopen", name, generation=report["generation"], returnsTo=report["returnsTo"],
        **({"blocker": report["blocker"]} if report.get("blocker") else {}))
    commit(root, paths, f"Reopen the withdrawn generation of {name}",
           f"{name} (generation {report['generation']}) returns to {report['returnsTo']} with its records and what of it had "
           f"landed ({', '.join(x['phase'] for x in report['landedKept']) or 'nothing yet'}): nothing that landed is run again. "
           f"Its history keeps the withdrawal and this reopening.")
    return report


def link_reassessment(root: Path, rows: list[dict], key: str) -> list[dict]:
    """A reassessment's entry and the entry of the question it reassesses name each other. The earlier entry is not
    changed otherwise: where it is blocked by a frozen decision it stays in the dead-letter list with that decision,
    and the new decision is recorded beside it, under the key. Returns the links made."""
    made = []
    with locked(root, "linking a reassessment to the entry it reassesses") as data:
        for row in rows:
            if row.get("queueEntry") is None:
                continue
            case = Path(row.get("report") or "").parent   # the reassessment's own folder: CASE/assessments/KEY
            if case.parent.name != "assessments":
                continue
            there = dead_letter.find(data, row.get("queueEntry") or "", removed=True)
            new = there[1] if there and there[1].get("project") == str(case) else None
            for where in ("entries", dead_letter.LIST):
                for old in data.get(where) or []:
                    if old.get("project") != str(case.parent.parent) or old is new or old.get("state") == "done":
                        continue
                    if any(r.get("key") == key for r in old.get("reassessedBy") or []):
                        continue
                    queue_state.phase_log(old, "reassessedBy").append({"key": key, "entry": row.get("queueEntry"), "report": row.get("report"), "at": now()})
                    dead_letter.history(old, "reassessed", now(), key=key, by=row.get("queueEntry"), report=row.get("report"))
                    if new is not None:
                        new["reassessmentOf"] = old["name"]
                    made.append({"entry": old["name"], "in": "the dead-letter list" if where == dead_letter.LIST else "the queue",
                                 "reassessedBy": row.get("queueEntry"), "key": key})
    for link in made:
        log(root, "reassess", link["entry"], key=key, by_entry=link["reassessedBy"])
    if made:
        commit(root, [LOG], f"Link the reassessment {key} to the entry it reassesses",
               f"{', '.join(link['entry'] for link in made)}: the same pull request at the same revisions is classified again "
               f"under the key {key}. The earlier entry and its frozen routing decision stay as they are, and the new "
               f"decision is recorded beside it (assessments/{key}/routing.json).")
    return made


def cmd_reassess(root: Path, name: str, key: str, audit: bool = False, get=None) -> dict:
    """`reassess NAME KEY`: for an entry whose routing was frozen and has since been settled by a better classifier
    (JUnit #6307's original, frozen on 2026-12-03): the same pull request at the same revisions, classified again
    under a new key. The frozen decision and its entry are kept as they are; the new decision is recorded beside it
    (`assessments/KEY/routing.json`) and has an entry of its own. It is `prove URL --reassess KEY --revision SHA`,
    with the URL and the revision read from the entry."""
    home = watcher_root(root)
    found = dead_letter.find(read(home), name, removed=True)
    if found is None or not found[1].get("project"):
        raise Problem(f"no Proof Workflow entry {name} on the queue or in its dead-letter list")
    directory = home / found[1]["project"]
    blocker = (found[1].get(dead_letter.LIST) or {}).get("blocker") or found[1].get("blockedBefore") or {}
    if blocker.get("kind") == "policy":
        raise Problem(f"{name} is not reassessed: it is {rounds.POLICIES.get(blocker.get('policy'), 'held by policy')}, and "
                      f"{rounds.POLICY_NOTE}")
    if dead_letter.batch_of(home, read(home), found[1]) in dead_letter.holds(home):
        person_only(f"reassessing {name}, whose batch is held")
    pair = json.loads((directory / "comparison.json").read_bytes())
    if pair.get("assessment"):
        raise Problem(f"{name} is itself the reassessment {pair['assessment']}: reassess the original question's entry")
    frozen = (directory / "routing.json").read_bytes() if (directory / "routing.json").is_file() else None
    rows = submit_project(root, pair["url"], get, assessment=key, revision=pair["after"], audit=audit)
    if frozen is not None and (directory / "routing.json").read_bytes() != frozen:
        raise Problem("the frozen routing decision changed while it was reassessed: this must never happen")
    links = link_reassessment(home, rows, key)
    return {"reassessed": name, "key": key, "frozenDecisionKept": str((directory / "routing.json").relative_to(home)) if frozen is not None else None,
            "newDecision": str(Path(found[1]["project"]) / "assessments" / key / "routing.json"),
            "entries": [{k: r.get(k) for k in ("queueEntry", "state", "firstBlocker", "report")} for r in rows], "links": links}


def cmd_unblocked(root: Path, name: str) -> list[dict]:
    """For a brief that names the dead-lettered entries it aims to unblock (the setting `aimsToUnblock`, names with
    commas between them): what became of each, with the commit that unblocked it. Reads only."""
    root = root if (root / QUEUE).is_file() else watcher_root(root)
    data = read(root)
    found = dead_letter.find(data, name, removed=True)
    if found is None:
        raise Problem(f"no brief {name} on the queue")
    aims = [n.strip() for n in str(effective(data, found[1]).get("aimsToUnblock") or "").split(",") if n.strip()]
    rows = []
    for aim in aims:
        there = dead_letter.find(data, aim, removed=True)
        if there is None:
            rows.append({"name": aim, "unblocked": False, "outcome": "no such entry on the queue or in its dead-letter list"})
            continue
        where, e = there
        back = [h for h in e.get("history") or [] if h.get("action") == "unblocked"]
        if where == dead_letter.LIST:
            mark = e[dead_letter.LIST]
            hold = dead_letter.held(root, e)
            rows.append({"name": aim, "unblocked": False, "blocker": mark["blocker"], **({"held": hold} if hold else {}),
                         "outcome": f"still in the dead-letter list: {mark['blocker']['why']}"
                                    + (f" (held: {hold.get('reason') or hold.get('until')}; a held entry is not asked again)" if hold else "")})
        elif back:
            rows.append({"name": aim, "unblocked": True, "unblockedBy": back[-1].get("commit"), "at": back[-1]["at"], "state": e["state"],
                         "outcome": f"unblocked by {str(back[-1].get('commit'))[:12]} at {back[-1]['at']} ({back[-1].get('why')}); now {e['state']}"})
        else:
            rows.append({"name": aim, "unblocked": False, "state": e["state"],
                         "outcome": f"on the queue ({e['state']}), and never set aside: nothing to unblock"})
    return rows


def person_or_watcher(what: str) -> None:
    """Refuse from inside a run: a run's agent declares its rounds and says in its report what else should change;
    the queue's own controls are the watcher's and a person's."""
    if refusal := run_common.nested_run_refusal(what):
        raise Problem(refusal)


def families_text(seen: dict) -> str:
    """`families`, for a reader: who the queue works for, and for each other family why it waits."""
    turn_ = seen.get("turn") or {}
    lines = [f"active family: {seen.get('active') or 'none'}" + (f" (turn {seen.get('epoch')}, since {seen.get('since')}): {turn_.get('why')}"
                                                                 if seen.get("active") else "")]
    if seen.get("requested"):
        lines.append(f"asked for the next turn: {seen['requested']}")
    if seen.get("hold"):
        lines.append(f"the queue is held (since {seen['hold'].get('since')}): nothing new starts in any family until `brief_queue.py resume`")
    for span in seen.get("spans") or []:
        lines.append(f"exclusive span: {families.span_text(span)}")
    for row in seen["families"]:
        stands = ", ".join(f"{n} {k}" for k, n in sorted(row["stands"].items()))
        lines.append(f"{row['place']}. {row['family']} [{'ACTIVE' if row['active'] else 'parked'}] {row['entries']} entr{'y' if row['entries'] == 1 else 'ies'}: {stands}"
                     + (f"; {row['parked']}" if row.get("parked") else "")
                     + (f"; {row['keeps']}" if row.get("keeps") else "")
                     + (f"; passed over {row['passedOver']} time(s)" if row.get("passedOver") else "")
                     + ("".join(f"; waits for a {kind}: {', '.join(names[:4])}" for kind, names in (row.get("waitsFor") or {}).items())))
        for fork_ in row.get("forks") or []:
            lines.append("   " + fork_view_text([fork_]))
    policy_ = seen["policy"]
    lines.append(f"policy: {policy_['note']}; bauQuantum {policy_['bauQuantum']}, familyPassLimit {policy_['familyPassLimit']}, "
                 f"familyYield {policy_['familyYield']} (`brief_queue.py assembly KEY=VALUE`)")
    if hold := seen.get("hold"):
        lines.append(f"queue held by {hold['by']} since {hold['since']}: {hold.get('reason') or ''}")
    if seen.get("holdAfter"):
        lines.append("holdAfter=yes: " + ", ".join(seen["holdAfter"]))
    return "\n".join(lines)


def member_settings_text(table: dict) -> str:
    """A member's resolved settings in a line: who works each phase, with which model and effort."""
    said = []
    for phase in ("generate", "setup", "domain"):
        fields = table.get(phase) or {}
        said.append(f"{phase} {' '.join(str(fields[f]) for f in ('client', 'model', 'effort') if fields.get(f))}".rstrip())
    return ", ".join(said)


def rounds_text(rows: list[dict]) -> str:
    lines = []
    for row in rows:
        lines.append(f"{row['parent']} [family {row['family']}, {row['state']}, phase {row['phase']}]: {row.get('next') or 'no round is out'}")
        for name, state in row["rounds"].items():
            lines.append(f"  round {name}: {state['state']}, plan {state['planSha256'][:12]}"
                         + (f", sealed {state['sealSha256'][:12]} ({state.get('results')})" if state.get("sealSha256") else "")
                         + (f", given to {state['resumed']['run']}" if state.get("resumed") else ""))
        waits = row.get("awaiting")
        if waits:
            lines.append(f"  waiting since {waits['since']}; last progress {waits.get('lastProgress') or 'none yet'}; "
                         f"{waits['denominator'].get('pending', '?')} of {waits['denominator']['members']} pending")
            for pos in waits["positions"]:
                lines.append(f"    {pos['slot']} [{pos['arm']}, {pos['mode'] or 'ordinary'} under {pos['view'] or 'line'}] {pos['entry']}: "
                             f"{pos['state']}, next {pos['stage'] or '-'}"
                             + (f"; {member_settings_text(pos['settings'])}" if pos.get("settings") else "")
                             + (f"; proving session {pos['provingSession']} ({pos.get('label')})" if pos.get("provingSession") else "")
                             + (f", a fork with the life `{pos['fork'].get('life')}`"
                                + (f" of the session {pos['fork']['of']}" if pos["fork"].get("of") else
                                   f" that began fresh: {pos['fork']['fresh']}" if pos["fork"].get("fresh") else
                                   " of its brief's session, made at its key's first turn") if pos.get("fork") else "")
                             + (f"; waits for {pos['waitsFor']['by']}" if pos.get("waitsFor") else "")
                             + (f"; {pos['inbox']}" if pos.get("inbox") else "")
                             + (f"; ended {pos['ended'].get('at')}, not landed for {pos['ended'].get('minutes', '?')} min"
                                + (f" ({pos['ended']['why']})" if pos["ended"].get("why") else "") if pos.get("ended") else "")
                             + (f"; {rounds.POLICIES.get((pos.get('blocker') or {}).get('policy'), 'held by policy')}: {(pos.get('blocker') or {}).get('why')}"
                                if (pos.get("blocker") or {}).get("kind") == "policy" else
                                f"; blocked: {(pos.get('blocker') or {}).get('why')}" if pos.get("blocker") else ""))
    return "\n".join(lines)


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


def cli_prove(root: Path, args: argparse.Namespace):
    default_batch = False
    if (args.command == "prove" and not getattr(args, "whole_brief", False) and not getattr(args, "per_pr", False)
            and not args.url_or_list.lower().startswith(("http:", "https:"))
            and not any(getattr(args, k, None) for k in ("reassess", "revision", "audit", "reuse_from", "routing_index", "correction"))):
        source = Path(args.url_or_list).expanduser()
        if source.is_file():
            default_batch = batch_rollout.ordinary(sys.modules[__name__], root, source, front_matter(source.read_text()), proof=True)
    if getattr(args, "whole_brief", False) or default_batch:
        if any(getattr(args, key, None) for key in ("reassess", "revision", "audit", "reuse_from", "routing_index", "correction")):
            raise Problem("give whole-brief positions their own assessment keys and revisions in --roster")
        return print(json.dumps(add(root, Path(args.url_or_list), args.name,
                                    over={"proofMode": brief_batch.MODE, **({"family": args.family} if args.family else {})},
                                    roster=brief_batch.document(args.roster) if args.roster else None), indent=2))
    if args.command == "prove" and (getattr(args, "name", None) or getattr(args, "roster", None)):
        raise Problem("--name and --roster require --whole-brief")
    if args.command == "add" and (args.no_setup or args.settings or args.name or args.roster or any(position(args))):
        raise Problem("use prove URL for project admission; queue overrides apply to a supplied brief")
    projects = submit_project(root, args.url_or_list if args.command == "prove" else args.brief,
                              assessment=getattr(args, "reassess", None), revision=getattr(args, "revision", None),
                              audit=getattr(args, "audit", False), reuse_from=getattr(args, "reuse_from", None),
                              routing_index=getattr(args, "routing_index", None), correction=getattr(args,"correction",None))
    if getattr(args, "reassess", None):
        link_reassessment(watcher_root(root), projects, args.reassess)
    if getattr(args, "family", None) and any(row.get("queueEntry") for row in projects):
        home = watcher_root(root)
        with locked(home) as data:
            named_ = {project_pr.run_name(p) for p in projects}
            for e in dead_letter.everywhere(data):
                if e["name"] in named_ and e["state"] not in ("done", "removed"):
                    families.assign(e, args.family, method="named when it was submitted (`prove --family`)", by=who(), at=now())
                    log(home, "family-assigned", e["name"], family=e["family"])
        commit(home, [LOG], f"Assign the submitted entries to the family {args.family}"[:72],
               "`prove --family`: the entries of this submission belong to the named family, and not to business as usual.")
    if getattr(args, "json", False):
        print(json.dumps(projects, indent=2))
    else:
        for project in projects:
            show_project(project)
        if projects:
            print(f"Submission batch  {projects[0]['submissionBatch']}")


def cli_project_register(root: Path, args: argparse.Namespace):
    import project_register
    if AS_COMMAND:
        # A missing object in a partial mirror belongs to setup.
        os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    rows = project_register.register(sys.modules[__name__], root, args.request)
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
    if args.command == "project-setup" and (root / path).is_file() and (pin := pinned_by_views(root, read(watcher_root(root))).get(str(path))):
        raise Problem(f"{path} is pinned by {pin}: a file a view names with its digest is not written again while that view is out")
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
        return cli_prove(root, args)
    over = settings(args.settings)
    if args.no_setup:
        over["setup"] = "none"
    if getattr(args, "no_review", False):
        over["review"] = "none"
    auto = ("generate",) if args.generate and "generate" not in over else ()  # --generate names no model: the kind's
    if args.generate:
        over.setdefault("generate", single_run.GENERATE_MODEL)
    w, other = position(args)
    print(json.dumps(add(root, Path(args.brief), args.name, w, other, over, auto=auto,
                         roster=brief_batch.document(args.roster) if args.roster else None), indent=1))


def cli_inbox(root: Path, args: argparse.Namespace):
    print(json.dumps({"added": take_inbox(root)}, indent=1))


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
               "Record why these entries left the attention list. Keep their blockers, holds and sealed round results.")
    print(json.dumps({"archived": names}, indent=1))


def cli_status(root: Path, args: argparse.Namespace):
    if args.archived:
        if args.url or args.revision:
            raise Problem("--archived lists dead letters and takes no PR URL or revision")
        home = watcher_root(root)
        rows = dead_letter.rows(home, read(home), archived=True)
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
            given = (f"{r['source']} ({r['pullRequests']} pull requests) -> {r['brief']}" if r.get("brief")
                     else r["source"] + (f" (generated by {r['generatedBy']})" if r.get("generatedBy") else ""))
            spent = ", ".join(f"{k} ${c['usd']:.2f} over {c['turns']} turn(s)"
                              + (f", {c['unknownTurns']} of them of unknown cost" if c.get("unknownTurns") else "")
                              for k, c in (r.get("costs") or {}).items())
            whose = "" if r["family"] in (r["name"], families.BAU) and not r.get("member") else f", family {r['family']}"
            if r.get("member"):
                whose += f", {r['member']['slot']} of round {r['member']['round']} of {r['member']['parent']}"
            if r.get("awaitingRound"):
                whose += f", waits for its round {r['awaitingRound']}"
            armed = " (holdAfter=yes)" if r.get("holdAfter") else ""
            prep = r.get("preparation")
            prep_note = (f"; early setup {prep['state']} ({prep['run']}"
                         + (", draining" if prep.get("draining") else "") + ")"
                         if isinstance(prep, dict) else
                         "; early setup opted in" if r.get("earlySetup") == "yes" else "")
            print(f"{i}. {r['name']}{armed} [{r['workflow']}, {r['state']}{whose}] {given}: {runs}; next step {r['nextStep'] or '-'}"
                  + prep_note
                  + (f"; cost by its own turns: {spent}" if spent else "")
                  + (f"; {r['waitingFor']}" if r.get("waitingFor") else "")
                  + (f"; {r['waitingOnJobs']['why']} since {r['waitingOnJobs']['since']}" if r.get("waitingOnJobs") else "")
                  + (f"; NEEDS THE WATCHER: {r['attention']['why']}" if r.get("attention") else "")
                  + (f"; PROBLEM {r['problem']}" if r.get("problem") else ""))
            for observation in r.get("jobObservations") or []:
                print(f"    {observation['job']}  {observation['level']}  {observation['reason']} "
                      f"({observation['source']}, last observed {observation['observedAt'] or 'unknown'})")
        if pq := d.get("preparationQueue"):
            paused_note = ", PAUSED" if pq.get("paused") else ""
            print(f"early setup: {len(pq['active'])}/{pq['maxEarlySetups']} active, "
                  f"{len(pq['ahead'])}/{pq['maxPreparedAhead']} ahead{paused_note}"
                  + (f" (active: {', '.join(pq['active'])})" if pq.get("active") else ""))
        for flag in d.get("costly") or []:
            print("costly: " + flag["said"])
        if len(d["families"]["families"]) > 1 or d["rounds"]:
            print(families_text(d["families"]))
        if d["rounds"]:
            print(rounds_text(d["rounds"]))
        if d["deadLetter"]:
            print(f"dead-letter list ({len(d['deadLetter'])}): blocked entries set aside so that the queue moves on; "
                  f"`release NAME` asks one again, `hold NAME` keeps one there")
            for row in d["deadLetter"]:
                print(f"  - {dead_letter.line_of(row)}")
        for batch, hold in (d.get("heldBatches") or {}).items():
            print(f"held batch {batch[:12]}: its entries stay in the dead-letter list ({hold.get('reason') or hold.get('until')})")
        if d["inboxNotYetAdded"]:
            print("inbox, not yet added: " + ", ".join(d["inboxNotYetAdded"]))
        if not d["queue"] and not d["inboxNotYetAdded"] and not d["deadLetter"]:
            print("the queue is empty")
        if d.get("hold"):
            print(f"HELD since {d['hold']['since']} by {d['hold']['by']}"
                  + (f": {d['hold']['reason']}" if d["hold"].get("reason") else "")
                  + "; `next` lands what finishes and starts nothing until `resume`")


def cli_move(root: Path, args: argparse.Namespace):
    w, other = position(args)
    if w is None:
        raise Problem("say where: --first, --after NAME or --before NAME")
    with locked(root) as data:
        e = movable(root, data, args.name)
        if e.get("intake", {}).get("pending"):
            raise Problem("resume the pending intake before moving this entry")
        give_back(root, e)
        was = {"index": data["entries"].index(e), "state": e["state"]}
        queue_state.remove_entry(data, e)
        placed(data["entries"], e, w, other)
    log(root, "move", args.name, position=w, other=other, **was)
    at = "to the head" if w == "first" else f"{w} {other}"
    commit(root, [LOG], f"Move {args.name} on the brief queue",
           f"{args.name} ({was['state']}) is moved {at} on the brief queue (llm-dlc/tools/brief_queue.py move). Until "
           f"2026-12-04 `move` wrote this line of the queue's log and committed nothing, so the line went into "
           f"whichever commit came next. Its records, its runs and the steps it has taken stay as they are.")
    print(json.dumps(describe(root)["queue"], indent=1))


def cli_remove(root: Path, args: argparse.Namespace):
    saved = None
    with locked(root) as data:
        found = dead_letter.find(data, args.name)
        if found is None:
            raise Problem(f"no brief {args.name} on the queue or in its dead-letter list")
        e = found[1]
        if e.get("intake", {}).get("pending"):
            raise Problem("resume the pending intake before removing this entry")
        if any(run_state(root, r) == "running" for r in e.get("runs", {}).values()):
            raise Problem(f"a run of {args.name} is under way: stop it first (`single_run.py stop`)")
        if e.get("project") and data.get("assembly"):
            if not e.get("generation"):
                pair = json.loads((root / e["project"] / "comparison.json").read_bytes())
                proof_line.stamp(e, pair, landing.commit_id(root, "@-"))
            if args.generation != e["generation"]:
                raise Problem(f"withdraw this exact generation with --generation {e['generation']}")
            active = next((s for s in proof_line.STAGES if s + "-start" in e["done"] and s + "-land" not in e["done"]), None)
            if active and args.run != e["runs"][active]:
                raise Problem(f"withdraw this stopped phase with --run {e['runs'][active]}")
            if active:
                proof_line.HostBudget(root).release(args.run)
            queue_state.update_entry(e, disposition="withdrawn")
            saved = proof_line.event(root, e, "withdrawn", active or "queue", args.run or e["name"])
        else:
            give_back(root, e)
        if e.get(dead_letter.LIST):
            # Set aside and now removed: it goes back to its place among the entries, as a removed one, so that
            # `reopen` finds it where it was.
            was = dead_letter.back(data, e, at=now(), commit=line(root), why="removed from the queue")
            queue_state.history_of(e)[-1].update(action="removed-from-the-dead-letter-list")
            queue_state.update_entry(e, blockedBefore=was["blocker"])
            queue_state.discard_field(e, "retries", None)
        dead_letter.history(e, "withdrawn" if e.get("disposition") == "withdrawn" else "removed", now(), by=who())
        queue_state.transition(e, "remove", actor_role(), "entry withdrawn")
    log(root, "remove", args.name, **({"generation": e["generation"]} if e.get("generation") else {}))
    commit(root, [*([saved] if saved else []), LOG],
           "Withdraw one project generation" if saved else f"Take {args.name} off the brief queue",
           f"{e['name']} is taken off the brief queue (llm-dlc/tools/brief_queue.py remove). Its records and whatever "
           f"of it landed stay as they are" + (", and `brief_queue.py reopen` returns a withdrawn generation with them."
                                                if saved else "."))
    print(json.dumps({"removed": args.name}, indent=1))


def cli_set(root: Path, args: argparse.Namespace):
    over = settings(args.settings)
    if "holdAfter" in over:
        person_or_watcher("saying whether a brief holds the queue after it")   # not a run's own to take back
    with locked(root) as data:
        e = next((e for e in dead_letter.everywhere(data) if e["name"] == args.name and e["state"] != "removed"), None)
        if e is None:
            raise Problem(f"no brief {args.name} on the queue or in its dead-letter list")
        if e.get("intake") and (e["intake"].get("pending") or set(over) - {"run", "generatorRun"}):
            raise Problem("use intake update and confirm its preview for a reviewed brief")
        if ("proofMode" in over and (over["proofMode"] == brief_batch.MODE) != bool(e.get("wholeBrief"))
                or e.get("wholeBrief") and "family" in over):
            raise Problem("the whole-brief policy and family are frozen at roster admission")
        # `generatorRun=none` gives an entry back to the queue: the run that submitted it (a `prove` from
        # inside the run) will not land a review for it, and nothing else ends the wait for one that stopped
        # and is never landed.
        if (family_ := over.pop("family", None)) is not None:
            # Whom the entry is for (families.py). Refused for a delegated case, which keeps its parent's
            # family, and for an entry that has begun.
            try:
                families.assign(e, family_, method="named by `set`", by=who(), at=now())
            except families.Problem as exc:
                raise Problem(str(exc)) from None
            over_family = e["family"]
        else:
            over_family = None
        freed = over.pop("generatorRun", None)
        if freed is not None and freed != "none":
            raise Problem("generatorRun is set by `prove` from inside a run; `generatorRun=none` takes it off the entry")
        checked(over, allow_run=True, root=root, source=e.get("source"))
        _check_unflagged_session(data, over.get("session"), args.name)
        _check_unflagged_session(data, over.get("reviewSession"), f"{args.name} reviewSession")
        freed = queue_state.discard_field(e, "generatorRun", None) if freed else None
        if "run" in over:
            if e.get("preparation") and "notes" not in e["done"]:
                raise Problem("cannot replace the selected preparation during its handoff")
            kind = next((k for k in ("final", "review", "domain", "setup", "generate") if f"{k}-start" in e["done"] or e["state"] == k),
                        "generate" if e.get("brief") else "setup")
            single_run.Run(root, over["run"])
            queue_state.transition(e, "follow-run", actor_role(), "operator selected a run",
                                   phase=kind, record=over.pop("run"))
        if "client" in over and (turn_of_ := proving.key_of(e)) and turn_of_.rsplit("/", 1)[1] != over["client"]:
            # As at its release (round_handoff.resolve_member): a session is continued by the client that keeps it.
            raise Problem(f"{args.name} takes its turn in the proving session {turn_of_}, which is {turn_of_.rsplit('/', 1)[1]}'s, and "
                          f"`client={over['client']}` would have {over['client']} continue it: a session is continued by "
                          f"the client that keeps it. Its model and effort can be changed; another client works it in a "
                          f"new round, on a position that names that client")
        if over.get("review") == "none" and _watcher_landing_active(root, e):
            raise Problem("review is pinned by the active domain run; waive it with `brief_queue.py waive-review` instead of setting review=none")
        if "ending" in over and e["runs"].get("domain"):
            raise Problem("the domain run already has its ending")
        if "earlySetup" in over and (e["runs"] or e["done"] or e["state"] != "queued"):
            raise Problem("early setup is a choice for an unstarted brief")
        if early_setup.adopted(e):
            if set(over) & {"setup", "setupClient", "setupEffort", "setupFirst", "setupContinue", "cycles", "memory"}:
                raise Problem("cannot replace the selected preparation during its handoff")
        queue_state.settings_of(e).update(over)
        if early_setup.enabled(e):
            queue_settings.validate_early_setup(effective(data, e), e)
        for (phase_, field_), key_ in rounds.SETTING_KEYS.items():
            # A member's resolved settings are what it starts with (proof_line.admit): a change made here is
            # one of them from now on, and its record says who made it.
            if key_ in over and (e.get("member") or {}).get("settings"):
                queue_state.member_setting(e, phase_, field_, over[key_], f"`set` by {who()}, {now()}")
        for key in TEXT_KEYS:  # KEY= takes an inline text away: the template's is back
            if key in over and not over[key]:
                queue_state.settings_of(e).pop(key)
        durable_updated_copy = None
        if e.get("durableBrief") and (over or over_family is not None):
            copy_file = root / e["copy"]
            cur_doc = durable_brief.read_admitted(copy_file, e["durableBrief"]["definitionSha256"])
            amend_updates = {**over, **({"family": over_family["key"]} if isinstance(over_family, dict) and over_family.get("key") else {})}
            expected_pred = getattr(args, "expected", None) or cur_doc["definitionSha256"]
            amend_reason = getattr(args, "reason", None) or f"Updated settings via `brief_queue.py set {args.name}`"
            amended_doc = durable_brief.amend(
                cur_doc,
                expected=expected_pred,
                actor=who(),
                reason=amend_reason,
                kind="settings-change",
                settings_updates=amend_updates,
                origin_label="entry",
                root=root,
            )
            durable_brief.write_atomic(copy_file, amended_doc["raw"])
            metadata = durable_brief.queue_metadata(amended_doc, copy_path=e["copy"])
            queue_state.update_entry(e, durableBrief=metadata, settings=dict(metadata["pinnedSettings"]))
            from writer_workspace import configured
            if (authority := configured(root)) and not any(st.endswith("-start") for st in e.get("done") or []):
                import writer_runs
                queue_state.update_entry(e, approvedBrief=writer_runs.freeze_entry(authority, root, e, copy_file))
            durable_updated_copy = e["copy"]
    log(root, "set", args.name, settings=over, **({"generatorRunRemoved": freed} if freed else {}),
        **({"family": over_family} if over_family else {}),
        **({"reason": getattr(args, "reason", None)} if getattr(args, "reason", None) else {}))
    commit_paths = [durable_updated_copy, LOG] if durable_updated_copy else [LOG]
    commit(root, commit_paths, f"Change the settings of {args.name} on the brief queue",
           f"`brief_queue.py set {args.name}`: {json.dumps(over) if over else 'no setting'}"
           + (", and the entry is given back to the queue (generatorRun=none)" if freed else "")
           + ". The line of the queue's log is committed with the command that wrote it, as `add`, `move` and `remove` commit theirs.")
    said = describe(root)
    candidates = [*said["queue"], *said["deadLetter"]]
    if e.get("deadLetter", {}).get("archive"):
        candidates.extend(dead_letter.rows(root, read(root), archived=True))
    print(json.dumps(next(r for r in candidates if r["name"] == args.name), indent=1))


def cli_defaults(root: Path, args: argparse.Namespace):
    given_pairs = settings(args.settings)
    if "ending" in given_pairs:
        raise Problem("ending is declared on each brief, never through defaults")
    if "earlySetup" in given_pairs:
        raise Problem("earlySetup is authorized on each brief, never through defaults")
    if given_pairs.get("prompt") == "verbatim":
        raise Problem("choose prompt=verbatim on the individual brief")
    if given_pairs.get("proofMode") == brief_batch.MODE:
        raise Problem("whole-brief is opt-in until the real multi-PR session gate qualifies")
    if args.new and not args.kind:
        raise Problem("--new defines a kind: name it with --kind")
    # With --kind the pairs are that kind's, in the kinds' file; without, the queue's own defaults.
    over = {} if args.kind else checked(given_pairs, root=root)
    for given in (args.last_session, args.last_generate_session, getattr(args, "last_review_session", None)):
        if given and not run_common.SESSION.fullmatch(given):
            raise Problem(f"not a session id: {given}")
    changed_kind = None
    if args.kind and (given_pairs or args.new):
        with locked(root):
            changed_kind = set_kind(root, args.kind, given_pairs, args.new)
        log(root, "defaults", None, kind=args.kind, settings=given_pairs, before=changed_kind["before"],
            **({"new": True} if args.new else {}))
        commit(root, [KINDS, LOG], f"Change the settings of the kind {args.kind}"[:72],
               f"`brief_queue.py defaults --kind {args.kind}` changed what a brief or phase of the kind {args.kind} "
               f"is started with when nothing is given with its entry ({KINDS}): {json.dumps(given_pairs)}; before, "
               f"{json.dumps(changed_kind['before'])}. An entry's own settings still stand over its kind's, and "
               f"the queue's defaults under them.")
    last_review = getattr(args, "last_review_session", None)
    if over or args.last_session or args.last_generate_session or last_review:
        with locked(root) as data:
            queue_state.queue_defaults(data).update(over)
            if args.last_session:
                client = args.last_session_client or resolved(data, {"name": "-", "settings": {}, "kind": args.kind or "",
                                                                     **({SETTINGS_BY: "kind"} if args.kind else {})})[0]["client"]
                if args.kind:
                    if args.kind not in brief_kinds(data.get("kinds")):
                        raise Problem(f"--last-session --kind names a kind of brief ({', '.join(brief_kinds(data.get('kinds')))}): "
                                      "a phase of the Proof Workflow starts in a session of its own")
                    queue_state.remember_domain(data, client, args.last_session, args.kind, specific=True)
                else:
                    queue_state.remember_domain(data, client, args.last_session, forget_kinds=True)
            if args.last_generate_session:
                queue_state.remember_generation(data, {"generateKind": "pull-requests", "generateClient": DEFAULTS["generateClient"]},
                                                args.last_generate_session)
            if last_review:
                review_client = getattr(args, "last_review_session_client", None) or single_run.REVIEW_CLIENT
                queue_state.remember_review(data, {"reviewClient": review_client}, last_review)
        log(root, "defaults", None, settings=over, **({"lastSession": args.last_session} if args.last_session else {}),
            **({"lastSessionKind": args.kind} if args.last_session and args.kind else {}),
            **({"lastGenerateSession": args.last_generate_session} if args.last_generate_session else {}),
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
                      "lastGenerateSession": sessions.get("lastGenerateSession"),
                      **({"lastReviewSessions": review_last} if review_last else {}),
                      **({"lastSessionsByKind": sessions["lastSessionsByKind"]} if sessions.get("lastSessionsByKind") else {}),
                      **({"kinds": kinds_view(state), "kindsFile": KINDS} if state.get("kinds") else {}),
                      **({"changed": changed_kind} if changed_kind else {})}, indent=1))


def cli_hold_entry(root: Path, args: argparse.Namespace):
    print(json.dumps(cmd_hold_entry(root, args.name, args.batch, args.reason, args.policy), indent=1))


def cli_release(root: Path, args: argparse.Namespace):
    print(json.dumps(cmd_release(root, args.name, args.batch), indent=1))


def cli_reopen(root: Path, args: argparse.Namespace):
    report = cmd_reopen(root, args.name, args.generation, args.dry_run)
    print(json.dumps(report, indent=1))


def cli_blocked(root: Path, args: argparse.Namespace):
    rows = cmd_blocked(root)
    if args.json:
        print(json.dumps(rows, indent=1))
    else:
        for row in rows:
            held = row.get("wouldBeHeld")
            print(f"- {row['name']} [{row['state']}] blocked at {row['nextStep']}: {row['blocker']['why']}"
                  + (f"; batch {row['batch'][:12]}" if row.get("batch") else "")
                  + (f"; it would be held in the list ({held.get('reason') or held.get('until')})" if held else ""))
        print(f"{len(rows)} entr{'y' if len(rows) == 1 else 'ies'} of the queue would be set aside by the next `next`")


def cli_reassess(root: Path, args: argparse.Namespace):
    print(json.dumps(cmd_reassess(root, args.name, args.key, args.audit), indent=1))


def cli_unblocked(root: Path, args: argparse.Namespace):
    rows = cmd_unblocked(root, args.name)
    if args.json:
        print(json.dumps(rows, indent=1))
    else:
        for row in rows:
            print(f"- {row['name']}: {row['outcome']}")
        if not rows:
            print(f"{args.name} names no dead-lettered entry it aims to unblock (the setting `aimsToUnblock`)")


def cli_hold(root: Path, args: argparse.Namespace):
    if args.name or args.batch:
        return cli_hold_entry(root, args)
    with locked(root) as data:
        was = data.get("hold")
        queue_state.transition(data, "hold", actor_role(), "explicit hold", record={"since": now(), "by": who(), "reason": recordable(root, args.reason)})
    if not was:
        log(root, "hold", None, reason=args.reason)
    print(json.dumps({"hold": read(root)["hold"], **({"already": True} if was else {})}, indent=1))


def cli_delegate(root: Path, args: argparse.Namespace):
    if args.withdraw:
        if not args.reason:
            raise Problem("say why the round is given up: --reason TEXT")
        person_or_watcher("withdrawing a staged round")
        print(json.dumps(round_handoff.withdraw(sys.modules[__name__], watcher_root(root), *args.withdraw, args.reason), indent=1))
    elif args.declaration is None:
        raise Problem("delegate takes the round's declaration: `brief_queue.py delegate FILE` (`rounds.py check FILE` validates one)")
    else:
        print(json.dumps(round_handoff.delegate(sys.modules[__name__], root, args.declaration), indent=1))


def cli_families(root: Path, args: argparse.Namespace):
    home = watcher_root(root)
    if args.action == "next":
        person_or_watcher("asking for a family's turn")
        with locked(home) as data:
            try:
                families.ask_next(data, args.family or "", sys.modules[__name__])
            except families.Problem as exc:
                raise Problem(str(exc)) from None
        log(home, "family-asked", None, family=args.family)
        commit(home, [LOG], f"Ask for the next turn for the family {args.family}"[:72],
               "`brief_queue.py families next`: the named family gets the next turn that is given. Nothing at work is interrupted.")
    elif args.action in ("park", "unpark"):
        person_or_watcher("parking a family, or lifting a park")
        try:
            with locked(home) as data:
                key = families.checked_key(args.family)
                if args.action == "park":
                    row = families.park(data, key, families.until_of(args.until), by=who(), at=now(), reason=args.reason)
                else:
                    row = families.unpark(data, key)
        except families.Problem as exc:
            raise Problem(str(exc)) from None
        if args.action == "park":
            log(home, "family-parked", None, family=key, until=row["until"], **({"reason": args.reason} if args.reason else {}))
            commit(home, [LOG], f"Park the family {key}"[:72],
                   f"`brief_queue.py families park`: the family {key} is given no turn until "
                   + (f"the queue entry {row['until']['landed']} is done" if row["until"].get("landed") else "`families unpark` says so")
                   + ". Its entries keep their places in the queue, and nothing at work is interrupted."
                   + (f" Reason: {args.reason}" if args.reason else ""))
        else:
            log(home, "family-unparked", None, family=key, why="a person's or the watcher's word", parkedAt=row.get("at"),
                **({"reason": args.reason} if args.reason else {}))
            commit(home, [LOG], f"Lift the park of the family {key}"[:72],
                   f"`brief_queue.py families unpark`: the family {key} takes its turns again, in the queue's order."
                   + (f" Reason: {args.reason}" if args.reason else ""))
    elif args.action == "set":
        person_or_watcher("changing a family's settings")
        given_ = settings(args.settings)
        usage = ("a family's settings: `families set KEY projectShare=N` (0: off; how many cases of one upstream project may be "
                 "ahead in the family's generation at once), and `families set KEY members.PHASE.FIELD=VALUE` (what the "
                 "family's delegated cases are started with: " + "; ".join(f"{p}: {', '.join(f)}" for p, f in rounds.PHASE_FIELDS.items())
                 + "; an empty VALUE takes a setting back)")
        members_ = {k: v for k, v in given_.items() if k.startswith("members.")}
        plain_ = {k: v for k, v in given_.items() if k not in members_}
        if set(plain_) - {"projectShare"} or not all(v.isdigit() for v in plain_.values()) or not args.family or not given_:
            raise Problem(usage)
        asked_ = {}
        for name_, value_ in members_.items():
            parts_ = name_.split(".")
            if len(parts_) != 3:
                raise Problem(usage)
            asked_.setdefault(parts_[1], {})[parts_[2]] = value_
        try:
            rounds.checked_settings({p: {f: v for f, v in fields.items() if v} for p, fields in asked_.items()}, f"the family {args.family}")
            for phase_, fields_ in asked_.items():   # a field that is only taken back is checked by its name
                if phase_ not in rounds.PHASE_FIELDS or set(fields_) - set(rounds.PHASE_FIELDS[phase_]):
                    raise rounds.Problem(usage)
        except rounds.Problem as exc:
            raise Problem(str(exc)) from None
        with locked(home) as data:
            own_ = families.record(data).setdefault("settings", {}).setdefault(families.checked_key(args.family), {})
            own_.update({k: int(v) for k, v in plain_.items()})
            for phase_, fields_ in asked_.items():
                table_ = own_.setdefault("members", {}).setdefault(phase_, {})
                for field_, value_ in fields_.items():
                    if value_:
                        table_[field_] = value_
                    else:
                        table_.pop(field_, None)
                if not table_:
                    own_["members"].pop(phase_)
            if "members" in own_ and not own_["members"]:
                own_.pop("members")
            # A phase the family now names whole (client, model and effort) is asked of the clients' own rule
            # here; one it names in part is asked when a member is released, with what its kind adds.
            if wrong_ := rounds.triple_problems(own_.get("members") or {}, single_run.agent_client.plan, single_run.SETUP_CLIENT, set(asked_)):
                raise Problem(f"the family {args.family}: {'; '.join(wrong_)}. Give the client, the model and the effort "
                              f"that go together in one command; nothing was changed")
            # With forking on, the cases follow their brief's client: a member setting that names another is
            # refused here, so that a mismatch cannot fall back to a cold session unnoticed (the user, 2026-12-06).
            if wrong_ := fork_client_problem(data, args.family, (own_.get("members") or {}).get("domain") or {}):
                raise Problem(f"the family {args.family}: {wrong_}; nothing was changed")
        log(home, "family-settings", None, family=args.family, settings=given_)
        commit(home, [LOG], f"Change the settings of the family {args.family}"[:72], json.dumps(given_))
    data = read(home)
    if args.action == "costs":
        print(json.dumps(round_handoff.family_costs(sys.modules[__name__], home, data, args.family or families.active(data) or families.BAU), indent=1))
    elif args.action == "forks":
        # Read only: what the first case of each family that delegates would fork, as the queue stands.
        seen = [row for key in ([args.family] if args.family else families.known(data)) for row in fork_view(home, data, key)]
        print(json.dumps(seen, indent=1) if args.json else fork_view_text(seen))
    else:
        seen = families.view(home, data, sys.modules[__name__])
        seen["hold"] = data.get("hold")
        seen["holdAfter"] = [e["name"] for e in data["entries"] if e["state"] not in ("done", "removed")
                             and effective(data, e).get("holdAfter") == "yes"]
        for row in seen["families"]:
            if family_forks(data, row["family"]) and (forks_ := fork_view(home, data, row["family"])):
                row["forks"] = forks_
        if args.json:
            print(json.dumps(seen, indent=1))
        else:
            print(families_text(seen))


def cli_rounds(root: Path, args: argparse.Namespace):
    home = watcher_root(root)
    if args.action == "abandon":
        if not args.parent or not args.reason:
            raise Problem("`rounds abandon PARENT --reason TEXT` closes a brief whose round is out, and gives it nothing")
        person_or_watcher("abandoning a round")
        print(json.dumps(round_handoff.abandon(sys.modules[__name__], home, args.parent, args.reason), indent=1))
    elif args.action == "project":
        if bool(args.parent) == bool(args.batch):
            raise Problem("`rounds project PARENT` or `rounds project --batch ID`: what a brief's run submitted, or a submitted batch")
        seen = round_handoff.projection(sys.modules[__name__], home, read(home), batch=args.batch, parent=args.parent)
        print(json.dumps(seen, indent=1) if args.json else round_handoff.projection_text(seen))
    else:
        rows = [r for r in round_handoff.status(sys.modules[__name__], home, read(home)) if not args.action or r["parent"] == args.action]
        print(json.dumps(rows, indent=1) if args.json else (rounds_text(rows) or "no brief has declared a round"))


def cli_resume(root: Path, args: argparse.Namespace):
    if str((read(root).get("hold") or {}).get("by") or "").startswith("a person"):
        person_or_watcher("ending a hold a person set")
    with locked(root) as data:
        was = data.get("hold")
        queue_state.transition(data, "resume", actor_role(), "operator resumed queue")
    if was:
        log(root, "resume", None, heldSince=was["since"])
    print(json.dumps({"resumed": bool(was), **({"heldSince": was["since"]} if was else {}),
                      "next": "run `brief_queue.py next` (with --finished if a run has ended) to start what is due"
                      if was else "the queue was not held"}, indent=1))


def cli_assembly(root: Path, args: argparse.Namespace):
    root = watcher_root(root)
    if args.integrate:
        import assembly_records
        if refusal := run_common.nested_run_refusal("integrate a shared source proposal"):
            raise Problem(refusal)
        url, proposal = args.integrate
        if not re.fullmatch("[0-9a-f]{64}", proposal):
            raise Problem("select a committed proposal by its complete SHA-256")
        case = str(project_pr.folder(project_pr.lookup(root, url, args.revision)))
        def original(rev, path):
            if subprocess.run(["git","cat-file","-e",rev+"^{commit}"], cwd=root, capture_output=True).returncode:
                raise Problem("the proposed base commit is unavailable")
            raw = subprocess.run(["git","show",rev+":"+path], cwd=root, capture_output=True)
            return None if raw.returncode else raw.stdout
        store = Path(run_common.store(root) or root / "verification/.state")
        with landing.writer(root), assembly_records.collector_lock(store / "assembly-writer"):
            if changed(root, [str(Path(case) / "proposals" / proposal)]):
                raise Problem("commit the proposed manifest and blobs before selecting them for integration")
            result = assembly_records.integrate_proposal(root, case, proposal, original, landing.commit_id(root, "@-"))
            files = [result["record"]] if result["state"] == "overlap" else result["paths"]
            if result["state"] == "applied" and (root / "verification/test-costs/baseline.json.gz").is_file():
                subprocess.run([sys.executable, str(root / "lib/tools/test_costs.py"), "estimate"],
                               cwd=root, check=True, stdout=subprocess.DEVNULL)
                files = [*files, "lib/tests/costs.json"]
            commit(root, files, "Integrate the selected project proposal" if result["state"] == "applied" else
                   "Retain overlapping source changes for integration", f"{url} · {proposal}")
        print(json.dumps(result, indent=1))
        return 0
    if args.reserve_example:
        import assembly_records
        pair = project_pr.lookup(root, args.reserve_example, args.revision)
        path, number = assembly_records.reserve_example(root, str(project_pr.folder(pair)))
        commit(root, [str(path.relative_to(root))], "Reserve the project's example number", pair["url"])
        print(json.dumps(number))
        return 0
    if args.batch:
        if not re.fullmatch("[a-f0-9]{64}", args.batch):
            raise Problem("a submission batch is the full identifier returned by prove")
        editions = {}
        for path in sorted((root / "verification/project-submissions" / args.batch).glob("*.json")):
            members = json.loads(path.read_bytes())["members"]
            editions[path.stem] = [{"position": m["position"], **project_status(root, m["url"], selected=json.loads(
                (root / m["case"] / "comparison.json").read_bytes()))} for m in members]
        if not editions:
            raise Problem("no such submitted project batch")
        print(json.dumps(editions, indent=1))
        return 0
    if args.controls or args.measured:
        with locked(root) as data:
            # The measured operating point changes its two controls and no other: given every default, as it
            # was until 2026-12-04, it put a spend cap or a reservation a person had set back to the default.
            measured = {"setup": 2, "cpus": 12} if args.measured else {}
            policy = proof_line.configured({**data.get("assembly", {}), **measured, **settings(args.controls)})
            proof_line.HostBudget(root).configure(policy)
            queue_state.set_queue_fields(data, assembly=policy)
    state = read(root)
    # `spend` is the cap as it stands now: each phase at what its run's turns have reported (the turn's own
    # cost, session_costs.py), or at its reservation while it runs or reported nothing. Read here, written
    # into the ledger by the next `next`.
    policy = {**proof_line.DEFAULTS, **state["assembly"]} if state.get("assembly") else None
    from types import SimpleNamespace
    usage = json.loads(json.dumps(state.get("assemblyLedger", {})))
    print(json.dumps({"policy": policy, "queue": str(root / QUEUE),
                      **({"spend": proof_line.settle_spend(usage, SimpleNamespace(spent=lambda run: proof_line.run_spent(root, run)), policy)}
                         if policy else {}),
                      "usage": usage}, indent=1))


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
    from writer_workspace import configured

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
    report = cmd_next(root, args.finished, acknowledge=args.finish, parked=args.park, resume_run=args.resume_run, wait=0 if args.poll else None)
    print(json.dumps(report, indent=1))
    if report.get("refused") or report.get("busy") is not None:
        return 1  # nothing was recorded and no step was taken: not a handover that went through


def cli_reconcile(root: Path, args: argparse.Namespace):
    report = cmd_reconcile(root, args.dry_run)
    if args.json or report.get("refused"):
        print(json.dumps(report, indent=1))
    else:
        for row in report["entries"]:
            print(f"- {row['name']} [{row['state']}] {row['url']} · {row['assessment']}: {row['next']}")
            if row.get("report"):
                print(f"    landed report: {row['report']['review']} at {row['report']['commit'][:12]} ({row['report']['note']})")
        if not report["entries"]:
            print("the queue has no Proof Workflow entry")
        done = report.get("reconciled", report.get("wouldReconcile")) or []
        print(("would settle as reported: " if args.dry_run else "settled as reported: ") + (", ".join(r["name"] for r in done) or "none")
              + (f"; the landed line is {report['landedCommit'][:12]}" if report.get("landedCommit") else f"; {report.get('landedLine')}")
              + ("; the queue is held" if report.get("hold") else ""))
        if report.get("logNotCommitted"):
            print(f"the log is not committed: {report['logNotCommitted']}")
    if report.get("refused"):
        return 1


def cli_rules(root: Path, args: argparse.Namespace):
    out = {}
    for path in args.briefs:
        try:
            rules = case_rules(path.read_text())
        except OSError:
            raise Problem(f"no brief at {path}")
        out[str(path)] = {**rules, "note": rules_note(rules)}
    print(json.dumps(out, indent=1))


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
        from writer_workspace import configured
        if not clients and (authority:=configured(root)):
            import writer_attention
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
            print(f"- {r['name']} [{r['workflow']}, {r['state']}]: {runs}" + (f"; ended {r['ended']}" if r.get("ended") else ""))


COMMAND_HANDLERS = {
    "preparation": lambda root, args: early_dispatch.cli(sys.modules[__name__], root, args),
    "batch": lambda root, args: batch_commands.cli(sys.modules[__name__], root, args),
    "brief": brief_records.cli,
    "add": cli_add,
    "assembly": cli_assembly,
    "blocked": cli_blocked,
    "classify": cli_classify,
    "code": cli_code,
    "defaults": cli_defaults,
    "delegate": cli_delegate,
    "families": cli_families,
    "hold": cli_hold,
    "inbox": cli_inbox,
    "intake": lambda root, args: brief_intake.cli(sys.modules[__name__], root, args),
    "list": cli_status,
    "move": cli_move,
    "next": cli_next,
    "waive-review": cli_waive_review,
    "project-job": cli_project_inputs,
    "project-register": cli_project_register,
    "project-publish": cli_project_publish,
    "project-setup": cli_project_inputs,
    "prove": cli_prove,
    "reassess": cli_reassess,
    "reconcile": cli_reconcile,
    "release": cli_release,
    "archive": cli_archive,
    "remove": cli_remove,
    "reopen": cli_reopen,
    "report": cli_report,
    "resume": cli_resume,
    "rounds": cli_rounds,
    "routing-report": cli_routing_report,
    "rules": cli_rules,
    "set": cli_set,
    "status": cli_status,
    "unblocked": cli_unblocked,
    "watch": cli_watch,
}


def queue_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)
    batch_commands.parser(sub)
    early_dispatch.parser(sub)
    brief_records.parser(sub)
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
    a.add_argument("--roster", type=Path, help="confirmed positions, pins and phase dependencies for whole-brief execution")
    a.add_argument("--no-setup", action="store_true")
    a.add_argument("--no-review", action="store_true")
    a.add_argument("--generate", action="store_true", help="write the file's brief first: it is a list of pull requests, or with generateKind=product-planning a handoff to plan from")
    a.add_argument("settings", nargs="*", metavar="KEY=VALUE")
    summary = sub.add_parser("routing-report", help="count the qualified records of one revision-bound submission")
    summary.add_argument("submission", type=Path)
    route = sub.add_parser("classify", help="freeze source routing for an ordered aggregate generation or one comparison")
    route.add_argument("pins", help="JSON array with url, before and after for every input position")
    route.add_argument("--isolated", action="store_true", help="run the classifier without access to the checkout or network")
    route.add_argument("--output", type=Path, help="save this generation's immutable routing record")
    proof = sub.add_parser("prove", help="Proof Workflow: generate a brief and review each PR")
    proof.add_argument("url_or_list")
    execution = proof.add_mutually_exclusive_group()
    execution.add_argument("--whole-brief", action="store_true", help="one owner per phase for this ordinary multi-PR commission")
    execution.add_argument("--per-pr", action="store_true", help="retain individual project admission for this list")
    proof.add_argument("--name", help="whole-brief queue identity")
    proof.add_argument("--roster", type=Path, help="confirmed positions for --whole-brief")
    proof.add_argument("--json", action="store_true")
    proof.add_argument("--reassess", metavar="KEY", help="open a distinct assessment on a recorded pair, or resume the same key")
    proof.add_argument("--revision", help="select the exact recorded revision for a single reassessment")
    proof.add_argument("--correction", type=Path, help="revise the pinned subject and primary question in a new assessment")
    proof.add_argument("--routing-index", type=Path, help="bind intake to these previously frozen source decisions and pairs")
    proof.add_argument("--reuse-from", help="requalify explicitly selected evidence at a full repository commit after classification")
    proof.add_argument("--audit", action="store_true", help="request behavioral conformance on a separate assessment")
    proof.add_argument("--family", help="the family the submitted entries belong to, where it is not business as usual (families.py)")
    register = sub.add_parser("project-register", help="register the owning as-briefed domain's pinned comparisons without child entries")
    register.add_argument("request", type=Path, help="the completed setup request in brief comparison order")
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
    sub.add_parser("inbox", help="add the inbox's new briefs")
    for c in ("list", "status"):
        view = sub.add_parser(c, help="the queue or a submitted PR")
        view.add_argument("url", nargs="?")
        view.add_argument("--revision")
        view.add_argument("--json", action="store_true")
        view.add_argument("--archived", action="store_true", help="show archived dead letters only")
    archive = sub.add_parser("archive", help="archive sealed or policy-held dead letters in one transaction")
    archive.add_argument("--entry", action="append", nargs=3, required=True, metavar=("NAME", "OUTCOME", "REASON"),
                         help="repeat for each entry, choosing from " + ", ".join(dead_letter.OUTCOMES))
    archive.add_argument("--dry-run", action="store_true")
    m = where(sub.add_parser("move", help="move a brief"))
    m.add_argument("name")
    remove = sub.add_parser("remove", help="take a brief off the queue")
    remove.add_argument("name")
    remove.add_argument("--generation", help="the exact admitted Proof Workflow generation")
    remove.add_argument("--run", help="the stopped project phase being withdrawn")
    s = sub.add_parser("set", help="change a brief's settings")
    s.add_argument("name")
    s.add_argument("--reason", help="why the setting changed (recorded in durable brief changelog and queue log)")
    s.add_argument("--expected", help="expected predecessor definitionSha256 or revision for a durable brief")
    s.add_argument("settings", nargs="+", metavar="KEY=VALUE")
    d = sub.add_parser("defaults", help="print or change the defaults")
    d.add_argument("settings", nargs="*", metavar="KEY=VALUE")
    d.add_argument("--last-session")
    d.add_argument("--last-session-client", help="the client of --last-session (default: the defaults' client)")
    d.add_argument("--last-generate-session")
    d.add_argument("--last-review-session")
    d.add_argument("--last-review-session-client", help="the client of --last-review-session (default: agy)")
    d.add_argument("--kind", help=f"the kind whose settings KEY=VALUE changes, in {KINDS} (and the kind --last-session is "
                                  "the last session of); KEY= takes a setting off the kind")
    d.add_argument("--new", action="store_true", help="with --kind: define a kind of brief the file does not have yet")
    code = sub.add_parser("code", help="the digest of the queue's own code in this checkout, which `next` hands over by")
    code.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    watch = sub.add_parser("watch", help="block until the queue has something to say: a phase that ended is landed or flagged, a "
                                         "round is sealed, a brief is returned to, an entry is set aside. For a background task")
    watch.add_argument("--timeout", type=float, default=3300.0, help="seconds to watch at most (exit 3 when nothing happened)")
    watch.add_argument("--interval", type=float, default=WATCH_LOOK, help="seconds between two looks")
    next_ = sub.add_parser("next", help="the handover: every step that is due")
    waive = sub.add_parser("waive-review", help="record a watcher waiver for a pending review launch")
    waive.add_argument("run", help="the exact stopped domain run")
    waive.add_argument("--reason", required=True)
    next_.add_argument("--poll", action="store_true", help="return immediately when another handover is active")
    ack = next_.add_mutually_exclusive_group()
    ack.add_argument("--finished", nargs="?", const=True, default=False, metavar="RUN",
                     help="the run that had stopped has finished; RUN says which, when several briefs of a kind are at work")
    ack.add_argument("--finish", nargs=2, metavar=("RUN", "GENERATION"))
    ack.add_argument("--park", nargs=3, metavar=("RUN", "GENERATION", "READINESS"))
    ack.add_argument("--resume-run", nargs=3, metavar=("RUN", "GENERATION", "READINESS"))
    assembly = sub.add_parser("assembly", help="inspect or configure the Proof Workflow's one-host dispatch budget")
    assembly.add_argument("controls", nargs="*", metavar="KEY=VALUE")
    assembly.add_argument("--batch", help="all pinned editions and dispositions of this submitted list")
    assembly.add_argument("--measured", action="store_true", help="use the measured single-host 1/2/1 operating point")
    assembly.add_argument("--reserve-example", metavar="URL", help="reserve one numbered example for a project comparison")
    assembly.add_argument("--integrate", nargs=2, metavar=("URL","PROPOSAL"), help="integrate one reviewed source proposal by its digest")
    assembly.add_argument("--revision")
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
    settle = sub.add_parser("reconcile", help="the Proof Workflow's entries with their landed reports or next steps; settle "
                                              "the entries whose review is landed and reported, as `next` does")
    settle.add_argument("--dry-run", action="store_true", help="change nothing: no queue change, no log line, no commit, no lock")
    settle.add_argument("--json", action="store_true")
    hold = sub.add_parser("hold", help="land what finishes, start nothing until `resume`; with NAME or --batch, hold an "
                                       "entry or a submitted batch in the dead-letter list whatever the line does")
    hold.add_argument("name", nargs="?", help="an entry: one of the dead-letter list stays there; one of the queue with no "
                                              "phase running goes there, held")
    hold.add_argument("--batch", help="hold every dead-lettered entry of this submitted batch (the full identifier)")
    hold.add_argument("--reason", default="")
    hold.add_argument("--policy", help="with NAME: the entry is set aside by a policy, not by a blocker a fix lifts "
                                       "(provider-filter-stop: a provider's filter stopped its run; it is neither retried nor rerouted)")
    release = sub.add_parser("release", help="end the hold of a dead-lettered entry and ask its blocker again; --batch ends a batch's hold")
    release.add_argument("name", nargs="?")
    release.add_argument("--batch")
    reopen = sub.add_parser("reopen", help="return a withdrawn generation, with its records and what of it landed (a person's call)")
    reopen.add_argument("name")
    reopen.add_argument("--generation", help="the exact withdrawn Proof Workflow generation")
    reopen.add_argument("--dry-run", action="store_true", help="say where it would return to and what it keeps; change nothing")
    sub.add_parser("blocked", help="the entries with a named blocker now, which the next `next` sets aside; reads only").add_argument(
        "--json", action="store_true")
    again = sub.add_parser("reassess", help="classify an entry's pinned change again under a new key, beside its frozen routing")
    again.add_argument("name")
    again.add_argument("key")
    again.add_argument("--audit", action="store_true", help="request behavioral conformance, as `prove --audit` does")
    aims = sub.add_parser("unblocked", help="for a brief that names dead-lettered entries it aims to unblock: what became of each")
    aims.add_argument("name")
    aims.add_argument("--json", action="store_true")
    sub.add_parser("resume", help="end a hold")
    hand = sub.add_parser("delegate", help="a brief's run declares a round of proofs for the line to produce (rounds.py)")
    hand.add_argument("declaration", nargs="?", type=Path, help="the round's declaration, a JSON file (round-declaration/v1)")
    hand.add_argument("--withdraw", nargs=2, metavar=("PARENT", "ROUND"), help="give up a round that is staged and not released")
    hand.add_argument("--reason", default="")
    fam = sub.add_parser("families", help="whom the queue works for now: the active family, the parked ones and why")
    fam.add_argument("action", nargs="?", choices=("next", "set", "costs", "park", "unpark", "forks"))
    fam.add_argument("family", nargs="?")
    fam.add_argument("settings", nargs="*", metavar="KEY=VALUE")
    fam.add_argument("--until", help="with `park`: `landed:NAME` (until the queue entry NAME is done) or `word` (until `families unpark KEY`)")
    fam.add_argument("--reason", default="", help="with `park` and `unpark`: why, for the log")
    fam.add_argument("--json", action="store_true")
    rnd = sub.add_parser("rounds", help="the rounds briefs delegated: denominator, positions, what each waits for")
    rnd.add_argument("action", nargs="?", help="a brief's name, `abandon`, or `project`")
    rnd.add_argument("parent", nargs="?")
    rnd.add_argument("--batch", help="with `project`: a submitted batch's id")
    rnd.add_argument("--reason", default="")
    rnd.add_argument("--json", action="store_true")
    sub.add_parser("rules", help="what a written brief shows of the four case rules").add_argument("briefs", nargs="+", type=Path)
    for command in ("status", "report", "project-setup", "project-job", "project-publish"):
        sub.choices[command].add_argument("--assessment", help="select a recorded reassessment of the pinned pair")
    return ap


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    args = queue_parser().parse_args(argv)
    root = (args.root or root).resolve()
    try:
        result = COMMAND_HANDLERS[args.command](root, args)
    except (Problem, single_run.Problem, ValueError) as e:
        print(f"brief_queue.py: {e}", file=sys.stderr)
        return 1
    return 0 if result is None else result


if __name__ == "__main__":
    AS_COMMAND = True
    sys.exit(main())
