"""Exercise the probe's accounting without a live recorder or timed calls."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import bench


class Accounting(unittest.TestCase):
    def test_busy_is_distinct_from_other_errors(self):
        args = Mock(), ["itl"], ".", {}, 1, False, False
        with patch.object(bench, "RUN", args, create=True), patch.object(bench.subprocess, "run") as run:
            run.return_value.returncode = 1
            run.return_value.stderr = b"itl: inbox lane lock timed out\n"
            self.assertEqual(bench.once(0)[:2], ("Busy", None))
            run.return_value.stderr = b"itl: another error\n"
            self.assertEqual(bench.once(0)[:2], ("Error", None))

    def test_missing_receipts_stay_in_the_roster(self):
        case = Mock(cli=["itl"], tree=".", env={})
        with patch.object(bench, "init_worker"), patch.object(bench, "once") as once:
            once.side_effect = [("Queued", "wrong", .01)] + [("Busy", None, .01)]*127
            ids, stats = bench.captures(case, 1, False, "thread")
        self.assertEqual(len(set(ids)), 128)
        self.assertEqual(stats["refusals"], 127)
        self.assertEqual(stats["statuses"]["Busy"], 127)
        self.assertEqual(stats["receipt_mismatches"], 1)

    def test_controls_precede_recorder_and_loss_is_reported(self):
        phases = []

        @contextmanager
        def record(case, command):
            phases.append(command)
            (case.state / "live").touch()
            yield Mock(poll=lambda: None)

        def capture(case, width, strict, launcher, hot, control=False):
            phases.append("control" if control else "hook")
            if control:
                return dict(ok=True)
            status = "Staged" if strict else "Queued"
            busy = width == 32 and not strict
            return [f"{width}-{strict}"], dict(n=1, strict=strict, refusals=int(busy),
                                               statuses={"Busy" if busy else status: 1},
                                               receipt_mismatches=0)

        with tempfile.TemporaryDirectory() as tmp, patch.object(bench, "InboxCLI") as fixture, \
                patch.object(bench, "worker", record), patch.object(bench, "captures", capture):
            case = fixture.return_value
            case.state = case.lanes = Path(tmp)
            (case.state / "observations-v1").touch()
            (case.state / "live").touch()
            os.utime(case.state / "live", (1, 1))
            header = dict(format="itl-shadow/v1", next=4, sha256="0"*64)
            rows = [dict(id=key) for key in ("1-False", "1-True", "1-True", "unexpected")]
            case.invoke.return_value = "\n".join(map(json.dumps, [header, *rows])).encode()
            report = json.loads(json.dumps(bench.trial(0, "thread")))
        self.assertEqual(phases, ["control", "control", "record"] + ["hook"]*4)
        self.assertFalse(report["ok"])
        self.assertEqual(report["refusals"], 1)
        self.assertEqual(report["missing"], 2)
        self.assertEqual(report["duplicates"], 1)
        self.assertEqual(report["unexpected"], 1)
        self.assertEqual(report["verified_distinct"], 3)
