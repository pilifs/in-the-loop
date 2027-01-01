"""Three readers and one set of cases. The third reader knows only what this repository exports."""
from dataclasses import replace
from functools import partial
from hashlib import sha256
import importlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import plugin_review as host
from review_cases import Reader, problems
import run_review
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

NOTES = '''"""Compare two notes by their words. Written from the exported contract and the shared types alone."""
from run_review import Card, Catalog, Comparison, files, read


def catalog(root):
    cards = []
    for name in files(root, "notes"):
        source, raw = read(root, f"notes/{name}", "note")
        cards.append(Card(name[:-3], name, "note", f"{len(raw.split())} words", [source]))
    return Catalog(cards)


def compare(root, left, right):
    if left == right:
        raise ValueError("choose two different notes")
    found = [item for name in (left, right) if (item := read(root, f"notes/{name}.md", "note"))]
    words = [set(raw.split()) for _, raw in found]
    shared = len(set.intersection(*words)) if words else 0
    return Comparison("Shared words", [str(shared)], [source for source, _ in found], len(found) == 2)
'''
APPLICATION = '''import json, sys
from pathlib import Path
exported, root = Path(sys.argv[1]), Path(sys.argv[2])
sys.path[:0] = [str(exported), str(root / "tools")]
import itl_plugins, run_review
from review_cases import Reader, ask, problems

def load():
    import notes_runs
    return dict(catalog=notes_runs.catalog, compare=notes_runs.compare)

mine = {"notes.review": itl_plugins.Implementation(load, ("tools/notes_runs.py",))}
one = dict(interface="loop-review/v1")
chosen = itl_plugins.load(root).attach(mine, project="notes", **one)
reader = Reader("notes", root, **chosen.operations, pair=("a", "b"), partial=("a", "gone"))
broken = problems(reader)
argv = ["compare", "a", "b", "--json"]
with run_review.observed() as seen:
    _, text, _ = ask(reader, *argv)
saved = json.loads(json.dumps(itl_plugins.record(root, chosen, argv, inputs=seen, result=text)))
same = dict(identify=lambda name: run_review.identity(root, name), **one)
again = itl_plugins.replay(root, saved, mine, **same)
_, repeated, _ = ask(Reader("notes", root, **again.operations, pair=("a", "b"), partial=("a", "gone")), *argv)
(root / "tools/notes_runs.py").unlink()
gaps = itl_plugins.inspect(root, saved, mine, **same)["gaps"]
print(json.dumps(dict(problems=broken, page_size=chosen.settings["page_size"], reproduced=itl_plugins.fingerprint(repeated) == saved["result"],
                      gaps=[row["reason"] for row in gaps], files=[module.__file__ for module in list(sys.modules.values())
                                                                  if getattr(module, "__file__", None)])))
'''


