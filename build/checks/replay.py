#!/usr/bin/env python3
"""Ask today's code the questions that real runs recorded, and say where its answers differ.

Each folder of `replays/` is one component. Its `component.py` has:

    WATCH           the modules whose branches tell one record from another
    history()       every record on this machine, as (id, input, recorded answer)
    answer(input)   what today's code answers. It may say more than was recorded.
    public(input)   only where records hold what people or agents wrote: the same input without it, for a saved case.
                    Such a case may also be shortened, so its answer is today's and not the recorded one. KEEP then
                    names the parts of the answer that must stay.
    OUTSIDE_GIT     true where the records lie only on this machine: a run then says when some of them are gone

The JSON files beside it are saved cases: real records, cut down to what the code uses. A record is worth saving when it
takes a branch that no saved case takes, so nobody keeps a list of kinds. A case holds the `answer` that was recorded.
When another one is right today, `now` holds it with the reason: the code changed on purpose, or the record shows a
defect. `known.json` groups other differences by reason. Each record ID points to a digest of the changed fields
with their recorded and accepted values. A different change needs its own explanation.

    replay.py run [COMPONENT ...]              every saved case, in a fraction of a second
    replay.py run --history                    and every record on this machine
    replay.py save COMPONENT                   add the records that the saved cases don't stand for yet
    replay.py save COMPONENT ID --why TEXT     keep the record that showed a defect (--answer FILE: the right answer)
    replay.py save COMPONENT NAME --why TEXT --made-up FILE     add a case that no real run has shown yet. Read its answer: nobody else has
    replay.py accept COMPONENT --why TEXT      today's answers are right: keep them beside the recorded ones
    replay.py break COMPONENT                  change the code on purpose and list the changes that nobody notices
    replay.py break COMPONENT --tests OLD --kept NEW [--also FUNCTION]     what only the tests OLD notice
    replay.py review --from REV                what a reviewer should look at

A difference is a warning and stops nobody. `run` ends with 1 if a component's cases couldn't be asked, and with 3 if only
its history is incomplete. A replay starts no process, uses no network and writes no file.
Bulk save and break run changed code. All workers together get 1 GiB and one minute inline, or a queued job's limits.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import contextlib
import copy
import hashlib
import heapq
import importlib.util
import inspect
import itertools
import json
import multiprocessing
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import tempfile
import time
import types

ROOT = Path(__file__).resolve().parents[2]
_HERE = str(Path(__file__).resolve().parent)
if __name__ == "__main__" and sys.path[:1] == [_HERE]:
    sys.path.pop(0)


def _root_on_path():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
REPLAYS = ROOT / "replays"
CODE = ("llm-dlc/tools", "jobs", "lib/tools", "examples/tools")  # where a component imports the code it asks
CASE_LIMIT, SET_LIMIT, HISTORY_LIMIT = 0.05, 1.0, 60.0  # seconds: one case, one component's cases, all history
PATIENCE = 2.0  # seconds until an answer is given up: changed code may never end
ROOM = 2 * 2**30  # bytes for each process that runs changed code: it may also grow until the machine has no memory left
COUNTS = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop/replay-records"


# --- asking -------------------------------------------------------------------------------------------------------

REFUSED = {"subprocess.Popen", "os.system", "os.posix_spawn", "os.fork", "os.forkpty", "os.exec", "socket.connect",
           "socket.sendto", "socket.bind", "os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.link", "os.symlink",
           "os.truncate", "os.chmod", "os.utime", "os.chown", "shutil.rmtree", "sqlite3.connect"}
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_refused = None  # while an answer is under way: what it was refused


class Refused(Exception):
    """An answer tried to act."""


def _hook(event, args):
    if _refused is not None and (event in REFUSED or event == "open" and isinstance(args[2], int) and args[2] & WRITES):
        _refused.append(f"{event} {args[0] if args else ''}".strip())
        raise Refused(_refused[-1])


sys.addaudithook(_hook)


def _late(*_):
    raise TimeoutError(f"no answer within {PATIENCE:g} seconds")


def plain(value):
    """VALUE as a saved case holds it."""
    return json.loads(json.dumps(value))


def _written(value):
    return json.dumps(value, sort_keys=True)


def same(a, b):
    """Whether two answers are one. 1, 1.0 and true are three."""
    return _written(a) == _written(b)


def ask(component, given):
    """Today's answer to a recorded input. An error is an answer too, but an attempt to act is not."""
    global _refused
    if _refused is not None:
        return _answer(component, given)  # Nested answers share the deadline and the list of refusals.
    before = signal.signal(signal.SIGALRM, _late)
    started = time.monotonic()
    delay, interval = signal.getitimer(signal.ITIMER_REAL)
    try:
        _refused = []
        signal.setitimer(signal.ITIMER_REAL, PATIENCE, 0.1)
        return _answer(component, given)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)
        _refused = None
        if delay:
            signal.setitimer(signal.ITIMER_REAL, max(1e-6, delay - (time.monotonic() - started)), interval)


def _answer(component, given):
    try:
        answer = plain(component.answer(copy.deepcopy(given)))
    except Exception as error:
        answer = {"raises": type(error).__name__, "says": str(error)}
    if _refused:
        raise Refused(f"{_refused[0]}: a replay may not start a process, use the network or change a file")
    return answer


def told(recorded, answer):
    """The part of an answer that a record can confirm: what the record doesn't hold can't differ from it."""
    if isinstance(recorded, dict) and isinstance(answer, dict) and "raises" not in answer:
        return {key: answer[key] for key in recorded if key in answer}
    return answer


