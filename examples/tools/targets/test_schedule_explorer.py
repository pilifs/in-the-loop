"""The schedule explorer: its search against every interleaving of small programs, its checker's refusals, and the
controller on the JVM."""
import copy
import gzip
import json
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2] / "lib/python"))
sys.path.insert(0, str(HERE.parents[2] / "lib/tools"))

from cost_tier import cost  # noqa: E402
import schedule_cover  # noqa: E402
from targets import runtime_jdk, schedule_explorer  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))
from cost_tier import cost  # noqa: E402

FIXTURES = HERE / "java/schedules/fixtures"
READ, WRITE, LOCK, UNLOCK = 0xb4, 0xb5, 0xc2, 0xc3


class Program:
    """Threads of reads and writes of shared variables and of monitor instructions, stepped as the controller steps
    the JVM: a write stores the thread's last read plus one, and a monitor that is held blocks its second taker."""

    def __init__(self, threads):
        self.threads = threads

    def start(self):
        return {"vars": {}, "pc": [0] * len(self.threads), "local": [0] * len(self.threads), "waits": [None] * len(self.threads), "owner": {}}

    def enabled(self, state):
        return [t for t, ops in enumerate(self.threads) if state["pc"][t] < len(ops)
                and (state["waits"][t] is None or state["owner"].get(state["waits"][t]) is None)]

    def step(self, state, t):
        """Run one transition of thread t. Returns its event (without the enabled actors)."""
        kind, name = self.threads[t][state["pc"][t]]
        event = {"a": t, "at": f"T{t}.run()V:{state['pc'][t]}", "tail": ""}
        if kind == "read":
            state["local"][t] = state["vars"].get(name, 0)
            event.update(op=READ, fp=[["f", ord(name), "Shared." + name, "r"]])
        elif kind == "write":
            state["vars"][name] = state["local"][t] + 1
            event.update(op=WRITE, fp=[["f", ord(name), "Shared." + name, "w"]])
        elif kind == "unlock":
            del state["owner"][name]
            event.update(op=UNLOCK, fp=[["m", ord(name), "rel"]])
        elif state["owner"].get(name) is None:
            state["owner"][name] = t
            event.update(op=LOCK, fp=[["m", ord(name), "acq"]], **({"note": "entered"} if state["waits"][t] else {}))
            state["waits"][t] = None
        else:
            state["waits"][t] = name
            event.update(op=LOCK, fp=[["m", ord(name), "try"]], note="blocked")
            return event
        state["pc"][t] += 1
        return event

    def terminal(self, state):
        done = [state["pc"][t] == len(ops) for t, ops in enumerate(self.threads)]
        return {"kind": "complete" if all(done) else "blocked", "observation": " ".join(f"{k}={v}" for k, v in sorted(state["vars"].items())),
                "ends": ",".join("returned" if d else "unfinished" for d in done),
                "waiting": [{"actor": t} for t, d in enumerate(done) if not d]}

    def run(self, schedule):
        state, events, last = self.start(), [], None
        while True:
            can = self.enabled(state)
            if not can:
                break
            chosen = schedule[len(events)] if len(events) < len(schedule) else last if last in can else can[0]
            assert chosen in can, (schedule, len(events), can)
            event = self.step(state, chosen)
            event["en"] = can
            events.append(event)
            last = chosen
        return {"schema": "schedule-run/v1", "scenario": "program", "actors": len(self.threads), "jvm": "a program of this test",
                "given": list(schedule), "choices": [e["a"] for e in events], "preludes": [""] * len(self.threads), "events": events,
                "bundles": [], "terminal": self.terminal(state)}

    def every_terminal(self):
        """The terminal observations of every interleaving, by trying each enabled thread at each state."""
        found, todo, met = set(), [self.start()], set()
        while todo:
            state = todo.pop()
            key = (tuple(sorted(state["vars"].items())), tuple(state["pc"]), tuple(state["local"]), tuple(state["waits"]),
                   tuple(sorted(state["owner"].items())))
            if key in met:
                continue
            met.add(key)
            can = self.enabled(state)
            if not can:
                end = self.terminal(state)
                found.add(end["observation"] + " | " + end["ends"])
            for t in can:
                following = copy.deepcopy(state)
                self.step(following, t)
                todo.append(following)
        return found


