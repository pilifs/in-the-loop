"""Offline comparison only. No board command or provider imports the proposed edition."""
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "lib/tools"), str(ROOT / "llm-dlc/tools")]
from factory import test_pairs_desk as desk
from factory.base.refs import key
from factory.operational import database, pairs, pairs_board as board, pairs_policy as policy, pairs_read, pairs_wire
from build.observability import test_pairs_board as fixture, test_pairs_read as access
from factory.rules.pairs import Fact

SPEC = ROOT / "factory/proposals/board-roster.json"
OLD = "d11ccb230020ad1db59846a0941763ebefb0fdf39aec2ac7f2d3f79c8955222e"
PROPOSED = "de98e4610d01cf801d798da31340ea9b49965270b4c528f6f948ce97fe91e619"
EDITION = json.loads(SPEC.read_text(), object_pairs_hook=pairs_wire._unique)
TEAMS = {**EDITION["existing"], **EDITION["planning"]}


def numbered(team, name, teams=TEAMS):
    # Take the entire known team as a literal. Splitting on the first hyphen loses part of a team.
    prefix = team + "-"
    if team in teams and name.startswith(prefix):
        suffix = name[len(prefix):]
        if re.fullmatch(EDITION["suffix"], suffix, re.ASCII):
            return prefix + suffix
    return None


def history(team, name, people, *steps, bindings=fixture.PAIR.bindings):
    assigned = tuple(replace(event, team=team, round=name, seat=seat, actor=actor)
                     for event, seat, actor in zip(fixture.EVENTS[:2], people, ("one", "two"), strict=True))
    events = (*assigned, *fixture.EVENTS[2:], *steps)
    return replace(fixture.PAIR, seq=events[-1].seq, events=events, bindings=bindings)


def project(cut, *, proposed, info=fixture.INFO, example=None):
    if not proposed:
        return board.board(cut, desk.LINE_OUTSIDE, **info)
    # Only this test substitutes the display functions. Use the same ownership checks,
    # role and status evaluation, identifiers, retention, and final encoding in both trials.
    _, owners, closed, _, reporters = board._owned(cut)
    # A fabricated team binding can exercise unbound spellings only in the name comparison.
    extra = {} if example is None else {f"trial-{example}": EDITION["unbound"][example-1]}
    additions = {**EDITION["planning"], **extra}
    bindings = {b.member: b for b in cut.bindings}
    labels = board.Labels(info["scope"], info["epoch"])
    eligible = set()
    for e in cut.events:
        if e.kind != "PairAssigned" or e.role not in ("worker", "reviewer") or e.member not in owners:
            continue
        binding, owner = bindings[e.member], owners[e.member]
        if binding.moving or reporters.get(e.member, e.actor) != owner:
            continue
        generation = "closed" if e.member in closed else binding.generation
        eligible.add(labels.opaque("seat", e.member, generation, owner))

    class Candidate(board.Labels):
        def seat(self, team, name, ident):
            if ident in eligible and name in additions.get(team, ()):
                return name
            return super().seat(team, name, ident)

        def round(self, team, name, ident):
            return numbered(team, name, {**TEAMS, **extra}) or self.label("round", ident)

    with patch.object(board, "Labels", Candidate):
        return board.board(cut, desk.LINE_OUTSIDE, **info)


