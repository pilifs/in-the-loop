"""The dark run for jobs. After each look that the job runner or the keeper of jobs had at the queue, itl decides what comes next. It does
nothing itself.

    python3 -m factory.services.dark_queue JOURNAL REPOSITORY      in the box

The runner saves what it saw in a pass whose answer is new (jobs/admission_look.py), and the keeper whenever it has something to do
(factory/briefs/queue_keeping.py). One pass here takes what was saved since the last one:

1. Outside the box it leaves out their answers, and adds the record of all attempts.
2. In the box itl reads the job files from Git, asks the rules (dark_jobs.py), and writes its own answer into a journal.
3. Outside again, both answers are compared. `python3 factory dark show` shows the result.

Folder, journal and count are apart from those for landings (dark_run.py). So a change to the rules for jobs doesn't start the other count
again, and trouble here doesn't stop the other part.
"""
from __future__ import annotations

from collections import Counter, OrderedDict, deque
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import functools
import hashlib
import importlib
from itertools import chain, islice
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import traceback
from types import MappingProxyType

from factory.base import decided
from factory.base.problem import Problem
from factory.base.refs import PREFIX
from factory.services import dark_box, dark_jobs
from factory.services.dark_box import identity, open_journal, told

KINDS = (Path(__file__).with_name("dark-jobs.toml"),)
FORM = 4    # Replay keeper looks that saw a local probe and a finished resolver together.
FEED = "feed/passes"
PARTS = {"jobs/start": "starts", "keeper/act": "keeper"}    # the replay that has the reasons for differences
LOST = "A commit that was read for it is gone, so nobody can decide this look again."
LOOKS, STARTS, KEPT = 200, 100, 100    # that this part needs before it may switch, live and since its rules last changed
SLICE, SPEND = 100, 40    # looks and seconds for one pass here. The rest waits for the next one
PAUSE = timedelta(minutes=10)    # reading the queue takes seconds, so several looks are decided together
RULES = {"starts": ("factory.services.dark_jobs", "scheduling", "brief_source", "setup_permits", "admission_look", "assembly_capacity", "runner_capacity",
                    "worker_slots"),
         "keeper": ("factory.services.dark_jobs", "scheduling", "brief_source", "setup_permits", "batch", "admission_history")}


def known() -> dict | None:
    from factory.services import dark_run
    return dark_run.known("jobs", FORM, PARTS.values())


def trouble(status: dict, now: datetime) -> str:
    from factory.services import dark_run
    return dark_run.trouble(status, now, " for jobs")


def saved(root: Path, place: str | None):
    """The looks that the runner and the keeper of the repository at ROOT saved behind a PLACE: the place behind each, its ID and its row.
    Rows from before 24 December 2026 lack what the decision rested on, and one in which the keeper only finished something has none.
    Outside jj the keeper has a folder of its own, and its looks are left out."""
    for behind, text, row in decided.after(decided.folder(root, "verification/.state"), place):
        if row["decision"] == "jobs/start" and "aside" in row["basis"] or row["decision"] == "keeper/act" and "look" in row["basis"] and not row["basis"]["again"]:
            yield behind, hashlib.sha256(text).hexdigest(), row


def look_of(row: dict) -> dict:
    return dark_jobs.seen(row["basis"]) if row["decision"] == "jobs/start" else dark_jobs.keeper_saw(row["basis"])


class _CommittedResults:
    """One-entry cache of committed result indexes within a single comparison batch.

    Keyed by the exact ordered revisions. Any failed read clears the entry, and
    every lookup returns a fresh dict so callers cannot mutate the cached snapshot.
    """

    def __init__(self) -> None:
        self._key: tuple[str, ...] | None = None
        self._value: MappingProxyType | None = None

    def clear(self) -> None:
        self._key = None
        self._value = None

    def get(self, revs: list[str]) -> dict:
        key = tuple(revs)
        if key == self._key and self._value is not None:
            return dict(self._value)
        self.clear()
        found = dark_jobs.results(revs)
        self._key, self._value = key, MappingProxyType(dict(found))
        return dict(found)


_OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_EMPTY_MAP = MappingProxyType({})
MAX_SPEC_ENTRIES = 8192
MAX_SPEC_BYTES = 24 * 1024 * 1024
MAX_TREE_ADDITIONS = 128
MAX_TREE_OIDS = 512


def _clone_spec(value):
    """Deep copy of parsed JSON data so callers cannot mutate cached job specifications."""
    kind = type(value)
    if kind is dict:
        return {k: _clone_spec(v) for k, v in value.items()}
    if kind is list:
        return [_clone_spec(v) for v in value]
    return value


def _tree_oids(root: Path, folder: str, revisions) -> dict[str, str]:
    """Resolve immutable Git tree OIDs for COMMIT:FOLDER in one batch check. Uncertain replies fall back."""
    heads = list(dict.fromkeys(rev for rev in revisions if isinstance(rev, str) and _OID.fullmatch(rev)))
    if not heads:
        return {}
    try:
        done = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype) %(objectname)"],
                              cwd=root, input="".join(f"{rev}:{folder}\n" for rev in heads),
                              capture_output=True, text=True)
    except (OSError, UnicodeError):
        return {}
    lines = done.stdout.splitlines()
    if done.returncode or len(lines) != len(heads):
        return {}
    found = {}
    for rev, line in zip(heads, lines):
        actual, _, oid = line.partition(" ")
        if actual == "tree" and len(oid) == len(rev) and _OID.fullmatch(oid):
            found[rev] = oid
    return found


