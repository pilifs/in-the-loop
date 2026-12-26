"""Generated trace pages when the writer refuses some text. The hold, the sessions and the writer are made up."""
import contextlib
import hashlib
import io
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest import mock

from factory.base.refs import WriterError, key
from factory.landing import commit_writer, held_line
from factory.landing.writer_ledger import Ledger
from factory.older import sync
from git_objects import git_blob_id
import held_results
import promotion
import trace_publisher
import writer_projections

CASE, JOB, CLAIM = "cases/made-up", "20300101-000000-made-up", "made-up-claim"
ITEMS = [CASE, JOB, [CLAIM]]
INDEX = "llm-dlc/index.json"


def page(sid, name="summary.md"):
    return f"llm-dlc/traces/{sid}/{name}"


def session(sid, *commits, turns=("Go on",), **fields):
    """A manifest with its log. COMMITS and TURNS are titles and prompts, each with what its message or reply adds after a bar."""
    entries = []
    for text, _, reply in (turn.partition("|") for turn in turns):
        entries += [{"type": "user", "timestamp": "2030-01-01T00:00:00Z", "message": {"role": "user", "content": text}},
                    {"type": "assistant", "timestamp": "2030-01-01T00:00:01Z", "message": {"role": "assistant", "model": "made-up", "content": [
                        {"type": "text", "text": f"Reply to {text} {reply}"}]}}]
    data = b"".join(json.dumps(e).encode() + b"\n" for e in entries)
    log = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "lines": len(entries), "gzip_bytes": 9}
    return {**sync.summarize(entries, "/made-up"), "workspace": "/made-up", "session_id": sid, "schema": sync.SCHEMA, "status": "open",
            "log": log, "logs": {log["sha256"]: log}, "title": "Title of " + sid,
            "commits": [{"change_id": f"{sid}{n}", "summary": title, "body": f"Body of {title} {body}"}
                        for n, (title, _, body) in enumerate(commit.partition("|") for commit in commits)],
            **fields}, data