class Names(unittest.TestCase):
    def test_one_frozen_mapping_keeps_every_legacy_pair_and_only_the_proposed_additions(self):
        self.assertEqual(board.ALIASES, OLD)
        self.assertEqual(policy.ALIASES, OLD)
        self.assertEqual(OLD, key(["team-names/1", EDITION["existing"], board.ROUND_NUMBER]))
        self.assertEqual(EDITION["existing"], {k: list(v) for k, v in board.TEAMS.items()})
        self.assertEqual(key(EDITION), PROPOSED)
        self.assertNotEqual(OLD, PROPOSED)
        self.assertEqual(len(TEAMS), 23)
        expected = "jav JAV ja-r cor COR co-r fac FAC fa-r evi EVI ev-r con CON cn-r eff EFF ef-r sec SEC sc-r tec TEC te-r"
        words = iter(expected.split())
        self.assertEqual(EDITION["planning"], {team: [worker, reviewer] for team, worker, reviewer in zip(words, words, words)})
        self.assertEqual(EDITION["unbound"], [[f"L-C-{n}", f"lc-r-{n}"] for n in range(1, 6)])
        self.assertEqual(set(EDITION["reuse"]), {"Tokens"})
        with self.assertRaises(ValueError):
            json.loads('{"fac": [], "fac": []}', object_pairs_hook=pairs_wire._unique)

    def test_both_roles_old_and_new_numbers_and_tokens_reuse_keep_all_nonlabel_facts(self):
        for team, names in TEAMS.items():
            for person in names:
                mate = next(other for other in names if other != person)
                for order in ((person, mate), (mate, person)):
                    for suffix in ("-123", "-q89"):
                        cut = history(team, team + suffix, order)
                        before, after = (project(cut, proposed=flag) for flag in (False, True))
                        old, row = before["rounds"][0], after["rounds"][0]
                        self.assertEqual(row["label"], team + suffix)
                        self.assertEqual([s["label"] for s in row["seats"]], list(order))
                        self.assertEqual([s["role"] for s in row["seats"]], ["worker", "reviewer"])
                        self.assertEqual(row["review"], "observed-match")
                        if team in board.TEAMS and suffix == "-123":
                            self.assertEqual(before, after)
                        else:
                            self.assertTrue(old["label"].startswith("round-"))
                        if team in EDITION["planning"]:
                            self.assertTrue(all(s["label"].startswith("seat-") for s in old["seats"]))
                        row["label"] = old["label"]
                        for previous, displayed in zip(old["seats"], row["seats"], strict=True):
                            displayed["label"] = previous["label"]
                        self.assertEqual(before, after)
        # Reusing the original team grants no new team-specific alias.
        for invented in ("Tokens", "tokens", "fac-tokens"):
            self.opaque(history(invented, invented + "-q89", ("FAC", "fa-r")))

    def opaque(self, cut):
        row, = project(cut, proposed=True)["rounds"]
        self.assertRegex(row["label"], r"^round-[a-f0-9]{12}$")
        for seat in row["seats"]:
            self.assertRegex(seat["label"], r"^seat-[a-f0-9]{12}$")

    def test_unbound_and_mixed_spellings_stay_opaque_even_in_reverse(self):
        for i, names in enumerate(EDITION["unbound"], 1):
            for order in (names, names[::-1]):
                for team in (f"lc-{i}", f"l-c-{i}", names[0], "unknown"):
                    self.opaque(history(team, team+"-q89", order))
                invented = history(f"trial-{i}", f"trial-{i}-q89", order)
                self.opaque(invented)
                shown, = project(invented, proposed=True, example=i)["rounds"]
                self.assertEqual(shown["label"], f"trial-{i}-q89")
                self.assertEqual([s["label"] for s in shown["seats"]], order)
        self.opaque(history("door", "ink-q1", ("SET", "se-r")))
        self.opaque(history("fac", "jav-q8", ("FAC-other", "FA-R")))
        self.opaque(history("jav", "fac-q8", ("FAC", "fa-r")))
        self.opaque(history("one", "one-3", ("INK", "in-r")))
        cut = history("fac", "fac-q7", ("FAC", "FAC"))
        with self.assertRaises(ValueError):
            project(cut, proposed=True)

    def test_exact_prefix_ascii_suffix_and_no_free_form_projection(self):
        for team in ("spy", "fac", "demo-two"):
            scope = {**TEAMS, "demo-two": ["fixture", "other"]}
            for suffix in ("1", "999999", "q1", "q89", "q999999"):
                self.assertEqual(numbered(team, team+"-"+suffix, scope), team+"-"+suffix)
            for suffix in ("", "q", "0", "q0", "01", "q01", "1000000", "q1000000", "Q7", "-9", "qq2",
                           "1.5", "q3-more", "q8.txt", "２", "q١", "q7\n", "q4/", "q5 ", "7-client"):
                self.assertIsNone(numbered(team, team+"-"+suffix, scope))
        self.assertIsNone(numbered("demo-two", "demo-two-q89"))
        self.assertIsNone(numbered("demo-two", "demo-q89", scope))
        hidden = ("/invented/path", "client-identifier", "session-identifier", "fac-extra-q17")
        cut = history("fac", hidden[3], hidden[:2])
        events = tuple(replace(e, phase=hidden[2], actor=hidden[2]) if e.member == "w" else e for e in cut.events)
        cut = replace(cut, events=events, bindings=(replace(desk.W, owner=hidden[2]), desk.R))
        self.opaque(cut)
        raw = pairs_wire.encode(project(cut, proposed=True))
        for word in hidden:
            self.assertNotIn(word.encode(), raw)

    def test_current_report_and_boundary_do_not_establish_liveness(self):
        working = desk.status(5, state="working")
        stop = Fact(6, "end", "PairBoundary", "w", actor="one", point="stop")
        for extra, point in (((), None), ((stop,), "stop")):
            cut = history("fac", "fac-q19", ("FAC", "fa-r"), working, *extra)
            result = project(cut, proposed=True)
            seat = result["rounds"][0]["seats"][0]
            self.assertEqual((seat["progress"], seat["boundary"], result["limits"]["clients"]),
                             ("working", point, "unknown"))
            self.assertNotIn("idle", seat)
            self.assertNotIn("available", seat)
        successor = replace(desk.W, owner="replacement", generation=2)
        stale = replace(cut, bindings=(successor, desk.R))
        result = project(stale, proposed=True)
        seat = result["rounds"][0]["seats"][0]
        self.assertTrue(seat["label"].startswith("seat-"))
        self.assertEqual((seat["progress"], seat["phase"], seat["boundary"]), ("unknown", None, None))
        self.assertIn("current-owner-report", result["gaps"])
        resumed = replace(stale, seq=7, events=(*stale.events, desk.status(7, state="working", actor="replacement")))
        observed = project(resumed, proposed=True)["rounds"][0]["seats"][0]
        self.assertEqual((observed["label"], observed["boundary"]), ("FAC", None))
        self.assertEqual(observed["id"], seat["id"])
        moving = replace(cut, bindings=(replace(desk.W, moving=True), desk.R))
        self.assertTrue(project(moving, proposed=True)["rounds"][0]["seats"][0]["label"].startswith("seat-"))

    def test_round_and_wire_limits_survive_the_proposal(self):
        self.assertEqual(len(project(fixture.histories(64), proposed=True)["rounds"]), 64)
        self.assertEqual(len(project(fixture.histories(9, close=True), proposed=True)["rounds"]), 8)
        with self.assertRaises(ValueError):
            project(fixture.histories(65), proposed=True)
        example = project(history("spy", "spy-q89", ("SPY", "sp-r")), proposed=True)
        for field, value in (("seats", [example["rounds"][0]["seats"][0]]*13), ("actions", [{}]*49),
                             ("label", "x"*33)):
            broken = deepcopy(example)
            broken["rounds"][0][field] = value
            with self.assertRaises(ValueError):
                pairs_wire.encode(broken)
        example["rounds"][0]["seats"][0]["inbox"] = 1000000
        with self.assertRaises(ValueError):
            pairs_wire.encode(example)
        self.assertEqual(pairs_wire.MAX_BYTES, 262144)