def covered(program):
    records = []
    core = schedule_explorer.cover(program.run, len(program.threads), records.append)
    return {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": len(program.threads), **core}, records


def random_program(rng):
    threads = []
    for _ in range(rng.choice((2, 2, 3))):
        ops, held = [], []
        for _ in range(rng.randint(1, 4)):
            roll = rng.random()
            if roll < 0.25 and len(held) < 2:
                lock = rng.choice([m for m in "MN" if m not in held])
                held.append(lock)
                ops.append(("lock", lock))
            elif roll < 0.4 and held:
                ops.append(("unlock", held.pop()))
            else:
                ops.append((rng.choice(("read", "write")), rng.choice("xy")))
        ops += [("unlock", lock) for lock in reversed(held)]
        threads.append(ops)
    return Program(threads)


RACY = Program([[("read", "x"), ("write", "x")], [("read", "x"), ("write", "x")]])
LOCKED = Program([[("lock", "M"), ("read", "x"), ("write", "x"), ("unlock", "M")]] * 2)
OPPOSITE = Program([[("lock", "M"), ("lock", "N"), ("unlock", "N"), ("unlock", "M")], [("lock", "N"), ("lock", "M"), ("unlock", "M"), ("unlock", "N")]])


class Search(unittest.TestCase):
    def test_a_lost_update_a_held_monitor_and_a_lock_cycle(self):
        for program, expected in ((RACY, {"x=1 | returned,returned", "x=2 | returned,returned"}),
                                  (LOCKED, {"x=2 | returned,returned"}),
                                  (OPPOSITE, {" | returned,returned", " | unfinished,unfinished"})):
            receipt, records = covered(program)
            self.assertEqual({t["observation"] + " | " + t["ends"] for t in receipt["terminals"]}, expected)
            self.assertEqual(program.every_terminal(), expected)
            summary = schedule_cover.verify(receipt, records)
            self.assertTrue(summary["complete"])
        self.assertEqual({t["kind"] for t in covered(OPPOSITE)[0]["terminals"]}, {"complete", "blocked"})

    def reaches_every_terminal(self, seed, programs):
        rng = random.Random(seed)
        runs = 0
        for number in range(programs):
            program = random_program(rng)
            receipt, records = covered(program)
            reached = {t["observation"] + " | " + t["ends"] for t in receipt["terminals"]}
            self.assertEqual(reached, program.every_terminal(), f"program {number} of seed {seed}: {program.threads}")
            self.assertTrue(schedule_cover.verify(receipt, records)["complete"], f"program {number} of seed {seed}")
            runs += receipt["runs"]
        self.assertGreater(runs, programs)            # some program needed more than its first run

    def test_every_terminal_of_random_programs_is_reached_and_the_checker_agrees(self):
        self.reaches_every_terminal(3, 30)

    def test_every_terminal_of_three_hundred_random_programs(self):
        self.reaches_every_terminal(8, 300)

    def test_a_search_that_stops_short_or_meets_a_refusal_is_not_complete(self):
        records = []
        short = schedule_explorer.cover(RACY.run, 2, records.append, max_runs=2)
        self.assertFalse(short["complete"])
        self.assertIn("2 runs", short["stopped"])
        # the observations it did reach were each run a second time, as after a complete search
        self.assertEqual([(r["terminal"], r["repeated"]) for r in short["replays"]],
                         [(t["observation"] + " | " + t["ends"], True) for t in short["terminals"]])

        def refused(schedule):
            record = RACY.run(schedule)
            record["terminal"] = {"kind": "refused", "class": "jdk-summary", "at": record["events"][-1]["at"], "why": "a call with no registered effect"}
            return record
        kept = []
        stopped = schedule_explorer.cover(refused, 2, kept.append)
        self.assertEqual((stopped["complete"], stopped["runs"], stopped["refusal"]["class"]), (False, 1, "jdk-summary"))
        receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **stopped}
        self.assertEqual(schedule_cover.verify(receipt, kept, allowed=["x=2"])["verdict"], "open")
        for field, wrong in (("run", 1), ("schedule", []), ("why", "a different stop")):
            altered = {**receipt, "refusal": {**receipt["refusal"], field: wrong}}
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "refusal"):
                schedule_cover.verify(altered, kept)
        with self.assertRaisesRegex(ValueError, "refusal"):
            schedule_cover.verify({**receipt, "refusal": None, "stopped": "run limit"}, kept)

    def test_each_request_of_a_run_is_run_before_the_search_goes_under_the_deepest(self):
        first = RACY.run([])
        asked = sorted({(position, actor) for position, wanted, every in schedule_explorer.requests(first["events"], 2)
                        for actor in (wanted if every else wanted[:1]) if actor != first["choices"][position]})
        self.assertGreater(len(asked), 0)
        kept = []
        short = schedule_explorer.cover(RACY.run, 2, kept.append, max_runs=1 + len(asked))
        records = [record for record in kept if "replayOf" not in record]      # the second runs follow the search
        self.assertEqual([record["choices"][:len(record["given"])] for record in records[1:]],
                         [first["choices"][:position] + [actor] for position, actor in asked])
        whole, every = covered(RACY)
        self.assertTrue(whole["complete"])
        self.assertEqual([record["choices"] for record in every[:len(records)]], [record["choices"] for record in records])
        self.assertEqual(len({tuple(record["choices"]) for record in every if "replayOf" not in record}), whole["runs"])
        self.assertLessEqual(short["runs"], 1 + len(asked))

    def test_a_search_that_stops_short_refutes_only_by_a_schedule_run_twice(self):
        records = []
        short = schedule_explorer.cover(RACY.run, 2, records.append, max_runs=2)
        receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **short}
        reached = [t["observation"] for t in short["terminals"]]
        self.assertIn("x=1", reached)                   # two runs reach the lost update
        refuted = schedule_cover.verify(receipt, records, allowed=["x=2"])
        self.assertEqual((refuted["verdict"], refuted["complete"], refuted["outside"]), ("refuted", False, ["x=1 | returned,returned"]))
        self.assertNotIn("unrepeated", refuted)
        self.assertEqual(schedule_cover.verify(receipt, records, allowed=["x=1", "x=2"])["verdict"], "open")
        # the same records without the second runs, as an explorer that replayed complete searches alone left them
        once = [r for r in records if "replayOf" not in r]
        unrepeated = schedule_cover.verify({**receipt, "replays": []}, once, allowed=["x=2"])
        self.assertEqual((unrepeated["verdict"], unrepeated["outside"], unrepeated["unrepeated"]),
                         ("open", ["x=1 | returned,returned"], ["x=1 | returned,returned"]))

    def test_a_run_that_does_not_repeat_its_prefix_stops_the_search(self):
        calls = []

        def drifting(schedule):
            calls.append(schedule)
            record = RACY.run(schedule)
            if len(calls) > 1:
                record["events"][0]["at"] = "T0.run()V:7"
            return record
        with self.assertRaisesRegex(schedule_explorer.Stop, "not deterministic"):
            schedule_explorer.cover(drifting, 2, lambda record: None)

    def test_single_property_early_stop_halts_at_first_repeated_witness_and_never_establishes_coverage(self):
        full_receipt, full_records = covered(RACY)
        full_explored = [r for r in full_records if "replayOf" not in r]
        first_outside = next(i for i, r in enumerate(full_explored) if r["terminal"]["observation"] == "x=1")
        self.assertGreater(first_outside, 0)
        self.assertGreater(full_receipt["runs"], first_outside + 1)

        early_records = []
        early_core = schedule_explorer.cover(RACY.run, 2, early_records.append, stop_on_outside=["x=2"])
        early_receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **early_core}
        explored = [r for r in early_records if "replayOf" not in r]
        replays = [r for r in early_records if "replayOf" in r]
        self.assertFalse(early_receipt["complete"])
        self.assertEqual(early_receipt["runs"], first_outside + 1)
        self.assertLess(early_receipt["runs"], full_receipt["runs"])
        self.assertEqual(len(explored), first_outside + 1)
        self.assertEqual(len(replays), 1)
        self.assertEqual(replays[0]["replayOf"], first_outside)
        self.assertIn("stopped after repeating outside witness", early_receipt["stopped"])
        self.assertEqual(early_receipt["earlyStop"]["witnessRun"], first_outside)

        checked = schedule_cover.verify(early_receipt, early_records, allowed=["x=2"])
        self.assertEqual((checked["verdict"], checked["complete"]), ("refuted", False))
        self.assertEqual(checked["earlyStop"], {"objective": "first-outside-witness", "witnessRun": first_outside,
                                                "terminal": "x=1 | returned,returned", "replayed": True})
        # An early-stopped search cannot be repurposed for another allowed set or claim coverage.
        with self.assertRaisesRegex(ValueError, "different allowed observations"):
            schedule_cover.verify(early_receipt, early_records, allowed=["x=1", "x=2"])
        with self.assertRaisesRegex(ValueError, "early-stopped exploration cannot be complete"):
            schedule_cover.verify({**early_receipt, "complete": True}, early_records, allowed=["x=2"])

        # With the same policy on LOCKED, no outside terminal occurs, so the full search completes and establishes cover.
        locked_records = []
        locked_core = schedule_explorer.cover(LOCKED.run, 2, locked_records.append, stop_on_outside=["x=2"])
        locked_receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **locked_core}
        self.assertTrue(locked_receipt["complete"])
        self.assertNotIn("earlyStop", locked_receipt)
        self.assertEqual(locked_receipt["searchObjective"], "first-outside-witness")
        locked_checked = schedule_cover.verify(locked_receipt, locked_records, allowed=["x=2"])
        self.assertEqual((locked_checked["verdict"], locked_checked["complete"]), ("established", True))

        # Divergent replay from the initial state leaves the early-stop witness unqualified (open).
        seen_schedules = []

        def flaky_replay(schedule):
            rec = RACY.run(schedule)
            seen_schedules.append(list(schedule))
            if rec["terminal"]["observation"] == "x=1" and seen_schedules.count(rec["choices"]) > 0 and schedule == rec["choices"]:
                rec = copy.deepcopy(rec)
                rec["events"][0]["tail"] = "00"                 # nop local tail difference on replay
            return rec

        flaky_records = []
        flaky_core = schedule_explorer.cover(flaky_replay, 2, flaky_records.append, stop_on_outside=["x=2"])
        flaky_receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **flaky_core}
        self.assertFalse(flaky_receipt["complete"])
        self.assertFalse(flaky_receipt["replays"][0]["repeated"])
        flaky_checked = schedule_cover.verify(flaky_receipt, flaky_records, allowed=["x=2"])
        self.assertEqual(flaky_checked["verdict"], "open")
        self.assertIn("x=1 | returned,returned", flaky_checked["unrepeated"])
        self.assertFalse(flaky_checked["earlyStop"]["replayed"])


