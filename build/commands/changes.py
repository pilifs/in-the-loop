"""Commits, and what became of them."""
import json
import shlex
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from .areas import ROOT, Said, load, tool
from ..libs import pair_replay, person
from ..libs.refs import LINE, PLACES
from .run import CHANGE, LATER, NO, START, WRONG, Answer, Refused, command
from .words import cut, when
from . import tests


def git(*words) -> str | None:
    """What Git says, or None when it says no."""
    asked = load("git_objects").git(ROOT, "--no-replace-objects", *words, data=b"")
    return asked.stdout.decode(errors="replace").strip() if asked.returncode == 0 else None


def commit(revision: str) -> dict | None:
    sha = git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{revision}^{{commit}}")
    if not sha:
        return None
    details = git("log", "-1", "--no-show-signature", "--format=%cI%n%s", sha)
    if not details:
        raise Refused(f"cannot read commit {sha}")
    made, _, summary = details.partition("\n")
    return {"commit": sha, "summary": summary, "made": made,
            "on": {name: git("merge-base", "--is-ancestor", sha, ref) is not None for name, ref in PLACES if git("rev-parse", "--verify", "--quiet", ref)}}


def line() -> dict:
    """The last landing, and the service that does what follows from one."""
    writer = load("factory.landing.commit_writer").Authority(ROOT)
    service = load("factory.landing.writer_maintenance").health(writer) if git("rev-parse", "--verify", "--quiet", LINE) else {}
    return {"last": commit(LINE) or commit("HEAD"), "maintenance": {k: service.get(k) for k in ("state", "operation", "restart", "verdict")}}


def said_line(data: dict) -> list[str]:
    last, service = data["last"], data["maintenance"]
    lines = [f"last {last['commit'][:12]} at {when(last['made'])}: {cut(last['summary'], 90)}" if last else "no commit yet"]
    if service["state"]:
        lines.append(f"maintenance is {service['verdict']['says']}")
    return lines


def said(data: dict) -> list[str]:
    on = [name for name, there in data["on"].items() if there]
    lines = [f"{data['commit'][:12]}  {data['summary']}", f"  made {when(data['made'])}, {'on ' + ', '.join(on) if on else 'not landed'}"]
    if data.get("landedAs"):
        lines.append(f"  reviewed {data['commit'][:12]} landed as {data['landedAs'][:12]} by clean replay")
    if "the line" in on:
        states = Counter(d["state"] for d in data["followUp"])
        lines.append("  follow-up work: " + (", ".join(f"{n} {s}" for s, n in states.most_common()) or "none on record"))
        lines += [f"    {d['consumer']} is {d['state']}" for d in data["followUp"] if d["state"] != "done"]
    return lines


@command("change show", replaces=["sync.py writer status --commit"])
def show(revision="HEAD"):
    """Where a commit has landed, and what still follows from it.

    Returns 3 when the follow-up ledger for a commit on the writer line is unavailable.
    """
    data = commit(revision)
    if data is None:
        raise Refused(f"no commit {revision} here. Give a Git commit ID")
    data["followUp"] = []
    if not data["on"].get("the line") and (line_tip := git("rev-parse", "--verify", "--quiet", LINE)):
        authority = load("factory.landing.commit_writer").Authority(ROOT)
        if admitted := pair_replay.resolve(authority, data["commit"], line_tip):
            data["landedAs"] = admitted
            data["on"] = {name: git("merge-base", "--is-ancestor", admitted, ref) is not None
                          for name, ref in PLACES if name in data["on"]}
    if data["on"].get("the line"):
        import sqlite3
        writer = load("factory.landing.commit_writer").Authority(ROOT)
        try:
            with load("factory.landing.writer_ledger").Ledger(writer.directory / "events.sqlite", readonly=True) as ledger:
                for sha in dict.fromkeys((data["commit"], data.get("landedAs", data["commit"]))):
                    data["followUp"].extend(ledger.lookup(commit=sha, deliveries=True,
                                                         include_metrics=not person.in_agent_session()))
        except (sqlite3.Error, ValueError) as exc:
            raise Refused(f"cannot read follow-up work for {data['commit'][:12]} on the line: {exc}", LATER) from None
    return Answer(said(data), data)