def difference(old, new, at=""):
    """What changed from one answer to the other, a short line for each place."""
    if same(old, new):
        return []
    if isinstance(new, dict) and "raises" in new:
        return [f"{at}: now {new['raises']}: {_short(new.get('says', ''))}".lstrip(": ")]
    if isinstance(old, dict) and isinstance(new, dict):
        lines = [line for key in sorted({*old, *new}) for line in difference(old.get(key), new.get(key), f"{at}.{key}".lstrip("."))]
        return lines or [f"{at}: null or absent"]
    if isinstance(old, list) and isinstance(new, list):
        before, after = [_written(x) for x in old], [_written(x) for x in new]
        gone, came = _beyond(before, after), _beyond(after, before)
        if len(gone) == len(came) == 1:
            return difference(old[gone[0]], new[came[0]], f"{at}[{gone[0]}]")
        gone, came = _apart([old[i] for i in gone], [new[i] for i in came])
        return [f"{at}: - {x}" for x in gone] + [f"{at}: + {x}" for x in came] or [f"{at}: another order"]
    (before,), (after,) = _apart([old], [new])
    return [f"{at}: {before} → {after}".lstrip(": ")]


def _beyond(some, other):
    """The places in SOME of what OTHER doesn't hold, or holds fewer times. Of equal ones the last are too many."""
    left, places = Counter(other), []
    for place, one in enumerate(some):
        if left[one]:
            left[one] -= 1
        else:
            places.append(place)
    return places


def _apart(old, new):
    """The values of both sides as short texts. Where both would show the same one, a string gets its quotes: "1" is not 1."""
    shown = [_short(x) for x in old], [_short(x) for x in new]
    both = set(shown[0]).intersection(shown[1])
    return [[_short(json.dumps(x, ensure_ascii=False)) if isinstance(x, str) and text in both else text for x, text in zip(some, texts)]
            for some, texts in zip((old, new), shown)]


def _short(value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) < 100 else text[:97] + "..."


# --- components and their saved cases -----------------------------------------------------------------------------

def components(names=(), code=None):
    """The components by name, importing the tools of the checkout CODE."""
    code = ROOT if code is None else code
    sys.dont_write_bytecode = True  # an import inside an answer writes nothing
    sys.path[:0] = [p for folder in CODE if (p := str(Path(code) / folder)) not in sys.path]
    found = {path.parent.name: path for path in sorted(REPLAYS.glob("*/component.py"))}
    if unknown := set(names) - found.keys():
        raise SystemExit(f"no component {', '.join(sorted(unknown))}. There are {', '.join(found)}")
    for name in names or found:
        spec = importlib.util.spec_from_file_location("replay_of_" + name.replace("-", "_"), found[name])
        component = importlib.util.module_from_spec(spec)
        component.name, component.folder, component.broken = name, found[name].parent, None
        component.code = Path(code).resolve()  # a reader can check the origin of a cached import
        try:
            spec.loader.exec_module(component)
        except Exception as error:  # the code under change may not even load
            component.broken = f"{type(error).__name__}: {error}"
        else:
            asked = Path(code).resolve()
            origins = [Path(m.__file__).resolve() for m in getattr(component, "WATCH", ()) if getattr(m, "__file__", None)] if asked != ROOT else []
            if component.code != asked or not all(path.is_relative_to(asked) for path in origins):
                component.broken = "it took its code from another checkout than the one that is asked"
        yield component


def cases(component):
    return {path: json.loads(path.read_bytes()) for path in sorted(component.folder.glob("*.json")) if path.name != "known.json"}


def right(case):
    """The answer that a saved case expects today."""
    return (case.get("now") or case)["answer"]


