"""End-to-end contracts shared by the in-process engine and the portable reader."""
from random import Random
import unittest
from unittest import mock

from loop_review import dependencies, digest, encode, native, path_graph, turn_protocol, turns


class ReviewEngine(unittest.TestCase):
    def test_the_same_projection_can_gain_supplemental_paths(self):
        # The supplemental inventory has its own positions, even if the
        # upstream worker topology and first few references did not change.
        graph = dependencies.Index({"read": dict(needs=["setup"]), "unrelated": dict(needs=[]),
                                    "setup": dict(needs=[])})
        questions = [dict(needs=["read"])]
        self.assertEqual(graph.consumers(["setup"], questions), {"setup": [0]})
        questions.extend(dict(needs=["setup"]) for _ in range(38))
        self.assertEqual(graph.consumers(["setup", "setup"], questions)["setup"], list(range(39)))
        self.assertEqual(graph.sweep([["setup"], ["read"], ["unrelated"], []], questions),
                         [list(range(39)), [0], [], []])
        with mock.patch.object(native, "PAIR_LIMIT", 2):
            self.assertEqual(graph.sweep([["read"], ["setup"], [], ["read"]], questions),
                             [[0], list(range(39)), [], [0]])
            self.assertEqual(graph.consumers(["read", "unrelated", "setup"], questions)["setup"], list(range(39)))
        self.assertEqual(graph.routes(["setup"], questions[:2]), [["setup", "read"], ["setup"]])
        with self.assertRaisesRegex(ValueError, "unknown dependency"):
            graph.sweep([["missing"]], questions)
        with self.assertRaisesRegex(ValueError, "unknown dependency"):
            path_graph.consequences(dict(nodes={}, questions=[dict(needs=["absent"])]), dependencies.Index({}), {})
        with self.assertRaises(ValueError):
            dependencies.Index({"job": dict(needs=["job"])})

    def test_generated_edits_match_forward_reverse_and_scalar_replay(self):
        random = Random(410)
        keys = list(range(94))
        nodes = {k: dict(needs=random.sample(range(k), min(k, random.randrange(5))))
                 for k in random.sample(keys, len(keys))}
        graph = dependencies.Index(nodes)
        with mock.patch.object(native, "library", return_value=None):
            reference = dependencies.Index(nodes)
        self.assertEqual(list(graph), list(reference))
        questions = [dict(needs=random.sample(keys, random.randrange(4))) for _ in range(129)]
        users = graph.consumers(keys, questions)
        self.assertEqual(users, reference.consumers(keys, questions))
        edits = [random.sample(keys, random.randrange(6)) for _ in range(131)]
        reached = graph.sweep(edits, questions)
        self.assertEqual(reached, reference.sweep(edits, questions))
        for changed, hits in zip(edits, reached, strict=True):
            self.assertEqual(hits, sorted({i for k in changed for i in users[k]}))
            marks = dict(graph.propagate(changed, [13, 31]))
            self.assertEqual(marks, dict(reference.propagate(changed, [13, 31])))
            self.assertEqual(hits, [i for i, q in enumerate(questions) if any(marks[k] & 1 for k in q["needs"])])
        self.assertEqual(graph.routes([2, 7], questions), reference.routes([2, 7], questions))

    def test_stream_keeps_the_first_interruption_and_only_a_supported_reply(self):
        a, b = digest(b"thread"), digest(b"answer")
        request = dict(resume=a)
        prefix = [["thread", a], ["start"]]
        finish = [["message", b], ["complete"]]
        for events in ([], prefix, prefix + finish, prefix + finish + [["error"]],
                       prefix + [["begin", a], ["end", a]] + finish, prefix + [["begin", a]] + finish,
                       prefix + [["message", b], ["item"], ["complete"]],
                       prefix + [["failed"], ["invalid"]], prefix + [["end", a]] + finish,
                       prefix + [["begin", a], ["begin", a]] + finish, [["thread", b], ["start"]] + finish):
            for code in (0, 1):
                result = dict(events=events, stream=b, answer=b, exit=code, success=True, elapsedNs=12)
                self.assertEqual(turn_protocol.assess(request, result), turn_protocol._portable(request, result))
        for event in (["begin"], ["thread", "wrong"], [], ["start", a], ["missing"]):
            with self.assertRaises(ValueError):
                turn_protocol.assess(request, dict(result, events=[event]))

    def test_signed_prompt_fork_reproduces_with_or_without_native_code(self):
        receipts, proposal = turns.example()
        rows, pin = turns._history(receipts)
        report = turns.compare(rows, pin, proposal)
        self.assertEqual(digest(encode(report)), "75d8595de052c5e16864a7de513c3386d0589fda0462da1c571b663f37ce809e")
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(report, turns.compare(*turns._history(receipts), proposal))
        self.assertEqual([r["number"] for r in report["rows"] if r["historicalReply"]], [1, 4, 8])
        with self.assertRaisesRegex(ValueError, "earlier gap"):
            turns.compare(rows, pin, dict(proposal, at=7))

    def test_reconcile_every_cut_of_a_delivery_with_an_uneven_final_batch(self):
        from loop_review import outbox

        rows = [dict(id=str(n), evidence=dict(commitment=digest(encode(n))),
                     delivery=dict(open=False, before=False, after=n % 2 == 0)) for n in range(5)]
        report = dict(rows=rows, inbox=dict(linked=5), summary=dict(violations=0))
        with self.assertRaisesRegex(ValueError, "duplicate inbox effect"):
            outbox.plan(dict(report, rows=[*rows, rows[0]]), 2)
        journal = outbox.Journal(outbox.plan(report, 2))
        outputs = {}

        def check():
            packet = journal.packet(outputs)
            result = outbox.verify(report, packet)
            with mock.patch.object(native, "library", return_value=None):
                self.assertEqual(result, outbox.verify(report, packet))
            return result

        self.assertEqual(check()["pending"], 0)
        with self.assertRaises(ValueError):
            outbox.verify(report, dict(journal.packet({}), events={}))
        while journal.done < len(rows):
            journal.apply(journal.proposal())
            check()
            batch = journal.expected()
            for key, sha in batch.items():
                outputs[key] = sha
                result = check()
                self.assertEqual(result["acknowledged"], journal.done)
                self.assertFalse(result["complete"])
                self.assertEqual(result["pending"], len(batch))
            journal.apply(journal.proposal(batch))
            check()
        self.assertEqual((check()["flagged"], check()["complete"]), (3, True))
        wrong = journal.packet(outputs)
        wrong["outputs"][key] = digest(b"other")
        with self.assertRaisesRegex(ValueError, "missing|conflicting"):
            outbox.verify(report, wrong)
        start = journal.events[0]
        for event in (dict(start, position=True), dict(start, previous=digest(b"other")),
                      dict(start, requests=start["requests"][::-1]),
                      dict(start, requests=[dict(start["requests"][0], flagged=1), start["requests"][1]])):
            packet = dict(journal.packet(outputs), events=[event], head=digest(encode(event)), outputs={})
            with self.assertRaises(ValueError):
                outbox.verify(report, packet)

    def test_minimum_uses_union_costs_and_stable_ties_against_all_subsets(self):
        from itertools import combinations
        from loop_review import scope_minimum

        random = Random(408)
        for _ in range(100):
            ids = random.sample(range(300), random.randrange(1, 9))
            weights = {i: random.randrange(5) for i in ids}

            def domain():
                return {i: set(random.sample(range(10), random.randrange(6))) for i in ids}

            hits, primary, extra, reach = domain(), domain(), domain(), domain()

            def union(domain, choice):
                return set().union(*(domain[i] for i in choice))

            def score(choice):
                return (*(len(union(d, choice)) for d in (primary, extra, reach)),
                        sum(weights[i] for i in choice), len(choice), choice)

            target = union(hits, ids)
            feasible = (c for n in range(len(ids) + 1) for c in combinations(sorted(ids), n)
                        if union(hits, c) == target)
            expected = min(feasible, key=score)
            kwargs = dict(outcomes=primary, extra=extra, reach=reach)
            self.assertEqual(scope_minimum.cover(hits, weights, **kwargs), expected)
            self.assertEqual(scope_minimum._portable(hits, weights, **kwargs), expected)
