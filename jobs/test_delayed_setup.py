#!/usr/bin/env python3
"""A running case asks for more setup, through the pipeline: the made-up nested build of jobs/test_readiness.py
as a job that needs a readiness operation, with a runner at work, a watcher's admission, and an unrelated job.

  python3 jobs/test_delayed_setup.py

What it shows is the third gate's shape on a fixture: one logical request, the consumer alone waiting, unrelated
work finishing meanwhile, a resolution job admitted through the same scheduler, the consumer woken by the receipt
and running offline on the prepared inputs, an identical request sharing the one resolution, and a withheld
readiness blocking its consumer with the outcome's name until the cause is put right and it is resolved again.
"""

import argparse
import contextlib
import datetime
import functools
import hashlib
import http.server
import io
import itertools
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import readiness  # noqa: E402
import sandbox  # noqa: E402
import test_door  # noqa: E402
import test_formats  # noqa: E402
import test_readiness  # noqa: E402
from test_door import TOOL  # noqa: E402
from test_formats import Repo  # noqa: E402
from test_readiness import BUILD, Quiet  # noqa: E402

del test_door, test_formats, test_readiness   # their tests are their own: only the helpers are used here

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

CONSUME = 'ITL_READINESS_OUT="$PWD" bash build.sh && mv built.txt read.txt'


class APersonsAnswer(unittest.TestCase):
    def test_a_person_is_at_a_terminal_and_an_agents_shell_is_told_from_one_by_either_of_two_signs(self):
        """What `sources allow` and `sources replace` ask before they record anything. Each sign is enough to
        refuse: a shell with no terminal, and a terminal inside a session that marks its commands. It is a check
        against a slip, and not a lock: a process that gives itself a terminal and drops the marks passes it."""
        import pipeline
        terminal, pipe = mock.Mock(isatty=lambda: True), mock.Mock(isatty=lambda: False)
        marks = ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "CODEX_SESSION_ID", "ANTIGRAVITY_AGENT",
                 "ANTIGRAVITY_CONVERSATION_ID")
        # An empty environment, so that no mark of the session that runs this test gets in, not even one added later.
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch.object(sys, "stdin", terminal), mock.patch.object(sys, "stdout", terminal):
                at_terminal = bool(pipeline.person_at_terminal())
                with_each = []
                for mark in marks:
                    with mock.patch.dict(os.environ, {mark: "1"}):
                        with_each.append(bool(pipeline.person_at_terminal()))
            without = []
            for stdin, stdout in ((pipe, terminal), (terminal, pipe), (pipe, pipe)):
                with mock.patch.object(sys, "stdin", stdin), mock.patch.object(sys, "stdout", stdout):
                    without.append(bool(pipeline.person_at_terminal()))
        self.assertEqual((at_terminal, with_each, without), (True, [False] * len(marks), [False] * 3))


THEIRS = "the job of another command"


class Given(argparse.Namespace):
    """The options of a command without its parser, which takes long to build. What isn't given is None."""

    def __getattr__(self, name):
        return None


