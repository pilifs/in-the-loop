"""What a step did besides exiting: which tests executed, and where that was read.

An exit code says a command ended as its job expected. It does not say a test ran: on 2026-11-26 a setup job
passed, 8 of 8 steps, and three of its builds had stopped at a test compile, because the script around them
exited 0 whatever the build did (VF-070, item 11). A step that *promises* tests (`promises.tests` in a job of the
second format) is therefore held to evidence of them, read here:

  - from JUnit XML reports, when the step says where they are (`reports`, as globs): what Gradle, Maven's
    surefire and most other runners write, with every test's name and how it ended;
  - else from the step's log: the summary lines of this repository's own test runner, cargo, unittest, pytest,
    Maven and Gradle.

`tests(...)` gives the record a result keeps: the source read, the suites, how many tests executed, failed by
assertion, ended in an error and were skipped, and the names of the ones that did not pass. `kept(...)` says
whether that keeps the promise. A compile-only step promises nothing and is not looked at. A step that expects
named tests to fail (a regression test on the revision before its fix) keeps its promise when exactly those
failed, in a test: a build that broke before any test ran has not shown the failure it was to show.

A test that a task set aside because it can't run without a network (jobs/network_tests.py) counts neither as run nor
as failed. The record names it, with what it lacked.

Standard library only.
"""
from __future__ import annotations

import json
import glob
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/
sys.path.insert(0, str(CHECKOUT / "jobs"))
import network_tests  # noqa: E402

# A step's log, when no report says more: (source, pattern); each match is one suite or one run.
RUNNER = "this repository's test runner"
LOG_SUMMARIES = [
    # `lib/tools/test_costs.py run` gives each Python test file one line with unittest's own two (`ok   FILE: Ran 22
    # tests in 1.2s, OK`), and prints a file's whole output only when it failed. It is read first, so that a failed
    # file's own summary below its line is not counted a second time; the Rust binaries of the same run are then not
    # added, which counts too few and never too many. Until 2026-12-04 no pattern read these lines, and a step that
    # ran 880 tests through the runner was held to have run none (VF-104).
    (RUNNER, re.compile(r"^(?P<mark>ok  |FAIL|FLAKY) (?P<file>\S+): Ran (?P<run>\d+) tests? in [\d.]+s(?:, (?:OK|FAILED)(?: \((?P<detail>[^)]*)\))?)?", re.M)),
    ("cargo test", re.compile(r"^test result: (?:ok|FAILED)\. (?P<passed>\d+) passed; (?P<failed>\d+) failed; (?P<skipped>\d+) ignored", re.M)),
    ("unittest", re.compile(r"^Ran (?P<run>\d+) tests? in [\d.]+s\s*\n\s*\n(?:OK|FAILED)(?: \((?P<detail>[^)]*)\))?", re.M)),
    ("pytest", re.compile(r"^=+ (?P<pytest>[^=\n]*\b(?:passed|failed|errors?)\b[^=\n]*) in [\d.]+s[^=\n]*=+\s*$", re.M)),
    ("maven surefire", re.compile(r"^(?:\[\w+\]\s+)?Tests run: (?P<run>\d+), Failures: (?P<failed>\d+), Errors: (?P<errors>\d+), Skipped: (?P<skipped>\d+)\s*$", re.M)),
    ("gradle", re.compile(r"^(?P<run>\d+) tests completed(?:, (?P<failed>\d+) failed)?(?:, (?P<skipped>\d+) skipped)?", re.M)),
]


def _count(text: str, word: str) -> int:
    m = re.search(rf"(\d+) {word}", text)
    return int(m[1]) if m else 0


def started(log: Path) -> float:
    """When a step starts, in the time that its file system gives to files, which lags behind the clock. The step's LOG, still
    empty, is touched until its time moves on. Every file from before is older than the answer then, and no later one is."""
    log.touch()
    before = log.stat().st_mtime
    for n in range(12):       # four seconds in all, because the coarsest file systems count in two
        time.sleep(.001 * 2 ** n)
        log.touch()
        if (now := log.stat().st_mtime) > before:
            return now
    raise OSError(f"the time of new files in {log.parent} doesn't move on, so the step's own reports can't be told from older ones")


