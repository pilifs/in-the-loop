"""A disposable examples catalog comparison. No collector, checker or real writer."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "examples/tools"))
import catalog
import build
import find
from engine.python import itl_work
from factory.base.refs import BASE, JOURNAL, LINE
from factory.landing import landing_record as record, landing_relay as relay
from factory.services.dark_box import OLDER

REPOSITORY = "catalog-comparison"
SCAFFOLD = (b"Guide\r\n<!-- examples:begin --><!-- examples:end -->\n"
            b"Keep this paragraph.\r\n<!-- tags:begin --><!-- tags:end -->\nEnd.")
NUMBERS = ["017", "018", "306", "338", "586"]


def load(path):
    return json.loads(path.read_bytes())


def changed(path, update):
    value = load(path)
    update(value)
    path.write_text(json.dumps(value))


def populate(repo):
    source = ROOT / "examples"
    examples = repo / "examples"
    examples.mkdir()
    for name in ("schema", "apps/quorum", "017-*", "306-*", "338-*", "586-*"):
        path, = source.glob(name)
        shutil.copytree(path, examples / path.relative_to(source), symlinks=True)
    shutil.copyfile(source / "tags.json", examples / "tags.json")
    (examples / "README.md").write_bytes(SCAFFOLD)
    unrun = examples / "018-pending"
    unrun.mkdir()
    ex = load(next(examples.glob("017-*/example.json")))
    (unrun / "example.json").write_text(json.dumps(dict(ex, id="018")))
    # Selected Python must never be imported or run.
    tools = examples / "tools"
    tools.mkdir()
    (tools / "build.py").write_text("raise RuntimeError('selected code ran')\n")
    return examples


class Trial:
    def __init__(self, tmp):
        self.tmp, self.repo = tmp, tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        for args in (["init"], ["kinds", "update", "--by", "person"]):
            if args[0] == "kinds":
                kinds = self.repo / ".itl/events/landings.toml"
                kinds.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / ".itl/events/landings.toml", kinds)
            subprocess.run(["itl", "work", *args], cwd=self.repo, capture_output=True, check=True)
        self.work = itl_work.Work(self.repo, by=relay.RECORDER, attempts=1)
        self.empty = self.git("mktree")
        self.line = self.commit("start")
        self.journal = self.commit(dict(schema=OLDER, kind="WriterInitialized", line="develop",
                                        repository=REPOSITORY, after=self.line), self.line)
        self.last, self.count = None, 0
        self.git("update-ref", BASE, self.journal)
        self.event("LandingRecordStarted", dict(landing=self.journal, line=self.line))
        self.examples = populate(self.repo)

    def git(self, *args):
        return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=self.repo, input=b"",
                              capture_output=True, check=True).stdout.decode().strip()

    def commit(self, message, parent=None, tree=None):
        return self.git("commit-tree", tree or self.empty, *(["-p", parent] if parent else []),
                        "-m", json.dumps(message))

    def event(self, kind, data, *inputs):
        when = {} if data.get("late") else {"occurred": record.now()}
        self.last = self.commit(dict(schema=record.SCHEMA, kind=kind, version=1, data=data, inputs=list(inputs),
                                     actor=itl_work.UNKNOWN, journal=self.journal, **when), self.last)
        self.git("update-ref", record.CHAIN, self.last)
        return self.last

    def pin(self, late=False, deliver=True):
        self.count += 1
        self.git("add", "-f", "examples")
        tree = self.git("write-tree")
        line = self.commit("selection", self.line, tree)
        who = dict(attempt=f"attempt-{self.count}", submission=f"catalog/{self.count}")
        facts = dict(before=self.line, candidate=line, **who)
        self.journal = self.commit(dict(schema=OLDER, kind="CommitLanded", line="develop", state="accepted",
                                        previous=self.journal, tree=tree, after=line, repository=REPOSITORY, **facts),
                                   self.journal)
        extra = {"late": True} if late else {}
        asked = self.event("LandingRequested", dict(**facts, **extra))
        self.line = line
        self.git("update-ref", LINE, line)
        self.git("update-ref", JOURNAL, self.journal)
        self.event("CommitLanded", dict(line=line, landing=self.journal, **who, **extra), asked)
        if deliver:
            self.deliver()
        return self.last

    def deliver(self):
        after, generation = self.work.value(relay.CURSOR)
        source = catalog.Source(self.repo)
        with catalog.git_objects.offline():
            relay.publish(self.work, relay.suffix(source.git, self.last, after, False), generation)

    def recover(self, pin, name, *, work=None, repository=REPOSITORY, after=None):
        return catalog.recover(self.repo, work or self.work, repository, pin, self.tmp / name, after=after)

    def compare(self, pin, name):
        """Independently enumerate the fixture and run the existing renderer beside it."""
        target = self.tmp / name
        expected = sorted(p.parent.name[:3] for p in self.examples.glob("[0-9][0-9][0-9]-*/example.json"))
        assert expected == NUMBERS
        with tempfile.TemporaryDirectory(dir=self.tmp) as path:
            root = Path(path)
            examples = root / "examples"
            shutil.copytree(self.examples, examples, symlinks=True)
            with patch.multiple(build, REPO=root, EXAMPLES=examples, SOURCES={}, _TAGS={}):
                assert build.main(["--index-only"]) == 0
            start = time.monotonic()
            answer = self.recover(pin, name)
            elapsed = time.monotonic() - start
            assert answer == load(target / "manifest.json")
            for f in catalog.OUTPUTS:
                raw = (target / f).read_bytes()
                assert raw == (examples / f).read_bytes(), f
                assert catalog.sha(raw) == answer["outputs"][f]
            rows = load(target / "index.json")["examples"]
            assert [row["id"] for row in rows] == expected
            assert catalog.scaffold((target / "README.md").read_bytes()) == SCAFFOLD
            print(f"{name}: {len(expected)} rows, all three files identical, private render {elapsed:.3f}s")
            return {row["id"]: row for row in rows}


def search(folder, *args):
    output = io.StringIO()
    with patch.object(find, "EXAMPLES", folder), contextlib.redirect_stdout(output):
        assert find.main(["--json", *args]) == 0
    return [row["id"] for row in json.loads(output.getvalue())]


def withhold(t, pin, reason, **kwargs):
    try:
        t.recover(pin, "withheld", **kwargs)
    except (ValueError, RuntimeError, subprocess.CalledProcessError, SystemExit) as exc:
        if reason not in str(exc):
            raise
    else:
        raise AssertionError("accepted " + reason)
    assert not (t.tmp / "withheld").exists()


def consumers(t):
    pin = t.pin()
    rows = t.compare(pin, "first")
    manifest = load(t.tmp / "first/manifest.json")
    print("Effective digests", json.dumps({k: manifest[k] for k in ("inputs", "renderer", "outputs")}, sort_keys=True))
    assert rows["017"]["verdict"] == "verified" and rows["017"]["snapshot"] == "current"
    assert rows["018"]["verdictLabel"] == "not run"
    assert rows["338"]["verdict"] is None and rows["338"]["target"]["claims"]["bytes-parent"] == "refuted"
    assert rows["586"]["verdict"] is None and "3/3" in rows["586"]["verdictLabel"]
    index = t.tmp / "first/index.json"
    view = t.tmp / "reader"
    view.mkdir()
    shutil.copyfile(t.examples / "tags.json", view / "tags.json")
    shutil.copyfile(index, view / "index.json")
    assert search(view, "--verdict", "verified") == ["017"]
    assert search(view, "--id", "338", "--claim-status", "refuted") == ["338"]
    assert search(view, "--id", "586") == ["586"] and not search(view, "--id", "586", "--verdict", "verified")
    assert b"(018-pending/example.json)" in (t.tmp / "first/README.md").read_bytes()

    def omit(path):
        changed(path, lambda data: data["examples"].remove(next(r for r in data["examples"] if r["id"] == "338")))

    actual = catalog.render

    def shortened(root):
        actual(root)
        omit(root / "examples/index.json")

    with patch.object(catalog, "render", shortened):
        withhold(t, pin, "cover exactly")
    omit(view / "index.json")  # Feed only this separate comparison copy to the unchanged reader.
    assert not search(view, "--id", "338") and not search(view, "--claim-status", "refuted")
    print("Verified search, claim and historical labels. Dropping 338 hides its claims. Recovery refused the omission.")

    # Derived leftovers cannot supply the answer or change the effective input digest.
    (t.examples / "index.json").write_bytes(b"old")
    (t.examples / "gap-inventory.md").write_bytes(b"old")
    readme = t.examples / "README.md"
    readme.write_bytes(SCAFFOLD.replace(b"<!-- examples:end", b"old table<!-- examples:end")
                      .replace(b"<!-- tags:end", b"old tags<!-- tags:end"))
    other = t.pin(late=True)
    assert t.compare(other, "leftovers") == rows
    before, after = (load(t.tmp / path / "manifest.json") for path in ("first", "leftovers"))
    assert before["selection"]["tree"] != after["selection"]["tree"]
    assert all(before[k] == after[k] for k in ("inputs", "renderer", "outputs"))


def variation(t):
    first = t.pin()
    t.compare(first, "base")
    subject = load(next(t.examples.glob("017-*/example.json")))["subject"]["file"]
    src = t.repo / subject
    src.write_bytes(src.read_bytes() + b"\n")
    second = t.pin()
    assert t.compare(second, "source")["017"]["snapshot"] == "stale"
    prior = load(t.tmp / "base/manifest.json")
    assert t.recover(first, "base") == prior
    changed(t.examples / "tags.json", lambda data: data["domain"].update({"replicated-data": "New wording"}))
    tags = t.pin()
    t.compare(tags, "tags")
    assert b"New wording" in (t.tmp / "tags/README.md").read_bytes()
    assert b"New wording" not in (t.tmp / "base/README.md").read_bytes()
    target = next(t.examples.glob("306-*/target.json"))
    changed(target, lambda data: data["handoff"]["blockers"].pop(0))
    other = t.pin()
    t.compare(other, "sidecar")
    assert (t.tmp / "tags/gap-inventory.md").read_bytes() != (t.tmp / "sidecar/gap-inventory.md").read_bytes()
    assert t.recover(first, "base") == prior
    assert load(t.tmp / "tags/manifest.json")["inputs"] != load(t.tmp / "sidecar/manifest.json")["inputs"]
    print("Original pin survived unrelated arrivals, source-only staleness, new tag wording and changed gaps.")


def failures(t):
    pin = t.pin()
    evidence = next(t.examples.glob("017-*/statement.java"))
    evidence.rename(t.tmp / "absent")
    warning = t.pin(deliver=False)
    withhold(t, warning, "incomplete landing feed")
    t.deliver()
    rows = t.compare(warning, "missing")
    assert "evidence" in rows["017"]["verdictLabel"]
    withhold(t, pin, "wrong repository", repository="different")

    ask = t.work.ask

    def gap(*questions):
        page = ask(*questions)
        page["answers"][2] = None
        return page

    with patch.object(t.work, "ask", side_effect=gap):
        withhold(t, pin, "missing or unordered")

    def interrupt(root):
        assert not (t.tmp / "withheld").exists()
        with patch.multiple(build, REPO=root, EXAMPLES=root / "examples", SOURCES={}, _TAGS={}), patch.object(
                build, "render_gap_inventory", side_effect=RuntimeError("interrupted")):
            build.main(["--index-only"])

    with patch.object(catalog, "render", interrupt):
        withhold(t, pin, "interrupted")
    assert not (t.tmp / "withheld").exists()
    t.recover(pin, "retry")
    readme = t.examples / "README.md"
    a, b = b"<!-- examples:begin -->", b"<!-- examples:end -->"
    c, d = b"<!-- tags:begin -->", b"<!-- tags:end -->"
    for bad in (a+a+b+c+d, a+c+b+d, a+b+c):
        readme.write_bytes(bad)
        withhold(t, t.pin(), "examples/README.md")
        assert readme.read_bytes() == bad
    readme.write_bytes(SCAFFOLD)
    next(t.examples.glob("338-*/example.json")).rename(t.tmp / "missing-example")
    withhold(t, t.pin(), "missing regular catalog input")
    # A listed optional result that Git cannot read must never look like an unrun example.
    oid = t.git("rev-parse", load(t.tmp / "retry/manifest.json")["selection"]["revision"] + ":" +
                next(t.examples.glob("017-*/result.json")).relative_to(t.repo).as_posix())
    blob = t.repo / ".git/objects" / oid[:2] / oid[2:]
    blob.rename(t.tmp / "unreadable")
    withhold(t, pin, "unreadable catalog input")
    print("Missing evidence warned. Feed, repository, interruption, markers, missing input and unreadable blob refused.")


def landing(t):
    first = t.pin()
    second = t.pin(late=True)
    dest = t.tmp / "cli"
    command = [sys.executable, "-IB", str(ROOT / "examples/tools/catalog.py"), "--repo", str(t.repo),
               "--repository", REPOSITORY, "--record", second, "--after", first, "--out", str(dest)]
    answer = json.loads(subprocess.check_output(command))
    assert answer == load(dest / "manifest.json") and answer["selection"]["record"] == second
    assert answer["selection"]["after"] == first and answer["selection"]["revision"] == t.line
    withhold(t, first, "missing from bounded", after=first)
    withhold(t, t.git("rev-parse", second + "^"), "select a CommitLanded")
    ask = t.work.ask

    def wrong(*questions):
        page = ask(*questions)
        page["answers"][-1]["event"]["data"]["line"] = "a" * 40
        return page

    with patch.object(t.work, "ask", side_effect=wrong):
        withhold(t, second, "disagrees with Git")
    before = (dest / "manifest.json").read_bytes()
    try:
        t.recover(first, "cli")
    except ValueError as exc:
        assert "different or incomplete" in str(exc)
    else:
        raise AssertionError("replaced previous bundle")
    assert (dest / "manifest.json").read_bytes() == before
    print("CLI verified a late landing from its checked boundary. Non-landings and mismatched observations refused.")


def boundaries(t):
    # Only the pending example falls back to example.json. A completed
    # example, a historical one and one with a sidecar keep the README link.
    for number in ("017", "338", "586"):
        next(t.examples.glob(number + "-*/README.md")).rename(t.tmp / number)
    pin = t.pin()
    t.compare(pin, "pages")
    folder = next(t.examples.glob("017-*")).name
    link = f"]({folder}/README.md)".encode()
    guide = t.examples / "README.md"
    guide.write_bytes(b"[Authored link" + link + b"\n" + SCAFFOLD)
    decoy = t.pin()
    actual = catalog.render

    def wrong_link(root):
        actual(root)
        path = root / "examples/README.md"
        intro, table = path.read_bytes().split(b"<!-- examples:begin")
        assert link in intro and link in table
        path.write_bytes(intro + b"<!-- examples:begin" + table.replace(link, b"](wrong)"))

    with patch.object(catalog, "render", wrong_link):
        withhold(t, decoy, "missing example link")
    with catalog.git_objects.offline():
        try:
            catalog.inputs(catalog.Source(t.repo), t.empty)
        except ValueError as exc:
            assert "empty catalog" in str(exc), str(exc)
        else:
            raise AssertionError("empty tree accepted")
    bad = t.event("UnknownKind", {})
    withhold(t, t.pin(deliver=False), "invalid relay boundary", after=bad)
    print("Matched absent pages. Rejected a wrong table link, empty tree and unknown relay boundary.")


def main(tmp):
    parser = argparse.ArgumentParser(description=__doc__)
    scenarios = dict(landing=landing, consumers=consumers, variation=variation, failures=failures, boundaries=boundaries)
    parser.add_argument("scenario", choices=scenarios)
    args = parser.parse_args()
    if not __debug__:
        parser.error("run with assertions enabled")
    start = time.monotonic()
    scenarios[args.scenario](Trial(tmp))
    print(f"{time.monotonic()-start:.3f}s, peak KiB: process {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}, "
          f"largest child {resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}")


@contextlib.contextmanager
def isolated():
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        env = dict(HOME=folder, TMPDIR=folder, XDG_STATE_HOME=folder+"/state", XDG_CACHE_HOME=folder+"/cache",
                   XDG_CONFIG_HOME=folder+"/config", XDG_DATA_HOME=folder+"/data", ITL_HOOKS="off",
                   PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                   GIT_AUTHOR_NAME="Writer", GIT_COMMITTER_NAME="Writer", GIT_AUTHOR_EMAIL="a@example.invalid",
                   GIT_COMMITTER_EMAIL="a@example.invalid", GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1")
        with patch.dict(os.environ, env, clear=True):
            yield tmp


if __name__ == "__main__":
    with isolated() as tmp:
        main(tmp)
