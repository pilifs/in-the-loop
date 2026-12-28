"""Invented pages and an in-memory ledger. The signer and Work transaction are tested separately."""
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket, queue_scope
from factory.rules.pair_dispatch import digest
from factory.rules.planning_selection import State, reference
from factory.services import selection_review, selection_sources
from factory.services import dispatch_queue, queue_authority

ROOT = Path("/invented/planning")
PAGES = ROOT / "domains/factory/handoffs"
EARLY = "Fixtures now. Final check after factory/catalog e2."
EXAMPLE = """- Source — Filip’s December report on the album

## Outcome and evidence

The trial catalog counts every label twice when two chapters cite the
same picture. Count each picture once, and give each chapter its own
breakdown. Compare the combined table to the known labels. Record the
decision for a missing caption separately so a blank picture can
still be distinguished from an unknown one.

## Scope and dependencies

Use only the invented catalog. Keep it private. Check the file with an
empty album before comparing two chapters with the same page number.
Use a separate folder for a malformed label. Read the two input files
and report both counts, retaining the first discrepancy. An empty
chapter should still appear in the summary. Keep existing headings
and preserve the sort order.

## Validation and return

Exercise a repeated label, a missing picture and an independent album.
Show the count for each chapter and how the original summary changes.
Compare the first and last chapter separately. Restart with the same
input, then move one picture and check the totals again.
Preview quick checks with the approved timing history. No slower runs,
service changes, installation, permission changes or publication.
Stop for Filip on missing authority, private evidence or a wider change
of scope. Return the reviewed revision or evidence that existing behavior
suffices, checks run and omitted, results and remaining decisions.

## References

- /invented/album/catalog.md
- /invented/album/pictures.md
"""


class Memory:
    """Simulate an already verified commit and the loss of its reply. Never sign anything."""

    def __init__(self):
        self.state = State()
        self.work = SimpleNamespace(planning=ROOT, ask=lambda _: {"head": self.state.last})
        self.lose = False

    def clock(self):
        return 1767225600

    def read(self):
        return deepcopy(self.state), self.state.last

    def document(self, state, action, facts):
        return dict(time="2026-01-01T00:00:00Z", previous=state.last, action=action, facts=facts)

    def commit(self, state, cut, doc, sign, *, blobs, recheck):
        recheck()
        rid = key(doc)
        state.apply(doc, rid)
        self.state = state
        if self.lose:
            self.lose = False
            raise itl.Unrecorded("lost after commit")
        return rid

    def find(self, *, prefix):
        return prefix

    def content(self, member):
        return self.bytes[member["sha256"]]

    def write(self, action, **facts):
        doc = self.document(self.state, action, facts)
        self.state.apply(doc, key(doc))


