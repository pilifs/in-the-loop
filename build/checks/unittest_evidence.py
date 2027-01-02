"""Run the ordinary unittest CLI with a machine-readable result next to its diagnostic log.

ITL_TESTS_LEFT_OUT names tests to leave out, ITL_TESTS_ONLY the only ones to run. Each line names a method
(`Class.test`) or a whole class (`Class.*`). The result says for each class what its set-up and
its module's come to for one test, those left out included (quick_tests.py)."""

from collections import Counter
import hashlib
import json
import traceback
import os
import sys
import time
import unittest
from pathlib import Path

try:
    from sitecustomize import case as now_in  # test_uses/, where the runner keeps what each test uses
except ImportError:
    def now_in(_):
        pass


def name(test_id):
    """The inventory's name of a test: its class and method."""
    return ".".join(test_id.rsplit(".", 2)[-2:])


class CaseResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cases = []
        self.fixture_errors = []
        self.current = None
        self.events = None
        self.waited, self.idle = Counter(), time.monotonic()

    def startTest(self, test):
        now_in(name(test.id()))
        self.current = {"name": test.id(), "status": "passed"}
        self.waited[test.id().rpartition(".")[0]] += time.monotonic() - self.idle
        if self.events:
            print(json.dumps({"start": test.id()}), file=self.events, flush=True)
        self.started = time.monotonic()
        super().startTest(test)

    def mark(self, test, status, err=None):
        if self.current is None or isinstance(test, unittest.loader._FailedTest):
            self.fixture_errors.append({"name": test.id(), "status": status})
        if self.current is not None:
            if self.current["status"] != "error":
                self.current["status"] = status
            if err:
                self.current["exception"] = err[0].__name__
                frames = traceback.extract_tb(err[2])
                user_frames = [f for f in frames if Path(f.filename).parent.name != "unittest"]
                site = (user_frames or frames)[-1] if frames else None
                signature = [
                    err[0].__name__,
                    Path(site.filename).name if site else None,
                    site.name if site else None,
                    site.lineno if site else None,
                ]
                self.current.setdefault("signatures", []).append(
                    hashlib.sha256(json.dumps(signature).encode()).hexdigest()[:16]
                )

    def addFailure(self, test, err):
        self.mark(test, "failed", err)
        super().addFailure(test, err)

    def addError(self, test, err):
        self.mark(test, "error", err)
        super().addError(test, err)

    def addSkip(self, test, reason):
        if self.current is not None and (getattr(self, "exact", False) or test.id() == self.current["name"]):
            self.mark(test, "skipped")
        super().addSkip(test, reason)

    def addSubTest(self, test, subtest, err):
        if err:
            self.mark(test, "failed" if issubclass(err[0], test.failureException) else "error", err)
        super().addSubTest(test, subtest, err)

    def addExpectedFailure(self, test, err):
        if getattr(self, "exact", False):
            self.mark(test, "skipped")
        super().addExpectedFailure(test, err)

    def addUnexpectedSuccess(self, test):
        self.mark(test, "failed")
        super().addUnexpectedSuccess(test)

    def stopTest(self, test):
        if not isinstance(test, unittest.loader._FailedTest):
            case = {**self.current, "seconds": round(time.monotonic() - self.started, 6)}
            self.cases.append(case)
            if self.events:
                print(json.dumps({"end": case}), file=self.events, flush=True)
        self.current = None
        super().stopTest(test)
        now_in("")
        self.idle = time.monotonic()


def main():
    dest = Path(sys.argv[1])
    # Match python -m unittest's lookup order, including modules with the same name in different suites.
    sys.path[0] = os.getcwd()
    leave_out, only = (set(filter(None, os.environ.pop(f"ITL_TESTS_{which}", "").split("\n"))) for which in ("LEFT_OUT", "ONLY"))
    args = sys.argv[2:]
    exact = args[-1:] == ["--exact"]
    if exact:
        args.pop()
        if not only or leave_out or len(args) != 1 or any("*" in key for key in only):
            raise ValueError("expected exact methods of one module")
    sizes = Counter()  # each class's tests
    partial = set()  # focused observations that paid for setup with fewer siblings

    class Runner(unittest.TextTestRunner):
        def run(self, suite):
            def ids(item):
                if isinstance(item, unittest.TestSuite):
                    for child in item:
                        yield from ids(child)
                elif not isinstance(item, unittest.loader._FailedTest):
                    yield item.id()

            def selected(test):
                whole = test.rpartition(".")[0] + ".*"
                return (test not in leave_out and whole not in leave_out
                        and (not only or test in only or whole in only))

            def without(item):
                return unittest.TestSuite(without(child) if isinstance(child, unittest.TestSuite) else child for child in item
                                          if isinstance(child, unittest.TestSuite) or selected(name(child.id())))

            sizes.update(test_id.rpartition(".")[0] for test_id in ids(suite))
            if leave_out or only:
                suite = without(suite)
            found = list(ids(suite))
            dest.with_name("plan.json").write_text(json.dumps(found))
            if exact:
                expected = [args[0] + "." + key for key in only]
                if Counter(found) != Counter(expected) or suite.countTestCases() != len(expected):
                    raise ValueError(f"focused discovery differs from {sorted(expected)}")
                # Retain the actual charge in the receipt. A partial class cannot
                # supply a representative sample for the ordinary timing filter.
                selected_sizes = Counter(test_id.rpartition(".")[0] for test_id in found)
                # Module setup is charged to the first class that runs, which can
                # change even when each selected class is complete.
                if selected_sizes != sizes and getattr(sys.modules.get(args[0]), "setUpModule", None) is not None:
                    partial.update(selected_sizes)
                else:
                    partial.update(cls for cls in selected_sizes if sizes[cls] != selected_sizes[cls])
                sizes.clear()
                sizes.update(selected_sizes)
            return super().run(suite)

    with dest.with_name("events.jsonl").open("w") as events:

        def factory(*args, **kwargs):
            result = CaseResult(*args, **kwargs)
            result.events = events
            result.exact = exact
            return result

        runner = Runner(resultclass=factory)
        program = unittest.main(module=None, argv=["unittest", *args], testRunner=runner, exit=False)
    result = program.result
    setup = {of: round(result.waited[of] / size, 6) for of, size in sizes.items()}
    if partial:
        for case in result.cases:
            if case["name"].rpartition(".")[0] in partial:
                case["partialClass"] = True
    dest.write_text(json.dumps({"cases": result.cases, "fixtureErrors": result.fixture_errors, "setup": setup}))
    return int(not result.wasSuccessful()) if result.testsRun or result.skipped or ((leave_out or only) and sizes) else 5


if __name__ == "__main__":
    sys.exit(main())