class Renewal(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        private = home / ".cache/in-the-loop"
        private.mkdir(parents=True)
        self.enterContext(patch.dict(os.environ, HOME=str(home), TMPDIR=str(private)))
        self.enterContext(patch.object(tempfile, "tempdir", str(private)))
        self.local = access.Access()
        self.addCleanup(self.local.doCleanups)
        self.local.setUp()
        self.root, self.cfg = self.local.root, self.local.cfg
        self.assertTrue(self.root.is_relative_to(private) and self.cfg.path.is_relative_to(private))

    def snapshot(self, proposed):
        # Only the edition with the matching permit can produce the toy observation.
        self.assertEqual(policy.ALIASES, PROPOSED if proposed else OLD)
        with database.writer(self.cfg, "local", False) as db:
            database.enable_pairs(db)
            grant = policy.permit(self.root, self.cfg)
            epoch, version = pairs.next_version(db, self.cfg, grant)
            info = dict(fixture.INFO, scope=grant.scope, epoch=epoch, version=version)
            data = project(history("fac", "fac-q12", ("FAC", "fa-r")), proposed=proposed, info=info)
            payload = pairs_wire.encode(data)
            pairs.publish(db, self.cfg, grant, database.instance(db), payload)
        self.assertEqual(pairs_read.read(self.root), (200, payload))
        return grant, data

    def test_old_grant_stays_valid_but_each_switch_needs_a_new_grant_and_epoch(self):
        self.local.allow()
        before, old = self.snapshot(False)
        self.assertTrue(old["rounds"][0]["label"].startswith("round-"))
        self.assertEqual(before, policy.permit(self.root, self.cfg))
        # Merely reading the inactive JSON cannot alter the old installation.
        self.assertEqual(key(json.loads(SPEC.read_text())), PROPOSED)
        self.assertEqual(pairs_read.read(self.root), (200, pairs_wire.encode(old)))
        with patch.object(policy, "ALIASES", PROPOSED):
            self.assertEqual(board.ALIASES, OLD)
            self.assertEqual(pairs_read.read(self.root), pairs_read.WITHHELD)
            with self.assertRaises(policy.Denied):
                policy.permit(self.root, self.cfg)
            self.local.allow()
            self.assertEqual(pairs_read.read(self.root), pairs_read.WITHHELD)
            updated, newer = self.snapshot(True)
            self.assertEqual(newer["rounds"][0]["label"], "fac-q12")
            self.assertEqual([s["label"] for s in newer["rounds"][0]["seats"]], ["FAC", "fa-r"])
        self.assertEqual(pairs_read.read(self.root), pairs_read.WITHHELD)
        self.local.allow()
        self.assertEqual(pairs_read.read(self.root), pairs_read.WITHHELD)
        restored, older = self.snapshot(False)
        self.assertTrue(older["rounds"][0]["label"].startswith("round-"))
        self.assertEqual(len({g.stamp for g in (before, updated, restored)}), 3)
        self.assertEqual(len({d["epoch"] for d in (old, newer, older)}), 3)
        self.assertEqual({d["version"] for d in (old, newer, older)}, {1})
        self.assertEqual({d["scope"] for d in (old, newer, older)}, {access.SCOPE})
        self.assertEqual((board.ALIASES, policy.ALIASES), (OLD, OLD))