class _JobSpecs:
    """Bounded per-batch cache of parsed, unchanged job specifications and base tree additions.

    Keyed strictly by immutable Git object IDs (blob OIDs for parsed job dicts, tree OIDs for
    the active base listing and its diff-tree additions). Never caches eligibility, validation,
    claims, held results, notices, priorities, failed reads, or decisions.
    """

    def __init__(self, max_entries: int = MAX_SPEC_ENTRIES, max_bytes: int = MAX_SPEC_BYTES,
                 max_additions: int = MAX_TREE_ADDITIONS, max_trees: int = MAX_TREE_OIDS) -> None:
        self._max_entries = max_entries
        self._max_bytes = max_bytes
        self._max_additions = max_additions
        self._max_trees = max_trees
        self._root: Path | None = None
        self._folder: str | None = None
        self._specs: OrderedDict[str, tuple[dict, int]] = OrderedDict()
        self._spec_bytes = 0
        self._trees: OrderedDict[str, str] = OrderedDict()
        self._base_tree: str | None = None
        self._base_listing: MappingProxyType | None = None
        self._base_ids: frozenset[str] | None = None
        self._additions: OrderedDict[str, MappingProxyType] = OrderedDict()
        self._scan_first = False
        self._scan_base_valid = False
        self._scan_trees: list[str] = []

    def _clear_base(self) -> None:
        self._base_tree = None
        self._base_listing = None
        self._base_ids = None
        self._additions.clear()

    def clear(self) -> None:
        self._specs.clear()
        self._spec_bytes = 0
        self._trees.clear()
        self._clear_base()
        self._scan_first = False
        self._scan_base_valid = False
        self._scan_trees = []

    def begin_scan(self, root: Path, folder: str, revs: list[str]) -> None:
        if self._root != root or self._folder != folder:
            self.clear()
            self._root, self._folder = root, folder
        if self._max_trees > 0:
            missing = [rev for rev in revs if isinstance(rev, str) and _OID.fullmatch(rev) and rev not in self._trees]
            if missing:
                for rev, tree in _tree_oids(root, folder, missing).items():
                    while self._trees and len(self._trees) >= self._max_trees:
                        self._trees.popitem(last=False)
                    self._trees[rev] = tree
        self._scan_first = True
        self._scan_base_valid = False
        self._scan_trees = list(dict.fromkeys(self._trees[rev] for rev in revs[1:] if rev in self._trees))

    def listing(self, rev: str, read, held, job_id_of):
        first, self._scan_first = self._scan_first, False
        tree = self._trees.get(rev)
        if tree is None:
            return read(rev)
        self._trees.move_to_end(rev)
        if first:
            if tree == self._base_tree and self._base_listing is not None:
                self._scan_base_valid = True
                return self._base_listing
            self._clear_base()
            found = read(rev)
            self._base_tree = tree
            self._base_listing = MappingProxyType(dict(found))
            self._base_ids = frozenset(jid for path in found if (jid := job_id_of(path)))
            self._scan_base_valid = True
            return self._base_listing
        if (not self._scan_base_valid or self._base_tree is None or self._base_ids is None
                or held is None or not (self._base_ids <= held)):
            return read(rev)
        if tree == self._base_tree:
            return _EMPTY_MAP
        if tree in self._additions:
            self._additions.move_to_end(tree)
            return self._additions[tree]
        if self._max_additions <= 0:
            return read(rev)
        import job_report
        chunk = [tree, *(other for other in self._scan_trees
                         if other != self._base_tree and other != tree and other not in self._additions)][:16]
        added = job_report._additions(self._root, self._folder, self._base_tree, chunk)
        for other, entries in added.items():
            while self._additions and len(self._additions) >= self._max_additions:
                self._additions.popitem(last=False)
            self._additions[other] = MappingProxyType(entries)
        if tree in self._additions:
            self._additions.move_to_end(tree)
            return self._additions[tree]
        return read(rev)

    def read(self, rev, paths, listing, show_many):
        """The known specifications and the bytes still to parse. A listed blob must be readable and match its ID."""
        from git_objects import git_blob_id
        cached = {path: spec for path in paths if (spec := self.get(listing[path])) is not None}
        missing = [path for path in paths if path not in cached]
        blobs = show_many(rev, missing, listing) if missing else {}
        # Check the whole reply before admitting any of it. A missing blob is not
        # a malformed job for which a later head can supply a different version.
        for path in missing:
            oid, data = listing[path], blobs.get(path)
            if data is None or git_blob_id(data, len(oid)) != oid:
                self.clear()
                raise Problem(f"cannot read job blob {oid[:12]} at {rev[:12]}")
        return cached, blobs

    def get(self, oid: str | None) -> dict | None:
        if oid is not None and oid in self._specs:
            self._specs.move_to_end(oid)
            return _clone_spec(self._specs[oid][0])
        return None

    def put(self, oid: str | None, job: dict, raw_size: int) -> None:
        if (self._max_entries <= 0 or not isinstance(oid, str) or not _OID.fullmatch(oid)
                or raw_size < 0 or raw_size > self._max_bytes):
            return
        if oid in self._specs:
            self._specs.move_to_end(oid)
            return
        while self._specs and (len(self._specs) >= self._max_entries or self._spec_bytes + raw_size > self._max_bytes):
            _, (_, size) = self._specs.popitem(last=False)
            self._spec_bytes -= size
        self._specs[oid] = (_clone_spec(job), raw_size)
        self._spec_bytes += raw_size


def _receipt_heads(look: dict) -> dict:
    other = look.get("otherResults", {})
    if not isinstance(other, dict) or any(not isinstance(head, str) or not _OID.fullmatch(head) for head in other.values()):
        raise Problem("invalid result commit in the keeper look")
    return other


