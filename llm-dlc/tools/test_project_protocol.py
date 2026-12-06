"""A bounded protocol verdict requires TLC's completed graph and reached controls."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/tools"))
import project_pr
from project_protocol import attach, configuration, digest, exploration, slot_permission


class ProtocolEvidence(unittest.TestCase):
    def test_only_one_collector_owned_directory_can_qualify_the_protocol(self):
        job = "20261206-model"
        pair = {"url": "https://github.com/example/project/pull/1", "before": "a" * 40, "after": "b" * 40,
                "assessment": "protocol", "entry": "case", "routingSha256": "route"}
        revisions = {"parent": pair["before"], "fix": pair["after"]}
        req = {**pair, "schema": "project-protocol-question/v1", "method": "bounded protocol model", "id": "one",
               "subjectId": "s", "parentQuestions": ["q"], "revisions": revisions, "implementationSides": [],
               "domain": "one initial state", "statement": "ready", "control": "initial", "falsifier": "unready",
               "limitation": "model", "batch": "batch", "row": "row", "module": "One.tla", "config": "One.cfg",
               "toolSha256": "tool", "jdkReleaseSha256": "jdk", "invariants": ["Ready"],
               "stateChecks": [{"id": "initial", "where": {"ready": True}, "expect": {"ready": True}}]}
        config = "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nINVARIANTS Ready\n"
        result_log = "Model checking completed. No error has been found.\n1 states generated, 1 distinct states found, 0 states left on queue."
        states = "State 1:\n/\\ ready = TRUE\n"
        traditional, assembly = f"model-runs/{job}", f"runs/{job}/protocol"
        for places in ([traditional], [assembly], [], [traditional, assembly]):
            with self.subTest(places=places), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                case = project_pr.folder(pair)
                def put(path, data):
                    path = root / path
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())

                req["arguments"] = configuration(req, config)
                req["inputs"] = {}
                for name, content in ((req["module"], b"module"), (req["config"], config.encode())):
                    put(case / name, content)
                    req["inputs"][str(case / name)] = digest(content)
                put(case / "protocol-question.json", req)
                put(case / "plan.json", {"claims": [{"id": "q", "subjectId": "s"}]})
                put("verification/batches/batch.json", {"rows": {"row": {"current": job, "history": [{"job": job}]}}})
                data = {k: req[k] for k in ("url", "assessment", "toolSha256", "jdkReleaseSha256", "arguments")}
                data.update(job=job, registrationSha256=digest((root / case / "protocol-question.json").read_bytes()),
                            exitCode=0, exploration=exploration(req, result_log, states, 0))
                outputs = []
                # Both directories exist locally, even when the collector vouched for neither.
                for folder in (traditional, assembly):
                    for name, raw in (("result.json", json.dumps(data).encode()), ("states.txt", states.encode()),
                                      ("tlc-output.txt", result_log.encode())):
                        path = case / folder / name
                        put(path, raw)
                        if folder in places:
                            outputs.append({"path": str(path), "bytes": len(raw), "sha256": digest(raw)})
                put(Path("verification/results/2026/12/06") / job / "result.json",
                    {"id": job, "status": "passed", "sourceCommit": "c" * 40, "steps": [], "fulfillment": {"state": "fulfilled"},
                     "job": {"spec": {"case": "case", "batch": {"id": "batch", "row": "row"}}}, "outputs": outputs})
                review = {"revisions": revisions, "metrics": {"proofAdmissions": 0}}
                view = {"jobs": [{"id": job, "state": "collected", "result": {"where": "here"}}]}
                with patch("project_assessment.original_bytes", side_effect=lambda r, rev, path: (r / path).read_bytes()):
                    if len(places) == 2:
                        with self.assertRaisesRegex(project_pr.Problem, "two execution records"):
                            attach(root, pair, review, view)
                        continue
                    attach(root, pair, review, view)
                model = review["protocolModel"]
                if places:
                    self.assertEqual((model["status"], model["receipt"], model["implementationSides"]),
                                     ("established", places[0] + "/result.json", []))
                else:
                    self.assertEqual((model["status"], model["firstOperation"]), ("open", "collect the model execution record"))

    def test_exhaustion_and_typed_reachability_are_independent_of_exit_status(self):
        output = "Model checking completed. No error has been found.\n4 states generated, 2 distinct states found, 0 states left on queue."
        dump = 'State 1:\n/\\ ready = FALSE\n/\\ value = 0\nState 2:\n/\\ ready = TRUE\n/\\ value = 1\n'
        req = {"stateChecks": [{"id": "active", "where": {"ready": True}, "expect": {"value": 1}}], "invariants": ["Typed"]}
        self.assertEqual(exploration(req, output, dump, 0)["stateChecks"]["active"], {"matchingStates": 1, "values": {"value": 1}})
        for log, states in ((output.replace("0 states left", "1 states left"), dump),
                            (output.replace("2 distinct", "3 distinct"), dump), ("", dump),
                            (output, dump.replace("State 2", "State 3")), (output, dump.replace("value = 1", "value = TRUE")),
                            (output, dump.replace("ready = TRUE", "ready = FALSE"))):
            with self.subTest(log=log, states=states), self.assertRaises(project_pr.Problem):
                exploration(req, log, states, 0)
        with self.assertRaises(project_pr.Problem):
            exploration(req, output, dump, -9)

    def test_model_configuration_keeps_every_registered_invariant(self):
        req = {"module": "Example.tla", "config": "Example.cfg", "invariants": ["Typed", "Counted"]}
        text = "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nINVARIANTS\n  Typed\n  Counted\n"
        self.assertIn("Example.cfg", configuration(req, text))
        for changed in (text.replace("Counted", ""), text + "CONSTRAINT Limit\n", text.replace("Spec\n", "Other\n")):
            with self.subTest(changed=changed), self.assertRaises(project_pr.Problem):
                configuration(req, changed)

    def test_completed_queue_without_the_permission_successors_stays_open(self):
        root = slot_permission.State()
        row = dict(root._asdict(), previous=-1, action=-1)
        dump = "State 1:\n" + "".join(f"/\\ {k} = {str(v).upper()}\n" for k, v in row.items())
        log = "Model checking completed. No error has been found.\n1 states generated, 1 distinct states found, 0 states left on queue."
        req = {"invariants": ["AtMostOnce"], "stateChecks": [{"id": "initial", "where": {"slot": 0}, "expect": {"entries": 0}}]}
        self.assertEqual(exploration(req, log, dump, 0)["status"], "established")
        with self.assertRaisesRegex(project_pr.Problem, "missing coverage member"):
            exploration({**req, "successorCover": slot_permission.PROFILE}, log, dump, 0)
        with self.assertRaisesRegex(project_pr.Problem, "unknown protocol successor cover"):
            exploration({**req, "successorCover": "other"}, log, dump, 0)
        with self.assertRaisesRegex(ValueError, "outside its registered domains"):
            slot_permission.check([{**row, "left": True}])
        marked = slot_permission.successors(root)[2]
        pending = slot_permission.successors(marked)[4]
        entered = slot_permission.successors(pending)[5]
        self.assertTrue(all(s.conserved() for s in (root, marked, pending, entered)))
        exits = slot_permission.successors(entered)
        self.assertEqual(exits[6], exits[7])
        self.assertFalse(pending._replace(slot=marked.slot).conserved())
        self.assertFalse(entered._replace(entries=2).conserved())


if __name__ == "__main__":
    unittest.main()