@contextlib.contextmanager
def written_meanwhile(path):
    """The lock of whoever writes a job, taken just after another command wrote its own to PATH."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(THEIRS)
    yield


class RequestFiles(unittest.TestCase):
    """What may lie in a request's file, in this working copy and at the commits of the jobs that ask for it. Commits and view
    are made up, so that no process runs. `AnAdmission` reads real ones."""

    DAMAGED = ("", "{", "[1]", '{"storage": {"version": 1}}', '{"describes": ["draft"]}')

    def setUp(self):
        import pipeline
        self.pipeline, self.commits = pipeline, {}
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(pipeline, "ROOT", self.root))
        self.enterContext(mock.patch.object(pipeline, "show", lambda commit, path: self.commits.get((commit, path))))
        self.enterContext(mock.patch.dict(os.environ, {"VERIFY_MACHINE_CONFIG": "", "VERIFY_READINESS_DIR": str(self.root / "store")}, clear=True))

    def request(self, name, **step):
        """The operation NAME, the key that names its file, and that file here."""
        operation = {"schema": readiness.OPERATION, "title": f"Build {name}", "describes": {"task": name}, "level": "builds", "base": {"path": "/nowhere"},
                     "task": {"steps": [{"name": "build", "run": "true", **step}]}, "outputs": [{"path": "built.txt"}]}
        key = readiness.key(operation)
        path = self.root / readiness.FOLDER / f"{key}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        return operation, key, path

    # guards: esc-6a59ca9f506542caaf494f764585fc6c
    def test_a_request_is_read_only_where_the_file_fits_its_name(self):
        wanted, key, here = self.request("wanted")
        name, wrong = here.relative_to(self.root).as_posix(), (*self.DAMAGED, json.dumps(self.request("another")[0]))
        read = lambda: self.pipeline.request_operation(key, ["older", "newer"])
        self.assertIsNone(read())
        for held in wrong:
            here.write_text(held)
            self.commits = {("older", name): held}
            self.assertIsNone(read(), held)
            self.commits["newer", name] = json.dumps(wanted)
            self.assertEqual(read(), wanted, held)
        here.write_text(json.dumps({**wanted, "title": "In other words"}))
        self.assertEqual(read()["title"], "In other words")

    # guards: esc-7b9fd59a29b04835a096209489918b3e
    def test_resolve_takes_what_is_no_operation_for_a_damaged_file_and_answers_the_other_requests(self):
        """An object that is no operation ended it, here or at an asking commit, and nobody got an answer."""
        older, newer = "a" * 40, "b" * 40
        requests = {name: self.request(name) for name in ("here", "there", "healthy")}
        ids = {name: [f"20261226-00000{n}-{name}" for n in (1, 2)] for name in requests}
        view = {"snapshot": {"queueHeads": []},
                "jobs": [{"id": job, "state": "waiting", "source": commit} for asking in ids.values() for job, commit in zip(asking, (older, newer))],
                "readiness": [{"key": key, "state": "waiting", "unanswered": True, "wantedBy": ids[name], "resolvers": []} for name, (_, key, _) in requests.items()]}
        texts = lambda: [path.read_text() for _, _, path in requests.values()]
        for held in (*self.DAMAGED, json.dumps(self.request("another")[0])):
            shutil.rmtree(self.root / "verification/jobs", ignore_errors=True)      # the last round's jobs have the names of this second too
            for name, (operation, _, path) in requests.items():
                path.write_text(json.dumps({**operation, "title": f"The {name} one in other words"}))
                self.commits.update({(commit, path.relative_to(self.root).as_posix()): json.dumps(operation) for commit in (older, newer)})
            before, (committed, _, here), (_, _, there) = texts(), requests["here"], requests["there"]
            here.write_text(held)
            self.commits[newer, there.relative_to(self.root).as_posix()] = held
            with self.subTest(held=held), mock.patch.object(self.pipeline, "view_of", return_value=view), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(self.pipeline.main(["resolve", "--json"]), 0)
                said = json.loads(out.getvalue())
                runs_on = [json.loads((self.root / row["path"]).read_text())["source"]["revision"] for row in said["written"]]
                self.assertEqual(texts()[1:], before[1:])
                if held in self.DAMAGED:      # each request on the latest asking commit that has it, and the damaged file is written again
                    self.assertEqual((runs_on, said["skipped"], json.loads(here.read_text())), ([newer, older, newer], [], committed))
                else:                         # whoever admits the job would commit this file with it
                    self.assertEqual((runs_on, here.read_text()), ([older, newer], held))
                    self.assertIn("is not the operation of that key", said["skipped"][0]["why"])

    # guards: esc-03c6c817a5aa47cd9826945ac1eac90f
    def test_an_answer_never_takes_the_file_of_another_job(self):
        """Two commands that answered one request in the same second wrote one file, and both said that the job was theirs. An ordinary
        job with such a title was lost in the same way. A preview promised the job all the same."""
        requests = {name: self.request(name) for name in ("taken", "free")}
        taken, free = (key for _, key, _ in requests.values())
        self.commits = {("a" * 40, path.relative_to(self.root).as_posix()): json.dumps(operation) for operation, _, path in requests.values()}
        view = {"snapshot": {"queueHeads": []}, "jobs": [{"id": "20261226-000000-asks", "state": "waiting", "source": "a" * 40}],
                "readiness": [{"key": key, "state": "waiting", "unanswered": True, "wantedBy": ["20261226-000000-asks"], "resolvers": []} for key in (taken, free)]}
        self.enterContext(mock.patch.object(self.pipeline, "view_of", return_value=view))
        self.enterContext(mock.patch.object(self.pipeline, "now", return_value=datetime.datetime(2026, 12, 27, tzinfo=datetime.timezone.utc)))

        def resolve(*args):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(self.pipeline.main(["resolve", "--json", *args]), 0)
            said = json.loads(out.getvalue())
            return {row["key"]: row["path"] for row in said["written"]}, {row["key"]: row["why"] for row in said["skipped"]}
        both, _ = resolve("--dry-run")
        theirs = self.root / both[taken]
        with mock.patch.object(self.pipeline.batch.immutable, "publication_lock", lambda _: written_meanwhile(theirs)):
            wrote, skipped = resolve()
        self.assertEqual((wrote, list(skipped), theirs.read_text()), ({free: both[free]}, [taken], THEIRS))
        self.assertIn(f"{theirs.stem} already exists", skipped[taken])
        self.assertEqual([path.exists() for _, _, path in requests.values()], [False, True])      # nothing of a refused answer is written
        (self.root / both[free]).unlink()
        self.assertEqual(resolve("--dry-run"), (wrote, skipped))
        theirs.unlink()
        self.assertEqual(resolve(), (both, {}))


class SubmittedAgain(unittest.TestCase):
    """`resubmit` with an ordinary job that asks for two requests, a row of a batch, and a resolution job that asks for one and resolves another
    at its own commit. None of them states a level. The line has lost the requests since the jobs' commit. No process runs."""

    def setUp(self):
        RequestFiles.setUp(self)
        written, named, later, numbers = "a" * 40, "c" * 40, "b" * 40, iter(range(10, 60))
        commit = lambda *args, **_: argparse.Namespace(stdout=written if args[0] == "log" and "/jobs/" in args[-1] else later)
        self.enterContext(mock.patch.object(self.pipeline, "git", commit))
        self.enterContext(mock.patch.object(self.pipeline, "resolve", lambda commit: commit))
        self.named = self.pipeline.new_id
        self.enterContext(mock.patch.object(self.pipeline, "new_id", lambda *_: f"20261227-0000{next(numbers)}-again"))
        self.enterContext(mock.patch.object(os, "fsync"))      # nothing here is about a power cut
        four, seven = {"door": {"pins": [{"path": "g/a/1/a-1.pom", "sha256": "ab" * 32}]}}, {"expectExit": 1}      # by the level of the job format that they need
        self.wanted = {name: RequestFiles.request(self, name, **seven)[0] for name in ("job", "row", "resolved")}
        self.wanted |= {name: {**RequestFiles.request(self, name)[0], **four} for name in ("named", "needed")}
        self.commits = {(named if name == "named" else written, self.path(name).relative_to(self.root).as_posix()): json.dumps(operation)
                        for name, operation in self.wanted.items()}
        body = {"title": "Made up", "description": "A made-up job of a test that runs nothing.", "resources": {}, "steps": [{"run": "true"}]}
        asks = lambda *names: {**body, "purpose": "build", "workload": "generic", "environment": {"network": "none"}, "needs": [{"readiness": self.path(n).stem} for n in names]}
        row, = self.pipeline.batch.submit({"schema": self.pipeline.batch.MANIFEST_SCHEMA, "batch": "made-up", "created": "2026-12-26T00:00:00+00:00",
                                           "template": asks("row"), "rows": [{"row": "one"}]}, self.pipeline)["jobs"]
        self.old = {"job": "20261226-000000-job", "row": row, "resolution": "20261226-000000-resolution"}
        self.write("job", {**asks("named", "job"), "source": {"revision": named}})
        self.write("resolution", {**asks("needed"), "purpose": "resolve", "workload": "resolution", "labels": {"readiness": [self.path("resolved").stem]}})

    def write(self, name, work):
        old = self.old[name]
        self.pipeline.write_json(self.root / f"verification/jobs/{old}.json", {"schema": "itl-job/v2", "id": old, **work, "submitted": {"at": "2026-12-26T00:00:00+00:00"}})

    def path(self, name):
        """Where the file of a request belongs."""
        return self.root / readiness.FOLDER / f"{readiness.key(self.wanted[name])}.json"

    def again(self, job_id, *drop, revision=None):
        """The new job, and what `resubmit` said of it."""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.pipeline.cmd_resubmit(Given(id=job_id, revision=revision, drop=drop))
        return json.loads((self.root / out.getvalue().split("wrote ")[1].split(", superseding")[0]).read_text()), out.getvalue()

    # guards: esc-67376e6586f142fab4e30129988b195f
    def test_no_job_is_submitted_again_while_another_file_has_its_requests_name(self):
        """resubmit wrote the job and, for a row, moved the batch to it. Nothing could resolve the request after that."""
        files = lambda: {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        for name, request in (("job", "job"), ("row", "row"), ("resolution", "needed"), ("resolution", "resolved")):
            path = self.path(request)
            for held in (json.dumps(self.wanted["named"]), *(RequestFiles.DAMAGED if name == "job" else ())):
                path.write_text(held)
                before = files()
                with self.subTest(request=request, held=held), self.assertRaisesRegex(SystemExit, f"nothing was submitted:\n  {path.relative_to(self.root)} holds "):
                    self.again(self.old[name])
                self.assertEqual(files(), before)
            if request != "resolved":
                path.unlink()
        # The label is no matter here if the job resolves at another commit, if there is none, or if this is no resolution job.
        self.commits |= {("d" * 40, self.path(name).relative_to(self.root).as_posix()): json.dumps(self.wanted[name]) for name in ("needed", "resolved")}
        old = json.loads((self.root / f"verification/jobs/{self.old['resolution']}.json").read_text())
        for work in ({**old, "source": {"revision": "d" * 40}}, {key: value for key, value in old.items() if key != "labels"}, {**old, "workload": "generic"}):
            self.write("resolution", work)
            self.assertEqual(self.again(old["id"])[0]["supersedes"], old["id"])

    # guards: esc-48f70e8fc80c4db7913d934bf350a7c4
    def test_no_job_is_submitted_again_at_a_commit_that_lacks_its_request(self):
        """resubmit looked only here. `resolve` then wrote no job for the request, and a resolution job failed at its first step."""
        files = lambda: {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        there, pin = "d" * 40, {"source": {"revision": "d" * 40}}
        row, resolution = (json.loads(self.pipeline.layout.find_job(self.root, self.old[name]).read_text()) for name in ("row", "resolution"))
        self.old["row"] = row["id"] = "20261226-000000-pinned"
        self.write("row", {**row, **pin, "batch": {"id": "pinned", "row": "one", "work": self.pipeline.batch.work_identity({**row, **pin})}})
        self.write("resolution", {**resolution, **pin})
        for name, asks, revision in (("job", ("named", "job"), there), ("row", ("row",), None), ("resolution", ("needed", "resolved"), None)):
            self.commits |= {(there, self.path(request).relative_to(self.root).as_posix()): json.dumps(self.wanted[request]) for request in asks}
            for request in asks:
                file = self.path(request).relative_to(self.root).as_posix()
                right = self.commits.pop((there, file))
                before = files()
                with self.subTest(request=request), self.assertRaisesRegex(SystemExit, f"nothing was submitted:\n  commit {there} lacks the request {file}, [^\n]*$"):
                    self.again(self.old[name], revision=revision)
                self.assertEqual(files(), before)
                self.commits[there, file] = right
            self.assertEqual(self.again(self.old[name], revision=revision)[0]["source"], pin["source"])
        self.assertFalse(self.path("resolved").exists())      # what a job resolves there isn't brought along

    def pin(self, text):
        """The row's and the resolution's old job name their commit by this text."""
        for name in ("row", "resolution"):
            job = {**json.loads(self.pipeline.layout.find_job(self.root, self.old[name]).read_text()), "source": {"revision": text}}
            if name == "row":
                self.old["row"] = job["id"] = f"20261226-000000-{text}"
                job["batch"] = {"id": "pinned", "row": "one", "work": self.pipeline.batch.work_identity(job)}
            self.write(name, job)

    # guards: esc-f7e765c55f094bc5a84078c2b8f9d4e5
    def test_a_job_that_is_submitted_again_keeps_the_commit_that_a_name_means(self):
        """resubmit stored a name as it was typed too, and a row refused every other name of its own commit."""
        there, names = "d" * 40, {"main": "d" * 40, "dddddddd": "d" * 40, "another": "e" * 40}
        self.enterContext(mock.patch.object(self.pipeline, "resolve", lambda name: names.get(name, name)))
        self.commits |= {(commit, self.path(name).relative_to(self.root).as_posix()): json.dumps(self.wanted[name]) for name in self.wanted for commit in (there, "dddddddd")}
        again = lambda name, revision=None: self.again(self.old[name], revision=revision)[0]["source"]["revision"]
        self.assertEqual(again("job", "main"), there)
        for text in (there, "dddddddd"):
            self.pin(text)
            self.assertEqual([again("row", revision) for revision in (None, "main", "dddddddd", there)], [text] * 4)      # the text is part of the row's work
            with self.assertRaisesRegex(SystemExit, "use submit --manifest for different work"):
                again("row", "another")
            self.assertEqual(again("resolution"), there)
        # Older jobs can have a name that moves. Nobody can tell now which commit they meant by it.
        self.pin("main")
        files = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        for name, way in (("row", "submit --manifest"), ("resolution", "with --revision, or use --refresh-source")):
            with self.assertRaisesRegex(SystemExit, f"names its commit as 'main', which is {there} now and can have been another one then.* {way}"):
                again(name)
        self.assertEqual({path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}, files)
        self.assertEqual(again("resolution", "main"), there)

    # guards: esc-e964277f4c0444f39f69b82b204e38e0
    def test_a_job_that_is_submitted_again_states_the_level_of_its_request_at_the_commit_that_it_names(self):
        """resubmit looked for a request here and at the old job's commits. The new one can be the only one that has it."""
        self.commits = {("d" * 40, self.path(name).relative_to(self.root).as_posix()): json.dumps(self.wanted[name]) for name in ("named", "job")}
        self.assertEqual(self.again(self.old["job"], revision="d" * 40)[0].get("format"), 7)
        self.assertNotIn("format", self.again(self.old["job"])[0])      # without a commit nobody has it
        there = "d" * 40, self.path("job").relative_to(self.root).as_posix()
        for failing in range(3):      # whichever read of the request fails, the level isn't too low
            reads = itertools.count()
            with (mock.patch.object(self.pipeline, "show", lambda *at: None if at == there and next(reads) == failing else self.commits.get(at)),
                  contextlib.suppress(SystemExit)):
                self.assertEqual(self.again(self.old["job"], revision="d" * 40)[0].get("format"), 7)

    # guards: esc-67376e6586f142fab4e30129988b195f
    def test_a_job_that_is_submitted_again_brings_its_lost_requests_along_and_states_their_level(self):
        """`resolve` doesn't ask the commit of a superseded job, so a request whose file was gone here was lost for good."""
        for name, lost, level in (("job", ("named", "job"), 7), ("row", ("row",), 7), ("resolution", ("needed", "resolved"), 4)):      # it doesn't run on what it resolves
            with self.subTest(name=name):
                new, said = self.again(self.old[name])
                self.assertEqual((new["supersedes"], new["format"]), (self.old[name], level))
                for request in lost:
                    self.assertEqual(json.loads(self.path(request).read_text()), self.wanted[request])
                    self.assertIn(f"{self.path(request).relative_to(self.root)} was missing", said)

    # guards: esc-67376e6586f142fab4e30129988b195f
    def test_a_request_that_nobody_has_any_more_leaves_the_level_that_the_job_stated(self):
        """`submit` accepts a request by its key alone too. Nothing tells its level then."""
        stated = self.again(self.old["job"])[0]["id"]
        self.path("job").unlink()
        self.commits.clear()
        levels = {told: self.again(job, *drop) for told, job, *drop in (("no level", self.old["job"]), ("level 7", stated), ("level 7, dropped", stated, "format"))}
        self.assertEqual({told: job["format"] for told, (job, _) in levels.items()}, {"no level": 4, "level 7": 7, "level 7, dropped": 4})
        self.assertNotIn("was missing", " ".join(said for _, said in levels.values()))
        self.assertFalse(self.path("job").exists())

    # guards: esc-b53e581f89734bd5be5160aa37231cc0
    def test_a_job_that_is_submitted_again_never_takes_the_file_of_another_one(self):
        """The new name is the second and the title. Of two jobs with one title in one second, the first was lost without a word."""
        files = lambda: {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        self.enterContext(mock.patch.object(self.pipeline, "new_id", self.named))
        for second, (first, then) in enumerate(itertools.product(self.old, repeat=2)):
            at = datetime.datetime(2026, 12, 27, 0, 0, second, tzinfo=datetime.timezone.utc)
            with self.subTest(first=first, then=then), mock.patch.object(self.pipeline, "now", return_value=at):
                new = self.again(self.old[first])[0]["id"]
                for request in (self.root / readiness.FOLDER).iterdir():
                    request.unlink()                       # a job that is refused brings no lost request along either
                before = files()
                for job in (self.old[then], new):          # the new job is asked for again in the same second too
                    with self.assertRaisesRegex(SystemExit, f"{new} already exists"):
                        self.again(job)
                    self.assertEqual(files(), before)

    # guards: esc-b53e581f89734bd5be5160aa37231cc0
    def test_a_job_that_another_command_writes_while_this_one_waits_for_its_turn_stays_too(self):
        theirs = self.root / "verification/jobs/20261227-000000-made-up.json"
        self.enterContext(mock.patch.object(self.pipeline, "new_id", return_value=theirs.stem))
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        for name, job in self.old.items():
            with self.subTest(job=name), mock.patch.object(self.pipeline.batch.immutable, "publication_lock", lambda _: written_meanwhile(theirs)):
                with self.assertRaisesRegex(SystemExit, f"{theirs.stem} already exists"):
                    self.again(job)
                self.assertEqual(theirs.read_text(), THEIRS)
                theirs.unlink()
                self.assertEqual({path: path.read_bytes() for path in before if path.is_file()}, before)


class AnAdmission(unittest.TestCase):
    """The real `resolve` in this process, on a repository that holds jobs and what they ask for. Nothing runs."""

    @classmethod
    def setUpClass(cls):
        with contextlib.suppress(ImportError):
            import jsonschema  # noqa: F401  (the first `resolve` loads it, which takes longer than the rest of a test)

    def setUp(self):
        import pipeline
        self.pipeline, self.keys = pipeline, {}
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(pipeline, "ROOT", self.root))
        self.enterContext(mock.patch.object(pipeline, "offline", return_value={"enforced": True}))      # no box is started to try it out
        self.enterContext(mock.patch.dict(os.environ, {"VERIFY_READINESS_DIR": str(self.root / "store")}))
        self.git("init", "-q", "-b", "main", "--template=")
        (self.root / "verification").mkdir()
        (self.root / "verification/pipeline.toml").write_text('[runner]\nfetch_allow = []\nfetch_unlisted = "refuse"\n')

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "maintenance.auto=false", *args],
                              cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self):
        self.git("add", "-A", "verification")
        self.git("commit", "-q", "-m", "a made-up state of the line")
        return (self.root / ".git/refs/heads/main").read_text().strip()

    def write(self, path, document):
        path = self.root / "verification" / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document))
        return path

    def job(self, name, **fields):
        self.write(f"jobs/20261226-000000-{name}.json", {
            "schema": "itl-job/v2", "id": f"20261226-000000-{name}", "title": f"The job {name}", "description": "A made-up job of a test that runs nothing.",
            "purpose": "build", "environment": {"network": "none"}, "steps": [{"run": "true"}], "resources": {"cpus": 1, "memory": "256M", "duration": "1m"},
            "submitted": {"at": "2026-12-26T00:00:00+00:00", "by": "a test"}, **fields})

    def ask(self, name, *repositories, **step):
        """A job that needs the operation NAME, and that beside it, as `submit` writes them. The operation's file."""
        operation = {"schema": readiness.OPERATION, "title": f"Build {name}", "describes": {"task": name}, "level": "builds", "base": {"path": "/nowhere"},
                     "repositories": list(repositories), "task": {"steps": [{"name": "build", "run": "true", **step}]}, "outputs": [{"path": "built.txt"}]}
        key = self.keys[name] = readiness.key(operation)
        self.job(name, needs=[{"readiness": key}])
        return self.write(f"readiness/{key}.json", operation)

    def jobs(self):
        return {path.relative_to(self.root).as_posix() for path in (self.root / "verification/jobs").rglob("*.json")}

    def resolve(self, *argv):
        """What `resolve` did for each operation by its name: the job that it wrote and its file, or why it wrote none. Each request
        gets one answer, and no job appears that the answer doesn't name."""
        before = self.jobs()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.pipeline.main(["resolve", "--json", *(self.keys.get(a, a) for a in argv)]), 0)
        said, names = json.loads(out.getvalue()), {key: name for name, key in self.keys.items()}
        rows = said["written"] + said["skipped"]
        self.assertEqual(self.jobs() - before, {row["path"] for row in said["written"]})
        self.assertEqual(len({row["key"] for row in rows}), len(rows), rows)
        return {names[row["key"]]: {**json.loads((self.root / row["path"]).read_text()), "file": row["path"]} if "path" in row else row["why"] for row in rows}

    @cost("tool")
    def test_a_request_is_what_the_asking_job_was_committed_with_whatever_this_working_copy_holds(self):
        """C6: the watcher looked for the operation in its own checkout and skipped a request committed elsewhere, at every look."""
        same, missing, damaged, replaced, nowhere = (self.ask(name) for name in ("same", "missing", "damaged", "replaced", "nowhere"))
        wanted = [json.loads(path.read_text()) for path in (missing, damaged)]
        nowhere.unlink()
        asked = self.commit()
        # The line goes on: one operation is gone here, one file is damaged, and another operation is in the file of a third.
        missing.unlink()
        damaged.write_text("[1]")
        replaced.write_bytes(same.read_bytes())
        self.commit()
        said = self.resolve()
        runs_on = {name: job if isinstance(job := said[name], str) else job.get("source", {}).get("revision", "the commit that admits it") for name in ("same", "missing", "damaged")}
        self.assertEqual(runs_on, dict.fromkeys(runs_on, asked))
        self.assertIn(f"is not the operation of that key (its own is {self.keys['same'][:12]})", said["replaced"])
        self.assertIn("cannot be read here, nor at the commit of a job that asks", said["nowhere"])
        # What was asked for is written here beside its job. A file that says something else stays as it is.
        self.assertEqual([json.loads(path.read_text()) for path in (missing, damaged)], wanted)
        self.assertEqual((replaced.read_bytes(), nowhere.exists()), (same.read_bytes(), False))

    # guards: esc-67376e6586f142fab4e30129988b195f
    @cost("tool")
    def test_a_request_that_the_line_lost_is_read_at_the_commit_of_the_job_that_is_submitted_again(self):
        lost = self.ask("lost")
        wanted = lost.read_text()
        self.commit()
        lost.unlink()
        self.commit()
        with contextlib.redirect_stdout(io.StringIO()):
            self.pipeline.main(["resubmit", "20261226-000000-lost"])
        self.assertEqual(json.loads(lost.read_text()), json.loads(wanted))

    # guards: esc-48f70e8fc80c4db7913d934bf350a7c4
    @cost("tool")
    def test_a_job_can_name_only_a_commit_that_holds_its_request(self):
        """The one before lacks it, although this checkout and the latest commit have it by now."""
        self.job("earlier")
        before = self.commit()
        operation = self.ask("wanted")
        asked = self.commit()
        submit = ["submit", "--title", "At a commit", "--description", "A made-up job of a test that runs nothing.", "--purpose", "build", "--run", "true",
                  "--needs-readiness", str(operation), "--dry-run", "--revision"]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.pipeline.main([*submit, asked[:12]]), 0)
        for named, why in ((before[:12], f"commit {before} lacks the request {operation.relative_to(self.root)}"), ("0" * 40, "is not a commit of this repository")):
            with self.assertRaisesRegex(SystemExit, why):
                self.pipeline.main([*submit, named])

    def after_the_line_moved(self, submit):
        """SUBMIT writes a job for `main`, and that job's own commit moves main on. The request is only at the commit that main was before."""
        only_there = self.ask("old", expectExit=1)
        looked_at = self.commit()
        only_there.unlink()
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(os, "fsync"):      # nothing here is about a power cut
            submit(self.root / "verification/jobs/20261226-000000-old.json")
        self.assertNotEqual(self.commit(), looked_at)
        runs = [(source, job.get("format")) for job, _, source in self.pipeline.queued_jobs(["HEAD"]) if job["id"] != "20261226-000000-old"]
        self.assertEqual(runs, [(looked_at, 7)])

    # guards: esc-f7e765c55f094bc5a84078c2b8f9d4e5 esc-e964277f4c0444f39f69b82b204e38e0
    @cost("tool")
    def test_the_line_moves_on_and_a_job_still_has_the_commit_that_was_looked_at(self):
        """The runner looked `main` up again and took the job's own commit."""
        def submit(old):
            file = self.root / "new.json"
            file.write_text(json.dumps({word: said for word, said in json.loads(old.read_text()).items() if word != "id"}))
            self.pipeline.cmd_submit(Given(from_file=file, revision="main"))
        self.after_the_line_moved(submit)

    # guards: esc-f7e765c55f094bc5a84078c2b8f9d4e5
    @cost("tool")
    def test_the_line_moves_on_and_a_job_that_is_submitted_again_still_has_its_commit(self):
        self.after_the_line_moved(lambda old: self.pipeline.cmd_resubmit(Given(id=old.stem, revision="main")))

    # guards: esc-6a59ca9f506542caaf494f764585fc6c
    @cost("tool")
    def test_the_user_is_asked_only_for_sources_that_the_committed_requests_name(self):
        """The view took whatever lay in a request's file here, and asked for the source of another operation."""
        source = "https://{}.example.invalid/".format
        requests = {name: self.ask(name, source(name)) for name in ("same", "missing", "damaged", "replaced", "nowhere", "here")}
        requests["nowhere"].unlink()
        here = requests["here"].rename(self.root / "here")
        self.commit()
        here.rename(requests["here"])
        requests["missing"].unlink()
        requests["damaged"].write_text("{")
        other = self.ask("other", source("other")).read_bytes()
        for name in ("replaced", "nowhere"):
            requests[name].write_bytes(other)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.pipeline.main(["view"]), 0)
        view, asks = json.loads(out.getvalue()), ("same", "missing", "damaged", "replaced", "here")
        self.assertEqual({row["url"]: row["wantedBy"] for row in view["sources"]["asked"]}, {source(name): [f"20261226-000000-{name}"] for name in asks})
        why = {row["title"]: [name for name in (*requests, "other") if source(name) in row["why"]] for row in view["jobs"] if row["state"] == "waiting"}
        self.assertEqual(why, {**{f"The job {name}": [name] for name in asks}, "The job nowhere": []})
        # A file that is JSON and no operation is passed over too.
        requests["damaged"].write_text("[1]")
        self.assertEqual(self.pipeline.request_operation(self.keys["damaged"], ["HEAD"])["title"], "Build damaged")

    @cost("tool")
    def test_the_runner_takes_a_job_on_the_commit_that_it_names_and_any_other_on_its_own(self):
        """C6: a resolution names the asking commit, and by the time it is admitted the line has gone on."""
        self.job("earlier")
        asked = self.commit()
        self.job("resolution", source={"revision": asked})
        self.job("later")
        admitted = self.commit()
        source = {job["title"]: revision for job, _, revision in self.pipeline.queued_jobs(["HEAD"])}
        self.assertEqual(source, {"The job earlier": asked, "The job resolution": asked, "The job later": admitted})

    @cost("tool")
    def test_a_second_look_before_the_commit_writes_no_second_job_and_a_new_request_gets_one(self):
        """R2: a job counted only once it was committed."""
        self.ask("one")
        self.ask("another")
        self.commit()
        first, second = self.resolve("one"), self.resolve()
        self.assertEqual(list(first), ["one"])
        self.assertIn(f"a resolution job for it is written and not committed yet ({first['one']['file']})", second["one"])
        self.assertEqual((second["another"]["purpose"], second["another"]["labels"]["readiness"]), ("resolve", [self.keys["another"]]))

    @cost("tool")
    def test_asking_again_writes_no_job_beside_one_that_is_on_its_way(self):
        """R2: `--again` wrote one all the same."""
        self.ask("one")
        self.job("resolves-one", purpose="resolve", labels={"readiness": [self.keys["one"]]})
        self.commit()
        self.assertEqual(self.resolve("one", "--again"), {"one": "resolution job 20261226-000000-resolves-one for it has not finished: its receipt answers the request"})


