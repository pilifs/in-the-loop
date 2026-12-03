"""A bounded protocol verdict requires TLC's completed graph and reached controls."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/tools"))
import project_pr
from project_protocol import configuration, exploration


class ProtocolEvidence(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