def case_digest(case):
    reviewed = json.dumps([case["input"], right(case)], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(reviewed.encode()).hexdigest()


def guards():
    """The tracked links belong to today's cases, also when --code predates the log."""
    linked = defaultdict(list)
    for path in sorted((ROOT / "llm-dlc/regressions").glob("*.json")):
        record = json.loads(path.read_bytes())
        for ref in record.get("guards", []):
            if ref["selector"].startswith("replays/"):
                linked[ROOT / ref["selector"]].append(record["id"])
    return linked


def write(component, case, name=None):
    from cache_files import atomic_write
    path = component.folder / f"{name or hashlib.sha256(case['id'].encode()).hexdigest()[:10]}.json"
    if path.exists() and json.loads(path.read_bytes())["id"] != case["id"]:
        raise SystemExit(f"{path.name} already holds another record")
    atomic_write(path, json.dumps(case, indent=1, ensure_ascii=False) + "\n")
    return path


def known(component):
    """The exact differences that have been accepted, grouped by reason."""
    path = component.folder / "known.json"
    reasons = json.loads(path.read_bytes()) if path.is_file() else {}
    if not isinstance(reasons, dict) or not all(why.strip() and isinstance(group, dict) for why, group in reasons.items()):
        raise ValueError(f"{component.name}: known.json needs record IDs and answer digests grouped by reason")
    return reasons


def agreement(recorded, answer):
    """Bind a reason to this exact change, without saving private answers in known.json."""
    if isinstance(recorded, dict) and isinstance(answer, dict):
        unchanged = {k for k in recorded.keys() & answer.keys() if same(recorded[k], answer[k])}
        recorded = {k: v for k, v in recorded.items() if k not in unchanged}
        answer = {k: v for k, v in answer.items() if k not in unchanged}
    return hashlib.sha256(json.dumps([recorded, answer], sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def explained(component, reasons, saved):
    # A shortened public stand-in can have a different answer from the original input.
    if hasattr(component, "public"):
        saved = ()
    return {(key, pin) for group in reasons.values() for key, pin in group.items()} | {
        (case["id"], agreement(case["answer"], told(case["answer"], right(case)))) for case in saved if "now" in case}


def records(component):
    """The component's history, one record after another. No history is an error, never an agreement."""
    seen = set()
    for key, given, recorded in component.history():
        if key in seen:
            raise ValueError(f"duplicate record id {key}")
        seen.add(key)
        yield key, given, plain(recorded)
    if not seen:
        raise FileNotFoundError("no records on this machine")


# --- what an answer goes through ----------------------------------------------------------------------------------

def functions(modules):
    """The functions and methods that MODULES define themselves."""
    for module in modules:
        classes = [c for c in vars(module).values() if isinstance(c, type) and c.__module__ == module.__name__]
        for value in [v for holder in (module, *classes) for v in vars(holder).values()]:
            value = inspect.unwrap(getattr(value, "__func__", value))
            if isinstance(value, types.FunctionType) and value.__code__.co_filename == module.__file__:
                yield value


def codes(code):
    yield code
    for constant in code.co_consts:
        if isinstance(constant, types.CodeType):
            yield from codes(constant)


class Branches:
    """Which branches of the watched modules an answer takes (sys.monitoring, Python 3.14)."""

    def __init__(self, component):
        self.component, self.monitor, self.taken = component, sys.monitoring, set()
        self.monitor.use_tool_id(4, "replay")
        events = self.monitor.events
        kinds = (events.BRANCH_LEFT, events.BRANCH_RIGHT, events.PY_START)
        for event in kinds:
            self.monitor.register_callback(4, event, self._took)
        for code in {c for function in functions(component.WATCH) for c in codes(function.__code__)}:
            self.monitor.set_local_events(4, code, sum(kinds))

    def _took(self, code, *where):
        self.taken.add((code, *where))
        return self.monitor.DISABLE  # until the next answer

    def of(self, given):
        """The branches taken, and the answer."""
        self.taken = set()
        self.monitor.restart_events()
        answer = ask(self.component, given)
        return frozenset(self.taken), answer

    def cases(self, some):
        return set().union(*(self.of(case["input"])[0] for case in some))

    def trimmed(self, case, also=lambda some: True):
        """CASE with the least input that still takes its branches, or more, to the same answer."""
        want, _ = self.of(case["input"])

        def fits(given):
            try:
                taken, answer = self.of(given)
                if not taken.issuperset(want):
                    return False
                if not same(answer, case["answer"]):
                    if not hasattr(self.component, "public") or not isinstance(answer, dict) or "raises" in answer:
                        return False
                    if any(not same(answer.get(key), case["answer"].get(key)) for key in getattr(self.component, "KEEP", ())):
                        return False
                return also({**case, "input": given, "answer": answer})
            except Refused:
                return False
        given = trim(case["input"], fits)
        return {**case, "input": given, "answer": self.of(given)[1]}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.monitor.free_tool_id(4)


def trim(value, fits):
    """VALUE without the fields, items and long texts that FITS doesn't miss. The largest part goes first, so that
    most attempts are on something small."""
    box = [copy.deepcopy(value)]
    order = itertools.count()  # Earlier entries win ties, keeping the same trial order for equal-sized parts.
    todo = [(0, next(order), box, 0)]
    while todo:
        _, _, holder, key = heapq.heappop(todo)
        node = holder[key]
        if isinstance(node, (dict, list)):
            named = isinstance(node, dict)
            keep, size = list(node if named else range(len(node))), len(node)
            only = lambda keys: {k: node[k] for k in keys} if named else [node[k] for k in keys]  # noqa: E731
            while size:  # everything at once, then halves, down to single ones
                at = 0
                while at < len(keep):
                    fewer = keep[:at] + keep[at + size:]
                    holder[key] = only(fewer)
                    if fits(box[0]):
                        keep = fewer
                    else:
                        at += size
                size //= 2
            holder[key] = only(keep)
            for i, k in enumerate(keep):
                child = node[k]
                if isinstance(child, (dict, list)) or isinstance(child, str) and len(child) > 12:
                    heapq.heappush(todo, (-len(json.dumps(child)), next(order), holder[key], k if named else i))
        elif isinstance(node, str) and len(node) > 12:
            holder[key] = "x"
            if not fits(box[0]):
                holder[key] = node
    return box[0]


# --- changing the code on purpose ---------------------------------------------------------------------------------

OPPOSITE = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE, ast.LtE: ast.Gt,
            ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


class Change:
    """One deliberate change to a function, in force inside `with`. It swaps the function's code and nothing else."""

    def __init__(self, function, code, line, what, module):
        self.function, self.code, self.line, self.what, self.module = function, code, line, what, module
        self.file = Path(function.__code__.co_filename)
        self.restores = []

    def __enter__(self):
        # Saving a replay and stand-alone checks also use Change without going through unnoticed().
        with contextlib.ExitStack() as restore:
            restore.enter_context(little_room())
            restore.callback(setattr, self.function, "__code__", self.function.__code__)
            self.function.__code__ = self.code
            self.restores.append(restore.pop_all())

    def __exit__(self, *_):
        self.restores.pop().close()


def _put(holder, key, new):
    """Put NEW at one place of a syntax tree. Returns what was there."""
    get, put = (getattr, setattr) if isinstance(key, str) else (list.__getitem__, list.__setitem__)
    old = get(holder, key)
    put(holder, key, new)
    return old


def _edits(node):
    """Each single edit of a function: its line, what it does, and where to put which new value."""
    texts = {id(n.body[0].value) for n in ast.walk(node)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and isinstance(n.body[0], ast.Expr)}
    for n in ast.walk(node):
        if isinstance(n, ast.Compare):
            for i, op in enumerate(n.ops):
                if type(op) in OPPOSITE:
                    yield n.lineno, "comparison turned round", n.ops, i, OPPOSITE[type(op)]()
        elif isinstance(n, ast.BoolOp):
            yield n.lineno, "`and` and `or` swapped", n, "op", ast.Or() if isinstance(n.op, ast.And) else ast.And()
        elif isinstance(n, ast.Return) and n.value and not (isinstance(n.value, ast.Constant) and n.value.value is None):
            yield n.lineno, "returns nothing", n, "value", ast.copy_location(ast.Constant(None), n)
        elif isinstance(n, ast.Constant) and id(n) not in texts and isinstance(n.value, (bool, int, float, str)) and n.value != "":
            other = not n.value if isinstance(n.value, bool) else n.value + ("~" if isinstance(n.value, str) else 1)
            yield n.lineno, f"{n.value!r:.40} changed", n, "value", other
        if isinstance(n, (ast.If, ast.IfExp, ast.While)):
            for value in (False,) if isinstance(n, ast.While) else (True, False):
                yield n.lineno, f"condition always {value}", n, "test", ast.copy_location(ast.Constant(value), n.test)
        for body in (getattr(n, field, None) for field in ("body", "orelse", "finalbody")):
            for i, statement in enumerate(body if isinstance(body, list) else ()):
                if (isinstance(statement, (ast.Assign, ast.AugAssign, ast.Expr, ast.Raise, ast.Delete))
                        and not (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant))):
                    yield statement.lineno, "statement removed", body, i, ast.copy_location(ast.Pass(), statement)


def changes(component, saved, also=()):
    """Change watched functions reached by SAVED or named explicitly in ALSO."""
    with Branches(component) as branches:
        used, trees = {code for code, *_ in branches.cases(saved)}, {}
    for function in functions(component.WATCH):
        code = function.__code__
        if code not in used and function.__qualname__ not in also:
            continue
        if code.co_filename not in trees:
            trees[code.co_filename] = ast.parse(Path(code.co_filename).read_text())
        tree = trees[code.co_filename]
        node = next(n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == code.co_name
                    and min([n.lineno, *(d.lineno for d in n.decorator_list)]) == code.co_firstlineno)
        for line, what, *place, new in list(_edits(node)):
            def module(place=place, new=new, tree=tree):
                """The text of the whole module with this edit."""
                old = _put(*place, new)
                try:
                    return ast.unparse(tree)
                finally:
                    _put(*place, old)

            old = _put(*place, new)
            try:  # with what the module takes from __future__
                alone = compile(ast.Module([node], []), code.co_filename, "exec", code.co_flags & 0x1FF0000, True)
            except (SyntaxError, ValueError):
                continue
            finally:
                _put(*place, old)
            other = next(c for c in codes(alone) if (c.co_name, c.co_firstlineno) == (code.co_name, code.co_firstlineno))
            if other.co_freevars == code.co_freevars and not (other.co_flags ^ code.co_flags) & inspect.CO_GENERATOR:
                yield Change(function, other, line, what, module)


def notices(component, saved, change):
    """Whether one of the SAVED cases gets another answer from the changed code."""
    with change:
        for case in saved:
            try:
                if not same(ask(component, case["input"]), right(case)):
                    return True
            except Refused:
                return True
    return False


# --- the commands -------------------------------------------------------------------------------------------------

def run(names=(), code=None, *, outcomes=None):
    """Ask every saved case. Returns the lines to print and whether every component could be asked."""
    code = ROOT if code is None else code
    began, asked, differ, problems, loaded = time.perf_counter(), 0, [], [], True
    every = list(components(names, code))
    linked, checked = guards(), []
    if not every:
        return ["replays: not run, no components"], False
    for component in every:
        start = time.perf_counter()
        saved = {} if component.broken else cases(component)
        if not saved:
            problems.append(f"  {component.name}: not run, {component.broken or 'no saved cases'}")
            loaded = False
            continue
        for path, case in saved.items():
            one = time.perf_counter()
            try:
                answer = ask(component, case["input"])
                lines = difference(right(case), answer)
                status = "mismatch" if lines else "matched"
                if isinstance(answer, dict) and "raises" in answer and lines:
                    status = "timed out" if answer["raises"] == "TimeoutError" else "unavailable"
            except Refused as error:
                lines, status = [str(error)], "refused"
            asked += 1
            if outcomes is not None:
                outcomes.append(dict(component=component.name, id=case["id"], file=path.name,
                                     digest=case_digest(case), status=status))
            if path in linked:
                checked.append(f"  {component.name}/{path.stem}  {case['id']}  {status}  {' '.join(linked[path])}")
            if lines:
                differ.append(f"  {component.name}/{path.stem}: {'; '.join(lines[:4])}" + (f"; {len(lines) - 4} more" if len(lines) > 4 else ""))
            if (took := time.perf_counter() - one) > CASE_LIMIT:
                problems.append(f"  {component.name}/{path.stem}: slow, {took:.2f} s")
        if (took := time.perf_counter() - start) > SET_LIMIT:
            problems.append(f"  {component.name}: slow, {took:.1f} s for its saved cases")
    took = f"({time.perf_counter() - began:.2f} s)"
    problems.extend(checked)
    if differ:
        return [f"replays: {len(differ)} of {asked} saved cases differ {took}", *differ, *problems,
                "  Intended? `python3 lib/tools/replay.py accept COMPONENT --why TEXT`. Otherwise find the cause."], loaded
    if not loaded:
        return [f"replays: incomplete, {asked} saved cases checked {took}", *problems], False
    return [f"replays: {asked} saved cases of {len(every)} components agree {took}", *problems], True


def history(component):
    """Ask every record of one component and say what differs, and which branches no saved case stands for."""
    began, total, differ, new, fresh = time.perf_counter(), 0, 0, [], set()
    saved = cases(component).values()
    fine = explained(component, known(component), saved)
    with Branches(component) as branches:
        covered = branches.cases(saved)
        for key, given, recorded in records(component):
            total += 1
            taken, answer = branches.of(given)
            answer = told(recorded, answer)
            if lines := difference(recorded, answer):
                if hasattr(component, "public") and isinstance(answer, dict) and "raises" in answer:
                    lines = [f"raised {answer['raises']}"]
                differ += 1
                if (key, agreement(recorded, answer)) not in fine:
                    new.append(("; ".join(lines[:3]), key))
            else:
                fresh |= taken - covered
    lines = [f"{component.name}: {total - differ:,} records agree"
             + (f", {differ - len(new)} differ for a known reason" if differ > len(new) else "") + (f", {len(new)} differ" if new else "")
             + (f", {len(fresh)} branches have no saved case (`replay.py save {component.name}`)" if fresh else "")
             + f" ({time.perf_counter() - began:.1f} s)"]
    first = dict(reversed(new))
    lines += [f"  {n} × {text} (first: {first[text]})" for text, n in Counter(text for text, _ in new).most_common(8)]
    missing = gone(component.name, total) if getattr(component, "OUTSIDE_GIT", False) else []
    component.missing = bool(missing)
    return lines + missing


def gone(name, total):
    """What to say when fewer records are left than at the last run on this machine: the rest agreeing would hide it."""
    path = COUNTS / name
    before = int(path.read_text()) if path.is_file() else 0
    COUNTS.mkdir(parents=True, exist_ok=True)
    path.write_text(str(total))
    return [f"  {before - total} records are gone since the last run on this machine. Was a workspace or a ledger removed?"] if total < before else []


def all_of(name, code):
    """What the history of one component says, in a process of its own."""
    component, = components([name], code)
    try:
        if component.broken:
            return [f"{name}: not run, {component.broken}"], False
        return history(component), not component.missing
    except Exception as error:  # Private history errors can contain fragments of client output.
        detail = "" if hasattr(component, "public") else ": " + _short(str(error))
        return [f"{name}: not run, {type(error).__name__}{detail}"], False


def save(component, again=False):
    """Add small records for the branches that no saved case takes, trimmed to what the code uses."""
    saved = cases(component)
    linked = guards() if again else {}
    kept = {path: case for path, case in saved.items() if not again or "now" in case or "why" in case or path in linked}
    retained = {case["id"] for case in kept.values()}
    smallest, held = {}, {}  # a branch's smallest record so far, and those records
    with Branches(component) as branches:
        covered = branches.cases(kept.values())
        for key, given, recorded in records(component):
            if key in retained:
                continue
            taken, answer = branches.of(given)
            if taken <= covered:
                continue
            size = len(json.dumps(given))
            better = [b for b in taken - covered if size < smallest.get(b, (size + 1,))[0]]
            if better and same(told(recorded, answer), recorded):
                if hasattr(component, "public"):
                    given = component.public(given)
                    taken, answer = branches.of(given)
                    if isinstance(answer, dict) and "raises" in answer:
                        continue
                    better = [b for b in better if b in taken]
                held[key] = {"id": key, "input": given, "answer": answer}, taken, size
                smallest.update(dict.fromkeys(better, (size, key)))
                held = {k: held[k] for k in {k for _, k in smallest.values()}}
        # A few of them take every branch: again and again the one that adds most, then without those that add nothing.
        left, picked = set(smallest), []
        while left:
            picked.append(max(sorted(held), key=lambda k: (len(held[k][1] & left), -held[k][2])))
            left -= held[picked[-1]][1]
        for key in sorted(picked, key=lambda k: -held[k][2]):
            if set(smallest) <= set().union(*(held[k][1] for k in picked if k != key)):
                picked.remove(key)
        whole = [held[key][0] for key in picked]
        trimmed = [branches.trimmed(case) for case in whole]
    # Trimming keeps the branches and the answer. What else a record of ordinary size noticed must still be noticed.
    ordinary = [case for case in whole if held[case["id"]][2] < 300_000]
    lost = [c for c in changes(component, trimmed) if not notices(component, trimmed, c) and notices(component, ordinary, c)]
    with Branches(component) as branches:
        for i, case in enumerate(whole):
            if case in ordinary and (mine := [c for c in lost if notices(component, [case], c)]):
                trimmed[i], lost = branches.trimmed(case, lambda some: all(notices(component, [some], c) for c in mine)), [c for c in lost if c not in mine]
    # Retire old cases only after the replacements have been written.
    added = {write(component, case) for case in trimmed}
    for path in saved.keys() - kept.keys() - added:
        path.unlink()
    return f"{component.name}: {len(kept)} saved cases kept, {len(trimmed)} added"


_TODAY = object()  # null is a possible expected answer.


def save_one(component, key, why, answer=_TODAY):
    """Keep one record with the answer that is right. It stays whole until today's code gives that answer."""
    match = next(((g, r) for k, g, r in records(component) if k == key), None)
    if match is None:
        raise SystemExit(f"{component.name} has no record {key}")
    given, recorded = match
    given = component.public(given) if hasattr(component, "public") else given
    now = ask(component, given)
    answer = now if answer is _TODAY else answer
    if done := same(now, answer):
        with Branches(component) as branches:
            case = {"id": key, "input": given, "answer": answer}
            # An explicit correction must survive the shortening of a public stand-in.
            given = branches.trimmed(case, lambda trial: same(trial["answer"], answer))["input"]
    path = write(component, {"id": key, "input": given, "answer": recorded, "now": {"answer": answer, "why": why}})
    return str(path.relative_to(ROOT)) + ("" if done else ": today's code answers otherwise. Save it again after the fix, to trim it")


def save_made_up(component, name, why, given, answer=_TODAY):
    """A case for a path that no real run has taken. No record confirms its answer, so it says why the answer is right."""
    if not name.strip() or Path(name).name != name:
        raise SystemExit("a made-up case needs a single file name")
    case = {"id": "made-up/" + name, "why": why, "input": given, "answer": ask(component, given) if answer is _TODAY else answer}
    return f"{write(component, case, 'made-up-' + name).relative_to(ROOT)}: is this answer right? {json.dumps(case['answer'], ensure_ascii=False)}"


def accept(component, why, only=()):
    """Take today's answers where they differ, or ONLY for these records. A saved case keeps the new one beside the
    recorded one. The rest of the history is listed with the reason."""
    if not why.strip():
        raise SystemExit("accept needs a reason")
    saved, reasons, changed = cases(component), known(component), []
    for path, case in saved.items():
        if (not only or case["id"] in only) and not same(answer := ask(component, case["input"]), right(case)):
            case["now"] = {"answer": answer, "why": why}
            if same(answer, case["answer"]):
                del case["now"]
            changed.append(path)
    fine, more = explained(component, reasons, saved.values()), {}
    for key, given, recorded in records(component):
        if (not only or key in only) and not same(answer := told(recorded, ask(component, given)), recorded):
            pin = agreement(recorded, answer)
            if (key, pin) not in fine:
                more[key] = pin
    # A failed read of the history must leave the saved answers alone.
    for path in changed:
        write(component, saved[path], path.stem)
    if more:
        explain(component, why, more)
    return f"{component.name}: {len(changed)} saved cases and {len(more)} other records"


def explain(component, why, pins):
    """Keep the reason for these differences. PINS has the `agreement` of each record, so any other difference stays open."""
    reasons = known(component)
    reasons.setdefault(why, {}).update(pins)
    (component.folder / "known.json").write_text(json.dumps(reasons, indent=1, ensure_ascii=False) + "\n")


@contextlib.contextmanager
def little_room():
    """Limit the data segment of this process and its children. Keep stricter limits."""
    _root_on_path()
    from build.checks import experiment
    experiment.require()
    before = resource.getrlimit(resource.RLIMIT_DATA)
    resource.setrlimit(resource.RLIMIT_DATA, (min([ROOM, *(n for n in before if n != resource.RLIM_INFINITY)]), before[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_DATA, before)


def unnoticed(component, also=()):
    """How many deliberate changes there are, and those that no saved case notices."""
    saved = list(cases(component).values())
    if not saved or any(not same(ask(component, c["input"]), right(c)) for c in saved):
        raise SystemExit(f"{component.name}: need matching saved cases before testing deliberate changes")
    every = list(changes(component, saved, also))
    if untested := set(also) - {change.function.__qualname__ for change in every}:
        raise SystemExit(f"{component.name}: no deliberate changes for --also {', '.join(sorted(untested))}. Check the function names")
    return len(every), [change for change in every if not notices(component, saved, change)]


@little_room()
def tests_that_notice(files, missed, jobs=12, unchanged=None):
    """The changes among MISSED that each test of FILES (FILE, or FILE::Class.test) notices. A changed module is shown to
    the tests' own sandbox (bwrap), so the checkout stays as it is. A test that fails on a change has noticed it, and so has
    one that hangs or no longer gets to run. UNCHANGED holds which tests ran on the unchanged code and how long they may
    take, for calls that belong together: each file then runs there once."""
    _root_on_path()
    from build.checks import test_costs
    test_costs.stay_here()
    files, unchanged = list(dict.fromkeys(files)), {} if unchanged is None else unchanged

    def trial(test, change=None, source=None, limit=300):
        """The exit status, how each finished test ended, and the seconds."""
        file, _, one = test.partition("::")
        top, here, module = test_costs._module_for(ROOT / file)
        with tempfile.TemporaryDirectory() as folder:
            show = []
            if change:
                Path(folder, "changed.py").write_text(source)
                show = ["--ro-bind", folder + "/changed.py", str(change.file)]
            began = time.monotonic()
            done = subprocess.run(
                ["bwrap", "--dev-bind", "/", "/", "--ro-bind", str(ROOT), str(ROOT), *show, "--chdir", str(ROOT),
                 "--unshare-pid", "--proc", "/proc", "--die-with-parent",  # whatever a trial started ends with it
                 "timeout", str(limit), sys.executable, "-B", str(ROOT / "build/checks/unittest_evidence.py"),
                 folder + "/results.json", f"{module}.{one}".rstrip(".")],
                env={**os.environ, **test_costs.tests_own(folder + "/own"), "TEST_COST": "tool", "JVMCONTRACT_TEST_TIER": "tool",
                     "ITL_TESTS_LEFT_OUT": "", "ITL_TESTS_ONLY": "", "VERIFY_MACHINE_CONFIG": "", "ITL_ORIGINALS_OFF": "1", "PYTHONPATH": f"{top}{os.pathsep}{here}"},
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace")
            events = Path(folder, "events.jsonl")
            if not events.is_file():
                raise SystemExit(f"{file}: its tests could not be started: {done.stderr[-300:]}")
            ended = [row["end"] for row in map(json.loads, events.read_text().splitlines()) if "end" in row]
        return done.returncode, {case["name"].removeprefix(module + "."): case["status"] for case in ended}, time.monotonic() - began

    def trials():
        for change in missed:
            source = change.module()  # rendered on this one thread, because it edits a shared syntax tree for a moment
            for file in files:
                yield file, change, source

    with ThreadPoolExecutor(jobs) as pool:
        new = [file for file in files if file not in unchanged]
        for file, (failed, ended, took) in zip(new, pool.map(trial, new)):
            ran = {name for name, status in ended.items() if status != "skipped"}
            if failed or not ran:
                raise SystemExit(f"{file}: its tests must run and pass on the unchanged code")
            unchanged[file] = ran, 10 + 10 * took
        found = {(file, name): [] for file in files for name in unchanged[file][0]}
        after = pool.map(lambda some: (*some[:2], trial(*some, unchanged[some[0]][1])), trials(), buffersize=jobs * 2)
        for file, change, (failed, ended, _) in after:
            if failed:
                ran = unchanged[file][0]
                for name in ran - {name for name, status in ended.items() if status in ("passed", "skipped")} or ran:
                    found[file, name].append(change)
    return found


def only_these(tests, kept, missed):
    """The changes among MISSED that each of TESTS notices and none of the tests KEPT."""
    unchanged = {}  # for this comparison alone

    def named(files):  # after a run on the unchanged code. A class and one of its tests can be named, and a path in two ways
        return {((ROOT / path.partition("::")[0]).resolve(), name) for path, name in tests_that_notice(files, [], unchanged=unchanged)}

    if both := named(tests) & named(kept):
        raise SystemExit(f"{min(name for _, name in both)} is named both as a test to remove and as one to keep")
    found = tests_that_notice(tests, missed, unchanged=unchanged)
    left = {id(change): change for some in found.values() for change in some}
    for file in kept:  # one after another, each only on what is left: name the quick ones first
        if not left:
            break
        for change in [change for some in tests_that_notice([file], list(left.values()), unchanged=unchanged).values() for change in some]:
            left.pop(id(change), None)
    return {test: [change for change in some if id(change) in left] for test, some in found.items()}


def test_names(text):
    return {f"{c.name}.{f.name}" for c in ast.walk(ast.parse(text)) if isinstance(c, ast.ClassDef)
            for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name.startswith("test")}


def review(base):
    """What changed since BASE that a reviewer should look at, worked out afresh each time."""
    _root_on_path()
    from build.checks import test_costs

    lines, _ = run()  # Adds the component code directories to the import path.
    import git_objects

    def jj(*args):
        return subprocess.run(["jj", "--ignore-working-copy", *args], cwd=ROOT, capture_output=True, text=True)

    # Resolve jj names (including @-) once. A failed git show used to look like a newly added file.
    changed = test_costs.changed_paths(ROOT, base)
    revisions = jj("log", "-r", base, "--no-graph", "-T", 'commit_id ++ "\n"').stdout.split()
    if len(revisions) != 1:
        raise SystemExit(f"review needs one base revision, got {base}")
    revision, = revisions
    files = [p for p in changed if re.fullmatch(r"replays/[^/]+/.*\.json", p) or re.search(r"(^|/)test_[^/]+\.py$", p)]
    records = [p for p in changed if re.fullmatch(r"llm-dlc/regressions/esc-[a-f0-9]{32}\.json", p)]
    prior_files = git_objects.tree_files(ROOT, jj, [(revision, name) for name in files + records])
    linked = guards()
    for path in records:
        if old := prior_files[revision, path]:
            record = json.loads(old)
            for ref in record.get("guards", []):
                linked[ROOT / ref["selector"]].append(record["id"])
    for file in files:
        here, before = ROOT / file, prior_files[revision, file]
        if file.endswith(".json"):
            if here in linked:
                lines.append(f"linked guard, {file}  {' '.join(sorted(set(linked[here])))}")
            if not here.is_file():
                lines.append(f"replay removed, {file}")
                continue
            case = json.loads(here.read_bytes())
            prior = json.loads(before) if before is not None else {}
            if here.name == "known.json":
                for why in sorted(set(case) | set(prior)):
                    if case.get(why) != prior.get(why):
                        lines.append(f"history exceptions changed, {file} ({len(case.get(why, ()))} records now): {why}")
            elif "why" in case and (prior.get("why"), prior.get("answer")) != (case["why"], case["answer"]):
                lines.append(f"made up, no record confirms the answer, {file}: {case['why']}")
            elif not same(prior.get("now"), case.get("now")):
                if "now" in case:
                    lines += [f"another answer is right, {file}: {'; '.join(difference(case['answer'], right(case))[:3])}", f"  why: {case['now']['why']}"]
                else:
                    lines.append(f"returned to recorded answer, {file}")
            if "answer" in prior and "answer" in case and not same(prior["answer"], case["answer"]):
                lines.append(f"recorded answer changed, {file}")
        elif before is not None:
            if gone := test_names(before) - (test_names(here.read_text()) if here.is_file() else set()):
                lines.append(f"tests removed or renamed, {file}: {', '.join(sorted(gone))}")
    return lines


@contextlib.contextmanager
def code_of(revision):
    """The tools as they were at REVISION, in a folder of their own."""
    with tempfile.TemporaryDirectory() as folder:
        # Some adapters also load helpers, the result schema or the viewer's policy by checkout-relative path. Older revisions can predate them.
        # Once the engine or a tool has moved, its old names lead to the new place, and both come along. Import no helper for that:
        # the adapters would then find today's module in place of the requested one.
        there = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "--name-only", revision, "--", "factory", "build", "planning/briefs", "planning/intake", "engine/python", "core/engine/python", "core/orchestration", "lib/python",
                                "projects/java-proof-workflow/workloads",
                                "examples/schema/result.schema.json", "llm-dlc/site/policy.json"],
                               capture_output=True, check=True, text=True)
        packed = subprocess.run(["git", "-C", str(ROOT), "archive", revision, "--", *CODE, *there.stdout.split(), ":(glob)verification/*.py"],
                                capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", folder], input=packed.stdout, check=True)
        under_todays_names(Path(folder))
        yield Path(folder)


def under_todays_names(code):
    """A component asks for a module where it lies today. In an older checkout it still lay in the flat folder."""
    tools = code / "llm-dlc/tools"
    # These rules also changed names. Keep both decisions from the requested revision.
    renamed = {"factory/rules/landings.py": "writer_projections", "factory/rules/reviews.py": "writer_review_inputs"}
    reader = "factory/rules/files.py"    # since its move the code is at the second place, and the first holds only the old name
    code_of_reader = moved if (moved := ROOT / "build/landing/rules/files.py").is_file() else ROOT / reader
    for path in [ROOT / "llm-dlc/tools/factory/__init__.py", *(ROOT / "factory").glob("*/*.py")]:
        relative = path.relative_to(ROOT)
        new = code / relative
        old = renamed.get(relative.as_posix(), path.stem)
        # The recorded-input reader belongs to the case, just like component.py.
        adapter = path.name == "__init__.py" or relative.as_posix() == reader
        if path.parent.name != "commands" and not new.exists() and (adapter or (tools / f"{old}.py").is_file()):
            new.parent.mkdir(parents=True, exist_ok=True)
            new.write_text((code_of_reader if relative.as_posix() == reader else path).read_text() if adapter else f"import sys\n\nimport {old}\n\nsys.modules[__name__] = {old}\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="ask every saved case")
    p.add_argument("components", nargs="*")
    p.add_argument("--history", action="store_true", help="then every record on this machine")
    p.add_argument("--outcomes", type=Path, metavar="FILE", help="write private saved-case results from this pass")
    p.add_argument("--code", metavar="REV", help="ask the code of another revision: what would the cases have said?")
    p = sub.add_parser("save", help="add the records that the saved cases don't stand for yet, or the one that showed a defect")
    p.add_argument("component")
    p.add_argument("id", nargs="?")
    p.add_argument("--why", help="with ID: what went wrong, or why another answer is right")
    p.add_argument("--answer", type=Path, metavar="FILE", help="with ID: the right answer as JSON (default: today's)")
    p.add_argument("--made-up", type=Path, metavar="FILE", help="requires a case name as ID for this input, which no real run has shown")
    p.add_argument("--again", action="store_true", help="choose all cases afresh, but for those with a reason")
    p = sub.add_parser("accept", help="keep today's answers beside the recorded ones")
    p.add_argument("component")
    p.add_argument("id", nargs="*", help="only these records")
    p.add_argument("--why", required=True)
    p = sub.add_parser("break", help="change the code on purpose and list the changes that nobody notices")
    p.add_argument("component")
    p.add_argument("--tests", nargs="+", default=[], metavar="FILE[::Class.test]",
                   help="what do these tests notice that the cases miss?")
    p.add_argument("--kept", nargs="+", default=[], metavar="FILE[::Class.test]", help="with --tests: and that these tests miss too")
    p.add_argument("--also", nargs="+", default=[], metavar="FUNCTION",
                   help="also change these functions of the watched modules, which the cases don't go through")
    p = sub.add_parser("review", help="what a reviewer should look at")
    p.add_argument("--from", dest="base", required=True, metavar="REV")
    a = parser.parse_args(argv)
    if a.command == "save" and a.made_up and not a.id:
        parser.error("save --made-up needs a case name")
    if a.command == "break" and a.kept and not a.tests:
        parser.error("--kept requires --tests")
    if a.command == "break" or a.command == "save" and not a.id:
        _root_on_path()
        from build.checks import experiment
        if argv is None and not experiment.bounded():
            experiment.launch([sys.executable, "-B", str(ROOT / "lib/tools/replay.py"), *sys.argv[1:]])
        experiment.require()
    if a.command == "run":
        with code_of(a.code) if a.code else contextlib.nullcontext(ROOT) as code:
            outcomes = [] if a.outcomes else None
            lines, loaded = run(a.components, code, outcomes=outcomes)
            print("\n".join(lines), flush=True)
            history_state = "not requested" if not a.history else "incomplete"
            if a.history and any(REPLAYS.glob("*/component.py")):
                began, names = time.perf_counter(), a.components or [path.parent.name for path in sorted(REPLAYS.glob("*/component.py"))]
                history_state = "complete"
                with ProcessPoolExecutor(len(names), multiprocessing.get_context("fork")) as pool:
                    for lines, complete in pool.map(all_of, names, [code] * len(names)):
                        if not complete:
                            history_state = "incomplete"
                        print("\n".join(lines), flush=True)
                if (took := time.perf_counter() - began) > HISTORY_LIMIT:
                    print(f"slow: {took:.0f} s for all history")
        if a.outcomes:
            _root_on_path()
            from build.checks.run_evidence import save as store
            store(a.outcomes, dict(schema="saved-replays/v1", complete=loaded, history=history_state, cases=outcomes))
        return 1 if not loaded else 3 if history_state == "incomplete" else 0  # run_evidence.saved_replays tells them apart
    if a.command == "review":
        print("\n".join(review(a.base)))
        return 0
    component, = components([a.component])
    if component.broken:
        raise SystemExit(f"{component.name}: {component.broken}")
    if a.command == "accept":
        print(accept(component, a.why, set(a.id)))
    elif a.command == "save" and a.id:
        if not (a.why or "").strip():
            parser.error("save ID needs --why")
        answer = json.loads(a.answer.read_bytes()) if a.answer else _TODAY
        print(save_made_up(component, a.id, a.why, json.loads(a.made_up.read_bytes()), answer) if a.made_up else
              save_one(component, a.id, a.why, answer))
    elif a.command == "save":
        print(save(component, a.again))
    else:
        count, missed = unnoticed(component, a.also)
        print(f"{component.name}: the saved cases notice {count - len(missed)} of {count} changes. The saved cases miss changes to these lines:")
        places = defaultdict(list)
        for change in missed:
            places[f"{change.file.name} {change.function.__qualname__}"].append(change.line)
        for place, lines in places.items():
            print(f"  {place}: {', '.join(map(str, sorted(set(lines))))}")
        if a.tests:
            found = only_these(a.tests, a.kept, missed)
            for (test, name), some in sorted(found.items()):
                if some:
                    print(f"  {test.partition('::')[0]}::{name} catches {len(some)} additional changes: "
                          + "; ".join(f"{c.file.name}:{c.line} {c.what}" for c in some[:5]))
            idle = sorted(key for key, some in found.items() if not some)
            print(f"  {len(idle)} tests catch no additional changes in this comparison: "
                  + ", ".join(f"{test.partition('::')[0]}::{name}" for test, name in idle))
    return 0


if __name__ == "__main__":
    sys.exit(main())