@cost("tool")
@unittest.skipUnless(sandbox.probe()["enforced"], "this host cannot take a step's network away (bubblewrap)")
class DelayedSetup(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="delayed-setup-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.repository, self.base = self.dir / "repository", self.dir / "base"
        self.publish("g/stage-one/1.0/stage-one-1.0.pom", b"<project><packaging>pom</packaging></project>\n")
        self.publish("g/nested-tool/2.0/nested-tool-2.0.pom", b"<project><artifactId>nested-tool</artifactId></project>\n")
        self.publish("g/nested-tool/2.0/nested-tool-2.0.jar", b"the nested tool's classes\n")
        self.tool = b"the tool distribution, version 3\n"
        self.publish("dist/tool-3.tar.gz", self.tool, checksum=False)
        (self.base / "m2/g/prepared/1.0").mkdir(parents=True)
        (self.base / "m2/g/prepared/1.0/prepared-1.0.pom").write_text("<project>prepared by the first setup</project>\n")
        Quiet.seen = []
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.repository)))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"
        self.store = readiness.Store(self.dir / "store")
        # The loopback repository counts as outside here, and two files as many: every fetch takes its turn in a
        # queue of the test's own, and a resolution that passes the rule's number says so without being stopped.
        self.repo = Repo(poll_seconds=1, fetch_allow=[self.url], readiness_dir=str(self.store.root),
                         fetch_gap=0, fetch_warn_files=2, fetch_local=[])
        self.addCleanup(self.repo.close)
        (self.dir / "not-an-input").mkdir()
        (self.dir / "not-an-input/settings.xml").write_text("what the machine holds beside the prepared inputs\n")
        self.env = {"REPOSITORY_PORT": str(self.server.server_address[1]), "GRADLE_USER_HOME": "/somewhere/else",
                    "ITL_FETCH_QUEUE": str(self.dir / "fetch-queue.lock"),
                    **({"FIXTURE_NOT_AN_INPUT": str(self.dir / "not-an-input/settings.xml")} if Path.home() in self.dir.parents else {})}
        (self.repo.dir / "build.sh").write_text(BUILD)
        self.runner = None
        self.addCleanup(self.stop)

    def publish(self, rel, data, checksum=True):
        path = self.repository / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if checksum:
            Path(str(path) + ".sha1").write_text(hashlib.sha1(data).hexdigest() + "\n")

    def operation(self, name="op.json", **over):
        operation = {
            "schema": "itl-readiness-operation/v1", "title": "Build the made-up module with its nested tool", "consumer": "T01",
            "describes": {"project": "made-up", "revision": "0123abcd", "module": "app", "task": "build", "toolchain": {"tool": "3"}},
            "level": "builds", "base": {"path": str(self.base)}, "view": {"env": "FIXTURE_CACHE"}, "layout": {"maven": "m2"},
            "repositories": [self.url],
            "pinned": [{"path": "downloads/tool-3.tar.gz", "url": self.url + "dist/tool-3.tar.gz", "sha256": hashlib.sha256(self.tool).hexdigest()}],
            "task": {"steps": [{"name": "build", "run": "bash build.sh"}]}, "outputs": [{"path": "built.txt"}],
            "resources": {"cpus": 1, "memory": "256M", "duration": "1m"}, **over}
        (self.repo.dir / name).write_text(json.dumps(operation))
        return readiness.key(operation)

    def consumer(self, title, case, operation="op.json"):
        return self.repo.submit2(title, "build", "--case", case, "--needs-readiness", operation, "--network", "none",
                                 "--output", "read.txt", "--run", CONSUME, env=self.env)

    def start(self):
        self.runner = subprocess.Popen([sys.executable, "jobs/pipeline.py", "run", "--watch"], cwd=self.repo.dir, text=True,
                                       env=dict(os.environ, VERIFY_REPO=str(self.repo.dir), **self.env),
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)

    def stop(self):
        if self.runner and self.runner.poll() is None:
            os.killpg(self.runner.pid, signal.SIGTERM)
            try:
                self.runner.wait(timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(self.runner.pid, signal.SIGKILL)
        if self.runner:
            self.log = self.runner.stdout.read()
            self.runner.stdout.close()
            self.runner = None

    def view(self):
        return json.loads(self.repo.pipeline("view", env=self.env).stdout)

    def states(self):
        return {job["id"]: job for job in self.view()["jobs"]}

    def until(self, condition, what, seconds=60):
        end = time.monotonic() + seconds
        while not condition():
            if time.monotonic() > end:
                self.stop()
                self.fail(f"{what}\n{getattr(self, 'log', '')}\n{json.dumps(self.view().get('readiness'), indent=1)}")
            time.sleep(0.2)

    def staged(self, job_id):
        return self.repo.result(job_id, collected=False)

    @cost("tool")
    def test_one_request_the_consumer_alone_waits_unrelated_work_finishes_and_the_receipt_wakes_it(self):
        key = self.operation()
        first = self.consumer("Build and read the module, for the first case", "T01")
        self.operation("same.json", title="The same operation, asked for by another case", consumer="T02")
        second = self.consumer("Build and read the module, for the second case", "T02", "same.json")
        unrelated = self.repo.submit2("Has nothing to do with it", "build", "--run", "echo done")
        self.assertEqual(sorted(p.name for p in (self.repo.dir / "verification/readiness").glob("*.json")), [f"{key}.json"])   # one request
        self.repo.commit("two cases that need the same thing prepared, and an unrelated job")
        self.start()
        # The unrelated job finishes; the two consumers wait, and the view says for what and that nobody answers yet.
        self.until(lambda: self.states()[unrelated]["state"] == "finished", "the unrelated job did not finish during the wait")
        states = self.states()
        self.assertEqual((states[first]["state"], states[second]["state"]), ("waiting", "waiting"))
        self.assertIn("no job in the queue resolves it", states[first]["why"])
        request, = self.view()["readiness"]
        self.assertEqual((request["key"], request["unanswered"], sorted(request["wantedBy"])), (key, True, sorted([first, second])))
        self.assertEqual(Quiet.seen, [])                                           # and nothing was fetched by anyone
        # The watcher's part: one resolution job for the one request, admitted by committing it.
        said = json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)
        resolver = said["written"][0]["job"]
        self.assertEqual((len(said["written"]), said["written"][0]["key"]), (1, key))
        # Until that commit the job is a file in the working copy, and a second look writes no second one beside it.
        before_commit = json.loads(self.repo.pipeline("resolve", "--json", "--dry-run", env=self.env).stdout)
        self.assertEqual((before_commit["written"], [row["key"] for row in before_commit["skipped"]]), ([], [key]))
        (self.repo.dir / "build.sh").unlink()  # the admitting line does not have the requesting case's script
        self.repo.commit("admit the resolution")
        self.repo.pipeline("nudge")
        self.assertEqual(json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)["written"], [])   # it is on its way: no second one
        self.until(lambda: all(self.states()[j]["state"] == "finished" for j in (resolver, first, second)), "the consumers were not woken")
        self.stop()
        # The resolution: one job, three rounds, four files, ready; its phase is `resolve`, and its conclusion is the receipt's.
        resolved = self.staged(resolver)
        self.assertEqual(resolved["sourceCommit"], states[first]["source"],
                         "resolve on the requesting tree, which holds the task's scripts")
        concluded = resolved["conclusion"]
        self.assertEqual((resolved["status"], concluded["verdict"], concluded["readiness"][0]["rounds"], concluded["readiness"][0]["fetch"]["files"]),
                         ("passed", "ready", 3, 4))
        self.assertEqual((resolved["steps"][0]["network"]["mode"], list(resolved["timing"]["byPhase"])), ("fetch", ["resolve"]))
        # It asked for more files than the runner's settings expect of a resolution: said for whoever triages, and it passed.
        self.assertEqual((concluded["readiness"][0]["fetch"]["outside"]["files"], len(concluded["warnings"])), (4, 1))
        self.assertIn("asked repositories outside the machine for 4 file(s)", " ".join(resolved["attention"]))
        self.assertTrue((self.dir / "fetch-queue.lock").exists())
        self.assertEqual(json.loads((self.repo.dir / "verification/.state/results" / resolver / "outputs/verification/readiness/receipts" / f"{key}.json").read_text())["state"], "ready")
        # Each consumer ran after it, offline and on the prepared inputs, and read what the task builds.
        for consumer in (first, second):
            result = self.staged(consumer)
            self.assertEqual((result["status"], result["steps"][0]["network"]["enforced"], result["readiness"][0]["key"]), ("passed", True, key),
                             result["steps"][0].get("tail"))
            self.assertEqual(result["readiness"][0]["bundleDigest"], concluded["readiness"][0]["bundleDigest"])
            self.assertGreaterEqual(result["startedAt"], resolved["finishedAt"])
            read = (self.repo.dir / "verification/.state/results" / consumer / "outputs/read.txt").read_bytes()
            self.assertIn(b"the nested tool's classes", read)
        # One resolution served both: the repository was asked once for each file (and its checksum).
        self.assertEqual(len([p for p in Quiet.seen if not p.endswith(".sha1")]), 4)
        self.assertEqual(len(self.staged(first)["attempt"]["previous"]), 0)        # the consumer ran once: no failed try per missing input
        self.assertIn(f"{first}: waiting: readiness {key[:12]} has no receipt here yet", self.log)
        self.assertIn(f"resolution job {resolver} for readiness {key[:12]} has not finished", self.log)

    @cost("tool")
    def test_a_long_list_of_entries_goes_out_with_the_resolution_s_outputs_and_the_receipt_names_it(self):
        """XTable #906's task kept a bundle of 582,962 entries, and its receipt listed each: 196 MB, in no commit
        (VF-103). A task whose inventory lists a long archive leaves a receipt that names the list by its digest;
        the list is in the runner's store and among the job's outputs (which the private archive keeps), and a
        collect applies it beside the receipts, where a reader finds it. A resolution with no long archive writes
        no such folder, and nothing calls one missing."""
        import archives
        listed = {f"shaded/p{n % 31}/C{n}.class": hashlib.sha256(str(n).encode()).hexdigest() for n in range(archives.INLINE_ENTRIES + 25)}
        (self.repo.dir / "inventory.json").write_text(json.dumps({"jars": [
            {"name": "bundle.jar", "sha256": "5" * 64, "members": listed},
            {"name": "module.jar", "sha256": "6" * 64, "members": {"g/Tool.class": "7" * 64}}]}))
        (self.repo.dir / "build.sh").write_text(BUILD + 'cp inventory.json "$ITL_READINESS_OUT/inventory.json"\n')
        key = self.operation(outputs=[{"path": "built.txt"}, {"path": "inventory.json", "archives": True}])
        plain = self.operation("plain.json", describes={"project": "made-up", "revision": "0123abcd", "module": "app", "task": "build with no inventory"})
        first = self.consumer("Build the module and keep its bundle", "T01")
        second = self.consumer("Build the module and keep nothing", "T02", "plain.json")
        self.repo.commit("two tasks, one of which keeps a bundle")
        said = json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)
        resolvers = {row["key"]: row["job"] for row in said["written"]}
        self.repo.commit("admit the resolutions")
        self.start()
        self.until(lambda: all(self.states()[j]["state"] == "finished" for j in (*resolvers.values(), first, second)), "the tasks did not finish")
        self.stop()
        digest = archives.entries_of(listed)["sha256"]
        resolved = self.staged(resolvers[key])
        self.assertEqual(resolved["status"], "passed", resolved.get("attention"))
        outputs = self.repo.dir / "verification/.state/results" / resolvers[key] / "outputs/verification/readiness"
        receipt = json.loads((outputs / "receipts" / f"{key}.json").read_text())
        bundle, module = receipt["offline"]["outputs"][1]["archives"]
        self.assertEqual((bundle["entries"], bundle["membersRecord"]["sha256"], "members" in bundle),
                         ({"count": len(listed), "sha256": digest}, digest, False))
        self.assertEqual(module["members"], {"g/Tool.class": "7" * 64})
        self.assertLess((outputs / "receipts" / f"{key}.json").stat().st_size, 64 << 10)
        # The list: in the runner's store, and among the job's outputs, where it is the list its name says.
        self.assertEqual(archives.read_list([self.store.entries], digest), listed)
        self.assertEqual(archives.read_list([outputs / "entries"], digest), listed)
        self.assertIn(f"verification/readiness/entries/{digest}.json.gz", [o["path"] for o in resolved["outputs"]])
        self.assertEqual([(d["path"], d["state"]) for d in resolved["declared"]],
                         [(f"verification/readiness/receipts/{key}.json", "added"), ("verification/readiness/entries", "added")])
        # The resolution that kept no long archive wrote no such folder, and nothing says one is missing.
        other = self.staged(resolvers[plain])
        self.assertEqual(([d["path"] for d in other["declared"]], [a for a in other["attention"] if "was not produced" in a]),
                         ([f"verification/readiness/receipts/{plain}.json"], []))
        # Collected, the list is applied beside the receipts, and the receipt's reader finds it there.
        self.repo.pipeline("collect", env=self.env)
        self.assertTrue((self.repo.dir / "verification/readiness/entries" / f"{digest}.json.gz").is_file())
        shutil.rmtree(self.store.entries)                                    # another machine's store: the checkout's copy answers
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = readiness.main(["entries", str(self.repo.dir / "verification/readiness/receipts" / f"{key}.json"),
                                   "--root", str(self.repo.dir), "--store", str(self.store.root), "--json"])
        read = json.loads(out.getvalue())
        self.assertEqual((code, read["missing"], read["read"]["entries"]), (0, [], len(listed) + 1))

    def test_a_withheld_readiness_blocks_its_consumer_by_name_until_it_is_resolved_again(self):
        shutil.rmtree(self.repository / "g/stage-one")           # the BOM is withheld from every authorised source
        key = self.operation()
        consumer = self.consumer("Build and read the module", "T01")
        self.repo.commit("the case")
        resolver = json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)["written"][0]["job"]
        # One resolution job for a request: a second look before the commit writes no second one, and neither does
        # `--again` while the first is on its way.
        second = json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)
        self.assertEqual((second["written"], [row["key"] for row in second["skipped"]]), ([], [key]))
        self.assertIn("a resolution job for it is written and not committed yet", second["skipped"][0]["why"])
        self.repo.commit("admit the resolution")
        early = json.loads(self.repo.pipeline("resolve", key[:12], "--again", "--json", env=self.env).stdout)
        self.assertEqual((early["written"], early["skipped"][0]["why"]),
                         ([], f"resolution job {resolver} for it has not finished: its receipt answers the request"))
        out = self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout
        self.assertIn(f"{resolver}: failed", out)
        self.assertIn(f"{consumer}: blocked: readiness {key[:12]} was withheld at the fetch stage (absent)", out)
        withheld = self.staged(resolver)["conclusion"]
        self.assertEqual((withheld["verdict"], withheld["readiness"][0]["stage"], withheld["readiness"][0]["outcome"]), ("withheld", "fetch", "absent"))
        self.assertFalse((self.repo.dir / "verification/.state/results" / consumer).exists())      # the consumer did not run, and failed nothing
        self.assertFalse(self.store.bundle(key).exists())
        self.assertEqual(json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)["written"], [])   # answered: withheld, with a name
        # The cause is put right, and the same request is resolved again; the consumer then runs.
        self.publish("g/stage-one/1.0/stage-one-1.0.pom", b"<project><packaging>pom</packaging></project>\n")
        again = json.loads(self.repo.pipeline("resolve", key[:12], "--again", "--json", env=self.env).stdout)["written"][0]["job"]
        self.repo.commit("resolve it again")
        out = self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout
        self.assertIn(f"{again}: passed", out)
        self.assertIn(f"{consumer}: passed", out)
        self.assertEqual([a["outcome"] for a in self.store.receipt(key)["attempts"]], ["absent"])   # the first attempt is on record

    def test_what_a_task_reads_is_read_against_its_digest_again_before_a_job_is_handed_the_bundle(self):
        declared = self.dir / "declared"
        declared.mkdir()
        text = "an input the operation names by its digest\n"
        (declared / "settings.xml").write_text(text)
        named = readiness.read_digest(declared)[0]
        read = {"path": str(declared), "verified": True, "sha256": named, "files": 1, "bytes": len(text)}
        key = self.operation(reads=[{"path": str(declared), "sha256": named}])
        with mock.patch.dict(os.environ, self.env):   # resolved before the cases arrived
            receipt = readiness.resolve(json.loads((self.repo.dir / "op.json").read_text()), self.store, self.repo.dir, self.dir / "work", [self.url])
        self.assertEqual((receipt["state"], receipt["reads"]), ("ready", [read]), receipt.get("why"))
        first = self.consumer("Build and read the module", "T01")
        self.repo.commit("a case, for a readiness that is already certified")
        self.repo.pipeline("run", "--rev", "HEAD", env=self.env)
        result = self.staged(first)
        self.assertEqual((result["status"], result["readiness"][0]["key"], result["readiness"][0]["reads"]), ("passed", key, [read]), result["attention"])
        # The folder changes after the resolution: the next job is not handed the bundle, and is told what changed.
        (declared / "settings.xml").write_text("changed since the resolution read it\n")
        second = self.consumer("Build and read the module, later", "T02")
        self.repo.commit("a later case, for the same readiness")
        self.repo.pipeline("run", "--rev", "HEAD", env=self.env)
        result = self.staged(second)
        self.assertEqual(result["status"], "error", result["attention"])
        self.assertIn(f"readiness {key[:12]} could not be handed over: {declared} is not what the operation says its task reads", " ".join(result["attention"]))
        self.assertIn(f"the operation names {named}", " ".join(result["attention"]))

    def as_a_person(self, machine, *argv):
        """A `sources` answer as a person gives it at their own terminal: the command itself, in process, with the one
        check an agent's shell fails answered as a terminal answers it. What it prints, or the words it exits with."""
        import pipeline
        said = io.StringIO()
        with mock.patch.object(pipeline, "ROOT", self.repo.dir), mock.patch.object(pipeline, "person_at_terminal", return_value=True), \
                mock.patch.object(pipeline.source_grants, "record"), mock.patch("builtins.input", return_value="y"), \
                mock.patch.dict(os.environ, {"VERIFY_MACHINE_CONFIG": str(machine)}), \
                contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            try:
                code = pipeline.main(["sources", *argv])
            except SystemExit as e:
                return 1, str(e.code)
        return code, said.getvalue()

    def test_a_request_for_a_source_the_machine_has_not_allowed_waits_for_a_person_and_is_admitted_once_they_allow_it(self):
        import pipeline                      # for the grant as the person's command records it; nothing of this checkout's queue
        config = self.repo.dir / "verification/pipeline.toml"
        config.write_text(config.read_text().replace(f'fetch_allow = ["{self.url}"]', "fetch_allow = []"))
        machine = self.dir / "machine/pipeline.local.toml"       # the machine's settings: none yet, and its grants go beside them
        env = {**self.env, "VERIFY_MACHINE_CONFIG": str(machine)}
        key = self.operation()
        consumer = self.repo.submit2("Build and read the module", "build", "--case", "T01", "--needs-readiness", "op.json", "--network", "none",
                                     "--output", "read.txt", "--run", CONSUME, env=env)
        self.repo.commit("the case, on a machine that may fetch from nowhere")
        # As for a job committed in another workspace: its operation is in the commit, and not in this working copy.
        request = self.repo.dir / "verification/readiness" / f"{key}.json"
        request.unlink()
        asked = sorted([self.url, self.url + "dist/tool-3.tar.gz"])
        view = json.loads(self.repo.pipeline("view", env=env).stdout)
        waiting = next(job for job in view["jobs"] if job["id"] == consumer)
        self.assertEqual(waiting["state"], "waiting", waiting)
        self.assertIn(f"readiness {key[:12]} asks for a source this machine has not been allowed to fetch from", waiting["why"])
        self.assertEqual((view["sources"]["allowed"], [(a["url"], a["wantedBy"], a["readiness"][0]["key"]) for a in view["sources"]["asked"]]),
                         ([], [(url, [consumer], key) for url in asked]))
        self.assertEqual(view["sources"]["asked"][asked.index(self.url)]["for"], "a repository")
        # No resolution is admitted for it, and the one that keeps the queue is told what to ask the user.
        said = json.loads(self.repo.pipeline("resolve", "--json", env=env).stdout)
        self.assertEqual((said["written"], [(row["key"], sorted(row["sources"])) for row in said["skipped"]]), ([], [(key, asked)]))
        self.assertIn("allowing one is the user's decision", said["skipped"][0]["why"])
        self.assertIn(f"a source is asked for that this machine may not fetch from, and the user decides (`pipeline.py sources`): {self.url}, a repository",
                      self.repo.pipeline("status", env=env).stdout)
        # An agent's shell cannot allow one: it has no terminal. Nothing is recorded.
        refused = self.repo.pipeline("sources", "allow", self.url, env=env, check=False)
        self.assertEqual(refused.returncode, 1, refused.stdout)
        self.assertIn("refused: a person allows a source, from their own terminal", refused.stderr)
        self.assertEqual((pipeline.fetch_grants(machine.with_name(pipeline.GRANTS)), machine.parent.exists()), ([], False))
        # The person allows the repository's folder, which holds the tool distribution too: one answer for both. What
        # cannot be a source is refused to them as well, and nothing is recorded for it.
        for wrong, why in (("https://user@repo.example.org/", "it carries a user or a password"), ("https://repo.example.org/maven2/?x=1", "it carries a query")):
            self.assertEqual((self.as_a_person(machine, "allow", wrong)[0], pipeline.fetch_grants(machine.with_name(pipeline.GRANTS))), (1, []), wrong)
            self.assertIn(why, self.as_a_person(machine, "allow", wrong)[1])
        code, said = self.as_a_person(machine, "allow", self.url.rstrip("/"), "--reason", "the made-up repository")
        self.assertEqual(code, 0, said)
        self.assertIn(f"allowed {self.url}: recorded in {machine.with_name(pipeline.GRANTS)}", said)
        self.assertIsNone(pipeline.grant_source(machine.with_name(pipeline.GRANTS), self.url, "again", pipeline.now()))
        listed = json.loads(self.repo.pipeline("sources", "--json", env=env).stdout)
        self.assertEqual(([(a["url"], a["granted"]["reason"]) for a in listed["allowed"]], listed["asked"]), ([(self.url, "the made-up repository")], []))
        row = json.loads(self.repo.pipeline("resolve", "--json", env=env).stdout)["written"][0]
        resolver = row["job"]
        self.assertEqual(readiness.key(json.loads(request.read_text())), key)     # read at the asking job's commit, and written here
        # and named, so that the commit which admits the job carries it (queue_keeping.admit): the job runs on that tree.
        self.assertEqual(row["operation"], f"verification/readiness/{key}.json")
        self.repo.commit("admit the resolution, now that its source is allowed")
        out = self.repo.pipeline("run", "--rev", "HEAD", env=env).stdout
        self.assertIn(f"{resolver}: passed", out)
        self.assertIn(f"{consumer}: passed", out)
        for wrong, why in (("ftp://repo.example.org/", "scheme"), ("https://user@repo.example.org/", "a user"), ("https:///maven2/", "no host"),
                           ("https://repo.example.org/a/../b/", "`..`"), ("https://repo.example.org/maven2/?x=1", "a query")):
            self.assertIn(why, pipeline.source_problem(wrong) or "", wrong)
        self.assertIsNone(pipeline.source_problem("https://repo.example.org/maven2/"))

    @cost("tool")
    def test_a_repository_that_is_gone_is_asked_for_at_the_stand_in_a_person_approved_and_no_agent_approves_one(self):
        """A4: the operation names the repository its build names, which is gone. The machine may not fetch from
        it, so the request waits and names it; a person approves a stand-in, and the resolution asks that in its
        place: the gone repository is never asked, and the receipt says which stood in."""
        import pipeline
        # The repository that is gone is one this test can see being asked: a second address on loopback, which
        # counts as outside here and which nothing allowed. Whatever reaches it is written down.
        asked_of_gone = []

        class Gone(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                asked_of_gone.append(self.path)
                self.send_error(404)
            do_HEAD = do_GET
        elsewhere = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gone)
        threading.Thread(target=elsewhere.serve_forever, daemon=True).start()
        self.addCleanup(elsewhere.server_close)
        self.addCleanup(elsewhere.shutdown)
        gone = f"http://127.0.0.1:{elsewhere.server_address[1]}/libs-release/"
        machine = self.dir / "machine/pipeline.local.toml"
        env = {**self.env, "VERIFY_MACHINE_CONFIG": str(machine)}
        key = self.operation(repositories=[gone])
        consumer = self.repo.submit2("Build and read the module", "build", "--case", "T01", "--needs-readiness", "op.json", "--network", "none",
                                     "--output", "read.txt", "--run", CONSUME, env=env)
        self.repo.commit("the case, whose build names a repository that is gone")
        view = json.loads(self.repo.pipeline("view", env=env).stdout)
        self.assertEqual([(a["url"], a["for"]) for a in view["sources"]["asked"]], [(gone, "a repository")])
        self.assertEqual(json.loads(self.repo.pipeline("resolve", "--json", env=env).stdout)["written"], [])
        # An agent's shell cannot approve a stand-in, any more than it can allow a source. Nothing is recorded.
        refused = self.repo.pipeline("sources", "replace", gone, self.url, env=env, check=False)
        self.assertEqual(refused.returncode, 1, refused.stdout)
        self.assertIn("refused: a person approves a stand-in for a repository, from their own terminal", refused.stderr)
        grants = machine.with_name(pipeline.GRANTS)
        self.assertEqual((pipeline.fetch_replacements(grants), machine.parent.exists()), ([], False))
        # The person approves one. It is kept with the grants, which it leaves as they were, and one repository has one stand-in.
        pipeline.grant_source(grants, "https://repo.example.org/maven2/", "another source", pipeline.now())
        pipeline.replace_source(grants, gone, "https://first.example.org/", "a first thought", pipeline.now())
        # The person's own command, as they run it: it wants the two repositories, each one that can be a source, and not the same one twice.
        for wrong, why in (((gone,), "name the repository that is gone and the one that stands in for it"), ((gone, gone), "a repository does not stand in for itself"),
                           ((gone, "ftp://mirror.example.org/libs/"), "its scheme is not https, http or file")):
            code, said = self.as_a_person(machine, "replace", *wrong)
            self.assertEqual(code, 1, said)
            self.assertIn(why, said)
        self.assertEqual([r["standIn"] for r in pipeline.fetch_replacements(grants)], ["https://first.example.org/"])
        code, said = self.as_a_person(machine, "replace", gone, self.url, "--reason", "the project's repository moved")
        self.assertEqual(code, 0, said)
        self.assertIn(f"{self.url} stands in for {gone}: recorded in {grants}", said)
        self.assertEqual([g["url"] for g in pipeline.fetch_grants(grants)], ["https://repo.example.org/maven2/"])
        listed = json.loads(self.repo.pipeline("sources", "--json", env=env).stdout)
        self.assertEqual(([(r["dead"], r["standIn"], r["reason"]) for r in listed["replaced"]], listed["asked"]),
                         ([(gone, self.url, "the project's repository moved")], []))
        self.assertIn(f"in place of {gone} it asks {self.url}", self.repo.pipeline("sources", env=env).stdout)
        resolver = json.loads(self.repo.pipeline("resolve", "--json", env=env).stdout)["written"][0]["job"]
        self.repo.commit("admit the resolution, now that the repository has a stand-in")
        out = self.repo.pipeline("run", "--rev", "HEAD", env=env).stdout
        self.assertIn(f"{resolver}: passed", out)
        self.assertIn(f"{consumer}: passed", out)
        receipt = self.store.receipt(key)
        self.assertEqual((receipt["state"], receipt["replaced"]), ("ready", [{"repository": gone, "by": self.url}]))
        fetched = [f["source"] for r in receipt["rounds"] for f in r["fetched"]]
        self.assertTrue(fetched and all(source.startswith(self.url) for source in fetched), fetched)
        self.assertEqual(asked_of_gone, [])       # the gone repository was never asked: not by the view, the admission or the resolution

    def test_a_bundle_changed_after_its_receipt_is_handed_to_nobody_and_a_runner_that_may_not_fetch_resolves_nothing(self):
        key = self.operation()
        with mock.patch.dict(os.environ, self.env):   # resolved before the case arrived, as an initial setup would have
            receipt = readiness.resolve(json.loads((self.repo.dir / "op.json").read_text()), self.store, self.repo.dir, self.dir / "work", [self.url])
        self.assertEqual(receipt["state"], "ready", receipt.get("why"))
        consumer = self.consumer("Build and read the module", "T01")
        self.repo.commit("the case, for a readiness that is already certified")
        tampered = self.store.bundle(key) / "downloads/tool-3.tar.gz"
        tampered.chmod(0o644)
        tampered.write_text("another tool\n")
        out = self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout
        self.assertIn(f"{consumer}: blocked: readiness {key[:12]}: its bundle is not what the receipt names: downloads/tool-3.tar.gz", out)
        # A resolution is admitted for it again, and the runner's settings then name no source to fetch from.
        resolver = json.loads(self.repo.pipeline("resolve", key[:12], "--again", "--json", env=self.env).stdout)["written"][0]["job"]
        config = self.repo.dir / "verification/pipeline.toml"
        config.write_text(config.read_text().replace(f'fetch_allow = ["{self.url}"]', "fetch_allow = []"))
        self.repo.commit("resolve it again, where nothing may be fetched")
        out = self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout
        # A resolution job runs where no source is allowed (a mirror on the machine needs none), and its fetcher refuses
        # this repository, which stands for one outside the machine in these tests: withheld by name, nothing fetched.
        self.assertIn(f"{resolver}: failed", out)
        self.assertEqual((self.store.receipt(key)["stage"], self.store.receipt(key)["outcome"]), ("fetch", "unauthorized-source"))
        self.assertIn(f"{consumer}: blocked: readiness {key[:12]} was withheld at the fetch stage (unauthorized-source)", out)

    def test_a_job_on_an_operation_with_a_door_runs_behind_the_same_door_closed(self):
        # A tool that resolves at the address it is given (jobs/test_door.py), as the resolution's task and as the job's step.
        (self.repo.dir / "tool.py").write_text(TOOL)
        self.publish("g/nested-tool/2.0/nested-tool-2.0.module", b'{"formatVersion": "1.1"}\n')
        key = self.operation(door={"tools": ["maven"]}, task={"steps": [{"name": "build", "run": "python3 tool.py nested"}], "env": {"FIXTURE_SETTINGS": "1"}})
        consumer = self.repo.submit2("Build and read the module, behind its door", "build", "--case", "T01", "--needs-readiness", "op.json", "--network", "none",
                                     "--output", "read.txt", "--run", 'ITL_READINESS_OUT="$PWD" FIXTURE_SETTINGS=1 python3 tool.py nested && mv built.txt read.txt',
                                     env=self.env)
        self.repo.commit("the case, whose tool resolves at a door")
        resolver = json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)["written"][0]["job"]
        self.repo.commit("admit the resolution")
        out = self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout
        self.assertIn(f"{resolver}: passed", out)
        self.assertIn(f"{consumer}: passed", out)
        # One start behind the open door and one behind the closed one made it ready; what left the machine was counted.
        receipt = self.store.receipt(key)
        self.assertEqual((receipt["starts"], receipt["fetch"]["files"], receipt["fetch"]["outside"]["files"]), ({"fetchRun": 1, "offline": 1}, 5, 5))
        # The repository counts as outside here: the fetch run took one of the machine's fetch slots, as many as the runner's settings say.
        self.assertEqual((receipt["fetchRun"]["slot"]["slot"], receipt["fetchRun"]["slot"]["of"]), (1, 10))
        # The job's step: no network, an empty home with Maven's settings for the door, and the door closed beside it,
        # answering from the bundle. The repository was asked nothing after the resolution.
        result = self.staged(consumer)
        self.assertEqual(result["readiness"][0]["door"], {"address": "http://127.0.0.1:18480/", "tools": ["maven"], "state": "closed"})
        step = result["steps"][-1]
        # The door is shown, as the offline condition is, by a probe in the step's own sandbox, which asked it what it is.
        seen = step["network"]["door"]
        self.assertEqual((step["status"], step["network"]["enforced"], seen["state"], seen["address"], seen["enforced"], seen["probe"]["door"], seen["probe"]["interfaces"]),
                         ("passed", True, "closed", "http://127.0.0.1:18480/", True, "closed", ["lo"]))
        self.assertNotEqual(seen["probe"]["connect"], "connected")
        self.assertIn("phase=offline door=http://127.0.0.1:18480/ repository-unreachable=yes", "\n".join(step.get("tail") or []))
        self.assertEqual(len(Quiet.seen), 1 + 4 * 2)        # the pinned tool, and each of the four files with its checksum, once

    def test_a_mirror_on_this_machine_is_resolved_from_where_no_outside_source_is_allowed(self):
        # The settings a machine has by default: its loopback is itself, and no outside source is allowed.
        config = self.repo.dir / "verification/pipeline.toml"
        text = config.read_text()
        self.assertIn("fetch_local = []", text)
        config.write_text(text.replace("fetch_local = []", 'fetch_local = ["127.0.0.1", "localhost", "::1"]')
                              .replace(f'fetch_allow = ["{self.url}"]', "fetch_allow = []"))
        key = self.operation()
        consumer = self.consumer("Build and read the module", "T01")
        self.repo.commit("the case, with its repository on this machine")
        self.assertEqual(self.view()["sources"], {"allowed": [], "asked": []})        # nothing to ask anyone for
        resolver = json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)["written"][0]["job"]
        self.repo.commit("admit the resolution")
        out = self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout
        self.assertIn(f"{resolver}: passed", out)
        self.assertIn(f"{consumer}: passed", out)
        receipt = self.store.receipt(key)
        self.assertEqual((receipt["fetch"]["files"], receipt["fetch"]["outside"]["files"], "warnings" in receipt), (4, 0, False))


if __name__ == "__main__":
    unittest.main()