@command("change explain")
def explain(path):
    """Show the rules and replacements for a current or proposed repository path.

    Includes inherited directory and area rules. Use change callers PATH to plan a migration.
    Use guide PATH --interface for supported calls, declarations and examples."""
    from ..libs import deprecation

    report = deprecation.explain(ROOT, path)
    lines = deprecation.lines(report)
    if report["ok"] and report.get("tracked"):
        lines.append(f"python3 factory guide {shlex.quote(path)} --interface")
    return Answer(lines, report, code=0 if report["ok"] else NO)


@command("change callers")
def callers(path):
    """Find callers of a repository path and show what the search could miss.

    Use --json for the evidence. Check the remaining compatibility obligations before removal."""
    from ..libs import deprecation

    report = deprecation.callers(ROOT, path)
    return Answer(deprecation.lines(report), report, code=0 if report["ok"] else NO)


RUNNER = tests.RUNNER


def changed() -> list[str]:
    """Uncommitted paths after a commit, excluding changes inherited from merge parents."""
    asked = subprocess.run(["jj", "diff", "--name-only"],
                           cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if asked.returncode:
        raise Refused(asked.stderr.strip()[:300] or "jj can't say what changed")
    return asked.stdout.splitlines()


def changed_since(since: str | None) -> list[str]:
    """The runner's own list. A revision that it can't read is refused in its words."""
    try:
        return load("test_costs").changed_paths(ROOT, since)
    except (SystemExit, OSError, UnicodeError) as no:
        raise Refused(str(no)[:300]) from None


def checks(files: list[str], since: str | None, only: str | None = None) -> dict[str, tuple]:
    """What to ask before a commit. The register of the tests takes a while, and only a changed test can break it.
    Ruff reads only the changed Python files. Clippy builds the workspace of a changed Rust source, unless the tests
    were asked for Python alone. Which files those are is the linter's own rule. The links and the retired names are
    asked for like the script targets `guides` and `retired`."""
    from ..checks import script_targets

    lint = load("build.checks.source_lint")
    from_ = ("--from", since) if since else ()
    about_tests = any(tests.can_hold_tests(f) or "/tests/" in f for f in files)
    python = any(f.endswith((".py", ".pyi")) or f == "ruff.toml" for f in files)
    rust = only != "python" and any(f == lint.CLIPPY or lint.workspace_of(f) for f in files)
    return {"tests": (RUNNER, "run", "--changed", *from_), "guides": script_targets.words("guide-links", since),
            "retired names": script_targets.words("retired-names"),
            **({"lint": ("factory", "lint", *(from_ or ("--changed",)), "--only", "python")} if python else {}),
            **({"clippy": ("factory", "lint", *(from_ or ("--changed",)), "--only", "rust")} if rust else {}),
            **({"test register": (RUNNER, "lint")} if about_tests else {})}


def said_check(name: str, run: Said, *, with_draw=True) -> list[str]:
    word = "STOP" if run.code else "ok  "
    if name == "tests" and (stop := tests.quick_stop(run)):
        return [f"{word}  {stop[0]}", *stop[1:]]
    if name == "tests" and "guards of earlier defects: not compared," in run.text:
        # Keep the runner's exception out of the summary, even if it contains words such as "differ".
        text = "\n".join(s for s in run.text.splitlines() if not s.startswith("guards of earlier defects: not compared,"))
        run = Said(run.code, text, run.log)
    if name == "tests" and tests.account(run.text):
        first, *rest = tests.said(run, 0, failures_first=True, with_draw=with_draw)
        return [f"{word}  {first.partition(' (')[0]}", *rest]
    if name == "tests":
        run = tests.diagnostic(run)
    return [f"{word}  {name}", *(run.end(5) if run.code else [])]


@command("change check", replaces=["test_costs.py run --changed", "doc_links.py --changed", "retired.py check", "test_costs.py lint"])
def check(*, from_: "REV" = None, quick_only=False, no_slow_exceptions=False,
          python_jobs: "N" = None, only: "python" = None):
    """Check quick tests, links, deprecations, retired names, Ruff, Clippy and the test register.

    Compare direct uses and new files with the parent or --from REV. See change explain PATH
    for replacements and --json for the check alongside related defects.
    Lost timings or an uncertain edit that could expand the quick selection stop the tests before launch.
    Use --full or --json on the original call for all affected timing names and discovery gaps.
    Quick-only assignments require preview and --quick-only on the actual Python draw.
    Keep --python-jobs N at both steps to limit Python test workers. --only python leaves Rust checks
    separate. Neither option limits the other checks or removes the runner's replay obligations.
    Add --no-slow-exceptions to check even the three automatic suites. A refusal
    stops the tests and bundled replays. The independent checks still report their own results.
    Check the original log for any refused draw and filter counts. Never redraw to recover them.
    Cases selected for remeasurement are identified separately from the results of test attempts.
    Guard comparison results appear beside the test verdict. A missing comparison leaves
    execution unknown. These results are advisory and do not change the exit code."""
    from ..libs import deprecation

    # A clean merge can have no resolutions and still bring in tests from both parents.
    # Use the runner's selection, which also includes both sides of a rename.
    flags = tests.quick_flags(quick_only, no_slow_exceptions, python_jobs, only)
    files = changed_since(from_)
    if not files:
        raise Refused("nothing has changed")
    asked = checks(files, from_, only)
    asked["tests"] += flags
    with ThreadPoolExecutor(len(asked) + 1) as side_by_side:
        policy = side_by_side.submit(deprecation.local, ROOT, from_)
        done = dict(zip(asked, side_by_side.map(lambda words: tool(*words), asked.values())))
    stop = [name for name, run in done.items() if run.code]
    # Leave the draw until the failure details and guard notices are in place.
    lines = [line for name, run in done.items() for line in said_check(name, run, with_draw=False)]
    data = {name: {"exit": run.code, "log": str(run.log)} for name, run in done.items()}
    decision = data["deprecations"] = policy.result()
    if not decision["ok"]:
        stop.append("deprecations")
        # Keep both stops visible even when the test report fills the short answer.
        lines[1:1] = deprecation.lines(decision)
    else:
        lines.extend(deprecation.lines(decision))
    tests.requested_limits(lines, data["tests"], python_jobs, only)
    report = tests.account(done["tests"].text)
    details = tests.keep_refusal(done["tests"], data["tests"])
    for key in ("replaySummary", "selectedForRemeasurement", "quickOmissions"):
        if key in report:
            data["tests"][key] = report[key]
    lessons, evidence = tests.handoff(files, from_, done["tests"].text)
    if evidence:
        data["tests"].update(evidence)
        if notice := tests.guard_notice(evidence):
            lines[0] += " · " + notice
    if not done["tests"].code and (run := tests.saved_run(done["tests"].text, report)):
        data["tests"]["run"] = run
        if not evidence.get("run"):
            lines[0] += f" · run {run}"
    return Answer(tests.show_draw([*lines, *lessons], report), data, code=NO if stop else 0,
                  details=details,
                  next="test add FILE ..." if stop == ["test register"] else "" if stop or only else "change commit -m SUMMARY -m PARAGRAPH")


def receipt_of(run: Said) -> dict:
    """The writer's receipt, which its tools print last."""
    last = next((row for row in reversed(run.text.splitlines()) if row.startswith("{")), "{}")
    try:
        return json.loads(last)
    except json.JSONDecodeError:
        return {}


def integrity(receipt: dict) -> dict:
    """Previews and preparations report directly. Admissions carry the check in their evidence."""
    return receipt.get("integrity") or (receipt.get("evidence") or {}).get("integrity") or {}


def migration_notes(receipt: dict) -> list[str]:
    """Use the writer's comparison even when the checkout has since moved."""
    report = receipt.get("deprecations") or (receipt.get("evidence") or {}).get("deprecations")
    if report and (not report["ok"] or report["findings"] or report["gaps"]):
        from ..libs import deprecation

        return deprecation.lines(report)
    return []


def writer_failure(done: Said, receipt: dict) -> list[str]:
    notes = migration_notes(receipt)
    if notes and receipt.get("state") == "blocked":
        # The receipt's last line would just repeat the comparison as truncated JSON.
        return [*notes, f"  all it said: {done.log}"]
    return [*done.end(), *notes]


def said_commit(receipt: dict, summary: str, left: list[str] | None) -> list[str]:
    state = {"prepared": "prepared, waits for its landing"}.get(receipt.get("state"), receipt.get("state"))
    errors = integrity(receipt).get("errors")
    remaining = "unknown" if left is None else (", ".join(left[:6]) or "nothing") + (f" and {len(left) - 6} more" if len(left) > 6 else "")
    return [f"{(receipt.get('candidate') or receipt.get('commit') or '')[:12]}  {summary}", f"  {state}" + (f", {errors} error(s)" if errors is not None else ""),
            f"  submission: {receipt.get('submission')}", f"  left uncommitted: {remaining}"]


@command("change commit", CHANGE, replaces=["sync.py commit"])
def commit_change(*, m: "TEXT" = (), only: "PATH" = ()):
    """Commit your files, after `change check`.

    The first -m is the summary: what the commit does, as an order, in at most 72 characters. Each further -m is a
    paragraph for a reader who did not see the conversation: what changed, why, and how it was verified. With --only the
    commit takes these whole files and leaves the rest, which a checkout shared with other sessions needs."""
    if not m:
        raise Refused("say what changed: -m SUMMARY -m PARAGRAPH", WRONG)
    done = tool("llm-dlc/tools/sync.py", "commit", *(["--only", *only] if only else []), *(word for text in m for word in ("-m", text)))
    receipt = receipt_of(done)
    warns = lambda line: line.lstrip().startswith("run records NOT archived")
    missed = [line for line in done.text.splitlines() if warns(line)][:1]  # it can't wait for the log
    kept = {"notArchived": missed[0]} if missed else {}
    if done.code or not receipt.get("state"):
        made = receipt.get("state") in ("prepared", "accepted", "satisfied")  # but a named file was held back
        why = "committed, but not every file you named" if made else "not committed" if done.code else "no writer receipt, check the history before retrying"
        return Answer([f"{why} (exit {done.code})", *missed, *(line for line in writer_failure(done, receipt) if not warns(line))],
                      {**receipt, "exit": done.code, "log": str(done.log), **kept}, code=NO)
    # The writer already answered. A second look at the workspace cannot undo that result.
    view = receipt.get("workspaceView") or {}
    left, warning = None, ""
    if view.get("state") == "pending":
        warning = f"workspace refresh pending: {view.get('reason') or 'check its status'}"
    else:
        try:
            left = changed()
        except (Refused, OSError, UnicodeError) as exc:
            warning = f"cannot list remaining edits: {exc}"
    lines = said_commit(receipt, m[0], left)
    if others := receipt.get("mergeInProgress"):
        lines.append(f"  a merge is in progress: the other side ({' '.join(p[:12] for p in others)}) stays out. Commit the whole merge without --only")
    if warning:
        lines.append(f"  {warning}")
    return Answer(lines + missed + migration_notes(receipt), {**receipt, "left": left, **({"leftProblem": warning} if warning else {}), **kept})


def said_landing(receipt: dict) -> list[str]:
    checked = integrity(receipt)
    incoming, onto = (receipt.get("incoming") or receipt.get("candidate") or "")[:12], (receipt.get("before") or "")[:12]
    return [f"{incoming}  {receipt['state']}" + (f", onto {onto}" if onto else ""),
            f"  {checked.get('commits', '?')} commits, {checked.get('errors', '?')} errors, integrity {checked.get('status', 'not checked')}"]


def guard_stop(receipt: dict) -> list[str]:
    """Why a planned revision does not land as it is, although the writer would take it. The watcher needs a clean guard check, and
    the writer only reports that check as advice. So a check that is missing or could not finish is no yes either."""
    if receipt.get("state") != "planned" or integrity(receipt).get("status") == "already-reachable":
        return []
    advice = receipt.get("guardAdvice") or {}
    issues, errors, whole = advice.get("issues") or [], advice.get("errors"), advice.get("history") == "checked"
    if advice.get("state") == "clean" and whole and not issues and errors == 0:
        return []
    found = advice.get("state") == "issues"
    lines = ["the guard check of the merged tree " + (f"found {errors} error(s)" if found else "could not finish, so nobody knows its result")]
    if problem := advice.get("strategyIssue"):
        lines.append(f"  {problem} They are in llm-dlc/regressions/strategies, and a moved rule needs its new place there")
    lines += [f"  {row.get('escape')}  {row.get('selector')}  {row.get('reason')}" for row in issues]
    if found and not whole:
        lines.append("  the records from before could not be compared")
    return [*lines, "  the writer alone would take it, the watcher does not"]


def landing(revision: str, *words, **how) -> Answer:
    done = tool("llm-dlc/tools/sync.py", "writer", "land-candidate", revision, *words, **how)
    receipt = receipt_of(done)
    if done.code or not receipt.get("state"):
        why = f"{revision} does not land as it is" if done.code else "no writer receipt, check the line before retrying"
        return Answer([f"{why} (exit {done.code})", *writer_failure(done, receipt)],
                      {**receipt, "exit": done.code, "log": str(done.log)}, code=NO)
    lines = said_landing(receipt)
    if source := receipt.get("pairReplay"):
        lines.append(f"  reviewed {source['original']} landed as {receipt['after']} by clean replay")
    view = receipt.get("workspaceView") or {}
    if view.get("state") == "pending":
        lines.append(f"  workspace refresh pending: {view.get('reason') or 'check its status'}")
    if stop := guard_stop(receipt):
        lines = [f"{revision} does not land as it is: {stop[0]}", *stop[1:], *lines]
    return Answer(lines + migration_notes(receipt), receipt, code=NO if stop else 0)


@command("change preview", replaces=["sync.py writer land-candidate REV --dry-run"])
def preview(revision):
    """What landing a prepared revision would do. Nothing is landed.

    It names conflicts, deprecations, integrity errors and a guard check that isn't clean. Each of them ends with an
    error. The checkout that lands is asked, also from a private workspace."""
    return landing(revision, "--dry-run", root=load("factory.briefs.queue_state").watcher_root(ROOT))


@command("change land", START, replaces=["sync.py writer land-candidate"])
def land(revision):
    """Land a prepared revision on the line. The watcher does this when the user has asked for it.

    A conflict in the sources is kept in a workspace of its own, for the watcher to resolve. Look at `change preview`
    first."""
    return landing(revision, "--prepare-on-conflict", slow=True)


@command("workspace fix", CHANGE, replaces=["unstale.py"])
def fix():
    """Put a stale workspace right, and keep the edits in it.

    Read the files it restored before you go on."""
    done = tool("llm-dlc/tools/unstale.py")
    return Answer(done.text.strip().splitlines() or ["nothing to do"], {"exit": done.code, "log": str(done.log)}, code=NO if done.code else 0)