class Checker(unittest.TestCase):
    """Each control changes one thing in a complete, accepted exploration; the checker must name it."""

    def setUp(self):
        self.receipt, self.records = covered(RACY)
        schedule_cover.verify(self.receipt, self.records)

    def refused(self, pattern, receipt=None, records=None):
        with self.assertRaisesRegex(ValueError, pattern):
            schedule_cover.verify(receipt or self.receipt, records or self.records)

    def explored(self):
        return [r for r in self.records if "replayOf" not in r]

    def test_the_verdict_follows_the_allowed_observations(self):
        self.assertEqual(schedule_cover.verify(self.receipt, self.records, allowed=["x=1", "x=2"])["verdict"], "established")
        refuted = schedule_cover.verify(self.receipt, self.records, allowed=["x=2"])
        self.assertEqual((refuted["verdict"], refuted["outside"]), ("refuted", ["x=1 | returned,returned"]))

    def test_a_missing_order_is_refused(self):
        lost = next(i for i, r in enumerate(self.explored()) if r["terminal"]["observation"] == "x=1")
        records = [r for i, r in enumerate(self.records) if "replayOf" in r or r["terminal"]["observation"] != "x=1"]
        receipt = copy.deepcopy(self.receipt)
        dropped = len(self.explored()) - len([r for r in records if "replayOf" not in r])
        receipt.update(runs=receipt["runs"] - dropped, transitions=sum(len(r["events"]) for r in records if "replayOf" not in r),
                       terminals=[t for t in receipt["terminals"] if t["observation"] != "x=1"])
        self.assertGreaterEqual(lost, 1)
        self.refused("race at position .* no run takes", receipt, records)

    def test_a_shared_access_inside_a_transition_is_refused(self):
        records = copy.deepcopy(self.records)
        records[0]["events"][0]["tail"] = "2ab5"                 # aload_0, putfield
        self.refused("another thread can see .*0xb5", records=records)
        records = copy.deepcopy(self.records)
        records[0]["preludes"][1] = "b4"
        self.refused("another thread can see", records=records)
        records = copy.deepcopy(self.records)
        records[0]["events"][0]["op"] = 0x60                     # iadd heads nothing
        self.refused("headed by a local instruction", records=records)
        records = copy.deepcopy(self.records)
        for record in records:
            record["preludes"].pop()
        self.refused("prelude", records=records)
        records = copy.deepcopy(self.records)
        for record in records:
            record["events"][0]["tail"] = "b"
        self.refused("opcode", records=records)
        records = copy.deepcopy(self.records)
        del records[0]["events"][0]["at"]
        self.refused("instruction location", records=records)

    def test_a_missing_or_weakened_footprint_is_refused(self):
        for change, pattern in ((lambda e: e.update(fp=[]), "field access with no field"),
                                (lambda e: e.update(op=WRITE, fp=[["f", 120, "Shared.x", "r"]]), "store that is recorded as a read"),
                                (lambda e: e.update(op=0x32, fp=[["f", 120, "Shared.x", "r"]]), "array access with no array"),
                                (lambda e: e.update(op=LOCK, fp=[]), "monitor instruction with no monitor"),
                                (lambda e: e.update(op=0xb6, fp=[]), "neither entered a Java frame"),
                                (lambda e: e.update(op=0xb8, fp=[], call="native java.lang.Thread.sleep0(J)V"), "no registered effect"),
                                (lambda e: e.update(op=0xb6, fp=[], call="native jdk.internal.misc.Unsafe.compareAndSetInt(Ljava/lang/Object;JII)Z"),
                                 "lacks its effect"),
                                (lambda e: e.update(fp=[["z", 1, "r"]]), "unknown footprint entry")):
            records = copy.deepcopy(self.records)
            change(records[0]["events"][1])
            self.refused(pattern, records=records)

    def test_runs_that_disagree_or_were_not_scheduled_as_given_are_refused(self):
        records = copy.deepcopy(self.records)
        records[1]["events"][0]["at"] = "T0.run()V:9"
        self.refused("differs at position 0", records=records)
        records = copy.deepcopy(self.records)
        records[1]["given"] = [1, 1, 1]
        self.refused("did not follow the schedule", records=records)
        records = copy.deepcopy(self.records)
        records[0]["events"][0]["en"] = [1]
        self.refused("not enabled at position 0", records=records)

    def test_enabled_sets_belong_to_the_prefix_and_only_a_refusal_can_skip_a_footprint(self):
        records = copy.deepcopy(self.records)
        for record in records:
            if record["choices"][0] == 1:
                record["events"][0]["en"] = [1]  # consistent within one branch, differs across siblings
        self.refused("differs at position 0", records=records)
        records = copy.deepcopy(self.records)
        for record in records:
            for event in record["events"]:
                event.update(last=True, fp=[])
        self.refused("field access with no field", records=records)

    def test_replay_must_repeat_enabled_and_waiting_actors(self):
        records = []
        core = schedule_explorer.cover(RACY.run, 2, records.append, stop_on_outside=["x=2"])
        receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **core}
        original = records[core["earlyStop"]["witnessRun"]]
        for field in ("disabled", "missing", "different", "boolean"):
            replay = copy.deepcopy(records[-1])
            first = replay["events"][0]
            if field == "disabled":
                first["en"] = [1 - first["a"]]
            elif field == "missing":
                del first["en"]
            elif field == "different":
                first["en"] = [first["a"]]
            else:
                replay["given"][0] = bool(first["a"])
            with self.subTest(field=field):
                self.assertFalse(schedule_explorer.same_execution(original, replay))
                checked = schedule_cover.verify(receipt, [*records[:-1], replay], allowed=["x=2"])
                self.assertFalse(checked["earlyStop"]["replayed"])
                self.assertEqual(checked["verdict"], "open")
        with self.assertRaisesRegex(ValueError, "refusal"):
            schedule_cover.verify({**receipt, "refusal": {"run": 0}}, records)

        receipt, records = covered(OPPOSITE)
        replay = next(r for r in records if "replayOf" in r and r["terminal"]["kind"] == "blocked")
        replay["terminal"]["waiting"][0]["actor"] = 7
        self.assertFalse(schedule_explorer.same_execution(records[replay["replayOf"]], replay))
        self.refused("not run a second time", receipt, records)

    def test_a_receipt_that_says_more_than_its_records_is_refused(self):
        for change, pattern in ((lambda r: r.update(runs=r["runs"] + 1), "other runs"),
                                (lambda r: r.update(transitions=r["transitions"] - 1), "other transitions"),
                                (lambda r: r["terminals"].pop(), "other terminal observations"),
                                (lambda r: r["terminals"][0].update(kind="blocked"), "other terminal observations")):
            receipt = copy.deepcopy(self.receipt)
            change(receipt)
            self.refused(pattern, receipt=receipt)
        self.refused("not run a second time", records=self.explored())
        self.refused("completion flag", receipt={**self.receipt, "complete": "false"})
        receipt = copy.deepcopy(self.receipt)
        receipt["replays"][0]["of"] = 1
        self.refused("different replay schedule", receipt=receipt)
        records = copy.deepcopy(self.records)
        next(r for r in records if "replayOf" in r)["given"] = []
        self.refused("not run a second time", records=records)
        records = copy.deepcopy(self.records)
        next(r for r in records if "replayOf" in r)["events"][0]["at"] = "elsewhere"
        self.refused("not run a second time", records=records)

    def test_shared_prefix_controls_and_strict_replay_invariants(self):
        # 1. Changing an enabled set after a shared prefix (>0) on an independent copy is refused.
        explored = self.explored()
        shared_pair = next((j, pos) for j in range(1, len(explored))
                           for pos in range(1, len(explored[j]["choices"]))
                           if any(explored[i]["choices"][:pos + 1] == explored[j]["choices"][:pos + 1] for i in range(j)))
        run_idx, pos = shared_pair
        changed_enabled = copy.deepcopy(self.records)
        changed_enabled[run_idx]["events"][pos]["en"] = sorted({*changed_enabled[run_idx]["events"][pos]["en"], 0, 1})
        if changed_enabled[run_idx]["events"][pos]["en"] == self.records[run_idx]["events"][pos]["en"]:
            only_chosen = [changed_enabled[run_idx]["events"][pos]["a"]]
            changed_enabled[run_idx]["events"][pos]["en"] = only_chosen
        self.refused(f"run {run_idx} differs at position {pos}", records=changed_enabled)

        # 2. Changed terminal first-witness index in the receipt is refused.
        wrong_index = copy.deepcopy(self.receipt)
        wrong_index["terminals"][-1]["first"] = 0 if wrong_index["terminals"][-1]["first"] != 0 else 1
        self.refused("other terminal observations", receipt=wrong_index)

        # 3. Changed local tail on a replay is refused on a complete search and leaves an incomplete search open.
        changed_tail = copy.deepcopy(self.records)
        replay = next(r for r in changed_tail if "replayOf" in r)
        replay["events"][0]["tail"] = "00"
        self.refused("not run a second time", records=changed_tail)

        early_records = []
        early_core = schedule_explorer.cover(RACY.run, 2, early_records.append, stop_on_outside=["x=2"])
        early_receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **early_core}
        tampered_early = copy.deepcopy(early_records)
        next(r for r in tampered_early if "replayOf" in r)["events"][0]["tail"] = "00"
        open_summary = schedule_cover.verify(early_receipt, tampered_early, allowed=["x=2"])
        self.assertEqual(open_summary["verdict"], "open")
        self.assertIn("x=1 | returned,returned", open_summary["unrepeated"])

        # 4. Changed earlyStop witness index in receipt is refused.
        bad_early_receipt = copy.deepcopy(early_receipt)
        for wrong in (0, True, 1.0):
            bad_early_receipt["earlyStop"]["witnessRun"] = wrong
            with self.assertRaisesRegex(ValueError, "early-stop witness index differs"):
                schedule_cover.verify(bad_early_receipt, early_records, allowed=["x=2"])

        # 5. Conflicting or duplicate replays for the same explored run are refused.
        conflicting = copy.deepcopy(self.records)
        dup = copy.deepcopy(next(r for r in conflicting if "replayOf" in r))
        dup["terminal"]["observation"] = "x=99"
        conflicting.append(dup)
        self.refused("conflicting replay records", records=conflicting)

        # 6. A blocked terminal mislabeled as complete (in explored runs or in a replay) is refused.
        opp_receipt, opp_records = covered(OPPOSITE)
        blocked_idx = next(i for i, r in enumerate(opp_records)
                           if "replayOf" not in r and r["terminal"]["kind"] == "blocked")
        mislabeled_run = copy.deepcopy(opp_records)
        mislabeled_run[blocked_idx]["terminal"]["kind"] = "complete"
        self.refused("no terminal state", receipt=opp_receipt, records=mislabeled_run)

        mislabeled_replay = copy.deepcopy(opp_records)
        blocked_replay = next(r for r in mislabeled_replay if r.get("replayOf") == blocked_idx)
        blocked_replay["terminal"]["kind"] = "complete"
        self.refused("no terminal state", receipt=opp_receipt, records=mislabeled_replay)

        # Even if waiting were cleared on the replay to fake a complete run, terminal kind mismatch disqualifies replay.
        forged_replay = copy.deepcopy(opp_records)
        blocked_replay = next(r for r in forged_replay if r.get("replayOf") == blocked_idx)
        blocked_replay["terminal"]["kind"] = "complete"
        blocked_replay["terminal"]["waiting"] = []
        self.refused("not run a second time", receipt=opp_receipt, records=forged_replay)

    def test_dependence_is_by_object_field_monitor_and_permit(self):
        d = schedule_cover.depends
        field, other, same_read = ["f", 7, "A.x", "w"], ["f", 8, "A.x", "w"], ["f", 7, "A.x", "r"]
        self.assertTrue(d([field], [same_read]))
        self.assertFalse(d([same_read], [same_read]))
        self.assertFalse(d([field], [other]))
        self.assertFalse(d([field], [["f", 7, "A.y", "w"]]))
        self.assertTrue(d([["u", 7, "compareAndSetInt", "rw", "object"]], [same_read]))            # an unsafe access of the same object
        self.assertFalse(d([["u", 9, "compareAndSetInt", "rw", "object"]], [same_read]))
        self.assertTrue(d([["u", -1, "putInt", "w", ""]], [same_read]))                            # of an object nobody told
        self.assertTrue(d([["F", "Sub.x", "w"]], [same_read]))                                     # the same field name, whichever class names it
        self.assertFalse(d([["F", "Sub.z", "w"]], [same_read]))
        self.assertTrue(d([["s", "A.count", "w"]], [["u", 3, "getInt", "r", "class:A"]]))
        self.assertFalse(d([["s", "A.count", "w"]], [["u", 3, "getInt", "r", "class:B"]]))
        self.assertTrue(d([["a", "a", "w", 5]], [["a", "a", "r", -1]]))
        self.assertFalse(d([["a", "a", "w", 5]], [["a", "a", "r", 6]]))
        self.assertFalse(d([["a", "i", "w", -1]], [["a", "b", "r", -1]]))
        self.assertTrue(d([["a", "*", "w", 5]], [["u", 5, "getReferenceVolatile", "r", "array"]]))
        self.assertFalse(d([["a", "a", "w", 5]], [field]))
        self.assertTrue(d([["m", 4, "rel"]], [["m", 4, "try"]]))
        self.assertFalse(d([["m", 4, "acq"]], [["m", 5, "acq"]]))
        self.assertFalse(d([["m", -1, "re"]], [["m", -1, "re"]]))
        self.assertTrue(d([["p", 1, "unpark"]], [["p", 1, "park"]]))
        self.assertFalse(d([["p", 1, "unpark"]], [["p", 0, "park"]]))
        # the explorer's own relation is the same one, written a second time
        rng = random.Random(7)
        entries = [field, other, same_read, ["f", 7, "A.y", "w"], ["u", 7, "putInt", "w", "object"], ["u", -1, "getInt", "r", ""],
                   ["u", 5, "getReference", "r", "array"], ["u", 3, "getInt", "rw", "class:A"], ["F", "Sub.x", "w"], ["F", "B.y", "r"],
                   ["s", "A.count", "w"], ["s", "A.count", "r"], ["s", "B.count", "w"], ["a", "a", "w", 5], ["a", "a", "r", -1], ["a", "*", "w", 6],
                   ["a", "i", "r", 5], ["m", 4, "acq"], ["m", 4, "rel"], ["m", 5, "try"], ["m", -1, "re"], ["p", 0, "park"], ["p", 1, "unpark"]]
        for _ in range(3000):
            x, y = [rng.choice(entries) for _ in range(rng.randint(1, 2))], [rng.choice(entries) for _ in range(rng.randint(1, 2))]
            self.assertEqual(schedule_explorer.dependent(x, y), d(x, y), (x, y))
            self.assertEqual(d(x, y), d(y, x), (x, y))


