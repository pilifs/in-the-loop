"""Run the ordinary unittest CLI with a machine-readable result next to its diagnostic log."""

import hashlib
import json
import traceback
import os
import sys
import time
import unittest
from pathlib import Path


class CaseResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cases = []
        self.fixture_errors = []
        self.current = None
        self.events = None

    def startTest(self, test):
        self.current = {"name": test.id(), "status": "passed"}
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
        if self.current is not None and test.id() == self.current["name"]:
            self.mark(test, "skipped")
        super().addSkip(test, reason)

    def addSubTest(self, test, subtest, err):
        if err:
            self.mark(test, "failed" if issubclass(err[0], test.failureException) else "error", err)
        super().addSubTest(test, subtest, err)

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


def main():
    dest = Path(sys.argv[1])
    # Match python -m unittest's lookup order, including modules with the same name in different suites.
    sys.path[0] = os.getcwd()

    class Runner(unittest.TextTestRunner):
        def run(self, suite):
            def names(item):
                if isinstance(item, unittest.TestSuite):
                    for child in item:
                        yield from names(child)
                elif not isinstance(item, unittest.loader._FailedTest):
                    yield item.id()

            dest.with_name("plan.json").write_text(json.dumps(list(names(suite))))
            return super().run(suite)

    with dest.with_name("events.jsonl").open("w") as events:

        def factory(*args, **kwargs):
            result = CaseResult(*args, **kwargs)
            result.events = events
            return result

        runner = Runner(resultclass=factory)
        program = unittest.main(module=None, argv=["unittest", *sys.argv[2:]], testRunner=runner, exit=False)
    result = program.result
    dest.write_text(json.dumps({"cases": result.cases, "fixtureErrors": result.fixture_errors}))
    return int(not result.wasSuccessful()) if result.testsRun or result.skipped else 5


if __name__ == "__main__":
    sys.exit(main())
