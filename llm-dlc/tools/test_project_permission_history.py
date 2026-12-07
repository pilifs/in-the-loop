"""Independent review readbacks of occurrence identity and real caller exits."""
import copy
import unittest

import project_permission_history as history


def call(actor, pool, operation, selected=0):
    if operation == "link":
        return [[actor, "begin-link",pool,selected,"AB"[pool-1]],
                [actor,"install",pool,selected,"step"],[actor,"link-exit",pool,selected,"step"]]
    if operation == "empty":
        return [[actor,"begin-release",0,selected,"release"],[actor,"exchange",0,selected,"step"],
                [actor,"release-exit",0,selected,"step"]]
    return [[actor,"begin-release",0,selected,"release"],[actor,"exchange",pool,selected,"step"],
            [actor,"entry",pool,selected,"step"],[actor,"leaf-return",pool,selected,"step"],
            [actor,"release-exit",pool,selected,"step"]]


class PublicHistories(unittest.TestCase):
    def test_same_reference_keeps_the_older_installation_across_a_relink(self):
        first = call(0,1,"link")
        first[1][-1] = "select"
        release = call(0,-1,"release")
        for event in release[2:]:
            event[3] = 1
        path = first + release[:2] + call(1,1,"link") + call(1,1,"release") + release[2:]
        self.assertEqual(history.witness(path), ((0,0),1,[(1,2,1),(1,1,0)],[1,0]))
        changed = copy.deepcopy(path)
        changed[-3][2] = 1
        with self.assertRaisesRegex(ValueError, "held installation"):
            history.witness(changed)

    def test_occupied_link_cannot_return_before_formatting_its_attempt(self):
        events = call(0,1,"link") + [[1,"begin-link",2,0,"B"],[1,"reject",2,0,"step"],
                                    [1,"format",2,0,"step"],[1,"exception-exit",2,0,"step"]]
        self.assertEqual(history.witness(events), ((1,1),0,[],[]))
        with self.assertRaisesRegex(ValueError, "formatting"):
            history.witness(events[:-2] + events[-1:])
        with self.assertRaisesRegex(ValueError, "different attempted"):
            history.witness(events[:-2] + [[1,"format",1,0,"step"]] + events[-1:])

    def test_wave_needs_both_public_returns_before_the_next_link(self):
        walks = {}
        for a in (1, 2):
            for b in (1, 2):
                first = call(0,a,"link") + call(0,a,"release") + call(1,0,"empty")
                second = call(1,b,"link") + call(1,b,"release") + call(0,0,"empty")
                walks[f"{'AB'[a-1]}-{'AB'[b-1]}-select0"] = first + second
        history.checked_walks(history.WAVES, walks)
        # The first actor can call again in the unrestricted domain. The empty peer must have exited in a wave.
        path = walks["A-B-select0"]
        for event in path[11:14]:
            event[0] = 0
        peer_exit = path.pop(10)
        path.insert(13, peer_exit)
        self.assertEqual(history.witness(path)[0], (0,0))
        with self.assertRaises(ValueError):
            history.checked_walks(history.WAVES, walks)

    def test_independent_cover_applies_only_to_its_registered_claims(self):
        wave = {"status": "established", "job": "primary", "sourceCommit": "source", "collectorSha256": "collector",
                "receiptSha256": "wave-receipt", "coverage": {"concreteEdges": 5}, "graphSha256": "wave-graph"}
        rows = {"q17": {"status": "open"}, "q18": wave}
        registration = {"originalJob": "primary", "originalSource": "source", "originalReceiptSha256": "collector",
                        "claims": {"q18": {"result": {"sha256": "wave-receipt"}}}}
        proof = {"originalJob": "primary", "originalReceiptSha256": "collector",
                 "claims": {"q18": {"coverage": {"concreteEdges": 5}, "reachableSha256": "wave-graph"}}}
        history.attach_cover_claims(rows, registration, proof, "independent.json")
        self.assertEqual(rows["q18"]["independentCover"], "independent.json")
        self.assertEqual(rows["q17"], {"status": "open"})
        for claims in ({}, {"q17": proof["claims"]["q18"]}, {**proof["claims"], "q17": proof["claims"]["q18"]}):
            with self.subTest(claims=list(claims)), self.assertRaises(ValueError):
                history.attach_cover_claims(rows, registration, {**proof, "claims": claims}, "other.json")
        for change in ({"status": "open"}, {"graphSha256": "another-graph"}, {"sourceCommit": "another-source"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                history.attach_cover_claims({**rows, "q18": {**wave, **change}}, registration, proof, "other.json")

    def test_render_shows_the_open_instruction_and_the_siblings_checked_cover(self):
        common = {"observer": "jvm.json", "receipt": "open.json", "control": "q19"}
        rows = {"q17": {**common, "status": "open", "firstOperation": "callback exit", "diagnostic": "unbound target"},
                "q18": {**common, "status": "established", "receipt": "wave.json", "control": "q20",
                        "coverage": {"concreteStates": 3, "concreteEdges": 5},
                        "localFrames": "wave-frames.json.gz", "independentCover": "independent.json"}}
        report = "\n".join(history.render({"claims": rows, "wholeCaller": {"receipt": "startup.json"}}))
        for text in ("callback exit", "unbound target", "(open.json)", "(wave-frames.json.gz)", "(independent.json)"):
            self.assertIn(text, report)
        self.assertFalse(any("independent.json" in line for line in report.splitlines() if "[Q17]" in line))


if __name__ == "__main__":
    unittest.main()
