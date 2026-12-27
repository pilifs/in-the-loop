"""The small invented objective of the campaign rehearsal: one card for a walk, made of parts that have to fit together.

Each contribution is a set of whole files on the base, so that any fixture can use them: a plain Git repository here, the
stand-in writer as `Outage(case, baseline_files=objective.BASE)`. What they do to each other is real. Two of them conflict, two
merge cleanly and are wrong together, one needs another first, and one change of the ordinary line breaks the finished whole. Each brings its own check, so that a repair can't quietly leave one of them out.
"""
from __future__ import annotations

import builtins
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import types

CARD = '''from route import length


def head(name):
    return name


def size(points):
    return f"{length(points)} m"


def card(name, points):
    lines = [head(name), size(points)]

    lines.append("Take water.")
    return lines
'''
ROUTE = '''def length(points):
    """Metres along the points, given in metres to the east and to the north."""
    return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(points, points[1:]))
'''
WALK = "[(0, 0), (3000, 0), (3000, 1000)]"
# The check of the campaign: whatever the card says about this walk of 4,000 metres has to be true.
WHOLE = f'''from card import card

lines = card("Shore", {WALK})
size = lines[1].split()
assert float(size[0]) * {{"m": 1, "km": 1000}}[size[1]] == 4000, lines
assert all(line == "50 min" for line in lines if line.endswith(" min")), lines
'''
BASE = {
    "route.py": ROUTE,
    "pace.py": 'METRES_PER_UNIT = 1\n\ndef minutes(metres):\n    """At 80 metres a minute."""\n    return round(metres / 80)\n',
    "card.py": CARD,
    "check_route.py": f"from route import length\n\nassert length({WALK}) == 4000\n",
    "check_pace.py": "from pace import minutes\n\nassert minutes(4000) == 50\n",
    "check_whole.py": WHOLE,
}


def _card(*changes):
    text = CARD
    for before, after in changes:
        assert text.count(before) == 1, before
        text = text.replace(before, after)
    return text


_TIME = ('from route import length\n', 'from pace import minutes\nfrom route import length\n')
CAMPAIGN = {
    "kilometres": {  # right by itself
        "route.py": ROUTE.replace("Metres along", "Kilometres along").replace("zip(points, points[1:]))", "zip(points, points[1:])) / 1000"),
        "card.py": _card((" m\"", " km\"")),
        "check_route.py": f"from route import length\n\nassert length({WALK}) == 4\n"},
    "time": {  # right by itself, wrong with `kilometres`, and Git merges the two without a word
        "check_time.py": f'from card import card\n\nassert "50 min" in card("Shore", {WALK})\n',
        "card.py": _card(_TIME, ('    lines.append("Take water.")\n', '    lines.append(f"{minutes(length(points))} min")\n    lines.append("Take water.")\n'))},
    "title": {
        "check_title.py": f'from card import card\n\nassert "SHORE" in card("Shore", {WALK})[0]\n',
        "card.py": _card(("    return name\n", "    return name.upper()\n"))},
    "welcome": {  # the same line as `title`
        "check_welcome.py": f'from card import card\n\nassert card("Shore", {WALK})[0].startswith("Walk: ")\n',
        "card.py": _card(("    return name\n", '    return "Walk: " + name\n'))},
    "legend": {"legend.py": 'SIGNS = {"red": "steep", "blue": "easy"}\n', "check_legend.py": 'from legend import SIGNS\n\nassert SIGNS["blue"] == "easy"\n'},
    "signpost": {  # needs `legend`
        "signpost.py": 'from legend import SIGNS\n\n\ndef sign(color):\n    return f"{color}: {SIGNS[color]}"\n',
        "check_signpost.py": 'from signpost import sign\n\nassert sign("red") == "red: steep"\n'},
}
NEEDS = {"signpost": "legend"}
FIVE = {"kilometres": "Birch", "time": "Cedar", "title": "Fir", "welcome": "Juniper", "legend": "Oak"}  # who does what when five pairs share the card
ORDINARY = {
    "opening-hours": {"hours.py": 'OPEN = "8 to 18"\n', "check_hours.py": 'from hours import OPEN\n\nassert OPEN.startswith("8")\n'},
    "pace-in-kilometres": {  # right on the ordinary line, where no card shows a time. It breaks the finished campaign.
        "pace.py": 'METRES_PER_UNIT = 1000\n\ndef minutes(kilometres):\n    """At 80 metres a minute."""\n    return round(kilometres * 1000 / 80)\n',
        "check_pace.py": "from pace import minutes\n\nassert minutes(4) == 50\n"},
}
OWN = {name: [path[6:-3] for path in files if path.startswith("check_")] for name, files in {**CAMPAIGN, **ORDINARY}.items()}