class TracePages(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.line, self.tips, self.renders, self.changed = {}, ["a" * 40], [], ["llm-dlc/pricing.json"]
        self.sessions = {"one": session("one", "Plain work"),
                         "two": session("two", "First", "Report|" + JOB, "Last", turns=("Hello", "Look|" + CLAIM, "Goodbye"), files_touched=["a", CASE + "/b"]),
                         "three": session("three", "Other work")}
        self.hold = {"id": "H1", "state": held_results.KEPT, "case": CASE, "decided": {}}
        self.mode = {"mode": "active", "excluded": ["b" * 40], "replacements": ["c" * 40]}
        inventory = self.root / "private-line" / key(ITEMS)
        inventory.parent.mkdir()
        inventory.write_text(json.dumps(ITEMS))
        writer = self.writer = mock.Mock(root=self.root, directory=self.root)
        writer.mode.side_effect = lambda: self.mode
        writer.read.return_value = [{"hold": "H1", "inventory": inventory.name}]
        writer.page_check = lambda: commit_writer.Authority.page_check(writer)
        writer.ref.side_effect = lambda name: self.tips[-1]
        writer.replacements.return_value = {}
        writer.current_revision.side_effect = lambda revision: revision
        writer.baseline.return_value = {"after": "0" * 40}
        writer.ancestor.side_effect = lambda old, new: old in self.tips[:self.tips.index(new) + 1] if new in self.tips else False
        writer.changes.side_effect = lambda old, new: self.changed
        ledger = self.enterContext(Ledger(self.root / "ledger"))
        ledger.db.execute("PRAGMA synchronous=OFF")
        writer.ledger.side_effect = lambda: contextlib.nullcontext(ledger)
        for owner, name, value in ((held_results, "holds", lambda root: [self.hold]),
                                   (promotion, "published_urls", lambda s: {}), (promotion, "release_tags", lambda s: [])):
            self.enterContext(mock.patch.object(owner, name, value))
        for name, value in (("factory.landing.writer_commit.preparation", self.prepared), ("factory.landing.writer_outputs.publish", self.publish),
                            ("factory.landing.writer_workspace.configured", lambda root: writer),
                            ("factory.landing.writer_workspace.jj", self.diff), ("writer_projections.subprocess.run", self.run_renderer)):
            self.enterContext(mock.patch(name, value))

    @contextlib.contextmanager
    def prepared(self, *args, **options):
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            for name, data in {"llm-dlc/tools/sync.py": b"", **self.line}.items():
                (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / name).write_bytes(data)
            yield Path(tmp)

    def diff(self, folder, *args, **options):
        files = {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}
        return "\n".join(name for name, data in files.items() if data and self.line.get(name) != data)

    def run_renderer(self, command, cwd, **options):
        """`sync.py release render` in this process, on the made-up sessions."""
        base, traces = sync.services(), cwd / "llm-dlc/traces"
        reader = mock.Mock()
        reader.withheld.return_value = None
        logs = {m["log"]["sha256"]: data for m, data in self.sessions.values()}
        reader.read.side_effect = lambda sid, sha, *rest: (logs[sha], 9)

        def write(path, text):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            return True

        def index():
            write(cwd / INDEX, json.dumps({sid: [c["summary"] for c in m["commits"] if sid != "two"] + [m["title"]] for sid, (m, _) in self.sessions.items()}))
        for sid in self.sessions:
            write(traces / sid / "manifest.json", "{}")
        services = replace(
            base, repo=replace(base.repo, REPO=cwd, repo_web_url=lambda: None),
            traces=replace(base.traces, TRACES=traces, all_manifests=lambda: {sid: m for sid, (m, _) in self.sessions.items()}, write_index=index,
                           trace_reader=lambda **kw: reader, session_dir=lambda sid: traces / sid, SESSION_NOTES=traces, load_log=lambda sid, sha: logs[sha],
                           manifest_path=lambda sid: traces / sid / "manifest.json", publishes_runs=lambda: False,
                           session_metrics=lambda *args: trace_publisher.session_metrics(services, *args)),
            state=replace(base.state, Redactor=lambda: SimpleNamespace(string=lambda text: text), write_if_changed=write,
                          sync_cache=lambda redact: SimpleNamespace(entries={}, save=lambda: None)))
        self.renders.append(command[5:] or "all")
        with contextlib.redirect_stdout(io.StringIO()):
            code = promotion.cmd_render(services, command[4:])
        return SimpleNamespace(returncode=code, stdout="", stderr="")

    def publish(self, authority, services, submission, before, files, message, **options):
        """Stands for the writer. Its own check of the commit is an independent search for the three made-up words."""
        said = self.mode.get("excluded") and self.hold["state"] != held_results.CLEARED and any(word.encode() in data for word in (CASE, JOB, CLAIM) for name, data in files.items()
                                                 if (name, git_blob_id(data, 40)) not in self.approved)
        if said or self.refuses:
            result = {"state": "blocked", "reason": f"candidate refused: {held_results.STOPPED} (H1). Check the retained collection"}
            raise WriterError("generated publication is pending: " + json.dumps(result))
        self.line.update(files)
        self.move()
        return {"state": "accepted", "after": self.tips[-1]}

    def move(self):
        self.tips.append(hashlib.sha1(self.tips[-1].encode()).hexdigest())

    refuses, approved, asked = False, (), "a" * 40

    def render(self, *changed):
        """One landing that touches CHANGED, and the render that it asks for. Without one, the last request once more. Returns what the
        writer logged."""
        if changed:
            self.move()
            self.changed, self.asked = list(changed), self.tips[-1]
        with contextlib.redirect_stderr(io.StringIO()) as said:
            writer_projections.render(None, self.writer, {"handler": "metrics", "revision": self.asked, "repository": "made-up"})
        return said.getvalue()

    def whole(self):
        """The pages as they are without a hold."""
        kept, self.mode, self.line, line = self.mode, {"mode": "active"}, {}, self.line
        with self.prepared() as folder:
            self.run_renderer(["python3", "sync.py", "release", "render"], folder)
            pages = {name: (folder / name).read_bytes() for name in self.diff(folder).splitlines() if not name.endswith("manifest.json")}
        self.mode, self.line = kept, line
        self.renders.pop()
        return pages

    # guards: esc-d41cfcfec8a4418bb5749b6899880e30
    def test_refused_text_is_left_out_and_is_back_once_the_writer_accepts_it(self):
        whole = self.whole()
        self.assertEqual(self.render(), "")
        self.assertEqual({name for name in whole if self.line.get(name) != whole[name]}, {page("two")})
        shown = self.line[page("two")].decode()
        self.assertEqual(shown.count(trace_publisher.NOT_SHOWN), 3, "the commit, the prompt with its reply and the file")
        self.assertNotIn("Report", shown)
        self.assertNotIn("Look", shown)
        for text in ("### First", "### Last", "Body of Last", "> Hello", "Reply to Goodbye", "Title of two", "- `a`"):
            self.assertIn(text, shown)
        self.assertNotIn("H1", shown)
        self.render(page("one", "manifest.json"))
        self.assertEqual((self.renders, self.line[page("two")].decode()), (["all", ["one"]], shown))
        self.render()
        self.assertEqual(len(self.renders), 2, "the last request is covered")
        self.mode = {"mode": "active"}
        self.render()
        self.assertEqual((self.renders[2:], self.line), (["all"], whole), "but not once the hold has ended")
        self.render(page("one", "manifest.json"))
        self.assertEqual(self.renders[3:], [["one"]], "everything only once")

    # guards: esc-57b548d0d1444d92b2be6476b273308c
    def test_clearing_the_hold_brings_the_text_back_and_keeping_it_again_takes_it_out(self):
        whole = self.whole()
        self.render()
        left_out = dict(self.line)
        for state, pages in ((held_results.CLEARED, whole), (held_results.KEPT, left_out)):
            self.hold["state"] = state
            self.render()
            self.assertEqual(self.line, pages, state)
        self.assertEqual(self.renders, ["all"] * 3)

    def test_an_approved_version_of_a_page_stays_whole_in_its_place(self):
        whole = self.whole()
        places = {(page("two"), git_blob_id(whole[page("two")], 40))}
        with mock.patch.object(held_line, "let_go", lambda number, items: places):
            self.approved = places
            self.assertEqual(self.render(), "")
            self.assertEqual(self.line, whole)
            self.sessions["two"] = session("two", "First", "Report|" + JOB, "Newer")
            self.render(page("two", "manifest.json"))
        self.assertIn(trace_publisher.NOT_SHOWN, self.line[page("two")].decode(), "another version")

    # guards: esc-d41cfcfec8a4418bb5749b6899880e30
    def test_a_page_that_is_refused_all_the_same_keeps_its_version_and_the_others_go_out(self):
        self.render()
        earlier = dict(self.line)
        self.sessions["two"] = session("two", "First", "Newer", models=[CLAIM])
        self.sessions["one"] = session("one", "Plain work", "More")
        self.sessions["three"] = session("three", "Other work", title="About " + JOB, turns=("Go on|" + "\0".join(CLAIM),))
        said = self.render(*(page(sid, "manifest.json") for sid in self.sessions))
        self.assertEqual({name for name in earlier if self.line[name] == earlier[name]} - {page("two", "metrics.json"), page("three", "metrics.json")},
                         {page("two"), INDEX})
        self.assertIn("### More", self.line[page("one")].decode())
        self.assertEqual(self.line[page("three")].decode().count(trace_publisher.NOT_SHOWN), 2, "its title, and a reply that hides the word")
        self.assertRegex(said, r"\Awriter: \d generated page\(s\) keep their earlier version\n\Z")
        self.mode = {"mode": "active"}
        self.render(page("one", "manifest.json"))
        self.assertEqual(self.line, self.whole())

    # guards: esc-d41cfcfec8a4418bb5749b6899880e30
    def test_a_refused_input_is_not_rendered_again_until_the_line_or_the_hold_has_changed(self):
        self.refuses = True
        with self.assertRaisesRegex(WriterError, "candidate refused"):
            self.render()
        for _ in range(3):
            with self.assertRaisesRegex(WriterError, "^awaiting "):
                self.render()
        self.assertEqual(self.renders, ["all"])
        with self.assertRaisesRegex(WriterError, "candidate refused"):
            self.render(page("one", "manifest.json"))
        self.assertEqual(self.renders, ["all", ["one"]], "another line")
        self.refuses = False
        self.render(page("one", "manifest.json"))
        self.refuses, self.hold["state"] = True, held_results.CLEARED
        for state in (held_results.CLEARED, held_results.WAITS):
            self.hold["state"] = state
            with self.assertRaisesRegex(WriterError, "candidate refused"):
                self.render()
        self.refuses = False
        self.render(page("one", "manifest.json"))
        self.assertEqual(self.renders[2:], [["one"], "all", "all", "all"], "another state, until its pages are out")


if __name__ == "__main__":
    unittest.main()