def jdk_with_debugger():
    home = runtime_jdk.build_home()
    if not home:
        return None
    listed = subprocess.run([str(Path(home) / "bin/java"), "--list-modules"], capture_output=True, text=True)
    return home if "jdk.jdi" in listed.stdout else None


class OnTheJvm(unittest.TestCase):
    @cost("tool")
    def test_one_schedule_of_the_racy_counter_loses_an_update_on_the_jvm(self):
        jdk = jdk_with_debugger()
        if not jdk:
            self.skipTest("no JDK with the debugger interface")
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            controller, launcher = schedule_explorer.build(jdk, work / "build")
            subprocess.run([str(Path(jdk) / "bin/javac"), "-nowarn", "-d", str(work / "classes"), str(FIXTURES / "RacyCounter.java")], check=True)
            classpath = f"{launcher}:{work / 'classes'}"
            serial = schedule_explorer.one_run(jdk, controller, classpath, "RacyCounter", 2, [], work / "serial.json")
            self.assertEqual((serial["terminal"]["kind"], serial["terminal"]["observation"]), ("complete", "count=2"))
            reads = [i for i, e in enumerate(serial["events"]) if e["a"] == 0 and e["op"] == READ]
            cut = reads[0] + 1                                  # actor 0 has read the count and not stored it yet
            lost = schedule_explorer.one_run(jdk, controller, classpath, "RacyCounter", 2, [0] * cut + [1] * (len(serial["events"]) // 2),
                                             work / "lost.json")
            self.assertEqual(lost["terminal"]["observation"], "count=1")
            stores = [e for e in lost["events"] if e["op"] == WRITE]
            self.assertEqual([e["fp"][0][0] for e in stores], ["f", "f"])
            self.assertEqual(len({e["fp"][0][1] for e in stores}), 1)       # both stores name the one counter object
            self.assertEqual(lost["identityChecks"][0], lost["identityChecks"][1])
            for event in lost["events"]:
                schedule_cover._footprint(event)
                schedule_cover._local(event["tail"], event["at"])

    @cost("tool")
    def test_a_native_method_a_method_handle_links_to_has_its_own_registered_effect(self):
        jdk = jdk_with_debugger()
        if not jdk:
            self.skipTest("no JDK with the debugger interface")
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            controller, launcher = schedule_explorer.build(jdk, work / "build")
            subprocess.run([str(Path(jdk) / "bin/javac"), "-nowarn", "-d", str(work / "classes"), str(FIXTURES / "RecordEquals.java")], check=True)
            run = schedule_explorer.one_run(jdk, controller, f"{launcher}:{work / 'classes'}", "RecordEquals", 1, [], work / "run.json")
            self.assertEqual((run["terminal"]["kind"], run["terminal"].get("observation")), ("complete", "equal=true"), run["terminal"])
            # the record's own equals was stepped, and the one call that ran no Java frame is named by the method it reached
            self.assertTrue(any(e["at"].startswith("RecordEquals$Key.equals(") for e in run["events"]))
            linked = [e["call"] for e in run["events"] if "linked by" in (e.get("call") or "")]
            self.assertEqual(linked, ["native java.lang.Class.isInstance(Ljava/lang/Object;)Z linked by java.lang.invoke.MethodHandle.linkToSpecial"])
            for event in run["events"]:
                schedule_cover._footprint(event)
                schedule_cover._local(event["tail"], event["at"])
        # the checker reads the effect from the method named, and still refuses a linker call that names none
        self.assertIsNone(schedule_cover.native_effect(linked[0]))
        with self.assertRaisesRegex(ValueError, "no registered effect"):
            schedule_cover.native_effect("native java.lang.invoke.MethodHandle.linkToSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/invoke/MemberName;)I")

    @cost("tool")
    def test_a_field_of_a_hidden_class_is_reported_with_its_object(self):
        jdk = jdk_with_debugger()
        if not jdk:
            self.skipTest("no JDK with the debugger interface")
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            controller, launcher = schedule_explorer.build(jdk, work / "build")
            subprocess.run([str(Path(jdk) / "bin/javac"), "-nowarn", "-d", str(work / "classes"), str(FIXTURES / "LambdaField.java")], check=True)
            run = schedule_explorer.one_run(jdk, controller, f"{launcher}:{work / 'classes'}", "LambdaField", 2, [], work / "run.json")
            self.assertEqual((run["terminal"]["kind"], run["terminal"].get("observation")), ("complete", "seen=1 counter=1"), run["terminal"])
            # a lambda's class is hidden: its constructor stores what it captured and its method reads it, and both name the lambda object
            captured = [e for e in run["events"] if "$$Lambda/hidden." in e["at"] and e["op"] in (READ, WRITE)]
            self.assertEqual([e["op"] for e in captured], [WRITE, READ])
            self.assertEqual([[entry[0] for entry in e["fp"]] for e in captured], [["f"], ["f"]])
            self.assertEqual(len({e["fp"][0][1] for e in captured}), 1)
            # so the other actor's compare-and-set of a counter the lambda never sees races with neither: no other order is asked for
            self.assertEqual(schedule_explorer.requests(run["events"], 2), [])
            for event in run["events"]:
                schedule_cover._footprint(event)
                schedule_cover._local(event["tail"], event["at"])

    @cost("tool")
    def test_explore_case_rejects_scenario_helper_shadowing_a_project_class(self):
        import zipfile

        jdk = jdk_with_debugger()
        if not jdk:
            self.skipTest("no JDK with the debugger interface")
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            lib_src = work / "lib/pkg/Target.java"
            lib_src.parent.mkdir(parents=True)
            lib_src.write_text("package pkg;\npublic final class Target { public static int v() { return 1; } }\n")
            lib_classes = work / "lib-classes"
            lib_classes.mkdir()
            subprocess.run([str(Path(jdk) / "bin/javac"), "-nowarn", "-d", str(lib_classes), str(lib_src)], check=True)
            jar_path = work / "project.jar"
            with zipfile.ZipFile(jar_path, "w") as zf:
                zf.write(lib_classes / "pkg/Target.class", "pkg/Target.class")

            scen_src = work / "scen/ShadowScenario.java"
            scen_src.parent.mkdir(parents=True)
            scen_src.write_text(
                "public final class ShadowScenario {\n"
                "  public void actor0() { pkg.Target.v(); }\n"
                "  public String observe() { return String.valueOf(pkg.Target.v()); }\n"
                "}\n"
            )
            helper_src = work / "scen/Target.java"
            helper_src.write_text("package pkg;\npublic final class Target { public static int v() { return 99; } }\n")
            with self.assertRaisesRegex(schedule_explorer.Stop, "did not compile the scenario class"):
                schedule_explorer.explore_case(jdk, [scen_src], "pkg.Target", 1,
                                               [{"file": str(jar_path), "role": "original"}], work / "missing")
            with self.assertRaisesRegex(schedule_explorer.Stop, r"shadows classpath class pkg/Target\.class"):
                schedule_explorer.explore_case(
                    jdk,
                    [scen_src, helper_src],
                    "ShadowScenario",
                    1,
                    [{"file": str(jar_path), "role": "original"}],
                    work / "out",
                )

    @cost("proof", "explores every schedule of five fixtures on the JVM and a blinded control, ~1 min; "
                   "proxy: Search.test_every_terminal_of_random_programs_is_reached_and_the_checker_agrees")
    def test_every_schedule_of_the_fixtures_and_the_blinded_control(self):
        # A proxy cannot show this: the search and the checker are tested above on programs, the controller on one
        # schedule; only the JVM shows that the two agree on what the original instructions do under every order.
        jdk = jdk_with_debugger()
        if not jdk:
            self.skipTest("no JDK with the debugger interface")
        expected = {"RacyCounter": (2, {"count=1": "complete", "count=2": "complete"}),
                    "LockedCounter": (2, {"count=2": "complete"}),
                    "AtomicCounter": (2, {"both=2 split=2": "complete", "both=2 split=1": "complete"}),
                    "OppositeLocks": (2, {"entered=2": "complete", "entered=0": "blocked"}),
                    "SelfWait": (1, {"done=false": "blocked"})}
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            subprocess.run([str(Path(jdk) / "bin/javac"), "-nowarn", "-d", str(work / "classes"), *map(str, sorted(FIXTURES.glob("*.java")))], check=True)
            for scenario, (actors, terminals) in expected.items():
                receipt = schedule_explorer.explore(jdk, str(work / "classes"), scenario, actors, work / scenario)
                self.assertTrue(receipt["complete"], (scenario, receipt["refusal"], receipt["stopped"]))
                self.assertEqual({t["observation"]: t["kind"] for t in receipt["terminals"]}, terminals, scenario)
                summary = schedule_explorer.check(work / scenario, allowed=sorted(terminals))
                self.assertEqual((summary["verdict"], summary["complete"]), ("established", True), scenario)
            waiting = json.loads((work / "SelfWait/receipt.json").read_text())["terminals"][0]["waiting"][0]
            task = waiting["object"]
            self.assertEqual((waiting["on"], waiting["type"]), ("park", "java.util.concurrent.FutureTask"))
            self.assertIn(task, [this for where, this in waiting["frames"] if where.startswith("java.util.concurrent.FutureTask.run()V")])
            # the control: a controller told not to stop at field stores reports one count, and the checker refuses its records
            blind = schedule_explorer.explore(jdk, str(work / "classes"), "RacyCounter", 2, work / "blind", blind=[WRITE])
            self.assertEqual([t["observation"] for t in blind["terminals"]], ["count=2"])
            with self.assertRaisesRegex(ValueError, "another thread can see .*0xb5"):
                schedule_explorer.check(work / "blind")
            # and records with one order taken out are refused as well
            shutil.copytree(work / "RacyCounter", work / "short")
            with gzip.open(work / "short/runs.jsonl.gz", "rt") as lines:
                records = [json.loads(line) for line in lines]
            receipt = json.loads((work / "short/receipt.json").read_text())
            kept = [r for r in records if "replayOf" in r or r["terminal"]["observation"] != "count=1"]
            receipt.update(runs=len([r for r in kept if "replayOf" not in r]), transitions=sum(len(r["events"]) for r in kept if "replayOf" not in r),
                           terminals=[t for t in receipt["terminals"] if t["observation"] != "count=1"])
            with self.assertRaisesRegex(ValueError, "no run takes"):
                schedule_cover.verify(receipt, kept)


if __name__ == "__main__":
    unittest.main()
