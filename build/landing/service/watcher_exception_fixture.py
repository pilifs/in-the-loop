"""Real jj conflicts, disposable writer refs and invented gate results. Never call the landing path.

    python3 lib/tools/experiment.py -- python3 -B -m factory.watcher_exception_fixture
"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
from unittest.mock import patch

from factory.base.places import scratch
from factory.base.refs import LINE, key
from factory.services.session_journal import _environment


def run(root):
    from factory.landing import commit_writer, watcher_exceptions as cases, writer_workspace as ws
    from factory.services import watcher_repair as repair
    import run_common

    def jj(where, *args):
        return ws.jj(where, *args, snapshot=True)

    def write(where, files):
        for name, body in files.items():
            path = where / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)

    def commit(title, files, *parents):
        if parents:
            jj(root, "new", *parents)
        write(root, files)
        jj(root, "commit", "-m", title)
        return run_common.working_parents(root)[0]

    def pin(revision):
        scope = dict(team="demo", round="demo-1", phase="guide", base=base, edition=None)
        return dict(version=1, repository="1"*32, assignment="2"*64, reviewers=["3"*64], handoff="4"*32,
                    scope=key(scope), **scope, revision=revision, expectedLine=line, evidence=key(revision))

    root.mkdir()
    subprocess.run(["jj", "--quiet", "git", "init", "--colocate"], cwd=root, check=True)
    page, vanishes, generated = "guide.md", "gone.md", "verification/scripts.md"
    base = commit("Base", {page: "base", vanishes: "base", generated: "base", ".gitignore": "ignored\n"})
    incoming = commit("Private author text must never appear", {page: "right"}, base)
    child = commit("Dependent", {"child": "next"}, incoming)
    mixed = commit("Also generated", {page: "side", generated: "side"}, base)
    gone = commit("Now clean", {vanishes: "new"}, base)
    line = commit("Left", {page: "left", vanishes: "temporary", generated: "left"}, base)
    advanced = commit("Independent", {vanishes: "base"}, line)
    later = commit("More independent work", {"other": "later"}, advanced)
    authority = commit_writer.Authority(root)
    authority.initialize(line, "1"*32)
    with authority.lock():
        header = authority.record.step()
        header._begin()
        authority.transaction(header.lines())
    folder = root.parent / "exceptions"
    book = cases.Book(folder, create=True)
    first = book.report(pin(incoming), "authored", key("source"))
    second = book.report(pin(gone), "authored", key("source"))
    third = book.report(pin(mixed), "authored", key("source"))
    graph = {incoming: [], child: [incoming], advanced: []}
    assert set(cases.deferred(book.outstanding(), "1"*32, graph)) == {incoming, child}

    # Independent admissions, gate results and the eventual accepted receipt are observations.
    # Never synthesize a landing in the writer or move its real refs.
    tip = line
    real_ref = authority.ref
    authority.ref = lambda name: tip if name == LINE else real_ref(name)

    def refresh(member):
        clean = member["revision"] == gone and tip != line
        return dict(member, disposition="eligible" if clean else "blocked", reason="clean" if clean else "authored",
                    effect="none", control=key(authority.mode()))

    def prepare(row):
        return repair.prepare(book, row["id"], row["token"], authority, refresh)

    def untouched():
        return not any(n.startswith(ws.RESOLUTION_PREFIX) for n in run_common.workspaces(root))

    with ExitStack() as stack:
        for obj, name in ((ws, "land_candidate"), (commit_writer.Authority, "admit"), (commit_writer.Authority, "request"), (ws, "_retire_resolution")):
            stack.enter_context(patch.object(obj, name, side_effect=AssertionError("unexpected writer action")))
        assert repair.inspect(book, first["id"]) == first and untouched()
        # An independent admission between the two checks invalidates the first forecast.
        reads = 0

        def moving(member):
            nonlocal reads, tip
            reads += 1
            if reads == 2:
                tip = advanced
            return refresh(member)

        first = repair.prepare(book, first["id"], first["token"], authority, moving)
        assert first["disposition"] == "moved" and untouched()
        visible = lambda: set(ws.jj(root, "log", "--no-graph", "-r", "visible_heads()",
                                     "-T", 'commit_id ++ "\n"').split())
        heads = visible()
        assert prepare(second)["disposition"] == "recheck" and untouched()
        assert visible() == heads, "the clean preview left a scratch head"
        opened = prepare(first)
        assert opened["disposition"] == "prepared", opened["disposition"]
        detail = opened["repair"]
        assert detail["parents"] == [advanced, incoming] and detail["conflicts"][0]["path"] == page
        assert "Private author" not in json.dumps(book.history(first["id"]))
        assert all(page not in json.dumps(n) for n in book.outstanding(notices=True))
        work = root.with_name(root.name + "-" + detail["workspace"])
        write(work, {page: "both", "ignored": "keep"})
        tip = later
        book = cases.Book(folder)
        edited = prepare(opened)
        assert edited["disposition"] == "edited" and edited["repair"]["lineMoved"]
        assert (work / page).read_text() == "both" and prepare(edited) == edited
        jj(work, "commit", "-m", "Resolve both edits")
        candidate, = run_common.working_parents(work)
        committed = prepare(edited)
        offer = repair.for_runner(book, committed["id"], committed["token"], authority)
        assert offer["revision"] == candidate and offer["expectedLine"] == later and not offer["authorized"]
        write(work, {page: "new edit"})
        try:
            repair.for_runner(book, committed["id"], committed["token"], authority)
        except ValueError:
            pass
        else:
            raise AssertionError("later edit passed through")
        dirty = prepare(committed)
        assert dirty["disposition"] == "dirty"
        pending = prepare(third)
        assert pending["repair"]["pendingGenerated"] == [generated]
        mixed_work = root.with_name(root.name + "-" + pending["repair"]["workspace"])
        write(mixed_work, {page: "settled source"})
        assert prepare(pending)["disposition"] == "generated-pending"
        assert real_ref(LINE) == line
        assert (work / page).read_text() == "new edit" and (work / "ignored").read_text() == "keep"

        tip = commit("Observed merge", {}, later, candidate)
        indirect = prepare(dirty)
        assert indirect["disposition"] == "reconcile" and (work / page).read_text() == "new edit"
        lost = book.report(pin(candidate), "unknown-effect", key("land-candidate/" + candidate))
        book = cases.Book(folder)
        unknown = prepare(lost)
        assert unknown["disposition"] == "reconcile"
        submission = "land-candidate/" + candidate
        # Install an invented prior receipt in the disposable Git store, without admitting anything.
        prior = authority.descriptor(dict(schema=commit_writer.FORMAT, kind="CommitLanded", submission=submission,
                                          repository="1"*32, after=tip, candidate=tip, state="accepted"))
        authority.call("update-ref", commit_writer.PREFIX + "accepted/" + key(submission), prior, "0"*40)
        book = cases.Book(folder)
        settled = prepare(unknown)
        assert settled["disposition"] == "accepted" and settled["repair"]["receipt"]["descriptor"] == prior
        try:
            book.report(dict(pin(candidate), evidence=key("old")), "unknown-effect", lost["subject"],
                        previous=settled["token"])
        except ValueError:
            pass
        else:
            raise AssertionError("terminal receipt reopened")
        assert prepare(indirect)["disposition"] == "retained"
        assert (work / page).read_text() == "new edit" and (work / "ignored").read_text() == "keep"
        assert real_ref(LINE) == line
    print("Passed. Two pinned workspaces retained, both edits preserved, prior receipt recognized. Zero admissions.")


def main():
    import experiment
    experiment.require()
    with scratch("watcher-exception-") as temp:
        area = Path(temp)
        env = _environment(area)
        env.update(PATH=os.defpath + ":" + str(Path(shutil.which("jj")).parent),
                   GIT_ALLOW_PROTOCOL="file", ITL_ORIGINALS_OFF="1", JJ_USER="Fixture",
                   JJ_EMAIL="fixture@example.invalid", ITL_WORK_HOME=str(area / "journals"))
        with patch.dict(os.environ, env, clear=True):
            run(area / "root")


if __name__ == "__main__":
    main()