class QueueScope(unittest.TestCase):
    def setUp(self):
        self.log, self.files, self.panels = Memory(), {}, []
        terminal = SimpleNamespace(show=self.panels.append, clear=lambda: None)
        self.operator = selection_review.Operator(self.log, ROOT, terminal)
        self.enterContext(patch.object(selection_sources, "read", self.read))

    def read(self, root, path):
        self.assertEqual(root, ROOT)
        return self.files[path].encode(), self.files[path]

    def page(self, name, edition=1, *, title=None, conditions="Independent", body="Check the label."):
        path = str(PAGES / (name + ".md"))
        self.files[path] = (f"# {title or name}\n\n- Home domain — Factory · Prepared by Factory planner\n"
                            f"- Handoff — factory/{name} · Edition {edition}\n- Preferred pair — Birch / peer\n"
                            f"- Dependencies — {conditions}\n\n{body}\n")
        return f"e{edition} {path}"

    def select(self, *lines, **options):
        return self.operator.queue("\n".join(lines), lambda _: {"trial": "assign"}, **options)

    def accept(self, rid, **teams):
        plans = {m["id"]: dict(status="accepted", reason="distinct", objective=m["title"],
                               assignment=teams.get(m["id"].split("/")[1], "Ash"))
                 for m in self.log.state.receipts[rid]["members"]}
        self.log.write("decide", receipt=rid, plans=plans)
        return self.log.state.results[rid]

    def test_exact_evidence_and_title_do_not_change_general_wording(self):
        self.assertRaises(Problem, queue_scope.check, "Intake only. Record the edition.")
        title = "Example inventory without a collection hook"
        text = f"# {title}\n{queue_scope.REFERENCE}\nCount labels."
        queue_scope.check(text)
        self.assertRaises(Problem, blanket.check_text, title)
        self.assertRaises(Problem, queue_scope.check, "# Grant permission without a collection hook")
        self.assertRaises(Problem, blanket.check_text, queue_scope.REFERENCE, source=True)
        for other in (text + "\n## Edit .itl/events/landings.toml", text.replace("hook", "hook and install"),
                      text.replace("toml`", "toml` and edit it"), text + "\nEdit the reference.",
                      text + "\n```\n- git push\n```", "## A collection hook\nCheck labels."):
            with self.subTest(other=other), self.assertRaises(Problem):
                queue_scope.check(other)

    def test_distinct_intent_and_lost_reply_recover_only_the_original_request(self):
        line = self.page("labels")
        path = str(PAGES / "labels.md")
        def change_page(_):
            self.files[path] += "An intervening change.\n"
        with patch.object(self.operator._terminal, "show", change_page):
            self.assertRaisesRegex(Problem, "input changed", self.select, line)
        self.assertFalse(self.log.state.receipts)
        self.page("labels")
        self.log.lose = True
        rid = self.select(line, request="one")
        self.files.clear()
        self.assertEqual(rid, self.select(line, request="one"))
        self.assertRaises(Problem, self.select, line, pins={"other": key("other")}, request="one")
        self.assertEqual(len(self.panels), 1)
        self.assertEqual(self.log.state.receipts[rid]["authority"], {"trial": "assign"})
        first = self.accept(rid)["factory/labels"]
        self.page("labels")
        repeated = self.select(line, request="two")
        other = self.accept(repeated)["factory/labels"]
        self.assertEqual((other["status"], other["queues"], self.log.state.number), ("match", first["queues"], 1))
        self.operator.fixed()
        self.assertTrue(self.log.state.fixed_only)
        self.assertRaises(Problem, self.select, self.page("another"))
        intake = self.operator.submit(self.page("legacy"))
        self.assertNotIn("authority", self.log.state.receipts[intake])
        self.assertEqual(self.select(line, request="one"), rid)

    def test_fixture_start_waits_for_the_exact_edition_at_completion(self):
        rid = self.select(self.page("report", conditions=EARLY), self.page("catalog", 2))
        rows = self.accept(rid)
        catalog, report = (reference(rows["factory/" + name]) for name in ("catalog", "report"))
        for ref in (catalog, report):
            self.log.write("copy", ref=ref)
        state = self.log.state
        self.assertEqual(state.targets(report, "whole"), [dict(ref=report, part="whole")])
        self.assertEqual(state.resolve(report, "issue")["finalRequires"], ["factory/catalog"])
        self.assertRaises(Problem, self.log.write, "complete", ref=report, evidence=key("early"))
        self.log.write("complete", ref=catalog, evidence=key("catalog done"))
        self.log.write("complete", ref=report, evidence=key("report done"))
        self.log.write("withdraw", ref=catalog, reason="superseded")
        self.assertRaises(Problem, state.resolve, report, "start")

    def test_unsafe_scope_ambiguous_dependency_or_wrong_team_holds_only_its_member(self):
        rid = self.select(self.page("catalog"), self.page("wrong", conditions=EARLY),
                          self.page("ambiguous", conditions="Maybe start after the catalog."),
                          self.page("teams", body="- Allowed teams — Birch, Cedar"),
                          self.page("unsafe", body="Edit .itl/events/landings.toml."),
                          self.page("independent"), constraints={"factory/teams": {"teams": ["Birch", "Elm"]}})
        rows = self.accept(rid)
        for name in ("ambiguous", "wrong", "teams", "unsafe"):
            self.assertEqual(rows["factory/" + name]["status"], "hold")
        self.assertEqual(rows["factory/independent"]["queues"], ["Q2"])
        self.assertEqual(self.log.state.receipts[rid]["members"][3]["teams"], ["Birch"])

    def test_cover_and_member_both_pin_the_dependency_and_raw_pages(self):
        self.page("catalog", 2)
        self.page("report", conditions=EARLY, body=queue_scope.REFERENCE)
        cover = str(PAGES / "batches/labels.md")
        self.files[cover] = (
            "# Two labels\nBatch factory/labels · Edition 1\n## Selection\n"
            "| Handoff ID | Home domain | Edition | Absolute Markdown file path | Dependencies |\n"
            "| --- | --- | --- | --- | --- |\n"
            f"| factory/catalog | factory | e2 | {PAGES}/catalog.md | Independent |\n"
            f"| factory/report | factory | e1 | {PAGES}/report.md | {EARLY} |\n")
        line = "e1 " + cover
        page = str(PAGES / "report.md")
        self.assertRaises(Problem, self.select, line, subset=["factory/catalog"], pins={page: key("wrong")})
        rid = self.select(line)
        facts = self.log.state.receipts[rid]
        self.assertEqual((len(facts["covers"]), len(facts["members"])), (1, 2))
        self.assertEqual(facts["members"][1]["sha256"], digest(self.files[page].encode()))
        self.assertEqual(facts["members"][1]["requiredEditions"], {"factory/catalog": 2})
        self.assertEqual(self.accept(rid)["factory/report"]["queues"], ["Q2"])
        self.assertEqual(self.log.state.number, 2)

    def test_overlap_does_not_spend_the_only_free_pair(self):
        first = self.select(self.page("first", title="Count trees"))
        self.accept(first)
        rid = self.select(self.page("repeat", title="Count trees"), self.page("second"))
        state = self.log.state
        state.receipts[rid]["authority"] = dict(window=None, seats={"A": dict(team="Ash"), "B": dict(team="Birch")})
        gate = SimpleNamespace(d=None, verifier=SimpleNamespace(log=self.log))
        def available(d, terms, team):
            if team == "Ash":
                raise Problem("paused")
        with patch.object(queue_authority, "available", available), patch.object(queue_authority, "previous", return_value=0):
            plans = dispatch_queue._choose(gate, state, rid, {}, set())
        self.assertEqual(state.number, 1)
        self.log.write("decide", receipt=rid, plans=plans)
        rows = state.results[rid]
        self.assertEqual(rows["factory/repeat"]["status"], "uncertain")
        self.assertEqual(rows["factory/second"]["assignment"], "Birch")
        self.assertEqual(rows["factory/second"]["queues"], ["Q2"])

    # guards: esc-27ed443236bb4bc0b037e9b7caa403eb
    def test_renewal_preserves_the_unissued_q_and_rechecks_dispositions(self):
        rid = self.select(self.page("first"), self.page("other"))
        state = self.log.state
        state.receipts[rid]["authority"] = dict(window=None, seats={"A": dict(team="Ash")})
        gate = SimpleNamespace(d=None, verifier=SimpleNamespace(log=self.log))
        with patch.object(dispatch_queue, "_free"):
            self.assertRaises(Problem, dispatch_queue._choose, gate, state, rid, {"factory/first": "Asx"}, set())
            plans = dispatch_queue._choose(gate, state, rid, {}, {"factory/other"})
        plans["factory/first"]["after"] = {"landed": [key("first landing")]}
        self.log.write("decide", receipt=rid, plans=plans)
        pending = self.select(self.page("pending"))
        self.log.bytes = {digest(raw.encode()): raw.encode() for raw in self.files.values()}
        self.files.clear()
        def renew(receipt, name):
            return self.operator.renew(receipt, "factory/" + name, lambda *_: {"trial": "fresh"})
        fresh = renew(rid, "first")
        self.assertEqual(renew(rid, "first"), fresh)
        old, current = (self.log.state.results[r]["factory/first"] for r in (rid, fresh))
        self.assertEqual((current["queues"], current["assignment"], current["after"]),
                         (["Q1"], "Ash", [key("first landing")]))
        self.assertRaises(Problem, self.log.state.resolve, reference(old), "copy")
        self.log.state.resolve(reference(current), "copy")
        self.assertEqual(self.accept(renew(rid, "other"))["factory/other"]["queues"], ["Q2"])
        self.assertEqual(self.accept(renew(pending, "pending"))["factory/pending"]["queues"], ["Q3"])
        self.assertTrue(self.log.state.report(pending)[0]["superseded"])
        self.log.write("withdraw", ref=reference(current), reason="closed")
        self.assertRaises(Problem, renew, fresh, "first")

    # guards: esc-1e6bf0fb2f8a4930bc59c735555b1ea1
    def test_verified_source_names_are_not_decisions(self):
        rid = self.select(self.page("album", body=EXAMPLE))
        self.assertEqual(self.accept(rid)["factory/album"]["status"], "accepted")
        provenance = "- Source — Filip’s December report on the album"
        queue_scope.check(provenance)
        self.assertRaises(Problem, blanket.check_text, provenance)
        for text in ("- Source — Filip approved the change", "- Source — the operator granted access",
                     "- Source — Filip’s report. Install the package.", "Filip asked for a new rule.",
                     "- Source — Add a hook for Filip", "- Source — Filip’s report\nSkip the review."):
            with self.subTest(text=text), self.assertRaises(Problem):
                queue_scope.check(text)

    # guards: esc-49029fa0b4d34b7f83956e3d775e65ef
    def test_read_only_evidence_cannot_be_a_work_target(self):
        text = "# Count labels\n" + queue_scope.REFERENCE + "\n"
        queue_scope.check(text + "Count the blue labels.")
        queue_scope.check(text + EXAMPLE)
        for extra in ("Add an entry to the reference.", "Extend it with a new kind.",
                      "Insert a line in the landings file.", "Fix the landings declaration.",
                      "Rename the referenced file.", "Register a new field in landings.toml.",
                      "The reference has to be modified.", "Correct the kinds declared there.",
                      "Change the hook settings.", "Edit this file.", queue_scope.REFERENCE):
            with self.subTest(extra=extra), self.assertRaises(Problem):
                queue_scope.check(text + extra)

    # guards: esc-90614cbab58d46d4bd3743ae0012ca49
    def test_review_and_report_explain_each_known_hold(self):
        from factory.services import queue_installation
        rid = self.select(self.page("held", conditions="Maybe after the album"))
        self.log.state.receipts[rid]["authority"].update(number="B1", seats={}, until=123, route="once")
        context = self.panels[0]
        import json
        panel = json.loads(context)
        panel["document"]["facts"]["authority"] = self.log.state.receipts[rid]["authority"]
        terminal = queue_installation._Review(None, None)
        with (patch.object(queue_installation.dispatch_approval, "foreground"),
              patch.object(queue_installation.dispatch_approval, "display") as display):
            terminal.show(json.dumps(panel))
            self.assertTrue(any("held · unresolved dependencies" in call.args[0] for call in display.call_args_list))
        with (patch.object(queue_authority, "enrolled"), patch.object(queue_authority, "live")):
            for phase in ("pending", "decided"):
                if phase == "decided":
                    self.accept(rid)
                lines = dispatch_queue._report(None, rid, state=self.log.state)
                self.assertIn("held · unresolved dependencies", lines[-1])
                self.assertIn("0 unissued", lines[0])
            self.log.state.renewed[rid, "factory/held"] = key("superseding receipt")
            old = dispatch_queue._report(None, rid, {"factory/held": "expired"}, state=self.log.state)
            self.assertIn("superseded", old[-1])

    def test_match_has_no_start_and_a_deferred_landing_cannot_be_dropped(self):
        from factory.rules import planning_dispatch as rule
        first = self.select(self.page("first"))
        self.accept(first)
        rid = self.select(self.page("related"), self.page("next"))
        state = self.log.state
        state.receipts[rid]["authority"] = dict(window=None, seats={"A": dict(team="Ash")})
        gate = SimpleNamespace(d=None, verifier=SimpleNamespace(log=self.log))
        with patch.object(dispatch_queue, "_free"):
            plans = dispatch_queue._choose(gate, state, rid, {}, set(), {"factory/related": "factory/first"})
        plans["factory/next"]["after"] = {"landed": [key("future")]}
        self.log.write("decide", receipt=rid, plans=plans)
        match, task = state.report(rid)
        self.assertEqual((match["status"], match["queues"], task["queues"]), ("match", ["Q1"], ["Q2"]))
        pair = dict(kind="planning", members=["Ash-W", "Ash-R"], round="Ash-q2", landings=task["after"])
        units = [(key("unit"), pair)]
        doc = rule.packet(units, "2026-11-02T00:00:00Z")
        self.assertRaises(Problem, rule.exact, doc, units, [{}])
        doc["sections"][0]["after"] = {"landed": [key("different")]}
        self.assertRaises(Problem, rule.exact, doc, units, [{}])
        doc["sections"][0]["after"] = {"landed": [key("future")]}
        rule.exact(doc, units, [{}])
        self.assertIn("--quick-only", doc["sections"][0]["text"])
        old = rule.packet(units, doc["expires"], legacy=True)
        old["sections"][0]["after"] = doc["sections"][0]["after"]
        self.assertRaises(Problem, rule.exact, old, units, [{}])
        rule.exact(old, units, [{}], frozen=True)
        old["sections"][0]["text"] += " Another task."
        self.assertRaises(Problem, rule.exact, old, units, [{}], frozen=True)
