#!/usr/bin/env python3
"""Which test cases a change can affect, judged by what each case used when it last passed.

    case_selection.py learn      take in what finished test runs recorded, and compare both ways of choosing
    case_selection.py report     what the comparisons say so far

`test_costs.py run --changed` chooses test files by their imports, and that choice is in charge. This one is only
compared with it. A case runs again when one of these has changed since it passed:

- a function or method that it ran, in any process
- a constant, class or import that such code mentions, also through others (code_units.py)
- another statement that a file it loaded runs when it is loaded
- a file it read, or the names in a folder it listed

If only the import lines of a file changed, prefer the quickest available case that ran a function of it or loaded it
first. Keep the possible callers if those cases are absent from the run or nobody knows what program loaded the file.
A case without a complete record always runs.
"""
import argparse
from collections import Counter, defaultdict
import fcntl
import functools
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import traceback
import zlib

_HERE = str(Path(__file__).resolve().parent)
_ROOT = str(Path(__file__).resolve().parents[2])
if __name__ == "__main__":
    if sys.path[:1] == [_HERE]:
        sys.path.pop(0)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
from build.checks import code_units, quick_tests, run_evidence
from build.checks.code_units import IMPORTS, LOAD, SCRIPT
from build.checks.unittest_evidence import name as case_name

STORE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop/test-uses"
KEPT = 3  # passes kept of each case: several lines of work use one record
DAYS = 30  # what nobody wrote for so long goes. A case without a record runs, and units are read from Git again
RUNNER = {f"{folder}/{name}" for folder in ("lib/tools", "build/checks") for name in ("unittest_evidence.py", "test_uses/sitecustomize.py")}  # in every test process
OURS = re.compile(r"[\w./+-]+\.(?:py|sh)\b")
MAY_RUN_PYTHON = re.compile(r"python|^(?:ba|da)?sh$|^(?:env|timeout|nice|xargs|bwrap|systemd-run|choom)$|\.(?:py|sh)$")
ABOUT_FILES = {"ls-files", "grep", "status", "diff", "diff-files", "diff-index", "add", "write-tree",  # questions to git and
               "check-ignore", "check-attr", "apply", "am", "stash", "update-index", "hash-object"}  # jj whose answer any commit can change
ABOUT_HISTORY = {"log", "rev-list", "rev-parse", "show", "ls-tree", "for-each-ref", "cat-file", "archive", "merge-base", "describe",
                 "show-ref", "blame"}
TAKES_ALL = {"clone", "fetch", "ls-remote", "pull", "remote", "bundle"}  # from a repository that an argument names
FIXED = re.compile(r"[0-9a-f]{40}(?:\^\{\w*\}|:.+|\.\.\.?[0-9a-f]{40})?")
MAIN = "main"  # the test process itself, among what loads a file
SURE = "sure"  # a case that surely needs a file: it loaded it, or ran a function of it. Those after it find it loaded
UNKNOWN = "?"  # a program without a name of its own: a command (-c), a module (-m), code from a pipe, a script that a test wrote
LINK = "120000"  # Git's mode of a symbolic link
LOOK = "\0"  # a suffix that cannot be part of a Git path, even one ending in '?'
RECORDING_ENV = {"ITL_TEST_USES", "ITL_TEST_CASE", "PYTHONPATH"}


def unobserved_python(program, arguments, seen, named):
    """A wrapper can undo the environment it received or start an isolated interpreter."""
    if not MAY_RUN_PYTHON.search(program):
        return False
    interpreter = next((i for i, a in enumerate(arguments) if "=" not in a and "python" in os.path.basename(a)), None)
    if not seen and (named or interpreter is not None):
        return True
    if interpreter is not None and any(re.fullmatch(r"-\w*[IES]\w*", a) for a in arguments[interpreter + 1:interpreter + 3]):
        return True
    if program not in ("env", "bwrap"):
        return False
    options = arguments[1:interpreter]
    for arg in options:
        if arg in ("-i", "--ignore-environment", "--clearenv") or program == "env" and arg == "-":
            return True
        if arg.removeprefix("--unset=").removeprefix("-u").partition("=")[0] in RECORDING_ENV:
            return True  # assignment, --unsetenv NAME, -u NAME or -uNAME
    return False


def git(root, *args, data=None):
    return subprocess.run(["git", *args], cwd=root, input=data, capture_output=True, check=True).stdout