def from_reports(root: Path, patterns: list[str], since: float | None = None, population=None, *, set_aside=()) -> dict | None:
    """The tests that JUnit XML reports record, or None when no file matches. A report that cannot be read is
    counted as one, and named: a damaged report is not evidence of nothing. With `since`, only reports written
    from that time on: what was there before the step began is not what it ran."""
    files = sorted({p for pattern in patterns for p in glob.glob(str(Path(root) / pattern), recursive=True)})
    older = [p for p in files if since is not None and Path(p).stat().st_mtime < since]
    files = [p for p in files if p not in older]
    if not files:
        return None
    candidates = []
    record = {"source": "junit-xml", "reports": len(files), "suites": [], "executed": 0, "failed": 0, "errors": 0,
              "skipped": 0, "failing": [], "erroring": [], "unreadable": []}
    for name in files:
        if population is not None and not Path(name).resolve().is_relative_to(Path(root).resolve()):
            record["unreadable"].append(f"{Path(name).name}: report outside the named task's directory")
            continue
        try:
            top = ET.parse(name).getroot()
        except (ET.ParseError, OSError) as e:
            record["unreadable"].append(f"{Path(name).name}: {e}")
            continue
        for suite in top.iter("testsuite"):
            cases = list(suite.findall("testcase"))
            skipped = sum(1 for c in cases if c.find("skipped") is not None)
            record["suites"].append(suite.get("name") or Path(name).stem)
            record["executed"] += len(cases) - skipped
            record["skipped"] += skipped
            for case in cases:
                label = f"{case.get('classname')}.{case.get('name')}" if case.get("classname") else str(case.get("name"))
                if label in set_aside:
                    candidates.append(case)
                if population is not None and label in population:
                    outcome = next((s for s in ("skipped", "failure", "error") if case.find(s) is not None), "passed")
                    entry = {"test":label, "outcome":outcome, "report":str(Path(name).relative_to(root))}
                    if outcome == "skipped":
                        entry["reason"] = case.find("skipped").get("message") or case.findtext("skipped") or "no reason reported"
                    record.setdefault("population", []).append(entry)
                if case.find("failure") is not None:
                    record["failed"] += 1
                    record["failing"].append(label)
                elif case.find("error") is not None:
                    record["errors"] += 1
                    record["erroring"].append(label)
    if candidates:
        exclude_network_failures(record, candidates)
    record["suites"] = sorted(set(record["suites"]))[:50]
    return record


def runner_attempts(text: str) -> dict | None:
    starts = re.findall(r"^ITL test run ([0-9a-f]{32})$", text, re.M)
    if not starts:
        return None
    result = dict(
        source=f"log: {RUNNER}",
        executed=0,
        skipped=0,
        failed=0,
        errors=0,
        suites=[],
        runs=0,
        files=0,
        failing=[],
        erroring=[],
        unreadable=[],
        attempts=[],
    )
    seen = set()
    files = set()
    target_runs = 0
    for line in re.findall(r"^ITL test evidence (.*)$", text, re.M):
        try:
            doc = json.loads(line)
            if (
                doc["schema"] not in ("test-evidence/v1", "test-evidence/v2")
                or doc["run"] not in starts
                or doc["run"] in seen
            ):
                raise ValueError("unexpected or duplicate run identity")
            seen.add(doc["run"])
            if doc["schema"] == "test-evidence/v2":
                clean = doc["clean"]
                if any(type(clean[k]) is not int or clean[k] < 0 for k in ("targets", "executed", "skipped")):
                    raise ValueError("invalid clean target counts")
                if clean["targets"] == 0 and (clean["executed"] or clean["skipped"]):
                    raise ValueError("counts without an observed target")
                target_runs += clean["targets"] + len(doc["suites"])
                result["executed"] += clean["executed"]
                result["skipped"] += clean["skipped"]
                result.setdefault("runRecords", []).append(
                    {"id": doc["run"], "targetCount": clean["targets"] + len(doc["suites"])}
                )
            else:
                target_runs += len(doc["suites"])
            targets = set()
            for suite in doc["suites"]:
                state = suite["state"]
                if suite["target"] in targets or state not in ("clean-pass", "verified-retry", "failed/incomplete"):
                    raise ValueError("invalid or repeated suite")
                targets.add(suite["target"])
                if (
                    state == "failed/incomplete"
                    and doc["outcome"] != "failed/incomplete"
                    or state == "verified-retry"
                    and (doc["outcome"] == "clean-pass" or not suite.get("firstFailure"))
                    or state != "failed/incomplete"
                    and (suite["failed"] or suite["errors"])
                ):
                    raise ValueError("suite contradicts its completion")
                if not isinstance(suite["target"], str) or any(
                    type(suite[k]) is not int or suite[k] < 0 for k in ("executed", "failed", "errors", "skipped")
                ):
                    raise ValueError("invalid suite counts")
                for key in ("executed", "failed", "errors", "skipped"):
                    result[key] += suite[key]
                files.add(suite["target"])
                if first := suite.get("firstFailure"):
                    result["attempts"].append(
                        {
                            "run": doc["run"],
                            "target": suite["target"],
                            "first": first,
                            "outcome": suite["state"],
                            "attempts": suite.get("attempts", []),
                        }
                    )
            if doc["outcome"] not in ("clean-pass", "verified-retry"):
                result["unreadable"].append(f"run {doc['run']} has unresolved failures")
        except (ValueError, KeyError, TypeError):
            result["unreadable"].append("invalid structured runner evidence")
    result.update(suites=sorted(files), files=target_runs, runs=len(seen))
    if seen != set(starts) or len(starts) != len(seen):
        result["unreadable"].append("missing or duplicate test run completion")
    return result


