"""Interruption and provider controls. Enter only through session_effects_example's disposable child."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
from unittest.mock import patch

import artifacts
from factory.base.refs import LINE, key
from factory.landing import writer_commit
from factory.older import sync
from factory.services.session_effects import Read, compare, digest
from factory.session_effects_lab import (
    FILES, MAIN, MESSAGE, _decision, canonical, check, fact, put, required, run_need, say, schedule,
)


class Interrupted(BaseException):
    """Model a process exit past ordinary callback error handlers."""


def _stop(target, method, edge, action):
    original = getattr(target, method)
    def interrupt(*args, **kwargs):
        if edge == "before":
            raise Interrupted
        original(*args, **kwargs)
        raise Interrupted
    with patch.object(target, method, interrupt):
        try:
            action()
        except Interrupted:
            return
    raise ValueError("callback not reached")


def interrupts(t):
    """One admission, explicit receipt retries. Give every edge fresh bytes to account for."""
    t.ready("explicit")
    effects = [(writer_commit, "archive_run_records"), (t.shop.services.traces, "seal_run_records"),
               (artifacts.Archive, "capture_stream")]
    versions = [b"after admission\n"]
    for _, method in effects:
        versions.append(versions[-1] + method.encode() + b"\n")
    plans = [schedule(t, "interrupts", [run_need("first", body, n+1) for n,body in enumerate(versions[:i])])
             for i in range(1, len(versions)+1)]
    t.run("first", versions[0])
    _stop(t.git, "admit", "after", lambda: t.make("explicit"))
    first = t.receipt()
    if t.events:
        # Projecting an accepted decision is independent of running the missed callback.
        for point in ("before-outcome", "before-join", "after-join"):
            def stop(when):
                if point == when:
                    raise Interrupted
            with patch.object(t.owner, "fault", stop):
                try:
                    t.shop.book.recover()
                except Interrupted:
                    check(t.receipt() == first, "admission changed across journal interruption")
                else:
                    raise ValueError("journal cut not reached")
    result = {"after-admission":_decision(plans[0](t.committed(first)), first_1="missing")}
    check(t.retry() == first, "retry changed receipt")
    for i, (target, method) in enumerate(effects, 1):
        t.run("first", versions[i])
        for edge in ("before", "after"):
            _stop(target, method, edge, t.retry)
            check(t.receipt() == first, "interrupted delivery moved Git")
            answer = plans[i](t.committed(first))
            expected = {"first_" + str(i+1):"missing"} if edge == "before" else {}
            result[method + "-" + edge] = _decision(answer, **expected)
        check(t.retry() == first, "repeated admission")
        check(not artifacts.run_records_owed(), "unsettled note")
        result[method + "-reopened"] = _decision(plans[i](t.committed(first)))
    return result


def originals(t):
    """Interrupt either side of the retry. Legacy records the initial miss only in its hook log."""
    t.ready("explicit")
    review = schedule(t, "originals", [])
    def fail(where):
        if where == "original":
            raise OSError("invented")
    def unreadable(*args, **kwargs):
        raise OSError("invented")
    fault = patch.object(t.owner, "fault", fail) if t.events else patch.object(artifacts.Archive, "capture_stream", unreadable)
    with fault, contextlib.redirect_stderr(io.StringIO()) as warnings:
        first = t.make("explicit")
    rows = t.committed(first)
    if t.events:
        check("1 private original(s) NOT archived" in warnings.getvalue() and len(t.missed) == 1,
              "missing private warning")
        owed, = t.owner.db.execute("SELECT * FROM owed")
        check(owed["digest"] == digest(t.main_bytes) and owed["size"] == len(t.main_bytes), "wrong retry")
        rows.append(Read("original", 1, t.original(t.main)[1], 1, None, key(list(owed)), "pending"))
        target, method, retry = t.owner, "retry_originals", t.retry
    else:
        check((t.shop.services.state.STATE / "hook.log").is_file(), "missing hook notice")
        target, method = t.shop.services.traces, "seal_transcripts"
        retry = lambda: target.seal_transcripts([t.main])
    failed = _decision(review(rows), original="pending" if t.events else "missing")
    result = {"failed":failed}
    for edge in ("before", "after"):
        _stop(target, method, edge, retry)
        check(t.receipt() == first, "retry changed admission")
        entries = t.committed(first)
        if edge == "before" and t.events:
            debt, = t.owner.db.execute("SELECT * FROM owed")
            check(list(debt) == list(owed), "changed private obligation")
            entries.append(Read("original", 1, t.original(t.main)[1], 1, None, key(list(debt)), "pending"))
        missing = {"original":"pending" if t.events else "missing"} if edge == "before" else {}
        result[edge + "-original"] = _decision(review(entries), **missing)
    retry()
    result["retried"] = _decision(review(t.committed(first)))
    return result

@contextlib.contextmanager
def _legacy_inventory(t, workspace=None):
    """Give the existing private backfill only the new provider directories."""
    import raw_logs_until_itl as old

    with (patch.object(old.vm_inventory, "default_root", return_value=workspace or t.root),
          patch.object(old.vm_inventory, "claude_projects", return_value=[t.home]),
          patch.object(old.codex_rollout, "SESSIONS", Path.home() / ".codex/sessions"),
          patch.object(old.agy_transcript, "agy_home", return_value=t.owner.top / "agy"),
          patch.object(old, "TRACES", t.root / "llm-dlc/traces")):
        yield old


def _private_plan(t, case, sources):
    scope = t.scope(case)
    needs = [required(label, t.original(path)[1], body) for label,(path,body) in sources.items()]
    needs.append(required("commit", "git", b"none", applies=False))
    if case == "providers":
        needs.extend([required("silent-cut", "segments", canonical(sources["silent"][1]), applies=t.events),
                      required("helper-cut", "segments", b"none", applies=False)])
    pin = key([scope, [vars(n) for n in needs]])

    def observe(unavailable=()):
        reads = t.evidence({label:path for label,(path, _) in sources.items()})
        if case == "providers":
            if t.events:
                for row in t.owner.db.execute("SELECT cut, name FROM sealed"):
                    label = "silent-cut" if row["name"] == t.original(t.main)[0] else "helper-cut"
                    data = t.owner.verify(row["cut"], materialize=True)
                    reads.append(fact(label, "segments", data, row["cut"]))
            elif any(t.owner.store.root.glob("bindings/*/*")):
                reads.append(fact("helper-cut", "segments", b"none", "unexpected"))
        if t.git.ref(LINE) != t.shop.base or t.owner.journal.read().view.bindings:
            reads.append(fact("commit", "git", b"unexpected", t.git.ref(LINE)))
        for name in unavailable:
            if not any(r.stream == name for r in reads):
                reads.append(Read(name, 1, t.original(sources[name][0])[1], 1, None, None, "unavailable"))
        return compare(scope, needs, reads, pin=pin)

    return observe


def providers(t, workspace):
    """A helper and a session ending silently need private care even without a Git producer."""
    import uuid

    sid, parent = str(uuid.UUID(int=2)), str(uuid.UUID(int=1))
    home = t.owner.providers.codex if t.events else Path.home() / ".codex/sessions"
    helper = home / "2026/12/01" / ("rollout-example-" + sid + ".jsonl")
    meta = dict(type="session_meta", payload=dict(cwd=str(workspace), id=sid, session_id=parent, source="subagent"))
    sources = {
        "silent": (t.main, say("last message without a commit")),
        "helper": (helper, (json.dumps(meta) + "\n").encode()),
        "unknown": (t.home / "other.provider", b"unrecognized entry\n"),
    }
    for path, body in sources.values():
        put(path, body)
    observe = _private_plan(t, "providers", sources)
    if t.events:
        inventory = t.owner.providers.list()
        check([item.path for item in inventory.values() if item.role == "helper"] == [helper], "missing helper")
        for _ in range(2):
            frozen, = t.owner.reconcile()
            check(frozen.session == MAIN and t.owner.verify(frozen.seal.cut, materialize=True)
                  == canonical(sources["silent"][1]), "unbound cut not readable")
        check(not t.owner.db.execute("SELECT 1 FROM sealed WHERE name=?",
                                     (t.original(helper)[0],)).fetchone(), "unwanted helper cut")
    else:
        with _legacy_inventory(t, workspace) as old:
            check(old.save() == old.save() == 0, "private backfill failed")
            copy = artifacts.home().parent / old.SPOT / parent / helper.name
            check(copy.samefile(helper) and copy.read_bytes() == sources["helper"][1], "helper not retained")
    check(not t.git.call("ls-tree", t.shop.base, "--", "llm-dlc/traces"), "unexpected generated output")
    return {"no-commit":_decision(observe(["unknown"]), unknown="unavailable")}


@contextlib.contextmanager
def _unreadable(target):
    """A deterministic read failure also works when the fixture user owns all three files."""
    import builtins
    import os

    def deny(reader):
        def open_file(name, *args, **kwargs):
            if isinstance(name, (str, Path)) and Path(name) == target:
                raise PermissionError("invented read failure")
            return reader(name, *args, **kwargs)
        return open_file
    with (patch.object(builtins, "open", deny(builtins.open)), patch.object(io, "open", deny(io.open)),
          patch.object(os, "open", deny(os.open))):
        yield


def siblings(t):
    sources = {name:(t.home / (name + ".jsonl"), say(name)) for name in FILES}
    for path, body in sources.values():
        put(path, body)
    observe = _private_plan(t, "independent", sources)

    def capture_all():
        if t.events:
            failed = []
            for name in FILES:
                try:
                    t.owner.reconcile(producer=name)
                except PermissionError:
                    failed.append(name)
            return failed
        with _legacy_inventory(t) as old:
            with contextlib.redirect_stderr(io.StringIO()) as errors:
                answer = old.save()
            return [name for name,(path, _) in sources.items() if str(path) in errors.getvalue()] if answer else []

    with _unreadable(sources["middle"][0]):
        failed = capture_all()
        check(failed == ["middle"], "wrong unreadable provider")
        first = _decision(observe(failed), middle="unavailable")
    check(not capture_all() and not capture_all(), "retry failed")
    return {"unreadable":first, "retried":_decision(observe())}

def _private(t, changes):
    """Prepare a real private sibling without sending it to the writer for admission."""
    from factory.landing.writer_checks import Evidence
    s = t.shop
    source = s.snapshot(changes)
    if t.events:
        return s.book.prepare(source, MAIN, private=True)["candidate"]
    revision, change, traced = writer_commit.prepare(s.services, t.git, source, [t.git.ref(LINE)],
                                                      sorted(changes), MESSAGE)
    s.services.operations.note_commit_made(change, MAIN)
    t.git.request("commit/private", t.git.ref(LINE), revision, paths=sorted(set(changes) | set(traced)),
                  policy=Evidence(t.git, s.services).policy(revision), producer=MAIN, prepared=True)
    return revision


def merge(t):
    right_data = {"right.md":b"right\n"}
    t.main_bytes = say("first")
    put(t.main, t.main_bytes)
    body = b"merge\n"
    review = schedule(t, "merge", [run_need("first", body), required("right", "parent", b"right\n")])
    right = _private(t, right_data)
    t.ready("explicit")
    left = t.make("explicit")["candidate"]
    if t.events:
        t.shop.book.recover()
    t.run("first", body)
    t.requested = set(right_data)
    if t.events:
        t.source = t.shop.snapshot(right_data, parents=[left, right])
        result = t.make("explicit")
    else:
        t.shop.jj("new", left, right).check_returncode()
        t.submission = "commit/join"
        check(writer_commit.commit(t.shop.services, t.git, None, MESSAGE,
                                   dict(submission=t.submission, expected=left)) == 0, "merge refused")
        result = t.receipt()
    check(result["parents"] == [left, right], "wrong merge parents")
    rows = t.committed(result)
    if t.events:
        member = t.owner.journal.read().view.required(right)
        check(member["outcome"] == "satisfied" and member["landing"] == result["descriptor"]
              and member["pins"] == t.shop.book.details(right)["pins"], "wrong parent binding")
    else:
        member = json.loads(t.git.call("show", right + ":llm-dlc/traces/alpha/manifest.json"))
        check(member["log"]["sha256"] == digest(canonical(t.main_bytes)), "wrong legacy parent binding")
    right_body = t.git.call("show", result["candidate"] + ":right.md")
    rows.append(fact("right", "parent", right_body, [right, member]))
    return {"merged":_decision(review(rows))}

def replace_commit(t):
    """Rewrite a prepared sibling, preserving the earlier activity and both private byte versions."""
    t.ready("explicit")
    base = t.make("explicit")["candidate"]
    if t.events:
        t.shop.book.recover()
    old = _private(t, {"authored.md":b"earlier draft\n"})
    description = t.git.call("show", "-s", "--format=%B", old).decode()
    earlier = t.main_bytes
    t.main_bytes += say("second")
    t.chosen = b"chosen again\n"
    put(t.main, t.main_bytes)
    wanted = [n for n in t.expectations() if n.stream != "original"]
    destination = t.original(t.main)[1]
    wanted.extend([required("first-original", destination, earlier, stream="original"),
                   required("second-original", destination, t.main_bytes, stream="original", position=2),
                   required("prior-binding", "retained", canonical(earlier)), run_need("first", b"rewrite\n")])
    scope = t.scope("replace")
    pin = key([scope, [vars(n) for n in wanted]])
    t.run("first", b"rewrite\n")
    if t.events:
        snapshot = t.shop.snapshot({"authored.md":b"chosen again\n"})
        req = t.shop.book.prepare(snapshot, MAIN, message=description, carry=old)
        t.attempt, t.submission = req["attempt"], req["submission"]
        result = t.retry()
    else:
        t.shop.jj("new", base).check_returncode()
        put(t.root / "authored.md", b"chosen again\n")
        t.submission = "commit/rewrite"
        check(writer_commit.commit(t.shop.services, t.git, None, description,
                                   dict(submission=t.submission, expected=base)) == 0, "rewrite refused")
        result = t.receipt()
    revision = result["candidate"]
    check(result["parents"] == [base] and not t.git.ancestor(old, revision), "not a rewrite")
    rows = t.committed(result)
    prior = digest(canonical(earlier))
    check((MAIN, prior) in sync.session_trailers(t.git.call("show", "-s", "--format=%B", revision).decode()),
          "lost earlier activity")
    if t.events:
        retained, = t.shop.book.details(revision)["retained"]
        check([retained] == t.shop.book.details(old)["pins"], "different retained cut")
        body = t.owner.verify(retained["cut"], materialize=True)
    else:
        import capture_store
        retained = json.loads(t.git.call("show", revision + ":llm-dlc/traces/alpha/manifest.json"))["logs"][prior]
        former = json.loads(t.git.call("show", old + ":llm-dlc/traces/alpha/manifest.json"))["logs"][prior]
        check(former["cutId"] == retained["cutId"], "different legacy cut")
        _, body = capture_store.CaptureStore().restore(MAIN, prior, retained["cutId"])
    rows.append(fact("prior-binding", "retained", body, [old, revision, retained]))
    return {"replaced":_decision(compare(scope, wanted, rows, pin=pin))}
