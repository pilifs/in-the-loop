"""Evidence, independent assessments, and change over observation windows."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from itl_inference import HEADER, Ledger, decode, encode, main, pin, route_path, upstream_path

CHECKOUT = Path(__file__).resolve().parents[2]
if CHECKOUT.name == "core" and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
CASES = CHECKOUT / "briefs/artifacts/getintheloop-discovery-north-star/cases.json"


def fixture(data, *, withheld=False):
    h = Ledger()
    for r in data["cases"][:4]:
        fields = {k: v for k, v in r.items() if v is not None and not k.endswith("_gap") and k != "id"}
        gaps = {k[:-4]: v for k, v in r.items() if k.endswith("_gap")}
        if withheld and r["id"] == "A":
            del fields["reply"]
            gaps["reply"] = "withheld"
        h.add(r["id"], "case", "synthetic", facts=fields, gaps=gaps)
    return h


def query(h):
    return h.search("case", "reply", "eq", "unsupported_layout")


def draft(h):
    return dict(question=query(h).answer()["question"], reviewer="editor", cites=[["B", "artifact"]],
                interpretation="Keep the variant.", challenge="Has anyone reused it?", experiment="Track reuse.")


class Inference(unittest.TestCase):
    def assert_stop_cases(self, scan, a, b, first, last, **cuts):
        # Independent full walks, including starts that have no counterpart.
        focused = {case: a.compare_upstream(b, first.get(case, []), later_targets=last.get(case, []), **cuts)
                   for case in first.keys() | last.keys()}
        for side, roster in (("before", first), ("after", last)):
            for kind in ("gap", "opaque"):
                self.assertEqual(scan["stops"][side][kind],
                                 [k for k in roster if kind in focused[k][side]["stops"].values()])

    def test_scan_upstream_matches_individual_walks_and_respects_both_views(self):
        a, b = Ledger(), Ledger()
        for h in (a, b):
            h.add("x", "input", "same", facts=dict(code=False if h is a else 0))
            h.add("y", "input", "same", gaps=dict(title="blank" if h is a else "illegible"))
            source = 'old,"source":"quoted"' if h is a else "new"
            h.add("cite", "input", source, facts={"source": 0})
            # The scan compares content by removing this last canonical field.
            self.assertTrue(h.export().endswith(b',"source":' + encode(source) + b'}\n'))
            h.add("long", "step", "file", links=[("from", "x", "long")])
            h.add("opaque", "step", "file", mode="opaque", links=[("uses", "x" if h is a else "y", "stop")])
            h.add("context", "step", "file", links=[("references", "x", "mention"), ("uses", "cite", "input")])
            h.add("joint", "step", "file", links=[("uses", k, "vote") for k in ("long", "y", "x", "y")])
        starts = {"linked": ["joint"], "other": ["context"], "tie": ["y", "x"], "short": ["long", "x"],
                  "stop": ["opaque"], "order": ["joint", "opaque"], "blank": [], "removed": []}
        later = dict(starts, order=["opaque", "joint"], added=["x"])
        del later["removed"]
        with Ledger.spool(BytesIO(a.export()), expected=a.revision) as disk:
            scan = disk.scan_upstream(b, starts, later_cases=later)
        self.assertEqual(scan, dict(changed={"linked": dict(record="y", distance=1),
                                              "tie": dict(record="y", distance=0),
                                              "short": dict(record="x", distance=0)},
                                    target_changes={"order": dict(added=0, removed=0, shared=2, reordered=True,
                                                                  changed=dict(record="y", distance=1))},
                                    different_targets=["order"], no_targets=["blank"], citation_only=["other"],
                                    unchanged=["stop"], removed=["removed"], added=["added"],
                                    stops={side: dict(gap=[], opaque=["stop", "order"]) for side in ("before", "after")}))
        self.assert_stop_cases(scan, a, b, starts, later)
        for case, hit in scan["changed"].items():
            delta = a.compare_upstream(b, starts[case])
            self.assertEqual(hit["record"], next(iter(delta["changed"])))
            self.assertEqual(hit["distance"], len(upstream_path(delta["before"], hit["record"])))
        hidden = dict(without=["x", "y"], later_without=["y", "x"])
        self.assertEqual(a.scan_upstream(b, {"case": ["joint"]}, **hidden)["unchanged"], ["case"])
        view = a.scan_upstream(a, {"case": ["joint"]}, later_without=["y"])
        self.assertEqual(view["changed"], {"case": dict(record="joint", distance=0)})
        for invalid in ({"case": "x"}, {"case": ["x"]}, {"case": ["unknown"]}, ["x"]):
            with self.assertRaises(ValueError):
                a.scan_upstream(b, invalid, **hidden)

    def test_new_starts_do_not_mask_edits_under_the_retained_starts(self):
        a, b = Ledger(), Ledger()
        for h in (a, b):
            h.add("missing", "data", "page", mode="gap", gaps={"value": "pending"})
            h.add("sealed", "data", "page", mode="opaque", links=[("from", "missing", "blocked")])
            h.add("ancestor", "data", "page", facts={"value": h is a},
                  links=[("uses", k, "input") for k in ("missing", "sealed", "missing")])
            h.add("keep", "reply", "page", links=[("uses", "ancestor", "input")])
            h.add("cite", "reply", "old" if h is a else "new")
            h.add("other", "reply", "page", gaps={"note": "absent"}, links=[("references", "sealed", "context")])
            h.add("extra", "reply", "page", links=[("uses", "keep", "input")])
        first = dict(both=["keep", "other", "cite"], order=["keep", "cite"], new=["cite"],
                     replace=["keep"], empty=[], hidden=["keep", "other"])
        last = dict(both=["cite", "extra", "keep"], order=["cite", "keep"], new=["extra", "cite"],
                    replace=["extra"], empty=["extra"], hidden=["keep"])
        with Ledger.spool(BytesIO(b.export()), expected=b.revision) as disk:
            scan = a.scan_upstream(disk, first, later_cases=last, later_without=["other"])
        self.assertEqual(scan["different_targets"], list(first))
        self.assertFalse(scan["changed"])
        changes = scan["target_changes"]
        nearest = dict(record="ancestor", distance=1)
        self.assertEqual(changes["both"], dict(added=1, removed=1, shared=2, reordered=True, changed=nearest))
        self.assertEqual(changes["order"], dict(added=0, removed=0, shared=2, reordered=True, changed=nearest))
        self.assertEqual(changes["new"], dict(added=1, removed=0, shared=1, reordered=False, citation_only=True))
        self.assertEqual(changes["replace"], dict(added=1, removed=1, shared=0, reordered=False))
        self.assertEqual(changes["empty"], dict(added=1, removed=0, shared=0, reordered=False))
        self.assertEqual(changes["hidden"], dict(added=0, removed=1, shared=1, reordered=False, changed=nearest))
        # Starting elsewhere can still reach the same edited ancestor.
        focused = a.compare_upstream(b, ["keep"], later_targets=["extra"])
        self.assertEqual(focused["target_changes"], dict(added=["extra"], removed=["keep"],
                                                         shared=0, reordered=False))
        self.assertEqual(focused["left"], {})
        self.assertEqual(list(focused["changed"]), ["ancestor"])
        self.assert_stop_cases(scan, a, b, first, last, later_without=["other"])
        self.assertEqual(scan["stops"]["before"]["gap"], ["both", "order", "replace", "hidden"])
        self.assertEqual(scan["stops"]["after"]["opaque"], list(last))

    def test_scan_upstream_settles_a_shared_history_once_without_recursion(self):
        a, b = Ledger(), Ledger()
        n = 1200
        for h in (a, b):
            h.add("0", "input", "page", facts=dict(value=h is a))
            for i in range(1, n):
                h.add(str(i), "step", "line", links=[("uses", str(i-1), "again")] * 2)
        groups = {str(i): [str(i)] for i in reversed(range(n))}
        from itl_inference import _row
        with patch("itl_inference._row", wraps=_row) as reads:
            # No boundary in either inventory. Proving absence requires no
            # further row decodes, even with every prefix as a case.
            self.assertFalse(a.scan_upstream(a, groups)["stops"]["before"]["gap"])
            self.assertEqual(reads.call_count, 0)
            scan = a.scan_upstream(b, groups)
            self.assertLessEqual(reads.call_count, 2 * n)
        self.assertEqual(scan["changed"], {key: dict(record="0", distance=int(key)) for key in groups})

    def test_upstream_compares_typed_fields_and_ordered_links_at_each_cutoff(self):
        a, b = Ledger(), Ledger()
        for h in (a, b):
            h.add("elsewhere", "source", "page")
            h.add("x", "source", 'first,"source":"note"' if h is a else 'later,"source":"note"',
                  facts={"source": ["unprinted", False if h is a else 0], **({"missing": None} if h is a else {})},
                  gaps={"title": "unavailable" if h is a else "clipped"})
            h.add("note", "context", "outside")
            h.add("opaque", "request", "provider", mode="opaque", links=[("uses", "note", "unknown")])
            h.add("gap", "request", "log", mode="gap", gaps=dict(outcome="pending"),
                  links=[("uses", "note", "unknown")])
            if h is b:
                h.add("new", "source", "page", links=[("from", "elsewhere", "first")])
            links = [("references", "note", "index"), ("uses", "x", "first")]
            links += [("uses", "x", "first")] if h is a else [("uses", "new", "new"), ("uses", "x", "renamed")]
            h.add("joint", "step", "page", links=[*links, ("uses", "x", "last")])
            h.add("left", "step", "page", links=[("uses", "joint", "shared")])
            h.add("right", "step", "page", links=[("uses", "x", "shorter")])
            h.add("end", "vote", h.revision, links=[("uses", k, "input") for k in ("left", "right", "gap", "opaque")])
        result = a.compare_upstream(b, iter(["end", "end"]))
        self.assertEqual(result["entered"], {"new": "absent", "elsewhere": "elsewhere"})
        self.assertEqual(result["left"], {})
        self.assertEqual(result["citation_only"], ["end"])
        self.assertEqual(result["changed"]["x"], dict(facts=["missing", "source"], gaps=["title"]))
        self.assertEqual(set(result["changed"]), {"joint", "x"})
        old, new = result["changed"]["joint"]["links"]
        self.assertEqual(old, [dict(position=2, link=["uses", "x", "first"])])
        self.assertEqual([item["position"] for item in new], [2, 3])
        self.assertNotIn("unprinted", str(result))
        for side in ("before", "after"):
            view = result[side]
            self.assertEqual(view["stops"], {"gap": "gap", "opaque": "opaque"})
            self.assertNotIn("note", view["nodes"])
            self.assertEqual([s["id"] for s in upstream_path(view, "x")], ["right", "end"])
        with Ledger.spool(BytesIO(a.export()), expected=a.revision) as disk:
            self.assertEqual(result, disk.compare_upstream(b, ["end"]))
            self.assertEqual(b.compare_upstream(disk, ["end"])["left"], result["entered"])
        for targets in ("end", ["absent"]):
            with self.assertRaises(ValueError):
                a.compare_upstream(b, targets)

    def test_upstream_shares_paths_and_stops_before_withheld_inputs(self):
        h = Ledger()
        h.add("original", "input", "never opened", mode="gap", gaps={"x": "missing"})
        h.add("removed", "input", "withheld citation", links=[("uses", "original", "hidden")])
        h.add("0", "input", "page", links=[("from", "removed", "hidden link")])
        for i in range(1, 101):
            h.add(str(i), "step", "page", links=[("uses", str(i-1), "first"), ("uses", str(i-1), "again")])
        with patch.object(Ledger, "__getitem__", autospec=True, side_effect=Ledger.__getitem__) as read:
            both = h.compare_upstream(h, ["100"], without=["removed"], later_without=["removed"])
            self.assertEqual(read.call_count, 202)
        self.assertNotIn("hidden", str(both))
        self.assertNotIn("removed", str(both))
        path = upstream_path(both["after"], "0")
        self.assertEqual(len(path), 100)
        self.assertTrue(all(step["position"] == 0 for step in path))
        lost = h.compare_upstream(h, ["100"], later_without=["removed"])
        self.assertEqual(lost["left"], {"removed": "withheld", "original": "elsewhere"})
        self.assertNotIn("removed", str(lost["after"]))
        self.assertEqual(h.compare_upstream(h, [], later_targets=["original"])["entered"], {"original": "elsewhere"})
        first = {"shared": ["100"], "gone": ["0"], "blank": []}
        last = {"shared": ["100"], "new": ["original"], "blank": []}
        scan = h.scan_upstream(h, first, later_cases=last, later_without=["removed"])
        self.assert_stop_cases(scan, h, h, first, last, later_without=["removed"])
        self.assertEqual(scan["stops"]["before"]["gap"], ["shared", "gone"])
        self.assertEqual(scan["stops"]["after"]["gap"], ["new"])
        self.assertNotIn("original", str(scan["stops"]))
        prefix = h._prefix(len(h) - 1)
        groups = {str(i): [str(i)] for i in reversed(range(100))}
        with patch.object(Ledger, "__getitem__", autospec=True, side_effect=Ledger.__getitem__) as read:
            identical = prefix.scan_upstream(prefix, groups)
            self.assertEqual(read.call_count, len(prefix))
        self.assertEqual(identical["unchanged"], list(groups))
        self.assertEqual(identical["stops"]["after"]["gap"], list(groups))

    def test_sparse_paths_follow_only_reachable_children_in_inventory_order(self):
        h = Ledger()
        h.add("root", "input", "page")
        h.add("context", "note", "index", links=[("cites", "root", "listed")])
        h.add("left", "note", "page", links=[("uses", "root", "a")])
        h.add("right", "note", "page", links=[("uses", "root", "b")])
        h.add("hidden", "note", "page", mode="opaque", links=[("uses", "root", "x")])
        h.add("join", "reply", "page", links=[("cites", "root", "note"), ("uses", "right", "r"),
                                               ("uses", "left", "l"), ("uses", "right", "another")])
        h.add("indirect", "reply", "page", links=[("uses", "join", "summary")])
        h.add("outside", "reply", "page", links=[("uses", "context", "c"), ("uses", "hidden", "h")])
        h.add("other", "reply", "page")
        targets = ["root", "context", "hidden", "join", "indirect"]
        expected = h.source_paths("root", targets)
        self.assertEqual(expected["nodes"]["join"]["bypass"]["position"], 1)
        for ledger in (h, self.enterContext(Ledger.spool(BytesIO(h.export()), expected=h.revision))):
            actual = ledger._downstream("root", set(targets) | {"outside", "other"})
            self.assertEqual(list(actual["targets"]), targets)
            self.assertEqual(actual, expected)
            self.assertEqual(ledger._downstream("hidden", {"outside"}), ledger.source_paths("hidden", ["outside"]))

    def test_source_paths_share_steps_without_promoting_context_or_crossing_stops(self):
        h = Ledger()
        h.add("start", "source", "evidence", facts=dict(text="abc"))
        h.add("via", "step", "receipt", links=[("from", "start", "view")])
        h.add("hidden", "step", "receipt", mode="opaque", links=[("uses", "start", "possible")])
        h.add("gap", "step", "receipt", mode="gap", gaps=dict(text="lost"), links=[("from", "via", "lost")])
        h.add("outside", "step", "receipt", links=[("uses", "gap", "a"), ("uses", "hidden", "b"),
                                                  ("cites", "via", "only context")])
        h.add("join", "step", "receipt", facts=dict(text="xbc"), links=[
            ("selected", "start", "context"), ("uses", "start", "ignore"),
            ("span", "start", "copy", [1, 1, 2]), ("uses", "via", "a"), ("uses", "via", "b")])
        h.add("final", "step", "receipt", links=[("uses", "join", "reply")])
        targets = ["final", "join", "via", "outside", "hidden", "gap", "start", "final"]
        query = dict(via="via", exclude_labels=["ignore"])
        graph = h.source_paths("start", targets, **query)
        self.assertEqual(graph["counts"], dict(both=2, through_only=1, neither=1, blocked=2, source=1))
        self.assertEqual(graph["nodes"]["gap"]["gaps"], {"text": "lost"})
        self.assertEqual(route_path(graph, "outside"), [])
        self.assertEqual([s["id"] for s in route_path(graph, "final", through=True)], ["via", "join", "final"])
        self.assertEqual(route_path(graph, "join", through=True)[1]["position"], 3)
        self.assertEqual(route_path(graph, "final")[0], dict(id="join", position=2,
                                                           link=["span", "start", "copy", [1, 1, 2]]))
        self.assertEqual(h.source_paths("start", targets)["counts"],
                         dict(reached=3, blocked=2, source=1, unreached=1))
        self.assertEqual(h.source_paths("gap", ["outside"])["counts"], dict(reached=1))
        with Ledger.spool(BytesIO(h.export()), expected=h.revision) as disk:
            self.assertEqual(disk.source_paths("start", targets, **query), graph)
            with self.assertRaisesRegex(ValueError, "target"):
                disk._prefix(6).source_paths("start", targets, **query)
        # Split the native response across overlapping frames. Indices exclude context, not labels.
        n = h.native()
        n.through = len(h)
        n._scope_size = 1
        n._labels["ignore"] = 9
        with patch.object(n, "_send", side_effect=[
                [[1, None, [0, 0]], [5, [0, 1], [1, 2]], [6, [5, 0], [5, 0]]],
                [[1, None, [0, 0]], [5, [0, 1], [1, 2]]], [[1, None, [0, 0]]], [], [], [], []]) as call:
            self.assertEqual(n.source_paths("start", targets, **query), graph)
            self.assertEqual(call.call_args_list[0].args[0]["paths"],
                             dict(head=7, source=0, via=1, targets=[6], exclude_labels=[9]))
        for args in (dict(via="start"), dict(via="other"), dict(exclude_labels="a")):
            with self.assertRaises(ValueError):
                h.source_paths("start", [], **args)

    def test_shared_requirements_count_absence_and_update_only_declared_inputs(self):
        class Counting(Ledger):
            def __getitem__(self, key):
                visited.append(key)
                return super().__getitem__(key)

        visited = []
        h = Counting()
        q = dict(kind="reply", modes=["external"], field="vote", value=True,
                 groups={"right": ["shared", "b"], "left": ["shared", "a"],
                         "other": ["b", "none", "number", "opaque", "missing", "wrong", "late"]})
        watch = h.watch_requirements(**q)
        self.assertIsNone(watch.case("untested"))
        before = watch.answer()
        self.assertEqual(watch.case("right")["absent"], ["shared", "b"])
        self.assertEqual(watch.summary()["absent"], 9)
        self.assertEqual(watch.summary()["ready"], 0)
        self.assertEqual(watch.summary()["query"], pin(encode(before["question"])))
        for i in range(20):
            h.add(str(i), "reply", "unrelated")
        h.add("a", "reply", "adapter", facts={"vote": True})
        h.add("b", "reply", "adapter", facts={"vote": True})
        self.assertEqual(watch.update(), 22)
        self.assertCountEqual(visited, ["a", "b"])
        self.assertEqual(watch.case("left")["absent"], ["shared"])
        h.add("shared", "reply", "adapter", facts={"vote": True})
        self.assertEqual(watch.summary()["ready"], 2)
        self.assertEqual(visited[-1:], ["shared"])
        self.assertEqual(len(visited), 3)
        h.add("none", "reply", "adapter", facts={"vote": None})
        h.add("number", "reply", "adapter", facts={"vote": 1})
        h.add("opaque", "reply", "adapter", mode="opaque", facts={"vote": True})
        h.add("missing", "reply", "adapter", mode="gap", gaps={"vote": "timeout"})
        h.add("wrong", "memo", "adapter", facts={"vote": True})
        case = watch.case("other")
        self.assertEqual(case["met"], ["b"])
        self.assertEqual(case["unknown"], {"none": "unavailable", "opaque": "opaque", "missing": "timeout"})
        self.assertEqual(case["excluded"], {"number": "different value", "wrong": "different kind"})
        self.assertEqual(case["absent"], ["late"])
        self.assertEqual(watch.answer(), h.requirements(**q))
        self.assertEqual(watch.update(), 0)
        self.assertEqual(len(before["absent"]), 9)
        after = watch.answer()
        q["groups"].clear()
        case["unknown"].clear()
        after["question"]["groups"].clear()
        self.assertEqual(watch.answer(), h.requirements(**before["question"]))
        for spec in (dict(groups={}), dict(groups={"g": []}), dict(groups={"g": "id"}),
                     dict(groups={"g": ["id", "id"]}), dict(modes=["other"]), dict(field=None)):
            with self.assertRaises(ValueError):
                h.watch_requirements(**dict(before["question"], **spec))

    def test_requirements_separate_a_changed_group_from_a_restored_input_at_pinned_heads(self):
        h = Ledger()
        h.add("a", "reply", "adapter", facts={"vote": False})
        q = dict(kind="reply", modes=["external"], groups={"crew": ["a", "b"], "first": ["a"]})
        draft = dict(reviewer="editor", cites=[["a", "vote"]], interpretation="Wait.",
                     challenge="A single vote may suffice.", experiment="Compare the two boundaries.")
        watch = h.watch_requirements(**q)
        old = h.review(q, **draft)
        frozen = h.export()
        h.add("b", "reply", "adapter", facts={"vote": True})
        self.assertEqual(watch.answer(), h.requirements(**q))
        self.assertEqual(watch.answer()["ready"], ["crew", "first"])
        changed = dict(q, groups={"crew": ["a"], "next": ["b"]}, field="vote", value=True)
        now = h.review(changed, **draft)
        self.assertEqual(h.verify(now, expected=pin(now))["answer"], h.requirements(**changed))
        h.add("later", "reply", "reader", links=[("cites", "a", "read first response")])
        comparison = h.discuss(old, now, expected=[pin(old), pin(now)])
        self.assertEqual(comparison["appended"], ["b"])
        self.assertEqual(comparison["evidence_change"]["became_ready"], ["crew"])
        self.assertEqual(comparison["query_change"]["became_blocked"], ["crew"])
        self.assertEqual(comparison["query_change"]["removed"], ["first"])
        self.assertEqual(comparison["query_change"]["new"], ["next"])
        earlier = Ledger.read(BytesIO(frozen), expected=pin(frozen))
        simpler = earlier.review(dict(q, groups={"crew": ["a"]}), **draft)
        same = h.discuss(old, simpler, expected=[pin(old), pin(simpler)])
        self.assertIsNone(same["evidence_change"])
        self.assertEqual(same["query_change"]["became_ready"], ["crew"])
        with self.assertRaises(ValueError):
            h.verify(old, expected=pin(old))

    def test_requirement_file_keeps_negative_answers_and_unseen_roles(self):
        h = Ledger()
        h.add("answer", "reply", "adapter", facts={"vote": False})
        q = dict(kind="reply", modes=["external"], groups={"panel": ["answer", "absent"]}, field="vote")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "history"
            path.write_bytes(h.export())
            rule = path.with_name("rule.json")
            rule.write_bytes(encode(q))
            args = ["reader", str(path), "--pin", h.revision, "--requirements", str(rule)]
            for flags, expected in (([], h.requirements(**q)), (["--counts"], h.watch_requirements(**q).summary())):
                with patch("sys.argv", args + flags), redirect_stdout(StringIO()) as out:
                    main()
                self.assertEqual(json.loads(out.getvalue()), expected)

    def test_overlap_distinguishes_equal_totals_and_tracks_late_disagreements(self):
        h = Ledger()
        q = dict(kind="lookup", by=["case"], where=dict(round=1),
                 left=dict(field="letter", op="eq", value="C"),
                 right=dict(field="route", op="eq", value="coverage"))
        w = h.watch_overlap(**q)
        self.assertIsNone(w.case({"case": "a"}))

        def append(key, letter, route, case="a", round=1):
            h.add(key, "lookup", "test", facts=dict(case=case, letter=letter, route=route, round=round))

        append("x", "C", "evidence")
        self.assertEqual(w.summary()["cases"]["different_count"], 1)
        append("y", "A", "coverage")
        append("same", "C", "coverage", False)
        append("none", "A", "evidence", 0)
        append("outside", "C", None, None, True)
        append("missing", "C", "coverage", None)
        append("where", "C", "coverage", round=None)
        h.add("other", "note", "test")
        self.assertEqual(w.update(), 7)
        before = w.answer()
        self.assertEqual(before["cases"], dict(same=2, equal_count=1, different_count=0, unresolved=0))
        self.assertEqual(before["excluded"], ["outside"])
        self.assertEqual(before["unknown"], {"missing": {"case":"unavailable"}, "where": {"round":"unavailable"}})
        case = w.case({"case":"a"})
        self.assertEqual(case["examples"], dict(left_only="x", right_only="y"))
        self.assertEqual(case["status"], "equal_count")
        self.assertEqual(case["records"], [dict(id="x", left=True, right=False),
                                            dict(id="y", left=False, right=True)])
        self.assertEqual(before, h.watch_overlap(**before["question"]).answer())
        case["examples"].clear()
        append("again", "A", "coverage")
        self.assertEqual(w.summary()["cases"]["different_count"], 1)
        h.add("lost", "lookup", "test", facts=dict(case="a", round=1, letter="C"), gaps=dict(route="hidden"))
        self.assertEqual(w.summary()["cases"]["unresolved"], 1)
        self.assertEqual(w.answer(), h.watch_overlap(**q).answer())
        self.assertEqual(w.case({"case":"a"})["records"][-1],
                         dict(id="lost", left=True, right=None, gaps=dict(right="hidden")))
        self.assertEqual(before["cases"]["equal_count"], 1)
        self.assertEqual(before["counts"], dict(both=1, left_only=1, right_only=1, neither=1, unresolved=0))

    def test_overlap_review_rechecks_membership_and_cli_keeps_the_gaps(self):
        h = Ledger()
        for key, slot, name in [("a",1,"File"),("b",2,"Brief"),("c",1,"Brief"),("d",1,None)]:
            h.add(key, "vote", "example", facts=dict(story="A", slot=slot, name=name))
        q = dict(kind="vote", by=["story"], left=dict(field="slot", op="eq", value=1),
                 right=dict(field="name", op="eq", value="Brief"))
        note = dict(question=q, cites=[["a","slot"]], reviewer="one", interpretation="same totals",
                    challenge="check the missing vote", experiment="swap the order")
        other = dict(note, reviewer="two", question=dict(q, left=q["right"], right=q["left"]))
        result = h.discuss_drafts(note, other, expected=[h.review_pin(**x) for x in (note, other)])
        self.assertEqual(result["query_change"], dict(changed=["a","b"], same=["c"], unavailable=["d"],
                                                       added=[], left=[], new=[]))
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"inventory"
            path.write_bytes(h.export())
            argv = ["reader",str(path),"--pin",h.revision,"--overlap",json.dumps(q)]
            for args, expected in [([],h.watch_overlap(**q).answer()),(["--counts"],h.watch_overlap(**q).summary())]:
                with patch("sys.argv",argv+args), redirect_stdout(StringIO()) as out:
                    main()
                self.assertEqual(json.loads(out.getvalue()),expected)

    def test_overlap_shares_search_rules_and_reads_only_new_rows_for_summaries(self):
        h = Ledger()
        for n, pair in enumerate([(3, "blue"), (True, "brown"), (1, 0), (3, "green"), (None, None)]):
            h.add(str(n), "vote", "test", facts=dict(group=0, cost=pair[0], color=pair[1]))
        q = dict(kind="vote", by=["group"], left=dict(field="cost", op="ge", value=2),
                 right=dict(field="color", op="contains", value="bl"))
        with Ledger.spool(BytesIO(h.export()), expected=h.revision) as disk:
            w = disk.watch_overlap(**q)
            saved = w.summary()
            self.assertEqual(saved["counts"], dict(both=1, left_only=1, right_only=0, neither=0, unresolved=3))
            with patch.object(disk, "_of_kind", wraps=disk._of_kind) as read:
                self.assertEqual(w.summary(), saved)
                read.assert_called_once_with("vote", len(h))
            for side in ("left","right"):
                query = h.search(kind="vote", **q[side]).answer()
                rows = w.case({"group":0})["records"]
                self.assertEqual([r["id"] for r in rows if r[side]], query["matches"])
                self.assertEqual({r["id"]:r["gaps"][side] for r in rows if r[side] is None}, query["unknown"])
        for spec in (dict(by=[]), dict(by=["group","group"]), dict(left=None), dict(right={}),
                     dict(right=dict(q["right"], op="unknown")), dict(left=dict(q["left"], value=True))):
            with self.assertRaises(ValueError):
                h.watch_overlap(**dict(q, **spec))

    def test_repeats_count_unordered_pairs_without_losing_cases_or_gaps(self):
        h = Ledger()
        q = dict(kind="grade", by=["story", "text"], measure="vote", where=dict(round=1))
        w = h.watch_repeats(**q)

        def grade(key, story, value, **extra):
            fields = dict(story=story, text=1, round=1, vote=value)
            fields.update(extra)
            h.add(key, "grade", "test", facts=fields)

        self.assertEqual(w.update(), 0)
        grade("a", 0, True)
        grade("b", False, {"x": 1, "y": 2})
        h.add("lost", "grade", "test", facts=dict(story=0, text=1, round=1), gaps=dict(vote="withheld"))
        grade("c", False, {"y": 2, "x": 1})
        grade("d", 2, None)
        grade("e", None, False)
        grade("f", 1, True, round=None)
        grade("g", None, True, round=True)
        h.add("other", "memo", "test")
        self.assertEqual(w.update(), 9)
        initial = w.answer()
        self.assertEqual(initial, h.repeats(**q))
        self.assertEqual(initial["cases"], dict(single=1, same=1, changed=0, empty=1))
        self.assertEqual(initial["pairs"], dict(same=1, changed=0, unresolved=1))
        self.assertEqual(initial["excluded"], ["g"])
        self.assertEqual(initial["unknown"], {"e": {"story": "unavailable"}, "f": {"round": "unavailable"}})
        self.assertIsNone(initial["first_change"])
        self.assertIsNone(w.case(dict(story=1, text=1)))
        with self.assertRaises(ValueError):
            w.case(dict(story=1))
        for spec in (dict(by=[]), dict(by=["text", "text"]), dict(where=dict(round=None)), dict(measure="")):
            with self.assertRaises(ValueError):
                h.watch_repeats(**dict(q, **spec))

        grade("h", False, 1)
        grade("i", 0, 1)
        grade("j", 0, True)
        grade("k", 2, None)
        grade("l", 2, 0)
        summary = w.summary()
        self.assertEqual(summary["cases"], dict(single=1, same=0, changed=2, empty=0))
        self.assertEqual(summary["pairs"], dict(same=2, changed=4, unresolved=6))
        self.assertEqual([summary[k] for k in ("measured", "gaps", "excluded", "unknown")], [7, 3, 1, 2])
        self.assertEqual(summary["first_change"], ["b", "h"])
        one = w.case(dict(story=0, text=1))
        self.assertEqual(one["first_change"], ["a", "i"])
        self.assertEqual(one["records"][1], dict(id="lost", value=None, gap="withheld"))
        self.assertEqual(one, dict(w.answer()["groups"][0], revision=h.revision))
        self.assertEqual(initial["cases"]["same"], 1)
        initial["unknown"]["e"].clear()
        summary["first_change"].clear()
        one["first_change"].clear()
        self.assertEqual(w.answer(), h.repeats(**q))

    def test_repeats_preserve_the_reviewed_window_and_cli_counts(self):
        h = Ledger()
        q = dict(kind="vote", by=["item"], measure="result")

        def review():
            return h.review(q, reviewer="editor", cites=[["a", "result"]], interpretation="Check again.",
                            challenge="Same task?", experiment="Hold task fixed.")

        for key, value in (("a", True), ("b", True), ("gap", None)):
            h.add(key, "vote", "source", facts=dict(item=0, result=value))
        before = review()
        self.assertEqual(h.verify(before, expected=pin(before))["answer"], h.repeats(**q))
        h.add("c", "vote", "source", facts=dict(item=0, result=False))
        after = review()
        changes = h.discuss(before, after, expected=[pin(before), pin(after)])["evidence_change"]
        self.assertEqual(changes["changed"], ["a", "b"])
        self.assertEqual(changes["unavailable"], ["gap"])
        self.assertEqual(changes["new"], ["c"])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "history"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--repeats", encode(q).decode()]
            for flags, expected in (([], h.repeats(**q)), (["--counts"], h.watch_repeats(**q).summary())):
                with patch("sys.argv", args + flags), redirect_stdout(StringIO()) as out:
                    main()
                self.assertEqual(json.loads(out.getvalue()), expected)

    def test_strata_preserve_disputed_fields_and_update_only_the_changed_case(self):
        h = Ledger()
        q = dict(kind="review",by=["story"],arm="view",measure="reply")
        pair = dict(q,left="a",right="b")
        group = dict(q,arms=["a","b","c"])
        a,b = h.watch_pairs(**pair),h.watch_patterns(**group)

        def add(story, view, ctx, reply=False):
            h.add(str(len(h)),"review","test",facts=dict(story=story,view=view,context=ctx,reply=reply))

        a.strata("context")
        add(1,"b",0)
        add(2,"a",False)
        add(3,"b",None)
        add(3,"a",0)
        add(1,"a",False)
        add(2,"b",False,True)
        add(4,"c",{"i":0})
        add(5,"other",None)
        add(None,"b",0)
        before = a.strata("context")
        self.assertEqual((before["unknown"],before["excluded"]),(1,2))
        self.assertCountEqual(before["strata"],[
            dict(state="conflict",status="same",cases=1,example=dict(story=1),left=False,right=False),
            dict(state="known",value=False,status="changed",cases=1,example=dict(story=2),left=False,right=True),
            dict(state="gap",status="same",cases=1,example=dict(story=3),left=False,right=False)])
        add(3,"c",False)
        add(2,"c",False)
        add(1,"c",None)
        add(4,"b",{"i":0})
        add(4,"a",{"i":0})
        b.directions()
        initial = b.strata("context")
        self.assertEqual(initial["cases"],dict(same=3,changed=1,unresolved=0))
        self.assertEqual(next(r for r in initial["strata"] if r["state"]=="conflict")["cases"],2)
        for v in (None,0,False):
            add(2,"a",v)
            for watch,make,spec in ((a,h.watch_pairs,pair),(b,h.watch_patterns,group)):
                self.assertEqual(encode(watch.strata("context")),encode(make(**spec).strata("context")))
        late = a.strata("context")
        self.assertIn(dict(state="conflict",status="unresolved",cases=1,example=dict(story=2)),late["strata"])
        self.assertEqual(before["cases"]["changed"],1)
        for field in ("story","context"):
            self.assertEqual(b.strata(field),h.watch_patterns(**group).strata(field))
        with self.assertRaises(ValueError):
            b.strata("")
        with TemporaryDirectory() as directory:
            path = Path(directory)/"history"
            path.write_bytes(h.export())
            for slot,spec,watch in (("--patterns",group,b),("--pairs",pair,a)):
                args = ["reader",str(path),"--pin",h.revision,slot,encode(spec).decode(),"--strata","context"]
                with patch("sys.argv",args), redirect_stdout(StringIO()) as out:
                    main()
                self.assertEqual(json.loads(out.getvalue()),watch.strata("context"))

    def test_local_conversation_and_independent_reuse_keep_each_basis(self):
        def step(key, **extra):
            row = dict(id=key, context=[], files=[], outcome=None, gap=False)
            row.update(extra)
            return row
        def follows(key, both):
            return step(key, context=["a"], conversation=dict(previous="a", also_used=both))
        raw = encode(dict(schema="itl-inference-local/v1", revision="first", opaque=0,
                          records=[step("a"), follows("b", False), follows("c", True)]))
        with patch("subprocess.check_output", return_value=raw):
            h = Ledger.local()
        self.assertEqual(h["b"]["links"], [["uses", "a", "conversation predecessor"]])
        self.assertEqual(h["c"]["links"], h["b"]["links"] + [["uses", "a", "declared context"]])
        with self.assertRaises(ValueError):
            h.native().via("c", "c")

    def test_bypass_validates_batches_and_preserves_repeated_queries(self):
        h = Ledger()
        for key in ("source", "memo", "try"):
            h.add(key, "record", "fixture")
        h.add("missing", "record", "fixture", mode="gap", gaps=dict(text="lost"))
        index = h.native()
        index.through = len(h)
        triple = ("source", "memo", "try")
        with patch.object(index, "_send", side_effect=[[[False, True]] * 4096, [[True, True]]]) as send:
            for malformed in ([], ["abc"], [triple[:2]], [("memo", *triple[1:])], [(0, *triple[1:])]):
                with self.assertRaises(ValueError):
                    index.bypass(malformed)
            for hold in (["memo"], ["try"], ["source", "source"], ["missing"]):
                with self.assertRaises(ValueError):
                    index.bypass([triple], hold=hold)
            for labels in ("label", [None], [""]):
                with self.assertRaises(ValueError):
                    index.bypass([triple], exclude_labels=labels)
            with self.assertRaises(ValueError):
                index.bypass([triple], witnesses=1)
            send.assert_not_called()
            result = index.bypass([triple] * 4096 + [triple[::-1]], hold=iter([]))
            self.assertEqual(send.call_args.args[0], dict(bypass=dict(head=4, triples=[[2, 1, 0]], hold=[])))
            self.assertEqual(len(result["comparisons"]), 4097)
            self.assertFalse(result["comparisons"][0]["through"])
            self.assertEqual(result["comparisons"][-1],
                             dict(source="try", handoff="memo", target="source", through=True, bypass=True))

    def test_handoffs_merge_sources_in_order_and_preserve_repeated_pairs(self):
        h = Ledger()
        for key in ("a", "b", "c", "memo", "target"):
            h.add(key, "record", "fixture")
        h.add("gap", "record", "fixture", mode="gap", gaps=dict(text="lost"))
        index = h.native()
        index.through = len(h)
        index._scope_size = 2
        pair = ("memo", "target")
        zero = dict(count=0, example=None)
        first = dict(through_only=zero, bypass_only=zero, both=dict(count=1, example=2),
                     neither=dict(count=1, example=0))
        last = dict(through_only=zero, bypass_only=zero, both=dict(count=1, example=1), neither=zero)
        with patch.object(index, "_send", side_effect=[[first]*2, [last]*2]) as send:
            for sources in ([], "ab", [["a"]], ["unknown"], [None], ["memo"], ["target"]):
                with self.assertRaises(ValueError):
                    index.handoffs(sources, [pair])
            for pairs in ([], ["ab"], [("a", "b")], [(0, "target")], [("b", "b")], [("b", "X")]):
                with self.assertRaises(ValueError):
                    index.handoffs(["a"], pairs)
            for hold in (["gap"], ["a", "a"], ["memo"], ["target"]):
                with self.assertRaises(ValueError):
                    index.handoffs(["a"], [pair], hold=hold)
            send.assert_not_called()
            answer = index.handoffs(iter(["c", "a", "b", "a"]), iter([pair, pair]), hold=["c"])
            self.assertEqual(send.call_args.args[0], dict(handoffs=dict(
                head=6, sources=[1], pairs=[[3,4], [3,4]], hold=[2])))
            row = dict(handoff="memo", target="target", counts=dict(through_only=0, bypass_only=0, both=2, neither=1),
                       examples=dict(both="c", neither="a"))
            self.assertEqual(answer, dict(revision=h.revision, sources=["c","a","b"], hold=["c"],
                                          comparisons=[row, row]))

        def changed():
            yield from [pair]*4096
            self.assertEqual(send.call_count, 1)
            h.add("late", "record", "fixture")

        with patch.object(index, "_send", return_value=[first]*4096) as send:
            with self.assertRaisesRegex(ValueError, "inventory changed"):
                index.handoffs(["a", "c"], changed())

    def test_direct_occurrences_merge_source_blocks_in_original_input_order(self):
        h = Ledger()
        for key in ("a", "b", "c"):
            h.add(key, "source", "fixture")
        h.add("d", "record", "fixture", links=[("from", "b", "one"), ("uses", "a", "two")])
        h.add("e", "record", "fixture", mode="opaque")
        index = h.native()
        index.through = 0
        index._scope_size = 2
        empty = dict(counts=[], unknown=[], matches=[])
        blocks = [dict(head=5),
                  dict(empty, counts=[[0, 1], [2, 0]], matches=[[3, [[0, 1, 2]]]]),
                  dict(empty, counts=[[0, 0], [2, 0]], unknown=[[4, "opaque"]]),
                  dict(empty, counts=[[1, 1]], matches=[[3, [[1, 0, 1]]]]),
                  dict(empty, counts=[[1, 0]], unknown=[[4, "opaque"]])]
        with patch.object(index, "_send", side_effect=blocks) as send:
            for bad in ([], "ab", [["a"]], ["f"], [None]):
                with self.assertRaises(ValueError):
                    index.occurrences(bad, ["d"])
                with self.assertRaises(ValueError):
                    index.occurrences(["a"], bad)
            with self.assertRaises(ValueError):
                index.occurrences(["a"], ["d"], counts=1)
            send.assert_not_called()
            answer = index.occurrences(iter(["a", "c", "b", "b"]), iter(["d", "a", "e", "d"]))
            self.assertEqual(send.call_args.args[0], dict(occurrences=dict(
                head=5, sources=[1], targets=[4], counts=False)))
            self.assertEqual(answer, dict(revision=h.revision, sources=["a", "c", "b"],
                targets=["d", "a", "e"], counts=dict(a=1, c=0, b=1), unknown=dict(e="opaque"),
                occurrences=dict(a=[], d=[dict(id="b", position=0, label="one"),
                                          dict(id="a", position=1, label="two")], e=None)))

        def changed():
            h.add("late", "source", "fixture")
            yield "late"

        with self.assertRaisesRegex(ValueError, "inventory changed"):
            index.occurrences(["a"], changed())

    def test_direct_comparisons_stream_one_inventory_and_reject_shifted_targets(self):
        h = Ledger()
        for key in ("a", "b", "c"):
            h.add(key, "source", "fixture")
        index = h.native()
        index.through = len(h)
        responses = [dict(same=dict(pairs=4096,example=0)), dict(same=dict(pairs=1,example=0))]

        def pairs():
            for _ in range(4096):
                yield "a","b"
            # The first frame must be processed before pulling the next pair.
            self.assertEqual(send.call_count, 1)
            yield "b","c"

        with patch.object(index, "_send", side_effect=responses) as send:
            for malformed in ([], ["ab"], [("a","b","c")], [("a",None)]):
                with self.assertRaises(ValueError):
                    index.input_diffs(malformed, counts=True)
            send.assert_not_called()
            result = index.input_diffs(pairs(), counts=True)
            self.assertEqual(send.call_args.args[0], dict(diffcounts=dict(head=3, pairs=[[1,2]])))
            self.assertEqual(result, dict(revision=h.revision, pairs=4097,
                             changes=dict(same=dict(pairs=4097,example=["a","b"]))))

        def modified():
            yield "a","b"
            h.add("d", "source", "fixture")
            yield "c","d"

        with self.assertRaisesRegex(ValueError, "inventory changed"):
            index.input_diffs(modified(), counts=True)
        self.assertNotEqual(result["revision"], h.revision)

    def test_origin_comparison_preserves_cut_and_reached_source_identity(self):
        h = Ledger()
        h.add("rule", "source", "first")
        h.add("unknown", "source", "second", gaps=dict(text="withheld"), mode="gap")
        h.add("memo", "summary", "third", links=[("uses", "rule", "excerpt")])
        h.add("a", "answer", "fourth", links=[("uses", "memo", "sent"), ("from", "unknown", "declared")])
        h.add("b", "answer", "fifth", links=[("uses", "rule", "direct"), ("uses", "unknown", "declared"),
                                            ("references", "memo", "mentioned")])
        index = h.native()
        index.through = 0
        with patch.object(index, "_send", side_effect=[
                dict(head=5), dict(inputs=[[0, None, 4], [1, 3, 4], [2, 3, None]],
                                   stops=[[1, "gap"]], held=[2])]) as send:
            for hold in (["a"], ["unknown"], ["memo", "memo"]):
                with self.assertRaises(ValueError):
                    index.origins("a", "b", hold=hold)
            send.assert_not_called()
            result = index.origins("a", "b", hold=iter(["memo"]))
            self.assertEqual(send.call_args_list[0].args[0]["labeled"][-1], ["external", [0, 1], [4, 3]])
            self.assertEqual(send.call_args.args[0], dict(origins=dict(head=5, left=3, right=4, hold=[2])))
            self.assertEqual(result, dict(revision=h.revision, left="a", right="b", hold=["memo"],
                left_only=["memo"], right_only=["rule"], shared=["unknown"],
                toward_left={"memo":"a", "unknown":"a"}, toward_right={"rule":"b", "unknown":"b"},
                stops={"unknown":"gap", "memo":"held"}))

    def test_batch_routes_translate_once_and_preserve_unreached_targets(self):
        h = Ledger()
        h.add("rule", "check", "initial")
        h.add("memo", "memory", "first", links=[("uses", "rule", "excerpt")], mode="derived")
        h.add("try", "attempt", "reader", links=[("uses", "memo", "input")], facts={"capture":"prepared"})
        index = h.native()
        index.through = 0
        with patch.object(index, "_send", side_effect=[
                dict(head=3), dict(parents=[[0, None],[1,0]]),
                dict(head=4), dict(parents=[[0, None],[1,0],[3,1],[2,1]])]) as send:
            earlier = index.routes(["rule"], ["try", "memo", "try"], hold=["memo"])
            self.assertEqual(earlier, dict(revision=h.revision, edits=["rule"], targets=["try","memo"],
                             hold=["memo"], parents={"rule": None,"memo":"rule"}, unreached=["try"]))
            self.assertEqual(send.call_args.args[0], dict(routes=dict(head=3, edits=[0], hold=[1], targets=[2,1])))
            h.add("late", "check", "other", links=[("uses", "memo", "later use")])
            fresh = index.routes(["rule"], iter(["try", "late"]))
            self.assertEqual(send.call_args_list[2].args[0], dict(labeled=[["external", [1], [3]]]))
            self.assertEqual(fresh["parents"], {"rule":None, "memo":"rule", "try":"memo", "late":"memo"})
            self.assertEqual(fresh["unreached"], [])
            self.assertNotEqual(fresh["revision"], earlier["revision"])

    def test_separate_later_evidence_from_reviewer_disagreement(self):
        data = json.loads(CASES.read_bytes())
        h = fixture(data)
        count = h.search("case", "observed_calls", "ge", 12).answer()["question"]
        first = h.review(**dict(draft(h), reviewer="worker", interpretation="Remove the variant.", question=count))
        second = h.review(**draft(h))
        initial = h.discuss(first, second, expected=[pin(first), pin(second)])
        self.assertIsNone(initial["evidence_change"])
        self.assertEqual(initial["query_change"], dict(same=["A"], added=["D"], left=["B"], changed=[],
                                                       unavailable=["C"], new=[]))
        h.add("E", "case", "later", facts=data["cases"][4], links=[("uses", "B", "variant-B@1")])
        h.add("note", "memo", "editor", links=[("cites", "B", "variant"), ("references", "B", "check")])
        second = h.review(**draft(h))
        replay = h.search(**count).answer()
        h.add("future", "case", "unseen", links=[("uses", "B", "later still")])
        original = h.export()
        h = Ledger.read(BytesIO(original), expected=pin(original))
        result = h.discuss(first, second, expected=[pin(first), pin(second)])
        self.assertEqual(result["appended"], ["E", "note"])
        self.assertEqual(result["later"], {"B": ["E", "note"]})
        self.assertEqual(result["replay"], replay)
        self.assertEqual(result["evidence_change"]["new"], ["E"])
        self.assertEqual(result["evidence_change"]["same"], ["A", "B", "C", "D"])
        self.assertEqual(result["query_change"], dict(initial["query_change"], same=["A", "E"]))
        self.assertEqual([r["interpretation"] for r in result["reviews"]], ["Remove the variant.", "Keep the variant."])
        self.assertEqual(result["reviews"][0]["sources"], {"B": "synthetic"})
        self.assertEqual(h.export(), original)
        # The read decodes a row as canonical first. One that is not is refused for its first defect.
        row = original.splitlines(True)[1]
        for broken, defect in ((row.replace(b'{"facts":', b'{"facts":{},"facts":', 1), "duplicate JSON key"),
                               (b" " + row, "expected canonical observation"),
                               (row[:-1] + b" {}\n", "Extra data"),
                               (row.replace(b'"id":"', b'"id":"\xc3\xa9', 1), "expected canonical observation")):
            with self.assertRaisesRegex(ValueError, defect):
                Ledger.read(BytesIO(HEADER + broken), expected=pin(HEADER + broken))
        with self.assertRaises(ValueError):
            h.advice(second, expected=pin(second))

    def test_discussion_rejects_substituted_evidence_and_future_citations(self):
        data = json.loads(CASES.read_bytes())
        h = fixture(data)
        missing = fixture(data, withheld=True)
        first = h.review(**draft(h))
        h.add("E", "case", "later", facts=data["cases"][4], links=[("uses", "B", "variant-B@1")])
        second = h.review(**draft(h))
        with self.assertRaisesRegex(ValueError, "pin"):
            h.discuss(first, second, expected=[pin(first)] * 2)
        with self.assertRaisesRegex(ValueError, "earlier"):
            h.discuss(second, first, expected=[pin(second), pin(first)])
        fake = json.loads(first)
        fake["paths"][0]["later"] = ["E"]
        forged = encode(fake)
        fake["answer"]["through"] = True
        other_kind = h.review(**dict(draft(h), question=dict(draft(h)["question"], kind="memo")))
        for invalid in (forged, encode(fake), missing.review(**draft(missing)), other_kind):
            with self.assertRaises(ValueError):
                h.discuss(invalid, second, expected=[pin(invalid), pin(second)])
        with self.assertRaises(ValueError):
            h.review(**dict(draft(h), cites=["AB"]))

    def test_pair_discussion_distinguishes_changed_measures_and_late_duplicates(self):
        h = Ledger()
        for key, arm, label in [("a", "left", False), ("b", "right", 0)]:
            h.add(key, "trial", "fixture", facts=dict(test=1, arm=arm, label=label, price=0))
        q = dict(kind="trial", by=["test"], arm="arm", left="left", right="right", measure="price")
        assessment = dict(draft(h), question=q, cites=[["a", "label"]])
        cost = h.review(**assessment)
        labels = h.review(**dict(assessment, question=dict(q, measure="label")))
        result = h.discuss(cost, labels, expected=[pin(cost), pin(labels)])
        self.assertEqual(result["query_change"]["changed"], ["a", "b"])
        h.add("c", "trial", "duplicate", facts=h["a"]["facts"])
        again = h.review(**assessment)
        result = h.discuss(cost, again, expected=[pin(cost), pin(again)])
        self.assertIsNone(result["query_change"])
        self.assertEqual(result["evidence_change"]["new"], ["c"])
        self.assertEqual(result["evidence_change"]["unavailable"], ["a", "b"])
        self.assertEqual(result["reviews"][1]["answer"]["unresolved"][0]["left"][1]["id"], "c")

    def test_streamed_assessment_keeps_shared_paths_and_exact_v1_bytes(self):
        class Counting(Ledger):
            reads = 0

            def __getitem__(self, key):
                if key == "root":
                    self.reads += 1
                return super().__getitem__(key)

        h = Counting()
        h.add("root", "source", "first", facts=dict(text="été", paths=[{"path": []}]))
        h.add("copy", "memo", "writer", facts=dict(text="été"),
              links=[("span", "root", "text", (0, 0, 5))])
        for k in ["a", "b"]:
            h.add(k, "attempt", "source " + k, facts=dict(capture="partial", vote=False),
                  links=[("included", "copy", "first"), ("included", "copy", "again"),
                         ("uses", "root", "context")])
        h.add("follow", "memo", "later", links=[("references", "b", "comment")])
        q = dict(kind="attempt", field="vote", op="eq", value=False)
        fields = dict(reviewer="é", cites=[["b","vote"], ["a","vote"], ["b","capture"]],
                      interpretation='Try "paths":[]', challenge="Why?", experiment="Read together.")
        note = dict(fields, question=q, revision=h.revision)
        expected = encode(dict(schema="itl-assessment/v1", answer=h.search(**q).answer(),
                               paths=[h.trace("b"), h.trace("a")], **fields))
        self.assertEqual(h.review(**note), expected)
        pair = [pin(expected)] * 2
        ordinary = h.discuss(expected, expected, expected=pair)
        h.reads = 0
        with patch.object(h, "trace", side_effect=AssertionError("expanded a path")), \
                patch.object(h, "review", side_effect=AssertionError("expanded a packet")):
            checked = h.discuss_drafts(note, note, expected=pair)
        self.assertEqual(checked, ordinary)
        self.assertEqual(h.reads, 2)  # once per assessment despite multiple routes and citations
        self.assertEqual(checked["reviews"][0]["sources"], {"b": "source b", "a": "source a"})
        for wrong in (dict(note, challenge="Changed"), dict(note, cites=fields["cites"][::-1]),
                      dict(note, question=dict(q, value=True)), dict(note, cites=[["b","missing"]])):
            with self.assertRaises(ValueError):
                h.discuss_drafts(note, wrong, expected=pair)
        with self.assertRaisesRegex(ValueError, "pin"):
            h.discuss_drafts(note, note, expected=[pin(encode(note)), pair[1]])

    def test_twenty_citations_share_a_chain_but_keep_each_complete_v1_path(self):
        h = Ledger()
        for i in range(400):
            links = [("from", str(i-1), "previous")] if i else []
            h.add(str(i), "step", "fixture", links=links)
        leaves = [f"leaf/{i}" for i in range(20)]
        for key in leaves:
            h.add(key, "choice", "fixture", facts={"vote": True}, links=[("uses", "399", "input")])
        question = dict(kind="choice", field="vote", op="eq", value=True)
        cites = [[key, "vote"] for key in reversed(leaves)]
        fields = dict(reviewer="editor", cites=cites + [cites[0]], interpretation="Same vote.",
                      challenge="Shared input?", experiment="Vary the input.")
        # Build the expected expansion from the known fixture, independently of trace().
        chain = list(h.rows())[:400]
        paths = [dict(revision=h.revision, observation=key, included=None, later=[], path=chain + [h[key]])
                 for key in reversed(leaves)]
        self.assertEqual(sum(len(p["path"]) for p in paths), 8020)
        self.assertEqual(len({row["id"] for p in paths for row in p["path"]}), 420)
        expected = encode(dict(schema="itl-assessment/v1", answer=h.search(**question).answer(),
                               paths=paths, **fields))
        note = dict(question=question, **fields)
        self.assertEqual(h.review(**note), expected)
        with Ledger.spool(BytesIO(h.export()), expected=h.revision) as disk:
            with patch.object(disk, "review", side_effect=AssertionError("expanded a packet")), \
                    patch.object(disk, "trace", side_effect=AssertionError("expanded a path")):
                self.assertEqual(disk.review_pin(**note), pin(expected))

    def test_discuss_drafts_checks_both_windows_on_disk(self):
        h = fixture(json.loads(CASES.read_bytes()))
        first = dict(draft(h), revision=h.revision)
        old = h.review(**first)
        h.add("E", "case", "editor", facts={"reply": "ok"}, links=[("uses", "B", "reuse")])
        second = dict(draft(h), question=dict(first["question"], value="ok"), revision=h.revision)
        new = h.review(**second)
        h.add("F", "case", "outside", links=[("uses", "B", "later")])
        expected = [pin(old), pin(new)]
        usual = h.discuss(old, new, expected=expected)
        with TemporaryDirectory() as tmp, Ledger.spool(BytesIO(h.export()), expected=h.revision,
                                                       directory=tmp) as disk:
            self.assertEqual(disk.discuss_drafts(first, second, expected=expected, through=[4, 5]), usual)
            self.assertEqual(usual["later"], {"B": ["E"]})
            for cutoffs in (None, [4], [4, 6], [True, 5], [4, 7]):
                with self.assertRaises(ValueError):
                    disk.discuss_drafts(first, second, expected=expected, through=cutoffs)
            with self.assertRaisesRegex(ValueError, "earlier"):
                disk.discuss_drafts(second, first, expected=expected[::-1], through=[5, 4])
            with self.assertRaisesRegex(ValueError, "unavailable citation"):
                disk.discuss_drafts(dict(first, cites=[["E","reply"]]), second, expected=expected, through=[4, 5])

    def test_spooled_rows_survive_input_edits_and_preserve_earlier_assessments(self):
        h = fixture(json.loads(CASES.read_bytes()))
        old = h.review(**draft(h))
        original = h.export()
        stream = BytesIO(original)
        with TemporaryDirectory() as tmp, Ledger.spool(stream, expected=h.revision, directory=tmp) as disk:
            stream.seek(0)
            stream.write(b"changed")
            self.assertEqual(disk.export(), original)
            self.assertEqual(disk.review(**draft(disk)), old)
            watch = query(disk)
            before = watch.answer()
            for ledger in (disk, h):
                ledger.add("late", "case", "reader", facts={"reply": "ok", "text": "été a"},
                           links=[("uses", "B", "reason"), ("cites", "A", "counterexample"),
                                  ("uses", "B", "artifact")])
            new = disk.review(**draft(disk))
            self.assertEqual(new, h.review(**draft(h)))
            self.assertEqual(watch.answer(), query(h).answer())
            self.assertEqual(disk.trace("B")["later"], ["late"])
            self.assertEqual(len(disk["late"]["links"]), 3)
            with self.assertRaisesRegex(ValueError, "duplicate observation"):
                disk.add("late", "case", "second")
            with self.assertRaisesRegex(ValueError, "span mismatch"):
                disk.add("copy", "extract", "reader", facts={"text": "ete"},
                         links=[("span", "late", "copy", [0, 0, 5])])
            for ledger in (disk, h):
                ledger.add("copy", "extract", "reader", facts={"text": "été"},
                           links=[("span", "late", "copy", [0, 0, 5])])
            self.assertEqual(disk.trace("copy"), h.trace("copy"))
            pair = [pin(old), pin(new)]
            self.assertEqual(disk.discuss(old, new, expected=pair), h.discuss(old, new, expected=pair))
            self.assertEqual(before["revision"], pin(original))
            output = BytesIO()
            disk.write(output)
            self.assertEqual(output.getvalue(), h.export())
        with self.assertRaises(ValueError):
            disk["late"]

    def test_spool_rejects_invalid_histories_and_writes_before_indexing(self):
        h = fixture(json.loads(CASES.read_bytes()))
        raw = h.export()
        with TemporaryDirectory() as tmp:
            for data, expected in ((raw, "wrong"), (raw[:-1], h.revision), (raw[:-1], pin(raw[:-1])),
                                   (raw.replace(b'"id":', b'"id":"a","id":'), h.revision)):
                with self.assertRaises(ValueError):
                    with Ledger.spool(BytesIO(data), expected=expected, directory=tmp):
                        self.fail("invalid history accepted")
            read, write = os.pread, os.pwrite
            with (patch("itl_inference.os.pwrite", lambda fd, data, at: write(fd, data[:17], at)),
                  patch("itl_inference.os.pread", wraps=read) as reads,
                  Ledger.spool(BytesIO(raw), expected=h.revision, directory=tmp) as disk):
                reads.assert_not_called()  # no spans require a parent lookup
                with patch("itl_inference.os.pread", lambda fd, size, at: read(fd, min(size, 13), at)):
                    self.assertEqual(disk.export(), raw)
                    self.assertEqual(disk._prefix(2).export(), h._prefix(2).export())
                with patch("itl_inference.os.pread", side_effect=[b"x", b""]), self.assertRaises(OSError):
                    disk["B"]

                def stalled(fd, data, at):
                    return write(fd, data[:5], at) if at == len(raw) - len(HEADER) else 0

                with patch("itl_inference.os.pwrite", stalled), self.assertRaises(OSError):
                    disk.add("late", "case", "reader", links=[("uses", "B", "reason")])
                self.assertEqual(disk.trace("B"), h.trace("B"))
                self.assertEqual(disk.export(), raw)
                self.assertEqual(disk.revision, h.revision)
                self.assertEqual(disk.add("late", "case", "reader"), "late")
                h.add("late", "case", "reader")
                self.assertEqual(disk.export(), h.export())
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_cli_returns_private_assessment_and_compares_offline(self):
        h = fixture(json.loads(CASES.read_bytes()))
        with TemporaryDirectory() as tmp:
            inventory, request, output = (Path(tmp) / f for f in ("history.jsonl", "draft.json", "review.json"))
            inventory.write_bytes(h.export())
            request.write_bytes(encode(dict(draft(h), revision=h.revision)))

            def run(*args):
                argv = ["reader", str(inventory), "--pin", h.revision, *map(str, args)]
                with patch("sys.argv", argv), redirect_stdout(StringIO()) as stdout:
                    main()
                return stdout.getvalue().strip()

            missing = fixture(json.loads(CASES.read_bytes()), withheld=True)
            with self.assertRaisesRegex(ValueError, "draft inventory"):
                missing.review(**json.loads(request.read_bytes()))
            digest = run("--review", request, output)
            self.assertEqual(digest, pin(h.review(**draft(h))))
            self.assertEqual(run("--review-pin", request), digest)
            self.assertEqual(output.stat().st_mode & 0o077, 0)
            with self.assertRaises(FileExistsError):
                run("--review", request, output)
            result = json.loads(run("--discuss", output, digest, output, digest))
            self.assertEqual(json.loads(run("--spool", tmp, "--discuss", output, digest, output, digest)), result)
            self.assertEqual(json.loads(run("--spool", tmp, "--discuss-drafts",
                                            request, digest, request, digest)), result)
            with self.assertRaisesRegex(ValueError, "pin"):
                run("--discuss-drafts", request, pin(request.read_bytes()), request, digest)
            self.assertEqual(result["query_change"]["same"], ["A", "B", "D"])
            self.assertEqual(result["query_change"]["unavailable"], ["C"])

    def test_match_watch_reopens_only_the_key_with_a_late_duplicate(self):
        h = Ledger()
        q = dict(kind="read", by=["case"], arm="arm", left="a", right="b",
                 measure="score", where={"selected": True})
        stream = h.watch_pairs(**q)
        self.assertEqual(stream.summary()["through"], 0)
        self.assertIsNone(stream.case({"case": 0}))
        q["where"]["selected"] = False
        def add(case, arm, score=1, selected=True):
            h.add(str(len(h)), "read", "study",
                  facts=dict(case=case, arm=arm, score=score, selected=selected))
        add(0, "b")
        add(False, "a")
        h.add("elsewhere", "message", "unrelated")
        self.assertEqual(stream.update(), 3)
        self.assertEqual(stream.update(), 0)
        self.assertEqual(stream.summary()["cases"]["unresolved"], 2)
        add(0, "a", False)
        add(False, "b")
        old = stream.answer()
        self.assertEqual(stream.case({"case": 0})["status"], "changed")
        row = stream.case({"case": False})
        self.assertEqual(row["status"], "same")
        row["left"].clear()
        add(0, "a")
        add(1, "b", selected=False)
        add(None, "b")
        add(2, "a", None)
        add(2, "b")
        self.assertEqual(stream.update(), 5)
        summary = stream.summary()
        self.assertEqual(summary["cases"], {"same": 1, "changed": 0, "unresolved": 2})
        self.assertEqual((summary["excluded"], summary["unknown"]), (1, 1))
        self.assertEqual(len(stream.case({"case": 0})["left"]), 2)
        self.assertEqual(len(old["changed"][0]["left"]), 1)
        self.assertEqual(len(stream.case({"case": False})["left"]), 1)
        self.assertEqual(stream.answer(), h.pairs(**summary["question"]))
        with self.assertRaises(ValueError):
            stream.case({"wrong": False})

    def test_sensitivity_preserves_reversals_and_retracts_ambiguous_examples(self):
        h = Ledger()
        q = dict(kind="read", by=["story"], arm="view", arms=["a","b"], measure="vote", where={"round":2})
        w = h.watch_patterns(**q)
        fields = ["repeat", "check"]

        def add(story, view, vote, repeat, n=2):
            h.add(str(len(h)), "read", "test", facts=dict(story=story, view=view, vote=vote,
                                                         repeat=repeat, check={"x":[1]}, round=n))

        add(0,"a",False,True)
        add(1,"b",True,False)
        add(1,"a",False,True)
        add(0,"b",True,False)
        initial = w.sensitivity(fields)
        self.assertEqual(initial["measures"], ["vote","repeat","check"])
        self.assertEqual(initial["cells"], [dict(slots=["single","single"], cases=2, example=dict(story=1),
                                                values=[[False,True],[True,False],[{"x":[1]},{"x":[1]}]])])
        w.coverage()
        w.joint_agreements("repeat")
        add(2,"a",0,True)
        add(2,"b",True,False)
        add(1,"b",True,False)
        add(1,"b",False,True)
        add(3,"a",True,None)
        add(4,"b",None,"gap")
        add(5,"a",True,False,3)
        add(6,"c",True,False)
        add(None,"b",True,True)
        current = w.sensitivity(fields)
        self.assertEqual(current["cases"], dict(changed=2,same=0,unresolved=3))
        self.assertEqual((current["excluded"],current["unknown"]), (2,1))
        cells = {cell["example"]["story"]:cell for cell in current["cells"]}
        self.assertEqual(set(cells), set(range(5)))
        self.assertIs(cells[0]["values"][0][0], False)
        self.assertIs(type(cells[2]["values"][0][0]), int)
        self.assertEqual(cells[1]["slots"], ["single","duplicate"])
        self.assertEqual(cells[1]["values"][1], [True,None])
        self.assertEqual(cells[3]["slots"], ["single","absent"])
        self.assertEqual(cells[3]["values"][:2], [[True,None],[None,None]])
        self.assertEqual(cells[4]["values"][:2], [[None,None],[None,"gap"]])
        self.assertEqual(len(w.case(cells[1]["example"])["slots"]["b"]), 3)
        self.assertEqual(initial["cells"][0]["cases"], 2)
        cells[0]["values"][2][0]["x"].clear()
        cells[0]["example"].clear()
        current["measures"].clear()
        add(3,"b",True,True)
        for spec in (fields, ("check","repeat"), ["repeat"], fields):
            self.assertEqual(encode(w.sensitivity(spec)), encode(h.watch_patterns(**q).sensitivity(spec)))
        self.assertEqual(w.coverage(), h.watch_patterns(**q).coverage())
        self.assertEqual(w.joint_agreements("repeat"), h.watch_patterns(**q).joint_agreements("repeat"))
        for spec in ("repeat", [], ["repeat","repeat"], ["vote"], [None], [""]):
            with self.assertRaises(ValueError):
                w.sensitivity(spec)

        with TemporaryDirectory() as directory:
            path = Path(directory)/"history"
            path.write_bytes(h.export())
            args = ["reader",str(path),"--pin",h.revision,"--patterns",encode(q).decode(),
                    "--sensitivity",*fields]
            with patch("sys.argv",args), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(json.loads(out.getvalue()),w.sensitivity(fields))

    def test_joint_agreements_retract_both_labels_only_on_the_changed_case(self):
        h = Ledger()
        q = dict(kind="review",by=["story"],arm="view",arms=["a","b","c"],measure="reply")
        w = h.watch_patterns(**q)
        w.coverage()
        w.agreements()
        w.joint_agreements("input")

        def add(story, view, **facts):
            h.add(str(len(h)),"review","test",facts=dict(story=story,view=view,**facts))

        add(1,"b",input=False,reply="same")
        add(1,"a",input=0)
        add(2,"b",input=[1],reply="same")
        add(2,"a",input={"count":1})
        before = w.joint_agreements("input")
        self.assertEqual(before["joint"],[dict(pattern=["gap",1,"absent"],other=[1,2,"absent"],
                                              example=dict(story=1),cases=2)])
        add(1,"a",reply="same")
        add(1,"c",reply="same")
        add(3,"c",input=[1],reply=False)
        add(3,"a",input=[1],reply=False)
        add(3,"b",input=[1],reply=0)
        add(3,"outside")
        after = w.joint_agreements("input")
        self.assertEqual(after["cases"],dict(changed=1,same=0,unresolved=2))
        self.assertEqual(after["excluded"],1)
        self.assertCountEqual(after["joint"],[
            dict(pattern=["duplicate",1,1],other=["duplicate",1,"gap"],example=dict(story=1),cases=1),
            dict(pattern=["gap",1,"absent"],other=[1,2,"absent"],example=dict(story=2),cases=1),
            dict(pattern=[1,2,1],other=[1,1,1],example=dict(story=3),cases=1)])
        self.assertEqual(after,h.watch_patterns(**q).joint_agreements("input"))
        self.assertEqual(before["joint"][0]["cases"],2)
        after["joint"][0]["example"]["story"] = 99
        add(1,"a",reply="other")
        for field in ("input","view","input"):
            self.assertEqual(w.joint_agreements(field),h.watch_patterns(**q).joint_agreements(field))
        self.assertEqual(w.coverage(),h.watch_patterns(**q).coverage())
        for field in ("",None,"reply"):
            with self.assertRaises(ValueError):
                w.joint_agreements(field)
        with TemporaryDirectory() as directory:
            path = Path(directory)/"history"
            path.write_bytes(h.export())
            args = ["reader",str(path),"--pin",h.revision,"--patterns",encode(q).decode(),
                    "--joint-agreements","input"]
            with patch("sys.argv",args), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(json.loads(out.getvalue()),w.joint_agreements("input"))

    def test_agreements_keep_the_first_still_unambiguous_example(self):
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="slot", arms=["a","b","c"], measure="v")
        w = h.watch_patterns(**q)

        def add(i, slot, v):
            h.add(str(len(h)), "read", "test", facts=dict(item=i, slot=slot, v=v))

        add(0,"a",False)
        add(1,"b",{"id":2})
        add(1,"c",[1])
        add(1,"a",[1])
        add(0,"b",0)
        add(0,"c",False)
        add(2,"a",None)
        add(2,"b",1)
        add(2,"c",1)
        w.directions()
        early = w.agreements()
        self.assertEqual(early["agreements"], [dict(pattern=[1,2,1], cases=2, example=dict(item=1))])
        self.assertEqual(early["cases"]["unresolved"], 1)
        early["agreements"][0]["example"]["item"] = 99
        self.assertEqual(w.agreements(), h.watch_patterns(**q).agreements())
        add(1,"b",{"id":2})
        for key in "abc":
            add(3,key,"same")
        self.assertEqual(w.pairwise([["a","b"]])["cases"]["unresolved"], 2)
        result = w.agreements()
        self.assertEqual(result["agreements"], [
            dict(pattern=[1,1,1], cases=1, example=dict(item=3)),
            dict(pattern=[1,2,1], cases=1, example=dict(item=0))])
        add(0,"b",True)
        self.assertEqual(w.agreements()["agreements"], result["agreements"][:1])
        self.assertEqual(w.agreements(), h.watch_patterns(**q).agreements())
        with TemporaryDirectory() as folder:
            path = Path(folder)/"reading"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--patterns", encode(q).decode(), "--agreements"]
            with patch("sys.argv", args), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(json.loads(out.getvalue()), w.agreements())

    def test_pattern_coverage_tracks_missing_gaps_and_late_duplicates(self):
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="slot", arms=["a", "b", "c"], measure="v")
        w = h.watch_patterns(**q)

        def add(i, slot, value):
            h.add(str(len(h)), "read", "test", facts=dict(item=i, slot=slot, v=value))

        add(0, "b", None)
        add(1, "a", False)
        h.add("withheld", "read", "test", facts=dict(item=1, slot="b"), gaps=dict(v="withheld"))
        add(0, "a", 0)
        add(None, "b", 0)
        add(2, "other", 0)
        w.agreements()
        before = w.coverage()
        self.assertEqual((before["excluded"], before["unknown"]), (1, 1))
        self.assertEqual(before["coverage"], [
            dict(pattern=["measured", "gap", "absent"], cases=2, example=dict(item=1))])
        case = w.case(before["coverage"][0]["example"])
        self.assertEqual(case["slots"]["b"][0]["gap"], "withheld")
        self.assertNotIn("c", case["slots"])
        add(1, "b", 1)
        add(0, "b", 1)
        add(1, "b", 1)
        self.assertEqual(w.coverage()["coverage"], [
            dict(pattern=["measured", "duplicate", "absent"], cases=2, example=dict(item=1))])
        add(1, "c", 0)
        for arm in q["arms"]:
            add(2, arm, False)
        self.assertEqual(w.agreements()["cases"], dict(same=1, changed=0, unresolved=2))
        after = w.coverage()
        self.assertEqual(after["coverage"], [
            dict(pattern=["measured", "duplicate", "absent"], cases=1, example=dict(item=0)),
            dict(pattern=["measured", "duplicate", "measured"], cases=1, example=dict(item=1)),
            dict(pattern=["measured"]*3, cases=1, example=dict(item=2))])
        self.assertEqual(before["coverage"][0]["cases"], 2)
        delayed = h.watch_patterns(**q)
        delayed.update()
        self.assertEqual(after, delayed.coverage())
        after["coverage"][0]["example"]["item"] = 17
        self.assertEqual(w.coverage(), h.watch_patterns(**q).coverage())
        with TemporaryDirectory() as folder:
            path = Path(folder)/"reading"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--patterns", encode(q).decode(), "--coverage"]
            with patch("sys.argv", args), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(json.loads(out.getvalue()), w.coverage())

    def test_ordered_factors_keep_their_slots_across_sorted_json_and_flag_legacy_maps(self):
        h = Ledger()
        arms = ["zz", "ab", "ac", "aa"]
        for case in range(2):
            for slot, value in zip(arms, [False, False, True, True]):
                h.add(str(case)+slot, "read", "fixture", facts=dict(item=case, slot=slot, value=value))
        w = h.watch_patterns(kind="read", by=["item"], arm="slot", arms=arms, measure="value")
        factors = [dict(levels=["later", "early"], field="z"), dict(levels=["two", "one"], field="a")]
        pairs = [["zz", "ac"], ["zz", "ab"]]
        saved = encode(dict(question=w.summary()["question"], factors=factors, pairs=pairs))
        spec = decode(saved)
        restored = h.watch_patterns(**spec["question"])
        crossed = w.crossed(factors)
        self.assertEqual([(f["field"], f["edges"]["changed"]) for f in crossed["factors"]],
                         [("z", 4), ("a", 0)])
        self.assertEqual(restored.crossed(spec["factors"]), crossed)
        gain = w.interaction(factors, "z", "a", bounds=True)
        self.assertEqual(gain["complete"], dict(groups=2, first=2, second=2, net=0))
        self.assertEqual(restored.interaction(spec["factors"], "z", "a", bounds=True), gain)
        self.assertEqual(restored.pairwise(spec["pairs"]), w.pairwise(pairs))
        self.assertEqual([p["changed"] for p in w.pairwise(pairs)["pairs"]], [2, 0])
        for altered in (dict(factors=factors[::-1]), dict(pairs=pairs[::-1]),
                        dict(factors=[dict(factors[0], levels=["early", "later"]), factors[1]]),
                        dict(question=dict(spec["question"], arms=arms[::-1]))):
            self.assertNotEqual(pin(saved), pin(encode(dict(spec, **altered))))

        legacy = {f["field"]: f["levels"] for f in factors}
        with self.assertWarnsRegex(UserWarning, "ambiguous order"):
            self.assertEqual(encode(w.crossed(legacy)), encode(crossed))
        with self.assertWarnsRegex(UserWarning, "ambiguous order"):
            self.assertEqual(encode(w.interaction(legacy, "z", "a", bounds=True)), encode(gain))
        with self.assertWarnsRegex(UserWarning, "ambiguous order"):
            misordered = w.crossed(decode(encode(legacy)))
        self.assertEqual([(f["field"], f["edges"]["changed"]) for f in misordered["factors"]],
                         [("a", 4), ("z", 0)])
        for invalid in (factors[:1], factors[:1]*2, [factors[0], dict(factors[1], levels={"one", "two"})],
                        [factors[0], dict(factors[1], slot="zz")], [factors[0], {"field": "a"}]):
            with self.assertRaises(ValueError):
                w.crossed(invalid)
            with self.assertRaises(ValueError):
                w.interaction(invalid, "z", "a", bounds=True)
        with self.assertRaises(ValueError):
            w.pairwise({("zz", "ac"), ("zz", "ab")})

    def test_crossed_comparisons_change_one_factor_and_retain_typed_evidence(self):
        h = Ledger()
        arms = list("abcdefgh")
        w = h.watch_patterns(kind="read", by=["item"], arm="slot", arms=arms, measure="value")
        factors = dict(question=["tell", "read"], order=["ab", "ba"], repeat=["first", "second"])
        for item, values in enumerate(([False]*4 + [0]*4, ["a", "a", "b", "b"]*2, [1, 2]*4, [True]*8)):
            for slot, value in zip(arms, values):
                h.add(str(item)+slot, "read", "fixture", facts=dict(item=item, slot=slot, value=value))
        with self.assertWarnsRegex(UserWarning, "ambiguous order"):
            result = w.crossed(factors)
        self.assertEqual(result["cases"], dict(same=1, changed=3, unresolved=0))
        self.assertEqual([f["field"] for f in result["factors"]], list(factors))
        for i, field in enumerate(result["factors"]):
            self.assertEqual(field["edges"], dict(same=12, changed=4, unresolved=0))
            self.assertEqual(field["cases"], dict(same=3, changed=1, unresolved=0))
            self.assertEqual(field["levels"], factors[field["field"]])
            change, = (r for r in field["directions"] if encode(r["left"]) != encode(r["right"]))
            self.assertEqual(change["edges"], 4)
            self.assertEqual(change["example"], dict(item=i))
            self.assertEqual(change["slots"], ["a", "ecb"[i]])
            slots = w.case(change["example"])["slots"]
            rows = [slots[s][0] for s in change["slots"]]
            self.assertEqual(change["ids"], [r["id"] for r in rows])
            self.assertEqual(encode([change["left"], change["right"]]), encode([r["value"] for r in rows]))
        for invalid in (None, {}, [1,2,3], {"one": ["a", "b"]}, dict(factors, repeat="ab"),
                        dict(factors, repeat=["a", "a"]), dict(factors, repeat=["a", "b", "c"])):
            with self.assertRaises(ValueError):
                w.crossed(invalid)

        with TemporaryDirectory() as folder:
            path = Path(folder)/"reading"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--patterns", encode(result["question"]).decode()]
            for field, levels in factors.items():
                args.extend(["--factor", field, *levels])
            with patch("sys.argv", args), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(json.loads(out.getvalue()), result)
            with patch("sys.argv", args + args[-4:]), patch("sys.stderr", StringIO()), self.assertRaises(SystemExit):
                main()

    def test_crossed_edges_survive_missing_neighbors_and_retract_late_duplicates(self):
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="slot", arms=list("abcd"), measure="value")
        w = h.watch_patterns(**q)
        factors = [dict(field="order", levels=["ab", "ba"]), dict(field="repeat", levels=["first", "second"])]

        def add(item, slot, value):
            h.add(str(len(h)), "read", "fixture", facts=dict(item=item, slot=slot, value=value))

        add(1, "a", "x")
        add(2, "a", "x")
        for item in (2, 1):
            add(item, "b", "y")
            add(item, "c", "x")
            add(item, "d", "y")
        add(3, "a", None)
        add(3, "c", "x")
        add(4, "x", "y")
        add(None, "d", "y")
        w.update()
        before = w.crossed(factors)
        self.assertEqual((before["excluded"], before["unknown"]), (1, 1))
        repeated = before["factors"][1]
        self.assertEqual(repeated["directions"][0]["example"], dict(item=2))
        self.assertEqual(repeated["edges"], dict(same=0, changed=4, unresolved=2))
        add(2, "a", "x")
        add(2, "a", "x")
        add(3, "d", "x")
        w.coverage()
        result = w.crossed(factors)
        self.assertEqual(result, h.watch_patterns(**q).crossed(factors))
        order, repeat = result["factors"]
        self.assertEqual(order["edges"], dict(same=3, changed=0, unresolved=3))
        self.assertEqual(order["cases"], dict(same=1, changed=0, unresolved=2))
        self.assertEqual(repeat["edges"], dict(same=1, changed=3, unresolved=2))
        self.assertEqual(repeat["cases"], dict(same=0, changed=1, unresolved=2))
        self.assertEqual(repeat["directions"][1]["example"], dict(item=1))
        self.assertEqual(repeated["directions"][0]["example"], dict(item=2))
        repeat["directions"][1]["example"]["item"] = 42
        self.assertEqual(w.crossed(factors), h.watch_patterns(**q).crossed(factors))

    def test_crossed_bounds_count_known_partners_even_in_partial_cases(self):
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="slot", arms=list("abcd"), measure="value")
        w = h.watch_patterns(**q)
        factors = [dict(field="menu", levels=["plain", "named"]), dict(field="repeat", levels=["first", "second"])]

        def add(item, slot, value):
            h.add(str(len(h)), "read", "fixture", facts=dict(item=item, slot=slot, value=value))

        self.assertEqual(w.crossed(factors, bounds=False)["factors"][0]["bounds"]["cells"], [])
        add(1, "a", 0)
        add(1, "c", False)
        add(2, "b", False)
        add(2, "d", None)
        add(3, "c", "gap")
        add(3, "c", "gap")
        add(None, "c", False)
        add(4, "e", False)
        result = w.crossed(factors, bounds=False)
        self.assertEqual((result["unknown"], result["excluded"]), (1, 1))
        menu, repeat = result["factors"]
        self.assertEqual(menu["cases"], dict(same=0, changed=0, unresolved=3))
        self.assertEqual(menu["bounds"]["complete"], dict(edges=1, left=0, right=1, net=1))
        self.assertEqual(repeat["bounds"]["complete"]["edges"], 0)
        cells = menu["bounds"]["cells"]
        self.assertEqual(sum(c["edges"] for c in cells), 6)
        self.assertIn(dict(left="absent", right="duplicate", edges=1, slots=["a","c"], example={"item":3}), cells)
        self.assertIn(dict(left="match", right="gap", edges=1, slots=["b","d"], example={"item":2}), cells)
        # One match gained, one vulnerable to loss and four edges free to move either way.
        self.assertEqual((menu["bounds"]["low"], menu["bounds"]["high"]), (-4, 5))
        self.assertEqual((repeat["bounds"]["low"], repeat["bounds"]["high"]), (-4, 5))

        frozen = encode(result)
        for row in ((2,"a",0), (2,"c",False), (1,"a",0), (1,"a",False), (1,"d","gap")):
            add(*row)
            for target in (False, 0, "gap"):
                current = w.crossed(factors, bounds=target)
                self.assertEqual(encode(current), encode(h.watch_patterns(**q).crossed(factors, bounds=target)))
                for factor in current["factors"]:
                    factor.pop("bounds")
                self.assertEqual(encode(current), encode(w.crossed(factors)))
        later = w.crossed(factors, bounds=False)["factors"][0]["bounds"]
        self.assertIn(dict(left="other", right="match", edges=1, slots=["a","c"], example={"item":2}),
                      later["cells"])
        self.assertEqual(len(w.case({"item": 1})["slots"]["a"]), 3)
        self.assertEqual(encode(result), frozen)
        with self.assertRaises(ValueError):
            w.crossed(factors, bounds=None)

    def test_crossed_bounds_use_typed_values_in_the_installed_reader(self):
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="slot", arms=list("abcd"), measure="value")
        factors = [dict(field="menu", levels=["plain", "named"]), dict(field="repeat", levels=["first", "second"])]
        for slot, value in zip("abcd", [False, True, 0, 0]):
            h.add(slot, "read", "fixture", facts=dict(item=1, slot=slot, value={"x": value}))
        w = h.watch_patterns(**q)
        expected = w.crossed(factors, bounds={"x": 0})
        menu = expected["factors"][0]["bounds"]
        self.assertEqual((menu["low"], menu["high"]), (2, 2))
        self.assertEqual(menu["complete"], dict(edges=2, left=0, right=2, net=2))
        menu["value"]["x"] = False
        menu["cells"][0]["example"].clear()
        with TemporaryDirectory() as folder:
            path = Path(folder)/"history"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--bounds", '{"x":0}', "--spool", folder]
            patterns = ["--patterns", encode(q).decode()]
            pair = dict(kind="read", by=["item"], arm="slot", left="a", right="b", measure="value")
            pairs = ["--pairs", encode(pair).decode()]
            for extra in (patterns, pairs + ["--strata", "team"], pairs + ["--directions"]):
                with patch("sys.argv", args + extra), patch("sys.stderr", StringIO()), self.assertRaises(SystemExit):
                    main()
            for factor in factors:
                patterns.extend(["--factor", factor["field"], *factor["levels"]])
            with patch("sys.argv", args + patterns), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(encode(json.loads(out.getvalue())), encode(w.crossed(factors, bounds={"x": 0})))

    def test_interaction_compares_gains_at_fixed_repeat_and_replaces_late_examples(self):
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="slot", arms=list("abcdefgh"), measure="value")
        factors = [dict(field="menu", levels=["plain", "named"]), dict(field="repeat", levels=["first", "second"]),
                   dict(field="reader", levels=["lee", "sam"])]
        w = h.watch_patterns(**q)

        def add(item, slot, value):
            h.add(str(len(h)), "read", "fixture", facts=dict(item=item, slot=slot, value=value))

        def compare(watch):
            return watch.interaction(factors, "menu", "reader", bounds=False)

        self.assertEqual(compare(w)["groups"], 0)
        for item in (2, 1):
            for slot, value in zip("abef", [False, 0, 0, False]):
                add(item, slot, value)
        add(None, "a", False)
        add(3, "x", False)
        result = compare(w)
        self.assertEqual((result["unknown"], result["excluded"]), (1, 1))
        self.assertEqual(result["cases"]["unresolved"], 2)
        self.assertEqual(result["groups"], 4)
        self.assertEqual(result["complete"], dict(groups=2, first=-2, second=2, net=4))
        self.assertEqual((result["low"], result["high"]), (0, 8))
        self.assertEqual(result["cells"], [
            dict(pattern=["absent"]*4, groups=2, slots=list("cgdh"), example=dict(item=2)),
            dict(pattern=["match","other","other","match"], groups=2, slots=list("aebf"), example=dict(item=2))])
        frozen = encode(result)
        for row in ((2,"a",False), (2,"a",0), (2,"b",None), (1,"c",None), (1,"g",False), (1,"h",0)):
            add(*row)
            w.crossed(factors, bounds=0)
            self.assertEqual(encode(compare(w)), encode(compare(h.watch_patterns(**q))))
        later = compare(w)
        self.assertEqual(later["complete"], dict(groups=1, first=-1, second=1, net=2))
        # Item 2 contributes [0,2] and [-2,2]. Item 1 contributes 2 and [-2,0].
        self.assertEqual((later["low"], later["high"]), (-2, 6))
        self.assertIn(dict(pattern=["gap","match","absent","other"], groups=1, slots=list("cgdh"),
                           example=dict(item=1)), later["cells"])
        self.assertIn(dict(result["cells"][1], groups=1, example=dict(item=1)), later["cells"])
        self.assertEqual(encode(result), frozen)
        later["cells"][0]["example"].clear()
        self.assertEqual(compare(w), compare(h.watch_patterns(**q)))
        for x, y, target in (("menu", "menu", 0), ("order", "menu", 0), ("menu", "reader", None)):
            with self.assertRaises(ValueError):
                w.interaction(factors, x, y, bounds=target)

    def test_interaction_bounds_match_all_completions_and_reader_options(self):
        from itertools import product
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="slot", arms=list("abcd"), measure="value")
        factors = [dict(field="menu", levels=["plain", "named"]), dict(field="reader", levels=["lee", "sam"])]
        low = high = 0
        for i, values in enumerate(product((0, 1, None), repeat=4)):
            for slot, value in zip("abcd", values):
                h.add(str(i)+slot, "read", "fixture", facts=dict(item=i, slot=slot, value=value))
            outcomes = product(*[(0, 1) if v is None else [v] for v in values])
            possible = [(d-b)-(c-a) for a,b,c,d in outcomes]
            low += min(possible)
            high += max(possible)
        result = h.watch_patterns(**q).interaction(factors, "menu", "reader", bounds=1)
        self.assertEqual((result["low"], result["high"], result["complete"]["groups"]), (low, high, 16))
        with TemporaryDirectory() as folder:
            path = Path(folder)/"history"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--patterns", encode(q).decode(), "--spool", folder]
            design = ["--factor", "menu", "plain", "named", "--factor", "reader", "lee", "sam"]
            option = ["--interaction", "menu", "reader"]
            for extra in (option, design + option, design + ["--bounds", "1", "--interaction", "menu", "menu"]):
                with patch("sys.argv", args + extra), patch("sys.stderr", StringIO()), self.assertRaises(SystemExit):
                    main()
            with patch("sys.argv", args + design + option + ["--bounds", "1"]), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(encode(json.loads(out.getvalue())), encode(result))

    def test_excerpt_leaves_the_boundary_visible_and_restores_the_source(self):
        h = Ledger()
        h.add("base","original","private-source",facts={"text":"unselected body"})
        h.add("peer","memo","worker",links=[("from","base","report")])
        h.add("reply","choice","agent",links=[("uses","base","first"),("uses","peer","second"),
                                              ("uses","base","third")])
        with Ledger.spool(BytesIO(h.export()),expected=h.revision) as disk:
            part = disk.excerpt(["reply","peer"])
        self.assertEqual([r["id"] for r in part.rows()], ["base","peer","reply"])
        self.assertEqual(part["reply"], h["reply"])
        self.assertEqual(part["base"]["mode"], "gap")
        self.assertEqual(part["base"]["source"], "excerpt/"+h.revision)
        self.assertNotIn(b"private-source", part.export())
        self.assertNotIn(b"unselected body", part.export())
        old = part.revision
        self.assertEqual(h.excerpt(["reply","base","peer"]).export(), h.export())
        self.assertEqual(old,part.revision)
        for bad in (None, [], "base", ["peer","peer"], ["new"], [["peer"]]):
            with self.assertRaises(ValueError):
                h.excerpt(bad)

    def test_excerpt_requires_span_sources_and_writes_a_new_pinned_file(self):
        h = Ledger()
        h.add("a","text","fixture",facts=dict(text="abc"))
        h.add("b","copy","fixture",facts=dict(text="bc"),links=[("span","a","excerpt",[1,0,2])])
        with TemporaryDirectory() as folder:
            root = Path(folder)
            ids,output = root/"ids",root/"selection"
            (root/"in").write_bytes(h.export())
            args = ["reader", str(root/"in"), "--pin", h.revision, "--spool", folder,
                    "--excerpt", str(ids), str(output)]
            with patch("sys.argv",args), redirect_stdout(StringIO()) as out:
                ids.write_bytes(encode(["b"]))
                with self.assertRaisesRegex(ValueError, "checked span"):
                    main()
                self.assertFalse(output.exists())
                ids.write_bytes(encode(["b","a"]))
                main()
                with self.assertRaises(FileExistsError):
                    main()
            selected = Ledger.read(BytesIO(output.read_bytes()),expected=out.getvalue().strip())
            self.assertEqual(h.revision,selected.revision)
            self.assertEqual(output.stat().st_mode & 0o077, 0)

    def test_selected_match_all_two_slot_completions(self):
        from itertools import product
        q = dict(kind="read", by=["item"], arm="slot", arms=list("ab"), measure="hit")
        h = Ledger()
        w = h.watch_patterns(**q)
        expected = {}
        low = high = 0
        for i, values in enumerate(product((False, True, None), repeat=6)):
            for slot, (hit, x, y) in zip("ab", (values[:3], values[3:])):
                h.add(str(i)+slot, "read", "fixture", facts=dict(item=i, slot=slot, hit=hit, x=x, y=y))
            completions = product(*[(False, True) if v is None else [v] for v in values])
            pairs = frozenset(((a and x) or (b and u), (a and y) or (b and v))
                              for a, x, y, b, u, v in completions)
            changes = [b-a for a,b in pairs]
            expected[pairs] = expected.get(pairs, 0) + 1
            low += min(changes)
            high += max(changes)
            if i%20 == 0:
                r = w.selected_match("x", "y", bounds=True)
                self.assertEqual((r["low"], r["high"]), (low, high))
        r = w.selected_match("x", "y", bounds=True)
        self.assertEqual({frozenset(map(tuple, row["possible"])):row["cases"] for row in r["cells"]}, expected)
        self.assertEqual(r, h.watch_patterns(**q).selected_match("x", "y", bounds=True))
        for a,b,v in (("x","x",0), ("x","hit",True), (1,"y",True), ("x","y",None)):
            with self.assertRaises(ValueError):
                w.selected_match(a,b,bounds=v)

    def test_selected_match_late_slots_unknown_flags_and_typed_values(self):
        q = dict(kind="read", by=["item"], arm="slot", arms=list("ab"), measure="hit")
        h = Ledger()
        w = h.watch_patterns(**q)

        def check(expected):
            r = w.selected_match("x","y", bounds=1)
            self.assertEqual((r["low"],r["high"]),expected)
            self.assertEqual(r,h.watch_patterns(**q).selected_match("x","y", bounds=1))
            return r

        def add(slot,x,y,hit):
            h.add(str(len(h)), "read","fixture",facts=dict(item=1,slot=slot,x=x,y=y,hit=hit))

        add("a",False,True,True)
        first = check((-1,1))
        add("b",True,True,None)
        r = check((0,0))
        self.assertEqual(r["matches"]["left"],dict(low=0,high=1))
        self.assertEqual(r["cells"][0]["possible"],[[False,False],[True,True]])
        self.assertEqual(w.selected_match("y","x",bounds=True)["low"],-1)
        add("a",True,False,1)
        self.assertEqual(first["low"],-1)
        check((-1,1))
        h = Ledger()
        w = h.watch_patterns(**q)
        add("a",0,True,1)
        add("b",True,False,False)
        r = check((0,1))
        with TemporaryDirectory() as folder:
            path = Path(folder)/"history"
            path.write_bytes(h.export())
            args = ["reader",str(path),"--pin",h.revision,"--patterns",encode(q).decode(),
                    "--spool",folder,"--selected-match","x","y"]
            with patch("sys.argv",args), patch("sys.stderr",StringIO()), self.assertRaises(SystemExit):
                main()
            with patch("sys.argv",args+["--bounds","1"]), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(encode(json.loads(out.getvalue())),encode(r))

    def test_threshold_match_shared_slots_against_all_completions(self):
        from collections import Counter
        from itertools import product
        h = Ledger()
        q = dict(kind="vote", by=["case"], arm="slot", arms=list("abcd"), measure="hit")
        w = h.watch_patterns(**q)
        values = list(product((0, 1, None), repeat=4))
        for i, votes in enumerate(values):
            for arm, hit in zip("abcd", votes):
                h.add(str(i)+arm, "vote", "fixture", facts=dict(case=i, slot=arm, hit=hit))
        left, right = list("abc"), list("bcd")
        for minimum in range(1, 5):
            expected = Counter()
            for votes in values:
                completions = product(*[(0, 1) if v is None else [v] for v in votes])
                pairs = [(sum(v[:3]) >= minimum, sum(v[1:]) >= minimum) for v in completions]
                for endpoint in (min, max):
                    expected[endpoint] += endpoint(b-a for a,b in pairs)
                    for j, side in enumerate(("left", "right")):
                        expected[endpoint, side] += endpoint(p[j] for p in pairs)
            r = w.threshold_match(left, right, minimum=minimum, bounds=1)
            self.assertEqual(sum(cell["cases"] for cell in r["cells"]), len(values))
            for field, endpoint in (("low", min), ("high", max)):
                self.assertEqual(r[field], expected[endpoint])
                for side in ("left", "right"):
                    self.assertEqual(r["matches"][side][field], expected[endpoint, side])
            if minimum == 1:
                previous = w.any_match(left, right, bounds=1)
                for k in ("low", "high", "matches"):
                    self.assertEqual(previous[k], r[k])
        for invalid in (0, -1, 1.0, True, "2", None):
            with self.assertRaises(ValueError):
                w.threshold_match(left, right, minimum=invalid, bounds=1)

    def test_threshold_match_reuses_counts_and_retracts_a_late_duplicate(self):
        h = Ledger()
        q = dict(kind="vote", by=["case"], arm="slot", arms=list("abcd"), measure="hit")
        w = h.watch_patterns(**q)
        left, right = ["a", "b"], ["b", "c"]

        def answer(watch):
            return watch.threshold_match(left, right, minimum=2, bounds=True)

        def add(case, slot, hit):
            h.add(str(len(h)), "vote", "fixture", facts=dict(case=case, slot=slot, hit=hit))

        for case in ("x", "y"):
            add(case, "a", True)
            add(case, "c", True)
        first = answer(w)
        self.assertEqual((first["low"], first["high"]), (0, 0))
        self.assertEqual(first["cells"][0]["shared"], dict(low=0, high=1))
        self.assertEqual(first["cells"][0]["example"], {"case":"x"})
        add("x", "b", True)
        with patch.object(w, "_hit_ranges", wraps=w._hit_ranges) as visit:
            self.assertEqual(answer(w), answer(h.watch_patterns(**q)))
            self.assertEqual(visit.call_count, 2)
            w.threshold_match(left, right, minimum=1, bounds=True)
            self.assertEqual(visit.call_count, 2)
        add("x", "b", True)
        self.assertEqual(answer(w)["cells"][0]["example"], {"case":"y"})
        add("y", "c", True)
        self.assertEqual((answer(w)["low"], answer(w)["high"]), (-1, 0))
        add("x", "d", None)
        add("y", "b", 1)
        add("z", "d", False)
        late = answer(w)
        self.assertEqual((late["low"], late["high"]), (-1, 1))
        self.assertEqual(late["matches"]["left"], dict(low=0, high=2))
        self.assertEqual(first["cells"][0]["cases"], 2)
        self.assertEqual(late, answer(h.watch_patterns(**q)))
        self.assertEqual(w.threshold_match([], right, minimum=2, bounds=True)["low"], 0)
        self.assertEqual(w.threshold_match(left, left, minimum=2, bounds=True)["high"], 0)
        with TemporaryDirectory() as folder:
            path = Path(folder)/"history"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--patterns", encode(q).decode(),
                    "--spool", folder, "--threshold-match", "2", '["a","b"]', '["b","c"]']
            with patch("sys.argv",args), patch("sys.stderr",StringIO()), self.assertRaises(SystemExit):
                main()
            with patch("sys.argv",args+["--bounds","true"]), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(encode(json.loads(out.getvalue())), encode(late))

    def test_any_match_uses_one_completion_per_shared_slot(self):
        from itertools import product
        q = dict(kind="read", by=["item"], arm="slot", arms=list("abcd"), measure="value")
        h = Ledger()
        w = h.watch_patterns(**q)
        lo = hi = 0
        for i, values in enumerate(product((0, 1, None), repeat=4)):
            for slot, value in zip("abcd", values):
                h.add(str(i)+slot, "read", "fixture", facts=dict(item=i, slot=slot, value=value))
            completions = product(*[(0, 1) if v is None else [v] for v in values])
            possible = [any((b,c,d))-any((a,b,c)) for a,b,c,d in completions]
            lo += min(possible)
            hi += max(possible)
            r = w.any_match(list("abc"), list("bcd"), bounds=1)
            self.assertEqual((r["low"], r["high"]), (lo, hi))
        self.assertNotIn("minimum", r)
        # One and two shared hits fold into one categorical cell.
        self.assertEqual(r["cells"][0], dict(left_only="match", shared="match", right_only="match",
                                             low=0, high=0, cases=5, example={"item": 31}))
        with patch.object(w, "_last_change", side_effect=AssertionError("rescanned cases")):
            for left, right in (([], []), (["a"], ["a"]), (["a","d"], list("abcd"))):
                r = w.any_match(left, right, bounds=1)
                self.assertGreaterEqual(r["low"], 0)
                if left == right:
                    self.assertEqual(r["high"], 0)
                self.assertEqual(sum(c["cases"] for c in r["cells"]), 81)
        for bad in ("a", [1], ["x"], ["a","a"]):
            with self.assertRaises(ValueError):
                w.any_match(bad, [], bounds=0)
        with self.assertRaises(ValueError):
            w.any_match([], [], bounds=None)

    def test_any_match_retracts_a_duplicate_and_reopens_from_disk(self):
        q = dict(kind="read", by=["item"], arm="slot", arms=list("abc"), measure="value")
        h = Ledger()
        w = h.watch_patterns(**q)

        def result(watch):
            return watch.any_match(["a"], ["a", "b"], bounds=False)

        for key in ("one","two"):
            for slot, value in (("a",0), ("b",False)):
                h.add(key+slot, "read", "fixture", facts=dict(item=key, slot=slot, value=value))
        old = result(w)
        self.assertEqual(old["low"], 2)
        self.assertEqual(old["cells"][0]["example"], {"item":"one"})
        h.add("late", "read", "fixture", facts=dict(item="one", slot="b", value=False))
        r = result(w)
        self.assertEqual((r["low"],r["high"]), (1,2))
        self.assertEqual(r["matches"]["right"], dict(low=1, high=2))
        self.assertEqual(r["cells"][0]["example"], {"item":"two"})
        self.assertEqual(old["cells"][0]["cases"], 2)
        self.assertEqual(encode(r), encode(result(h.watch_patterns(**q))))
        with TemporaryDirectory() as folder:
            path = Path(folder)/"history"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--patterns", encode(q).decode(), "--spool", folder,
                    "--any-match", '["a"]', '["a","b"]']
            with patch("sys.argv",args), patch("sys.stderr",StringIO()), self.assertRaises(SystemExit):
                main()
            with patch("sys.argv",args+["--bounds","false"]), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(encode(json.loads(out.getvalue())), encode(r))

    def test_pairwise_keeps_partial_cases_and_retracts_only_affected_pairs(self):
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="slot", arms=["a", "b", "c", "d"], measure="value")
        pairs = [("a", "b"), ("c", "d"), ("b", "c")]
        w = h.watch_patterns(**q)
        def add(item, slot, value):
            h.add(str(len(h)), "read", "fixture", facts=dict(item=item, slot=slot, value=value))

        add(0, "a", False)
        add(0, "b", 0)
        add(0, "c", 0)
        add(1, "c", True)
        add(1, "d", True)
        add(None, "a", True)
        add(2, "x", True)
        w.update()
        first = w.pairwise(pairs)
        self.assertEqual(first["cases"], dict(same=0, changed=0, unresolved=2))
        self.assertEqual((first["excluded"], first["unknown"]), (1, 1))
        self.assertEqual(first["pairs"], [
            dict(left="a", right="b", changed=1, same=0, unresolved=1),
            dict(left="c", right="d", changed=0, same=1, unresolved=1),
            dict(left="b", right="c", changed=0, same=1, unresolved=1)])
        add(0, "d", True)
        add(1, "a", None)
        add(1, "b", True)
        self.assertEqual(w.directions()["cases"]["changed"], 1)
        add(0, "a", False)
        add(0, "a", True)
        later = w.pairwise(pairs)
        self.assertEqual(first["pairs"][0]["changed"], 1)
        self.assertEqual([p["unresolved"] for p in later["pairs"]], [2, 0, 0])
        self.assertEqual(later, h.watch_patterns(**q).pairwise(pairs))
        later["pairs"][0]["same"] = 99
        self.assertEqual(w.pairwise(pairs), h.watch_patterns(**q).pairwise(pairs))
        self.assertEqual(w.pairwise([["d", "b"]]), h.watch_patterns(**q).pairwise([["d", "b"]]))
        for invalid in ([], ["ab"], [["a"]], [["a", "a"]], [["a", 0]], [["a", "x"]],
                        [["a", "b"], ["b", "a"]]):
            with self.assertRaises(ValueError):
                w.pairwise(invalid)

    def test_joint_patterns_preserve_typed_measurements_order_and_late_gaps(self):
        h = Ledger()
        q = dict(kind="edit", by=["story"], arm="stage", arms=["a", "b", "c"], measure="check")
        w = h.watch_patterns(**q)
        def add(case, stage, value):
            return h.add(str(len(h)), "edit", "fixture", facts=dict(story=case, stage=stage, check=value))

        add(False, "a", True)
        add(0, "b", 0)
        add(0, "a", False)
        before = w.answer()
        self.assertEqual(w.directions()["cases"]["unresolved"], 2)
        self.assertNotIn("c", w.case({"story": 0})["slots"])
        add(0, "c", False)
        add(False, "c", True)
        add(False, "b", True)
        add(1, "a", None)
        add(1, "b", True)
        add(1, "c", True)
        add(None, "a", 1)
        add(0, "other", 1)
        directions = w.directions()
        self.assertEqual(directions["cases"], dict(same=1, changed=1, unresolved=1))
        self.assertEqual((directions["excluded"], directions["unknown"]), (1,1))
        self.assertEqual(encode(directions["directions"]), encode([
            dict(values=[False,0,False], cases=1), dict(values=[True,True,True], cases=1)]))
        self.assertEqual(w.case({"story": 1})["slots"]["a"][0]["gap"], "unavailable")
        add(False, "c", True)
        self.assertEqual(len(w.case({"story": False})["slots"]["c"]), 2)
        self.assertEqual(w.directions()["directions"], directions["directions"][:1])
        self.assertEqual(w.answer(), h.patterns(**q))
        self.assertEqual(w.directions(), h.watch_patterns(**q).directions())
        self.assertEqual(len(before["unresolved"]), 2)
        self.assertEqual(len(before["unresolved"][0]["slots"]), 1)
        for invalid in (["a"], ["a", "a"], ["a", False], "abc"):
            with self.assertRaises(ValueError):
                h.patterns(**dict(q, arms=invalid))
        with self.assertRaises(TypeError):
            h.patterns(**dict(q, left="a"))

    def test_pattern_assessments_separate_a_late_reading_from_a_changed_filter(self):
        h = Ledger()
        q = dict(kind="read", by=["item"], arm="arm", arms=["one", "two", "three"], measure="value")
        for k in q["arms"][:2]:
            h.add(k, "read", "fixture", facts=dict(item="x", arm=k, value=1))
        note = dict(draft(h), question=q, cites=[["one", "item"]])
        a = h.review(**note)
        h.add("three", "read", "fixture", facts=dict(item="x", arm="three", value=0))
        b = h.review(**dict(note, question=dict(q, where={"item":"y"})))
        result = h.discuss(a, b, expected=[pin(a), pin(b)])
        self.assertEqual(result["evidence_change"]["new"], ["three"])
        self.assertEqual(result["evidence_change"]["unavailable"], ["one","two"])
        self.assertEqual(result["query_change"]["left"], ["one","two","three"])
        self.assertEqual(result["replay"], h.patterns(**q))
        with TemporaryDirectory() as root:
            p = Path(root) / "history"
            p.write_bytes(h.export())
            args = ["reader", str(p), "--pin", h.revision, "--patterns", encode(q).decode(), "--directions"]
            with patch("sys.argv", args), redirect_stdout(StringIO()) as stdout:
                main()
            self.assertEqual(json.loads(stdout.getvalue()), h.watch_patterns(**q).directions())

    def test_pair_bounds_hold_known_sides_fixed_and_retract_late_duplicates(self):
        h = Ledger()
        q = dict(kind="visit", by=["item"], arm="arm", left="a", right="b", measure="read")
        watch = h.watch_pairs(**q)

        def add(item, arm, value):
            h.add(str(len(h)), "visit", "source", facts=dict(item=item, arm=arm, read=value))

        self.assertEqual(watch.bounds(False)["cells"], [])
        add(0, "a", False)
        add(1, "a", 0)
        add(2, "b", False)
        add(3, "a", None)
        add(3, "b", None)
        add(4, "a", 0)
        add(4, "b", False)
        add(None, "a", False)
        add(6, "c", False)
        before = watch.bounds(False)
        self.assertEqual((before["unknown"], before["excluded"]), (1, 1))
        self.assertEqual(before["complete"], dict(cases=1, left=0, right=1, net=1))
        self.assertEqual((before["low"], before["high"]), (-1, 4))
        frozen = encode(before)
        add(1, "b", False)
        after = watch.bounds(False)
        self.assertEqual(after["complete"], dict(cases=2, left=0, right=2, net=2))
        self.assertIn(dict(left="other", right="match", cases=2, example=dict(item=4)), after["cells"])
        for item, arm in ((4, "b"), (4, "b"), (2, "a"), (1, "a")):
            add(item, arm, False)
            self.assertEqual(encode(watch.bounds(False)), encode(h.watch_pairs(**q).bounds(False)))
        late = watch.bounds(False)
        self.assertEqual(late["complete"], dict(cases=1, left=1, right=1, net=0))
        self.assertEqual((late["low"], late["high"]), (-2, 3))
        self.assertIn(dict(left="other", right="duplicate", cases=1, example=dict(item=4)), late["cells"])
        self.assertEqual(len(watch.case({"item": 4})["right"]), 3)
        self.assertEqual(encode(before), frozen)
        with self.assertRaises(ValueError):
            watch.bounds(None)

    def test_pair_bounds_use_typed_values_and_identical_examples_on_a_warm_watch(self):
        h = Ledger()
        q = dict(kind="visit", by=["item"], arm="arm", left="a", right="b", measure="read")
        w = h.watch_pairs(**q)
        for i, (item, arm, value) in enumerate([
                (0, "a", 0), (1, "b", {"s": False}), (1, "a", {"s": 0}), (0, "b", {"s": False})]):
            h.add(str(i), "visit", "source", facts=dict(item=item, arm=arm, read=value))
        w.directions()
        for target in ({"s": False}, {"s": 0}, 0, False):
            result = w.bounds(target)
            self.assertEqual(encode(result), encode(h.watch_pairs(**q).bounds(target)))
        result = w.bounds({"s": False})
        self.assertEqual((result["low"], result["high"]), (2, 2))
        self.assertEqual(result["cells"], [dict(left="other", right="match", cases=2, example=dict(item=1))])
        result["cells"][0]["example"]["item"] = 9
        result["value"]["s"] = 0
        with TemporaryDirectory() as folder:
            path = Path(folder)/"history"
            path.write_bytes(h.export())
            args = ["reader", str(path), "--pin", h.revision, "--pairs", encode(q).decode(),
                    "--bounds", '{"s":false}', "--spool", folder]
            with patch("sys.argv", args), redirect_stdout(StringIO()) as out:
                main()
            self.assertEqual(encode(json.loads(out.getvalue())), encode(w.bounds({"s": False})))

    def test_directions_keep_typed_values_and_retract_an_ambiguous_pair(self):
        h = Ledger()
        def add(i, side, value):
            h.add(str(len(h)), "visit", "source", facts=dict(item=i, arm=side, read=value))
        q = dict(kind="visit", by=["item"], arm="arm", left="a", right="b", measure="read")
        w = h.watch_pairs(**q)
        add(0,"a",0)
        add(1,"a",False)
        add(1,"b",True)
        first = w.directions()
        self.assertEqual(first["cases"]["unresolved"], 1)
        add(0,"b",True)
        add(2,"a",0)
        add(2,"b",True)
        add(3,"a",None)
        add(3,"b",True)
        second = w.directions()
        self.assertEqual(second["directions"], [dict(left=0, right=True, cases=2),
                                                dict(left=False, right=True, cases=1)])
        add(1,"b",True)
        add(2,"a",0)
        add(4,"b",{"b":0,"a":1})
        add(4,"a",{"a":1,"b":0})
        fresh = w.directions()
        self.assertEqual(fresh["cases"], dict(same=1,changed=1,unresolved=3))
        self.assertEqual(len(fresh["directions"]), 2)
        self.assertEqual(encode(fresh), encode(h.watch_pairs(**q).directions()))
        fresh["directions"][1]["left"]["b"] = 5
        self.assertEqual(w.directions()["directions"][1]["left"]["b"], 0)
        self.assertIs(first["directions"][0]["left"], False)

    def test_match_controls_without_collapsing_repeats_or_losing_gaps(self):
        h = Ledger()
        def add(key, case, arm, verdict):
            h.add(key, "decision", "fixture", facts=dict(case=case, arm=arm, verdict=verdict))
        add("a", 0, "left", 0)
        add("b", 0, "right", False)
        add("c", 1, "right", 7)
        add("d", 1, "left", 7)
        add("e", 2, "left", "only")
        add("f", 3, "left", None)
        add("g", 3, "right", 7)
        add("h", 4, "different", 7)
        add("i", None, "left", 7)
        q = dict(kind="decision", by=["case"], arm="arm", left="left", right="right", measure="verdict")
        result = h.pairs(**q)
        self.assertEqual([len(result[k]) for k in ("changed","same","unresolved","excluded","unknown")],
                         [1, 1, 2, 1, 1])
        self.assertEqual(result["changed"][0]["left"][0]["id"], "a")
        self.assertEqual(result["unresolved"][1]["left"][0]["gap"], "unavailable")
        self.assertEqual(len(h.pairs(**q, where={"case": 1})["excluded"]), 6)
        note = h.review(q, reviewer="worker", cites=[("b", "verdict")], interpretation="different types",
                        challenge="schema change?", experiment="recover versions")
        self.assertEqual(h.verify(note, expected=pin(note))["answer"], result)
        add("late", 0, "right", 0)
        self.assertEqual(len(h.pairs(**q)["unresolved"]), 3)
        self.assertEqual(len(result["changed"]), 1)
        with self.assertRaises(ValueError):
            h.verify(note, expected=pin(note))
        with self.assertRaises(ValueError):
            h.pairs(**dict(q, by=["arm"]))

    def test_changed_population_and_missing_evidence(self):
        data = json.loads(CASES.read_bytes())
        h = fixture(data)
        first = h.export()
        watch = query(h)
        self.assertEqual(watch.update(), 4)
        before = watch.answer()
        self.assertEqual(before["matches"], ["A", "D"])
        self.assertEqual(before["excluded"], ["B"])
        self.assertEqual(list(before["unknown"]), ["C"])
        self.assertEqual(h.search("case", "observed_calls", "ge", 12).answer()["matches"], ["A", "B", "C"])
        missing = fixture(data, withheld=True)
        self.assertEqual(query(missing).answer()["matches"], ["D"])
        self.assertEqual(query(missing).answer()["unknown"]["A"], "withheld")
        self.assertNotEqual(h.revision, missing.revision)
        self.assertEqual(fixture(data).revision, h.revision)
        self.assertFalse(h.trace("B")["later"])
        h.add("E", "case", "later", facts=data["cases"][4], links=[("uses", "B", "variant-B@1")])
        self.assertEqual(h.trace("B")["later"], ["E"])
        self.assertEqual(watch.update(), 1)
        self.assertEqual(watch.update(), 0)
        self.assertEqual(watch.answer(), query(Ledger.read(BytesIO(h.export()), expected=h.revision)).answer())
        self.assertEqual(query(Ledger.read(BytesIO(first), expected=before["revision"])).answer(), before)
        self.assertEqual(before["excluded"], ["B"])

    def test_supplied_is_distinct_from_ancestry_and_unknown(self):
        data = json.loads(CASES.read_bytes())
        h = fixture(data)
        h.add("memory@1", "memory", "T1", facts={"text": "The caller launched."},
              links=[("from", "A", "check"), ("from", "A", "artifact")])
        h.add("opaque@1", "compaction", "T2", mode="opaque",
              links=[("from", "memory@1", "boundary"), ("from", "B", "declared reason")])
        for c, capture in zip(data["contexts"], ["complete"]*3 + ["reference", "unavailable"]):
            links = [(k, parent, c["request_source"]) for k in ("available", "selected", "included")
                     for parent in c[k] or []]
            h.add(c["id"], "attempt", "local", facts={"capture": capture}, links=links)
            self.assertEqual(h.trace(c["id"])["included"], c["included"])
        self.assertEqual([r["id"] for r in h.trace("K4")["path"]], ["A","B","memory@1","opaque@1","K4"])
        self.assertEqual(len(h.trace("K2")["path"]), 1)
        self.assertNotEqual(*h.compare("K1", "K2")["links"])
        self.assertEqual(h.trace("K5")["included"], None)
        with self.assertRaises(ValueError):
            h.add("lie", "attempt", "test", facts={"capture": "unavailable"},
                  links=[("included", "A", "retrieval")])

    def test_reviewers_can_disagree_and_only_explicit_advice_enters_history(self):
        data = json.loads(CASES.read_bytes())
        h = fixture(data)
        answer = query(h).answer()
        for view in data["assessments"]:
            raw = h.review(answer["question"], reviewer=view["reviewer"], interpretation=view["interpretation"],
                           challenge=view["challenge"], experiment="fresh control",
                           cites=[c.split(".") for c in view["cites"]])
            self.assertEqual(h.verify(raw, expected=pin(raw))["answer"], answer)
        fake = json.loads(raw)
        fake["answer"]["matches"].remove("D")
        with self.assertRaises(ValueError):
            h.verify(encode(fake), expected=pin(encode(fake)))
        fake["cites"] = [["C", "reply"]]
        with self.assertRaisesRegex(ValueError, "citation"):
            h.verify(encode(fake), expected=pin(encode(fake)))
        self.assertEqual(h.revision, answer["revision"])
        advice = h.advice(raw, expected=pin(raw))
        h.add("next", "attempt", "test", facts={"capture":"complete"}, links=[("included", advice, "pushed")])
        self.assertEqual(h.trace("next")["included"], ["advice/" + pin(raw)])

    def test_verified_span_unknown_links_and_corrupt_history(self):
        h = Ledger()
        facts = dict(text="été a")
        h.add("start", "source", "human", facts=facts)
        facts["text"] = "bad"
        self.assertEqual(h["start"]["facts"]["text"], "été a")
        for parent, span in (("start", [0, 0, 6]), ("future", [0, 0, 5]), ("start", [-1, 0, 1])):
            with self.assertRaises(ValueError):
                h.add("copy", "extract", "worker", facts=dict(text="été"), mode="derived",
                      links=[("span", parent, "utf8", span)])
        h.add("copy", "extract", "worker", facts=dict(text="été"), mode="derived",
              links=[("span", "start", "utf8", [0, 0, 5])])
        with self.assertRaises(ValueError):
            Ledger.read(BytesIO(h.export().replace(b"human", b"other")), expected=h.revision)
        with self.assertRaises(ValueError):
            Ledger.read(BytesIO(h.export()[:-1]), expected=h.revision)
        with self.assertRaises(ValueError):
            Ledger.read(BytesIO(h.export().replace(b'"id":', b'"id":"a","id":')), expected=h.revision)


if __name__ == "__main__":
    unittest.main()
