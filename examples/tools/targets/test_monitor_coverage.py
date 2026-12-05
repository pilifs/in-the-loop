import copy
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from targets import monitor_cover, monitor_histories, schedule_reduction


class ArchivedCoverage(unittest.TestCase):
    def test_a_witness_traces_the_same_actor_edges_as_the_terminal_observation(self):
        class OneIncrement:
            accepts = staticmethod(monitor_histories.CounterProgram.accepts)

            def step(self, state, actor):
                if state.workers[actor].pc == -1:
                    worker, event = monitor_histories.Worker(0), "invoke"
                else:
                    value = state.memory[0] + 1
                    state = replace(state, memory=(value,))
                    worker, event = monitor_histories.Worker(-3, result=value), "return"
                return replace(state, workers=monitor_histories.set_slot(state.workers, actor, worker),
                               history=(*state.history, (event, actor))), event

        fixture, graph = OneIncrement(), {}
        run = monitor_histories.explore(fixture, "overlap", frontier=graph)
        counts = monitor_cover.verify(fixture, "overlap", run, graph)
        self.assertEqual(counts["enabledTransitions"], run["transitions"])
        altered = copy.deepcopy(run)
        altered["completed"][0]["schedule"][0] = ("main", "join 0")
        with self.assertRaisesRegex(ValueError, "illegal witness step"):
            monitor_cover.verify(fixture, "overlap", altered, graph)

    def test_ticket_orders_and_their_original_controls_cannot_be_substituted(self):
        folder = HERE.parents[1] / "342-two-thread-tickets"
        contract = json.loads((folder / "target.json").read_bytes())["monitorContracts"][2]
        source = next((folder / "records/monitor-histories" / contract["id"]).glob("*/result.json"))
        original = json.loads(source.read_bytes())
        self.assertEqual(monitor_cover.check_observations(original, contract), "refuted")
        for change, reason in [
            (lambda d: d["explorations"].pop("overlap"), "missing coverage member 'overlap'"),
            (lambda d: d["jvmReplays"].__setitem__(2, d["jvmReplays"][0]), "duplicate coverage member"),
            (lambda d: d["jvmReplays"][0]["jvm"].update(final=17), "foreign JVM replay"),
            (lambda d: d["explorations"]["overlap"]["completed"][0].update(linearizable=False), "misclassifies"),
            (lambda d: d.update(entry="Other#take()I"), "different monitor subject"),
        ]:
            with self.subTest(reason=reason):
                doc = copy.deepcopy(original)
                change(doc)
                with self.assertRaisesRegex(ValueError, reason):
                    monitor_cover.check_observations(doc, contract)

    def test_seat_reduction_needs_every_alias_and_call_bound(self):
        folder = HERE.parents[1] / "344-seat-schedule-reduction/records/schedule-reduction"
        original = json.loads((folder / "2-workers.json").read_bytes())
        schedule_reduction.check_record(original, 2)
        schedule_reduction.check_record(json.loads((folder / "3-workers.json").read_bytes()), 3)
        for change, reason in [
            (lambda d: d.update(cases=[]), "first missing coverage member"),
            (lambda d: d["cases"].__setitem__(1, d["cases"][0]), "duplicate.*first missing"),
            (lambda d: d["cases"][0]["measurements"]["identity"].update(outcomes=0), "different exhaustive"),
            (lambda d: d.update(scope="every Java memory-model execution"), "different schedule memory model"),
            (lambda d: d.update(JVMHistoriesMatched=0), "JVM history coverage"),
        ]:
            with self.subTest(reason=reason):
                doc = copy.deepcopy(original)
                change(doc)
                with self.assertRaisesRegex(ValueError, reason):
                    schedule_reduction.check_record(doc, 2)


if __name__ == "__main__":
    unittest.main()