class Tree:
    """The files of one version of the repository: {path: what stands for its content}. MODES: of those with an unusual one."""

    def __init__(self, root, files, modes=None):
        self.root, self.files, self.folders, self.tails, self.modes = Path(root), files, defaultdict(set), defaultdict(list), modes or {}
        self.version = functools.cache(self._version)
        for path in files:
            folder, _, name = path.rpartition("/")
            if path.endswith((".py", ".sh")) and folder:
                self.tails[name].append(path)
            while name and name not in self.folders[folder]:
                self.folders[folder].add(name)
                folder, _, name = folder.rpartition("/")

    @classmethod
    def committed(cls, root, tree):
        """A Git tree. A file's blob stands for its content."""
        rows = [row.partition("\t") for row in git(root, "ls-tree", "-r", "-z", tree).decode(errors="replace").split("\0") if row]
        return cls(root, {path: meta.split()[2] for meta, _, path in rows}, {path: meta[:6] for meta, _, path in rows if meta[:6] != "100644"})

    def linked(self, path):
        """Whether a path is a symbolic link of the repository or leads through one."""
        while path and self.modes.get(path) != LINK:
            path = path.rpartition("/")[0]
        return bool(path)

    def ours(self, path):
        """The file of the repository that a path means: itself, or the one that a copy elsewhere was made from."""
        root = f"{self.root}/"
        if path.startswith(root):
            path = path[len(root):]
            return path if path in self.files else None
        return max((p for p in self.tails.get(path.rpartition("/")[2], ()) if path.endswith("/" + p)), key=len, default=None)

    def _version(self, thing):
        """File content and mode, directory entries, or just the kind of path for a metadata check."""
        if thing.endswith(LOOK):
            path = thing[:-1]
            return "folder" if path in self.folders else self.modes.get(path, "file") if path in self.files else None
        if not thing.endswith("/"):
            if thing not in self.files:
                return "\0folder" if thing in self.folders else None
            # Keep the mode separate from the object ID that cat-file needs.
            mode = self.modes.get(thing)
            return self.files[thing] + ("\0" + mode if mode else "")
        path = thing[:-1]
        if path in self.files:
            return "file"  # listing a file fails differently from listing a missing directory
        names = sorted(name + "/" if f"{path}/{name}".lstrip("/") in self.folders else name for name in self.folders.get(path, ()))
        return hashlib.blake2b("\n".join(names).encode(), digest_size=8).hexdigest() if names else None

    def read(self, blobs):
        """Yield each of some blobs that are there with its text."""
        blobs = list(dict.fromkeys(blobs))
        if blobs:
            raw, at = git(self.root, "cat-file", "--batch", data="".join(b + "\n" for b in blobs).encode()), 0
            for blob in blobs:
                end = raw.index(b"\n", at)
                about = raw[at:end].split()
                if about[-1] == b"missing":  # Git clears away what no commit holds. All of such a file counts as changed
                    at = end + 1
                    continue
                size = int(about[2])
                yield blob, raw[end + 1:end + 1 + size].decode(errors="replace")
                at = end + size + 2


class Units:
    """The units of Python files by their content, kept between runs."""

    def __init__(self, folder):
        self.folder, self.known = folder / str(code_units.FORMAT) / "units", {}
        self.folder.mkdir(parents=True, exist_ok=True)

    def load(self, tree, blobs):
        """Make the units of BLOBS known. A file that doesn't parse has none."""
        missing = []
        for blob in {b for b in blobs if b} - self.known.keys():
            try:
                self.known[blob] = unpacked(self.folder / blob)
            except (OSError, ValueError, zlib.error):
                missing.append(blob)
        for blob, text in tree.read(missing):
            self.known[blob] = code_units.units(text)
            pack(self.folder / blob, self.known[blob])

    def of(self, blob):
        return self.known.get(blob) or {}


def pack(path, doc):
    new = path.with_name(f"{path.name}.{os.getpid()}")
    new.write_bytes(zlib.compress(json.dumps(doc, separators=(",", ":")).encode(), 1))
    new.replace(path)


def unpacked(path):
    return json.loads(zlib.decompress(path.read_bytes()))


# --- what a test file's processes wrote ------------------------------------------------------------------------------