def from_log(log: Path, *, repository_only=False) -> dict | None:
    """The tests a log's summary lines record, or None when it has none. Names are not in a summary: `failing`
    stays empty, and a promise that names tests needs reports."""
    try:
        text = Path(log).read_text(errors="replace")
    except OSError:
        return None
    structured = runner_attempts(text)
    if structured is not None:
        return structured
    for source, pattern in LOG_SUMMARIES:
        if repository_only and source != RUNNER:
            continue
        found = list(pattern.finditer(text))
        if not found:
            continue
        record = {"source": f"log: {source}", "runs": len(found), "suites": [], "executed": 0, "failed": 0, "errors": 0,
                  "skipped": 0, "failing": [], "erroring": [], "unreadable": []}
        if source == RUNNER:
            record["files"] = len({m["file"] for m in found})
        for m in found:
            g = m.groupdict()
            if g.get("pytest") is not None:
                failed, errors, skipped = _count(g["pytest"], "failed"), _count(g["pytest"], "errors?"), _count(g["pytest"], "skipped")
                executed = _count(g["pytest"], "passed") + failed + errors
            elif source == "cargo test":
                failed, errors, skipped = int(g["failed"]), 0, int(g["skipped"])
                executed = int(g["passed"]) + failed
            elif source in ("unittest", RUNNER):
                if g.get("mark")=="FLAKY":
                    # Older logs printed only the first summary. The retry's executed and skipped counts are unknown.
                    record.setdefault("unknownAttempts", []).append({"target":g["file"], "outcome":"passed on retry",
                                                                    "firstAttempt":"summary only","caseIdentities":"unknown","qualifyingCounts":"unknown"})
                    continue
                detail = g.get("detail") or ""
                failed, errors = 0, 0
                for part in detail.split(","):
                    key, _, value = part.strip().partition("=")
                    if key == "failures":
                        failed = int(value or 0)
                    elif key == "errors":
                        errors = int(value or 0)
                skipped = next((int(p.strip().partition("=")[2] or 0) for p in detail.split(",") if p.strip().startswith("skipped=")), 0)
                executed = int(g["run"]) - skipped
            else:
                failed, errors, skipped = int(g.get("failed") or 0), int(g.get("errors") or 0), int(g.get("skipped") or 0)
                executed = int(g["run"]) - skipped
            record["executed"] += executed
            record["failed"] += failed
            record["errors"] += errors
            record["skipped"] += skipped
        return record
    return None


def by_reports(promise: dict) -> bool:
    """Whether a promise of tests is held to JUnit XML reports. Otherwise the log says what ran."""
    return bool(promise.get("reports")) and promise.get("reader") != "repository-test-runner"


def tests(promise: dict, work: Path, log: Path, since: float | None = None) -> dict:
    """The record of a step that promised tests: what executed, by the best source there is, or that nothing says
    any did (`source: none`, executed 0), which is a fact of its own and not a count of zero from a report."""
    specific = promise.get("reader") == "repository-test-runner"
    named = promise.get("population")
    record = None
    if by_reports(promise):
        aside = exclusions(work, promise, since)
        record = from_reports(work, promise["reports"], since, named, set_aside=aside)
    if record is None and named is None:
        record = from_log(log, repository_only=specific)
    if record is None:
        looked = (f"no file matches {', '.join(promise['reports'])}, and " if promise.get("reports") else "") + \
            "the log has no test summary of this repository's test runner, cargo, unittest, pytest, Maven or Gradle"
        if specific:
            looked = "the log has no per-file summary from the required repository test runner"
        record = {"source": "none", "why": looked, "suites": [], "executed": 0, "failed": 0, "errors": 0, "skipped": 0,
                  "failing": [], "erroring": [], "unreadable": []}
    record["type"] = "tests"
    record["promised"] = {"min": promise.get("min", 1), **({"failing": sorted(promise["failing"])} if promise.get("failing") else {})}
    if named is not None:
        record["promised"].update(population=named, changed=promise.get("changed", []), reports=promise.get("reports", []))
    if specific:
        record["promised"]["reader"] = promise["reader"]
    record["unmet"] = kept(promise, record)
    return record


