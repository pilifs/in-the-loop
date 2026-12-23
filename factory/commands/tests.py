"""Tests."""
import json
import time

from ..areas import Said, tool
from ..run import CHANGE, NO, START, WRONG, Answer, Refused, command

RUNNER = "lib/tools/test_costs.py"


def account(text: str) -> dict:
    """The runner's own account of a run, which it prints as data."""
    line = next((row for row in reversed(text.splitlines()) if row.startswith("ITL test evidence ")), None)
    return json.loads(line.partition("evidence ")[2]) if line else {}


def said(run: Said, seconds: float) -> list[str]:
    rows, data = run.text.strip().splitlines(), account(run.text)
    if not data:
        return [f"the tests did not run to their end (exit {run.code}, {seconds:.0f} s)", *run.end()]
    total = rows[-1].partition(" tier: ")[2] or rows[-1]
    lines = [f"tests: {total.partition(';')[0]} ({seconds:.0f} s)"]
    for suite in data["suites"]:
        first = suite.get("firstFailure") or {}
        lines.append(f"  {'failed' if suite['state'] == 'failed/incomplete' else 'failed once, passed again'}: {suite['target']}")
        names = first.get("names") or []
        lines += [*(f"    {name}" for name in names[:3]), *([f"    and {len(names) - 3} more"] if len(names) > 3 else [])]
        if first.get("log"):
            lines.append(f"    log: ~/.local/state/in-the-loop/test-runs/{data['run']}/{first['log']}")
    differs = [row for row in rows if " differ" in row and "for a known reason" not in row]
    return [*lines, *(f"  {row[:300]}" for row in differs[:5]), *([] if "incomplete" not in rows[-1] else [f"  {rows[-1]}"])]


@command("test run", START, replaces=["test_costs.py run --changed"])
def run_tests(*, from_: "REV" = None, slow=False):
    """The quick tests that a change reaches.

    The change is what isn't committed yet, or with --from REV everything since REV. --slow adds the tests that take
    longer and the whole recorded history. Run it once with --from BASE --slow when finished work is ready to land."""
    began = time.monotonic()
    done = tool(RUNNER, "run", "--changed", *(["--from", from_] if from_ else []), *(["--slow"] if slow else []), slow=True)
    return Answer(said(done, time.monotonic() - began), {"exit": done.code, "log": str(done.log), **account(done.text)}, code=NO if done.code else 0)


@command("test add", CHANGE, replaces=["test_costs.py estimate", "test_costs.py tag"])
def add(*files: "FILE"):
    """Enter new, renamed or changed tests in the register, with their cost."""
    if wrong := [f for f in files if not f.rsplit("/", 1)[-1].startswith("test_")] or not files:
        raise Refused(f"not a test file: {', '.join(wrong)}" if files else "give the test files", WRONG)
    estimated = tool(RUNNER, "estimate")
    tagged = tool(RUNNER, "tag", *files) if not estimated.code else estimated
    if tagged.code:
        return Answer(["the register was not updated", *tagged.end()], {"exit": tagged.code, "log": str(tagged.log)}, code=NO)
    return Answer([f"registered: {', '.join(files)}", *(f"  {row}" for row in tagged.text.splitlines()[:10])], {"files": files}, next="factory change check")