def rows(folder):
    """Yield (case, what loads: MAIN or a script's path, kind, fields) of what one test file's processes wrote."""
    for file in sorted(folder.iterdir()):
        case, entry, lines = "", MAIN, file.read_text(errors="replace").split("\n")
        if file.name.endswith(".incomplete"):  # the process could not write all of it
            yield lines[0].split("\t")[1] if lines[0].startswith("P\t") else "", MAIN, "X", ["recording interrupted"]
        for line in lines:
            kind, *fields = line.split("\t")
            if kind == "P" and len(fields) == 2:
                case, entry = fields
                if entry.endswith("/unittest_evidence.py"):
                    entry = MAIN
            elif kind == "C" and len(fields) == 1:
                case = fields[0]
            elif len(fields) == {"F": 3, "R": 1, "L": 1, "E": 1, "T": 1, "S": 3, "X": 1}.get(kind.upper()):
                yield "" if kind.islower() else case, entry, kind.upper(), fields
                if kind == "f" and case and fields[2] == "<module>":
                    yield case, entry, SURE, fields
            elif kind not in "PC":  # cut off, as its process was killed
                continue


class Reader:
    """Turns raw rows into uses: ("ran", file, unit), ("loads", file, by what), ("reads", file or `folder/`), ("looks", path + LOOK)."""

    def __init__(self, tree, units):
        self.tree, self.units = tree, units
        self.ours = functools.cache(tree.ours)
        self.linked = functools.cache(tree.linked)
        self.unit = functools.cache(self._unit)
        self.sourced = functools.cache(self._sourced)

    def uses(self, folder):
        """({case: uses}, the cases of which something went unseen). The case "" stands for all of them."""
        found, unsure, raw = defaultdict(set), set(), list(dict.fromkeys(
            (case, entry, kind, *fields) for case, entry, kind, fields in rows(folder)))
        self.units.load(self.tree, {self.tree.files.get(self.ours(row[3])) for row in raw if row[2] == "F"})
        for case, entry, kind, *fields in raw:
            if kind == "F":
                if (file := self.ours(fields[0])) and file not in RUNNER:
                    if self.linked(file):
                        unsure.add(case)
                    if entry == MAIN and case and fields[2] != "<module>":
                        found[case].add(("loads", file, MAIN, SURE))
                    unit = self.unit(file, int(fields[1]), fields[2])
                    found[case].add(("ran", file, unit))
                    if fields[2] == "<module>":
                        found[case].add(("loads", file, entry if entry == MAIN else self.ours(entry) or UNKNOWN))
            elif kind == SURE:
                if file := self.ours(fields[0]):
                    found[case].add(("loads", file, MAIN, SURE))
            elif kind in "RLET":
                path = self.input_path(fields[0])
                # A missing input can appear together with its parent directory.
                if path is not None:
                    if kind == "R" and path in self.tree.folders or self.linked(path):
                        unsure.add(case)  # what is read through an open folder has no path, and a link can lead elsewhere
                    whole = kind in "RT" and path not in self.tree.folders  # another content can have another size
                    found[case].add(("reads", path + "/" if kind == "L" else path) if whole or kind == "L" else ("looks", path + LOOK))
            elif kind == "X":
                unsure.add(case)
            else:
                seen, where, arguments = fields[0] == "1", fields[1], fields[2].split("\x1f")
                program = Path(arguments[0]).name
                given = {self.input_path(os.path.normpath(os.path.join(where, part))) for a in arguments[1:] for part in re.split("[:=]", a)}
                found[case].update(("reads", file) for file in given & self.tree.files.keys()
                                   if not file.endswith(".py") or not MAY_RUN_PYTHON.search(program))
                if program in ("git", "jj"):
                    if self.asks_checkout(program, where, arguments):
                        unsure.add(case)
                elif not MAY_RUN_PYTHON.search(program) and given & self.tree.folders.keys() - {""}:
                    unsure.add(case)  # it can read all that is in there
                if any(path and self.linked(path) for path in given):
                    unsure.add(case)
                named = {self.ours(os.path.normpath(os.path.join(where, text))) for a in arguments for text in OURS.findall(a)} - {None}
                for file in named:
                    found[case].update(("reads", f) for f in ([file] if file.endswith(".sh") else ()))
                    found[case].update(("reads", f) for f in self.sourced(file) if f.endswith(".sh"))
                if unobserved_python(program, arguments, seen, named):
                    unsure.add(case)
        return found, unsure

    def asks_checkout(self, program, where, arguments):
        """Most tests query a temporary repository. Git can name its metadata and work tree separately."""
        command, options = None, ()
        if not ABOUT_FILES.intersection(arguments):
            index = next((i for i, arg in enumerate(arguments) if arg in ABOUT_HISTORY or arg in TAKES_ALL), None)
            if index is None:
                return False
            # A second ref, an open range (SHA..) or decorations can change even with a full id.
            command, options = arguments[index], arguments[index + 1:]
            if program == "git" and command in ABOUT_HISTORY - {"for-each-ref", "show-ref", "describe"}:
                if "--" in options:
                    options = options[:options.index("--")]  # remaining arguments name paths
                if command == "cat-file" and options and options[0] in ("blob", "commit", "tree", "tag"):
                    options = options[1:]
                refs = [arg for arg in options if arg not in ("--count", "--parents", "--format=%H", "--name-only", "-r", "-z", "-rz",
                                                              "-e", "-p", "-t", "-l", "--is-ancestor", "--verify")]
                if refs and all(FIXED.fullmatch(arg) for arg in refs):
                    return False
            if (program == "jj" and arguments[index - 1:index + 1] == ["file", "show"]
                    and len(options) >= 3 and options[0] == "-r" and re.fullmatch("[0-9a-f]{40}", options[1])
                    and all(arg == "--" or not arg.startswith("-") for arg in options[2:])):
                return False
        extra, apart = [], False  # apart: Git is told where the repository is
        args = iter(arguments[1:])
        for arg in args:
            if arg == "--":
                break
            if program == "git":
                if arg in ABOUT_FILES | ABOUT_HISTORY | TAKES_ALL:
                    break  # after the command, -C can mean copy detection or context lines
                if arg == "-C":
                    where = os.path.join(where, next(args, ""))
                elif arg.partition("=")[0] in ("--git-dir", "--work-tree"):
                    apart |= arg.startswith("--git-dir")
                    extra.append(arg.partition("=")[2] if "=" in arg else next(args, ""))
            elif arg in ("-R", "--repository"):
                where = os.path.join(where, next(args, ""))
            elif arg.startswith("-R"):
                where = os.path.join(where, arg[2:].removeprefix("="))
            elif arg.startswith("--repository="):
                where = os.path.join(where, arg.partition("=")[2])
        if command in TAKES_ALL:
            # Resolve even a single component (git -C .. clone repo copy) from the effective directory. Only the repository
            # itself counts: a branch such as refs/heads/main looks like a path too.
            for arg in options:
                path = self.inside(os.path.normpath(os.path.join(where, arg.removeprefix("file://"))))
                if path is not None and path.partition("/")[0] in ("", ".git", ".jj"):
                    return True
            if command == "clone":
                return False
        # The history comes from that repository alone, files also from the folder that Git runs in.
        places = extra if apart and not ABOUT_FILES.intersection(arguments) else ["", *extra]
        return any(self.inside(os.path.normpath(os.path.join(where, path))) is not None for path in places)

    def input_path(self, path):
        """A read or a command argument can name a copy, including one in a sibling checkout."""
        inside = self.inside(path)
        return self.ours(path) if inside is None and path.endswith(".py") else inside

    def inside(self, path):
        """A path as it is named in this repository, or None outside it."""
        root = str(self.tree.root)
        return "" if path == root else path[len(root) + 1:] if path.startswith(root + "/") else None

    def _unit(self, file, line, function):
        """The unit that a function belongs to: itself, the one around it, or for a lambda the statement it is in."""
        units = self.units.of(self.tree.files[file])
        if function == "<module>":
            return LOAD
        name = function.split(".<locals>")[0]
        while name and name not in units:
            name = name.rpartition(".")[0]
        return name or next((n for n, u in units.items() for first, last in u["lines"] if first <= line <= last), LOAD)

    def _sourced(self, script):
        """The shell scripts that a shell script names, also through others."""
        found, todo = set(), [script]
        while todo:
            file = todo.pop()
            for _, text in self.tree.read([self.tree.files[file]] if file.endswith(".sh") else []):
                for named in OURS.findall(text):
                    beside = f"{file.rpartition('/')[0]}/{named.rpartition('/')[2]}"
                    if beside in self.tree.files and beside.endswith(".sh") and beside not in found:
                        found.add(beside)
                        todo.append(beside)
        return found