def exclusions(work, promise, since):
    """Only this step's records can propose exclusions. A changed test is the evidence the step owes."""
    named = set()
    for path in promise.get("setAside") or []:
        try:
            source = Path(work) / path
            if not source.resolve().is_relative_to(Path(work).resolve()) or since is not None and source.stat().st_mtime < since:
                continue
            named.update({row["test"] for row in json.loads(source.read_text()).get("setAside") or []})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return named.difference(promise.get("changed") or [])


def exclude_network_failures(record, candidates):
    """Check only the same fresh observations that were counted, including repeated names."""
    lacking = network_tests.of_cases(candidates)
    rows = [{"test": test, "why": f"needs {lacking[test]['why']}"} for test in sorted(lacking)]
    if not rows:
        return
    record["setAside"] = rows
    for key, count in (("failing", "failed"), ("erroring", "errors")):
        kept_names = [test for test in record[key] if test not in lacking]
        gone = len(record[key]) - len(kept_names)
        record[key], record[count], record["executed"] = kept_names, record[count] - gone, record["executed"] - gone


def kept(promise: dict, record: dict) -> list[str]:
    """What of the promise the evidence does not show, in words; empty when it is kept."""
    unmet = []
    if "population" in promise:
        named = promise["population"]
        rows = record.get("population", [])
        if not named or len(set(named)) != len(named) or not set(promise.get("changed", [])) <= set(named):
            unmet.append("declare a nonempty unique expected test population including the changed tests")
        for test in named:
            matches = [r for r in rows if r["test"] == test]
            if len(matches) != 1:
                unmet.append(f"{test}: expected one named observation, found {len(matches)}")
            elif matches[0]["outcome"] == "skipped":
                unmet.append(f"{test}: skipped ({matches[0]['reason']})")
    least = promise.get("min", 1)
    if record["executed"] < least:
        unmet.append(f"{record['executed']} test(s) executed, and the step promised at least {least}"
                     + (f" ({record['why']})" if record.get("why") else f" (read from {record['source']})"))
    if record.get("unreadable"):
        unmet.append(f"{len(record['unreadable'])} report(s) could not be read: {record['unreadable'][0]}")
    expected = sorted(promise.get("failing") or [])
    if expected:
        if record["source"] != "junit-xml":
            unmet.append("the step names tests it expects to fail, and only a report names the tests that did: give `reports`")
        else:
            failing = sorted(record["failing"])
            matches = lambda want: [f for f in failing if f == want or f.endswith("." + want) or f.split(".")[-1] == want]
            missing = [want for want in expected if not matches(want)]
            others = [f for f in failing if not any(f in matches(want) for want in expected)]
            if missing:
                unmet.append(f"expected to fail by assertion, and did not: {', '.join(missing)}")
            if others:
                unmet.append(f"failed, and was not expected to: {', '.join(others[:5])}")
            if record["errors"]:
                unmet.append(f"{record['errors']} test(s) ended in an error, not an assertion: {', '.join(record['erroring'][:5])}")
    elif record["failed"] or record["errors"]:
        unmet.append(f"{record['failed']} test(s) failed and {record['errors']} ended in an error")
    return unmet


def scoped_tests(promise, steps):
    """Keep each step's actual outcomes, including a parent's expected assertion failure."""
    expected = promise["byStep"]
    observed = {row["name"]:row["testEvidence"] for row in steps if "testEvidence" in row}
    result = {"source":"named steps", "steps":observed, "promised":{"min":promise["min"]},
              "unmet":[f"{name}: missing named test step" for name in expected if name not in observed]}
    for key in ("executed", "failed", "errors", "skipped", "reports"):
        result[key] = sum(r.get(key,0) for r in observed.values())
    result["unmet"].extend(f"{name}: {why}" for name,r in observed.items() for why in r["unmet"])
    if result["executed"] < promise["min"]:
        result["unmet"].append("the named steps did not execute the minimum test population")
    return result
