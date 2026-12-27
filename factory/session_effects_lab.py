"""Local observations for the session effect exercise. Only the isolated runner constructs these."""
from contextlib import closing, contextmanager, redirect_stderr
from dataclasses import replace
import gzip
import io
import json
import os
from pathlib import Path
import secrets
from types import SimpleNamespace
from unittest.mock import patch

import artifacts
from capture_store import CaptureStore
import trace_cut
from factory.base.refs import JOURNAL, LINE, key
from factory.landing import writer_commit
from factory.older import sync
from factory.services import dark_box, session_capture as capture, session_redaction as redaction
from factory.services.session_effects import Need, Read, compare, digest
from factory.session_commit_fixture import Checkout, environment

MAIN = "alpha"
GENERATED = "llm-dlc/traces/alpha/manifest.json"
RUN = "llm-dlc/loop-summaries"
FILES = ("first", "middle", "last")
MESSAGE = "Exercise a disposable change"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def put(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return path


def say(text):
    return (json.dumps(dict(type="user", message=dict(role="user", content=text))) + "\n").encode()


def canonical(source):
    # Known invented user messages have no replacements or omitted private records.
    return b"".join(trace_cut.serialize(json.loads(row)).encode() for row in source.splitlines())


@contextmanager
def lab(events):
    """New capture root, journal, repositories, stores and cache even between the two columns."""
    policy = redaction.Policy(capture.opaque(), capture.opaque(), (), "", secrets.token_bytes(32),
                              frozenset(), frozenset())
    state = redaction.State(policy, frozenset(), frozenset())
    itl = dark_box.program()
    with capture.rehearsal(lambda: state) as owner:
        env = dict(environment(owner), ITL=itl, ITL_WORK_HOME=str(owner.top / "work"),
                   GIT_ALLOW_PROTOCOL="file", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
        with patch.dict(os.environ, env, clear=True):
            check(artifacts.home() == owner.top / "archive" and artifacts.cache_home() == owner.top / "list-cache"
                  and all(not list(artifacts.store_for(a).list("")) for a in ("ordinary", "restricted")),
                  "unexpected archive")
            shop = Checkout(owner)
            root = shop.root
            services = shop.services
            services.state.running_session = lambda: MAIN
            services.state.without_home = sync.without_home
            services.state.LIVE_SECONDS = sync.LIVE_SECONDS
            services.repo.commit_summary = sync.commit_summary
            services.operations = SimpleNamespace(note_commit_made=sync.note_commit_made)
            home = Path.home() / ".claude/projects/example"
            services.traces.transcript_of = lambda sid: home / (sid + ".jsonl")
            services.traces.sid_of = sync.sid_of
            services.traces.seal_transcripts = sync.seal_transcripts
            paths = {name:root / getattr(sync, name).relative_to(sync.REPO)
                     for name in ("TRACES", "INDEX", "CHANGES_README")}
            put(root / ".git/info/exclude", b"llm-dlc/loop-summaries/\n")
            with patch.multiple(sync, STATE=services.state.STATE, REPO=root, **paths):
                yield Trial(shop, events, owner.providers.claude if events else home)


def _object(archive, sha, encoding):
    path = archive.object_path("restricted", sha, encoding)
    check(path.is_relative_to(artifacts.home()) and path.resolve() == path and path.stat().st_size <= 1<<20,
          "invalid local object")
    raw = path.read_bytes()
    if encoding == "gzip":
        raw = gzip.decompress(raw)
    check(digest(raw) == sha, "damaged spool object")
    return raw


def _piece(archive, row):
    """Read back the occurrence's inventory and actual pack slices. No remote fallback."""
    check(row["access"] == "restricted" and row["status"] == "complete"
          and row["root"] == "segment", "unexpected local disposition")
    manifest = json.loads(_object(archive, row["inventory"]["sha256"], "gzip"))
    member, = manifest["members"]
    chunks = []
    for part in member["parts"]:
        raw = _object(archive, part["object"], part["encoding"])
        chunk = raw[part["offset"]:part["offset"] + part["bytes"]]
        check(len(chunk) == part["bytes"], "missing stream part")
        chunks.append(chunk)
    body = b"".join(chunks)
    check(len(body) == member["bytes"] == row["raw"]["bytes"]
          and digest(body) == member["sha256"] == row["raw"]["sha256"], "wrong member")
    return body


def archive_reads(names):
    """One read per actual occurrence, including unexpected and repeated ones."""
    tails, reads = {}, []
    with closing(artifacts.Archive()) as archive:
        for row in archive.rows():
            stream = row["stream"]
            name = stream["key"]
            label = names.get(name, "unexpected")
            generation = stream["generation"]
            position, prior, identity, body = tails.get(name, (0,0,None,b""))
            if prior != generation:
                check(generation == prior + 1, "skipped generation")
                identity, body = None, b""
            check(stream["predecessor"] == identity and stream["offset"] == len(body), "broken stream dependency")
            body += _piece(archive, row)
            check(digest(body) == stream["prefix_sha256"] and len(body) == stream["prefix_bytes"],
                  "prefix does not match receipt")
            tails[name] = position + 1, generation, row["id"], body
            where = "restricted/" + row["kind"] + "/" + row["logical"]
            reads.append(Read(label, position + 1, where, generation, digest(body),
                              key([row["id"], row["inventory"], stream])))
    return reads


def original_reads(owner, names):
    bodies, counts, generations, reads = {}, {}, {}, []
    for row in owner.db.execute("SELECT rowid,* FROM originals ORDER BY rowid"):
        name = row["name"]
        prior = row["prior"]
        if prior is not None:
            check((name, prior) in bodies, "missing predecessor")
        body = bodies.get((name, prior), b"") + row["suffix"]
        check(len(body) == row["size"] and digest(body) == row["digest"], "bad private readback")
        bodies[name, row["rowid"]] = body
        counts[name] = counts.get(name, 0) + 1
        generations[name] = generations.get(name, 0) + int(prior is None)
        reads.append(Read(names.get(name, "unexpected"), counts[name], "private/" + name,
                          generations[name], digest(body),
                          key([owner.repo, name, row["rowid"], prior, row["digest"]])))
    return reads


def run_key(label):
    return "run-records/checkout/demo/" + label + ".jsonl"


def required(label, destination, body, *, stream=None, position=1, generation=1, applies=True):
    return Need(label, stream or label, position, destination, generation, digest(body), applies)


def run_need(label, body, position=1, generation=1):
    return required(label + "-" + str(position), "restricted/run-record/llm-dlc/loop-summaries/demo/" + label + ".jsonl",
                    body, stream=label, position=position, generation=generation)


def fact(label, destination, body, proof):
    return Read(label, 1, destination, 1, digest(body), key(proof))


class Trial:
    def __init__(self, shop, events, home):
        self.shop, self.events = shop, events
        self.owner, self.git, self.home = shop.owner, shop.authority, home
        self.root = shop.root
        self.main = home / "alpha.jsonl"
        self.chosen = b"chosen\n"
        self.folder = self.root / RUN / "demo"
        self.submission = "commit/explicit"
        self.attempt = None
        self.missed = []

    def scope(self, case):
        return dict(case=case, side="events" if self.events else "legacy", repository=self.owner.repo,
                    base=self.shop.base, policy=capture.Scanner(self.owner._state().policy).fingerprint(),
                    store=key([str(artifacts.home()), str(artifacts.cache_home())]),
                    journal=self.owner.journal.read().head)

    def original(self, path):
        if self.events:
            name = str(path.relative_to(self.owner.providers.root))
            return name, "private/" + name
        if path.is_relative_to(self.home):
            name = "claude/example/" + path.relative_to(self.home).as_posix()
        else:
            name = "codex/" + path.name
        return name, "restricted/session-transcript/transcripts/" + name

    def evidence(self, paths):
        names = {self.original(path)[0]:label for label,path in paths.items()}
        runs = {run_key(label):label for label in FILES}
        if self.events:
            return original_reads(self.owner, names) + archive_reads(runs)
        return archive_reads({**names, **runs})

    def run(self, label, data):
        return put(self.folder / (label + ".jsonl"), data)

    def ready(self, case):
        self.shop.jj("new", self.shop.base).check_returncode()
        self.main_bytes = say("first")
        put(self.main, self.main_bytes)
        self.changes = {"authored.md":self.chosen}
        if case == "partial":
            self.changes["aside.md"] = b"unselected\n"
        self.requested = set(self.changes) - {"aside.md"}
        self.only = sorted(self.requested) if case == "partial" else None
        if self.events or case == "ordinary":
            self.source = self.shop.snapshot(self.changes, message=MESSAGE)
        else:
            for path, body in self.changes.items():
                put(self.root / path, body)

    def make(self, case):
        if self.events:
            request = self.shop.book.prepare(self.source, MAIN, only=self.only,
                                             message=None if case == "ordinary" else MESSAGE)
            self.attempt, self.submission = request["attempt"], request["submission"]
            return self.retry()
        if case == "ordinary":
            self.submission = "hook/" + key([self.source, MAIN])
            self.shop.jj("new", self.source).check_returncode()
            working = writer_commit.jj(self.root, "log", "--no-graph", "-r", "@", "-T", "commit_id", snapshot=True)
            writer_commit.after_plain_commit(self.shop.services, self.git, self.main,
                                            dict(commit_id=self.source, description=MESSAGE),
                                            dict(commit_id=working), self.missed)
        elif case == "automatic":
            check(writer_commit.commit(self.shop.services, self.git, self.only, MESSAGE) == 0,
                  "automatic admission refused")
            self.submission = self.git.read(self.git.ref(JOURNAL))[0]["submission"]
        else:
            self.retry()
        return self.receipt()

    def retry(self):
        if self.events:
            answer, self.missed = self.shop.book.admit(self.attempt)
            check(answer["state"] in ("accepted", "satisfied"), "event admission refused")
        else:
            explicit = dict(submission=self.submission, expected=self.shop.base)
            check(writer_commit.commit(self.shop.services, self.git, self.only, MESSAGE, explicit) == 0,
                  "legacy admission refused")
        return self.receipt()

    def receipt(self):
        receipt = self.git.receipt(self.submission)
        check(receipt and receipt["repository"] == self.owner.repo
              and receipt["submission"] == self.submission
              and receipt["state"] in ("accepted", "satisfied")
              and receipt["evidence"]["integrity"]["errors"] == 0
              and self.git.ancestor(receipt["descriptor"], self.git.ref(JOURNAL))
              and self.git.ancestor(receipt["candidate"], self.git.ref(LINE)), "unconfirmed commit")
        return receipt

    def expectations(self, outcome="accepted"):
        return [
            required("receipt", "git", outcome.encode()),
            required("selection", "tree", self.chosen),
            required("original", self.original(self.main)[1], self.main_bytes),
            required("redacted", "segments", canonical(self.main_bytes)),
            required("binding", "journal" if self.events else "manifest", canonical(self.main_bytes)),
            required("generated", "tree", canonical(self.main_bytes), applies=not self.events),
        ]

    def committed(self, first):
        receipt = self.receipt()
        revision = receipt["candidate"]
        check(first["candidate"] == revision and self.git.receipt(first["submission"]) == first,
              "changed original receipt")
        tree = self.git.call("rev-parse", revision + "^{tree}").decode().strip()
        check(receipt["tree"] == tree, "wrong tree")
        actual = set(self.git.changes(first["before"], revision))
        check(actual - {GENERATED} == self.requested, "scope changed")
        data = self.git.call("cat-file", "blob", revision + ":authored.md")
        reads = [fact("receipt", "git", receipt["state"].encode(), receipt),
                 fact("selection", "tree", data, [revision, tree, sorted(actual)])]
        message = self.git.call("show", "-s", "--format=%B", revision).decode()
        sha = digest(canonical(self.main_bytes))
        check((MAIN, sha) in sync.session_trailers(message), "wrong activity")
        matches = [b for b in first["evidence"]["bindings"]
                   if b["session"] == MAIN and b["sha256"] == sha and b["access"] == "ordinary"]
        check(len(matches) == 1, "ambiguous custody receipt")
        bound, = matches
        descriptor, body = CaptureStore().restore(MAIN, sha, bound["cutId"])
        check(descriptor["bytes"] == bound["bytes"] and descriptor["stream"] == bound["stream"],
              "wrong redacted receipt")
        reads.append(fact("redacted", "segments", body, bound))
        if self.events:
            book = self.shop.book
            prefix = book.recover()
            binding = prefix.view.required(revision)
            check(binding["attempt"] == first["attempt"] and binding["landing"] == first["descriptor"]
                  and binding["pins"] == book.details(revision)["pins"], "wrong event binding")
            check(prefix.view.events[prefix.view.git[receipt["attempt"]]]["data"]["outcome"] == receipt["state"],
                  "missing observed result")
            cuts = [r["cut"] for r in binding["pins"] if self.owner.lookup(r["cut"]).digest == sha]
            check(len(cuts) == 1 and self.owner.verify(cuts[0], materialize=True) == body,
                  "different occurrence")
            native = self.owner.db.execute("SELECT descriptor FROM sealed WHERE cut=?", cuts).fetchone()
            check(native and native[0] == bound["cutId"], "different descriptor")
            reads.append(fact("binding", "journal", body, [prefix.head, binding]))
        if self.git.call("ls-tree", revision, "--", GENERATED):
            manifest = json.loads(self.git.call("cat-file", "blob", revision + ":" + GENERATED))
            log = manifest["logs"][sha]
            check(log["cutId"] == bound["cutId"] and manifest["session_id"] == MAIN, "manifest points elsewhere")
            reads.append(fact("generated", "tree", body, manifest))
            if not self.events:
                reads.append(fact("binding", "manifest", body, [revision, log, message]))
        return reads + self.evidence({"original":self.main})

    def satisfy(self, first):
        revision = first["candidate"]
        if self.events:
            again = self.shop.book.submit_prepared(revision)
            self.attempt, self.submission = again["attempt"], again["submission"]
        else:
            # A real already-reachable receipt, followed by the legacy receipt-return branch.
            from factory.older.sync_commands.writer import submit
            self.submission = "commit/satisfied"
            answer = submit(self.shop.services, self.git, self.submission, revision, revision)
            check(answer["state"] == "satisfied", "expected satisfied")
        check(self.retry()["state"] == "satisfied", "wrong replay")


def schedule(trial, case, extra, outcome="accepted"):
    scope = trial.scope(case)
    wanted = trial.expectations(outcome) + extra
    pin = key([scope, [vars(n) for n in wanted]])
    return lambda rows: compare(scope, wanted, rows, pin=pin)


def _decision(answer, **expected):
    # An intentionally broken control succeeds only when exactly those faults were found.
    problems = {k:v for k,v in answer["states"].items() if v not in ("excluded","complete")}
    matches = (problems == {k.replace("_", "-"):v for k,v in expected.items()}
               and answer["gaps"] == len(expected))
    return dict(answer, expectedOutcomes=matches)


def commit_case(t, case):
    t.ready(case)
    body = b"first version\n"
    t.run("first", body)
    wants = [run_need("first", body)]
    review = schedule(t, case, wants)
    extension = body + b"another record\n"
    if case in ("satisfied","ordinary"):
        after = schedule(t, case, wants + [run_need("first", extension, 2)],
                         "satisfied" if case == "satisfied" else "accepted")
    else:
        after = review
    if case == "missing":
        with patch.object(t.shop.services.traces, "seal_run_records", return_value=0):
            first = t.make(case)
        result = {"suppressed":_decision(review(t.committed(first)), first_1="missing")}
        check(t.retry() == first, "retry changed receipt")
    else:
        first = t.make(case)
        result = {"commit":_decision(review(t.committed(first)))}
    if case == "ordinary":
        t.run("first", extension)
        for _ in range(2):
            if t.events:
                check(t.retry() == first, "ordinary retry changed receipt")
            else:
                writer_commit.after_plain_commit(t.shop.services, t.git, t.main,
                                                 dict(commit_id=first["candidate"]), {}, t.missed)
        result["replayed"] = _decision(after(t.committed(first)))
        return result
    if case == "satisfied":
        t.run("first", extension)
        t.satisfy(first)
    elif case != "missing":
        return result
    prior = t.receipt()
    check(t.retry() == prior, "unstable receipt")
    result["replayed"] = _decision(after(t.committed(first)))
    return result


def failure(t, rewrite):
    """Two healthy siblings, one unreadable input. Keep the original plan across the retry."""
    t.ready("failure")
    bodies = {name:(name + "\n").encode() for name in FILES}
    paths = {name:t.run(name, body) for name,body in bodies.items()}
    needs = [run_need(name, body) for name,body in bodies.items()]
    start = schedule(t, "failure", needs + [required("warning", "operator", b"one"),
                                           required("retry", "spool", b"owed")])
    later = b"replacement\n"
    final = schedule(t, "rewrite" if rewrite else "restored",
                     needs + ([run_need("middle", later, 2)] if rewrite else []))
    capture_stream = artifacts.Archive.capture_stream
    def unreadable(archive, path, *args, **kwargs):
        if path == paths["middle"]:
            raise PermissionError("invented")
        return capture_stream(archive, path, *args, **kwargs)

    with patch.object(artifacts.Archive, "capture_stream", unreadable), redirect_stderr(io.StringIO()) as error:
        first = t.make("failure")
    warning = error.getvalue()
    entries = t.committed(first)
    if ("1 PermissionError" in warning and "Keep the affected run records unchanged" in warning
            and "committed stands" in warning and "middle" not in warning and "invented" not in warning
            and (not t.events or len(t.missed) == 1)):
        entries.append(fact("warning", "operator", b"one", warning))
    folder = artifacts.run_records_id(t.root / RUN)
    if folder in artifacts.run_records_owed():
        entries.append(fact("retry", "spool", b"owed", folder))
        if not any(row.stream == "middle" for row in entries):
            entries.append(Read("middle", 1, needs[1].destination, 1, None, key(folder), "pending"))
    result = {"failed":_decision(start(entries), middle_1="pending")}
    if rewrite:
        t.run("middle", later)
    check(t.retry() == first == t.retry(), "retry changed admission")
    check(folder not in artifacts.run_records_owed(), "stale retry note")
    rows = t.committed(first)
    if rewrite:
        # A rewrite before the first successful capture creates the first physical generation.
        # It cannot satisfy the earlier *logical* occurrence.
        result["raw-replacement"] = _decision(final(rows), middle_1="different", middle_2="missing")
        later_read, = [v for v in rows if v.stream == "middle"]
        check(later_read.digest == digest(later), "replacement not read back")
        rows[rows.index(later_read)] = replace(later_read, position=2)
        rows.append(Read("middle", 1, needs[1].destination, 1, None, None, "irrecoverable"))
        result["after-rewrite"] = _decision(final(rows), middle_1="irrecoverable", middle_2="blocked")
    else:
        result["retried"] = _decision(final(rows))
    return result


def readback_control():
    """Exercise the local hook twice and independently interrupt a read of its packed member."""
    root = Path.cwd() / "checkout"
    body = b"invented record\n"
    put(root / RUN / "demo/first.jsonl", body)
    services = SimpleNamespace(traces=SimpleNamespace(seal_run_records=sync.seal_run_records))
    wanted = [run_need("first", body)]
    scope = dict(case="readback", store=key(str(artifacts.home())))
    pin = key([scope, [vars(n) for n in wanted]])
    for _ in range(2):
        writer_commit.archive_run_records(services, root)
    names = {run_key("first"):"first"}
    result = compare(scope, wanted, archive_reads(names), pin=pin)
    check(result["verified"], "missing local record")
    read = Path.read_bytes
    def damaged(path):
        raw = read(path)
        return raw + b"wrong" if path.is_relative_to(artifacts.home()) else raw
    with patch.object(Path, "read_bytes", damaged):
        try:
            archive_reads(names)
        except (ValueError, gzip.BadGzipFile):
            return dict(verified=True, repeatCount=result["counts"]["complete"], damagedRejected=True)
    raise ValueError("damaged local evidence accepted")