# --- the records ------------------------------------------------------------------------------------------------------

class Records:
    """For each test file its last runs: {versions: {file: content}, uses: [...], cases: {case: [index, ...]}, all: [...]}"""

    def __init__(self, folder=STORE):
        self.folder = folder / str(code_units.FORMAT) / "tests"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.read = functools.cache(self._read)

    def _path(self, target):
        return self.folder / target.replace("/", "__")

    def _read(self, target):
        try:
            return unpacked(self._path(target))
        except (OSError, ValueError, zlib.error):
            return []

    def add(self, target, tree, uses, passed):
        """Keep what the cases PASSED used, in place of their oldest record."""
        index = {}
        number = lambda found: sorted(index.setdefault(use, len(index)) for use in found)
        run = {"all": number(uses.get("", ())), "cases": {case: number(uses.get(case, ())) for case in sorted(passed)}}
        run["uses"] = [list(use) for use in index]
        run["versions"] = {use[1]: tree.version(use[1]) for use in index}
        runs, count = [], Counter()
        for old in [run, *self.read(target)]:
            old["cases"] = {case: used for case, used in old["cases"].items() if count[case] < KEPT}
            count.update(old["cases"].keys())
            if old["cases"]:
                runs.append(old)
        pack(self._path(target), runs)
        self.read.cache_clear()