class Contract(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def java(self, *names):
        """The adapter without the application's queue reader. NAMES are the reports it finds."""
        host.ADAPTERS["java.run-review"].load()
        runs = importlib.import_module("java_runs")
        for name in names:
            self.put(f"{runs.BASE}/{name}-results.md", f"# Did {name} work?\n\nA local observation.\n")
        sweeps = importlib.import_module("sweeps")
        return Reader("java-formal-verification", self.root, runs.catalog, runs.compare, ("report:a", "report:b"),
                      (sweeps.EARLIER, sweeps.FOLLOWUP))

    def test_the_java_reader_passes_with_and_without_the_queue(self):
        reader = self.java("a", "b")
        self.assertEqual(problems(reader), [])
        self.assertIn("without queue attribution", " ".join(reader.catalog(self.root).notes))

        def queue(root, inventory, notes):
            """An application's own reader. It attributes one entry and has a phase with a source of its own."""
            source, _ = run_review.read(root, "queue.txt", "admission")
            phase = run_review.Phase("c", "domain", "c", 1, 0, [replace(source, role="start")])
            card = run_review.Card("c", "c", "execution", "From the queue", [source], [], [phase])
            return {"c": SimpleNamespace(card=card, admission=source)}
        self.put("queue.txt", "add c\n")
        known = replace(reader, catalog=partial(reader.catalog, queue=queue), compare=partial(reader.compare, queue=queue))
        self.assertEqual(problems(known), [])
        self.assertEqual({card.id for card in known.catalog(self.root).cards}, {"report:a", "report:b", "c"})
        self.assertNotIn("without queue attribution", " ".join(known.catalog(self.root).notes))
        self.assertTrue(known.compare(self.root, "report:a", "c").complete)
        with self.assertRaisesRegex(ValueError, "unknown ID"):
            reader.compare(self.root, "report:a", "c")

    def test_the_application_supplies_the_queue_and_the_catalog_says_so(self):
        needs = host.itl_plugins.load(host.ROOT).resolve("java.run-review")["requires"]
        self.assertEqual([(row["interface"], row["supplied_by"], row.get("optional", False)) for row in needs],
                         [("review-types/v1", "host", False), ("queue-history/v1", "host", True)])
        operations = host.ADAPTERS["java.run-review"].load()
        history = importlib.import_module("queue_reader").history
        self.assertEqual([operations[name].keywords for name in ("catalog", "compare")], [dict(queue=history)] * 2)

    def test_the_pelican_reader_passes(self):
        host.ADAPTERS["pelican.run-review"].load()
        runs = importlib.import_module("pelican_runs")
        for name in ("cover-only", "cover-and-title"):
            shutil.copytree(host.ROOT / runs.RUNS / name, self.root / runs.RUNS / name)
        self.assertEqual(problems(Reader(runs.LOOP, self.root, runs.catalog, runs.compare, ("cover-only", "cover-and-title"),
                                         ("cover-only", "gone"))), [])

    @cost("tool")
    def test_a_reader_outside_this_checkout_passes_and_its_call_can_be_repeated(self):
        exported, root = self.root / "exported", self.root / "project"
        exported.mkdir()
        for name in ("projects/run_review.py", "projects/review_cases.py", "core/engine/python/itl_plugins.py"):
            shutil.copy(host.ROOT / name, exported)
        (root / "tools").mkdir(parents=True)
        for name in ("loop-review.toml", "review-types.toml"):
            shutil.copy(host.ROOT / "projects" / name, root / "tools")
        self.put("project/.itl/project.toml", 'schema = "itl-project/v1"\n[projects.notes]\n')
        self.put("project/.itl/plugins.toml", '''schema = "itl-plugins/v1"
[interfaces."loop-review/v1"]
contract = "tools/loop-review.toml"
[interfaces."review-types/v1"]
contract = "tools/review-types.toml"
host = true
[providers."notes.review"]
manifest = "tools/component.toml"
[projects.notes]
bindings = { "loop-review/v1" = "notes.review" }
[projects.notes.defaults."loop-review/v1"]
page_size = 5
''')
        self.put("project/tools/component.toml", '''schema = "itl-component/v1"
id = "notes.review"
version = "0.1.0"
owner = "notes"
provides = ["loop-review/v1"]
requires = ["review-types/v1"]
public = ["notes_runs.catalog", "notes_runs.compare"]
effects = ["read-notes"]
''')
        self.put("project/tools/notes_runs.py", NOTES)
        self.put("project/notes/a.md", "one two three")
        self.put("project/notes/b.md", "two three four")
        application = self.put("application.py", APPLICATION)
        done = subprocess.run([sys.executable, "-I", "-B", application, exported, root], cwd=self.root, env={},
                              capture_output=True, text=True, timeout=20)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        answer = json.loads(done.stdout)
        self.assertEqual((answer["problems"], answer["page_size"], answer["reproduced"]), ([], 5, True))
        self.assertEqual(answer["gaps"], ["tools/notes_runs.py can no longer be read"])
        self.assertEqual([name for name in answer["files"] if Path(name).is_relative_to(host.ROOT)], [])

    def test_the_cases_notice_a_reader_that_breaks_them(self):
        good = self.java("a", "b")
        source = run_review.Source("report", "notes.md", sha256(b"other").hexdigest())
        self.put("notes.md", "bytes")

        def cards(change):
            def catalog(root):
                index = good.catalog(root)
                index.cards = change(index.cards)
                return index
            return replace(good, catalog=catalog)

        def writes(root):
            self.put("left-behind", "")
            return good.catalog(root)

        def always(root, left, right):
            return run_review.Comparison("Same", [], [], True)
        turns = iter(range(100))
        for reader, rule in (
                (cards(lambda c: c[:1]), "the records have two entries or more"),
                (cards(lambda c: [replace(card, sources=[source]) for card in c]), "every source has the digest"),
                (cards(lambda c: [replace(card, title=str(next(turns))) for card in c]), "the same records give the same list"),
                (cards(lambda c: c + c[:1]), "list answers"), (replace(good, catalog=lambda root: []), "list answers"),
                (replace(good, compare=always), "says that it is partial"), (replace(good, compare=always), "cites its sources"),
                (replace(good, compare=always), "not compared with itself"), (replace(good, compare=always), "is refused or partial"),
                (replace(good, pair=good.partial), "with all its evidence is complete"), (replace(good, catalog=writes), "changes nothing")):
            with self.subTest(rule):
                self.assertIn(rule, "\n".join(problems(reader)))
                (self.root / "left-behind").unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