def _other_results(look: dict) -> dict:
    """Only receipts the keeper located on other heads. Those heads need not be queue revisions."""
    import pipeline
    import scheduling
    found = {}
    for job, head in _receipt_heads(look).items():
        for shape in ("flat", "sharded"):    # Same precedence as pipeline.Statuses.
            raw = pipeline.show(head, pipeline.layout.result_rel(job, shape) + "/result.json")
            if raw is not None:
                break
        try:
            receipt = json.loads(raw) if raw else None
        except (ValueError, RecursionError):
            continue
        if not isinstance(receipt, dict) or receipt.get("id") != job or receipt.get("status") not in (*scheduling.TERMINAL, "cancelled"):
            # No evidence for this job. Its missing build check stays unread.
            continue
        # A committed receipt prevents another request even for a cancellation
        # collected by name. In that case there is no terminal prerequisite outcome.
        found[job] = None if receipt["status"] == "cancelled" else receipt["status"]
    return found


def asked(part: str, look: dict, attempts: list, kept: dict, *, committed: _CommittedResults | None = None,
          specs: _JobSpecs | None = None) -> dict:
    """All that the rule of this PART needs, with what the commits say."""
    keeper = part == "keeper"
    try:
        results = committed.get(look["revs"]) if committed is not None else dark_jobs.results(look["revs"])
        # Never add a look's other receipts to the cache shared by identical queues.
        observed = _other_results(look) | dark_jobs.nearby(look) if keeper else dark_jobs.ended(attempts, look)
        statuses = results | observed
        return {"look": look, "statuses": statuses, "files": dark_jobs.read(look, statuses), **({} if keeper else {"kept": kept})}
    except BaseException:
        if committed is not None:
            committed.clear()
        if specs is not None:
            specs.clear()
        raise


@contextmanager
def commits_of(root: Path, *, specs: _JobSpecs | None = None):
    """All that a rule reads here belongs to a commit, so Git's answers can be kept from one pass to the next."""
    import pipeline
    before = pipeline.ROOT, pipeline.git, pipeline.queued_jobs
    pipeline.ROOT, pipeline.git = root, functools.cache(pipeline.git)
    if specs is not None:
        # An inner replay overrides the outer cache until this context exits.
        pipeline.queued_jobs = functools.partial(pipeline.queued_jobs, specs=specs)
    try:
        yield
    finally:
        pipeline.ROOT, pipeline.git, pipeline.queued_jobs = before


def gone(root: Path, look: dict) -> str | None:
    """A commit of the pass that Git no longer has. Any other trouble with Git is an error."""
    revs = dict.fromkeys([*look["revs"], *_receipt_heads(look).values()])
    said = subprocess.run(["git", "cat-file", "--batch-check"], cwd=root, input="\n".join(revs), capture_output=True, text=True, check=True)
    return next((line.split()[0] for line in said.stdout.splitlines() if line.endswith(" missing")), None)


def recorded(root: Path, part: str):
    """The latest looks for the replay of this PART: all that itl's answer rests on, and the older side's. What came before was compared in
    the dark run."""
    starts, before, latest = part == "starts", {}, deque(maxlen=SLICE)
    tries = attempts(root) if starts else []
    for _, id_, row in saved(root, None):
        if PARTS[row["decision"]] == part:
            if starts and len(latest) == SLICE:    # the first one makes room, and what it read about a job still counts
                before |= dark_jobs.lasting(latest[0][1])
            latest.append((id_, look_of(row), dark_jobs.older(row) if starts else dark_jobs.keeper_wanted(row)))
    committed, specs = _CommittedResults(), _JobSpecs()
    try:
        with commits_of(root, specs=specs):
            for id_, look, answer in latest:
                if not gone(root, look):    # otherwise the replay says how many are left
                    given = asked(part, look, tries, before, committed=committed, specs=specs)
                    given |= dark_jobs.relevant(look, given["statuses"], given["files"])
                    if starts:
                        given["kept"] = {job: before[job] for job, *_ in given["files"]["jobs"] if job in before}
                    yield id_, given, answer
                else:
                    committed.clear()
                    specs.clear()
                if starts:
                    before |= dark_jobs.lasting(look)
    finally:
        committed.clear()
        specs.clear()