QUICK = ("-c", "core.fsync=none", "-c", "fastimport.unpackLimit=1")  # the repositories are thrown away


def passes(files, check):
    """Whether this check passes. It runs here, since the files are the few lines above and only import each other."""
    loaded = {}

    def load(name, *_):
        if name not in loaded:
            loaded[name] = module = types.ModuleType(name)
            module.__builtins__ = {**vars(builtins), "__import__": load}
            exec(compile(files[f"{name}.py"], f"{name}.py", "exec", optimize=0), vars(module))
        return loaded[name]
    try:
        load(f"check_{check}")
    except Exception:
        return False
    return True


class Repository:
    """The base and each contribution as a commit of its own in a new repository. The same names give the same commits each time."""

    def __init__(self, folder):
        self.folder = Path(folder)
        if any(self.folder.iterdir()):  # never write into somebody's repository
            raise ValueError(f"{folder} isn't empty")
        self.env = dict(PATH=os.environ["PATH"], HOME=str(folder), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        **{f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER")
                           for what, value in (("NAME", "Rehearsal"), ("EMAIL", "rehearsal@example.invalid"), ("DATE", "1700000000 +0000"))})
        self.git("init", "-q", "--initial-branch=line")
        self.contents = {}  # of each commit, once known. They never change
        self.parents, self.merges = {}, {}  # of each commit, and what the automatic merge of two of them gave
        self.revisions, contents, wanted = {}, {"base": BASE}, [("base", BASE, None)]
        for name, files in {**CAMPAIGN, **ORDINARY}.items():
            parent = NEEDS.get(name, "base")
            contents[name] = {**contents[parent], **files}
            wanted.append((name, contents[name], parent))
        self.commit(*wanted)
        self.first = dict(self.revisions)

    def anew(self):
        """Another story begins. The base and the contributions keep their names, and every commit stays what it is."""
        self.revisions = dict(self.first)
        return self

    def git(self, *args, given=None, allowed=(0,)):
        done = subprocess.run(["git", *QUICK, *args], cwd=self.folder, env=self.env, input=given, capture_output=True, timeout=20)
        if done.returncode not in allowed:
            raise RuntimeError(f"git {args[0]}: {done.stderr.decode().strip()}")
        return done.stdout if len(allowed) == 1 else (done.returncode, done.stdout)

    def commit(self, *wanted):
        """Each of WANTED, (name, all its files, its parent and perhaps a second one), as a commit in one call. The name stands for it from then on."""
        marks, stream = {}, []
        for mark, (name, files, parent, *second) in enumerate(wanted, 1):
            stream += [f"commit refs/rehearsal/{name}", f"mark :{mark}", "committer Rehearsal <rehearsal@example.invalid> 1700000000 +0000",
                       f"data {len(name.encode())}", name]
            stream += [f"from {marks.get(parent) or self.named(parent)}"] if parent else []
            stream += [f"merge {self.named(one)}" for one in second]
            stream += ["deleteall"]
            for path, text in sorted(files.items()):
                stream += [f"M 100644 inline {path}", f"data {len(text.encode())}", text]
            marks[name] = f":{mark}"
        with tempfile.NamedTemporaryFile(dir=self.folder) as kept:
            self.git("fast-import", "--quiet", "--force", f"--export-marks={kept.name}", given="\n".join([*stream, "done", ""]).encode())
            ids = dict(line.split() for line in Path(kept.name).read_text().splitlines())
        self.revisions.update({name: ids[mark] for name, mark in marks.items()})
        self.parents.update({ids[marks[name]]: [self.named(one) for one in parents if one] for name, _, *parents in wanted})
        self.contents.update({ids[marks[name]]: dict(files) for name, files, *_ in wanted})
        return self.revisions[wanted[-1][0]]

    def named(self, name):
        return self.revisions.get(name, name)

    def files(self, revision):
        commit = self.named(revision)
        if commit not in self.contents:
            with tarfile.open(fileobj=io.BytesIO(self.git("archive", commit))) as tar:
                self.contents[commit] = {one.name: tar.extractfile(one).read().decode() for one in tar if one.isfile()}
        return dict(self.contents[commit])  # whoever changes theirs doesn't change the commit

    def change(self, name, files, parent="base"):
        """FILES as the next revision on PARENT, as a worker would hand them over."""
        return self.commit((name, {**self.files(parent), **files}, parent))

    def on(self, name, parent):
        """The contribution NAME, built on PARENT. Returns the name of the new revision."""
        files, there = {**CAMPAIGN, **ORDINARY}[name], self.files(parent)
        if changed := [path for path in files if there.get(path) != BASE.get(path)]:
            raise ValueError(f"{name} and {parent} both change {', '.join(changed)}")
        self.change(f"{name}-on-{parent}", files, parent)
        return f"{name}-on-{parent}"

    def merge(self, head, revision):
        """The merge of both as a commit, or None at a textual conflict. No branch moves."""
        parents = self.named(head), self.named(revision)
        if parents not in self.merges:
            code, out = self.git("merge-tree", "--write-tree", *parents, allowed=(0, 1))
            made = self.merges[parents] = None if code else self.git("commit-tree", out.split()[0].decode(), "-p", parents[0], "-p", parents[1], "-m", "merge").decode().strip()
            self.parents.update({made: [*parents]} if made else {})
        return self.merges[parents]

    def edits(self, revision):
        """The files in which this commit is something else than the automatic merge of its parents, or than its only parent."""
        parents = self.parents[self.named(revision)]
        given, here = self.files(self.merge(*parents) or parents[0] if len(parents) == 2 else parents[0]), self.files(revision)
        return sorted(path for path in {*given, *here} if given.get(path) != here.get(path))

    def brings(self, before, after):
        """The names, or IDs, of everything that AFTER has and BEFORE hasn't."""
        names = {revision: name for name, revision in self.revisions.items()}
        return {names.get(one, one) for one in self.ancestry(self.named(after)) - self.ancestry(self.named(before))}

    def ancestry(self, commit):
        """The commit and everything that it was made from. They were all made here, so nobody has to ask Git."""
        found, left = set(), [commit]
        while left:
            if (one := left.pop()) not in found:
                found.add(one)
                left += self.parents[one]
        return found

    def check(self, revision, *names):
        """{check: passed, failed or unavailable} for this revision, all its checks unless NAMES are given. A check that isn't there has not passed."""
        files = self.files(revision)
        return {name: "unavailable" if f"check_{name}.py" not in files else "passed" if passes(files, name) else "failed"
                for name in names or [name[6:-3] for name in files if name.startswith("check_")]}

    def accept(self, revision, *contributions):
        """The check of the campaign: all checks that are there, and those that CONTRIBUTIONS brought have to be there."""
        there = {name[6:-3] for name in self.files(revision) if name.startswith("check_")}
        words = set(self.check(revision, *sorted(there | {"whole"} | {own for name in contributions for own in OWN[name]})).values())
        return next((word for word in ("failed", "unavailable") if word in words), "passed")