# --- choosing ---------------------------------------------------------------------------------------------------------

class Choice:
    """Which cases have to run on a tree."""

    def __init__(self, tree, units, records):
        self.tree, self.units, self.records = tree, units, records

    def code(self, targets):
        """Every Python file that a record of TARGETS mentions, as it is now."""
        runs = [run for target in targets for run in self.records.read(target)]
        files = {f for run in runs for f in run["versions"] if f.endswith(".py")}
        old = {(f, version.partition("\0")[0]) for run in runs for f, version in run["versions"].items() if f in files and version}
        self.units.load(self.tree, {self.tree.files.get(f) for f in files} | {blob for f, blob in old if blob != self.tree.files.get(f)})
        return code_units.Code({f: self.units.of(self.tree.files[f]) for f in files if f in self.tree.files})

    def of(self, targets, seconds, *, eligible=None):
        """Reasons for recorded cases. Only cases in ELIGIBLE can check imports on behalf of others in this run."""
        code = self.code(targets)

        @functools.cache
        def concerned(file, old):
            """(the units a change concerns or None for the whole file, whether loading it needs a check)"""
            old, _, mode = old.partition("\0")
            new = self.tree.files.get(file)
            if new is not None and mode != self.tree.modes.get(file, ""):
                return None, False  # changing executable permission can prevent launching the same code
            if not self.units.of(old) or not self.units.of(new):
                return None, new is None  # whoever only loaded a file that is gone may do without it now
            changes = code_units.difference(self.units.of(old), self.units.of(new))
            units = code.concerned(file, changes)
            if SCRIPT in changes:
                # A script can branch on its arguments. One caller cannot check the other paths.
                units.add((file, SCRIPT))
            return units | {(file, LOAD)} if LOAD in changes else units - {(file, LOAD)}, IMPORTS in changes

        # What loads a file with other import lines -> {(target, case): whether it surely needs that file}
        chosen, checks = {}, defaultdict(lambda: defaultdict(bool))
        for target in targets:
            answers = chosen[target] = {}
            for run in self.records.read(target):
                changed = {thing: old for thing, old in run["versions"].items() if self.tree.version(thing) != old}
                units, whole, imports = set(), {}, set()
                for thing, old in changed.items():
                    if thing.endswith(".py") and old:
                        found, lines = concerned(thing, old)
                        if found is None:
                            whole[thing] = "it ran code of " + thing + (", which is gone" if thing not in self.tree.files else "")
                            units |= code.importing(thing) if lines else set()
                        else:
                            units |= found
                        if lines:
                            imports.add(thing)
                why, loads = {}, {}
                for number, (kind, thing, *more) in enumerate(run["uses"]):
                    if kind == "ran" and (thing in whole and (more[0] != LOAD or thing not in imports) or (thing, more[0]) in units):
                        why[number] = whole.get(thing) or f"it ran {thing}: {more[0]}"
                    elif kind in ("reads", "looks") and thing in changed:
                        why[number] = f"it {'listed' if thing.endswith('/') else 'read' if kind == 'reads' else 'looked for'} {thing.removesuffix(LOOK)}"
                    elif kind == "loads" and (thing, SCRIPT) in units and more[0] != MAIN:
                        why[number] = f"it ran a process that loaded {thing}, whose script changed"
                    elif kind == "loads" and thing in whole and more[0] == thing:
                        why[number] = whole[thing]  # no process can do without the script it was started with
                    elif kind == "loads" and thing in imports:
                        loads[number] = (thing, target if more[0] == MAIN else more[0]), SURE in more
                shared = next((why[n] for n in run["all"] if n in why), None)
                for case, used in run["cases"].items():
                    if case in answers and answers[case] is None:
                        continue  # a record of another run says that it needn't
                    answers[case] = shared or next((why[n] for n in used if n in why), None)
                    for number in (*run["all"], *used):
                        if number in loads:
                            group, sure = loads[number]
                            checks[group][target, case] |= sure

        def may_handle_import_error(target, case):
            # Running a function establishes that a case used the module, but a case
            # with a fallback can still pass if the module no longer imports.
            names = code.files.get(target, {}).get(case, {}).get("names", ())
            return not {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}.isdisjoint(names)

        for (file, entry), cases in checks.items():
            available = [pair for pair in cases if eligible is None or pair[1] in eligible[pair[0]]]
            if not available:
                continue
            sure = [pair for pair in available if cases[pair] and not may_handle_import_error(*pair)]
            # A slow or skipped loader cannot cover this run, and one unknown program says nothing about another.
            if entry == UNKNOWN or (not sure and any(cases.values())):
                needed = available
            elif any(chosen[t][c] for t, c in (sure or available)):
                continue
            else:
                needed = [min(sure or available, key=lambda c: (min(seconds.get(c[0], {}).get(c[1]) or [9e9]), c))]
            for target, case in needed:
                if chosen[target][case] is None:
                    chosen[target][case] = f"it loads {file}, whose import lines changed"
        return chosen