def attempts(root: Path) -> list[dict]:
    rows = (json.loads(path.read_text()) for path in (root / "verification/.state/attempts").glob("*/*/attempt.json"))
    return [{key: one.get(key) for key in ("id", "job", "number", "source", "startedAt", "status", "finishedAt", "runnerSince")} for one in rows]


def answers(work) -> tuple[dict, float | None]:
    """What the journal says about each look, in the form in which both sides are compared, and when it began."""
    passes, jobs, running, started, due, began = {}, {}, set(), [], {}, None
    ends = set()    # replies to our starts. A job found at work can end too.
    for row in work.events():
        began = began or row["recorded"]["at"] / 1000
        event, data = row["event"], row["event"]["data"]
        kind, job = event["kind"], event["item"].partition("/")[2]
        if kind == "QueueSeen":
            passes[event["id"]] = {"occurred": event["occurred"], "at": row["recorded"]["at"] / 1000, "code": row["recorded"].get("code"),
                                   "part": "keeper" if event["item"] == "keeper" else "starts", "answer": None, "ended": 0}
        elif kind == "StartJob":
            started.append([job, data["source"]])
            jobs.pop(job, None)
            if reply := row["command"].get("answer"):
                ends.add(reply)
        elif kind == "JobEnded":
            running.discard(job)
            # The journal can be ahead of the comparison. Count an end in the pass that recorded it.
            if event["id"] in ends:
                ends.remove(event["id"])
                passes[event["inputs"][0]]["ended"] += 1
        elif kind == "JobStands":
            jobs.pop(job, None)
            if data["state"] == "running":
                running.add(job)
            elif data["state"] != "over":
                jobs[job] = data["state"]
        elif kind == "QueueDecided":
            passes[event["inputs"][0]]["answer"] = {"started": started, "jobs": dict(jobs), "order": data["order"], "running": sorted(running)}
            running, started = running | {job for job, _ in started}, []
        elif kind == "WorkDue":
            due[job] = data["names"]
        elif kind == "KeeperDecided":
            answer = {action: names for action, names in due.items() if names}
            if data.get("unread"):
                answer["unread"] = data["unread"]
            passes[event["inputs"][0]]["answer"] = answer
    return passes, began


def compare(work, rows: list, before: dict) -> dict:
    """Both sides' answers for these ROWS, which follow the look that was compared last BEFORE. The journal says how many there are, so
    nothing is counted twice, and the replays know which differences are explained."""
    from factory.services import dark_run
    import replay
    reasons = {(component.name, id_, pin): why for component in replay.components(PARTS.values())
               for why, group in replay.known(component).items() for id_, pin in group.items()}
    passes, began = answers(work)
    order = list(passes)
    done = order.index(before["pass"]) + 1 if before.get("pass") else 0
    differ = list(before["differ"]) if done else []
    if [id_ for _, id_, _ in rows] != order[done:done + len(rows)]:
        raise Problem("the journal has other looks than those that were saved. Delete it to start again")
    for _, id_, row in rows:
        part, new = PARTS[row["decision"]], passes[id_]["answer"]
        old = dark_jobs.keeper_wanted(row) if part == "keeper" else dark_jobs.older(row) | {"running": sorted(one[0] for one in row["basis"]["running"])}
        if new is not None and not replay.same(old, new):
            differ.append({"part": part, "id": id_, "line": look_of(row)["revs"][0], "pin": replay.agreement(old, new), "what": replay.difference(old, new)})
    compared = [passes[id_] for id_ in order[:done + len(rows)]]
    found, fresh = {}, {}
    for part in PARTS.values():
        mine, other = [one for one in compared if one["part"] == part], [one for one in differ if one["part"] == part]
        why = [reasons.get((part, one["id"], one["pin"])) for one in other]
        lost = sum(one["answer"] is None for one in mine)
        found[part] = {"all": len(mine), "same": len(mine) - lost - len(other), "waiting": 0, "ahead": [],
                       "explained": dict((Counter({LOST: lost}) + Counter(filter(None, why))).most_common()),
                       "unexplained": [one for one, reason in zip(other, why, strict=True) if not reason]}
        fresh[part] = dark_run.live([one for one in mine if one["answer"] is not None], [importlib.import_module(name) for name in RULES[part]], began)
    starts = lambda some: sum(len(one["answer"]["started"]) for one in some if one["part"] == "starts" and one["answer"])
    last, place = order[len(compared) - 1] if compared else None, rows[-1][0] if rows else before.get("place")
    return {"journal": identity(began, last, place), "pass": last, "place": place, "differ": differ, "starts": starts(compared),
            "ended": sum(one["ended"] for one in compared), "live": len(fresh["starts"]), "liveStarts": starts(fresh["starts"]), "liveKept": len(fresh["keeper"]),
            "last": max((one["occurred"] for one in compared), default=None), "compared": found}


