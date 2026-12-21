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
    def test_threshold_page_shares_job_evidence_and_preserves_exact_policy_text(self):
        import json
        from loop_review import session_page

        boundary = (1 << 63) + 25
        data = history([start(1, "first", "a" * 64, boundary), start(2, "next", "a" * 64, 4000)])
        links = dict(groups={"1": [dict(id="only-job", outcome="intended", status="passed")]},
                     total=1, historySha256="j", reportSha256="r", unexpected=0, preparation=0, unlinked=0, repeated=0)
        with patch.object(sessions.downstream, "read_with_gaps", return_value=(links, 2)):
            forks = sessions.Forks(data, boundary - 1, boundary + 2, jobs=("history", "receipt"))
        survey = forks.ranges()
        report = forks.select(boundary)
        variants = sessions.alternatives(data, survey["historySha256"], report, links, survey)
        snapshot = sessions.replay(data, report["policy"], 2)
        case = session_case.freeze(report, snapshot)
        before = encode([report, variants, case, survey])

        def render():
            return session_page.render(report, digest(encode(report)), case, variants, survey=survey)

        page = render()
        self.assertEqual(encode([report, variants, case, survey]), before)
        self.assertEqual(page.count("only-job"), 1)
        view = json.loads(page.split('id="report" type="application/json">')[1].split("</script>")[0])
        self.assertEqual(view["survey"]["pin"], forks.sha256)
        self.assertEqual(view["survey"]["ranges"][1]["low"], str(boundary + 1))
        self.assertEqual(view["policy"]["threshold"], str(boundary))
        self.assertEqual(view["rows"][0]["handover"]["contextTokens"], str(boundary))
        alt = next(v for v in view["alternatives"] if v["policy"]["threshold"] == str(boundary + 1))
        self.assertEqual(alt["reportSha256"], digest(encode(forks.select(boundary + 1))))
        self.assertEqual(alt["jobs"]["groups"], {"1": dict(outcome="blocked")})
        self.assertEqual(json.loads(alt["caseText"])["policy"]["threshold"], boundary + 1)
        variants[0]["jobs"]["groups"]["1"]["items"] = []
        with self.assertRaisesRegex(ValueError, "different job evidence"):
            render()

    def test_prepared_session_surveys_keep_the_checked_history_and_attachments(self):
        large = 1 << 80
        data = history([start(1, "first", "a" * 64, large), start(2, "next", "a" * 64, 4000)])
        links = dict(groups={"1": [dict(outcome="intended", status="passed")]}, total=1, historySha256="j",
                     reportSha256="r", unexpected=0, preparation=0, unlinked=0, repeated=0)
        with patch.object(sessions.downstream, "read_with_gaps", return_value=(links, 0)) as load:
            forks = sessions.Forks(data, large - 1, large + 2, jobs=("history", "receipt"), audit=True)
            data["starts"][0]["handover"]["contextTokens"] = 0
            bands = forks.ranges()
            self.assertEqual([b["low"] for b in bands["ranges"]], [large - 1, large + 1])
            self.assertEqual(forks.sha256, digest(encode(bands)))
            bands["allow"].append("review")
            before = forks.select(large, expect_ranges=forks.sha256)
            self.assertEqual(before["jobs"]["available"], 1)
            before["jobs"]["groups"]["1"]["items"][0]["status"] = "failed"
            before["rows"][0]["handover"]["contextTokens"] = 2
            after = forks.select(large + 1)
            self.assertEqual(after["rows"][0]["handover"]["contextTokens"], large)
            self.assertEqual(after["jobs"]["openPasses"], 1)
            self.assertEqual(after["summary"]["unexpected"], 1)
            self.assertEqual(after["summary"]["dependent"], 1)
            self.assertEqual(load.call_count, 1)
            with self.assertRaisesRegex(ValueError, "pin"):
                forks.select(large, expect_ranges=digest(encode(bands)))
            with self.assertRaisesRegex(ValueError, "outside"):
                forks.select(large + 3)

    def test_interval_replay_keeps_a_boundary_even_when_counts_and_first_do_not_move(self):
        a, b, c = ("a" * 64, "b" * 64, "c" * 64)
        data = history([start(1, "first", a, 4999), start(3, "next", b, 4000), start(4, "other", c, 4000)])
        data["starts"][2]["handover"].update(threshold=3000, did="compact-first")
        result = sessions.ranges(data, 2000, 4999, allow=["review"], audit=True)
        left, right = result["ranges"]
        self.assertEqual(left["summary"], right["summary"])
        self.assertEqual((left["summary"]["first"], left["high"], right["low"]), (1, 4000, 4001))
        if native.library():
            # Erase the internal boundary. Both endpoint totals still
            # match. The independent audit must notice the state swap.
            query = native.query

            def merge(request):
                (low, _, first, totals), (_, high, _, _) = query(request)
                return [(low, high, first, totals)]

            with patch.object(native, "query", merge), self.assertRaisesRegex(ValueError, "independent replay"):
                sessions.ranges(data, 2000, 4999, allow=["review"], audit=True)
        for invalid in (True, 1000.0, 999, 5000):
            with self.assertRaises(ValueError):
                sessions.ranges(data, invalid, 4999)
        original = reference.handover_policy.handover_decision

        def strict_once(setting, context, threshold, compacted):
            return original(setting, context, threshold + int(context == 4999), compacted)

        with patch.object(reference.handover_policy, "handover_decision", strict_once):
            with self.assertRaisesRegex(ValueError, "inclusive"):
                sessions.ranges(data, 3000, 6000)

    def test_thresholds_preserve_every_start_and_count_linked_measurements(self):
        a, b, c = ("a" * 64, "b" * 64, "c" * 64)
        data = history([start(1, "first", a, 4000), start(3, "next", a, 3000),
                        start(4, "last", b, None, hand=None), start(6, "fork", c, 2500, override=True, forkOf=b),
                        start(7, "parent", b, 3500), start(9, "child", c, 4500)])
        jobs = {str(n): [dict(outcome="intended", status="passed")] for n in (3, 4, 6, 7, 9)}
        links = dict(groups=jobs, total=9, historySha256="j", reportSha256="r", unexpected=0,
                     preparation=0, unlinked=3, repeated=1)
        with patch.object(sessions.downstream, "read_with_gaps", return_value=(links, 3)):
            survey = sessions.ranges(data, 1000, 6000, jobs=("history", "receipt"), through=8)
            with patch.object(native, "library", return_value=None):
                portable = sessions.ranges(data, 1000, 6000, jobs=("history", "receipt"), through=8)
            self.assertEqual(encode(survey), encode(portable))
        self.assertEqual(survey["jobs"]["sourceGaps"], 3)
        self.assertEqual([r["low"] for r in survey["ranges"]], [1000, 3501, 4001])
        early, middle, late = [r["jobs"] for r in survey["ranges"]]
        self.assertEqual((early["unassessed"], early["lost"], early["openPasses"]), (2, 2, 2))
        self.assertEqual((middle["lost"], late["assessed"], late["later"]), (1, 2, 1))
        data["starts"][1]["handover"]["did"] = "compact-first"
        with self.assertRaisesRegex(ValueError, "differs at event 3"):
            sessions.ranges(data, 1000, 1500)
        for bad in (1, 1.0, "false", [], None):
            data["starts"][1]["override"] = bad
            with self.assertRaisesRegex(ValueError, "override"):
                session_case.validate(data)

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