# --- runs -------------------------------------------------------------------------------------------------------------

def wait(files, jobs):
    """How long JOBS processes need for test files of so many seconds: the longest first, and in parts as in a real run."""
    files, jobs = list(files), max(1, jobs)
    lanes, most = [0.0] * jobs, quick_tests.share(files, jobs)
    for seconds in sorted((s / n for s in files for n in [max(1, math.ceil(s / most))] for _ in range(n)), reverse=True):
        lanes[lanes.index(min(lanes))] += seconds
    return round(max(lanes), 2)


def compare(run, attempts, choice, seconds):
    """What the choice by use would have left out of a run, and which of that failed."""
    firsts = {a["target"]: a for a in attempts if a["number"] == 1 and a["cases"]}
    eligible = {t: {case_name(c["name"]) for c in a["cases"] if c["status"] != "skipped"} for t, a in firsts.items()}
    chosen = choice.of(list(firsts), seconds, eligible=eligible)
    passed_again = {a["target"]: {c["name"] for c in a["cases"] if c["status"] == "passed"}
                    for a in attempts if a["number"] == 2 and a.get("complete", True)}
    kept, left, failed, unknown = Counter(), Counter(), [], 0
    for target, attempt in firsts.items():
        for case in attempt["cases"]:
            name = case_name(case["name"])
            out = name in chosen[target] and chosen[target][name] is None and target not in quick_tests.EVERYWHERE
            unknown += name not in chosen[target]
            (left if out else kept)[target] += case["seconds"] + (attempt.get("setup") or {}).get(case["name"].rpartition(".")[0], 0)
            if case["status"] in ("failed", "error"):
                failed.append({"target": target, "case": name, "leftOut": out, "stayed": case["name"] not in passed_again.get(target, ()),
                               "why": chosen[target].get(name, "no record"), "log": attempt["log"]})
    jobs = run["workers"]["python"]
    cases = sum(len(a["cases"]) for a in firsts.values())
    return {"run": run["id"], "started": run["started"], "scope": run["scope"], "cases": cases, "withoutRecord": unknown,
            "seconds": round(kept.total() + left.total(), 2), "needed": round(kept.total(), 2),
            "wait": wait((kept + left).values(), jobs), "neededWait": wait(kept.values(), jobs), "failed": failed}