def one_pass(here: Path, before: dict) -> dict:
    """Let itl decide the looks that were saved since the last time, and compare."""
    from factory.services import dark_run
    at, root, now = here / "journal", dark_box.REPO, datetime.now(timezone.utc)
    status = {**before, "at": now.isoformat(timespec="seconds")}

    def waits(some):
        left = Counter(PARTS[row["decision"]] for _, _, row in some)
        for part, found in status["compared"].items():
            found["waiting"] = left[part]
        return status
    try:
        if at.exists() and before.get("form") != FORM:
            shutil.rmtree(at)
        if not goes_on(at, before):
            before = {}
        rest = saved(root, before.get("place"))
        rows = list(islice(rest, SLICE))
        line = dark_box.git("rev-parse", PREFIX + "line").strip()    # a landing can change the rules, and then the live count starts again
        if before and not before.get("problem") and not any(found["unexplained"] for found in before["compared"].values()) and (
                timedelta() <= now - datetime.fromisoformat(rows[0][2]["at"]) < PAUSE if rows else before.get("line") == line):
            return waits(chain(rows, rest))
        status = {"at": status["at"], "form": FORM, "line": line}
        at.mkdir(exist_ok=True)
        place = open_journal(at, "dark-run").value(FEED)[0] if (at / "repo").is_dir() else None
        new = [row for row in rows if place is None or later(row[0], place)]
        tries = attempts(root) if any(row["decision"] == "jobs/start" for _, _, row in new) else []
        (at / "facts.json").write_text(json.dumps({"attempts": tries, "passes": [
            {"id": id_, "place": behind, "part": PARTS[row["decision"]], "look": look_of(row)} for behind, id_, row in new]}))
        done = subprocess.run(dark_run.box(at, sys.executable, "-m", "factory.services.dark_queue", str(at), str(root),
                                           hidden=(root / ".jj", root / "verification/.state")), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Problem((done.stderr.strip().splitlines() or [f"the box ended with {done.returncode}"])[-1][:400])
        said = json.loads(done.stdout)
        end = len(rows) - (len(new) - said["decided"])
        status |= {"code": said["code"], **compare(open_journal(at, "dark-run", said["code"]), rows[:end], before)}
        waits(chain(rows[end:], rest))
    except Problem as no:
        status = {**before, **status, "problem": str(no)}
    except Exception as no:
        traceback.print_exc()
        status = {**before, **status, "problem": told(no)}
    return status


def goes_on(at: Path, before: dict) -> bool:
    """Whether this is still the journal that was compared BEFORE, with all of that. If not, everything is compared again."""
    if before.get("form") != FORM or not (at / "repo").is_dir():
        return False
    work, last = open_journal(at, "dark-run"), before.get("pass")
    began = next((row["recorded"]["at"] / 1000 for row in work.events(limit=1, data=False)), None)
    return before.get("journal") == identity(began, last, before.get("place")) and (not last or work.show(last) is not None)


def later(one: str, other: str) -> bool:
    (name, _, at), (than, _, there) = one.partition("@"), other.partition("@")
    return (name, int(at)) > (than, int(there))


def standing(work) -> tuple[dict, dict, bool]:
    """Where the journal left each job: what it says about those that are open, and for those at work when they started, on which commit,
    under which runner and by which command. Also whether the runner may have started jobs that the journal can't know of."""
    open_, working = {}, {}
    for row in work.items("job/"):
        job, event = row["item"].partition("/")[2], max(filter(None, (row["command"], row["latest"])), key=lambda one: one["seq"])["event"]
        if event["kind"] == "StartJob":
            working[job] = event["occurred"], event["data"]["source"], event["data"]["runner"], event["id"]
        elif event["kind"] == "JobStands" and event["data"]["state"] == "running":
            working[job] = event["occurred"], None, event["occurred"], None
        elif event["kind"] == "JobStands" and event["data"]["state"] != "over":
            open_[job] = event["data"]
    last = next((row["event"]["kind"] for row in work.events(item="queue", newest=True, limit=1, data=False)), None)
    return open_, working, last != "QueueDecided"


def kept(jobs: dict) -> dict:
    """What the runner read of a job that it has set aside since, from where the job stands."""
    return {job: {"plan": {"cannotRun": ["said before"] if data["state"] == "unschedulable" else []},
                  "builds": [[one["build"], one["asked"], one.get("said")] for one in data.get("builds", ())]} for job, data in jobs.items()}


def decide(work, facts: dict, *, specs: _JobSpecs | None = None) -> int:
    """Answer each look in one request, together with the place. So a crash loses nothing, and a second pass at the same time is refused."""
    from itl_work import put, record, service, utc
    began, count, (_, generation), (jobs, working, blind) = time.monotonic(), 0, work.value(FEED), standing(work)
    due = {row["item"].partition("/")[2]: row["latest"]["event"]["data"]["names"] for row in work.items("keeper/")}
    committed = _CommittedResults()
    try:
        for one in facts["passes"]:
            if count and time.monotonic() - began > SPEND:
                break
            look, cause, keeper = one["look"], one["id"], one["part"] == "keeper"
            item, who = ("keeper", "job-keeper") if keeper else ("queue", "job-runner")
            seen = [record(cause, "QueueSeen", 1, item, {"saved": {"in": "itl-decisions", "id": cause}}, actor=service(who),
                           occurred=utc(datetime.fromisoformat(look["began"])), inputs=[]), put(FEED, one["place"], generation)]
            generation, count = generation + 1, count + 1
            if commit := gone(dark_box.REPO, look):
                committed.clear()
                if specs is not None:
                    specs.clear()
                work.apply(*seen, record(identity("lost", cause), "QueueLost", 1, item, {"commit": commit}, actor=service("dark-run"), inputs=[cause]))
                blind = blind or not keeper
                continue
            try:
                given = asked(one["part"], look, facts["attempts"], kept(jobs), committed=committed, specs=specs)
                said = dark_jobs.due(**given) if keeper else dark_jobs.answer(**given)
                over = dark_jobs.came_of(working, facts["attempts"], look) if not keeper else {}
            except Exception as error:
                raise Problem(f"no rule could answer the look of {look['began']}. {told(error)}") from error
            if keeper:
                changes, due = to_do(cause, said, due), said
            else:
                changes, jobs, working = follows(look, cause, said, over, jobs, working, blind)
                blind = False
            dark_box.nothing_late()
            work.apply(*seen, *changes)
    finally:
        committed.clear()
        if specs is not None:
            specs.clear()
    return count


def to_do(cause: str, said: dict, before: dict) -> list:
    """What the journal has to hold about a look of the keeper: the lists that aren't as BEFORE, and that all of them were looked at."""
    from itl_work import record, service
    event = lambda name, kind, item, data: record(identity(name, cause, item), kind, 1, item, data, actor=service("dark-run"), inputs=[cause])
    # Missing evidence belongs to this look only. It never asks the keeper to do work.
    actions = (said.keys() | before.keys()) - {"unread"}
    data = {"due": len(said.keys() - {"unread"})}
    if said.get("unread"):
        data["unread"] = said["unread"]
    return [*(event("due", "WorkDue", "keeper/" + action, {"names": said.get(action, [])}) for action in sorted(actions)
              if said.get(action, []) != before.get(action, [])), event("decided", "KeeperDecided", "keeper", data)]


def follows(look: dict, cause: str, said: dict, over: dict, jobs: dict, working: dict, blind: bool) -> tuple[list, dict, dict]:
    """What the journal has to hold about a pass, and where each job stands after it."""
    from itl_work import answer, issue, record, service, utc
    me, working, moment = service("dark-run"), dict(working), lambda text: utc(datetime.fromisoformat(text))
    at, since = moment(look["began"]), moment(look["since"])

    def about(name, kind, job, data, make=record, when=None):
        return make(identity(name, cause, job), kind, 1, "job/" + job, data, actor=me, inputs=[cause], occurred=when)

    def end(job, how, attempt=None, when=None):
        command = working.pop(job)[3]
        return [about("ended", "JobEnded", job, {"how": how} | ({"attempt": attempt} if attempt else {}), when=when and moment(when)),
                *([answer(command, "completed", identity("ended", cause, job))] if command else [])]

    changes = [change for job, how in over.items() for change in end(job, *how)]
    there, started = {job for job, *_ in look["running"]}, dict(said["started"])
    found, lost = sorted(there - working.keys()), sorted(working.keys() - there)
    theirs = [about("found", "JobStands", job, {"state": "running"}, when=since) for job in found]
    theirs += [change for job in lost for change in end(job, "unseen")]
    builds = {job: [{"build": key, "asked": asked} | ({"said": word} if word else {}) for key, asked, word in read["builds"]]
              for job, read in look["jobs"].items() if read.get("builds")}
    now = {job: {"state": state} | ({"builds": heard} if (heard := builds.get(job) or jobs.get(job, {}).get("builds")) else {})
           for job, state in said["jobs"].items()}
    stands = {job: data for job, data in now.items() if jobs.get(job) != data}
    stands |= dict.fromkeys(sorted(jobs.keys() - now.keys() - started.keys() - there), {"state": "over"})
    # The runner's own list of jobs at work counts once both were compared, so that a difference shows only once. If itl can't know what the
    # runner did before, it counts at once.
    changes += [*(theirs if blind else ()),
                *(about("start", "StartJob", job, {"source": source, "runner": since}, issue, at) for job, source in started.items()),
                *(about("stands", "JobStands", job, data) for job, data in stands.items()),
                record(identity("decided", cause), "QueueDecided", 1, "queue", {"order": said["order"], "open": len(now)}, actor=me, inputs=[cause])]
    changes += () if blind else theirs
    working |= {job: (since, None, since, None) for job in found}
    working |= {job: (at, source, since, identity("start", cause, job)) for job, source in started.items()}
    return changes, now, working


def in_the_box(at: Path) -> dict:
    import pipeline
    for name in ("job_report", "project_inputs", "result_inputs", *chain(*RULES.values())):    # the version speaks for the code that is loaded when it's named
        importlib.import_module(name)
    pipeline.workload("release_rehearsal")
    dark_box.client()
    dark_box.prepare(at, KINDS)
    code = dark_box.version(KINDS)
    specs = _JobSpecs()
    try:
        with commits_of(dark_box.REPO, specs=specs):
            return {"code": code, "decided": decide(open_journal(at, "dark-run", code), json.loads((at / "facts.json").read_text()), specs=specs)}
    finally:
        specs.clear()


if __name__ == "__main__":
    dark_box.REPO = Path(sys.argv[2])
    print(json.dumps(in_the_box(Path(sys.argv[1]))))
