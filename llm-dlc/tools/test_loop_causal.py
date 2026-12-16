"""Compare the script's ordered context replay with the independent v1 reader."""
from random import Random
import unittest
from unittest.mock import patch

from loop_review import digest, encode, native, session_case, session_replay as reference, sessions


def start(n, brief, session, tokens, *, phase="review", hand="compact", previous=None, **fields):
    prior = previous or session
    event = None
    if hand:
        did = reference.handover_policy.handover_decision(hand, tokens, 5000)[0]
        event = dict(session=prior, contextTokens=tokens, compactedSince=False,
                     setting=hand, threshold=5000, did=did)
    return dict(sequence=n, brief=brief, run=f"run-{n}", phase=phase, handover=event,
                time="2026-12-15T00:00:00Z", session=session, locator=f"queue:{n}", sha256=f"{n:064x}", **fields)


def history(starts):
    data = dict(schema=reference.HISTORY, revision="a" * 40, starts=starts,
                eventSha256=[f"{n:064x}" for n in range(1, starts[-1]["sequence"] + 1)])
    reference.validate(data)
    return data


class CausalReplay(unittest.TestCase):
    def test_compaction_supersedes_a_retained_measurement_without_erasing_it(self):
        data = history([start(1, "a", "a" * 64, 4000)])
        hand = data["starts"][0]["handover"]
        hand["compactedSince"] = True
        policy = dict(reference.BASE, threshold=3000)
        session_case.validate(data)
        snapshot = sessions.replay(data, policy, 1)
        report = reference.report(data, "pin", snapshot)
        self.assertEqual(report["summary"]["preserved"], 1)
        self.assertEqual(report["rows"][0]["handover"]["contextTokens"], 4000)
        case = session_case.freeze(report, snapshot)
        self.assertTrue(session_case.compare(case, data)["matched"])
        hand["contextTokens"] = None
        self.assertNotEqual(snapshot["prefixSha256"], reference.prefix(data, 1))
        for bad in (True, -1, 1.0):
            hand["contextTokens"] = bad
            with self.assertRaisesRegex(ValueError, "invalid handover"):
                session_case.validate(data)

    def test_unsupported_measurement_is_checked_only_on_the_recorded_branch(self):
        parent, child, other = ("a" * 64, "b" * 64, "c" * 64)
        data = history([start(2, "a", child, 4000, forkOf=parent, override=True),
                        start(3, "b", parent, 42), start(5, "c", child, 4123),
                        start(8, "c", other, None, phase="final", hand=None)])
        policy = dict(reference.BASE, threshold=4000)
        expected = reference.replay(data, policy, 8)
        with patch.object(reference, "action", wraps=reference.action) as action:
            actual = sessions.replay(data, policy, 8)
        self.assertEqual(encode(actual), encode(expected))
        self.assertEqual([bound for (h, bound), _ in action.call_args_list if h["contextTokens"] == 4123], [5000])
        rows = actual["state"]["decisions"]
        self.assertEqual([r["outcome"] for r in rows], ["unknown", "preserved", "dependent", "dependent"])
        self.assertEqual((rows[-1]["blockedBy"], rows[-1]["via"]), (2, 5))
        data["starts"][2]["handover"]["did"] = "compact-first"
        with self.assertRaisesRegex(ValueError, "differs at event 5"):
            sessions.replay(data, policy, 8)

    def test_a_fork_reads_its_parent_and_can_still_change_a_distinct_prior_session(self):
        prior, parent, child = ("a" * 64, "b" * 64, "c" * 64)
        data = history([start(1, "first", prior, 100),
                        start(2, "proving", child, 6000, hand="new", previous=prior, forkOf=parent, override=True),
                        start(3, "own", prior, 4010), start(4, "other", parent, 4000)])
        policy = dict(reference.BASE, threshold=7000)
        session_case.validate(data)
        earlier = reference.replay(data, policy, 1)
        prefix = sessions.replay(data, policy, 2, earlier)
        result = sessions.replay(data, policy, 4, prefix)
        self.assertEqual(encode(result), encode(session_case.replay(data, policy, 4)))
        rows = result["state"]["decisions"]
        self.assertEqual([r["outcome"] for r in rows], ["preserved", "unknown", "dependent", "preserved"])
        self.assertEqual((rows[2]["blockedBy"], rows[2]["via"]), (2, 2))
        self.assertNotIn("session/" + parent, result["state"]["blocked"])
        with self.assertRaisesRegex(ValueError, "incompatible"):
            sessions.replay(data, policy, 4, reference.replay(data, policy, 2))
        for invalid in ([0, 1], [1, 3], [2, 1], [True, 2]):
            state = dict(prefix["state"], blocked={"session/" + prior: invalid})
            bad = dict(prefix, state=state, stateSha256=digest(encode(state)))
            with self.assertRaisesRegex(ValueError, "snapshot cause"):
                sessions.replay(data, policy, 4, bad)
        data["starts"][1]["forkOf"] = child
        with self.assertRaisesRegex(ValueError, "fork"):
            session_case.validate(data)

    def test_changed_live_rule_and_large_counts_still_go_through_the_reader(self):
        data = history([start(1, "a", "a" * 64, 4000)])
        policy = dict(reference.BASE, threshold=4000)
        original = reference.handover_policy.handover_decision

        def strict(setting, context, threshold, compacted):
            return original(setting, context, threshold + 1, compacted)

        with patch.object(reference.handover_policy, "handover_decision", strict):
            row, = sessions.replay(data, policy, 1)["state"]["decisions"]
            self.assertEqual(row["outcome"], "preserved")
        with patch.object(native, "query", side_effect=AssertionError):
            wide = dict(policy, threshold=1 << 80)
            self.assertEqual(sessions.replay(data, wide, 1), reference.replay(data, wide, 1))

    def test_generated_handover_forks_and_warm_suffixes_match_full_scalar_history(self):
        rng = Random(2049)
        pool = [f"{n:064x}" for n in range(20)]
        starts = [start(1, "first", pool[0], 4000)]
        for n in range(3, 122, 2):
            session, fork, other = rng.sample(pool, 3)
            setting = rng.choice(["compact", "new", None, "off"])
            count = None if setting == "off" else rng.choice([None, 2000, 4000, 5000])
            prior = other if setting == "new" and count == 5000 else session
            fields = dict(override=True, forkOf=fork) if rng.randrange(5) == 0 else {}
            starts.append(start(n, f"b{rng.randrange(20)}", session, count, previous=prior, hand=setting,
                                phase=rng.choice(["domain", "review", None]), **fields))
        data = history(starts)
        policies = [reference.BASE, *(dict(reference.BASE, threshold=n) for n in (2000, 4000, 5000, 5001))]
        with patch.object(native, "query", wraps=native.query) as invoke:
            variants = sessions._replays(data, policies, 121)
        if native.library():
            self.assertEqual(invoke.call_count, 1)
        self.assertEqual(encode(variants), encode([session_case.replay(data, p, 121) for p in policies]))
        for bound in (2000, 4000, 5000, 5001):
            for phase in ("review", "all"):
                policy = dict(reference.BASE, threshold=bound, phase=phase, allow=["review"])
                expected = session_case.replay(data, policy, 121)
                with patch.object(native, "query", wraps=native.query) as invoke:
                    first = sessions.replay(data, policy, 60)
                    actual = sessions.replay(data, policy, 121, first)
                if native.library():
                    self.assertEqual(invoke.call_count, 2)
                self.assertEqual(encode(actual), encode(expected))


if __name__ == "__main__":
    unittest.main()