def learn(runs=None, store=STORE, checkout=Path(__file__).resolve().parents[2]):
    """Compare and take in every finished run of this checkout that still has raw notes."""
    store.mkdir(parents=True, exist_ok=True)
    with (store / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        records, units = Records(store), Units(store)
        for folder in sorted({p.parents[1] for p in (runs or run_evidence.home()).glob("*/*/uses")}, key=lambda p: p.stat().st_mtime):
            try:
                run = json.loads((folder / "run.json").read_bytes())
                if ((run["result"] == "incomplete" or Path(run["root"]) != checkout)
                        and time.time() - (folder / "run.json").stat().st_mtime < 6 * 3600):
                    continue  # it is still going, or another checkout takes it in with its own version of this code
                ready = run["result"] != "incomplete" and run["tree"] and run.get("treeVerified") is not False
            except (OSError, ValueError, KeyError, TypeError):
                traceback.print_exc()
                continue  # preserve the notes for recovery and process the other runs
            if ready:
                try:
                    said = take_in(folder, run, records, units)
                except Exception as error:  # the next run still counts
                    traceback.print_exc()
                    said = {"run": folder.name, "started": run.get("started") or "", "scope": run.get("scope"), "error": f"{type(error).__name__}: {error}"}
                run_evidence.save(folder / "by-use.json", said)
            for notes in folder.glob("*/uses"):
                shutil.rmtree(notes, ignore_errors=True)
        for file in store.glob("*/*/*"):  # also what another version of this code wrote: each has a folder of its own
            if time.time() - file.stat().st_mtime > DAYS * 86400:
                file.unlink()


def take_in(folder, run, records, units):
    """The comparison for one run. After it, the cases that passed have their new records."""
    notes = lambda attempt: (folder / attempt["log"]).with_name("uses")
    attempts = sorted((a for a in map(json.loads, (p.read_bytes() for p in folder.glob("*/attempt.json"))) if notes(a).is_dir()),
                      key=lambda a: a["number"])
    tree = Tree.committed(run["root"], run["tree"])
    said = compare(run, attempts, Choice(tree, units, records), quick_tests.times())
    reader = Reader(tree, units)
    for attempt in attempts:
        if attempt["complete"]:
            uses, unsure = reader.uses(notes(attempt))
            # A skipped test or a failed recorder provides no evidence of the test's dependencies.
            passed = {case_name(c["name"]) for c in attempt["cases"] if c["status"] == "passed"
                      and any(row[0] == "ran" for row in uses.get(case_name(c["name"]), ()))}
            if "" not in unsure and passed - unsure:
                records.add(attempt["target"], tree, uses, passed - unsure)
    return said


def report(runs=None):
    """What all comparisons say together, as text."""
    said = [json.loads(p.read_bytes()) for p in (runs or run_evidence.home()).glob("*/by-use.json")]
    broken, said = [s for s in said if "error" in s], [s for s in said if "error" not in s]
    lines = [f"Runs that could not be compared: {len(broken)}, the last with {max(broken, key=lambda s: s['started'])['error']}"] if broken else []
    if not said:
        return "\n".join(["No run has been compared yet.", *lines])
    for title, scope in (("Runs before a landing (--slow)", "changed"), ("Runs before a commit", "changed-quick"), ("Default runs", "full-default")):
        if some := [s for s in said if s["scope"] == scope]:
            middle = lambda key: run_evidence.percentiles([s[key] for s in some])["p50"]
            lines.append(f"{title}: {len(some)}. In the middle {middle('seconds'):.0f} s of tests today and {middle('needed'):.0f} s by use, "
                         f"a wait of {middle('wait'):.0f} s and {middle('neededWait'):.0f} s.")
    failed = [(s, f) for s in said for f in s["failed"]]
    stayed = [(s, f) for s, f in failed if f["stayed"]]
    lines.append(f"Runs with a test that failed and stayed so: {len({s['run'] for s, _ in stayed})}. "
                 f"Such cases: {len(stayed)}, left out by use: {sum(f['leftOut'] for _, f in stayed)}.")
    lines += [f"  left out: {f['target']}::{f['case']} ({s['started'][:16]}, {s['run'][:8]}/{f['log']})" for s, f in stayed if f["leftOut"]]
    passed = sum(f["leftOut"] for _, f in failed if not f["stayed"])
    lines.append(f"Failures that passed when repeated: {len(failed) - len(stayed)}, left out by use: {passed}.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=("learn", "report"))
    if parser.parse_args(argv).command == "learn":
        learn()
    else:
        print(report())
    return 0


if __name__ == "__main__":
    sys.exit(main())
